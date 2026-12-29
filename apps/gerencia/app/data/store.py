"""Os dados da casa no banco: abrir, ler, salvar, as versões anteriores e a volta de um arquivo que não abre."""
from shared import database
import filecmp
import json
from shared import release_notes
import os
import re
import shutil
import threading
import time
from datetime import date, datetime

from services import calc
from data import house
from integrations import sensors
import settings
from shared import safe_files
import contextlib

TRAVA = threading.RLock()
ultima_versao = 0.0
NOVIDADES = release_notes.ler()  # as novidades da versão que está rodando e das cinco anteriores, para o Sobre


# Um banco só, o /data/gerencia.db (database.py). As senhas dos PDFs, as chaves, a ligação com os bancos e o que vem da internet e se refaz sozinho
# continuam em arquivos
DOCS = {
    "dados": {"arquivo": "gerencia.json", "listas": {k: k for k in settings.LISTAS}, "principal": True,
              "nova": lambda d: not any(d.get(k) for k in settings.LISTAS if k != "categorias")},  # as categorias já vêm prontas
    "conversa": {"arquivo": "chat.json", "listas": {"mensagens": "conversa"}},
    "faturas": {"arquivo": "emails.json", "listas": {"itens": "faturas_recebidas"}},
    "achados": {"arquivo": "beneficios_achados.json"},
    "cartoes_uso": {"arquivo": "cartoes_uso.json", "mapas": {"meses": "cartoes_uso"}},
    "uso_ia": {"arquivo": "uso_ia.json", "listas": {"recent": "uso_ia_pedidos"}, "mapas": {"days": "uso_ia_dias"}},
}


def _nome_de(tabela, chave, coluna="$.nome"):
    return f"(SELECT json_extract(x.dados, '{coluna}') FROM {tabela} x WHERE x.id = json_extract({{t}}.dados, '{chave}') LIMIT 1)"


def _colunas(tabela, campos, extra=""):
    return database.colunas(tabela, [(n, c.replace("{t}", tabela)) for n, c in campos], extra)


_CONTA = ("(SELECT json_extract(b.dados, '$.nome') || coalesce(' · ' || nullif(json_extract(c.value, '$.pessoa'), ''), '') FROM bancos b, "
          "json_each(b.dados, '$.contas') c WHERE json_extract(c.value, '$.id') = json_extract({t}.dados, '$.conta') LIMIT 1)")
_CATEGORIA = _nome_de("categorias", "$.categoria")
VISOES = {
    "v_lancamentos": _colunas("lancamentos", [
        ("id", "id"), ("data", "$.data"), ("tipo", "$.tipo"), ("descricao", "$.descricao"), ("valor", "$.valor"), ("categoria", _CATEGORIA),
        ("conta", _CONTA), ("no_cartao", "$.cartao"), ("pago", "$.pago"), ("pago_em", "$.pago_em"), ("mes_do_fixo", "$.competencia"),
        ("fixo", _nome_de("recorrencias", "$.recorrencia", "$.descricao")), ("parcela", "$.parcela"), ("pulado", "$.pulado"), ("observacao", "$.obs")]),
    "v_fixos": _colunas("recorrencias", [
        ("id", "id"), ("descricao", "$.descricao"), ("tipo", "$.tipo"), ("valor", "$.valor"), ("dia", "$.dia"), ("frequencia", "$.freq"), ("inicio", "$.inicio"),
        ("fim", "$.fim"), ("categoria", _CATEGORIA), ("conta", _CONTA), ("no_cartao", "$.cartao"), ("aporte", "$.aporte"), ("observacao", "$.obs")]),
    "v_investimentos": _colunas("investimentos", [
        ("id", "id"), ("nome", "$.nome"), ("tipo", "$.tipo"), ("banco", _nome_de("bancos", "$.banco")), ("de_quem", "$.titular"), ("terceiro", "$.terceiro"),
        ("indexador", "$.indexador"), ("taxa", "$.taxa"), ("valor", "$.valor"), ("data_do_valor", "$.data_valor"), ("liquidez", "$.liquidez"),
        ("vencimento", "$.vencimento"), ("codigo_na_bolsa", "$.ticker"), ("cnpj_do_fundo", "$.cnpj"), ("quantidade", "$.qtd"),
        ("aplicado_em", "$.aplicado_em"), ("imposto_informado", "$.aliquota"), ("observacao", "$.obs")]),
    "v_contas": "SELECT json_extract(c.value, '$.id') AS id, json_extract(b.dados, '$.nome') AS banco, json_extract(c.value, '$.pessoa') AS pessoa, "
                "json_extract(c.value, '$.cartao') AS tem_cartao, json_extract(c.value, '$.limite') AS limite, json_extract(c.value, '$.fechamento') AS fecha_dia, "
                "json_extract(c.value, '$.vencimento') AS vence_dia FROM bancos b, json_each(b.dados, '$.contas') c ORDER BY b.ordem, c.key",
    "v_categorias": database.colunas("categorias", [("id", "id"), ("nome", "$.nome"), ("tipo", "$.tipo"), ("limite_por_mes", "$.limite"), ("cor", "$.cor")]),
    "v_patrimonio": database.colunas("historico", [("dia", "$.d"), ("total", "$.total"), ("meu", "$.meu"), ("de_terceiros", "$.terceiros")]),
    "v_horas": database.colunas("horas", [("id", "id"), ("data", "$.data"), ("horas", "$.horas"), ("inicio", "$.ini"), ("fim", "$.fim"), ("pausa_min", "$.pausa"), ("observacao", "$.obs")]),
    "v_beneficios": database.colunas("beneficios", [
        ("id", "id"), ("nome", "$.nome"), ("tipo", "$.tipo"), ("total", "$.total"), ("moeda", "$.moeda"), ("renova", "$.renova"), ("condicao", "$.condicao"), ("site", "$.site")]),
    "v_cofrinhos": "SELECT json_extract(k.dados, '$.nome') AS cofrinho, json_extract(m.value, '$.data') AS data, json_extract(m.value, '$.nome') AS nome, "
                   "json_extract(m.value, '$.valor') AS valor FROM cofrinhos k, json_each(k.dados, '$.mov') m ORDER BY k.ordem, m.key",
    "v_financiamentos": database.colunas("financiamentos", [
        ("id", "id"), ("nome", "$.nome"), ("tipo", "$.tipo"), ("valor", "$.valor"), ("juros", "$.juros"), ("juros_por", "$.juros_em"), ("vezes", "$.vezes"),
        ("primeira_parcela", "$.primeira")]),
    "v_uso_ia": database.colunas("uso_ia_dias", [("dia", "id"), ("pedidos", "$.calls"), ("tokens", "$.tokens"), ("segundos", "$.seconds"), ("erros", "$.errors"),
                                              ("sem_limite", "$.quota"), ("custo_dolar", "$.custo_usd")]),
}


