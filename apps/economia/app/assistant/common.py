"""O que as ferramentas do CorrerIA usam em comum."""
import re

from data import export
from helpers import text_economia as text
from services import shopping_list
from assistant import schema


class AmbiguousError(schema.ToolError):
    """O nome bate com mais de um item da lista, ou com mais de uma loja; `candidatos`: os índices ou os ids deles."""

    def __init__(self, msg, candidates):
        super().__init__(msg)
        self.candidates = candidates


def _arg_text(a, field, required=True, n=120):
    v = " ".join(str(a.get(field) or "").split())[:n]
    if required and len(text.norm(v)) < 2:
        raise schema.ToolError(f'Falta "{field}": o nome do produto, como "Café Pilão 500 g".')
    return v


def _due_date(item):
    days, _ = shopping_list.pace_info(item) if isinstance(item, dict) else (None, None)
    if days is None:
        return ""
    return "; já deve ter acabado" if days < 0 else "; deve acabar hoje" if days == 0 else f"; deve acabar em {days} dia(s)"


DEPARTMENT_OF = {"mercado": "mercados", "farmacia": "farmacias", "farmácia": "farmacias", "petshop": "petshops", "pet shop": "petshops", "feira": "feira"}
SECTOR_NAME = {"mercados": "mercado", "farmacias": "farmácia", "petshops": "pet shop", "feira": "feira"}


def _apply_fields(item, fields):
    for k, v in fields.items():
        if (k == "qtd" and v <= 1) or v is None:  # None: o setor Automático
            item.pop(k, None)
        else:
            item[k] = v


def _store_link(name, cfg, of):
    """Um endereço da loja, pelo nome: o site dela no app ou o link de um preço dela. None sem nenhum."""
    k = text.norm(name)
    cats = [c for c in of.get("categorias") or [] if isinstance(c, dict)]
    ids = {r["id"] for c in cats for r in c.get("redes") or [] if isinstance(r, dict) and r.get("id") and text.norm(r.get("nome") or "") == k}
    us = [l.get("site") for c in cats for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("rede") in ids]
    us += [l.get("site") for l in (cfg.get("lojas") or {}).get("adicionar") or [] if isinstance(l, dict) and text.norm(l.get("nome") or "") == k]
    us += [(i.get("links") or {}).get(rid) for i in of.get("lista") or [] if isinstance(i, dict) for rid in sorted(ids)]
    return next((u for u in us if text.url_ok(u)), None)


# Cada ferramenta devolve (texto, mudança); a mudança é {"tipo": "refaz", nome, args}: a página que gravar com a revisão anterior roda a
# mesma ferramenta de novo, com os argumentos já resolvidos (os ids), no apply_daily.

def _redoes(name, a, product):
    return {"tipo": "refaz", "nome": name, "args": a, "produto": product}


STORE_KIND = re.compile(r"\s*\((online|do bairro|farm[aá]cia|mercado|pet shop)\)\s*$", re.I)


def store_label(info, rid):
    """O nome da loja e, com outra de mesmo nome, o tipo dela: «Mercado Sol (online)» e «Mercado Sol (do bairro)»."""
    same = [r for r in info if text.norm(info[r]["nome"]) == text.norm(info[rid]["nome"])]
    if len(same) < 2:
        return info[rid]["nome"]
    nearby = [r for r in same if info[r]["cat"] != "online"]
    return f'{info[rid]["nome"]} ({"online" if info[rid]["cat"] == "online" else "do bairro" if len(nearby) < 2 else SECTOR_NAME.get(info[rid]["cat"], "do bairro")})'


def spoken_store(cfg, of, rid, name):
    info, _ = export.followed_networks(cfg, of)
    return store_label(info, rid) if rid in info else name


def stores_named(info, networks, store, kind=None):
    """Os ids das lojas com este nome inteiro ou, sem nenhuma, com ele no meio; só as do tipo dito no pedido (kind) ou ao lado do nome, se algum foi."""
    said = STORE_KIND.search(str(store or ""))
    k, label = text.norm(STORE_KIND.sub("", str(store or ""))), text.norm(said[1]) if said else ""
    fits = lambda r: (not kind or info[r]["cat"] == kind) and (not label or label == ("online" if info[r]["cat"] == "online" else "do bairro") or label == text.norm(SECTOR_NAME.get(info[r]["cat"])))  # noqa: E731
    return ([r for r in networks if fits(r) and text.norm(info[r]["nome"]) == k] or [r for r in networks if fits(r) and k in text.norm(info[r]["nome"])]) if k else []


def which_store(info, found):
    """O começo da pergunta quando o nome serve para várias lojas."""
    labels = sorted(store_label(info, r) for r in found)
    return f"Mais de uma loja com esse nome: {', '.join(labels[:8])}" + (f" e mais {len(labels) - 8}" if len(labels) > 8 else "") + "."


def _match_store(info, networks, store, kind=None):
    """O id da loja, pelo nome inteiro ou por um pedaço dele; None sem nenhuma. Um nome que serve para várias pergunta qual."""
    found = stores_named(info, networks, store, kind)
    if len(found) > 1:
        raise AmbiguousError(which_store(info, found) + " Pergunte qual é e mande o nome inteiro" + (", com a categoria dela." if len({text.norm(info[r]["nome"]) for r in found}) < len(found) else "."), found)
    return found[0] if found else None


def _network_by_name(cfg, of, store, only_followed=True, kind=None):
    info, is_tracking = export.followed_networks(cfg, of)
    networks = [r for r in info if is_tracking(r)] if only_followed else list(info)
    k = text.norm(store or "")
    if k in info:
        return k, info[k]["nome"]
    r = _match_store(info, networks, store, kind)
    if not r:
        raise schema.ToolError((f"Loja não encontrada: {store}." if str(store or "").strip() else "Falta a loja.") + " As lojas: " + (", ".join(sorted(info[x]["nome"] for x in networks)[:30]) or "nenhuma") + ".")
    return r, info[r]["nome"]
