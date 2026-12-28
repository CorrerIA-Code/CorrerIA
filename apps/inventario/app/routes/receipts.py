"""Rotas: a nota fiscal."""
import contextlib
import os
import re
import time

from shared import nfce
from services import separada
from ai import requests, usage
from data import clean, store
from helpers import text
from integrations import apps as integrations_apps, correria_browser, economia, gerencia, image_search, web_pages
from routes import items
from services import enabled, news, receipts as services_receipts, warranty
import settings
from integrations import codigo_barras


def r_nfce_estado(h, query):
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
            try:
                vivo = correria_browser.correria_chrome_chamar("GET", "/api/central/chrome/estado", timeout=5)
                chrome_st.update({
                    "disponivel": bool(vivo.get("disponivel", chrome_st["disponivel"])),
                    "ligado": bool(vivo.get("ligado", chrome_st["ligado"])),
                    "pronto": bool(vivo.get("pronto")),
                    "tela": str(vivo.get("tela") or chrome_st["tela"]),
                })
            except settings.ApiError:
                pass
    with store.STORE.lock:
        comodos = [{"id": r["id"], "name": r["name"]} for r in store.STORE.data["rooms"] if not r.get("kind")]
    h.send_json({
        "chrome": chrome_st,
        "gerencia": gerencia._gerencia_opcoes(),
        "pendentes": services_receipts._nfce_pendentes(),
        "correria_ligado": integrations_apps.correria_enabled(),
        "itens_on": enabled.itens_enabled(),
        "cons_on": enabled.consumiveis_enabled(),
        "ia_on": requests.ai_enabled(),
        "separa": gerencia.separada_on() and gerencia.gerencia_separa() is True,  # O gasto dividido nas categorias do GerencIA
        "lista_on": economia.economia_nota_on(),  # Depois do Adicionar, os itens da lista de compras que estão na nota
        "comodos": comodos,
    })


def r_nfce_ligar(h, query):
    h.read_body()
    h.send_json(correria_browser.correria_chrome_chamar("POST", "/api/central/chrome/ligar", {}, timeout=25))


def r_nfce_tela(h, query):
    body = h.read_body() or {}
    h.send_json(correria_browser.correria_chrome_chamar("POST", "/api/central/chrome/tela", {"largura": body.get("largura"), "altura": body.get("altura")}, timeout=10))


def r_nfce_dispensar(h, query):
    """Tira a nota das Pendentes de lançamento; Com dispensada false, põe de volta (o Desfazer)."""
    body = h.read_body() or {}
    ch = re.sub(r"\D", "", str(body.get("chave") or ""))
    if len(ch) != 44:
        raise settings.ApiError(400, "Chave inválida.")
    services_receipts._nfce_cache_atualizar(ch, {"dispensada": body.get("dispensada") is not False})
    h.send_json({"ok": True, "pendentes": services_receipts._nfce_pendentes()})


def r_nfce_abrir(h, query):
    body = h.read_body() or {}
    try:
        alvo = nfce.normalizar_destino(body.get("url") or body.get("chave"))
    except ValueError as e:
        raise settings.ApiError(400, str(e)) from None
    salva = services_receipts._nfce_cache_ler(alvo["chave"]) if alvo.get("chave") else None
    if salva is not None:
        nfce.marcar_ignorados(salva.get("itens"), nfce.regras_ignorar(store.STORE.settings.get("nfce_ignorar")))
        h.send_json({"em_cache": True, "nota": salva, "chave": alvo["chave"], "modelo": salva.get("modelo") or alvo["modelo"], "url": alvo["url"]})
        return
    r = correria_browser.correria_chrome_chamar("POST", "/api/central/chrome/abrir", {"url": alvo["url"]}, timeout=25)
    h.send_json({**r, "chave": alvo["chave"], "modelo": alvo["modelo"], "url": alvo["url"]})


