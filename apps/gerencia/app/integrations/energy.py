"""A conta de luz: o medidor, o preço do kWh e a conta por horário."""
import json
import os
import re
import threading
from datetime import date, datetime, timedelta

from services import aneel, peak_hours
from integrations import notify_gerencia as notices
from services import calc
from integrations import energy_meter
from integrations import shared_data
from ai import prompts, requests_gerencia as requests, usage
from data import store, tables
from integrations import apps, home_assistant
from services import investment_offers, savings_tips
import settings
from shared import ws_ha
from shared import safe_files
import contextlib

# A conta de luz pelo consumo. A escolha fica em /data/energia.json (o fixo, o medidor do Home Assistant, o preço do kWh, o percentual a mais e a
# última conta).
ENERGY_FILE = os.path.join(settings.DATA_DIR, "energia.json")
ENERGY_HOURS = 6
ENERGY_MOCK = os.environ.get("GERENCIA_ENERGIA_MOCK")  # só para testes: {"medidores": [...], "kwh": 120}
SENSOR_RE = re.compile(r"^sensor\.[a-z0-9_]{1,80}$")
# Uma trava só para o energia.json: quem muda lê de novo, muda o seu e grava com ela. A leitura do medidor, que pode demorar, fica fora:
# senão, desligar a Conta de luz durante a leitura voltaria ligada.
_energy_lock = threading.RLock()
ENERGY_CHOICE = ("ligado", "fixo", "sensor", "preco", "extra")  # o que a pessoa escolhe; a leitura do medidor não mexe
# A luz por horário compensa? O que veio da ANEEL fica no aneel.json; a escolha e a conta, no «hora» do energia.json
ANEEL = aneel.Aneel(os.path.join(settings.DATA_DIR, "aneel.json"), settings.log)
TARIFF_DAYS = 7  # de quanto em quanto tempo olha se a tarifa da distribuidora mudou
RETRY_HOUR = 3  # sem a resposta da ANEEL ou do medidor, tenta de novo depois de 3 horas


