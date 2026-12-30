"""Os avisos no celular do OdisseIA (as Novidades dos jogos)."""
from shared import phone_notice

# fora do Home Assistant (no computador e nos testes): Ana com celular, Beto sem
SAMPLE = [{"id": "person.ana", "nome": "Ana", "user_id": "u-ana", "celulares": ["mobile_app_celular_da_ana"]},
           {"id": "person.beto", "nome": "Beto", "user_id": "u-beto", "celulares": []}]


class Notices(phone_notice.Notices):
    APP, ICON_DEFAULT, SLUG, VARIABLE, GROUP, CHANNEL = "OdisseIA", "mdi:movie-open-play-outline", "odisseia", "ODISSEIA_HOST", "odisseia", "Novidades dos jogos"


def app_address(host=None):
    return phone_notice.app_address(Notices.SLUG, Notices.VARIABLE, host)


def app_title(title):
    return phone_notice.app_title(Notices.APP, title)
