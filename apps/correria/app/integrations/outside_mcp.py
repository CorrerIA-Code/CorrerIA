"""Os conectores MCP de fora que a casa ligou."""
from shared import admin_only
import contextlib
import time

from integrations import apps
from shared import ws_ha
from integrations import mcp_extras
from integrations import mcp_client
from services import config
import settings

# ---------- Os MCPs de fora (mcp_client.py) ----------
MCPS = mcp_client.Mcps(lambda: config.load_config()["mcps"], settings.log, settings.VERSION)
_admin_of = {}  # login -> (até quando vale, administra)
_mcp_deleted = {}


def admin_request():
    """Quem fez este pedido administra a casa? A resposta do Home Assistant vale um minuto; sem ela, não, e a pergunta volta em 5 segundos."""
    login = apps.who_asks()
    until, yes = _admin_of.get(login, (0, False))
    if time.monotonic() >= until:
        answer = admin_only.manages(lambda cmd: ws_ha.ask(settings.HA_WS, settings.TOKEN, cmd), login, settings.DEV)
        yes = bool(answer)
        _admin_of[login] = (time.monotonic() + (5 if answer is None else 60), yes)
    return yes


def screen():
    """O cartão Outros MCPs: os cadastrados e os extras ligados na casa que ainda não estão neles."""
    return {"mcps": MCPS.screen(), "extras": mcp_extras.for_screen(settings.SHARE_DIR, config.load_config()["mcps"])}


def mcps_post(p, c):
    """Salvar (confere no próprio MCP antes de guardar), ligar um extra, apagar, o Desfazer dele e ler de novo; só quem administra (LOCAL_ADMIN_ONLY)."""
    new_item = None
    if p == "/api/mcps/extra":
        p, c = "/api/mcps/salvar", mcp_extras.registration(settings.SHARE_DIR, config.load_config()["mcps"], c.get("app"))
    if p == "/api/mcps/salvar":
        item_list = config.load_config()["mcps"]
        new_item = mcp_client.build(c, item_list)
        before = next((x for x in item_list if x["id"] == new_item["id"]), None)
        if not before or (before["url"], before["token"]) != (new_item["url"], new_item["token"]) or not (MCPS._state(new_item) or {}).get("ferramentas"):
            try:
                if not MCPS.read(new_item):
                    raise ValueError("Esse MCP não tem nenhuma ferramenta.")
            except mcp_client.McpError as e:
                raise ValueError(str(e)) from e
    elif p == "/api/mcps/ler":
        x = next((x for x in config.load_config()["mcps"] if x["id"] == c.get("id")), None)
        if x:
            with contextlib.suppress(mcp_client.McpError):  # o erro vai na linha dele
                MCPS.read(x)
        return screen()
    elif p == "/api/mcps/desfazer":
        new_item = _mcp_deleted.pop("x", None)
        if not new_item:
            raise ValueError("Não há o que desfazer.")
    elif p != "/api/mcps/apagar":
        return None
    with settings.LOCK:
        cfg = config.load_config()
        xs = cfg["mcps"]
        if new_item:
            i = next((n for n, y in enumerate(xs) if y["id"] == new_item["id"]), None)
            cfg["mcps"] = [*xs, new_item] if i is None else [*xs[:i], new_item, *xs[i + 1:]]
        else:
            _mcp_deleted["x"] = next((x for x in xs if x["id"] == c.get("id")), None)
            cfg["mcps"] = [x for x in xs if x["id"] != c.get("id")]
        config.write_config(cfg)
    MCPS.wakes.set()
    return screen()
