"""O formato das ferramentas do CorrerIA e os erros que elas dão."""

from shared import manual as manual_do_app


CORRERIA_CATS = {"farmacias": "Farmácias", "mercados": "Mercados", "petshops": "Pet shops", "online": "Online"}
MAX_CORRERIA_OFFERS = 50
# As ordens do Ordenar por do cartão Ofertas, no economia_ofertas, com o que o alto da resposta diz
OFFERS_ORDER = {"desconto": "as de maior desconto primeiro", "preco": "as de menor preço primeiro",
                 "para_voce": "primeiro as da lista e as do gosto da casa"}


class ToolError(ValueError):
    pass


STORE_CAT = {"type": "string", "enum": list(CORRERIA_CATS), "description": "O tipo da loja, quando há duas com o mesmo nome."}


def _obj(props, required=()):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


PRODUCT = {"type": "string", "description": "O produto, com marca e tamanho quando fizer sentido, como \"Café Pilão 500 g\"."}
DO_ITEM = {"type": "string", "description": "O item, com o nome como está na lista (de economia_lista)."}


MANUAL = manual_do_app.Manual("EconomIA")  # O DOCS.md, para a Conversa e a ferramenta como_usar
