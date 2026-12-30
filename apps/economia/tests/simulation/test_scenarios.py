"""Cenários da busca de itens do EconomIA, sem internet: os ~300 itens comuns do items.json, cada um com as ofertas inventadas que fazem a busca
errar na vida real (o mesmo tipo de outra marca, outros tamanhos e caixas, as armadilhas que dividem uma palavra com o item, o produto de outro
tipo, o sem tamanho, o preço de caixa, o cosmético, o item escrito de outro jeito), passadas pelo caminho de verdade do servidor
(gerador.Simulador: direct_search com a busca solta, search_shopee, merge_categories, item_offers, list_data, name_size, generic_item,
brands_in_stores, buscar_itens).

O que falha no código de hoje está em known_failures.json, com o motivo: a lista do que falta consertar. Esses testes
rodam como falha esperada; quando o conserto chega, viram «unexpected success» e o run.sh falha até a lista ser refeita:
    python tests/simulation/test_scenarios.py --atualizar (refaz known_failures.json com o código de agora)
    python tests/simulation/test_scenarios.py --resumo (quantos passam e quantos falham, por categoria)
Os cenários tirados da rodada ao vivo (live_run.py) ficam em live_scenarios.json, com marcas inventadas.
"""
import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))

import support  # noqa: E402
from simulation import generator as G  # noqa: E402

FAILURES = os.path.join(HERE, "known_failures.json")
ALIVE = os.path.join(HERE, "live_scenarios.json")
REFRESH = "--atualizar" in sys.argv  # roda sem as falhas esperadas, para refazer a lista
ONLINE_SAMPLE = 13  # o online coberto: o primeiro item de cada setor que tem tamanho de atacado

REASONS = {
    "mesmo_tipo": "o mesmo tipo de produto, de outra marca e no tamanho de sempre, não entrou no preço (ou o mais barato e a economia saíram errados)",
    "tamanhos": "o tamanho menor, o maior ou a caixa não aparece no Comparar tamanhos com a medida certa",
    "titulo": "o tamanho no nome do produto (caixa, fardo, pack, NxQ, leve-pague) não é lido certo pelo tamanho_nome",
    "armadilha": "um produto de outro tipo que divide uma palavra com o item entrou no preço, no Comparar tamanhos ou como parecido",
    "cosmetico": "um cosmético com nome de comida entrou num item de mercado",
    "outro_tipo": "um produto de outro tipo com as outras palavras do item entrou (o casamento ou a busca solta não conferem o tipo)",
    "sem_tamanho": "o produto sem tamanho no nome ficou com o tamanho do item (preço por litro e economia inventados) em vez de ir à parte",
    "economia_sem_tamanho": "o dados_lista (CorrerIA, sensores, exportar) conta na economia o preço sem tamanho que a tela põe à parte",
    "kit": "o preço de caixa no lugar do avulso (12 vezes o comum) não foi posto à parte",
    "economia_kit": "o dados_lista (CorrerIA, sensores, exportar) conta na economia o preço de caixa que a tela põe à parte",
    "digitado": "o item escrito de outro jeito (sem acento, sem hífen, abreviado) não acha o produto",
    "abreviado": "o nome abreviado da loja («Deterg.», «Lte», «Pap. Hig.») não casa com o item",
    "sinonimo": "o nome que a loja usa para o mesmo produto (sinônimo) não casa com o item",
    "generico": "o item sem marca não vai para o Escolher a marca (ou o que se compra a granel vai)",
    "marcas": "o Escolher a marca mostra um produto de outro tipo ou o preço por medida errado",
    "online": "o resultado da Shopee pela API conta como online coberto e a IA não procura no Mercado Livre e na Amazon",
    "vocabulario": "a busca de um item numa loja quebra quando a loja anterior ensinou nomes novos ao vocabulário (visto ao vivo: a loja fica sem preço)",
    "ao_vivo": "padrão de erro visto na rodada ao vivo (live_run.py), refeito com marcas inventadas",
    "oferta": "a oferta do CorrerIA (economia_preco, economia_ofertas, economia_promocoes e o sensor) não é o item: uma armadilha, "
              "o cosmético ou o de outro tipo contou, o do tipo do item não contou ou o outro tamanho não ficou à parte",
}

