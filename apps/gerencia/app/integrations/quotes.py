"""O preço dos papéis, o câmbio e os feriados."""
import json
import os
import re
import threading
from datetime import date, datetime, timedelta

from integrations import brasilapi
from services import calc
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
BRAPI_ARQ = os.path.join(settings.DATA_DIR, "brapi.json")
COTACOES_HORAS = 6
SPARE = 20  # consultas que ficam para o Atualizar agora e para um papel novo
_cotacoes_trava = threading.Lock()


# A PTAX de venda do dia fica em /data/cambio.json; é buscada só quando alguém pede (a tela, uma ferramenta), no máximo uma vez a cada CAMBIO_HORAS
CAMBIO_ARQ = os.path.join(settings.DATA_DIR, "cambio.json")
# Os feriados nacionais (por ano) e a lista oficial dos bancos, da BrasilAPI; sem internet, o calc.py e a lista daqui
FERIADOS_ARQ = os.path.join(settings.DATA_DIR, "feriados.json")
BANCOS_BR_ARQ = os.path.join(settings.DATA_DIR, "bancos_br.json")
brasilapi.carregar_feriados(FERIADOS_ARQ)
brasilapi.carregar_bancos(BANCOS_BR_ARQ)


def brasilapi_atualizar():
    """Na rotina: os feriados do ano (e, em dezembro, os do ano que vem) e, uma vez por mês, os bancos."""
    try:
        if brasilapi.atualizar_feriados(FERIADOS_ARQ):
            settings.log("BrasilAPI: feriados", ", ".join(str(a) for a in calc.FERIADOS))
        if brasilapi.atualizar_bancos(BANCOS_BR_ARQ):
            settings.log("BrasilAPI:", len(brasilapi.LISTA), "bancos")
    except OSError as e:
        settings.log("BrasilAPI:", e)
CAMBIO_HORAS = 4
_cambio_trava = threading.Lock()


def cambio_estado(buscar=True):
    """{moedas: {USD: {valor, data},...}, buscado_em}: a PTAX guardada, buscada de novo quando ficou velha."""
    with _cambio_trava:
        try:
            with open(CAMBIO_ARQ, encoding="utf-8") as f:
                c = json.load(f)
        except (OSError, ValueError):
            c = {}
        c = c if isinstance(c, dict) else {}
        moedas = {k: v for k, v in (c.get("moedas") or {}).items() if k in exchange_rates.MOEDAS and isinstance(v, dict) and v.get("valor")}
        velho = True
        with contextlib.suppress(ValueError):
            velho = datetime.now() - datetime.fromisoformat(c.get("buscado_em") or "") > timedelta(hours=CAMBIO_HORAS)
        if buscar and velho:
            moedas.update(exchange_rates.todas())
            c = {"moedas": moedas, "buscado_em": settings.agora_iso()[:19]}
            safe_files.gravar(CAMBIO_ARQ, json.dumps(c, ensure_ascii=False))
        return {"moedas": moedas, "buscado_em": c.get("buscado_em") or ""}


