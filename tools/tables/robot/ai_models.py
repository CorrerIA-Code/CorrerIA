"""O dia em que cada modelo de IA sai do ar, lido das páginas oficiais de descontinuação do Google, da Anthropic e da OpenAI, com o que cada uma manda usar no lugar.
Uma página que não foi entendida inteira não troca nada daquela empresa. Quando duas partes oficiais dizem dias diferentes, vale o mais cedo."""
import datetime
import html
import re

import ai_prices
import fetch

CLAUDE, GEMINI, CHATGPT = "claude", "gemini", "chatgpt"
PAGES = {CLAUDE: "https://platform.claude.com/docs/en/about-claude/model-deprecations.md", GEMINI: "https://ai.google.dev/gemini-api/docs/deprecations.md.txt",
         CHATGPT: "https://developers.openai.com/api/docs/deprecations.md"}
READABLE = {CLAUDE: "https://platform.claude.com/docs/en/about-claude/model-deprecations", GEMINI: "https://ai.google.dev/gemini-api/docs/deprecations",
            CHATGPT: "https://developers.openai.com/api/docs/deprecations"}
# o Google também diz datas na lista de modelos e nas novidades; a que não abre não faz falta
GEMINI_OTHERS = ("https://ai.google.dev/gemini-api/docs/models.md.txt", "https://ai.google.dev/gemini-api/docs/changelog.md.txt")
OWN = {CLAUDE: re.compile(r"claude-[a-z0-9.-]{1,60}"), GEMINI: re.compile(r"(?:gemini|text-embedding)-[a-z0-9.-]{1,60}"),
       CHATGPT: re.compile(r"(?:gpt|o\d|whisper|tts|text-embedding|chatgpt)-?[a-z0-9.-]{0,60}")}
MIN_ROWS = {CLAUDE: 8, GEMINI: 40, CHATGPT: 40}
KEEP_DAYS = 365  # o que saiu há mais de um ano não interessa mais
SOON_DAYS = 180  # quanto antes uma pessoa precisa olhar o fim de um modelo que os módulos usam por conta própria
# o que serve em cada uso: a fala e o sentido não aceitam qualquer substituto
FITS = {"fala": re.compile(r"transcribe(?!.*(?:live|realtime))"), "sentido": re.compile(r"embedding")}
UNFIT = re.compile(r"(?:^|-)(?:live|realtime|preview|exp)(?:-|$)")
MONTHS = "|".join(ai_prices.MONTHS)
LONG_DAY, SHORT_DAY = re.compile(rf"({MONTHS}) (\d{{1,2}}), (20\d\d)"), re.compile(r"([A-Z][a-z]{2}) (\d{1,2}), (20\d\d)")
NO_DAY = {"No shutdown date announced", "N/A", "To be announced"}
CODE = re.compile(r"`([a-z0-9.-]{2,70})`")


def _day(text):
    """«January 22, 2027» ou «Jan 6, 2027» em AAAA-MM-DD; None no que não é um dia."""
    m = LONG_DAY.fullmatch(text) or SHORT_DAY.fullmatch(text)
    if not m:
        return None
    months = [name[:len(m.group(1))] for name in ai_prices.MONTHS]
    if m.group(1) not in months:
        return None
    try:
        return datetime.date(int(m.group(3)), months.index(m.group(1)) + 1, int(m.group(2))).isoformat()
    except ValueError:
        return None


def _ids(text, company):
    return [i for i in dict.fromkeys(CODE.findall(text)) if OWN[company].fullmatch(i)]


def _put(found, conflicts, model, day, options):
    """O dia mais cedo vale; dois dias diferentes viram um conflito."""
    old = found.get(model)
    if old and old["dia"] != day:
        conflicts.setdefault(model, set()).update((old["dia"], day))
    found[model] = {"dia": min(day, old["dia"]) if old else day, "trocas": (old or {}).get("trocas") or [i for i in options if i != model]}


