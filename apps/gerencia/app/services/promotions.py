"""As assinaturas em promoção: procurar, guardar e avisar."""
import json
import os
import threading
import time
from datetime import date, timedelta

from integrations import notify_gerencia as notices
from services import house_goods
from services import promotion_search
from ai import prompts, requests_gerencia as requests, usage
from data import store
from integrations import apps, home_assistant, page_browser
from services import investment_offers, savings_tips
import settings
from shared import safe_files

# As assinaturas do catálogo (promotion_search.py) que funcionam nos aparelhos do InventarIA, conferidas no Horário, todo dia ou A cada tantos
# dias; sem o aviso no celular, quando alguém olha e a última leitura passou desse tanto. A IA só lê a página que mudou. Uma promoção nova
# vai para os celulares de Quem recebe das oportunidades e entra nos Avisos do Agora e no CronologIA por 7 dias.

PROMOS_FILE = os.path.join(settings.DATA_DIR, "promocoes.json")
PROMOS_BASE = os.environ.get("GERENCIA_PROMOS_BASE", "")  # só para testes: as páginas viram <base><id>
PROMOS_NEW_DAYS = 7
_promos_checking = threading.Event()
# A assinatura da vez e quantas faltam, enquanto confere
_promos_prog = {}
_promos_lock = threading.Lock()
_promos_file_lock = threading.Lock()


def promos_read():
    return safe_files.read_dict(PROMOS_FILE)


def promos_write(c):
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    safe_files.write(PROMOS_FILE, json.dumps(c, ensure_ascii=False, indent=1))


def promos_on(d):
    """As promoções precisam da IA (para ler as páginas) e das Oportunidades ligadas."""
    return usage.is_ai_enabled(d) and investment_offers.oport_on(d)


OPPORT_DISABLED = "As oportunidades estão desligadas no GerencIA: ligue em Mais › Configurações › Opções › Oportunidades."


def promos_days(d):
    """De quantos em quantos dias (Mais › Configurações › Opções › Oportunidades › A cada)."""
    return d["ajustes"].get("op_dias") or 1


def promo_url(serv):
    return PROMOS_BASE + serv["id"] if PROMOS_BASE else serv["url"]


_devices = {"em": 0.0, "valor": ({}, False)}


def device_promos(d):
    """Os aparelhos da casa pelos itens do InventarIA (com Somar os bens ligado). Devolve ({aparelho: [itens]}, leu). Guardados por 10 minutos aqui,
    sem trocar o que os Bens da casa guardaram."""
    if d["ajustes"].get("bens") is False:
        return {}, False
    if time.time() - _devices["em"] < house_goods.CACHE_S:
        return _devices["valor"]
    try:
        value = (promotion_search.devices(apps.ASSETS.read(stash=False).get("itens")), True)
    except Exception as e:  # noqa: BLE001
        settings.log("Promoções: sem o InventarIA:", e)
        value = ({}, False)
    _devices.update(em=time.time(), valor=value)
    return value


