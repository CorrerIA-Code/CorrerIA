"""Onde um item da lista sai mais barato, quanto dá e se é um Parecido: a única conta do servidor, a mesma da tela (o pricesOf do price-math.js)."""
import functools
from collections import Counter

from data import config, export, files as data_files
from helpers import dates, money, text_economia as text
from matching import loose, store_parts
from search import flyer_prices, results
from services import not_this, offers, own_discount, paid_here, price_tiers, tastes, usual_store
import settings
import state


NOT_BOUGHT = "nao_compro"  # o a_parte do que a casa não compra nesta loja


class Prices:
    """Os preços da última busca, para responder por item e por quantidade. Quem quer saber a loja mais barata pergunta aqui, e não refaz a conta: cada
    conta à parte já disse uma loja diferente da que está na tela. O `tests/test_same_bill.py` compara as duas."""

    def __init__(self, cfg, of):
        self.cfg, self.of = cfg or {}, flyer_prices.without_expired(of or {})
        self.info, is_tracking = export.followed_networks(self.cfg, self.of)
        self.is_tracking = functools.cache(is_tracking)  # a mesma loja é perguntada em cada item
        self.partners = set(self.cfg.get("clubes") or [])
        self.similar = data_files.read_json(loose.SIMILAR, {}) or {}
        self.departments = results.list_departments(self.cfg)
        self.fair = {text.norm(config.name_of_item(i)) for i in self.cfg.get("lista") or [] if isinstance(i, dict) and i.get("setor") == "feira"}  # sem preço nenhum
        self.since = {text.norm(config.name_of_item(i)): dates._when(i.get("desde")) for i in self.cfg.get("lista") or [] if isinstance(i, dict) and i.get("desde")}
        self.items = {text.norm(config.name_of_item(i)): i for i in reversed(self.cfg.get("lista") or []) if config.name_of_item(i)}
        self.own = own_discount.OwnDiscounts(self.cfg)
        self.paid, self.days, self.found = paid_here.all_paid(), usual_store.kept_days(), {}
        for i in self.of.get("lista") or []:
            if isinstance(i, dict):
                self.found.setdefault(text.norm(i.get("produto")), i)

    def _cat(self, network):
        return (self.info.get(network) or {}).get("cat")

    def _sizes(self, ent):
        return [t for t in ent.get("tamanhos") or [] if isinstance(t, dict)]

    def _raw(self, key):
        """O item da busca. O que entrou na lista depois (desde: novo ou de volta do Histórico) só fica com o preço visto depois disso."""
        ent, since = not_this.without_refused(self.found.get(key) or {}, self.items.get(key)), self.since.get(key)
        if not since:
            return ent
        seen_items = ent.get("vistos") or {}
        now = {r for r, v in seen_items.items() if (dates._when((v or {}).get("em")) or 0) > since}
        prices = {r: v for r, v in (ent.get("precos") or {}).items() if r in now}
        sizes = [t for t in self._sizes(ent) if t.get("rede") in now]  # a loja que só tem outro tamanho também foi vista
        return dict(ent, precos=prices, tamanhos=sizes) if prices or sizes else {}

    def _department(self, ent):
        """O setor de um item sem um escolhido: o das lojas de rua em que ele mais aparece, como na tela."""
        prices = Counter(self._cat(r) for r in ent.get("precos") or {} if self.is_tracking(r))
        sizes = Counter(self._cat(t.get("rede")) for t in self._sizes(ent) if self.is_tracking(t.get("rede")))
        present = [d for d in results.DEPARTMENTS if prices[d] or sizes[d]]
        return max(present, key=lambda d: (prices[d] + sizes[d], prices[d]), default=None)

    def department(self, product):
        """O setor do item: o que a pessoa escolheu ou o das lojas que o têm; None sem nenhum."""
        key = text.norm(product)
        return self.departments.get(key) or self._department(self._raw(key))

    def similar_of(self, product):
        """Os similares do item: os da última busca ou, sem nenhum, os guardados de uma busca de antes que não seja de antes de o item entrar na lista."""
        found, department, since = self.entry(product).get("similares") or [], self.department(product), self.since.get(text.norm(product))
        if found:
            return found
        saved = (data_files.read_json(state.SIMILAR_FILE, {}) or {}).get(text.norm(product)) or {}
        if since and str(saved.get("em") or "") <= dates.house_day(since):
            return []
        return [s for s in saved.get("itens") or [] if isinstance(s, dict) and (not department or self._cat(s.get("rede")) in (department, "online"))]

    def entry(self, product, usual=False):
        """O item como a tela compara (o itemOf): só com as lojas do setor dele e as online e, sem nenhuma do setor no tamanho de sempre, no tamanho mais
        comum entre elas. usual: nunca em outro tamanho, para quem compara com o preço de antes ou com o máximo do remédio."""
        key = text.norm(product)
        ent = {} if key in self.fair else self._raw(key)
        department = self.department(product)
        if not department:
            return ent
        ent = dict(ent, similares=[s for s in ent.get("similares") or [] if isinstance(s, dict) and self._cat(s.get("rede")) in (department, "online")])
        prices = {r: v for r, v in (ent.get("precos") or {}).items() if self._cat(r) in (department, "online")}
        sizes = [t for t in self._sizes(ent) if self._cat(t.get("rede")) in (department, "online") and money.qty_ok(t.get("quantidade"))]
        account = Counter(float(t["quantidade"]) for t in sizes if self._cat(t["rede"]) == department)
        if usual or not ent.get("base") or not account or any(self._cat(r) == department for r in prices):
            return dict(ent, precos=prices, tamanhos=sizes)
        other, was = min(account, key=lambda q: (-account[q], q)), ent["base"].get("quantidade")
        rest = [dict(v if isinstance(v, dict) else {"preco": v}, rede=r, quantidade=was) for r, v in prices.items()]  # os do tamanho de antes (online)
        prices = {}
        for t in sizes:
            if t.get("site_novo") or not money.same_size(float(t["quantidade"]), other):
                rest.append(t)
            else:
                prices[t["rede"]] = {k: t.get(k) for k in ("preco", "frete", "prazo_dias") if k == "preco" or "frete" in t} | {k: t[k] for k in ("nome", "rende") if t.get(k)} | ({"obs": t["embalagem"]} if t.get("embalagem") and "frete" not in t else {})
        return dict(ent, precos=prices, tamanhos=rest, base=dict(ent["base"], quantidade=other))

    def base(self, product):
        """(quantidade, unidade): o tamanho que está sendo comparado; None sem ele."""
        b = self.entry(product).get("base")
        return money.measurement(b.get("quantidade"), b.get("unidade")) if isinstance(b, dict) else None

    def price_here(self, product, network, value, n=1, own=True, tiered=True, there=""):
        """O preço deste valor na loja: {preco, total, sem_frete, desconto?, meu?, mais?}, ou None sem preço. preco e sem_frete são os de uma unidade;
        total, o das n. own: com o que é só desta casa, o que dá menos entre o desconto do item e os cupons (meu diz qual foi). tiered: com a faixa da
        quantidade; mais, quantas unidades a mais se pagam. there: o nome do produto na loja."""
        store, item = self.info[network], self.items.get(text.norm(product))
        one = money.store_value(self.cfg, network, value, network in self.partners, store["nome"])
        if not one:
            return None
        pct, shipping = money.discount_pct(self.cfg, network, store["nome"]), (money.shipping_ok(value.get("frete")) or 0) if isinstance(value, dict) else 0
        net = round(one - shipping, 2)
        tiers = [dict(t, preco=money.discounted(t["preco"], pct) if pct else t["preco"]) for t in (price_tiers.of_price(value, item, network) if tiered else [])]
        deals = own and self.own.deals(item, product, network, there) or [{}]

        def unit(k, deal):
            return own_discount.unit_with(price_tiers.unit_at(net, tiers, k), deal)

        def cost(k, deal):
            return max(0.01, round(money.cost_of(round(unit(k, deal) + shipping, 2), value, k) - (deal.get("uma") or 0), 2))

        def best(k):
            return min(deals, key=lambda deal: cost(k, deal))
        used, first = best(n), cost(1, best(1))
        more = price_tiers.nearest(lambda k: cost(k, best(k)), lambda k: unit(k, best(k)), tiers, n)
        return {"preco": first, "total": cost(n, used), "sem_frete": round(first - shipping, 2), **({"desconto": pct} if pct else {}),
                **({"meu": used["de"]} if used else {}), **({"mais": more} if more else {})}

    def _street_store(self, name):
        return next((r for r, i in self.info.items() if i["cat"] != "online" and text.norm(i["nome"]) == text.norm(name) and self.is_tracking(r)), None)

    def _why_not(self, product, network):
        """Por que o preço desta loja fica fora da conta da casa: {} quando ele entra."""
        part = store_parts.not_bought(self.cfg, network, product)
        return {"a_parte": NOT_BOUGHT, "parte": part} if part else {"a_parte": paid_here.MISSING} if paid_here.is_missing_today(self.items.get(text.norm(product)), network) else {}

    def _shelf_rows(self, product, n):
        """O que alguém viu na prateleira, no lugar do preço do site."""
        out = []
        for p in paid_here.shelf_rows(self.items.get(text.norm(product))):
            store, each = self.info.get(p["rede"]), round(float(p["preco"]), 2)
            if store and self.is_tracking(p["rede"]):
                out.append({"rede": p["rede"], "online": store["cat"] == "online", "loja": store["nome"], "tipo": store["tipo"], "preco": each, "total": round(each * n, 2), "sem_frete": each,
                            "pago": p["dia"], "prateleira": True, "oferta": p["oferta"], **self._why_not(product, p["rede"])})
        return out

    def _paid_rows(self, product, prices, n):
        """As lojas da rua que a busca não trouxe, com o que a casa pagou nelas da última vez: o preço já é o do caixa, sem outro desconto."""
        key, department, rows = text.norm(product), self.department(product), []
        for paid in [] if key in self.fair else paid_here.paid_rows(self.paid.get(key), self.items.get(key)):
            network = self._street_store(paid["loja"])
            if not network or network in prices or department and self._cat(network) != department:
                continue
            store, each, why = self.info[network], round(float(paid["preco"]), 2), self._why_not(product, network)
            rows.append({"rede": network, "online": False, "loja": store["nome"], "tipo": store["tipo"], "preco": each, "total": round(each * n, 2), "sem_frete": each, "pago": paid["dia"],
                         **(why or ({"a_parte": paid_here.OLD} if paid_here.is_paid_old(paid["dia"]) else {}))})
        return rows

    def usual_store(self, product):
        """(a rede, {loja, vezes, de}) de onde o item costuma sair mais barato, numa loja da rua em que a casa compra isto; None sem uma."""
        usual = usual_store.usual_of(self.days.get(text.norm(product)))
        network = usual and self._street_store(usual["loja"])
        return (network, usual) if network and not store_parts.not_bought(self.cfg, network, product) else None

    def ranked(self, product, n=1, usual=False):
        """As lojas com preço, na ordem da tela para n unidades: da mais barata à mais cara (no empate, antes a do bairro), depois os Parecidos e, por
        último, os preços à parte. `preco` é o de uma unidade, com o frete; `total`, o das n, com um frete só. usual: só no
        tamanho de sempre, e sem o que é só desta casa (o desconto de um produto, o cupom, a faixa), que não é o preço da loja."""
        key, ent = text.norm(product), self.entry(product, usual)
        aside = ent["a_parte"] if isinstance(ent.get("a_parte"), dict) else {}
        before, new_sites = offers.watched_before(ent, self.of.get("gerado_em")), ent.get("sites_novos") or {}
        similar, rows = self.similar.get(key) or [], [] if usual else self._shelf_rows(product, n)
        shelf = {r["rede"] for r in rows}
        for network, value in (ent.get("precos") or {}).items():
            if network in shelf:
                continue
            store, there = self.info.get(network), not_this.product_of(value)[0]
            price = self.price_here(product, network, value, n, not usual, not usual, there) if self.is_tracking(network) else None
            if not price:
                continue
            why = {} if usual else self._why_not(product, network)
            rows.append({"rede": network, "online": store["cat"] == "online", "loja": store["nome"], "tipo": store["tipo"], **price,
                         **({"la": there} if there else {}), **(why or ({"a_parte": aside[network]} if aside.get(network) else {})),
                         **({"parecido": True} if store["nome"] in similar else {}), **({"visto": before[network]} if before.get(network) else {}),
                         **({"site_novo": new_sites[network]} if new_sites.get(network) else {})})
        rows += [] if usual else self._paid_rows(product, {**(ent.get("precos") or {}), **dict.fromkeys(shelf)}, n)
        return sorted(rows, key=lambda r: (bool(r.get("a_parte")), bool(r.get("parecido")), r["total"], r["online"]))


def house_prices(cfg=None, of=None):
    """Os Prices da casa, já sem o que ela odeia."""
    cfg = config.raw_config() if cfg is None else cfg
    return Prices(cfg, tastes.without_disliked((data_files.read_json(settings.OFFERS, {}) or {}) if of is None else of, cfg))


def right_ones(rows):
    """As linhas do `ranked` que entram na conta: nunca as à parte; o Parecido, só quando nenhuma loja tem o produto certo (o rightOnes da tela)."""
    rows = [r for r in rows if not r.get("a_parte")]
    return [r for r in rows if not r.get("parecido")] or rows


def cheapest(rows):
    """A loja mais barata, ou None."""
    return next(iter(right_ones(rows)), None)


def seen_now(rows):
    """Das que entram na conta, as da última busca: o preço da loja que não respondeu é de outro dia."""
    return [r for r in right_ones(rows) if not r.get("visto") and not r.get("pago")]
