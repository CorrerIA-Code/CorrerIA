"""A Tabela FIPE pela BrasilAPI (grátis, sem chave): o preço médio de um veículo pelo código FIPE (001234-5), um valor por ano-modelo. O
serviço é mantido pela comunidade, sem garantia de estar no ar: por isso o último valor fica guardado, e uma segunda fonte aberta entra quando ela não responde
ou muda de forma. A tabela muda uma vez por mês. O valor é uma referência: nada aqui muda o valor de um bem."""
import contextlib
import http.client
import json
import os
import re
import urllib.error
import urllib.request

from data import tables
from shared import api_versions

# só para testes, no lugar dos endereços da tabela; com o primeiro e sem o segundo, não há reserva
BASE, SPARE = os.environ.get("INV_FIPE", ""), os.environ.get("INV_FIPE_RESERVA", "")
KINDS = ("cars", "motorcycles", "trucks")  # a reserva pede o tipo, que o código não diz
ZERO_KM = 32000
LISTS = {"carros": "cars", "motos": "motorcycles", "caminhoes": "trucks"}  # o tipo de veículo, como cada fonte escreve; os números das marcas são os mesmos nas duas
STEPS = ("marcas", "veiculos", "anos", "detalhes")
TIMEOUT = 10


class Err(Exception):
    pass


class NoResponse(Err):
    """A fonte não respondeu, ou respondeu de outra forma: outra pode ter o valor."""

    def __init__(self):
        super().__init__("A Tabela FIPE não respondeu. Tente de novo daqui a pouco.")


class _NaoTem(Exception):
    pass


def code(v):
    """O código como a FIPE escreve (001234-5); "" se não parece um."""
    d = re.sub(r"\D", "", str(v or ""))
    return f"{d[:6]}-{d[6]}" if len(d) == 7 else ""


def year(v):
    """O ano-modelo (1950 a 2100; 32000 é o zero quilômetro da FIPE); 0 se não vale."""
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return 0
    return n if 1950 <= n <= 2100 or n == 32000 else 0


def separate(text):
    """«001234-5 2020» (como a pessoa escreve no campo) → ("001234-5", 2020); o que não vale vem vazio ou 0."""
    s = str(text or "")
    m = re.search(r"(\d{6})\s*-?\s*(\d)(?!\d)", s)
    code_id = f"{m[1]}-{m[2]}" if m else ""
    rest = s[m.end():] if m else s
    a = re.search(r"(?<!\d)(19[5-9]\d|20\d\d)(?!\d)", rest)
    return code_id, int(a[1]) if a else 0


def _value(v):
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


def from_answer(d):
    """As linhas que valem de uma resposta: [{ano, combustivel, valor, marca, modelo, mes}], o ano mais novo primeiro."""
    out = []
    for x in d if isinstance(d, list) else []:
        if not isinstance(x, dict):
            continue
        a, v = year(x.get("anoModelo")), _value(x.get("valor"))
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
        raise NoResponse from None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise NoResponse from None


def query(code_id, timeout=TIMEOUT, base=None):
    """As linhas do código na tabela de agora, de todos os anos. Erro diz o que houve."""
    c = code(code_id)
    if not c:
        raise Err("O código FIPE tem 7 números, como 001234-5.")
    try:
        d = _get(f"{base or BASE or tables.address('fipe')}/{c}", timeout)
    except _NaoTem:
        d = []
    rows = from_answer(d)
    if d and not rows:  # respondeu, e nada se entende: mudou de forma
        raise NoResponse
    if not rows:
        raise Err(f"O código {c} não está na Tabela FIPE.")
    return rows


def _da_reserva(d, c, a):
    """A linha da reserva, só se o código e o ano são os que se pediram."""
    if not isinstance(d, dict) or code(d.get("codeFipe")) != c or year(d.get("modelYear")) != a:
        raise NoResponse
    line = from_answer([{"anoModelo": a, "valor": d.get("price"), "combustivel": d.get("fuel"), "marca": d.get("brand"), "modelo": d.get("model"), "mesReferencia": d.get("referenceMonth")}])
    if not line:
        raise NoResponse
    return line[0]


