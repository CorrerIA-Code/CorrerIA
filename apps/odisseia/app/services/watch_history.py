"""Importar o que já vi. Lê o histórico da Netflix, o do Prime Video (o arquivo que a Amazon manda ou o do exportador da comunidade) e uma
lista qualquer (CSV, JSON, .zip ou texto colado), junta os episódios de cada série e diz em que episódio a casa parou; a Procura acha
cada um no TMDB, três pedidos por vez, e o por e o tirar põem e tiram da lista. O arquivo nunca vai para o disco."""
import csv
import io
import json
import math
import re
import secrets
import threading
import time
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone

from services import history_columns
from services import title_rules as R
from integrations import tmdb as T
from shared.text import fold_symbols
import contextlib

SOURCES = {"netflix": "Netflix", "prime": "Prime Video", "disney": "Disney+", "hbo": "HBO Max", "globoplay": "Globoplay", "apple": "Apple TV", "outro": "Outro"}
MAX_FILE = 30 * 1024 * 1024  # o que se manda, e cada planilha de dentro de um .zip
MAX_OPEN = 60 * 1024 * 1024  # as planilhas de um .zip somadas: um .zip pequeno que abre em gigas para aqui
MAX_NO_ZIP = 3000
MAX_SPREADSHEETS = 40
MAX_LINES = 60000
I_DID_NOT_READ = "Não achei títulos neste arquivo. Escolha a planilha do histórico (CSV, JSON ou o .zip)."
SEVERAL_PROFILES = "Este arquivo mistura os perfis da casa. Baixe o de um perfil só."
IS_HISTORY = re.compile(r"viewinghistory|viewingactivity|watchhistory|historico|assistid")
MONTHS = {m: i for i, l in enumerate(("jan", "fev feb", "mar", "abr apr", "mai may", "jun", "jul", "ago aug", "set sep", "out oct", "nov", "dez dec"), 1) for m in l.split()}
NUMBERS = {n: i for i, l in enumerate(("um one", "dois two", "tres three", "quatro four", "cinco five", "seis six", "sete seven", "oito eight", "nove nine", "dez ten"), 1) for n in l.split()}
_NUM = r"(\d{1,3}|" + "|".join(NUMBERS) + ")"
# «Temporada 2», «Parte 1», «Season One», «Minissérie»: o pedaço do nome que diz a temporada
SEASON = re.compile(r"^(?:(\d{1,3})[aª]? temporada|(?:temporada|season|series|parte|part|volume|vol\.?|livro|book|colecao|collection|t) ?" + _NUM + r"|minisserie|limited series|miniseries|serie limitada|temporada unica)$")
AT_END = re.compile(r"^(.*?\S)(\s*[-–—:,|]\s*|\s+)\(?((?:temporada|season)\s+\w+|\d{1,3}[ªa]\s+temporada)\)?$", re.I)
BADGES = re.compile(r"\s*[\[(](?:dublad[oa]|legendad[oa]|dubbed|subtitled|4k(?: uhd)?|uhd|hd)[\])]\s*$", re.I)
EPISODE = re.compile(r"^(?:episodio|episode|capitulo|chapter|ep\.?|parte|part|aula) ?" + _NUM + r"\b")
TEMP_EP = re.compile(r"^(.*?)[\s,:|–—-]*\b(?:[st](\d{1,2})\s*[:x.,-]?\s*e(?:p\.?)?\s*(\d{1,3})|(\d{1,2})x(\d{1,3}))\b[\s,:|–—-]*(.*)$", re.I)
WITH_YEAR = re.compile(r"^(.*\S)\s*[\[(]((?:19|20)\d\d)[\])]$")
NOISE = re.compile(r"^(?:episodios? assistidos?|episodes? watched|excluir .*historico.*|remover .*historico.*|delete .*history.*|remove .*history.*|ocultar .*|historico de exibicao|watch history)$")


def letters_only(s):
    """O nome para comparar: sem acento, maiúscula, pontuação nem espaço."""
    return re.sub(r"[^a-z0-9]", "", fold_symbols(str(s or "").replace("&", " e ")))


# ---------------------------------------------------------------- o arquivo

def texts(datum):
    """Os textos de um arquivo: o dele, ou os das planilhas de dentro do .zip (lidas na memória, com limite)."""
    if datum[:2] != b"PK":
        return [_text(datum)]
    out, total = [], 0
    try:
        with zipfile.ZipFile(io.BytesIO(datum)) as z:
            all_items = [i for i in z.infolist()[:MAX_NO_ZIP] if re.search(r"\.(?:csv|json)$", i.filename, re.I)]
            for i in ([i for i in all_items if IS_HISTORY.search(letters_only(i.filename))] or all_items)[:MAX_SPREADSHEETS]:
                with z.open(i) as f:
                    b = f.read(MAX_FILE + 1)
                total += len(b)
                if len(b) > MAX_FILE or total > MAX_OPEN:
                    raise ValueError("Uma planilha de dentro do .zip é grande demais. Mande só a do histórico.")
                out.append(_text(b))
    except (RuntimeError, NotImplementedError) as e:  # a senha, ou uma compressão que o zipfile não lê
        raise ValueError("Não consegui abrir este .zip. Abra no computador e mande a planilha do histórico.") from e
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError) as e:
        raise ValueError("O arquivo está danificado ou incompleto. Baixe de novo e tente outra vez.") from e
    if not out:
        raise ValueError(I_DID_NOT_READ)
    return out


def _text(b):
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16", "replace")
    if b"\0" in b or b[:200].lstrip().lower().startswith((b"<!doctype", b"<html", b"%pdf")):  # uma foto, um PDF, a página salva
        raise ValueError(I_DID_NOT_READ)
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


