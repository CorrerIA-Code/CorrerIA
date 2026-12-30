"""Um item: ver, cadastrar, editar, mover, juntar, apagar e trazer de volta."""

import json
import re
from ai import conversation
from ai import requests_inventaria as requests
from data import clean
from data import store
from helpers import dates
from helpers import text_inventaria as text
from integrations import cronologia
from integrations import resolvia
from integrations import vehicle_prices
from services import deleted
from services import devices
from services import enabled
from services import features
from services import merge
from services import news as news_mod
from services import opinion
from services import warranty
import settings
from integrations import ha_devices as aparelhos_m
from integrations import fipe as fipe_m
from services import merge_rules as juntar_m
from services import item_energy as luz_m
from assistant import values_inventaria as values
from assistant import definitions_inventaria as definitions
from assistant import overview
from assistant import rooms as assistant_rooms
from assistant import consumables
from assistant import sales
from assistant import files


def _used_at(v):
    """Os ids dos cômodos onde o consumível é usado ([] tira). Só com Consumíveis por cômodo ligado.
    Mais de um, separados por ponto e vírgula («Cozinha; Lavanderia») ou numa lista."""
    if not enabled.cons_room_enabled():
        raise values.ToolError("usado_em: os Consumíveis por cômodo estão desligados no InventarIA (Mais › Configurações › Opções). Mande sem usado_em.")
    names = v if isinstance(v, list) else str(v or "").split(";")
    ids = []
    for name in (str(x).strip() for x in names):
        if not name:
            continue
        room = values._find_room(name)
        if isinstance(room, str) or values._area(room):
            raise values.ToolError("usado_em: um cômodo da casa (não Bens nem Consumíveis).")
        if room["id"] not in ids:
            ids.append(room["id"])
    return ids


def _tasks_item(a):
    if not resolvia.resolvia_on():
        raise values.ToolError("Ligue Usar equipamentos no ResolvIA (Mais › Configurações › Integrações › InventarIA) para ver e criar tarefas dos itens.")
    with store.STORE.lock:
        it = dict(values._find_item(a.get("id")))
        if values._is_cons(it):
            raise values.ToolError("Um consumível não tem tarefas no ResolvIA: vale num item da casa ou num bem.")
    return it


def _fipe(a) -> str:
    """O valor na Tabela FIPE de agora, de um bem com o código ou de um código e ano; só lê."""
    it = None
    if a.get("id") not in (None, ""):
        with store.STORE.lock:
            it = dict(values._find_item(a["id"]))
        if not it.get("fipe"):
            raise values.ToolError("Esse item não tem o código da Tabela FIPE: mande codigo e ano, ou guarde com inventario_editar_item (fipe).")
        code_id, year = it["fipe"], int(it.get("fipeYear") or 0)
    else:
        code_id, year = fipe_m.code(a.get("codigo")), fipe_m.year(a.get("ano"))
        if not code_id or not year:
            raise values.ToolError("Mande o id de um bem com o código FIPE, ou codigo (como 001234-5) e ano.")
    r = vehicle_prices.fipe_of(code_id, year)
    out = {"codigo": r["codigo"], "ano": r["ano"], "veiculo": " ".join(x for x in (r["marca"], r["modelo"]) if x), "tabela_de": r["mes"]}
    if r["valor"]:
        out["valor_fipe"] = r["valor"]
        if r["combustivel"]:
            out["combustivel"] = r["combustivel"]
    else:
        out["aviso"] = f"O código não tem o ano {year} na tabela."
        out["anos_do_codigo"] = r["anos"]
    if it:
        out["item"], out["id"], out["valor_gravado"] = it.get("name") or "", it["id"], it.get("value") or 0
        if r["valor"] and out["valor_gravado"]:
            out["diferenca"] = round(r["valor"] - out["valor_gravado"], 2)
    if r.get("lido"):
        out["lido_em"] = r["lido"]
    out["nota"] = "Referência de mercado da FIPE. O valor do bem só muda se a pessoa pedir."
    return values._json(out)


def _item_tasks(a) -> str:
    """As Tarefas no ResolvIA da ficha do item (resolvia_tarefas) e as listas do Nova tarefa (resolvia_lists)."""
    it = _tasks_item(a)
    ts = resolvia.resolvia_tasks(it["id"])
    return values._json({"item": it.get("name") or "", "id": it["id"],
                  "tarefas": [{"tarefa": t["tarefa"], "lista": t["nome_lista"], **({"prazo": t["prazo"]} if t.get("prazo") else {}),
                               **({"iguais": t["iguais"]} if t.get("iguais") else {})} for t in ts],
                  "listas": [{"id": x["id"], "nome": x["nome"], "aceita_prazo": bool(x.get("prazo"))} for x in resolvia.resolvia_lists()]})


