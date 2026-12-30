"""BrasilAPI: os feriados nacionais e a lista oficial dos bancos (código, ISPB e nome), guardados em /data. A lista serve para escolher o
banco no cadastro e para reconhecê-lo num extrato ou num Pix. O app nunca depende da internet para isso: sem resposta, os feriados saem
da conta do calc.py, e os bancos, da lista pequena do known_banks.py."""
import http.client
import json
import os
import re
import threading
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta

from services import calc, known_banks

BASE = os.environ.get("GERENCIA_BRASILAPI", "")  # só para testes, no lugar do da tabela
BANKS_DAYS = 30        # a lista dos bancos é buscada de novo uma vez por mês
RETRY_HOURS = 6        # depois de uma falha, espera este tanto para tentar de novo
MAX_BANKS = 2000


def _commons():
    return [{"codigo": b["codigo"], "ispb": b["ispb"], "nome": b["nome"], "oficial": "", "comum": True} for b in known_banks.rows()]


ITEM_LIST = _commons()  # a que vale agora (load_banks, refresh_banks e use_table trocam)
_lock = threading.Lock()


class Err(Exception):
    pass


def _get(full_path, timeout=15, base=None):
    from data import tables  # aqui dentro: o tables lê este arquivo
    req = urllib.request.Request(f"{base or BASE or tables.address('brasilapi')}{full_path}", headers={"Accept": "application/json", "User-Agent": "GerencIA/1.0 (Home Assistant)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(3_000_000).decode("utf-8", "replace"))
    except (OSError, ValueError, http.client.HTTPException) as e:
        raise Err(f"A BrasilAPI não respondeu: {e}") from e


def _norm(t):
    t = unicodedata.normalize("NFD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def _read(file):
    try:
        with open(file, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(file, d):
    tmp = f"{file}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, file)


def _early(iso, hour_list):
    """True se o carimbo é de menos de `horas` atrás."""
    try:
        return datetime.now() - datetime.fromisoformat(str(iso or "")) < timedelta(hours=hour_list)
    except ValueError:
        return False


# ---------------------------------------------------------------- feriados

def api_holidays(year, **kw):
    """{AAAA-MM-DD: nome} dos feriados nacionais do ano, pela BrasilAPI."""
    d = _get(f"/feriados/v1/{int(year)}", **kw)
    out = {}
    for x in d if isinstance(d, list) else []:
        dt, name = str((x or {}).get("date") or "") if isinstance(x, dict) else "", str((x or {}).get("name") or "").strip() if isinstance(x, dict) else ""
        if re.fullmatch(rf"{int(year)}-\d\d-\d\d", dt) and name and dt not in out:
            out[dt] = name[:60]
    if len(out) < 5:
        raise Err("A BrasilAPI não trouxe os feriados.")
    return dict(sorted(out.items()))


def years_needed(today):
    """O ano de hoje e, em dezembro, o que vem."""
    return [today.year] + ([today.year + 1] if today.month == 12 else [])


def load_holidays(file):
    """Põe os anos guardados em calc.FERIADOS."""
    years = _read(file).get("anos")
    calc.HOLIDAYS = {int(a): l for a, l in (years.items() if isinstance(years, dict) else [])
                     if re.fullmatch(r"\d{4}", str(a)) and isinstance(l, dict) and l}
    return calc.HOLIDAYS


def refresh_holidays(file, today=None, base=None):
    """Busca uma vez cada ano que falta (o de hoje e, em dezembro, o próximo); falhou, tenta de novo depois de RETRY_HOURS.
    Devolve os anos buscados agora."""
    today = today or date.today()
    with _lock:
        c = _read(file)
        years = c.get("anos") if isinstance(c.get("anos"), dict) else {}
        still_missing = [a for a in years_needed(today) if not years.get(str(a))]
        if not still_missing or _early(c.get("falhou_em"), RETRY_HOURS):
            return []
        done, failed = [], False
        for a in still_missing:
            try:
                years[str(a)] = api_holidays(a, base=base)
                done.append(a)
            except Err:
                failed = True
        c = {"anos": {k: years[k] for k in sorted(years)[-6:]}, "buscado_em": datetime.now().isoformat(timespec="seconds")}
        if failed:
            c["falhou_em"] = c["buscado_em"]
        _write(file, c)
    load_holidays(file)
    return done


def screen_holidays(today=None):
    """{ano: {data: nome}} do ano passado ao próximo, como a tela recebe (o que veio da BrasilAPI)."""
    today = today or date.today()
    return {str(a): calc.HOLIDAYS[a] for a in range(today.year - 1, today.year + 2) if a in calc.HOLIDAYS}


def next_holidays(today=None, n=5):
    """[(data, nome)] dos próximos n feriados nacionais, a partir de hoje."""
    today = today or date.today()
    out = []
    for a in (today.year, today.year + 1):
        out += [(date.fromisoformat(k), v) for k, v in calc.year_holidays(a).items() if k >= today.isoformat()]
    return out[:n]


# ---------------------------------------------------------------- bancos

def _tidy(name):
    """O nome oficial (BCO DO BRASIL S.A.) do jeito de ler: Banco do Brasil S.A.; as siglas ficam."""
    pal = []
    for i, p in enumerate(str(name or "").replace("BCO ", "BANCO ").split()):
        low = p.lower()
        if low in ("do", "da", "de", "dos", "das", "e") and i:
            pal.append(low)
        elif len(p.strip(".-/")) <= 3 or any(ch.isdigit() for ch in p) or "." in p.strip("."):
            pal.append(p)
        else:
            pal.append(p[:1].upper() + p[1:].lower())
    return " ".join(pal)[:60]


def api_banks(**kw):
    """[{codigo, ispb, nome, oficial}] pela BrasilAPI (só os que têm código); o nome dos comuns é o amigável."""
    d = _get("/banks/v1", timeout=kw.pop("timeout", 30), **kw)
    out, seen_items, friendly = [], set(), known_banks.friendly()
    for x in d[:MAX_BANKS] if isinstance(d, list) else []:
        if not isinstance(x, dict) or isinstance(x.get("code"), bool) or not isinstance(x.get("code"), int) or not 0 < x["code"] < 1000:
            continue
        code_id, ispb = f"{x['code']:03d}", re.sub(r"\D", "", str(x.get("ispb") or ""))[:8].zfill(8)
        official = str(x.get("name") or x.get("fullName") or "").strip()[:80]
        if code_id in seen_items or not official:
            continue
        seen_items.add(code_id)
        out.append({"codigo": code_id, "ispb": ispb, "nome": friendly.get(code_id) or _tidy(official), "oficial": official, "comum": code_id in friendly})
    if len(out) < 20:
        raise Err("A BrasilAPI não trouxe os bancos.")
    return sorted(out, key=lambda b: b["codigo"])


def load_banks(file):
    """Põe em LISTA a lista guardada (ou a pequena daqui)."""
    global ITEM_LIST
    ls = _read(file).get("bancos")
    ok = [b for b in ls if isinstance(b, dict) and re.fullmatch(r"\d{3}", str(b.get("codigo") or "")) and b.get("nome")] if isinstance(ls, list) else []
    ITEM_LIST = _with_friendly(ok) if ok else _commons()
    return ITEM_LIST


def _with_friendly(banks):
    """A lista com o nome amigável da tabela de agora: a que está guardada tem o do dia em que veio."""
    friendly = known_banks.friendly()
    return [{**b, "nome": friendly.get(b["codigo"]) or (_tidy(b["oficial"]) if b.get("oficial") else b["nome"]), "comum": b["codigo"] in friendly} for b in banks]


def use_table(data):
    """A tabela dos bancos comuns mudou."""
    global ITEM_LIST
    known_banks.use_table(data)
    ITEM_LIST = _with_friendly(ITEM_LIST) if any(b.get("oficial") for b in ITEM_LIST) else _commons()


def refresh_banks(file, base=None):
    """Busca a lista uma vez por mês (falhou: de novo depois de RETRY_HOURS). True se buscou agora."""
    with _lock:
        c = _read(file)
        if (c.get("bancos") and _early(c.get("buscado_em"), BANKS_DAYS * 24)) or _early(c.get("falhou_em"), RETRY_HOURS):
            return False
        try:
            c = {"bancos": api_banks(base=base), "buscado_em": datetime.now().isoformat(timespec="seconds")}
        except Err:
            c["falhou_em"] = datetime.now().isoformat(timespec="seconds")
            _write(file, c)
            return False
        _write(file, c)
    load_banks(file)
    return True


def by_code(code_id, item_list=None):
    """O banco da lista pelo código (1 a 3 dígitos: 1, 001, 077) ou pelo ISPB (8 dígitos); None se não há."""
    v = re.sub(r"\D", "", str(code_id or ""))
    if not v or len(v) not in (1, 2, 3, 8):
        return None
    item_list = ITEM_LIST if item_list is None else item_list
    if len(v) == 8:
        return next((b for b in item_list if b.get("ispb") == v), None)
    return next((b for b in item_list if b.get("codigo") == v.zfill(3)), None)


def per_name(name, item_list=None):
    """O banco da lista pelo nome: igual ao amigável ou ao oficial; senão o nome amigável de um comum dentro do nome
    («Inter da Ana»), o mais comprido. None se não há."""
    n = _norm(name)
    if not n:
        return None
    item_list = ITEM_LIST if item_list is None else item_list
    is_equal = next((b for b in item_list if n in (_norm(b.get("nome")), _norm(b.get("oficial")))), None)
    if is_equal:
        return is_equal
    inside = [b for b in item_list if b.get("comum") and re.search(rf"(^| ){re.escape(_norm(b['nome']))}( |$)", n)]
    return max(inside, key=lambda b: len(b["nome"])) if inside else None


def search_for(text, item_list=None, n=10):
    """Os bancos da lista pelo código, pelo ISPB ou por parte do nome (amigável ou oficial)."""
    item_list = ITEM_LIST if item_list is None else item_list
    t = _norm(text)
    if not t:
        return []
    if re.fullmatch(r"\d+", t.replace(" ", "")):
        b = by_code(t, item_list)
        return [b] if b else []
    pal = t.split()
    return [b for b in item_list if all(p in _norm(f"{b.get('nome')} {b.get('oficial')}") for p in pal)][:n]


def registered(banks, name="", code=""):
    """O banco cadastrado (de d["bancos"]) que é o da lista pelo código ou ISPB visto num extrato ou PIX, ou pelo nome
    oficial (BANCO INTER → o Inter cadastrado). None se não há."""
    official = by_code(code) if code else None
    official = official or (per_name(name) if name else None)
    if not official:
        return None
    for b in banks or []:
        if isinstance(b, dict) and (b.get("codigo") == official["codigo"] or (official.get("ispb") and b.get("ispb") == official["ispb"])):
            return b
    for b in banks or []:
        if isinstance(b, dict) and not b.get("codigo") and per_name(b.get("nome")) is not None and per_name(b.get("nome"))["codigo"] == official["codigo"]:
            return b
    return None


def row(b, registered_items=()):
    """077 · Inter (BANCO INTER) · ISPB 00416968 · cadastrado como «Inter da Ana»."""
    t = f"{b['codigo']} · {b['nome']}"
    if b.get("oficial") and _norm(b["oficial"]) != _norm(b["nome"]):
        t += f" ({b['oficial']})"
    if b.get("ispb"):
        t += f" · ISPB {b['ispb']}"
    my_one = registered(registered_items, code=b["codigo"])
    return t + (f" · cadastrado como «{my_one.get('nome')}»" if my_one else "")