def _ficou_de_fora(texto):
    """O banco e um gerencia.json de uma versão antiga, os dois com dados: o que não vale mais vai para as Versões anteriores."""
    os.makedirs(settings.VERSOES, exist_ok=True)
    safe_files.gravar(os.path.join(settings.VERSOES, f"gerencia-{datetime.now().strftime('%Y%m%d-%H%M%S')}-ficou-de-fora.json"), texto, 0o600)


BANCO = database.Banco(settings.DATA_DIR, "gerencia", DOCS, VISOES, settings.VERSAO, settings.log, _ficou_de_fora)


# Os dados que existem e não abrem (o cartão com defeito, a luz que caiu). A cópia deles fica ao lado (gerencia.db.ruim-<quando>, que nada
# apaga), a versão anterior mais nova que abre vira os dados de agora, e o VOLTOU_ARQ guarda de quando ela é, para o cartão do Agora, até
# alguém tocar em Entendi. Sem nenhuma que abra, ler dá a casa vazia, nada é gravado por cima até importar, restaurar ou começar do zero, os
# outros apps recebem o erro (e não «nenhuma conta»), e o integracao.json, o correria.json e os sensores ficam como estavam.
VOLTOU_ARQ = os.path.join(settings.DATA_DIR, "voltou.json")
NAO_ABRIU = ("Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup ou importe um arquivo em "
             "Mais › Configurações › Dados.")
NAO_ABRIU_FORA = "Os dados do GerencIA não abriram. No GerencIA, restaure um backup em Mais › Configurações › Dados."


class ErroDados(ValueError):
    """O banco existe, não abriu e nenhuma versão anterior abre: nada é gravado por cima dele."""
    codigo = "nao_abriu"

    def __init__(self, msg=NAO_ABRIU):
        super().__init__(msg)


# a última leitura dos dados: o erro, quando ele existe e não abriu (None: abriu, voltou à versão de antes ou não existe),
# o arquivo ruim que já tem a cópia ao lado e o que já foi procurado nas versões (cada um pela data e pelo tamanho)
_ARQ_RUIM = {"erro": None, "copia": None, "procurado": None}
# O que está pago nos dados (o calc.pagos_de), da última leitura ou gravação: quem grava leu antes, com a TRAVA, e o calc.carimbar_pagos vê aqui o
# que mudou
_ARQ_PAGOS = {}


def _lembrar_pagos(d):
    _ARQ_PAGOS.clear()
    _ARQ_PAGOS.update(calc.pagos_de(d))


