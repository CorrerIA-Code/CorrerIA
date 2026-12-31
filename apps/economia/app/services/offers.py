"""As ofertas da última busca: por item, por loja e as que valem hoje."""
import threading

from services import farmacia_popular
from ai import meaning
from data import config, export
from helpers import dates, money, text_economia as text
from matching import match, size, vocabulary
from search import compare
from services import popular_pharmacy, restock, shopping_list
from stores import direct as stores_direct, site_age
from assistant import schema
from shared.text_sizes import NAME


def watched_before(ent, generated=None):
    """{rede: dia} dos preços do item que não vieram na última busca (a de todos, `gerado`, ou a só dele, a do preço
    mais novo), como o watched_at da página. A busca que passa da meia-noite é uma só: 1 hora de folga."""
    day = dates.house_day
    at = {r: dates._when(v.get("em")) for r, v in (ent.get("vistos") or {}).items() if isinstance(v, dict)}
    last = max([t for t in [*at.values(), dates._when(generated)] if t], default=0)
    return {r: day(t) for r, t in at.items() if t and last - t > 3600 and day(t) < day(last)}


def prices_of_list(cfg, of):
    """{nome normalizado: preços} dos itens da última busca, como a tela mostra: o item que entrou na lista (desde: a hora dos dados de então, novo
    ou de volta do Histórico) só fica com o preço visto depois disso."""
    since = {text.norm(config.name_of_item(i)): dates._when(i.get("desde")) for i in (cfg or {}).get("lista") or [] if isinstance(i, dict) and i.get("desde")}
    out = {}
    for i in (of or {}).get("lista") or []:
        if not isinstance(i, dict):
            continue
        k, ps, d = text.norm(i.get("produto")), i.get("precos") or {}, since.get(text.norm(i.get("produto")))
        if d:
            seen_items = i.get("vistos") or {}
            ps = {r: v for r, v in ps.items() if (dates._when((seen_items.get(r) or {}).get("em")) or 0) > d}
        out[k] = ps
    return out


def totals_by_store(cfg, of, only_missing=False):
    """A conta da melhor loja (a do sensor e do Roteiro): [(rede, {itens, total, economia})], para cada loja física acompanhada, quantos
    itens da lista têm preço nela, quanto dá (com a quantidade; o clube só onde a pessoa é sócia) e a economia contra a média. Da que tem
    mais itens e, entre elas, a de menor total. O preço à parte (um kit, o baixo demais, o sem tamanho) não conta, como na tela. only_missing: só o que falta
    comprar, como no Roteiro; o sensor segue com a lista toda."""
    info, is_tracking = export.followed_networks(cfg, of)
    partners = set(cfg.get("clubes") or [])
    price_values = prices_of_list(cfg, of)
    aside = {text.norm(i.get("produto")): i["a_parte"] for i in (of or {}).get("lista") or [] if isinstance(i, dict) and isinstance(i.get("a_parte"), dict)}
    items = [(config.name_of_item(it), config.item_qty(it)) for it in cfg.get("lista") or [] if config.name_of_item(it)]
    if only_missing:
        missing = restock.left_to_buy(cfg)
        items = [x for x in items if text.norm(x[0]) in missing]
    by_store = {}
    for prod, q in items:
        ps = {r: money.store_value(cfg, r, v, r in partners, info[r]["nome"]) for r, v in price_values.get(text.norm(prod), {}).items()
              if is_tracking(r) and info[r]["cat"] != "online" and r not in aside.get(text.norm(prod), {})}
        ps = {r: v for r, v in ps.items() if v}
        media = sum(ps.values()) / len(ps) if ps else 0
        for r, v in ps.items():
            t = by_store.setdefault(r, {"itens": 0, "total": 0.0, "economia": 0.0})
            t["itens"] += 1
            t["total"] += v * q
            t["economia"] += (media - v) * q
    return sorted(by_store.items(), key=lambda kv: (-kv[1]["itens"], kv[1]["total"], text.norm(info[kv[0]]["nome"]))), len(items), info


