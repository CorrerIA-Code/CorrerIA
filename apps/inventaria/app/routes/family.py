"""Rotas: o que os outros apps da casa pedem ao InventarIA."""
import contextlib
import os
import re

from ai import tools_inventaria as tools
from services import merge_rules
from shared import nfce
from shared.text_sizes import NAME
from data import clean, files, store
from helpers import dates, text_inventaria as text
from integrations import apps as integrations_apps, economia, image_search, notify
from services import access, enabled
import settings
from integrations import barcodes
from assistant import values_inventaria as values
from assistant import definitions_inventaria as definitions


def r_tools_list(h, query):
    integrations_apps.correria_check()
    h.send_json({"versao": settings.VERSION, "instrucoes": definitions.instructions(), "ferramentas": definitions.item_list(only_enabled=True)})


def r_tools_use(h, query):
    """Uma ferramenta chamada pelo CorrerIA: {nome, argumentos, pessoa, cliente} → {texto}. As de gravar passam pelo Store
    (a rev sobe, a versão automática, a tela atualiza sozinha). 400: argumento inválido (a IA lê e tenta de novo)."""
    body = h.read_body()
    if store.STORE.bad:  # A IA diz que os dados não abriram, e não que a casa está vazia
        raise settings.ApiError(503, settings.DID_NOT_OPEN_OUTSIDE)
    name = str(body.get("nome") or "")
    client = " ".join(str(body.get("cliente") or "").split())[:40] or "CorrerIA"
    person = body.get("pessoa") if isinstance(body.get("pessoa"), dict) else {}
    with contextlib.suppress(OSError):
        if name != "agora":  # O Agora do CorrerIA pede a cada minuto: não conta como uso
            files.write_json_atomic(os.path.join(settings.DATA_DIR, "correria_uso.json"), {"app": client, "em": dates.now_iso(), "nome": name[:40]})
    given = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
    if name == "receber_venda" or name == "marcar_vendido" and given.get("receber_no_gerencia") is True:  # Como na tela: só quem abre o GerencIA
        if not access.opens_gerencia(next((p["user_id"] for p in notify.news_people() if p["id"] == person.get("id")), "")):
            raise settings.ApiError(400, access.GERENCIA_ONLY)  # 400: a IA lê a frase e diz à pessoa
    try:
        message = tools.call_fn(name, body.get("argumentos"), person, client, attachment=body.get("anexo"),
                                   attachments=body.get("anexos") if isinstance(body.get("anexos"), list) else None)
    except LookupError as e:
        raise settings.ApiError(404, str(e)) from None
    except values.ToolError as e:
        raise settings.ApiError(400, str(e)) from None
    if definitions.BY_NAME_MAP[name]["grava"]:
        who = " ".join(str(person.get("nome") or "").split())[:40]
        settings.log.info("CorrerIA: %s%s %s → %s", client, f" ({who})" if who else "", name, message.split("\n")[0][:160])
    h.send_json({"texto": message})


def r_integration_rooms(h, query):
    with store.STORE.lock:
        rooms, items = enabled.visible_data(consumables=False)  # com Usar bens desligado, a área Bens não vai para os outros apps; os consumíveis, nunca
        rooms = sorted(rooms, key=lambda r: r.get("order", 0))
        account = {}
        for it in items:
            account[it.get("room")] = account.get(it.get("room"), 0) + 1
        # A `cor` de cada um (uma das 12 da paleta; a área Bens, Grafite), para os botões dos outros apps
        out = [{"id": r["id"], "nome": r.get("name") or r["id"], "codigo": r.get("code") or "", "itens": account.get(r["id"], 0),
                **({"tipo": "bens"} if r.get("kind") == "bens" else {}),
                "cor": r.get("cor") if r.get("cor") in settings.COLORS else "grafite"} for r in rooms]  # Bens: o que fica fora de casa
    h.send_json({"versao": settings.VERSION, "comodos": out})


def how_many(qty):
    """A quantidade em número, para os outros apps: «2», «3 pares» e «1 conj.» são 2, 3 e 1; «meio» e «0,5 kg», 1."""
    m = re.match(r"\s*(\d{1,4})(?![\d.,/])", str(qty or ""))
    return max(1, int(m.group(1))) if m else 1


ITEMS_PART, CONSUMABLES_PART = 2000, 500  # quantos vão em cada resposta; o app que lê pede o resto com ?de=


def _part(rows, query, size):
    """A parte pedida, da posição ?de= em diante, e quantos são ao todo. O app de antes não sabe pedir: recebe a primeira."""
    src = str((query.get("de") or ["0"])[0])
    src = int(src) if src.isdigit() else 0
    return rows[src:src + size], len(rows)