def _arquivo_ruim(e):
    """O banco existe e não abriu: anota, para ninguém gravar a casa vazia por cima dele, e guarda uma cópia ao lado,
    uma vez para cada arquivo ruim (também depois de reiniciar). Devolve se a cópia está lá."""
    _ARQ_RUIM["erro"] = str(e) or type(e).__name__
    try:
        arq = BANCO.caminho()  # o gerencia.db; o gerencia.json, enquanto ele não passou para o banco
        st = os.stat(arq)
        marca = (st.st_mtime_ns, st.st_size)
        if _ARQ_RUIM["copia"] != marca:
            pasta, comeco = os.path.dirname(arq) or ".", os.path.basename(arq) + ".ruim-"
            if not any(filecmp.cmp(os.path.join(pasta, f), arq, shallow=False) for f in os.listdir(pasta) if f.startswith(comeco)):
                destino = f"{arq}.ruim-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
                shutil.copy2(arq, destino)
                settings.log("Erro lendo dados:", e, "· a cópia ficou em", destino)
            _ARQ_RUIM["copia"] = marca
        return True
    except OSError as e2:
        settings.log("Erro lendo dados:", e, "· sem a cópia:", e2)
        return False


def _abrir_versao(caminho):
    """Uma versão anterior, como está gravada. ValueError: cortada, vazia ou de outra coisa."""
    bruto = safe_files.ler_json(caminho)
    if not isinstance(bruto, dict):
        raise ValueError("o arquivo não tem os dados do GerencIA")
    return bruto


def _voltar_versao():
    """Com os dados que não abrem: o que há de mais novo que abre, uma versão anterior ou a cópia do dia do banco, já gravado no lugar
    deles; ou None. A revisão nova usa os segundos de agora, para ser maior que a de qualquer página aberta: a dos dados ruins não se
    sabe."""
    st = os.stat(BANCO.caminho())
    marca = (st.st_mtime_ns, st.st_size)
    if _ARQ_RUIM["procurado"] == marca:
        return None
    for em, nome in BANCO.ordem_da_volta([(v["quando"], v["nome"], v["motivo"] == "ficou-de-fora") for v in listar_versoes()]):
        try:
            bruto = _abrir_versao(os.path.join(settings.VERSOES, nome)) if nome else BANCO.da_copia("dados")
            if not isinstance(bruto.get("investimentos"), list):
                continue
            bruto["rev"] = int(time.time())
            BANCO.repor("dados", bruto)
            safe_files.gravar(VOLTOU_ARQ, json.dumps({"em": em, "versao": nome or ""}))
        except (OSError, ValueError) as e:
            settings.log("Não consegui voltar à", nome or "cópia do dia", e)
            continue
        settings.log("Os dados voltaram à", nome or "cópia do dia,", em)
        return bruto
    _ARQ_RUIM["procurado"] = marca
    settings.log("Nenhuma versão anterior abre: nada é gravado por cima até importar, restaurar ou começar do zero")
    return None


def dados_aviso():
    """O que a tela conta dos dados que não abriram, no alto do Agora: {nao_abriu}, {voltou: de quando é a versão} ou {}. O sem_banco é
    da aba Dados."""
    if _ARQ_RUIM["erro"]:
        return {"nao_abriu": True}
    sem = {"sem_banco": True} if BANCO.falhou else {}  # Não passaram para o banco: seguem nos arquivos de antes
    try:
        v = safe_files.ler_json(VOLTOU_ARQ)
    except (OSError, ValueError):
        return sem
    return dict(sem, voltou=str(v["em"])) if isinstance(v, dict) and v.get("em") else sem


def com_aviso(d):
    """Os dados como vão para a tela, com o aviso do arquivo que não abriu."""
    return dict(d, dados=dados_aviso())


def esquecer_volta():
    """O Entendi do cartão, ou os dados que vieram de outro lugar (importar, restaurar, começar do zero)."""
    safe_files.apagar(VOLTOU_ARQ)


def ler_certo():
    """Os dados, ou o ErroDados quando eles não abriram: para quem guardaria ou contaria a casa vazia no lugar da de verdade (o
    Exportar, o Criar backup, a Conversa, os outros apps)."""
    with TRAVA:
        d = ler()
        if _ARQ_RUIM["erro"]:
            raise ErroDados()
        return d


def abrir_banco():
    """Ao ligar: na primeira vez, os arquivos de antes passam para o banco. Depois, a conferência: com um pedaço estragado que ainda deixa
    ler os dados, o banco é refeito com eles."""
    with TRAVA:
        ler()
        try:
            ruim = BANCO.conferir()
        except OSError as e:  # não deu para olhar agora
            settings.log("Banco: sem a conferência:", e)
            return
        if not ruim or _ARQ_RUIM["erro"]:
            return None
        bruto = BANCO.ler("dados")
        if _arquivo_ruim(ruim):
            BANCO.repor("dados", bruto)
            settings.log("Banco: refeito,", ruim)
        _ARQ_RUIM["erro"] = None
    return None


