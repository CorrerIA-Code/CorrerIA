"""Buscar nos catálogos, as listas prontas e as coleções."""
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest

from integrations import igdb as G
from integrations import book_search as L
from services import title_rules as R
from integrations import tmdb as T
from data import store
from integrations import catalogs
from services import covers
from services import titles
import settings

SEM_HISTORICO = "O Guardar o que foi concluído está desligado: o que já foi visto não entra na lista."


def marcar_ja(rs, d=None):
    """Cada resultado do TMDB ou do IGDB com ja (o id na lista) e a situação dele (None fora da lista). O que está escondido (concluído, sem guardar
    o que foi concluído) conta como fora da lista."""
    d = d or store.ler()
    d = dict(d, titulos=R.visiveis(d))
    for r in rs:
        ja = R.ja_na_lista(d, r) if r["tipo"] in R.TIPOS else None
        r.update(ja=ja["id"] if ja else None, situacao=ja["situacao"] if ja else None)
    return rs


def tipo_de_busca(tipo):
    """O tipo de uma busca: o pedido, ou o único ligado em Opções › O que controlar."""
    ligados = R.tipos_ligados(store.ler())
    return tipo if tipo in ligados else (ligados[0] if len(ligados) == 1 else "")


def so_ligados(rs):
    ligados = R.tipos_ligados(store.ler())
    return [r for r in rs if r["tipo"] in ligados or (r["tipo"] == "colecao" and "filme" in ligados) or (r["tipo"] == "colecao_jogos" and "jogo" in ligados)]


def fontes(tipo, livros=True):
    """De onde vêm uma busca e uma lista: (TMDB, IGDB, Open Library). Com um tipo, a dele; sem tipo, as dos tipos ligados
    que têm a conta posta (os livros não pedem conta; sem nenhuma, a dos filmes e das séries, que diz o que falta). As
    listas prontas não têm livros (livros=False)."""
    if tipo == "livro":
        return False, False, livros
    if tipo == "jogo":
        return False, True, False
    if tipo in ("filme", "serie"):
        return True, False, False
    lig = set(R.tipos_ligados(store.ler()))
    tv = bool(lig & {"filme", "serie"})
    tm, ig, ol = tv and bool(catalogs.chave_tmdb()), "jogo" in lig and bool(catalogs.conta_igdb()[0]), livros and "livro" in lig
    return (tm, ig, ol) if tm or ig or ol else (tv, "jogo" in lig and not tv, False)


def juntar(chamadas):
    """Chama cada fonte ((o que ela traz, a função)) e junta: as coleções na frente, depois um resultado de cada fonte por vez. Uma que falha fica de
    fora se outra deu certo, e a tela diz. (resultados, tem_mais, falhas)"""
    partes, falhas, erro = [], [], None
    for o_que, fn in chamadas:
        try:
            partes.append(fn())
        except covers.ERROS as e:
            erro = erro or e
            falhas.append(f"{e} Faltam {o_que}.")
    if erro and not partes:
        raise erro
    cols = [[r for r in p[0] if r["tipo"].startswith("colecao")] for p in partes]
    outros = [[r for r in p[0] if not r["tipo"].startswith("colecao")] for p in partes]
    um_de_cada = lambda ls: [x for grupo in zip_longest(*ls) for x in grupo if x]  # noqa: E731
    return um_de_cada(cols) + um_de_cada(outros), any(p[1] for p in partes), falhas


def do_tmdb_txt():
    """«os filmes e as séries», ou só os que estão ligados."""
    lig = R.tipos_ligados(store.ler())
    return " e ".join(n for k, n in (("filme", "os filmes"), ("serie", "as séries")) if k in lig)


def buscar(q, tipo):
    return buscar_tela(q, tipo)["resultados"]


def buscar_tela(q, tipo):
    """A busca do Adicionar: {resultados, falhas (as frases das fontes que não responderam)}."""
    tipo = tipo_de_busca(tipo)
    tm, ig, ol = fontes(tipo)
    if ol and L.isbn_de(q):  # o número do código de barras de um livro: só as fontes dos livros sabem
        tm = ig = False
    chamadas = []
    if tm:
        chamadas.append((do_tmdb_txt(), lambda: (com_colecao(so_ligados(catalogs.tmdb_fez(catalogs.cliente().buscar, q, tipo))), False)))
    if ig:
        chamadas.append(("os jogos", lambda: (so_ligados(catalogs.igdb_fez(catalogs.cliente_igdb().buscar, q)), False)))
    if ol:
        chamadas.append(("os livros", lambda: (catalogs.buscar_livros(q), False)))
    rs, _mais, falhas = juntar(chamadas)
    return {"resultados": marcar_ja(rs), "falhas": falhas}