# As falhas que são um limite das letras, com o porquê (vai para o known_failures.json, depois do motivo). Os cenários rodam sem internet, então
# sem o Comparar pelo sentido (o caminho de quem não liga nada); o sentido é conferido com vetores falsos no tests/test_embeddings.py e medido à mão,
# com a chave, no tests/llm/embeddings.py.
_TRAP = ("limite das letras: a palavra do item está inteira no nome e a outra muda o produto («Alho frito», «Batata "
              "palha»); uma lista dessas palavras só decoraria os cenários. Com o Comparar pelo sentido ligado, o sentido tira "
              "a que fica longe do item (abaixo do SENTIDO_RECUSA)")
LIMITS = {
    "oferta": (("(armadilha)", _TRAP), ("(cosmetico)", _TRAP),
               ("não contou", "limite das letras: a loja chama o mesmo produto por outro nome («Tábua de corte», «Escova dental», "
                              "«Bebida vegetal de amêndoas»). Com o Comparar pelo sentido ligado, o sentido aceita quando tem certeza "
                              "e o tipo do item está no nome")),
}


def _limit(category, detail):
    """O porquê de uma falha que é limite (LIMITES), ou ""."""
    return next((". Por quê: " + t for key, t in LIMITS.get(category, ()) if key in detail), "")


_ctx = {}


def setUpModule():
    t = time.time()
    S, folder, _ = support.server()
    yes = G.Simulator(S)
    cat = G.catalog()
    n = yes.seed(cat)
    _ctx.update(S=S, pasta=folder, sim=yes, cat=cat, memo={}, nomes=n, preparo=round(time.time() - t, 1))


def tearDownModule():
    support.clean(_ctx.get("pasta"))
    sys.modules.pop("server", None)  # o módulo com as lojas de mentira não fica para os outros testes


def _search(key, item, stores, shopee=None):
    """A busca de um cenário, uma vez só (dois testes leem o mesmo resultado: o sem tamanho e a economia dele)."""
    memo = _ctx["memo"]
    if key not in memo:
        memo[key] = _ctx["sim"].fetch(item, stores, shopee)
    return memo[key]


def _still_missing(r, stores):
    return [x for x in stores if x not in r.stores()]


# ---------- os cenários: cada um devolve a lista do que deu errado (vazia: passou) ou None (não se aplica) ----------
def c_same_kind(it):
    A = [G.right(it, 0), G.right(it, 1, 1.08)]
    B = [G.right(it, 2, 0.93)]
    sh = [G.right(it, 3, 1.15)]
    r = _search(("mesmo", it["nome"]), it["nome"], {"sim-alfa": A, "sim-beta": B}, sh)
    probs = []
    still_missing = _still_missing(r, ("Mercado Alfa", "Mercado Beta", "Shopee"))
    if still_missing:
        probs.append(f"«{B[0]['titulo']}» sem preço em {', '.join(still_missing)} ({r.summary()})")
    t = G.size(it["base"])
    if r.base and not G.same_measure((r.base["quantidade"], r.base["unidade"]), (t["total"], t["unidade"])):
        probs.append(f"o tamanho de sempre saiu {r.base['quantidade']:g} {r.base['unidade']}, não {it['base']}")
    if not still_missing:
        mb = r.dl.get("mais_barato") or {}
        if mb.get("loja") != "Mercado Beta":
            probs.append(f"o mais barato saiu {mb.get('loja')}, não Mercado Beta ({r.summary()})")
        echo = round(sh[0]["preco"] - B[0]["preco"], 2)
        if r.economia is None or abs(r.economia - echo) > 0.011:
            probs.append(f"a economia saiu {r.economia}, não {echo:.2f}")
    return probs


