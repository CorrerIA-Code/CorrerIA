"""Os dados da casa no banco: abrir, ler, salvar, as versões anteriores."""
import json
import os
import re
import shutil
import time
from datetime import datetime
from types import MappingProxyType

from shared import database
from shared import kept_copies
from services import title_rules as R
from data import progress
from integrations import sensors
import settings
from shared import safe_files
import contextlib

# ---------------------------------------------------------------- os dados

# Um banco só, o /data/odisseia.db (database.py). As chaves, as contas das lojas e o que vem da internet e se refaz sozinho continuam em arquivos
DOCS = {
    "dados": {"arquivo": "odisseia.json", "listas": {"titulos": "titulos"}, "mapas": {"categorias": "categorias"}, "principal": True,
              "nova": lambda d: not d.get("titulos")},  # as categorias já vêm prontas
    "andamento": {"arquivo": "andamento.json", "mapas": {"dias": "andamento"}},
    "conversa": {"arquivo": "conversa.json", "listas": {"mensagens": "conversa"}},
    "biblioteca": {"arquivo": "biblioteca.json", "mapas": {"lojas": "lojas_de_jogos"}},
    "uso_ia": {"arquivo": "uso_ia.json", "listas": {"ultimas": "uso_ia_pedidos"}, "mapas": {"dias": "uso_ia_dias"}},
}
_CATEGORY = ("(SELECT json_extract(c.value, '$.nome') FROM categorias k, json_each(k.dados) c "
              "WHERE json_extract(c.value, '$.id') = json_extract(titulos.dados, '$.categoria') LIMIT 1)")
VIEW_MODES = {
    "v_titulos": database.columns("titulos", [
        ("id", "id"), ("tipo", "$.tipo"), ("nome", "$.nome"), ("nome_original", "$.original"), ("ano", "$.ano"), ("situacao", "$.situacao"),
        ("concluido_em", "$.visto_em"), ("quem", "$.quem"), ("categoria", _CATEGORY), ("plataforma", "$.plataforma"), ("generos", "$.generos"),
        ("idade", "$.idade"), ("temporada", "$.temp"), ("episodio", "$.ep"), ("pagina", "$.pagina"), ("paginas", "$.paginas"), ("autores", "$.autores"),
        ("editora", "$.editora"), ("isbn", "$.isbn"), ("duracao_min", "$.duracao"), ("lancamento", "$.data"), ("terminar_ate", "$.terminar"),
        ("notas", "$.notas"), ("sinopse", "$.sinopse"), ("criado_em", "$.criado"), ("mudado_em", "$.atualizado")]),
    "v_categorias": "SELECT json_extract(c.value, '$.id') AS id, k.id AS tipo, json_extract(c.value, '$.nome') AS nome, json_extract(c.value, '$.cor') AS cor "
                    "FROM categorias k, json_each(k.dados) c ORDER BY k.ordem, c.key",
    "v_andamento": "SELECT a.id AS dia, CASE g.key WHEN 'ep' THEN 'episodios' ELSE 'paginas' END AS o_que, x.key AS titulo_id, "
                   "(SELECT json_extract(t.dados, '$.nome') FROM titulos t WHERE t.id = x.key) AS titulo, x.value AS quantos "
                   "FROM andamento a, json_each(a.dados) g, json_each(g.value) x ORDER BY a.id",
    "v_biblioteca": "SELECT l.id AS loja, json_extract(j.value, '$.nome') AS nome, json_extract(j.value, '$.min') AS minutos_jogados, "
                    "json_extract(j.value, '$.ult') AS jogado_em FROM lojas_de_jogos l, json_each(l.dados, '$.jogos') j ORDER BY l.ordem, j.key",
    "v_uso_ia": database.columns("uso_ia_dias", [("dia", "id"), ("pedidos", "$.chamadas"), ("tokens", "$.tokens"), ("segundos", "$.segundos"),
                                              ("erros", "$.erros"), ("sem_limite", "$.cota"), ("custo_dolar", "$.custo_usd")]),
}


def _left_out(text):
    """O banco e um odisseia.json de uma versão antiga, os dois com dados: o que não vale mais vai para as Versões anteriores."""
    safe_files.write(os.path.join(settings.VERSIONS, f"odisseia-{datetime.now().strftime('%Y%m%d-%H%M%S')}-ficou-de-fora.json"), text, 0o600)


DATABASE = database.Database(settings.DATA_DIR, "odisseia", DOCS, VIEW_MODES, settings.VERSION, settings.log, _left_out)


class DataError(ValueError):
    """O banco existe e não abriu: nada é gravado por cima dele."""


class _DidNotOpen(dict):
    """o que o ler devolve quando o banco existe e não abre (um erro do cartão, o arquivo cortado): a casa vazia, que o salvar não grava
     por cima dele. Os dados que vêm de outro lugar (o Importar, o Restaurar) e o
     Começar do zero gravam: a cópia do ruim ficou ao lado."""


