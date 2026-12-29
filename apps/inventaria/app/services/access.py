"""Quem abre este app."""
from shared.depois import depois
from shared import acesso
import os

from integrations import home_assistant
import settings

# Quem abre o InventarIA, conferido em cada pedido da tela: quem decide é o app, não o menu do Home Assistant (panel_admin: false). Nasce só
# para quem administra
ACESSO = acesso.Acesso(settings.DATA_DIR, os.path.dirname(settings.SHARE_DIR.rstrip("/")), os.path.basename(settings.SHARE_DIR.rstrip("/")), depois(home_assistant, "ha_ws"), todos=False, dev=settings.DEV)
