"""Rotas: a nota fiscal."""
import contextlib
import os
import time

from shared import nfce
from services import split_receipt
from ai import requests_inventaria as requests, usage
from data import clean, store
from helpers import text_inventaria as text
from integrations import apps as integrations_apps, correria_browser, economia, gerencia, image_search, web_pages
from routes import items
from services import access, enabled, news, receipts as services_receipts, warranty
import settings
from integrations import barcodes


def r_nfce_state(h, query):
    info = correria_browser.correria_chrome_info()
    chrome_st = {"disponivel": False, "ligado": False, "pronto": False, "tela": ""}
    if info:
        chrome_st = {
            "disponivel": bool(info.get("disponivel")),
            "ligado": bool(info.get("ligado")),
            "pronto": False,
            "tela": str(info.get("tela") or ""),
        }
        if chrome_st["disponivel"] and chrome_st["ligado"]:
            with contextlib.suppress(settings.ApiError):
                alive = correria_browser.correria_chrome_call("GET", "/api/central/chrome/estado", timeout=5)
                chrome_st.update({
                    "disponivel": bool(alive.get("disponivel", chrome_st["disponivel"])),
                    "ligado": bool(alive.get("ligado", chrome_st["ligado"])),
                    "pronto": bool(alive.get("pronto")),
                    "tela": str(alive.get("tela") or chrome_st["tela"]),
                })
    with store.STORE.lock:
        rooms = [{"id": r["id"], "name": r["name"]} for r in store.STORE.data["rooms"] if not r.get("kind")]
    money = access.opens_gerencia(h.headers.get("X-Remote-User-Id"))
    h.send_json({
        "chrome": chrome_st,
        "gerencia": gerencia._gerencia_options() if money else {"ligado": False, "contas": [], "categorias": []},
        "pendentes": services_receipts._nfce_pending(),
        "correria_ligado": integrations_apps.correria_enabled(),
        "itens_on": enabled.items_enabled(),
        "cons_on": enabled.consumables_enabled(),
        "ia_on": requests.ai_enabled(),
        "separa": money and gerencia.split_on() and gerencia.gerencia_splits() is True,  # O gasto dividido nas categorias do GerencIA
        "lista_on": economia.economia_invoice_on(),  # Depois do Adicionar, os itens da lista de compras que estão na nota
        "comodos": rooms,
    })


def r_nfce_enable(h, query):
    h.read_body()
    h.send_json(correria_browser.correria_chrome_call("POST", "/api/central/chrome/ligar", {}, timeout=25))


def r_nfce_screen(h, query):
    body = h.read_body() or {}
    h.send_json(correria_browser.correria_chrome_call("POST", "/api/central/chrome/tela", {"largura": body.get("largura"), "altura": body.get("altura")}, timeout=10))


def r_nfce_dismiss(h, query):
    """Tira a nota das Pendentes de lançamento; Com dispensada false, põe de volta (o Desfazer)."""
    body = h.read_body() or {}
    ch = nfce.access_key(body.get("chave"))
    if not ch:
        raise settings.ApiError(400, "Chave inválida.")
    services_receipts._nfce_cache_refresh(ch, {"dispensada": body.get("dispensada") is not False})
    h.send_json({"ok": True, "pendentes": services_receipts._nfce_pending()})


def r_nfce_open(h, query):
    body = h.read_body() or {}
    try:
        target = nfce.normalize_destination(body.get("url") or body.get("chave"))
    except ValueError as e:
        raise settings.ApiError(400, str(e)) from None
    saves = services_receipts._nfce_cache_read(target["chave"]) if target.get("chave") else None
    if saves is not None:
        nfce.mark_ignored(saves.get("itens"), nfce.ignore_rules(store.STORE.settings.get("nfce_ignorar")))
        h.send_json({"em_cache": True, "nota": saves, "chave": target["chave"], "modelo": saves.get("modelo") or target["modelo"], "url": target["url"]})
        return
    r = correria_browser.correria_chrome_call("POST", "/api/central/chrome/abrir", {"url": target["url"]}, timeout=25)
    h.send_json({**r, "chave": target["chave"], "modelo": target["modelo"], "url": target["url"]})


