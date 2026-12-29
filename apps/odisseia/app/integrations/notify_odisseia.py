"""Os avisos no celular do OdisseIA (as Novidades dos jogos)."""
from shared import phone_notice

# fora do Home Assistant (no computador e nos testes): Ana com celular, Beto sem
EXEMPLO = [{"id": "person.ana", "nome": "Ana", "user_id": "u-ana", "celulares": ["mobile_app_celular_da_ana"]},
           {"id": "person.beto", "nome": "Beto", "user_id": "u-beto", "celulares": []}]


class Avisos(phone_notice.Avisos):
    APP, ICONE, SLUG, VARIAVEL, GRUPO, CANAL = "OdisseIA", "mdi:movie-open-play-outline", "odisseia", "ODISSEIA_HOST", "odisseia", "Novidades dos jogos"


def endereco_app(host=None):
    return phone_notice.endereco_app(Avisos.SLUG, Avisos.VARIAVEL, host)


def titulo_do_app(titulo):
    return phone_notice.titulo_do_app(Avisos.APP, titulo)
