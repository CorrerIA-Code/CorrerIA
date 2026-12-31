"""O preço dos papéis, o câmbio e os feriados."""
import json
import os
import re
import threading
from datetime import date, datetime, timedelta

from integrations import brasilapi
from services import month_dates
from integrations import exchange_rates
from integrations import stock_quotes
from data import store
import settings
from shared import safe_files
import contextlib

# ---------------------------------------------------------------- senhas dos PDFs (faturas com senha)

# A chave da brapi e a última atualização ficam em /data/brapi.json (600; fora do gerencia.json: não vai nas exportações nem para a tela, que só vê o
# fim da chave). Os investimentos com código e quantidade (ticker, qtd) ficam com o valor do dia: quantidade × preço, de 6 em 6 horas nos dias de
# semana.
BRAPI_FILE = os.path.join(settings.DATA_DIR, "brapi.json")
QUOTES_HOURS = 6
SPARE = 20  # consultas que ficam para o Atualizar agora e para um papel novo
_quotes_lock = threading.Lock()


# A PTAX de venda do dia fica em /data/cambio.json; é buscada só quando alguém pede (a tela, uma ferramenta), no máximo uma vez a cada EXCHANGE_HOURS
EXCHANGE_FILE = os.path.join(settings.DATA_DIR, "cambio.json")
# Os feriados nacionais (por ano) e a lista oficial dos bancos, da BrasilAPI; sem internet, o month_dates.py e a lista daqui
HOLIDAYS_FILE = os.path.join(settings.DATA_DIR, "feriados.json")
BR_BANKS_FILE = os.path.join(settings.DATA_DIR, "bancos_br.json")
brasilapi.load_holidays(HOLIDAYS_FILE)
brasilapi.load_banks(BR_BANKS_FILE)


def brasilapi_refresh():
    """Na rotina: os feriados do ano (e, em dezembro, os do ano que vem) e, uma vez por mês, os bancos."""
    try:
        if brasilapi.refresh_holidays(HOLIDAYS_FILE):
            settings.log("BrasilAPI: feriados", ", ".join(str(a) for a in month_dates.HOLIDAYS))
        if brasilapi.refresh_banks(BR_BANKS_FILE):
            settings.log("BrasilAPI:", len(brasilapi.ITEM_LIST), "bancos")
    except OSError as e:
        settings.log("BrasilAPI:", e)
EXCHANGE_HOURS = 4
_exchange_lock = threading.Lock()


def exchange_state(fetch=True):
    """{moedas: {USD: {valor, data},...}, buscado_em}: a PTAX guardada, buscada de novo quando ficou velha."""
    with _exchange_lock:
        c = safe_files.read_dict(EXCHANGE_FILE)
        currencies = {k: v for k, v in (c.get("moedas") or {}).items() if k in exchange_rates.CURRENCIES and isinstance(v, dict) and v.get("valor")}
        stale = True
        with contextlib.suppress(ValueError):
            stale = datetime.now() - datetime.fromisoformat(c.get("buscado_em") or "") > timedelta(hours=EXCHANGE_HOURS)
        if fetch and stale:
            currencies.update(exchange_rates.every_one())
            c = {"moedas": currencies, "buscado_em": settings.now_iso()[:19]}
            safe_files.write(EXCHANGE_FILE, json.dumps(c, ensure_ascii=False))
        return {"moedas": currencies, "buscado_em": c.get("buscado_em") or ""}


def _brapi_read():
    return safe_files.read_dict(BRAPI_FILE)


def _brapi_write(d):
    safe_files.write(BRAPI_FILE, json.dumps(d, ensure_ascii=False), 0o600)


def _brapi_quota(b, now=None):
    """{usadas, limite, restam, renova, real}. O limite é o que a brapi disse na última resposta (real); até ela dizer, só as consultas contadas aqui, com o limite None."""
    now, plan = now or datetime.now(), b.get("plano") if isinstance(b.get("plano"), dict) else {}
    limit, left = plan.get("limite"), plan.get("restam")
    if type(limit) is int and type(left) is int and 0 <= left <= limit > 0:
        renews = str(plan.get("renova") or "")
        if renews and renews <= now.isoformat(timespec="seconds"):  # a cota já voltou, e nenhuma consulta foi feita depois
            left, renews = limit, ""
        return {"usadas": limit - left, "limite": limit, "restam": left, "renova": renews, "real": True}
    month = settings.now_iso()[:7]
    c = b.get("cota") if isinstance(b.get("cota"), dict) and b["cota"].get("mes") == month else {}
    return {"usadas": int(c.get("usadas") or 0), "limite": None, "restam": None, "renova": "", "real": False}


