"""Os números e os gráficos."""
import json
from datetime import datetime

from services import ano_odisseia as ano_da_casa
from ai import ferramentas_odisseia as ferramentas
from reports import relatorio_odisseia as relatorio
from data import progress
from data import store
from integrations import home_assistant
import settings

# ---------------------------------------------------------------- a tela

def graficos(q):
    """Os números e os gráficos (q: o período, com de e ate no Outro, o tipo e, no Mostrar itens, itens=1), do jeito do
    relatorio.py. Uma data que não vale: ValueError, com o que vale."""
    um = lambda k: (q.get(k) or [""])[0]  # noqa: E731
    hoje = datetime.fromisoformat(settings.agora_iso()).date()
    return relatorio.dados(store.ler(), um("periodo"), um("tipo"), home_assistant.pessoas_tela(), hoje, um("itens") == "1", datetime.fromisoformat(settings.agora_iso()), progress.prog_ler(),
                           um("de"), um("ate"))


def indicadores(a):
    """A ferramenta indicadores do CorrerIA, em JSON (o relatorio.indicadores); com graficos, os de cada gráfico; Com o
    ano, só o resumo dele (o ano.py), para O ano da casa."""
    if a.get("ano") is not None:
        if type(a["ano"]) is not int or not 2000 <= a["ano"] <= 2100:
            raise ferramentas.ErroFerramenta("ano: use 4 números, como 2026.")
        return json.dumps(ano_da_casa.da_casa(store.ler(), a["ano"], home_assistant.pessoas(), progress.prog_ler(), datetime.fromisoformat(settings.agora_iso()).date()),
                          ensure_ascii=False, separators=(",", ":"))
    return json.dumps(relatorio.indicadores(store.ler(), home_assistant.pessoas(), datetime.fromisoformat(settings.agora_iso()).date(), progress.prog_ler(), a.get("graficos") is True),
                      ensure_ascii=False, separators=(",", ":"))
