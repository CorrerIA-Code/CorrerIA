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

LOCK = threading.RLock()
last_version = 0.0
NEWS_ITEMS = release_notes.read()  # as novidades da versão que está rodando e das cinco anteriores, para o Sobre


# Um banco só, o /data/gerencia.db (database.py). As senhas dos PDFs, as chaves, a ligação com os bancos e o que vem da internet e se refaz sozinho
# continuam em arquivos
DOCS = {
    "dados": {"arquivo": "gerencia.json", "listas": {k: k for k in settings.ALL_LISTS}, "principal": True,
              "nova": lambda d: not any(d.get(k) for k in settings.ALL_LISTS if k != "categorias")},  # as categorias já vêm prontas
    "conversa": {"arquivo": "chat.json", "listas": {"mensagens": "conversa"}},
    "faturas": {"arquivo": "emails.json", "listas": {"itens": "faturas_recebidas"}},
    "achados": {"arquivo": "beneficios_achados.json"},
    "cartoes_uso": {"arquivo": "cartoes_uso.json", "mapas": {"meses": "cartoes_uso"}},
    "uso_ia": {"arquivo": "uso_ia.json", "listas": {"recent": "uso_ia_pedidos"}, "mapas": {"days": "uso_ia_dias"}},
}


def _name_of(table, key, column="$.nome"):
    return f"(SELECT json_extract(x.dados, '{column}') FROM {table} x WHERE x.id = json_extract({{t}}.dados, '{key}') LIMIT 1)"


def _columns(table, fields, extra=""):
    return database.columns(table, [(n, c.replace("{t}", table)) for n, c in fields], extra)


_ACCOUNT = ("(SELECT json_extract(b.dados, '$.nome') || coalesce(' · ' || nullif(json_extract(c.value, '$.pessoa'), ''), '') FROM bancos b, "
          "json_each(b.dados, '$.contas') c WHERE json_extract(c.value, '$.id') = json_extract({t}.dados, '$.conta') LIMIT 1)")
_CATEGORY = _name_of("categorias", "$.categoria")
VIEW_MODES = {
    "v_lancamentos": _columns("lancamentos", [
        ("id", "id"), ("data", "$.data"), ("tipo", "$.tipo"), ("descricao", "$.descricao"), ("valor", "$.valor"), ("categoria", _CATEGORY),
        ("conta", _ACCOUNT), ("no_cartao", "$.cartao"), ("pago", "$.pago"), ("pago_em", "$.pago_em"), ("mes_do_fixo", "$.competencia"),
        ("fixo", _name_of("recorrencias", "$.recorrencia", "$.descricao")), ("parcela", "$.parcela"), ("pulado", "$.pulado"), ("observacao", "$.obs")]),
    "v_fixos": _columns("recorrencias", [
        ("id", "id"), ("descricao", "$.descricao"), ("tipo", "$.tipo"), ("valor", "$.valor"), ("dia", "$.dia"), ("frequencia", "$.freq"), ("inicio", "$.inicio"),
        ("fim", "$.fim"), ("categoria", _CATEGORY), ("conta", _ACCOUNT), ("no_cartao", "$.cartao"), ("aporte", "$.aporte"), ("observacao", "$.obs")]),
    "v_investimentos": _columns("investimentos", [
        ("id", "id"), ("nome", "$.nome"), ("tipo", "$.tipo"), ("banco", _name_of("bancos", "$.banco")), ("de_quem", "$.titular"), ("terceiro", "$.terceiro"),
        ("indexador", "$.indexador"), ("taxa", "$.taxa"), ("valor", "$.valor"), ("data_do_valor", "$.data_valor"), ("liquidez", "$.liquidez"),
        ("vencimento", "$.vencimento"), ("codigo_na_bolsa", "$.ticker"), ("cnpj_do_fundo", "$.cnpj"), ("quantidade", "$.qtd"),
        ("aplicado_em", "$.aplicado_em"), ("imposto_informado", "$.aliquota"), ("observacao", "$.obs")]),
    "v_contas": "SELECT json_extract(c.value, '$.id') AS id, json_extract(b.dados, '$.nome') AS banco, json_extract(c.value, '$.pessoa') AS pessoa, "
                "json_extract(c.value, '$.cartao') AS tem_cartao, json_extract(c.value, '$.limite') AS limite, json_extract(c.value, '$.fechamento') AS fecha_dia, "
                "json_extract(c.value, '$.vencimento') AS vence_dia FROM bancos b, json_each(b.dados, '$.contas') c ORDER BY b.ordem, c.key",
    "v_categorias": database.columns("categorias", [("id", "id"), ("nome", "$.nome"), ("tipo", "$.tipo"), ("limite_por_mes", "$.limite"), ("cor", "$.cor")]),
    "v_patrimonio": database.columns("historico", [("dia", "$.d"), ("total", "$.total"), ("meu", "$.meu"), ("de_terceiros", "$.terceiros")]),
    "v_horas": database.columns("horas", [("id", "id"), ("data", "$.data"), ("horas", "$.horas"), ("inicio", "$.ini"), ("fim", "$.fim"), ("pausa_min", "$.pausa"), ("observacao", "$.obs")]),
    "v_beneficios": database.columns("beneficios", [
        ("id", "id"), ("nome", "$.nome"), ("tipo", "$.tipo"), ("total", "$.total"), ("moeda", "$.moeda"), ("renova", "$.renova"), ("condicao", "$.condicao"), ("site", "$.site")]),
    "v_cofrinhos": "SELECT json_extract(k.dados, '$.nome') AS cofrinho, json_extract(m.value, '$.data') AS data, json_extract(m.value, '$.nome') AS nome, "
                   "json_extract(m.value, '$.valor') AS valor FROM cofrinhos k, json_each(k.dados, '$.mov') m ORDER BY k.ordem, m.key",
    "v_financiamentos": database.columns("financiamentos", [
        ("id", "id"), ("nome", "$.nome"), ("tipo", "$.tipo"), ("valor", "$.valor"), ("juros", "$.juros"), ("juros_por", "$.juros_em"), ("vezes", "$.vezes"),
        ("primeira_parcela", "$.primeira")]),
    "v_uso_ia": database.columns("uso_ia_dias", [("dia", "id"), ("pedidos", "$.calls"), ("tokens", "$.tokens"), ("segundos", "$.seconds"), ("erros", "$.errors"),
                                              ("sem_limite", "$.quota"), ("custo_dolar", "$.custo_usd")]),
}


