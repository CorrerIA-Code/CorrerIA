"""Os preços do Claude, do Gemini e do ChatGPT, lidos das três páginas oficiais. A página é texto de fora: daqui só saem números, com teto, e os nomes de modelo
de um formato fechado.

Cada página vale inteira ou não vale: uma linha de um modelo que o CorrerIA oferece e que não foi entendida para a empresa toda, e fica a tabela de antes. O preço
com data («$0.75 through December 31, 2026. $1.50 starting January 1, 2027.») vira duas linhas, cada uma com o seu desde. Só o preço normal: nem o de lote, nem o
prioritário."""
import datetime
import html
import json
import re

import fetch

PAGES = {"claude": "https://platform.claude.com/docs/en/about-claude/pricing.md", "gemini": "https://ai.google.dev/gemini-api/docs/pricing.md.txt",
         "chatgpt": "https://developers.openai.com/api/docs/pricing.md"}
# a página que a pessoa abre no «Ver a fonte»
READABLE = {"claude": "https://platform.claude.com/docs/en/about-claude/pricing", "gemini": "https://ai.google.dev/gemini-api/docs/pricing", "chatgpt": "https://developers.openai.com/api/docs/pricing"}
NAMES = {"claude": "Claude", "gemini": "Gemini", "chatgpt": "ChatGPT"}
PREFIX = {"claude": "claude-", "gemini": "gemini-", "chatgpt": "gpt-"}
MODELS_DEV, MODELS_DEV_SOURCE = "https://models.dev/api.json", {"claude": "anthropic", "gemini": "google", "chatgpt": "openai"}
FIELDS = ("entrada", "saida", "cache_lido", "cache_gravado")
MIN_MODELS, MAX_PRICE, MAX_JUMP = 4, 2000.0, 20
MODEL_ID = re.compile(r"(?:claude|gemini|gpt)-[a-z0-9.-]{1,60}")
# de uso especial, prévia ou velho: o CorrerIA não oferece (o model_list.py). Os que ele usa por conta própria vêm do ai-models.json (uses)
GEMINI_OUT = re.compile(r"-(?:image|nano-banana|tts|live|translate|audio|embedding|robotics|computer-use|preview|exp|decision|transcribe|omni|customtools)(?:-|$)|^gemini-[12](?:\.|-)")
GPT = re.compile(r"gpt-\d+(?:\.\d+)*-(?!(?:mini|nano|pro|codex|chat|image|audio|live|realtime|transcribe|search|instruct|turbo)$)[a-z]+")

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MONEY = r"\$(\d{1,4}(?:,\d{3})*(?:\.\d{1,6})?)"
DATED = re.compile(r"(.+?),? (through|until|starting|from) (" + "|".join(MONTHS) + r") (\d{1,2}), (20\d\d)\.?")
NOTES = re.compile(r"Implicit caching only|Equivalent to|.*\(storage price\)")
GEMINI_PRICE = re.compile(MONEY + r"(?: or ~?\$[\d.]+/min\*?)?(?: \(([a-z /,]+)\))?(?:, prompts (<=|>) (\d{1,4})k(?: tokens)?)?\.?")


class WrongPage(Exception):
    """A página não foi entendida ou não passou numa conferência."""


# ---------- os pedaços ----------

def money(text):
    value = float(text.replace(",", ""))
    if value > MAX_PRICE:
        raise WrongPage(f"preço alto demais: {value}")
    return value


def split_date(text):
    """(o texto sem a data, o dia em que começa ou None) de «$1.50 starting January 1, 2027.»; o que vale até um dia já está valendo."""
    m = DATED.fullmatch(text)
    if not m:
        return text, None
    try:
        day = datetime.date(int(m.group(5)), MONTHS.index(m.group(3)) + 1, int(m.group(4))).isoformat()
    except ValueError:
        raise WrongPage(f"não entendi a data: {text[:80]}") from None
    return m.group(1), day if m.group(2) in ("starting", "from") else None