def r_nfce_restore(h, query):
    try:
        r = correria_browser.correria_chrome_call("POST", "/api/central/chrome/restaurar", {}, timeout=8)
    except settings.ApiError:
        r = {"ok": True}
    h.send_json(r)


def r_nfce_read(h, query):
    body = h.read_body() or {}
    content = body.get("conteudo")
    url_pref = str(body.get("url") or "").strip()
    if isinstance(content, str) and content.strip():
        try:
            note = nfce.parse_content(content, url=url_pref)
        except ValueError as e:
            if e.__cause__:  # o que o leitor de XML disse, em inglês: só no Registro
                settings.log.info("nota fiscal: %s (%s)", e, e.__cause__)
            raise settings.ApiError(400, str(e)) from None
    else:
        read_data = correria_browser.correria_chrome_call("POST", "/api/central/chrome/ler", {"url": url_pref}, timeout=20)
        try:
            note = nfce.parse_content(read_data.get("html") or "", url=read_data.get("url") or url_pref)
        except ValueError as e:
            raise settings.ApiError(400, str(e)) from None
    i_removed = text.removed_sentence([x for it in note["itens"] for x in it.pop("tirei", [])], ["do nome"])
    note["ean_achados"] = barcodes.apply_ean_cache(note["itens"], settings.EAN_CACHE_FILE)
    brands = services_receipts._nfce_cache_write(note)
    nfce.mark_ignored(note["itens"], nfce.ignore_rules(store.STORE.settings.get("nfce_ignorar")))  # Depois de guardar
    note.update(brands)
    h.send_json(items.with_removed({"nota": note, "pendentes": services_receipts._nfce_pending()}, i_removed))


AI_ROWS = 60  # quantas linhas da nota vão em cada pergunta à IA


def r_nfce_identify(h, query):
    """Completa nomes abreviados de cupom fiscal usando código de barras (SI5 Global + Open Facts) e, nos restantes, a IA."""
    body = h.read_body() or {}
    items_in = body.get("itens")
    if not isinstance(items_in, list) or not items_in:
        raise settings.ApiError(400, "Nenhum item para identificar.")
    entries = [dict(x) for x in items_in if isinstance(x, dict)]
    faltaram = []
    found_eans = barcodes.enrich_by_ean(entries, settings.EAN_CACHE_FILE, si5_fn=image_search.si5_query if image_search.si5_key() else None, faltaram=faltaram)
    pending_items = [(i, it) for i, it in enumerate(entries) if not it.get("ean_achado") and str(it.get("nome_original") or it.get("nome") or "").strip()]
    ai_found = 0
    for part in range(0, len(pending_items), AI_ROWS) if requests.ai_enabled() else ():
        chunk = pending_items[part:part + AI_ROWS]
        rows = "\n".join(f"{i}: {str(it.get('nome_original') or it.get('nome'))[:120]}" for i, it in chunk)
        cats_cons = ", ".join(c["id"] for c in store.STORE.cons_cats())
        home_cats = ", ".join(c["id"] for c in store.STORE.cats())
        prompt = (
            "Você recebe linhas abreviadas de uma nota ou cupom fiscal brasileiro (NF-e ou NFC-e). "
            "Para cada índice, devolva o nome completo e legível do produto em português do Brasil (sem abreviações como FGO, BOV, BISC.RECH, REFRIG, CONJ.POTES, VD), "
            "diga se é 'consumivel' (alimento, bebida, limpeza, higiene, farmácia, pet, descartável) ou 'item' (objeto durável da casa como jarra, pote, pano de prato, utensílio, ferramenta, eletrônico), "
            f"e escolha a melhor categoria (para consumivel use uma de: {cats_cons}; para item use uma de: {home_cats}).\n"
            'Responda APENAS com JSON no formato: {"itens":[{"i":0,"nome":"...","destino":"consumivel","cat":"c-despensa"}]}\n\n'
            f"Linhas do cupom:\n{rows}"
        )
        entity = requests.chat_entity()
        with usage.AiCall("cupom", "ai_task.simulado" if requests.mocked(entity) else entity, prompt) as call:
            if requests.mocked(entity):
                parsed = {"itens": [{"i": i, "nome": nfce.sanitize_name(it.get("nome_original") or it.get("nome")), "destino": it.get("destino") or "consumivel", "cat": "c-despensa"} for i, it in chunk]}
            else:
                res = requests.ai_call_text("InventarIA: identificar itens de cupom fiscal", prompt, entity, timeout=120)
                if not res:
                    call.result = "formato"
                    raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
                call.answer(res)
                parsed = requests.extract_json(res)
        valid_c = {c["id"] for c in store.STORE.cons_cats()}
        valid_i = {c["id"] for c in store.STORE.cats()}
        for row in (parsed.get("itens") if isinstance(parsed, dict) else []) or []:
            if not isinstance(row, dict) or not isinstance(row.get("i"), int):
                continue
            idx = row["i"]
            if not (0 <= idx < len(entries)):
                continue
            new_name = text.without_ids(" ".join(str(row.get("nome") or "").split()))[:140]
            if new_name:
                entries[idx]["nome"] = new_name
                entries[idx]["ia_achado"] = True
                ai_found += 1
            dest = row.get("destino")
            if dest in ("consumivel", "item"):
                entries[idx]["destino"] = dest
            cat = str(row.get("cat") or "").strip()
            if (entries[idx].get("destino") == "item" and cat in valid_i) or (entries[idx].get("destino") != "item" and cat in valid_c):
                entries[idx]["cat"] = cat
    key_n = nfce.access_key(body.get("chave"))
    if key_n:
        services_receipts._nfce_cache_blend_items(key_n, body.get("indices"), entries)
    nfce.mark_ignored(entries, nfce.ignore_rules(store.STORE.settings.get("nfce_ignorar")))  # Com o nome completo e o NCM
    h.send_json({"itens": entries, "ean_achados": found_eans, "ia_achados": ai_found, "ean_faltam": len(faltaram)})


