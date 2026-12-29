"""Os aparelhos do Home Assistant, as pilhas, as peças e a luz de cada item."""
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from integrations import ha_devices
from ai import web_search
from services import item_energy
from services import spare_parts
from data import store
from helpers import dates, text_inventaria as text
from integrations import home_assistant
from services import enabled
import settings
from shared import strip_ids

# Os aparelhos do Home Assistant (ha_devices.py), só com a chave deles. A janela das Configurações lê de novo; o Agora e a ferramenta pilhas
# usam o que foi lido há menos de APARELHOS_VALE segundos. Cada comando do WebSocket é uma conexão: os três registros vão juntos, em linhas
# separadas
APARELHOS_VALE = 120
_aparelhos = {"em": None, "v": [], "luz": []}
_APARELHOS_LOCK = threading.Lock()


def aparelhos_on() -> bool:
    return store.STORE.settings.get("aparelhos") is True and enabled.itens_enabled()


def aparelhos_ler(novo=False) -> list:
    """O que o Home Assistant conhece agora (o montar do ha_devices.py). ApiError quando ele não responde."""
    with _APARELHOS_LOCK:
        if not novo and _aparelhos["em"] is not None and time.monotonic() - _aparelhos["em"] < APARELHOS_VALE:
            return _aparelhos["v"]
        if not settings.SUPERVISOR_TOKEN:
            raise settings.ApiError(503, "Só com o InventarIA instalado no Home Assistant.")
        try:
            with ThreadPoolExecutor(max_workers=4) as ex:
                regs = [ex.submit(home_assistant.ha_ws, {"type": f"config/{t}_registry/list"}) for t in ("device", "entity", "area")]
                estados = ex.submit(home_assistant.ha_request, "GET", "/states", timeout=15)
                devs, ents, areas = (r.result() for r in regs)
                medem = item_energy.medidores(devs, ents, areas, estados.result())
                v = ha_devices.montar(devs, ents, areas, estados.result(), lambda t: strip_ids.sem_ids(t)[0].strip() if not web_search.proibido(t) else "")
        except (settings.ApiError, OSError, ValueError) as e:
            settings.log.warning("aparelhos do Home Assistant: não vieram (%s)", getattr(e, "msg", None) or e)
            raise settings.ApiError(502, "O Home Assistant não respondeu. Tente de novo em instantes.") from None
        _aparelhos.update(em=time.monotonic(), v=v, luz=medem)
        return v


def aparelhos_do_item(it: dict) -> list:
    """Dos últimos lidos, os ligados a este item (sem perguntar ao Home Assistant)."""
    ha = set(it.get("ha") or [])
    return [a for a in _aparelhos["v"] if ha & set(a["ids"])] if ha else []


def pilha_do_item(it: dict) -> dict | None:
    """A pilha escrita no item ou, sem ela, a que o complemento Battery Notes diz do aparelho dele."""
    return ha_devices.clean_pilha(it.get("pilha")) or next((a["pilha"] for a in aparelhos_do_item(it) if a["pilha"]), None)


def pilhas_de_comprar() -> list:
    """As pilhas dos itens ligados a um aparelho, uma de cada tipo: [{id: "pilha:cr2032", name: "Pilha CR2032"}]."""
    if not aparelhos_on():
        return []
    with store.STORE.lock:
        com = [ha_devices.compra_de(pilha_do_item(it)) for it in store.STORE.data.get("items") or [] if it.get("ha")]
    return list({c["id"]: c for c in com if c}.values())


# ---- O que ele usa (spare_parts.py): as peças de um item da casa, com o código e de quanto em quanto tempo se troca
def pecas_on() -> bool:
    return store.STORE.settings.get("pecas") is True and enabled.itens_enabled()


def pecas_de_comprar() -> list:
    """O que os itens da casa usam, para a lista de compras: [{id: "peca:<item>:<peça>", name: "Filtro de água F123"}]."""
    if not pecas_on():
        return []
    with store.STORE.lock:
        fora = {r["id"] for r in store.STORE.data["rooms"] if r.get("kind")}
        return [spare_parts.compra_de(it["id"], p) for it in store.STORE.data.get("items") or [] if it.get("room") not in fora for p in it.get("pecas") or []]


def peca_txt(p: dict) -> str:
    """«Filtro de água F123, troca a cada 6 meses»."""
    return spare_parts.nome_de(p) + (f", troca a cada {dates.dur_text(p['cada'])}" if p.get("cada") else "")


