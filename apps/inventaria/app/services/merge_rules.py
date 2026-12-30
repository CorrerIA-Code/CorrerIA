"""As contas do Juntar do Selecionar: de 2 a 6 itens do mesmo tipo, um fica com o que os outros tinham: as fotos, os anexos, o que nele
estava vazio, a quantidade com o valor (somam; ou, no mesmo item cadastrado mais de uma vez, ficam os dele) e, num consumível, o gosto e
a compra mais nova. A janela mostra antes o mesmo que o servidor grava. Quem guarda, manda os outros para os Apagados e muda quem
apontava para eles é o Store.join_items.

O que fica lembra quem entrou nele em joined: [{id, name, ean?}]. Por ele, a busca, a Nota fiscal e o Comprei hoje acham o item pelo nome
(ou pelo código de barras) anterior, e as tarefas do ResolvIA e as anotações do MemorIA dos outros aparecem na ficha."""
from __future__ import annotations

import copy
import math
import re
from datetime import date, datetime, time, timedelta

from integrations import ha_devices
from services import spare_parts

MIN, MAX = 2, 6
PHOTOS, ATTACHMENTS = 12, 6  # o que cabe num item (o clean_photos e o ATTACHMENTS_MAX do settings.py)
REMEMBERS = 30  # quantos o joined guarda
QTY_MAX = 30  # o texto da quantidade
OLDEST = date(2000, 1, 1)  # a data de um valor vai até aqui (o attachment_day do clean.py)
NO_CAT = ("", "outros", "c-outros")
EAN = re.compile(r"\bEAN (\d{8,14})\b")  # como a Nota fiscal deixa nos detalhes
SAFE_ID = re.compile(r"[A-Za-z0-9._-]{1,80}")
COUNTED_FIELDS = ("details", "zone", "flag", "value", "warranty", "arrived", "card", "brand", "model", "manual", "pilha", "ha", "medidor", "pecas", "fipe", "sale", "lentTo", "dur", "validade", "usedIn", "gosto",
          "photos", "anexos")


def _equal(a, b) -> bool:
    return " ".join(str(a or "").lower().split()) == " ".join(str(b or "").lower().split())


def most_complete(items: list) -> dict:
    """O que já vem marcado: um em uso antes de um arquivado; o de mais campos preenchidos; depois, o de mais fotos e anexos e o de
    detalhes mais compridos. No empate, o primeiro."""
    return max(items, key=lambda it: (not it.get("archived"), sum(bool(it.get(k)) for k in COUNTED_FIELDS) + ((it.get("cat") or "") not in NO_CAT),
                                      len(it.get("photos") or []) + len(it.get("anexos") or []), len(str(it.get("details") or ""))))


def clean_joined(v) -> list:
    """O joined como o app o grava (de um .json importado também)."""
    out, seen_items = [], set()
    for x in v if isinstance(v, list) else []:
        iid = x.get("id") if isinstance(x, dict) else None
        if not isinstance(iid, str) or not SAFE_ID.fullmatch(iid) or iid in seen_items:
            continue
        seen_items.add(iid)
        eans = [e for e in (x.get("ean") if isinstance(x.get("ean"), list) else []) if isinstance(e, str) and re.fullmatch(r"\d{8,14}", e)][:6]
        out.append({"id": iid, "name": " ".join(str(x.get("name") or "").split())[:200], **({"ean": eans} if eans else {})})
    return out[-REMEMBERS:]


def clean_names(v, name="", they_fit: int = 5) -> list:
    """Os nomes que um consumível já teve (o oldNames), sem repetir nem o de hoje; ficam os últimos."""
    today, by = " ".join(str(name or "").split()), {}
    for x in v if isinstance(v, list) else []:
        n = " ".join(x.split())[:200] if isinstance(x, str) else ""
        if n and not _equal(n, today):
            by.pop(n.lower(), None)
            by[n.lower()] = n
    return list(by.values())[-they_fit:]


def sum_qty(texts: list) -> str:
    """«2» e «1»: «3». Com um texto no meio («1 jogo»), um ao lado do outro; não cabendo, a do que fica."""
    ts = [re.sub(r"^~\s*", "", str(t or "1").strip()) or "1" for t in texts]
    if all(re.fullmatch(r"\d{1,9}", t) for t in ts):
        return str(sum(map(int, ts)))
    together = " + ".join(ts)
    return together if len(together) <= QTY_MAX else ts[0]


