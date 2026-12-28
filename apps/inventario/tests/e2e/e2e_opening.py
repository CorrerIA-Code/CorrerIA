"""A logo do app, animada, até ele abrir (o roteiro é o tests/opening.py, igual nos 8 apps). O que a abertura diz em cada erro está no e2e_errors.py."""
import os
import sys

APP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(APP, "tests"))
from opening import check_opening  # noqa: E402

errors = check_opening(os.path.join(APP, "app", "web"), error="#view .empty h2", retry='#view [data-act="retry"]')
for e in errors:
    print("FAIL " + e)
print(f"{len(errors)} FAILED" if errors else "abertura: 1 checks passed")
sys.exit(1 if errors else 0)
