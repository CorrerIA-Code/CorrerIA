import importlib
import os
import sys

# cada arquivo de teste abre também sozinho: os módulos do servidor (integrations, services…) estão na app/
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
if APP not in sys.path:
    sys.path.insert(0, APP)
if os.environ.get("COBERTURA_TELA"):  # a pasta da medida da tela (tools/screen_coverage.py): importar já liga
    importlib.import_module(f"{__name__}.screen_coverage")
importlib.import_module(f"{__name__}.base").prepare()  # antes de qualquer arquivo de teste abrir uma peça do servidor
