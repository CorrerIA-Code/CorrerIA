"""Os cômodos, os bens e as categorias."""

import re
from data import store
from helpers import dates
from helpers import text_inventaria as text
from services import enabled, repair_or_replace
from services import room_check as conferencia_m
from assistant import values_inventaria as values
from assistant import items as assistant_items


def _novo_comodo(a, quem) -> str:
    nome = values._texto(a.get("nome"), 60, "nome do cômodo", obrig=True)
    if text.fold(nome) == "bens":
        raise values.ErroFerramenta("Bens é a área do que fica fora de casa: cadastre o bem com inventario_cadastrar_itens e comodo Bens.")
    if text.fold(nome) in ("consumiveis", "consumivel"):
        raise values.ErroFerramenta("Consumíveis é a área do que se gasta: cadastre com inventario_cadastrar_itens e comodo Consumíveis.")
    if not enabled.itens_enabled():
        raise values.ErroFerramenta("Os itens da casa estão desligados no InventarIA (Mais › Configurações › Opções › Usar itens da casa).")
    rooms, _ = enabled.visible_data()
    igual = next((r for r in rooms if text.fold(r.get("name") or "") == text.fold(nome)), None)
    if igual:
        raise values.ErroFerramenta(f"Já existe o cômodo {igual.get('name')} ({igual.get('code')}, id {igual['id']}).")
    codigo = a.get("codigo")
    if codigo not in (None, ""):
        codigo = values._texto(codigo, 4, "código")
        if not text.room_code(codigo):
            raise values.ErroFerramenta("O código precisa ter de 1 a 4 letras ou números.")
    else:  # como a tela sugere (suggestCode na tela): as 3 primeiras letras do nome
        codigo = re.sub(r"[^a-z0-9]", "", text.fold(nome))[:3].upper()
    r = store.STORE.create_room({"name": nome, "code": codigo})
    pedido = text.room_code(codigo)
    aviso = f" ({pedido} já era de outro cômodo)" if pedido and r["code"] != pedido else ""
    return f"Cômodo criado: {r['name']}, código {r['code']}{aviso}. Os itens vão ser {r['code']}-001, {r['code']}-002… id {r['id']}"


def _alterar_bens(its, a, quem) -> str:
    """O Alterar dos Bens › Selecionar: o tipo (a categoria do bem; Outro mantém a categoria de um bem que já é Outro) e a Garantia até, pelo
    update_items."""
    if a.get("categoria") not in (None, "") or "usado_em" in a:
        raise values.ErroFerramenta("Nos bens muda o tipo (imovel, veiculo ou outro) e a garantia; a categoria de um bem é o tipo.")
    tipo = a.get("tipo")
    if tipo not in (None, "") and tipo not in assistant_items.TIPOS_BEM:
        raise values.ErroFerramenta("tipo: imovel, veiculo ou outro.")
    gar = assistant_items._garantia(a["garantia"]) if "garantia" in a else None
    muda = []
    for i in its:
        ch = {}
        if tipo:
            cat = assistant_items.TIPOS_BEM[tipo][0]
            if tipo == "outro" and i.get("cat") not in ("imoveis", "veiculos"):
                cat = i.get("cat")
            if cat != i.get("cat"):
                ch["cat"] = cat
        if gar is not None and gar != (i.get("warranty") or ""):
            ch["warranty"] = gar
        if ch:
            muda.append(dict(ch, id=i["id"]))
    if muda:
        store.STORE.update_items(muda, quem)
    o_que = " e ".join(([f"tipo {assistant_items.TIPOS_BEM[tipo][1]}"] if tipo else []) + ([f"garantia até {gar[8:]}/{gar[5:7]}/{gar[:4]}" if gar else "sem garantia"] if gar is not None else []))
    return f"{len(its)} {'bem alterado' if len(its) == 1 else 'bens alterados'} ({o_que})."