def timeline(columns, what):
    """[{desde, …campos}] a partir de {campo: [(o dia em que começa ou None, o preço)]}: uma linha por dia em que algum preço muda."""
    starts = sorted({start or "" for prices in columns.values() for start, _ in prices})
    rows = []
    for start in starts:
        row = {"desde": start}
        for field, prices in columns.items():
            begun = [(s or "", price) for s, price in prices if (s or "") <= start]
            if not begun or len({s for s, _ in prices}) != len(prices):
                raise WrongPage(f"não entendi as datas de {what}")
            row[field] = max(begun, key=lambda x: x[0])[1]
        rows.append(row)
    return rows


def markdown_tables(text):
    """[{coluna: célula}] de cada tabela de um texto em Markdown: uma lista de linhas por tabela."""
    tables, header = [], None
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.strip().startswith("|") else None
        if not cells:
            header = None
        elif header is None:
            header = cells
            tables.append([])
        elif not all(re.fullmatch(r":?-+:?", c) for c in cells):
            if len(cells) != len(header):
                raise WrongPage(f"uma linha com {len(cells)} colunas, e não {len(header)}")
            tables[-1].append(dict(zip(header, cells)))
    return tables


def between(text, start, end):
    """O pedaço da página entre dois títulos; sem um deles, ela mudou ou veio cortada."""
    a = re.search(start, text)
    b = re.search(end, text[a.end():]) if a else None
    if not b:
        raise WrongPage(f"não achei a parte «{start if not a else end}»")
    return text[a.end():a.end() + b.start()]


def one_price(text, pattern, what):
    found = {money(x) for x in re.findall(pattern, text)}
    if len(found) != 1:
        raise WrongPage(f"não achei o preço de {what}")
    return [{"desde": "", "preco": found.pop()}]


# ---------- cada página ----------

def read_claude(text, uses):  # noqa: ARG001 (os três se chamam igual)
    tables = markdown_tables(between(text, r"(?m)^## Model pricing$", r"(?m)^## "))
    columns = {"entrada": "Base input tokens", "saida": "Output tokens", "cache_lido": "Cache hits and refreshes", "cache_gravado": "5m cache writes"}
    found, big = {}, {}
    for row in tables[0] if tables else ():
        name = re.sub(r"\(\[([^\]]*)\]\([^)]*\)\)", r"(\1)", row.get("Model", ""))
        m = re.fullmatch(r"Claude ([A-Z][A-Za-z]*(?: \d+(?:\.\d+)?)?)((?: \([^()]*(?:\([^()]*\)[^()]*)*\))*)", name)
        if not m:
            raise WrongPage(f"não entendi o modelo: {name[:80]}")
        notes, limit = m.group(2), None
        if "retired" in notes:
            continue
        model = "claude-" + re.sub(r"[ .]", "-", m.group(1).lower())
        size = re.fullmatch(r" \(for prompts (up to|over) ([\d,]{1,9}) tokens\)", notes)
        if size:
            limit = int(size.group(2).replace(",", ""))
        elif notes and notes != " (limited availability)":
            raise WrongPage(f"não entendi a nota do {model}: {notes[:80]}")
        cells = {field: _claude_cell(row.get(column, ""), model) for field, column in columns.items()}
        if size and size.group(1) == "over":
            big[model] = (limit, cells)
        elif model in found:
            raise WrongPage(f"duas linhas do {model}")
        else:
            found[model] = (limit, cells)
    models = {}
    for model, (limit, cells) in found.items():
        rows = timeline(cells, model)
        if (limit is None) != (model not in big) or limit and big[model][0] != limit:
            raise WrongPage(f"não entendi a faixa de pedido grande do {model}")
        models[model] = _with_big(rows, limit, timeline(big[model][1], model), model) if limit else rows
    return models, {"busca": one_price(text, r"web search costs \*\*\$([\d.]+) USD per 1,000 searches\*\*", "busca na internet")}


def _claude_cell(cell, model):
    """[(o dia, o preço)] de «$8 / MTok<sup>1</sup>»."""
    prices = []
    for part in re.split(r"<br ?/?>", re.sub(r"<sup>[^<]*</sup>", "", cell)):
        value, start = split_date(part.strip())
        m = re.fullmatch(MONEY + r" / MTok", value)
        if not m:
            raise WrongPage(f"não entendi um preço do {model}: {part[:80]}")
        prices.append((start, money(m.group(1))))
    return prices


