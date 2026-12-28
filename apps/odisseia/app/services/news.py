"""As novidades dos jogos: conferir, guardar e avisar."""
import json
import os
import threading
import time
from datetime import datetime

from integrations import avisos
from ai import ia as IA
from services import novidades_jogos as NV
from services import regras as R
from shared import ws_ha
from ai import requests
from data import store
from integrations import home_assistant
from services import covers
from services import releases
import settings
from shared import arquivos

# ---------------------------------------------------------------- as Novidades dos jogos. As regras no novidades_jogos.py; aqui, o arquivo
# (/data/novidades.json, 600, gravado de uma vez), a IA (a de pesquisar na internet, contada no Uso da IA), a conferência de todos (numa thread, com
# o limite por vez), a sozinha (Conferir a cada) e o aviso no celular (avisos.py).

NOV_ARQ = os.path.join(settings.DATA_DIR, "novidades.json")
NOV_TRAVA = threading.Lock()
NOV_TICK = max(1, int(os.environ.get("ODISSEIA_NOV_TICK") or 1800))  # de quanto em quanto tempo olha se está na hora (s)
NOV_JOB = {"ativo": False, "feitos": 0, "total": 0, "com": 0, "erro": "", "fim": ""}
AVISOS = avisos.Avisos(lambda metodo, caminho, corpo=None: home_assistant.ha_get(caminho, timeout=15) if metodo == "GET" else home_assistant.ha_post(caminho, corpo, timeout=15),
                       lambda comando: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, comando), settings.log, simulado=None if settings.TOKEN else avisos.EXEMPLO)


def nov_agora():
    return datetime.fromisoformat(settings.agora_iso())