# ---------------------------------------------------------------- as colunas

def _column(name):
    """O que uma coluna guarda, pelo nome dela em português ou em inglês: (papel, força) ou None."""
    n = letters_only(name)
    if not n or len(n) > 40 or re.search(r"identif|identif|url|path|image|asin|duration|duracao|update|zone|country|pais$|bookmark", n):
        return None
    if re.search(r"^(?:profile|perfil)|^(?:usuario|user(?:name)?|conta|account|membro|member|viewer|assistidopor|vistopor|watchedby)$", n):
        return "perfil", 1
    if n in ("year", "ano", "releaseyear", "anodelancamento"):
        return "ano", 1
    if re.search(r"season|temporada", n) and not re.search(r"tit|nome|name", n):
        return "temp", 1
    if re.search(r"(?:episod|chapter|capitulo)", n):
        return ("nep", 1) if re.search(r"num|^n[ro]?ep", n) else ("ep", 2 if re.search(r"tit|nome|name", n) else 1)
    if re.search(r"^(?:tv)?(?:series|serie|show)(?:title|name|titulo|nome)?$|nomedaserie|titulodaserie", n):
        return "serie", 1
    if re.search(r"tit(?:le|ulo)", n):
        return "nome", 3 if n in ("title", "titulo") else 2
    if re.fullmatch(r"(?:nomed[oae]|name)?(?:nome|name|filme|movie|programa?m?e?|video|oque|conteudo|content|obra|midia|media)(?:name)?", n):
        return "nome", 1
    if n in ("tipo", "type", "contenttype", "tipodeconteudo", "kind"):
        return "tipo", 1
    if re.search(r"date|^data|time|hora|^dia$|^day$|quando|when|^created|^criado|(?:watched|viewed|played|assistido|visto|visualizado|reproduzido)(?:at|on|em)?$", n):
        return "data", 3 if re.search(r"watch|view|play|assist|visto|visualiz|reproduz|start|inicio", n) else 2 if re.search(r"^dat[ae]$|^dia$", n) else 1
    return None


def _header(cels):
    """{papel: índice} da linha dos nomes das colunas, ou None quando nenhuma é a do título."""
    did_find = {}
    if any(_data(c) for c in cels):  # uma linha com um dia já é do histórico: o «Movie» dela é o tipo, não o nome da coluna
        return None
    for i, c in enumerate(cels):
        p = _column(c) if isinstance(c, str) else None
        if p and p[1] > did_find.get(p[0], (0, 0))[0]:
            did_find[p[0]] = (p[1], i)
    if "nome" not in did_find and "serie" in did_find:
        did_find["nome"] = did_find.pop("serie")
    if "nome" not in did_find:
        return None
    col = {k: i for k, (_, i) in did_find.items()}
    col["utc"] = "data" in col and bool(re.search(r"utc|gmt", fold_symbols(cels[col["data"]])))
    return col


def _guess(rows):
    """Sem os nomes das colunas (ou com nomes que ninguém conhece), pelo que há dentro: a do dia e a dos títulos."""
    n = max(len(x) for x in rows)
    sample = rows[:400]
    cols = [[str(x[i]).strip() for x in sample if len(x) > i and str(x[i]).strip()] for i in range(n)]
    dates = [sum(1 for v in c if _data(v)) / len(c) if c else 0 for c in cols]
    day = max(range(n), key=lambda i: dates[i])
    if dates[day] < .6:
        day = None
    ep = next((i for i, c in enumerate(cols) if c and sum(1 for v in c if EPISODE.match(fold_symbols(v))) > len(c) * .6), None)

    def title_list(i):
        c = cols[i]
        letters = [v for v in c if re.search(r"[^\W\d_]{2}", v) and not re.match(r"^(?:https?:|/|amzn|[A-Z0-9._-]{9,}$)", v)]
        kinds = sum(1 for v in c if letters_only(v) in ("series", "serie", "movie", "filme", "movies", "tv", "episode", "episodio", "show"))
        return 0 if i in (day, ep) or len(letters) < len(c) * .6 or kinds > len(c) * .5 or (len(c) > 8 and len(set(c)) < 4) else len(letters)
    name = max(range(n), key=title_list)  # a primeira que serve
    return {"nome": name, "utc": False, **({"data": day} if day is not None else {}), **({"ep": ep} if ep is not None else {})} if title_list(name) else None


def _table(text):
    """As linhas de um CSV com o separador que mais combina (vírgula, ponto e vírgula, tab ou barra), ou None num texto solto."""
    best = None
    for sep in ",;\t|":
        try:
            ls = [x for x in csv.reader(io.StringIO(text.replace("\0", "")), delimiter=sep) if any(c.strip() for c in x)][:MAX_LINES + 10]
        except csv.Error:
            continue
        if not ls:
            continue
        size_list = {}
        for x in ls[:500]:
            size_list[len(x)] = size_list.get(len(x), 0) + 1
        n, k = max(size_list.items(), key=lambda p: (p[1] if p[0] > 1 else 0))
        hdr = next((i for i, x in enumerate(ls[:10]) if _header(x)), None)
        if n < 2 and hdr is None:
            continue
        note = (hdr is not None and len(ls[hdr]) > 1, k / min(500, len(ls)), n)
        if best is None or note > best[0]:
            best = note, ls, hdr
    return best


def _nomes_da_primeira(ls):
    """(os nomes das colunas, as linhas) de uma planilha que ninguém reconheceu: a primeira linha é de nomes quando não traz um dia nem um número."""
    if len(ls) > 1 and not any(_data(c) or re.fullmatch(r"\s*[\d.,]*\s*", c) for c in ls[0]):
        return ls[0], ls[1:]
    return [""] * max(len(x) for x in ls), ls