def _energy_read():
    try:
        with open(ENERGY_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _kwh_price():
    """O preço do kWh da Conta de luz que vai para os outros apps: um número maior que zero, ou nada."""
    price = _energy_read().get("preco")
    return price if isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0 else None


_kwh_published = {"v": None}  # o preço do kWh que está no correria.json


def _energy_write(c):
    safe_files.write(ENERGY_FILE, json.dumps(c, ensure_ascii=False))
    if (c.get("preco") or None) != _kwh_published["v"]:  # o preço mudou: o CorrerIA fica sabendo
        for publishes in (apps.publish_to_correria, apps.publish_integration):  # E o InventarIA, que conta o gasto de luz de cada item
            try:
                publishes()
            except Exception as e:  # noqa: BLE001 (o preço guardado não depende do arquivo dos outros apps)
                settings.log("Energia: não publiquei o preço do kWh:", e)


def _energy_mock():
    try:
        m = json.loads(ENERGY_MOCK) if ENERGY_MOCK else None
    except ValueError:
        m = None
    return m if isinstance(m, dict) else None


# O aparelho e a área (o cômodo) de cada medidor, num pedido só ao Home Assistant
ENERGY_WHERE = ("{% set ns = namespace(o={}) %}{% for e in ids %}{% set ns.o = dict(ns.o, **{e: "
                "[device_attr(e, 'name_by_user') or device_attr(e, 'name') or '', area_name(e) or '']}) %}{% endfor %}"
                "{{ ns.o | tojson }}")


def energy_where(ids):
    """{id: [aparelho, área]} dos medidores; sem a resposta, {} (os nomes ficam só com o nome do medidor)."""
    if not ids:
        return {}
    try:
        r = home_assistant.ha_request("POST", "/template", {"template": ENERGY_WHERE, "variables": {"ids": ids}})
        if isinstance(r, str):
            r = json.loads(r)
        return {k: v for k, v in r.items() if isinstance(v, list)} if isinstance(r, dict) else {}
    except Exception as e:  # noqa: BLE001
        settings.log("Energia: o aparelho e a área dos medidores:", e)
        return {}


def energy_meters():
    m = _energy_mock()
    if m is not None:
        return [x for x in m.get("medidores") or [] if isinstance(x, dict)]
    try:
        est = home_assistant.ha_request("GET", "/states")
    except Exception as e:  # noqa: BLE001
        settings.log("Energia: os medidores:", e)
        return []
    return energy_meter.meters(est, energy_where(energy_meter.meter_ids(est)))


def energy_kwh(sensor, now):
    """Quanto o medidor andou do dia 1 até agora (kWh), pelas estatísticas do Home Assistant; None sem nada."""
    m = _energy_mock()
    if m is not None:
        return m.get("kwh")
    return energy_meter.kwh_from_response(ws_ha.ask(settings.HA_WS, settings.TOKEN, energy_meter.request(sensor, now)), sensor)


def energy_auto():
    """O fixo que o consumo atualiza sozinho ('' com a Conta de luz desligada); a tela e o editar_lancamento travam o valor do mês dele até ser pago."""
    c = _energy_read()
    return str(c.get("fixo") or "") if c.get("ligado") is True else ""


def energy_state(d=None, meters=True):
    c = _energy_read()
    d = d if d is not None else store.load()
    # Os que valem neste mês ou depois (um fixo que acaba no fim do ano ainda vale), pelo nome; o escolhido fica
    ym = date.today().strftime("%Y-%m")
    recurrings = sorted(({"id": r["id"], "nome": r.get("descricao") or "Fixo"} for r in d.get("recorrencias", [])
                    if r.get("id") and r.get("tipo") != "receita" and (not r.get("fim") or str(r["fim"]) >= ym or r["id"] == c.get("fixo"))),
                   key=lambda x: calc._strip_accent(x["nome"]).lower())
    return {"ligado": c.get("ligado") is True, "fixo": c.get("fixo") or "", "sensor": c.get("sensor") or "", "preco": c.get("preco") or 0,
            "extra": c.get("extra") or 0, "onde": c.get("onde") or "", "tarifa": c.get("tarifa") or None, "ultimo": c.get("ultimo") or None,
            "erro": c.get("erro") or "", "fixos": recurrings, "medidores": energy_meters() if meters else [],
            "hora": _state_time(c), "bandeira": ANEEL.flag(fetch=False),
            "disponivel": bool(settings.TOKEN) or _energy_mock() is not None, "ia": usage.is_ai_enabled(d)}


def _state_time(c):
    h = c.get("hora") if isinstance(c.get("hora"), dict) else {}
    is_enabled = h.get("ligado") is True
    item_list = ANEEL.read().get("lista") or [] if is_enabled else []
    if item_list and h.get("de") and h["de"] not in item_list:  # a que mudou de nome depois de a lista ser lida
        item_list = [*item_list, h["de"]]
    table = tables.TABLES.table(tables.PEAK_HOURS)
    return {"ligado": is_enabled, "de": h.get("de") or "", "nome": peak_hours.name(h.get("de")), "ini": _peak_start(h), "lista": [{"id": x, "nome": peak_hours.name(x)} for x in item_list],
            "da_lista": peak_hours.hours(h.get("de"))[1], "propria": _own_start(h), "lida": table["updated"], "fonte": table["source"], "mudou": new_tariff(c),
            "conta": dict(h["conta"], vale=aneel.verdict(h["conta"])) if is_enabled and h.get("conta") else None, "erro": h.get("erro") or "" if is_enabled else ""}


def _own_start(h):
    """A pessoa escolheu a hora, no lugar da que veio na lista? As escolhas de antes não diziam: a que é diferente da lista é dela."""
    return h["propria"] is True if "propria" in h else bool(h.get("ini")) and h["ini"] != peak_hours.hours(h.get("de"))[1]


def _peak_start(h):
    """O começo da hora mais cara, em minutos: a da pessoa sempre ganha; sem ela, a da lista."""
    return (h.get("ini") or 0) if _own_start(h) else peak_hours.hours(h.get("de"))[1]


def new_tariff(c=None):
    """O dia em que a tarifa da distribuidora mudou, até a pessoa conferir a hora mais cara; "" sem nada novo. É na revisão da tarifa que a hora pode mudar."""
    c = _energy_read() if c is None else c
    h = c.get("hora") if isinstance(c.get("hora"), dict) else {}
    return h["vigencia"] if h.get("ligado") is True and h.get("de") and str(h.get("vigencia") or "") > str(h.get("conferida") or "9") else ""


def tariff_notice():
    """O aviso do Agora: {nome, desde}, ou None."""
    since = new_tariff()
    return {"nome": peak_hours.name(_energy_read()["hora"]["de"]), "desde": since} if since else None


def _keep_start_date(h, since):
    """O dia em que começou a tarifa que vale; a primeira que se lê de uma distribuidora já conta como conferida."""
    h["vigencia"] = since
    h.setdefault("conferida", since)


def _follow_new_name(h, code):
    """A distribuidora mudou de nome nos dados da ANEEL: a escolha segue o nome novo, com a hora mais cara que já valia."""
    if not code or code == h.get("de"):
        return
    start = _peak_start(h)
    if start and (_own_start(h) or not peak_hours.hours(code)[1]):
        h.update(ini=start, propria=True)
    h["de"] = code


def tariff_is_due():
    """Na rotina, uma vez por semana: a tarifa muda uma vez por ano, e o aviso não espera a conta do mês que vem."""
    h = _energy_read().get("hora") or {}
    return h.get("ligado") is True and bool(h.get("de")) and ANEEL._stale(ANEEL.read().get("precos_em"), TARIFF_DAYS * 24) and ANEEL._stale(h.get("tarifa_tentou"), RETRY_HOUR)


def check_tariff():
    code, since, name = _energy_read()["hora"]["de"], "", ""
    try:
        found = ANEEL.price_values(code)
        since, name = found["desde"], found.get("sigla")
    except aneel.Err as e:
        settings.log("Tarifa da distribuidora:", e)
    with _energy_lock:
        c = _energy_read()
        if (c.get("hora") or {}).get("de") == code:
            c["hora"]["tarifa_tentou"] = ANEEL.now().isoformat(timespec="seconds")
            if since:
                _keep_start_date(c["hora"], since)
            _follow_new_name(c["hora"], name)
            _energy_write(c)


def _request_time(c, now):
    """De que é a conta por horário: o medidor, o preço, a distribuidora, a hora e o mês; None com a escolha incompleta."""
    h = c.get("hora") or {}
    ini = _peak_start(h)
    ok = h.get("ligado") is True and h.get("de") and ini and c.get("sensor") and c.get("preco")
    return [c["sensor"], c["preco"], h["de"], ini, f"{now:%Y-%m}"] if ok else None


def energy_hours(sensor, now):
    """[(a hora, kWh)] dos últimos meses, pelas estatísticas do Home Assistant."""
    m = _energy_mock()
    r = {sensor: m.get("horas")} if m is not None else ws_ha.ask(settings.HA_WS, settings.TOKEN, aneel.request(sensor, now), 30)
    return aneel.hour_list(r, sensor)


def energy_by_hour(now=None):
    """Refaz os últimos meses com os preços oficiais e guarda a conta. Sem resposta, a de antes fica, se é da mesma escolha."""
    c = _energy_read()
    now = now or energy_meter.local_now()
    request = _request_time(c, now)
    if not request:
        return
    h, account, error, since, name = c["hora"], None, "", "", ""
    before, _, after = peak_hours.hours(h["de"])
    try:
        p = ANEEL.price_values(h["de"])
        since, name = p["desde"], p.get("sigla")
        rows = energy_hours(c["sensor"], now)
        account = aneel.compare(rows, float(c["preco"]), p, (ANEEL.flag() or {}).get("valor") or 0, (before, request[3], after), now.date())
        error = "" if account else "O medidor não tem nenhum mês inteiro guardado por hora."
    except aneel.NoPrice:
        error = "A ANEEL não tem o preço de hoje dessa distribuidora."
    except aneel.Err as e:
        settings.log("Luz por horário:", e)
        error = "A ANEEL não respondeu agora. O GerencIA tenta de novo sozinho."
    except Exception as e:  # noqa: BLE001
        settings.log("Luz por horário:", e)
        error = "Não consegui ler o medidor no Home Assistant agora."
    with _energy_lock:
        current = _energy_read()
        if _request_time(current, now) != request:  # a escolha mudou enquanto lia
            return
        h = current["hora"]
        if account:
            h.update(conta=account, pedido=request)
        elif (h.get("pedido") or [])[:4] != request[:4]:
            h.pop("conta", None)
        if since:
            _keep_start_date(h, since)
        _follow_new_name(h, name)
        h.update(erro=error, tentou=settings.now_iso())
        _energy_write(current)


def energy_live_hour(now=None):
    """Na rotina: o mês virou ou o preço do kWh mudou desde a última conta (e a última tentativa já tem 3 horas)."""
    c = _energy_read()
    request, h = _request_time(c, now or datetime.now()), c.get("hora") or {}
    if not request or h.get("pedido") == request:
        return False
    try:
        return (now or datetime.now()) - datetime.fromisoformat(str(h.get("tentou") or "")) > timedelta(hours=RETRY_HOUR)
    except ValueError:
        return True


def _change_time(c, body):
    """A chave, a distribuidora (já com as horas dela), a hora mais cara (vazia: a da lista) e a conferência da hora, no energia.json aberto por quem chama."""
    h = c["hora"] = c.get("hora") if isinstance(c.get("hora"), dict) else {}
    if "hora" in body:
        h["ligado"] = body["hora"] is True
    if "hora_de" in body:
        src = str(body["hora_de"] or "")
        if src and src not in (ANEEL.read().get("lista") or []):
            raise ValueError("Escolha uma distribuidora da lista.")
        for k in ("vigencia", "conferida", "tarifa_tentou"):
            h.pop(k, None)
        h.update(de=src, ini=0, propria=False)
    if "hora_ini" in body:
        n = 0 if body["hora_ini"] == "" and peak_hours.hours(h.get("de"))[1] else energy_meter.number(body["hora_ini"], peak_hours.FIRST, peak_hours.LAST)
        if n is None:
            raise ValueError("Escolha a hora mais cara, das 15h às 21h.")
        h.update(ini=int(n), propria=n > 0)
    if h.get("vigencia") and ("hora_ini" in body or body.get("hora_conferida") is True):
        h["conferida"] = h["vigencia"]


TARIFF_REQUEST = (
    "Busque na internet o preço atual da energia elétrica residencial (grupo B1, tarifa convencional) da distribuidora que "
    "atende {onde}, no Brasil. Quero o preço FINAL por kWh que a pessoa paga na conta: a tarifa homologada pela ANEEL (TE + TUSD) "
    "com o ICMS, o PIS e a COFINS e a bandeira tarifária deste mês. Se a fonte só traz a tarifa sem impostos, calcule o final e "
    "diga como. Responda só com JSON: {{\"preco_kwh\": número em reais com os impostos, \"sem_impostos\": número ou null, "
    "\"distribuidora\": \"nome\", \"bandeira\": \"verde, amarela ou vermelha\", \"como\": \"uma frase com a conta\", \"fonte\": \"endereço da página\"}}. "
    "Sem achar um valor de confiança, responda {{\"erro\": \"sem_tarifa\"}}.")


def energy_fetch_price(where):
    """Com a IA ligada: a IA de pesquisar na internet acha o preço do kWh com os impostos (a pessoa confere e pode mudar)."""
    d = store.load()
    if not usage.is_ai_enabled(d):
        raise ValueError("A IA está desligada: escreva o preço do kWh da sua conta de luz.")
    where = " ".join(str(where or "").split())[:80]
    if len(where) < 3:
        raise ValueError("Diga a cidade (ou a distribuidora), como Campinas, SP.")
    if settings.IA_MOCK:
        usage.record_usage("energia", "ai_task.simulada", 400, 200, 0, 0.5, "ok")
        data = {"preco_kwh": 0.98, "sem_impostos": 0.76, "distribuidora": "Distribuidora Exemplo", "bandeira": "verde",
                 "como": "0,76 com os impostos de exemplo", "fonte": "https://exemplo.invalid/tarifas"}
    else:
        payload = {"task_name": "GerencIA: Preço da energia (kWh)", "instructions": TARIFF_REQUEST.format(onde=where)}
        research = requests.ai_research(d, payload)  # Pelo CorrerIA, com o pesquisar
        try:
            data = prompts.extract_json(((requests.ai_call("energia", payload, 0, do_research=research) or {}).get("service_response") or {}).get("data"))
        except home_assistant.HaError as e:
            raise ValueError(str(e)) from None
        except ValueError:
            data = None
    p = energy_meter.number((data or {}).get("preco_kwh"), 0.05, 10) if isinstance(data, dict) else None
    if not p:
        raise ValueError("A IA não achou o preço do kWh com confiança: escreva o da sua conta de luz (o total dividido pelos kWh).")
    source = str(data.get("fonte") or "")[:300]
    with _energy_lock:
        c = _energy_read()
        c.update(onde=where, preco=round(p, 4), tarifa={"distribuidora": str(data.get("distribuidora") or "")[:60], "bandeira": str(data.get("bandeira") or "")[:20],
                                                      "sem_impostos": energy_meter.number(data.get("sem_impostos"), 0.05, 10), "como": str(data.get("como") or "")[:200],
                                                      "fonte": source if source.startswith("https://") else "", "em": settings.now_iso()})
        _energy_write(c)
    return refresh_energy() if c.get("ligado") else energy_state()


def refresh_energy(now=None):
    """Lê o consumo do mês e põe a projeção no fixo do mês (se ainda não foi pago); guarda o atual e o projetado. A
    escolha mudou enquanto o medidor era lido (desligou, outro fixo, outro preço): essa leitura não vale, e nada muda."""
    c = _energy_read()
    if c.get("ligado") is not True:
        return energy_state()
    now = now or energy_meter.local_now()
    ym = f"{now.year:04d}-{now.month:02d}"
    error, account, paid = "", None, False
    try:
        kwh = energy_kwh(c.get("sensor") or "", now)
    except Exception as e:  # noqa: BLE001
        settings.log("Energia:", e)
        kwh, error = None, "Não consegui ler o medidor no Home Assistant agora."
    if kwh is None:
        error = error or "O medidor ainda não tem consumo guardado neste mês."
    else:
        account = energy_meter.account(float(kwh), float(c.get("preco") or 0), float(c.get("extra") or 0), now)
    with _energy_lock:
        current = _energy_read()
        if any(current.get(k) != c.get(k) for k in ENERGY_CHOICE):
            account = error = None
        if account:
            with store.LOCK:
                d = store.load()
                r = next((x for x in d.get("recorrencias", []) if x.get("id") == c.get("fixo")), None)
                if not r or not calc.active_in(r, ym):
                    error = "O fixo escolhido não existe mais (ou não vale neste mês)."
                else:
                    x = next((y for y in d["lancamentos"] if y.get("recorrencia") == r["id"] and y.get("competencia") == ym), None)
                    paid = bool(x and (x.get("pago") or x.get("pulado")))
                    if not paid:
                        if not x:
                            o = next(o for o in calc.month_instances(d, ym) if o.get("recorrencia") == r["id"] and o.get("competencia") == ym)
                            x = shared_data._materialize(o, pago=False)
                            d["lancamentos"].append(x)
                        rest = re.sub(r"(?:^| · )?Energia: .*$", "", str(x.get("obs") or "")).strip(" ·")
                        new_obs = (rest + " · " if rest else "") + energy_meter.obs(account)
                        if x.get("valor") != account["projetado"] or x.get("obs") != new_obs:
                            x.update(valor=account["projetado"], obs=new_obs)
                            d["rev"] = d["rev"] + 1  # a tela aberta vê o valor novo pelo /api/rev
                            store.save(d, version=False)
            current["ultimo"] = dict(account, mes=ym, pago=paid)
        if error is not None:
            current.update(em=settings.now_iso(), erro=error)
            _energy_write(current)
    return energy_state()


def change_energy(body):
    """{atualizar: true} | {buscar_preco: true, onde} | os campos (ligado, fixo, sensor, preco, extra, onde): confere e guarda."""
    if body.get("atualizar") is True:
        energy_by_hour()
        return refresh_energy()
    if body.get("buscar_preco") is True:
        return energy_fetch_price(body.get("onde"))
    d = store.load()
    if body.get("hora") is True:
        try:
            ANEEL.item_list()  # fora da trava: vai à internet
        except aneel.Err as e:
            settings.log("Luz por horário:", e)
            raise ValueError("A ANEEL não respondeu agora. Tente de novo em alguns minutos.") from None
    with _energy_lock:  # dois pedidos seguidos (um campo e o Ligar) e a leitura do medidor não se atropelam
        c = _energy_read()
        if "fixo" in body:
            if body["fixo"] and not any(r.get("id") == body["fixo"] and r.get("tipo") != "receita" for r in d.get("recorrencias", [])):
                raise ValueError("Escolha um fixo que exista (a conta de luz).")
            c["fixo"] = str(body["fixo"] or "")
        if "sensor" in body:
            if body["sensor"] and not SENSOR_RE.match(str(body["sensor"])):
                raise ValueError("Escolha um medidor de energia do Home Assistant.")
            c["sensor"] = str(body["sensor"] or "")
        if "preco" in body:
            p = 0 if body["preco"] in ("", None, 0) else energy_meter.number(body["preco"], 0.01, 10)
            if p is None:
                raise ValueError("O preço do kWh fica entre R$ 0,01 e R$ 10,00.")
            c["preco"] = round(p, 4)
        if "extra" in body:
            e = 0 if body["extra"] in ("", None) else energy_meter.number(body["extra"], 0, 200)
            if e is None:
                raise ValueError("O percentual a mais vai de 0 a 200.")
            c["extra"] = round(e, 2)
        if "onde" in body:
            c["onde"] = " ".join(str(body["onde"] or "").split())[:80]
        if "ligado" in body:
            if body["ligado"] is True and not (c.get("fixo") and c.get("sensor") and c.get("preco")):
                raise ValueError("Antes de ligar, escolha o fixo, o medidor e o preço do kWh.")
            c["ligado"] = body["ligado"] is True
        if not (c.get("fixo") and c.get("sensor") and c.get("preco")):
            c["ligado"] = False
        if any(k in body for k in ("hora", "hora_de", "hora_ini", "hora_conferida")):
            _change_time(c, body)
        _energy_write(c)
    if _request_time(c, energy_meter.local_now()) != (c.get("hora") or {}).get("pedido"):
        energy_by_hour()
    return refresh_energy() if c.get("ligado") else energy_state(d)


def live_energy(now=None):
    c = _energy_read()
    if c.get("ligado") is not True:
        return False
    try:
        return (now or datetime.now()) - datetime.fromisoformat(str(c.get("em") or "")) > timedelta(hours=ENERGY_HOURS)
    except ValueError:
        return True


def energy_live_price(now=None):
    """Com a IA ligada, a cidade escrita e o A cada escolhido, a última busca (a do botão ou a sozinha, certa ou não) passou de en_cada dias."""
    d = store.load()
    each = d["ajustes"].get("en_cada") or 0
    if not each or not usage.is_ai_enabled(d):
        return False
    c = _energy_read()
    if len(str(c.get("onde") or "")) < 3:
        return False
    when = []
    for v in (c.get("preco_auto_em"), (c.get("tarifa") or {}).get("em")):
        with contextlib.suppress(ValueError):
            when.append(datetime.fromisoformat(str(v)))
    return not when or (now or datetime.now()) - max(when) >= timedelta(days=each)


def energy_price_auto():
    """A busca sozinha do preço do kWh (o mesmo Buscar o preço com IA da tela). Mudou (em centavos): o aviso vai para
    quem foi escolhido, com o de antes e o de agora. A hora da tentativa fica guardada antes, para um erro não repetir a
    busca a cada minuto. Devolve quantos celulares receberam o aviso."""
    with _energy_lock:
        c = _energy_read()
        before = float(c.get("preco") or 0)
        c["preco_auto_em"] = settings.now_iso()
        _energy_write(c)
    try:
        energy_fetch_price(c.get("onde"))
    except Exception as e:  # noqa: BLE001
        settings.log("Energia, o preço sozinho:", e)
        return 0
    c = _energy_read()
    now = float(c.get("preco") or 0)
    aj = store.load()["ajustes"]
    if not before or round(now, 2) == round(before, 2) or aj.get("en_aviso") is not True:
        return 0
    targets = investment_offers._phones_of(aj.get("en_para"))
    return savings_tips.TIP_NOTICES.submit(targets, notices.kwh_text(before, now, (c.get("tarifa") or {}).get("distribuidora")), "gerencia-kwh",
                         group="gerencia-kwh", channel="Conta de luz") if targets else 0


def energy_without_error():
    try:
        refresh_energy()
    except Exception as e:  # noqa: BLE001
        settings.log("Energia:", e)