def pilhas_fracas() -> list:
    """Os itens ligados a um aparelho com a bateria fraca e a pilha conhecida, a mais fraca antes: [{id, valor, pilha, compra}]. A
    recarregável fica de fora: não há o que comprar."""
    if not aparelhos_on():
        return []
    aparelhos_ler()
    with store.STORE.lock:
        com = [(min(ns), it.get("name") or "", it["id"], pilha_do_item(it)) for it in store.STORE.data.get("items") or []
               for ns in [[a["bateria"] for a in aparelhos_do_item(it) if a["bateria"] is not None]] if ns and min(ns) <= ha_devices.FRACA]
    return [{"id": iid, "valor": ha_devices.bateria_txt(n), "pilha": ha_devices.pilha_txt(p), "compra": ha_devices.compra_de(p)}
            for n, _nome, iid, p in sorted(com, key=lambda x: (x[0], text.fold(x[1]))) if ha_devices.compra_de(p)]


# ---- quanto cada item gasta de luz (item_energy.py), só com a chave Gasto de luz. As estatísticas dos últimos 30 dias inteiros mudam uma vez por
# dia: valem LUZ_VALE segundos, ou até um item ganhar ou perder um medidor
LUZ_VALE = 3600
_luz = {"em": None, "de": None, "r": {}}
_LUZ_LOCK = threading.Lock()


def luz_on() -> bool:
    return store.STORE.settings.get("luz") is True and aparelhos_on()


def gerencia_kwh() -> float | None:
    """O preço do kWh da Conta de luz do GerencIA, do integracao.json ou, num que não o põe ali, do correria.json."""
    for arq in (settings.GERENCIA_ARQ, os.path.join(os.path.dirname(settings.GERENCIA_ARQ), "correria.json")):
        try:
            with open(arq, encoding="utf-8") as f:
                v = (json.load(f) or {}).get("kwh_preco")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= 20:
            return float(v)
    return None


def luz_ler() -> dict:
    """{gastos: [{id, kwh, reais, dias}], preco, medidores: [{id, nome}]}. ApiError quando o Home Assistant não responde."""
    if not luz_on():
        return {"gastos": [], "preco": None, "medidores": []}
    aparelhos_ler()
    lidos, agora = _aparelhos["luz"], datetime.now().astimezone()
    with store.STORE.lock:
        de_item = item_energy.dos_itens([it for it in store.STORE.data["items"] if not store.STORE.is_cons(it["room"])], lidos)
    ids = {m for ms in de_item.values() for m in ms}
    with _LUZ_LOCK:
        de = (agora.date(), frozenset(ids))
        if ids and (_luz["de"] != de or time.monotonic() - _luz["em"] > LUZ_VALE):
            _luz.update(r=home_assistant.ha_ws(item_energy.pedido(ids, agora), timeout=20) or {}, em=time.monotonic(), de=de)
        r = _luz["r"] if ids else {}
    preco = gerencia_kwh()
    return {"gastos": item_energy.gastos(de_item, r, preco, agora), "preco": preco, "medidores": [{"id": x["id"], "nome": x["nome"]} for x in lidos]}


def r_luz(h, query):
    """O gasto de luz de cada item com medidor, para a ficha, os Gráficos e o Editar. Sempre 200: sem o Home Assistant, erro diz por quê."""
    try:
        h.send_json(luz_ler())
    except settings.ApiError as e:
        settings.log.warning("gasto de luz: não veio (%s)", e.msg)
        h.send_json({"gastos": [], "preco": None, "medidores": [], "erro": "O Home Assistant não respondeu. Tente de novo em instantes."})


def r_aparelhos(h, query):
    """A janela Aparelhos do Home Assistant: {aparelhos: [{ids, nome, marca, modelo, area, comodo, pilha, item}]}. comodo: o do inventário com
    o mesmo nome; item: a quem está ligado. Sempre lê de novo."""
    if not aparelhos_on():
        raise settings.ApiError(409, "Ligue Usar aparelhos do Home Assistant em Mais › Configurações › Integrações.")
    lidos = aparelhos_ler(novo=True)
    with store.STORE.lock:
        salas = {text.fold(r.get("name") or ""): r["id"] for r in store.STORE.data["rooms"] if not r.get("kind")}
        dono = {x: it["id"] for it in store.STORE.data["items"] for x in it.get("ha") or []}
    h.send_json({"aparelhos": [{**{k: a[k] for k in ("ids", "nome", "marca", "modelo", "area")}, "pilha": a["pilha"], "comodo": salas.get(text.fold(a["area"]), "") if a["area"] else "",
                                "item": next((dono[x] for x in a["ids"] if x in dono), "")} for a in lidos]})


def r_pilhas(h, query):
    """O cartão Pilhas fracas do Agora. Sempre 200: sem o Home Assistant, nenhuma."""
    try:
        h.send_json({"pilhas": pilhas_fracas()})
    except settings.ApiError:
        h.send_json({"pilhas": []})