def _with_big(rows, limit, big_rows, model):
    """Cada linha com a faixa de pedido grande que vale nela; limit: acima de quantos tokens de entrada."""
    if [r["desde"] for r in rows] != [r["desde"] for r in big_rows]:
        raise WrongPage(f"não entendi as datas da faixa grande do {model}")
    return [{**row, "grande": {"acima": limit, **{f: big[f] for f in FIELDS}}} for row, big in zip(rows, big_rows)]


def read_gemini(text, uses):
    models, search = {}, set()
    for section in re.split(r"(?m)^## ", between(text, r"(?m)^# Gemini Developer API pricing$", r"(?m)^## Pricing for tools"))[1:]:
        intro = section.split("<table>")[0]
        named = re.search(r"(?m)^\*\[?`.*$", intro)
        ids = [i for i in re.findall(r"`(gemini-[a-z0-9.-]{1,60})`", named.group() if named else "") if i in {m for models_of in uses["gemini"].values() for m in models_of} or not GEMINI_OUT.search(i)]
        if not ids:
            continue
        if intro.rstrip().splitlines()[-1].strip() != "Standard" or "</table>" not in section:
            raise WrongPage(f"não achei o preço normal do {ids[0]}")
        rows = _gemini_table(section[len(intro):section.index("</table>")])
        prices = _gemini_model(rows, ids[0])
        for i in ids:
            models[i] = prices
        search |= {money(x) for x in re.findall(r"then \$(\d+(?:\.\d+)?) (?:per|/) 1,000", " ".join(rows.get("Grounding with Google Search", [])))}
    if len(search) != 1:
        raise WrongPage("não achei o preço de busca na internet")
    return models, {"busca": [{"desde": "", "preco": search.pop()}]}


def _gemini_table(text):
    """{o nome da linha: as linhas de texto da última coluna, que é a paga}."""
    rows = {}
    for row in re.findall(r"(?s)<tr>(.*?)</tr>", text):
        cells = [html.unescape(re.sub(r"</?[a-z][^<>]*>", " ", c)) for c in re.findall(r"(?s)<t[dh]>(.*?)</t[dh]>", row)]
        if len(cells) > 1:
            label = re.sub(r" \(.*\)$|\*+$", "", " ".join(cells[0].split()))
            rows.setdefault(label, [" ".join(x.split()) for x in cells[-1].splitlines() if x.strip()])
    return rows


def _gemini_model(rows, model):
    if "Input price" not in rows and "Text input price" in rows:  # o que lê texto, imagem e som tem um preço para cada um; aqui, só texto
        rows = {**rows, "Input price": rows["Text input price"]}
    if "Input price" not in rows:
        raise WrongPage(f"não achei a entrada do {model}")
    cells = {field: _gemini_cell(rows[label], model) for field, label in (("entrada", "Input price"), ("saida", "Output price"), ("cache_lido", "Context caching price")) if label in rows}
    limits = {limit for tiers in cells.values() for limit in tiers if limit}
    normal = timeline({f: tiers.get(0) or [] for f, tiers in cells.items() if tiers}, model)
    normal = [{"desde": row["desde"], **dict.fromkeys(FIELDS), "saida": 0.0, **row} for row in normal]  # o que faz vetores não tem saída
    if not limits:
        return normal
    if len(limits) > 1:
        raise WrongPage(f"não entendi a faixa de pedido grande do {model}")
    limit = limits.pop()
    large = timeline({f: tiers.get(limit) or tiers[0] for f, tiers in cells.items() if tiers}, model)
    return _with_big(normal, limit * 1000, [{**dict.fromkeys(FIELDS), **row} for row in large], model)