def r_nfce_photo(h, query):
    """A foto do produto achado pelo código de barras,
    baixada pelo servidor (o endereço vem da base local, nunca da tela) e guardada no tmp por um dia."""
    ean = nfce.valid_ean((query.get("ean") or [""])[0])
    url = barcodes.ean_photo(ean, settings.EAN_CACHE_FILE)
    if not url:
        raise settings.ApiError(404, "Este produto não tem foto.")
    file = os.path.join(settings.TMP_DIR, f"ean-{ean}.img")
    try:
        recent = time.time() - os.path.getmtime(file) < 86400
    except OSError:
        recent = False
    if not recent:
        try:
            _, kind, _, body = web_pages.fetch_image(url)
        except web_pages.WebError as e:
            raise settings.ApiError(404, f"Não consegui baixar a foto ({e}).") from None
        with open(file + ".tmp", "wb") as f:
            f.write(body)
        os.replace(file + ".tmp", file)
    with open(file, "rb") as f:
        body = f.read()
    kind = web_pages.image_kind(body)
    if not kind:
        raise settings.ApiError(404, "Este produto não tem foto.")
    h.send_bytes(200, body, web_pages.WEB_KINDS[kind][1], {"Cache-Control": "private, max-age=86400"})


def r_nfce_separate(h, query):
    """a categoria do GerencIA de cada produto da nota, na ordem dela: {cats}. Só lê."""
    body = h.read_body() or {}
    entries, cats = body.get("itens"), body.get("categorias")
    if not isinstance(entries, list) or not isinstance(cats, list) or len(entries) > 500 or not all(isinstance(x, dict) for x in entries):
        raise settings.ApiError(400, "Pedido inválido.")
    h.send_json({"cats": split_receipt.suggest(entries, cats[:200], str(body.get("base") or "")[:80], services_receipts.invoice_categories())})