def c_sizes(it):
    t = G.size(it["base"])
    extras = []
    m = G.smaller(t)
    if m:
        extras.append(G.right(it, 2, t=m, role="menor"))
    for k, a in enumerate(it.get("atacado") or []):
        extras.append(G.right(it, 3 + k, t=G.size(a), role="atacado"))
    if not extras:
        return None
    A = [G.right(it, 0), G.right(it, 1, 1.05)] + extras
    r = _ctx["sim"].fetch(it["nome"], {"sim-alfa": A, "sim-beta": [G.right(it, 2, 0.97)]})
    probs = []
    if not r.base or not G.same_measure((r.base["quantidade"], r.base["unidade"]), (t["total"], t["unidade"])):
        probs.append(f"o tamanho de sempre saiu {r.base}, não {it['base']}")
    by_id = {x["id"]: x for x in r.sizes}
    for o in extras:
        x = by_id.get(o["id"])
        if not x:
            probs.append(f"«{o['titulo']}» não aparece no Comparar tamanhos ({r.summary()})")
        elif not G.same_measure((x["quantidade"], x["unidade"]), o["esperado"]):
            probs.append(f"«{o['titulo']}» aparece com {x['quantidade']:g} {x['unidade']}, não {o['esperado'][0]:g} {o['esperado'][1]}")
    pus = [x["preco"] / x["quantidade"] for x in r.sizes]
    if pus != sorted(pus):
        probs.append("o Comparar tamanhos não está do mais barato por medida para o mais caro")
    return probs


def size_titles(it):
    """[(rótulo, título, esperado)]: cada caixa do atacado em cada forma e o leve-pague do tamanho avulso."""
    out = []
    for a in it.get("atacado") or []:
        ta = G.size(a)
        if ta["n"] > 1:
            for f in G.SHAPES:
                out.append((f"{f}-{a}", G.title_of(it, G.BRANDS[0], ta, shape=f), (ta["total"], ta["unidade"])))
    t = G.size(it["base"])
    if t["n"] == 1 and t["u"] != "un":
        txt, tl = G.take_pay(t)
        out.append((f"leve-{it['base']}", f"{it['titulo']} {G.BRANDS[0]} {txt}", (tl["total"], tl["unidade"])))
    return out


def c_title(it, label):
    title, esp = next((t, e) for r_, t, e in size_titles(it) if r_ == label)
    read_data = _ctx["S"].name_size(title)
    if not G.same_measure(read_data, esp):
        return [f"«{title}» lido como {read_data}, não {esp[0]:g} {esp[1]}"]
    return []


def c_bad(it, role, name):
    A = [G.right(it, 0), G.bad_value(it, role, name, 1, 0.8)]
    B = [G.bad_value(it, role, name, 2, 0.7)]
    sh = [G.bad_value(it, role, name, 3, 0.6)]
    r = _ctx["sim"].fetch(it["nome"], {"sim-alfa": A, "sim-beta": B}, sh)
    bad = {A[1]["id"]: "Mercado Alfa (junto do certo)", B[0]["id"]: "Mercado Beta (sozinho)", sh[0]["id"]: "Shopee"}
    probs = []
    for p in r.price_values:
        if p["id"] in bad:
            probs.append(f"«{B[0]['titulo']}» virou o preço de {bad[p['id']]}" + (" como parecido" if p["loja"] in r.similar else "")
                         + (f" (à parte: {p['a_parte']})" if p["a_parte"] else ""))
    for x in r.sizes:
        if x["id"] in bad:
            probs.append(f"«{B[0]['titulo']}» entrou no Comparar tamanhos em {bad[x['id']]}")
    return probs


