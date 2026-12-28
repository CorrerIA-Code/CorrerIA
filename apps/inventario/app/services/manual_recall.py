"""O manual e o recall de um item, e o que ele usa."""
from shared import central_ia
import http.client
import json
import os
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from ai import busca
from services import pecas
from ai import requests, usage
from data import files, store
from helpers import text
from integrations import apps as integrations_apps, economia, web_pages
from services import devices, enabled, news, news_settings
import settings
from services import jobs

# ---- a busca com fonte (busca.py). A chave vem do CorrerIA (a central dele, share/correria/central.json, com o Usar com o CorrerIA ligado aqui).
# Saiu a chave própria (/data/gemini.key); quem a usava passa ao CorrerIA (com a central) ou fica desligado (busca_migrar). Daqui só saem a marca, o
# modelo e a categoria. A resposta fica 30 dias por marca e modelo em /data/busca.json, com as conferências de recall.
GEMINI_KEY_VELHA = os.path.join(settings.DATA_DIR, "gemini.key")  # só para apagar a de antes da 1.186.0
BUSCA_ARQ = os.path.join(settings.DATA_DIR, "busca.json")
BUSCA_MODOS = ("correria", "desligado")
RECALL_MAX = 100  # itens por mês, no máximo (a tela mostra 5, 10, 20 e 50 e o Outro)
RECALL_TICK = settings.NEWS_TICK  # de quanto em quanto tempo o app olha se está na hora de conferir
RECALL_AVISO_DIAS = 90  # o item que já recebeu o aviso de recall das Novidades (ou daqui) não recebe outro nesse tempo
BUSCA_LOCK = threading.Lock()
SEM_CORRERIA = "Ligue o Usar com o CorrerIA, aqui em Integrações."
BUSCA_SEM_CENTRAL = busca.LIGAR_NO_CORRERIA
BUSCA_DESLIGADA = "A busca com fonte está desligada. Ligue em Mais › Configurações › Integrações › Manual e recall."


def busca_central() -> dict | None:
    """A central do CorrerIA oferece a busca (e o Usar com o CorrerIA está ligado aqui)?"""
    return busca.central(settings.CENTRAL_ARQ) if integrations_apps.correria_enabled() else None


def busca_motivo() -> str:
    """Sem a central: o que fazer para ligar (o Usar com o CorrerIA daqui ou o Dividir com os outros apps de lá)."""
    if busca_central():
        return ""
    return SEM_CORRERIA if not integrations_apps.correria_enabled() else BUSCA_SEM_CENTRAL


def busca_escolha() -> str:
    """A escolha (sem escolha: Pelo CorrerIA quando ele oferece; senão, Desligado)."""
    m = store.STORE.settings.get("busca")
    if m in BUSCA_MODOS:
        return m
    return "correria" if busca_central() else "desligado"


def busca_modo() -> str:
    """O que vale agora: correria ou desligado (sem a IA ou sem a central, desligado)."""
    m = busca_escolha()
    if not requests.ai_enabled() or (m == "correria" and not busca_central()):
        return "desligado"
    return m


def busca_migrar():
    """Ao iniciar: a Chave própria saiu. Quem a escolheu passa ao Pelo CorrerIA, com a central; senão, Desligado; o
    /data/gemini.key é apagado. O Conferir recalls todo mês ligado (recall_mensal) vira a conferência sozinha, a cada 30
    dias às 10:00."""
    central = busca_central() is not None
    with store.STORE.lock:
        s, mudou = store.STORE.settings, False
        if s.get("busca") == "propria":
            s["busca"] = "correria" if central else "desligado"
            mudou = True
        if "recall_mensal" in s:
            if s.pop("recall_mensal") is True and "recall_every" not in s:
                s["recall_every"], s["recall_hora"] = 30, news_settings.NEWS_HORA
            mudou = True
        if mudou:
            try:
                store.STORE.save_settings()
            except settings.ApiError:  # o disco cheio não impede o app de abrir: fica para a próxima vez
                pass
    try:
        os.unlink(GEMINI_KEY_VELHA)
        settings.log.info("busca com fonte: a chave própria do Gemini foi apagada (1.186.0)")
    except OSError:
        pass


