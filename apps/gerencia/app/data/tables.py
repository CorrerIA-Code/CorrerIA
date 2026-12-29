"""As tabelas que mudam por fora (shared/live_tables.py): o imposto dos investimentos, o limite da educação no Imposto de renda, as frases dos avisos dos bancos, as datas dos feriados e a hora mais cara da luz. O cartão Tabelas de Configurações › Dados mostra o dia de cada uma."""
import os

import settings
from services import holidays, income_tax, investment_tax, peak_hours, purchase_notices, unread_notices
from shared.live_tables import LiveTables

TAX, INCOME_TAX, NOTICES, HOLIDAYS, PEAK_HOURS = "investment-tax", "income-tax", "bank-notices", "holidays", "peak-hours"
TITLES = {TAX: "Imposto dos investimentos", INCOME_TAX: "Limite da educação no Imposto de renda", NOTICES: "Avisos dos bancos", HOLIDAYS: "Feriados nacionais", PEAK_HOURS: "Hora mais cara da luz"}  # O nome de cada uma para a pessoa
CHECK = {TAX: investment_tax.check_table, INCOME_TAX: income_tax.check_table, NOTICES: unread_notices.check_table, HOLIDAYS: holidays.check_table, PEAK_HOURS: peak_hours.check_table}
USE = {TAX: investment_tax.use_table, INCOME_TAX: income_tax.use_table, NOTICES: purchase_notices.use_table, HOLIDAYS: holidays.use_table, PEAK_HOURS: peak_hours.use_table}

TABLES = LiveTables(CHECK, os.path.join(os.path.dirname(settings.WWW), "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log, changed=lambda name: USE[name](TABLES.data(name)))
for _name, _use in USE.items():
    _use(TABLES.data(_name))


def for_screen():
    """O que a tela recebe com os dados: a lista do cartão e as tabelas com que ela faz a mesma conta."""
    return {"tables": TABLES.list(TITLES), "investment_tax": TABLES.data(TAX), "holiday_rules": TABLES.data(HOLIDAYS)}


def refresh_now():
    """O Atualizar agora."""
    done = TABLES.refresh(force=True)
    return {"changed": [TITLES[name] for name in done["changed"]], "failed": len(done["failed"]), **for_screen()}