def _ordenar_comodos(a, quem) -> str:
    """O Organizar de Cômodos (a alça de arrastar da tela, o reorder_rooms): as áreas do app ficam no fim."""
    room = values._achar_comodo(a.get("comodo"))
    if isinstance(room, str) or values._area(room):
        raise values.ErroFerramenta("Bens e Consumíveis ficam sempre no fim: só os cômodos da casa mudam de lugar.")
    casa = [r for r in sorted(store.STORE.data["rooms"], key=lambda r: r.get("order", 0)) if not r.get("kind")]
    pos = a.get("posicao")
    if not isinstance(pos, int) or isinstance(pos, bool) or pos < 1:
        raise values.ErroFerramenta("posicao: 1 é o primeiro.")
    pos = min(pos, len(casa))
    ids = [r["id"] for r in casa if r["id"] != room["id"]]
    ids.insert(pos - 1, room["id"])
    store.STORE.reorder_rooms(ids + [r["id"] for r in store.STORE.data["rooms"] if r.get("kind")])
    nomes = [next(r.get("name") for r in store.STORE.data["rooms"] if r["id"] == i) for i in ids]
    return f"{room.get('name')} agora é o {pos}º. A ordem: " + ", ".join(nomes) + "."


def _conferido(room) -> dict:
    """como está a conferência de um cômodo, para o resumo e o conferir_comodo: quando foi a última, quantos já
     têm marca na que está andando e os que não achou."""
    e = conferencia_m.estado(room.get("conf"), conferencia_m.do_comodo(store.STORE.data["items"], room["id"]))
    out = {"conferido_em": e["conferido_em"][:10]} if e["conferido_em"] else {}
    if e["andando"]:
        out["conferindo"] = f"{len(e['aqui']) + len(e['nao'])} de {e['total']}"
    if e["nao"]:
        out["nao_achou"] = len(e["nao"])
    return out


def _conferir_comodo(a, quem) -> str:
    room = values._achar_comodo(a.get("comodo"))
    if isinstance(room, str) or values._area(room):
        raise values.ErroFerramenta("Só os cômodos da casa se conferem: Bens e Consumíveis não.")
    daqui = set(conferencia_m.do_comodo(store.STORE.data["items"], room["id"]))
    marcas = {}
    for campo, v in (("aqui", "aqui"), ("nao_achei", "nao"), ("sem_marca", "")):
        ids = a.get(campo) or []
        if not isinstance(ids, list):
            raise values.ErroFerramenta(f"{campo}: uma lista de ids.")
        for i in ids:
            it = values._achar_item(i)
            if it["id"] not in daqui:
                raise values.ErroFerramenta(f"{it.get('name')} está emprestado: não entra na conferência." if it.get("lentTo") and it["room"] == room["id"]
                                     else f"{it.get('name')} não está em {room.get('name')}: está em {values._nome_comodo(it['room'])}.")
            if it["id"] in marcas:
                raise values.ErroFerramenta(f"{it.get('name')} veio duas vezes: mande cada item numa lista só.")
            marcas[it["id"]] = v
    velha = room.get("conf") or {}
    fim = velha.get("fim")
    if fim and a.get("de_novo") is not True:  # a de hoje ainda se corrige; na de outro dia, só o Achei
        de_hoje = fim[:10] == dates.now_iso()[:10]
        if a.get("terminar") is True or any(not (v and de_hoje or v == "aqui" and i in velha["nao"]) for i, v in marcas.items()):
            raise values.ErroFerramenta(f"A última conferência deste cômodo terminou em {fim[8:10]}/{fim[5:7]}/{fim[:4]}. Para conferir outra vez, mande de_novo na primeira chamada. "
                                 "Se a pessoa achou um item que faltava, mande só ele, em aqui.")
    if a.get("de_novo") is True or marcas or a.get("terminar") is True:
        room = store.STORE.conferir_room(room["id"], {"de_novo": a.get("de_novo") is True, **({"marcas": marcas} if marcas else {}),
                                                    "terminar": a.get("terminar") is True, "resto": {"nao_achei": "nao"}.get(a.get("o_resto"), a.get("o_resto"))})
    e = conferencia_m.estado(room.get("conf"), conferencia_m.do_comodo(store.STORE.data["items"], room["id"]))
    nomes = lambda ids: [{"id": i, "codigo": store.STORE.tag(store.STORE.item(i)), "nome": store.STORE.item(i).get("name")} for i in ids]  # noqa: E731
    return values._json({"comodo": room.get("name"), "itens": e["total"], **_conferido(room), "nao_achou": nomes(e["nao"]), "faltam": nomes(e["falta"])})


