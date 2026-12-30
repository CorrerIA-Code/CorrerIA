"""Os avisos no celular do EconomIA: as lojas e os benefícios novos, e o item da lista que baixou de preço."""
from shared import phone_notice
from shared.phone_notice import item_list  # noqa: F401


class Notices(phone_notice.Notices):
    APP, ICON_DEFAULT, SLUG, VARIABLE, GROUP, CHANNEL = "EconomIA", "mdi:receipt-text-outline", "ofertas-do-bairro", "ECONOMIA_HOST", "economia-lojas", "Lojas"


def app_address(host=None):
    return phone_notice.app_address(Notices.SLUG, Notices.VARIABLE, host)


def app_title(title):
    return phone_notice.app_title(Notices.APP, title)


def stores_text(names):
    return item_list(names, "🏪 Loja nova perto de casa", "🏪 Lojas novas perto de casa: {n}")


def benefits_text(rows):
    """Uma linha por loja («Loja: Clube · o benefício»)."""
    return item_list(rows, "🎁 Benefício novo de clube", "🎁 Benefícios novos de clube: {n} lojas")


def dropped_text(rows):
    """Até 3 («Item: R$ 0,00 em Loja, 12% abaixo da média»)."""
    return item_list(rows, "📉 Item da lista baixou de preço", "📉 Itens da lista baixaram de preço: {n}", 3)
