"""Rotas: o que os outros apps da casa pedem ao InventarIA."""
import os
import re

from ai import ferramentas
from services import juntar
from shared import nfce
from data import clean, files, store
from helpers import dates, text
from integrations import apps as integrations_apps, economia, image_search
from services import enabled
import settings
from integrations import codigo_barras
from assistant import values
from assistant import definitions


def r_ferramentas_lista(h, query):
    integrations_apps.correria_conferir()
    h.send_json({"versao": settings.VERSION, "instrucoes": definitions.instrucoes(), "ferramentas": definitions.lista(so_ligadas=True)})


def r_ferramentas_usar(h, query):
    """Uma ferramenta chamada pelo CorrerIA: {nome, argumentos, pessoa, cliente} → {texto}. As de gravar passam pelo Store
    (a rev sobe, a versão automática, a tela atualiza sozinha). 400: argumento inválido (a IA lê e tenta de novo)."""
    corpo = h.read_body()
    if store.STORE.ruim:  # A IA diz que os dados não abriram, e não que a casa está vazia
        raise settings.ApiError(503, settings.NAO_ABRIU_FORA)
    nome = str(corpo.get("nome") or "")
    cliente = " ".join(str(corpo.get("cliente") or "").split())[:40] or "CorrerIA"
    pessoa = corpo.get("pessoa") if isinstance(corpo.get("pessoa"), dict) else {}
    try:
        if nome != "agora":  # O Agora do CorrerIA pede a cada minuto: não conta como uso
            files.write_json_atomic(os.path.join(settings.DATA_DIR, "correria_uso.json"), {"app": cliente, "em": dates.now_iso(), "nome": nome[:40]})
    except OSError:
        pass
    try:
        texto = ferramentas.chamar(nome, corpo.get("argumentos"), pessoa, cliente, anexo=corpo.get("anexo"),
                                   anexos=corpo.get("anexos") if isinstance(corpo.get("anexos"), list) else None)
    except LookupError as e:
        raise settings.ApiError(404, str(e)) from None
    except values.ErroFerramenta as e:
        raise settings.ApiError(400, str(e)) from None
    if definitions.POR_NOME[nome]["grava"]:
        quem = " ".join(str(pessoa.get("nome") or "").split())[:40]
        settings.log.info("CorrerIA: %s%s %s → %s", cliente, f" ({quem})" if quem else "", nome, texto.split("\n")[0][:160])
    h.send_json({"texto": texto})


def r_integracao_comodos(h, query):
    with store.STORE.lock:
        rooms, items = enabled.visible_data(consumiveis=False)  # com Usar bens desligado, a área Bens não vai para os outros apps; os consumíveis, nunca
        rooms = sorted(rooms, key=lambda r: r.get("order", 0))
        conta = {}
        for it in items:
            conta[it.get("room")] = conta.get(it.get("room"), 0) + 1
        # A `cor` de cada um (uma das 12 da paleta; a área Bens, Grafite), para os botões dos outros apps
        out = [{"id": r["id"], "nome": r.get("name") or r["id"], "codigo": r.get("code") or "", "itens": conta.get(r["id"], 0),
                **({"tipo": "bens"} if r.get("kind") == "bens" else {}),
                "cor": r.get("cor") if r.get("cor") in settings.CORES else "grafite"} for r in rooms]  # Bens: o que fica fora de casa
    h.send_json({"versao": settings.VERSION, "comodos": out})


def quantos(qty):
    """A quantidade em número, para os outros apps: «2», «3 pares» e «1 conj.» são 2, 3 e 1; «meio» e «0,5 kg», 1."""
    m = re.match(r"\s*(\d{1,4})(?![\d.,/])", str(qty or ""))
    return max(1, int(m.group(1))) if m else 1


