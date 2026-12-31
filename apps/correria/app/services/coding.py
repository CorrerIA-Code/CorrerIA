"""O Claude Code, o Antigravity e o Codex do computador de casa."""
import re

from integrations import apps
from services import coding_queue
from integrations import alexa_devices
from services import config, notices, public_door
import settings

# ---------- O Claude Code, o Antigravity e o Codex do computador da pessoa (coding_queue.py e coding_helper.py) ----------
def notify_coding(p, title, text):
    """O pedido acabou ou espera o Sim: vai para o celular de quem pediu, se ele tem um."""
    try:
        cels = notices._my_phone((p.get("pessoa") or {}).get("login") or "")["celulares"]
    except ValueError:
        return
    notices.send_notice(cels, title, text, f"correria-programar-{p['id']}", group="correria-programar", channel="Programar", open_="/programar")


PROG = coding_queue.Coding(settings.DATA_DIR, lambda: {"ia": config.load_config()["prog_ia"], "fora": config.load_config()["prog_fora"]}, settings.log, notify=notify_coding)


def schedule_post(p, c, person, login):
    """O que a tela pede; só quem administra (LOCAL_ADMIN_ONLY)."""
    r, who, pid = p[len("/api/programar/"):], {"nome": person["nome"], "login": login}, str(c.get("id") or "")
    if r == "baixar":
        return {"arquivo": PROG.download(c.get("endereco"))}
    if r == "diferenca":
        return {"texto": PROG.difference(pid)}
    if r == "passos":
        return {"passos": PROG.steps(pid)}
    if r == "antigos":
        return PROG.older(pid)
    if r == "pedir":
        PROG.ask_for(c.get("texto"), str(c.get("projeto") or ""), str(c.get("programa") or "auto"), who)
    elif r == "continuar":
        PROG.resume(pid, c.get("texto"), who)
    elif r == "responder":
        PROG.answer(pid, c.get("sim") is True, who, str(c.get("k") or ""))
    elif r in ("parar", "apagar", "tirar"):
        {"tirar": PROG.remove, "parar": PROG.stop, "apagar": PROG.delete}[r](pid)
    elif r == "limites":
        PROG.read_limits()
    elif r == "opcoes":
        if "ia" in c and c["ia"] not in ("auto", *coding_queue.PROGRAMS):
            raise ValueError("Escolha uma IA.")
        if "fora" in c and (not isinstance(c["fora"], list) or not all(isinstance(x, str) and re.fullmatch(r"[0-9a-f]{12}", x) for x in c["fora"])):
            raise ValueError("Projeto desconhecido.")
        with settings.LOCK:
            cfg = config.load_config()
            cfg.update({f"prog_{k}": c[k] for k in ("ia", "fora") if k in c})
            config.write_config(cfg)
    else:
        return None
    return schedule_screen()


def schedule_screen():
    c = config.load_config()
    return dict(PROG.screen(), ia=c["prog_ia"], fora=c["prog_fora"], endereco=alexa_devices.public_address(), porta=settings.WEBHOOK_PORT, https=bool(public_door.certificate()))


def tool_schedule(a, person):
    PROG.ask_for(a.get("pedido"), PROG.per_name(a.get("projeto")), str(a.get("programa") or "auto"), {"nome": str((person or {}).get("nome") or ""), "login": apps.who_asks()})
    p = PROG.screen()["pedidos"][0]
    return f"Pedido enviado: {coding_queue.NAMES[p['programa']]}, projeto {p['projeto_nome']}."
