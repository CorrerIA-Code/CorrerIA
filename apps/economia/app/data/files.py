"""Ler e gravar arquivos sem deixar nada pela metade."""
import json

from data import config, documents
from services import price_history
import settings
from shared import safe_files
from stores import home_mark


def read_json(path, default_value=None):
    """O que está guardado. O que uma busca trouxe para outra casa não vale: vem o default_value."""
    datum = read_as_is(path, default_value)
    return home_mark.if_of_this_home(datum, default_value) if home_mark.depends_on_home(path) and isinstance(datum, dict) and datum is not default_value else datum


def read_as_is(path, default_value=None):
    doc = documents._doc(path)
    if doc:
        return documents._read_from_database(doc, path, default_value)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default_value
    except ValueError as e:
        if path == settings.SECRETS:
            config._store_bad(path, f"não abriu ({e})")  # A gravação seguinte põe outro por cima; a cópia dele fica ao lado
        return default_value


def json_bytes(datum, indent=None):
    """O JSON em UTF-8. Sem as metades de emoji (um nome que a página cortou no meio de um): elas não têm UTF-8, e com uma na lista nada
    mais seria gravado."""
    return json.dumps(datum, ensure_ascii=False, indent=indent).encode("utf-8", "ignore")


def write_as_is(path, datum, mode=None):
    doc = documents._doc(path)
    if doc:
        documents._write_to_database(doc, documents._cleaned(datum))
    else:
        safe_files.write(path, json_bytes(datum, 2), mode)


def write_json(path, datum, mode=None):
    write_as_is(path, home_mark.with_mark(datum) if home_mark.depends_on_home(path) and isinstance(datum, dict) else datum, mode)
    if path == settings.OFFERS:  # O preço de hoje de cada item da lista entra no histórico de preços
        try:
            price_history.note_prices(of=datum)
        except Exception as e:  # o histórico nunca atrapalha a busca
            settings.log(f"histórico de preços: {e}")
