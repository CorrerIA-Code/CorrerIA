"""As ofertas da última busca: por item, por loja e as que valem hoje."""
import threading

from services import farmacia_popular
from ai import meaning
from data import config, export
from helpers import dates, money, text_economia as text
from matching import match, same_item, size, vocabulary
from search import compare
from services import cheapest, paid_here, price_tiers, popular_pharmacy, shopping_account, shopping_list, tastes
from stores import direct as stores_direct, known_stores, site_age
from assistant import schema
from shared.text_sizes import NAME


def watched_before(ent, generated=None):
    """{rede: dia} dos preços do item que não vieram na última busca (a de todos, `gerado`, ou a só dele, a do preço
    mais novo), como o watched_at da página. A busca que passa da meia-noite é uma só: 1 hora de folga."""
    day = dates.house_day
    at = {r: dates._when(v.get("em")) for r, v in (ent.get("vistos") or {}).items() if isinstance(v, dict)}
    last = max([t for t in [*at.values(), dates._when(generated)] if t], default=0)
    return {r: day(t) for r, t in at.items() if t and last - t > 3600 and day(t) < day(last)}


def totals_by_store(cfg, of, only_missing=False):
    """A conta da melhor loja (a do sensor e do Roteiro), com as lojas: o by_store do shopping_account. only_missing: só o que falta comprar, como no
    Roteiro; o sensor segue com a lista toda."""
    book = cheapest.Prices(cfg, of)
    return *shopping_account.by_store(book, only_missing), book.info


def list_offers(cfg, of):
    """As ofertas vivas (as lojas acompanhadas, sem as escondidas e as vencidas) que são um item da lista (offers_for_item): ([{item,
    produto, loja, preco, preco_normal, desconto, valido_ate}], {itens com oferta}), o maior desconto primeiro. Para o
    binary_sensor.economia_oferta e o economia_promocoes. Sem as de um site novo, que ali ficariam sem a etiqueta."""
    found, with_ = [], set()
    alive = _live_offers(cfg, of)[0]
    for prod, places in _offers_of_items(cfg, alive, _clean_names(shopping_list.list_names(cfg))).items():
        for o in (alive[k] for k in places if not alive[k].get("site_novo")):
            with_.add(prod)
            found.append({"item": prod, "produto": o["produto"], "loja": o["_loja"], "preco": money.number(o["preco_oferta"]),
                          "preco_normal": money.number(o.get("preco_normal")) or None, "desconto": money._pct(o) or None,
                          "valido_ate": o["valido_ate"] if dates.data_ok(o.get("valido_ate")) else None})
    found.sort(key=lambda x: (-(x["desconto"] or 0), x["preco"]))
    return found, with_


def offer_id(o):
    """O id de uma oferta, o mesmo da página (idOf)."""
    return str(o.get("id") or f'{o.get("rede")}|{o.get("produto")}')


_IN_LIST = {"de": None, "jeito": None, "itens": {}}  # {item: o lugar das ofertas dele}: 60 itens e 900 ofertas levam uns 2 s; um item novo, só o dele
_in_list_lock = threading.Lock()


def _clean_names(names):
    """Os nomes dos itens, sem espaço a mais e sem repetir."""
    return list(dict.fromkeys(x for x in (" ".join(str(n).split())[:NAME] for n in names) if x))


def _offers_of_items(cfg, alive, names):
    """{item: os lugares, em `alive`, das ofertas que são ele}, pela regra do Buscar item (offers_for_item). A tela de Ofertas, os sensores e as
    ferramentas perguntam aqui: a conta só é refeita quando a lista, as ofertas ou o dia mudam."""
    mode = meaning.semantic_mode(cfg)  # pelo sentido, os itens disputam a mesma oferta: a conta é da lista toda
    src = ([(offer_id(o), o["produto"], o.get("tamanho"), o.get("unidade")) for o in alive], mode, names if mode else None)
    with _in_list_lock:  # duas páginas ao mesmo tempo: a segunda espera a conta da primeira
        if (_IN_LIST["de"], _IN_LIST["jeito"]) != (src, meaning.comparing_now(cfg)) or len(_IN_LIST["itens"]) > 1000:
            _IN_LIST.update(de=src, itens={})
        kept = _IN_LIST["itens"]
        for prod in names:
            if prod not in kept:
                same = {id(o) for o in offers_for_item(prod, alive, meaning._meaning_of(cfg), names)[0]}
                kept[prod] = [k for k, o in enumerate(alive) if id(o) in same]
        _IN_LIST["jeito"] = meaning.comparing_now(cfg)  # depois da conta, que é quando se sabe se o Gemini respondeu
        return {prod: kept[prod] for prod in names}


