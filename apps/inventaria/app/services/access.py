"""Quem abre este app."""
from shared.late_call import after
from shared import access_control
import os

from integrations import home_assistant
import settings

# Quem abre o InventarIA, conferido em cada pedido da tela: quem decide é o app, não o menu do Home Assistant (panel_admin: false). Nasce só
# para quem administra
ACCESS = access_control.Access(settings.DATA_DIR, os.path.dirname(settings.SHARE_DIR.rstrip("/")), os.path.basename(settings.SHARE_DIR.rstrip("/")), after(home_assistant, "ha_ws"), all_items=False, dev=settings.DEV)
