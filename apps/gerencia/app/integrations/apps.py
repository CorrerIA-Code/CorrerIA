"""O que o app mostra para os outros apps da casa e lê deles."""
import json
import os
import re

from services import house_goods
from services import calc
from services import financing
from services import refund
from ai import reading, usage
from data import store
from integrations import energy, fund_quotas, quotes
from services import investment_offers, promotions, savings_tips, who_owes, work_hours, yearly_bills
import settings
from shared import safe_files
from shared import app_link

ASSETS = house_goods.Assets(settings.log, os.path.join(settings.DATA_DIR, "bens_lidos.json"), safe_files.write)


def assets_state(d, force=False):
    """Os bens da casa, do InventarIA, já depreciados; sem ele (ou desligado), o motivo. fora: ele está instalado, mas não respondeu e não
    há uma leitura anterior (a IA diz que os bens ficaram de fora do patrimônio)."""
    if d["ajustes"].get("bens") is False:
        return {"ok": False, "desligado": True}
    try:
        return house_goods.summary(ASSETS.read(force), d["ajustes"])
    except house_goods.AssetsError as e:
        return {"ok": False, "motivo": str(e), **({"fora": True} if ASSETS.connection() else {})}
    except Exception as e:  # noqa: BLE001
        settings.log("Bens:", e)
        return {"ok": False, "motivo": "Não consegui ler o InventarIA.", "fora": True}

USER_FIELDS = ("bancos", "investimentos", "ajustes", "exemplo", "lancamentos", "recorrencias", "categorias", "beneficios", "metas", "horas", "cofrinhos", "financiamentos")


# share/gerencia/integracao.json: o mesmo começo em todos os apps da família (app, nome, versao, gravado_em com o fuso)
def _connection(name, **fields):
    return app_link.Connection(settings.DATA_DIR, settings.SHARE_DIR, name, {"app": "gerencia", "nome": "GerencIA", **fields}, settings.VERSION, settings.PORT, "GERENCIA_URL_INTERNA", settings.log)


CONNECTION = _connection("integracao")
# O CorrerIA usa as ferramentas (/api/integracao/ferramentas: ler e gravar, sem a IA daqui) e, com a IA ligada, pergunta pela rota
# /api/integracao/conversa, por onde vêm as fotos e os PDFs. A chave própria fica em share/gerencia/correria.json, que só existe com Mais ›
# Configurações › Integrações › CorrerIA ligado.
CORRERIA = _connection("correria", assunto="finanças da casa: caixa, gastos, recebimentos, contas a pagar, cartões e faturas, as faturas que chegam por e-mail para conferir, investimentos e patrimônio")
CORRERIA_USAGE = {"ultimo": None}  # a última ferramenta usada: {"app": "Claude", "em", "nome"}


def is_integration_enabled(d=None):
    return (d or store.load()).get("ajustes", {}).get("integracao", True) is not False


def depreciation(d):
    """A perda de valor por ano, em %, de cada categoria do InventarIA (Configurações › Opções › Valor dos bens por ano; negativa: valoriza),
    no integracao.json: com a opção de lá, o InventarIA mostra o valor de hoje com a mesma conta (bens.valor_hoje).
    Com Bens da casa desligado, nada."""
    return None if d.get("ajustes", {}).get("bens") is False else house_goods.rates(d.get("ajustes"))


# Quem publica lê o que está gravado na hora, com a trava dos dados (a mesma do salvar, na mesma ordem, para um não travar o outro). A
# rotina demora (as cotações, os feriados): com o estado lido no começo, ela gravaria por cima do que o Salvar acabou de mudar.
def publish_integration(_d=None):
    """O integracao.json com o que está gravado agora (_d, de quem chama, não vale: pode ser de antes)."""
    with store.LOCK:
        d = store.load()
        if store._BAD_FILE["erro"]:
            return  # Os dados não abriram; o arquivo fica como estava
        dep = depreciation(d)
        # O que a rota aceita, para os outros apps saberem. recebimentos: o InventarIA lança o que recebeu numa venda. paga_com_data: o
        # pagar aceita o dia em que a conta foi paga; paga_sem_prazo: qualquer dia até hoje, e não só os últimos 60. assinaturas: os nomes do que a casa assina, para o OdisseIA. limites: o Limite por mês
        # das categorias, para o EconomIA. kwh_preco: o da Conta de luz, para o Gasto de luz do InventarIA. cartoes_garantia: os cartões com
        # garantia estendida, para o InventarIA (a lista, mesmo vazia: ele sabe que existe). partes: a compra separada por categoria; a
        # desfazer tira a compra inteira
        price = energy._kwh_price()
        CONNECTION.publish(is_integration_enabled(d), dict({"recebimentos": "/api/integracao/nova", "partes": True, "paga_com_data": True, "paga_sem_prazo": True, "assinaturas": "/api/integracao/assinaturas",
                                                         "limites": "/api/integracao/limites", "cartoes_garantia": calc.warranty_cards(d)},
                                                    **({"depreciacao": dep} if dep is not None else {}), **({"kwh_preco": price} if price else {})))


