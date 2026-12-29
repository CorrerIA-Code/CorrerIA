"""Rotas: o que a tela pede dos outros apps da casa."""
import urllib.request

from services import merge_rules
from data import clean, store
from integrations import cronologia, economia, memoria, resolvia
from routes import items
from services import devices
import settings
from assistant import definitions_inventaria as definitions


def r_cronologia_carro(h, query):
    """O carro na ficha: {carro: null} quando não há, e o painel do CronologIA para o link."""
    c = cronologia.carro_de((query.get("item") or [""])[0])
    h.send_json({"carro": c, "painel": items.de_quem_abre(h, "cronologia", cronologia.cronologia_painel()) if c else None})


def r_economia_na_lista(h, query):
    """{na_lista: [ids], na_lista_todos}: os consumíveis que já estão na lista de compras, para o Agora e para o carrinho
     de cada um (o lista_de_todos). Sempre 200: sem o EconomIA, nenhum."""
    economia.lista_conferir(economia.consumiveis_acabando(definitions.AGORA_ACABA) + devices.pilhas_de_comprar(), economia.consumiveis_em_uso())
    h.send_json(economia.lista_de_todos())


def r_economia_compras(h, query):
    it = economia.economia_consumivel(str((query.get("item") or [""])[0]))
    c = economia.economia_compras(economia.economia_pedir("GET", "?nome=" + urllib.parse.quote(it["name"])))
    economia.lista_lembrar(it, c["na_lista"])
    h.send_json({"compras": economia._compras_juntadas(it, c)})


def r_economia_fazer(h, query):
    body = h.read_body() or {}
    it = economia.economia_consumivel(str(body.get("item") or ""))
    acao = body.get("acao")
    if acao not in ("lista", "repor", "tirar_lista", "tirar_repor"):
        raise settings.ApiError(400, "acao vale lista, repor, tirar_lista ou tirar_repor.")
    pedido = {"nome": it["name"], "acao": acao}
    if acao == "lista" and isinstance(body.get("lista"), str) and body["lista"].strip():
        pedido["lista"] = " ".join(body["lista"].split())[:60]  # com várias listas prontas lá, a escolhida na tela
    if acao == "lista" and body.get("desfazer") is True:
        pedido["desfazer"] = True  # O Desfazer do Tirar: volta com a quantidade, o setor e as listas
    if acao == "repor":
        if not clean.clean_dur(it.get("dur")):
            raise settings.ApiError(400, "Informe a Duração estimada do consumível para repor de tempos em tempos.")
        pedido["dias"] = clean.clean_dur(it.get("dur"))
    c = economia.economia_compras(economia.economia_pedir("POST", "", pedido))
    economia.lista_lembrar(it, c["na_lista"])
    h.send_json({"compras": economia._compras_juntadas(it, c)})


def r_memoria_anotacoes(h, query):
    it = store.STORE.item(str((query.get("item") or [""])[0]))
    if not it or not memoria.memoria_on() or store.STORE.is_cons(it.get("room")):
        raise settings.ApiError(404, "Item não encontrado.")
    # E as de quem o Juntar pôs nele (o bloco de lá continua com o id de antes)
    outs = [memoria.memoria_pedir(i) for i in [it["id"], *(j["id"] for j in merge_rules.clean_joined(it.get("joined"))[-5:])]]
    ligado, anotacoes = outs[0].get("ligado") is not False, []
    for out in outs if ligado else []:
        ja = {a["bloco_id"] for a in anotacoes}
        anotacoes += [a for a in memoria.memoria_anotacoes(out) if a["bloco_id"] not in ja]
    h.send_json({"anotacoes": anotacoes[:30], "ligado": ligado})


def r_resolvia_listas(h, query):
    if not resolvia.resolvia_on():
        raise settings.ApiError(409, "Ligue Usar equipamentos no ResolvIA para criar tarefas daqui.")
    h.send_json({"listas": resolvia.resolvia_listas()})


def r_resolvia_tarefas(h, query):
    if not resolvia.resolvia_on():
        raise settings.ApiError(409, "Ligue Usar equipamentos no ResolvIA para criar tarefas daqui.")
    item = str((query.get("item") or [""])[0])
    consertos = resolvia.resolvia_consertos(item)
    h.send_json({"tarefas": resolvia.resolvia_tarefas(item), **({"consertos": consertos} if consertos else {})})


def r_resolvia_nova(h, query):
    h.send_json(resolvia.resolvia_nova(h.read_body() or {}, h.user()))


def r_resolvia_concluir(h, query):
    h.send_json(resolvia.resolvia_concluir(h.read_body() or {}, h.user()))
