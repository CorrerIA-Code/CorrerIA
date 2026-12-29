"""Juntar itens: a janela, o que passa para quem fica e o desfazer."""
import secrets

from services import merge_rules
from data import files, store
from integrations import economia, resolvia
from services import attachments as services_attachments, devices, enabled, features, manual_recall, market_price, news, opinion, warranty
import settings

# ---- O Juntar do Selecionar. O que o app guarda pelo id do item, fora do inventário (os recursos, o parecer,
# o preço de mercado, as novidades, os avisos já mandados), passa para o que ficou; o dos que saíram espera com eles nos Apagados
JUNTADOS: dict = {}  # {código: o que o Desfazer precisa}; só na memória: o Desfazer aparece por segundos
JUNTADOS_MAX = 20


def _fora_do_juntar() -> set:
    """Os campos que as Opções escondem: vêm junto, sem aparecer na frase."""
    return {*(() if enabled.zones_enabled() else ("a zona",)), *(() if store.STORE.settings.get("garantia") is not False else ("a garantia",)),
            *(() if warranty.cartao_on() else ("o cartão da compra",)),
            *(() if manual_recall.busca_modo() != "desligado" else ("a marca", "o modelo", "o manual")),
            *(() if devices.aparelhos_on() else ("a pilha", "o aparelho do Home Assistant"))}


def juntar_frase(veio: dict, cons: bool) -> str:
    """«3 fotos, 1 anexo e as compras»: o que veio dos outros, como a janela e o CorrerIA dizem."""
    return merge_rules.frase({**veio, "anexos": veio.get("anexos") if services_attachments.anexos_enabled() else 0}, compras=cons and economia.economia_on(), fora=_fora_do_juntar())


def juntar_antes(ids) -> dict:
    """A janela do Juntar: {fica, opcoes: {id: {vem, qtd, valor, fora, mesmo: {qtd, valor}}}}: o que viria dos outros se ele
    ficasse; a quantidade e o valor somados e, no mesmo, os de É o mesmo item (num consumível, nenhum)."""
    p = store.STORE.join_preview(ids)
    return {"fica": p["fica"], "opcoes": {iid: {"vem": juntar_frase(v, p["cons"]), "qtd": v["qtd"], "valor": v["valor"], "fora": merge_rules.nao_cabe(v),
                                                "mesmo": None if p["cons"] else {k: m[k] for k in ("qtd", "valor")}}
                                          for iid, (v, m) in p["opcoes"].items()}}


def _junta_guardados(antes: dict, novo: dict) -> list:
    """Passa para o que ficou o que está guardado pelo id dos outros (o dele, se vale, continua). Devolve como era, para o Desfazer:
    [(arquivo, trava, chave dentro do arquivo ou None, o que havia)]."""
    fica, saem, volta = antes["fica"], antes["saem"], []
    iid, sig = fica["id"], news.item_sig(novo)

    def vale(x, it):
        return x if isinstance(x, dict) and x.get("sig") == news.item_sig(it) else None
    for arq, trava in ((settings.REC_FILE, features.REC_LOCK), (settings.PAR_FILE, opinion.PAR_LOCK), (settings.MERC_FILE, market_price.MERC_LOCK)):
        with trava:
            d = files.read_json_ok(arq, None)
            if not isinstance(d, dict):
                continue
            x = next((v for v in (vale(d.get(i["id"]), i) for i in [fica, *saem]) if v), None)
            if x:
                volta.append((arq, trava, None, d.get(iid)))
                d[iid] = {**x, "sig": sig}
                files.write_json_atomic(arq, d)
    with news.NEWS_LOCK:
        d = news.news_read()
        era = [(settings.NEWS_FILE, news.NEWS_LOCK, k, d[k].get(iid)) for k in ("itens", "triagem", "apagadas")]
        res = [d["itens"][i["id"]] for i in [fica, *saem] if isinstance(d["itens"].get(i["id"]), dict) and isinstance(d["itens"][i["id"]].get("news"), dict)]
        if res:  # a conferência mais nova, com as novidades dos outros que ninguém leu
            base = max(res, key=lambda v: str(v.get("at") or ""))
            tem = list(base["news"].get("novidades") or [])
            for n in (n for v in res if v is not base for n in v["news"].get("novidades") or []):
                if n.get("nova") and not any(news.news_mesma(n, o) for o in tem):
                    tem.append(n)
            dia = lambda n: news.news_dia(n.get("data"), True) or (0, 0, 0)  # noqa: E731
            tem = sorted(sorted(tem, key=dia, reverse=True), key=lambda n: not n.get("nova"))[:news.NEWS_MAX]
            d["itens"][iid] = {**base, "sig": sig, "news": {**base["news"], "novidades": sorted(tem, key=dia, reverse=True)}}
        tri = next((v for v in (vale(d["triagem"].get(i["id"]), i) for i in [fica, *saem]) if v), None)
        if tri:
            d["triagem"][iid] = {**tri, "sig": sig}
        apagadas = list(dict.fromkeys(k for i in [*saem, fica] for k in d["apagadas"].get(i["id"]) or [] if isinstance(k, str)))
        if apagadas:
            d["apagadas"][iid] = apagadas[-news.NEWS_APAGADAS_MAX:]
        if res or tri or apagadas:
            volta += era
            files.write_json_atomic(settings.NEWS_FILE, d)
    with manual_recall.BUSCA_LOCK:  # o recall que já foi avisado não avisa de novo
        d = manual_recall.busca_estado()
        av = d.get("avisos_itens") if isinstance(d.get("avisos_itens"), dict) else {}
        x = max((av[i["id"]] for i in [fica, *saem] if isinstance(av.get(i["id"]), dict)), key=lambda v: str(v.get("em") or ""), default=None)
        if x and x != av.get(iid):
            volta.append((manual_recall.BUSCA_ARQ, manual_recall.BUSCA_LOCK, "avisos_itens", av.get(iid)))
            d["avisos_itens"] = {**av, iid: x}
            files.write_json_atomic(manual_recall.BUSCA_ARQ, d)
    with warranty.GARANTIAS_LOCK:  # nem a garantia
        d = files.read_json_ok(warranty.GARANTIAS_ARQ, {})
        av = d.get("avisadas") if isinstance(d, dict) and isinstance(d.get("avisadas"), dict) else {}
        ate = warranty.garantia_ate(novo)
        if ate and av.get(iid) != ate and any(av.get(i["id"]) == ate for i in saem):
            volta.append((warranty.GARANTIAS_ARQ, warranty.GARANTIAS_LOCK, "avisadas", av.get(iid)))
            files.write_json_atomic(warranty.GARANTIAS_ARQ, {**d, "avisadas": {**av, iid: ate}})
    return volta


