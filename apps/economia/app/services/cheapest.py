"""Onde um item da lista sai mais barato, quanto dá e se é um Parecido: a única conta do servidor, a mesma da tela (o pricesOf do price-math.js)."""
import functools
from collections import Counter

from data import config, export, files as data_files
from helpers import dates, money, text_economia as text
from matching import loose
from search import results
from services import offers, tastes
import settings


class Prices:
    """Os preços da última busca, para responder por item e por quantidade. Quem quer saber a loja mais barata pergunta aqui, e não refaz a conta: cada
    conta à parte já disse uma loja diferente da que está na tela. O `tests/test_same_bill.py` compara as duas."""

    def __init__(self, cfg, of):
        self.cfg, self.of = cfg or {}, of or {}
        self.info, is_tracking = export.followed_networks(self.cfg, self.of)
        self.is_tracking = functools.cache(is_tracking)  # a mesma loja é perguntada em cada item
        self.partners = set(self.cfg.get("clubes") or [])
        self.similar = data_files.read_json(loose.SIMILAR, {}) or {}
        self.departments = results.list_departments(self.cfg)
        self.since = {text.norm(config.name_of_item(i)): dates._when(i.get("desde")) for i in self.cfg.get("lista") or [] if isinstance(i, dict) and i.get("desde")}
        self.found = {}
        for i in self.of.get("lista") or []:
            if isinstance(i, dict):
                self.found.setdefault(text.norm(i.get("produto")), i)

    def _cat(self, network):
        return (self.info.get(network) or {}).get("cat")

    def _sizes(self, ent):
        return [t for t in ent.get("tamanhos") or [] if isinstance(t, dict)]

    def _raw(self, key):
        """O item da busca. O que entrou na lista depois (desde: novo ou de volta do Histórico) só fica com o preço visto depois disso."""
        ent, since = self.found.get(key) or {}, self.since.get(key)
        if not since:
            return ent
        seen_items = ent.get("vistos") or {}
        prices = {r: v for r, v in (ent.get("precos") or {}).items() if (dates._when((seen_items.get(r) or {}).get("em")) or 0) > since}
        return dict(ent, precos=prices) if prices else {}

    def _department(self, ent):
        """O setor de um item sem um escolhido: o das lojas de rua em que ele mais aparece, como na tela."""
        prices = Counter(self._cat(r) for r in ent.get("precos") or {} if self.is_tracking(r))
        sizes = Counter(self._cat(t.get("rede")) for t in self._sizes(ent) if self.is_tracking(t.get("rede")))
        present = [d for d in results.DEPARTMENTS if prices[d] or sizes[d]]
        return max(present, key=lambda d: (prices[d] + sizes[d], prices[d]), default=None)

    def entry(self, product, usual=False):
        """O item como a tela compara (o itemOf): só com as lojas do setor dele e as online e, sem nenhuma do setor no tamanho de sempre, no tamanho mais
        comum entre elas. usual: nunca em outro tamanho, para quem compara com o preço de antes ou com o máximo do remédio."""
        key = text.norm(product)
        ent = self._raw(key)
        department = self.departments.get(key) or self._department(ent)
        if not department:
            return ent
        prices = {r: v for r, v in (ent.get("precos") or {}).items() if self._cat(r) in (department, "online")}
        sizes = [t for t in self._sizes(ent) if self._cat(t.get("rede")) in (department, "online") and money.qty_ok(t.get("quantidade"))]
        account = Counter(float(t["quantidade"]) for t in sizes if self._cat(t["rede"]) == department)
        if usual or not ent.get("base") or not account or any(self._cat(r) == department for r in prices):
            return dict(ent, precos=prices)
        other = min(account, key=lambda q: (-account[q], q))
        prices = {t["rede"]: {k: t.get(k) for k in ("preco", "frete", "prazo_dias") if k == "preco" or "frete" in t}
                  for t in sizes if not t.get("site_novo") and money.same_size(float(t["quantidade"]), other)}
        return dict(ent, precos=prices, base=dict(ent["base"], quantidade=other))

    def base(self, product):
        """(quantidade, unidade): o tamanho que está sendo comparado; None sem ele."""
        b = self.entry(product).get("base")
        return money.measurement(b.get("quantidade"), b.get("unidade")) if isinstance(b, dict) else None

    def ranked(self, product, n=1, usual=False):
        """As lojas com preço, na ordem da tela para n unidades: da mais barata à mais cara (no empate, antes a do bairro), depois os Parecidos e, por
        último, os preços à parte. `preco` é o de uma unidade, com o frete; `total`, o das n, com um frete só. usual: só no
        tamanho de sempre."""
        key, ent = text.norm(product), self.entry(product, usual)
        aside = ent["a_parte"] if isinstance(ent.get("a_parte"), dict) else {}
        before, new_sites = offers.watched_before(ent, self.of.get("gerado_em")), ent.get("sites_novos") or {}
        similar, rows = self.similar.get(key) or [], []
        for network, value in (ent.get("precos") or {}).items():
            store = self.info.get(network)
            one = money.store_value(self.cfg, network, value, network in self.partners, store["nome"]) if self.is_tracking(network) else None
            if not one:
                continue
            pct, shipping = money.discount_pct(self.cfg, network, store["nome"]), (money.shipping_ok(value.get("frete")) or 0) if isinstance(value, dict) else 0
            rows.append({"rede": network, "online": store["cat"] == "online", "sem_frete": round(one - shipping, 2),
                         "loja": store["nome"], "tipo": store["tipo"], "preco": one, "total": money.cost_of(one, value, n),
                         **({"desconto": pct} if pct else {}), **({"a_parte": aside[network]} if aside.get(network) else {}),
                         **({"parecido": True} if store["nome"] in similar else {}), **({"visto": before[network]} if before.get(network) else {}),
                         **({"site_novo": new_sites[network]} if new_sites.get(network) else {})})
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
    return [r for r in right_ones(rows) if not r.get("visto")]
