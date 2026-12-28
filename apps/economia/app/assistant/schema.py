"""O formato das ferramentas do CorrerIA e os erros que elas dão."""

from shared import manual as manual_do_app


CATS_CORRERIA = {"farmacias": "Farmácias", "mercados": "Mercados", "petshops": "Pet shops", "online": "Online"}
MAX_OFERTAS_CORRERIA = 50
# As ordens do Ordenar por do cartão Ofertas, no economia_ofertas, com o que o alto da resposta diz
ORDEM_OFERTAS = {"desconto": "as de maior desconto primeiro", "preco": "as de menor preço primeiro",
                 "para_voce": "primeiro as da lista e as do gosto da casa"}


class ErroFerramenta(ValueError):
    pass


def _obj(props, obrig=()):
    return {"type": "object", "properties": props, "required": list(obrig), "additionalProperties": False}


_PRODUTO = {"type": "string", "description": "O produto, com marca e tamanho quando fizer sentido, como \"Café Pilão 500 g\"."}
_DO_ITEM = {"type": "string", "description": "O item, com o nome como está na lista (de economia_lista)."}


MANUAL = manual_do_app.Manual("EconomIA")  # O DOCS.md, para a Conversa e a ferramenta como_usar