def r_nfce_restaurar(h, query):
    try:
        r = correria_browser.correria_chrome_chamar("POST", "/api/central/chrome/restaurar", {}, timeout=8)
    except settings.ApiError:
        r = {"ok": True}
    h.send_json(r)


def r_nfce_ler(h, query):
    body = h.read_body() or {}
    conteudo = body.get("conteudo")
    url_pref = str(body.get("url") or "").strip()
    if isinstance(conteudo, str) and conteudo.strip():
        try:
            nota = nfce.parse_conteudo(conteudo, url=url_pref)
        except ValueError as e:
            if e.__cause__:  # o que o leitor de XML disse, em inglês: só no Registro
                settings.log.info("nota fiscal: %s (%s)", e, e.__cause__)
            raise settings.ApiError(400, str(e)) from None
    else:
        lido = correria_browser.correria_chrome_chamar("POST", "/api/central/chrome/ler", {"url": url_pref}, timeout=20)
        try:
            nota = nfce.parse_conteudo(lido.get("html") or "", url=lido.get("url") or url_pref)
        except ValueError as e:
            raise settings.ApiError(400, str(e)) from None
    tirei = text.frase_tirei([x for it in nota["itens"] for x in it.pop("tirei", [])], ["do nome"])
    nota["ean_achados"] = codigo_barras.aplicar_cache_ean(nota["itens"], settings.EAN_CACHE_FILE)
    marcas = services_receipts._nfce_cache_gravar(nota)
    nfce.marcar_ignorados(nota["itens"], nfce.regras_ignorar(store.STORE.settings.get("nfce_ignorar")))  # Depois de guardar
    nota.update(marcas)
    h.send_json(items.com_tirei({"nota": nota, "pendentes": services_receipts._nfce_pendentes()}, tirei))


def r_nfce_identificar(h, query):
    """Completa nomes abreviados de cupom fiscal usando código de barras (SI5 Global + Open Facts) e, nos restantes, a IA."""
    body = h.read_body() or {}
    itens_in = body.get("itens")
    if not isinstance(itens_in, list) or not itens_in:
        raise settings.ApiError(400, "Nenhum item para identificar.")
    itens = [dict(x) for x in itens_in[:100] if isinstance(x, dict)]
    ean_achados = codigo_barras.enriquecer_por_ean(itens, settings.EAN_CACHE_FILE, si5_fn=image_search.si5_consultar if image_search.si5_chave() else None)
    pendentes = [(i, it) for i, it in enumerate(itens) if not it.get("ean_achado") and str(it.get("nome_original") or it.get("nome") or "").strip()]
    ia_achados = 0
    if pendentes and requests.ai_enabled():
        linhas = "\n".join(f"{i}: {str(it.get('nome_original') or it.get('nome'))[:120]}" for i, it in pendentes[:60])
        cats_cons = ", ".join(c["id"] for c in store.STORE.cons_cats())
        cats_casa = ", ".join(c["id"] for c in store.STORE.cats())
        prompt = (
            "Você recebe linhas abreviadas de uma nota ou cupom fiscal brasileiro (NF-e ou NFC-e). "
            "Para cada índice, devolva o nome completo e legível do produto em português do Brasil (sem abreviações como FGO, BOV, BISC.RECH, REFRIG, CONJ.POTES, VD), "
            "diga se é 'consumivel' (alimento, bebida, limpeza, higiene, farmácia, pet, descartável) ou 'item' (objeto durável da casa como jarra, pote, pano de prato, utensílio, ferramenta, eletrônico), "
            f"e escolha a melhor categoria (para consumivel use uma de: {cats_cons}; para item use uma de: {cats_casa}).\n"
            'Responda APENAS com JSON no formato: {"itens":[{"i":0,"nome":"...","destino":"consumivel","cat":"c-despensa"}]}\n\n'
            f"Linhas do cupom:\n{linhas}"
        )
        entity = requests.chat_entity()
        with usage.AiCall("cupom", "ai_task.simulado" if requests.simulado(entity) else entity, prompt) as call:
            if requests.simulado(entity):
                parsed = {"itens": [{"i": i, "nome": nfce.limpar_nome(it.get("nome_original") or it.get("nome")), "destino": it.get("destino") or "consumivel", "cat": "c-despensa"} for i, it in pendentes]}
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
            if not (0 <= idx < len(itens)):
                continue
            novo_nome = text.sem_ids(" ".join(str(row.get("nome") or "").split()))[:140]
            if novo_nome:
                itens[idx]["nome"] = novo_nome
                itens[idx]["ia_achado"] = True
                ia_achados += 1
            dest = row.get("destino")
            if dest in ("consumivel", "item"):
                itens[idx]["destino"] = dest
            cat = str(row.get("cat") or "").strip()
            if (itens[idx].get("destino") == "item" and cat in valid_i) or (itens[idx].get("destino") != "item" and cat in valid_c):
                itens[idx]["cat"] = cat
    chave_n = re.sub(r"\D", "", str(body.get("chave") or ""))
    if len(chave_n) == 44:
        services_receipts._nfce_cache_mesclar_itens(chave_n, body.get("indices"), itens)
    nfce.marcar_ignorados(itens, nfce.regras_ignorar(store.STORE.settings.get("nfce_ignorar")))  # Com o nome completo e o NCM
    h.send_json({"itens": itens, "ean_achados": ean_achados, "ia_achados": ia_achados})