def _logs(text):
    """As linhas de um texto: [{nome, ep?, temp?, nep?, tipo?, data, utc}]. O data vem como está escrito. history_columns.Unknown: uma planilha com colunas que ninguém reconheceu."""
    t = text.strip()
    if t[:1] in "[{" and t:
        try:
            j = json.loads(t)
        except (ValueError, RecursionError):
            pass  # um texto que só começa assim
        else:
            out = _from_json(j)
            if not out and (table := _tabela_do_json(j)):
                raise history_columns.Unknown(*table)
            return out
    tab = _table(t)
    if tab:
        note, ls, hdr = tab
        if hdr is not None:
            col, ls = _header(ls[hdr]), ls[hdr + 1:]
        else:
            col = _guess(ls) if note[1] >= .8 else None
            if col and "data" in col and len(ls) > 1 and not _data(ls[0][col["data"]] if len(ls[0]) > col["data"] else ""):
                ls = ls[1:]  # os nomes das colunas, com palavras que ninguém conhece
                col = _guess(ls)
            if col and "data" not in col and note[2] == 2:  # «O Rei, a Lua» numa lista colada: a vírgula é do nome
                col = None
        if col:
            return _of_columns(ls, col)
        if note[2] > 2 and note[1] >= .8 and len(ls) > 1:  # com duas, pode ser uma lista colada com uma vírgula no nome
            raise history_columns.Unknown(*_nomes_da_primeira(ls))
    return _loose(t)


def _tabela_do_json(j):
    """(os nomes, as linhas) da maior lista de objetos de um JSON sem nenhum título reconhecido, ou None."""
    best, queue = [], [(j, 0)]
    while queue:
        x, n = queue.pop(0)
        if isinstance(x, list) and len(objects := [i for i in x if isinstance(i, dict)]) > len(best):
            best = objects
        if n < 6 and isinstance(x, (list, dict)):
            queue += [(i, n + 1) for i in (x.values() if isinstance(x, dict) else x[:2000]) if isinstance(i, (list, dict))]
    simple = lambda v: isinstance(v, (str, int, float)) and not isinstance(v, bool)  # noqa: E731
    names = list(dict.fromkeys(k for i in best[:200] for k, v in i.items() if simple(v)))
    return (names, [[i.get(k) if simple(i.get(k)) else "" for k in names] for i in best[:MAX_LINES]]) if len(names) > 1 else None


def _da_escolha(desconhecida, choice):
    """As linhas de uma planilha com as colunas que a pessoa disse."""
    col = history_columns.check(choice, len(desconhecida.names))
    if "ep" in col and all(re.fullmatch(r"\s*\d{0,3}\s*", str(x[col["ep"]])) for x in desconhecida.rows if len(x) > col["ep"]):
        col["nep"] = col.pop("ep")  # só o número do episódio, e não o nome dele
    return _of_columns(desconhecida.rows, dict(col, utc="data" in col and bool(re.search(r"utc|gmt", fold_symbols(desconhecida.names[col["data"]])))))


def _of_columns(ls, col):
    if "perfil" in col and len({x[col["perfil"]] for x in ls if len(x) > col["perfil"]}) > 1:
        raise ValueError(SEVERAL_PROFILES)
    grab = {k: i for k, i in col.items() if k not in ("utc", "perfil")}
    return [dict({k: x[i] for k, i in grab.items() if len(x) > i}, utc=col["utc"]) for x in ls[:MAX_LINES]]


def _from_json(j):
    """As listas de objetos de um JSON, em qualquer altura: as que têm um título."""
    out, queue = [], [(j, 0)]
    while queue and len(out) < MAX_LINES:
        x, n = queue.pop(0)
        if isinstance(x, list) and any(isinstance(i, dict) for i in x):
            names = list(dict.fromkeys(k for i in x[:200] if isinstance(i, dict) for k in i))
            col = _header(names)
            if col:
                out += _of_columns([[i.get(k) if isinstance(i.get(k), (str, int, float)) else "" for k in names] for i in x if isinstance(i, dict)], col)
                continue
        if n < 6 and isinstance(x, (list, dict)):
            queue += [(i, n + 1) for i in (x.values() if isinstance(x, dict) else x[:2000]) if isinstance(i, (list, dict))]
    return out[:MAX_LINES]


_LOOSE_DATE = r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.](?:\d{4}|\d{2})|\d{1,2}º? (?:de )?[^\W\d_]{3,9}\.?,? (?:de )?\d{4}|[^\W\d_]{3,9}\.? \d{1,2},? \d{4}"
_IN_FRONT = re.compile(rf"^(?:[^\W\d_]+(?:-feira)?, )?({_LOOSE_DATE})(?:\s*[-–—:,;|\t]\s*|\s+|$)(.*)$")
_AT_END = re.compile(rf"^(.*?)(?:\s*[-–—:,;|\t(]\s*|\s+)({_LOOSE_DATE})\)?$")


def _loose(text):
    """Uma lista colada: um título por linha, com o dia na frente, no fim ou numa linha só dele, que vale para as de baixo (assim sai o
    texto copiado da página do Prime Video, com os episódios embaixo de cada série)."""
    out, day, series = [], "", None
    for raw in text.splitlines()[:MAX_LINES]:
        ln = " ".join(raw.replace('""', '"').strip().strip('"').split())
        if not ln or NOISE.match(fold_symbols(ln)) or (not out and _header([ln])):
            continue
        name, data = ln, ""
        for m, g in ((_IN_FRONT.match(ln), (2, 1)), (_AT_END.match(ln), (1, 2))):
            if m and _data(m[g[1]]):
                name, data = m[g[0]].strip().strip('"'), m[g[1]]
                break
        if not name:
            day, series = data, None
            continue
        if series and EPISODE.match(fold_symbols(name)):
            if series.get("ep"):
                series = dict(series)
                out.append(series)
            series.update(ep=name, data=data or series["data"])
            continue
        series = {"nome": name, "data": data or day, "utc": False}
        out.append(series)
    return out


