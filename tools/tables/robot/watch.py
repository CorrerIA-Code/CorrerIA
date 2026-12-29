"""A vigia: as páginas e os PDFs oficiais das tabelas que uma pessoa precisa ler (vacinas, ICMS e imposto). Não muda tabela nenhuma: guarda o texto e a impressão
digital de cada um e, quando mudou, diz o que mudou."""
import difflib
import hashlib
import html
import io
import re
import zipfile
import zlib

import fetch

RECEITA = "https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas"
CMED = "https://www.gov.br/anvisa/pt-br/assuntos/medicamentos/cmed/precos"
SHEET_BYTES = 12 * 1024 * 1024  # do começo de cada parte da planilha: o cabeçalho está nas primeiras linhas
STATES = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()
# o dia em que alguém imprimiu ou gerou o arquivo não é mudança
PRINTED = re.compile(r"(?i)\s*(?:(?:impress|gerad|emitid)[oa] em\b.*|\d{2}/\d{2}/\d{4},? \d{2}:\d{2}\b.*)")
MAX_DIFF_LINES, MAX_LINE = 40, 300


# ---------- o texto de cada tipo de página ----------

def sentences(text):
    """Uma frase por linha: a quebra de linha da página muda sem o texto mudar."""
    return re.sub(r"(?<=[.;:]) (?=\S)", "\n", " ".join(text.split()))


def read_pdf(url, get):
    pages = []
    for page in fetch.pdf_text(get(url), layout=True).split("\f"):
        lines = [x for x in page.splitlines() if x.strip()]
        for i in (-1, 0):  # o número da página, no pé ou no alto
            if lines and re.fullmatch(r"\s*(?:Página\s+)?\d{1,4}(?:\s*(?:de|/)\s*\d{1,4})?\s*", lines[i]):
                lines.pop(i)
        pages += [x for x in lines if not PRINTED.fullmatch(x)]
    return sentences("\n".join(pages))


def read_links(pattern):
    def read(url, get):
        return "\n".join(fetch.links(_page(url, get), url, pattern))
    return read


def read_content(url, get):
    """O texto do meio da página, sem o menu."""
    return sentences(" ".join(fetch.element_text(_page(url, get), "content-core").split()))


def read_section(start, end):
    """O texto da página entre dois títulos."""
    def read(url, get):
        text = " ".join(fetch.element_text(_page(url, get), "content-core").split())
        m = re.search(f"{start}.*?(?={end})", text)
        if not m:
            raise fetch.FetchError(f"não achei «{start}» na página")
        return sentences(m.group())
    return read


