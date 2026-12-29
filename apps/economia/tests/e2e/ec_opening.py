# EconomIA: a logo do app, animada, até a lista chegar (o roteiro é o tests/opening.py, igual nos 8 apps). O que a abertura diz sem conexão está no
# ec_first_opening.py.
import os
import sys

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(APP, "tests"))
from opening import check_opening  # noqa: E402

errors = check_opening(os.path.join(APP, "app", "www"), error="#cargaTxt", retry="#cargaTentar")
for e in errors:
    print("FAIL " + e)
print(f"{len(errors)} FAILED" if errors else "abertura: 1 checks passed")
sys.exit(1 if errors else 0)