def _create_item_task(a, who) -> str:
    it = _tasks_item(a)
    all_lists = resolvia.resolvia_lists()
    v = " ".join(str(a.get("lista") or "").split())
    if v:
        n = text.fold(v)
        found = [x for x in all_lists if x["id"] == v] or [x for x in all_lists if text.fold(x["nome"]) == n] or [x for x in all_lists if n in text.fold(x["nome"])]
    else:
        found = all_lists if len(all_lists) == 1 else []
    if len(found) != 1:
        raise values.ToolError(("Lista não encontrada" if v and not found else "Diga a lista") + ". As listas do ResolvIA: " + (", ".join(x["nome"] for x in all_lists) or "nenhuma") + ".")
    r = resolvia.resolvia_new({"item": it["id"], "lista": found[0]["id"], "tarefa": a.get("tarefa"), "prazo": a.get("prazo") or ""}, who)
    return (f"{'A tarefa já existia' if r['ja_existia'] else 'Tarefa criada'} em {r['nome_lista']}: {r['tarefa']}"
            + (f", para {dates.br_day(a['prazo'])}" if a.get("prazo") and not r["ja_existia"] else "")
            + (f", ligada a {it.get('name')}." if r["ligada"] else f". O ResolvIA não respondeu: a ligação com {it.get('name')} {'e o prazo vão' if r.get('prazo_depois') else 'vai'} depois."))


def _complete_item_task(a, who) -> str:
    """O ✓ das Tarefas no ResolvIA da ficha (resolvia_complete), achando a tarefa pelo nome (e a lista)."""
    it = _tasks_item(a)
    ts = resolvia.resolvia_tasks(it["id"])
    n, v = text.fold(" ".join(str(a.get("tarefa") or "").split())), " ".join(str(a.get("lista") or "").split())
    found = [t for t in ts if text.fold(t["tarefa"]) == n] or [t for t in ts if n and n in text.fold(t["tarefa"])]
    if v:
        lv = text.fold(v)
        found = [t for t in found if t["lista"] == v or text.fold(t["nome_lista"]) == lv]
    if len(found) != 1:
        open_ones = "; ".join(f"{t['tarefa']} ({t['nome_lista']})" for t in ts) or "nenhuma"
        raise values.ToolError(("Diga a lista" if found else "Tarefa não encontrada") + ". As tarefas abertas do item: " + open_ones + ".")
    t = found[0]
    r = resolvia.resolvia_complete({"item": it["id"], "lista": t["lista"], "uid": t.get("uid") or "", "tarefa": t["tarefa"]}, who)
    return f"Tarefa concluída em {r['nome_lista']}: {r['tarefa']} ({it.get('name')})."


WARRANTY_OFF = "A garantia está desligada. Para usar, ligue Controlar garantia em Mais › Configurações › Opções (ou mudar_opcoes com garantia)."


def _warranty(v, cons=False) -> str:
    """A Garantia até (AAAA-MM-DD ou DD/MM/AAAA; vazio tira), só num item da casa ou num bem."""
    if not warranty.warranty_enabled():  # A opção Controlar garantia
        raise values.ToolError(WARRANTY_OFF)
    if cons:
        raise values.ToolError("Um consumível não tem garantia: garantia_ate vale num item da casa ou num bem.")
    try:
        return clean.clean_warranty(v)
    except settings.ApiError as e:
        raise values.ToolError("garantia_ate: uma data, AAAA-MM-DD (" + e.msg + ")") from None