def _strip_size(it):
    A = [G.right(it, 0), G.without_size(it, 1, 0.7)]
    B = [G.without_size(it, 2, 0.6)]
    sh = [G.without_size(it, 3, 2.5)]
    return A, B, sh, _search(("semtam", it["nome"]), it["nome"], {"sim-alfa": A, "sim-beta": B}, sh)


def c_without_size(it):
    A, B, sh, r = _strip_size(it)
    if _ctx["S"].name_size(sh[0]["titulo"]):  # o nome do tipo já traz uma medida ("Saco para lixo 50 litros"): não se aplica
        return None
    without = {A[1]["id"], B[0]["id"], sh[0]["id"]}
    base = r.base and f"{r.base['quantidade']:g} {r.base['unidade']}"
    probs = [f"«{sh[0]['titulo']}» (sem tamanho) ficou como preço de {base} em {p['loja']}: R$ {p['preco']:.2f}"
             for p in r.price_values if p["id"] in without and p["a_parte"] != "tamanho" and base]
    probs += [f"«{sh[0]['titulo']}» (sem tamanho) entrou no Comparar tamanhos" for x in r.sizes if x["id"] in without]
    return probs


def c_savings_without_size(it):
    _A, _B, sh, r = _strip_size(it)
    if _ctx["S"].name_size(sh[0]["titulo"]):
        return None
    if r.economia:
        return [f"dados_lista: economia de R$ {r.economia:.2f} com o preço sem tamanho ({r.summary()})"]
    return []


def _kit(it):
    A, B = [G.right(it, 0)], [G.right(it, 1, 1.05)]
    C = [G.right(it, 2, 12, role="kit")]
    return A, B, C, _search(("kit", it["nome"]), it["nome"], {"sim-alfa": A, "sim-beta": B, "sim-gama": C})


def c_kit(it):
    _A, _B, C, r = _kit(it)
    p = next((p for p in r.price_values if p["id"] == C[0]["id"]), None)
    if p and p["a_parte"] != "kit":
        return [f"R$ {p['preco']:.2f} de «{C[0]['titulo']}» em Mercado Gama (12 vezes o comum) não foi posto à parte ({r.summary()})"]
    return []


def c_savings_kit(it):
    A, B, _C, r = _kit(it)
    echo = round(B[0]["preco"] - A[0]["preco"], 2)
    if r.economia and r.economia > echo + 0.011:
        return [f"dados_lista: economia de R$ {r.economia:.2f} contando a caixa de Mercado Gama (a certa é R$ {echo:.2f})"]
    return []


def _right_in(item, it, name_of_store=None):
    A = [G.right(it, 0, name=name_of_store), G.right(it, 1, 1.05, name=name_of_store)]
    B = [G.right(it, 2, 0.95, name=name_of_store)]
    r = _ctx["sim"].fetch(item, {"sim-alfa": A, "sim-beta": B})
    still_missing = _still_missing(r, ("Mercado Alfa", "Mercado Beta"))
    return [f"«{item}» não achou «{B[0]['titulo']}» em {', '.join(still_missing)}"] if still_missing else []


def c_typed(it):
    d = G.typed(it)
    return _right_in(d, it) if d else None


def c_abbreviated(it):
    return _right_in(it["nome"], it, it["abreviado"]) if it.get("abreviado") else None


def c_synonym(it):
    return _right_in(it["nome"], it, it["sinonimo"]) if it.get("sinonimo") else None


def c_generic(it):
    S = _ctx["S"]
    if not hasattr(S, "generic_item"):
        return None
    wants = not it.get("granel")
    has = S.generic_item(it["nome"])
    if has != wants:
        return [f"item_generico(«{it['nome']}») = {has}, esperado {wants}" + (" (a granel)" if it.get("granel") else " (sem marca: abre o Escolher a marca)")]
    return []


