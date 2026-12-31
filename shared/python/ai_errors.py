"""Por que uma IA recusou um pedido: o limite, o crédito, o gasto da conta, o tamanho do pedido ou da resposta, ou ela fora do ar. Primeiro o que ela diz em código (o status do
HTTP, o error.code, o error.type e o status), que não muda com a frase; as palavras só valem sem ele. Os códigos e as palavras são os da tabela ai-errors. O que ninguém reconhece aparece com a frase da IA. O
mesmo que o shared/node/ai-errors.js."""
import re
from fnmatch import fnmatchcase

from shared.live_tables import bundled

TABLE = "ai-errors"
HA_SEARCH = ("anthropic", "gemini")
CODE = re.compile(r"[a-z0-9_.*-]{3,60}")  # o * vale por qualquer pedaço
LIMIT, CREDIT, SPEND, SIZE, ANSWER, DOWN = "limite", "credito", "gasto", "tamanho", "resposta", "fora"
KINDS = (CREDIT, SPEND, ANSWER, SIZE, LIMIT, DOWN)  # nesta ordem: o crédito que acabou também vem com um 429
# O código dentro do texto do erro: o JSON da empresa ou o jeito do Python («Error code: 429 - {'error': …}»)
_IN_TEXT = re.compile(r"""["'](?:code|type|status|reason)["']\s*:\s*["']?([A-Za-z][A-Za-z0-9_.-]{2,60}|\d{3})\b""", re.I)
_BARE = re.compile(r"\b(?:RESOURCE_EXHAUSTED|UNAVAILABLE|DEADLINE_EXCEEDED)\b|^\s*[45]\d\d(?=\s+[A-Z][A-Z_]{3,}\b)")
_SPOKEN = re.compile(r"\b(?:(?<!http )error(?: code)?:?|http(?: status)?|status code:?)\s*([45]\d\d)\b", re.I)  # só num erro: uma resposta pode falar de «500»; o «HTTP Error 500» do Python é do Home Assistant, e não diz da IA
_SAID = re.compile(r"""["']message["']\s*:\s*(?:"((?:[^"\\]|\\.){1,600})"|'((?:[^'\\]|\\.){1,600})')""")
_SECRET = re.compile(r"\b(?:sk|pk|rk|gsk|xai|key)[-_][A-Za-z0-9_-]{6,}|\bAIza[A-Za-z0-9_-]{10,}|\bBearer\s+\S+|(?<=[?&]key=)[^\s&]+", re.I)
# O que o programa ou o Home Assistant diz quando a IA não disse nada: não é frase para a pessoa
_TECHNICAL = re.compile(r"^(?:error|erro)\W*$|^\W*(?:http error|<urlopen|\[(?:errno|winerror|ssl)|timed out|(?:\d{3}\W+)?internal server error|o home assistant (?:não )?respondeu|request failed$|\d{3}\W+(?:bad request|unauthorized|forbidden|not found|method not allowed)\W*$)|got itself in trouble|\b\w+(?:Error|Exception)\(", re.I)
MAX_SAID = 160

PHRASES = {
    LIMIT: "A IA chegou ao limite de uso por agora. Tente de novo mais tarde.",
    CREDIT: "Acabou o crédito da IA. Ponha mais na conta dela e tente de novo.",
    SPEND: "O limite de gasto da conta da IA acabou. Mude no site dela e tente de novo.",
    SIZE: "O pedido ficou grande demais para a IA. Tente com menos coisa.",
    ANSWER: "A resposta passou do tamanho que a IA aceita. Peça menos de uma vez.",
    DOWN: "A IA está fora do ar ou sobrecarregada agora. Tente de novo daqui a pouco."}
NO_ANSWER = "A IA não respondeu. Tente de novo."


def _compile(words):
    return {kind: re.compile("|".join(rf"(?<!\w){re.escape(w)}(?!\w)" for w in words[kind])) for kind in KINDS}


def _code_kind(codes, known):
    codes = {str(c or "").strip().lower() for c in codes} - {""}
    found = next((kind for kind in (SPEND, *KINDS) if any(fnmatchcase(c, k) for c in codes for k in known.get(kind, ()))), "")
    return found or (DOWN if any(re.fullmatch(r"5\d\d", c) for c in codes) else "")


def _codes_in(text):
    return [*_IN_TEXT.findall(text), *(c.strip() for c in _BARE.findall(text))]


def _kind(text, codes, words, known):
    by_code = _code_kind([*codes, *_codes_in(text), *_SPOKEN.findall(text)], known)
    if by_code:
        return by_code
    low = " ".join(text.lower().split())
    return next((kind for kind in KINDS if words[kind].search(low)), "")