def r_nfce_expense_undo(h, query):
    """o Desfazer do gasto que acabou de ir: a compra inteira sai do GerencIA, e a nota volta a esperar o gasto."""
    body = h.read_body() or {}
    key, purchase = body.get("chave"), str(body.get("compra") or "")
    if not correria_browser.PURCHASE_ID.fullmatch(purchase):
        raise settings.ApiError(400, "Pedido inválido.")
    access.needs_gerencia(h.headers.get("X-Remote-User-Id"))
    with services_receipts.EXPENSE_LOCK:
        info = gerencia.gerencia_receives()
        if not info:
            raise settings.ApiError(409, settings.GERENCIA_NOT_SHARED)
        gerencia.gerencia_send(info, economia.GERENCIA_UNDO, {"id": "compra:" + purchase}, "O GerencIA não respondeu a tempo. Toque em Desfazer de novo.")
        missing = ((services_receipts._nfce_cache_read(key) or {}).get("lancado_gerencia") or {}).get("compra") == purchase
        if missing:
            services_receipts._nfce_cache_refresh(key, {"lancado_gerencia": None, "falta_gasto": True, "gasto_duvida": False, "dispensada": False})
    h.send_json({"ok": True, "falta": missing, "pendentes": services_receipts._nfce_pending()})


def r_nfce_expense(h, query):
    """Só o gasto de uma nota que já entrou aqui (na hora de salvar, o GerencIA não aceitou). Um de cada vez (dois
    celulares no mesmo instante lançavam duas vezes)."""
    body = h.read_body() or {}
    access.needs_gerencia(h.headers.get("X-Remote-User-Id"))
    with services_receipts.EXPENSE_LOCK:
        note, ger = services_receipts._nfce_cache_read(body.get("chave")), body.get("gerencia")
        if not note:
            raise settings.ApiError(404, "Esta nota não está mais guardada. Leia de novo.")
        if not note.get("falta_gasto"):
            raise settings.ApiError(409, "O gasto desta nota já foi lançado.")
        if not isinstance(ger, dict):
            raise settings.ApiError(400, "Informe o gasto da nota.")
        services_receipts._nfce_cache_refresh(body.get("chave"), {"gasto_duvida": True})  # Até a resposta; o app pode parar no meio
        r = services_receipts._nfce_post_expense(ger, str(note.get("emitente") or ""), str(note.get("data") or ""), str(note.get("modelo") or ""),
                               nfce.access_key(body.get("chave")), note.get("gasto_duvida") is True)
    h.send_json({"ok": True, "pendentes": services_receipts._nfce_pending(), **r})


def r_nfce_list(h, query):
    """A lista de compras do EconomIA e a nota lida aqui. acao ver: {certos: [{produto, linhas}], duvidas: [{linha, opcoes}]}, só lê;
    comprei: marca lá, com o preço, a loja e o dia da nota, e devolve o id do Desfazer; desfazer: volta. Vão só o nome, a quantidade e o
    valor de cada linha, a loja, o dia e o total."""
    body = h.read_body() or {}
    action, entries = body.get("acao"), [x for x in (body.get("itens") if isinstance(body.get("itens"), list) else []) if isinstance(x, dict)]
    message = lambda v, n: " ".join(str(v or "").split())[:n]  # noqa: E731
    if action not in ("ver", "comprei", "desfazer"):
        raise settings.ApiError(400, "acao vale ver, comprei ou desfazer.")
    if not economia.economia_invoice_on():
        raise settings.ApiError(409, economia.ECONOMIA_NOT_SHARED)
    day = clean.attachment_day(str(body.get("data") or "").strip()[:10])
    if action == "ver":
        r = economia.economia_request("POST", body={"acao": "nota_ver", "data": day, "itens": [
            {"nome": message(x.get("nome"), 200), "original": message(x.get("nome_original"), 200), "un": message(x.get("un"), 10)} for x in entries]}, due_date=settings.INVOICE_DEADLINE)
        item_list = lambda v: v if isinstance(v, list) else []  # noqa: E731
        row = lambda n: isinstance(n, int) and not isinstance(n, bool) and 0 <= n < len(entries)  # noqa: E731
        correct = [{"produto": message(x.get("produto"), 120), "linhas": [n for n in item_list(x.get("linhas")) if row(n)]} for x in item_list(r.get("certos")) if isinstance(x, dict)]
        doubts = [{"linha": x["linha"], "opcoes": [message(o, 120) for o in item_list(x.get("opcoes"))[:4] if message(o, 120)]}
                   for x in item_list(r.get("duvidas")) if isinstance(x, dict) and row(x.get("linha"))]
        h.send_json({"certos": [x for x in correct if x["produto"] and x["linhas"]], "duvidas": [x for x in doubts if x["opcoes"]]})
        return
    if action == "comprei":
        r = economia.economia_request("POST", body={"acao": "nota_comprei", "data": day, "loja": message(body.get("loja"), 80), "total": body.get("total"),
                                         "itens": [{"produto": message(x.get("produto"), 120), "valor": x.get("valor"), "qtd": x.get("qtd")} for x in entries]}, due_date=settings.INVOICE_DEADLINE)
    else:
        r = economia.economia_request("POST", body={"acao": "nota_desfazer", "id": message(body.get("id"), 40)}, due_date=settings.INVOICE_DEADLINE)
    with economia._LIST_LOCK:
        economia._item_list.clear()  # o carrinho dos consumíveis pergunta de novo
    marked_items = r.get("marcados") if isinstance(r.get("marcados"), list) else []
    h.send_json({"ok": True, "marcados": len(marked_items), "id": message(r.get("id"), 40)})


