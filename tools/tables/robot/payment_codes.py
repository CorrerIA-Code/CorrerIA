"""Os códigos de pagamento da nota fiscal (payment-codes.json): toda semana, o robô acha no Portal da NF-e a tabela mais nova dos meios de pagamento e a das bandeiras de cartão,
lê as duas e compara com a nossa. Não muda a tabela: o nome curto que a pessoa lê é uma pessoa que escolhe."""
import html
import io
import re
import urllib.parse
import zipfile

import fetch

TABLE, NAME = "payment-codes", "Pagamento da nota fiscal"
SOURCE = "https://www.nfe.fazenda.gov.br/portal/listaConteudo.aspx?tipoConteudo=/NJarYc9nus="
LISTS = {"formas": ("a forma de pagamento", r"tabela de meios de pagamento"), "bandeiras": ("a bandeira", r"tabela de bandeiras")}
FILE_BYTES, PART_BYTES = 2 * 1024 * 1024, 4 * 1024 * 1024


def find_file(page, title):
    """O arquivo publicado por último com este título."""
    found = []
    for target, inside in re.findall(r'(?is)<a\b[^>]*?href="([^"]{1,300})"[^>]*>(.{1,600}?)</a>', page):
        text = fetch.plain(inside)
        if "exibirArquivo.aspx" in target and re.search(title, text, re.I):
            day = re.search(r"publicada em (\d{2})/(\d{2})/(\d{4})", text, re.I)
            found.append(("".join(reversed(day.groups())) if day else "", urllib.parse.urljoin(SOURCE, html.unescape(target))))
    if not found:
        raise fetch.WrongPage(f"não achei «{title}» na lista do Portal")
    return max(found)[1]


def read_codes(data):
    """{código: descrição} da planilha: as linhas que começam com dois números."""
    codes = {}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            def part(name):
                with z.open(name) as f:
                    return f.read(PART_BYTES).decode("utf-8", "replace")
            texts = [html.unescape("".join(re.findall(r"<t(?:\s[^>]*)?>([^<]*)</t>", x))) for x in part("xl/sharedStrings.xml").split("</si>")]
            for row in part("xl/worksheets/sheet1.xml").split("</row>"):
                cells = [texts[int(v)] if 't="s"' in attrs else v for attrs, v in re.findall(r"<c ([^>]*?)>(?:(?!</c>).)*?<v>([^<]*)</v>", row, re.S)]
                if len(cells) > 1 and re.fullmatch(r"\d{1,2}", cells[0].strip()):
                    codes[cells[0].strip().zfill(2)] = " ".join(cells[1].split())
    except (zipfile.BadZipFile, KeyError, ValueError, IndexError) as e:
        raise fetch.WrongPage(f"não entendi a planilha do Portal ({type(e).__name__})") from e
    if len(codes) < 5:
        raise fetch.WrongPage("a planilha do Portal veio sem os códigos")
    return codes


def compare(data, get=fetch.download):
    """[o que mudou no Portal, em frases]."""
    page, news = get(SOURCE, fetch.PAGE_BYTES).decode("utf-8", "replace"), []
    for part, (what, title) in LISTS.items():
        official = read_codes(get(find_file(page, title), FILE_BYTES))
        ours = {row["codigo"]: row.get("oficial", row["nome"]) for row in data[part]}
        news += [f"{what} {code} é nova: {name}" for code, name in official.items() if code not in ours]
        news += [f"{what} {code} mudou de nome: {ours[code]} → {name}" for code, name in official.items() if code in ours and " ".join(ours[code].split()) != name]
        news += [f"{what} {code} saiu do Portal: {ours[code]}. As notas de antes ainda usam: não apague" for code in ours if code not in official]
    return news
