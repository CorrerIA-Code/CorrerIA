"""As tabelas que mudam por fora (shared/live_tables.py): o imposto dos investimentos. O cartão Tabelas de Configurações › Dados mostra o dia de cada uma."""
import os

import settings
from services import investment_tax
from shared.live_tables import LiveTables

TAX = "investment-tax"
TITLES = {TAX: "Imposto dos investimentos"}  # O nome de cada uma para a pessoa

TABLES = LiveTables({TAX: investment_tax.check_table}, os.path.join(os.path.dirname(settings.WWW), "tables"), os.path.join(settings.DATA_DIR, "tabelas"), settings.log,
                    changed=lambda name: investment_tax.use_table(TABLES.data(name)))
investment_tax.use_table(TABLES.data(TAX))


def for_screen():
    """O que a tela recebe com os dados: a lista do cartão e a tabela com que ela faz a mesma conta."""
    return {"tables": TABLES.list(TITLES), "investment_tax": TABLES.data(TAX)}


def refresh_now():
    """O Atualizar agora."""
    done = TABLES.refresh(force=True)
    return {"changed": [TITLES[name] for name in done["changed"]], "failed": len(done["failed"]), **for_screen()}
