"""As oportunidades de investimento: o Tesouro, as ofertas dos bancos e os avisos."""
import json
import os
import threading
import time
import urllib.request
from datetime import date, datetime

from services import subscription_tips
from integrations import notify_gerencia as notices
from shared import browser_agent
from shared import internet
from services import rate_opportunities
from ai import prompts, requests_gerencia as requests, usage
from data import store, tables
from integrations import home_assistant, page_browser
from services import benefits, due_dates, pending_notices, promotions, savings_tips, work_hours, working_days
import settings
from shared import api_versions, safe_files

internet.LOCAL_TEST_NETWORK = settings.DEV  # nos testes, as páginas de mentira ficam em 127.0.0.1

# As oportunidades de investimento (Mais › Invest): as taxas do Tesouro Direto (de hora em hora, quando alguém olha, e no horário do aviso)
# e as ofertas das páginas que a pessoa escolheu (lidas pela IA uma vez por dia). No horário escolhido, o que passou do que a pessoa quer
# vai para o celular de quem foi escolhido.

OPPORT_FILE = os.path.join(settings.DATA_DIR, "oportunidades.json")
TREASURY_URL = os.environ.get("GERENCIA_TESOURO")              # só para testes; sem ele, o endereço vem da tabela
TREASURY_DATA_URL = os.environ.get("GERENCIA_TESOURO_DADOS")  # só para testes; sem ele, quem diz é a ficha dos dados abertos
TESOURO_PARADO = 3  # dias úteis: os dados abertos são do dia útil anterior, e um site do governo falha por um ou dois
TREASURY_VALID_S = 3600          # as taxas do Tesouro mudam durante o dia: valem uma hora
TREASURY_DATA_WAIT_S = 12 * 3600  # os dados abertos (o arquivo grande) no máximo duas vezes por dia
_oport_checking = threading.Event()
_oport_prog = {}  # O que está sendo conferido (o Tesouro, a página de um banco, a busca) e quantos faltam
_opportunity_lock = threading.Lock()
_opportunity_file_lock = threading.Lock()


def oport_read():
    return safe_files.read_dict(OPPORT_FILE)


def oport_write(c):
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    safe_files.write(OPPORT_FILE, json.dumps(c, ensure_ascii=False, indent=1))