def _view(a) -> str:
    it = values._find_item(a.get("id"), archived=True)
    cats = store.STORE.cat_map()
    room = store.STORE.room(it.get("room")) or {}
    out = {"id": it["id"], "codigo": store.STORE.tag(it), "nome": it.get("name") or "",
           "comodo": {"id": room.get("id") or it.get("room"), "codigo": room.get("code") or "", "nome": room.get("name") or it.get("room")}}
    if room.get("kind") == "bens":
        out["comodo"]["obs"] = "Bens: o que fica fora de casa"
    if room.get("kind") == "consumiveis":
        out["comodo"]["obs"] = "Consumíveis: o que se gasta e se compra de novo; fora do patrimônio"
    if enabled.zones_enabled():
        out["zona"] = it.get("zone") or ""
    if room.get("kind") == "consumiveis":  # A categoria dos consumíveis e a duração; sem quantidade e sem valor
        ccats = store.STORE.cons_cat_map()
        cid = it.get("cat") if it.get("cat") in ccats else settings.CONS_OTHERS
        out["categoria"] = {"id": cid, "nome": ccats.get(cid, "Outros")}
        out["duracao_dias"], out["duracao"] = clean.clean_dur(it.get("dur")), dates.dur_text(it.get("dur")) or "sem duração"
        if enabled.used_in(it):
            out["usado_em"] = enabled.used_in_text(it)
        if dates.dur_until(it):
            out["dura_ate"] = dates.dur_until(it)
        out.update({k: v for k, v in (("validade", dates.validity_of(it)), ("lote", it.get("lote"))) if v})
        out["vencimento"] = dict(definitions.DUE)[definitions.due_group(dates.end_of(it), news_mod.news_today())]  # o grupo do Vencimento da tela
        p = opinion.par_of(it["id"]) if requests.ai_enabled() else {}
        if p:  # O parecer guardado do Avaliar com IA
            out["parecer"] = {"nota": p.get("nota"), "resumo": p.get("resumo"), "em": (p.get("at") or "")[:10]}
        if it.get("archived"):  # Nos arquivados, e o que entrou no lugar
            out["arquivado_em"] = str(it["archived"])[:10]
            nv = store.STORE.item(it.get("replacedBy")) if it.get("replacedBy") else None
            if nv:
                out["substituido_por"] = {"id": nv["id"], "nome": nv.get("name") or ""}
    else:
        cid = it.get("cat") if it.get("cat") in cats else "outros"
        out["categoria"] = {"id": cid, "nome": cats.get(cid, "Outros")}
        out["quantidade"] = str(it.get("qty") or "1")
        rates = overview._rates()
        out["valor"] = values._v(it, rates)
        if rates:
            out["valor_gravado"] = values._num(it.get("value"))
        cons = resolvia.resolvia_repairs(it["id"])  # Quem consertou (do ResolvIA), sem o telefone
        if cons:
            out["consertos"] = [{k: v for k, v in (("quem", c["nome"]), ("oque", c["oque"]), ("data", c["data"]), ("valor", c["valor"]), ("garantia_ate", c["garantia"])) if v} for c in cons]
        car = cronologia.car_of(it["id"])  # Os quilômetros e as manutenções, do CronologIA
        if car:
            out["carro"] = {k: v for k, v in (("km", car["km"]), ("km_em", car["em"]), ("km_por_mes", car["por_mes"])) if v}
            out["carro"]["manutencoes"] = [{k: v for k, v in m.items() if v and k != "por"} for m in car["manutencoes"]]
        m = re.match(r"\s*(\d+)", out["quantidade"])
        n = int(m.group(1)) if m else 1
        if n > 1:
            out["valor_de_cada"] = round(out["valor"] / n, 2)
        out["valor_desde"] = str(it.get("valueAt") or it.get("createdAt") or "")[:10]
        if it.get("fipe"):  # O código da Tabela FIPE (o valor de agora, pela inventario_fipe)
            out["fipe"] = f"{it['fipe']} {it.get('fipeYear') or ''}".strip()
        if warranty.warranty_days(it) is not None:
            d = warranty.warranty_days(it)
            out["garantia_ate"] = warranty.warranty_until(it)
            out["garantia"] = "acabou" if d < 0 else "acaba hoje" if d == 0 else f"faltam {d} dias"
            out.update(values._of_card(it))
        out.update(values._due_date(it))
        if it.get("lentTo"):
            out["emprestado_para"], out["emprestado_desde"] = it["lentTo"], it.get("lentAt") or ""
        if devices.devices_on() and devices.item_battery(it):
            out["pilha"] = aparelhos_m.battery_txt(devices.item_battery(it))
        if devices.parts_on() and it.get("pecas") and not values._area(store.STORE.room(it["room"])):
            out["usa"] = [files._part(p) for p in it["pecas"]]
        expense = next((g for g in consumables._light_of()["gastos"] if g["id"] == it["id"]), None) if devices.electricity_on() else None
        if expense:
            out["luz"] = luz_m.txt(expense).replace("\u00a0", " ")
    rec = features.rec_of(it["id"]) if requests.ai_enabled() else {}
    if rec.get("recursos"):  # Os recursos guardados (os de Pesquisas da IA › Recursos)
        out["recursos"] = [r.get("nome") for r in rec["recursos"] if r.get("nome")]
    out["detalhes"] = it.get("details") or ""
    out["observacao"] = it.get("flag") or ""
    out["fotos"] = len(it.get("photos") or [])
    if values._previous(it):
        out["recebeu"] = values._previous(it)
    out["origem"] = overview.SOURCES.get(it.get("source"), "cadastro manual")
    out["cadastrado"] = {"em": str(it.get("createdAt") or "")[:16].replace("T", " "), "por": it.get("createdBy") or ""}
    if it.get("updatedAt") and it.get("updatedAt") != it.get("createdAt"):
        out["alterado"] = {"em": str(it["updatedAt"])[:16].replace("T", " "), "por": it.get("updatedBy") or ""}
    return values._json(out)


