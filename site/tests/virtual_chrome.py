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


def rodando():
    """Os programas do Chrome virtual de pé, pelo nome."""
    nomes = []
    for p in os.listdir("/proc"):
        with contextlib.suppress(OSError, IndexError):
            with open(f"/proc/{p}/comm", encoding="utf-8") as f, open(f"/proc/{p}/stat", encoding="utf-8") as g:
                if g.read().rsplit(")", 1)[1].split()[0] != "Z":
                    nomes.append(f.read().strip())
    return sorted({n for n in nomes if n in ("chrome", "neko", "Xorg", "X", "pulseaudio", "openbox", "supervisord")})


pasta = tempfile.mkdtemp()
os.chmod(pasta, 0o755)  # como o /data: o Chrome roda com o usuário do neko e precisa chegar ao perfil dele
c = chrome.Chrome(pasta, print, ligado=lambda: True)
c.ligar()
while c.ligando:
    time.sleep(0.5)
ate, abas = time.time() + 30, []
while c.pronto and not abas and time.time() < ate:
    try:
        abas = c.abas()
    except ValueError:  # a tela já está de pé, e o navegador ainda abre
        pass
    time.sleep(0.5)
de_pe = rodando()
c.parar()
ate = time.time() + 15
while rodando() and time.time() < ate:
    time.sleep(0.5)
print(json.dumps({"pronto": bool(abas), "erro": c.erro, "de_pe": de_pe, "sobrou": rodando()}))
