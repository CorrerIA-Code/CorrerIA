"""O Chrome virtual do CorrerIA dentro do contêiner, com os limites do compose.yml: liga, abre uma aba e desliga sem deixar nada rodando.
Só no amd64. Quem roda é o test_installed.py: docker compose exec -T correria-correria python3 - < tests/virtual_chrome.py"""
import contextlib
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, "/app")
from integrations import chrome  # noqa: E402


def is_running():
    """Os programas do Chrome virtual de pé, pelo nome."""
    names = []
    for p in os.listdir("/proc"):
        with contextlib.suppress(OSError, IndexError):
            with open(f"/proc/{p}/comm", encoding="utf-8") as f, open(f"/proc/{p}/stat", encoding="utf-8") as g:
                if g.read().rsplit(")", 1)[1].split()[0] != "Z":
                    names.append(f.read().strip())
    return sorted({n for n in names if n in ("chrome", "neko", "Xorg", "X", "pulseaudio", "openbox", "supervisord")})


folder = tempfile.mkdtemp()
os.chmod(folder, 0o755)  # como o /data: o Chrome roda com o usuário do neko e precisa chegar ao perfil dele
c = chrome.Chrome(folder, print, is_enabled=lambda: True)
c.enable()
while c.connecting:
    time.sleep(0.5)
until, tabs = time.time() + 30, []
while c.is_ready and not tabs and time.time() < until:
    try:
        tabs = c.tabs()
    except ValueError:  # a tela já está de pé, e o navegador ainda abre
        pass
    time.sleep(0.5)
running = is_running()
c.stop()
until = time.time() + 15
while is_running() and time.time() < until:
    time.sleep(0.5)
print(json.dumps({"pronto": bool(tabs), "erro": c.error, "de_pe": running, "sobrou": is_running()}))