def offers_on_list(cfg, of, names):
    """{o id da oferta: [os itens da lista que ela é]}, das ofertas vivas, para o «Está na sua lista» da página, com a mesma regra do
    ofertas_da_lista. nomes: os itens da página, que podem não ter chegado aqui."""
    alive, r = _live_offers(cfg, of)[0], {}
    for prod, places in _offers_of_items(cfg, alive, _clean_names(names)).items():
        for i in dict.fromkeys(offer_id(alive[k]) for k in places):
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
        if isinstance(k, dict) and k.get("beneficio") and not k.get("usado") and (not dates.data_ok(k.get("valido_ate")) or k["valido_ate"] >= today):
            coupons.append(dict(k, _loja=(info.get(k.get("rede")) or {}).get("nome") or known_stores.name_of_id(k.get("rede")), _meu=True))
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


def store_measure(base):
    """«do quilo», «de 800 g»: de quanto é o preço, pela medida da loja, no item contado em unidades que ela vende por quilo; "" quando o preço é o do tamanho do item."""
    m = money.measurement(base.get("quantidade"), base.get("unidade")) if isinstance(base, dict) and base.get("da_loja") else None
    if not m:
        return ""
    return f"do {'quilo' if m[1] == 'kg' else UNIT_TXT[m[1]]}" if money.same_size(m[0], 1) else f"de {size_txt(m)}"


def _in_item_number(item, message):
    """O nome da oferta com as palavras do item no número do item («Ovos brancos», no item «ovo», → «ovo brancos»; «Pães de
    queijo», no «pão», → «pao de queijo»): a palavra inteira não junta o plural das curtas (de 4 letras para cima, o começo
    da palavra já junta «biscoito» e «biscoitos»)."""
    root = {same_item.singular(w): w for w in text.norm(item).split() if w not in stores_direct.EMPTY_SEARCHES and not any(ch.isdigit() for ch in w)}
    out = []
    for w in str(message or "").split():  # a palavra com hífen fica inteira («Couve-flor» não é «couve flor»)
        n = text.norm(w)
        out.append(root[same_item.singular(n)] if " " not in n and same_item.singular(n) in root and root[same_item.singular(n)] != n else w)
    return " ".join(out)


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
    wanted = size.read(item)
    identical_list, other_ones = [], []
    for o, b in zip(offers, matches):
        if b is not True:
            continue
        to = None if o.get("unidade") else compare.offer_size(o)
        same = o.get("unidade") or size.fits(wanted, size.read(str(o.get("produto") or "")), to)
        (identical_list if same else other_ones).append(o)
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
               "confira": "muito diferente do outro preço, à parte", "nao_compro": "a casa não compra isto ali", "novo": "site novo, fora do mais barato",
               paid_here.MISSING: "não tinha hoje", paid_here.OLD: "faz mais de um mês, fora do mais barato"}
SIMILAR_TXT = "é um parecido, não o produto da lista"


def price_sign(seen_at, today=None):
    """De onde veio o preço, como na lista: «encarte até 24/11», «encarte vencido», «da internet, confira na loja»; "" no do site da loja."""
    via = (seen_at or {}).get("via")
    if via == "encarte":
        until = dates.data_ok(seen_at.get("ate"))
        return "encarte" if not until else "encarte vencido" if until < (today or dates.today_br()) else f"encarte até {dates.br_date(until)[:5]}"
    return "da internet, confira na loja" if via == "web" else ""