def read_claude(text):
    """({modelo: {dia, trocas}}, {modelo: {os dias que não batem}}, quantas linhas): a tabela do estado e, embaixo, a história com o substituto."""
    found, conflicts, rows = {}, {}, 0
    for table in ai_prices.markdown_tables(text):
        for row in table:
            if "API model name" in row:
                rows += 1
                when, model = row.get("Tentative retirement date", ""), row["API model name"].strip("`")
                day = _day(when)
                if not OWN[CLAUDE].fullmatch(model) or not (day or when in NO_DAY or re.fullmatch(rf"Not sooner than (?:{MONTHS}) \d{{1,2}}, 20\d\d", when)):
                    raise fetch.WrongPage(f"não entendi a linha do {model[:60]}: {when[:60]}")
                if day:
                    _put(found, conflicts, model, day, [])
            elif "Deprecated model" in row and "Retirement date" in row:
                day = _day(row["Retirement date"])
                for model in _ids(row["Deprecated model"], CLAUDE) if day else ():
                    _put(found, conflicts, model, day, _ids(row.get("Recommended replacement", ""), CLAUDE))
    return found, conflicts, rows


def _html_rows(text):
    for row in re.findall(r"(?s)<tr>(.*?)</tr>", text):
        yield [" ".join(html.unescape(re.sub(r"</?[a-z][^<>]*>", " ", cell)).split()) for cell in re.findall(r"(?s)<t[hd][^>]*>(.*?)</t[hd]>", row)]


def read_gemini(text):
    found, conflicts, rows = {}, {}, 0
    for section in re.split(r"(?m)^## ", text)[1:]:
        for cells in _html_rows(section):
            models = _ids(cells[0], GEMINI) if len(cells) == 4 else []
            if not models:
                continue
            rows, day = rows + 1, _day(cells[2])
            if not day and cells[2] not in NO_DAY:
                raise fetch.WrongPage(f"não entendi o dia do {models[0]}: {cells[2][:60]}")
            for model in models if day else ():
                _put(found, conflicts, model, day, _ids(cells[3], GEMINI))
    return found, conflicts, rows


def read_chatgpt(text):
    found, conflicts, rows = {}, {}, 0
    for table in ai_prices.markdown_tables(re.sub(r'<a id="[^"]*"></a>', "", text)):
        for row in table:
            affected = row.get("Affected model") or row.get("Affected model or feature")
            day = _day(row.get("Shutdown date", "").strip("* "))
            if affected is None or not day:
                continue
            for model in _ids(affected.split(" Historical price")[0], CHATGPT):
                rows += 1
                _put(found, conflicts, model, day, _ids(row.get("Recommended replacement") or row.get("Listed replacement", ""), CHATGPT))
    return found, conflicts, rows


READERS = {CLAUDE: read_claude, GEMINI: read_gemini, CHATGPT: read_chatgpt}


def mentions(text):
    """{modelo: dia} das frases soltas do Google («will be shut down January 14, 2026»): só a que fala de um modelo e de um dia."""
    found = {}
    for piece in re.split(r"(?m)^\*   |^## |<tr>|</tr>", text):
        piece = " ".join(piece.split())
        days = set(re.findall(rf"(?:shut ?down|will shut down|will be shut down)(?: on)? ((?:{MONTHS}) \d{{1,2}}, 20\d\d)", piece))
        models = [i for i in _ids(piece, GEMINI)]
        subject = re.search(r"`((?:gemini|text-embedding)-[a-z0-9.-]+)`", piece)
        if len(days) == 1 and subject and len(models) == 1:
            found[subject.group(1)] = _day(days.pop())
    return found


def _path(models, model, use, day):
    """Do modelo até o que serve no lugar dele, neste uso e neste dia: segue os substitutos até um que ainda não saiu. Sem um que sirva, fica o próprio."""
    path = [model]
    while path[-1] in models and models[path[-1]]["dia"] <= day:
        following = next((i for i in models[path[-1]]["trocas"] if i not in path and FITS[use].search(i) and not UNFIT.search(i)), None)
        if not following:
            break
        path.append(following)
    return path


def successor(models, model, use, day):
    return _path(models, model, use, day)[-1]


def in_use(data, today):
    """Os modelos de que os módulos precisam do preço: {empresa: {uso: [o de hoje e o que entra depois dele]}}."""
    far = "9999-12-31"
    return {company: {use: list(dict.fromkeys([successor(data["saem"], model, use, today), successor(data["saem"], model, use, far)])) for use, model in uses.items()}
            for company, uses in data["usos"].items()}