# Com o buscar.ia do central.json (CorrerIA 1.138.0), a IA da busca é escolhida no cartão (busca_ia nos ajustes: o Claude ou o Gemini pelo CorrerIA;
# vazia, o padrão da central, o busca.ia_padrao) e o pedido leva o "ia" só com a escolha. A escolhida que sai da lista segue a regra das caixas da
# IA: fica escolhida, o cartão diz por quê e a busca responde 409, nunca com outra no lugar. Com o CorrerIA antigo (sem a lista), como antes: só o
# Gemini, sem o "ia" e sem a escolha (a guardada fica para quando o CorrerIA voltar a ter a lista).
def busca_ia() -> str:
    """A IA da busca com fonte (correria.claude ou correria.gemini); vazia, o padrão da central. A IA Para pesquisar na internet (vazia, a de
    conversar), como pede o PADROES.md (a IA de cada uso); a caixa do cartão saiu. Uma do Home Assistant não busca pelo CorrerIA: aí vale o padrão
    da central."""
    v = store.STORE.settings.get("ai_search") or store.STORE.settings.get("ai_chat") or ""
    return v if v in busca.IAS else ""


def busca_ia_pedido(info: dict | None) -> tuple[str | None, str]:
    """(o "ia" que vai no pedido, a IA que busca): sem a lista buscar.ia, (None, o Gemini); com ela, a escolhida (409 quando
    ela saiu da lista) ou, sem escolha, (None, o padrão da central)."""
    lista, esc = (info or {}).get("ia"), busca_ia()
    if not lista or not esc:
        return None, busca.ia_padrao(info)
    if esc not in lista:
        raise settings.ApiError(409, central_ia.saiu(esc))
    return esc, esc


def recall_max() -> int:
    return text.inteiro_de(store.STORE.settings.get("recall_max"), 1, RECALL_MAX) or 10


# O componente das Novidades, com os ajustes só dele: a cada quantos dias, o horário, o Avisar no celular e quem recebe
def recall_every() -> int:  # 0 = a conferência sozinha desligada, como as Novidades
    return text.inteiro_de(store.STORE.settings.get("recall_every"), 0, news_settings.CADA_MAX) or 0


def recall_hora() -> str:
    return news_settings.hora_de("recall_hora")


def recall_aviso() -> bool:
    return store.STORE.settings.get("recall_aviso") is True


def recall_para() -> list[str]:
    return news_settings.pessoas_de("recall_para")


def recall_ligado() -> bool:
    """A conferência de recall sozinha vale agora (escolhida e com a busca com fonte ligada)?"""
    return recall_every() > 0 and busca_modo() != "desligado"


def busca_estado() -> dict:
    e = files.read_json_ok(BUSCA_ARQ, {})
    return e if isinstance(e, dict) else {}


def busca_info() -> dict:
    """Para a tela: o que vale, a escolha, se a central oferece (sem ela, o que fazer) e a conferência de recall. Ias (as IAs da lista buscar.ia, com
    o nome das caixas da IA; vazia no CorrerIA antigo), ia (a que busca: a escolhida ou o padrão da central) e ia_saiu (o porquê, quando a
    escolhida saiu da lista)."""
    mes = news.news_today().isoformat()[:7]
    info = busca_central()
    lista, esc = (info or {}).get("ia") or [], busca_ia()
    return {"modo": busca_modo(), "escolha": busca_escolha(), "central": info is not None, "motivo": busca_motivo(),
            "ias": [{"id": x, "nome": central_ia.IAS[x]} for x in lista], "ia": (esc or busca.ia_padrao(info)) if lista else "",
            "ia_saiu": central_ia.saiu(esc) if esc and lista and esc not in lista else "",
            "recall_every": recall_every(), "recall_hora": recall_hora(), "recall_aviso": recall_aviso(), "recall_para": recall_para(),
            "recall_max": recall_max(), "recall_mes": int(((busca_estado().get("meses") or {}).get(mes)) or 0)}


def busca_categoria(it: dict) -> str:
    with store.STORE.lock:
        room = store.STORE.room(it.get("room")) or {}
        if room.get("kind") == "bens":
            return {"imoveis": "Imóvel", "veiculos": "Veículo"}.get(it.get("cat"), "Bem")
        return store.STORE.cat_map().get(it.get("cat")) or ""


