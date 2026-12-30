"""A resposta da IA em JSON, do jeito que ela vem: com texto em volta, com o JSON cortado ou com os argumentos dentro de um texto."""
import contextlib
import json
import re


def extract_json(t):
    """O JSON da resposta da IA (às vezes vem com ```json ou texto em volta)."""
    if isinstance(t, dict):
        return t
    s = str(t or "").strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    with contextlib.suppress(ValueError):
        v = json.loads(s, strict=False)  # strict=False: a IA às vezes quebra a linha dentro do texto
        return v if isinstance(v, dict) else {"resposta": s}
    i, j = s.find("{"), s.rfind("}")
    if 0 <= i < j:
        with contextlib.suppress(ValueError):
            v = json.loads(s[i:j + 1], strict=False)
            if isinstance(v, dict):
                return v
    # Um JSON com defeito (faltou fechar as aspas, uma aspa solta no meio): pelo menos a resposta sai limpa, nunca o JSON cru na conversa; as
    # chamadas de um JSON assim não dá para confiar, ficam de fora
    m = re.search(r'"resposta"\s*:\s*"(.*)', s, re.S) if s.startswith("{") else None
    if m:
        r = re.sub(r'"?\s*,?\s*("chamar"\s*:\s*\[.*?\]\s*)?\}?\s*$', "", m.group(1), flags=re.S)
        return {"resposta": r.replace("\\n", "\n").replace('\\"', '"').strip()}
    return {"resposta": s}


def arguments_of(v):
    """Os argumentos de uma chamada como objeto. Com a saída estruturada eles podem vir como texto (JSON) e, no Gemini do Home Assistant,
    dentro de {"json": "<texto>"}: o Gemini não aceita um objeto sem campos, e o Home Assistant troca por esse campo, que os apps
    recusam."""
    if isinstance(v, dict) and set(v) == {"json"} and isinstance(v["json"], (str, dict)):
        v = v["json"]
    if isinstance(v, str):
        try:
            v = json.loads(v or "{}", strict=False)
        except ValueError:
            return {}
        if isinstance(v, dict) and set(v) == {"json"}:
            return arguments_of(v)
    return v if isinstance(v, dict) else {}
