"""O que a IA manda, conferido: números, quantidades, cômodos, categorias e itens, e como escrever cada um."""

import json
from ai import conversation
from ai import requests_inventaria as requests
from data import clean
from data import store
from helpers import dates
from helpers import text_inventaria as text
from integrations import gerencia
from integrations import web_pages
from services import enabled
from services import news as news_mod
from services import warranty
import settings
from services import card_warranty as cartao_m
from services import merge_rules as juntar_m
from shared import paging
from shared.text_sizes import NAME
from assistant import definitions_inventaria as definitions
from assistant import items as assistant_items


class ToolError(ValueError):
    pass


def _v(it, rates) -> float:
    """O valor do item como a tela mostra: o de hoje, com o Valor de hoje ligado; senão, o gravado."""
    return round(_gross(it, rates), 2)


def _gross(it, rates) -> float:
    """O mesmo, sem arredondar: as somas (do cômodo, da categoria, da busca) arredondam só o total, como a tela."""
    if rates:
        return enabled.item_today(it, rates)
    try:
        return float(it.get("value") or 0)
    except (TypeError, ValueError):
        return 0.0


def _json(v) -> str:
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _num(v) -> float:
    try:
        return round(float(v or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def _text(v, limit, field, required=False, rows=False) -> str:
    """Um texto pelas regras da tela (clean.text: obrigatório e tamanho); só os detalhes guardam as quebras de linha."""
    if isinstance(v, bool) or (v is not None and not isinstance(v, (str, int, float))):
        raise ToolError(f"{field.capitalize()} precisa ser um texto.")
    t = clean.text(v, limit, field, required=required)
    return t if rows else " ".join(t.split())


def _value(v):
    if isinstance(v, bool):
        raise ToolError("Valor inválido: use um número, como 1200 ou 1200.50.")
    return text.parse_value(v)


def _qty(v) -> str:
    if isinstance(v, bool):
        raise ToolError("Quantidade inválida: use um número ou um texto curto, como 2 ou 3 pares.")
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return _text(v, NAME, "quantidade") or "1"


def _room_names(rooms) -> str:
    names = [f"{r.get('name') or r['id']} ({r.get('code') or r['id']})" for r in sorted(rooms, key=lambda r: r.get("order", 0))]
    if enabled.assets_enabled() and not any(r.get("kind") == "bens" for r in rooms):
        names.append("Bens (casa, terreno, carro)")
    if enabled.consumables_enabled() and not any(r.get("kind") == "consumiveis" for r in rooms):
        names.append("Consumíveis (o que se gasta)")
    return ", ".join(names) or "nenhum (crie um com inventario_novo_comodo)"


def _find_room(v, create_assets=False):
    """Pelo id, pelo código ou pelo nome (inteiro ou só um pedaço, se for um só). "Bens" é a área do que fica fora de casa:
    com create_assets, é criada como na tela (o primeiro bem cria a área)."""
    rooms, _ = enabled.visible_data()
    s = str(v if v is not None and not isinstance(v, (dict, list)) else "").strip()
    if not s:
        raise ToolError(f"Falta o cômodo. Os cômodos: {_room_names(rooms)}.")
    f = text.fold(s)
    r = (next((r for r in rooms if r["id"] == s), None) or next((r for r in rooms if text.fold(r.get("code") or "") == f), None)
         or next((r for r in rooms if text.fold(r.get("name") or "") == f), None))
    if not r:
        part = [r for r in rooms if f and f in text.fold(r.get("name") or "")]
        r = part[0] if len(part) == 1 else None
    if not r and f in ("bens", "bem", "fora de casa"):
        if not enabled.assets_enabled():
            raise ToolError("Os bens estão desligados no InventarIA (Mais › Configurações › Opções › Usar bens).")
        r = store.STORE.assets_room()
        if not r and create_assets:
            return "@bens"  # quem grava cria a área depois de conferir o resto
    if not r and f in ("consumiveis", "consumivel", "consumo"):  # A área do que se gasta
        if not enabled.consumables_enabled():
            raise ToolError("Os consumíveis estão desligados no InventarIA (Mais › Configurações › Opções › Usar consumíveis).")
        r = store.STORE.consumables_room()
        if not r and create_assets:
            return "@consumiveis"
    if not r:
        raise ToolError(f"Cômodo não encontrado: {s}. Os cômodos: {_room_names(rooms)}.")
    return r


def _is_cons(it) -> bool:
    return (store.STORE.room(it.get("room")) or {}).get("kind") == "consumiveis"


def _duration(v) -> int:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 or v > 3650 or int(v) != v:
        raise ToolError("duracao_dias: um número inteiro de dias, de 0 a 3650 (7, 15, 30, 90, 180 ou 365 são os atalhos da tela; qualquer outro número vale).")
    return int(v)


def _packaging(a) -> dict:
    """a validade e o lote que vieram, como o Store guarda; vazio tira."""
    try:
        return {k: tidy(a[k]) for k, tidy in (("validade", clean.clean_expiry), ("lote", clean.clean_batch)) if k in a}
    except settings.ApiError as e:
        raise ToolError(e.msg) from None


def _strip_value(x, n=""):
    """Um consumível não tem valor nem quantidade (a IA lê o porquê e manda de novo, com a duração)."""
    v, q = x.get("valor"), str(x.get("quantidade") or "").strip()
    if (isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0) or q not in ("", "1"):
        raise ToolError(f"{n}Um consumível não tem valor nem quantidade: mande duracao_dias (quanto costuma durar), sem valor e sem quantidade.")


def _find_category(v, cons: bool = False, loose_items: list | None = None) -> str:
    cats = store.STORE.cons_cats() if cons else store.STORE.cats()
    s = str(v if v is not None and not isinstance(v, (dict, list, bool)) else "").strip()
    if not s:
        return settings.CONS_OTHERS if cons else "outros"
    f = text.fold(s)
    c = next((c for c in cats if c["id"] == s), None) or next((c for c in cats if text.fold(c["name"]) == f), None)
    if not c:
        part = [c for c in cats if f and (f in text.fold(c["name"]) or f in c["id"])]
        c = part[0] if len(part) == 1 else None
    if not c and loose_items is not None:
        # Uma categoria que não existe não trava o cadastro: o item fica em Outros, como na tela quando ninguém escolhe. E a resposta diz qual (entra
        # em soltas)
        loose_items.append(" ".join(s.split())[:40])
        return settings.CONS_OTHERS if cons else "outros"
    if not c:
        every_one = ", ".join(f"{c['name']} ({c['id']})" for c in cats)
        raise ToolError(f"Categoria não encontrada: {s}. As categorias{' dos consumíveis' if cons else ''}: {every_one}.")
    return c["id"]


def _find_item(v, archived=False):
    s = str(v if v is not None and not isinstance(v, (dict, list, bool)) else "").strip()
    if not s:
        raise ToolError("Falta o id do item.")
    _, items = enabled.visible_data(archived=archived)
    low = s.lower()
    it = (next((i for i in items if i.get("id") == s), None) or next((i for i in items if str(i.get("id") or "").lower() == low), None)
          or next((i for i in items if store.STORE.tag(i).lower() == low), None)
          or next((i for i in items if any(j["id"].lower() == low for j in juntar_m.clean_joined(i.get("joined")))), None))  # O id de um que entrou nele
    if not it:
        raise ToolError(f"Item não encontrado: {s}. Busque o id com inventario_buscar_itens.")
    return it


def _previous(it) -> list:
    """Os nomes dos que o Juntar pôs neste item, sem o dele."""
    return [n for n in dict.fromkeys(j["name"] for j in juntar_m.clean_joined(it.get("joined"))) if n and text.fold(n) != text.fold(it.get("name") or "")]


def _room_name(rid) -> str:
    return (store.STORE.room(rid) or {}).get("name") or rid or ""


def _area(room) -> str:
    """"bens" ou "consumiveis" se o cômodo é uma área do sistema (ou o pedido de criar uma: "@bens"); senão ""."""
    if isinstance(room, str):
        return room[1:] if room.startswith("@") else ""
    return (room or {}).get("kind") or ""


def _create_area(room):
    return store.STORE.create_room({"kind": room[1:]}) if isinstance(room, str) else room


def _is_zone_ok(room, given_zone: bool):
    if not given_zone:
        return
    if not enabled.zones_enabled():
        raise ToolError("As zonas estão desligadas no InventarIA (Mais › Configurações › Opções › Usar zonas). Mande sem a zona.")
    if _area(room):
        raise ToolError(("Um bem" if _area(room) == "bens" else "Um consumível") + " não tem zona. Mande sem a zona.")


def page(args, found, size):
    """paging.page, com o erro que a IA lê."""
    try:
        return paging.page(args, found, size)
    except ValueError as e:
        raise ToolError(str(e)) from None


def _row(it, cats=None, rates=None) -> dict:
    """Um item numa lista: o que a IA precisa para falar dele e achá-lo de novo."""
    cats = cats if cats is not None else store.STORE.cat_map()
    out = {"id": it["id"], "codigo": store.STORE.tag(it), "nome": it.get("name") or "", "comodo": _room_name(it.get("room"))}
    if enabled.zones_enabled() and it.get("zone"):
        out["zona"] = it["zone"]
    if _is_cons(it):  # O que é e para que serve, para achar pelo uso; A duração, sem quantidade e sem valor
        out["categoria"] = store.STORE.cat_of(it)
        out["tipo"] = "consumível"
        if enabled.used_in(it):  # Consumíveis por cômodo
            out["usado_em"] = enabled.used_in_text(it)
        if clean.clean_dur(it.get("dur")):
            out["duracao"], out["duracao_dias"] = dates.dur_text(it.get("dur")), clean.clean_dur(it.get("dur"))
            if dates.dur_until(it):
                out["dura_ate"] = dates.dur_until(it)
        if dates.validity_of(it):
            out["validade"] = dates.validity_of(it)
        out["vencimento"] = dict(definitions.DUE)[definitions.due_group(dates.end_of(it), news_mod.news_today())]  # o grupo do Vencimento da tela
        d = " ".join(str(it.get("details") or "").split())
        if d:
            out["para_que_serve"] = d[:240]
        if it.get("archived"):
            out["arquivado_em"] = str(it["archived"])[:10]
        g = clean.clean_taste(it.get("gosto"))
        if g:  # O Amei ou o Odiei, com o porquê
            out["gosto"] = g["v"]
            if g.get("por"):
                out["por_que"] = g["por"]
        return out
    out["categoria"] = cats.get(it.get("cat"), cats.get("outros", "Outros"))
    if str(it.get("qty") or "1") != "1":
        out["quantidade"] = it.get("qty")
    if warranty.warranty_days(it) is not None:
        out["garantia_ate"], out["garantia_dias"] = warranty.warranty_until(it), warranty.warranty_days(it)
    out.update(_due_date(it))
    if it.get("sale"):
        out["a_venda"] = True
        if it["sale"].get("price"):
            out["preco_pedido"] = _num(it["sale"]["price"])
        if it["sale"].get("note"):
            out["observacao_da_venda"] = it["sale"]["note"]
    if it.get("lentTo"):
        out["emprestado_para"], out["emprestado_desde"] = it["lentTo"], it.get("lentAt") or ""
    out["valor"] = _v(it, rates)
    if rates:
        out["valor_gravado"] = _num(it.get("value"))
    return out


def _sentence(it) -> str:
    """Uma linha para a resposta de uma gravação: Abajur (SAL-013, Sala de estar, R$ 120, id sal-013)."""
    bits = [store.STORE.tag(it), _room_name(it.get("room"))]
    if enabled.zones_enabled() and it.get("zone"):
        bits.append(f"zona {it['zone']}")
    if _is_cons(it):  # A duração, sem quantidade e sem valor
        if clean.clean_dur(it.get("dur")):
            bits.append(f"dura {dates.dur_text(it.get('dur'))}" + (f", até {dates.br_day(dates.dur_until(it))}" if dates.dur_until(it) else ""))
        if dates.validity_of(it):
            bits.append(f"validade {dates.br_day(dates.validity_of(it))}")
        bits.append(f"id {it['id']}")
        return f"{it.get('name') or ''} ({', '.join(bits)})"
    if str(it.get("qty") or "1") != "1":
        bits.append(f"quantidade {it['qty']}")
    bits += [conversation._money(it.get("value")), f"id {it['id']}"]
    return f"{it.get('name') or ''} ({', '.join(bits)})"


def _who(person, client) -> str | None:
    """Quem fez, como a tela guarda (Cadastrado por, Alterado por): a pessoa que conectou o Claude, ou o cliente."""
    name = person.get("nome") if isinstance(person, dict) else None
    name = " ".join(str(name or "").split()) or " ".join(str(client or "").split())
    return name[:NAME] or None


def _arrived(v, cons=False) -> str:
    """o dia em que chegou o que foi comprado pela internet; vazio tira."""
    if not warranty.warranty_enabled():
        raise ToolError(assistant_items.WARRANTY_OFF)
    if cons:
        raise ToolError("chegou_em vale num item da casa ou num bem.")
    try:
        return clean.clean_arrived(v)
    except settings.ApiError as e:
        raise ToolError("chegou_em: uma data, AAAA-MM-DD (" + e.msg + ")") from None


def _due_date(it) -> dict:
    """O dia em que chegou e o prazo que vale agora (devolver_ate ou reclamar_defeito_ate)."""
    if not warranty.warranty_enabled() or not it.get("arrived"):
        return {}
    p = warranty.return_due_date(it)
    return {"chegou_em": it["arrived"], **({{"devolver": "devolver_ate", "defeito": "reclamar_defeito_ate"}[p[0]]: p[1]} if p else {})}


CARD_OFF = ("A Garantia do cartão está desligada. Para usar, ligue em Mais › Configurações › Integrações › GerencIA (ou mudar_opcoes com "
              "garantia_do_cartao).")


def _of_card(it) -> dict:
    """a garantia com a do cartão, como a ficha diz: garantia_do_cartao, {cartao, ate, bilhete_emitido, fabricante_ate, aviso?}."""
    c = warranty.card_of(it)
    if not c:
        return {}
    missing = warranty.ticket_missing(it)
    return {"garantia_do_cartao": {
        "cartao": c["nome"], "ate": c["ate"], "bilhete_emitido": bool(c.get("bilhete")), "fabricante_ate": it["warranty"],
        **({"comprado_em": c["em"]} if c.get("em") else {}),
        **({} if c.get("bilhete") else {"aviso": "Só vale com o bilhete: a pessoa emite no site do cartão, antes que dê defeito." if missing
                                        else "A garantia do fabricante acabou: só vale se o bilhete foi emitido antes."}),
        "quem_confirma": "o banco"}}


def _card(a, before=None, cons=False) -> dict:
    """O card do item com o cartao, o comprado_em e o bilhete_emitido do pedido; {} tira."""
    if not warranty.card_on():
        raise ToolError(CARD_OFF)
    if cons:
        raise ToolError("cartao vale num item da casa ou num bem.")
    has, before, cid = gerencia.gerencia_cards() or [], before or {}, (before or {}).get("id") or ""
    if "cartao" in a:
        n = text.fold(str(a["cartao"] or "").strip())
        if not n:
            return {}
        fits = [c for c in has if n in (text.fold(c["nome"]), c["id"].lower())] or [c for c in has if n in text.fold(c["nome"])]
        if len(fits) != 1 and not (before and n in text.fold(before["nome"])):
            raise ToolError(("Mais de um cartão com esse nome" if fits else "Não achei esse cartão com garantia estendida no GerencIA")
                                 + f". Os de agora: {', '.join(c['nome'] for c in fits or has) or 'nenhum'}.")
        cid = fits[0]["id"] if len(fits) == 1 else cid
    if not cid:
        raise ToolError("Diga em qual cartão foi a compra (cartao).")
    if "bilhete_emitido" in a and not isinstance(a["bilhete_emitido"], bool):
        raise ToolError("bilhete_emitido: true ou false.")
    try:
        return cartao_m.clean({"id": cid, **({"em": a["comprado_em"] and _day(a["comprado_em"], "comprado_em")} if "comprado_em" in a else {}),
                                 **({"bilhete": a["bilhete_emitido"] and ((before.get("bilhete") if before.get("id") == cid else "") or True)}
                                    if "bilhete_emitido" in a else {})}, has, before, news_mod.news_today())
    except ValueError as e:
        raise ToolError(str(e)) from None


def _day(v, field: str) -> str:
    """Um dia (AAAA-MM-DD ou DD/MM/AAAA) de um período; "" sem ele."""
    try:
        return clean.clean_warranty(v)
    except settings.ApiError:
        raise ToolError(f"{field}: uma data, AAAA-MM-DD.") from None


def _is_ai_enabled():
    if not requests.ai_enabled():
        raise ToolError("A IA do InventarIA está desligada (Mais › Configurações › Integrações › Usar IA). Diga isso à pessoa.")


def _item_ids(v) -> list | None:
    """Os ids (ou códigos) de uma lista, cada um conferido; sem a lista, None."""
    if v is None:
        return None
    if not isinstance(v, list) or not v:
        raise ToolError("ids: uma lista com os ids ou os códigos dos itens.")
    with store.STORE.lock:
        return list(dict.fromkeys(_find_item(x)["id"] for x in v))


def _batch_in_progress(kind) -> dict | None:
    return next((v for v in list(web_pages.WEB_JOBS.values()) if v.get("kind") == kind and v.get("stage") == "busy" and not v.get("cancelled")), None)