def _register(a, who, photos=None) -> str:
    batch = a.get("itens")
    if not isinstance(batch, list) or not batch:
        raise values.ToolError("Mande os itens numa lista: itens: [{nome, valor, quantidade, categoria}].")
    if len(batch) > definitions.MAX_BATCH:
        raise values.ToolError(f"No máximo {definitions.MAX_BATCH} itens de cada vez.")
    room = values._find_room(a.get("comodo"), create_assets=True)
    # Itens com duracao_dias ou usado_em são consumíveis, mesmo com o comodo de um cômodo da casa (a IA manda o cômodo da ronda): vão para os
    # Consumíveis e, com Consumíveis por cômodo, esse cômodo vira o usado_em de quem não disse outro.
    is_consumable = lambda x: isinstance(x, dict) and (x.get("duracao_dias") not in (None, 0) or x.get("usado_em") not in (None, "") or x.get("validade") not in (None, ""))
    if not values._area(room) and enabled.consumables_enabled() and all(is_consumable(x) for x in batch):
        if enabled.cons_room_enabled():
            batch = [dict(x, usado_em=x.get("usado_em") or room.get("name")) for x in batch]
        room = values._find_room("Consumíveis", create_assets=True)
    well = bool(values._area(room))
    cons = values._area(room) == "consumiveis"
    general_zone = values._text(a.get("zona"), 120, "zona") if a.get("zona") not in (None, "") else ""
    values._is_zone_ok(room, bool(general_zone))
    bodies, loose_items = [], []
    for n, x in enumerate(batch, 1):
        if not isinstance(x, dict):
            raise values.ToolError(f"Item {n}: mande um objeto, como {{\"nome\": \"Abajur\", \"valor\": 120}}.")
        leftover = sorted(set(x) - set(definitions.BY_NAME_MAP["cadastrar_itens"]["entrada"]["properties"]["itens"]["items"]["properties"]))
        if leftover:
            raise values.ToolError(f"Item {n}: campo desconhecido: {', '.join(leftover)}. Valem: nome, valor, quantidade, categoria, duracao_dias, usado_em, detalhes, observacao, zona, garantia_ate, chegou_em, cartao, comprado_em, fipe, validade, lote.")
        try:
            if cons:
                values._strip_value(x)
            elif x.get("duracao_dias") not in (None, 0):
                raise values.ToolError("A duração só vale num consumível: mande comodo \"Consumíveis\" (com Usar consumíveis ligado no InventarIA).")
            if x.get("usado_em") not in (None, "") and not cons:
                raise values.ToolError("O cômodo onde é usado só vale num consumível: mande comodo \"Consumíveis\" (com Usar consumíveis ligado no InventarIA).")
            if (x.get("validade") or x.get("lote")) and not cons:
                raise values.ToolError("A validade e o lote só valem num consumível: mande comodo \"Consumíveis\" (com Usar consumíveis ligado no InventarIA).")
            zone = values._text(x.get("zona"), 120, "zona") if x.get("zona") not in (None, "") else general_zone
            values._is_zone_ok(room, x.get("zona") not in (None, ""))
            bodies.append({"name": values._text(x.get("nome"), 200, "nome", required=True), "value": values._value(x.get("valor")),
                           "qty": values._qty(x.get("quantidade")), "cat": values._find_category(x.get("categoria"), cons=cons, loose_items=loose_items),
                           **({"dur": values._duration(x["duracao_dias"])} if cons and x.get("duracao_dias") is not None else {}),
                           **({"usedIn": _used_at(x["usado_em"])} if cons and x.get("usado_em") not in (None, "") else {}),
                           **(values._packaging(x) if cons else {}),
                           "details": values._text(x.get("detalhes"), 4000, "detalhes", rows=True), "flag": values._text(x.get("observacao"), 200, "observação"),
                           **({"warranty": _warranty(x["garantia_ate"], cons)} if x.get("garantia_ate") not in (None, "") else {}),
                           **({"arrived": values._arrived(x["chegou_em"], cons)} if x.get("chegou_em") not in (None, "") else {}),
                           **({"card": values._card(x, None, cons)} if x.get("cartao") or x.get("comprado_em") else {}),
                           **({"fipe": x["fipe"]} if x.get("fipe") not in (None, "") else {}),
                           "zone": "" if well else zone, "source": "correria"})
        except (values.ToolError, settings.ApiError) as e:
            raise values.ToolError(f"Item {n}: {getattr(e, 'msg', None) or e}") from None
    room = values._create_area(room)  # o primeiro bem (ou consumível) cria a área, como na tela
    for c in bodies:
        c["room"] = room["id"]
    if photos and isinstance(photos[0], list):  # As fotos de cada item (cadastrar_por_foto com itens)
        for c, f in zip(bodies, photos):
            if f:
                c["photos"] = list(f)
    elif photos and len(bodies) == 1:  # A foto da conversa (cadastrar_por_foto)
        bodies[0]["photos"] = list(photos)
    _, items = enabled.visible_data()
    equal = {text.fold(i.get("name") or ""): i for i in items if i.get("room") == room["id"]}
    i_removed = text.remove_ids(bodies)  # O IMEI, a série e o telefone não entram, e a IA conta para a pessoa
    new_ones = store.STORE.create_items(bodies, who)
    txt = (f"Cadastrado em {room.get('name')}: " if len(new_ones) == 1 else f"Cadastrados {len(new_ones)} itens em {room.get('name')}: ")
    txt += "; ".join(values._sentence(it) for it in new_ones) + "." + (f" {i_removed}" if i_removed else "")
    if len(new_ones) > 1 and not cons:
        txt += f" Total: {conversation._money(sum(values._num(i.get('value')) for i in new_ones))}."
    if loose_items:
        loose_items = list(dict.fromkeys(loose_items))
        txt += (f" A categoria {loose_items[0]} não existe: ficou em Outros." if len(loose_items) == 1 else f" As categorias {', '.join(loose_items)} não existem: ficaram em Outros.")
    repeated_items = [(it, equal[text.fold(it['name'])]) for it in new_ones if text.fold(it["name"]) in equal]
    if repeated_items:
        txt += "\nAtenção: já havia " + "; ".join(f"{stale.get('name')} ({store.STORE.tag(stale)}, id {stale['id']})" for _, stale in repeated_items) \
               + f" em {room.get('name')}. Se foi engano, apague um deles."
    return txt


