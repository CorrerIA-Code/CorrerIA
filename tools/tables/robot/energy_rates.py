"""Os preços da luz nos dados abertos da ANEEL: toda semana, o robô confere que cada conjunto tem um arquivo com as colunas que o GerencIA lê, que os preços e a bandeira
de hoje estão lá, e se entrou uma distribuidora que a tabela da hora mais cara não conhece. A /api/ dela não aceita robô: aqui, só a página do conjunto e o arquivo."""
import csv
import datetime
import json
import re
import time
import unicodedata
import urllib.parse

import fetch

NAME = "Preços da luz"
SITE = "https://dadosabertos.aneel.gov.br"
RATES, FLAGS, HOURS = "aneel_rates", "aneel_flags", "peak-hours"  # os dois conjuntos, na service-addresses.json, e a tabela da hora mais cara
PAUSE = 10  # segundos entre dois pedidos: o Crawl-Delay do robots.txt dela
PAGE_BYTES = 4 * 1024 * 1024
FEW, LATE_FLAG_DAYS = 50, 70  # menos distribuidoras do que isto não é a lista; a bandeira de um mês sai até o começo dele
# As mesmas do apps/gerencia/app/services/aneel.py: {o que se lê: como a coluna se chama, em minúsculas, sem acento nem espaço}
COLUMNS = {
    RATES: {"company": r"(sig|nom|dsc)?(agente|distribuidora)", "cnpj": r".*cnpj.*", "start": r".*inicio.*vigencia.*", "end": r".*fim.*vigencia.*", "base": r".*base.*tarif.*", "subgroup": r".*subgrupo.*",
            "plan": r".*modalidade.*", "kind": r"(dsc|nom)?classe.*", "subkind": r".*subclasse.*", "detail": r".*detalhe.*", "period": r".*posto.*", "wires": r".*tusd.*", "energy": r"(vlr|valor)te"},
    FLAGS: {"month": r".*competencia.*", "flag": r"(nom|dsc|sig).*bandeira.*", "extra": r"(vlr|valor).*adicional.*bandeira.*"}}
HOME = {"kind": "residencial", "subkind": "residencial", "base": "tarifa de aplicacao", "detail": "nao se aplica"}
PRICES = {("convencional", "nao se aplica"), ("branca", "ponta"), ("branca", "intermediario"), ("branca", "fora ponta")}


def plain(text):
    return " ".join("".join(c for c in unicodedata.normalize("NFD", str(text or "")) if unicodedata.category(c) != "Mn").lower().split())


def find_columns(names, wanted):
    short = {name: re.sub(r"[^a-z0-9]", "", plain(name)) for name in names}
    return {key: next((name for name, text in short.items() if re.fullmatch(pattern, text)), None) for key, pattern in wanted.items()}


class Reader:
    """Um pedido de cada vez, com a pausa que o site pede."""

    def __init__(self, get, sleep):
        self.get, self.sleep, self.asked = get, sleep, 0

    def text(self, url):
        if self.asked:
            self.sleep(PAUSE)
        self.asked += 1
        return self.get(url, PAGE_BYTES).decode("utf-8-sig", "replace")

    def rows(self, file_id, **question):
        """(as colunas, as linhas) de um pedaço do arquivo."""
        query = urllib.parse.urlencode({k: json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else v for k, v in question.items()})
        table = csv.DictReader(self.text(f"{SITE}/datastore/dump/{file_id}?{query}").splitlines())
        return list(table.fieldnames or []), list(table)


def find_file(reader, address, wanted):
    """(o código do arquivo que tem as colunas, os nomes delas), pela página do conjunto. WrongPage diz as que faltam no mais parecido."""
    files = list(dict.fromkeys(re.findall(r"/resource/([0-9a-f-]{36})/download/[^\"'<>\s]{1,200}\.csv", reader.text(address), re.I)))
    if not files:
        raise fetch.WrongPage(f"a página não mostra nenhum CSV: {address}")
    closest = None
    for file_id in files:
        names, _ = reader.rows(file_id, limit=1)
        columns = find_columns(names, wanted)
        missing = [key for key, name in columns.items() if not name]
        if not missing:
            return file_id, columns
        if closest is None or len(missing) < len(closest[0]):
            closest = missing, names
    raise fetch.WrongPage(f"nenhum arquivo de {address} tem as colunas que o GerencIA lê. No mais parecido faltam: {', '.join(closest[0])}. As de hoje: {'; '.join(closest[1])[:400]}")