def r_integration_items(h, query):
    """Os itens (equipamentos, móveis…), para os outros apps: o ResolvIA liga uma tarefa a um deles; o GerencIA soma os valores
    no patrimônio (com a data do valor, para depreciar)."""
    with store.STORE.lock:
        rooms, items = enabled.visible_data(consumables=False)  # com Usar bens desligado, os bens não entram no patrimônio do GerencIA; os consumíveis, nunca
        order = {r["id"]: r.get("order", 0) for r in rooms}
        items = sorted(items, key=lambda it: (order.get(it.get("room"), 999), (it.get("name") or "").lower()))
        # Um IMEI, uma série ou um telefone gravados antes no nome não seguem para os outros apps
        out = [{"id": it["id"], "nome": text.without_ids(it.get("name"))[:NAME], "comodo": it.get("room") or "", "zona": text.without_ids(it.get("zone"))[:60],
                "categoria": it.get("cat") or "outros", "valor": round(float(it.get("value") or 0), 2),
                "valor_em": str(it.get("valueAt") or it.get("createdAt") or "")[:10],
                "quantidade": how_many(it.get("qty")),  # Para o Já tem em casa do EconomIA
                # Os ids de quem o Juntar pôs nele, para o MemorIA trocar nos blocos
                **({"juntados": [j["id"] for j in merge_rules.clean_joined(it.get("joined"))]} if it.get("joined") else {})} for it in items if it.get("id")]
        cats = store.STORE.cat_map()  # as categorias da casa (editáveis em Mais > Categorias)
    part, total = _part(out, query, ITEMS_PART)
    h.send_json({"versao": settings.VERSION, "itens": part, "total": total, "categorias": cats})


def r_integration_consumables(h, query):
    """Os consumíveis (o que se gasta e se compra de novo: sabão em pó, filtro de café), para o EconomIA pôr
    na Reposição. Só com Usar consumíveis ligado; fora do patrimônio, sem valor."""
    with store.STORE.lock:
        room = store.STORE.consumables_room() if enabled.consumables_enabled() else None
        items = [it for it in store.STORE.data["items"] if room and it.get("room") == room["id"] and it.get("id") and not it.get("archived")]
        items.sort(key=lambda it: (it.get("name") or "").lower())
        # Também pelos outros nomes dele (o que o Juntar pôs nele e os de antes), menos os que outro usa hoje
        used_items = {text.fold(i.get("name") or "") for i in items}
        also = {it["id"]: [n for n in map(text.without_ids, clean.other_names(it)) if n and text.fold(n) not in used_items] for it in items}
        # Sem quantidade (um consumível não tem mais); a duração estimada, em dias (0: sem), para o A cada do EconomIA
        out = [{"id": it["id"], "nome": text.without_ids(it.get("name"))[:NAME], "categoria": store.STORE.cat_of(it),
                "duracao_dias": clean.clean_dur(it.get("dur")), "duracao": dates.dur_text(it.get("dur")), "dura_ate": dates.dur_until(it), "para_que_serve": " ".join(text.without_ids(it.get("details")).split())[:240],
                **({"validade": dates.validity_of(it)} if dates.validity_of(it) else {}),
                **({"tambem": [n[:NAME] for n in also[it["id"]]]} if also[it["id"]] else {}),
                **({"comodo": enabled.used_in(it)[0]["name"], "comodos": [r["name"] for r in enabled.used_in(it)]} if enabled.used_in(it) else {}),
                **({"foto": True} if thumbnail_cover(it) else {})} for it in items]  # O cômodo onde se usa; Tem foto
        # O Amei e o Odiei, também dos arquivados (o EconomIA mostra na lista de compras e compara o preço)
        with_ = [it for it in store.STORE.data["items"] if room and it.get("room") == room["id"] and it.get("id") and clean.clean_taste(it.get("gosto"))]
        with_.sort(key=lambda it: (bool(it.get("archived")), (it.get("name") or "").lower()))
        tastes = [{"nome": text.without_ids(it.get("name"))[:NAME], "categoria": store.STORE.cat_of(it), "gosto": it["gosto"]["v"],
                   **({"porque": it["gosto"]["por"]} if it["gosto"].get("por") else {}), **({"arquivado": True} if it.get("archived") else {})} for it in with_]
        # e as marcas e os produtos odiados (o EconomIA nunca sugere uma oferta com eles)
        disliked = [{"tipo": o["tipo"], "nome": o["nome"], **({"porque": o["por"]} if o.get("por") else {})}
                   for o in store.STORE.disliked()] if enabled.consumables_enabled() else []
        # E as marcas e os produtos amados de fora do inventário (marcados no Escolher a marca do EconomIA)
        loved = [{"tipo": o["tipo"], "nome": o["nome"], **({"porque": o["por"]} if o.get("por") else {})}
                  for o in store.STORE.loved()] if enabled.consumables_enabled() else []
    # desligado, nada para os outros apps (nem os gostos)
    part, total = _part(out, query, CONSUMABLES_PART)
    h.send_json({"versao": settings.VERSION, "ligado": enabled.consumables_enabled(), "consumiveis": part, "total": total,
                 **({"gostos": tastes, "odiados": disliked, "amados": loved} if enabled.consumables_enabled() else {})})