def c_marks(it):
    yes = _ctx["sim"]
    if it.get("granel") or not hasattr(yes.S, "brands_in_stores"):
        return None
    rs = G.bad(it, _ctx["cat"])
    A = [G.right(it, 0), G.right(it, 1, 1.05)] + [G.bad_value(it, p, n, 2 + i, 0.8) for i, (p, n) in enumerate(rs)]
    without = G.without_size(it, 6, 0.7)
    A.append(without)
    box = next((G.size(a) for a in it.get("atacado") or [] if G.size(a)["n"] > 1), None)
    kit = G.right(it, 7, t=box, role="caixa") if box else None
    if kit:
        A.append(kit)
    B = [G.right(it, 2, 0.95)] + [G.bad_value(it, p, n, 3 + i, 0.7) for i, (p, n) in enumerate(rs)]
    rows = yes.brands(it["nome"], {"sim-alfa": A, "sim-beta": B})
    ofs = {o["id"]: o for o in A + B}
    probs, correct = [], 0
    for ln in rows or []:
        ids = {G.id_of(p.get("link")) for p in ln.get("lojas") or []}
        for i in ids:
            o = ofs.get(i)
            if not o:
                continue
            if o["papel"] in ("armadilha", "cosmetico", "outro"):
                probs.append(f"«{o['titulo']}» ({o['papel']}) é uma linha do Escolher a marca")
            elif o["papel"] == "certo":
                correct += 1
            elif o is without and ln.get("por_unidade"):
                probs.append(f"«{o['titulo']}» (sem tamanho) tem preço por medida: {ln['por_unidade']}")
            elif kit and o is kit and ln.get("por_unidade"):
                pu = round(o["preco"] / kit["esperado"][0], 2)
                if abs(ln["por_unidade"] - pu) > max(0.02, pu * 0.011):
                    probs.append(f"«{o['titulo']}» com {ln['por_unidade']} por {kit['esperado'][1]}, não {pu}")
    if not correct:
        probs.append("nenhuma marca do tipo do item no Escolher a marca")
    return probs


def c_online(it):
    """O Buscar item com 2 lojas e a Shopee achando: a IA ainda procura no online (Mercado Livre, Amazon)?"""
    S, yes = _ctx["S"], _ctx["sim"]
    cfg = dict(yes.cfg(it["nome"]), usar_ia=True)
    S.write_json(S.CONFIG, cfg)
    yes.clear()
    yes.enable({"sim-alfa": [G.right(it, 0)], "sim-beta": [G.right(it, 1, 0.95)]}, [G.right(it, 2, 1.1)])
    calls = []
    before = S.search_scripts, S.focused_search

    def scripts(cfg, cats, items=None, read_flyers=True, relax=False):
        return S.direct_search(cfg, items, ("mercados",), relax=relax) + S.search_shopee(cfg, items), {}, {}

    def focused(cfg, items, cats):
        calls.append((list(items), list(cats)))
        return []
    S.search_scripts, S.focused_search = scripts, focused
    try:
        S.search_items([it["nome"]])
    finally:
        S.search_scripts, S.focused_search = before
    if not any(it["nome"] in i and "online" in c for i, c in calls):
        return [f"a IA não procurou «{it['nome']}» no online (chamadas: {calls or 'nenhuma'})"]
    return []


def c_vocabulary():
    """A primeira loja ensina nomes com palavras que o vocabulário não tinha (o learn_names da search_vtex); a segunda loja
    casa (home_list → associadas) com as contagens de antes (stats_vocab só é refeito no write_vocab)."""
    S = _ctx["S"]
    S.stats_vocab()
    S.learn_names([f"Quelbina Zorvex {x} Alvorix 500g" for x in ("Tradicional", "Suave", "Intenso")])
    try:
        S.linked("quelbina")
        return []
    except Exception as e:  # noqa: BLE001
        return [f"associadas quebrou com {type(e).__name__}: {e} (o busca_direta registra «busca direta <loja> '<item>': {e}» e segue sem a loja)"]
    finally:
        S.write_vocab()  # as contagens refeitas, para os outros cenários