def update(table, today, get=fetch.page):
    """(a tabela nova, {empresa: a página não entendida}, {empresa: por que não abriu}, {modelo: [os dias que não batem]})."""
    data, wrong, failed, conflicts = table["data"], {}, {}, {}
    leaving, companies = dict(data["saem"]), dict(data["empresas"])
    since = (datetime.date.fromisoformat(today) - datetime.timedelta(days=KEEP_DAYS)).isoformat()
    until = (datetime.date.fromisoformat(today) + datetime.timedelta(days=365 * 6)).isoformat()
    for company, url in PAGES.items():
        try:
            found, clash, rows = READERS[company](get(url))
            if rows < MIN_ROWS[company]:
                raise fetch.WrongPage(f"só {rows} linhas entendidas")
            if any(row["dia"] > until for row in found.values()):
                raise fetch.WrongPage("um dia longe demais")
            if company == GEMINI:
                for other in GEMINI_OTHERS:
                    _second_page(found, clash, other, get)
        except fetch.WrongPage as e:
            wrong[company] = str(e)
        except fetch.FetchError as e:
            failed[company] = str(e)
        except (ValueError, LookupError, TypeError) as e:
            wrong[company] = f"não entendi a página ({type(e).__name__})"
        else:
            found = {model: {"empresa": company, **row} for model, row in found.items()}
            # o que os módulos usam por conta própria leva ao substituto pela linha dele: sem ela, um ano depois eles voltariam ao que já saiu
            needed = {i for use, model in data["usos"].get(company, {}).items() for i in _path(leaving | found, model, use, until)}
            leaving = {model: row for model, row in leaving.items() if row["empresa"] != company or model in needed}
            leaving.update({model: row for model, row in found.items() if row["dia"] >= since or model in needed})
            companies[company] = {"lido": today, "fonte": READABLE[company]}
            conflicts.update({model: sorted(days) for model, days in clash.items() if model in leaving})
    leaving = dict(sorted(leaving.items(), key=lambda x: (x[1]["empresa"], x[1]["dia"], x[0])))
    return {**table, "updated": max(table["updated"], *(c["lido"] for c in companies.values())), "data": {**data, "empresas": companies, "saem": leaving}}, wrong, failed, conflicts


def _second_page(found, clash, url, get):
    try:
        said = mentions(get(url))
    except fetch.FetchError:
        return
    for model, day in said.items():
        if model in found:
            _put(found, clash, model, day, [])


def changes(before, now):
    """O que mudou, em frases; [] quando só o dia da leitura andou."""
    said = []
    for model, row in now["saem"].items():
        old = before["saem"].get(model)
        if not old:
            said.append(f"{model} sai em {row['dia']}")
        elif old != row:
            said.append(f"{model}: de {old['dia']} para {row['dia']}" if old["dia"] != row["dia"] else f"{model}: outro substituto")
    return said


def ending(data, today):
    """[(empresa, uso, modelo, dia, o que entra ou "")] dos que os módulos usam por conta própria e que saem logo."""
    limit = (datetime.date.fromisoformat(today) + datetime.timedelta(days=SOON_DAYS)).isoformat()
    out = []
    for company, uses in data["usos"].items():
        for use, chosen in uses.items():
            model = successor(data["saem"], chosen, use, today)
            day = data["saem"].get(model, {}).get("dia", "")
            if day and day <= limit:
                following = successor(data["saem"], model, use, day)
                out.append((company, use, model, day, following if following != model else ""))
    return out


def dump(table):
    """Um modelo por linha: a mudança aparece no git."""
    line, data = ai_prices.compact, table["data"]
    head = "".join(f'"{k}": {line(table[k])},\n' for k in ("name", "updated", "source", "about"))
    block = lambda key: f'"{key}": {{\n' + ",\n".join(f"{line(k)}: {line(v)}" for k, v in data[key].items()) + "\n}"  # noqa: E731
    return f'{{\n{head}"data": {{\n' + ",\n".join(block(k) for k in ("empresas", "usos", "medidas", "saem")) + "\n}\n}\n"