def r_integration_tastes(h, query):
    """POST {nome, tipo?, gosto: amei | odiei | "", porque?, at?, by?} → {versao, nome, tipo, gosto, antes, mudou}: o Escolher a marca do
    EconomIA. O consumível com esse nome recebe o Amei ou o Odiei; senão, a marca ou o produto entra nos amados ou nos odiados
    (Store.gosto_de_fora). Só com Usar consumíveis ligado (409)."""
    body = h.read_body() or {}
    if not enabled.consumables_enabled():
        raise settings.ApiError(409, "Ligue Usar consumíveis no InventarIA.")
    with store.STORE.lock:
        out = store.STORE.outside_taste(body, "EconomIA")
    h.send_json(dict(out, versao=settings.VERSION))


def thumbnail_cover(it):
    """O arquivo da miniatura da capa (a primeira foto, a da linha) de um item, em thumbs/ ou, sem ela, a foto; só JPEG.
    None sem foto."""
    f = ((it or {}).get("photos") or [None])[0]
    if not (isinstance(f, str) and settings.SAFE_FILE.fullmatch(f) and f.lower().endswith((".jpg", ".jpeg"))):
        return None
    return next((p for p in (os.path.join(settings.THUMBS_DIR, f), os.path.join(settings.PHOTOS_DIR, f)) if os.path.isfile(p)), None)


def r_integration_consumable_photo(h, iid, query):
    """A miniatura da capa de um consumível (o
    `foto: true` da lista), para a linha da Reposição. O EconomIA pede com a chave, guarda e mostra pela rota dele: o navegador
    nunca chega aqui. Só leitura; só com Usar consumíveis ligado; sem foto (ou outro item), 404."""
    with store.STORE.lock:
        room = store.STORE.consumables_room() if enabled.consumables_enabled() else None
        it = next((i for i in store.STORE.data["items"] if room and i.get("room") == room["id"] and i.get("id") == iid), None)
        p = thumbnail_cover(it)
    if not p:
        raise settings.ApiError(404, "Consumível sem foto.")
    h.send_file(p, ctype="image/jpeg", cache="private, max-age=3600")


def r_ean(h, code_id, query):
    """o produto de um código de barras lido no Novo consumível: {ean, nome, categoria, foto}, vazios sem ele. A
     mesma procura do r_integration_ean; a foto, pelo /api/nfce/foto."""
    ean = nfce.valid_ean(code_id)
    if not ean:
        raise settings.ApiError(400, "Este número não é um código de barras. Confira os dígitos.")
    info = barcodes.fetch_ean_cached(ean, settings.EAN_CACHE_FILE, si5_fn=image_search.si5_query if image_search.si5_key() else None) or {}
    h.send_json({"ean": ean, "nome": info.get("nome") or "", "categoria": info.get("categoria") or "", "foto": bool(barcodes.ean_photo(ean, settings.EAN_CACHE_FILE))})


def r_integration_ean(h, code_id, query):
    """Consulta um código de barras (EAN/GTIN) aproveitando o cache local do InventarIA, as bases Open Facts
    (Food, Beauty, Products, Pet Food) e a chave da SI5 Global configurada aqui. Usado pelo EconomIA."""
    ean = nfce.valid_ean(code_id)
    if not ean:
        raise settings.ApiError(400, "Código de barras inválido.")
    info = barcodes.fetch_ean_cached(ean, settings.EAN_CACHE_FILE, si5_fn=image_search.si5_query if image_search.si5_key() else None)
    if isinstance(info, dict) and info.get("nome"):
        h.send_json({
            "ok": True,
            "versao": settings.VERSION,
            "ean": ean,
            "nome": info["nome"],
            "marca": info.get("marca") or "",
            "quantidade": info.get("quantidade") or "",
            "categoria": info.get("categoria") or "",
            "fonte": info.get("fonte") or "InventarIA",
        })
        return
    h.send_json({"ok": False, "versao": settings.VERSION, "ean": ean})


