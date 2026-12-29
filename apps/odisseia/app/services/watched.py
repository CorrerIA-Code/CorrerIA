"""Importar o que já vi: o histórico dos streamings."""
import base64
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from ai import ai_odisseia as IA
from ai import requests_odisseia as requests
from services import history_columns
from services import watch_history as AS
from services import title_rules as R
from integrations import tmdb as T
from data import progress
from data import store
from integrations import catalogs
from integrations import home_assistant
from services import covers
from services import search
from services import titles
import settings
from shared import safe_files
import contextlib

# ---------------------------------------------------------------- Importar o que já vi (o histórico dos streamings)
IMPORTOU_ARQ = os.path.join(settings.DATA_DIR, "importou.json")  # o que o Desfazer da última importação precisa
PROCURA = {"p": None}  # a procura de agora (uma por vez, só na memória)
PROCURA_TRAVA = threading.Lock()
PROCURA_VALE = 24 * 3600  # sem ninguém olhar, um dia


def importou():
    try:
        with open(IMPORTOU_ARQ, encoding="utf-8") as f:
            r = json.load(f)
        return r if isinstance(r, dict) and all(isinstance(r.get(k), t) for k, t in (("novos", list), ("mudados", list), ("dias", dict))) else None
    except (OSError, ValueError):
        return None


def esquecer_importacao():
    """A lista virou outra (o Importar, o Restaurar, o Começar do zero): o Desfazer de antes não serve mais."""
    with contextlib.suppress(OSError):
        os.remove(IMPORTOU_ARQ)


def procura():
    p = PROCURA["p"]
    if p and p.estado != "gravando" and time.time() - p.mexeu > PROCURA_VALE:
        p.parar()
        p = PROCURA["p"] = None
    return p


def assistidos_tela():
    """O que o cartão e a janela mostram: a procura de agora e a última importação (para o Desfazer)."""
    p, r = procura(), importou()
    return {"procura": p.resumo() if p else None, "ultima": {k: r.get(k) for k in ("id", "em", "fonte", "quem")} | {"novos": len(r["novos"]), "mudados": len(r["mudados"])} if r else None}


def assistidos(corpo):
    acao = corpo.get("acao")
    if acao == "ler":
        return assistidos_ler(corpo)
    if acao == "desfazer":
        return assistidos_desfazer(corpo)
    p = procura()
    if not p or corpo.get("id") != p.id:
        raise ValueError("Essa importação não está mais aberta. Escolha o arquivo de novo.")
    if acao == "parar":
        p.parar()
    elif acao == "continuar":
        p.comecar()
    elif acao == "cancelar":
        with PROCURA_TRAVA:
            if p.estado == "gravando":
                raise ValueError("Já estou guardando. Dá para desfazer no fim.")
            p.parar()
            PROCURA["p"] = None
    elif acao == "gravar":
        assistidos_gravar(p, corpo.get("escolhas"), corpo.get("certos") is not False)
    else:
        raise ValueError("Ação desconhecida.")
    return assistidos_tela()


def pergunta_das_colunas(e, ligada):
    """A pergunta de uma planilha que ninguém reconheceu: {nomes, linhas, escolha, ia}. escolha: o que a IA sugeriu, para a pessoa conferir; vazia sem ela."""
    nomes, linhas = history_columns.sample(e)
    escolha = {}
    if ligada:
        try:
            escolha = history_columns.suggest(nomes, linhas, lambda instr: IA.extrair_json(requests.ia_chamar("historico", instr)))
        except (IA.ErroIA, ValueError) as erro:  # sem a IA, a pessoa escolhe
            settings.log("Histórico: a IA não ajudou com as colunas:", erro)
    return {"nomes": nomes, "linhas": linhas, "escolha": escolha, "ia": bool(escolha)}


