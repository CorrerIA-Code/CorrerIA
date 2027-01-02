"""Comparar uma oferta com as outras lojas."""
import os
import re

from ai import usage
from data import config, files as data_files
from helpers import dates, money, text_economia as text
from matching import item_name, size, vocabulary
from search import answers, focused, queue, results, silent_stores, without_ai
from services import food_rules, options
import settings
import state
from stores import site_age
import contextlib


def screen_comparisons():
    """Os Comparar preço guardados, com o dia nos preços de um site novo."""
    comp, new_ones = comparisons(), site_age._the_new_ones()
    for c in comp.values() if new_ones else []:
        for p in (c.get("precos") if isinstance(c, dict) else None) or []:
            d = new_ones.get(site_age.site_do_link(p.get("fonte"))) if isinstance(p, dict) and p.get("online") else None
            if d:
                p["site_novo"] = d
    return comp


# ---------- comparar uma oferta com as outras lojas ----------
# A oferta pode ser "−49%" numa loja e ainda assim mais cara que o preço normal de outra. O Comparar preço procura o
# mesmo produto nas outras lojas, como o Buscar item (primeiro os sites, a IA só se faltar), sem pôr na lista.
COMPARISONS = os.path.join(settings.DATA, "comparacoes.json")
OFFER_GONE = "Essa oferta não está mais nas ofertas. Toque em Buscar para atualizar."


def find_offer(oid):
    """(categoria, oferta, nome da loja) de uma oferta do ofertas.json, pelo id; (None, None, "") se não houver."""
    of = data_files.read_json(settings.OFFERS, {}) or {}
    for c in of.get("categorias") or []:
        if not isinstance(c, dict):
            continue
        for o in c.get("ofertas") or []:
            if isinstance(o, dict) and o.get("id") == oid and o.get("produto") and money.number(o.get("preco_oferta")):
                names = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
                return c.get("id"), o, names.get(o.get("rede")) or ""
    return None, None, ""


def offer_term(product):
    """O que procurar: o nome da oferta, sem o tamanho que vem depois do " · " ("Xampu Lume Camomila · 200 ml")."""
    return " ".join(str(product or "").split(" · ")[0].split())[:100]


def offer_size(o):
    """O tamanho da oferta numa unidade comum, para comparar pelo preço por quilo, litro ou unidade; None se não souber."""
    if o.get("unidade"):  # preço por quilo ou por litro
        return money.measurement(1, o["unidade"])
    t = o.get("tamanho") if isinstance(o.get("tamanho"), dict) else {}
    return money.measurement(t.get("quantidade"), t.get("unidade")) or size.name_size(str(o.get("produto") or "").replace(" · ", " "))


N_IN_1 = re.compile(r"\b(\d)\s*(?:em|in)\s*(\d)\b", re.I)  # "4 em 1", "2in1": o produto é outro com outro número


def product_words(t):
    """As palavras que dizem qual é o produto (sem tamanho, números e palavras vazias), com o "4 em 1" numa palavra só."""
    return [w for w in vocabulary.search_words(N_IN_1.sub(r"\1em\2", str(t or ""))) if len(w) >= 3]


def never_product(cfg, product):
    """A oferta tem uma das palavras que a pessoa nunca quer ver ("energético", em Configurações › Casa › Nunca mostrar), no começo de uma palavra do
    nome, em qualquer loja e tamanho? A mesma regra do never_term da página."""
    n = " " + text.norm(product or "") + " "
    term_list = ((cfg.get("perfil") or {}).get("nunca_produtos") or []) if isinstance(cfg, dict) else []
    return any(t and (" " + t) in n for t in (text.norm(x) for x in term_list if isinstance(x, str)))


RESTR_TAG = {"lactose": "lactose", "gluten": "gluten", "vegetariano": "carnes", "acucar": "acucar"}


def _qty(v):
    try:
        return max(0, int(float(v)))
    except (TypeError, ValueError):
        return 0


def hidden_offer(cfg, o):
    """A oferta que a tela esconde: a que a pessoa escondeu, a do Nunca mostrar, a de uma etiqueta que ela não quer, a de bebê numa casa sem
    crianças, a de pet sem pets (ou de outro bicho) e a que bate com uma restrição. A mesma regra do escondida da tela, para a Conversa e
    as ferramentas não falarem de oferta que ela não mostra."""
    cfg = cfg if isinstance(cfg, dict) else {}
    p = cfg.get("perfil") if isinstance(cfg.get("perfil"), dict) else {}
    if (o.get("id") or f'{o.get("rede")}|{o.get("produto")}') in set(cfg.get("ocultas") or []):
        return True
    if never_product(cfg, o.get("produto")):
        return True
    tags = [t for t in (o.get("tags") or []) if isinstance(t, str)]
    if any(t in tags for t in (p.get("nunca") or [])):
        return True
    if "bebe" in tags and _qty(p.get("criancas")) + _qty(p.get("bebes")) == 0:
        return True
    if "pet" in tags:
        v = p.get("pets")
        pets = {k: (1 if isinstance(v, list) and k in v else _qty(v.get(k)) if isinstance(v, dict) else 0) for k in ("cachorro", "gato", "outros")}
        if not sum(pets.values()):
            return True
        critters = [b for b in ("gato", "cachorro") if b in tags]
        if critters and not any(pets[b] > 0 for b in critters):
            return True
    return any(r in RESTR_TAG and RESTR_TAG[r] in tags for r in food_rules.whole_house(cfg))


