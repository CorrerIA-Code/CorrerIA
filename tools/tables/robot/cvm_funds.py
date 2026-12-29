"""A cota dos fundos nos dados abertos da CVM: toda semana, o robô confere que as duas pastas mostram os arquivos que o GerencIA procura e que o informe diário traz as
colunas de sempre. O módulo aceita um nome novo; a issue é para uma pessoa conferir se ele acertou."""
import datetime
import re
import time
import urllib.parse
import zlib

import fetch

SITE = "https://dados.cvm.gov.br/dados/FI"  # as pastas estão na tabela dos endereços
DAILY, REGISTRY = "cvm_daily", "cvm_registry"  # na service-addresses.json
COLUMNS = ("CNPJ_FUNDO_CLASSE", "ID_SUBCLASSE", "DT_COMPTC", "VL_QUOTA")
START_BYTES = 8192
PAUSE = 10  # segundos entre dois pedidos: o Crawl-Delay do robots.txt dela
NEW_MONTH = 6  # o arquivo do mês só aparece com a primeira cota dele


def files(address, get):
    """Os .zip que a pasta mostra."""
    names = re.findall(r"""href=["']?([\w.-]{5,80}\.zip)["'\s>]""", get(f"{address}/").decode("utf-8", "replace"), re.I)
    if not names:
        raise fetch.WrongPage(f"a pasta não mostra nenhum .zip: {address}")
    return names


def first_line(start):
    """A primeira linha do primeiro arquivo de um .zip, só com o começo dele."""
    if start[:4] != b"PK\x03\x04" or len(start) < 30:
        raise fetch.WrongPage("o informe diário não é um .zip")
    skip = 30 + int.from_bytes(start[26:28], "little") + int.from_bytes(start[28:30], "little")
    try:
        text = zlib.decompressobj(-15).decompress(start[skip:], 4096)
    except zlib.error as e:
        raise fetch.WrongPage("o informe diário não abre") from e
    if not text:
        raise fetch.WrongPage("o informe diário veio vazio")
    return text.split(b"\n")[0].decode("latin-1").strip()


def review(addresses, today, get=fetch.download, sleep=time.sleep):
    """O resumo de que está tudo certo. WrongPage: o que mudou."""
    day = datetime.date.fromisoformat(today)
    names, month = files(addresses[DAILY], get), day.strftime("%Y%m")
    if day.day <= NEW_MONTH and not any(month in n for n in names):
        month = (day.replace(day=1) - datetime.timedelta(days=1)).strftime("%Y%m")
    newest = next((n for n in names if month in n), None)
    if not newest:
        raise fetch.WrongPage(f"a pasta não tem o informe diário de {month[4:]}/{month[:4]}. O último de lá: {max(names)[:80]}")
    sleep(PAUSE)
    if not any("classe" in n.lower() for n in files(addresses[REGISTRY], get)):
        raise fetch.WrongPage(f"a pasta não tem mais o cadastro das classes: {addresses[REGISTRY]}")
    sleep(PAUSE)
    header = [c.strip().strip('"').upper() for c in first_line(get(f"{addresses[DAILY]}/{urllib.parse.quote(newest)}", START_BYTES, True)).split(";")]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise fetch.WrongPage(f"o informe diário não tem mais: {', '.join(missing)}. As colunas de hoje: {'; '.join(header)[:400]}")
    return f"as pastas e as colunas são as mesmas, e o informe mais novo é o {newest}"