def assistidos_ler(corpo):
    """O arquivo (ou o texto colado) → a procura começa, {pergunta} quando o dia e o mês se confundem ou {colunas} quando ninguém reconheceu as da planilha."""
    d = store.ler()
    tipos = [k for k in R.tipos_ligados(d) if k in ("filme", "serie")]
    fonte, quem = corpo.get("fonte"), corpo.get("quem") or []
    if fonte not in AS.FONTES:
        raise ValueError("Escolha de onde vem o histórico.")
    if not tipos or not R.guarda_concluidos(d):
        raise ValueError(search.SEM_HISTORICO if tipos else "Ligue Filmes ou Séries em Opções › O que controlar.")
    if not catalogs.chave_tmdb():
        raise ValueError("Falta a chave do TMDB. Cole a chave em Mais › Configurações › Integrações.")
    if not isinstance(quem, list) or any(p not in [x["id"] for x in home_assistant.pessoas()] for p in quem):
        raise ValueError("Escolha as pessoas da casa.")
    quem = list(dict.fromkeys(quem)) if d["ajustes"]["quem"] else []
    if isinstance(corpo.get("texto"), str):
        dado = corpo["texto"].encode("utf-8")
    else:
        try:
            dado = base64.b64decode(str(corpo.get("arquivo") or ""), validate=True)
        except ValueError as e:
            raise ValueError("Não consegui ler o arquivo.") from e
    if len(dado) > AS.MAX_ARQUIVO:
        raise ValueError("O arquivo é grande demais. Mande só a planilha do histórico.")
    try:
        r = AS.ler(dado, corpo.get("ordem"), R.dia_de(settings.agora_iso()), corpo.get("colunas"))
    except history_columns.Unknown as e:
        return {"colunas": pergunta_das_colunas(e, d["ajustes"]["ia"])}
    if "pergunta" in r:
        return r
    nova = AS.Procura(r["itens"], fonte, quem, tipos, AS.indice(d), lambda *a: catalogs.tmdb_fez(catalogs.cliente().procurar, *a), lambda *a: catalogs.tmdb_fez(catalogs.cliente().temporada, *a), search.detalhes)
    if not nova.itens:
        raise ValueError("Neste arquivo só há " + ("séries" if tipos == ["filme"] else "filmes") + ", e o tipo está desligado em Opções › O que controlar.")
    with PROCURA_TRAVA:
        p = procura()
        if p and p.estado in ("procurando", "gravando"):
            raise ValueError("Já há um histórico sendo lido. Espere terminar ou cancele.")
        PROCURA["p"] = nova
    nova.comecar()
    return assistidos_tela()


def assistidos_gravar(p, escolhas, certos):
    """Grava o que a pessoa conferiu, no fundo: os detalhes que faltam (três pedidos por vez) e, no fim, a lista de uma vez só."""
    xs = p.escolhidos(escolhas if isinstance(escolhas, dict) else {}, certos)
    if not xs:
        raise ValueError("Marque pelo menos um título.")
    with PROCURA_TRAVA:
        if p.estado not in ("pronto", "parado"):
            raise ValueError("Espere a procura terminar ou toque em Parar.")
        p.antes, p.estado, p.erro, p.gravados, p.gravar_n = p.estado, "gravando", "", 0, len(xs)
    threading.Thread(target=gravar_procura, args=(p, xs), daemon=True).start()


def gravar_procura(p, xs):
    try:
        tem = AS.indice(store.ler())

        def um(x):
            try:
                return p.preparar(*x, tem)
            except T.NaoAchou:  # saiu do TMDB
                return None
            finally:
                p.gravados += 1
        with ThreadPoolExecutor(max_workers=3) as ex:
            prontos = [x for x in ex.map(um, xs) if x]
        with settings.TRAVA:
            d = store.ler()
            reg = AS.por(d, prontos, p.quem, settings.agora_iso())
            if not reg["novos"] and not reg["mudados"]:
                raise ValueError("Nada para importar: estes títulos já estão na lista ou saíram do TMDB.")
            store.guardar_versao("antes de trazer o que ja vi")
            store.salvar_titulos(d, andou=False)
            progress.prog_somar(reg["dias"], 1)
            safe_files.gravar(IMPORTOU_ARQ, json.dumps(dict(reg, id=p.id, em=settings.agora_iso(), fonte=p.fonte, quem=p.quem), ensure_ascii=False), 0o600)
        PROCURA["p"] = None
    except Exception as e:  # noqa: BLE001 (a tela diz o que houve, e nada foi gravado)
        if not isinstance(e, (ValueError, *covers.ERROS)):
            settings.log("Importar o que já vi:", type(e).__name__, e)
        p.erro = str(e) if isinstance(e, (ValueError, *covers.ERROS)) else "Não consegui guardar. Tente de novo."
        p.estado = p.antes
        return
    trazer_capas(reg["novos"])


def trazer_capas(ids, de_cada=40):
    """As capas do que entrou, três por vez; de 40 em 40, a tela se atualiza. A que faltar fica para o laço das capas."""
    for i in range(0, len(ids), de_cada):
        quais = set(ids[i:i + de_cada])
        ts = [(t["id"], t["tipo"], t["capa_tmdb"]) for t in store.ler()["titulos"] if t["id"] in quais and titles.sem_capa_no_disco(t)]
        with ThreadPoolExecutor(max_workers=3) as ex:
            capas = dict(zip([t[0] for t in ts], ex.map(lambda t: covers.baixar_capa(t[1], t[2]), ts)))
        with settings.TRAVA:
            d = store.ler()
            for t in d["titulos"]:
                covers.gravar_capa(t, capas.get(t["id"]))
            if any(capas.values()):
                store.salvar_titulos(d)


def assistidos_desfazer(corpo):
    with settings.TRAVA:
        r = importou()
        if not r or corpo.get("id") != r.get("id"):
            raise ValueError("Essa importação já foi desfeita.")
        d = store.ler()
        store.guardar_versao("antes de desfazer o que ja vi")
        saem, voltaram, ficaram = AS.tirar(d, r)
        titles.capas_para_o_lixo(saem, d)
        store.salvar_titulos(d, andou=False)
        progress.prog_somar(r["dias"], -1)
        esquecer_importacao()
    return dict(assistidos_tela(), sairam=len(saem), voltaram=voltaram, ficaram=ficaram)
