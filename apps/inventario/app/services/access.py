"""Quem abre este app."""
from shared import acesso
import os

from integrations import home_assistant
import settings

# Quem abre o InventarIA, conferido em cada pedido da tela. O menu do Home Assistant deixou de decidir (panel_admin: false): nasce só para quem
# administra, como era
ACESSO = acesso.Acesso(settings.DATA_DIR, os.path.dirname(settings.SHARE_DIR.rstrip("/")), os.path.basename(settings.SHARE_DIR.rstrip("/")), lambda c: home_assistant.ha_ws(c), todos=False, dev=settings.DEV)
