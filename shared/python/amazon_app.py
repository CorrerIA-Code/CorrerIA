"""Como o CorrerIA (Alexa) e o OdisseIA (Kindle) se apresentam à Amazon: o aplicativo da Alexa no iPhone. Os códigos e as versões vêm da tabela amazon-app, que o robô
põe em dia (tools/tables/robot/app_codes.py); data é a que vale agora."""
import re

DEVICE = re.compile(r"A[0-9A-Z]{9,15}")
VERSION = re.compile(r"\d{1,6}(?:\.\d{1,8}){1,3}")
NUMBER = re.compile(r"\d{6,12}")
LANGUAGE, REGION = re.compile(r"[a-z]{2}-[A-Z]{2}"), re.compile(r"[a-z]{2}")  # a região entra num endereço da amazon.com
COUNTRIES = ("br", "us", "ca", "mx", "es", "uk", "de", "fr", "it")  # os dos sites que o código conhece
FIELDS = {"aparelho": DEVICE, "versao": VERSION, "ios": VERSION, "mapa": VERSION, "chrome": VERSION, "kindle": NUMBER}


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro. O que passa cabe num cabeçalho."""
    if not isinstance(data, dict):
        raise ValueError("o aplicativo da Amazon: a tabela")
    for field, shape in FIELDS.items():
        if not isinstance(data.get(field), str) or not shape.fullmatch(data[field]):
            raise ValueError(f"o aplicativo da Amazon: {field}")
    others = data.get("outros_aparelhos")
    if not isinstance(others, list) or len(others) > 50 or not all(isinstance(x, str) and DEVICE.fullmatch(x) for x in others):
        raise ValueError("o aplicativo da Amazon: outros_aparelhos")
    for country in COUNTRIES:
        place = data["paises"].get(country) if isinstance(data.get("paises"), dict) else None
        if not isinstance(place, dict) or not all(isinstance(place.get(k), str) and shape.fullmatch(place[k]) for k, shape in (("idioma", LANGUAGE), ("loja", DEVICE), ("regiao", REGION))):
            raise ValueError(f"o aplicativo da Amazon: paises.{country}")


def country(data, code):
    """{idioma, loja, regiao} de um país; o que não se conhece, como no Brasil."""
    return data["paises"].get(code) or data["paises"]["br"]


def phone_agent(data):
    """O User-Agent do aplicativo."""
    return f"AmazonWebView/Amazon Alexa/{data['versao']}/iOS/{data['ios']}/iPhone"


def browser_agent(data):
    """O do navegador, para o que o site lê."""
    return f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{data['chrome']} Safari/537.36"


def bundle_version(data):
    """A versão sem o último número: 2.2.798175.0 → 2.2.798175."""
    return data["versao"].rsplit(".", 1)[0]
