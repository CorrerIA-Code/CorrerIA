"""Ler e gravar arquivos sem deixar nada pela metade."""
import json

from data import config, documents
from services import price_history
import settings
from shared import arquivos


def ler_json(path, padrao=None):
    doc = documents._doc(path)
    if doc:
        return documents._ler_do_banco(doc, path, padrao)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return padrao
    except ValueError as e:
        if path == settings.SEGREDOS:
            config._guardar_ruim(path, f"não abriu ({e})")  # A gravação seguinte põe outro por cima; a cópia dele fica ao lado
        return padrao


def json_bytes(dado, indent=None):
    """O JSON em UTF-8. Sem as metades de emoji (um nome que a página cortou no meio de um): sozinhas elas não têm UTF-8, o gravar falhava e, com ela
    na lista, nada mais era gravado."""
    return json.dumps(dado, ensure_ascii=False, indent=indent).encode("utf-8", "ignore")


def gravar_json(path, dado, modo=None):
    doc = documents._doc(path)
    if doc:
        documents._gravar_no_banco(doc, documents._limpo(dado))
    else:
        arquivos.gravar(path, json_bytes(dado, 2), modo)
    if path == settings.OFERTAS:  # O preço de hoje de cada item da lista entra no histórico de preços
        try:
            price_history.anotar_precos(of=dado)
        except Exception as e:  # o histórico nunca atrapalha a busca
            settings.log(f"histórico de preços: {e}")
