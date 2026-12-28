"""O Gemini Notebook: ligar e o resumo do mês."""
import time
from datetime import datetime

from integrations import apps
from ai import ferramentas
from services import indicadores
from integrations import notebook
from services import rondas
import context
from data import store
from services import config, round_steps, state
import settings
from board import now


def notebook_ligado(c=None):
    """Ligado no cartão, conectado e com o notebook escolhido."""
    return (c or config.ler_config())["notebook_on"] and context.NB.pronto()


def notebook_get(p):
    if not config.ler_config()["notebook_on"]:
        raise ValueError("O Gemini Notebook está desligado.")
    if p == "/api/notebook/notebooks":  # os notebooks da conta, para escolher
        return {"notebooks": context.NB.notebooks()}
    raise LookupError("Não achei.")


def notebook_post(p, c):
    """Configurações › Integrações › Gemini Notebook. Os erros do Google voltam em frases (notebook.ErroNotebook, um ValueError)."""
    if p == "/api/notebook/desconectar":
        context.NB.desconectar()
        return state.estado()
    if p == "/api/notebook/esquecer":  # o cliente também (para trocar de projeto do Google Cloud)
        context.NB.esquecer_cliente()
        return state.estado()
    if not config.ler_config()["notebook_on"]:
        raise ValueError("O Gemini Notebook está desligado.")
    if p == "/api/notebook/cliente":
        context.NB.salvar_cliente(c.get("client_id"), c.get("client_secret"))
    elif p == "/api/notebook/login":
        return {"url": context.NB.endereco_login()}
    elif p == "/api/notebook/concluir":
        context.NB.concluir_login(c.get("endereco"))
        if not context.NB.pronto():  # o primeiro notebook da conta já fica escolhido; sem nenhum, o cartão oferece o Criar
            nbs = context.NB.notebooks()
            if len(nbs) == 1:
                context.NB.escolher(nbs[0]["id"])
    elif p == "/api/notebook/escolher":
        context.NB.escolher(str(c.get("id") or ""))
    elif p == "/api/notebook/criar":
        context.NB.criar_notebook(c.get("nome") or "Casa")
    elif p == "/api/notebook/enviar":
        if not isinstance(c.get("on"), bool):
            raise ValueError("Ligado ou desligado.")
        context.NB.ligar(c.get("item"), c["on"])
    elif p == "/api/notebook/contar":
        context.NB.contar_fontes()
    else:
        raise LookupError("Não achei.")
    return state.estado()


def apps_do_notebook():
    """Os apps ligados que podem mandar ao notebook (o recurso <app>.notebook do correria.json; sem ele, ligado)."""
    return [a["app"] for a in context.APPS.lista() if apps.recurso_ligado([a], f"{a['app']}.notebook")]


def resumo_do_mes(hoje, abre="O resumo que o CorrerIA manda ao Gemini Notebook todo dia 1"):
    """O Resumo do mês passado para o Gemini Notebook, em Markdown: de cada app ligado, o indicadores (ou o resumo,
    ou o agora), só com as ferramentas do que está ligado nele; e o do CorrerIA (as rondas, o Uso da IA e os apps, com os que
    não responderam: antes, o app só sumia do resumo). abre: a primeira frase, para o documento do Google."""
    a, m = notebook.mes_passado(hoje)
    mes = f"{a}-{m:02d}"
    partes = [f"# {notebook.titulo_do_mes(a, m)}", "", f"{abre} (feito em {hoje:%d/%m/%Y})."]
    with apps.da_casa():  # O documento é da casa, seja quem for que mandou fazer
        lista, mudos = context.APPS.lista(), []
    for ap in lista:
        try:
            nomes = {f["nome"] for f in context.APPS.ferramentas(ap)["ferramentas"] if apps.recurso_ligado([ap], ferramentas.so_com(ap, f))}
        except Exception:  # noqa: BLE001 (o app fora do ar fica de fora)
            mudos.append(ap["nome"])
            continue
        nome = next((n for n in ("indicadores", "resumo", "agora") if n in nomes), None)
        if not nome:
            continue
        try:
            txt = context.APPS.usar(ap, nome, {}, None, "CorrerIA", timeout=30)
            v = now._ler_json(txt)
            # O indicadores diz como a casa está agora, com os meses à parte: o mês do resumo vem primeiro, com o nome dele. Em frases, com os nomes
            # e as unidades da tela Gráficos (o em_texto)
            num = indicadores.limpar(v, ap) if nome == "indicadores" and isinstance(v, dict) and ("itens" in v or "mensal" in v) else None
        except Exception as e:  # noqa: BLE001
            settings.log(f"Resumo do mês: {ap['nome']} não respondeu ({e})")
            mudos.append(ap["nome"])
            continue
        if num:
            corpo = indicadores.em_texto(num, mes, hoje)
        else:  # o app de antes, sem o indicadores: o resumo ou o agora dele, como vier
            corpo = notebook.json_para_md(v) if isinstance(v, (dict, list)) else str(txt or "").strip()[:20000]
            corpo = corpo and f"### No dia {hoje:%d/%m/%Y}\n\n{corpo}"
        if corpo:
            partes += ["", f"## {ap['nome']}", "", corpo]
    c = config.ler_config()
    proprio = [f"- Apps ligados: {', '.join(x['nome'] for x in lista) or 'nenhum'}"]
    if mudos:
        proprio.append(f"- Sem resposta: {', '.join(mudos)}")
    if config.rondas_ligadas(c):
        feitas = {}
        for x in round_steps.historico_rondas():
            if str(x.get("em") or "")[:7] == mes:
                n = (rondas.RONDAS.get(x.get("ronda")) or {}).get("nome") or str(x.get("ronda") or "")
                feitas[n] = feitas.get(n, 0) + 1
        proprio.append("- Rondas feitas: " + (", ".join(f"{k} ({v})" for k, v in sorted(feitas.items())) or "nenhuma"))
    if c["ia_on"]:
        dias = store.USO.ler().get("dias") or {}
        dm = [d for k, d in dias.items() if str(k)[:7] == mes and isinstance(d, dict)]
        proprio.append(f"- Uso da IA: {sum(int(d.get('chamadas') or 0) for d in dm)} chamadas, cerca de {sum(int(d.get('tokens') or 0) for d in dm)} tokens")
    partes += ["", "## CorrerIA", "", *proprio]
    return "\n".join(partes)


def rodada_notebook(agora=None):
    """De minuto em minuto, a pasta de entrada dos apps e, no dia 1 a partir das 6 h, o Resumo do mês; uma vez por
    dia, os métodos da API (o Google liberou a leitura?)."""
    if not config.ler_config()["notebook_on"] or not context.NB.conectado():
        return
    context.NB.descobrir()
    if not context.NB.pronto():
        return
    context.NB.varrer(apps_do_notebook())
    agora = agora or datetime.now()
    titulo = context.NB.resumo_na_hora(agora)
    if not titulo:
        return
    try:
        context.NB.mandar(titulo, resumo_do_mes(agora), origem="resumo")
    except notebook.ErroDeNovo as e:  # o Google fora: de novo no próximo minuto
        settings.log("Gemini Notebook: o resumo do mês fica para depois:", e)
        return
    except notebook.ErroNotebook as e:  # cheio, ou recusado: fica dito no cartão, e não tenta de novo este mês
        context.NB.anotar(titulo, "resumo", "erro", "", str(e))
    context.NB.resumo_feito(agora)


def laco_notebook():
    while True:
        try:
            rodada_notebook()
        except Exception as e:  # noqa: BLE001
            settings.log("Gemini Notebook:", e)
        time.sleep(60)
