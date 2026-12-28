"""Os avisos no celular do GerencIA: as dicas, as faturas do e-mail, as oportunidades, as promoções, a luz e as horas."""
from shared import aviso_celular
from shared.aviso_celular import aparelhos, celulares, lista, PESSOA_RE, slug  # noqa: F401


class Avisos(aviso_celular.Avisos):
    APP, ICONE, SLUG, VARIAVEL, GRUPO, CANAL = "GerencIA", "mdi:wallet-outline", "gerencia", "GERENCIA_HOST", "gerencia-dicas", "Dicas de economia"


def endereco_app(host=None):
    return aviso_celular.endereco_app(Avisos.SLUG, Avisos.VARIAVEL, host)


def titulo_do_app(titulo):
    return aviso_celular.titulo_do_app(Avisos.APP, titulo)


def texto_faturas(itens):
    """As faturas que chegaram por e-mail e já foram lidas."""
    return lista([f"{x['de']}: {x['resumo']}" for x in itens], "📧 Fatura do e-mail para conferir", "📧 Faturas do e-mail para conferir: {n}")


def texto_dicas(dicas):
    """Quanto cada uma economiza por ano no plano anual."""
    from services.calc import fmt_brl  # noqa: PLC0415  (calc fica ao lado; evita importar no topo para os testes deste módulo)
    return lista([f"{x['nome']}: {fmt_brl(x['real'], 0)} por ano no plano anual" for x in dicas], "💡 Dica de economia", "💡 Dicas de economia: {n}")


def texto_oportunidades(linhas):
    """Já escritas (oportunidades.linha_aviso: "Tesouro IPCA+ 2032: IPCA + 7,82%")."""
    return lista(linhas, "📈 Oportunidade de investimento", "📈 Oportunidades de investimento: {n}")


def texto_promocoes(linhas):
    """Já escritas (promocoes.linha: "HBO Max: R$ 9,90 por mês por 3 meses (depois R$ 29,90)")."""
    return lista(linhas, "🏷️ Assinatura em promoção", "🏷️ Assinaturas em promoção: {n}")


def texto_kwh(antes, agora, distribuidora=""):
    """O aviso do preço do kWh que mudou: "⚡ Preço da luz subiu" e o de antes e o de agora."""
    def r(v):
        inteiro, fim = f"{v:.4f}".split(".")
        return f"R$ {inteiro},{fim.rstrip('0').ljust(2, '0')}"
    quem = f" ({distribuidora})" if distribuidora else ""
    return {"title": "⚡ Preço da luz subiu" if agora > antes else "⚡ Preço da luz baixou",
            "message": f"O kWh foi de {r(antes)} para {r(agora)}{quem}. A conta de luz já usa o novo."}


def texto_beneficios(linhas, n):
    """Uma linha por conta ou fixo ("Cartão Rex · Ana: Sala VIP, Frete grátis"); n: quantos benefícios."""
    return {**lista(linhas, "", ""), "title": "🎁 Benefício novo para conferir" if n == 1 else f"🎁 Benefícios novos para conferir: {n}"}


def texto_horas():
    """O aviso para lançar as horas do dia (o toque abre o Horas trabalhadas)."""
    return {"title": "🕒 Horas de hoje", "message": "Faltam as horas de hoje. Toque para lançar."}