def r_integration_bought(h, query):
    """O Comprei hoje do EconomIA num item que é um consumível daqui, pelo nome: o Dura até volta a contar de hoje e, se a pessoa disse por
    quanto tempo vai ter, a Duração estimada muda. Só com Usar consumíveis ligado. em: o dia da compra que chegou depois; conta dele, e a
    anotada aqui depois desse dia vale mais."""
    body = h.read_body() or {}
    it, at = economia._consumable_by_name(body.get("nome")), economia._notice_day(body)
    mud = {"_comprado": True, **({"_em": at, "_compra": at} if at else {})}
    if body.get("dias") is not None:
        days = clean.clean_dur(body.get("dias"))
        if not days:
            raise settings.ApiError(400, "dias vale de 1 a 3650.")
        mud["dur"] = days
    elif not clean.clean_dur(it.get("dur")) and not dates.validity_of(it):  # Com a validade, o Comprei tira a da embalagem antiga
        raise settings.ApiError(400, "Este consumível não tem Duração estimada: mande dias.")
    new_item = it
    if not (at and clean.clean_dur(it.get("dur")) and str(it.get("durAt") or "")[:10] > at):
        before, day = {k: it.get(k) or "" for k in economia.OF_PURCHASE}, at or dates.now_iso()[:10]
        already = economia._economia_purchases().get(it["id"])
        if already and already["dia"] == day and already["dela"] == [before["dur"], before["durAt"]]:  # a mesma compra: o EconomIA avisa de novo com a duração escolhida
            before = already["antes"]
        new_item = store.STORE.update_item(it["id"], mud, "EconomIA")
        economia._store_purchase(new_item["id"], {"dia": day, "antes": before, "dela": [new_item.get("dur") or "", new_item.get("durAt") or ""]})
    h.send_json({"versao": settings.VERSION, "id": new_item["id"], "nome": new_item.get("name"), "duracao_dias": clean.clean_dur(new_item.get("dur")), "duracao": dates.dur_text(new_item.get("dur")), "dura_ate": dates.dur_until(new_item)})


def r_integration_undo(h, query):
    """A compra de hoje desfeita no EconomIA: {nome, dura_ate} → {ok, dura_ate ou aviso}. Quando ela foi a última mudança, tudo volta como
    era um instante antes, com a validade e o lote da embalagem antiga; senão, só o Dura até do que conta de hoje, ou nada muda e o aviso
    diz por quê. dura_ate vazio: o consumível não tinha duração. em: o dia dela, se o aviso chegou depois. se_chegou: o EconomIA não sabe
    se a compra chegou aqui; sem ela, nada muda."""
    body = h.read_body() or {}
    until, day = body.get("dura_ate"), economia._notice_day(body) or dates.now_iso()[:10]
    if until != "" and not dates.dur_since(1, until):
        raise settings.ApiError(400, "dura_ate é uma data, como 2026-12-25.")
    with store.STORE.lock:
        it = economia._consumable_by_name(body.get("nome"))
        purchase = economia._economia_purchases().get(it["id"]) or {}
        was = {k: purchase["antes"].get(k) or "" for k in economia.OF_PURCHASE} if purchase.get("dia") == day else {}
        back = dict(was) if was and purchase["dela"] == [it.get("dur") or "", it.get("durAt") or ""] else {}
        if back and until == dates.dur_until(it) != dates.dur_until(back):  # outra compra do mesmo dia, que fica
            back = {k: it.get(k) or "" for k in economia.OF_PURCHASE}
        if not back and (was or body.get("se_chegou") is not True) and dates.dur_since(it.get("dur"), until) and str(it.get("durAt") or "")[:10] == day:  # mudou depois da compra: só a data
            back = {**was, "dur": it["dur"], "durAt": dates.dur_since(it["dur"], until)}
        from_today = bool(back)
        if from_today:
            economia._store_purchase(it["id"])
            if it.get("validade") or it.get("lote"):  # a da embalagem nova, já lida, fica
                back = {k: v for k, v in back.items() if k in ("dur", "durAt")}
            it, = store.STORE.update_items([{"id": it["id"], **back}], "EconomIA")
    h.send_json({"versao": settings.VERSION, "ok": from_today, **({"dura_ate": dates.dur_until(it)} if from_today else {"aviso": "A duração não conta desse dia: ficou como estava." if day < dates.now_iso()[:10] else "A duração não conta de hoje: ficou como estava."})})