def r_nfce_foto(h, query):
    """A foto do produto achado pelo código de barras,
    baixada pelo servidor (o endereço vem da base local, nunca da tela) e guardada no tmp por um dia."""
    ean = nfce.ean_valido((query.get("ean") or [""])[0])
    url = codigo_barras.foto_do_ean(ean, settings.EAN_CACHE_FILE)
    if not url:
        raise settings.ApiError(404, "Este produto não tem foto.")
    arq = os.path.join(settings.TMP_DIR, f"ean-{ean}.img")
    try:
        fresca = time.time() - os.path.getmtime(arq) < 86400
    except OSError:
        fresca = False
    if not fresca:
        try:
            _, kind, _, body = web_pages.fetch_image(url)
        except web_pages.WebError as e:
            raise settings.ApiError(404, f"Não consegui baixar a foto ({e}).") from None
        with open(arq + ".tmp", "wb") as f:
            f.write(body)
        os.replace(arq + ".tmp", arq)
    with open(arq, "rb") as f:
        body = f.read()
    kind = web_pages.image_kind(body)
    if not kind:
        raise settings.ApiError(404, "Este produto não tem foto.")
    h.send_bytes(200, body, web_pages.WEB_KINDS[kind][1], {"Cache-Control": "private, max-age=86400"})


def r_nfce_separar(h, query):
    """IN-V01: a categoria do GerencIA de cada produto da nota, na ordem dela: {cats}. Só lê."""
    body = h.read_body() or {}
    itens, cats = body.get("itens"), body.get("categorias")
    if not isinstance(itens, list) or not isinstance(cats, list) or len(itens) > 500 or not all(isinstance(x, dict) for x in itens):
        raise settings.ApiError(400, "Pedido inválido.")
    h.send_json({"cats": separada.sugerir(itens, cats[:200], str(body.get("base") or "")[:80], services_receipts.nota_categorias())})


def r_nfce_gasto_desfazer(h, query):
    """IN-V01: o Desfazer do gasto que acabou de ir: a compra inteira sai do GerencIA, e a nota volta a esperar o gasto."""
    body = h.read_body() or {}
    chave, compra = body.get("chave"), str(body.get("compra") or "")
    if not correria_browser.COMPRA_ID.fullmatch(compra):
        raise settings.ApiError(400, "Pedido inválido.")
    with services_receipts._GASTO_TRAVA:
        info = gerencia.gerencia_recebe()
        if not info:
            raise settings.ApiError(409, settings.GERENCIA_NAO_COMPARTILHA)
        gerencia.gerencia_mandar(info, economia.GERENCIA_DESFAZER, {"id": "compra:" + compra}, "O GerencIA não respondeu a tempo. Toque em Desfazer de novo.")
        falta = ((services_receipts._nfce_cache_ler(chave) or {}).get("lancado_gerencia") or {}).get("compra") == compra
        if falta:
            services_receipts._nfce_cache_atualizar(chave, {"lancado_gerencia": None, "falta_gasto": True, "gasto_duvida": False, "dispensada": False})
    h.send_json({"ok": True, "falta": falta, "pendentes": services_receipts._nfce_pendentes()})


