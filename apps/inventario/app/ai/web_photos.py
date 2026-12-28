"""As fotos de um produto pela internet."""
from shared import central_ia
import hashlib
import os
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from ai import requests, usage
from data import clean, files, restore, store
from helpers import text
from integrations import image_search, web_pages
import settings


def web_prompt(name: str, details: str, qty: str = "1", cons: bool = False) -> str:
    # Um consumível tem as categorias dele e não tem valor
    cats = ", ".join(f"{k} ({v})" for k, v in (store.STORE.cons_cat_map() if cons else store.STORE.cat_map()).items())
    return "\n".join(filter(None, [
        "Você ajuda a montar o inventário de uma casa no Brasil e precisa de fotos e dos dados de um item.",
        f"Produto: {name}",
        f"Detalhes: {details}" if details else "",
        f"Quantidade: {qty}" if qty and qty != "1" else "",
        "",
        "Use a busca na web agora. Procure este produto, de preferência o mesmo modelo, no site do fabricante e em lojas grandes "
        "do Brasil (como Mercado Livre, Amazon, Magazine Luiza, Kabum, Casas Bahia, Americanas, Fast Shop e Leroy Merlin). "
        "Se for um item comum, sem marca, procure um produto bem parecido.",
        "Com o que você achou, descreva também o produto para o cadastro:",
        '- "nome": nome curto em português, com marca e modelo (ex.: "Liquidificador Philips Walita 1400 W").',
        ('- "detalhes": 1 ou 2 frases objetivas sobre o que é e para que serve. Sem preço. ' if cons else
         '- "detalhes": 1 ou 2 frases objetivas sobre o que é, cor, material, tamanho ou capacidade. Sem preço. ') +
        "Nunca inclua número de série, IMEI, telefone, nome de pessoa ou endereço.",
        f'- "categoria": uma destas chaves: {cats}.',
        "" if cons else
        '- "valor": valor TOTAL estimado em reais (número, sem símbolo), pensando no mercado de usados no Brasil (anúncios da OLX), '
        "um pouco abaixo da mediana dos anúncios de usados. Se a quantidade for maior que 1, some todas as unidades.",
        "Responda somente com um objeto JSON, sem texto antes ou depois:",
        ('{"produto": {"nome": "", "detalhes": "", "categoria": ""}, ' if cons else '{"produto": {"nome": "", "detalhes": "", "categoria": "", "valor": 0}, ') +
        '"paginas": [{"url": "endereço da página do produto", "titulo": "título da página"}], '
        '"imagens": ["endereço direto de uma foto do produto (.jpg, .png ou .webp), se você viu algum"]}',
        "Traga de 5 a 8 páginas, de sites diferentes, cada uma com a foto do produto. Use só endereços que apareceram na busca: não invente.",
        'Se não conseguir usar a busca na web, responda apenas {"erro": "sem_busca"}.',
    ]))


def web_product(data: dict, cons: bool = False) -> dict | None:
    """Os dados do produto que a IA achou na mesma busca das fotos (nome, detalhes, categoria e valor)."""
    p = data.get("produto") or data.get("product")
    if not isinstance(p, dict):
        return None
    name = text.sem_ids(" ".join(str(p.get("nome") or p.get("name") or "").split()))[:200]
    details = text.sem_ids(p.get("detalhes") or p.get("details") or "").strip()[:1000]
    cat = p.get("categoria") or p.get("cat") or ""
    try:
        value = text.parse_value(p.get("valor", p.get("value")))
    except settings.ApiError:
        value = 0
    if not (name or details):
        return None
    if cons:
        return {"name": name, "details": details, "cat": cat if isinstance(cat, str) and cat in store.STORE.cons_cat_map() else "", "value": 0}
    return {"name": name, "details": details, "cat": cat if isinstance(cat, str) and cat in store.STORE.cat_map() else "", "value": value}


def ai_find_pages(name: str, details: str, entity: str, qty: str = "1", cons: bool = False) -> dict:
    prompt = web_prompt(name, details, qty, cons)
    with usage.AiCall("busca", "ai_task.simulado" if requests.simulado(entity) else entity, prompt) as call:
        if requests.simulado(entity):  # O Claude e o Gemini do CorrerIA vão de verdade à central (com o pesquisar)
            time.sleep(0.4)
            data = files.read_json(os.environ.get("INV_MOCK_SEARCH") or "", {}) or {}
            call.answer(data)
        else:
            raw = requests.ai_call_text("InventarIA: buscar foto", prompt, entity, pesquisar=True)
            call.answer(str(raw or ""))
            try:
                data = requests.extract_json(raw)
            except settings.ApiError:
                call.result = "sem_busca"
                settings.log.info("busca de fotos: resposta da IA fora do formato: %s", " ".join(str(raw or "").split())[:400])
                raise settings.ApiError(502, "A IA respondeu sem usar a busca na web. " + web_pages.como_buscar(entity)) from None
        if not isinstance(data, dict):
            data = {}
        pages, images = [], []
        for p in data.get("paginas") or data.get("pages") or []:
            u = web_pages._fix_url(p.get("url") if isinstance(p, dict) else p)
            if u and u not in pages:
                pages.append(u)
        for p in data.get("imagens") or data.get("images") or []:
            u = web_pages._fix_url(p.get("url") if isinstance(p, dict) else p)
            if u and u not in images:
                images.append(u)
        if data.get("erro") or not (pages or images):
            call.result = "sem_busca"
            raise settings.ApiError(502, "A IA não usou a busca na web. " + web_pages.como_buscar(entity))
    return {"pages": pages[:8], "images": images[:6], "product": web_product(data, cons)}


