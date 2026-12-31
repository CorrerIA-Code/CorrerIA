"""Os cômodos, os bens e as categorias."""

import re
from data import store
from helpers import dates
from helpers import text_inventaria as text
from services import enabled, repair_or_replace
from services import room_check as conferencia_m
from shared.text_sizes import NAME
from assistant import values_inventaria as values
from assistant import items as assistant_items


def _new_room(a, who) -> str:
    name = values._text(a.get("nome"), NAME, "nome do cômodo", required=True)
    if text.fold(name) == "bens":
        raise values.ToolError("Bens é a área do que fica fora de casa: cadastre o bem com inventario_cadastrar_itens e comodo Bens.")
    if text.fold(name) in ("consumiveis", "consumivel"):
        raise values.ToolError("Consumíveis é a área do que se gasta: cadastre com inventario_cadastrar_itens e comodo Consumíveis.")
    if not enabled.items_enabled():
        raise values.ToolError("Os itens da casa estão desligados no InventarIA (Mais › Configurações › Opções › Usar itens da casa).")
    rooms, _ = enabled.visible_data()
    is_equal = next((r for r in rooms if text.fold(r.get("name") or "") == text.fold(name)), None)
    if is_equal:
        raise values.ToolError(f"Já existe o cômodo {is_equal.get('name')} ({is_equal.get('code')}, id {is_equal['id']}).")
    code = a.get("codigo")
    if code not in (None, ""):
        code = values._text(code, 4, "código")
        if not text.room_code(code):
            raise values.ToolError("O código precisa ter de 1 a 4 letras ou números.")
    else:  # como a tela sugere (suggest_code na tela): as 3 primeiras letras do nome
        code = re.sub(r"[^a-z0-9]", "", text.fold(name))[:3].upper()
    r = store.STORE.create_room({"name": name, "code": code})
    request = text.room_code(code)
    notice = f" ({request} já era de outro cômodo)" if request and r["code"] != request else ""
    return f"Cômodo criado: {r['name']}, código {r['code']}{notice}. Os itens vão ser {r['code']}-001, {r['code']}-002… id {r['id']}"


def _update_assets(its, a, who) -> str:
    """O Alterar dos Bens › Selecionar: o tipo (a categoria do bem; Outro mantém a categoria de um bem que já é Outro) e a Garantia até, pelo
    update_items."""
    if a.get("categoria") not in (None, "") or "usado_em" in a:
        raise values.ToolError("Nos bens muda o tipo (imovel, veiculo ou outro) e a garantia; a categoria de um bem é o tipo.")
    kind = a.get("tipo")
    if kind not in (None, "") and kind not in assistant_items.ASSET_KINDS:
        raise values.ToolError("tipo: imovel, veiculo ou outro.")
    war = assistant_items._warranty(a["garantia"]) if "garantia" in a else None
    change = []
    for i in its:
        ch = {}
        if kind:
            cat = assistant_items.ASSET_KINDS[kind][0]
            if kind == "outro" and i.get("cat") not in ("imoveis", "veiculos"):
                cat = i.get("cat")
            if cat != i.get("cat"):
                ch["cat"] = cat
        if war is not None and war != (i.get("warranty") or ""):
            ch["warranty"] = war
        if ch:
            change.append(dict(ch, id=i["id"]))
    if change:
        store.STORE.update_items(change, who)
    the_what = " e ".join(([f"tipo {assistant_items.ASSET_KINDS[kind][1]}"] if kind else []) + ([f"garantia até {war[8:]}/{war[5:7]}/{war[:4]}" if war else "sem garantia"] if war is not None else []))
    return f"{len(its)} {'bem alterado' if len(its) == 1 else 'bens alterados'} ({the_what})."