def correria_is_enabled(d=None):
    """As ferramentas (ler e gravar pelo WhatsApp, pelo Claude e pelo Gemini): só a opção, sem precisar da IA daqui."""
    d = d or store.load()
    return d.get("ajustes", {}).get("correria") is True


def correria_chat(d=None):
    """A conversa com a IA daqui (fotos e PDFs pelo WhatsApp): a opção e a IA ligadas."""
    d = d or store.load()
    return correria_is_enabled(d) and usage.is_ai_enabled(d)


def is_enabled(connection, option):
    """A opção de uma conexão com outro app. Com os dados que não abriram, quem diz é o arquivo dela na pasta share, que só existe
    com ela ligada: o outro app recebe o erro dos dados, e não «desligado»."""
    on = option()
    return os.path.exists(connection.share_file) if store._BAD_FILE["erro"] else on


def features(d):
    """O que está ligado, no correria.json (os mesmos nomes em todos os apps; o CorrerIA esconde o que estiver desligado). promocoes não tem
    chave própria: as Oportunidades e a IA ligadas; beneficios também não: sempre. As dicas da ferramenta são os planos anuais, que pedem a IA."""
    aj = d.get("ajustes", {})
    return {"horas": aj.get("hora_on") is True, "beneficios": True, "oportunidades": investment_offers.oport_on(d), "promocoes": promotions.promos_on(d),
            "email": aj.get("email") is True, "openfinance": aj.get("openfinance") is True, "dicas": savings_tips.yearly_tips_on(d), "integracao": is_integration_enabled(d),
            "ia": usage.is_ai_enabled(d), "compras": aj.get("compras") is True, "financiamentos": financing.is_enabled(d), "reembolsos": refund.is_enabled(d), "dividir": who_owes.is_enabled(d), "fundos": fund_quotas.is_on(),
            "contas_do_ano": yearly_bills.is_saving(d)}


# As chaves de Mais › Configurações, com o nome da tela e o ajuste de cada uma
SCREEN_KEYS = (("Usar IA", "ia"), ("Faturas por e-mail", "email"), ("Compras do cartão", "compras"), ("Bancos pelo Open Finance", "openfinance"), ("Bens no InventarIA", "bens"),
                  ("CorrerIA", "correria"), ("Integrações com outros módulos", "integracao"), ("Salário por hora", "hora_on"), ("Sensores no Home Assistant", "sensores"),
                  ("Dicas de economia", "dicas"), ("Oportunidades", "oportunidades"), ("Procurar os benefícios sozinho", "ben_auto"), ("Prever o dia a dia", "prever_dia"),
                  ("Dividir gastos", "dividir"), ("Reembolsos", "reembolsos"), ("Financiamentos", "financia"), ("Corrigir valores pelo rendimento", "corrigir"),
                  ("Criar backup sozinho", "backup_auto"), ("Avisar no celular: contas que vencem", "conta_aviso"), ("Avisar no celular: investimentos que vencem", "inv_aviso"),
                  ("Avisar no celular: faturas do e-mail", "email_aviso"), ("Avisar no celular: dicas", "dicas_aviso"), ("Avisar no celular: oportunidades", "op_aviso"),
                  ("Avisar no celular: horas do dia", "hora_aviso"), ("Avisar no celular: preço do kWh", "en_aviso"))


def what_is_enabled(d):
    """Em JSON, o que está ligado agora, para a resposta dizer onde se liga o que está desligado."""
    aj = d["ajustes"]
    turns_on = {name: aj.get(k, True) is not False for name, k in SCREEN_KEYS}  # o Prever o dia a dia começa ligado, sem o ajuste
    turns_on.update({"Conta de luz": energy._energy_read().get("ligado") is True, "Cotações da B3": bool(quotes._brapi_read().get("token")), "Cota dos fundos": fund_quotas.is_on()})
    return json.dumps(turns_on, ensure_ascii=False, separators=(",", ":"))


def correria_state(d):
    return correria_is_enabled(d), correria_chat(d), work_hours.hours_in_new(d), tuple(sorted(features(d).items()))


def was_published(d):
    """O que vai no integracao.json e no correria.json, para saber, depois de gravar, se eles mudam."""
    return is_integration_enabled(d), (depreciation(d), calc.warranty_cards(d)), correria_state(d)


def published_before(d):
    """O publicado de antes de trocar os dados; None com os que não abriram (não se sabe: publica de novo)."""
    return None if store._BAD_FILE["erro"] else was_published(d)


