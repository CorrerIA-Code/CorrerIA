"""A lista da Farmácia Popular: acha o PDF mais novo na página do Ministério da Saúde, lê e, só com tudo conferido, vira a tabela.

O PDF é uma tabela de três colunas: o produto, a indicação e o código de barras. Só vale quando ela foi entendida inteira: cada código uma vez só, e tantas
linhas quantos códigos há no texto. O código com o dígito final errado (a de outubro de 2026 tem um) fica fora: a câmera nunca o leria. Uma indicação nova para
aqui com o nome dela: confira na página e ponha em INDICATIONS."""
import difflib
import json
import re

import fetch

START = "https://www.gov.br/saude/pt-br/composicao/sectics/farmacia-popular"
MAX_PAGES = 12
MIN_MEDICINES, MAX_WRONG_CODES, MAX_TURN = 25, 0.05, 1 / 3
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
IN_LINK = {m.replace("ç", "c"): i for i, m in enumerate(MONTHS, 1)}
# como está no PDF e como fica na tela; a mais comprida primeiro (DIABETES é o começo de outra)
INDICATIONS = {"DIABETES MELLITUS + DOENÇA CARDIOVASCULAR": "diabetes mellitus com doença cardiovascular",
               "DIABETES MELLITUS + DOENÇA": "diabetes mellitus com doença cardiovascular",  # como a lista de março de 2026 corta
               "DOENÇA DE PARKINSON": "doença de Parkinson",
               "ANTICONCEPÇÃO": "anticoncepção", "OSTEOPOROSE": "osteoporose", "DISLIPIDEMIA": "dislipidemia", "HIPERTENSÃO": "hipertensão",
               "DIABETES": "diabetes", "GLAUCOMA": "glaucoma", "RINITE": "rinite", "ASMA": "asma"}
SAME_WORD = 0.88  # «RINIITE», na lista de junho de 2026, é RINITE
NOT_ROWS = re.compile(r"Página \d+ de \d+|Lista de Medicamentos|PRODUTO( INDICAÇÃO)?|INDICAÇÃO|CÓDIGO DE( BARRAS)?|BARRAS|.*Atualizada em.*")


class WrongList(Exception):
    """A lista não foi entendida ou não passou numa conferência."""


# ---------- achar ----------

def link_month(url):
    """(ano, mês, a cópia) do nome do arquivo: «lista-de-medicamentos-ean-outubro-2026-1.pdf» → (2026, 10, 1). None sem o mês."""
    m = re.search(r"-(" + "|".join(IN_LINK) + r")-(?:de-)?(20\d\d)(?:-(\d{1,2}))?\.pdf$", url)
    return (int(m.group(2)), IN_LINK[m.group(1)], int(m.group(3) or 0)) if m else None


def find_newest(get=fetch.page):
    """(endereço, (ano, mês)) da lista de medicamentos mais nova. As páginas mudam de lugar: anda pelas do programa, primeiro as dos códigos de barras e a do ano
    mais novo, até achar."""
    waiting, seen, best = [START], set(), None
    while waiting and len(seen) < MAX_PAGES:
        waiting.sort(key=_priority)
        url = waiting.pop(0)
        seen.add(url)
        try:
            text = get(url)
        except fetch.FetchError:
            if url == START:
                raise
            continue
        lists = [(link_month(u)[:3], u) for u in fetch.links(text, url, r"medicamento[^/]*\.pdf$") if link_month(u)]
        best = max([*lists, *([best] if best else [])], default=None)
        if best and best[0][0] == _year(url):  # a pasta do ano mais novo que tem lista
            break
        waiting += [u for u in fetch.links(text, url, "^" + re.escape(START) + r"/[a-z0-9/-]+$") if u not in seen and u not in waiting]
    if not best:
        raise WrongList("Não achei a lista de medicamentos nas páginas do programa.")
    return best[1], best[0][:2]


def _year(url):
    m = re.search(r"/(20\d\d)$", url)
    return int(m.group(1)) if m else 0


def _priority(url):
    return (0 if "codigos-de-barras" in url else 1 if "publicacoes" in url else 2, -_year(url), len(url))


# ---------- ler ----------

def is_ean(code):
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(code[:12]))
    return len(code) == 13 and (10 - total % 10) % 10 == int(code[12])


def screen_name(name):
    """«LOSARTANA POTÁSSICA 50MG» vira «Losartana potássica 50 mg»."""
    name = re.sub(r"(\d)\s*(mg|mcg|ui)\b", r"\1 \2", " ".join(name.lower().split())).replace(" ui/ml", " UI/ml").replace(" - ", ", ")
    return name[:1].upper() + name[1:]


def _footer(text):
    """(mês, dia) do pé da página: «Outubro - 2026 Atualizada em 16/10/2026» ou só «Atualizada em 18/06/2026»."""
    m = re.search(r"Atualizada em (\d\d)/(\d\d)/(20\d\d)", text)
    if not m:
        raise WrongList("Não achei o dia no pé da página (Atualizada em 16/10/2026).")
    day, month, year = m.groups()
    named = re.search(r"(?i)\b(" + "|".join(MONTHS) + r")\b[^\n]{0,20}?(20\d\d) Atualizada em", text)
    return f"{named.group(2)}-{MONTHS.index(named.group(1).lower()) + 1:02d}" if named else f"{year}-{month}", f"{year}-{month}-{day}"