DID_NOT_OPEN = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."
CAME_BACK_PATH = os.path.join(settings.DATA_DIR, "voltou.json")  # A versão a que o app voltou sozinho, até alguém tocar em Entendi
_BAD_BACKUP = {"de": None}  # o arquivo ruim que já tem a cópia ao lado: (mtime, tamanho)


def _store_bad(e):
    """Uma cópia do odisseia.db que não abriu, ao lado (odisseia.db.ruim-<quando>), uma vez para cada arquivo ruim.
    Devolve se a cópia está lá."""
    try:
        file = DATABASE.full_path()
        st = os.stat(file)
        if _BAD_BACKUP["de"] != (st.st_mtime, st.st_size):
            destination = f"{file}.ruim-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            shutil.copy2(file, destination)
            _BAD_BACKUP["de"] = (st.st_mtime, st.st_size)
            settings.log("Erro lendo os dados:", e, "· a cópia ficou em", destination)
        return True
    except OSError as e2:
        settings.log("Erro lendo os dados:", e, "· sem a cópia:", e2)
        return False


def _open(file):
    with open(file, encoding="utf-8") as f:
        raw = json.load(f)
    if not isinstance(raw, dict):
        raise ValueError("o arquivo não tem os dados do OdisseIA")
    return R.clear_data(raw)


def _open_data():
    return R.clear_data(DATABASE.read("dados"))


def _go_back(e):
    """Os dados estragaram (o arquivo cortado, vazio, outra coisa). A cópia deles fica ao lado, o que há de mais novo que abre (uma versão
    anterior ou a cópia do dia do banco) vira os dados de agora, e a tela conta a que dia voltou. Sem nada disso (ou sem a cópia do
    ruim), a casa vazia que o salvar não grava por cima."""
    _GLANCE["last"] = (None, None)
    with settings.LOCK:
        try:
            return _open_data()  # outro pedido, ao mesmo tempo, já voltou
        except (OSError, ValueError):
            pass
        if not _store_bad(e):
            return _DidNotOpen(R.clear_data({}))
        for at, name in DATABASE.return_order([(v["em"], v["nome"], "-ficou-de-fora" in v["nome"]) for v in versions()]):
            try:
                d = _open(os.path.join(settings.VERSIONS, name)) if name else R.clear_data(DATABASE.from_backup("dados"))
                DATABASE.restock("dados", d)
                safe_files.write(CAME_BACK_PATH, json.dumps({"em": at}))
            except (OSError, ValueError):
                continue
            settings.log("Dados: de volta à", name or "cópia do dia,", at)
            return d
    return _DidNotOpen(R.clear_data({}))


def open_database():
    """Ao ligar: na primeira vez, os arquivos de antes passam para o banco. Depois, a conferência: com um pedaço estragado que ainda deixa
    ler a lista, o banco é refeito com ela."""
    with settings.LOCK:
        d = read()
        try:
            bad = DATABASE.check()
        except OSError as e:  # não deu para olhar agora
            settings.log("Banco: sem a conferência:", e)
            return
        if bad and not isinstance(d, _DidNotOpen) and _store_bad(bad):
            DATABASE.restock("dados", d)
            settings.log("Banco: refeito,", bad)
    return None


def did_not_open_list(d=None):
    """O arquivo existe e não abre, e nenhuma versão boa: quem pede os números recebe o porquê, e não uma casa vazia. d: a casa que já foi lida."""
    return isinstance(read() if d is None else d, _DidNotOpen)


def went_back_to():
    """Quando era a versão a que o app voltou sozinho, para o aviso do Agora; vazio sem aviso."""
    try:
        with open(CAME_BACK_PATH, encoding="utf-8") as f:
            return str(json.load(f)["em"])
    except (OSError, ValueError, TypeError, KeyError):
        return ""


def forget_return():
    """O Entendi do aviso, ou os dados trocados por outros (Importar, Restaurar, Começar do zero)."""
    with contextlib.suppress(OSError):
        os.remove(CAME_BACK_PATH)


# O que a tela aberta pergunta sem parar, da última leitura boa: (o carimbo do banco, o pedaço da casa que ela usa)
_GLANCE = {"last": (None, None)}


def _locked(v):
    """Uma cópia que ninguém consegue mudar."""
    return MappingProxyType({k: _locked(x) for k, x in v.items()}) if isinstance(v, dict) else tuple(map(_locked, v)) if isinstance(v, list) else v


