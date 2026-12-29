"""As tabelas que mudam por fora (shared/live_tables.py): o imposto dos investimentos e o limite da educação no Imposto de renda. O cartão Tabelas de Configurações › Dados mostra o dia de cada uma."""
import os

import settings
from services import income_tax, investment_tax
from shared.live_tables import LiveTables

TAX, INCOME_TAX = "investment-tax", "income-tax"
TITLES = {TAX: "Imposto dos investimentos", INCOME_TAX: "Limite da educação no Imposto de renda"}  # O nome de cada uma para a pessoa
USERS = {TAX: investment_tax, INCOME_TAX: income_tax}

TABLES = LiveTables({name: user.check_table for name, user in USERS.items()}, os.path.join(os.path.dirname(settings.WWW), "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log,
                    changed=lambda name: USERS[name].use_table(TABLES.data(name)))
for _name, _user in USERS.items():
    _user.use_table(TABLES.data(_name))


def for_screen():
    """O que a tela recebe com os dados: a lista do cartão e a tabela com que ela faz a mesma conta."""
    return {"tables": TABLES.list(TITLES), "investment_tax": TABLES.data(TAX)}


def refresh_now():
    """O Atualizar agora."""
    done = TABLES.refresh(force=True)
    return {"changed": [TITLES[name] for name in done["changed"]], "failed": len(done["failed"]), **for_screen()}
