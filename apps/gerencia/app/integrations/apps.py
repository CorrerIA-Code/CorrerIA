"""O que o app mostra para os outros apps da casa e lê deles."""
import json
import os
import re

from services import bens
from services import calc
from services import financia
from services import reembolso
from ai import reading, usage, whatsapp
from data import store
from integrations import energy, quotes
from services import investment_offers, promotions, work_hours
import settings
from shared import arquivos
from shared import ligacao

BENS = bens.Bens(settings.log, os.path.join(settings.DATA_DIR, "bens_lidos.json"), arquivos.gravar)


def bens_estado(d, forcar=False):
    """Os bens da casa, do InventarIA, já depreciados; sem o InventarIA (ou desligado), o motivo. fora: ele está instalado, mas
    não respondeu e não há uma leitura de antes (a IA diz que os bens ficaram de fora do patrimônio)."""
    if d["ajustes"].get("bens") is False:
        return {"ok": False, "desligado": True}
    try:
        return bens.resumo(BENS.ler(forcar), d["ajustes"])
    except bens.ErroBens as e:
        return {"ok": False, "motivo": str(e), **({"fora": True} if BENS.conexao() else {})}
    except Exception as e:  # noqa: BLE001
        settings.log("Bens:", e)
        return {"ok": False, "motivo": "Não consegui ler o InventarIA.", "fora": True}

CAMPOS_USUARIO = ("bancos", "investimentos", "ajustes", "exemplo", "lancamentos", "recorrencias", "categorias", "beneficios", "metas", "horas", "cofrinhos", "financiamentos")


# share/gerencia/integracao.json: o mesmo começo em todos os apps da família (app, nome, versao, gravado_em com o fuso)
def _conexao(nome, **campos):
    return ligacao.Conexao(settings.DATA_DIR, settings.SHARE_DIR, nome, {"app": "gerencia", "nome": "GerencIA", **campos}, settings.VERSAO, settings.PORTA, "GERENCIA_URL_INTERNA", settings.log)


CONEXAO = _conexao("integracao")
# O CorrerIA (o WhatsApp, o Claude e o Gemini) usa as ferramentas (/api/integracao/ferramentas: ler e gravar, sem a IA
# daqui) e, com a IA ligada, pergunta pela rota /api/integracao/conversa (as fotos e os PDFs vêm por ela). A chave própria
# fica em share/gerencia/correria.json, que só existe com Mais › Configurações › Integrações › CorrerIA ligado.
CORRERIA = _conexao("correria", assunto="finanças da casa: caixa, gastos, recebimentos, contas a pagar, cartões e faturas, as faturas que chegam por e-mail para conferir, investimentos e patrimônio")
CORRERIA_USO = {"ultimo": None}  # a última ferramenta usada: {"app": "Claude", "em", "nome"}


def integracao_ligada(d=None):
    return (d or store.ler()).get("ajustes", {}).get("integracao", True) is not False


def depreciacao(d):
    """A perda de valor por ano, em %, de cada categoria do InventarIA (Configurações › Opções › Valor dos bens por ano; negativa: valoriza),
    no integracao.json: com a opção de lá, o InventarIA mostra o valor de hoje com a mesma conta (bens.valor_hoje).
    Com Bens da casa desligado, nada."""
    return None if d.get("ajustes", {}).get("bens") is False else bens.taxas(d.get("ajustes"))


# 1.169.0 (o GitHub: «correria.json não existe» logo depois de ligar o CorrerIA): a rotina lia o estado, demorava (as cotações,
# os feriados) e gravava o arquivo com o estado de antes por cima do que o Salvar tinha acabado de gravar (desligado: apagava).
# Agora quem publica lê o que está gravado na hora, com a trava dos dados (a mesma do salvar, na mesma ordem: sem travar um
# ao outro): o último a gravar o arquivo sempre tem o estado de agora.
def publicar_integracao(_d=None):
    """O integracao.json com o que está gravado agora (_d, de quem chama, não vale: pode ser de antes)."""
    with store.TRAVA:
        d = store.ler()
        if store._ARQ_RUIM["erro"]:
            return  # Os dados não abriram; o arquivo fica como estava
        dep = depreciacao(d)
        # Recebimentos: o InventarIA lança ali o que recebeu numa venda (tipo receita, pago). Paga_com_data: o pagar aceita o dia em que a conta foi
        # paga, e o CronologIA só manda a data a quem diz isso. Assinaturas: os nomes do que a casa assina, para o OdisseIA. Limites: o Limite por
        # mês das categorias, para o EconomIA. Kwh_preco: o preço do kWh da Conta de luz, para o Gasto de luz do InventarIA. Cartoes_garantia: os
        # cartões com garantia estendida nos Benefícios, para a Garantia do cartão do InventarIA (a lista, mesmo vazia: ele sabe que existe). Partes:
        # a rota nova aceita a compra separada por categoria, e a desfazer tira a compra inteira
        preco = energy._kwh_preco()
        CONEXAO.publicar(integracao_ligada(d), dict({"recebimentos": "/api/integracao/nova", "partes": True, "paga_com_data": True, "assinaturas": "/api/integracao/assinaturas",
                                                         "limites": "/api/integracao/limites", "cartoes_garantia": calc.cartoes_garantia(d)},
                                                    **({"depreciacao": dep} if dep is not None else {}), **({"kwh_preco": preco} if preco else {})))