def nov_ler():
    try:
        with open(NOV_ARQ, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    for k in ("jogos", "acompanhar"):
        if not isinstance(d.get(k), dict):
            d[k] = {}
    if d.get("versao") == 1:
        NV.reler(d["jogos"], nov_agora())
    return d


def nov_gravar(d):
    d["versao"] = 2  # A 1 é a de antes do lida só quando aparece (NV.reler)
    arquivos.gravar(NOV_ARQ, json.dumps(d, ensure_ascii=False), 0o600)


def nov_precisa(d):
    if not d["ajustes"]["ia"]:
        raise requests.ia_erro("A IA está desligada no OdisseIA (Configurações › Integrações › IA).", 409)
    if not R.novidades_ligadas(d):
        raise requests.ia_erro("As Novidades dos jogos estão desligadas (Configurações › Opções › Novidades dos jogos).", 409)


def nov_jogos(d, dados=None):
    """Os jogos acompanhados (à vista: os tipos ligados e, sem guardar o que foi concluído, sem os jogados)."""
    esc = (dados or nov_ler())["acompanhar"]
    guarda = R.guarda_concluidos(d)
    return [t for t in R.visiveis(d) if NV.acompanhado(t, esc.get(t["id"]), guarda)]


def nov_novas(d, dados=None):
    """As novidades por ler, {id do jogo: quantas}, dos jogos acompanhados: o cartão Novidades para ler do Agora e o
    número ao lado dele (vão no estado, no /api/rev e nas rotas das novidades) e a ferramenta agora. Desligadas: nada."""
    if not R.novidades_ligadas(d):
        return {}
    dados = dados or nov_ler()
    conta = ((t["id"], NV.novas(dados["jogos"].get(t["id"]))) for t in nov_jogos(d, dados))
    return {i: n for i, n in conta if n}


def nov_pedir(t):
    """O que a IA (com a busca na web) acha das novidades do jogo, conferido. Simulada: as novidades de exemplo."""
    hoje = nov_agora().date()
    instr = NV.prompt(t, hoje)
    requests.ia_ent(store.ler(), "pesquisa")  # A de conversar pelo CorrerIA não pesquisa na internet: para aqui, com o texto
    if requests.IA_MOCK:
        dados = NV.mock(hoje)
        requests.USO.registrar("novidades", len(instr), len(json.dumps(dados)), 0.0, None, ia="ai_task.simulada")
    else:
        dados = IA.extrair_json(requests.ia_chamar("novidades", instr, "pesquisa"))
    try:
        return NV.limpar(dados, hoje)
    except NV.SemBusca:
        raise requests.ia_erro("A IA respondeu sem usar a busca na web. Escolha em Integrações › IA, «Para pesquisar na internet», uma IA que pesquisa (como o Google Gemini).") from None


def nov_buscar(tid, forcar=False):
    """As novidades de um jogo: as guardadas, se conferidas há menos de 3 dias (sem forcar), ou as da IA agora."""
    d = store.ler()
    nov_precisa(d)
    t = next((x for x in R.visiveis(d) if x["id"] == tid and x["tipo"] == "jogo"), None)
    if not t:
        raise ValueError("Esse jogo não está na lista.")
    g = nov_ler()["jogos"].get(tid)
    if g and not forcar and NV.fresco(g, nov_agora()):
        return g
    achou = nov_pedir(t)
    agora = settings.agora_iso()
    with NOV_TRAVA:
        dados = nov_ler()
        g = NV.marcar(dados["jogos"].get(tid), achou, agora)
        g.update(at=agora, nome=t["nome"])
        dados["jogos"][tid] = g
        nov_gravar(dados)
    return g


def nov_mudar(corpo):
    """Acompanhar ou Deixar de fora um jogo (sim: true ou false), apagar novidades encontradas e marcar visto."""
    d = store.ler()
    nov_precisa(d)
    tid, acao = str(corpo.get("id") or ""), corpo.get("acao")
    if not any(t["id"] == tid and t["tipo"] == "jogo" for t in R.visiveis(d)):
        raise ValueError("Esse jogo não está na lista.")
    with NOV_TRAVA:
        dados = nov_ler()
        if acao == "acompanhar":
            if not isinstance(corpo.get("sim"), bool):
                raise ValueError("sim: true (Acompanhar) ou false (Deixar de fora).")
            dados["acompanhar"][tid] = corpo["sim"]
        elif acao == "apagar":
            dados["jogos"].pop(tid, None)
        elif tid in dados["jogos"]:
            NV.visto(dados["jogos"][tid])
        nov_gravar(dados)
    return nov_estado()


def nov_estado():
    """A tela (Pesquisas da IA › Novidades e a ficha do jogo): cada jogo à vista, se é acompanhado e o que foi achado."""
    d = store.ler()
    dados = nov_ler()
    guarda = R.guarda_concluidos(d)
    jogos = [{"id": t["id"], "acompanhado": NV.acompanhado(t, dados["acompanhar"].get(t["id"]), guarda),
              "escolha": dados["acompanhar"].get(t["id"]), "res": dados["jogos"].get(t["id"])}
             for t in R.visiveis(d) if t["tipo"] == "jogo"]
    return {"ligada": R.novidades_ligadas(d), "jogos": jogos, "novas": nov_novas(d, dados), "job": dict(NOV_JOB), "ultima": dados.get("ultima"),
            "limite": NV.LIMITE, "cache_dias": NV.CACHE_DIAS}


def nov_conferir(auto=False, todos=False):
    """A conferência dos acompanhados (Os que faltam, ou a sozinha): os que não foram conferidos há 3 dias, até o limite, os mais antigos primeiro. O
    Todos (todos=True) confere de novo também os de há pouco, ainda até o limite. No fim, a sozinha avisa no celular quem recebe (com o Avisar
    ligado)."""
    d = store.ler()
    nov_precisa(d)
    dados = nov_ler()
    lista = NV.fila(nov_jogos(d, dados), dados["jogos"], nov_agora(), forcar=todos)
    NOV_JOB.update(ativo=True, feitos=0, total=len(lista), com=0, erro="", fim="")
    achados = []
    try:
        for t in lista:
            try:
                g = nov_buscar(t["id"], forcar=True)
            except IA.ErroIA as e:
                NOV_JOB["erro"] = str(e)
                if getattr(e, "parou", False) or getattr(e, "status", 0) == 409:
                    break  # sem a IA agora: os outros ficam para a próxima
                continue
            finally:
                NOV_JOB["feitos"] += 1
            novas = [n for n in g["novidades"] if n.get("nova") and n["desde"] == g["at"]]
            if novas:
                NOV_JOB["com"] += 1
                achados.append((t["nome"], novas))
        with NOV_TRAVA:
            dados = nov_ler()
            dados["ultima"] = {"at": settings.agora_iso(), "jogos": NOV_JOB["feitos"], "com": NOV_JOB["com"], "auto": auto}
            nov_gravar(dados)
        if auto:
            nov_avisar(achados)
    finally:
        NOV_JOB.update(ativo=False, fim=settings.agora_iso())
    return dict(NOV_JOB)


def nov_comecar(todos=False):
    """O Todos e o Os que faltam da tela: a conferência numa thread (a tela pergunta como vai)."""
    nov_precisa(store.ler())
    with NOV_TRAVA:
        if NOV_JOB["ativo"]:
            raise ValueError("Já estou conferindo: espere terminar.")
        NOV_JOB.update(ativo=True, feitos=0, total=0, com=0, erro="", fim="")
    threading.Thread(target=nov_conferir_seguro, kwargs={"todos": todos}, daemon=True).start()
    return nov_estado()


def nov_limpar():
    """O Limpar das Pesquisas da IA apaga as novidades achadas de todos os jogos. O Acompanhar e o Deixar de fora ficam, e a última conferência
    também (a sozinha segue no mesmo dia)."""
    nov_precisa(store.ler())
    with NOV_TRAVA:
        if NOV_JOB["ativo"]:
            raise ValueError("Estou conferindo agora: espere terminar para limpar.")
        dados = nov_ler()
        dados["jogos"] = {}
        nov_gravar(dados)
    return nov_estado()


def nov_conferir_seguro(auto=False, todos=False):
    try:
        nov_conferir(auto, todos)
    except Exception as e:  # noqa: BLE001 (a thread nunca cai sem dizer)
        NOV_JOB.update(ativo=False, erro=str(e), fim=settings.agora_iso())
        settings.log("Novidades:", e)


def nov_avisar(achados, para=None, teste=False):
    """Um aviso por conferência, para quem recebe (Quem recebe), com os jogos que tiveram novidade nova (com o Só as grandes,
    só temporada, expansão e fim dos servidores). Ninguém escolhido ou o Avisar desligado: nada. Devolve quantos celulares."""
    a = store.ler()["ajustes"]
    if not teste and not a["nov_aviso"]:
        return 0
    texto = NV.aviso(achados, a["nov_grandes"] and not teste)
    para = para if para is not None else a["nov_para"]
    if not texto or not para:
        return 0
    try:
        ps = {p["id"]: p for p in AVISOS.pessoas()}
    except (*covers.ERROS, IA.ErroIA, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    alvos = list(dict.fromkeys(c for pid in para for c in (ps.get(pid) or {}).get("celulares", [])))
    return AVISOS.enviar(alvos, texto, "odisseia-novidades", "/pesquisas") if alvos else 0


def nov_pessoas(usuario):
    """Quem recebe: as pessoas da casa, quem tem celular e quem está na tela (o Testar no meu celular)."""
    return {"pessoas": [{"id": p["id"], "nome": p["nome"], "celular": bool(p["celulares"]), "eu": bool(usuario) and p["user_id"] == usuario}
                        for p in AVISOS.pessoas()]}


def nov_testar(usuario):
    """Testar no meu celular: o aviso de exemplo para quem está na tela."""
    nov_precisa(store.ler())
    eu_ = releases.eu_com_celular(usuario)
    n = nov_avisar([("Jogo de exemplo", [{"tipo": "temporada", "titulo": "Temporada nova (teste)"}])], [eu_["id"]], teste=True)
    if not n:
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"celulares": n}


def nov_volta(agora=None):
    """Conferir sozinho: na hora (Conferir a cada, a partir do Horário), confere os acompanhados e avisa."""
    d = store.ler()
    if not R.novidades_ligadas(d) or NOV_JOB["ativo"]:
        return False
    agora = agora or nov_agora()
    with NOV_TRAVA:
        dados = nov_ler()
        if not NV.devido(d["ajustes"], dados, agora):
            return False
        dados["tentativa"] = agora.isoformat(timespec="seconds")
        nov_gravar(dados)
    nov_conferir_seguro(auto=True)
    return True


def laco_novidades():
    while True:
        time.sleep(NOV_TICK)
        for nome, volta in (("Novidades:", nov_volta), ("Aviso do que sai:", releases.sai_volta)):  # E o aviso do que sai hoje
            try:
                volta()
            except Exception as e:  # noqa: BLE001 (o laço nunca para)
                settings.log(nome, e)


def nov_texto(a):
    """A ferramenta novidades (o CorrerIA e a Conversa): as opções e o que foi achado; com jogo, só o dele, e com buscar,
    procura agora (o conferido nos últimos 3 dias vale)."""
    d = store.ler()
    nov_precisa(d)
    dados = nov_ler()
    if a.get("jogo"):
        t = R.achar({"titulos": [x for x in R.visiveis(d) if x["tipo"] == "jogo"]}, a["jogo"])
        jogos = [(t, nov_buscar(t["id"], forcar=False) if a.get("buscar") else dados["jogos"].get(t["id"]))]
    elif a.get("buscar"):
        raise ValueError("Diga qual jogo buscar (o id ou o nome).")
    else:
        jogos = [(t, dados["jogos"].get(t["id"])) for t in nov_jogos(d, dados)]
    nomes = {p["id"]: p["nome"] for p in home_assistant.pessoas()}
    return NV.texto(jogos, d["ajustes"], [nomes.get(p, p[7:]) for p in d["ajustes"]["nov_para"]])