def r_nfce_gasto(h, query):
    """Só o gasto de uma nota que já entrou aqui (na hora de salvar, o GerencIA não aceitou). Um de cada vez (dois
    celulares no mesmo instante lançavam duas vezes)."""
    body = h.read_body() or {}
    with services_receipts._GASTO_TRAVA:
        nota, ger = services_receipts._nfce_cache_ler(body.get("chave")), body.get("gerencia")
        if not nota:
            raise settings.ApiError(404, "Esta nota não está mais guardada. Leia de novo.")
        if not nota.get("falta_gasto"):
            raise settings.ApiError(409, "O gasto desta nota já foi lançado.")
        if not isinstance(ger, dict):
            raise settings.ApiError(400, "Informe o gasto da nota.")
        services_receipts._nfce_cache_atualizar(body.get("chave"), {"gasto_duvida": True})  # Até a resposta; o app pode parar no meio
        r = services_receipts._nfce_lancar_gasto(ger, str(nota.get("emitente") or ""), str(nota.get("data") or ""), str(nota.get("modelo") or ""),
                               re.sub(r"\D", "", str(body.get("chave"))), nota.get("gasto_duvida") is True)
    h.send_json({"ok": True, "pendentes": services_receipts._nfce_pendentes(), **r})


def r_nfce_lista(h, query):
    """A lista de compras do EconomIA e a nota
    lida aqui. acao ver: {certos: [{produto, linhas}], duvidas: [{linha, opcoes}]}, só lê; comprei: marca lá, com o preço, a loja e o dia
    da nota, e devolve o id do Desfazer; desfazer: volta. Vão só o nome, a quantidade e o valor de cada linha, a loja, o dia e o total."""
    body = h.read_body() or {}
    acao, itens = body.get("acao"), [x for x in (body.get("itens") if isinstance(body.get("itens"), list) else []) if isinstance(x, dict)][:200]
    texto = lambda v, n: " ".join(str(v or "").split())[:n]  # noqa: E731
    if acao not in ("ver", "comprei", "desfazer"):
        raise settings.ApiError(400, "acao vale ver, comprei ou desfazer.")
    if not economia.economia_nota_on():
        raise settings.ApiError(409, economia.ECONOMIA_NAO_COMPARTILHA)
    dia = clean.anexo_dia(str(body.get("data") or "").strip()[:10])
    if acao == "ver":
        r = economia.economia_pedir("POST", body={"acao": "nota_ver", "data": dia, "itens": [
            {"nome": texto(x.get("nome"), 200), "original": texto(x.get("nome_original"), 200), "un": texto(x.get("un"), 10)} for x in itens]}, prazo=settings.NOTA_PRAZO)
        lista = lambda v: v if isinstance(v, list) else []  # noqa: E731
        linha = lambda n: isinstance(n, int) and not isinstance(n, bool) and 0 <= n < len(itens)  # noqa: E731
        certos = [{"produto": texto(x.get("produto"), 120), "linhas": [n for n in lista(x.get("linhas")) if linha(n)]} for x in lista(r.get("certos")) if isinstance(x, dict)]
        duvidas = [{"linha": x["linha"], "opcoes": [texto(o, 120) for o in lista(x.get("opcoes"))[:4] if texto(o, 120)]}
                   for x in lista(r.get("duvidas")) if isinstance(x, dict) and linha(x.get("linha"))]
        h.send_json({"certos": [x for x in certos if x["produto"] and x["linhas"]], "duvidas": [x for x in duvidas if x["opcoes"]]})
        return
    if acao == "comprei":
        r = economia.economia_pedir("POST", body={"acao": "nota_comprei", "data": dia, "loja": texto(body.get("loja"), 80), "total": body.get("total"),
                                         "itens": [{"produto": texto(x.get("produto"), 120), "valor": x.get("valor"), "qtd": x.get("qtd")} for x in itens]}, prazo=settings.NOTA_PRAZO)
    else:
        r = economia.economia_pedir("POST", body={"acao": "nota_desfazer", "id": texto(body.get("id"), 40)}, prazo=settings.NOTA_PRAZO)
    with economia._LISTA_LOCK:
        economia._lista.clear()  # o carrinho dos consumíveis pergunta de novo
    marcados = r.get("marcados") if isinstance(r.get("marcados"), list) else []
    h.send_json({"ok": True, "marcados": len(marcados), "id": texto(r.get("id"), 40)})


