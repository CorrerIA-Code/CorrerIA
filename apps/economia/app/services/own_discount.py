"""O desconto que é desta casa: o de um produto só (o do laboratório, o de quem assina a ração) e o cupom guardado. Diz como cada um muda o preço. A irmã da
tela é o web/helpers/own-discount.js: mudou uma, mude a outra (o tests/test_own_discount.py compara as duas)."""
import re

from helpers import dates, money
from matching import same_item
from shared.text import fold

MAX_PCT, MAX_OFF = 95, 9999
ITEM, COUPON = "desconto", "cupom"
_NUM = r"(\d[\d.]*(?:,\d{1,2})?)"
# a compra mínima: «acima de R$ 150», «em compras de R$ 100»
_LEAST = re.compile(r"(?:(?:(?:em|nas?|nos?) )?(?:compras?|pedidos?) (?:acima |a partir |minim[oa]s? )?de|acima de|a partir de|minim[oa](?: de)?:?) ?(?:r\$ ?" + _NUM + "|" + _NUM + " reais)")
# o que não dá para calcular: o cupom só é lembrado
_UNCLEAR = re.compile(r"\b(?:ate|cashback|leve|pague|frete|brinde|pontos|gratis|gratuit[oa]|metade|selecionad[oa]s?|participantes?|segund[oa]|2[aª]|pix|boleto|cartao|credito|debito|r\$ ?[\d.,]+ cada|por r\$)(?!\w)", re.A)
_UNCLEAR_RULE = re.compile(r"\b(?:leve|pague|segund[oa] unidade|a partir de \d+ ?(?:un|unid|unidades?|itens|produtos)|selecionad[oa]s?|participantes?)(?!\w)", re.A)
_PCT, _OFF = re.compile(r"(\d{1,2}(?:[.,]\d+)?) ?%"), re.compile(r"r\$ ?" + _NUM + "|" + _NUM + " reais")
_BEFORE = re.compile(r"^(?:cupom|desconto|vale|ganhe|de|com|um|seu|meu|off)(?= |$) ?")
_AFTER = re.compile(r"^(?:de )?(?:desconto|desc\.?|off)?(?: |$)")
_ON = re.compile(r"^(?:em|no|na|nos|nas|para|sobre) (.+)$")
_WHOLE = re.compile(r"^(?:(?:tod[oa]s?|qualquer|[oa]s?|su[oa]s?|primeir[oa]|proxim[oa]|cada) )*(?:compras?|pedidos?|loja|site|app|aplicativo|produtos?|itens|item|carrinho|tudo)"
                    r"(?: (?:no|do|da|na|pelo|pela) (?:app|aplicativo|site|loja))?$")
_WHERE = re.compile(r" (?:no|na|pelo|pela|do|da) (?:app|aplicativo|site|loja|primeira compra|primeiro pedido|proxima compra)$")


def _amount(found):
    return money.number(next((g for g in found.groups() if g), None))


def _products(said):
    """Os produtos de um cupom: «arroz, feijão» são dois; [] na compra toda."""
    parts = [_WHERE.sub("", p.strip(" .:-")) for p in re.split(r"[,;/]| ou ", said)]
    return [p for p in parts if p and not _WHOLE.match(p)]


def read_coupon(coupon):
    """{"pct" ou "valor", "minimo", "produtos"} do que o cupom diz: «20% em protetor solar», «R$ 10 acima de R$ 150». produtos vazio: a compra toda. None
    quando não dá para calcular."""
    said, rule = fold(coupon.get("beneficio")), fold(coupon.get("condicao"))
    least = _LEAST.search(said) or _LEAST.search(rule)
    said = " ".join(_LEAST.sub(" ", said).split())
    if _UNCLEAR.search(said) or _UNCLEAR_RULE.search(rule):
        return None
    pcts, offs = list(_PCT.finditer(said)), list(_OFF.finditer(said))
    if len(pcts) + len(offs) != 1:
        return None
    off = (pcts or offs)[0]
    amount = _amount(off)
    if not amount or pcts and amount > MAX_PCT:
        return None
    before, after = said[:off.start()].strip(), said[off.end():].strip()
    while _BEFORE.match(before):
        before = _BEFORE.sub("", before, count=1)
    before = re.sub(r"(?:^| )(?:com|de|desconto)$|[:\-]$", "", before).strip()
    after = _AFTER.sub("", after, count=1).strip(" .,:-") if after else ""
    on = _ON.match(after)
    if after and not on:
        return None
    named = fold(coupon.get("produto")) or (on[1] if on else before)
    return {"pct" if pcts else "valor": amount, "minimo": (_amount(least) if least else None) or 0, "produtos": _products(named)}


