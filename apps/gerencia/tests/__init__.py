import importlib
import os

if os.environ.get("COBERTURA_TELA"):  # a pasta da medida da tela (tools/screen_coverage.py): importar já liga
    importlib.import_module(f"{__name__}.screen_coverage")
importlib.import_module(f"{__name__}.base").prepare()  # antes de qualquer arquivo de teste abrir uma peça do servidor
