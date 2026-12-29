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
MCPS = mcp_client.Mcps(lambda: config.ler_config()["mcps"], settings.log, settings.VERSAO)
_admin_de = {}  # login -> (até quando vale, administra)
_mcp_apagado = {}


def pedido_de_admin():
    """Quem fez este pedido administra a casa? A resposta do Home Assistant vale um minuto; sem ela, não."""
    login = apps.quem_pede()
    ate, sim = _admin_de.get(login, (0, False))
    if time.monotonic() >= ate:
        sim = bool(admin_only.administra(lambda cmd: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, cmd), login, settings.DEV))
        _admin_de[login] = (time.monotonic() + 60, sim)
    return sim


def screen():
    """O cartão Outros MCPs: os cadastrados e os extras ligados na casa que ainda não estão neles."""
    return {"mcps": MCPS.tela(), "extras": mcp_extras.for_screen(settings.SHARE_DIR, config.ler_config()["mcps"])}


def mcps_post(p, c):
    """Salvar (confere no próprio MCP antes de guardar), ligar um extra, apagar, o Desfazer dele e ler de novo; só quem administra (SO_ADMIN_DAQUI)."""
    novo = None
    if p == "/api/mcps/extra":
        p, c = "/api/mcps/salvar", mcp_extras.registration(settings.SHARE_DIR, config.ler_config()["mcps"], c.get("app"))
    if p == "/api/mcps/salvar":
        lista = config.ler_config()["mcps"]
        novo = mcp_client.montar(c, lista)
        antes = next((x for x in lista if x["id"] == novo["id"]), None)
        if not antes or (antes["url"], antes["token"]) != (novo["url"], novo["token"]) or not (MCPS._estado(novo) or {}).get("ferramentas"):
            try:
                if not MCPS.ler(novo):
                    raise ValueError("Esse MCP não tem nenhuma ferramenta.")
            except mcp_client.ErroMcp as e:
                raise ValueError(str(e)) from e
    elif p == "/api/mcps/ler":
        x = next((x for x in config.ler_config()["mcps"] if x["id"] == c.get("id")), None)
        if x:
            with contextlib.suppress(mcp_client.ErroMcp):  # o erro vai na linha dele
                MCPS.ler(x)
        return screen()
    elif p == "/api/mcps/desfazer":
        novo = _mcp_apagado.pop("x", None)
        if not novo:
            raise ValueError("Não há o que desfazer.")
    elif p != "/api/mcps/apagar":
        return None
    with settings.TRAVA:
        cfg = config.ler_config()
        xs = cfg["mcps"]
        if novo:
            i = next((n for n, y in enumerate(xs) if y["id"] == novo["id"]), None)
            cfg["mcps"] = [*xs, novo] if i is None else [*xs[:i], novo, *xs[i + 1:]]
        else:
            _mcp_apagado["x"] = next((x for x in xs if x["id"] == c.get("id")), None)
            cfg["mcps"] = [x for x in xs if x["id"] != c.get("id")]
        config.gravar_config(cfg)
    MCPS.acorda.set()
    return screen()
