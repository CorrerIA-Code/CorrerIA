"""As taxas do Tesouro Direto nos dados abertos do Tesouro Transparente: toda semana, o robô confere que o conjunto diz onde está o arquivo, que o arquivo traz as colunas
que o GerencIA lê e que ele continua a ser atualizado. A tabela do site do Tesouro Direto fica de fora: ele pede verificação de robô."""
import datetime
import json
import urllib.parse

import fetch

SITE = "https://www.tesourotransparente.gov.br/ckan/dataset"  # o conjunto está na tabela dos endereços
ADDRESS = "treasury_dataset"  # na service-addresses.json: …/ckan/dataset/<conjunto>
COLUMNS = ("tipo titulo", "data vencimento", "data base", "taxa compra")  # o começo do nome de cada uma
START_BYTES, OLD_DAYS = 4096, 10


def api(address):
    """O endereço da ficha do conjunto, no jeito que um programa lê."""
    base, _, dataset = address.rpartition("/dataset/")
    return f"{base}/api/3/action/package_show?id={dataset}"


def find_file(card, host):
    """(o endereço do CSV, o dia em que ele mudou), pela ficha do conjunto."""
    try:
        files = [r for r in json.loads(card)["result"]["resources"] if str(r["format"]).upper() == "CSV"]
        newest = max(files, key=lambda r: str(r.get("last_modified") or ""))
        url, changed = str(newest["url"]), datetime.date.fromisoformat(str(newest.get("last_modified"))[:10])
    except (ValueError, LookupError, TypeError, AttributeError) as e:
        raise fetch.WrongPage("a ficha do conjunto não diz onde está o CSV") from e
    if urllib.parse.urlsplit(url).scheme != "https" or urllib.parse.urlsplit(url).hostname != host:
        raise fetch.WrongPage(f"o CSV mudou para outro site: {url[:200]}")
    return url, changed


def review(address, today, get=fetch.download):
    """O resumo de que está tudo certo. WrongPage: o que mudou."""
    url, changed = find_file(get(api(address)), urllib.parse.urlsplit(address).hostname)
    header = [c.strip().strip('"').lower() for c in get(url, START_BYTES, True).decode("cp1252", "replace").splitlines()[0].split(";")]
    missing = [c for c in COLUMNS if not any(h.startswith(c) for h in header)]
    if missing:
        raise fetch.WrongPage(f"o arquivo não tem mais: {', '.join(missing)}. As colunas de hoje: {'; '.join(header)[:400]}")
    days = (datetime.date.fromisoformat(today) - changed).days
    if days > OLD_DAYS:
        raise fetch.WrongPage(f"o arquivo não muda desde {changed.strftime('%d/%m/%Y')}")
    return f"as colunas são as mesmas, e o arquivo é de {changed.strftime('%d/%m/%Y')}"