def _prices_row(data, of, extent):
    """«Arroz 5 kg (na lista, 5 kg), da busca de 12/12/2026: Solaris R$ 24,90 (R$ 4,98 por kg); Lume R$ 26,00 (R$ 5,20 por kg,
    de 10/12)»: cada loja com o preço por medida, o dia em que foi vista quando não é o da busca e o porquê do à parte ou do Parecido. Com mais de uma
    unidade, o de cada uma e o de todas: «Amazon R$ 9,00 cada, R$ 27,00 as 3 unidades»."""
    ent = next((i for i in (of or {}).get("lista") or [] if isinstance(i, dict) and text.norm(i.get("produto")) == text.norm(data["produto"])), {})
    info = export.followed_networks({}, of)[0] if ent.get("vistos") else {}
    day = {text.norm(info[r]["nome"]): dates.day_of(v.get("em")) for r, v in (ent.get("vistos") or {}).items() if r in info and isinstance(v, dict)}
    sign = {text.norm(info[r]["nome"]): price_sign(v) for r, v in (ent.get("vistos") or {}).items() if r in info and isinstance(v, dict)}
    general = dates.day_of((of or {}).get("gerado_em"))
    parts, n = [], data["quantidade"]
    for p in data["precos"][:8]:
        d, one = day.get(text.norm(p["loja"])) or "", money.unit_price(p, n)
        extra = [SEPARATE_TXT.get(p["a_parte"], "à parte") if p.get("a_parte") else by_measure_txt(one, extent),
                 dates.watched_txt(p, "") if p.get("pago") else None, SIMILAR_TXT if p.get("parecido") else None, f'com o seu {p["meu"]}' if p.get("meu") else None, price_tiers.hint_txt(p["mais"]) if p.get("mais") else None, f"de {dates.br_date(d)[:5]}" if dates.data_ok(d) and d != general else None, sign.get(text.norm(p["loja"]))]
        extra = [x for x in extra if x]
        parts.append(f'{p["loja"]} {money.br_price(one)}' + (f" cada, {money.qty_price(p, n)}" if p.get("total") else "") + (f" ({', '.join(extra)})" if extra else ""))
    when = dates._when_search(of) or "da última busca"
    amount = f", {n} unidades" if n > 1 else ""
    measure = store_measure(ent.get("base"))
    if measure:
        amount += f"; a loja vende de outro jeito, e o preço é {measure}"
    return f'{data["produto"]} (na lista' + (f", {size_txt(extent)}" if extent else "") + amount + f"), {when}: " + "; ".join(parts) + "."


HABITS = 60  # os itens que a casa mais leva: a conta de cada um passa por todas as ofertas


def habits(cfg):
    """O que a casa compra ou ama e não está na lista agora, o que mais leva primeiro. É o que faz uma oferta ser para você."""
    here = {text.norm(config.name_of_item(i)) for i in cfg.get("lista") or []}
    bought = sorted((i for i in cfg.get("historico") or [] if isinstance(i, dict) and i.get("compras")), key=lambda i: -len(i["compras"]))
    loved = [a.get("nome") for a in tastes.home_tastes(cfg).get("amados") or [] if isinstance(a, dict)]
    names = dict.fromkeys(str(n) for n in [*loved, *map(config.name_of_item, bought)] if n)
    return [n for n in names if text.norm(n) not in here][:HABITS]


_OF_HABIT = {"de": None, "r": {}}


def offers_of_habit(cfg, of):
    """{o id da oferta: [o que a casa costuma levar que ela é]}, como o offers_on_list."""
    names = habits(cfg)
    key = (names, meaning.semantic_mode(cfg), [(offer_id(o), o["produto"]) for o in _live_offers(cfg, of)[0]])
    if _OF_HABIT["de"] != key:
        _OF_HABIT.update(de=key, r=offers_on_list(cfg, of, names))
    return _OF_HABIT["r"]


def _for_you(cfg, offers, in_list, of_habit=()):
    """A ordem Para você da tela (a nota da página): as da lista, as do que a casa costuma levar e, entre elas, o maior desconto; a de
    um clube de que a casa não é vai para trás."""
    clubs = set(cfg.get("clubes") or [])

    def note(o):
        return ((1000 if offer_id(o) in in_list else 0) + (500 if offer_id(o) in of_habit else 0) + money._pct(o) - (300 if o.get("tipo") == "clube" and o.get("rede") not in clubs else 0))
    return sorted(offers, key=note, reverse=True)
