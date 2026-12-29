"""A Tabela FIPE pela BrasilAPI (grátis, sem chave): o preço médio de um veículo pelo código FIPE (001234-5), um valor por ano-modelo. O
serviço é mantido pela comunidade, sem garantia de estar no ar: por isso o último valor fica guardado, e uma segunda fonte aberta entra quando ela não responde
ou muda de forma. A tabela muda uma vez por mês. O valor é uma referência: nada aqui muda o valor de um bem."""
import http.client
import json
import os
import re
import urllib.error
import urllib.request

from data import tables

# só para testes, no lugar dos endereços da tabela; com o primeiro e sem o segundo, não há reserva
BASE, SPARE = os.environ.get("INV_FIPE", ""), os.environ.get("INV_FIPE_RESERVA", "")
KINDS = ("cars", "motorcycles", "trucks")  # a reserva pede o tipo, que o código não diz
ZERO_KM = 32000
TIMEOUT = 10


class Erro(Exception):
    pass


class SemResposta(Erro):
    """A fonte não respondeu, ou respondeu de outra forma: outra pode ter o valor."""

    def __init__(self):
        super().__init__("A Tabela FIPE não respondeu. Tente de novo daqui a pouco.")


class _NaoTem(Exception):
    pass


def codigo(v):
    """O código como a FIPE escreve (001234-5); "" se não parece um."""
    d = re.sub(r"\D", "", str(v or ""))
    return f"{d[:6]}-{d[6]}" if len(d) == 7 else ""


def ano(v):
    """O ano-modelo (1950 a 2100; 32000 é o zero quilômetro da FIPE); 0 se não vale."""
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return 0
    return n if 1950 <= n <= 2100 or n == 32000 else 0


def separar(texto):
    """«001234-5 2020» (como a pessoa escreve no campo) → ("001234-5", 2020); o que não vale vem vazio ou 0."""
    s = str(texto or "")
    m = re.search(r"(\d{6})\s*-?\s*(\d)(?!\d)", s)
    cod = f"{m[1]}-{m[2]}" if m else ""
    resto = s[m.end():] if m else s
    a = re.search(r"(?<!\d)(19[5-9]\d|20\d\d)(?!\d)", resto)
    return cod, int(a[1]) if a else 0


def _valor(v):
    if isinstance(v, bool):
        return 0.0
    if isinstance(v, (int, float)):
        return float(v) if 0 < v < 1e9 else 0.0
    t = re.sub(r"[^0-9,]", "", str(v or "")).replace(",", ".")
    try:
        n = float(t)
    except ValueError:
        return 0.0
    return n if 0 < n < 1e9 else 0.0


def da_resposta(d):
    """As linhas que valem de uma resposta: [{ano, combustivel, valor, marca, modelo, mes}], o ano mais novo primeiro."""
    out = []
    for x in d if isinstance(d, list) else []:
        if not isinstance(x, dict):
            continue
        a, v = ano(x.get("anoModelo")), _valor(x.get("valor"))
        if a and v:
            out.append({"ano": a, "combustivel": str(x.get("combustivel") or "")[:30], "valor": round(v, 2), "marca": str(x.get("marca") or "")[:60],
                        "modelo": str(x.get("modelo") or "")[:120], "mes": str(x.get("mesReferencia") or "").strip()[:30]})
    out.sort(key=lambda x: (-x["ano"], x["combustivel"]))
    return out


def _get(url, timeout):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "InventarIA (Home Assistant)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(400000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        e.close()
        if e.code in (400, 404):
            raise _NaoTem from None
        raise SemResposta from None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise SemResposta from None


def consultar(cod, timeout=TIMEOUT, base=None):
    """As linhas do código na tabela de agora, de todos os anos. Erro diz o que houve."""
    c = codigo(cod)
    if not c:
        raise Erro("O código FIPE tem 7 números, como 001234-5.")
    try:
        d = _get(f"{base or BASE or tables.address('fipe')}/{c}", timeout)
    except _NaoTem:
        d = []
    linhas = da_resposta(d)
    if d and not linhas:  # respondeu, e nada se entende: mudou de forma
        raise SemResposta
    if not linhas:
        raise Erro(f"O código {c} não está na Tabela FIPE.")
    return linhas


def _da_reserva(d, c, a):
    """A linha da reserva, só se o código e o ano são os que se pediram."""
    if not isinstance(d, dict) or codigo(d.get("codeFipe")) != c or ano(d.get("modelYear")) != a:
        raise SemResposta
    line = da_resposta([{"anoModelo": a, "valor": d.get("price"), "combustivel": d.get("fuel"), "marca": d.get("brand"), "modelo": d.get("model"), "mesReferencia": d.get("referenceMonth")}])
    if not line:
        raise SemResposta
    return line[0]


def consultar_reserva(cod, a, timeout=TIMEOUT, base=None):
    """(as linhas do ano, todos os anos do código), pela segunda fonte: ela dá um preço por pedido. Sem o ano, a linha do mais novo, que diz o veículo."""
    c, base = codigo(cod), base or SPARE or ("" if BASE else tables.address("fipe_spare"))
    if not base:
        raise SemResposta
    for kind in KINDS:
        try:
            years = _get(f"{base}/{kind}/{c}/years", timeout)
        except _NaoTem:
            continue
        ids = [(ano(str(y.get("code")).split("-")[0]), str(y["code"])) for y in years if isinstance(y, dict) and re.fullmatch(r"\d{4,5}-\d{1,2}", str(y.get("code")))] if isinstance(years, list) else []
        if not ids:
            raise SemResposta
        found = [x for x in ids if x[0] == a] or [max(ids)]
        try:
            return [_da_reserva(_get(f"{base}/{kind}/{c}/years/{i}", timeout), c, y) for y, i in found], sorted({y for y, _ in ids})
        except _NaoTem:
            raise SemResposta from None
    raise Erro(f"O código {c} não está na Tabela FIPE.")


def do_ano(linhas, a):
    """A linha do ano-modelo (a de maior valor, se houver mais de um combustível); sem o ano, None."""
    do = [x for x in linhas if x["ano"] == a]
    return max(do, key=lambda x: x["valor"]) if do else None