def consultar_reserva(code_id, a, timeout=TIMEOUT, base=None):
    """(as linhas do ano, todos os anos do código), pela segunda fonte: ela dá um preço por pedido. Sem o ano, a linha do mais novo, que diz o veículo."""
    c, base = code(code_id), base or SPARE or ("" if BASE else tables.address("fipe_spare"))
    if not base:
        raise NoResponse
    for kind in KINDS:
        try:
            years = _get(f"{base}/{kind}/{c}/years", timeout)
        except _NaoTem:
            continue
        ids = [(year(str(y.get("code")).split("-")[0]), str(y["code"])) for y in years if isinstance(y, dict) and re.fullmatch(r"\d{4,5}-\d{1,2}", str(y.get("code")))] if isinstance(years, list) else []
        if not ids:
            raise NoResponse
        found = [x for x in ids if x[0] == a] or [max(ids)]
        try:
            return [_da_reserva(_get(f"{base}/{kind}/{c}/years/{i}", timeout), c, y) for y, i in found], sorted({y for y, _ in ids})
        except _NaoTem:
            raise NoResponse from None
    raise Err(f"O código {c} não está na Tabela FIPE.")


def _listed(d, ident, name):
    """[{id, nome}] de uma lista; vazia, a fonte mudou de forma."""
    out = [{"id": str(x[ident]), "nome": " ".join(str(x[name]).split())} for x in d if isinstance(x, dict) and re.fullmatch(r"\d{1,6}(?:-\d{1,2})?", str(x.get(ident)))
           and str(x.get(name) or "").strip()] if isinstance(d, list) else []
    if not out:
        raise NoResponse
    return out


def _detail(d):
    """{codigo, ano, valor…} do veículo escolhido, de qualquer das duas fontes."""
    d = d if isinstance(d, dict) else {}
    c = code(d.get("codigoFipe") or d.get("codeFipe"))
    line = from_answer([{"anoModelo": d.get("anoModelo") or d.get("modelYear"), "valor": d.get("valor") or d.get("price"), "combustivel": d.get("combustivel") or d.get("fuel"),
                         "marca": d.get("marca") or d.get("brand"), "modelo": d.get("modelo") or d.get("model"), "mesReferencia": d.get("mesReferencia") or d.get("referenceMonth")}])
    if not c or not line:
        raise NoResponse
    return {"codigo": c, **line[0]}


def choose(kind, *chosen, timeout=TIMEOUT):
    """O que vem depois do que já se escolheu, para quem não tem o código: as marcas do tipo, os modelos da marca, os anos do modelo ou, com o ano, o código e o valor.
    A segunda fonte entra quando a BrasilAPI não responde."""
    if kind not in LISTS or len(chosen) >= len(STEPS) or not all(re.fullmatch(r"\d{1,6}(?:-\d{1,2})?", str(x)) for x in chosen):
        raise Err("Escolha de novo a partir da marca.")
    step = STEPS[len(chosen)]
    ours = f"{BASE}/{step}" if BASE else f"{tables.address('brasilapi')}/fipe/{step}/{api_versions.version('brasilapi_fipe_lists')}"
    spare = SPARE or ("" if BASE else tables.address("fipe_spare"))
    sources = [("/".join([ours, kind, *chosen]), "valor", "modelo" if step == "veiculos" else "nome")]
    if spare:
        sources.append((f"{spare}/{LISTS[kind]}/" + "/".join(x for pair in zip(("brands", "models", "years"), (*chosen, "")) for x in pair if x), "code", "name"))
    for url, ident, name in sources:
        with contextlib.suppress(NoResponse, _NaoTem):
            d = _get(url, timeout)
            return _detail(d) if step == "detalhes" else _listed(d, ident, name)
    raise NoResponse


def of_year(rows, a):
    """A linha do ano-modelo (a de maior valor, se houver mais de um combustível); sem o ano, None."""
    do = [x for x in rows if x["ano"] == a]
    return max(do, key=lambda x: x["valor"]) if do else None
