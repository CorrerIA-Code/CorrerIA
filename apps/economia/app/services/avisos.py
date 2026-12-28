"""Os avisos no celular do EconomIA: as lojas e os benefícios novos, e o item da lista que baixou de preço."""
from shared import aviso_celular
from shared.aviso_celular import aparelhos, celulares, lista, PESSOA_RE, slug  # noqa: F401


class Avisos(aviso_celular.Avisos):
    APP, ICONE, SLUG, VARIAVEL, GRUPO, CANAL = "EconomIA", "mdi:receipt-text-outline", "ofertas-do-bairro", "ECONOMIA_HOST", "economia-lojas", "Lojas"


def endereco_app(host=None):
    return aviso_celular.endereco_app(Avisos.SLUG, Avisos.VARIAVEL, host)


def titulo_do_app(titulo):
    return aviso_celular.titulo_do_app(Avisos.APP, titulo)


def texto_lojas(nomes):
    return lista(nomes, "🏪 Loja nova perto de casa", "🏪 Lojas novas perto de casa: {n}")


def texto_beneficios(linhas):
    """Uma linha por loja («Loja: Clube · o benefício»)."""
    return lista(linhas, "🎁 Benefício novo de clube", "🎁 Benefícios novos de clube: {n} lojas")


def texto_baixou(linhas):
    """Até 3 («Item: R$ 0,00 em Loja, 12% abaixo da média»)."""
    return lista(linhas, "📉 Item da lista baixou de preço", "📉 Itens da lista baixaram de preço: {n}", 3)