def list_offers(cfg, of):
    """As ofertas vivas (as lojas acompanhadas, sem as escondidas e as vencidas) que são um item da lista (offers_for_item): ([{item,
    produto, loja, preco, preco_normal, desconto, valido_ate}], {itens com oferta}), o maior desconto primeiro. Para o
    binary_sensor.economia_oferta e o economia_promocoes. Sem as de um site novo, que ali ficariam sem a etiqueta."""
    found, with_ = [], set()
    for prod, o in _list_pairs(cfg, [o for o in _live_offers(cfg, of)[0] if not o.get("site_novo")], shopping_list.list_names(cfg)):
        with_.add(prod)
        found.append({"item": prod, "produto": o["produto"], "loja": o["_loja"], "preco": money.number(o["preco_oferta"]),
                        "preco_normal": money.number(o.get("preco_normal")) or None, "desconto": money._pct(o) or None,
                        "valido_ate": o["valido_ate"] if dates.data_ok(o.get("valido_ate")) else None})
    found.sort(key=lambda x: (-(x["desconto"] or 0), x["preco"]))
    return found, with_


def _list_pairs(cfg, offers, names):
    """[(item da lista, oferta)]: cada oferta que é um item da lista, pela regra do Buscar item (offers_for_item)."""
    return [(prod, o) for prod in names for o in offers_for_item(prod, offers, meaning._meaning_of(cfg), names)[0]]


def offer_id(o):
    """O id de uma oferta, o mesmo da página (idOf)."""
    return str(o.get("id") or f'{o.get("rede")}|{o.get("produto")}')


_IN_LIST = {"de": None, "itens": {}}  # {item: os ids das ofertas}: 60 itens e 900 ofertas levam uns 2 s; um item novo, só o dele
_in_list_lock = threading.Lock()


def offers_on_list(cfg, of, names):
    """{o id da oferta: [os itens da lista que ela é]}, das ofertas vivas, para o «Está na sua lista» da página, com a mesma regra do
    ofertas_da_lista. nomes: os itens da página, que podem não ter chegado aqui."""
    names = list(dict.fromkeys(x for x in (" ".join(str(n).split())[:NAME] for n in names) if x))
    alive = _live_offers(cfg, of)[0]
    mode = meaning.semantic_mode(cfg)  # pelo sentido, os itens disputam a mesma oferta: a conta é da lista toda
    src = ([(offer_id(o), o["produto"], o.get("tamanho"), o.get("unidade")) for o in alive], mode, names if mode else None)
    r = {}
    with _in_list_lock:  # duas páginas ao mesmo tempo: a segunda espera a conta da primeira
        if _IN_LIST["de"] != src or len(_IN_LIST["itens"]) > 1000:
            _IN_LIST.update(de=src, itens={})
        items = _IN_LIST["itens"]
        for prod in names:
            if prod not in items:
                items[prod] = [offer_id(o) for o in offers_for_item(prod, alive, meaning._meaning_of(cfg), names)[0]]
            for i in items[prod]:
                r.setdefault(i, []).append(prod)
    return r


def _live_offers(cfg, of):
    """As ofertas e os cupons das lojas acompanhadas, sem as escondidas, com o nome da loja e o tipo. Sem as ofertas vencidas (o valido_ate antes de
    hoje), como os cupons."""
    info, is_tracking = export.followed_networks(cfg, of)
    today = dates.today_br()
    offers, coupons = [], []
    for c in of.get("categorias") or []:
        if not isinstance(c, dict):
            continue
        for o in c.get("ofertas") or []:
            if isinstance(o, dict) and o.get("produto") and money.number(o.get("preco_oferta")) and is_tracking(o.get("rede")) \
                    and not compare.hidden_offer(cfg, o) and (not dates.data_ok(o.get("valido_ate")) or o["valido_ate"] >= today):
                offers.append(dict(o, _loja=info[o["rede"]]["nome"], _cat=c.get("id")))
        for k in c.get("cupons") or []:
            if isinstance(k, dict) and is_tracking(k.get("rede")) and k.get("status") == "confirmado" and k.get("beneficio") \
                    and (not dates.data_ok(k.get("valido_ate")) or k["valido_ate"] >= today):
                coupons.append(dict(k, _loja=info[k["rede"]]["nome"]))
    for k in cfg.get("cupons_meus") or []:
        if isinstance(k, dict) and k.get("beneficio") and (not dates.data_ok(k.get("valido_ate")) or k["valido_ate"] >= today):
            coupons.append(dict(k, _loja=(info.get(k.get("rede")) or {}).get("nome") or k.get("rede") or "", _meu=True))
    offers.sort(key=lambda o: (-money._pct(o), money.number(o["preco_oferta"])))
    return offers, coupons