def buscar_manual(it: dict, de_novo: bool = False, agora: datetime | None = None) -> dict:
    """O Manual e recall de um item: a resposta guardada (menos de 30 dias) ou uma busca nova. {em, r, fonte, cache}."""
    if busca_modo() == "desligado":
        raise settings.ApiError(409, BUSCA_DESLIGADA)
    marca, modelo = busca.limpo(it.get("brand")), busca.limpo(it.get("model"))
    k = busca.chave_de(marca, modelo)
    if not marca or not k:
        raise settings.ApiError(400, "Escreva a marca e o modelo do item (no Editar) para buscar o manual e os recalls.")
    agora = agora or datetime.now()
    if not de_novo:
        with BUSCA_LOCK:
            e = busca.do_cache(busca_estado(), k, agora)
        if e:
            return {**e, "cache": True}
    perg, instr = busca.pergunta(marca, modelo, busca_categoria(it), requests.IA_SO_MATERIAL)
    info = busca_central()
    ia, quem = busca_ia_pedido(info)  # O Claude ou o Gemini (a escolhida que saiu: 409, nada vai)
    with usage.AiCall("manual", central_ia.IAS[quem], perg + instr) as call:  # no Uso da IA, com o nome das caixas da IA
        try:
            raw = busca.pela_central(info, integrations_apps.CORRERIA.chave(), perg, instr, ia=ia)
        except busca.Erro as e:
            call.result = "cota" if e.status == 429 else "erro"
            raise settings.ApiError(e.status, e.msg) from None
        call.answer(raw["texto"])
    r = busca.resposta(raw["texto"], raw.get("dados"), raw.get("fontes"))
    with BUSCA_LOCK:
        est = busca_estado()
        e = busca.guardar(est, k, r, "correria", agora, quem)
        files.write_json_atomic(BUSCA_ARQ, est)
    return {**e, "cache": False}


# ---- IN-V02: O que ele usa: a mesma busca com fonte acha as peças pela marca e pelo modelo. Nada fica no item sem o toque da
# pessoa em cada uma; a resposta vale 30 dias por marca e modelo, no pecas do /data/busca.json
PECAS_SEM_MODELO = "Escreva a marca e o modelo do item (no Editar) para procurar o que ele usa."


def item_de_pecas(iid) -> dict:
    """Uma cópia do item da casa; os bens e os consumíveis não têm O que ele usa."""
    if not devices.pecas_on():
        raise settings.ApiError(409, "Ligue O que ele usa em Mais › Configurações › Opções.")
    with store.STORE.lock:
        it = store.STORE.item(str(iid or ""))
        if not it:
            raise settings.ApiError(404, "Este item não existe mais. Atualize a página.")
        if (store.STORE.room(it["room"]) or {}).get("kind"):
            raise settings.ApiError(400, "O que ele usa é só dos itens da casa.")
        return json.loads(json.dumps(it))


def web_destino(url: str, timeout: float = 6) -> str:
    """Para onde um endereço de passagem manda, sem abrir a página; sem resposta, ele mesmo."""
    try:
        u = urllib.parse.urlsplit(url)
        conn = web_pages._PinnedHTTPS(u.hostname, 443, web_pages._public_ip(u.hostname, 443), timeout)
        try:
            conn.request("GET", (u.path or "/") + (f"?{u.query}" if u.query else ""), headers={"User-Agent": web_pages.WEB_UA})
            return busca._url(conn.getresponse().getheader("Location")) or url
        finally:
            conn.close()
    except (OSError, ValueError, http.client.HTTPException, web_pages.WebError):
        return url


def _fontes_abertas(fontes) -> list:
    """As páginas da pesquisa, com o endereço de cada uma no lugar do de passagem do Google (que vence)."""
    fs = pecas.fontes_de(fontes)
    passa = [f for f in fs if pecas.do_google(f["url"])]
    if passa:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for f, url in zip(passa, ex.map(web_destino, [f["url"] for f in passa])):
                if not pecas.do_google(url):
                    f.update(url=url, site=busca.site_de(url).lower())
    return fs


def buscar_pecas(it: dict, de_novo: bool = False, agora: datetime | None = None) -> dict:
    """As peças da marca e do modelo de um item: a resposta guardada (menos de 30 dias) ou uma busca nova. {em, r: {achadas}, ia, cache}."""
    if busca_modo() == "desligado":
        raise settings.ApiError(409, BUSCA_DESLIGADA)
    marca, modelo = busca.limpo(it.get("brand")), busca.limpo(it.get("model"))
    k = busca.chave_de(marca, modelo)
    if not marca or not k:
        raise settings.ApiError(400, PECAS_SEM_MODELO)
    agora = agora or datetime.now()
    if not de_novo:
        with BUSCA_LOCK:
            e = busca.do_cache(busca_estado().get("pecas") or {}, k, agora)
        if e:
            return {**e, "cache": True}
    perg, instr = pecas.pergunta(marca, modelo, busca_categoria(it), requests.IA_SO_MATERIAL)
    info = busca_central()
    ia, quem = busca_ia_pedido(info)
    with usage.AiCall("pecas", central_ia.IAS[quem], perg + instr) as call:
        try:
            raw = busca.pela_central(info, integrations_apps.CORRERIA.chave(), perg, instr, ia=ia)
        except busca.Erro as e:
            call.result = "cota" if e.status == 429 else "erro"
            raise settings.ApiError(e.status, e.msg) from None
        call.answer(raw["texto"])
    r = {"achadas": pecas.achadas(raw["texto"], raw.get("dados"), _fontes_abertas(raw.get("fontes")))}
    with BUSCA_LOCK:
        est = busca_estado()
        if not isinstance(est.get("pecas"), dict):
            est["pecas"] = {}
        e = busca.guardar(est["pecas"], k, r, "correria", agora, quem)
        files.write_json_atomic(BUSCA_ARQ, est)
    return {**e, "cache": False}