def r_nfce_save(h, query):
    """Cadastra os itens conferidos do cupom fiscal direto no InventarIA (Consumíveis e/ou Cômodo escolhido)."""
    body = h.read_body() or {}
    items_in = body.get("itens")
    if not isinstance(items_in, list) or not items_in:
        raise settings.ApiError(400, "Escolha pelo menos um item para adicionar.")
    room_id = str(body.get("room") or "").strip()
    emitter = " ".join(str(body.get("emitente") or "").split())[:80]
    data_n = " ".join(str(body.get("data") or "").split())[:20]
    origin = " · ".join(x for x in (emitter, data_n) if x)

    cons_room = store.STORE.create_room({"kind": "consumiveis"}) if enabled.consumables_enabled() else None
    valid_c = {c["id"] for c in store.STORE.cons_cats()}
    valid_i = {c["id"] for c in store.STORE.cats()}
    bodies, n_cons, n_items, renew = [], 0, 0, []
    ger = body.get("gerencia")
    expense = isinstance(ger, dict) and bool(ger.get("ativo"))
    if expense:
        access.needs_gerencia(h.headers.get("X-Remote-User-Id"))
    # o gasto no crédito de um cartão com garantia estendida: os itens da casa já guardam em qual foi, e o dia
    on_card = {"id": ger["conta"], "em": min(clean.attachment_day(data_n[:10]), news.news_today().isoformat())} if expense and ger.get("cartao") and warranty.card_on() \
        and any(c["id"] == ger.get("conta") for c in gerencia.gerencia_cards() or []) else None

    for raw in items_in:
        if not isinstance(raw, dict):
            continue
        name = " ".join(str(raw.get("nome") or "").split())[:200]
        if not name:
            continue
        dest = "item" if raw.get("destino") == "item" else "consumivel"
        # O consumível que a casa já tem é renovado (o Comprei: o Dura até conta de hoje) em vez de criar outro com o mesmo nome; se ele saiu nesse
        # meio tempo, entra como novo
        has = store.STORE.item(raw.get("renovar")) if dest == "consumivel" and isinstance(raw.get("renovar"), str) else None
        if has and store.STORE.is_cons(has["room"]):
            renew.append((has["id"], clean.clean_dur(raw.get("dur")) if not clean.clean_dur(has.get("dur")) else 0))
            continue
        unit = " ".join(str(raw.get("un") or "UN").split()).upper()[:10] or "UN"
        try:
            qty_count = float(raw.get("qtd") or 1)
        except (TypeError, ValueError):
            qty_count = 1.0
        if qty_count <= 0:
            qty_count = 1.0
        try:
            val = round(float(raw.get("valor") or 0), 2)
        except (TypeError, ValueError):
            val = 0.0
        q_txt = str(int(qty_count)) if qty_count == int(qty_count) else f"{qty_count:.3f}".rstrip("0").rstrip(".").replace(".", ",")
        ean = nfce.valid_ean(raw.get("ean"))
        if dest == "consumivel":
            if not cons_room:
                raise settings.ApiError(409, "Ligue Usar consumíveis em Mais › Configurações › Opções.")
            det_parts = [f"{q_txt} {unit}" if (q_txt != "1" or unit != "UN") else ""]
            if val > 0:
                det_parts.append("R$ " + f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
            if ean:
                det_parts.append(f"EAN {ean}")
            if origin:
                det_parts.append(origin)
            cat = str(raw.get("cat") or "").strip()
            bodies.append({
                "room": cons_room["id"],
                "name": name,
                "cat": cat if cat in valid_c else "c-outros",
                "details": " · ".join(x for x in det_parts if x)[:4000],
                **({"dur": clean.clean_dur(raw.get("dur"))} if clean.clean_dur(raw.get("dur")) else {}),  # O Quando repor
                **services_receipts._nfce_item_photo(raw),
            })
            n_cons += 1
        else:
            if not room_id:
                raise settings.ApiError(400, "Escolha o cômodo para adicionar os itens da casa.")
            det_parts = ["Nota fiscal"]
            if ean:
                det_parts.append(f"EAN {ean}")
            if origin:
                det_parts.append(origin)
            cat = str(raw.get("cat") or "").strip()
            entry = {
                "room": room_id,
                "name": name,
                "qty": f"{q_txt} {unit}" if unit != "UN" else q_txt,
                "cat": cat if cat in valid_i else "outros",
                "details": " · ".join(det_parts)[:4000],
            }
            if val > 0:
                entry["value"] = val
            if on_card:
                entry["card"] = on_card
            entry.update(services_receipts._nfce_item_photo(raw))
            bodies.append(entry)
            n_items += 1

    if not bodies and not renew:
        raise settings.ApiError(400, "Nenhum item válido para adicionar.")
    i_removed, created_list, renewed = text.remove_ids(bodies), [], {}
    key_n = nfce.access_key(body.get("chave"))
    rows = [str(r.get("nome_original"))[:160] for r in items_in if isinstance(r, dict) and r.get("nome_original")]
    # A nota já está nas Pendentes enquanto o gasto vai: o Lançar de outro celular espera por este
    with services_receipts.EXPENSE_LOCK if expense else contextlib.nullcontext():
        with settings.NFCE_SAVING:
            # A mesma nota pode estar aberta em dois celulares: não entra duas vezes. ja: quando ela tinha entrado, na tela de quem salva
            was_done = (services_receipts._nfce_cache_read(key_n) or {}).get("lancado_inventario") or {}
            if isinstance(body.get("ja"), int) and was_done.get("em", 0) > body["ja"] and set(was_done.get("linhas") or []) & set(rows):
                raise settings.ApiError(409, "Esta nota já entrou por outro aparelho. Abra a nota de novo para ver o que falta.")
            with store.STORE.lock:
                for i in range(0, len(bodies), 60):
                    created_list.extend(store.STORE.create_items(bodies[i:i + 60], h.user()))
                for iid, dur in renew:
                    if store.STORE.item(iid):
                        renewed[iid] = store.STORE.update_item(iid, {"_comprado": True, "_compra": data_n[:10], **({"dur": dur} if dur else {})}, h.user())
                rev = store.STORE.data["rev"]
                rooms = list(store.STORE.data["rooms"])
            services_receipts._nfce_cache_marcar_inventaria(key_n, n_cons, n_items, rows, expense)
        extra = services_receipts._nfce_post_expense(ger, emitter, data_n, str(body.get("modelo") or ""), key_n) if expense else {}
    h.send_json(items.with_removed({"ok": True, "consumiveis": n_cons, "itens": n_items, "renovados": len(renewed), "items": created_list, "mudados": list(renewed.values()),
                           "rooms": rooms, "rev": rev, "pendentes": services_receipts._nfce_pending(), **extra}, i_removed), 201)