def _volta_guardados(iid: str, volta: list) -> None:
    for arq, trava, chave, era in volta:
        with trava:
            d = files.read_json_ok(arq, None)
            onde = d if chave is None else d.get(chave) if isinstance(d, dict) else None
            if not isinstance(onde, dict):
                continue
            if era is None:
                onde.pop(iid, None)
            else:
                onde[iid] = era
            files.write_json_atomic(arq, d)


def _tarefas_de(ids: set) -> list:
    """As ligações do ResolvIA com esses itens: [(lista, a taskKey da tarefa, os itens dela)]."""
    return [(eid, chave, itens) for eid, mapa in resolvia._links().items() for chave, itens in mapa.items() if ids.intersection(itens)]


def _ligar_tarefas(ligacoes: list) -> bool:
    """Diz ao ResolvIA os itens de cada tarefa, pelo evento que liga uma tarefa nova (o _ligar: com ele fechado, vai depois)."""
    return resolvia._ligar([(eid, chave, {"entity_id": eid, "tarefa": chave, "equipamento": itens if len(itens) > 1 else itens[0], "origem": "InventarIA"})
                   for eid, chave, itens in ligacoes[:300]])


def juntar_itens(fica, ids, user=None, soma=True) -> dict:
    """O Juntar da tela e do CorrerIA: {item, saem: [os itens], vem: a frase, codigo: o do Desfazer}."""
    out = store.STORE.join_items(fica, ids, user, soma)
    novo, antes = out["item"], out["antes"]
    saem = {i["id"] for i in out["saem"]}
    tarefas = _tarefas_de(saem)
    try:
        volta = _junta_guardados(antes, novo)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:  # os itens já estão juntos: o que faltou se busca de novo
        settings.log.warning("Juntar: o que estava guardado dos outros não passou para %s: %s", novo["id"], e)
        volta = []
    _ligar_tarefas([(eid, chave, list(dict.fromkeys(novo["id"] if x in saem else x for x in itens))) for eid, chave, itens in tarefas])
    codigo = secrets.token_hex(6)
    with store.STORE.lock:
        JUNTADOS[codigo] = {"antes": antes, "volta": volta, "tarefas": tarefas}
        for velho in list(JUNTADOS)[:-JUNTADOS_MAX]:
            del JUNTADOS[velho]
    settings.log.info("Juntar: %s ficou com %s%s", novo["id"], ", ".join(sorted(saem)), f" por {user}" if user else "")
    return {"item": novo, "saem": out["saem"], "cons": out["cons"], "veio": out["veio"], "vem": juntar_frase(out["veio"], out["cons"]), "codigo": codigo}


def juntar_desfazer(codigo) -> list:
    """Tudo como era: os itens, o que estava guardado deles e as tarefas do ResolvIA. Devolve os itens."""
    with store.STORE.lock:
        j = JUNTADOS.get(str(codigo or ""))
        if not j:
            raise settings.ApiError(404, "Não dá mais para desfazer. O que saiu está em Mais › Configurações › Dados › Apagados.")
        itens = store.STORE.unjoin(j["antes"])
        del JUNTADOS[str(codigo)]
    try:
        _volta_guardados(j["antes"]["fica"]["id"], j["volta"])
    except (OSError, ValueError) as e:
        settings.log.warning("Juntar: o Desfazer não devolveu o que estava guardado: %s", e)
    _ligar_tarefas(j["tarefas"])
    return itens
