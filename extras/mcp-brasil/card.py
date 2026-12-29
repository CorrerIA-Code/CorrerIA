"""Quem é o MCP Brasil para o CorrerIA: o nome, o assunto, a versão e o arquivo em share/ que diz onde ele atende."""
import json
import os
import re
import socket
from datetime import datetime
from pathlib import Path

APP = "mcp_brasil"
NAME = "MCP Brasil"
TOPIC = "dados públicos do Brasil: CEP, CNPJ, feriados, Selic, inflação, dólar, dengue, hospital, UPA, maré, queimadas, Diário Oficial, notícias"

SUMMARY = "CEP, dólar, feriados, saúde, marés e notícias"  # a frase embaixo do nome, na tela


def version():
    text = (Path(__file__).resolve().parent / "config.yaml").read_text(encoding="utf-8")
    return re.search(r'^version:\s*"?([\d.]+)', text, re.M)[1]


def address(port):
    """O endereço na rede de dentro, pelo nome da máquina e, de reserva, pelo número (o mesmo do app_link.py dos módulos)."""
    host = socket.gethostname()
    try:
        return f"http://{host}:{port}", f"http://{socket.gethostbyname(host)}:{port}"
    except OSError:
        return f"http://{host}:{port}", None


def announce(folder, url, ip_url=None):
    """Grava o arquivo que o CorrerIA lê para achar o MCP Brasil, e devolve onde. Nada nele é segredo."""
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    text = json.dumps({"app": APP, "nome": NAME, "assunto": TOPIC, "resumo": SUMMARY, "versao": version(), "url": url, "ip_url": ip_url, "gravado_em": now}, ensure_ascii=False, indent=1)
    target, draft = Path(folder) / "integracao.json", Path(folder) / "integracao.json.tmp"
    draft.write_text(text, encoding="utf-8")
    os.replace(draft, target)
    return target