def _edit(a, who) -> str:
    it = values._find_item(a.get("id"))
    room = store.STORE.room(it.get("room")) or {}
    new_item = {}
    cons = room.get("kind") == "consumiveis"
    if cons:
        values._strip_value(a)
        a = {k: v for k, v in a.items() if k not in ("valor", "quantidade")}
        if "duracao_dias" in a:
            new_item["dur"] = values._duration(a["duracao_dias"])
        if "usado_em" in a:
            new_item["usedIn"] = _used_at(a["usado_em"])
        new_item.update(values._packaging(a))
    elif "validade" in a or "lote" in a:
        raise values.ToolError("validade e lote só valem num consumível.")
    elif "duracao_dias" in a:
        raise values.ToolError("duracao_dias só vale num consumível.")
    elif "usado_em" in a:
        raise values.ToolError("usado_em só vale num consumível.")
    if "garantia_ate" in a:  # Vazio tira
        new_item["warranty"] = _warranty(a["garantia_ate"], cons)
    if "chegou_em" in a:  # Vazio tira
        new_item["arrived"] = values._arrived(a["chegou_em"], cons)
    if any(k in a for k in ("cartao", "comprado_em", "bilhete_emitido")):  # Vazio tira
        new_item["card"] = values._card(a, it.get("card"), cons)
        if new_item["card"] == {k: v for k, v in (it.get("card") or {}).items() if k != "ate"}:
            new_item["card"] = it.get("card") or {}
    if "emprestado_para" in a or "emprestado_desde" in a:  # Vazio, devolvido
        if cons:
            raise values.ToolError("emprestado_para só vale num item da casa ou num bem.")
        who_has = clean.clean_lent(a.get("emprestado_para") if "emprestado_para" in a else it.get("lentTo"))
        if not who_has and a.get("emprestado_desde"):
            raise values.ToolError("Diga com quem está em emprestado_para.")
        same = text.fold(who_has) == text.fold(it.get("lentTo") or "")
        new_item["lentTo"] = who_has
        new_item["lentAt"] = (clean.clean_lent_at(a.get("emprestado_desde")) or (it.get("lentAt") if same else "") or news_mod.news_today().isoformat()) if who_has else ""
    if "pilha" in a:  # Vazio tira
        if cons:
            raise values.ToolError("pilha só vale num item da casa ou num bem.")
        new_item["pilha"] = aparelhos_m.clean_battery(a["pilha"])
    if "medidor_de_luz" in a:  # Vazio volta ao do aparelho associado
        if cons:
            raise values.ToolError("medidor_de_luz só vale num item da casa ou num bem.")
        new_item["medidor"] = luz_m.clean_meter(a["medidor_de_luz"])
        if a["medidor_de_luz"] and new_item["medidor"] not in {m["id"] for m in consumables._light_of()["medidores"]}:
            raise values.ToolError("Não achei esse medidor. Os ids vêm do inventario_gasto_de_luz com medidores: true.")
    if "fipe" in a:  # Só num veículo; vazio tira
        if a["fipe"] not in (None, "") and (cons or (a.get("categoria") is None and it.get("cat") != "veiculos")):
            raise values.ToolError("fipe só vale num veículo (um bem do tipo Veículos).")
        new_item["fipe"] = a["fipe"] or ""
    if "nome" in a:
        new_item["name"] = values._text(a["nome"], 200, "nome", required=True)
    if "valor" in a:
        if a["valor"] is None or a["valor"] == "":
            raise values.ToolError("Valor vazio: mande 0 para tirar o valor.")
        new_item["value"] = values._value(a["valor"])
    if "quantidade" in a:
        new_item["qty"] = values._qty(a["quantidade"])
    if "categoria" in a:
        if a["categoria"] in (None, ""):
            raise values.ToolError("Categoria vazia: mande Outros para tirar a categoria.")
        new_item["cat"] = values._find_category(a["categoria"], cons=cons)
    if "zona" in a:
        z = values._text(a["zona"], 120, "zona")
        values._is_zone_ok(room, True)
        new_item["zone"] = z
    if "detalhes" in a:
        new_item["details"] = values._text(a["detalhes"], 4000, "detalhes", rows=True)
    if "observacao" in a:
        new_item["flag"] = values._text(a["observacao"], 200, "observação") or None
    i_removed = text.remove_ids([new_item], before=it)
    if not new_item:
        raise values.ToolError("Diga o que muda: nome, categoria, duracao_dias, validade, lote, detalhes ou observacao." if cons
                             else "Diga o que muda: nome, valor, quantidade, categoria, zona, detalhes ou observacao.")
    label = {"usedIn": "usado em", "name": "nome", "value": "valor", "qty": "quantidade", "cat": "categoria", "zone": "zona", "details": "detalhes", "flag": "observação",
              "dur": "duração", "warranty": "garantia até", "arrived": "chegou em", "card": "cartão da compra", "fipe": "Tabela FIPE", "fipeYear": "ano da FIPE", "validade": "validade", "lote": "lote",
              "lentTo": "emprestado para", "lentAt": "emprestado desde", "pilha": "pilha", "medidor": "medidor de luz"}
    cats = store.STORE.cons_cat_map() if cons else store.STORE.cat_map()

    def shows_own(k, v):
        if k == "value":
            return conversation._money(v)
        if k == "cat":
            return cats.get(v, "Outros")
        if k == "dur":
            return dates.dur_text(v) or "(sem)"
        if k in ("warranty", "arrived", "validade"):
            return dates.br_day(v) or "(sem)"
        if k == "card":
            return "".join((v["nome"], f", comprado em {dates.br_day(v['em'])}" if v.get("em") else "", ", com o bilhete emitido" if v.get("bilhete") else "",
                            f" (garantia até {dates.br_day(v['ate'])}, com a do cartão)" if v.get("ate") else "")) if v else "(sem)"
        if k == "lentTo":
            return v or "ninguém"
        if k == "pilha":
            return aparelhos_m.battery_txt(v) or "(sem)"
        if k == "medidor":
            return v or "o do aparelho associado"
        if k == "lentAt":
            return dates.br_day(v) or "(sem)"
        if k == "usedIn":
            return ", ".join(store.STORE.room(r)["name"] for r in store.STORE.home_rooms(v)) or "(nenhum)"
        if k == "details":
            v = " ".join(str(v or "").split())
            return f"\"{v[:80]}{'…' if len(v) > 80 else ''}\"" if v else "(vazio)"
        return f"\"{v}\"" if v not in (None, "") else "(vazio)"

    before = {k: (it.get(k) if k != "cat" else (it.get("cat") if it.get("cat") in cats else (settings.CONS_OTHERS if cons else "outros"))) for k in new_item}
    changed = [k for k in new_item if (before[k] or None) != (new_item[k] or None) and not (k == "value" and values._num(before[k]) == values._num(new_item[k]))]
    if not changed:
        return f"Nada mudou: {values._sentence(it)} já estava assim." + (f" {i_removed}" if i_removed else "")
    if "lentTo" in new_item:  # os dois juntos: sem o desde, o servidor contaria de hoje
        changed = [k for k in changed if k != "lentAt" or new_item["lentTo"]]  # devolvido: só o com quem estava
    done = store.STORE.update_item(it["id"], {k: new_item[k] for k in (*changed, *(("lentTo", "lentAt") if new_item.get("lentTo") else ()))}, who)
    parts = [f"{label[k]}: {shows_own(k, before[k])} → {shows_own(k, done.get(k))}" for k in changed]
    return f"Alterado: {values._sentence(done)}. " + "; ".join(parts) + "." + (f" {i_removed}" if i_removed else "")


