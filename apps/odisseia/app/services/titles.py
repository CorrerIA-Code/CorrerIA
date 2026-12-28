"""Os títulos: adicionar, mudar, atualizar, apagar e desfazer."""
import base64
import json
import os
import re
import threading
import time
from datetime import date, datetime, timedelta

from services import regras as R
from services import ritmo as RT
from data import progress
from data import store
from integrations import catalogs
from integrations import home_assistant
from services import covers
from services import search
import settings

# ---------------------------------------------------------------- os títulos

def adicionar(corpo, quem_usa=""):
    tipo = corpo.get("tipo")
    tipo = tipo if isinstance(tipo, str) else ""  # a revisão: uma lista aqui dava TypeError, e a conexão caía sem resposta
    n = R.ref_livro(R.ref(corpo)) if tipo == "livro" else corpo.get(R.fonte(tipo))  # O livro, de qualquer fonte
    if tipo not in R.TIPOS or not n or (tipo != "livro" and (not isinstance(n, int) or isinstance(n, bool))):
        raise ValueError("Escolha um filme, uma série, um jogo ou um livro da busca.")
    situacao = corpo.get("situacao") or "quero"
    if not isinstance(situacao, str) or situacao not in R.SITUACOES:
        raise ValueError("A situação vale quero ou visto.")
    R.conferir_tipo(store.ler(), tipo)
    with settings.TRAVA:
        d = store.ler()
        ja = R.de_fonte(d, tipo, n)
        if ja and ja["situacao"] == "visto" and not R.guarda_concluidos(d):
            # O que foi concluído antes está guardado, escondido: pôr de novo é voltar para o Quero ver
            if situacao == "visto":
                raise ValueError(search.SEM_HISTORICO)
            R.mudar(ja, {"situacao": "quero"}, None, settings.agora_iso())
            store.salvar(d)
            return {"titulo": ja, "novo": True}
    if ja:
        return {"titulo": ja, "novo": False}
    if situacao == "visto" and not R.guarda_concluidos(d):
        raise ValueError(search.SEM_HISTORICO)
    det = search.detalhes(tipo, n)
    capa = covers.baixar_capa(tipo, det.get("capa"))
    quem = [quem_usa] if quem_usa and store.ler()["ajustes"]["quem"] else []
    with settings.TRAVA:
        d = store.ler()
        t, novo = R.criar(d, det, situacao, quem, settings.agora_iso())
        if novo:
            covers.gravar_capa(t, capa)
            store.salvar(d)
    return {"titulo": t, "novo": novo}


