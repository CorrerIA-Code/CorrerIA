"""As tabelas que mudam por fora (shared/live_tables.py): o imposto dos investimentos, o limite da educação no Imposto de renda, as frases dos avisos dos bancos, as datas dos feriados, a hora mais cara da luz,
o prazo de reembolso do plano de saúde, o IOF da compra no exterior, a regra da poupança, os endereços das taxas do Tesouro Direto, das cotas da CVM e dos preços da luz, os bancos comuns, as assinaturas e os nomes sugeridos de milhas e de níveis de conta. O cartão Tabelas de Configurações › Dados mostra o dia das que estão em TITLES."""
import os
from datetime import date

import settings
from integrations import brasilapi
from services import benefit_math, calc, card_iof, holidays, income_tax, investment_tax, known_banks, mail_servers, peak_hours, purchase_notices, refund, savings_rule, starting_rates, subscription_list, unread_notices
from shared import ai_errors, api_versions, browser_agent, suggested_names
from shared.live_tables import LiveTables, check_addresses
from shared.outside_pages import check_pages

TAX, INCOME_TAX, NOTICES, HOLIDAYS, PEAK_HOURS, HEALTH_PLAN, BANKS, SUBSCRIPTIONS = "investment-tax", "income-tax", "bank-notices", "holidays", "peak-hours", "health-plan", "banks", "subscriptions"
ADDRESSES, DOMAINS = "service-addresses", {"treasury_today": "tesourodireto.com.br", "treasury_dataset": "tesourotransparente.gov.br",
                                             "cvm_daily": "cvm.gov.br", "cvm_registry": "cvm.gov.br", "cvm_fund_page": "gov.br",
                                             "aneel_rates": "aneel.gov.br", "aneel_flags": "aneel.gov.br",
                                             "brasilapi": "brasilapi.com.br", "bcb_series": "bcb.gov.br", "bcb_ptax": "bcb.gov.br"}
TITLES = {TAX: "Imposto dos investimentos", INCOME_TAX: "Limite da educação no Imposto de renda", NOTICES: "Avisos dos bancos", HOLIDAYS: "Feriados nacionais", PEAK_HOURS: "Hora mais cara da luz",
          HEALTH_PLAN: "Reembolso do plano de saúde", card_iof.TABLE: "IOF da compra no exterior",
          savings_rule.TABLE: "Regra da poupança", BANKS: "Bancos mais comuns", SUBSCRIPTIONS: "Assinaturas", starting_rates.TABLE: "Índices de partida",
          mail_servers.TABLE: "Servidores de e-mail", suggested_names.TABLE: "Milhas e níveis de conta"}  # O nome de cada uma para a pessoa
PAGES = {"health_expenses": "gov.br"}  # as que a tela só abre


def check_services(data):
    check_addresses(data, DOMAINS)
    check_pages(data, PAGES)
    central_bank_series(data)


def central_bank_series(data=None):
    """O número de cada série no Banco Central: {selic, cdi, ipca, tr, poupanca}."""
    series = (TABLES.data(ADDRESSES) if data is None else data).get("bcb_series_numbers")
    if not isinstance(series, dict) or not all(type(series.get(k)) is int and series[k] > 0 for k in ("selic", "cdi", "ipca", "tr", "poupanca")):
        raise ValueError("as séries do Banco Central")
    return series


CHECK = {api_versions.TABLE: api_versions.check_table, mail_servers.TABLE: mail_servers.check_table, TAX: investment_tax.check_table, INCOME_TAX: income_tax.check_table, NOTICES: unread_notices.check_table, HOLIDAYS: holidays.check_table, PEAK_HOURS: peak_hours.check_table,
         HEALTH_PLAN: refund.check_table, card_iof.TABLE: card_iof.check_table, savings_rule.TABLE: savings_rule.check_table, suggested_names.TABLE: suggested_names.check_table,
         BANKS: known_banks.check_table, SUBSCRIPTIONS: subscription_list.check_table, starting_rates.TABLE: starting_rates.check_table, browser_agent.TABLE: browser_agent.check_table, ai_errors.TABLE: ai_errors.check_table, ADDRESSES: check_services}
USE = {api_versions.TABLE: api_versions.use_table, mail_servers.TABLE: mail_servers.use_table, TAX: investment_tax.use_table, INCOME_TAX: income_tax.use_table, NOTICES: purchase_notices.use_table, HOLIDAYS: holidays.use_table, PEAK_HOURS: peak_hours.use_table,
       HEALTH_PLAN: refund.use_table, card_iof.TABLE: card_iof.use_table, savings_rule.TABLE: savings_rule.use_table,
       BANKS: brasilapi.use_table, SUBSCRIPTIONS: subscription_list.use_table,
       starting_rates.TABLE: starting_rates.use_table, browser_agent.TABLE: browser_agent.use_table, ai_errors.TABLE: ai_errors.use_table, suggested_names.TABLE: benefit_math.use_names}

TABLES = LiveTables(CHECK, os.path.join(os.path.dirname(settings.WWW), "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log, changed=lambda name: name in USE and USE[name](TABLES.data(name)))
for _name, _use in USE.items():
    _use(TABLES.data(_name))


def address(name):
    """O endereço de um serviço de fora que a pessoa não escolhe."""
    return TABLES.data(ADDRESSES)[name]


def for_screen():
    """O que a tela recebe com os dados: a lista do cartão e as tabelas com que ela faz a mesma conta."""
    return {"tables": TABLES.list(TITLES), "investment_tax": TABLES.data(TAX), "holiday_rules": TABLES.data(HOLIDAYS), "health_plan": TABLES.data(HEALTH_PLAN), "savings_rule": TABLES.data(savings_rule.TABLE), "suggested_names": TABLES.data(suggested_names.TABLE),
            "common_banks": TABLES.data(BANKS), "mail_servers": TABLES.data(mail_servers.TABLE)}


def numbers_for_ai():
    """Os números que o manual manda olhar em Tabelas, para a IA que responde por ele."""
    today = date.today()
    limit, year = income_tax.education_limit(today.year)
    iof = str(card_iof.rate(today.isoformat())).replace(".", ",")
    return (f"{investment_tax.describe_table()} Imposto de renda: a educação abate até {calc.fmt_brl(limit)} por pessoa no ano, pela regra de {year}. "
            f"Reembolso do plano de saúde: {refund.plan_days()} dias. IOF da compra no exterior: {iof}%.")


def refresh_now():
    """O Atualizar agora."""
    done = TABLES.refresh(force=True)
    return {"changed": [TITLES[name] for name in done["changed"] if name in TITLES], "failed": len(done["failed"]), **for_screen()}
