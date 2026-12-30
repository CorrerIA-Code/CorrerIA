"""As notas do IMDb, do Rotten Tomatoes e do Metacritic na ficha: a chave da OMDb, o que já foi lido (guardado por dias, em /data) e a conta do dia."""
import json
import os
import threading
import urllib.parse
from datetime import datetime, timedelta

from integrations import catalogs, omdb
from integrations import tmdb as T
from services import title_rules as R
from services import stores
from data import store, tables
from shared import safe_files
import settings

OWN_LIMIT = "omdb_limite"  # no segredos.json: as consultas por dia que a pessoa pôs
CACHE = os.path.join(settings.DATA_DIR, "ratings.json")  # {titles: {"filme:101": {imdb, values, at}}, day, used, error, retry_at}; fora do Exportar: se busca de novo
FRESH = timedelta(days=7)
FRESH_EMPTY = timedelta(days=2)  # o que ainda não tem nota nenhuma
RETRY = timedelta(minutes=15)
FORGET = timedelta(days=365)  # um título de quem ninguém pergunta há um ano saiu da lista
LOCK = threading.Lock()


def _now():
    return datetime.fromisoformat(settings.now_iso())


def key():
    return str(catalogs.secrets().get("omdb") or "")


def _load():
    d = safe_files.read_dict(CACHE)
    d = d if isinstance(d, dict) else {}
    return dict(d, titles=d["titles"] if isinstance(d.get("titles"), dict) else {})


def _save(d):
    titles = d["titles"]
    since = (_now() - FORGET).isoformat()
    stores._write_json(CACHE, {**d, "titles": {k: x for k, x in titles.items() if (x.get("at") or since) >= since}})


def quota(d=None):
    d = _load() if d is None else d
    used = d.get("used") if d.get("day") == settings.now_iso()[:10] and isinstance(d.get("used"), int) else 0
    return tables.LIMITS.quota(used, catalogs.secrets().get(OWN_LIMIT), "omdb")


def card():
    """Para o cartão das Integrações: a chave só pelo fim."""
    k, d = key(), _load()
    return {"chave": bool(k), "fim": ("••••" + k[-4:]) if k else "", "erro": str(d.get("error") or "") if k else "", **({"cota": quota(d)} if k else {})}


def save_key(body):
    """Testada antes de guardar; vazia, apaga a chave e o que ela trouxe. Com {"limite"}, só o limite de consultas por dia que a pessoa pôs (None: o da tabela)."""
    if "limite" in body:
        catalogs.keep_limit(OWN_LIMIT, body["limite"])
        return card()
    k = "".join(str(body.get("chave") or "").split())
    if k:
        if not omdb.KEY_RE.match(k):
            raise ValueError("Essa chave não parece da OMDb. Copie de novo do e-mail deles.")
        try:
            omdb.ask(k, omdb.TEST_ID, settings.OMDB_API)
        except omdb.OmdbError as e:
            if not e.limit:  # a chave boa que já gastou o dia também vale
                raise ValueError(str(e)) from None
    with LOCK:
        secrets = catalogs.secrets()
        secrets.pop("omdb", None)
        if k:
            secrets["omdb"] = k
        else:
            secrets.pop(OWN_LIMIT, None)
        safe_files.write(settings.SECRETS_PATH, json.dumps(secrets), 0o600)
        stores._write_json(CACHE, {"titles": _load()["titles"], "day": settings.now_iso()[:10], "used": 1} if k else {})
    return card()


def _fresh(entry):
    try:
        return _now() - datetime.fromisoformat(entry["at"]) < (FRESH if entry.get("values") else FRESH_EMPTY)
    except (KeyError, TypeError, ValueError):
        return False


def _waiting(d):
    try:
        return _now() < datetime.fromisoformat(d["retry_at"])
    except (KeyError, TypeError, ValueError):
        return False


def _fetch(d, ref, title, k):
    """Lê as notas deste título e guarda em d."""
    entry = d["titles"].setdefault(ref, {})
    if "imdb" not in entry:
        code = catalogs.tmdb_did(catalogs.client().imdb_id, title["tipo"], title["tmdb"])
        entry["imdb"] = code if omdb.IMDB_RE.match(code) else ""
    values = {}
    if entry["imdb"]:
        d.update(day=settings.now_iso()[:10], used=quota(d)["usadas"] + 1)
        values = omdb.ratings(omdb.ask(k, entry["imdb"], settings.OMDB_API))
    else:
        entry.pop("imdb")  # o TMDB pode ganhar o código depois
    entry.update(values=values, at=settings.now_iso())
    d.update(error="", retry_at="")


def _lines(entry, title):
    """[{fonte, valor, detalhe, link}] para a tela e para a IA. O link do IMDb é o do título; os outros dois não vêm na resposta: abrem a busca deles."""
    v, name = entry.get("values") or {}, urllib.parse.quote(title.get("original") or title["nome"], safe="")
    comma = lambda n: f"{n:.1f}".replace(".", ",")  # noqa: E731
    votes = v.get("imdb_votes")
    return [x for x in (
        "imdb" in v and {"fonte": "IMDb", "valor": f"{comma(v['imdb'])} de 10", "detalhe": f"{votes:,} votos".replace(",", ".") if votes else "", "link": f"https://www.imdb.com/title/{entry.get('imdb')}/"},
        "rotten" in v and {"fonte": "Rotten Tomatoes", "valor": f"{v['rotten']:.0f}%", "detalhe": "", "link": f"https://www.rottentomatoes.com/search?search={name}"},
        "metacritic" in v and {"fonte": "Metacritic", "valor": f"{v['metacritic']:.0f} de 100", "detalhe": "", "link": f"https://www.metacritic.com/search/{name}/"}) if x]


def read(title):
    """{notas, erro} de um filme ou de uma série da lista; None: sem a chave ou de outro tipo. Sem resposta, valem as de antes."""
    k = key()
    if not k or title["tipo"] not in ("filme", "serie") or not title.get("tmdb"):
        return None
    ref, error = f"{title['tipo']}:{title['tmdb']}", ""
    with LOCK:  # um pedido por vez: duas pessoas na mesma ficha gastam uma consulta
        d = _load()
        if not _fresh(d["titles"].get(ref) or {}):
            if _waiting(d):
                error = str(d.get("error") or "")
            elif not quota(d)["restam"]:
                error = omdb.LIMIT
            else:
                try:
                    _fetch(d, ref, title, k)
                except omdb.OmdbError as e:
                    error, tomorrow = str(e), (_now() + timedelta(days=1)).replace(hour=0, minute=0, second=0)
                    d.update(error=error, retry_at=(tomorrow if e.limit else _now() + RETRY).isoformat())
                except T.TmdbError as e:  # sem o código do IMDb, nada a perguntar
                    error = str(e)
                _save(d)
        return {"notas": _lines(d["titles"].get(ref) or {}, title), "erro": error}


def for_screen(title_id):
    title = next((t for t in R.visible(store.read()) if t["id"] == title_id), None)
    if not title:
        raise ValueError("Esse título não está mais na lista.")
    return read(title) or {"notas": [], "erro": ""}


def for_ai(title):
    """A linha das notas para o odisseia_ver; "" sem a chave ou sem nota."""
    r = read(title)
    if not r or not (r["notas"] or r["erro"]):
        return ""
    if not r["notas"]:
        return f"Notas do público e da crítica: {r['erro']}"
    return "Notas do público e da crítica: " + "; ".join(f"{x['fonte']} {x['valor']}" + (f" ({x['detalhe']})" if x["detalhe"] else "") for x in r["notas"]) + "."