def _left_out(text):
    """O banco e um gerencia.json de uma versão antiga, os dois com dados: o que não vale mais vai para as Versões anteriores."""
    os.makedirs(settings.VERSIONS, exist_ok=True)
    safe_files.write(os.path.join(settings.VERSIONS, f"gerencia-{datetime.now().strftime('%Y%m%d-%H%M%S')}-ficou-de-fora.json"), text, 0o600)


DATABASE = database.Database(settings.DATA_DIR, "gerencia", DOCS, VIEW_MODES, settings.VERSION, settings.log, _left_out)


# Os dados que existem e não abrem (o cartão com defeito, a luz que caiu). A cópia deles fica ao lado (gerencia.db.ruim-<quando>, que nada
# apaga), a versão anterior mais nova que abre vira os dados de agora, e o CAME_BACK_PATH guarda de quando ela é, para o cartão do Agora, até
# alguém tocar em Entendi. Sem nenhuma que abra, ler dá a casa vazia, nada é gravado por cima até importar, restaurar ou começar do zero, os
# outros apps recebem o erro (e não «nenhuma conta»), e o integracao.json, o correria.json e os sensores ficam como estavam.
CAME_BACK_PATH = os.path.join(settings.DATA_DIR, "voltou.json")
DID_NOT_OPEN = ("Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup ou importe um arquivo em "
             "Mais › Configurações › Dados.")
DID_NOT_OPEN_OUTSIDE = "Os dados do GerencIA não abriram. No GerencIA, restaure um backup em Mais › Configurações › Dados."


class DataError(ValueError):
    """O banco existe, não abriu e nenhuma versão anterior abre: nada é gravado por cima dele."""
    code = "nao_abriu"

    def __init__(self, msg=DID_NOT_OPEN):
        super().__init__(msg)


# a última leitura dos dados: o erro, quando ele existe e não abriu (None: abriu, voltou à versão de antes ou não existe),
# o arquivo ruim que já tem a cópia ao lado e o que já foi procurado nas versões (cada um pela data e pelo tamanho)
_BAD_FILE = {"erro": None, "copia": None, "procurado": None}
# O que está pago nos dados (o calc.pagos_de), da última leitura ou gravação: quem grava leu antes, com a TRAVA, e o calc.carimbar_pagos vê aqui o
# que mudou
_PAID_FILE = {}


# O arquivo do banco como estava na última leitura boa (o nome, a data e o tamanho) e a revisão que veio nela
_READ_FILE = {"brand": None, "rev": 0}


def _remember_paid(d):
    _PAID_FILE.clear()
    _PAID_FILE.update(calc.paid_for(d))


