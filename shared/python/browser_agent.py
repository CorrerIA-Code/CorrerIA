"""Como os módulos se apresentam a um site que recusa navegador velho: um Chrome da versão de hoje, da tabela de app/tables ou da mais nova que o módulo baixou."""
import json
import os

TABLE, TITLE = "browser", "Versão do Chrome"


def check_table(data):
    """Confere a tabela ({"chrome": "159"}); levanta ValueError."""
    version = data.get("chrome") if isinstance(data, dict) else None
    if not isinstance(version, str) or not version.isdecimal() or not 120 <= int(version) <= 999:
        raise ValueError("a versão do Chrome não vale")


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{TABLE}.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_now = {}


def use_table(data):
    _now.update(data)


def _agent(system, kind=""):
    if not _now:
        _now.update(_bundled())
    return f"Mozilla/5.0 ({system}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{_now['chrome']}.0.0.0 {kind}Safari/537.36"


def computer():
    return _agent("X11; Linux x86_64")


def phone():
    return _agent("Linux; Android 10; K", "Mobile ")  # o Chrome do Android diz isto em todo celular