def r_integracao_itens(h, query):
    """Os itens (equipamentos, móveis…), para os outros apps: o ResolvIA liga uma tarefa a um deles; o GerencIA soma os valores
    no patrimônio (com a data do valor, para depreciar)."""
    with store.STORE.lock:
        rooms, items = enabled.visible_data(consumiveis=False)  # com Usar bens desligado, os bens não entram no patrimônio do GerencIA; os consumíveis, nunca
        order = {r["id"]: r.get("order", 0) for r in rooms}
        items = sorted(items, key=lambda it: (order.get(it.get("room"), 999), (it.get("name") or "").lower()))
        # Um IMEI, uma série ou um telefone gravados antes no nome não seguem para os outros apps
        out = [{"id": it["id"], "nome": text.sem_ids(it.get("name"))[:120], "comodo": it.get("room") or "", "zona": text.sem_ids(it.get("zone"))[:60],
                "categoria": it.get("cat") or "outros", "valor": round(float(it.get("value") or 0), 2),
                "valor_em": str(it.get("valueAt") or it.get("createdAt") or "")[:10],
                "quantidade": quantos(it.get("qty")),  # Para o Já tem em casa do EconomIA
                # Os ids de quem o Juntar pôs nele, para o MemorIA trocar nos blocos
                **({"juntados": [j["id"] for j in juntar.clean_joined(it.get("joined"))]} if it.get("joined") else {})} for it in items if it.get("id")]
        cats = store.STORE.cat_map()  # as categorias da casa (editáveis em Mais > Categorias)
    h.send_json({"versao": settings.VERSION, "itens": out[:2000], "categorias": cats})


def r_integracao_consumiveis(h, query):
    """Os consumíveis (o que se gasta e se compra de novo: pasta térmica, creme de massagem), para o EconomIA pôr
    na Reposição. Só com Usar consumíveis ligado; fora do patrimônio, sem valor."""
    with store.STORE.lock:
        room = store.STORE.consumiveis_room() if enabled.consumiveis_enabled() else None
        items = [it for it in store.STORE.data["items"] if room and it.get("room") == room["id"] and it.get("id") and not it.get("archived")]
        items.sort(key=lambda it: (it.get("name") or "").lower())
        # Também pelos outros nomes dele (o que o Juntar pôs nele e os de antes), menos os que outro usa hoje
        usados = {text.fold(i.get("name") or "") for i in items}
        tambem = {it["id"]: [n for n in map(text.sem_ids, clean.outros_nomes(it)) if n and text.fold(n) not in usados] for it in items}
        # Sem quantidade (um consumível não tem mais); a duração estimada, em dias (0: sem), para o A cada do EconomIA
        out = [{"id": it["id"], "nome": text.sem_ids(it.get("name"))[:120], "categoria": store.STORE.cat_of(it),
                "duracao_dias": clean.clean_dur(it.get("dur")), "duracao": dates.dur_text(it.get("dur")), "dura_ate": dates.dur_until(it), "para_que_serve": " ".join(text.sem_ids(it.get("details")).split())[:240],
                **({"validade": dates.validade_de(it)} if dates.validade_de(it) else {}),  # IN-R46
                **({"tambem": [n[:120] for n in tambem[it["id"]]]} if tambem[it["id"]] else {}),
                **({"comodo": enabled.used_in(it)[0]["name"], "comodos": [r["name"] for r in enabled.used_in(it)]} if enabled.used_in(it) else {}),
                **({"foto": True} if capa_miniatura(it) else {})} for it in items]  # O cômodo onde se usa; Tem foto
        # O Amei e o Odiei, também dos arquivados (o EconomIA mostra na lista de compras e compara o preço)
        com = [it for it in store.STORE.data["items"] if room and it.get("room") == room["id"] and it.get("id") and clean.clean_gosto(it.get("gosto"))]
        com.sort(key=lambda it: (bool(it.get("archived")), (it.get("name") or "").lower()))
        gostos = [{"nome": text.sem_ids(it.get("name"))[:120], "categoria": store.STORE.cat_of(it), "gosto": it["gosto"]["v"],
                   **({"porque": it["gosto"]["por"]} if it["gosto"].get("por") else {}), **({"arquivado": True} if it.get("archived") else {})} for it in com]
        # e as marcas e os produtos odiados (o EconomIA nunca sugere uma oferta com eles)
        odiados = [{"tipo": o["tipo"], "nome": o["nome"], **({"porque": o["por"]} if o.get("por") else {})}
                   for o in store.STORE.odiados()] if enabled.consumiveis_enabled() else []
        # E as marcas e os produtos amados de fora do inventário (marcados no Escolher a marca do EconomIA)
        amados = [{"tipo": o["tipo"], "nome": o["nome"], **({"porque": o["por"]} if o.get("por") else {})}
                  for o in store.STORE.amados()] if enabled.consumiveis_enabled() else []
    # desligado, nada para os outros apps (nem os gostos)
    h.send_json({"versao": settings.VERSION, "ligado": enabled.consumiveis_enabled(), "consumiveis": out[:500],
                 **({"gostos": gostos[:500], "odiados": odiados, "amados": amados} if enabled.consumiveis_enabled() else {})})