# ---------------------------------------------------------------- as datas

def _data(v, utc=False):
    """Uma data do arquivo: date, ou (a, b, ano) quando o dia e o mês podem estar trocados, ou None."""
    if isinstance(v, bool) or v is None:
        return None
    s = str(int(v)) if isinstance(v, float) and not math.isnan(v) and abs(v) < 1e15 else str(v).strip()
    with contextlib.suppress(ValueError, OverflowError, OSError):
        if re.match(r"^\d{10}$|^\d{12,13}$", s):  # os segundos ou os milissegundos desde 1970
            return datetime.fromtimestamp(int(s) / (1000 if len(s) > 10 else 1)).date()
        m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[T ](\d{1,2}):(\d{2})(?::\d{2}(?:[.,]\d+)?)?\s*(Z|UTC|\+00:?00)?)?(?=\D|$)", s)
        if m:
            d = date(int(m[1]), int(m[2]), int(m[3]))
            if m[4] and (m[6] or utc):  # a hora de Londres vira a de casa: 01:00 de lá é a véspera no Brasil
                return datetime(d.year, d.month, d.day, int(m[4]), int(m[5]), tzinfo=timezone.utc).astimezone().date()
            return d
        m = re.match(r"^(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4}|\d{2})(?!\d)", s)
        if m:
            a, b, year = int(m[1]), int(m[2]), int(m[3]) + (2000 if len(m[3]) == 2 else 0)
            return (a, b, year) if 1 <= min(a, b) and min(a, b) <= 12 and max(a, b) <= 31 else None
        t = fold_symbols(s)
        m = re.match(r"^(?:[a-z-]+, )?(\d{1,2})o?(?: de |[ /.-])([a-z]{3,9})\.?,?(?: de |[ /.-]+)(\d{4}|\d{2})(?!\d)", t)
        day, month, year = (m[1], m[2], m[3]) if m else (None,) * 3
        if not m:
            m = re.match(r"^(?:[a-z-]+,? )?([a-z]{3,9})\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})(?!\d)", t)
            day, month, year = (m[2], m[1], m[3]) if m else (None,) * 3
        if m and month[:3] in MONTHS:
            return date(int(year) + (2000 if len(year) == 2 else 0), MONTHS[month[:3]], int(day))
    return None


def _swapped(x, order):
    a, b, year = x
    try:
        return date(year, b, a) if order == "dma" else date(year, a, b)
    except ValueError:
        return None


def dates_order(xs, today):
    """Dia ou mês na frente? "dma", "mda" ou None (dá nos dois: quem sabe é a pessoa). Um número acima de 12 decide pelo arquivo inteiro; e
    ninguém viu nada amanhã: a ordem que põe um dia no futuro não é."""
    dma, mda = sum(1 for a, b, _ in xs if a > 12), sum(1 for a, b, _ in xs if b > 12)
    if dma or mda or all(a == b for a, b, _ in xs):
        return "mda" if mda > dma else "dma"
    future = {o: any((_swapped(x, o) or today) > today for x in xs) for o in ("dma", "mda")}
    return None if future["dma"] == future["mda"] else "mda" if future["dma"] else "dma"


# ---------------------------------------------------------------- os nomes

def _number(s):
    s = fold_symbols(str(s if s is not None else "")).strip()
    m = re.search(r"\d+", s)
    return int(m[0]) if m and int(m[0]) < 1000 else NUMBERS.get(s.split(" ")[-1] if s else "")


def _season(s):
    """O número da temporada de «Temporada 2», «Parte 1», «Minissérie» (1) ou None quando o pedaço não é uma temporada."""
    m = SEASON.match(fold_symbols(s).strip())
    return (_number(m[1] or m[2]) if m[1] or m[2] else 1) if m else None


def split_at(r):
    """Uma linha do arquivo → (nome, temporada ou None, episódio ou "", é série? (True, False ou None)). A Netflix junta tudo no nome («Série:
    Temporada 1: Episódio»); o Prime põe a temporada no fim do nome; numa lista vale também «Série T1E5» e «Série 1x05»."""
    name = BADGES.sub("", " ".join(str(r.get("nome") or "").split()))
    ep, temp = " ".join(str(r.get("ep") or "").split()), _number(r.get("temp"))
    if r.get("serie"):  # a coluna da série e a do episódio, cada uma na sua
        name, ep = " ".join(str(r["serie"]).split()), ep or name
    if not ep and _number(r.get("nep")):
        ep = f"Episódio {_number(r['nep'])}"
    kind = letters_only(r.get("tipo"))
    series = True if ep or re.search(r"serie|tv|show|episod", kind) else False if re.search(r"movie|filme|film", kind) else None
    m = TEMP_EP.match(name) if not ep and series is not False else None
    if m and m[1].strip():
        return m[1].strip(), int(m[2] or m[4]), f"Episódio {int(m[3] or m[5])}" + (f": {m[6]}" if m[6] else ""), True
    parts = name.split(": ")
    for i in range(1, len(parts)):
        n = _season(parts[i])
        # «Kill Bill: Volume 2» é um filme: a temporada tem um episódio depois dela
        if n is not None and (i < len(parts) - 1 or series):
            return ": ".join(parts[:i]), n, ep or ": ".join(parts[i + 1:]), True
    m = AT_END.match(name) if series is not False else None
    # «Open Season 2» é um filme: em inglês, sem o traço, só quando o arquivo diz que é uma série
    if m and _season(m[3]) is not None and (series or m[2].strip() or "temporada" in m[3].lower()):
        return m[1], _season(m[3]), ep, True
    return name, temp, ep, True if temp else series


