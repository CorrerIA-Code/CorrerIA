"""Os jogos completos de graça nas lojas, pela GamerPower (gamerpower.com/api-read): grátis, sem chave, com o link para eles à vista, e no máximo 10 pedidos
por segundo. O pedido leva só as lojas marcadas. A resposta 201 quer dizer que não há nenhum agora. O prazo vem sem dizer de que país é a hora: só o
dia vale."""
import http.client
import json
import re
import urllib.error
import urllib.request

API = "https://www.gamerpower.com/api"
MAX_BYTES = 2 * 1024 * 1024
MAX_GAMES = 30
SILENT = "A GamerPower não respondeu. O OdisseIA tenta de novo mais tarde."
# A loja na tela: o nome, o que a API pede e o que ela devolve no platforms
STORES = {"steam": ("Steam", "steam", "steam"), "epic": ("Epic", "epic-games-store", "epic games store"), "gog": ("GOG", "gog", "gog"), "itchio": ("itch.io", "itchio", "itch.io"),
          "playstation": ("PlayStation", "ps4+ps5", "playstation"), "xbox": ("Xbox", "xbox-one+xbox-series-xs", "xbox"), "switch": ("Switch", "switch", "switch"),
          "android": ("Android", "android", "android"), "ios": ("iPhone", "ios", "ios")}
LINK_RE = re.compile(r"^https://www\.gamerpower\.com/[\w/-]{1,200}$")
# «Jogo (Steam) Key Giveaway»: a loja já aparece ao lado
TAIL_RE = re.compile(r"\s*(?:\([^)]*\)\s*)*(?:Steam\s+)?(?:Key\s+)?Giveaway\s*$", re.I)


class GamerPowerError(Exception):
    """Uma frase para a tela."""


def chosen_stores(v):
    """As lojas marcadas que existem, na ordem da tela."""
    return [k for k in STORES if k in v] if isinstance(v, list) else []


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
    platforms = str(x.get("platforms") or "").lower()
    until = str(x.get("end_date") or "")[:10]
    if not name or not link:
        return None
    return {"id": x["id"], "nome": name, "lojas": [k for k, (_n, _q, back) in STORES.items() if back in platforms], "ate": until if re.match(r"^\d{4}-\d{2}-\d{2}$", until) else "", "link": link}


def fetch(stores, api=API, timeout=15):
    """Os jogos grátis agora nas lojas marcadas, os que acabam antes primeiro."""
    platforms = "+".join(STORES[k][1] for k in stores)
    req = urllib.request.Request(f"{api}/filter?platform={platforms}&type=game", headers={"Accept": "application/json", "User-Agent": "OdisseIA"})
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
    games = {g["id"]: g for g in map(_game, answer) if g and set(g["lojas"]) & set(stores)}
    return sorted(games.values(), key=lambda g: (g["ate"] or "9999", g["nome"]))[:MAX_GAMES]


def label(game, stores):
    """«na Steam e na Epic, até 29/12»: só as lojas marcadas."""
    names = [STORES[k][0] for k in game["lojas"] if k in stores]
    return " e ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names) + (f", até {game['ate'][8:]}/{game['ate'][5:7]}" if game["ate"] else "")


def notice(games, stores):
    """O aviso no celular dos que apareceram agora."""
    lines = [f"• {g['nome']}: {label(g, stores)}" for g in games[:5]] + ([f"• e mais {len(games) - 5}"] if len(games) > 5 else [])
    return {"title": "Jogo grátis" if len(games) == 1 else f"{len(games)} jogos grátis", "message": "\n".join(lines)} if games else None