def _pace(b, codes, now):
    """(de quanto em quanto tempo buscar, quantos códigos de cada vez): todos, de 6 em 6 horas ou mais devagar, para as consultas que restam chegarem até
    a cota voltar. Quando ela não dá nem para uma volta, um tanto por vez, em rodízio."""
    usual, quota = timedelta(hours=QUOTES_HOURS), _brapi_quota(b, now)
    if not quota["real"] or not quota["renova"]:
        return usual, codes
    until, left = datetime.fromisoformat(quota["renova"]) - now, max(0, quota["restam"] - SPARE)
    if not left:
        return max(usual, until), codes
    if left >= codes:
        return max(usual, until / (left // max(1, codes))), codes
    some = max(1, left // max(1, until // usual))
    return max(usual, until / (left // some)), some


def _in_turn(b, codes):
    """Os códigos na vez de cada um: o que nunca foi buscado e, depois, o de preço mais velho."""
    seen = b.get("vez") if isinstance(b.get("vez"), dict) else {}
    return sorted(dict.fromkeys(codes), key=lambda t: str(seen.get(t) or ""))


def _value_days(d):
    """[{codigo, em}]: de que dia é o valor de cada código, o mais velho primeiro."""
    days = {t: str(i.get("data_valor") or "")[:10] for i, t, _ in reversed(stock_quotes.papers(d))}
    return [{"codigo": t, "em": days[t]} for t in sorted(days, key=lambda t: (days[t], t))]


def _brapi_sum(b, n):
    month = settings.now_iso()[:7]
    c = b.get("cota") if isinstance(b.get("cota"), dict) and b["cota"].get("mes") == month else {"mes": month, "usadas": 0}
    c["usadas"] = int(c.get("usadas") or 0) + int(n)
    b["cota"] = c


def quotes_state(d=None):
    """Para a tela: se há chave (só o fim dela), quando foi a última atualização, o erro, a cota do mês e quantos investimentos têm código."""
    b, d = _brapi_read(), d if d is not None else store.load()
    tok = str(b.get("token") or "")
    return dict({"tem": bool(tok), "fim": ("••••" + tok[-4:]) if len(tok) >= 8 else ("••••" if tok else ""),
                 "atualizado_em": b.get("em") or "", "erro": b.get("erro") or "", "papeis": len(stock_quotes.papers(d))},
                **({"cota": _brapi_quota(b), "dias": _value_days(d)} if tok else {}))


def refresh_quotes(some=None):
    """Busca o preço de cada código (ou de some códigos, na vez deles) e põe o valor do dia nos investimentos. Devolve o estado (com o erro, se houve)."""
    with _quotes_lock:
        b = _brapi_read()
        tok = str(b.get("token") or "")
        if not tok:
            raise ValueError("Ponha a chave da brapi primeiro.")
        with store.LOCK:
            d = store.load()
        price_values, errors, done_list, plan = {}, [], 0, {}
        codes = _in_turn(b, [t for _, t, _ in stock_quotes.papers(d)])
        turns = {t: x for t, x in (b.get("vez") or {}).items() if t in codes}
        for t in codes[:some]:
            try:
                price_values[t] = stock_quotes.quote(t, tok, quota=plan)
                done_list += 1
            except stock_quotes.Err as e:
                errors.append(str(e))
                settings.log("Cotações:", e)
                if e.fatal:
                    break
            turns[t] = settings.now_iso()
        if price_values:
            with store.LOCK:
                d = store.load()
                if stock_quotes.apply(d, price_values, date.today().isoformat()):
                    d["rev"] = d["rev"] + 1  # a tela aberta vê o valor novo pelo /api/rev
                    store.save(d, version=False)
        if done_list:
            _brapi_sum(b, done_list)
        if plan:
            b["plano"] = plan
        b.update(em=settings.now_iso(), erro=errors[0] if errors else "", vez=turns)
        if str(_brapi_read().get("token") or "") == tok:  # a chave apagada (ou trocada) durante a busca não volta
            _brapi_write(b)
        return quotes_state(d)


def change_quotes(c):
    """{token}: confere a chave (com um papel da casa, ou um qualquer) e guarda; {apagar: true}: tira; {atualizar: true}: busca agora."""
    if c.get("apagar") is True:
        _brapi_write({})
        return quotes_state()
    if c.get("atualizar") is True:
        return refresh_quotes()
    tok = str(c.get("token") or "").strip()
    if not 8 <= len(tok) <= 200 or re.search(r"\s", tok):
        raise ValueError("Cole a chave da brapi (o token do painel dela).")
    with store.LOCK:
        d = store.load()
    # as ações de teste da brapi (PETR4, VALE3…) respondem sem chave: a conferência usa um papel da casa ou outro qualquer
    teste = next((t for _, t, _ in stock_quotes.papers(d)), "BBAS3")
    plan = {}
    try:
        stock_quotes.quote(teste, tok, quota=plan)
    except stock_quotes.Err as e:
        if e.fatal:
            raise ValueError(str(e) + " A chave não foi guardada.") from None
    b_new = {"token": tok, **({"plano": plan} if plan else {})}
    _brapi_sum(b_new, 1)
    _brapi_write(b_new)
    return refresh_quotes() if stock_quotes.papers(d) else quotes_state(d)


def quotes_without_error(some=None):
    try:
        refresh_quotes(some)
    except Exception as e:  # noqa: BLE001
        settings.log("Cotações:", e)


def live_quotes(now=None):
    """Quantos códigos buscar agora, sozinho (0: não está na hora)? Com chave e papéis, de 6 em 6 horas (ou mais devagar, com a cota curta); no fim de semana, só se nunca atualizou."""
    now = now or datetime.now()
    b = _brapi_read()
    codes = {t for _, t, _ in stock_quotes.papers(store.load())}
    if not b.get("token") or not codes:
        return 0
    try:
        last = datetime.fromisoformat(str(b.get("em") or "")).replace(tzinfo=None)
    except ValueError:
        return len(codes)
    pause, some = _pace(b, len(codes), now)
    return some if now.weekday() < 5 and now - last > pause else 0