def _move(a, who) -> str:
    ids = a.get("ids")
    if isinstance(ids, str):
        ids = [ids]
    if not isinstance(ids, list) or not ids:
        raise values.ToolError("Mande os ids numa lista: ids: [\"sal-003\"].")
    if len(ids) > definitions.MAX_MOVE:
        raise values.ToolError(f"No máximo {definitions.MAX_MOVE} itens de cada vez.")
    items, seen_items = [], set()
    for v in ids:
        it = values._find_item(v)
        if it["id"] not in seen_items:
            seen_items.add(it["id"])
            items.append(it)
    room = values._find_room(a.get("comodo"), create_assets=True)
    given_zone = a.get("zona") not in (None, "")
    zone = values._text(a.get("zona"), 120, "zona") if given_zone else ""
    values._is_zone_ok(room, given_zone)
    room = values._create_area(room)
    done, stayed_list = [], []
    for it in items:
        if it["room"] == room["id"] and (not given_zone or (it.get("zone") or "") == zone):
            stayed_list.append(it)
            continue
        src = store.STORE.tag(it)
        # como o Mover da tela: num cômodo novo a zona antiga não vai junto (sem zonas, ou sem dizer a zona)
        body = {"room": room["id"], "zone": zone} if it["room"] != room["id"] else {"zone": zone}
        is_done = store.STORE.update_item(it["id"], body, who)
        done.append((src, is_done))
    parts = []
    if done:
        parts.append((f"Movido para {room.get('name')}: " if len(done) == 1 else f"Movidos {len(done)} itens para {room.get('name')}: ")
                      + "; ".join(f"{f.get('name')} ({src} → {store.STORE.tag(f)}{', zona ' + f['zone'] if enabled.zones_enabled() and f.get('zone') else ''}, id {f['id']})"
                                  for src, f in done) + ".")
    if stayed_list:
        parts.append(f"Já estava{'m' if len(stayed_list) > 1 else ''} lá: " + "; ".join(values._sentence(it) for it in stayed_list) + ".")
    return " ".join(parts)