def _sort_rooms(a, who) -> str:
    """O Organizar de Cômodos (a alça de arrastar da tela, o reorder_rooms): as áreas do app ficam no fim."""
    room = values._find_room(a.get("comodo"))
    if isinstance(room, str) or values._area(room):
        raise values.ToolError("Bens e Consumíveis ficam sempre no fim: só os cômodos da casa mudam de lugar.")
    home = [r for r in sorted(store.STORE.data["rooms"], key=lambda r: r.get("order", 0)) if not r.get("kind")]
    pos = a.get("posicao")
    if not isinstance(pos, int) or isinstance(pos, bool) or pos < 1:
        raise values.ToolError("posicao: 1 é o primeiro.")
    pos = min(pos, len(home))
    ids = [r["id"] for r in home if r["id"] != room["id"]]
    ids.insert(pos - 1, room["id"])
    store.STORE.reorder_rooms(ids + [r["id"] for r in store.STORE.data["rooms"] if r.get("kind")])
    names = [next(r.get("name") for r in store.STORE.data["rooms"] if r["id"] == i) for i in ids]
    return f"{room.get('name')} agora é o {pos}º. A ordem: " + ", ".join(names) + "."


def _checked(room) -> dict:
    """como está a conferência de um cômodo, para o resumo e o conferir_comodo: quando foi a última, quantos já
     têm marca na que está andando e os que não achou."""
    e = conferencia_m.state(room.get("conf"), conferencia_m.of_room(store.STORE.data["items"], room["id"]))
    out = {"conferido_em": e["conferido_em"][:10]} if e["conferido_em"] else {}
    if e["andando"]:
        out["conferindo"] = f"{len(e['aqui']) + len(e['nao'])} de {e['total']}"
    if e["nao"]:
        out["nao_achou"] = len(e["nao"])
    return out


def _check_room(a, who) -> str:
    room = values._find_room(a.get("comodo"))
    if isinstance(room, str) or values._area(room):
        raise values.ToolError("Só os cômodos da casa se conferem: Bens e Consumíveis não.")
    from_here = set(conferencia_m.of_room(store.STORE.data["items"], room["id"]))
    brands = {}
    for field, v in (("aqui", "aqui"), ("nao_achei", "nao"), ("sem_marca", "")):
        ids = a.get(field) or []
        if not isinstance(ids, list):
            raise values.ToolError(f"{field}: uma lista de ids.")
        for i in ids:
            it = values._find_item(i)
            if it["id"] not in from_here:
                raise values.ToolError(f"{it.get('name')} está emprestado: não entra na conferência." if it.get("lentTo") and it["room"] == room["id"]
                                     else f"{it.get('name')} não está em {room.get('name')}: está em {values._room_name(it['room'])}.")
            if it["id"] in brands:
                raise values.ToolError(f"{it.get('name')} veio duas vezes: mande cada item numa lista só.")
            brands[it["id"]] = v
    stale = room.get("conf") or {}
    end = stale.get("fim")
    if end and a.get("de_novo") is not True:  # a de hoje ainda se corrige; na de outro dia, só o Achei
        from_today = end[:10] == dates.now_iso()[:10]
        if a.get("terminar") is True or any(not (v and from_today or v == "aqui" and i in stale["nao"]) for i, v in brands.items()):
            raise values.ToolError(f"A última conferência deste cômodo terminou em {end[8:10]}/{end[5:7]}/{end[:4]}. Para conferir outra vez, mande de_novo na primeira chamada. "
                                 "Se a pessoa achou um item que faltava, mande só ele, em aqui.")
    if a.get("de_novo") is True or brands or a.get("terminar") is True:
        room = store.STORE.check_room(room["id"], {"de_novo": a.get("de_novo") is True, **({"marcas": brands} if brands else {}),
                                                    "terminar": a.get("terminar") is True, "resto": {"nao_achei": "nao"}.get(a.get("o_resto"), a.get("o_resto"))})
    e = conferencia_m.state(room.get("conf"), conferencia_m.of_room(store.STORE.data["items"], room["id"]))
    names = lambda ids: [{"id": i, "codigo": store.STORE.tag(store.STORE.item(i)), "nome": store.STORE.item(i).get("name")} for i in ids]  # noqa: E731
    return values._json({"comodo": room.get("name"), "itens": e["total"], **_checked(room), "nao_achou": names(e["nao"]), "faltam": names(e["falta"])})


