"""Rotas: o que a tela pede dos outros apps da casa."""
import urllib.request

from services import merge_rules
from data import clean, store
from integrations import cronologia, economia, memoria, resolvia
from routes import items
from services import devices
import settings
from assistant import definitions_inventaria as definitions


def r_cronologia_car(h, query):
    """O carro na ficha: {carro: null} quando não há, e o painel do CronologIA para o link."""
    c = cronologia.car_of((query.get("item") or [""])[0])
    h.send_json({"carro": c, "painel": items.whose_opener(h, "cronologia", cronologia.cronologia_panel()) if c else None})


def r_economia_on_list(h, query):
    """{na_lista: [ids], na_lista_todos}: os consumíveis que já estão na lista de compras, para o Agora e para o carrinho
     de cada um (o everyones_list). Sempre 200: sem o EconomIA, nenhum."""
    economia.list_check(economia.running_out_consumables(definitions.NOW_RUNS_OUT) + devices.batteries_to_buy(), economia.consumables_in_use())
    h.send_json(economia.everyones_list())


def r_economia_shopping(h, query):
    it = economia.economia_consumable(str((query.get("item") or [""])[0]))
    c = economia.economia_purchases(economia.economia_request("GET", "?nome=" + urllib.parse.quote(it["name"])))
    economia.list_remember(it, c["na_lista"])
    h.send_json({"compras": economia._merged_purchases(it, c)})


def r_economia_make(h, query):
    body = h.read_body() or {}
    it = economia.economia_consumable(str(body.get("item") or ""))
    action = body.get("acao")
    if action not in ("lista", "repor", "tirar_lista", "tirar_repor"):
        raise settings.ApiError(400, "acao vale lista, repor, tirar_lista ou tirar_repor.")
    request = {"nome": it["name"], "acao": action}
    if action == "lista" and isinstance(body.get("lista"), str) and body["lista"].strip():
        request["lista"] = " ".join(body["lista"].split())[:60]  # com várias listas prontas lá, a escolhida na tela
    if action == "lista" and body.get("desfazer") is True:
        request["desfazer"] = True  # O Desfazer do Tirar: volta com a quantidade, o setor e as listas
    if action == "repor":
        if not clean.clean_dur(it.get("dur")):
            raise settings.ApiError(400, "Informe a Duração estimada do consumível para repor de tempos em tempos.")
        request["dias"] = clean.clean_dur(it.get("dur"))
    c = economia.economia_purchases(economia.economia_request("POST", "", request))
    economia.list_remember(it, c["na_lista"])
    h.send_json({"compras": economia._merged_purchases(it, c)})


def r_memory_notes(h, query):
    it = store.STORE.item(str((query.get("item") or [""])[0]))
    if not it or not memoria.memoria_on() or store.STORE.is_cons(it.get("room")):
        raise settings.ApiError(404, "Item não encontrado.")
    # E as de quem o Juntar pôs nele (o bloco de lá continua com o id de antes)
    outs = [memoria.memoria_request(i) for i in [it["id"], *(j["id"] for j in merge_rules.clean_joined(it.get("joined"))[-5:])]]
    is_enabled, annotations = outs[0].get("ligado") is not False, []
    for out in outs if is_enabled else []:
        already = {a["bloco_id"] for a in annotations}
        annotations += [a for a in memoria.memoria_notes(out) if a["bloco_id"] not in already]
    h.send_json({"anotacoes": annotations[:30], "ligado": is_enabled})


def r_resolvia_lists(h, query):
    if not resolvia.resolvia_on():
        raise settings.ApiError(409, "Ligue Usar equipamentos no ResolvIA para criar tarefas daqui.")
    h.send_json({"listas": resolvia.resolvia_lists()})


def r_resolvia_tasks(h, query):
    if not resolvia.resolvia_on():
        raise settings.ApiError(409, "Ligue Usar equipamentos no ResolvIA para criar tarefas daqui.")
    item = str((query.get("item") or [""])[0])
    repairs = resolvia.resolvia_repairs(item)
    h.send_json({"tarefas": resolvia.resolvia_tasks(item), **({"consertos": repairs} if repairs else {})})


def r_resolvia_new(h, query):
    h.send_json(resolvia.resolvia_new(h.read_body() or {}, h.user()))


def r_resolvia_complete(h, query):
    h.send_json(resolvia.resolvia_complete(h.read_body() or {}, h.user()))
