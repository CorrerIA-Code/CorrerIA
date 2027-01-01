"""O que as ferramentas do CorrerIA usam em comum."""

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


DEPARTMENT_OF = {"mercado": "mercados", "farmacia": "farmacias", "farmácia": "farmacias", "petshop": "petshops", "pet shop": "petshops"}
SECTOR_NAME = {"mercados": "mercado", "farmacias": "farmácia", "petshops": "pet shop"}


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


def _match_store(info, networks, store):
    """O id da loja, pelo nome inteiro ou por um pedaço dele; None sem nenhuma. Um pedaço que serve para várias pergunta qual."""
    k = text.norm(store or "")
    whole = next((r for r in networks if text.norm(info[r]["nome"]) == k), None)
    if whole or not k:
        return whole
    found = {text.norm(info[r]["nome"]): r for r in reversed(networks) if k in text.norm(info[r]["nome"])}
    if len(found) > 1:
        store_names = sorted(info[r]["nome"] for r in found.values())
        raise AmbiguousError(f"Mais de uma loja com esse nome: {', '.join(store_names[:8])}"
                             + (f" e mais {len(store_names) - 8}" if len(store_names) > 8 else "") + ". Pergunte qual é e mande o nome inteiro.", list(found.values()))
    return next(iter(found.values()), None)


def _network_by_name(cfg, of, store, only_followed=True):
    info, is_tracking = export.followed_networks(cfg, of)
    networks = [r for r in info if is_tracking(r)] if only_followed else list(info)
    k = text.norm(store or "")
    if k in info:
        return k, info[k]["nome"]
    r = _match_store(info, networks, store)
    if not r:
        raise schema.ToolError((f"Loja não encontrada: {store}." if str(store or "").strip() else "Falta a loja.") + " As lojas: " + (", ".join(sorted(info[x]["nome"] for x in networks)[:30]) or "nenhuma") + ".")
    return r, info[r]["nome"]
