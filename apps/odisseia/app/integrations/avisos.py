"""Os avisos no celular do OdisseIA (as Novidades dos jogos)."""
from shared import aviso_celular
from shared.aviso_celular import aparelhos, celulares, lista, PESSOA_RE, slug  # noqa: F401

# fora do Home Assistant (no computador e nos testes): Ana com celular, Beto sem
EXEMPLO = [{"id": "person.ana", "nome": "Ana", "user_id": "u-ana", "celulares": ["mobile_app_celular_da_ana"]},
           {"id": "person.beto", "nome": "Beto", "user_id": "u-beto", "celulares": []}]


class Avisos(aviso_celular.Avisos):
    APP, ICONE, SLUG, VARIAVEL, GRUPO, CANAL = "OdisseIA", "mdi:movie-open-play-outline", "odisseia", "ODISSEIA_HOST", "odisseia", "Novidades dos jogos"


def endereco_app(host=None):
    return aviso_celular.endereco_app(Avisos.SLUG, Avisos.VARIAVEL, host)


def titulo_do_app(titulo):
    return aviso_celular.titulo_do_app(Avisos.APP, titulo)
