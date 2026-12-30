"""Os gastos que abatem no Imposto de renda, por pessoa. A despesa de Saúde ou de Educação guarda o `ir`: {"quem": de quem é o gasto, "doc":
o CPF ou CNPJ de quem recebeu, só os caracteres, "volta": o que o plano devolveu}. Num fixo (a escola, o plano), fica no fixo e vale para
todos os meses dele; o mês que tem o seu `ir` (ou None, que é não abater) vale por si. As mesmas contas do kind_ir, do ir_of e do read_doc da
tela.

As regras são do Perguntas e Respostas do IRPF 2026 da Receita (perguntas 368, 389, 392 e 401): a saúde não tem limite, menos o que o
plano devolveu no ano; a educação vai até o limite do ano por pessoa, e o que passa não serve para outra. O limite vem da tabela de app/tables ou da
mais nova que o data/tables.py baixou."""
import json
import os
import re

from services import calc
from services import refund

MAX_LIMIT = 100_000
HEALTH = re.compile(r"saude|\bmedic[oa]s?\b|dentista|psicolog|hospital")
EDUCATION = re.compile(r"educa|escola|colegio|faculdade|creche")


def check_table(data):
    """Confere a tabela inteira ({"educacao": [{ano, limite, fonte}]}, um ano por linha, em ordem); levanta ValueError no primeiro erro."""
    rows = data.get("educacao") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
        raise ValueError("imposto de renda: uma lista de anos")
    for row in rows:
        year, limit = row.get("ano"), row.get("limite")
        if type(year) is not int or not 2000 <= year <= 2100:
            raise ValueError(f"imposto de renda: o ano {year!r}")
        if type(limit) not in (int, float) or not 0 < limit <= MAX_LIMIT:
            raise ValueError(f"imposto de renda: o limite de {year}")
    years = [row["ano"] for row in rows]
    if years != sorted(set(years)):
        raise ValueError("imposto de renda: a ordem dos anos")


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "income-tax.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_table = _bundled()


def use_table(data):
    global _table
    _table = data


def education_limit(year):
    """(o limite da educação por pessoa, o ano da regra) para os gastos do ano. O ano que a tabela não tem usa a regra do mais perto: a do mais novo, até a
    Receita publicar a dele."""
    row = min(_table["educacao"], key=lambda r: abs(r["ano"] - year))
    return row["limite"], row["ano"]


def kind(cat):
    """'saude', 'educacao' ou '' (não abate), pela categoria."""
    if not cat or cat.get("tipo") == "receita":
        return ""
    if cat.get("id") in ("c-saude", "c-educacao"):
        return cat["id"][2:]
    n = calc._strip_accent(cat.get("nome"))
    return "saude" if HEALTH.search(n) else "educacao" if EDUCATION.search(n) else ""


def _sum(s, weights):
    r = sum((ord(c) - 48) * p for c, p in zip(s, weights)) % 11
    return str(0 if r < 2 else 11 - r)


def read_doc(text):
    """O CPF ou o CNPJ (o novo, com letras, também) só com os caracteres; '' se não confere."""
    s = re.sub(r"[^0-9A-Z]", "", str(text or "").upper())
    if len(set(s)) < 2:
        return ""
    if re.fullmatch(r"\d{11}", s):
        d1 = _sum(s[:9], range(10, 1, -1))
        return s if s[9:] == d1 + _sum(s[:9] + d1, range(11, 1, -1)) else ""
    if re.fullmatch(r"[0-9A-Z]{12}\d{2}", s):
        p = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        d1 = _sum(s[:12], p)
        return s if s[12:] == d1 + _sum(s[:12] + d1, [6, *p]) else ""
    return ""


def written_doc(s):
    if len(s) == 11:
        return f"{s[:3]}.{s[3:6]}.{s[6:9]}-{s[9:]}"
    return f"{s[:2]}.{s[2:5]}.{s[5:8]}/{s[8:12]}-{s[12:]}" if len(s) == 14 else s


def go_from(l, recs):
    """O `ir` que vale para o lançamento: o dele ou o do fixo."""
    go_to = l["ir"] if "ir" in l else (recs.get(l.get("recorrencia")) or {}).get("ir")
    return go_to if isinstance(go_to, dict) else None


def expenses(d, today):
    """[{ano, tipo, quem, doc, nome, valor}]: o que já foi pago e abate, do mais antigo ao mais novo, pelo dia do gasto."""
    cats = {c.get("id"): c for c in d.get("categorias", [])}
    recs = {r.get("id"): r for r in d.get("recorrencias", [])}
    came_back = refund.laps(d, today)  # O reembolso que caiu vale no lugar do «O plano devolveu»
    out = []
    for l in sorted(d.get("lancamentos", []), key=lambda x: str(x.get("data") or "")):
        go_to, day = go_from(l, recs), str(l.get("data") or "")[:10]
        t = kind(cats.get(l.get("categoria"))) if go_to and l.get("tipo") != "receita" and l.get("pago") and not l.get("pulado") else ""
        if not t or not calc.parse_data(day) or day > today.isoformat():
            continue
        value = round(calc.num(l.get("valor")) - (came_back.get(l.get("id"), max(0, calc.num(go_to.get("volta")))) if t == "saude" else 0), 2)
        if value > 0:
            out.append({"ano": int(day[:4]), "tipo": t, "quem": str(go_to.get("quem") or "").strip(), "doc": read_doc(go_to.get("doc")),
                        "nome": str(l.get("descricao") or "").strip(), "valor": value})
    return out