def ler():
    with TRAVA:
        try:
            bruto = BANCO.ler("dados")
        except FileNotFoundError:
            _ARQ_RUIM["erro"] = None
            _ARQ_PAGOS.clear()
            return house.casa_nova()
        except OSError as e:  # o cartão não leu desta vez: não é um arquivo estragado
            _arquivo_ruim(e)
            return house.vazio()
        except ValueError as e:
            bruto = _voltar_versao() if _arquivo_ruim(e) else None
            if bruto is None:
                return house.vazio()
        _ARQ_RUIM["erro"] = None
        d = house.normalizar(bruto)
        calc.faturas_antigas(d)
        _lembrar_pagos(d)
        return d


def guardar_versao(motivo="auto", forcar=False):
    """Copia os dados de agora, em JSON, para /data/versoes (no máximo a cada 10 min, salvo se forçado). As automáticas e as de antes de uma
    mudança contam à parte, MAX_VERSOES de cada: uma automática nunca tira a de antes de uma mudança. O que não abre não vira versão: já
    tem a cópia ao lado, e tiraria uma boa."""
    global ultima_versao
    if _ARQ_RUIM["erro"] or not BANCO.existe("dados"):
        return None
    if not forcar and time.time() - ultima_versao < settings.INTERVALO_VERSAO:
        return None
    os.makedirs(settings.VERSOES, exist_ok=True)
    nome = f"gerencia-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{motivo}.json"
    try:
        safe_files.gravar(os.path.join(settings.VERSOES, nome), BANCO.texto("dados"), 0o600)
    except ValueError:  # o que não abre não vira versão
        return None
    ultima_versao = time.time()
    auto = motivo == "auto"
    guardadas = sorted(f for f in os.listdir(settings.VERSOES) if f.endswith(".json") and f.endswith("-auto.json") == auto)
    for velho in guardadas[:-settings.MAX_VERSOES]:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(settings.VERSOES, velho))
    return nome


def registrar_historico(d, hoje=None):
    hoje = hoje or date.today()
    t = calc.totais(d, hoje)
    ponto = {"d": hoje.isoformat(), "total": t["total"], "meu": t["meu"], "terceiros": t["terceiros"]}
    hist = [h for h in d.get("historico", []) if h.get("d") != ponto["d"]]
    if d.get("investimentos") or hist:
        hist.append(ponto)
    hist.sort(key=lambda h: h.get("d", ""))
    d["historico"] = hist[-3650:]


def salvar(d, versao=True, motivo="auto", por_cima=False):
    """Grava os dados. O banco existe e não abriu na última leitura (ler deu a casa vazia): recusa, para não pôr
    a casa vazia por cima; por_cima: o Importar e o Restaurar, que trazem os dados de outro lugar (o ruim tem a cópia)."""
    with TRAVA:
        if _ARQ_RUIM["erro"] and not por_cima and BANCO.existe("dados"):
            raise ErroDados()
        os.makedirs(settings.DATA_DIR, exist_ok=True)
        if versao:
            guardar_versao(motivo)
        registrar_historico(d)
        if por_cima:
            calc.faturas_antigas(d)
        else:
            calc.carimbar_pagos(d, _ARQ_PAGOS)
        if _ARQ_RUIM["erro"]:
            BANCO.repor("dados", d)
        else:
            BANCO.gravar("dados", d)
        _ARQ_RUIM["erro"] = None
        if por_cima:
            esquecer_volta()
        _lembrar_pagos(d)
    sensors.publicar_sensores_async(d)
    return d


def listar_versoes():
    if not os.path.isdir(settings.VERSOES):
        return []
    saida = []
    for nome in sorted(os.listdir(settings.VERSOES), reverse=True):
        if not nome.endswith(".json"):
            continue
        m = re.match(r"gerencia-(\d{8})-(\d{6})-?(.*)\.json", nome)
        caminho = os.path.join(settings.VERSOES, nome)
        try:
            with open(caminho, encoding="utf-8") as f:
                d = house.normalizar(json.load(f))
            t = calc.totais(d)
        except (OSError, ValueError):
            continue
        quando = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").isoformat() if m else None
        saida.append({"nome": nome, "quando": quando, "motivo": (m.group(3) if m else "") or "auto",
                      "lancamentos": sum(1 for x in d["lancamentos"] if not x.get("pulado")),
                      "investimentos": t["quantidade"], "total": t["total"]})
    return saida
