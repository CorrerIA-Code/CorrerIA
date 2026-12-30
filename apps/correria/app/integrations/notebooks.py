"""O Gemini Notebook: ligar e o resumo do mês."""
import time
from datetime import datetime

from integrations import apps
from ai import tools_correria as tools
from services import indicators
from integrations import notebook
from services import rounds
import context
from data import store
from services import config, round_steps, state
import settings
from board import now


def is_notebook_enabled(c=None):
    """Ligado no cartão, conectado e com o notebook escolhido."""
    return (c or config.load_config())["notebook_on"] and context.NB.is_ready()


def notebook_get(p):
    if not config.load_config()["notebook_on"]:
        raise ValueError("O Gemini Notebook está desligado.")
    if p == "/api/notebook/notebooks":  # os notebooks da conta, para escolher
        return {"notebooks": context.NB.notebooks()}
    raise LookupError("Não achei.")


def notebook_post(p, c):
    """Configurações › Integrações › Gemini Notebook. Os erros do Google voltam em frases (notebook.ErroNotebook, um ValueError)."""
    if p == "/api/notebook/desconectar":
        context.NB.disconnect()
        return state.app_state()
    if p == "/api/notebook/esquecer":  # o cliente também (para trocar de projeto do Google Cloud)
        context.NB.forget_client()
        return state.app_state()
    if not config.load_config()["notebook_on"]:
        raise ValueError("O Gemini Notebook está desligado.")
    if p == "/api/notebook/cliente":
        context.NB.save_client(c.get("client_id"), c.get("client_secret"))
    elif p == "/api/notebook/login":
        return {"url": context.NB.login_address()}
    elif p == "/api/notebook/concluir":
        context.NB.complete_login(c.get("endereco"))
        if not context.NB.is_ready():  # o primeiro notebook da conta já fica escolhido; sem nenhum, o cartão oferece o Criar
            nbs = context.NB.notebooks()
            if len(nbs) == 1:
                context.NB.choose(nbs[0]["id"])
    elif p == "/api/notebook/escolher":
        context.NB.choose(str(c.get("id") or ""))
    elif p == "/api/notebook/criar":
        context.NB.create_notebook(c.get("nome") or "Casa")
    elif p == "/api/notebook/enviar":
        if not isinstance(c.get("on"), bool):
            raise ValueError("Ligado ou desligado.")
        context.NB.enable(c.get("item"), c["on"])
    elif p == "/api/notebook/contar":
        context.NB.count_sources()
    else:
        raise LookupError("Não achei.")
    return state.app_state()


def notebook_apps():
    """Os apps ligados que podem mandar ao notebook (o recurso <app>.notebook do correria.json; sem ele, ligado)."""
    return [a["app"] for a in context.APPS.item_list() if apps.feature_enabled([a], f"{a['app']}.notebook")]


def month_summary(today, opens="O resumo que o CorrerIA manda ao Gemini Notebook todo dia 1"):
    """O Resumo do mês passado para o Gemini Notebook, em Markdown: de cada app ligado, o indicadores (ou o resumo, ou o agora), só com as
    ferramentas do que está ligado nele; e o do CorrerIA (as rondas, o Uso da IA e os apps, com os que não responderam). abre: a primeira
    frase, para o documento do Google."""
    a, m = notebook.last_month(today)
    month = f"{a}-{m:02d}"
    parts = [f"# {notebook.month_title(a, m)}", "", f"{opens} (feito em {today:%d/%m/%Y})."]
    with apps.of_home():  # O documento é da casa, seja quem for que mandou fazer
        item_list, muted_list = context.APPS.item_list(), []
    for ap in item_list:
        try:
            names = {f["nome"] for f in context.APPS.tools(ap)["ferramentas"] if apps.feature_enabled([ap], tools.only_with(ap, f))}
        except Exception:  # noqa: BLE001 (o app fora do ar fica de fora)
            muted_list.append(ap["nome"])
            continue
        name = next((n for n in ("indicadores", "resumo", "agora") if n in names), None)
        if not name:
            continue
        try:
            txt = context.APPS.use(ap, name, {}, None, "CorrerIA", timeout=30)
            v = now._read_json(txt)
            # O indicadores diz como a casa está agora, com os meses à parte: o mês do resumo vem primeiro, com o nome dele. Em frases, com os nomes
            # e as unidades da tela Gráficos (o as_text)
            num = indicators.clear(v, ap) if name == "indicadores" and isinstance(v, dict) and ("itens" in v or "mensal" in v) else None
        except Exception as e:  # noqa: BLE001
            settings.log(f"Resumo do mês: {ap['nome']} não respondeu ({e})")
            muted_list.append(ap["nome"])
            continue
        if num:
            body = indicators.as_text(num, month, today)
        else:  # sem o indicadores: o resumo ou o agora do app, como vier
            body = notebook.json_to_md(v) if isinstance(v, (dict, list)) else str(txt or "").strip()[:20000]
            body = body and f"### No dia {today:%d/%m/%Y}\n\n{body}"
        if body:
            parts += ["", f"## {ap['nome']}", "", body]
    c = config.load_config()
    own = [f"- Módulos ligados: {', '.join(x['nome'] for x in item_list) or 'nenhum'}"]
    if muted_list:
        own.append(f"- Sem resposta: {', '.join(muted_list)}")
    if config.enabled_rounds(c):
        done_list = {}
        for x in round_steps.rounds_history():
            if str(x.get("em") or "")[:7] == month:
                n = (rounds.ROUNDS.get(x.get("ronda")) or {}).get("nome") or str(x.get("ronda") or "")
                done_list[n] = done_list.get(n, 0) + 1
        own.append("- Rondas feitas: " + (", ".join(f"{k} ({v})" for k, v in sorted(done_list.items())) or "nenhuma"))
    if c["ia_on"]:
        days = store.USAGE.read().get("dias") or {}
        dm = [d for k, d in days.items() if str(k)[:7] == month and isinstance(d, dict)]
        own.append(f"- Uso da IA: {sum(int(d.get('chamadas') or 0) for d in dm)} chamadas, cerca de {sum(int(d.get('tokens') or 0) for d in dm)} tokens")
    parts += ["", "## CorrerIA", "", *own]
    return "\n".join(parts)


def notebook_iteration(current=None):
    """De minuto em minuto, a pasta de entrada dos apps e, no dia 1 a partir das 6 h, o Resumo do mês; uma vez por
    dia, os métodos da API (o Google liberou a leitura?)."""
    if not config.load_config()["notebook_on"] or not context.NB.is_connected():
        return
    context.NB.discover()
    if not context.NB.is_ready():
        return
    context.NB.scan(notebook_apps())
    current = current or datetime.now()
    title = context.NB.summary_right_away(current)
    if not title:
        return
    try:
        context.NB.do_send(title, month_summary(current), origin="resumo")
    except notebook.RetryError as e:  # o Google fora: de novo no próximo minuto
        settings.log("Gemini Notebook: o resumo do mês fica para depois:", e)
        return
    except notebook.NotebookError as e:  # cheio, ou recusado: fica dito no cartão, e não tenta de novo este mês
        context.NB.note_down(title, "resumo", "erro", "", str(e))
    context.NB.done_summary(current)


def notebook_loop():
    while True:
        try:
            notebook_iteration()
        except Exception as e:  # noqa: BLE001
            settings.log("Gemini Notebook:", e)
        time.sleep(60)