def c_live(cen):
    """Um cenário de live_scenarios.json: as ofertas de cada loja (marcas inventadas) e o esperado: "nunca" (ids que não
    podem virar preço nem tamanho), "sempre" (ids que têm de entrar), "a_parte" ({id: "tamanho" ou "kit"}), "economia_max",
    "base" ([quantidade, unidade]) e "tamanho" com "tamanho_de" (a medida com que um id aparece no Comparar tamanhos)."""
    yes = _ctx["sim"]
    stores = {k: [dict(o, papel=o.get("papel", "x"), marca=o.get("marca") or o["titulo"].split()[0]) for o in ofs]
             for k, ofs in (cen.get("lojas") or {}).items()}
    sh = [dict(o, papel=o.get("papel", "x"), marca=o.get("marca") or o["titulo"].split()[0]) for o in cen["shopee"]] if cen.get("shopee") is not None else None
    r = yes.fetch(cen["item"], stores, sh, categories=cen.get("categorias"))
    esp, probs = cen.get("esperado") or {}, []
    tits = {o["id"]: o["titulo"] for ofs in list(stores.values()) + [sh or []] for o in ofs}
    for i in esp.get("nunca") or []:  # nem como preço, nem à parte, nem no Comparar tamanhos
        if i in r.ids():
            probs.append(f"«{tits.get(i, i)}» entrou ({r.summary()})")
    for i in esp.get("sempre") or []:
        if i not in r.ids():
            probs.append(f"«{tits.get(i, i)}» não entrou ({r.summary()})")
    for i, mot in (esp.get("a_parte") or {}).items():
        p = next((p for p in r.price_values if p["id"] == i), None)
        if p and p["a_parte"] != mot:
            probs.append(f"«{tits.get(i, i)}» não ficou à parte ({mot})")
    if "economia_max" in esp and (r.economia or 0) > esp["economia_max"] + 0.011:
        probs.append(f"economia de R$ {r.economia:.2f}, mais que R$ {esp['economia_max']:.2f} ({r.summary()})")
    if "base" in esp:
        q, u = esp["base"]
        if not r.base or not G.same_measure((r.base["quantidade"], r.base["unidade"]), (q, u)):
            probs.append(f"o tamanho de sempre saiu {r.base}, não {q:g} {u}")
    if "tamanho" in esp:
        q, u = esp["tamanho"]
        x = next((x for x in r.sizes if x["id"] == esp.get("tamanho_de")), None)
        if not x or not G.same_measure((x["quantidade"], x["unidade"]), (q, u)):
            probs.append(f"o tamanho de «{tits.get(esp.get('tamanho_de'))}» saiu {x and (x['quantidade'], x['unidade'])}, não {q:g} {u}")
    return probs


def c_offer(it):
    """As ofertas das lojas que o CorrerIA mostra (item_offers): o produto do tipo do item conta; com tamanho no nome do item, o outro tamanho e
    a caixa vão à parte (o preço por medida compara), a não ser que o tamanho do item seja o de cada unidade («Copo 200 ml»); sem tamanho no nome,
    contam; as armadilhas, o cosmético e o de outro tipo nunca (antes, as letras do item dentro do nome bastavam). As ofertas não têm a seção da
    loja nem passam pela IA, como a busca."""
    S = _ctx["S"]
    t = G.size(it["base"])
    right = G.right(it, 0)
    m = G.smaller(t)
    other_items = [G.right(it, 2, t=m, role="menor")] if m else []
    other_items += [G.right(it, 3 + k, t=G.size(a), role="atacado") for k, a in enumerate(it.get("atacado") or [])]
    bad = [G.bad_value(it, role, name, 1 + k, 0.8) for k, (role, name) in enumerate(G.bad(it, _ctx["cat"]))]
    every_one = [right] + other_items + bad
    identical_list, other_ones = S.offers_for_item(it["nome"], [{"produto": o["titulo"], "preco_oferta": o["preco"], "_id": o["id"]} for o in every_one])
    in_m, in_o = {o["_id"] for o in identical_list}, {o["_id"] for o in other_ones}
    probs = [f"«{o['titulo']}» ({o['papel']}) contou como oferta do item" for o in bad if o["id"] in in_m | in_o]
    if right["id"] not in in_m:
        probs.append(f"«{right['titulo']}» não contou como oferta do item" + (" (foi para o outro tamanho)" if right["id"] in in_o else ""))
    ti = S.name_size(it["nome"])
    for o in other_items:  # o tamanho do item que é o de cada unidade da oferta («Copo 200 ml», a caixa com 100): conta
        separate_part = ti is not None and not S._each_size(ti, {"produto": o["titulo"], "preco_oferta": o["preco"]})
        if o["id"] not in (in_o if separate_part else in_m):
            probs.append(f"«{o['titulo']}» ({o['papel']}) " + ("não ficou à parte no outro tamanho" if separate_part else "não contou como oferta do item"))
    return probs