def r_nfce_salvar(h, query):
    """Cadastra os itens conferidos do cupom fiscal direto no InventarIA (Consumíveis e/ou Cômodo escolhido)."""
    body = h.read_body() or {}
    itens_in = body.get("itens")
    if not isinstance(itens_in, list) or not itens_in:
        raise settings.ApiError(400, "Escolha pelo menos um item para adicionar.")
    room_id = str(body.get("room") or "").strip()
    emitente = " ".join(str(body.get("emitente") or "").split())[:80]
    data_n = " ".join(str(body.get("data") or "").split())[:20]
    origem = " · ".join(x for x in (emitente, data_n) if x)

    cons_room = store.STORE.create_room({"kind": "consumiveis"}) if enabled.consumiveis_enabled() else None
    valid_c = {c["id"] for c in store.STORE.cons_cats()}
    valid_i = {c["id"] for c in store.STORE.cats()}
    bodies, n_cons, n_itens, renovar = [], 0, 0, []
    ger = body.get("gerencia")
    gasto = isinstance(ger, dict) and bool(ger.get("ativo"))
    # IN-P01: o gasto no crédito de um cartão com garantia estendida: os itens da casa já guardam em qual foi, e o dia
    no_cartao = {"id": ger["conta"], "em": min(clean.anexo_dia(data_n[:10]), news.news_today().isoformat())} if gasto and ger.get("cartao") and warranty.cartao_on() \
        and any(c["id"] == ger.get("conta") for c in gerencia.gerencia_cartoes() or []) else None

    for raw in itens_in[:120]:
        if not isinstance(raw, dict):
            continue
        nome = " ".join(str(raw.get("nome") or "").split())[:200]
        if not nome:
            continue
        dest = "item" if raw.get("destino") == "item" else "consumivel"
        # O consumível que a casa já tem é renovado (o Comprei: o Dura até conta de hoje) em vez de criar outro com o mesmo nome; se ele saiu nesse
        # meio tempo, entra como novo
        tem = store.STORE.item(raw.get("renovar")) if dest == "consumivel" and isinstance(raw.get("renovar"), str) else None
        if tem and store.STORE.is_cons(tem["room"]):
            renovar.append((tem["id"], clean.clean_dur(raw.get("dur")) if not clean.clean_dur(tem.get("dur")) else 0))
            continue
        un = " ".join(str(raw.get("un") or "UN").split()).upper()[:10] or "UN"
        try:
            qtd = float(raw.get("qtd") or 1)
        except (TypeError, ValueError):
            qtd = 1.0
        if qtd <= 0:
            qtd = 1.0
        try:
            val = round(float(raw.get("valor") or 0), 2)
        except (TypeError, ValueError):
            val = 0.0
        q_txt = str(int(qtd)) if qtd == int(qtd) else f"{qtd:.3f}".rstrip("0").rstrip(".").replace(".", ",")
        ean = nfce.ean_valido(raw.get("ean"))
        if dest == "consumivel":
            if not cons_room:
                raise settings.ApiError(409, "Ligue Usar consumíveis em Mais › Configurações › Opções.")
            det_parts = [f"{q_txt} {un}" if (q_txt != "1" or un != "UN") else ""]
            if val > 0:
                det_parts.append("R$ " + f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
            if ean:
                det_parts.append(f"EAN {ean}")
            if origem:
                det_parts.append(origem)
            cat = str(raw.get("cat") or "").strip()
            bodies.append({
                "room": cons_room["id"],
                "name": nome,
                "cat": cat if cat in valid_c else "c-outros",
                "details": " · ".join(x for x in det_parts if x)[:4000],
                **({"dur": clean.clean_dur(raw.get("dur"))} if clean.clean_dur(raw.get("dur")) else {}),  # O Quando repor
                **services_receipts._nfce_foto_do_item(raw),
            })
            n_cons += 1
        else:
            if not room_id:
                raise settings.ApiError(400, "Escolha o cômodo para adicionar os itens da casa.")
            det_parts = ["Nota fiscal"]
            if ean:
                det_parts.append(f"EAN {ean}")
            if origem:
                det_parts.append(origem)
            cat = str(raw.get("cat") or "").strip()
            entry = {
                "room": room_id,
                "name": nome,
                "qty": f"{q_txt} {un}" if un != "UN" else q_txt,
                "cat": cat if cat in valid_i else "outros",
                "details": " · ".join(det_parts)[:4000],
            }
            if val > 0:
                entry["value"] = val
            if no_cartao:
                entry["card"] = no_cartao
            entry.update(services_receipts._nfce_foto_do_item(raw))
            bodies.append(entry)
            n_itens += 1

    if not bodies and not renovar:
        raise settings.ApiError(400, "Nenhum item válido para adicionar.")
    tirei, criados, renovados = text.tirar_ids(bodies), [], {}
    chave_n = re.sub(r"\D", "", str(body.get("chave") or ""))
    linhas = [str(r.get("nome_original"))[:160] for r in itens_in[:120] if isinstance(r, dict) and r.get("nome_original")]
    # A nota já está nas Pendentes enquanto o gasto vai: o Lançar de outro celular espera por este
    with services_receipts._GASTO_TRAVA if gasto else contextlib.nullcontext():
        with settings._NFCE_SALVANDO:
            # A mesma nota aberta em dois celulares entrava duas vezes, com o gasto. ja: quando ela tinha entrado, na tela de quem salva
            foi = (services_receipts._nfce_cache_ler(chave_n) or {}).get("lancado_inventario") or {}
            if isinstance(body.get("ja"), int) and foi.get("em", 0) > body["ja"] and set(foi.get("linhas") or []) & set(linhas):
                raise settings.ApiError(409, "Esta nota já entrou por outro aparelho. Abra a nota de novo para ver o que falta.")
            with store.STORE.lock:
                for i in range(0, len(bodies), 60):
                    criados.extend(store.STORE.create_items(bodies[i:i + 60], h.user()))
                for iid, dur in renovar:
                    if store.STORE.item(iid):
                        renovados[iid] = store.STORE.update_item(iid, {"_comprado": True, "_compra": data_n[:10], **({"dur": dur} if dur else {})}, h.user())
                rev = store.STORE.data["rev"]
                rooms = list(store.STORE.data["rooms"])
            services_receipts._nfce_cache_marcar_inventario(chave_n, n_cons, n_itens, linhas, gasto)
        extra = services_receipts._nfce_lancar_gasto(ger, emitente, data_n, str(body.get("modelo") or ""), chave_n) if gasto else {}
    h.send_json(items.com_tirei({"ok": True, "consumiveis": n_cons, "itens": n_itens, "renovados": len(renovados), "items": criados, "mudados": list(renovados.values()),
                           "rooms": rooms, "rev": rev, "pendentes": services_receipts._nfce_pendentes(), **extra}, tirei), 201)
