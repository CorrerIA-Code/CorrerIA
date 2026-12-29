"""Os códigos de erro do WhatsApp, da Microsoft e do Google que pedem uma frase nossa, da tabela service-errors. O que ela não conhece aparece com a mensagem do próprio serviço e
o número: nunca some.

Não importa o data/tables.py: o settings lê o whatsapp.py, que usa este arquivo."""
import json
import os
import re

from shared import ai_errors

TABLE = "service-errors"
WHATSAPP, MICROSOFT, GOOGLE = {}, {}, {}  # mudam no lugar quando a tabela muda: {código: frase}, {código: frase} e {grupo: os motivos}
GROUPS = ("limite", "desligada", "permissao", "cheio")
_KEYS = {"whatsapp": re.compile(r"\d{1,7}"), "microsoft": re.compile(r"AADSTS\d{4,8}|[a-z_]{4,40}")}
_REASON = re.compile(r"[A-Za-z][A-Za-z_]{3,60}")


def check_table(data):
    """Confere a tabela inteira; levanta ValueError."""
    if not isinstance(data, dict):
        raise ValueError("os códigos de erro: a forma")
    for service, key in _KEYS.items():
        rows = data.get(service)
        if not isinstance(rows, dict) or not 1 <= len(rows) <= 200 or not all(key.fullmatch(k) and isinstance(v, str) and 15 <= len(v) <= 240 and v.isprintable() and "<" not in v for k, v in rows.items()):
            raise ValueError(f"os códigos de erro: {service}")
    groups = data.get("google")
    if not isinstance(groups, dict) or not all(isinstance(groups.get(g), list) and 1 <= len(groups[g]) <= 60 and all(isinstance(r, str) and _REASON.fullmatch(r) for r in groups[g]) for g in GROUPS):
        raise ValueError("os códigos de erro: google")
    every = [r for g in GROUPS for r in groups[g]]
    if len(every) != len(set(every)):
        raise ValueError("os códigos de erro: um motivo do Google em dois grupos")


def use_table(data):
    for mine, new in ((WHATSAPP, {int(k): v for k, v in data["whatsapp"].items()}), (MICROSOFT, dict(data["microsoft"])), (GOOGLE, {g: frozenset(data["google"][g]) for g in GROUPS})):
        mine.clear()
        mine.update(new)


with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{TABLE}.json"), encoding="utf-8") as _f:
    use_table(json.load(_f)["data"])


def said(message, code=""):
    """O que o serviço disse, numa linha curta e sem chave nenhuma, com o número: «Unsupported message type (erro 131051)». Vazio quando ele não disse nada."""
    text = ai_errors.said(message)
    code = str(code or "")
    return f"{text.rstrip('.')} (erro {code})" if text and code and code not in text else text.rstrip(".")


def of_whatsapp(error):
    """A frase para um erro da Meta ({code, message, error_user_msg, error_subcode, error_data}); vazio quando ele não diz nada."""
    error = error if isinstance(error, dict) else {}
    code, details = error.get("code"), error.get("error_data") if isinstance(error.get("error_data"), dict) else {}
    known = WHATSAPP.get(error.get("error_subcode")) or WHATSAPP.get(code)
    if known:
        return known
    # O error_user_msg é o que a Meta escreve para uma pessoa; o resto, para quem programa
    text = next((said(x, code) for x in (error.get("error_user_msg"), details.get("details"), error.get("message"), error.get("title")) if said(x)), "")
    return f"{text}." if text else ""


def of_microsoft(answer):
    """A frase para uma recusa do login da Microsoft ({error, error_description})."""
    answer = answer if isinstance(answer, dict) else {}
    description = str(answer.get("error_description") or "")
    codes = [*re.findall(r"AADSTS\d+", description), str(answer.get("error") or "")]
    known = next((MICROSOFT[c] for c in codes if c in MICROSOFT), "")
    if known:
        return known
    text = said(re.split(r"\s*(?:Trace ID|Correlation ID|Timestamp):", re.sub(r"^\s*AADSTS\d+:\s*", "", description))[0], codes[0])
    return f"A Microsoft recusou o login: {text}." if text else "A Microsoft recusou o login. Confira o registro do aplicativo e tente de novo."