def detalhes_da_fonte(tipo, n):
    det = catalogs.detalhes_livro(n) if tipo == "livro" else catalogs.igdb_fez(catalogs.cliente_igdb().detalhes, n) if tipo == "jogo" else catalogs.tmdb_fez(catalogs.cliente().detalhes, tipo, n)
    # os gêneros e as plataformas em português, um nome só para cada, já ao ver da fonte
    det["generos"] = R.generos_pt(det.get("generos"))
    if "plataformas" in det:
        det["plataformas"] = R.plataformas_pt(det["plataformas"])
    return det


DETALHES = {}  # (tipo, número) → (quando, detalhes): os detalhes lidos valem 12 horas (a coleção de cada filme da lista)


def detalhes(tipo, n):
    v = DETALHES.get((tipo, n))
    if v and time.time() - v[0] < 12 * 3600:
        return v[1]
    det = detalhes_da_fonte(tipo, n)
    if len(DETALHES) > 3000:
        DETALHES.clear()
    DETALHES[(tipo, n)] = (time.time(), det)
    return det


def com_colecao(rs):
    """Cada filme da lista com a coleção
    dele, pelos detalhes (8 de cada vez, guardados por 12 horas). Um filme que não deu fica sem."""
    def um(r):
        try:
            r["colecao"] = detalhes("filme", r["tmdb"]).get("colecao")
        except T.ErroTMDB:
            r["colecao"] = None
    filmes = [r for r in rs if r["tipo"] == "filme"]
    if filmes:
        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(um, filmes))
    return rs


def _pagina(pagina, maximo=5):
    try:
        return max(1, min(maximo, int(pagina)))
    except (TypeError, ValueError):
        return 1


def lista_colecoes(pagina):
    """As coleções dos filmes mais populares e mais bem avaliados (o TMDB não tem uma lista de coleções), sem repetir."""
    pagina = _pagina(pagina)
    filmes = []
    for nome in ("populares", "avaliados"):
        filmes += catalogs.tmdb_fez(catalogs.cliente().lista, nome, "filme", pagina)[0]
    out, vistos = [], set()
    for r in com_colecao(filmes):
        c = r.get("colecao")
        if c and c["id"] not in vistos:
            vistos.add(c["id"])
            out.append({"tmdb": c["id"], "tipo": "colecao", "nome": c["nome"], "original": "", "ano": None, "data": "", "capa": c.get("capa") or "", "sinopse": ""})
    return out, pagina < 5


def lista_colecoes_jogos(pagina):
    """As coleções (as séries de jogos) dos jogos em alta e dos mais bem avaliados, sem repetir."""
    pagina = _pagina(pagina)
    jogos = []
    for nome in ("alta", "avaliados"):
        try:
            jogos += catalogs.igdb_fez(catalogs.cliente_igdb().lista, nome, pagina)[0]
        except G.ListGone as e:  # os mais bem avaliados bastam para as coleções
            settings.log("Coleções de jogos:", e)
    out, vistos = [], set()
    for j in jogos:
        c = j.get("colecao")
        if c and c["id"] not in vistos:
            vistos.add(c["id"])
            out.append(G.como_colecao(c))
    return out, pagina < 5


def lista_pronta(nome, tipo="", pagina=1):
    """Uma lista pronta: a do TMDB (filmes e séries), a do IGDB (jogos) ou as duas juntas (Tudo)."""
    if nome not in T.LISTAS:
        raise ValueError("Lista desconhecida.")
    tipo = tipo_de_busca(tipo)
    lig = R.tipos_ligados(store.ler())
    tm, ig, _ = fontes(tipo, livros=False)
    if not tm and not ig:  # os livros não têm listas prontas
        return {"resultados": [], "mais": False}
    chamadas = []
    if nome == "colecoes":
        if tm and "filme" in lig and tipo != "serie":
            chamadas.append(("os filmes", lambda: lista_colecoes(pagina)))
        if ig:
            chamadas.append(("os jogos", lambda: lista_colecoes_jogos(pagina)))
        if not chamadas:
            return {"resultados": [], "mais": False}
    else:
        if tm:
            def do_tmdb():
                rs, mais = catalogs.tmdb_fez(catalogs.cliente().lista, nome, tipo, pagina)
                return com_colecao(so_ligados(rs)), mais
            chamadas.append((do_tmdb_txt(), do_tmdb))
        if ig:
            chamadas.append(("os jogos", lambda: catalogs.igdb_fez(catalogs.cliente_igdb().lista, nome, pagina)))
    rs, mais, falhas = juntar(chamadas)
    return {"resultados": marcar_ja(rs), "mais": mais, "falhas": falhas}