def check_table(data):
    """Confere a tabela ({palavras: {tipo: [palavras]}, exemplos: [{erro, tipo}]}); levanta ValueError. Ela precisa acertar todos os exemplos dela."""
    words, examples = (data.get("palavras"), data.get("exemplos")) if isinstance(data, dict) else (None, None)
    for kind in KINDS:
        row = words.get(kind) if isinstance(words, dict) else None
        if not isinstance(row, list) or not 1 <= len(row) <= 60 or not all(isinstance(w, str) and 3 <= len(w) <= 60 and w == w.strip().lower() and w.isprintable() for w in row):
            raise ValueError(f"as palavras de {kind}")
    known = data.get("codigos")
    if not isinstance(known, dict) or not set(known) <= set(KINDS) or not {CREDIT, SPEND, SIZE, LIMIT, DOWN} <= set(known) or not all(
            isinstance(row, list) and 1 <= len(row) <= 60 and all(isinstance(c, str) and CODE.fullmatch(c) for c in row) for row in known.values()):
        raise ValueError("os códigos dos erros da IA")
    names = data.get("busca_ha")
    if not isinstance(names, dict) or not all(isinstance(names.get(k), str) and 3 <= len(names[k]) <= 60 and "<" not in names[k] for k in HA_SEARCH):
        raise ValueError("o nome da opção de busca no Home Assistant")
    if not isinstance(examples, list) or not 8 <= len(examples) <= 200 or not all(isinstance(x, dict) and isinstance(x.get("erro"), str) and x.get("tipo") in ("", *KINDS) for x in examples):
        raise ValueError("os exemplos dos erros da IA")
    if {x["tipo"] for x in examples} != {"", *KINDS}:
        raise ValueError("falta um exemplo de cada tipo de erro da IA")
    compiled = _compile(words)
    for x in examples:
        if (found := _kind(x["erro"], (), compiled, known)) != x["tipo"]:
            raise ValueError(f"o exemplo «{x['erro'][:60]}» deu {found or 'nada'}")


def _of_table(data):
    return {"words": _compile(data["palavras"]), "codes": data["codigos"], "search": data["busca_ha"]}


_now = _of_table(bundled(TABLE))


def use_table(data):
    """Passa a valer esta tabela; quem a baixa é o módulo (shared/live_tables.py)."""
    _now.update(_of_table(data))


def ha_search(company):
    """Como o Home Assistant chama, hoje, a opção que liga a busca na internet da IA (anthropic ou gemini)."""
    return _now["search"][company]


def kind(error, *codes):
    """Por que a IA recusou: um dos KINDS, ou "" quando não dá para saber. error: o texto ou a exceção; codes: o status do HTTP e os códigos que quem chamou já leu."""
    return _kind(str(error or ""), codes, _now["words"], _now["codes"])


def is_quota(error, *codes):
    """O limite, o crédito ou o gasto acabou: não é defeito do pedido, e chamar de novo agora não adianta."""
    return kind(error, *codes) in (LIMIT, CREDIT, SPEND)


def has_code(text):
    """O texto traz o erro da empresa como ele veio, com um código conhecido, em vez de uma resposta."""
    return bool(_code_kind(_codes_in(str(text or "")), _now["codes"]))


def said(error):
    """O que a IA disse, numa linha curta e sem chave nenhuma; "" quando ela não disse nada que se leia."""
    text = str(error or "")
    m = _SAID.search(text)
    text = re.sub(r"\\(.)", lambda c: {"n": " ", "t": " "}.get(c[1], c[1]), m[1] or m[2]) if m else "" if "{" in text or "<" in text else text
    if _TECHNICAL.search(text):
        return ""
    text = " ".join(_SECRET.sub("•••", text).split())
    return (text[:MAX_SAID].rsplit(" ", 1)[0] + "…" if len(text) > MAX_SAID else text) if re.search(r"[^\W\d_]{3}", text) else ""


def reply(error, whose="dela", code=""):
    """O que quem recusou disse, entre aspas, para o fim de uma frase nossa: « Resposta dela: «Unsupported file type.»». Costuma vir em inglês, e as aspas dizem de quem é.
    Vazio quando não disse nada que se leia."""
    text, code = said(error), str(code or "")
    if not text:
        return ""
    number = f" (erro {code})" if code and code not in text else ""
    return f" Resposta {whose}: «{text}»{number}" + ("" if text[-1] in ".!?…" and not number else ".")


def phrase(error, *codes):
    """A frase para a pessoa: a do motivo ou, sem um conhecido, a nossa com a resposta da IA."""
    found = kind(error, *codes)
    if found:
        return PHRASES[found]
    text = reply(error)
    return f"A IA recusou o pedido.{text}" if text else NO_ANSWER