def _brapi_ler():
    try:
        with open(BRAPI_ARQ, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _brapi_gravar(d):
    safe_files.gravar(BRAPI_ARQ, json.dumps(d, ensure_ascii=False), 0o600)


def _brapi_cota(b, now=None):
    """{usadas, limite, restam, renova, real}. O limite é o que a brapi disse na última resposta (real); até ela dizer, só as consultas contadas aqui, com o limite None."""
    now, plan = now or datetime.now(), b.get("plano") if isinstance(b.get("plano"), dict) else {}
    limit, left = plan.get("limite"), plan.get("restam")
    if type(limit) is int and type(left) is int and 0 <= left <= limit > 0:
        renews = str(plan.get("renova") or "")
        if renews and renews <= now.isoformat(timespec="seconds"):  # a cota já voltou, e nenhuma consulta foi feita depois
            left, renews = limit, ""
        return {"usadas": limit - left, "limite": limit, "restam": left, "renova": renews, "real": True}
    mes = settings.agora_iso()[:7]
    c = b.get("cota") if isinstance(b.get("cota"), dict) and b["cota"].get("mes") == mes else {}
    return {"usadas": int(c.get("usadas") or 0), "limite": None, "restam": None, "renova": "", "real": False}


def _pause(b, codes, now):
    """De quanto em quanto tempo buscar: de 6 em 6 horas ou mais devagar, para as consultas que restam chegarem até a cota voltar."""
    usual, quota = timedelta(hours=COTACOES_HORAS), _brapi_cota(b, now)
    if not quota["real"] or not quota["renova"]:
        return usual
    until, rounds = datetime.fromisoformat(quota["renova"]) - now, max(0, quota["restam"] - SPARE) // max(1, codes)
    return max(usual, until / rounds) if rounds else max(usual, until)


def _brapi_somar(b, n):
    mes = settings.agora_iso()[:7]
    c = b.get("cota") if isinstance(b.get("cota"), dict) and b["cota"].get("mes") == mes else {"mes": mes, "usadas": 0}
    c["usadas"] = int(c.get("usadas") or 0) + int(n)
    b["cota"] = c


def cotacoes_estado(d=None):
    """Para a tela: se há chave (só o fim dela), quando foi a última atualização, o erro, a cota do mês e quantos investimentos têm código."""
    b = _brapi_ler()
    tok = str(b.get("token") or "")
    return dict({"tem": bool(tok), "fim": ("••••" + tok[-4:]) if len(tok) >= 8 else ("••••" if tok else ""),
                 "atualizado_em": b.get("em") or "", "erro": b.get("erro") or "", "papeis": len(stock_quotes.papeis(d if d is not None else store.ler()))},
                **({"cota": _brapi_cota(b)} if tok else {}))


def atualizar_cotacoes():
    """Busca o preço de cada código e põe o valor do dia nos investimentos. Devolve o estado (com o erro, se houve)."""
    with _cotacoes_trava:
        b = _brapi_ler()
        tok = str(b.get("token") or "")
        if not tok:
            raise ValueError("Ponha a chave da brapi primeiro.")
        with store.TRAVA:
            d = store.ler()
        precos, erros, feitas, plan = {}, [], 0, {}
        for t in dict.fromkeys(t for _, t, _ in stock_quotes.papeis(d)):
            try:
                precos[t] = stock_quotes.cotacao(t, tok, quota=plan)
                feitas += 1
            except stock_quotes.Erro as e:
                erros.append(str(e))
                settings.log("Cotações:", e)
                if e.fatal:
                    break
        if precos:
            with store.TRAVA:
                d = store.ler()
                if stock_quotes.aplicar(d, precos, date.today().isoformat()):
                    d["rev"] = d["rev"] + 1  # a tela aberta vê o valor novo pelo /api/rev
                    store.salvar(d, versao=False)
        if feitas:
            _brapi_somar(b, feitas)
        if plan:
            b["plano"] = plan
        b.update(em=settings.agora_iso(), erro=erros[0] if erros else "")
        _brapi_gravar(b)
        return cotacoes_estado(d)


def cotacoes_mudar(c):
    """{token}: confere a chave (com um papel da casa, ou um qualquer) e guarda; {apagar: true}: tira; {atualizar: true}: busca agora."""
    if c.get("apagar") is True:
        _brapi_gravar({})
        return cotacoes_estado()
    if c.get("atualizar") is True:
        return atualizar_cotacoes()
    tok = str(c.get("token") or "").strip()
    if not 8 <= len(tok) <= 200 or re.search(r"\s", tok):
        raise ValueError("Cole a chave da brapi (o token do painel dela).")
    with store.TRAVA:
        d = store.ler()
    # as ações de teste da brapi (PETR4, VALE3…) respondem sem chave: a conferência usa um papel da casa ou outro qualquer
    teste = next((t for _, t, _ in stock_quotes.papeis(d)), "BBAS3")
    plan = {}
    try:
        stock_quotes.cotacao(teste, tok, quota=plan)
    except stock_quotes.Erro as e:
        if e.fatal:
            raise ValueError(str(e) + " A chave não foi guardada.") from None
    b_novo = {"token": tok, **({"plano": plan} if plan else {})}
    _brapi_somar(b_novo, 1)
    _brapi_gravar(b_novo)
    return atualizar_cotacoes() if stock_quotes.papeis(d) else cotacoes_estado(d)


def cotacoes_sem_erro():
    try:
        atualizar_cotacoes()
    except Exception as e:  # noqa: BLE001
        settings.log("Cotações:", e)


def cotacoes_na_hora(agora=None):
    """Está na hora de atualizar sozinho? Com chave e papéis, de 6 em 6 horas (ou mais devagar, com a cota curta); no fim de semana, só se nunca atualizou."""
    agora = agora or datetime.now()
    b = _brapi_ler()
    codes = {t for _, t, _ in stock_quotes.papeis(store.ler())}
    if not b.get("token") or not codes:
        return False
    try:
        ult = datetime.fromisoformat(str(b.get("em") or "")).replace(tzinfo=None)
    except ValueError:
        return True
    return agora.weekday() < 5 and agora - ult > _pause(b, len(codes), agora)
