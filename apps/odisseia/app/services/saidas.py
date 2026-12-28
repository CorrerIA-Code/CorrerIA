"""O que vai sair do streaming, e em que dia.

O TMDB diz onde o título está, e não até quando. Quem diz é a Streaming Availability, do Movie of the Night, com uma chave grátis (1.000 consultas
por mês): uma consulta traz, de 25 em 25, tudo o que sai dos streamings do Brasil no próximo mês. O app pergunta de 2 em 2 dias só pelos que a casa
assina, guarda o dia de cada título e olha a lista daqui; nada da lista vai para lá. Só biblioteca padrão; quem grava é o server.py."""
import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

from services import regras as R

API = "https://api.movieofthenight.com/v4"
SITE = "https://developers.movieofthenight.com"
# os da casa que o serviço conhece no Brasil, com o nome dele
SERVICOS = {"Netflix": "netflix", "Prime Video": "prime", "HBO Max": "hbo", "Disney+": "disney", "Apple TV+": "apple", "Globoplay": "globoplay",
            "Paramount+": "paramount", "Crunchyroll": "crunchyroll", "MUBI": "mubi"}
NOMES = {v: k for k, v in SERVICOS.items()}
PAGINAS = 25  # no máximo, por leitura: de 2 em 2 dias, cabe com folga nas 1.000 do mês
SEMANA = 7
CHAVE_RE = re.compile(r"^[A-Za-z0-9_.-]{16,120}$")
TMDB_RE = re.compile(r"^(movie|tv)/(\d{1,9})$")


class ErroSaidas(Exception):
    """Uma frase para a tela."""


class Saidas:
    def __init__(self, chave, api=API, timeout=20):
        self.chave, self.api, self.timeout = chave, api, timeout

    def _pedir(self, **q):
        base = {"country": "br", "change_type": "expiring", "item_type": "show", "order_direction": "asc"}
        req = urllib.request.Request(f"{self.api}/changes?{urllib.parse.urlencode(dict(base, **q))}",
                                     headers={"X-API-Key": self.chave, "Accept": "application/json", "User-Agent": "OdisseIA (Home Assistant)"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                x = json.loads(r.read(8 * 1024 * 1024))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise ErroSaidas("O Movie of the Night não aceitou a chave. Copie de novo no site.") from None
            if e.code == 429:
                raise ErroSaidas("As consultas grátis do mês acabaram. O app volta a perguntar sozinho.") from None
            raise ErroSaidas(f"O Movie of the Night respondeu com um erro ({e.code}). O app tenta de novo sozinho.") from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise ErroSaidas("O Movie of the Night não respondeu. O app tenta de novo sozinho.") from None
        if not isinstance(x, dict) or not isinstance(x.get("changes"), list):
            raise ErroSaidas("O Movie of the Night mandou uma resposta que o app não entendeu.")
        return x

    def testar(self):
        self._pedir(catalogs="netflix.subscription")

    def do_brasil(self, casa):
        """{"filme:123": {"Netflix": "2026-12-31"}}: o que sai dos streamings da casa no próximo mês. Uma página que falha no meio perde as outras."""
        ids, out, q = [SERVICOS[n] for n in que_diz(casa)], {}, {}
        if not ids:
            return out
        for _ in range(PAGINAS):
            x = self._pedir(catalogs=",".join(i + ".subscription" for i in ids), **q)
            shows = x.get("shows") if isinstance(x.get("shows"), dict) else {}
            for c in x["changes"]:
                ref, dia = _ref(c, shows), _dia(c)
                n = NOMES.get(((c.get("service") if isinstance(c, dict) else None) or {}).get("id"))
                if ref and dia and n:
                    out.setdefault(ref, {})[n] = max(dia, out.get(ref, {}).get(n, ""))
            if x.get("hasMore") is not True or not isinstance(x.get("nextCursor"), str):
                break
            q = {"cursor": x["nextCursor"]}
        return out


def que_diz(casa):
    """Os streamings da casa de que o Movie of the Night sabe no Brasil."""
    return [n for n in casa if n in SERVICOS]


def _ref(c, shows):
    s = shows.get(str(c.get("showId"))) if isinstance(c, dict) else None
    m = TMDB_RE.match(str((s or {}).get("tmdbId") or "")) if isinstance(s, dict) else None
    return f"{'filme' if m[1] == 'movie' else 'serie'}:{m[2]}" if m else ""


def _dia(c):
    try:
        return datetime.fromtimestamp(int(c["timestamp"])).date().isoformat()  # na hora da casa; sem o dia, o app não diz nada
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return ""


def _iso(v):
    try:
        return date.fromisoformat(v).isoformat()
    except (TypeError, ValueError):
        return ""


def limpar(m):
    """O que está no arquivo: {em, tentativa, erro, casa, avisado, itens}."""
    m = m if isinstance(m, dict) else {}
    itens = {k: {n: d for n, d in v.items() if n in SERVICOS and _iso(d)} for k, v in (m.get("itens") or {}).items() if isinstance(v, dict)} if isinstance(m.get("itens"), dict) else {}
    return {"em": str(m.get("em") or ""), "tentativa": str(m.get("tentativa") or ""), "erro": str(m.get("erro") or "")[:200], "avisado": _iso(m.get("avisado")),
            "casa": [n for n in m.get("casa") or [] if isinstance(n, str)] if isinstance(m.get("casa"), list) else [], "itens": itens}


def da_lista(titulos, casa, itens, hoje):
    """{id: {"dia", "onde"}} do que a casa quer ver e vai sair de todos os streamings dela em que está (se fica num deles, ninguém precisa
    correr). O dia é o do último a sair."""
    out = {}
    for t in titulos:
        sai = itens.get(f"{t['tipo']}:{t.get('tmdb')}") if t["tipo"] in ("filme", "serie") and t["situacao"] == "quero" else None
        if not sai:
            continue
        dias = {n: d for n, d in sai.items() if n in casa and d >= hoje}
        if dias and all(n in dias for n in R.nos_da_casa(t, casa)):
            onde = max(dias, key=dias.get)
            out[t["id"]] = {"dia": dias[onde], "onde": onde}
    return out


def frase(s, hoje):
    """«Netflix: sai em 5 dias (31/12/2026)»: sem o nome do streaming, «sai», aqui, seria a estreia."""
    n = (date.fromisoformat(s["dia"]) - date.fromisoformat(hoje)).days
    return f"{s['onde']}: sai " + ("hoje" if n < 1 else "amanhã" if n == 1 else f"em {n} dias ({R.data_br(s['dia'])})")


def da_semana(titulos, saem, hoje):
    """[(título, {"dia", "onde"})] do que sai em até uma semana, o mais perto primeiro."""
    perto = [(t, saem[t["id"]]) for t in titulos if t["id"] in saem and (date.fromisoformat(saem[t["id"]]["dia"]) - date.fromisoformat(hoje)).days <= SEMANA]
    return sorted(perto, key=lambda x: (x[1]["dia"], R.sem_acento(x[0]["nome"])))


def texto(itens):
    """O aviso da semana, com uma linha por título: [(nome, {"dia", "onde"})]."""
    linhas = [f"{nome}: {s['onde']}, {R.data_br(s['dia'])[:5]}" for nome, s in itens]
    if len(linhas) > 7:
        linhas = [*linhas[:6], f"e mais {len(linhas) - 6}"]
    return {"title": "⏳ Sai do streaming esta semana" + ("" if len(itens) == 1 else f": {len(itens)} títulos"), "message": "\n".join(linhas)}