def other_product(offer, name):
    """O produto achado numa loja é outro, não o da oferta? É outro quando o "N em 1" não bate, ou quando o nome tem 2 palavras ou mais que
    a oferta não tem e falta nele alguma palavra da oferta (o "Creme Nivea Men 4 em 1" não é o "Creme de Barbear Nivea Men Sensitive").
    Palavras a mais sozinhas (o "de Oliva" do azeite) não bastam."""
    po, pn = product_words(offer), product_words(name)
    if not po or not pn:
        return False
    n_in_1 = [{w for w in ws if re.fullmatch(r"\dem\d", w)} for ws in (po, pn)]
    if n_in_1[0] and n_in_1[0] != n_in_1[1]:
        return True
    offer_only = [w for w in po if not item_name.word_matches(w, pn)]
    name_only = [w for w in pn if not item_name.word_matches(w, po)]
    return len(name_only) >= 2 and len(offer_only) >= 1


def compare_prices(ent, names, o, store):
    """Os preços das outras lojas para o produto da oferta, do mais barato para o mais caro (um por loja).
    "equivale" é o preço no tamanho da oferta (outro tamanho vale pelo preço por quilo, litro ou unidade); medidas
    diferentes (quilo e litro) ficam de fora. A loja da própria oferta não entra."""
    extent = offer_size(o)
    base = ent.get("base") or {}
    links = ent.get("links") or {}
    own = {text.norm(store), str(o.get("rede") or "")[5:]}
    cands = [(rid, v, (base.get("quantidade"), base.get("unidade")) if base else None, links.get(rid)) for rid, v in (ent.get("precos") or {}).items()]
    cands += [(t.get("rede"), t, (t.get("quantidade"), base.get("unidade")), t.get("fonte"))
              for t in ent.get("tamanhos") or [] if isinstance(t, dict) and base and t.get("rede")]
    best = {}
    for rid, v, med, link in cands:
        name = names.get(rid) or rid[5:]
        total = money.total_value(v)
        if not total or text.norm(name) in own or rid[5:] in own:
            continue
        if isinstance(v, dict) and v.get("obs") and other_product(o.get("produto"), v["obs"]):
            continue  # o que a loja tem é outro produto (outro tipo ou outra versão), não este
        equiv = total
        if extent and med and med[0] and med[1]:
            if med[1] != extent[1]:
                continue
            equiv = round(total / med[0] * extent[0], 2)
        p = {"loja": name, "preco": total, "equivale": equiv}
        if med and med[0] and med[1] and not (extent and money.same_size(med[0], extent[0])):
            p.update(quantidade=med[0], unidade=med[1])
        if isinstance(v, dict) and v.get("carrinho"):
            p["carrinho"] = True
        if str(rid).startswith("onli-"):
            p["online"] = True  # A que não é do bairro: o toque mostra a nota do Reclame Aqui
        if isinstance(v, dict) and text.clipped_text(v.get("obs"), 60):
            p["obs"] = text.clipped_text(v.get("obs"), 60)
        if text.url_ok(link):
            p["fonte"] = link
        k = text.norm(name)
        if k not in best or equiv < best[k]["equivale"]:
            best[k] = p
    return sorted(best.values(), key=lambda p: p["equivale"])


def comparisons():
    d = data_files.read_json(COMPARISONS, {}) or {}
    return d if isinstance(d, dict) else {}


def store_comparison(oid, datum):
    """Guarda a comparação desta oferta e tira as de mais de um mês e, depois de um dia, as das ofertas que já saíram."""
    offers = {o.get("id") for c in (data_files.read_json(settings.OFFERS, {}) or {}).get("categorias") or [] if isinstance(c, dict) for o in c.get("ofertas") or [] if isinstance(o, dict)}
    every_one = {k: v for k, v in comparisons().items() if k != oid and isinstance(v, dict) and dates.is_within(v.get("em"), 30 if k in offers else 1)}
    every_one[oid] = datum
    data_files.write_json(COMPARISONS, every_one)


