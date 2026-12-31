"""O que vai sair do streaming, e em que dia. O TMDB diz onde o título está, e não até quando. Quem diz é a Streaming Availability, do Movie
of the Night, com uma chave grátis: uma consulta traz, de 25 em 25, tudo o que sai dos streamings do Brasil no
próximo mês. O app pergunta de 2 em 2 dias só pelos que a casa assina e olha a lista daqui; nada da lista vai para lá."""
import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

from integrations import streaming_services as ST
from services import title_rules as R
from shared import api_versions, home_country, key_domains
from shared.text import fold_symbols

API = "https://api.movieofthenight.com/{v}"  # a versão vem da tabela (shared/api_versions.py)
PAGES = 25  # no máximo, por leitura: o plano grátis conta as consultas do mês, e a resposta não diz quantas restam
WEEK = 7
KEY_RE = re.compile(r"^[A-Za-z0-9_.-]{16,120}$")
TMDB_RE = re.compile(r"^(movie|tv)/(\d{1,9})$")


class LeavingError(Exception):
    """Uma frase para a tela."""


class LeavingTitles:
    def __init__(self, key, api=API, timeout=20):
        self.key, self.api, self.timeout = key, api, timeout

    def _ask_for(self, **q):
        base = {"country": home_country.code().lower(), "change_type": "expiring", "item_type": "show", "order_direction": "asc"}
        req = urllib.request.Request(f"{api_versions.address('movie_of_the_night', self.api)}/changes?{urllib.parse.urlencode(dict(base, **q))}",
                                     headers={"X-API-Key": self.key, "Accept": "application/json", "User-Agent": "OdisseIA (Home Assistant)"})
        try:
            with key_domains.open_with_key("movie_of_the_night", req, timeout=self.timeout) as r:
                x = json.loads(r.read(8 * 1024 * 1024))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise LeavingError("O Movie of the Night não aceitou a chave. Copie de novo no site.") from None
            if e.code == 429:
                raise LeavingError("As consultas do mês acabaram. O OdisseIA volta sozinho quando o serviço liberar mais.") from None
            raise LeavingError(f"O Movie of the Night respondeu com um erro ({e.code}). O OdisseIA tenta de novo sozinho.") from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise LeavingError("O Movie of the Night não respondeu. O OdisseIA tenta de novo sozinho.") from None
        if not isinstance(x, dict) or not isinstance(x.get("changes"), list):
            raise LeavingError("O Movie of the Night mandou uma resposta que o OdisseIA não entendeu.")
        return x

    def testar(self):
        self._ask_for(catalogs="netflix.subscription")

    def from_here(self, home):
        """{"filme:123": {"Netflix": "2026-12-31"}}: o que sai dos streamings da casa no próximo mês. Uma página que falha no meio perde as outras."""
        known = ST.leaving_ids()
        names, ids, out, q = {v: k for k, v in known.items()}, [known[n] for n in what_says(home)], {}, {}
        if not ids:
            return out
        for _ in range(PAGES):
            x = self._ask_for(catalogs=",".join(i + ".subscription" for i in ids), **q)
            shows = x.get("shows") if isinstance(x.get("shows"), dict) else {}
            for c in x["changes"]:
                ref, day = _ref(c, shows), _day(c)
                n = names.get(((c.get("service") if isinstance(c, dict) else None) or {}).get("id"))
                if ref and day and n:
                    out.setdefault(ref, {})[n] = max(day, out.get(ref, {}).get(n, ""))
            if x.get("hasMore") is not True or not isinstance(x.get("nextCursor"), str):
                break
            q = {"cursor": x["nextCursor"]}
        return out


def what_says(home):
    """Os streamings da casa de que o Movie of the Night sabe no Brasil."""
    return [n for n in home if n in ST.leaving_ids()]


def _ref(c, shows):
    s = shows.get(str(c.get("showId"))) if isinstance(c, dict) else None
    m = TMDB_RE.match(str((s or {}).get("tmdbId") or "")) if isinstance(s, dict) else None
    return f"{'filme' if m[1] == 'movie' else 'serie'}:{m[2]}" if m else ""


def _day(c):
    try:
        return datetime.fromtimestamp(int(c["timestamp"])).date().isoformat()  # na hora da casa; sem o dia, o app não diz nada
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return ""


def _iso(v):
    try:
        return date.fromisoformat(v).isoformat()
    except (TypeError, ValueError):
        return ""


def clear(m):
    """O que está no arquivo: {em, tentativa, erro, casa, avisado, itens}."""
    m = m if isinstance(m, dict) else {}
    items = {k: {n: d for n, d in v.items() if n in ST.leaving_ids() and _iso(d)} for k, v in (m.get("itens") or {}).items() if isinstance(v, dict)} if isinstance(m.get("itens"), dict) else {}
    return {"em": str(m.get("em") or ""), "tentativa": str(m.get("tentativa") or ""), "erro": str(m.get("erro") or "")[:200], "avisado": _iso(m.get("avisado")),
            "casa": [n for n in m.get("casa") or [] if isinstance(n, str)] if isinstance(m.get("casa"), list) else [], "itens": items}


def of_list(title_list, home, items, today):
    """{id: {"dia", "onde"}} do que a casa quer ver e vai sair de todos os streamings dela em que está (se fica num deles, ninguém precisa
    correr). O dia é o do último a sair."""
    out = {}
    for t in title_list:
        leaves = items.get(f"{t['tipo']}:{t.get('tmdb')}") if t["tipo"] in ("filme", "serie") and t["situacao"] == "quero" else None
        if not leaves:
            continue
        days = {n: d for n, d in leaves.items() if n in home and d >= today}
        if days and all(n in days for n in R.us_at_home(t, home)):
            where = max(days, key=days.get)
            out[t["id"]] = {"dia": days[where], "onde": where}
    return out


def sentence(s, today):
    """«Netflix: sai em 5 dias (31/12/2026)»: sem o nome do streaming, «sai», aqui, seria a estreia."""
    n = (date.fromisoformat(s["dia"]) - date.fromisoformat(today)).days
    return f"{s['onde']}: sai " + ("hoje" if n < 1 else "amanhã" if n == 1 else f"em {n} dias ({R.br_date(s['dia'])})")


def of_week(title_list, they_leave, today):
    """[(título, {"dia", "onde"})] do que sai em até uma semana, o mais perto primeiro."""
    near = [(t, they_leave[t["id"]]) for t in title_list if t["id"] in they_leave and (date.fromisoformat(they_leave[t["id"]]["dia"]) - date.fromisoformat(today)).days <= WEEK]
    return sorted(near, key=lambda x: (x[1]["dia"], fold_symbols(x[0]["nome"])))


def text(items):
    """O aviso da semana, com uma linha por título: [(nome, {"dia", "onde"})]."""
    rows = [f"{name}: {s['onde']}, {R.br_date(s['dia'])[:5]}" for name, s in items]
    if len(rows) > 7:
        rows = [*rows[:6], f"e mais {len(rows) - 6}"]
    return {"title": "⏳ Sai do streaming esta semana" + ("" if len(items) == 1 else f": {len(items)} títulos"), "message": "\n".join(rows)}