def _merge_all(a, who) -> str:
    """Fala com o ResolvIA (as tarefas mudam de item), fora da trava do Store."""
    ids = a.get("ids")
    if not isinstance(ids, list):
        raise values.ToolError("Mande os ids numa lista, de 2 a 6.")
    how = str(a.get("quantidade") or "somar").strip().lower()
    if how not in ("somar", "mesmo_item"):
        raise values.ToolError("quantidade: somar ou mesmo_item.")
    ids = [values._find_item(x, archived=True)["id"] for x in ids]
    r = merge.merge_items(values._find_item(a["fica"], archived=True)["id"] if a.get("fica") not in (None, "") else "", ids, who, how == "somar")
    n = len(r["saem"])
    return " ".join(x for x in (f"Juntado em {values._sentence(r['item'])}.", f"D{'os outros' if n > 1 else 'o outro'}: {r['vem']}." if r["vem"] else "",
                                juntar_m.does_not_fit(r["veio"]), *(_gives_back(i["id"]) for i in r["saem"][:1] if n == 1),
                                *([f"Por 30 dias, inventario_trazer_de_volta devolve os outros ({', '.join(i['id'] for i in r['saem'])})."] if n > 1 else [])) if x)


def _delete(a, who) -> str:
    it = values._find_item(a.get("id"))
    sentence = values._sentence(it)
    store.STORE.delete_item(it["id"])
    return f"Apagado: {sentence}. {_gives_back(it['id'])}"


def _gives_back(iid) -> str:
    return f"Por 30 dias, inventario_trazer_de_volta com o id {iid} devolve com tudo."


def _deleted(a) -> str:
    """Mais › Configurações › Dados › Apagados."""
    q = text.fold(str(a.get("busca") or ""))
    kind = lambda x: {"vendido": "vendido", "comodo": "cômodo"}.get(x["tipo"]) or {"bens": "bem", "consumiveis": "consumível"}.get(x["area"], "item")  # noqa: E731
    item_list = [{"id": x["item"], "nome": x["nome"], "tipo": kind(x), **({"de": x["comodo"]} if x["comodo"] else {}),
              "juntado_em" if x["junto"] else "apagado_em": x["em"][:10]} for x in deleted.deleted_list() if q in text.fold(x["nome"])]
    return json.dumps({"apagados": item_list, "total": len(item_list)}, ensure_ascii=False)


def _bring_back(a) -> str:
    target = str(a.get("id") or "").strip()
    if not target:
        raise values.ToolError("Falta o id (de inventario_apagados).")
    item_list = deleted.deleted_list()
    finds = [x for x in item_list if target.lower() in (x["item"].lower(), x["id"])] or [x for x in item_list if text.fold(x["nome"]) == text.fold(target)]
    if not finds:
        raise values.ToolError(f"{target} não está nos Apagados dos últimos 30 dias. Veja os ids com inventario_apagados.")
    if len({x["item"] for x in finds}) > 1:
        raise values.ToolError(f"Há {len(finds)} apagados com esse nome. Mande o id de um: {', '.join(x['item'] for x in finds)}.")
    r = deleted.bring_back(finds[0]["id"])  # do mesmo id, o último que saiu
    return f"De volta em {r['onde']}: {values._sentence(r['item']) if r['tipo'] == 'item' else finds[0]['nome']}." + (f" {r['ligou']}" if r.get("ligou") else "")


