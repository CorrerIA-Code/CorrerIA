"""O que a IA manda, conferido: datas, valores, categorias, contas e como escrever cada um."""

import json
import math
import re
import unicodedata
from datetime import date
from datetime import timedelta
from services import calc
from integrations import exchange_rates
from integrations import shared_data
from assistant import definitions_gerencia as definitions
from shared.text_sizes import NAME


def _norm(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower().strip()


def _brl(v):
    return calc.fmt_brl(v)


def _dm(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if iso and len(iso) >= 10 else (iso or "")


def _json(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _data(v, today, field="data", default_value=True):
    s = str(v or "").strip().lower()
    if s == "hoje" or (not s and default_value):  # o «hoje» vale também onde a data é obrigatória
        return today
    if not s:
        raise definitions.ToolError(f"Falta {field}.")
    if s == "ontem":
        return today - timedelta(days=1)
    if s == "amanha" or s == "amanhã":
        return today + timedelta(days=1)
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else date.fromisoformat(s[:10])
    except ValueError:
        raise definitions.ToolError(f"{field.capitalize()} inválida: {v}. Use AAAA-MM-DD.") from None


def _value(v, field="valor", zero=False):
    # um texto que não é número é inválido também onde o zero vale
    x = calc.num_br(v, None) if isinstance(v, str) else calc.num(v, None) if v is not None else None
    if x is None or math.isnan(x) or (x < 0 if zero else x <= 0):
        raise definitions.ToolError(f"{field.capitalize()} inválido: {v}.")
    if x > 1e10:
        raise definitions.ToolError(f"{field.capitalize()} grande demais.")
    return round(float(x), 2)


def _text(v, n=NAME):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _category(d, v, kind):
    """Pelo id ou pelo nome; sem nada, Outros gastos / Outros recebimentos (se existirem)."""
    cats = [c for c in d.get("categorias", []) if c.get("tipo", "despesa") == kind]
    if v is None or str(v).strip() == "":
        default_value = "c-outros-gastos" if kind == "despesa" else "c-outros-receb"
        return default_value if any(c.get("id") == default_value for c in cats) else ""
    n = _norm(v)
    c = (next((c for c in cats if c.get("id") == v), None) or next((c for c in cats if _norm(c.get("nome")) == n), None)
         or next((c for c in cats if n and n in _norm(c.get("nome"))), None))
    if not c:
        names = ", ".join(f"{c.get('nome')} ({c.get('id')})" for c in cats)
        raise definitions.ToolError(f"Categoria não encontrada: {v}. As de {'gasto' if kind == 'despesa' else 'recebimento'}: {names}.")
    return c["id"]


def _account(d, v):
    """Pelo id, pelo nome (Banco · pessoa) ou só pelo banco, se for uma conta só."""
    if v is None or str(v).strip() == "":
        return ""
    accounts = calc.accounts_map(d)
    if v in accounts:
        return v
    n = _norm(v)
    equal = [k for k, c in accounts.items() if _norm(calc.account_name(c)) == n] or \
             [k for k, c in accounts.items() if _norm(c.get("banco_nome")) == n] or \
             [k for k, c in accounts.items() if n and n in _norm(calc.account_name(c))]
    if len(equal) == 1:
        return equal[0]
    every_one = ", ".join(f"{calc.account_name(c)} ({k})" for k, c in accounts.items()) or "nenhuma cadastrada"
    raise definitions.ToolError(("Mais de uma conta com esse nome" if equal else f"Conta não encontrada: {v}") + f". As contas: {every_one}.")


def _cat_name(d, cid):
    return next((c.get("nome", "") for c in d.get("categorias", []) if c.get("id") == cid), "")


def _status(l):
    if calc.reversal(l):
        return "descontado" if l.get("pago") else "a descontar"
    rec = l.get("tipo") == "receita"
    return ("recebido" if rec else "pago") if l.get("pago") else ("a receber" if rec else "a pagar")


def _br_date(dt):
    return f"{dt[8:10]}/{dt[5:7]}"


def _fmt_currency(v, code_id):
    return f"{exchange_rates.CURRENCIES[code_id][1]} {calc.fmt_num(v, 2)}"


def _real(d, l):
    """O lançamento que fica nos dados: um fixo ainda não lançado vira lançamento daquele mês."""
    if l.get("virtual"):
        x = shared_data._materialize(l, pago=False)
        d["lancamentos"].append(x)
        return x
    return l


def _ym_from(v, today):
    s = str(v or "").strip()
    if not s:
        return today.isoformat()[:7]
    if not re.fullmatch(r"\d{4}-\d{2}", s[:7]) or not 1 <= int(s[5:7]) <= 12:
        raise definitions.ToolError(f"a_partir inválido: {v}. Use AAAA-MM.")
    return s[:7]


def _ym_month(v, today):
    s = str(v or "").strip()
    if not s:
        return today.isoformat()[:7]
    if not re.fullmatch(r"\d{4}-\d{2}", s[:7]) or not 1 <= int(s[5:7]) <= 12:
        raise definitions.ToolError(f"mes inválido: {v}. Use AAAA-MM.")
    return s[:7]