def _bad_file(e):
    """O banco existe e não abriu: anota, para ninguém gravar a casa vazia por cima dele, e guarda uma cópia ao lado,
    uma vez para cada arquivo ruim (também depois de reiniciar). Devolve se a cópia está lá."""
    _BAD_FILE["erro"] = str(e) or type(e).__name__
    try:
        file = DATABASE.full_path()  # o gerencia.db; o gerencia.json, enquanto ele não passou para o banco
        st = os.stat(file)
        brand = (st.st_mtime_ns, st.st_size)
        if _BAD_FILE["copia"] != brand:
            folder, beginning = os.path.dirname(file) or ".", os.path.basename(file) + ".ruim-"
            if not any(filecmp.cmp(os.path.join(folder, f), file, shallow=False) for f in os.listdir(folder) if f.startswith(beginning)):
                destination = f"{file}.ruim-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
                shutil.copy2(file, destination)
                settings.log("Erro lendo dados:", e, "· a cópia ficou em", destination)
            _BAD_FILE["copia"] = brand
        return True
    except OSError as e2:
        settings.log("Erro lendo dados:", e, "· sem a cópia:", e2)
        return False


def _open_version(full_path):
    """Uma versão anterior, como está gravada. ValueError: cortada, vazia ou de outra coisa."""
    raw = safe_files.read_json(full_path)
    if not isinstance(raw, dict):
        raise ValueError("o arquivo não tem os dados do GerencIA")
    return raw


def _rollback_version():
    """Com os dados que não abrem: o que há de mais novo que abre, uma versão anterior ou a cópia do dia do banco, já gravado no lugar
    deles; ou None. A revisão nova usa os segundos de agora, para ser maior que a de qualquer página aberta: a dos dados ruins não se
    sabe."""
    st = os.stat(DATABASE.full_path())
    brand = (st.st_mtime_ns, st.st_size)
    if _BAD_FILE["procurado"] == brand:
        return None
    for at, name in DATABASE.return_order([(v["quando"], v["nome"], v["motivo"] == "ficou-de-fora") for v in list_versions()]):
        try:
            raw = _open_version(os.path.join(settings.VERSIONS, name)) if name else DATABASE.from_backup("dados")
            if not isinstance(raw.get("investimentos"), list):
                continue
            raw["rev"] = int(time.time())
            DATABASE.restock("dados", raw)
            safe_files.write(CAME_BACK_PATH, json.dumps({"em": at, "versao": name or ""}))
        except (OSError, ValueError) as e:
            settings.log("Não consegui voltar à", name or "cópia do dia", e)
            continue
        settings.log("Os dados voltaram à", name or "cópia do dia,", at)
        return raw
    _BAD_FILE["procurado"] = brand
    settings.log("Nenhuma versão anterior abre: nada é gravado por cima até importar, restaurar ou começar do zero")
    return None


def notice_data():
    """O que a tela conta dos dados que não abriram, no alto do Agora: {nao_abriu}, {voltou: de quando é a versão} ou {}. O sem_banco é
    da aba Dados."""
    if _BAD_FILE["erro"]:
        return {"nao_abriu": True}
    without = {"sem_banco": True} if DATABASE.failed else {}  # Não passaram para o banco: seguem nos arquivos de antes
    try:
        v = safe_files.read_json(CAME_BACK_PATH)
    except (OSError, ValueError):
        return without
    return dict(without, voltou=str(v["em"])) if isinstance(v, dict) and v.get("em") else without


def with_notice(d):
    """Os dados como vão para a tela, com o aviso do arquivo que não abriu."""
    return dict(d, dados=notice_data())


def forget_return():
    """O Entendi do cartão, ou os dados que vieram de outro lugar (importar, restaurar, começar do zero)."""
    safe_files.delete(CAME_BACK_PATH)


def read_correctly():
    """Os dados, ou o DataError quando eles não abriram: para quem guardaria ou contaria a casa vazia no lugar da de verdade (o
    Exportar, o Criar backup, a Conversa, os outros apps)."""
    with LOCK:
        d = load()
        if _BAD_FILE["erro"]:
            raise DataError()
        return d


def open_database():
    """Ao ligar: na primeira vez, os arquivos de antes passam para o banco. Depois, a conferência: com um pedaço estragado que ainda deixa
    ler os dados, o banco é refeito com eles."""
    with LOCK:
        load()
        try:
            bad = DATABASE.check()
        except OSError as e:  # não deu para olhar agora
            settings.log("Banco: sem a conferência:", e)
            return
        if not bad or _BAD_FILE["erro"]:
            return None
        raw = DATABASE.read("dados")
        if _bad_file(bad):
            DATABASE.restock("dados", raw)
            settings.log("Banco: refeito,", bad)
        _BAD_FILE["erro"] = None
    return None


def _file_brand():
    try:
        file = DATABASE.full_path()
        st = os.stat(file)
    except OSError:
        return None
    return file, st.st_ino, st.st_mtime_ns, st.st_size


def revision():
    """A revisão de agora, que a tela aberta pergunta a cada 20 s. O banco que não mudou desde a última leitura não é lido de novo; o que mudou é lido
    inteiro, e é assim que a tela fica sabendo que ele não abriu."""
    with LOCK:
        brand = _file_brand()
        if brand and brand == _READ_FILE["brand"] and not _BAD_FILE["erro"]:
            return _READ_FILE["rev"]
        return load()["rev"]