def _open_url(url, accept="text/html,application/xhtml+xml,text/csv,*/*", timeout=25):
    """Uma página da internet: o endereço pode vir da pessoa ou da IA, então nada da rede da casa abre (internet.py)."""
    return internet.open_(urllib.request.Request(url, headers={
        "User-Agent": f"{browser_agent.computer()} GerencIA/{settings.VERSION}",
        "Accept": accept, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.6"}), timeout=timeout)


def _age_s(iso):
    try:
        return (datetime.now() - datetime.fromisoformat(str(iso))).total_seconds()
    except (TypeError, ValueError):
        return 1e12


def _open_treasury():
    """A tabela Investir do site do Tesouro. O endereço é fixo, não vem da pessoa nem da IA: nos testes visuais
    (GERENCIA_TESOURO), pode ser o arquivo de exemplo, que o _open_url recusa."""
    if str(TREASURY_URL).startswith("file:"):
        return urllib.request.urlopen(TREASURY_URL, timeout=25)
    return _open_url(TREASURY_URL or tables.address("treasury_today") + "?download=true", "text/csv,*/*")


def _open_data_address():
    """O endereço de hoje do arquivo dos dados abertos: a ficha do conjunto, no Tesouro Transparente, é quem diz."""
    base, _, dataset = tables.address("treasury_dataset").rpartition("/dataset/")
    with _open_url(f"{base}/api/{api_versions.version('ckan')}/action/package_show?id={dataset}", "application/json") as r:
        return rate_opportunities.open_data_file(json.loads(r.read(1024 * 1024)), tables.DOMAINS["treasury_dataset"])


def _days_without_rates(day, today=None):
    """Quantos dias úteis já passaram desde o dia das taxas, sem contar hoje; 0 até o TESOURO_PARADO."""
    days = working_days.since(day, today)
    return days if days > TESOURO_PARADO else 0


def refresh_treasury(c):
    """As taxas de hoje do Tesouro Direto: a tabela Investir do site; sem ela, os dados abertos (do dia útil anterior,
    no máximo duas vezes por dia). Falhando tudo, ficam as últimas, com o erro."""
    t = dict(c.get("tesouro") or {})
    try:
        with _open_treasury() as r:
            title_list = rate_opportunities.read_invest(r.read(2 * 1024 * 1024))
        if not rate_opportunities.of_treasury(title_list):
            raise ValueError("a tabela veio sem títulos")
        t.update(titulos=title_list, dia=date.today().isoformat(), em=settings.now_iso(), erro=None, fonte="investir")
    except Exception as e:  # noqa: BLE001
        settings.log("Tesouro Direto:", e)
        error = "Não consegui ler as taxas do Tesouro Direto."
        if _age_s(t.get("dados_tentado")) >= TREASURY_DATA_WAIT_S:
            t["dados_tentado"] = settings.now_iso()
            try:
                with _open_url(TREASURY_DATA_URL or _open_data_address(), "text/csv,*/*", timeout=60) as r:
                    title_list, day = rate_opportunities.read_transparent(r)
                if rate_opportunities.of_treasury(title_list):
                    t.update(titulos=title_list, dia=day, em=settings.now_iso(), erro=None, fonte="dados")
                    error = None
            except Exception as e2:  # noqa: BLE001
                settings.log("Tesouro Transparente:", e2)
        if error:
            t.update(erro=error, em_erro=settings.now_iso())
    c["tesouro"] = t
    return c


def fetch_offers_page(url, d):
    """Abre a página, manda à IA só as partes com taxa e fica com as ofertas que a página confirma."""
    base = {"em": settings.now_iso(), "ofertas": [], "status": "erro"}
    try:
        with _open_url(url) as r:
            raw = r.read(4 * 1024 * 1024)
            page = raw.decode(r.headers.get_content_charset() or "utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        settings.log("Ofertas: não abriu", url, e)
        return {**base, "status": "sem_acesso"}
    text = subscription_tips.html_text(page)
    excerpts, missing = rate_opportunities.rate_excerpts(text), {}
    if not excerpts and usage.is_ai_enabled(d):  # as taxas podem só aparecer num navegador
        ready, missing = page_browser.read_ready(url, "Ofertas", page)
        text = subscription_tips.html_text(ready) if ready else text
        excerpts = rate_opportunities.rate_excerpts(text)
    if not excerpts:
        return {**base, "status": "sem_ofertas", **missing}
    if not usage.is_ai_enabled(d):
        return {**base, "status": "ia_desligada"}
    if not savings_tips.is_ai_available(d):
        return {**base, "status": "sem_ia"}
    try:
        if settings.IA_MOCK:
            data = rate_opportunities.simulated(text)
            usage.record_usage("ofertas", "ai_task.simulada", len(excerpts), 400, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Ler ofertas de investimento de um site", "instructions": rate_opportunities.offers_prompt(url, excerpts)}
            if requests.ai_entity(d):
                payload["entity_id"] = requests.ai_entity(d)
            data = ((requests.ai_call("ofertas", payload, 0) or {}).get("service_response") or {}).get("data")
            if data is None:
                raise ValueError("A IA não devolveu resposta.")
        offers, refused = rate_opportunities.clear_offers(prompts.extract_json(data), text, url, indices=d.get("indices"), log=settings.log)
    except (home_assistant.HaError, ValueError) as e:
        settings.log("Ofertas: IA em", url, e)
        return {**base, "status": "erro_ia"}
    if not offers:
        return {**base, "status": "nao_confere" if refused else "sem_ofertas"}
    return {**base, "status": "ok", "ofertas": offers}


OPPORT_SEARCH = os.environ.get("GERENCIA_OPORT_BUSCA", "")  # só para testes: o endereço com a resposta da busca


def search_offers(d, banks, stale=None):
    """As ofertas de todos os bancos sem uma página que funcione, BANKS_PER_SEARCH em cada pesquisa. A que falha fica com as ofertas de antes; o
    status é o da que deu certo ou, sem nenhuma, o da primeira."""
    size, parts = rate_opportunities.BANKS_PER_SEARCH, []
    for k in range(0, len(banks), size):
        parts.append(_search_some(d, banks[k:k + size], stale))
        if parts[-1]["status"] in ("sem_ia", "sem_busca"):  # valem para todas
            break
    if not parts:
        return _search_some(d, banks, stale)
    good = next((p for p in parts if p["status"] == "ok"), parts[0])
    return {**good, "bancos": list(banks), "ofertas": [o for p in parts for o in p["ofertas"]]}


def _search_some(d, banks, stale=None):
    """As ofertas de alguns bancos, numa busca na web só, pela IA Para pesquisar na internet. A IA que não busca na
    web: sem_busca; a que falhou: erro_ia, com as ofertas anteriores. Cada página de onde veio uma oferta é aberta: a que abre e não tem
    o trecho com a taxa fica de fora; a que não abre (pede o login) fica, com o trecho que a IA copiou."""
    base = {"em": settings.now_iso(), "status": "erro_ia", "bancos": list(banks),
            "ofertas": [o for o in (stale or {}).get("ofertas") or [] if isinstance(o, dict) and o.get("banco") in banks]}
    if not savings_tips.is_ai_available(d):
        return {**base, "status": "sem_ia"}
    try:
        if settings.IA_MOCK:  # nos testes, a resposta da "busca" é a página GERENCIA_OPORT_BUSCA (sem ela, a IA simulada não busca)
            try:
                with _open_url(OPPORT_SEARCH) as r:
                    data = r.read(256 * 1024).decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                data = '{"erro": "sem_busca"}'
            usage.record_usage("ofertas", "ai_task.simulada", 600, 400, 0, 0.5, "ok")
        else:
            payload = {"task_name": "GerencIA: Pesquisar ofertas de investimento na internet", "instructions": rate_opportunities.search_prompt(banks)}
            research = requests.ai_research(d, payload)  # Pelo CorrerIA, com o pesquisar
            data = ((requests.ai_call("ofertas", payload, 0, do_research=research) or {}).get("service_response") or {}).get("data")
        parsed = prompts.extract_json(data) if data is not None else None
        if not isinstance(parsed, dict):
            raise ValueError("A IA não devolveu resposta.")
        if parsed.get("erro"):
            return {**base, "status": "sem_busca", "ofertas": []}
        offers, refused = rate_opportunities.clear_search(parsed, banks, so_https=not settings.IA_MOCK, indices=d.get("indices"), log=settings.log)
    except (home_assistant.HaError, ValueError) as e:
        settings.log("Ofertas na internet:", e)
        return base
    pages, outside = {}, 0
    for o in list(offers):
        url = o["url"]
        if url not in pages:
            try:
                with _open_url(url, timeout=15) as r:
                    raw = r.read(4 * 1024 * 1024)
                    pages[url] = subscription_tips.html_text(raw.decode(r.headers.get_content_charset() or "utf-8", "replace"))
            except Exception:  # noqa: BLE001
                pages[url] = None
        if pages[url] and not rate_opportunities.check_on_page(o, pages[url]):
            offers.remove(o)
            outside += 1
    if not offers:
        return {**base, "status": "nao_confere" if refused or outside else "sem_ofertas", "ofertas": []}
    return {**base, "status": "ok", "ofertas": offers}


def _stale_search(b, banks, force):
    """A busca na internet precisa ser feita de novo? Outros bancos, sempre; uma vez por dia; um erro, depois de uma
    hora; no Conferir agora, sempre."""
    if force or not b or not b.get("em") or sorted(b.get("bancos") or []) != sorted(banks):
        return True
    if b.get("status") in ("ok", "sem_ofertas", "nao_confere", "sem_busca"):
        return str(b["em"])[:10] != date.today().isoformat()
    return _age_s(b["em"]) >= 3600


def oport_all(d, c):
    """As oportunidades de agora (as das páginas e as da busca só com a IA ligada)."""
    if not usage.is_ai_enabled(d):
        return rate_opportunities.every_one(c, [])
    return rate_opportunities.every_one(c, opportunity_urls(d), rate_opportunities.banks_for_search(d, c.get("paginas")))


def _stale_page(p, force):
    """A página precisa ser lida de novo? Uma vez por dia; um erro, depois de uma hora; no Conferir agora, sempre."""
    if force or not p or not p.get("em"):
        return True
    if p.get("status") in ("ok", "sem_ofertas", "nao_confere"):
        return str(p["em"])[:10] != date.today().isoformat()
    return _age_s(p["em"]) >= 3600


def _check_opportunities(force=False, manual=False, notify=False):
    try:
        d = store.load()
        c = oport_read()
        is_treasury_due = force or _age_s((c.get("tesouro") or {}).get("em")) >= TREASURY_VALID_S and _age_s((c.get("tesouro") or {}).get("em_erro")) >= 600
        pages, of_banks = dict(c.get("paginas") or {}), rate_opportunities.pages_of_banks(d)[0]
        urls = [p["url"] for p in of_banks]
        stale_items = [p for p in of_banks if usage.is_ai_enabled(d) and _stale_page(pages.get(p["url"]), force)]
        # Os passos (o Tesouro, cada página, a busca) contam no progresso; a busca entra se pode ser preciso
        total = (1 if is_treasury_due else 0) + len(stale_items) + (1 if usage.is_ai_enabled(d) else 0)
        if is_treasury_due:
            _oport_prog.update(atual="Tesouro Direto", feitos=0, total=total)
            c = refresh_treasury(c)
        for i, p in enumerate(stale_items):
            url = p["url"]
            _oport_prog.update(atual=p["banco"], feitos=(1 if is_treasury_due else 0) + i, total=total)
            pages[url] = fetch_offers_page(url, d)
            settings.log("Ofertas:", rate_opportunities.domain(url), pages[url]["status"], len(pages[url]["ofertas"]))
        c["paginas"] = {u: p for u, p in pages.items() if u in urls}
        # Os bancos sem uma página que funcione vão para a busca na internet
        banks = rate_opportunities.banks_for_search(d, c["paginas"]) if usage.is_ai_enabled(d) else []
        if not banks:
            c.pop("busca", None)
        elif _stale_search(c.get("busca"), banks, force):
            _oport_prog.update(atual="Busca na internet", feitos=total - 1, total=total)
            c["busca"] = search_offers(d, banks, c.get("busca"))
            settings.log("Ofertas na internet:", c["busca"]["status"], len(c["busca"]["ofertas"]))
        c["atualizado"] = settings.now_iso()
        if notify:
            c["dia"] = date.today().isoformat()
        with _opportunity_file_lock:
            old = oport_read()
            c["avisadas"] = old.get("avisadas") or {}
            oport_write(c)
    except Exception as e:  # noqa: BLE001
        settings.log("Oportunidades:", e)
    finally:
        _oport_prog.clear()
        _oport_checking.clear()
    if notify or manual:  # no Conferir agora, quem tocou já está vendo: só anota
        try:
            notify_opportunity(store.load(), quiet=manual)
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso de oportunidades:", e)


def oport_on(d=None):
    """Mais › Configurações › Opções › Oportunidades (ligadas, a não ser numa casa nova)."""
    return (d or store.load())["ajustes"].get("oportunidades", True) is not False


def start_opportunities(force=False, manual=False, notify=False, wait=False):
    if not oport_on():
        return False  # desligadas: nem o Tesouro, nem as páginas dos bancos, nem a IA
    with _opportunity_lock:
        if _oport_checking.is_set():
            return False
        _oport_checking.set()
    if wait:
        _check_opportunities(force, manual, notify)
    else:
        threading.Thread(target=_check_opportunities, args=(force, manual, notify), daemon=True).start()
    return True


def is_opportunity_notice_time(d, now=None):
    """Já passou do horário do aviso de hoje (Mais › Configurações › Opções › Oportunidades)?"""
    now = now or datetime.now()
    h, m = (int(x) for x in d["ajustes"]["op_hora"].split(":"))
    return (now.hour, now.minute) >= (h, m)


def opportunity_notice_day(d, last, today=None):
    """Hoje é dia de avisar? Todo dia ou a cada tantos dias (op_dias), contando do último aviso; nunca avisou: hoje."""
    today = today or date.today()
    try:
        return (today - date.fromisoformat(str(last))).days >= d["ajustes"]["op_dias"]
    except ValueError:
        return True


def opportunity_urls(d):
    """As páginas de ofertas de agora: as dos bancos cadastrados."""
    return [p["url"] for p in rate_opportunities.pages_of_banks(d)[0]]


def oport_state(d, fire=True):
    """Para a tela: os títulos do Tesouro, as ofertas e a situação de cada página (a conta fica na tela, igual ao
    calc.py). Olhando, as taxas do Tesouro com mais de uma hora são buscadas de novo (em segundo plano)."""
    if not oport_on(d):
        return {"ligado": False}
    c = oport_read()
    t = c.get("tesouro") or {}
    pages = c.get("paginas") or {}
    ia = usage.is_ai_enabled(d)
    of_banks, no_page = rate_opportunities.pages_of_banks(d)
    urls = [p["url"] for p in of_banks]
    banks = rate_opportunities.banks_for_search(d, pages) if ia else []
    search = c.get("busca") or {}
    stale = (_age_s(t.get("em")) >= TREASURY_VALID_S and _age_s(t.get("em_erro")) >= 600
             or ia and any(_stale_page(pages.get(u), False) for u in urls)
             or bool(banks) and _stale_search(search, banks, False))
    # disparou: a resposta diz "conferindo" mesmo que a busca já tenha terminado (a tela pergunta de novo e vê as taxas)
    fired = bool(fire and stale and not _oport_checking.is_set() and start_opportunities())
    return {"titulos": rate_opportunities.of_treasury(t.get("titulos")),
            "ofertas": [o for u in urls if ia for o in (pages.get(u) or {}).get("ofertas") or []]
                       + [o for o in search.get("ofertas") or [] if isinstance(o, dict) and o.get("banco") in banks],
            # A busca na internet dos bancos sem uma página que funcione (status e quantas ofertas de cada)
            "busca": {"status": search.get("status") if sorted(search.get("bancos") or []) == sorted(banks) else "pendente",
                      "em": search.get("em"), "bancos": [{"banco": b, "ofertas": sum(1 for o in search.get("ofertas") or [] if isinstance(o, dict) and o.get("banco") == b)}
                                                        for b in banks]} if banks else None,
            "paginas": [{"banco": p["banco"], "url": p["url"], "dominio": rate_opportunities.domain(p["url"]),
                         "status": (pages.get(p["url"]) or {}).get("status") or "pendente",
                         "ofertas": len((pages.get(p["url"]) or {}).get("ofertas") or []), "em": (pages.get(p["url"]) or {}).get("em")}
                        for p in of_banks] if ia else [],
            "sem_pagina": no_page if ia else [],
            "navegador": bool(ia) and any((pages.get(u) or {}).get("navegador") for u in urls) and not page_browser.is_on(),
            "tesouro": {"dia": t.get("dia"), "em": t.get("em"), "erro": t.get("erro"), "fonte": t.get("fonte"), "parado": _days_without_rates(t.get("dia"))},
            "conferindo": fired or _oport_checking.is_set(), "atualizado": c.get("atualizado"),
            **({"progresso": dict(_oport_prog)} if _oport_prog.get("total") else {})}


def oport_pass(d, c=None):
    """As oportunidades de agora que passam do que a pessoa quer (as das páginas só com a IA ligada)."""
    c = c if c is not None else oport_read()
    ops = oport_all(d, c)
    return [x for x in rate_opportunities.rate(ops, d) if x["passa"]]


def _phones_of(to):
    targets = []
    for person in savings_tips.TIP_NOTICES.people_list():
        if person["id"] in (to or []):
            targets += [x for x in person["celulares"] if x not in targets]
    return targets


# O aviso das oportunidades ou o das promoções que nenhum celular recebeu (o Home Assistant reiniciando): a que horas tentar de novo. Elas ficam sem a marca de
# avisadas, e a próxima leva o que vale na hora; reiniciar o GerencIA no meio deixa para o próximo Horário
NOTIFY_AGAIN_S = 600
_notify_at = {}


def notify_later(the_what):
    _notify_at[the_what] = time.time() + NOTIFY_AGAIN_S
    return 0


def notify_again(d, now=None):
    now = time.time() if now is None else now
    for the_what, notify in (("oportunidades", notify_opportunity), ("promocoes", promotions.notify_promos)):
        if _notify_at.get(the_what, now + 1) <= now:
            del _notify_at[the_what]
            notify(d)


def notify_opportunity(d, quiet=False):
    """O que passou do que a pessoa quer e ainda não foi avisado (ou subiu desde o aviso) vai para os celulares escolhidos. A que deixa de
    passar é esquecida: volta a ser avisada se passar de novo. silencioso: só anota."""
    aj = d["ajustes"]
    if aj.get("op_aviso") is not True and not quiet:
        return 0  # desligado: nada fica anotado (ligando depois, o que já passa é avisado)
    with _opportunity_file_lock:
        c = oport_read()
        before = c.get("avisadas") or {}
        new_list, notified = rate_opportunities.to_notify(rate_opportunities.rate(
            oport_all(d, c), d), before)
        sent = 0
        if new_list and not quiet:
            try:
                targets = _phones_of(aj.get("op_para"))
            except Exception as e:  # noqa: BLE001
                settings.log("Aviso de oportunidades: não consegui ver as pessoas da casa:", e)
                return notify_later("oportunidades")
            sent = savings_tips.TIP_NOTICES.submit(targets, notices.opportunities_text([rate_opportunities.notice_row(x) for x in new_list]),
                                     "gerencia-oportunidades", group="gerencia-oportunidades", channel="Oportunidades de investimento",
                                     full_path="/oportunidades") if targets else 0
            if aj.get("op_para") and not sent:
                return notify_later("oportunidades")
        if notified != before:
            c["avisadas"] = notified
            oport_write(c)
    return sent


def testar_oport(user_id):
    """Testar: o aviso agora, nos celulares de quem está usando o app (o que passa agora ou um exemplo)."""
    if not settings.TOKEN:
        raise ValueError("Fora do Home Assistant não dá para avisar no celular.")
    me = next((p for p in savings_tips.TIP_NOTICES.people_list(force=True) if user_id and p["user_id"] == user_id), None)
    if not me:
        raise ValueError("Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    if not me["celulares"]:
        raise ValueError("Nenhum celular ligado a você.")
    they_pass = oport_pass(store.load())
    text = (notices.opportunities_text([rate_opportunities.notice_row(x) for x in they_pass]) if they_pass else
             {"title": "📈 Oportunidades de investimento", "message": "Nada passou do que você quer agora. Quando passar, o aviso vem assim."})
    if not savings_tips.TIP_NOTICES.submit(me["celulares"], text, "gerencia-oportunidades-teste", group="gerencia-oportunidades",
                         channel="Oportunidades de investimento", full_path="/oportunidades"):
        raise ValueError("O aviso não chegou ao celular.")
    return {"enviados": len(me["celulares"]), "passam": len(they_pass)}


def oport_routine():
    """Com o aviso ligado, no horário escolhido, todo dia ou a cada tantos dias: confere o Tesouro e as páginas e avisa
    o que passou."""
    while True:
        try:
            d = store.read_correctly()
            due_dates.due_time(d)  # A conta e o investimento que vencem
            if oport_on(d) and d["ajustes"]["op_aviso"] and is_opportunity_notice_time(d) and opportunity_notice_day(d, oport_read().get("dia")):
                start_opportunities(notify=True, wait=True)
            promotions.promos_turn(d)  # As assinaturas em promoção no mesmo horário (e a cada tantos dias)
            notify_again(d)
            pending_notices.retry_waiting()
            benefits.ben_auto_turn(d)  # O Procurar sozinho dos benefícios
            work_hours.notice_hours_turn(d)  # O aviso para lançar as horas do dia
        except store.DataError:
            pass  # os dados não abriram: a próxima volta tenta de novo
        except Exception as e:  # noqa: BLE001
            settings.log("Oportunidades:", e)
        time.sleep(60)