# ---------- a montagem dos testes: uma classe por categoria, um teste por item (e por armadilha, forma…) ----------
def _failures():
    try:
        with open(FAILURES, encoding="utf-8") as f:
            return json.load(f).get("falhas") or {}
    except (OSError, ValueError):
        return {}


def _alive():
    try:
        with open(ALIVE, encoding="utf-8") as f:
            return json.load(f).get("cenarios") or []
    except (OSError, ValueError):
        return []


def cases():
    """[(categoria, nome do teste, função, argumentos)] de todos os cenários."""
    cat = G.catalog()
    out = []

    def put(category, it_name, extra, f, *a):
        name = f"test_{category}__{G.slug(it_name, '_')}" + (f"__{G.slug(extra, '_')}" if extra else "")
        out.append((category, name, f, a))
    online = {}
    for it in cat:
        n = it["nome"]
        put("mesmo_tipo", n, None, c_same_kind, it)
        put("tamanhos", n, None, c_sizes, it)
        for label_text, _, _ in size_titles(it):
            put("titulo", n, label_text, c_title, it, label_text)
        for role, name in G.bad(it, cat):
            put({"armadilha": "armadilha", "cosmetico": "cosmetico", "outro": "outro_tipo"}[role], n, name, c_bad, it, role, name)
        put("sem_tamanho", n, None, c_without_size, it)
        put("economia_sem_tamanho", n, None, c_savings_without_size, it)
        put("kit", n, None, c_kit, it)
        put("economia_kit", n, None, c_savings_kit, it)
        put("digitado", n, None, c_typed, it)
        put("abreviado", n, None, c_abbreviated, it)
        put("sinonimo", n, None, c_synonym, it)
        put("generico", n, None, c_generic, it)
        put("marcas", n, None, c_marks, it)
        put("oferta", n, None, c_offer, it)
        if it.get("atacado") and it["setor"] not in online and len(online) < ONLINE_SAMPLE:
            online[it["setor"]] = it
    for it in online.values():
        put("online", it["nome"], None, c_online, it)
    put("vocabulario", "nomes novos na mesma busca", None, c_vocabulary)
    for cen in _alive():
        put("ao_vivo", cen["nome"], None, c_live, cen)
    return out


NOT_APPLICABLE = []  # os cenários que não valem para o item (sem tamanho, sem sinônimo…): passam, e o --resumo conta à parte


def _test(f, a):
    def t(self):
        probs = f(*a)
        if probs is None:
            NOT_APPLICABLE.append(self)
            return
        if probs:
            self.fail("\n".join(probs))
    return t


def _assemble():
    failures = {} if REFRESH else _failures()
    classes = {}
    for category, name, f, a in cases():
        cls = classes.get(category)
        if cls is None:
            title = "".join(p.capitalize() for p in category.split("_"))
            cls = classes[category] = type(f"Cenario{title}", (unittest.TestCase,), {"__doc__": REASONS[category], "category": category})
        t = _test(f, a)
        t.__name__ = name
        if name in failures:
            t.__doc__ = "Falha conhecida: " + failures[name]
            t = unittest.expectedFailure(t)
        setattr(cls, name, t)
    for cls in classes.values():
        globals()[cls.__name__] = cls
    return classes


