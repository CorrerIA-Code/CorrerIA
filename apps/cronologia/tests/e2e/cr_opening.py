# CronologIA: a logo do app, animada, até ele abrir (o roteiro é o tests/opening.py, igual nos 8 apps); sem conexão, a frase, e ele tenta sozinho.
import os, sys
from pathlib import Path
APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(APP, "tests"))
from opening import check_opening
errors = check_opening(os.path.join(APP, "rootfs", "app", "www"), error=".boot-msg", preview=Path(APP, "preview", "cronologia-preview.html").as_uri(), ready="cronologia-app .page-title")
for e in errors: print("FAIL " + e)
print(f"{len(errors)} FAILED" if errors else "abertura: 1 checks passed")
sys.exit(1 if errors else 0)