def correct_year(years, request, today):
    """O ano pedido, se ele tem gastos; senão, até maio (o prazo da declaração) o ano passado, e depois o deste ano."""
    if request in years:
        return request
    i_want = today.year - 1 if today.month <= 5 else today.year
    return i_want if i_want in years else years[0] if years else None


def summary(d, today, year=None):
    """O cartão do Relatório: None sem nenhum gasto que abate. Por pessoa: a saúde e a educação, uma linha por quem recebeu (o
    mesmo CPF ou CNPJ, senão o mesmo nome), e quanto da educação abate."""
    all_items = expenses(d, today)
    years = sorted({g["ano"] for g in all_items}, reverse=True)
    year = correct_year(years, year, today)
    if year is None:
        return None
    (limit, rule_year), people_list, no_doc = education_limit(year), {}, []
    for g in all_items:
        if g["ano"] != year:
            continue
        p = people_list.setdefault(calc._strip_accent(g["quem"]), {"nome": g["quem"] or "Falta dizer de quem", "saude": {}, "educacao": {}})
        x = p[g["tipo"]].setdefault(g["doc"] or calc.description_key(g["nome"]) or g["nome"], {"nome": g["nome"], "doc": g["doc"], "valor": 0})
        x["valor"], x["nome"] = round(x["valor"] + g["valor"], 2), g["nome"]
    out = []
    for _key, p in sorted(people_list.items(), key=lambda kv: (not kv[0], kv[0])):
        groups = {t: sorted(p[t].values(), key=lambda x: -x["valor"]) for t in ("saude", "educacao")}
        s, e = (round(sum(x["valor"] for x in groups[t]), 2) for t in ("saude", "educacao"))
        out.append({"nome": p["nome"], "saude": {"total": s, "itens": groups["saude"]},
                    "educacao": {"total": e, "itens": groups["educacao"], "abate": min(e, limit), "falta": round(max(0, limit - e), 2), "limite": limit},
                    "abate": round(s + min(e, limit), 2)})
        no_doc += [x["nome"] for t in groups.values() for x in t if not x["doc"]]
    return {"ano": year, "anos": years, "pessoas": out, "sem_doc": no_doc, "abate": round(sum(p["abate"] for p in out), 2),
            "limite_educacao": limit, "ano_da_regra": rule_year}


def education_sentence(e):
    if e["falta"]:
        return f"Educação: faltam {calc.fmt_brl(e['falta'])} para o limite."
    return f"Educação: abate até {calc.fmt_brl(e['limite'])}, o limite por pessoa."


def rows(r):
    """O cartão em linhas, iguais na página e no PDF: [(tipo, texto, embaixo, valor)]; tipo: pessoa, item ou nota."""
    out = []
    for p in r["pessoas"]:
        out.append(("pessoa", p["nome"], "", calc.fmt_brl(p["abate"])))
        for t, name in (("saude", "Saúde"), ("educacao", "Educação")):
            out += [("item", x["nome"], f"{name} · {written_doc(x['doc']) or 'falta o CPF ou CNPJ'}", calc.fmt_brl(x["valor"])) for x in p[t]["itens"]]
        if p["educacao"]["itens"]:
            out.append(("nota", education_sentence(p["educacao"]), "", ""))
    return out


def _limit_note(r):
    limit = calc.fmt_brl(r["limite_educacao"])
    if r["ano"] > r["ano_da_regra"]:
        return f"A Receita não publicou o limite da educação de {r['ano']}: a conta usa o de {r['ano_da_regra']}, {limit} por pessoa."
    return f"Limite da educação: {limit} por pessoa, a regra dos gastos de {r['ano_da_regra']}."


def notes_list(r):
    return [f"Os gastos de {r['ano']}, para a declaração de {r['ano'] + 1}: só o que já foi pago, pelo dia do gasto.",
            _limit_note(r),
            "Quem escolhe o desconto simplificado não usa esses gastos."]


def text(d, today, year=None, page=""):
    """Para o CorrerIA: os totais e o que falta, sem nenhum CPF ou CNPJ."""
    r = summary(d, today, year)
    if not r or (year and r["ano"] != year):
        return {"gastos": [], "aviso": (f"Nenhum gasto de {year} está marcado como Abate no imposto." if year else "Nenhum gasto está marcado como Abate no imposto.")
                + " A chave fica no fim da despesa de Saúde ou de Educação."}
    return {"ano_dos_gastos": r["ano"], "declaracao_de": r["ano"] + 1, "anos_com_gastos": r["anos"], "abate_ao_todo": r["abate"],
            "pessoas": [{"nome": p["nome"], "saude": p["saude"]["total"], "educacao": p["educacao"]["total"], "educacao_que_abate": p["educacao"]["abate"],
                         "falta_para_o_limite_da_educacao": p["educacao"]["falta"], "quem_recebeu": [x["nome"] for t in ("saude", "educacao") for x in p[t]["itens"]]}
                        for p in r["pessoas"]],
            "falta_o_cpf_ou_cnpj_de": r["sem_doc"], "regra": " ".join(notes_list(r)), **({"pagina_da_receita": page} if page else {})}