def read_promo_page(serv, d, stale=None):
    """Abre a página oficial; se os preços dela não mudaram desde a última leitura, fica a leitura de antes (sem a IA)."""
    base = {"em": settings.now_iso(), "status": "erro", "planos": [], "promocoes": []}
    if not savings_tips.is_ai_available(d):  # sem uma IA que leia, nem abre a página
        return {**base, "status": "sem_ia", "planos": (stale or {}).get("planos") or []}
    try:
        with investment_offers._open_url(promo_url(serv)) as r:
            page = r.read(4 * 1024 * 1024).decode(r.headers.get_content_charset() or "utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        settings.log("Promoções: não abriu", serv["nome"], e)
        return promo_search(serv, d, base, stale, "sem_acesso")
    text = promotion_search.text_page(page)
    excerpts = promotion_search.excerpts(text)
    if not excerpts:  # o preço pode só aparecer num navegador; sem ele, a IA busca na web
        ready, missing = page_browser.read_ready(promo_url(serv), "Promoções", page)
        base.update(missing)
        text = promotion_search.text_page(ready) if ready else text
        excerpts = promotion_search.excerpts(text)
    if not excerpts:
        return promo_search(serv, d, base, stale, "sem_precos")
    brand = promotion_search.subscription_snippets(excerpts)
    if stale and stale.get("hash") == brand and stale.get("status") in ("ok", "nao_confere"):
        return {**stale, "em": base["em"]}
    try:
        if settings.IA_MOCK:
            data = promotion_search.mocked(text)
            usage.record_usage("promocoes", "ai_task.simulada", len(excerpts), 300, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Ler promoções de assinatura de um site", "instructions": promotion_search.prompt(serv, excerpts)}
            if requests.ai_entity(d):
                payload["entity_id"] = requests.ai_entity(d)
            data = ((requests.ai_call("promocoes", payload, 0) or {}).get("service_response") or {}).get("data")
            if data is None:
                raise ValueError("A IA não devolveu resposta.")
        before = promotion_search.usual((stale or {}).get("planos"))  # Com o mesmo nome, o mensal
        read_data, refused_items = promotion_search.clear(prompts.extract_json(data), text, date.today(), before)
    except (home_assistant.HaError, ValueError) as e:
        settings.log("Promoções: IA em", serv["nome"], e)
        return {**base, "status": "erro_ia", "planos": (stale or {}).get("planos") or []}
    empty = not read_data["planos"] and not read_data["promocoes"]
    return {**base, "status": "nao_confere" if refused_items and empty else "ok", "hash": brand,
            "planos": read_data["planos"] or (stale or {}).get("planos") or [], "promocoes": read_data["promocoes"]}


def promo_search(serv, d, base, stale, reason):
    """A página não abriu (o site recusa o app) ou não trouxe o preço em reais (ele só aparece no navegador,
    depois dos scripts): a IA busca na web, no site oficial. Fica só o que tem o R$ no trecho e a fonte no site do
    serviço. A IA que não busca na web ou falhou: fica o motivo de antes."""
    stale_list = (stale or {}).get("planos") or []
    try:
        if settings.IA_MOCK:  # nos testes, a resposta da "busca" é a página <id>-busca (sem ela, a IA simulada não busca)
            try:
                with investment_offers._open_url(promo_url(serv) + "-busca") as r:
                    data = r.read(256 * 1024).decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                data = '{"erro": "sem_busca"}'
            usage.record_usage("promocoes", "ai_task.simulada", 400, 300, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Pesquisar promoções de assinatura na internet", "instructions": promotion_search.search_prompt(serv)}
            research = requests.ai_research(d, payload)  # A busca na web vai pela IA Para pesquisar na internet (e o CorrerIA)
            data = ((requests.ai_call("promocoes", payload, 0, do_research=research) or {}).get("service_response") or {}).get("data")
        parsed = prompts.extract_json(data) if data is not None else None
        if not isinstance(parsed, dict) or parsed.get("erro"):
            return {**base, "status": reason, "planos": stale_list if reason == "sem_acesso" else []}
        before = promotion_search.usual(stale_list)
        read_data, refused_items, source = promotion_search.clear_search(parsed, serv, date.today(), before, so_https=not settings.IA_MOCK)
    except (home_assistant.HaError, ValueError) as e:
        settings.log("Promoções: busca da IA em", serv["nome"], e)
        return {**base, "status": reason, "planos": stale_list if reason == "sem_acesso" else []}
    # O que veio de fora do site oficial (uma notícia, uma loja): cada página é aberta para conferir o preço
    pages = {}
    for f in {x["fonte"] for x in read_data["planos"] + read_data["promocoes"] if x.get("onde")}:
        try:
            with investment_offers._open_url(f, timeout=15) as r:
                pages[f] = (r.geturl(), promotion_search.text_page(r.read(4 * 1024 * 1024).decode(r.headers.get_content_charset() or "utf-8", "replace")))
        except Exception:  # noqa: BLE001  (a página que não abre, como uma que pede o login, fica)
            pages[f] = None
    # A que abre sem nenhum preço em reais (a feita em JavaScript) também fica, com a página dela
    read_data, outside = promotion_search.check_from_outside(read_data, pages, serv)
    if not read_data["planos"] and not read_data["promocoes"]:
        return {**base, "status": "nao_confere" if refused_items or outside else "busca_vazia", "via": "busca"}
    return {**base, "status": "ok", "via": "busca", "fonte": source, "planos": read_data["planos"], "promocoes": read_data["promocoes"]}


def partner_promo(inside, d, read_items, stale=None):
    """As promoções de parceiros (lojas, operadoras, bancos), numa busca na web só, pela IA Para pesquisar na
    internet. A IA que não busca na web: sem_busca; a que falhou: erro_ia, com as de antes."""
    base = {"em": settings.now_iso(), "status": "erro_ia", "promocoes": (stale or {}).get("promocoes") or []}
    try:
        if settings.IA_MOCK:  # nos testes, a resposta da "busca" é a página <base>parceiros (sem ela, a IA simulada não busca)
            try:
                with investment_offers._open_url(PROMOS_BASE + "parceiros") as r:
                    data = r.read(256 * 1024).decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                data = '{"erro": "sem_busca"}'
            usage.record_usage("promocoes", "ai_task.simulada", 600, 400, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Pesquisar promoções de parceiros na internet", "instructions": promotion_search.partners_prompt(inside)}
            research = requests.ai_research(d, payload)  # Pelo CorrerIA, com o pesquisar
            data = ((requests.ai_call("promocoes", payload, 0, do_research=research) or {}).get("service_response") or {}).get("data")
        parsed = prompts.extract_json(data) if data is not None else None
        if not isinstance(parsed, dict):
            raise ValueError("A IA não devolveu resposta.")
        if parsed.get("erro"):
            return {**base, "status": "sem_busca", "promocoes": []}
        refs = {s["id"]: promotion_search.usual((read_items.get(s["id"]) or {}).get("planos")) for s in inside}
        return {**base, "status": "ok", "promocoes": promotion_search.clear_partners(parsed, inside, date.today(), refs)}
    except (home_assistant.HaError, ValueError) as e:
        settings.log("Promoções de parceiros:", e)
        return base


def _old_partners(p, force=False, days=1):
    """A busca dos parceiros, como a busca da IA: de 3 em 3 dias (ou A cada); a que falhou, depois de 6 horas."""
    if p and p.get("status") in ("ok", "sem_busca"):
        p = dict(p, status="ok", via="busca")
    return _old_promo(p, force, days)


def _promo_list(c, inside, sights=None, pays=None):
    """As promoções que valem nos aparelhos: as das páginas oficiais e as de parceiros, sem repetir uma oficial."""
    read_items, sights, pays = c.get("servicos") or {}, sights or {}, pays or {}
    item_list = []
    for s in inside:
        l = read_items.get(s["id"]) or {}
        search = l.get("via") == "busca"  # Achada pela busca da IA: o toque abre a página onde ela viu
        for x in promotion_search.counting(l):
            pid = promotion_search.promo_id(s["id"], x)
            # A vista fora do site oficial abre a página dela
            item_list.append({**{k: v for k, v in x.items() if k != "fonte"}, "id": pid, "servico": s["id"], "nome": s["nome"],
                          "url": x.get("fonte") or (search and l.get("fonte")) or s["url"], "visto": sights.get(pid, ""),
                          **({"paga": pays[s["id"]]} if s["id"] in pays else {}), **({"busca": True} if search else {})})
    officials = {(x["servico"], x["preco"], x.get("meses") or 0) for x in item_list}
    by_id = {s["id"]: s for s in inside}
    for x in promotion_search.counting(c.get("parceiros")):
        s = by_id.get(x.get("servico"))
        if not s or (s["id"], x.get("preco"), x.get("meses") or 0) in officials:
            continue
        pid = promotion_search.promo_id(s["id"] + ":p", x)
        item_list.append({**{k: v for k, v in x.items() if k != "fonte"}, "id": pid, "servico": s["id"], "nome": s["nome"], "url": x.get("fonte") or s["url"],
                      "visto": sights.get(pid, ""), "parceiro": True, **({"paga": pays[s["id"]]} if s["id"] in pays else {}),
                      **({} if x.get("onde") else {"busca": True})})
    return item_list


def _old_promo(p, force=False, days=1):
    """Ler de novo? Passados os dias das oportunidades (1: num outro dia); a página que não abriu ou a IA que falhou,
    depois de 6 horas."""
    if force or not p or not p.get("em"):
        return True
    if p.get("via") == "busca":
        days = max(days, 3)  # A busca na web, de 3 em 3 dias (gasta mais a IA)
    if p.get("status") in ("ok", "sem_precos", "nao_confere", "busca_vazia"):
        try:
            return (date.today() - date.fromisoformat(str(p["em"])[:10])).days >= days
        except ValueError:
            return True
    return investment_offers._age_s(p["em"]) >= 6 * 3600


def _check_promos(force=False, notify=False):
    try:
        d = store.load()
        if not promos_on(d):
            return
        inside, _ = promotion_search.service_list(device_promos(d)[0])
        read_items = dict(promos_read().get("servicos") or {})
        parc = promos_read().get("parceiros")
        stale_list = [s for s in inside if _old_promo(read_items.get(s["id"]), force, promos_days(d))]
        with_install = bool(inside) and _old_partners(parc, force, promos_days(d))
        total = len(stale_list) + (1 if with_install else 0)
        for i, s in enumerate(stale_list):
            _promos_prog.update(atual=s["nome"], feitos=i, total=total)
            read_items[s["id"]] = read_promo_page(s, d, read_items.get(s["id"]))
            settings.log("Promoções:", s["nome"], read_items[s["id"]]["status"], len(read_items[s["id"]]["promocoes"]))
        if with_install:
            _promos_prog.update(atual="Promoções de parceiros", feitos=len(stale_list), total=total)
            parc = partner_promo(inside, d, read_items, parc)
            settings.log("Promoções de parceiros:", parc["status"], len(parc["promocoes"]))
        today = date.today().isoformat()
        with _promos_file_lock:
            c = promos_read()
            c["servicos"] = {k: v for k, v in read_items.items() if k in promotion_search.BY_ID}
            if parc:
                c["parceiros"] = parc
            sights = c.get("vistas") or {}
            current = {promotion_search.promo_id(k, x) for k, v in c["servicos"].items() for x in promotion_search.counting(v)}
            current |= {x["id"] for x in _promo_list(c, inside) if x.get("parceiro")}
            c["vistas"] = {k: sights.get(k, today) for k in current}  # quando cada promoção apareceu
            c["em"] = settings.now_iso()
            if notify:
                c["dia"] = today
            promos_write(c)
    except Exception as e:  # noqa: BLE001
        settings.log("Promoções:", e)
    finally:
        _promos_prog.clear()
        _promos_checking.clear()
    if notify:
        try:
            notify_promos(store.load())
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso de promoções:", e)


def start_promos(force=False, notify=False, wait=False):
    if not promos_on(store.load()):
        return False
    with _promos_lock:
        if _promos_checking.is_set():
            return False
        _promos_checking.set()
    if wait:
        _check_promos(force, notify)
    else:
        threading.Thread(target=_check_promos, args=(force, notify), daemon=True).start()
    return True


def promos_turn(d):
    """Na rotina das oportunidades: com o Avisar no celular delas, no Horário, todo dia ou a cada tantos dias, lê as
    páginas de novo e avisa (a última vez fica em "dia")."""
    if promos_on(d) and d["ajustes"]["op_aviso"] and investment_offers.is_opportunity_notice_time(d) and investment_offers.opportunity_notice_day(d, promos_read().get("dia")):
        return start_promos(force=True, notify=True)
    return False


def promos_state(d, fire=True):
    """Para a tela: as promoções que valem nos seus aparelhos (da mais nova para a mais velha), a situação de cada
    assinatura e as que ficam de fora."""
    if not promos_on(d):
        return {"ligado": False}
    has, inv = device_promos(d)
    inside, outside = promotion_search.service_list(has)
    c = promos_read()
    read_items, sights, pays = c.get("servicos") or {}, c.get("vistas") or {}, promotion_search.whose_payer(d)
    fired = bool(fire and (any(_old_promo(read_items.get(s["id"]), days=promos_days(d)) for s in inside)
                                  or (inside and _old_partners(c.get("parceiros"), days=promos_days(d)))) and start_promos())
    servs = []
    for s in inside:
        l = read_items.get(s["id"]) or {}
        servs.append({"id": s["id"], "nome": s["nome"], "tipo": s["tipo"], "url": s["url"], "status": l.get("status") or "pendente",
                      "em": l.get("em"), "promocoes": len(promotion_search.counting(l)), **({"busca": True} if l.get("via") == "busca" else {})})
    item_list = _promo_list(c, inside, sights, pays)
    item_list.sort(key=lambda x: (x["nome"], x["preco"]))
    item_list.sort(key=lambda x: x["visto"] or "", reverse=True)  # as mais novas primeiro
    return {"ligado": True, "promocoes": item_list, "servicos": servs, "fora": [s["nome"] for s in outside],
            "parceiros": (c.get("parceiros") or {}).get("status") or "pendente",
            "navegador": any((read_items.get(s["id"]) or {}).get("navegador") for s in inside) and not page_browser.is_on(),
            "aparelhos": promotion_search.device_names(has) if has else [], "inventaria": inv,
            "conferindo": fired or _promos_checking.is_set(), "atualizado": c.get("em"),
            **({"progresso": dict(_promos_prog)} if _promos_prog.get("total") else {})}


def recent_promos(d, today=None):
    """As promoções que apareceram nos últimos 7 dias (os Avisos da Agora e do CronologIA)."""
    if not promos_on(d):
        return []
    limit = ((today or date.today()) - timedelta(days=PROMOS_NEW_DAYS - 1)).isoformat()
    return [x for x in promos_state(d, fire=False)["promocoes"] if x["visto"] and x["visto"] >= limit]


def notify_promos(d, quiet=False):
    """Uma promoção nova vai para os celulares de Quem recebe das oportunidades (Avisar no celular), uma vez cada.
    silencioso: só anota."""
    aj = d["ajustes"]
    if not promos_on(d):
        return 0
    current = {x["id"]: x for x in promos_state(d, fire=False)["promocoes"]}
    with _promos_file_lock:
        c = promos_read()
        before = c.get("avisadas") or {}
        new_list = [x for k, x in current.items() if k not in before]
        sent = 0
        if new_list and aj.get("op_aviso") is True and not quiet:
            try:
                targets = investment_offers._phones_of(aj.get("op_para"))
            except Exception as e:  # noqa: BLE001
                settings.log("Aviso de promoções: não consegui ver as pessoas da casa:", e)
                return investment_offers.notify_later("promocoes")
            sent = savings_tips.TIP_NOTICES.submit(targets, notices.promotions_text([promotion_search.row(x["nome"], x) for x in new_list]),
                                     "gerencia-promocoes", group="gerencia-oportunidades", channel="Assinaturas em promoção",
                                     full_path="/promocoes") if targets else 0
            if aj.get("op_para") and not sent:
                return investment_offers.notify_later("promocoes")
        notified = {k: before.get(k) or date.today().isoformat() for k in current}
        if notified != before:
            c["avisadas"] = notified
            promos_write(c)
    return sent