def _ask_sites(cfg, cats, search_term):
    """(o que os sites acharam, as lojas que não responderam por ele)."""
    silent_stores._SEARCH.clear()
    asked = silent_stores._SEARCH[text.norm(search_term)] = {"achou": [], "nada": [], "falhou": []}
    try:
        return without_ai.search_scripts(cfg, cats, [search_term], read_flyers=False)[0], asked["falhou"]
    finally:
        silent_stores._SEARCH.clear()


def _verdict(search_term, cheap, price_values, new_offer, ai_error, silent):
    """A frase do fim. Sem preço nas outras lojas, nenhuma: só a de quem não respondeu, que podia ter."""
    if cheap:
        return f"{search_term}: mais barato em {cheap[0]['loja']}."
    if price_values:
        return None if new_offer else f"{search_term}: a oferta é o menor preço."
    if ai_error:
        return f"{search_term}: {ai_error}"
    return f"{search_term}: {answers.did_not_reply(silent)}" if silent else None


def compare_offer(oid):
    cfg = config.raw_config()
    usage._local_usage.calls = 0
    my_own = state.SEARCH.get("vez")
    state.SEARCH.update({"rodando": True, "erro": None, "avisos": [], "atual": 1, "total": 1, "chamadas_ia": None, "etapa": None})
    silent_stores.reset_query()
    try:
        if not cfg.get("cep"):
            raise settings.SearchError("Salve o CEP em Configurações › Casa antes de buscar.")
        cat_id, o, store = find_offer(oid)
        if not o:
            raise settings.SearchError(OFFER_GONE)
        search_term = offer_term(o["produto"])
        state.SEARCH["etapa"] = "o preço de " + search_term.lower()
        active = [c for c in (cfg.get("categorias") or list(settings.CATEGORIES)) if c in settings.CATEGORIES]
        # a oferta de uma loja do bairro: as lojas do mesmo tipo e o online; a do online: todas
        cats = [c for c in active if c in (cat_id, "online")] if cat_id in active and cat_id != "online" else active
        cfg_c = dict(cfg, lista=[{"produto": search_term}])
        result, failed = _ask_sites(cfg_c, cats, search_term)

        def prices_for(res):
            names = {r["id"]: r["nome"] for c, _ in res for r in c.get("redes") or [] if isinstance(r, dict) and r.get("id")}
            ent = results.merge_categories([p for _, p in res]).get(search_term)
            return compare_prices(ent, names, o, store) if ent else []

        price_values, ai_error = prices_for(result), None
        if len(price_values) < 2 and options.is_ai_enabled(cfg):
            try:
                result = focused.focused_search(cfg_c, [search_term], cats) + result  # o site da loja por último: vale mais
                price_values = prices_for(result)
            except settings.SearchError as e:
                ai_error = queue._after_and(e)
                settings.log(f"comparar {search_term}: a IA falhou ({e}); ficam os preços dos sites")
        total = round(money.number(o["preco_oferta"]) + (money.shipping_ok(o.get("frete")) or 0), 2)
        silent = [n for n in dict.fromkeys([*failed, *silent_stores.who_is_silent(), *([answers.AI] if ai_error else [])]) if n not in (store, *(p["loja"] for p in price_values))]
        store_comparison(oid, {"em": dates.now(), "produto": search_term, "preco": total, "precos": price_values, **({"sem_resposta": silent} if silent else {})})
        # O preço de um site com menos de 6 meses fica na lista, mas nunca é o menor
        site_age.ask_sites([site_age.site_do_link(p.get("fonte")) for p in price_values if p.get("online")], len(price_values))
        new_ones = site_age._the_new_ones()
        new_offer = results.network_cat(o.get("rede")) == "online" and site_age.site_do_link(o.get("fonte")) in new_ones
        cheap = [p for p in price_values if p["equivale"] < total - 0.005 and not (p.get("online") and site_age.site_do_link(p.get("fonte")) in new_ones)]
        notice = _verdict(search_term, cheap, price_values, new_offer, ai_error, silent)
        state.SEARCH["avisos"] = [notice] if notice else []
        state.SEARCH["chamadas_ia"] = usage._local_usage.calls
        settings.log(f"comparar {search_term}: {len(price_values)} preço(s) em outras lojas, {len(cheap)} mais barato(s), {usage._local_usage.calls} chamada(s) de IA")
    except settings.SearchError as e:
        state.SEARCH["erro"] = str(e)
        settings.log(f"comparar falhou: {e}")
    except Exception as e:  # noqa: BLE001
        state.SEARCH["erro"] = settings.with_reason(settings.SEARCH_FAILED, e)
    finally:
        with contextlib.suppress(OSError):
            vocabulary.write_vocab()
        queue._release(my_own)
