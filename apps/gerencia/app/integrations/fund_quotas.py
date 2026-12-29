"""O valor dos fundos de investimento pela cota da CVM (integrations/cvm.py): ligar, procurar o fundo, buscar a cota uma vez por dia e pôr no
investimento a quantidade de cotas vezes ela. O dia do valor é o dia da cota, que chega com uns dias de atraso: dali para a frente vale o rendimento
que a pessoa pôs, como em qualquer valor antigo."""
import json
import os
import re
import threading
from datetime import datetime, timedelta

from data import store, tables
from integrations import cvm
from services import working_days
import settings
from shared import safe_files

# O que está ligado, a última cota de cada fundo da casa e o Last-Modified do arquivo. A lista de fundos do país, para a procura, se baixa de novo: fica
# fora do backup (config.yaml)
STATE_FILE = os.path.join(settings.DATA_DIR, "fundos.json")
LIST_FILE = os.path.join(settings.DATA_DIR, "cvm_fundos.txt")
LIST_DAYS = 30
FIRST_HOUR = 7  # a CVM refaz o arquivo de madrugada
RETRY_HOURS = 3
STOPPED_DAYS = 7  # dias úteis: em dezembro de 2026, 99 de cada 100 fundos tinham a cota dos últimos 7
MAX_FUNDS = 40
MAX_FOUND = 20
OFF = "A cota dos fundos está desligada: ligue em Mais › Configurações › Integrações › Cota dos fundos."
# Uma letra por uma letra: a posição no texto sem acento é a mesma do original
_PLAIN = str.maketrans("ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ", "AAAAAEEEEIIIIOOOOOUUUUCN")
_lock, _list_lock = threading.Lock(), threading.Lock()


def _read():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(s):
    safe_files.gravar(STATE_FILE, json.dumps(s, ensure_ascii=False))


def is_on():
    return _read().get("ligado") is True


def quantity(v):
    """Quantas cotas, com as 8 casas dos extratos (0 se não é um número que valha)."""
    if isinstance(v, bool):
        return 0.0
    try:
        n = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return 0.0
    return round(n, 8) if 0 < n < 1e12 else 0.0


def funds(d):
    """Os investimentos que são um fundo com CNPJ e cotas: [(investimento, (cnpj, subclasse), cotas)], até MAX_FUNDS fundos diferentes."""
    out, seen = [], set()
    for i in d.get("investimentos", []):
        cnpj, n = cvm.clean_cnpj(i.get("cnpj")), quantity(i.get("qtd"))
        key = (cnpj, cvm.clean_subclass(i.get("subclasse")))
        if i.get("tipo") != "fundo" or not cnpj or not n or (key not in seen and len(seen) >= MAX_FUNDS):
            continue
        seen.add(key)
        out.append((i, key, n))
    return out


def _name(key):
    return "/".join(x for x in key if x)


def apply(d, quotas):
    """Põe em cada fundo o valor pela cota guardada, com o dia dela. Devolve quantos mudaram."""
    changed = 0
    for i, key, n in funds(d):
        q = quotas.get(_name(key))
        if not isinstance(q, dict) or not q.get("preco"):
            continue
        new = {"valor": round(n * q["preco"], 2), "data_valor": q["em"], "cotacao": {"preco": q["preco"], "em": q["em"]}}
        if any(i.get(k) != v for k, v in new.items()):
            i.update(new)
            changed += 1
    return changed


def _stopped(quotas, mine, today=None):
    """[{chave, nome, em, dias}] dos fundos da casa sem cota nova há mais de STOPPED_DAYS dias úteis."""
    out = []
    for key, name in mine.items():
        days = working_days.since((quotas.get(key) or {}).get("em"), today)
        if days > STOPPED_DAYS:
            out.append({"chave": key, "nome": name, "em": quotas[key]["em"], "dias": days})
    return out


def state(d=None):
    """Para a tela: se está ligado, quantos fundos têm cota, os que a CVM não tem, os que pararam (e onde ver um fundo), quando foi e o que deu errado."""
    s = _read()
    mine = {_name(k): i.get("nome") or "" for i, k, _n in reversed(funds(d if d is not None else store.ler()))}
    quotas = s.get("cotas") or {}
    return {"ligado": s.get("ligado") is True, "fundos": len(mine), "sem_cota": [n for k, n in mine.items() if k in (s.get("faltam") or {}) and k not in quotas],
            "dia": max((quotas[k]["em"] for k in mine if k in quotas), default=""), "atualizado_em": s.get("em") or "", "erro": s.get("erro") or "",
            "paradas": _stopped(quotas, mine) if s.get("ligado") is True else [], "consulta": tables.address("cvm_fund_page")}