def search_entity() -> str:
    """A IA Para pesquisar na internet (as fotos da internet, as novidades dos equipamentos e dos apps, os recursos, o parecer e o preço de
    mercado:
     cada um pede com pesquisar=True); vazia, a de conversar. A de conversar pelo CorrerIA não busca na web: o pedido para, dizendo para
     escolher a
     de pesquisar (nunca outra no lugar). Como o ia_pesquisar do GerencIA, a escolhida pelo CorrerIA sempre vai (sem o pesquisar no
     central.json, é a escolhida que saiu: o ia_gerar responde 409); a vazia é a de conversar, que pelo CorrerIA pesquisa só quando o
     CorrerIA
     pesquisa (com o antigo, o pedido para, como antes)."""
    escolhida = store.STORE.settings.get("ai_search") or ""
    e = escolhida or requests.chat_entity()
    if central_ia.eh_central(e) and not escolhida and not any(c["id"] == e and c.get("pesquisar") for c in requests.ai_centrais()):
        raise settings.ApiError(409, requests.SEM_BUSCA_CENTRAL.format(nome=central_ia.IAS[e]))
    return e


def _web_job_run(jid: str, name: str, details: str, entity: str, qty: str = "1", cons: bool = False):
    job = web_pages.WEB_JOBS[jid]
    try:
        found = image_search.serpapi_find_images(name, details) if entity == "_serpapi" else ai_find_pages(name, details, entity, qty, cons)
        job["product"] = found.get("product")
        if job.get("cancelled"):
            return
        job["msg"] = "Conferindo as fotos das páginas…"
        cands: list[tuple[str, str]] = list(found.get("pairs") or [])
        resto: list[tuple[str, str]] = []  # As outras fotos de cada página, depois das primeiras de todas
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = [(p, ex.submit(web_pages.page_images, p)) for p in found["pages"]]
            for p, f in futs:
                try:
                    final, imgs = f.result()
                    cands += [(u, final) for u in imgs[:2]]
                    resto += [(u, final) for u in imgs[2:]]
                except web_pages.WebError as e:
                    settings.log.info("busca de fotos: página %s: %s", web_pages.site_of(p), e)
        cands += [(u, "") for u in found["images"]] + resto
        seen, uniq = set(), []
        for u, page in cands:
            if u not in seen:
                seen.add(u)
                uniq.append((u, page))
        got = []
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = [(u, page, ex.submit(web_pages.fetch_image, u)) for u, page in uniq[:20]]
            for u, page, f in futs:
                try:
                    final, kind, size, body = f.result()
                except web_pages.WebError as e:
                    settings.log.info("busca de fotos: foto de %s: %s", web_pages.site_of(u), e)
                    continue
                got.append({"sha": hashlib.sha1(body).hexdigest(), "key": web_pages.img_key(final), "size": size, "kind": kind, "image": final, "page": page, "body": body})
        good = []
        for im in web_pages.web_dedupe(got)[:8]:  # Sem a mesma foto duas vezes (também em outro tamanho)
            if job.get("cancelled"):
                break
            n, kind, size = len(good), im["kind"], im["size"]
            with open(os.path.join(settings.TMP_DIR, f"web-{jid}-{n}.{web_pages.WEB_KINDS[kind][0]}"), "wb") as fh:
                fh.write(im["body"])
            good.append({"n": n, "kind": kind, "image": im["image"], "page": im["page"], "site": web_pages.site_of(im["page"] or im["image"]),
                         "w": size[0] if size else None, "h": size[1] if size else None})
        if job.get("cancelled"):
            return
        if not good:
            raise settings.ApiError(404, "Não achei fotos desse produto nas páginas que a IA encontrou. Tente buscar só pela marca e o modelo.")
        job.update(stage="done", msg="", results=good)
    except settings.ApiError as e:
        job.update(stage="error", msg=e.msg)
    except Exception:  # noqa: BLE001
        settings.log.exception("busca de fotos")
        job.update(stage="error", msg="Não consegui buscar agora. Tente de novo em instantes.")
    finally:
        if job.get("cancelled"):
            for p in web_pages._web_job_files(jid):
                try:
                    os.unlink(p)
                except OSError:
                    pass


def web_job_start(body: dict) -> dict:
    usar_serp = image_search.serpapi_fotos_on()
    if not usar_serp:
        requests.need_ai_on()
    name = clean.text(body.get("name"), 200, "nome", required=True)
    details = " ".join(clean.text(body.get("details"), 4000, "detalhes").split())[:300]
    qty = " ".join(str(body.get("qty") or "1").split())[:30] or "1"
    if not usar_serp and not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    web_pages.web_jobs_cleanup()
    jid = secrets.token_hex(8)
    with web_pages.WEB_LOCK:
        web_pages.WEB_JOBS[jid] = {"stage": "busy", "msg": "Procurando o produto na internet…", "results": [], "at": time.time(), "serpapi": usar_serp}
    ent = "_serpapi" if usar_serp else search_entity()
    threading.Thread(target=_web_job_run, args=(jid, name, details, ent, qty, body.get("consumivel") is True), daemon=True).start()
    return {"id": jid}


def web_job(jid: str) -> dict:
    job = web_pages.WEB_JOBS.get(jid)
    if not job:
        raise settings.ApiError(404, "Esta busca terminou. Busque de novo.")
    if not job.get("serpapi"):
        requests.need_ai_on()  # desligou a IA no meio da busca: o resultado (fotos e dados do produto) não chega
    return job
