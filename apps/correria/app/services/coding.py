"""O Claude Code, o Antigravity e o Codex do computador de casa."""
import re

from integrations import apps
from services import coding_queue
from integrations import alexa_devices
from services import config, notices, public_door
import settings

# ---------- O Claude Code, o Antigravity e o Codex do computador da pessoa (coding_queue.py e coding_helper.py) ----------
def avisar_programar(p, titulo, texto):
    """O pedido acabou ou espera o Sim: vai para o celular de quem pediu, se ele tem um."""
    try:
        cels = notices._meu_celular((p.get("pessoa") or {}).get("login") or "")["celulares"]
    except ValueError:
        return
    notices.mandar_aviso(cels, titulo, texto, f"correria-programar-{p['id']}", grupo="correria-programar", canal="Programar", abrir="/programar")


PROG = coding_queue.Programar(settings.DATA_DIR, lambda: {"ia": config.ler_config()["prog_ia"], "fora": config.ler_config()["prog_fora"]}, settings.log, avisar=avisar_programar)


def programar_post(p, c, pessoa, login):
    """O que a tela pede; só quem administra (SO_ADMIN_DAQUI)."""
    r, quem, pid = p[len("/api/programar/"):], {"nome": pessoa["nome"], "login": login}, str(c.get("id") or "")
    if r == "baixar":
        return {"arquivo": PROG.baixar(c.get("endereco"))}
    if r == "diferenca":
        return {"texto": PROG.diferenca(pid)}
    if r == "pedir":
        PROG.pedir(c.get("texto"), str(c.get("projeto") or ""), str(c.get("programa") or "auto"), quem)
    elif r == "continuar":
        PROG.continuar(pid, c.get("texto"), quem)
    elif r == "responder":
        PROG.responder(pid, c.get("sim") is True, quem, str(c.get("k") or ""))
    elif r in ("parar", "apagar", "tirar"):
        getattr(PROG, r)(pid)
    elif r == "limites":
        PROG.ler_limites()
    elif r == "opcoes":
        if "ia" in c and c["ia"] not in ("auto", *coding_queue.PROGRAMAS):
            raise ValueError("Escolha uma IA.")
        if "fora" in c and (not isinstance(c["fora"], list) or not all(isinstance(x, str) and re.fullmatch(r"[0-9a-f]{12}", x) for x in c["fora"])):
            raise ValueError("Projeto desconhecido.")
        with settings.TRAVA:
            cfg = config.ler_config()
            cfg.update({f"prog_{k}": c[k] for k in ("ia", "fora") if k in c})
            config.gravar_config(cfg)
    else:
        return None
    return programar_tela()


def programar_tela():
    c = config.ler_config()
    return dict(PROG.tela(), ia=c["prog_ia"], fora=c["prog_fora"], endereco=alexa_devices.endereco_publico(), porta=settings.PORTA_WEBHOOK, https=bool(public_door.certificado()))


def ferr_programar(a, pessoa):
    PROG.pedir(a.get("pedido"), PROG.por_nome(a.get("projeto")), str(a.get("programa") or "auto"), {"nome": str((pessoa or {}).get("nome") or ""), "login": apps.quem_pede()})
    p = PROG.tela()["pedidos"][0]
    return f"Pedido enviado: {coding_queue.NOMES[p['programa']]}, projeto {p['projeto_nome']}."