def ep_number(name):
    m = EPISODE.match(fold_symbols(name))
    return _number(m[1]) if m else None


def do_merge(regs, order, today):
    """As linhas viram títulos: [{k, nome, ano, serie (True, False ou None), dia, dia1, temps: {temporada ou 0: {episódio: (nome, dia)}}}], o visto
    por último primeiro. Uma série é um título só, com os episódios de cada temporada; um filme visto duas vezes, também."""
    read_set = []
    for r in regs:
        name, temp, ep, series = split_at(r)
        if len(letters_only(name)) < 1 or len(name) > 200:
            continue
        year = WITH_YEAR.match(name)
        x = _data(r.get("data"), r.get("utc"))
        d = _swapped(x, order) if isinstance(x, tuple) else x
        read_set.append([year[1] if year else name, temp, ep, series, d.isoformat() if d and date(1990, 1, 1) <= d <= today else None,
                      int(year[2]) if year else int(r["ano"]) if re.match(r"^(?:19|20)\d\d$", str(r.get("ano") or "").strip()) else None])
    # «Vale Cinza: Vale Cinza 2: O Farol»: sem a palavra temporada; o mesmo começo em mais de uma linha de três pedaços é uma série
    series_list = {letters_only(x[0]) for x in read_set if x[3]}
    beginning = {}
    for x in read_set:
        p = x[0].split(": ")
        if x[3] is None and len(p) > 2:
            beginning.setdefault(letters_only(p[0]), set()).add(x[0])
    for x in read_set:
        p = x[0].split(": ")
        c = letters_only(p[0])
        if x[3] is None and len(p) > 2 and (c in series_list or len(beginning[c]) > 1):
            n = re.search(r"(\d{1,2})$", p[1]) if letters_only(p[1]).startswith(c) else None
            x[:4] = p[0], int(n[1]) if n else 1 if letters_only(p[1]) == c else None, ": ".join(p[2:]), True
    out = {}
    for name, temp, ep, series, day, year in read_set:
        t = out.setdefault((letters_only(name) or name, bool(series), year), {"nome": name, "ano": year, "serie": series, "dia": None, "dia1": None, "temps": {}})
        if day:
            t["dia"], t["dia1"] = max(t["dia"] or day, day), min(t["dia1"] or day, day)
        if series and ep:
            eps = t["temps"].setdefault(temp or 0, {})
            k = ep_number(ep) or letters_only(ep) or ep
            was = eps.get(k)
            eps[k] = (ep, max(filter(None, (day, was and was[1])), default=None))
        elif series and temp:
            t["temps"].setdefault(temp, {})
    items = sorted(out.values(), key=lambda t: t["dia"] or "", reverse=True)
    return [dict(t, k=i) for i, t in enumerate(items)]


def read(datum, order, today, choice=None):
    """O arquivo inteiro → {itens, linhas} ou, quando o dia e o mês se confundem, {pergunta: {texto, nome, dma, mda}}. escolha: {papel: coluna}, da planilha que ninguém
    reconheceu (history_columns.Unknown)."""
    regs, unknown = [], []
    for t in texts(datum):
        try:
            regs += _logs(t)
        except history_columns.Unknown as e:
            unknown.append(e)
    if unknown and not regs:  # num .zip, a que foi reconhecida basta
        if not choice:
            raise unknown[0]
        regs = [r for e in unknown if e.names == unknown[0].names for r in _da_escolha(e, choice)]
    regs = regs[:MAX_LINES]
    regs = [r for r in regs if str(r.get("nome") or r.get("serie") or "").strip()]
    if not regs:
        raise ValueError(I_DID_NOT_READ)
    swapped_ones = [(x, r) for r in regs for x in [_data(r.get("data"), r.get("utc"))] if isinstance(x, tuple)]
    if swapped_ones and order not in ("dma", "mda"):
        order = dates_order([x for x, _ in swapped_ones], today)
        if not order:
            x, r = next(p for p in swapped_ones if p[0][0] != p[0][1])
            return {"pergunta": {"texto": str(r["data"]).strip().split(" ")[0], "nome": split_at(r)[0][:80], **{o: _swapped(x, o).isoformat() for o in ("dma", "mda")}}}
    return {"itens": do_merge(regs, order, today), "linhas": len(regs)}


# ---------------------------------------------------------------- o TMDB

def searches(t):
    """Os pedidos a fazer por um título, até achar: [(nome, tipo)]. No máximo dois."""
    kind = "serie" if t["serie"] else "filme" if t["serie"] is False else ""
    out = [(t["nome"][:120], kind)]
    if ": " in t["nome"]:
        out.append((t["nome"].split(": ")[0] if t["serie"] is None else t["nome"].replace(": ", " "), "serie" if t["serie"] is None else kind))
    return out