def merge(stays: dict, other_items: list, cons: bool = False, total: bool = True) -> tuple[dict, dict]:
    """(o item que fica, já com tudo; o que veio dos outros: {fotos, fotos_fora, anexos, anexos_fora, campos, qtd, valor}).
    A quantidade e o valor (o total) somam; sem soma (É o mesmo item, na janela), são os do que fica e, se ele não tem valor, vem
    o do primeiro que tem."""
    new_item, fields = copy.deepcopy(stays), []

    def brings(name, *ks, src=other_items):
        """O campo vazio recebe o do primeiro que o tem, com os que andam com ele (o ano da FIPE, o dia do empréstimo)."""
        owner = None if new_item.get(ks[0]) else next((o for o in src if o.get(ks[0])), None)
        if owner:
            new_item.update({k: copy.deepcopy(owner[k]) for k in ks if owner.get(k) is not None})
            fields.append(name if isinstance(name, str) else name(owner))

    if (new_item.get("cat") or "") in NO_CAT:
        owner = next((o for o in other_items if (o.get("cat") or "") not in NO_CAT), None)
        if owner:
            new_item["cat"] = owner["cat"]
            fields.append("a categoria")
    brings("os detalhes", "details")
    brings("a observação", "flag")
    brings("a zona", "zone", src=[o for o in other_items if o.get("room") == stays.get("room")])
    came = {"campos": fields, "qtd": None, "valor": None}
    if cons:
        _consumable(new_item, stays, other_items, fields, brings)
    else:
        # a marca e o modelo andam juntos: nunca o modelo de um aparelho de outra marca
        serve = lambda o: all(not new_item.get(k) or not o.get(k) or _equal(new_item[k], o[k]) for k in ("brand", "model"))  # noqa: E731
        brings("a marca", "brand", src=[o for o in other_items if serve(o)])
        brings("o modelo", "model", src=[o for o in other_items if serve(o)])
        brings("o manual", "manual", src=[o for o in other_items if new_item.get("brand") and all(_equal(new_item.get(k), o.get(k)) for k in ("brand", "model"))])
        brings("a pilha", "pilha", src=[o for o in other_items if serve(o)])
        ha = ha_devices.clean_ha([x for o in (stays, *other_items) for x in o.get("ha") or []])  # Os aparelhos do Home Assistant dos dois
        if ha != (stays.get("ha") or []):
            new_item["ha"] = ha
            fields.append("o aparelho do Home Assistant")
        brings("o medidor de luz", "medidor")
        uses = spare_parts.clean([p for o in (stays, *(o for o in other_items if serve(o))) for p in o.get("pecas") or []])  # As peças dos dois
        if len(uses) > len(stays.get("pecas") or []):
            new_item["pecas"] = uses
            fields.append("o que ele usa")
        if new_item.get("cat") == "veiculos":
            brings("a Tabela FIPE", "fipe", "fipeYear", src=[o for o in other_items if o.get("cat") == "veiculos"])
        brings("a garantia", "warranty")
        brings("o dia em que chegou", "arrived")
        brings("o cartão da compra", "card")
        brings("o À venda", "sale")
        brings("o emprestado", "lentTo", "lentAt")
        all_items = [stays, *other_items]
        owner = next((x for x in all_items if x.get("value")), None)  # de quem é o valor e o dia dele
        if total:
            new_item["qty"] = sum_qty([x.get("qty") for x in all_items])
            new_item["value"] = round(sum(float(x.get("value") or 0) for x in all_items), 2)
        elif owner:
            new_item["value"] = owner["value"]
        if owner and owner is not stays and (owner.get("valueAt") or owner.get("createdAt")):
            new_item["valueAt"] = owner.get("valueAt") or owner["createdAt"]
        came["qtd"], came["valor"] = str(new_item.get("qty") or "1"), new_item.get("value") or 0
        came["anexos"], came["anexos_fora"] = _files(new_item, other_items, "anexos", ATTACHMENTS, lambda a: a.get("file"))
    came["fotos"], came["fotos_fora"] = _files(new_item, other_items, "photos", PHOTOS, lambda f: f)
    src = {f: u for x in [*reversed(other_items), stays] for f, u in (x.get("photoSrc") or {}).items() if f in (new_item.get("photos") or [])}
    if src:
        new_item["photoSrc"] = src
    remembers = [x for o in other_items for x in [{"id": o["id"], "name": o.get("name") or "", "ean": list(dict.fromkeys(EAN.findall(str(o.get("details") or ""))))}, *(o.get("joined") or [])]]
    new_item["joined"] = clean_joined([*(stays.get("joined") or []), *remembers])
    names = clean_names([n for x in (stays, *other_items) for n in x.get("oldNames") or []], new_item.get("name")) if cons else []
    if names:  # E os nomes que os consumíveis já tiveram
        new_item["oldNames"] = names
    return new_item, came


