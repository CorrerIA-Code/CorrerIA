"""Os streamings da casa: o que entrou, o que vai sair e a continuação das sagas."""
import http.client
import json
import os
import threading
import time
from datetime import date, datetime, timedelta

from ai import ai_odisseia as IA
from services import title_rules as R
from services import sagas as SG
from services import leaving_soon as SD
from integrations import streaming_services as ST
from data import store
from integrations import catalogs
from services import covers
from services import news
from services import releases
from services import search
from services import stores
from services import streaming_list
import settings
from shared import safe_files

# ---------------------------------------------------------------- Os streamings da casa
STREAMINGS_TICK = max(1, int(os.environ.get("ODISSEIA_STREAMINGS_TICK") or 600))
GERENCIA_FALHA = {"dito": False}
ENTROU_ARQ = os.path.join(settings.DATA_DIR, "entrou.json")  # onde cada título do Quero ver já esteve, e o que falta avisar
ENTROU_JANELA = 120  # minutos depois do Horário em que o aviso ainda sai: o que entra de noite espera o dia seguinte


def gerencia_volta():
    """Uma leitura das assinaturas do GerencIA (só os nomes). Sem ele, ou com ele fechado, vale a última leitura. Devolve se mudou."""
    c = ST.conexao(settings.GERENCIA_ARQ)
    if not c:
        return False
    try:
        nomes = ST.ler_assinaturas(c)
        GERENCIA_FALHA["dito"] = False
    except (OSError, ValueError, http.client.HTTPException) as e:
        if not GERENCIA_FALHA["dito"]:  # uma vez no registro, e não de 10 em 10 minutos
            settings.log("Assinaturas do GerencIA: sem resposta, vale a última leitura:", e)
        GERENCIA_FALHA["dito"] = True
        return False
    with settings.TRAVA:
        d = store.ler()
        if isinstance(d, store._NaoAbriu):
            return False
        a = d["ajustes"]
        achados = ST.de_assinaturas(nomes, [n for n in ST.todos(a, d["titulos"]) if n not in ST.table_names()])
        if achados == a["servicos_gerencia"]:
            return False
        a["servicos_gerencia"] = achados
        store.salvar_titulos(d)
    return True