CLASSES = _assemble()


# ---------- --atualizar e --resumo ----------
def _run():
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    res = unittest.TestResult()
    t = time.time()
    suite.run(res)
    return res, round(time.time() - t, 1)


def _method(test):
    return test.id().rsplit(".", 1)[-1]


def _category(test):
    return type(test).category


def refresh():
    res, sec = _run()
    failures = {}
    for test, tb in res.failures + res.errors:
        # a primeira linha do que deu errado (o self.fail do teste) ou a última do erro inesperado
        detail = tb.split("AssertionError: ", 1)[1].splitlines()[0] if "AssertionError: " in tb else tb.strip().splitlines()[-1]
        failures[_method(test)] = REASONS[_category(test)] + _limit(_category(test), detail) + ". Hoje: " + detail[:240]
    datum = {"sobre": ("Os cenários de test_scenarios.py que falham no código de hoje, com o motivo: a lista do que falta consertar "
                      "na busca de itens. Refeita por «python tests/simulation/test_scenarios.py --atualizar»; não edite à mão."),
            "falhas": dict(sorted(failures.items()))}
    with open(FAILURES, "w", encoding="utf-8", newline="\n") as f:
        json.dump(datum, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{res.testsRun} cenários em {sec} s; {len(failures)} falhas conhecidas gravadas em {os.path.relpath(FAILURES)}")


def summary():
    res, sec = _run()
    by = {}
    for test, _ in res.failures + res.errors:
        by.setdefault(_category(test), {}).setdefault("falhou", 0)
        by[_category(test)]["falhou"] += 1
    for test, _ in res.expectedFailures:
        by.setdefault(_category(test), {}).setdefault("falha esperada", 0)
        by[_category(test)]["falha esperada"] += 1
    for test in res.unexpectedSuccesses:
        by.setdefault(_category(test), {}).setdefault("consertado", 0)
        by[_category(test)]["consertado"] += 1
    for test in NOT_APPLICABLE:
        by.setdefault(_category(test), {}).setdefault("não se aplica", 0)
        by[_category(test)]["não se aplica"] += 1
    total = {}
    for category, name, _, _ in cases():
        total[category] = total.get(category, 0) + 1
    print(f"{res.testsRun} cenários em {sec} s (preparo {_ctx.get('preparo')} s, {_ctx.get('nomes')} nomes no vocabulário)")
    print(f"{'categoria':<22}{'total':>7}{'passou':>8}{'esperada':>10}{'falhou':>8}{'consertado':>12}{'n/a':>6}")
    for c in REASONS:
        if c not in total:
            continue
        d = by.get(c, {})
        ok = total[c] - sum(d.values())
        print(f"{c:<22}{total[c]:>7}{ok:>8}{d.get('falha esperada', 0):>10}{d.get('falhou', 0):>8}{d.get('consertado', 0):>12}{d.get('não se aplica', 0):>6}")
    if res.failures or res.errors:
        print("\nFalharam sem estar na lista (o código piorou, ou rode --atualizar):")
        for test, tb in (res.failures + res.errors)[:20]:
            print(" -", _method(test), "|", tb.strip().splitlines()[-1][:200])
    if res.unexpectedSuccesses:
        print(f"\n{len(res.unexpectedSuccesses)} da lista passaram agora: rode --atualizar para tirá-los de known_failures.json")
    return 0 if res.wasSuccessful() else 1


if __name__ == "__main__":
    if REFRESH or "--resumo" in sys.argv:
        setUpModule()
        try:
            rc = refresh() if REFRESH else summary()
        finally:
            tearDownModule()
        sys.exit(rc or 0)
    unittest.main()