def _editar_comodo(a, quem) -> str:
    room = values._achar_comodo(a.get("comodo"))
    if room.get("kind"):
        raise values.ErroFerramenta(f"{room.get('name')} é uma área do InventarIA: não se renomeia nem se apaga.")
    if a.get("apagar") is True:
        n = sum(1 for i in store.STORE.data["items"] if i.get("room") == room["id"])
        if n:
            raise values.ErroFerramenta(f"{room['name']} tem {n} {'item' if n == 1 else 'itens'}: mova (inventario_mover_itens) ou apague antes.")
        store.STORE.delete_room(room["id"])
        return f"Cômodo apagado: {room['name']}. {assistant_items._devolve(room['id'])}"
    mud = {}
    if a.get("nome") not in (None, ""):
        nome = values._texto(a.get("nome"), 60, "nome do cômodo", obrig=True)
        if any(text.fold(r.get("name") or "") == text.fold(nome) and r["id"] != room["id"] for r in store.STORE.data["rooms"]):
            raise values.ErroFerramenta(f"Já existe o cômodo {nome}.")
        mud["name"] = nome
    if a.get("codigo") not in (None, ""):
        mud["code"] = values._texto(a.get("codigo"), 4, "código")
    if not mud:
        raise values.ErroFerramenta("Diga o que muda: nome ou codigo (ou apagar).")
    antes = dict(room)
    r = store.STORE.update_room(room["id"], mud)
    partes = ([f"nome {antes['name']} → {r['name']}"] if r["name"] != antes["name"] else []) + \
             ([f"código {antes['code']} → {r['code']} (os itens viram {r['code']}-001…)"] if r["code"] != antes["code"] else [])
    return "Cômodo mudado: " + ("; ".join(partes) or "nada mudou") + "."


def _quanto_dura(c) -> str:
    n = repair_or_replace.dura(c["id"], [c])
    return " Está sem anos de duração: o Consertar ou trocar olha só os preços." if not n else f" Dura {n} {'ano' if n == 1 else 'anos'}" + ("." if c.get("anos") else ", o número de sempre.")


def _categoria(a, quem) -> str:
    cons = a.get("consumiveis") is True
    if cons and not enabled.consumiveis_enabled():
        raise values.ErroFerramenta("Os consumíveis estão desligados no InventarIA (Mais › Configurações › Opções › Usar consumíveis).")
    acao, de = a.get("acao"), " dos consumíveis" if cons else ""
    if acao == "nova":
        corpo = {"name": a.get("nome"), **({"kind": "consumiveis"} if cons else {}), **({"cor": a["cor"]} if a.get("cor") else {})}
        c = store.STORE.create_cat(corpo)
        return f"Categoria{de} criada: {c['name']} ({c.get('cor')}). id {c['id']}"
    cid = values._achar_categoria(a.get("nome"), cons)
    velho = (store.STORE.cons_cat_map() if cons else store.STORE.cat_map()).get(cid, cid)
    if acao == "apagar":
        n = store.STORE.delete_cat(cid)
        return f"Categoria apagada: {velho}." + (f" {n} {'item foi' if n == 1 else 'itens foram'} para Outros." if n else "")
    corpo = {**({"name": a["novo_nome"]} if str(a.get("novo_nome") or "").strip() else {}), **({"cor": a["cor"]} if a.get("cor") else {}),
             **({"anos": a["anos"] or None} if "anos" in a else {})}
    if not corpo:
        raise values.ErroFerramenta("Diga o que muda: novo_nome, cor e/ou anos.")
    c = store.STORE.update_cat(cid, corpo)
    return f"Categoria mudada: {velho}" + (f" → {c['name']}" if c["name"] != velho else "") + f" ({c.get('cor')})." + (_quanto_dura(c) if "anos" in a else "")