def r_integracao_gostos(h, query):
    """POST
    {nome, tipo?, gosto: amei | odiei | "", porque?, at?, by?} → {versao, nome, tipo, gosto, antes, mudou}. O consumível com
    esse nome recebe o Amei ou o Odiei; senão, a marca ou o produto entra nos amados ou nos odiados (Store.gosto_de_fora).
    Daqui só chega o nome e a marca (o Desfazer manda de volta o porquê, o quando e o quem de antes); quem marcou é o
    EconomIA. A segunda rota de /api/integracao que grava; só com Usar consumíveis ligado (409)."""
    body = h.read_body() or {}
    if not enabled.consumiveis_enabled():
        raise settings.ApiError(409, "Ligue Usar consumíveis no InventarIA.")
    with store.STORE.lock:
        out = store.STORE.gosto_de_fora(body, "EconomIA")
    h.send_json(dict(out, versao=settings.VERSION))


def capa_miniatura(it):
    """O arquivo da miniatura da capa (a primeira foto, a da linha) de um item, em thumbs/ ou, sem ela, a foto; só JPEG.
    None sem foto."""
    f = ((it or {}).get("photos") or [None])[0]
    if not (isinstance(f, str) and settings.SAFE_FILE.fullmatch(f) and f.lower().endswith((".jpg", ".jpeg"))):
        return None
    return next((p for p in (os.path.join(settings.THUMBS_DIR, f), os.path.join(settings.PHOTOS_DIR, f)) if os.path.isfile(p)), None)


def r_integracao_consumivel_foto(h, iid, query):
    """A miniatura da capa de um consumível (o
    `foto: true` da lista), para a linha da Reposição. O EconomIA pede com a chave, guarda e mostra pela rota dele: o navegador
    nunca chega aqui. Só leitura; só com Usar consumíveis ligado; sem foto (ou outro item), 404."""
    with store.STORE.lock:
        room = store.STORE.consumiveis_room() if enabled.consumiveis_enabled() else None
        it = next((i for i in store.STORE.data["items"] if room and i.get("room") == room["id"] and i.get("id") == iid), None)
        p = capa_miniatura(it)
    if not p:
        raise settings.ApiError(404, "Consumível sem foto.")
    h.send_file(p, ctype="image/jpeg", cache="private, max-age=3600")


def r_ean(h, cod, query):
    """IN-R46: o produto de um código de barras lido no Novo consumível: {ean, nome, categoria, foto}, vazios sem ele. A
    mesma procura do r_integracao_ean; a foto, pelo /api/nfce/foto."""
    ean = nfce.ean_valido(cod)
    if not ean:
        raise settings.ApiError(400, "Este número não é um código de barras. Confira os dígitos.")
    info = codigo_barras.buscar_ean_com_cache(ean, settings.EAN_CACHE_FILE, si5_fn=image_search.si5_consultar if image_search.si5_chave() else None) or {}
    h.send_json({"ean": ean, "nome": info.get("nome") or "", "categoria": info.get("categoria") or "", "foto": bool(codigo_barras.foto_do_ean(ean, settings.EAN_CACHE_FILE))})


def r_integracao_ean(h, cod, query):
    """Consulta um código de barras (EAN/GTIN) aproveitando o cache local do InventarIA, as bases Open Facts
    (Food, Beauty, Products, Pet Food) e a chave da SI5 Global configurada aqui. Usado pelo EconomIA."""
    ean = nfce.ean_valido(cod)
    if not ean:
        raise settings.ApiError(400, "Código de barras inválido.")
    info = codigo_barras.buscar_ean_com_cache(ean, settings.EAN_CACHE_FILE, si5_fn=image_search.si5_consultar if image_search.si5_chave() else None)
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


