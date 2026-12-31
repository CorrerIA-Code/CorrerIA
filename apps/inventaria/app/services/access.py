"""Quem abre este app."""
from shared.late_call import after
from shared import access_control
import os

from integrations import home_assistant
import settings

# Quem abre o InventarIA, conferido em cada pedido da tela: quem decide é o app, não o menu do Home Assistant (panel_admin: false). Nasce só
# para quem administra
ACCESS = access_control.Access(settings.DATA_DIR, os.path.dirname(settings.SHARE_DIR.rstrip("/")), os.path.basename(settings.SHARE_DIR.rstrip("/")), after(home_assistant, "ha_ws"), all_items=False, dev=settings.DEV)


GERENCIA_ONLY = "Só quem abre o GerencIA lança nele."


def opens_gerencia(login) -> bool:
    """As contas do GerencIA e o que se lança nele são de quem abre o GerencIA."""
    return access_control.opens(ACCESS.share, "gerencia", login)


def needs_gerencia(login):
    if not opens_gerencia(login):
        raise settings.ApiError(403, GERENCIA_ONLY)