def total_day(new_item: dict, items: list, rate, today_value, today: date) -> str:
    """Com Somar, a data do valor (valueAt) que o novo recebe: a que faz o total valer hoje o que os itens valiam separados, cada um com a
    data e a taxa por ano da categoria dele. Vazio: a que ele já tem serve. taxa(item), em %."""
    day = lambda it: it.get("valueAt") or it.get("createdAt")  # noqa: E731
    before = sum(today_value(float(i.get("value") or 0), day(i), rate(i), today) for i in items)
    error = lambda d: abs(today_value(new_item["value"], d, rate(new_item), today) - before)  # noqa: E731
    try:
        days = math.log(before / new_item["value"]) / math.log(1 - rate(new_item) / 100) * 365.25
    except (ValueError, ZeroDivisionError):  # nenhum tem valor, ou a categoria não perde nada (ou perde tudo): a data não muda a conta
        return ""
    days = min(max(days, 0), (today - OLDEST).days)
    best = min((today - timedelta(days=n) for n in (math.floor(days), math.ceil(days))), key=error)
    if error(day(new_item)) < error(best) + 0.005:
        return ""
    # ao meio-dia: a data à meia-noite é a de uma compra (o seguro.compra), e esta é uma conta
    return datetime.combine(best, time(12)).astimezone().isoformat(timespec="seconds")


def _files(new_item, other_items, k, they_fit, key) -> tuple[int, int]:
    """As fotos (ou os anexos) dos outros depois das do que fica, sem repetir, até o que cabe: (vieram, ficaram de fora)."""
    item_list = list(new_item.get(k) or [])
    has, more = {key(x) for x in item_list}, []
    for x in (x for o in other_items for x in o.get(k) or []):
        if key(x) not in has:
            has.add(key(x))
            more.append(copy.deepcopy(x))
    fits = more[:max(0, they_fit - len(item_list))]
    if fits:
        new_item[k] = item_list + fits
    return len(fits), len(more) - len(fits)


def _consumable(new_item, stays, other_items, fields, brings) -> None:
    brings("a duração", "dur")
    # A validade e o lote são da embalagem em uso (os do arquivado acabaram com ele): os da compra mais nova, de onde a duração conta. Sem eles, os
    # de outra embalagem em uso, a não ser que a data tenha passado antes dessa compra: a embalagem já acabou
    purchase = lambda x: str(x.get("durAt") or x.get("createdAt") or "")  # noqa: E731
    in_use = [x for x in (stays, *other_items) if not x.get("archived")] or [stays]
    new_one = max(in_use, key=purchase)
    ran_out = lambda x: x is not new_one and new_item.get("dur") and "" < str(x.get("validade") or "") < purchase(new_one)[:10]  # noqa: E731
    owner = next((x for x in (new_one, *in_use) if (x.get("validade") or x.get("lote")) and not ran_out(x)), {})
    if owner is not stays:
        for k in ("validade", "lote", "valAt"):
            new_item.pop(k, None)
            if owner.get(k):
                new_item[k] = owner[k]
        if owner:
            fields.append("a validade")
    uses = lambda x: x["usedIn"] if isinstance(x.get("usedIn"), list) else [x["usedIn"]] if x.get("usedIn") else []  # noqa: E731
    where = list(dict.fromkeys(r for x in [stays, *other_items] for r in uses(x)))
    if len(where) > len(uses(stays)):
        new_item["usedIn"] = where
        fields.append("onde se usa")
    brings(lambda o: "o Amei" if (o["gosto"] or {}).get("v") == "amei" else "o Odiei", "gosto")
    # a compra mais nova: a duração conta dela
    when = max(str(x.get("durAt") or x.get("createdAt") or "") for x in [stays, *other_items])
    if new_item.get("dur") and when and when != str(stays.get("durAt") or stays.get("createdAt") or ""):
        new_item["durAt"] = when
    they_leave = {o["id"] for o in other_items}
    if new_item.get("archived") and any(not o.get("archived") for o in other_items):  # um deles está em uso
        new_item.pop("archived", None), new_item.pop("replacedBy", None)
    if new_item.get("replacedBy") in they_leave:
        new_item.pop("replacedBy")


def list_e(xs: list) -> str:
    return " e ".join(x for x in (", ".join(xs[:-1]), *xs[-1:]) if x)


def sentence(came: dict, purchases: bool = False, outside=()) -> str:
    """«3 fotos, 1 anexo, a garantia e as compras»; com mais de três campos, os três primeiros e quantos mais. fora: os nomes do que
    está desligado nas Opções (vem junto, sem aparecer)."""
    n, a = came.get("fotos") or 0, came.get("anexos") or 0
    fields = [c for c in came["campos"] if c not in outside]
    more = len(fields) - 3
    if more > 1:
        fields = [*fields[:3], f"mais {more} campos"]
    return list_e([*([f"{n} foto{'s' * (n > 1)}"] if n else []), *([f"{a} anexo{'s' * (a > 1)}"] if a else []), *fields, *(["as compras"] if purchases else [])])


def does_not_fit(came: dict) -> str:
    """O que passou do limite do item: fica com o que sai, nos Apagados."""
    return " ".join(f"Cabem {they_fit} {name}: {came[k]} {'fica' if came[k] == 1 else 'ficam'} de fora."
                    for k, they_fit, name in (("fotos_fora", PHOTOS, "fotos"), ("anexos_fora", ATTACHMENTS, "anexos")) if came.get(k))