def _gemini_cell(lines, model):
    """{0: [(o dia, o preço)], 200: o de mais de 200 mil tokens}; {} quando não há. O preço à parte do áudio não entra: a conta não separa o áudio do texto."""
    if lines[:1] == ["Not available"]:
        return {}
    tiers, audio = {}, {}
    for line in lines:
        if NOTES.match(line):
            continue
        value, start = split_date(line)
        m = GEMINI_PRICE.fullmatch(value)
        if not m:
            raise WrongPage(f"não entendi um preço do {model}: {line[:80]}")
        into = audio if m.group(2) == "audio" else tiers
        into.setdefault(int(m.group(4)) if m.group(3) == ">" else 0, []).append((start, money(m.group(1))))
    if not tiers and not audio:
        raise WrongPage(f"não achei um preço do {model}")
    return tiers or audio


def read_chatgpt(text, uses):
    limit, models = _gpt_limit(text), {}
    for table in markdown_tables(between(text, r"(?m)^### Standard pricing data$", r"(?m)^### ")):
        for row in table:
            model = row.get("Model", "")
            if not GPT.fullmatch(model):
                continue
            if model in models:
                raise WrongPage(f"duas linhas do {model}")
            short = "Short context " if "Short context input" in row else ""
            normal = _gpt_row(row, short, model)
            big = _gpt_row(row, "Long context ", model) if short and row.get("Long context input", "-") != "-" else None
            models[model] = _with_big(normal, limit, big, model) if big else normal
    rest = text[re.search(r"(?m)^### Standard pricing data$", text).end():]
    return models, {"busca": one_price(rest, r"\| Web search \| Web search \(incl\. images\) \| \$([\d.]+) / 1k calls", "busca na internet"),
                    "fala": one_price(rest, r"\| " + re.escape(uses["chatgpt"]["fala"][0]) + r" \| Transcription \|(?: - \|)+ \$([\d.]+) / minute \|", "fala por minuto")}


def _gpt_limit(text):
    found = set(re.findall(r"for requests with up to ([\d,]{1,9}) input tokens, including cached input", text))
    if len(found) != 1:
        raise WrongPage("não achei a partir de quantos tokens o pedido é grande")
    return int(found.pop().replace(",", ""))


def _gpt_row(row, group, model):
    names = {"entrada": "input", "saida": "output", "cache_lido": "cached input", "cache_gravado": "30m write"}
    cells = {}
    for field, name in names.items():
        cell = row.get(group + name if group else name.capitalize(), "-")
        value, start = split_date(cell)
        m = re.fullmatch(MONEY, value)
        if not m and (cell != "-" or field in ("entrada", "saida")):
            raise WrongPage(f"não entendi um preço do {model}: {cell[:80]}")
        cells[field] = [(start, money(m.group(1)))] if m else [(None, None)]
    return timeline(cells, model)


READERS = {"claude": read_claude, "gemini": read_gemini, "chatgpt": read_chatgpt}


def read_page(company, text, uses):
    """({modelo: as linhas dele}, {"busca", "fala"?: as linhas}) de uma página, conferida."""
    models, extra = READERS[company](text, uses)
    if len(models) < MIN_MODELS:
        raise WrongPage(f"só {len(models)} modelos")
    for model, rows in models.items():
        if not MODEL_ID.fullmatch(model) or not model.startswith(PREFIX[company]):
            raise WrongPage(f"modelo de outro formato: {model[:60]}")
        if any(row["entrada"] in (None, 0) or row["saida"] is None for row in rows):
            raise WrongPage(f"falta um preço do {model}")
        for row in rows:
            if "grande" in row:
                check_jump(row, row["grande"], f"a faixa grande do {model}")
    return models, extra


# ---------- juntar com a tabela ----------

def prices_of(row):
    return {k: v for k, v in row.items() if k != "desde"}


def in_effect(rows, today):
    """A linha que vale hoje: a de maior desde que já chegou."""
    return max((r for r in rows if r["desde"] <= today), key=lambda r: r["desde"], default=None)


def check_jump(before, now, what):
    for field, a in prices_of(before).items():
        b = now.get(field)
        if field != "grande" and a and isinstance(b, (int, float)) and not a / MAX_JUMP <= b <= a * MAX_JUMP:
            raise WrongPage(f"salto grande demais em {what}: de {a} para {b}")