def coupons_that_fit(coupons, most):
    """Os cupons que cabem numa resposta: saem os das lojas, antes dos que a pessoa guardou."""
    mine_list = [k for k in coupons if k.get("_meu")][:most]
    return [k for k in coupons if not k.get("_meu")][:most - len(mine_list)] + mine_list


def _offer_row(o):
    src, price = money.number(o.get("preco_normal")), money.number(o["preco_oferta"])
    by = money.measurement(1, o.get("unidade")) if o.get("unidade") else None  # o preço por quilo ou por litro
    t = f'- {o["produto"]}, no {o["_loja"]}: {money.br_price(price)}' + (f" por {UNIT_TXT.get(by[1], by[1])}" if by else "") \
        + (f" (era {money.br_price(src)}, {money._pct(o)}% menos)" if money._pct(o) else "")
    extent = None if by else compare.offer_size(o)  # O tamanho e o preço por quilo, litro ou unidade, para comparar
    if extent:
        t += f", {size_txt(extent)}" + (f" ({by_measure_txt(price, extent)})" if by_measure_txt(price, extent) else "")
    if o.get("tipo") == "clube":
        t += ", com o clube da loja"
    if isinstance(o.get("frete"), (int, float)):
        t += f', frete {money.br_price(o["frete"])}' if o["frete"] else ", frete grátis"
    if dates.data_ok(o.get("valido_ate")):
        t += f', até {dates.br_date(o["valido_ate"])}'
    g = popular_pharmacy.free_txt(farmacia_popular.checks(o["produto"][:200]) if o["_cat"] != "petshops" else None)
    return t + site_age.new_site_txt(o) + (f", {g}" if g else "") + f' [{schema.CORRERIA_CATS.get(o["_cat"], o["_cat"])}]'


# A oferta é o item? A regra é a do Buscar item (home_list: o tipo na frente, a palavra inteira, os COMPOSTOS e o «<x> de <item>»), com o
# plural das palavras curtas («ovo» e «Ovos») e o tamanho. Só as letras não bastam: «ovo» está em «Ovomaltine», e «leite», em «Leite
# condensado».
UNIT_TXT = {"L": "litro", "kg": "kg", "un": "unidade", "m": "metro"}


def size_txt(t):
    """("kg") → «500 g»; ("kg") → «1,6 kg»; ("L") → «200 ml»; ("un") → «12 un»."""
    q, u = t
    if u in ("kg", "L") and q < 1:
        return f"{round(q * 1000, 1):g} {'g' if u == 'kg' else 'ml'}".replace(".", ",")
    return f"{round(q, 3):g} {u}".replace(".", ",")


def by_measure_txt(price, t):
    """«R$ 4,98 por kg» (litro, unidade, metro); None sem tamanho, ou com 1 da medida (o preço já é esse)."""
    if not t or not price or t[0] <= 0 or abs(t[0] - 1) < 1e-9:
        return None
    return f"{money.br_price(price / t[0])} por {UNIT_TXT.get(t[1], t[1])}"


def _in_item_number(item, message):
    """O nome da oferta com as palavras do item no número do item («Ovos brancos», no item «ovo», → «ovo brancos»; «Pães de
    queijo», no «pão», → «pao de queijo»): a palavra inteira não junta o plural das curtas (de 4 letras para cima, o começo
    da palavra já junta «biscoito» e «biscoitos»)."""
    root = {shopping_list._singularize(w): w for w in text.norm(item).split() if w not in stores_direct.EMPTY_SEARCHES and not any(ch.isdigit() for ch in w)}
    out = []
    for w in str(message or "").split():  # a palavra com hífen fica inteira («Couve-flor» não é «couve flor»)
        n = text.norm(w)
        out.append(root[shopping_list._singularize(n)] if " " not in n and shopping_list._singularize(n) in root and root[shopping_list._singularize(n)] != n else w)
    return " ".join(out)


def _each_size(ti, o):
    """O tamanho do item é o de cada unidade da oferta («Copo descartável 200 ml» na «Copo 200ml 100 Unidades», «Saco de lixo
    50 L» no «Saco 50 Litros 30 Unidades»): a oferta conta as unidades e o tamanho do item está no nome dela."""
    to = compare.offer_size(o)
    if not ti or ti[1] == "un" or not to or to[1] != "un":
        return False
    for m in stores_direct.UNIT_NAME.finditer(str(o.get("produto") or "")):
        x = size.written_size(m.group(1), m.group(2))
        if x and x[1] == ti[1] and money.same_size(x[0], ti[0]):
            return True
    return False


