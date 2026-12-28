import importlib
import os

if os.environ.get("COBERTURA_TELA"):  # a pasta da medida da tela (tools/cobertura_tela.py): importar já liga
    importlib.import_module(f"{__name__}.cobertura_tela")
