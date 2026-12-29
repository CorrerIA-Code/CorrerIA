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


def _norm(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower().strip()


def _brl(v):
    return calc.fmt_brl(v)


def _dm(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if iso and len(iso) >= 10 else (iso or "")


def _json(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _data(v, hoje, campo="data", padrao=True):
    s = str(v or "").strip().lower()
    if s == "hoje" or (not s and padrao):  # o «hoje» vale também onde a data é obrigatória
        return hoje
    if not s:
        raise definitions.ErroFerramenta(f"Falta {campo}.")
    if s == "ontem":
        return hoje - timedelta(days=1)
    if s == "amanha" or s == "amanhã":
        return hoje + timedelta(days=1)
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else date.fromisoformat(s[:10])
    except ValueError:
        raise definitions.ErroFerramenta(f"{campo.capitalize()} inválida: {v}. Use AAAA-MM-DD.") from None


def _valor(v, campo="valor", zero=False):
    # um texto que não é número é inválido também onde o zero vale
    x = calc.num_br(v, None) if isinstance(v, str) else calc.num(v, None) if v is not None else None
    if x is None or math.isnan(x) or (x < 0 if zero else x <= 0):
        raise definitions.ErroFerramenta(f"{campo.capitalize()} inválido: {v}.")
    if x > 1e10:
        raise definitions.ErroFerramenta(f"{campo.capitalize()} grande demais.")
    return round(float(x), 2)


def _texto(v, n=120):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _categoria(d, v, tipo):
    """Pelo id ou pelo nome; sem nada, Outros gastos / Outros recebimentos (se existirem)."""
    cats = [c for c in d.get("categorias", []) if c.get("tipo", "despesa") == tipo]
    if v is None or str(v).strip() == "":
        padrao = "c-outros-gastos" if tipo == "despesa" else "c-outros-receb"
        return padrao if any(c.get("id") == padrao for c in cats) else ""
    n = _norm(v)
    c = (next((c for c in cats if c.get("id") == v), None) or next((c for c in cats if _norm(c.get("nome")) == n), None)
         or next((c for c in cats if n and n in _norm(c.get("nome"))), None))
    if not c:
        nomes = ", ".join(f"{c.get('nome')} ({c.get('id')})" for c in cats)
        raise definitions.ErroFerramenta(f"Categoria não encontrada: {v}. As de {'gasto' if tipo == 'despesa' else 'recebimento'}: {nomes}.")
    return c["id"]


def _conta(d, v):
    """Pelo id, pelo nome (Banco · pessoa) ou só pelo banco, se for uma conta só."""
    if v is None or str(v).strip() == "":
        return ""
    contas = calc.mapa_contas(d)
    if v in contas:
        return v
    n = _norm(v)
    iguais = [k for k, c in contas.items() if _norm(calc.nome_conta(c)) == n] or \
             [k for k, c in contas.items() if _norm(c.get("banco_nome")) == n] or \
             [k for k, c in contas.items() if n and n in _norm(calc.nome_conta(c))]
    if len(iguais) == 1:
        return iguais[0]
    todas = ", ".join(f"{calc.nome_conta(c)} ({k})" for k, c in contas.items()) or "nenhuma cadastrada"
    raise definitions.ErroFerramenta(("Mais de uma conta com esse nome" if iguais else f"Conta não encontrada: {v}") + f". As contas: {todas}.")


def _nome_cat(d, cid):
    return next((c.get("nome", "") for c in d.get("categorias", []) if c.get("id") == cid), "")


def _situacao(l):
    if calc.estorno(l):
        return "descontado" if l.get("pago") else "a descontar"
    rec = l.get("tipo") == "receita"
    return ("recebido" if rec else "pago") if l.get("pago") else ("a receber" if rec else "a pagar")


def _br_data(dt):
    return f"{dt[8:10]}/{dt[5:7]}"


def _fmt_moeda(v, cod):
    return f"{exchange_rates.MOEDAS[cod][1]} {calc.fmt_num(v, 2)}"


def _real(d, l):
    """O lançamento que fica nos dados: um fixo ainda não lançado vira lançamento daquele mês."""
    if l.get("virtual"):
        x = shared_data._materializar(l, pago=False)
        d["lancamentos"].append(x)
        return x
    return l


def _ym_de(v, hoje):
    s = str(v or "").strip()
    if not s:
        return hoje.isoformat()[:7]
    if not re.fullmatch(r"\d{4}-\d{2}", s[:7]) or not 1 <= int(s[5:7]) <= 12:
        raise definitions.ErroFerramenta(f"a_partir inválido: {v}. Use AAAA-MM.")
    return s[:7]


def _ym_mes(v, hoje):
    s = str(v or "").strip()
    if not s:
        return hoje.isoformat()[:7]
    if not re.fullmatch(r"\d{4}-\d{2}", s[:7]) or not 1 <= int(s[5:7]) <= 12:
        raise definitions.ErroFerramenta(f"mes inválido: {v}. Use AAAA-MM.")
    return s[:7]
