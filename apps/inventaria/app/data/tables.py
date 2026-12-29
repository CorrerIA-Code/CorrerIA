"""O limite de fotos por mês do Google Cloud Vision, da tabela que fica no GitHub (shared/google_limits.py)."""
import os

import settings
from shared.google_limits import OnlyTable

LIMITS = OnlyTable(os.path.join(os.path.dirname(os.path.abspath(settings.__file__)), "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log.info, "fotos")
