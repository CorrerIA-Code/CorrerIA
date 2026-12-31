"""As dicas de economia nas assinaturas: conferir os preços e avisar."""
from shared import browser_agent
from shared import central_ai
import json
import os
from shared import people_colors
import threading
import urllib.request
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from services import subscription_tips
from integrations import notify_gerencia as notices
from services import calc
from integrations import emails
from services import due_notices
from ai import prompts, requests_gerencia as requests, usage
from data import house, store
from integrations import bill_emails, central_bank, energy, home_assistant, page_browser
from services import benefits
import settings
from shared import ws_ha
from shared import safe_files

# ---------------------------------------------------------------- dicas de economia (assinaturas conferidas na origem)

TIPS_FILE = os.path.join(settings.DATA_DIR, "dicas.json")
SOURCES_MOCK = os.environ.get("GERENCIA_FONTES_MOCK")  # pasta com <id>.html, só para testes
FIXED_DOLLAR = os.environ.get("GERENCIA_DOLAR")         # só para testes
_verifying = threading.Event()
_tips_progress = {}  # A assinatura da vez e quantas faltam, enquanto confere
_conf_lock = threading.Lock()

SIMULATED_TIPS = {
    "nabucasa": {"planos": [
        {"plano": "Monthly", "moeda": "USD", "mensal": 6.5, "trecho_mensal": "$6.50 USD", "anual_total": 0, "anual_por_mes": 0, "trecho_anual": ""},
        {"plano": "Annual", "moeda": "USD", "mensal": 0, "trecho_mensal": "", "anual_total": 65, "anual_por_mes": 0, "trecho_anual": "$65.00 USD"}]},
    "spotify": {"planos": [
        {"plano": "Premium Individual", "moeda": "BRL", "mensal": 23.9, "trecho_mensal": "R$ 23,90 por 1 mês", "anual_total": 239, "trecho_anual": "R$ 239 por 1 ano"},
        {"plano": "Premium Duo", "moeda": "BRL", "mensal": 31.9, "trecho_mensal": "R$ 31,90 por 1 mês", "anual_total": 379, "trecho_anual": "R$ 379 por 1 ano"},
        {"plano": "Premium Família", "moeda": "BRL", "mensal": 40.9, "trecho_mensal": "R$ 40,90 por 1 mês", "anual_total": 490, "trecho_anual": "R$ 490 por 1 ano"},
        {"plano": "Premium Universitário", "moeda": "BRL", "mensal": 12.9, "trecho_mensal": "R$ 12,90 por 1 mês", "anual_total": 0, "trecho_anual": ""}]},
    "microsoft365": {"planos": [
        {"plano": "Microsoft 365 Personal", "moeda": "BRL", "mensal": 51, "trecho_mensal": "R$51,00/mês", "anual_total": 509, "trecho_anual": "R$509,00/ano"},
        {"plano": "Microsoft 365 Family", "moeda": "BRL", "mensal": 60, "trecho_mensal": "R$60,00/mês", "anual_total": 599, "trecho_anual": "R$599,00/ano"}]},
    # preço inventado de propósito: o app tem de recusar
    "claude": {"planos": [
        {"plano": "Pro", "moeda": "USD", "mensal": 20, "trecho_mensal": "$20 if billed monthly", "anual_total": 180, "trecho_anual": "$180 billed up front"}]},
}


def read_tips():
    return safe_files.read_dict(TIPS_FILE)