def r_integracao_comprado(h, query):
    """O Comprei hoje do EconomIA num item que é um consumível daqui: o Dura até volta a contar de hoje e, se a
    pessoa disse lá por quanto tempo vai ter, a Duração estimada muda. Pelo nome (o que o EconomIA leu em
    /api/integracao/consumiveis); só com Usar consumíveis ligado. Com o /api/integracao/gostos, as que gravam.
    Em, o dia da compra que chegou depois: conta dele, e a anotada aqui depois desse dia vale mais."""
    body = h.read_body() or {}
    it, em = economia._consumivel_pelo_nome(body.get("nome")), economia._dia_do_aviso(body)
    mud = {"_comprado": True, **({"_em": em, "_compra": em} if em else {})}
    if body.get("dias") is not None:
        dias = clean.clean_dur(body.get("dias"))
        if not dias:
            raise settings.ApiError(400, "dias vale de 1 a 3650.")
        mud["dur"] = dias
    elif not clean.clean_dur(it.get("dur")) and not dates.validade_de(it):  # Com a validade, o Comprei tira a da embalagem antiga
        raise settings.ApiError(400, "Este consumível não tem Duração estimada: mande dias.")
    novo = it
    if not (em and clean.clean_dur(it.get("dur")) and str(it.get("durAt") or "")[:10] > em):
        antes, dia = {k: it.get(k) or "" for k in economia.DA_COMPRA}, em or dates.now_iso()[:10]
        ja = economia._compras_do_economia().get(it["id"])
        if ja and ja["dia"] == dia and ja["dela"] == [antes["dur"], antes["durAt"]]:  # a mesma compra: o EconomIA avisa de novo com a duração escolhida
            antes = ja["antes"]
        novo = store.STORE.update_item(it["id"], mud, "EconomIA")
        economia._guarda_compra(novo["id"], {"dia": dia, "antes": antes, "dela": [novo.get("dur") or "", novo.get("durAt") or ""]})
    h.send_json({"versao": settings.VERSION, "id": novo["id"], "nome": novo.get("name"), "duracao_dias": clean.clean_dur(novo.get("dur")), "duracao": dates.dur_text(novo.get("dur")), "dura_ate": dates.dur_until(novo)})


def r_integracao_desfazer(h, query):
    """A compra de hoje desfeita no EconomIA (o item reaberto na lista do Home Assistant): {nome, dura_ate}, o
    Dura até de antes. Só o que conta de hoje volta; senão, nada muda e o aviso diz por quê. Devolve {ok, dura_ate ou aviso}.
    A validade e o lote da embalagem antiga voltam junto. dura_ate vazio: o consumível não tinha duração.
    Quando a compra foi a última mudança, tudo volta como era um instante antes dela; em, o dia dela, se o aviso chegou depois.
    Se_chegou, o EconomIA não sabe se a compra chegou aqui: sem ela, nada muda (a que alguém anotou aqui fica)."""
    body = h.read_body() or {}
    ate, dia = body.get("dura_ate"), economia._dia_do_aviso(body) or dates.now_iso()[:10]
    if ate != "" and not dates.dur_desde(1, ate):
        raise settings.ApiError(400, "dura_ate é uma data, como 2026-12-25.")
    with store.STORE.lock:
        it = economia._consumivel_pelo_nome(body.get("nome"))
        compra = economia._compras_do_economia().get(it["id"]) or {}
        era = {k: compra["antes"].get(k) or "" for k in economia.DA_COMPRA} if compra.get("dia") == dia else {}
        volta = dict(era) if era and compra["dela"] == [it.get("dur") or "", it.get("durAt") or ""] else {}
        if volta and ate == dates.dur_until(it) != dates.dur_until(volta):  # outra compra do mesmo dia, que fica
            volta = {k: it.get(k) or "" for k in economia.DA_COMPRA}
        if not volta and (era or body.get("se_chegou") is not True) and dates.dur_desde(it.get("dur"), ate) and str(it.get("durAt") or "")[:10] == dia:  # mudou depois da compra: só a data
            volta = {**era, "dur": it["dur"], "durAt": dates.dur_desde(it["dur"], ate)}
        de_hoje = bool(volta)
        if de_hoje:
            economia._guarda_compra(it["id"])
            if it.get("validade") or it.get("lote"):  # a da embalagem nova, já lida, fica
                volta = {k: v for k, v in volta.items() if k in ("dur", "durAt")}
            it, = store.STORE.update_items([{"id": it["id"], **volta}], "EconomIA")
    h.send_json({"versao": settings.VERSION, "ok": de_hoje, **({"dura_ate": dates.dur_until(it)} if de_hoje else {"aviso": "A duração não conta desse dia: ficou como estava." if dia < dates.now_iso()[:10] else "A duração não conta de hoje: ficou como estava."})})