def merge_rows(old, new, today, what):
    """As linhas de hoje em diante. O preço que não mudou mantém o seu desde; o que mudou vale do dia que a página diz ou, sem dia, de hoje."""
    now, before = in_effect(new, today), in_effect(old or [], today)
    if not now:
        raise WrongPage(f"{what} sem preço para hoje")
    if before:
        check_jump(before, now, what)
    same = before and prices_of(before) == prices_of(now)
    rows = [{**now, "desde": before["desde"] if same else now["desde"] or today}]
    for row in new:
        if row["desde"] > today:
            check_jump(now, row, what)
            rows.append(row)
    return rows


def merge(data, company, page, today):
    """A tabela com a página de uma empresa; a de antes não muda. O modelo que sumiu da página fica com o último preço."""
    models, extra = page
    out = {**data, "modelos": dict(data["modelos"]), "empresas": dict(data["empresas"])}
    for model, rows in models.items():
        out["modelos"][model] = merge_rows(data["modelos"].get(model), rows, today, model)
    old = data["empresas"].get(company, {})
    out["empresas"][company] = {**old, **{k: merge_rows(old.get(k), rows, today, f"{k} do {NAMES[company]}") for k, rows in extra.items()}, "lido": today, "fonte": READABLE[company]}
    return out


def update(table, today, get=fetch.page, *, uses):
    """(a tabela nova, {empresa: a página não entendida}, {empresa: por que não abriu}). uses: os modelos que os módulos usam por conta própria (ai_models.in_use)."""
    data, wrong, failed = table["data"], {}, {}
    for company, url in PAGES.items():
        try:
            data = merge(data, company, read_page(company, get(url), uses), today)
        except WrongPage as e:
            wrong[company] = str(e)
        except fetch.FetchError as e:
            failed[company] = str(e)
        except (ValueError, LookupError, TypeError) as e:
            wrong[company] = f"não entendi a página ({type(e).__name__})"
    return {**table, "updated": max(table["updated"], *(c["lido"] for c in data["empresas"].values())), "data": data}, wrong, failed


def changes(before, now):
    """O que mudou de preço, em frases; [] quando só o dia da leitura andou."""
    said = []
    for model, rows in now["modelos"].items():
        old = before["modelos"].get(model)
        if old != rows:
            said.append(f"{model}: " + ", depois ".join(f"{r['entrada']:g} e {r['saida']:g}" + (f" desde {r['desde']}" if i else "") for i, r in enumerate(rows)) + ("" if old else " (novo)"))
    for company, info in now["empresas"].items():
        said += [f"{k} do {NAMES[company]}: {info[k][0]['preco']:g}" for k in ("busca", "fala") if k in info and before["empresas"].get(company, {}).get(k) != info[k]]
    return said


def compare_models_dev(data, raw, today):
    """[(modelo, campo, o preço daqui, o de lá)] do que não bate com o models.dev; só para o resumo da ação."""
    other, out = json.loads(raw), []
    keys = {"entrada": "input", "saida": "output", "cache_lido": "cache_read", "cache_gravado": "cache_write"}
    for company, source in MODELS_DEV_SOURCE.items():
        theirs = {re.sub(r"-\d{4}-?\d{2}-?\d{2}$", "", i): m.get("cost") for i, m in other[source]["models"].items() if isinstance(m, dict)}
        for model, rows in data["modelos"].items():
            cost = theirs.get(model) if model.startswith(PREFIX[company]) else None
            if not isinstance(cost, dict):
                continue
            row = in_effect(rows, today)
            out += [(model, field, row[field], cost[key]) for field, key in keys.items() if row.get(field) is not None and isinstance(cost.get(key), (int, float)) and abs(cost[key] - row[field]) > 1e-9]
    return out


def compact(value):
    return json.dumps(value, ensure_ascii=False)


def dump(table):
    """Um modelo por linha: a mudança de preço aparece no git."""
    line = compact
    head = "".join(f'"{k}": {line(table[k])},\n' for k in ("name", "updated", "source", "about"))
    parts = ",\n".join(f'"{part}": {{\n' + ",\n".join(f"{line(k)}: {line(v)}" for k, v in sorted(table["data"][part].items())) + "\n}" for part in ("empresas", "modelos"))
    return f'{{\n{head}"data": {{\n{parts}\n}}\n}}\n'