def _fetch(s, wanted, now):
    """Baixa o mês (e o anterior, para quem não apareceu nele) e guarda em s as cotas dos fundos da casa."""
    today, month = now.date().isoformat(), now.strftime("%Y-%m")
    quotas = {k: q for k, q in (s.get("cotas") or {}).items() if k in {_name(w) for w in wanted}}
    missing = {k: m for k, m in (s.get("faltam") or {}).items() if k in {_name(w) for w in wanted}}
    new = [w for w in wanted if _name(w) not in quotas and _name(w) not in missing]
    seen = s.get("arquivo") if isinstance(s.get("arquivo"), dict) and s["arquivo"].get("mes") == month else {}
    files = cvm.list_files(cvm.DAILY)
    address = cvm.daily_url(month, files)
    file, changed_at = cvm.download(address, "" if new else str(seen.get("mudou") or "")) if address else (None, "")
    if file:
        with file:
            quotas.update({_name(k): q for k, q in cvm.read_quotas(file, set(wanted), today).items()})
    absent = {w for w in wanted if _name(w) not in quotas and missing.get(_name(w)) != month}
    if absent:  # no começo do mês o arquivo dele não existe ou tem poucos fundos
        address = cvm.daily_url((now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m"), files)
        file = cvm.download(address)[0] if address else None
        if file:
            with file:
                quotas.update({_name(k): q for k, q in cvm.read_quotas(file, absent, today).items()})
    s.update(cotas=quotas, faltam={_name(w): month for w in wanted if _name(w) not in quotas}, arquivo={"mes": month, "mudou": changed_at})


def update(now=None):
    """Busca a cota de cada fundo da casa e põe o valor nos investimentos. Devolve o estado (com o erro, se houve)."""
    now = now or datetime.now()
    with _lock:
        s = _read()
        if s.get("ligado") is not True:
            raise ValueError(OFF)
        wanted = list(dict.fromkeys(k for _i, k, _n in funds(store.ler())))
        s["tentou"], s["erro"] = now.isoformat(timespec="seconds"), ""
        if wanted:
            try:
                _fetch(s, wanted, now)
                s["em"] = s["tentou"]
            except cvm.Erro as e:
                s["erro"] = str(e)
                settings.log("Cota dos fundos:", e)
        _write(s)
        with store.TRAVA:
            d = store.ler()
            if apply(d, s.get("cotas") or {}):
                d["rev"] = d["rev"] + 1  # a tela aberta vê o valor novo pelo /api/rev
                store.salvar(d, versao=False)
        return state(d)


def quietly():
    try:
        update()
    except Exception as e:  # noqa: BLE001
        settings.log("Cota dos fundos:", e)


def is_due(now=None):
    """Está na hora de buscar sozinho? Uma vez por dia, depois das 7h; sem resposta, de novo em 3 horas; um fundo novo, já."""
    now, s = now or datetime.now(), _read()
    if s.get("ligado") is not True:
        return False
    mine = {_name(k) for _i, k, _n in funds(store.ler())}
    if not mine:
        return False
    try:
        tried = datetime.fromisoformat(str(s.get("tentou") or "")).replace(tzinfo=None)
    except ValueError:
        return True
    if s.get("erro"):
        return now - tried > timedelta(hours=RETRY_HOURS)
    return bool(mine - set(s.get("cotas") or {}) - set(s.get("faltam") or {})) or (now.hour >= FIRST_HOUR and str(s.get("em") or "")[:10] != now.date().isoformat())


def _fund_list():
    """O texto com um fundo por linha (cnpj;subclasse;nome), baixado de novo a cada 30 dias. Sem resposta, vale o de antes."""
    with _list_lock:
        try:
            fresh = datetime.now().timestamp() - os.path.getmtime(LIST_FILE) < LIST_DAYS * 86400
        except OSError:
            fresh = None
        if not fresh:
            try:
                file, _ = cvm.download(cvm.registry_url(cvm.list_files(cvm.REGISTRY)))
                if not file:
                    raise cvm.Erro(cvm.NO_ANSWER)
                with file:
                    safe_files.gravar(LIST_FILE, "".join(f"{c};{s};{n}\n" for c, s, n in cvm.read_registry(file)))
            except cvm.Erro as e:
                if fresh is None:
                    raise
                settings.log("Lista de fundos:", e)
        with open(LIST_FILE, encoding="utf-8") as f:
            return f.read()


def search(text):
    """Os fundos com todas as palavras no nome, ou com o CNPJ que começa assim: {itens: [{cnpj, subclasse, nome}], mais}."""
    if not is_on():
        raise ValueError(OFF)
    text = str(text or "").strip()[:120]
    digits = re.sub(r"[\s./-]", "", text)
    if len(digits) < 3:
        raise ValueError("Escreva pelo menos 3 letras do nome ou o CNPJ.")
    whole = _fund_list()
    words = [] if digits.isdigit() else text.upper().translate(_PLAIN).split()
    found = []
    for line, plain in zip(whole.splitlines(), whole.translate(_PLAIN).upper().splitlines()):
        if plain.startswith(digits) if not words else all(w in plain[15:] for w in words):
            found.append(line)
            if len(found) > MAX_FOUND:
                break
    items = [dict(zip(("cnpj", "subclasse", "nome"), line.split(";", 2))) for line in found[:MAX_FOUND]]
    return {"itens": items, "mais": len(found) > MAX_FOUND}


def change(c):
    """{ligado}: liga ou desliga; {atualizar: true}: busca agora; {procurar}: os fundos com esse nome ou CNPJ."""
    if "procurar" in c:
        return search(c["procurar"])
    if c.get("atualizar") is True:
        return update()
    if not isinstance(c.get("ligado"), bool):
        raise ValueError("Diga se liga ou desliga.")
    with _lock:
        s = _read()
        s.update(ligado=c["ligado"], erro="")
        _write(s)
    if c["ligado"]:
        threading.Thread(target=quietly, daemon=True).start()
    return state()