def choose(t, rs, first=True, prev_movie=False):
    """(o certo ou None, as opções) entre os resultados do TMDB. Certo: o nome igual (o daqui ou o original), de um ano que já tinha chegado, e
    um só, ou um muito mais conhecido que os outros. prev_movie: na Netflix, o que não diz a temporada é um filme."""
    year = int((t["dia"] or "9999")[:4])
    rs = [r for r in rs if not r.get("ano") or (abs(r["ano"] - t["ano"]) < 2 if t.get("ano") else r["ano"] <= year)]
    target = letters_only(t["nome"])
    equal = sorted((r for r in rs if target in (letters_only(r["nome"]), letters_only(r["original"]))), key=lambda r: -r["votos"]) if first and target else []
    if prev_movie and t["serie"] is None:
        equal = [r for r in equal if r["tipo"] == "filme"] or equal
    correct = equal[0] if equal and (len(equal) == 1 or equal[0]["votos"] >= 10 * max(1, equal[1]["votos"])) else None
    return correct, ([correct] if correct else []) + [r for r in equal + [r for r in rs if r not in equal] if r is not correct][:5]


def gone(det):
    """Quantos episódios de cada temporada já saíram: {temporada: episódios}."""
    u = det.get("ultimo")
    return {s["n"]: min(s["episodios"], u["ep"]) if u and s["n"] == u["temp"] else s["episodios"] for s in det.get("temporadas") or [] if not u or s["n"] <= u["temp"]}


def season_to_read(t, det):
    """A temporada de que falta saber o número dos episódios (os nomes vêm num pedido à parte), ou None quando não precisa."""
    leaves = gone(det)
    if not t["temps"] or sum(map(len, t["temps"].values())) >= sum(leaves.values()):
        return None
    n = max(t["temps"]) or (next(iter(leaves)) if len(leaves) == 1 else 0)
    eps = t["temps"].get(n) or t["temps"].get(0) or {}
    return n if n in leaves and eps and not any(isinstance(k, int) for k in eps) and len(eps) < leaves[n] else None


def where_stopped(t, det, names=None):
    """(temporada, episódio, viu tudo?) de uma série. nomes: {nome do episódio: número} da temporada que o season_to_read pediu."""
    leaves = gone(det)
    end = max(leaves) if leaves else 0
    if not leaves:
        return 0, 0, not t["temps"]
    seen_items = sum(map(len, t["temps"].values()))
    if not t["temps"] or seen_items >= sum(leaves.values()):  # sem os episódios («Mar Alto», numa lista): a série inteira
        return end, leaves[end], True
    n = max(t["temps"]) or (end if len(leaves) == 1 else 0)
    if n in leaves:
        eps = t["temps"].get(n) or t["temps"].get(0) or {}
        nums = [k if isinstance(k, int) else (names or {}).get(letters_only(re.sub(r"^\w+ \d+: ", "", name))) for k, (name, _) in eps.items()]
        nums = [x for x in nums if x and x <= leaves[n]]
        ep = max(nums) if nums else min(max(1, len(eps)), leaves[n])
    else:  # a Netflix reparte as temporadas de outro jeito: pela conta dos episódios
        missing, n, ep = max(1, seen_items), min(leaves), 1
        for n in sorted(leaves):
            ep = min(missing, leaves[n])
            missing -= ep
            if missing <= 0:
                break
    return n, ep, (n, ep) == (end, leaves[end])


# ---------------------------------------------------------------- na lista da casa

def index(d):
    """Os filmes e as séries da lista, pelo número do TMDB; os escritos à mão, pelo nome."""
    return {(t["tipo"], t.get("tmdb") or letters_only(t["nome"])): t for t in d["titulos"] if t["tipo"] in ("filme", "serie")}


def in_list(has, o):
    return has.get((o["tipo"], o["tmdb"])) or has.get((o["tipo"], letters_only(o["nome"])))


def what_changes(already, t, has_stopped, who):
    """O que a importação faz com um título: "novo", "visto", "ep", "dia", "quem" ou "nada". O que já está na lista nunca volta para trás
    nem perde nada, e o que é também de outra pessoa fica como ela deixou. quem: de quem é o histórico (um perfil pode ser de dois)."""
    if not already:
        return "novo"
    missing = set(who) - set(already["quem"])
    if already["situacao"] == "visto":
        return "dia" if t["dia"] and not already.get("visto_em") else "quem" if missing else "nada"
    if already.get("cada") is not None:  # o «Cada um no seu»: só o episódio de quem viu (sem dizer quem, ninguém sabe de quem é)
        return "ep" if overdue(already, has_stopped, who) else "nada"
    if who and set(already["quem"]) - set(who):
        return "nada"
    if already["tipo"] == "filme":
        # posto em Quero ver depois de já ter visto: a casa quer ver de novo
        return "visto" if not t["dia"] or t["dia"] >= str(already.get("criado") or "")[:10] else "nada"
    return "visto" if has_stopped[2] else "ep" if has_stopped[:2] > (already.get("temp") or 0, already.get("ep") or 0) else "nada"


def overdue(already, has_stopped, who):
    """Quem, dos do histórico, está antes deste episódio numa série com o «Cada um no seu»."""
    return [p for p in who if p in already["quem"] and has_stopped[:2] > tuple(R.where_stopped(already, p))]


TOUCHES = ("situacao", "visto_em", "temp", "ep", "cada", "quem", "atualizado")


def _fields(t):
    return json.loads(json.dumps({k: t[k] for k in TOUCHES if k in t}))