def offers_for_item(item, offers, vectors_of=None, other_items=()):
    """(mesmas, outras): as ofertas que são o item, pela regra do Buscar item. Com tamanho no nome do item («Arroz 5 kg»), a de outro
    tamanho ou de outra medida vai para outras, para comparar pelo preço por quilo, litro ou unidade; a sem tamanho e a vendida por quilo
    contam. Com Comparar pelo sentido (vectors_of), o sentido decide quando tem certeza; outros: os outros itens da lista, que disputam a
    mesma oferta."""
    if not offers or not vocabulary.search_words(item):
        return [], []
    term_list = [_in_item_number(item, compare.offer_term(o.get("produto"))) for o in offers]
    matches = match.home_list(item, term_list, translate=False)
    if vectors_of:
        matches = meaning._by_meaning(item, term_list, matches, vectors_of, other_items)
    ti = size.name_size(item)
    identical_list, other_ones = [], []
    for o, b in zip(offers, matches):
        if b is not True:
            continue
        to = None if o.get("unidade") else compare.offer_size(o)
        other = ti and to and (to[1] != ti[1] or not money.same_size(to[0], ti[0])) and not _each_size(ti, o)
        (other_ones if other else identical_list).append(o)
    return identical_list, other_ones


def _list_bases(of):
    """{item: (quantidade, unidade)}: o tamanho de sempre de cada item da lista nas lojas, da última busca."""
    out = {}
    for i in (of or {}).get("lista") or []:
        b = i.get("base") if isinstance(i, dict) and isinstance(i.get("base"), dict) else {}
        m = money.measurement(b.get("quantidade"), b.get("unidade"))
        if m:
            out[text.norm(i.get("produto"))] = m
    return out


SEPARATE_TXT = {"tamanho": "sem tamanho no nome, à parte", "kit": "parece caixa ou kit, à parte", "baixo": "baixo demais, à parte",
               "confira": "muito diferente do outro preço, à parte", "novo": "site novo, fora do mais barato"}


def _prices_row(data, of):
    """«Arroz 5 kg (na lista, 5 kg), da busca de 12/12/2026: Solaris R$ 24,90 (R$ 4,98 por kg); Lume R$ 26,00 (R$ 5,20 por kg,
    de 10/12)»: cada loja com o preço por medida, o dia em que foi vista quando não é o da busca e o porquê do à parte."""
    extent = _list_bases(of).get(text.norm(data["produto"]))
    ent = next((i for i in (of or {}).get("lista") or [] if isinstance(i, dict) and text.norm(i.get("produto")) == text.norm(data["produto"])), {})
    info = export.followed_networks({}, of)[0] if ent.get("vistos") else {}
    day = {text.norm(info[r]["nome"]): dates.day_of(v.get("em")) for r, v in (ent.get("vistos") or {}).items() if r in info and isinstance(v, dict)}
    general = dates.day_of((of or {}).get("gerado_em"))
    parts = []
    for p in data["precos"][:8]:
        d = day.get(text.norm(p["loja"])) or ""
        extra = [SEPARATE_TXT.get(p["a_parte"], "à parte") if p.get("a_parte") else by_measure_txt(p["preco"], extent),
                 f"de {dates.br_date(d)[:5]}" if dates.data_ok(d) and d != general else None]
        extra = [x for x in extra if x]
        parts.append(f'{p["loja"]} {money.br_price(p["preco"])}' + (f" ({', '.join(extra)})" if extra else ""))
    when = dates._when_search(of) or "da última busca"
    return f'{data["produto"]} (na lista' + (f", {size_txt(extent)}" if extent else "") + f"), {when}: " + "; ".join(parts) + "."


def _for_you(cfg, offers, in_list):
    """A ordem Para você da tela (a nota da página): as da lista, as de um interesse da casa e, entre elas, o maior desconto; a de
    um clube de que a casa não é vai para trás."""
    wants = set((cfg.get("perfil") if isinstance(cfg.get("perfil"), dict) else {}).get("interesses") or [])
    clubs = set(cfg.get("clubes") or [])

    def note(o):
        return ((1000 if offer_id(o) in in_list else 0) + (500 if wants & {t for t in o.get("tags") or [] if isinstance(t, str)} else 0)
                + money._pct(o) - (300 if o.get("tipo") == "clube" and o.get("rede") not in clubs else 0))
    return sorted(offers, key=note, reverse=True)
