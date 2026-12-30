"""Os avisos no celular do GerencIA: as dicas, as faturas do e-mail, as oportunidades, as promoções, a luz e as horas."""
from shared import phone_notice
from shared.phone_notice import item_list  # noqa: F401


class Notices(phone_notice.Notices):
    APP, ICON_DEFAULT, SLUG, VARIABLE, GROUP, CHANNEL = "GerencIA", "mdi:wallet-outline", "gerencia", "GERENCIA_HOST", "gerencia-dicas", "Dicas de economia"


def app_address(host=None):
    return phone_notice.app_address(Notices.SLUG, Notices.VARIABLE, host)


def app_title(title):
    return phone_notice.app_title(Notices.APP, title)


def statements_text(items):
    """As faturas que chegaram por e-mail e já foram lidas."""
    return item_list([f"{x['de']}: {x['resumo']}" for x in items], "📧 Fatura do e-mail para conferir", "📧 Faturas do e-mail para conferir: {n}")


def tips_text(tips):
    """Quanto cada uma economiza por ano no plano anual."""
    from services.calc import fmt_brl  # noqa: PLC0415  (calc fica ao lado; evita importar no topo para os testes deste módulo)
    return item_list([f"{x['nome']}: {fmt_brl(x['real'], 0)} por ano no plano anual" for x in tips], "💡 Dica de economia", "💡 Dicas de economia: {n}")


def opportunities_text(rows):
    """Já escritas (oportunidades.linha_aviso: "Tesouro IPCA+ 2032: IPCA + 7,82%")."""
    return item_list(rows, "📈 Oportunidade de investimento", "📈 Oportunidades de investimento: {n}")


def promotions_text(rows):
    """Já escritas (promocoes.linha: "HBO Max: R$ 9,90 por mês por 3 meses (depois R$ 29,90)")."""
    return item_list(rows, "🏷️ Assinatura em promoção", "🏷️ Assinaturas em promoção: {n}")


def kwh_text(before, now, distributor=""):
    """O aviso do preço do kWh que mudou: "⚡ Preço da luz subiu" e o de antes e o de agora."""
    def r(v):
        integer, end = f"{v:.4f}".split(".")
        return f"R$ {integer},{end.rstrip('0').ljust(2, '0')}"
    who = f" ({distributor})" if distributor else ""
    return {"title": "⚡ Preço da luz subiu" if now > before else "⚡ Preço da luz baixou",
            "message": f"O kWh foi de {r(before)} para {r(now)}{who}. A conta de luz já usa o novo."}


def benefits_text(rows, n):
    """Uma linha por conta ou fixo ("Cartão Rex · Ana: Sala VIP, Frete grátis"); n: quantos benefícios."""
    return {**item_list(rows, "", ""), "title": "🎁 Benefício novo para conferir" if n == 1 else f"🎁 Benefícios novos para conferir: {n}"}


def hours_text():
    """O aviso para lançar as horas do dia (o toque abre o Horas trabalhadas)."""
    return {"title": "🕒 Horas de hoje", "message": "Faltam as horas de hoje. Toque para lançar."}