def correria_ligada(d=None):
    """As ferramentas (ler e gravar pelo WhatsApp, pelo Claude e pelo Gemini): só a opção, sem precisar da IA daqui."""
    d = d or store.ler()
    return d.get("ajustes", {}).get("correria") is True


def correria_conversa(d=None):
    """A conversa com a IA daqui (fotos e PDFs pelo WhatsApp): a opção e a IA ligadas."""
    d = d or store.ler()
    return correria_ligada(d) and usage.ia_ligada(d)


def ligada(conexao, opcao):
    """A opção de uma conexão com outro app. Com os dados que não abriram, quem diz é o arquivo dela na pasta share, que só existe
    com ela ligada: o outro app recebe o erro dos dados, e não «desligado»."""
    on = opcao()
    return os.path.exists(conexao.arq_share) if store._ARQ_RUIM["erro"] else on


def recursos(d):
    """O que está ligado, no correria.json (o mesmo nome em todos os apps; o CorrerIA esconde o que estiver
    desligado). promocoes não tem chave própria: as Oportunidades e a IA ligadas. beneficios não tem chave: sempre."""
    aj = d.get("ajustes", {})
    return {"horas": aj.get("hora_on") is True, "beneficios": True, "oportunidades": investment_offers.oport_on(d), "promocoes": promotions.promos_on(d),
            "email": aj.get("email") is True, "openfinance": aj.get("openfinance") is True, "dicas": aj.get("dicas") is not False, "integracao": integracao_ligada(d),
            "ia": usage.ia_ligada(d), "financiamentos": financia.ligado(d), "reembolsos": reembolso.ligado(d)}


# As chaves de Mais › Configurações, com o nome da tela e o ajuste de cada uma
CHAVES_DA_TELA = (("Usar IA", "ia"), ("Faturas por e-mail", "email"), ("Compras do cartão", "compras"), ("Bancos pelo Open Finance", "openfinance"), ("Bens no InventarIA", "bens"),
                  ("CorrerIA", "correria"), ("Integrações com outros apps", "integracao"), ("Salário por hora", "hora_on"), ("Sensores no Home Assistant", "sensores"),
                  ("Dicas de economia", "dicas"), ("Oportunidades", "oportunidades"), ("Procurar os benefícios sozinho", "ben_auto"), ("Prever o dia a dia", "prever_dia"),
                  ("Dividir gastos", "dividir"), ("Reembolsos", "reembolsos"), ("Financiamentos", "financia"), ("Corrigir valores pelo rendimento", "corrigir"),
                  ("Criar backup sozinho", "backup_auto"), ("Avisar no celular: contas que vencem", "conta_aviso"), ("Avisar no celular: investimentos que vencem", "inv_aviso"),
                  ("Avisar no celular: faturas do e-mail", "email_aviso"), ("Avisar no celular: dicas", "dicas_aviso"), ("Avisar no celular: oportunidades", "op_aviso"),
                  ("Avisar no celular: horas do dia", "hora_aviso"), ("Avisar no celular: preço do kWh", "en_aviso"))


def o_que_esta_ligado(d):
    """Em JSON, o que está ligado agora, para a resposta dizer onde se liga o que está desligado."""
    aj = d["ajustes"]
    liga = {nome: aj.get(k, True) is not False for nome, k in CHAVES_DA_TELA}  # o Prever o dia a dia começa ligado, sem o ajuste
    liga.update({"Conta de luz": energy._energia_ler().get("ligado") is True, "Cotações da B3": bool(quotes._brapi_ler().get("token"))})
    return json.dumps(liga, ensure_ascii=False, separators=(",", ":"))


def correria_estado(d):
    return correria_ligada(d), correria_conversa(d), work_hours.horas_no_novo(d), tuple(sorted(recursos(d).items()))


def publicado(d):
    """O que vai no integracao.json e no correria.json, para saber, depois de gravar, se eles mudam."""
    return integracao_ligada(d), (depreciacao(d), calc.cartoes_garantia(d)), correria_estado(d)


def publicado_antes(d):
    """O publicado de antes de trocar os dados; None com os que não abriram (não se sabe: publica de novo)."""
    return None if store._ARQ_RUIM["erro"] else publicado(d)


def publicar_se_mudou(antes, d):
    """Depois de gravar (o Salvar da tela, o Importar, o Restaurar): o integracao.json e o correria.json de novo, se o que
    vai neles mudou (antes, o Importar e o Restaurar esperavam a rotina, até 15 minutos)."""
    agora = publicado(d)
    antes = antes or (None, None, None)
    if agora[:2] != antes[:2]:
        publicar_integracao(d)
    if agora[2] != antes[2]:
        publicar_correria(d)