def glance():
    """A casa de agora só para olhar: a revisão, os ajustes e, de cada título, o id, o tipo e a situação. O /api/rev e o Escolher juntos perguntam a cada
    poucos segundos, e o banco só é lido de novo quando mudou. É a mesma cópia para todos, e por isso não aceita mudança: quem vai gravar usa o read()."""
    stamp, last = DATABASE.stamp(), _GLANCE["last"]  # antes de ler: o que mudar no meio é lido de novo
    if stamp is None or stamp != last[0]:
        d = read()
        seen = _locked({"rev": d["rev"], "ajustes": d["ajustes"], "titulos": [{k: t[k] for k in ("id", "tipo", "situacao")} for t in d["titulos"]]})
        last = _GLANCE["last"] = (None if isinstance(d, _DidNotOpen) else stamp, seen)
    return last[1]


def read():
    try:
        return _open_data()
    except FileNotFoundError:
        # Numa casa nova, o Marcar quem vê começa desligado (como o De quem é do ResolvIA); uma casa que já usava, sem a chave gravada, fica como
        # estava (ligado)
        d = R.clear_data({})
        d["ajustes"]["quem"] = False
        return d
    except OSError as e:  # o cartão não leu desta vez: nada muda no arquivo
        _GLANCE["last"] = (None, None)
        _store_bad(e)
        return _DidNotOpen(R.clear_data({}))
    except ValueError as e:
        return _go_back(e)


# As 3 automáticas e, à parte, as 3 de antes de uma mudança (uma automática nunca tira a de antes)
VERSION_INTERVAL = 600
_auto_version = {"em": 0.0}
REASONS = {"automatica": "automática", "do dia": "automática", "antes de comecar do zero": "antes de começar do zero",
           "antes de apagar tudo": "antes de começar do zero", "antes de trazer o que ja vi": "antes de importar o que já vi",
           "antes de desfazer o que ja vi": "antes de desfazer a importação", "ficou de fora": "de quando o OdisseIA estava numa versão antiga"}


def save_titles(d, advanced=True, on_top=False):
    """Grava com a revisão nova. A cada 10 minutos de uso, a versão de antes vai para as Versões anteriores. andou=False: o que mudou não foi visto
    hoje (o Importar o que já vi põe cada episódio no dia dele). on_top: o que havia não abriu, e a pessoa trouxe outro (Importar, Restaurar) ou
    começou do zero."""
    ha = DATABASE.exists("dados")
    if isinstance(d, _DidNotOpen) and ha:
        raise DataError(DID_NOT_OPEN)
    d["rev"] = d.get("rev", 0) + 1
    if ha and not kept_copies.is_recent(_auto_version["em"], time.time(), VERSION_INTERVAL):
        _auto_version["em"] = time.time()
        store_version("automatica")
    if advanced:
        progress.progress_record(d)  # O que andou vai para o log do andamento (antes de gravar: a lista de antes ainda está no disco)
    if on_top:
        DATABASE.restock("dados", d)
    else:
        DATABASE.write("dados", d)
    sensors.sensors_after(d)
    return d


def _choices():
    """O que a casa escolheu das cópias (quantas, de quando em quando, quanto deixar livre)."""
    return read()["ajustes"]


def versions():
    """As versões anteriores: [{nome, em, tamanho, motivo}], a mais nova primeiro."""
    out = []
    try:
        names = os.listdir(settings.VERSIONS)
    except OSError:
        return out
    for n in names:
        m = re.match(r"^odisseia-(\d{8})-(\d{6})-([a-z-]+)\.json$", n)
        if not m:
            continue
        at = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}T{m.group(2)[:2]}:{m.group(2)[2:4]}:{m.group(2)[4:]}"
        reason = m.group(3).replace("-", " ").strip()
        out.append({"nome": n, "em": at, "tamanho": os.path.getsize(os.path.join(settings.VERSIONS, n)), "motivo": REASONS.get(reason, reason)})
    return sorted(out, key=lambda v: v["nome"], reverse=True)


def store_version(reason):
    """Uma cópia dos dados de agora, em JSON (ficam as últimas automáticas e as últimas de antes de uma mudança, quantas a casa escolheu de cada). A de
    antes de uma mudança leva o andamento: restaurar desfaz a troca inteira."""
    try:
        datum = DATABASE.text("dados")
    except (OSError, ValueError):
        return
    name = f"odisseia-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{re.sub(r'[^a-z]+', '-', reason)}.json"
    automatic = REASONS.get(reason) == "automática"
    if not automatic and (days := progress.progress_copy()):
        datum = json.dumps({**json.loads(datum), "andamento": days}, ensure_ascii=datum.isascii(), indent=1)
    safe_files.write(os.path.join(settings.VERSIONS, name), datum, 0o600)
    group = [v["nome"] for v in versions() if (v["motivo"] == "automática") == automatic]
    for stale in kept_copies.surplus(group, kept_copies.how_many(_choices(), "versoes_guardar", settings.VERSIONS), made=name):
        with contextlib.suppress(OSError):
            os.remove(os.path.join(settings.VERSIONS, stale))