def read_states(url, get):
    """A tabela dos estados: uma linha por estado, com as alíquotas."""
    rows = {}
    for row in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", _page(url, get)):
        cells = [" ".join(html.unescape(re.sub(r"<[^>]*>", " ", c)).split()) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", row)]
        if cells and cells[0] in STATES and any("%" in c for c in cells):
            rows.setdefault(cells[0], " | ".join(cells))
    if len(rows) != len(STATES):
        raise fetch.FetchError(f"achei {len(rows)} dos 27 estados")
    return "\n".join(rows[s] for s in STATES)


def read_price_columns(url, get):
    """As colunas de preço máximo da planilha da CMED: uma nova quer dizer que um estado mudou para uma alíquota que não existia."""
    sheets = fetch.links(_page(url, get), url, r"/lista_pmc_\d{8}_\d+\.xlsx(?:/@@download/file)?$")
    if not sheets:
        raise fetch.FetchError("não achei a planilha na página")
    rates = _header_rates(get(sheets[-1]))
    if len(rates) < 5:
        raise fetch.FetchError("não achei as colunas na planilha")
    return "\n".join(f"PMC {r}%" for r in sorted(rates, key=lambda r: float(r.replace(",", "."))))


def _header_rates(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            def start(name):
                with z.open(name) as f:
                    return f.read(SHEET_BYTES).decode("utf-8", "replace")
            texts = [html.unescape("".join(re.findall(r"<t(?:\s[^>]*)?>([^<]*)</t>", x))) for x in start("xl/sharedStrings.xml").split("</si>")]
            for name in (n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)):
                for row in start(name).split("</row>")[:300]:
                    cells = [texts[int(i)] for i in re.findall(r'<c\s[^>]*t="s"[^>]*><v>(\d{1,7})</v>', row) if int(i) < len(texts)]
                    rates = {m.group(1) for c in cells if (m := re.fullmatch(r"PMC (\d{1,2}(?:,\d)?) ?%", " ".join(c.split())))}
                    if rates:
                        return rates
    except (KeyError, EOFError, zlib.error, zipfile.BadZipFile) as e:
        raise fetch.FetchError("a planilha não abriu") from e
    return set()


def _page(url, get):
    return get(url).decode("utf-8", "replace")


# ---------- o que vigiar ----------

# (nome, as tabelas que dependem dela, o que é, o endereço ou None: o source da primeira, como ler)
PAGES = [
    ("vaccines-instruction", ("vaccines",), "Instrução Normativa do Calendário Nacional de Vacinação", None, read_pdf),
    ("vaccines-list", ("vaccines",), "Publicações de vacinação do Ministério da Saúde (a instrução do ano que vem)", "https://www.gov.br/saude/pt-br/vacinacao/publicacoes",
     read_links(r"instrucao-normativa[^/]*calendario")),
    ("tax-investments", ("investment-tax",), "Receita Federal: imposto sobre os rendimentos de capital em 2026", f"{RECEITA}/2026", read_section("Rendimentos de Capital", "Participação nos Lucros")),
    ("tax-education", ("income-tax",), "Receita Federal: os limites anuais do imposto de renda de 2026", f"{RECEITA}/2026", read_section("Dedução anual por dependente", "Tabela de Redução Anual")),
    ("tax-years", ("investment-tax", "income-tax"), "Receita Federal: as tabelas de cada ano (a do ano que vem)", RECEITA, read_links(r"/tabelas/20\d\d$")),
    ("icms-columns", ("medicine-icms",), "Anvisa: as alíquotas que a planilha de preços tem", CMED, read_price_columns),
    ("allergens", ("allergens",), "Anvisa: o que o rótulo tem de dizer, também os alimentos que causam alergia", "https://www.gov.br/anvisa/pt-br/assuntos/alimentos/rotulagem", read_content),
    ("icms-states", ("medicine-icms",), "Brasil Indicadores: o ICMS geral de cada estado (não é fonte oficial: confira na lei do estado)", "https://brasilindicadores.com.br/icms/", read_states),
]


def fingerprint(text):
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()


def difference(before, now):
    """As frases que saíram (-) e as que entraram (+), até um limite."""
    changed = [x for x in difflib.unified_diff(before.splitlines(), now.splitlines(), lineterm="", n=0) if x[:1] in "+-" and x[:3] not in ("+++", "---")]
    lines = [x[:MAX_LINE] + ("…" if len(x) > MAX_LINE else "") for x in changed[:MAX_DIFF_LINES]]
    return "\n".join(lines + ([f"… e mais {len(changed) - MAX_DIFF_LINES} linhas"] if len(changed) > MAX_DIFF_LINES else []))


def read_all(sources, get=fetch.download):
    """({nome: o texto de agora}, {nome: por que não deu para ler}). sources: {tabela: o endereço da fonte dela}."""
    texts, failed = {}, {}
    for name, tables, _, url, read in PAGES:
        try:
            text = read(url or sources[tables[0]], get)
            if not text:
                raise fetch.FetchError("a página veio sem o que ler")
            texts[name] = text
        except fetch.FetchError as e:
            failed[name] = str(e)
        except (ValueError, LookupError) as e:  # uma página de forma nova não para as outras
            failed[name] = f"não entendi a página ({type(e).__name__})"
    return texts, failed


def compare(saved, before, texts, sources, today):
    """Cada página contra a guardada: (o que guardar, as que mudaram). saved: {nome: {fingerprint, since}}; before: {nome: o texto guardado}. A primeira leitura de
    uma página só é guardada."""
    state, changes = dict(saved), []
    for name, tables, title, url, _ in PAGES:
        if name not in texts:
            continue
        mark = fingerprint(texts[name])
        old = saved.get(name)
        if old and old["fingerprint"] == mark:
            continue
        state[name] = {"title": title, "url": url or sources[tables[0]], "fingerprint": mark, "since": today}
        if old:
            changes.append({"name": name, "tables": tables, "title": title, "url": url or sources[tables[0]], "fingerprint": mark, "difference": difference(before.get(name, ""), texts[name])})
    return state, changes