def load():
    with LOCK:
        brand = _file_brand()  # antes de ler: o que mudar no meio é lido de novo
        _READ_FILE["brand"] = None
        try:
            raw = DATABASE.read("dados")
        except FileNotFoundError:
            _BAD_FILE["erro"] = None
            _PAID_FILE.clear()
            return house.new_home()
        except OSError as e:  # o cartão não leu desta vez: não é um arquivo estragado
            _bad_file(e)
            return house.empty()
        except ValueError as e:
            raw = _rollback_version() if _bad_file(e) else None
            if raw is None:
                return house.empty()
        _BAD_FILE["erro"] = None
        d = house.normalize(raw)
        calc.old_statements(d)
        _remember_paid(d)
        _READ_FILE.update(brand=brand, rev=d["rev"])
        return d


def store_version(reason="auto", force=False):
    """Copia os dados de agora, em JSON, para /data/versoes (no máximo a cada 10 min, salvo se forçado). As automáticas e as de antes de uma
    mudança contam à parte, MAX_VERSIONS de cada: uma automática nunca tira a de antes de uma mudança. O que não abre não vira versão: já
    tem a cópia ao lado, e tiraria uma boa."""
    global last_version
    if _BAD_FILE["erro"] or not DATABASE.exists("dados"):
        return None
    if not force and time.time() - last_version < settings.VERSION_INTERVAL:
        return None
    os.makedirs(settings.VERSIONS, exist_ok=True)
    name = f"gerencia-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{reason}.json"
    try:
        safe_files.write(os.path.join(settings.VERSIONS, name), DATABASE.text("dados"), 0o600)
    except ValueError:  # o que não abre não vira versão
        return None
    last_version = time.time()
    auto = reason == "auto"
    # A de agora é a mais nova. As que têm a data depois dela são de quando o relógio estava adiantado: são as primeiras a sair
    stamp = len("gerencia-20261230-120000")
    stored_list = sorted((f for f in os.listdir(settings.VERSIONS) if f.endswith(".json") and f.endswith("-auto.json") == auto), key=lambda f: (f[:stamp] <= name[:stamp], f == name, f))
    for stale in stored_list[:-settings.MAX_VERSIONS]:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(settings.VERSIONS, stale))
    return name


def record_history(d, today=None):
    today = today or date.today()
    t = calc.totals_list(d, today)
    point = {"d": today.isoformat(), "total": t["total"], "meu": t["meu"], "terceiros": t["terceiros"]}
    hist = [h for h in d.get("historico", []) if h.get("d") != point["d"]]
    if d.get("investimentos") or hist:
        hist.append(point)
    hist.sort(key=lambda h: h.get("d", ""))
    d["historico"] = hist[-3650:]


def save(d, version=True, reason="auto", on_top=False):
    """Grava os dados. O banco existe e não abriu na última leitura (ler deu a casa vazia): recusa, para não pôr
    a casa vazia por cima; on_top: o Importar e o Restaurar, que trazem os dados de outro lugar (o ruim tem a cópia)."""
    with LOCK:
        if _BAD_FILE["erro"] and not on_top and DATABASE.exists("dados"):
            raise DataError()
        os.makedirs(settings.DATA_DIR, exist_ok=True)
        if version:
            store_version(reason)
        record_history(d)
        if on_top:
            calc.old_statements(d)
        else:
            calc.stamp_paid(d, _PAID_FILE)
        _READ_FILE["brand"] = None  # duas gravações seguidas podem ficar com a mesma data e o mesmo tamanho
        if _BAD_FILE["erro"]:
            DATABASE.restock("dados", d)
        else:
            DATABASE.write("dados", d)
        _BAD_FILE["erro"] = None
        if on_top:
            forget_return()
        _remember_paid(d)
    sensors.publish_sensors_async(d)
    return d


def list_versions():
    if not os.path.isdir(settings.VERSIONS):
        return []
    exit_ = []
    for name in sorted(os.listdir(settings.VERSIONS), reverse=True):
        if not name.endswith(".json"):
            continue
        m = re.match(r"gerencia-(\d{8})-(\d{6})-?(.*)\.json", name)
        full_path = os.path.join(settings.VERSIONS, name)
        try:
            with open(full_path, encoding="utf-8") as f:
                d = house.normalize(json.load(f))
            t = calc.totals_list(d)
        except (OSError, ValueError):
            continue
        when = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").isoformat() if m else None
        exit_.append({"nome": name, "quando": when, "motivo": (m.group(3) if m else "") or "auto",
                      "lancamentos": sum(1 for x in d["lancamentos"] if not x.get("pulado")),
                      "investimentos": t["quantidade"], "total": t["total"]})
    return exit_