def colecao_de(tipo, n):
    return catalogs.igdb_fez(catalogs.cliente_igdb().colecao, n) if tipo == "jogo" else catalogs.tmdb_fez(catalogs.cliente().colecao, n)


def colecao(n, tipo="filme"):
    """Uma coleção (uma saga de filmes ou uma série de jogos) com o que já está na lista: cada item com ja (o id),
    situacao e saiu."""
    col = colecao_de(tipo, n)
    d, hoje, k = store.ler(), settings.agora_iso()[:10], R.fonte(tipo)
    for f in col["itens"]:
        ja = R.de_fonte(d, tipo, f[k])
        f.update(ja=ja["id"] if ja else None, situacao=ja["situacao"] if ja else None, saiu=bool(f["data"]) and f["data"] <= hoje)
    return col


def adicionar_colecao(corpo, quem_usa=""):
    """Põe tudo de uma coleção na lista (os filmes de uma saga, os jogos de uma série), como Quero ver (jogar) ou como
    Visto (Jogado). Visto: só os que já saíram, e os que já estavam na lista viram Visto; Quero ver não mexe nos que já
    estavam. {nome, tipo, novos, marcados, ja, fora}"""
    n, situacao, tipo = corpo.get("colecao"), corpo.get("situacao") or "quero", corpo.get("tipo") or "filme"
    if not isinstance(n, int) or isinstance(n, bool):
        raise ValueError("Escolha uma coleção da busca.")
    if tipo not in ("filme", "jogo"):
        raise ValueError("Uma coleção é de filmes ou de jogos.")
    if situacao not in ("quero", "visto"):
        raise ValueError("Numa coleção, a situação vale quero ou visto.")
    R.conferir_tipo(store.ler(), tipo)
    # A categoria vale para tudo o que entra (os novos e os que já estavam)
    cat = corpo.get("categoria")
    cats = {c["id"]: c["nome"] for c in store.ler()["categorias"][tipo]}
    if cat is not None and (not isinstance(cat, str) or (cat and cat not in cats)):
        raise ValueError("Categoria desconhecida.")
    col = colecao_de(tipo, n)
    hoje, k = settings.agora_iso()[:10], R.fonte(tipo)
    with settings.TRAVA:
        d = store.ler()
    entram = [f for f in col["itens"] if situacao == "quero" or (f["data"] and f["data"] <= hoje)]
    faltam = [f[k] for f in entram if not R.de_fonte(d, tipo, f[k])]
    if tipo == "jogo":
        dets = catalogs.igdb_fez(catalogs.cliente_igdb().varios, faltam) if faltam else {}
        dets = [dets[i] for i in faltam if i in dets]
    else:
        dets = [detalhes("filme", i) for i in faltam]
    with ThreadPoolExecutor(max_workers=6) as ex:
        capas = list(ex.map(lambda det: covers.baixar_capa(tipo, det.get("capa")), dets))
    res = {"nome": col["nome"], "tipo": tipo, "novos": 0, "marcados": 0, "ja": 0, "fora": len(col["itens"]) - len(entram)}
    with settings.TRAVA:
        d = store.ler()
        antes = titles.copias(d)
        quem = [quem_usa] if quem_usa and d["ajustes"]["quem"] else []
        criados = set()
        for det, capa in reversed(list(zip(dets, capas))):  # o primeiro da coleção fica em cima
            t, criou = R.criar(d, det, situacao, quem, settings.agora_iso())
            if criou:
                covers.gravar_capa(t, capa)
                criados.add(t["id"])
                res["novos"] += 1
        for f in entram:
            t = R.de_fonte(d, tipo, f[k])
            if not t or t["id"] in criados:
                continue
            if situacao == "visto" and t["situacao"] != "visto":
                R.mudar(t, {"situacao": "visto"}, None, settings.agora_iso())
                res["marcados"] += 1
            else:
                res["ja"] += 1
        mudou = False
        if cat is not None:
            res["categoria"] = cats.get(cat, "")
            for f in entram:
                t = R.de_fonte(d, tipo, f[k])
                if t and t["categoria"] != cat:
                    t["categoria"], mudou = cat, True
        res["concluidos"] = titles.tirar_concluidos(d, antes)
        if res["novos"] or res["marcados"] or mudou:
            store.salvar_titulos(d)
    res["rev"] = d["rev"]
    return res