def is_valid(coupon):
    """Vale hoje: não venceu, e ninguém disse que já usou."""
    until = dates.data_ok(coupon.get("valido_ate"))
    return bool(coupon.get("rede") and coupon.get("beneficio")) and not coupon.get("usado") and (not until or until >= dates.today_br())


def is_for(products, name, store_product=""):
    """O cupom destes produtos vale para o item? Só com certeza, e quando o que ele diz está no nome do item ou no do produto da loja."""
    there = set(same_item.words(name)) | set(same_item.words(store_product or ""))
    return any(same_item.compare(p, name) == same_item.SAME and set(same_item.words(p)) <= there for p in products)


def item_discount(item, network):
    """O desconto da casa neste item e nesta loja: {"pct" ou "valor"}, ou None."""
    d = item.get("desconto") if isinstance(item, dict) else None
    if not isinstance(d, dict) or d.get("rede") and d["rede"] != network:
        return None
    pct, off = money.number(d.get("pct")), money.number(d.get("valor"))
    if pct and pct <= MAX_PCT:
        return {"pct": pct}
    return {"valor": off} if off and off <= MAX_OFF else None


def unit_with(price, deal):
    """O preço de uma unidade com o desconto: a porcentagem, ou os reais a menos em cada uma."""
    if deal.get("pct"):
        return money.discounted(price, deal["pct"])
    return max(0.01, round(price - deal["valor"], 2)) if deal.get("valor") else price


class OwnDiscounts:
    """Os descontos da casa, lidos uma vez só."""

    def __init__(self, cfg):
        self.coupons = {}
        for c in cfg.get("cupons_meus") or []:
            if isinstance(c, dict) and is_valid(c):
                self.coupons.setdefault(c["rede"], []).append((c, read_coupon(c)))

    def deals(self, item, name, network, store_product=""):
        """O que pode baixar o preço deste item nesta loja. De cada um: o que é (de), e pct, valor (em cada unidade) ou uma (uma vez só na compra). Nunca
        se somam: quem faz a conta fica com o que dá menos."""
        mine = item_discount(item, network)
        found = [{"de": ITEM, **mine}] if mine else []
        for _, said in self.coupons.get(network, ()):
            if said and not said["minimo"] and (is_for(said["produtos"], name, store_product) if said["produtos"] else said.get("pct")):
                found.append({"de": COUPON, **({"pct": said["pct"]} if said.get("pct") else {"uma": said["valor"]})})
        return found

    def of_order(self, network, lines):
        """O cupom que vale na compra toda desta loja, com ela: {"cupom", "vale", "falta"}: quanto tira, ou quanto falta para a compra alcançar. lines:
        [(nome do item, o produto da loja, quanto deu sem o frete, já tem um cupom)]. None sem nenhum."""
        best, goods = None, round(sum(line[2] for line in lines), 2)
        for c, said in self.coupons.get(network, ()):
            if not said or not said["minimo"] and (said["produtos"] or said.get("pct")):
                continue
            reach = round(sum(v for name, product, v, taken in lines if not taken and (not said["produtos"] or is_for(said["produtos"], name, product))), 2)
            if not reach:
                continue
            missing = max(0, round(said["minimo"] - goods, 2))
            off = 0 if missing else min(reach, round(reach - money.discounted(reach, said["pct"]), 2) if said.get("pct") else said["valor"])
            if best is None or (off, -missing) > (best["vale"], -best["falta"]):
                best = {"cupom": c, "vale": off, "falta": missing}
        return best

    def to_remember(self, network, lines):
        """Os cupons desta loja que não dá para calcular e servem para esta compra."""
        return [c for c, said in self.coupons.get(network, ()) if not said and (not c.get("produto") or any(is_for([c["produto"]], line[0], line[1]) for line in lines))]
