"""A versão do app fica num lugar só, o config.yaml (o Home Assistant a lê de lá)."""
import os
import re


def do_app(folder):
    """pasta: a do server.py. No contêiner o config.yaml fica ao lado dele (o Dockerfile copia); no computador, na pasta de cima."""
    for file in (os.path.join(folder, "config.yaml"), os.path.join(folder, "..", "config.yaml")):
        try:
            with open(file, encoding="utf-8") as f:
                m = re.search(r'^version:\s*"?([0-9][0-9A-Za-z.+-]*)', f.read(), re.M)
        except OSError:
            continue
        if m:
            return m.group(1)
    return "0.0.0"