def _edit_room(a, who) -> str:
    room = values._find_room(a.get("comodo"))
    if room.get("kind"):
        raise values.ToolError(f"{room.get('name')} é uma área do InventarIA: não se renomeia nem se apaga.")
    if a.get("apagar") is True:
        n = sum(1 for i in store.STORE.data["items"] if i.get("room") == room["id"])
        if n:
            raise values.ToolError(f"{room['name']} tem {n} {'item' if n == 1 else 'itens'}: mova (inventario_mover_itens) ou apague antes.")
        store.STORE.delete_room(room["id"])
        return f"Cômodo apagado: {room['name']}. {assistant_items._gives_back(room['id'])}"
    mud = {}
    if a.get("nome") not in (None, ""):
        name = values._text(a.get("nome"), NAME, "nome do cômodo", required=True)
        if any(text.fold(r.get("name") or "") == text.fold(name) and r["id"] != room["id"] for r in store.STORE.data["rooms"]):
            raise values.ToolError(f"Já existe o cômodo {name}.")
        mud["name"] = name
    if a.get("codigo") not in (None, ""):
        mud["code"] = values._text(a.get("codigo"), 4, "código")
    if not mud:
        raise values.ToolError("Diga o que muda: nome ou codigo (ou apagar).")
    before = dict(room)
    r = store.STORE.update_room(room["id"], mud)
    parts = ([f"nome {before['name']} → {r['name']}"] if r["name"] != before["name"] else []) + \
             ([f"código {before['code']} → {r['code']} (os itens viram {r['code']}-001…)"] if r["code"] != before["code"] else [])
    return "Cômodo mudado: " + ("; ".join(parts) or "nada mudou") + "."


def _quanto_dura(c) -> str:
    n = repair_or_replace.lasts(c["id"], [c])
    return " Está sem anos de duração: o Consertar ou trocar olha só os preços." if not n else f" Dura {n} {'ano' if n == 1 else 'anos'}" + ("." if c.get("anos") else ", o número de sempre.")


def _category(a, who) -> str:
    cons = a.get("consumiveis") is True
    if cons and not enabled.consumables_enabled():
        raise values.ToolError("Os consumíveis estão desligados no InventarIA (Mais › Configurações › Opções › Usar consumíveis).")
    action, src = a.get("acao"), " dos consumíveis" if cons else ""
    if action == "nova":
        body = {"name": a.get("nome"), **({"kind": "consumiveis"} if cons else {}), **({"cor": a["cor"]} if a.get("cor") else {})}
        c = store.STORE.create_cat(body)
        return f"Categoria{src} criada: {c['name']} ({c.get('cor')}). id {c['id']}"
    cid = values._find_category(a.get("nome"), cons)
    stale = (store.STORE.cons_cat_map() if cons else store.STORE.cat_map()).get(cid, cid)
    if action == "apagar":
        n = store.STORE.delete_cat(cid)
        return f"Categoria apagada: {stale}." + (f" {n} {'item foi' if n == 1 else 'itens foram'} para Outros." if n else "")
    body = {**({"name": a["novo_nome"]} if str(a.get("novo_nome") or "").strip() else {}), **({"cor": a["cor"]} if a.get("cor") else {}),
             **({"anos": a["anos"] or None} if "anos" in a else {})}
    if not body:
        raise values.ToolError("Diga o que muda: novo_nome, cor e/ou anos.")
    c = store.STORE.update_cat(cid, body)
    return f"Categoria mudada: {stale}" + (f" → {c['name']}" if c["name"] != stale else "") + f" ({c.get('cor')})." + (_quanto_dura(c) if "anos" in a else "")
