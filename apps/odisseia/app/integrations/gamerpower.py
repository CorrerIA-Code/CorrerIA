"""Os jogos completos de graça nas lojas, pela GamerPower (gamerpower.com/api-read): grátis, sem chave, com o link para eles à vista, e no máximo 10 pedidos
por segundo. Vem a lista de todas as lojas, e a escolha da casa não sai daqui. A resposta 201 quer dizer que não há nenhum agora. O prazo vem sem dizer de que
país é a hora: só o dia vale."""
import http.client
import json
import re
import urllib.error
import urllib.request

from shared.live_tables import bundled

MAX_BYTES = 2 * 1024 * 1024
SILENT = "A GamerPower não respondeu. O OdisseIA tenta de novo mais tarde."
TABLE = "giveaway-stores"
STORES, NOT_STORES = {}, set()  # {id: (o nome na tela, o que o platforms traz)}, da tabela; e o que o platforms diz e não é loja. Uma que não está aqui aparece com o nome que veio
STORE_ID, NEEDLE = re.compile(r"[a-z0-9]{2,20}"), re.compile(r"[a-z0-9][a-z0-9 .&+/-]{1,38}")
OTHER_RE = re.compile(r"[^\W_][\w .:&+|/'-]{1,29}")
LINK_RE = re.compile(r"^https://www\.gamerpower\.com/[\w/-]{1,200}$")
# «Jogo (Steam) Key Giveaway»: a loja já aparece ao lado
TAIL_RE = re.compile(r"\s*(?:\([^)]*\)\s*)*(?:Steam\s+)?(?:Key\s+)?Giveaway\s*$", re.I)


class GamerPowerError(Exception):
    """Uma frase para a tela."""


def check_table(data):
    """Confere a tabela ({"lojas": [{id, nome, busca}], "nao_lojas": [...]}); levanta ValueError."""
    rows, not_stores = (data.get("lojas"), data.get("nao_lojas")) if isinstance(data, dict) else (None, None)
    if not isinstance(rows, list) or not 3 <= len(rows) <= 60 or not isinstance(not_stores, list) or not all(isinstance(n, str) and NEEDLE.fullmatch(n) for n in not_stores):
        raise ValueError("as lojas dos jogos grátis: a forma")
    for r in rows:
        if not isinstance(r, dict) or not all(isinstance(r.get(k), str) for k in ("id", "nome", "busca")) or not STORE_ID.fullmatch(r["id"]) or not NEEDLE.fullmatch(r["busca"]) or not OTHER_RE.fullmatch(r["nome"]):
            raise ValueError("as lojas dos jogos grátis: uma loja")
    if len({r["id"] for r in rows}) != len(rows) or len({r["busca"] for r in rows}) != len(rows):
        raise ValueError("as lojas dos jogos grátis: uma repetida")


def use_table(data):
    STORES.clear()
    STORES.update({r["id"]: (r["nome"], r["busca"]) for r in data["lojas"]})
    NOT_STORES.clear()
    NOT_STORES.update(data["nao_lojas"])


use_table(bundled(TABLE))


def store_id(name):
    """A loja daqui com o nome que a API dá; a que não está em STORES fica com o próprio nome. Vazio no que não é loja."""
    name = " ".join(name.split())
    known = next((k for k, (_name, back) in STORES.items() if re.search(rf"\b{re.escape(back)}\b", name.lower())), "")
    return known or (name if name.lower() not in NOT_STORES and OTHER_RE.fullmatch(name) else "")


def chosen_stores(v):
    """As lojas marcadas, na ordem da tela: as de sempre e, depois, as que a GamerPower trouxe."""
    if not isinstance(v, list):
        return []
    marked = list(dict.fromkeys(k if k in STORES else store_id(k) for k in v if isinstance(k, str)))
    return [k for k in STORES if k in marked] + [k for k in marked if k and k not in STORES]


def store_name(k):
    return STORES[k][0] if k in STORES else k


def settings_of(raw):
    """Os ajustes, desligados de início e sem nenhuma loja marcada."""
    return {"free_games": raw.get("free_games") is True, "free_stores": chosen_stores(raw.get("free_stores"))}


def is_on(options):
    """Com a chave, uma loja marcada e os jogos ligados. Não usa a IA."""
    return options["free_games"] and bool(options["free_stores"]) and bool(options["tipos"].get("jogo"))


def _game(x):
    if not isinstance(x, dict) or x.get("type") != "Game" or x.get("status", "Active") != "Active" or not isinstance(x.get("id"), int):
        return None
    name = TAIL_RE.sub("", " ".join(str(x.get("title") or "").split()))[:160]
    link = next((u for u in (x.get("open_giveaway_url"), x.get("gamerpower_url")) if isinstance(u, str) and LINK_RE.match(u)), "")
    stores = {store_id(p) for p in str(x.get("platforms") or "").split(",")}
    until = str(x.get("end_date") or "")[:10]
    if not name or not link:
        return None
    return {"id": x["id"], "nome": name, "lojas": [k for k in STORES if k in stores] + sorted(stores - set(STORES) - {""}), "ate": until if re.match(r"^\d{4}-\d{2}-\d{2}$", until) else "", "link": link}


def fetch(stores, api, timeout=15):
    """(os jogos grátis agora nas lojas marcadas, os que acabam antes primeiro; as lojas da resposta que não estão em STORES)."""
    req = urllib.request.Request(f"{api}/giveaways?type=game", headers={"Accept": "application/json", "User-Agent": "OdisseIA"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            answer = [] if r.status == 201 else json.loads(r.read(MAX_BYTES))
    except urllib.error.HTTPError as e:
        e.close()
        raise GamerPowerError(SILENT) from None
    except (OSError, ValueError, http.client.HTTPException):
        raise GamerPowerError(SILENT) from None
    if not isinstance(answer, list):
        raise GamerPowerError(SILENT)
    found = {g["id"]: g for g in map(_game, answer) if g}.values()
    games = [g for g in found if set(g["lojas"]) & set(stores)]
    return sorted(games, key=lambda g: (g["ate"] or "9999", g["nome"])), sorted({k for g in found for k in g["lojas"]} - set(STORES))


def label(game, stores):
    """«na Steam e na Epic, até 29/12»: só as lojas marcadas."""
    names = [store_name(k) for k in game["lojas"] if k in stores]
    return " e ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names) + (f", até {game['ate'][8:]}/{game['ate'][5:7]}" if game["ate"] else "")


def notice(games, stores):
    """O aviso no celular dos que apareceram agora."""
    lines = [f"• {g['nome']}: {label(g, stores)}" for g in games[:5]] + ([f"• e mais {len(games) - 5}"] if len(games) > 5 else [])
    return {"title": "Jogo grátis" if len(games) == 1 else f"{len(games)} jogos grátis", "message": "\n".join(lines)} if games else None