def peca_achada(it: dict, pid) -> dict:
    """Uma das que a busca deste item trouxe (com a página), para guardar."""
    with BUSCA_LOCK:
        e = ((busca_estado().get("pecas") or {}).get("cache") or {}).get(busca.chave_de(it.get("brand"), it.get("model")) or "-") or {}
    p = next((p for p in (e.get("r") or {}).get("achadas") or [] if p.get("id") == str(pid)), None)
    if not p:
        raise settings.ApiError(400, "Esta peça não veio da pesquisa deste item. Procure de novo.")
    return {k: v for k, v in p.items() if k != "id"}


def peca_guardar(iid, body: dict, user) -> dict:
    """Guarda uma peça no item: a da pesquisa (achada) ou a escrita ({nome, codigo, cada}); com id, corrige a que está lá. {item, rev, peca}."""
    if not isinstance(body, dict):
        raise settings.ApiError(400, "Pedido inválido.")
    with store.STORE.lock:
        it = item_de_pecas(iid)
        try:
            nova = peca_achada(it, body["achada"]) if body.get("achada") else pecas.escrita(body)
            lista, peca = pecas.por(it.get("pecas"), nova, str(body.get("id") or ""), news.news_today().isoformat())
        except pecas.Erro as e:
            raise settings.ApiError(400, str(e)) from None
        item = store.STORE.update_item(it["id"], {"pecas": lista}, user)
        return {"item": item, "rev": store.STORE.data["rev"], "peca": peca}


def peca_tirar(iid, pid, user) -> dict:
    with store.STORE.lock:
        it = item_de_pecas(iid)
        fica = [p for p in it.get("pecas") or [] if p["id"] != pid]
        if len(fica) == len(it.get("pecas") or []):
            raise settings.ApiError(404, "Esta peça não está mais no item. Atualize a página.")
        return {"item": store.STORE.update_item(it["id"], {"pecas": fica}, user), "rev": store.STORE.data["rev"]}


def peca_na_lista(iid, pid, por: bool) -> str:
    """Põe a peça na lista de compras do EconomIA, ou tira; a frase de lá."""
    it = economia.economia_consumivel(f"peca:{iid}:{pid}")
    c = economia.economia_compras(economia.economia_pedir("POST", "", {"nome": it["name"], "acao": "lista" if por else "tirar_lista"}))
    economia.lista_lembrar(it, c["na_lista"])
    return c["texto"] or f"{it['name']} {'está na' if por else 'saiu da'} lista de compras."


def busca_item(iid) -> dict:
    with store.STORE.lock:
        it = store.STORE.item(str(iid or ""))
        if not it:
            raise settings.ApiError(404, "Este item não existe mais. Atualize a página.")
        if store.STORE.is_cons(it["room"]):
            raise settings.ApiError(400, "O Manual e recall é dos itens da casa e dos bens.")
        return json.loads(json.dumps(it))


# --: Pesquisas da IA › Recalls e Manuais, como os Preços de mercado. Os itens da casa e os bens com marca e modelo, um por marca e modelo (a busca
# com fonte guarda a resposta por marca e modelo, 30 dias); a mesma busca acha o manual e o recall, então as duas abas mostram a mesma lista, o mesmo
# lote (manual-lote) e o mesmo Limpar. Limpar e Apagar tiram só as respostas guardadas (o cache do busca.json): o link guardado na ficha e os recalls
# já avisados ficam.
MAN_LOTE_MAX = 200