# O Adicionar do CorrerIA abre a janela de cadastro daqui num quadro, em <tela>/?novo=<tipo>&janela=1 (o app.js, NOVOS). tela: o endereço da tela no
# navegador, dentro do Home Assistant (/api/hassio_ingress/<token>), do cabeçalho X-Ingress-Path que o ingress manda a cada pedido da tela (como a
# CronologIA 1.95.0); guardado em /data/tela.txt (600) para depois de reiniciar, e o correria.json é gravado de novo quando muda. Sem saber ainda (o
# app não foi aberto desde que instalou), o correria.json vai sem a chave.
TELA_ARQ = os.path.join(settings.DATA_DIR, "tela.txt")
RE_INGRESS = re.compile(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}")
# novos: o que dá para criar aqui pela janela de cadastro ({tipo, nome, ic}), na ordem do + (Despesa, Recebimento, Aporte,
# Investimento) e depois o que o + cria nas telas de Mais (Fixo, Banco, Benefício) e a Nova oportunidade. Nenhum depende
# de uma opção. Os tipos são os do NOVOS do app.js (o tests/test_novo_correria.py confere).
NOVOS = [{"tipo": "despesa", "nome": "Despesa", "ic": "receipt"}, {"tipo": "receita", "nome": "Recebimento", "ic": "banknote"},
         {"tipo": "aporte", "nome": "Aporte", "ic": "piggy-bank"}, {"tipo": "investimento", "nome": "Investimento", "ic": "trending-up"},
         {"tipo": "fixo", "nome": "Fixo", "ic": "repeat"}, {"tipo": "banco", "nome": "Banco", "ic": "landmark"},
         {"tipo": "beneficio", "nome": "Benefício", "ic": "gift"}, {"tipo": "oportunidade", "nome": "Oportunidade", "ic": "target"},
         # A Nova categoria (de gasto)
         {"tipo": "categoria", "nome": "Categoria", "ic": "tag"}]
NOVO_HORAS = {"tipo": "horas", "nome": "Horas trabalhadas", "ic": "clock"}  # Só com o Salário por hora ligado


def _tela_ler():
    try:
        with open(TELA_ARQ, encoding="utf-8") as f:
            t = f.read().strip()
    except OSError:
        return ""
    return t if RE_INGRESS.fullmatch(t) else ""


TELA = {"v": _tela_ler()}


def anotar_tela(cabecalhos):
    """Um pedido da tela pelo ingress: o endereço dela no navegador (X-Ingress-Path). Mudou: guarda e grava o correria.json de novo (com a opção
    ligada). True quando mudou. O Home Assistant 2027.12 manda só o X-Forwarded-Prefix, com o mesmo endereço. Com os dois, vale o X-Ingress-Path:
    um Home Assistant mais velho deixa passar o outro como o navegador mandou."""
    p = (cabecalhos.get("X-Ingress-Path") or cabecalhos.get("X-Forwarded-Prefix") or "").strip().rstrip("/")
    if not RE_INGRESS.fullmatch(p) or p == TELA["v"]:
        return False
    TELA["v"] = p
    try:
        os.makedirs(settings.DATA_DIR, exist_ok=True)
        tmp = TELA_ARQ + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(p)
        os.chmod(tmp, 0o600)
        os.replace(tmp, TELA_ARQ)
    except OSError as e:  # só depois de reiniciar ele falta, até a tela ser aberta de novo
        settings.log("Não guardei o endereço da tela:", e)
    try:
        d = store.ler()
        if correria_ligada(d):
            publicar_correria(d)
    except Exception as e:  # noqa: BLE001 (o pedido da tela segue)
        settings.log("CorrerIA: não gravei o endereço da tela:", e)
    return True


def publicar_correria(_d=None):
    """O correria.json com o que está gravado agora (_d, de quem chama, não vale: pode ser de antes)."""
    with store.TRAVA:
        d = store.ler()
        if not store._ARQ_RUIM["erro"]:  # Com os dados que não abriram, o arquivo fica como estava
            _publicar_correria(d)


def _publicar_correria(d):
    extra = {"ferramentas": "/api/integracao/ferramentas", "novos": [dict(n) for n in NOVOS] + ([dict(NOVO_HORAS)] if work_hours.horas_no_novo(d) else [])}
    if TELA["v"]:
        extra["tela"] = TELA["v"]
    # O preço do kWh da Conta de luz vai no arquivo, e o CorrerIA conta a energia em reais com ele (lá não há mais onde escrever o preço)
    preco = energy._kwh_preco()
    if preco:
        extra["kwh_preco"] = preco
    energy._kwh_publicado["v"] = extra.get("kwh_preco")
    if correria_conversa(d):
        extra.update(rota="/api/integracao/conversa", anexos=sorted(reading.EXT_ANEXO), anexos_max=whatsapp.MAX_ARQ_CORRERIA)  # Lê todos de uma vez
    extra["recursos"] = recursos(d)
    CORRERIA.publicar(correria_ligada(d), extra)