def _new(ids, det, t, has_stopped, who, now):
    """O título que entra, com o dia em que foi visto (e não o de hoje: 300 filmes de uma vez não são a fila que cresceu este mês)."""
    while True:
        x, _ = R.create({"titulos": []}, det, "quero", who, now)
        if x["id"] not in ids:
            break
    if x["tipo"] == "filme" or has_stopped[2]:
        R.do_change(x, {"situacao": "visto", **({"visto_em": t["dia"]} if t["dia"] else {})}, None, now)
        if not t["dia"]:
            x["visto_em"] = None
    elif has_stopped[0]:
        R.do_change(x, {"temp": has_stopped[0], "ep": has_stopped[1]}, None, now)
    x.update(criado=t["dia1"] + "T12:00:00" if t["dia1"] else now, atualizado=t["dia"] + "T12:00:00" if t["dia"] else now)
    if x["capa_tmdb"]:
        x["capa"] = x["id"] + ".jpg"  # a imagem chega depois; se não chegar, o laço das capas busca
    return x


def by(d, xs, who, now):
    """Põe na lista o que a pessoa conferiu: xs, [(título do arquivo, detalhes do TMDB)]. Devolve o que o Desfazer precisa: {novos: [ids],
    mudados: [{id, antes, depois}], dias: {dia: {id: episódios}}}."""
    has, ids, new_ones, changed_items, days = index(d), {t["id"] for t in d["titulos"]}, {}, {}, {}
    for t, det in xs:
        k, already = (det["tipo"], det["tmdb"]), in_list(has, det)
        has_stopped = where_stopped(t, already if already and already.get("temporadas") else det, t.get("nomes")) if det["tipo"] == "serie" else (0, 0, True)
        o = what_changes(already, t, has_stopped, who)
        if o == "nada" or (o == "novo" and det.get("so_o_nome")):  # apagado da lista enquanto a pessoa conferia
            continue
        was = _fields(already) if already else None
        eps = sorted((day for x in t["temps"].values() for _, day in x.values() if day), reverse=True)
        if o == "novo":
            already = has[k] = _new(ids, det, t, has_stopped, who, now)
            new_ones[already["id"]] = already
            ids.add(already["id"])
        else:
            fields = {"quem_poe": who} if set(who) - set(already["quem"]) else {}
            if o in ("visto", "dia"):
                fields.update({"situacao": "visto"} if o == "visto" else {}, **({"visto_em": t["dia"]} if t["dia"] else {}))
            elif o == "ep" and already.get("cada") is None:
                fields.update(temp=has_stopped[0], ep=has_stopped[1])
            elif o == "ep":
                for p in overdue(already, has_stopped, who):
                    R.do_change(already, {"temp": has_stopped[0], "ep": has_stopped[1], "pessoa": p}, None, now)
            R.do_change(already, fields, None, now)
            if o == "visto" and not t["dia"]:
                already["visto_em"] = None
            already["atualizado"] = max(was["atualizado"], (t["dia"] or "") + "T12:00:00") if t["dia"] else was["atualizado"]
            eps = eps[:R.eps_between(already.get("temporadas"), (was.get("temp") or 0, was.get("ep") or 0), (already["temp"], already["ep"])) or 0] if o in ("visto", "ep") and already["tipo"] == "serie" else []
            if already["id"] not in new_ones:
                changed_items[already["id"]] = {"id": already["id"], "antes": changed_items.get(already["id"], {}).get("antes") or was, "depois": _fields(already)}
        for day in eps:
            x = days.setdefault(day, {})
            x[already["id"]] = x.get(already["id"], 0) + 1
    if len(d["titulos"]) + len(new_ones) > R.MAX_TITLES:
        raise ValueError(f"A lista vai até {R.MAX_TITLES} títulos: cabem mais {R.MAX_TITLES - len(d['titulos'])}, e você marcou {len(new_ones)} novos. Desmarque alguns.")
    d["titulos"] = list(new_ones.values()) + d["titulos"]
    return {"novos": list(new_ones), "mudados": list(changed_items.values()), "dias": days}


def remove(d, reg):
    """O Desfazer: saem os que entraram, e os que mudaram voltam ao que eram (menos o que a casa mexeu depois). Devolve (os que saíram,
    quantos voltaram, quantos ficaram como a casa deixou)."""
    new_ones = set(reg["novos"])
    they_leave = [t for t in d["titulos"] if t["id"] in new_ones]
    d["titulos"] = [t for t in d["titulos"] if t["id"] not in new_ones]
    by_id, came_back_list = {t["id"]: t for t in d["titulos"]}, 0
    for m in reg["mudados"]:
        t = by_id.get(m["id"])
        if t and _fields(t) == m["depois"]:
            t.pop("cada", None)
            t.update(m["antes"])
            came_back_list += 1
    return they_leave, came_back_list, len(reg["mudados"]) - came_back_list


# ---------------------------------------------------------------- a procura no TMDB

GROUPS = ("certo", "duvida", "nada")
PER_PAGE = 60
MAX_ITEMS = R.MAX_TITLES