def _split_indication(text):
    """(o nome, para que serve) de «LOSARTANA POTÁSSICA 50MG HIPERTENSÃO»; None sem uma indicação conhecida. Vale também com uma letra trocada."""
    words = text.split()
    for exact in (True, False):
        for known, what_for in INDICATIONS.items():
            size = len(known.split())
            end = " ".join(words[-size:])
            if len(words) > size and (end == known if exact else difflib.SequenceMatcher(None, end, known).ratio() >= SAME_WORD):
                return " ".join(words[:-size]), what_for
    return None


def _rows(text):
    """Cada linha da tabela: (nome, para que serve, código)."""
    rows, rest = [], []
    for line in text.replace("\f", "\n").splitlines():
        line = " ".join(line.split())
        if not line or NOT_ROWS.fullmatch(line):
            continue
        rest.append(line)
        joined = " ".join(rest)
        m = re.fullmatch(r"(.+?) (\d{8,14})", joined)
        if not m:
            continue
        found = _split_indication(m.group(1))
        if not found:
            raise WrongList(f"Não conheço a indicação desta linha: {joined[:160]}")
        name, what_for = found
        if any(f" {i} " in name + " " for i in INDICATIONS):  # o código da linha de cima não veio, e as duas se juntaram
            raise WrongList(f"Duas linhas juntas, a primeira sem código: {joined[:160]}")
        rows.append((screen_name(name), what_for, m.group(2)))
        rest = []
    if rest:
        raise WrongList(f"Sobrou texto sem código: {' '.join(rest)[:160]}")
    return rows


def read_list(text):
    """O texto do PDF vira ({mes, atualizada, remedios}, os códigos com o dígito errado)."""
    month, day = _footer(text)
    rows = _rows(text)
    codes = [c for _, _, c in rows]
    if len(set(codes)) != len(codes):
        raise WrongList("Há um código de barras repetido.")
    if len(codes) != len(re.findall(r"(?<!\d)\d{13}(?!\d)", text)) or not codes:
        raise WrongList("Nem todos os códigos do texto entraram na tabela.")
    medicines = {}
    for name, what_for, code in rows:
        if is_ean(code):
            medicines.setdefault((name, what_for), []).append(code)
    return ({"mes": month, "atualizada": day, "remedios": [{"nome": n, "para": w, "codigos": sorted(cs)} for (n, w), cs in sorted(medicines.items())]},
            [c for c in codes if not is_ean(c)])


# ---------- conferir ----------

def codes_of(data):
    return {c for r in data["remedios"] for c in r["codigos"]}


def check_change(new, wrong, old, link_date):
    """O bom senso: a lista é a do mês do arquivo, não é mais velha que a de agora, e não some nem entra mais de um terço de uma vez."""
    if new["mes"] != f"{link_date[0]}-{link_date[1]:02d}":
        raise WrongList(f"O arquivo diz {link_date[1]:02d}/{link_date[0]}, e o pé da página, {new['mes']}.")
    if (new["mes"], new["atualizada"]) < (old["mes"], old["atualizada"]):
        raise WrongList(f"A lista mais nova da página é a de {new['mes']}, mais velha que a nossa, de {old['mes']}.")
    if len(new["remedios"]) < MIN_MEDICINES:
        raise WrongList(f"Só {len(new['remedios'])} remédios.")
    before, now = codes_of(old), codes_of(new)
    if len(wrong) > MAX_WRONG_CODES * len(now):
        raise WrongList(f"{len(wrong)} códigos com o dígito errado.")
    names = [{r["nome"] for r in d["remedios"]} for d in (old, new)]
    for what, a, b in (("códigos", before, now), ("remédios", *names)):
        for change, count in (("saem", len(a - b)), ("entram", len(b - a))):
            if count > MAX_TURN * len(a):
                raise WrongList(f"Mudança grande demais: {change} {count} {what} de {len(a)}.")


def dump(table):
    """Um remédio por linha: a mudança de um mês para o outro aparece no git."""
    head = "".join(f'"{k}": {json.dumps(table[k], ensure_ascii=False)},\n' for k in ("name", "updated", "source", "about"))
    data = table["data"]
    body = ",\n".join(json.dumps(r, ensure_ascii=False) for r in data["remedios"])
    others = ",\n".join(json.dumps(r, ensure_ascii=False) for r in data.get("outros") or [])
    return f'{{\n{head}"data": {{"mes": "{data["mes"]}", "atualizada": "{data["atualizada"]}", "remedios": [\n{body}\n]{f', "outros": [\n{others}\n]' if others else ""}}}\n}}\n'


def update(table, today, get=fetch.page, read=lambda url: fetch.pdf_text(fetch.download(url), layout=False)):
    """(a tabela nova, ou None quando nada mudou; o que dizer; o endereço do PDF)."""
    url, link_date = find_newest(get)
    try:
        new, wrong = read_list(read(url))
        check_change(new, wrong, table["data"], link_date)
    except (WrongList, fetch.FetchError) as e:
        e.url = url
        raise
    if table["data"].get("outros"):  # a regra da fralda e do absorvente não está no PDF: quem a muda é uma pessoa, pelo watch.py
        new["outros"] = table["data"]["outros"]
    before, now = codes_of(table["data"]), codes_of(new)
    said = f"lista de {new['mes']}, atualizada em {new['atualizada']}: {len(new['remedios'])} remédios, {len(now)} códigos ({len(now - before)} novos, {len(before - now)} saíram)"
    if wrong:
        said += f"; fora, com o dígito errado: {', '.join(wrong)}"
    return None if new == table["data"] else {**table, "updated": today, "data": new}, said, url