def fetch_page(serv):
    if SOURCES_MOCK:
        full_path = os.path.join(SOURCES_MOCK, serv["id"] + ".html")
        if not os.path.isfile(full_path):
            raise OSError("sem página de teste")
        with open(full_path, encoding="utf-8") as f:
            return f.read()
    req = urllib.request.Request(serv["url"], headers={
        "User-Agent": f"{browser_agent.computer()} GerencIA/{settings.VERSION}",
        "Accept": "text/html,application/xhtml+xml", "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.6"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read(4 * 1024 * 1024)
        cs = r.headers.get_content_charset() or "utf-8"
    return raw.decode(cs, "replace")


def is_ai_available(d):
    """Para ler texto basta qualquer IA com tarefa de IA (não precisa aceitar imagem)."""
    if settings.IA_MOCK:
        return True
    sel = requests.ai_entity(d)
    if central_ai.is_central(sel):  # O Claude ou o Gemini do CorrerIA, só enquanto o central.json lista
        return any(e["id"] == sel for e in requests.ai_hubs(d))
    if not settings.TOKEN:
        return False
    try:
        ents = requests.ai_entities(d)
    except home_assistant.HaError:
        return False
    return any(e["id"] == sel for e in ents) if sel else any(not e.get("central") for e in ents)


def ai_generate(d, name, instructions, timeout=180):
    payload = {"task_name": name, "instructions": instructions}
    ent = requests.ai_entity(d)
    if ent:
        payload["entity_id"] = ent
    res = requests.ai_call("precos", payload, 0, timeout=timeout)
    data = ((res or {}).get("service_response") or {}).get("data")
    if data is None:
        raise ValueError("A IA não devolveu resposta.")
    return data


def check_source(serv, d):
    base = {"conferido": date.today().isoformat(), "url": serv["url"], "planos": [], "status": "erro"}
    try:
        page = fetch_page(serv)
    except Exception as e:  # noqa: BLE001
        settings.log("Dicas: não abriu", serv["url"], e)
        return {**base, "status": "sem_acesso"}
    text = subscription_tips.html_text(page)
    excerpts = subscription_tips.price_excerpts(text)
    if not excerpts and usage.is_ai_enabled(d):  # os preços podem só aparecer num navegador
        ready, missing = page_browser.read_ready(serv["url"], "Dicas", page)
        if missing:
            return {**base, "status": "sem_navegador"}
        text = subscription_tips.html_text(ready) if ready else text
        excerpts = subscription_tips.price_excerpts(text)
    if not excerpts:
        return {**base, "status": "sem_precos"}
    if not usage.is_ai_enabled(d):
        return {**base, "status": "ia_desligada"}
    if not is_ai_available(d):
        return {**base, "status": "sem_ia"}
    try:
        if settings.IA_MOCK:
            data = SIMULATED_TIPS.get(serv["id"], {"planos": []})
            usage.record_usage("precos", "ai_task.simulada", len(excerpts), 400, 0, 0.6, "ok")
        else:
            data = ai_generate(d, "GerencIA: Conferir preço de assinatura", subscription_tips.prompt(serv, excerpts))
        plans, refused_items = subscription_tips.clear_plans(prompts.extract_json(data), text)
    except (home_assistant.HaError, ValueError) as e:
        settings.log("Dicas: IA em", serv["id"], e)
        return {**base, "status": "erro_ia"}
    if not plans:
        return {**base, "status": "nao_confere" if refused_items else "sem_precos"}
    return {**base, "status": "ok", "planos": plans}


def current_dollar(cache):
    today = date.today().isoformat()
    dl = dict(cache.get("dolar") or {})
    if FIXED_DOLLAR:
        return {"valor": float(FIXED_DOLLAR), "data": "teste", "buscado": today}
    if dl.get("buscado") == today and dl.get("valor"):
        return dl
    try:
        v, dt = central_bank.bcb_last(1)  # série 1 do SGS: dólar americano (venda)
        return {"valor": round(v, 4), "data": dt, "buscado": today}
    except Exception as e:  # noqa: BLE001
        settings.log("Dólar:", e)
        dl["buscado"] = today
        return dl


def user_subscriptions(d, today=None):
    """Assinaturas reconhecidas: fixos (recorrências) e cobranças que se repetem em meses diferentes."""
    today = today or date.today()
    out = []
    already_yearly = set()
    for r in d["recorrencias"]:
        serv = subscription_tips.identify(r.get("descricao")) if calc.months_recurring(r) >= 12 else None
        if serv and not r.get("fim"):
            already_yearly.add(serv["id"])
    for r in d["recorrencias"]:
        # fixo com data para acabar não é assinatura que continua
        if r.get("tipo") == "receita" or r.get("fim"):
            continue
        serv = subscription_tips.identify(r.get("descricao"))
        n = calc.months_recurring(r)
        if not serv or (n < 12 and serv["id"] in already_yearly):
            continue
        # A de 3 em 3 meses vale a média por mês e a de 2 em 2 anos, por ano: a tela e a conta falam por mês ou por ano
        out.append({"chave": f"r:{r.get('id')}", "rid": r.get("id"), "origem": "fixo", "servico": serv["id"],
                    "descricao": r.get("descricao", ""), "valor": round(calc.num(r.get("valor")) * (12 if n >= 12 else 1) / n, 2),
                    "freq_anual": n >= 12, "conta": r.get("conta", ""), "cartao": bool(r.get("cartao")),
                    "categoria": r.get("categoria", ""), "dia": int(calc.num(r.get("dia")) or 1)})
    covered_items = {s["servico"] for s in out} | already_yearly
    limit = (today - timedelta(days=100)).isoformat()
    groups = {}
    for l in d["lancamentos"]:
        if (l.get("tipo") == "receita" or l.get("pulado") or l.get("recorrencia") or l.get("ajuste")
                or str(l.get("data") or "") < limit):
            continue
        serv = subscription_tips.identify(l.get("descricao"))
        if serv and serv["id"] not in covered_items:
            groups.setdefault(serv["id"], []).append(l)
    for sid, ls in groups.items():
        ls.sort(key=lambda l: str(l.get("data")))
        if len({str(l.get("data"))[:7] for l in ls}) < 2:
            continue
        last = ls[-1]
        values = [calc.num(l.get("valor")) for l in ls[-3:]]
        if min(values) <= 0 or max(values) > 1.15 * min(values):
            continue  # valores muito diferentes: não parece a mesma mensalidade
        out.append({"chave": f"l:{sid}", "rid": None, "origem": "lancamentos", "servico": sid,
                    "descricao": last.get("descricao", ""), "valor": round(calc.num(last.get("valor")), 2), "freq_anual": False,
                    "conta": last.get("conta", ""), "cartao": bool(last.get("cartao")), "categoria": last.get("categoria", ""),
                    "dia": int(str(last.get("data"))[8:10] or 1)})
    return out


def _stale(source, force=False, days_ok=30):
    """O preço precisa ser conferido de novo? Um preço bom vale days_ok dias (a frequência do Conferir sozinho); um
    erro, 1 dia; no Conferir agora (forcar), só o conferido hoje fica."""
    if not source or not source.get("conferido"):
        return True
    try:
        days = (date.today() - date.fromisoformat(source["conferido"])).days
    except ValueError:
        return True
    if force:
        return not (source.get("status") == "ok" and days == 0)
    return days >= (days_ok if source.get("status") == "ok" else 1)


def tip_days(d):
    """De quantos em quantos dias o Conferir sozinho confere os preços: toda semana, a cada 15 dias, todo mês ou os do Outro."""
    f = d["ajustes"].get("dicas_freq")
    return settings.TIPS_FREQ.get(f) or house.days_or(f, 30)


def _check(force, manual=False):
    try:
        d = store.load()
        cache = read_tips()
        sources = cache.get("fontes") or {}
        stale_items = [sid for sid in sorted({s["servico"] for s in user_subscriptions(d) if not s["freq_anual"]})
                  if _stale(sources.get(sid), force, tip_days(d))]
        for i, sid in enumerate(stale_items):
            _tips_progress.update(atual=subscription_tips.BY_ID[sid]["curto"], feitos=i, total=len(stale_items))
            sources[sid] = check_source(subscription_tips.BY_ID[sid], d)
            settings.log("Dicas:", sid, sources[sid]["status"], len(sources[sid]["planos"]), "planos")
        cache["fontes"] = sources
        if any(p.get("moeda") == "USD" for f in sources.values() for p in f.get("planos", [])):
            cache["dolar"] = current_dollar(cache)
        cache["atualizado"] = settings.now_iso()
        os.makedirs(settings.DATA_DIR, exist_ok=True)
        safe_files.write(TIPS_FILE, json.dumps(cache, ensure_ascii=False, indent=1))
    except Exception as e:  # noqa: BLE001
        settings.log("Dicas:", e)
    finally:
        _tips_progress.clear()
        _verifying.clear()
    try:  # o que apareceu: avisa no celular (no Conferir agora, quem tocou já está vendo: só anota)
        notify_tips(store.load(), quiet=manual)
    except Exception as e:  # noqa: BLE001
        settings.log("Aviso de dicas:", e)


def start_check(force=False, manual=False):
    with _conf_lock:
        if _verifying.is_set():
            return False
        _verifying.set()
    threading.Thread(target=_check, args=(force, manual), daemon=True).start()
    return True


def tips_hour(d, now=None):
    """Já passou do horário de conferir sozinho hoje (Mais › Configurações › Opções › Dicas de economia)?"""
    now = now or datetime.now()
    h, m = (int(x) for x in d["ajustes"].get("dicas_hora", settings.DEFAULT_SETTINGS["dicas_hora"]).split(":"))
    return (now.hour, now.minute) >= (h, m)


def yearly_tips_on(d):
    """Os planos anuais, com a mesma conta da tela: a opção Dicas de economia e a IA, que confere o preço de cada um."""
    return d["ajustes"].get("dicas") is not False and usage.is_ai_enabled(d)


def tips_state(d, fire=True):
    if d["ajustes"].get("dicas") is False:
        return {"dicas": [], "assinaturas": [], "conferindo": False, "desligadas": True,
                "catalogo": [c["curto"] for c in subscription_tips.CATALOG], "dolar": None, "atualizado": None}
    cache = read_tips()
    sources = cache.get("fontes") or {}
    dollar = float(FIXED_DOLLAR) if FIXED_DOLLAR else (cache.get("dolar") or {}).get("valor")
    subs = user_subscriptions(d)
    # Conferir sozinho: uma assinatura nova é conferida logo; o preço conferido há mais tempo que a frequência escolhida
    # (toda semana, a cada 15 dias ou todo mês) e a procura do dia, a partir das 8h. Desligado, só no Conferir agora.
    auto = d["ajustes"].get("dicas_auto", True) is not False
    passed = tips_hour(d)
    fire = fire and auto and usage.is_ai_enabled(d)
    if fire and any(not sources.get(s["servico"]) or (passed and _stale(sources.get(s["servico"]), days_ok=tip_days(d))) for s in subs if not s["freq_anual"]):
        start_check()
    elif fire and passed and not _verifying.is_set() and str(cache.get("atualizado") or "")[:10] != datetime.now().date().isoformat():
        # nada para conferir na origem: a verificação do dia é procurar as assinaturas nos fixos e faturas
        cache["atualizado"] = settings.now_iso()
        try:
            os.makedirs(settings.DATA_DIR, exist_ok=True)
            safe_files.write(TIPS_FILE, json.dumps(cache, ensure_ascii=False, indent=1))
        except OSError as e:
            settings.log("Dicas:", e)
    item_list, tips = [], []
    for s in subs:
        serv = subscription_tips.BY_ID[s["servico"]]
        source = sources.get(s["servico"])
        av = {"status": "ja_anual"} if s["freq_anual"] else subscription_tips.rate(s["valor"], source, dollar)
        if av["status"] == "ia_desligada" and usage.is_ai_enabled(d):  # visto com a IA desligada; ligada de novo, ainda não foi conferido
            av = {"status": "pendente"}
        if av["status"] == "pendente" and _verifying.is_set():
            av["status"] = "conferindo"
        item = {**s, **av, "nome": serv["curto"], "fonte": serv["url"],
                "dominio": (urlparse(serv["url"]).hostname or "").replace("www.", ""),
                "conferido": (source or {}).get("conferido"), "texto": subscription_tips.TEXTS.get(av["status"], "")}
        item_list.append(item)
        if av["status"] == "ok":
            tips.append({"id": "anual:" + s["chave"], **item})
    tips.sort(key=lambda x: -x["economia_ano"])
    return {"dicas": tips, "assinaturas": item_list, "conferindo": _verifying.is_set(),
            **({"progresso": dict(_tips_progress)} if _tips_progress.get("total") else {}),
            "catalogo": [c["curto"] for c in subscription_tips.CATALOG], "dolar": cache.get("dolar") if not FIXED_DOLLAR else {"valor": dollar, "data": "teste"},
            "atualizado": cache.get("atualizado"), "auto": auto, "freq": d["ajustes"].get("dicas_freq", "mes")}


# ---------------------------------------------------------------- aviso das dicas no celular (como o aviso de prazos do ResolvIA)

TIP_NOTICES = notices.Notices(lambda m, full_path, body=None: home_assistant.ha_request(m, full_path, body, timeout=15),
                       lambda command: ws_ha.ask(settings.HA_WS, settings.TOKEN, command), settings.log)


def valid_tips(d, est=None):
    """As dicas de plano anual que o app mostra: as que economizam de verdade R$ 10 ou mais por ano (já descontando o
    que o dinheiro renderia, como no app) e não foram dispensadas, da maior para a menor. Com a IA desligada, nenhuma."""
    if not yearly_tips_on(d):
        return []
    est = est or tips_state(d, fire=False)
    outside = set(d["ajustes"].get("dicas_fora") or [])
    reserve = calc.income_reserve(d)
    out = []
    for x in est["dicas"]:
        if x["id"] in outside:
            continue
        real = calc.actual_economia(x["valor"], x["preco_anual"], reserve)["real"]
        if real >= 10:
            out.append({**x, "real": real})
    return sorted(out, key=lambda x: -x["real"])


def notify_tips(d, quiet=False):
    """Uma dica nova vai para os celulares de quem foi escolhido, uma vez cada. A que some é esquecida: volta a ser avisada se aparecer de
    novo. silencioso: só anota (o Conferir agora)."""
    aj = d["ajustes"]
    if not yearly_tips_on(d) or _verifying.is_set():
        return 0
    current = {x["id"]: x for x in valid_tips(d)}
    cache = read_tips()
    before = cache.get("avisadas") or {}
    new_list = [x for k, x in current.items() if k not in before]
    notified = {k: v for k, v in before.items() if k in current}
    sent = 0
    if new_list and aj.get("dicas_aviso") is True and not quiet:
        targets = []
        try:
            for person in TIP_NOTICES.people_list():
                if person["id"] in (aj.get("dicas_para") or []):
                    targets += [c for c in person["celulares"] if c not in targets]
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso de dicas: não consegui ver as pessoas da casa:", e)
            return 0  # tenta de novo na próxima volta
        sent = TIP_NOTICES.submit(targets, notices.tips_text(new_list), "gerencia-dicas") if targets else 0
        if aj.get("dicas_para") and not sent:
            return 0  # nenhum celular recebeu (o Home Assistant reiniciando): sem a marca, vai na próxima volta
    notified.update({x["id"]: date.today().isoformat() for x in new_list})
    if notified != before:
        cache["avisadas"] = notified
        try:
            safe_files.write(TIPS_FILE, json.dumps(cache, ensure_ascii=False, indent=1))
        except OSError as e:
            settings.log("Aviso de dicas:", e)
    return sent


def notice_people(user_id=None):
    """Quem pode receber o aviso: [{"id", "nome", "celular": tem celular, "eu": é quem está usando o app}]."""
    if not settings.TOKEN:
        raise home_assistant.HaError("Fora do Home Assistant não dá para avisar no celular.")
    colors = people_colors.read(settings.CRONOLOGIA_FILE)  # A cor de cada pessoa, a da CronologIA achada pelo nome; sem achar, sem cor
    return [dict({"id": p["id"], "nome": p["nome"], "celular": bool(p["celulares"]), "eu": bool(user_id) and p["user_id"] == user_id},
                 **({"cor": c} if (c := people_colors.color_of(p["nome"], colors)) else {})) for p in TIP_NOTICES.people_list(force=True)]


def testar_aviso(user_id, kind="dicas"):
    """Testar: o aviso agora, nos celulares de quem está usando o app (as dicas de agora ou um exemplo). tipo "email": o das faturas do e-mail, com a
    última fatura para conferir ou um exemplo."""
    if not settings.TOKEN:
        raise ValueError("Fora do Home Assistant não dá para avisar no celular.")
    me = next((p for p in TIP_NOTICES.people_list(force=True) if user_id and p["user_id"] == user_id), None)
    if not me:
        raise ValueError("Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    if not me["celulares"]:
        raise ValueError("Nenhum celular ligado a você.")
    if kind == "energia":  # O do preço do kWh, com o preço de agora
        c = energy._energy_read()
        p = float(c.get("preco") or 0.95)
        text = notices.kwh_text(p, round(p * 1.05, 4), (c.get("tarifa") or {}).get("distribuidora"))
        text["message"] = "Exemplo: " + text["message"]
        if not TIP_NOTICES.submit(me["celulares"], text, "gerencia-kwh-teste", group="gerencia-kwh", channel="Conta de luz"):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(me["celulares"])}
    if kind == "beneficios":  # O do Procurar sozinho, com o que está para conferir ou um exemplo
        ach = [(v.get("nome") or "Sem nome", [str(x.get("nome")) for x in v.get("beneficios") or [] if isinstance(x, dict) and x.get("nome")])
               for v in benefits.read_finds().values()]
        ach = [(n, ns) for n, ns in ach if ns]
        text = (notices.benefits_text([benefits.benefit_line(n, ns) for n, ns in ach], sum(len(ns) for _, ns in ach)) if ach else
                 {"title": "🎁 Benefícios novos para conferir", "message": "Nada novo para conferir agora. Quando a busca achar, o aviso vem assim."})
        if not TIP_NOTICES.submit(me["celulares"], text, "gerencia-beneficios-teste", group="gerencia-beneficios", channel="Benefícios",
                             full_path="/beneficios"):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(me["celulares"])}
    if kind == "horas":  # O das horas do dia
        if not TIP_NOTICES.submit(me["celulares"], notices.hours_text(), "gerencia-horas-teste", group="gerencia-horas", channel="Horas do dia",
                             full_path="/horas"):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(me["celulares"])}
    if kind in due_notices.SUBJECTS:  # O da conta ou o do investimento que vence, com o que há agora ou um exemplo
        a = due_notices.SUBJECTS[kind]
        o = due_notices.what_to_notify(kind, store.load(), date.today())
        if not TIP_NOTICES.submit(me["celulares"], o[0] if o else a["nada"], a["tag"] + "-teste", group=a["tag"], channel=a["canal"], full_path=a["caminho"]):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(me["celulares"])}
    if kind == "email":
        it = next((x for x in reversed(bill_emails.read_emails()["itens"]) if x.get("estado") == "conferir"), None)
        text = (notices.statements_text([{"de": emails.sender_name(it.get("de")), "resumo": bill_emails._statement_summary(it)}]) if it else
                 {"title": "📧 Fatura do e-mail para conferir", "message": "Nenhuma fatura para conferir agora. Quando chegar, o aviso vem assim."})
        if not TIP_NOTICES.submit(me["celulares"], text, "gerencia-email-teste", group="gerencia-email", channel="Faturas do e-mail"):
            raise ValueError("O aviso não chegou ao celular.")
        return {"enviados": len(me["celulares"])}
    d = store.load()
    tips = valid_tips(d)
    text = notices.tips_text(tips) if tips else {"title": "💡 Dicas de economia", "message": "Nenhuma dica agora. Quando aparecer, o aviso vem assim."}
    if not TIP_NOTICES.submit(me["celulares"], text, "gerencia-dicas-teste"):
        raise ValueError("O aviso não chegou ao celular.")
    return {"enviados": len(me["celulares"])}