def _update_items(a, who) -> str:
    """O Alterar do Buscar › Selecionar: a categoria (e, nos consumíveis, o usado_em) de vários, pelo update_items."""
    v = a.get("ids")
    if not isinstance(v, list) or not v:
        raise values.ToolError("ids: uma lista com os ids ou os códigos dos itens.")
    if a.get("categoria") in (None, "") and "usado_em" not in a and "mais_dias" not in a and a.get("tipo") in (None, "") and "garantia" not in a:
        raise values.ToolError("Diga o que muda: categoria, usado_em ou mais_dias (nos bens, tipo ou garantia).")
    its = list({i["id"]: i for i in (values._find_item(x) for x in v)}.values())
    rooms = {r["id"]: r for r in store.STORE.data["rooms"]}
    assets = [i for i in its if (rooms.get(i.get("room")) or {}).get("kind") == "bens"]
    if assets and len(assets) < len(its):
        raise values.ToolError("Uma seleção é de um lado só: mande só bens, só itens da casa ou só consumíveis.")
    if assets and "mais_dias" in a:
        raise values.ToolError("mais_dias é só dos consumíveis.")
    if assets:
        return assistant_rooms._update_assets(its, a, who)
    if a.get("tipo") not in (None, "") or "garantia" in a:
        raise values.ToolError("tipo e garantia mudam só nos bens (Bens › Selecionar).")
    sides = {values._is_cons(i) for i in its}
    if len(sides) > 1:
        raise values.ToolError("Uma seleção é de um lado só: mande só itens da casa ou só consumíveis.")
    cons = sides.pop()
    change = {}
    if a.get("categoria") not in (None, ""):
        change["cat"] = values._find_category(a["categoria"], cons=cons)
    if "usado_em" in a:
        if not cons:
            raise values.ToolError("usado_em é só dos consumíveis.")
        change["usedIn"] = _used_at(a["usado_em"])
    no_dur = []
    if "mais_dias" in a:
        if not cons:
            raise values.ToolError("mais_dias é só dos consumíveis.")
        n = a["mais_dias"]
        if isinstance(n, str) and re.fullmatch(r"\s*[+-]?\d{1,4}\s*", n):
            n = int(n)
        if isinstance(n, bool) or not isinstance(n, (int, float)) or int(n) != n or not n or not -3650 <= n <= 3650:
            raise values.ToolError("mais_dias: um número inteiro de dias, como 7 para estender ou -7 para diminuir (de -3650 a 3650, sem o zero).")
        change["durMais"] = int(n)
        no_dur = [i.get("name") for i in its if not clean.clean_dur(i.get("dur"))]
    store.STORE.update_items([dict(change, id=i["id"]) for i in its], who)
    the_what = " e ".join(([f"categoria {(store.STORE.cons_cat_map() if cons else store.STORE.cat_map()).get(change['cat'], change['cat'])}"] if "cat" in change else [])
                       + ([("usados em " + ", ".join(rooms[r]["name"] for r in change["usedIn"])) if change["usedIn"] else "sem cômodo de uso"] if "usedIn" in change else [])
                       + ([f"duração {change['durMais']:+d} {'dia' if abs(change['durMais']) == 1 else 'dias'}"] if "durMais" in change else []))
    end = f" Sem duração, ficaram como estavam: {', '.join(no_dur)}." if no_dur else ""
    return f"{len(its)} {'item alterado' if len(its) == 1 else 'itens alterados'} ({the_what}).{end}"


ASSET_KINDS = {"imovel": ("imoveis", "Imóvel"), "veiculo": ("veiculos", "Veículo"), "outro": ("outros", "Outro")}


def _duplicate_item(a, who) -> str:
    """O Duplicar da ficha (o open_editor com dup da tela): os mesmos campos, num item novo."""
    it = values._find_item(a.get("id"))
    room = store.STORE.room(it["room"])
    if a.get("comodo") not in (None, ""):
        room = values._find_room(a.get("comodo"))
        if isinstance(room, str):
            raise values.ToolError(room)
        if (room.get("kind") == "consumiveis") != (store.STORE.room(it["room"]).get("kind") == "consumiveis"):
            raise values.ToolError("Um consumível se duplica nos Consumíveis, e um item da casa num cômodo da casa.")
    times = a.get("vezes") if isinstance(a.get("vezes"), int) and not isinstance(a.get("vezes"), bool) else 1
    if not 1 <= times <= 10:
        raise values.ToolError("vezes: de 1 a 10.")
    body = {k: it[k] for k in sales.BACKUP if it.get(k) not in (None, "", [])}
    body["room"] = room["id"]
    if a.get("nome") not in (None, ""):
        body["name"] = a["nome"]
    if a.get("zona") is not None:
        body["zone"] = a["zona"]
    elif room["id"] != it["room"]:
        body.pop("zone", None)
    done = store.STORE.create_items([dict(body) for _ in range(times)], who)
    return (f"{'Cópia criada' if times == 1 else f'{times} cópias criadas'} de {it.get('name')}: "
            + ", ".join(values._sentence(x) for x in done) + ".")


def _remove_photos(a, who) -> str:
    it = values._find_item(a.get("id"))
    photos = list(it.get("photos") or [])
    if not photos:
        raise values.ToolError(f"{it.get('name')} não tem fotos.")
    if a.get("todas") is True:
        stays = []
    else:
        which_ones = sorted({int(n) for n in a.get("quais") or [] if isinstance(n, int) and not isinstance(n, bool)})
        if not which_ones:
            raise values.ToolError(f"Diga quais (os números, de 1 a {len(photos)}) ou todas true.")
        outside = [n for n in which_ones if not 1 <= n <= len(photos)]
        if outside:
            raise values.ToolError(f"{it.get('name')} tem {'1 foto' if len(photos) == 1 else f'{len(photos)} fotos'}: a {outside[0]} não existe.")
        stays = [f for k, f in enumerate(photos) if k + 1 not in which_ones]
    store.STORE.update_item(it["id"], {"photos": stays}, who)
    t = len(photos) - len(stays)
    return f"{'1 foto tirada' if t == 1 else f'{t} fotos tiradas'} de {it.get('name')} ({store.STORE.tag(it)})" + (f"; {'fica 1' if len(stays) == 1 else f'ficam {len(stays)}'}." if stays else ".")