def entrou_ler():
    try:
        with open(ENTROU_ARQ, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        m = {}
    m = m if isinstance(m, dict) else {}
    lista = lambda v: {k: [n for n in x if isinstance(n, str)] for k, x in (v.items() if isinstance(v, dict) else ()) if isinstance(x, list)}  # noqa: E731
    return {"casa": [n for n in m.get("casa") or [] if isinstance(n, str)] if isinstance(m.get("casa"), list) else [], "vistos": lista(m.get("vistos")),
            "fila": lista(m.get("fila")), "dia": str(m.get("dia") or "")}


def entrou_texto(itens):
    """O aviso, com uma linha por título: [(nome, os streamings em que entrou)]."""
    linhas = [f"{nome}: {' e '.join(ns)}" for nome, ns in itens]
    if len(linhas) > 7:
        linhas = [*linhas[:6], f"e mais {len(linhas) - 6}"]
    return {"title": "🍿 Dá para ver agora" + ("" if len(itens) == 1 else f": {len(itens)} títulos"), "message": "\n".join(linhas)}


def entrou_volta(agora=None):
    """Uma passada: o que entrou num dos streamings da casa desde a passada de antes vai para a fila; no Horário, um aviso por dia, uma
    vez por título e streaming. A primeira leitura de um título, ou de um streaming que acabou de ser marcado, só anota."""
    d, agora = store.ler(), agora or news.nov_agora()
    if isinstance(d, store._NaoAbriu):
        return 0
    a, casa, m = d["ajustes"], ST.da_casa(d["ajustes"]), entrou_ler()
    antes = json.dumps(m, sort_keys=True)
    ligado = a["ser_aviso"] and bool(a["ser_para"]) and bool(casa)
    conhecidos, tem = set(m["casa"]), {}
    for t in d["titulos"]:
        if t["situacao"] == "quero" and t["tipo"] in ("filme", "serie"):
            tem[t["id"]] = R.nos_da_casa(t, casa)
            ja = m["vistos"].get(t["id"])
            novos = [n for n in tem[t["id"]] if n not in ja and n in conhecidos] if ligado and ja is not None else []
            if novos:
                m["fila"][t["id"]] = m["fila"].get(t["id"], []) + novos
    m["vistos"] = {i: sorted(set(m["vistos"].get(i, [])) | set(ns)) for i, ns in tem.items()}
    m["casa"] = casa
    # o que saiu da lista, foi visto ou deixou o streaming antes do aviso sai da fila
    m["fila"] = {i: ns for i, ns in ((i, [n for n in ns if n in tem.get(i, [])]) for i, ns in m["fila"].items()) if ns} if ligado else {}
    n, hoje = 0, agora.date().isoformat()
    passou = (agora.hour * 60 + agora.minute) - (int(a["ser_hora"][:2]) * 60 + int(a["ser_hora"][3:]))
    if m["fila"] and m["dia"] != hoje and 0 <= passou < ENTROU_JANELA:
        n = entrou_avisar(d, m["fila"])
        if n:
            m["dia"], m["fila"] = hoje, {}
    if json.dumps(m, sort_keys=True) != antes:
        stores._gravar_json(ENTROU_ARQ, m)
    return n


def entrou_avisar(d, fila):
    """Um aviso para cada pessoa de Quem recebe, com o que está marcado para ela e o que é de todos. Sem nenhum celular, a fila fica."""
    a = d["ajustes"]
    try:
        ps = {p["id"]: p for p in news.AVISOS.pessoas()}
    except (*covers.ERROS, IA.ErroIA, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    n = 0
    for pid in a["ser_para"]:
        meus = [(t["nome"], fila[t["id"]]) for t in d["titulos"] if t["id"] in fila and (not a["quem"] or not t["quem"] or pid in t["quem"])]
        cels = (ps.get(pid) or {}).get("celulares") or []
        if meus and cels:
            n += news.AVISOS.enviar(cels, entrou_texto(meus), "odisseia-entrou", caminho="/", canal="Streamings da casa")
    return n


def entrou_testar(usuario):
    casa = ST.da_casa(store.ler()["ajustes"]) or ST.known()[:1]
    if not news.AVISOS.enviar(releases.eu_com_celular(usuario)["celulares"], entrou_texto([("Filme de exemplo", casa[:1])]), "odisseia-teste", caminho="/", canal="Streamings da casa"):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"celulares": 1}


# ---------------------------------------------------------------- O que vai sair dos streamings da casa
SAIDAS_ARQ = os.path.join(settings.DATA_DIR, "saidas.json")  # a última leitura do Movie of the Night e o dia do último aviso
SAIDAS_CADA, SAIDAS_DE_NOVO, SAIDAS_MUDOU = timedelta(days=2), timedelta(hours=6), timedelta(minutes=30)
SAIDAS_TRAVA = threading.Lock()


def chave_saidas():
    return str(catalogs.segredos().get("movie_of_the_night") or "")


def saidas_ler():
    try:
        with open(SAIDAS_ARQ, encoding="utf-8") as f:
            return SD.limpar(json.load(f))
    except (OSError, ValueError):
        return SD.limpar({})


def estado_saidas():
    c, m = chave_saidas(), saidas_ler()
    return {"chave": bool(c), "fim": ("••••" + c[-4:]) if c else "", "erro": m["erro"] if c else "", "lida": bool(c and m["em"])}


def saidas_da_lista(d):
    """{id: {"dia", "onde"}} dos títulos da lista que vão sair dos streamings da casa; sem a chave, nada."""
    return SD.da_lista(R.visiveis(d), ST.da_casa(d["ajustes"]), saidas_ler()["itens"], settings.agora_iso()[:10]) if chave_saidas() else {}


def salvar_saidas(corpo):
    """A chave do Movie of the Night (testada antes de guardar); vazia, apaga a chave e o que ela trouxe."""
    chave = " ".join(str(corpo.get("chave") or "").split())
    if chave:
        if not SD.CHAVE_RE.match(chave):
            raise ValueError("Essa chave não parece do Movie of the Night. Copie de novo no site.")
        SD.Saidas(chave, settings.MOTN_API).testar()
    with SAIDAS_TRAVA:
        g = catalogs.segredos()
        g.pop("movie_of_the_night", None)
        if chave:
            g["movie_of_the_night"] = chave
        safe_files.gravar(settings.SEGREDOS_ARQ, json.dumps(g), 0o600)
        stores._gravar_json(SAIDAS_ARQ, SD.limpar({"avisado": saidas_ler()["avisado"]}))
    if chave:
        threading.Thread(target=saidas_atualizar, daemon=True).start()
    return estado_saidas()


def saidas_atualizar():
    """Uma leitura do que sai no próximo mês. Sem resposta, vale a de antes. Mudou o que a lista mostra: as telas abertas ficam sabendo."""
    with SAIDAS_TRAVA:
        d, m, chave = store.ler(), saidas_ler(), chave_saidas()
        casa = SD.que_diz(ST.da_casa(d["ajustes"]))
        if not chave or not casa:
            return False
        antes = saidas_da_lista(d), m["erro"], bool(m["em"])
        m["tentativa"] = settings.agora_iso()
        try:
            m.update(itens=SD.Saidas(chave, settings.MOTN_API).do_brasil(casa), em=settings.agora_iso(), erro="", casa=casa)
        except SD.ErroSaidas as e:
            m["erro"] = str(e)
            settings.log("O que sai dos streamings:", e)
        stores._gravar_json(SAIDAS_ARQ, m)
    with settings.TRAVA:
        d = store.ler()
        if (saidas_da_lista(d), m["erro"], bool(m["em"])) == antes or isinstance(d, store._NaoAbriu):
            return False
        store.salvar_titulos(d)
    return True


def saidas_volta(agora=None):
    """De 2 em 2 dias, ou quando a casa marca outro streaming, uma leitura; uma vez por semana, o aviso do que sai."""
    d, agora = store.ler(), agora or news.nov_agora()
    if isinstance(d, store._NaoAbriu) or not chave_saidas():
        return 0
    m, casa = saidas_ler(), SD.que_diz(ST.da_casa(d["ajustes"]))
    ha = lambda q, quanto: not m[q] or agora - (stores._quando_iso(m[q]) or datetime.min) >= quanto  # noqa: E731
    outro = casa != m["casa"]
    if casa and (outro or ha("em", SAIDAS_CADA)) and ha("tentativa", SAIDAS_MUDOU if outro and not m["erro"] else SAIDAS_DE_NOVO):
        saidas_atualizar()
    return saidas_avisar(store.ler(), agora)


def saidas_avisar(d, agora):
    """Uma vez por semana, no Horário dos Streamings da casa: a cada pessoa de Quem recebe, o que é dela (ou de todos) e sai em 7 dias."""
    a, m, hoje = d["ajustes"], saidas_ler(), agora.date().isoformat()
    passou = (agora.hour * 60 + agora.minute) - (int(a["ser_hora"][:2]) * 60 + int(a["ser_hora"][3:]))
    if not a["ser_saida"] or not a["ser_para"] or not 0 <= passou < ENTROU_JANELA or (m["avisado"] and (agora.date() - date.fromisoformat(m["avisado"])).days < SD.SEMANA):
        return 0
    sai = SD.da_semana(R.visiveis(d), saidas_da_lista(d), hoje)
    if not sai:
        return 0
    try:
        ps = {p["id"]: p for p in news.AVISOS.pessoas()}
    except (*covers.ERROS, IA.ErroIA, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    n = 0
    for pid in a["ser_para"]:
        meus = [(t["nome"], s) for t, s in sai if not a["quem"] or not t["quem"] or pid in t["quem"]]
        cels = (ps.get(pid) or {}).get("celulares") or []
        if meus and cels:
            n += news.AVISOS.enviar(cels, SD.texto(meus), "odisseia-saidas", caminho="/", canal="Streamings da casa")
    if n:
        stores._gravar_json(SAIDAS_ARQ, dict(m, avisado=hoje))
    return n


# ---------------------------------------------------------------- A continuação de uma saga
SAGAS_ARQ = os.path.join(settings.DATA_DIR, "sagas.json")  # a última leitura de cada coleção e o que já foi avisado
SAGAS_TRAVA = threading.Lock()


def sagas_ler():
    try:
        with open(SAGAS_ARQ, encoding="utf-8") as f:
            return SG.limpar(json.load(f))
    except (OSError, ValueError):
        return SG.limpar({})


def sagas_novas(d, m=None):
    """As partes novas das sagas que a casa já viu; com a chave desligada, nenhuma."""
    a = d["ajustes"]
    return SG.novas(R.visiveis(d), a["sagas_fora"], (m or sagas_ler())["colecoes"], settings.agora_iso()[:10]) if a["sagas"] else []


def sagas_volta(agora=None):
    """Uma passada: lê as coleções que não foram lidas nesta semana (até 15 por vez) e, no Horário, avisa das partes novas."""
    d, agora = store.ler(), agora or news.nov_agora()
    if isinstance(d, store._NaoAbriu) or not d["ajustes"]["sagas"]:
        return 0
    with SAGAS_TRAVA:
        m, segue = sagas_ler(), SG.seguidas(R.visiveis(d), d["ajustes"]["sagas_fora"])
        antes = sagas_novas(d, m)
        m["colecoes"] = {k: c for k, c in m["colecoes"].items() if k in segue}
        ha = lambda c, q, quanto: not c.get(q) or agora - (stores._quando_iso(c[q]) or datetime.min) >= quanto  # noqa: E731
        pede = [k for k in segue if ha(m["colecoes"].get(k, {}), "em", SG.CADA) and ha(m["colecoes"].get(k, {}), "tentativa", SG.DE_NOVO)]
        for k in sorted(pede, key=lambda k: m["colecoes"].get(k, {}).get("em", ""))[:SG.POR_VEZ]:
            tipo, n = k.split(":")
            c = m["colecoes"].setdefault(k, {"em": "", "nome": "", "itens": []})
            primeira, c["tentativa"] = not c["em"], agora.isoformat(timespec="seconds")
            try:
                c.update(SG.guardar(search.colecao_de(tipo, int(n)), tipo), em=c["tentativa"])
            except Exception as e:  # noqa: BLE001 (sem a chave, sem internet: vale a última leitura, e a próxima passada tenta)
                settings.log("A continuação de uma saga:", e)
                continue
            if primeira:  # o que já existia quando a casa ligou a chave aparece no Agora, sem um aviso para cada saga
                m["avisados"].update({SG.chave(x["tipo"], x["id"]): x["data"] for x in sagas_novas(d, m) if SG.chave(x["tipo"], x["col"]) == k})
        n = sagas_avisar(d, m, agora)
        velho = (agora.date() - timedelta(days=SG.VALE)).isoformat()
        m["avisados"] = {k: dia for k, dia in m["avisados"].items() if dia >= velho}
        if pede or n:
            stores._gravar_json(SAGAS_ARQ, m)
    with settings.TRAVA:
        d = store.ler()
        if sagas_novas(d, m) != antes and not isinstance(d, store._NaoAbriu):
            store.salvar_titulos(d)  # as telas abertas ficam sabendo
    return n


def sagas_ja():
    """Ligou a chave: a primeira leitura na hora, sem esperar o laço (as coleções que sobram, ele lê)."""
    try:
        sagas_volta()
    except Exception as e:  # noqa: BLE001 (o laço tenta de novo)
        settings.log("A continuação de uma saga:", e)


def sagas_avisar(d, m, agora):
    """No Horário do que sai: a cada pessoa de Quem recebe, as partes novas das sagas que ela viu (ou que são de todos), uma vez cada."""
    a, hoje = d["ajustes"], agora.date().isoformat()
    passou = (agora.hour * 60 + agora.minute) - (int(a["sai_hora"][:2]) * 60 + int(a["sai_hora"][3:]))
    xs = [x for x in sagas_novas(d, m) if x["data"] >= hoje and SG.chave(x["tipo"], x["id"]) not in m["avisados"]]
    if not xs or not a["sai_aviso"] or not a["sai_para"] or not 0 <= passou < ENTROU_JANELA:
        return 0
    try:
        ps = {p["id"]: p for p in news.AVISOS.pessoas()}
    except (*covers.ERROS, IA.ErroIA, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    n = 0
    for pid in a["sai_para"]:
        meus = [x for x in xs if not a["quem"] or not x["viu"] or pid in x["viu"]]
        cels = (ps.get(pid) or {}).get("celulares") or []
        if meus and cels:
            n += news.AVISOS.enviar(cels, SG.texto(meus, hoje), "odisseia-sagas", caminho="/", canal="O que sai hoje")
    if n:
        m["avisados"].update({SG.chave(x["tipo"], x["id"]): x["data"] for x in xs})
    return n


def sagas_mudar(corpo):
    """{acao: parar | voltar, tipo, id}: a casa para de acompanhar uma saga, ou volta."""
    acao, tipo, n = corpo.get("acao"), corpo.get("tipo"), corpo.get("id")
    if acao not in ("parar", "voltar") or tipo not in ("filme", "jogo") or not isinstance(n, int) or isinstance(n, bool):
        raise ValueError("Escolha uma saga da lista.")
    with settings.TRAVA:
        d = store.ler()
        a = d["ajustes"]
        fora = [x for x in a["sagas_fora"] if (x["tipo"], x["id"]) != (tipo, n)]
        if acao == "parar":
            nome = next((t["colecao"]["nome"] for t in d["titulos"] if t["tipo"] == tipo and (t.get("colecao") or {}).get("id") == n), "")
            if not nome:
                raise ValueError("Essa saga não é de nenhum título da lista.")
            fora.append({"tipo": tipo, "id": n, "nome": nome})
        a["sagas_fora"] = R.limpar_sagas_fora(fora)
        store.salvar_titulos(d)
    return {"ajustes": a, "sagas": sagas_novas(d)}


def laco_streamings():
    time.sleep(20)
    while True:
        for nome, volta in (("Streamings do Brasil:", streaming_list.refresh), ("Assinaturas do GerencIA:", gerencia_volta), ("Aviso dos streamings:", entrou_volta), ("O que sai dos streamings:", saidas_volta), ("A continuação de uma saga:", sagas_volta)):
            try:
                volta()
            except Exception as e:  # noqa: BLE001 (o laço nunca para)
                settings.log(nome, e)
        time.sleep(STREAMINGS_TICK)