def companies(reader, file_id, columns, today):
    """As distribuidoras com a tarifa branca valendo hoje."""
    _, rows = reader.rows(file_id, filters={columns["subgroup"]: "B1", columns["plan"]: "Branca"}, fields=f"{columns['company']},{columns['end']}", distinct="true", sort=f"{columns['end']} desc", limit=300)
    found = {row[columns["company"]] for row in rows if (row[columns["end"]] or "") >= today and plain(row[columns["company"]]) not in ("", "nao informado")}
    if len(found) < FEW:
        raise fetch.WrongPage(f"o arquivo dos preços só tem {len(found)} distribuidoras com a tarifa branca de hoje")
    return sorted(found)


def check_prices(reader, file_id, columns, company, today):
    """Os quatro preços de uma casa comum estão no arquivo, com os nomes que o GerencIA procura."""
    _, rows = reader.rows(file_id, filters={columns["subgroup"]: "B1", columns["company"]: company}, sort=f"{columns['start']} desc", limit=400)
    now = [r for r in rows if (r[columns["start"]] or "9") <= today <= (r[columns["end"]] or "") and all(plain(r[columns[k]]) == v for k, v in HOME.items())]
    there = {(plain(r[columns["plan"]]), plain(r[columns["period"]])) for r in now}
    missing = sorted(PRICES - there)
    if missing:
        raise fetch.WrongPage(f"nos preços de {company} faltam: {'; '.join(' '.join(x) for x in missing)}. Os de hoje: {'; '.join(sorted(' '.join(x) for x in there))[:400] or 'nenhum'}")


def check_flag(reader, file_id, columns, today):
    _, rows = reader.rows(file_id, sort=f"{columns['month']} desc", limit=3)
    month = max((str(r[columns["month"]] or "")[:10] for r in rows), default="")
    try:
        days = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(month)).days
    except ValueError as e:
        raise fetch.WrongPage(f"a bandeira do mês não diz mais o mês: {month[:40]}") from e
    if days > LATE_FLAG_DAYS:
        raise fetch.WrongPage(f"a bandeira mais nova é a de {month[5:7]}/{month[:4]}")
    return f"{month[5:7]}/{month[:4]}"


def review(addresses, hours, today, get=fetch.download, sleep=time.sleep):
    """(as issues, o resumo). addresses: o data da service-addresses; hours: o da tabela da hora mais cara."""
    reader = Reader(get, sleep)
    file_id, columns = find_file(reader, addresses[RATES], COLUMNS[RATES])
    names = companies(reader, file_id, columns, today)
    check_prices(reader, file_id, columns, names[0], today)
    month = check_flag(reader, *find_file(reader, addresses[FLAGS], COLUMNS[FLAGS]), today)
    new = [re.sub(r"[`@<>\s]+", " ", name)[:60] for name in names if name not in hours["distribuidoras"]]
    issues = [{"mark": f"energy-company {name}", "title": f"Luz: uma distribuidora que a tabela não conhece, {name}",
               "body": f"**Onde:** {addresses[RATES]}\n\nA distribuidora `{name}` tem a tarifa branca nos dados da ANEEL e não está em `tables/{HOURS}.json`. Nas casas, ela já aparece na lista com este nome, e a pessoa diz a hora "
                       f"mais cara.\n\n**O que fazer:** veja se é uma nova ou se uma de antes mudou de nome. Ponha em `tables/{HOURS}.json` a hora do painel da ANEEL (o endereço está em `source`) e, em `nome`, o que a conta de luz "
                       "mostra. Fora do painel, a linha entra sem a hora. Ponha o dia de hoje em `updated`."} for name in new]
    return issues, f"as colunas e os preços estão lá, {len(names)} distribuidoras, e a bandeira é a de {month}" + (f"; fora da tabela: {', '.join(new)}" if new else "")
