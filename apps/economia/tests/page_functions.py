"""As funções de verdade da página, no Node e sem navegador, para um teste comparar a tela com o servidor."""
import json
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
HAS_NODE = bool(shutil.which("node"))

# o texto de um pedaço de tela que ainda não foi desenhado: f"({WRITTEN})(freeChip(x))"
WRITTEN = "function said(t){ return t && t.strings ? t.strings.map((s, i) => s + said(t.values[i])).join('') : Array.isArray(t) ? t.map(said).join('') : t == null ? '' : String(t); }"


def on_screen(*houses):
    """Cada casa é {"cfg", "of"?, "similar"?, "api"?: o que o /api/estado traz, "run": a expressão}; devolve o que cada uma dá."""
    r = subprocess.run(["node", os.path.join(HERE, "page-run.mjs")], input=json.dumps(houses), capture_output=True, text=True, encoding="utf-8", timeout=90)
    if r.returncode:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout)