def foto_da_capa(b64):
    """A foto da capa de um título escrito à mão (a tela já a diminuiu): os bytes, só JPG ou PNG."""
    try:
        dado = base64.b64decode(str(b64), validate=True)
    except ValueError:
        dado = b""
    if not (dado[:3] == b"\xff\xd8\xff" or dado[:8] == b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Não consegui abrir a foto. Escolha outra, em JPG ou PNG.")
    return dado


def escrever(corpo, quem_usa=""):
    """O título escrito à mão (sem o
    número de uma fonte, a conferência de cada dia não o toca)."""
    foto = foto_da_capa(corpo["foto"]) if corpo.get("foto") else None
    with settings.TRAVA:
        d = store.ler()
        t, novo = R.escrever(d, corpo, [quem_usa] if quem_usa and d["ajustes"]["quem"] else [], settings.agora_iso())
        if foto:
            covers.gravar_capa(t, foto)
        elif corpo.get("sem_foto") is True:
            covers.apagar_capa(t["capa"])
            t["capa"] = ""
        store.salvar(d)
    return {"titulo": t, "novo": novo, "rev": d["rev"]}


def atualizar(tid):
    """Os detalhes de novo pelo TMDB ou pelo IGDB (o próximo episódio, onde assistir, as plataformas, a capa)."""
    with settings.TRAVA:
        t = R.achar(store.ler(), tid)
    tipo, n = t["tipo"], R.ref(t)
    if not n:
        raise ValueError("Esse título não veio " + {"igdb": "do IGDB.", "ol": "de uma fonte de livros."}.get(R.fonte(tipo), "do TMDB."))
    det = search.detalhes_da_fonte(tipo, n)
    antes = t.get(covers.CAPA_DE.get(tipo, "capa_tmdb"))
    capa = None
    if det.get("capa") and (det["capa"] != antes or not t.get("capa") or not os.path.exists(covers.caminho_capa(t["capa"]))):
        capa = covers.baixar_capa(tipo, det["capa"])
    with settings.TRAVA:
        d = store.ler()
        t = next((x for x in d["titulos"] if x["id"] == tid), None)
        if not t:
            raise ValueError("Esse título não está mais na lista.")
        R.aplicar_detalhes(t, det, settings.agora_iso())
        if capa:
            covers.gravar_capa(t, capa)
        elif sem_capa_no_disco(t):  # A fonte não tem mais a capa, ou três tentativas sem conseguir: fica o ícone do tipo
            CAPA_TENTOU[tid] = CAPA_TENTOU.get(tid, 0) + 1
            if not det.get("capa") or CAPA_TENTOU[tid] >= 3:
                t["capa"] = ""
        if capa or not t.get("capa"):
            CAPA_TENTOU.pop(tid, None)
        store.salvar(d)
    return t


CAPA_TENTOU = {}  # título → quantas vezes o laço já tentou baixar de novo a capa que não está na pasta


def sem_capa_no_disco(t):
    """A capa que o título diz ter e a pasta não tem (uma versão anterior traz a lista, não as capas)."""
    return bool(t.get("capa")) and not os.path.exists(covers.caminho_capa(t["capa"]))


def copias(d):
    """Os títulos como estão agora (pelo id), para o tirar_concluidos; só com o Guardar o que foi concluído desligado."""
    return None if R.guarda_concluidos(d) else {t["id"]: t for t in json.loads(json.dumps(d["titulos"]))}


def capas_para_o_lixo(saem, d):
    """As capas dos títulos que saíram vão para a pasta lixo (um dia): o Desfazer as traz de volta."""
    vivos = {t["capa"] for t in d["titulos"] if t.get("capa")}
    os.makedirs(_lixo(), exist_ok=True)
    for t in saem:
        if t.get("capa") and t["capa"] not in vivos and re.match(r"^t[0-9a-f]{8}\.(jpg|png)$", t["capa"]):
            try:
                os.replace(covers.caminho_capa(t["capa"]), os.path.join(_lixo(), t["capa"]))
                os.utime(os.path.join(_lixo(), t["capa"]))
            except OSError:
                pass


def capa_do_lixo(nome):
    """A capa que o Apagar ou o Começar do zero guardou por um dia volta para a pasta. Devolve se voltou."""
    try:
        os.replace(os.path.join(_lixo(), nome), covers.caminho_capa(nome))
        return True
    except OSError:
        return False


def tirar_concluidos(d, antes):
    """Com o Guardar o que foi concluído desligado, o que acabou de
    ser concluído (visto agora, e não antes) sai da lista, como no Apagar: a capa vai para o lixo. antes: o copias de
    antes da mudança (None: guardando, nada sai). Devolve os títulos como estavam antes de concluir, para o Desfazer (o que
    entrou já concluído não volta)."""
    if antes is None or R.guarda_concluidos(d):
        return []
    saem = [t for t in d["titulos"] if t["situacao"] == "visto" and (antes.get(t["id"]) or {}).get("situacao") != "visto"]
    if not saem:
        return []
    ids = {t["id"] for t in saem}
    d["titulos"] = [t for t in d["titulos"] if t["id"] not in ids]
    capas_para_o_lixo(saem, d)
    return [antes[t["id"]] for t in saem if t["id"] in antes]


def mudar_varios(corpo):
    """O Alterar do Selecionar: {itens: [{id, campos: {categoria?, quem?, situacao?, visto_em?}, antes?}]} → {titulos, rev, concluidos, antes}.
    Antes: o andamento de cada um que mudou de situação ou de data, que o Desfazer manda de volta no item."""
    with settings.TRAVA:
        d = store.ler()
        antes, era = copias(d), {t["id"]: andamento_de(t) for t in d["titulos"]}
        ts = R.lote(d, corpo.get("itens"), {p["id"] for p in home_assistant.pessoas()}, settings.agora_iso())
        for t, it in zip(ts, corpo["itens"]):
            if "antes" in it:
                desfazer_andamento(t, it["antes"])
        fora = tirar_concluidos(d, antes)
        store.salvar(d)
    ficam = {t["id"] for t in d["titulos"]}
    return {"titulos": [t for t in ts if t["id"] in ficam], "rev": d["rev"], "concluidos": fora,
            "antes": {t["id"]: era[t["id"]] for t in ts if t["id"] in ficam and era[t["id"]] != andamento_de(t)}}


LIXO_DIAS = 1  # As capas do Apagar do Selecionar ficam um dia (o Desfazer as traz de volta)


def _lixo():
    return os.path.join(settings.CAPAS, "lixo")


def apagar_varios(corpo):
    """O Apagar do Selecionar: {ids} → {apagados (os títulos inteiros, para o Desfazer), rev}. As capas vão para a
    pasta lixo das capas (o Desfazer as traz de volta); as de mais de um dia saem de vez."""
    ids = corpo.get("ids")
    if not isinstance(ids, list) or not ids or len(ids) > R.MAX_TITULOS:
        raise ValueError("Mande os títulos para apagar.")
    os.makedirs(_lixo(), exist_ok=True)
    limite = time.time() - LIXO_DIAS * 86400
    for n in os.listdir(_lixo()):
        p = os.path.join(_lixo(), n)
        try:
            if os.path.getmtime(p) < limite:
                os.remove(p)
        except OSError:
            pass
    with settings.TRAVA:
        d = store.ler()
        quais = set(map(str, ids))
        fora = [t for t in d["titulos"] if t["id"] in quais]
        if len(fora) != len(quais):
            raise ValueError("Um dos títulos não está mais na lista.")
        d["titulos"] = [t for t in d["titulos"] if t["id"] not in quais]
        capas_para_o_lixo(fora, d)
        store.salvar(d)
    return {"apagados": fora, "rev": d["rev"]}


def restaurar_titulos(corpo):
    """O Desfazer do Apagar do Selecionar: {titulos} voltam à lista (com as capas da pasta lixo) → {titulos, rev}."""
    lista = corpo.get("titulos")
    if not isinstance(lista, list) or not lista or len(lista) > R.MAX_TITULOS:
        raise ValueError("Mande os títulos para trazer de volta.")
    with settings.TRAVA:
        d = store.ler()
        tem = {t["id"] for t in d["titulos"]}
        # a revisão: o título que já voltou por outro caminho (adicionado de novo, com outro id, pelo mesmo número do
        # TMDB, do IGDB ou da Open Library) não entra duas vezes
        de_fonte = {(t["tipo"], R.ref(t)) for t in d["titulos"] if R.ref(t)}
        voltam = []
        for t in (R.limpar_titulo(x) for x in lista):
            k = (t["tipo"], R.ref(t)) if t else None
            if t and t["id"] not in tem and k not in de_fonte:
                voltam.append(t)
                tem.add(t["id"])
                if k[1]:
                    de_fonte.add(k)
        if len(d["titulos"]) + len(voltam) > R.MAX_TITULOS:
            raise ValueError("A lista está cheia.")
        for t in voltam:
            if t.get("capa") and not capa_do_lixo(t["capa"]):
                t["capa"] = ""  # sem a capa guardada: a do TMDB volta no laço
        d["titulos"] = voltam + d["titulos"]
        store.salvar(d)
    return {"titulos": voltam, "rev": d["rev"]}


def mudar_titulo(corpo):
    acao, tid = corpo.get("acao"), str(corpo.get("id") or "")
    if acao == "lote":
        return mudar_varios(corpo)
    if acao == "apagar_varios":
        return apagar_varios(corpo)
    if acao == "restaurar":
        return restaurar_titulos(corpo)
    with settings.TRAVA:
        d = store.ler()
        t = next((x for x in d["titulos"] if x["id"] == tid), None)
        if not t:
            raise ValueError("Esse título não está mais na lista.")
        antes, era = copias(d), andamento_de(t)
        if acao == "mudar":
            R.mudar(t, corpo.get("campos"), {p["id"] for p in home_assistant.pessoas()} | set(t["quem"]), settings.agora_iso(), d["categorias"][t["tipo"]])
        elif acao == "proximo":
            # A tela diz qual episódio o botão mostrava: o segundo toque de um toque duplo não anda mais um
            pessoa = corpo.get("pessoa") if isinstance(corpo.get("pessoa"), str) else None  # De quem, com o Cada um no seu
            if isinstance(corpo.get("ep"), list) and corpo["ep"] != list(R.seguinte(R.vista(t, pessoa)) or ()):
                return {"titulo": t, "rev": d["rev"], "concluidos": [], "antes": None}
            R.proximo_ep(t, settings.agora_iso(), pessoa)
        elif acao == "desfazer":  # A situação, o episódio, a página e a data como estavam
            desfazer_andamento(t, corpo.get("antes"))
        elif acao == "apagar":
            d["titulos"] = [x for x in d["titulos"] if x["id"] != tid]
            covers.apagar_capa(t.get("capa"))
        else:
            raise ValueError("Ação desconhecida.")
        fora = tirar_concluidos(d, antes)  # Concluído sem guardar o que foi concluído: sai da lista
        store.salvar(d)
    mudou = acao in ("mudar", "proximo") and era != andamento_de(t)
    return {"titulo": None if acao == "apagar" or fora else t, "rev": d["rev"], "concluidos": fora, "antes": era if mudou and not fora else None,
            **({"ritmo": RT.medir(progress.prog_ler(), date.fromisoformat(settings.agora_iso()[:10]))} if mudou else {})}


# Onde a casa está num título: o que o Desfazer da Situação e do «Vi o episódio» põe de volta
ANDAMENTO = ("situacao", "visto_em", "temp", "ep", "cada", "pagina", "paginas_mes", "jogando", "acompanhando", "terminar")


def andamento_de(t):
    return json.loads(json.dumps({k: t[k] for k in ANDAMENTO if k in t}))


def desfazer_andamento(t, volta):
    antes = {k: v for k, v in t.items() if k != "cada"}  # O que não tinha o Cada um no seu volta sem ele
    novo = R.limpar_titulo(dict(antes, **{k: volta[k] for k in ANDAMENTO if k in volta})) if isinstance(volta, dict) else None
    if not novo:
        raise ValueError("Mande o que desfazer.")
    progress.prog_desfazer(novo, t)
    t.pop("cada", None)
    t.update(novo, atualizado=settings.agora_iso())


def precisa_atualizar(t, agora):
    """No laço: as séries que a casa vê ou quer ver e os filmes e os jogos que ainda vão sair, de dia em dia (o próximo
    episódio, a data); o resto, de semana em semana."""
    if not R.ref(t):
        return False
    if sem_capa_no_disco(t):
        return True
    try:
        idade = agora - datetime.fromisoformat(t.get(covers.EM_DE.get(t["tipo"], "tmdb_em")) or "2000-01-01T00:00:00")
    except ValueError:
        return True
    # O filme que a casa quer e que ainda vai estrear (ou sem a data) também
    if t["tipo"] == "serie" and t["situacao"] == "quero" or t["tipo"] in ("jogo", "filme") and t["situacao"] == "quero" and (t.get("data") or "9") > agora.date().isoformat():
        return idade > timedelta(hours=20)
    return idade > timedelta(days=30 if t["tipo"] == "livro" else 7)  # um livro quase não muda: de mês em mês


def falta_idade(t):
    """O título de antes da idade indicada: entra na volta, depois dos que já iam ser atualizados."""
    return t["tipo"] in ("filme", "serie") and bool(R.ref(t)) and t.get("idade") is None


def falta_tempo(t, agora):
    """O jogo de antes do tempo para terminar entra na volta do mesmo jeito; o que o IGDB não respondeu, no dia seguinte."""
    return t["tipo"] == "jogo" and bool(R.ref(t)) and t.get("tempo") is None and str(t.get("igdb_em") or "")[:10] < agora.date().isoformat()


def falta_trailer(t):
    """O título de antes do trailer entra na volta do mesmo jeito; quem respondeu sem trailer fica com "" e não volta."""
    return t["tipo"] != "livro" and bool(R.ref(t)) and t.get("trailer") is None and str(t.get(covers.EM_DE.get(t["tipo"], "tmdb_em")) or "")[:10] < settings.agora_iso()[:10]


def uma_volta(agora=None):
    """Uma passada do laço: até 30 títulos com os detalhes velhos. Uma fonte sem a conta (ou sem internet) para ali."""
    agora = agora or datetime.now()
    tem = {"tmdb": bool(catalogs.chave_tmdb()), "igdb": bool(catalogs.conta_igdb()[0]), "ol": True}
    parou = set()
    # Só os títulos à vista (os tipos ligados e, sem guardar o que foi concluído, os não concluídos): um tipo desligado não pede nada ao TMDB, ao
    # IGDB ou à Open Library
    ts = [(t, precisa_atualizar(t, agora)) for t in R.visiveis(store.ler()) if tem[R.fonte(t["tipo"])]]
    fila = [(t["id"], R.fonte(t["tipo"])) for t in [t for t, velho in ts if velho] + [t for t, velho in ts if not velho and (falta_idade(t) or falta_tempo(t, agora) or falta_trailer(t))]][:30]
    for tid, f in fila:
        if f in parou:
            continue
        try:
            atualizar(tid)
        except (ValueError, *covers.ERROS) as e:
            settings.log("Atualizar", tid, e)
            if any(p in str(e) for p in ("chave", "internet", "Client", "acesso", "esperar", "cota")):
                parou.add(f)
        except Exception as e:  # noqa: BLE001 (a revisão: um título com um erro inesperado não para os outros da volta)
            settings.log("Atualizar", tid, f"{type(e).__name__}: {e}")
        time.sleep(0.5)


def laco():
    time.sleep(60)
    while True:
        pausa = 30 * 60
        try:
            uma_volta()
            if CAPAS_JA["ate"] > time.time() and any(map(sem_capa_no_disco, R.visiveis(store.ler()))):
                pausa = 60  # Depois de restaurar uma versão, volta logo enquanto faltarem capas
        except Exception as e:  # noqa: BLE001 (o laço nunca para)
            settings.log("Laço:", e)
        esperar(pausa)


ACORDA = threading.Event()
CAPAS_JA = {"ate": 0.0}


def esperar(seg):
    """A espera entre duas voltas do laço, ou até alguém pedir a volta já."""
    ACORDA.wait(seg)
    ACORDA.clear()


def buscar_capas_ja():
    """O laço busca já as capas que faltam (até uma hora de voltas seguidas)."""
    CAPAS_JA["ate"] = time.time() + 3600
    ACORDA.set()