def manual_grupos() -> dict:
    """{marca e modelo: [itens]} dos itens da casa e dos bens que aparecem, com marca e modelo (cópias)."""
    with store.STORE.lock:
        vis = [it for it in enabled.visible_data(consumiveis=False)[1] if not store.STORE.is_cons(it.get("room"))]
        vis = json.loads(json.dumps(vis))
    grupos = {}
    for it in vis:
        marca, modelo = busca.limpo(it.get("brand")), busca.limpo(it.get("model"))
        k = busca.chave_de(marca, modelo) if marca else ""
        if k:
            grupos.setdefault(k, []).append(it)
    return grupos


def manual_overview(agora: datetime | None = None) -> dict:
    """{itens: {id: {em, ia, manual, recall} ou None (sem resposta guardada)}, grupos: {id: marca e modelo}, job}."""
    if busca_modo() == "desligado":
        raise settings.ApiError(409, BUSCA_DESLIGADA)
    agora = agora or datetime.now()
    with BUSCA_LOCK:
        est = busca_estado()
    itens, grupos = {}, {}
    for k, ms in manual_grupos().items():
        e = busca.do_cache(est, k, agora)
        r = (e or {}).get("r") or {}
        for it in ms:
            itens[it["id"]] = {"em": e.get("em"), "ia": e.get("ia") or "", "manual": r.get("manual"), "recall": r.get("recall") or {},
                               "limpo": e.get("limpo") or []} if e else None  # limpo: a parte apagada pelo Limpar da aba
            grupos[it["id"]] = k
    job = next(({"id": j, "stage": v["stage"], "msg": v["msg"], "progress": v.get("progress")}
                for j, v in web_pages.web_jobs() if v.get("kind") == "manual-lote" and v["stage"] == "busy" and not v.get("cancelled")), None)
    return {"itens": itens, "grupos": grupos, "job": job}


def manual_lote_start(body: dict, agora: datetime | None = None) -> dict:
    """Buscar vários: {itens: [ids]} os escolhidos, ou sem itens os que faltam (sem resposta guardada da marca e do modelo)."""
    if busca_modo() == "desligado":
        raise settings.ApiError(409, BUSCA_DESLIGADA)
    if ja := jobs.andando("manual-lote"):
        return ja
    grupos = manual_grupos()
    pedidos = body.get("itens")
    if pedidos is None:
        with BUSCA_LOCK:
            est = busca_estado()
        agora = agora or datetime.now()
        todo = [ms for k, ms in grupos.items() if busca.falta(est, k, agora)]  # Também o que um Limpar apagou
        if not todo:
            raise settings.ApiError(400, "Todos os itens com marca e modelo já foram buscados." if grupos else
                           "Nenhum item com marca e modelo. Escreva os dois no Editar do item.")
    else:
        todo = jobs.escolhidos(pedidos, grupos.values(), lambda ms, quer: any(x["id"] in quer for x in ms))

    def vivo(ms):
        with store.STORE.lock:
            it = next((it for it in map(store.STORE.item, (m["id"] for m in ms)) if it and not store.STORE.is_cons(it["room"])), None)
            return json.loads(json.dumps(it)) if it else None
    return jobs.lote("manual-lote", todo, MAN_LOTE_MAX, lambda _ms, it: buscar_manual(it, de_novo=True), "Buscando", "buscado", "Não consegui buscar agora. Tente de novo em instantes.", vivo)


def manual_apagar(iid) -> dict:
    """Apaga a resposta guardada da marca e do modelo de um item (vale para os iguais); o link guardado na ficha fica."""
    it = busca_item(iid)
    k = busca.chave_de(busca.limpo(it.get("brand")), busca.limpo(it.get("model")))
    with BUSCA_LOCK:
        est = busca_estado()
        if k and k in (est.get("cache") or {}):
            del est["cache"][k]
            files.write_json_atomic(BUSCA_ARQ, est)
    return {}


def manual_limpar(so: str = "") -> dict:
    """Apaga as respostas guardadas e para o lote. Os recalls já vistos e avisados ficam: nenhum aviso volta. So ("manual" ou "recall") apaga só essa
    parte de cada resposta (busca.limpar_parte); o item volta para os que faltam."""
    for jid, job in web_pages.web_jobs():
        if job.get("kind") == "manual-lote":
            job.update(cancelled=True, cleared=True)
            web_pages.WEB_JOBS.pop(jid, None)
    with BUSCA_LOCK:
        est = busca_estado()
        if est.get("cache"):
            if so:
                for e in est["cache"].values():
                    busca.limpar_parte(e, so)
            else:
                est["cache"] = {}
            files.write_json_atomic(BUSCA_ARQ, est)
    return {}
