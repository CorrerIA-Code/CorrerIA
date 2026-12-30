"""Os números e os gráficos."""
import json
from datetime import datetime

from services import year_odisseia as home_year
from ai import tools_odisseia as tools
from reports import report_odisseia as report
from data import progress
from data import store
from integrations import home_assistant
import settings

# ---------------------------------------------------------------- a tela

def charts(q, d=None):
    """Os números e os gráficos (q: o período, com de e ate no Outro, o tipo e, no Mostrar itens, itens=1), do jeito do
    relatorio.py. Uma data que não vale: ValueError, com o que vale. d: a casa que já foi lida."""
    one = lambda k: (q.get(k) or [""])[0]  # noqa: E731
    today = datetime.fromisoformat(settings.now_iso()).date()
    return report.data(store.read() if d is None else d, one("periodo"), one("tipo"), home_assistant.screen_people(), today, one("itens") == "1", datetime.fromisoformat(settings.now_iso()), progress.progress_read(),
                           one("de"), one("ate"))


def indicators(a):
    """A ferramenta indicadores do CorrerIA, em JSON (o relatorio.indicadores); com graficos, os de cada gráfico; Com o
    ano, só o resumo dele (o ano.py), para O ano da casa."""
    if a.get("ano") is not None:
        if type(a["ano"]) is not int or not 2000 <= a["ano"] <= 2100:
            raise tools.ToolError("ano: use 4 números, como 2026.")
        return json.dumps(home_year.of_home(store.read(), a["ano"], home_assistant.people_list(), progress.progress_read(), datetime.fromisoformat(settings.now_iso()).date()),
                          ensure_ascii=False, separators=(",", ":"))
    return json.dumps(report.indicators(store.read(), home_assistant.people_list(), datetime.fromisoformat(settings.now_iso()).date(), progress.progress_read(), a.get("graficos") is True),
                      ensure_ascii=False, separators=(",", ":"))
