"""Liga o MCP Brasil: arruma a pasta dele em share/, deixa de ser root e só então carrega o código de terceiro (server.py).

  EXTRA_DEV=1 EXTRA_SHARE=/tmp/share python3 run.py      no computador, só em 127.0.0.1"""
import os
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

import card

USER = 1000  # quem roda o código de terceiro, no contêiner
NETWORK = "172.30.32.0/23"  # a rede dos módulos, no Home Assistant e no site


def log(*words):
    print(f"{datetime.now():%H:%M:%S}", *words, flush=True)


def prepare(share):
    """A pasta dele, que só o root cria. Depois dela, o programa é de um usuário comum: um erro no mcp-brasil não alcança o resto."""
    folder = Path(share) / card.APP
    folder.mkdir(parents=True, exist_ok=True)
    if hasattr(os, "getuid") and os.getuid() == 0:
        for path in (folder, *folder.glob("integracao.json*")):
            os.chown(path, USER, USER, follow_symlinks=False)
        os.setgroups([])
        os.setgid(USER)
        os.setuid(USER)
    return folder


def main():
    start = time.monotonic()
    folder = prepare(os.environ.get("EXTRA_SHARE") or "/share")
    dev, port = bool(os.environ.get("EXTRA_DEV")), int(os.environ.get("EXTRA_PORT") or 8099)
    import server  # depois do prepare: daqui em diante, há código de terceiro

    app = server.load(log, "127.0.0.0/8" if dev else NETWORK)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # o uvicorn repassa o sinal no fim: sem isto, o arquivo de share/ ficaria lá
    target = card.announce(folder, f"http://127.0.0.1:{port}") if dev else card.announce(folder, *card.address(port))
    log(f"{card.NAME} {card.version()}: {server.COUNT} ferramentas em {time.monotonic() - start:.0f} s")
    try:
        server.serve(app, "127.0.0.1" if dev else "0.0.0.0", port)
    finally:
        target.unlink(missing_ok=True)  # fechado, o CorrerIA deixa de oferecer


if __name__ == "__main__":
    main()