class Search:
    """A procura de cada título no TMDB, no fundo, três por vez. Os estados: procurando, parado (pela pessoa ou por um erro), pronto e
    gravando. Fica só na memória."""
    WAITING = 10  # segundos, quando o TMDB pede um tempo

    def __init__(self, items, source, who, kinds, has, search_for, season, details):
        self.id, self.source, self.who, self.has = secrets.token_hex(4), source, who, has
        self.outside = sum(1 for t in items if (t["serie"] is True and "serie" not in kinds) or (t["serie"] is False and "filme" not in kinds))
        items = [t for t in items if t["serie"] is None or ("serie" if t["serie"] else "filme") in kinds]
        self.passed, self.items = max(0, len(items) - MAX_ITEMS), items[:MAX_ITEMS]
        for t in self.items:
            if t["serie"] is None and len(kinds) == 1:
                t["serie"] = "serie" in kinds
        self.search_for, self.season, self.details = search_for, season, details
        self.state, self.error, self.has_touched, self.written, self.write_n = "parado", "", time.time(), 0, 0
        self.lock, self.thread = threading.Lock(), None

    def start(self):
        with self.lock:
            if self.state != "parado":
                return
            self.state, self.error, was = "procurando", "", self.thread
            self.thread = threading.Thread(target=self._run, args=(was,), daemon=True)
            self.thread.start()

    def stop(self, error=""):
        with self.lock:
            if self.state == "procurando":
                self.state, self.error = "parado", error

    def _run(self, was):
        if was:
            was.join()  # os três de antes do Parar terminam primeiro
        with ThreadPoolExecutor(max_workers=3) as ex:
            list(ex.map(self._one, [t for t in self.items if "r" not in t]))
        with self.lock:
            if self.state == "procurando" and all("r" in t for t in self.items):
                self.state = "pronto"

    def ask_for(self, fn, *args):
        """Um pedido ao TMDB: quando ele pede um tempo, espera e tenta de novo (até seis vezes)."""
        for n in range(6):
            try:
                return fn(*args)
            except T.RateLimited:
                if n == 5:
                    raise
                for _ in range(self.WAITING * 5):
                    if self.state not in ("procurando", "gravando"):
                        raise
                    time.sleep(.2)
        return None

    def _one(self, t):
        if self.state != "procurando":
            return
        try:
            t["r"] = self._find(t)
        except T.TmdbError as e:
            self.stop(str(e))
        except Exception as e:  # noqa: BLE001 (um título torto não para os outros: vai para os que não achei)
            t["r"] = {"g": "nada", "ops": [], "torto": type(e).__name__}

    def _find(self, t):
        for n, (name, kind) in enumerate(searches(t)):
            correct, ops = choose(t, self.ask_for(self.search_for, name, kind), n == 0, self.source == "netflix")
            if ops:
                for o in ops:
                    o["solto"] = n > 0 and t["serie"] is None and o["tipo"] == "serie"
                r = {"g": "certo" if correct else "duvida", "ops": ops}
                if correct:
                    r.update(self.view(t, correct))
                return r
        return {"g": "nada", "ops": []}

    def view(self, t, o):
        """O que a lista ganha com esta escolha: {parou, muda}. Numa série, lê os episódios que já saíram."""
        already, has_stopped = in_list(self.has, o), (0, 0, True)
        if o["tipo"] == "serie":
            det = already if already and already.get("temporadas") else self.ask_for(self.details, "serie", o["tmdb"])
            x = in_the_way(t, o)
            s = season_to_read(x, det)
            if s:
                with contextlib.suppress(T.NotFound):
                    t["nomes"] = {letters_only(name): n for n, name in self.ask_for(self.season, o["tmdb"], s)}
            has_stopped = where_stopped(x, det, t.get("nomes"))
        return {"parou": list(has_stopped), "muda": what_changes(already, t, has_stopped, self.who)}

    def prepare(self, t, o, has):
        """(o título do arquivo, os detalhes) para o por: só pede ao TMDB o que não está na lista."""
        already = in_list(has, o)
        if o["tipo"] == "serie":
            self.view(t, o)
        little = already and (already["tipo"] == "filme" or already.get("temporadas"))
        return in_the_way(t, o), {"tipo": o["tipo"], "tmdb": o["tmdb"], "nome": o["nome"], "so_o_nome": True} if little else self.ask_for(self.details, o["tipo"], o["tmdb"])

    def summary(self):
        self.has_touched = time.time()
        rs = [t["r"] for t in self.items if "r" in t]
        equal = sum(1 for r in rs if r.get("muda") == "nada")
        account = {g: sum(1 for r in rs if r["g"] == g) for g in GROUPS}
        return {"id": self.id, "estado": self.state, "erro": self.error, "fonte": self.source, "quem": self.who, "total": len(self.items), "feitos": len(rs),
                "certo": account["certo"] - equal, "duvida": account["duvida"], "nada": account["nada"], "iguais": equal, "fora": self.outside, "passou": self.passed,
                "gravados": self.written, "gravar": self.write_n}

    def page(self, group, src):
        """Uma página de um grupo, para a tela: [{k, nome, dia, eps, ops, parou, muda}]."""
        xs = [t for t in self.items if "r" in t and t["r"]["g"] == group and t["r"].get("muda") != "nada"]
        return {"itens": [{"k": t["k"], "nome": t["nome"], "dia": t["dia"], "eps": sum(map(len, t["temps"].values())), "parou": t["r"].get("parou"), "muda": t["r"].get("muda"),
                           "ops": [{c: o[c] for c in ("tipo", "tmdb", "nome", "original", "ano", "capa")} for o in t["r"]["ops"]]} for t in xs[src:src + PER_PAGE]],
                "total": len(xs)}

    def chosen(self, choices, correct=True):
        """[(título, opção)]: os certos, menos os que a pessoa desmarcou, e os duvidosos em que ela escolheu um. escolhas: {k: índice da opção
        ou -1}; certos=False: ela desmarcou todos, e as escolhas dizem quais voltaram."""
        out = []
        for t in self.items:
            r = t.get("r")
            if not r or r.get("muda") == "nada":
                continue
            n = choices.get(str(t["k"]), 0 if r["g"] == "certo" and correct else -1)
            if isinstance(n, int) and not isinstance(n, bool) and 0 <= n < len(r["ops"]):
                out.append((t, r["ops"][n]))
        return out


def in_the_way(t, o):
    """«Mundos: O Começo» sem a palavra temporada, escolhido como a série Mundos: um episódio dela, e não a série inteira."""
    return dict(t, temps={0: {letters_only(t["nome"]): (t["nome"].split(": ", 1)[-1], t["dia"])}}) if o.get("solto") else t