def publish_if_changed(before, d):
    """Depois de gravar (o Salvar da tela, o Importar, o Restaurar): o integracao.json e o correria.json de novo, se o que
     vai neles mudou."""
    now = was_published(d)
    before = before or (None, None, None)
    if now[:2] != before[:2]:
        publish_integration(d)
    if now[2] != before[2]:
        publish_to_correria(d)


# O Adicionar do CorrerIA abre a janela de cadastro daqui num quadro, em <tela>/?novo=<tipo>&janela=1. tela: o endereço da tela no
# navegador, dentro do Home Assistant (/api/hassio_ingress/<token>), do cabeçalho X-Ingress-Path de cada pedido da tela; guardado em
# /data/tela.txt (600) para depois de reiniciar, e o correria.json é gravado de novo quando muda. Sem saber ainda (o app não foi aberto
# desde que instalou), o correria.json vai sem ela.
SCREEN_PATH = os.path.join(settings.DATA_DIR, "tela.txt")
RE_INGRESS = re.compile(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}")
# O que dá para criar pela janela de cadastro ({tipo, nome, ic}), na ordem do +; nenhum depende de uma opção. Os tipos são os do NOVOS da
# tela (o tests/test_new_correria.py confere).
NEW_ONES = [{"tipo": "despesa", "nome": "Despesa", "ic": "receipt"}, {"tipo": "receita", "nome": "Recebimento", "ic": "banknote"},
         {"tipo": "aporte", "nome": "Aporte", "ic": "piggy-bank"}, {"tipo": "investimento", "nome": "Investimento", "ic": "trending-up"},
         {"tipo": "fixo", "nome": "Fixo", "ic": "repeat"}, {"tipo": "banco", "nome": "Banco", "ic": "landmark"},
         {"tipo": "beneficio", "nome": "Benefício", "ic": "gift"}, {"tipo": "oportunidade", "nome": "Oportunidade", "ic": "target"},
         # A Nova categoria (de gasto)
         {"tipo": "categoria", "nome": "Categoria", "ic": "tag"}]
NEW_HOURS = {"tipo": "horas", "nome": "Horas trabalhadas", "ic": "clock"}  # Só com o Salário por hora ligado


def _screen_read():
    try:
        with open(SCREEN_PATH, encoding="utf-8") as f:
            t = f.read().strip()
    except OSError:
        return ""
    return t if RE_INGRESS.fullmatch(t) else ""


SCREEN = {"v": _screen_read()}


def note_screen(header_map):
    """Um pedido da tela pelo ingress diz o endereço dela no navegador. Mudou: guarda e grava o correria.json de novo; True quando mudou. O
    Home Assistant 2027.12 manda só o X-Forwarded-Prefix, com o mesmo endereço. Com os dois, vale o X-Ingress-Path: um Home Assistant
    mais velho deixa passar o outro como o navegador mandou."""
    p = (header_map.get("X-Ingress-Path") or header_map.get("X-Forwarded-Prefix") or "").strip().rstrip("/")
    if not RE_INGRESS.fullmatch(p) or p == SCREEN["v"]:
        return False
    SCREEN["v"] = p
    try:
        os.makedirs(settings.DATA_DIR, exist_ok=True)
        tmp = SCREEN_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(p)
        os.chmod(tmp, 0o600)
        os.replace(tmp, SCREEN_PATH)
    except OSError as e:  # só depois de reiniciar ele falta, até a tela ser aberta de novo
        settings.log("Não guardei o endereço da tela:", e)
    try:
        d = store.load()
        if correria_is_enabled(d):
            publish_to_correria(d)
    except Exception as e:  # noqa: BLE001 (o pedido da tela segue)
        settings.log("CorrerIA: não gravei o endereço da tela:", e)
    return True


def publish_to_correria(_d=None):
    """O correria.json com o que está gravado agora (_d, de quem chama, não vale: pode ser de antes)."""
    with store.LOCK:
        d = store.load()
        if not store._BAD_FILE["erro"]:  # Com os dados que não abriram, o arquivo fica como estava
            _publish_correria(d)


def _publish_correria(d):
    extra = {"ferramentas": "/api/integracao/ferramentas", "novos": [dict(n) for n in NEW_ONES] + ([dict(NEW_HOURS)] if work_hours.hours_in_new(d) else [])}
    if SCREEN["v"]:
        extra["tela"] = SCREEN["v"]
    # O preço do kWh da Conta de luz vai no arquivo, e o CorrerIA conta a energia em reais com ele (lá não há mais onde escrever o preço)
    price = energy._kwh_price()
    if price:
        extra["kwh_preco"] = price
    energy._kwh_published["v"] = extra.get("kwh_preco")
    if correria_chat(d):
        extra.update(rota="/api/integracao/conversa", anexos=sorted(reading.ATTACHMENT_EXT), anexos_max=1000)  # Lê todos de uma vez
    extra["recursos"] = features(d)
    CORRERIA.publish(correria_is_enabled(d), extra)
