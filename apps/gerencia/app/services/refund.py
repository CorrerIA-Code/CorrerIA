"""O reembolso que falta cair. A despesa guarda o `reembolso`: {"a": quem devolve (plano, empresa, pessoa ou outro), "nome": de quem, na
pessoa e no outro, "espera": quanto deve voltar, quando não é tudo, "prazo": em quantos dias (0: sem prazo; no plano, só o do contrato), "pedido": o dia do Já pedi,
"entrada": o id do recebimento que fechou, "voltou": quanto dele, quando não é todo, "ok": o dia em que fechou, "desistiu": o dia do Não
vai voltar}.

No fixo, só o começo (a, nome, espera, prazo) e o "desde" (AAAA-MM): cada mês pago, ou comprado no cartão, é um reembolso; o mês que tem
o seu (ou None, que é não pedir) vale por si. Nas parcelas de uma compra, o mesmo em todas: o reembolso é do gasto inteiro. As mesmas
contas da tela (reembolsoDe, reembolsos, entradasReembolso e avisosReembolso).

O prazo do plano de saúde é o da ANS, contado do pedido: vem da tabela de app/tables ou da mais nova que o data/tables.py baixou, e a pessoa pode pôr o do
contrato dela."""
import json
import math
import os
import re

from services import calc

A_QUEM = {"plano": "Plano de saúde", "empresa": "Empresa", "pessoa": "Uma pessoa", "outro": "Outro"}
PRAZO = 30  # o que a tela propõe para quem não é o plano
PRAZO_MAX = 365
FALTA_DIAS = 7  # sem pedir há tantos dias, entra nos Avisos
CATEGORIA = "c-reembolso"
SEM_CATEGORIA = ("", None, "c-outros-receb")
DO_FIXO = ("a", "nome", "espera", "prazo")


def check_table(data):
    """Confere a tabela do plano de saúde ({"reembolso": em quantos dias}); levanta ValueError."""
    days = data.get("reembolso") if isinstance(data, dict) else None
    if type(days) is not int or not 1 <= days <= PRAZO_MAX:
        raise ValueError("plano de saúde: o prazo do reembolso")


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "health-plan.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_table = _bundled()


def use_table(data):
    global _table
    _table = data


def plan_days():
    return _table["reembolso"]


def _nome(x):
    return " ".join(str(x or "").split())[:60]


def _dia(x):
    return x if isinstance(x, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", x) and calc.parse_data(x) else ""


def _valor(x):
    v = calc.num(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else 0
    return round(v, 2) if 0 < v < 1e9 else 0


def virtual(l):
    """O mês de um fixo ainda não lançado."""
    return bool(l.get("virtual")) or bool(l.get("recorrencia")) and l.get("id") in (None, "", l.get("recorrencia"))


def limpar_um(x, fixo=False):
    """O reembolso com os campos certos, ou None."""
    if not isinstance(x, dict) or x.get("a") not in A_QUEM:
        return None
    o = {"a": x["a"]}
    if x["a"] in ("pessoa", "outro") and _nome(x.get("nome")):
        o["nome"] = _nome(x["nome"])
    if _valor(x.get("espera")):
        o["espera"] = _valor(x["espera"])
    p, plano = x.get("prazo"), x["a"] == "plano"
    if isinstance(p, (int, float)) and not isinstance(p, bool) and plano <= p <= PRAZO_MAX:
        o["prazo"] = int(p)
    elif not plano:
        o["prazo"] = PRAZO
    if fixo:
        if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", str(x.get("desde") or "")):
            o["desde"] = x["desde"]
        return o
    if _dia(x.get("pedido")):
        o["pedido"] = x["pedido"]
    if _dia(x.get("desistiu")):
        o["desistiu"] = x["desistiu"]
    elif isinstance(x.get("entrada"), str) and x["entrada"] and _dia(x.get("ok")):
        o.update(entrada=x["entrada"][:60], ok=x["ok"])
        if _valor(x.get("voltou")):
            o["voltou"] = _valor(x["voltou"])
    return o


def _vale(l):
    return l.get("tipo") != "receita" and not l.get("aporte") and not l.get("ajuste")


def limpar(d):
    """Os reembolsos dos dados que chegam: os campos certos, só em despesa, e o que perdeu a entrada volta a esperar."""
    entram = {l.get("id") for l in d.get("lancamentos", []) if isinstance(l, dict) and l.get("tipo") == "receita" and not l.get("pulado")}
    for fixo, ls in ((False, d.get("lancamentos", [])), (True, d.get("recorrencias", []))):
        for l in ls:
            if not isinstance(l, dict) or "reembolso" not in l:
                continue
            x = limpar_um(l["reembolso"], fixo) if _vale(l) else None
            if x and x.get("entrada") and x["entrada"] not in entram:
                x = {k: v for k, v in x.items() if k not in ("entrada", "voltou", "ok")}
            if x or not fixo and l["reembolso"] is None and l.get("recorrencia"):
                l["reembolso"] = x
            else:
                del l["reembolso"]


def limpar_ajustes(aj):
    aj["reembolsos"] = aj.get("reembolsos") is True


def ligado(d):
    return (d.get("ajustes") or {}).get("reembolsos") is True


def reembolso_de(l, recs):
    """O que vale para o lançamento: o dele ou, do mês em que começou para a frente, o do fixo."""
    if "reembolso" in l and not virtual(l):
        return l["reembolso"] if isinstance(l["reembolso"], dict) else None
    x = (recs.get(l.get("recorrencia")) or {}).get("reembolso")
    ym = str(l.get("competencia") or l.get("data") or "")[:7]
    return {k: x[k] for k in DO_FIXO if k in x} if isinstance(x, dict) and ym >= str(x.get("desde") or "") else None


def quem(x):
    return x.get("nome") or A_QUEM.get(x.get("a"), "Outro")


def prazo(x):
    return int(calc.num(x.get("prazo"), _table["reembolso"] if x.get("a") == "plano" else PRAZO))


def _candidatos(d, hoje):
    recs, dia = {r.get("id"): r for r in d.get("recorrencias", [])}, hoje.isoformat()
    ls = [l for l in d.get("lancamentos", []) if not l.get("pulado") and _vale(l)]
    feitos = {(l.get("recorrencia"), l.get("competencia")) for l in d.get("lancamentos", []) if l.get("recorrencia")}
    for r in d.get("recorrencias", []):  # o fixo no cartão não é lançado mês a mês
        ym = str((r.get("reembolso") or {}).get("desde") or "")
        if not (r.get("cartao") and _vale(r) and re.fullmatch(r"\d{4}-\d{2}", ym)):
            continue
        while ym <= calc._ym_mais(dia[:7], 1):
            if calc.ativa_em(r, ym) and (r.get("id"), ym) not in feitos:
                l = {**r, "data": calc.data_fixo_ym(r, ym).isoformat(), "pago": False, "recorrencia": r.get("id"), "competencia": ym,
                     "id": f"v:{r.get('id')}:{ym}", "virtual": True}
                if l["data"] <= dia:
                    ls.append(l)
            ym = calc._ym_mais(ym, 1)
    return recs, ls


def itens(d, hoje):
    """[{id, ids, data, nome, valor, espera, quem, estado, dias, prazo, passou, ...}], um por gasto (as parcelas juntas). estado: pagar (o
    gasto ainda vai ser pago), pedir, pedido, caiu ou desistiu. Primeiro o que passou do prazo, depois o que falta pedir, o pedido e o
    que falta pagar, do mais antigo ao mais novo; no fim os fechados, do mais novo ao mais antigo."""
    recs, ls = _candidatos(d, hoje)
    entram, dia, juntos = {l.get("id"): l for l in d.get("lancamentos", []) if l.get("tipo") == "receita"}, hoje.isoformat(), {}
    for l in ls:
        x = reembolso_de(l, recs)
        data = str(l.get("data") or "")[:10]
        feito = bool(l.get("pago") or l.get("cartao") and data <= dia)
        if not x or not calc.parse_data(data) or not (feito or l.get("reembolso") and not l.get("virtual")):
            continue
        juntos.setdefault(l.get("grupo") or l.get("id"), []).append((data, str(l.get("id")), feito, l, x))
    out = []
    for g in juntos.values():
        g.sort(key=lambda t: t[:2])
        data, lid, _f, l, x = g[0]
        valor = round(sum(calc.num(t[3].get("valor")) for t in g), 2)
        i = {"id": lid, "ids": [t[1] for t in g], "data": data, "nome": str(l.get("descricao") or "").strip(), "valor": valor,
             "espera": x.get("espera") or valor, "quem": quem(x), "x": x, "prazo": prazo(x), "dias": 0, "passou": False, "voltou": 0, "dia": data}
        if x.get("desistiu"):
            i.update(estado="desistiu", dia=x["desistiu"])
        elif x.get("entrada") in entram and x.get("ok"):
            e = calc.num(entram[x["entrada"]].get("valor"))
            i.update(estado="caiu", dia=x["ok"], voltou=round(min(x.get("voltou") or e, e), 2))
        elif x.get("pedido"):
            i.update(estado="pedido", dia=x["pedido"], dias=max(0, (hoje - calc.parse_data(x["pedido"])).days))
            i["passou"] = 0 < i["prazo"] < i["dias"]
        elif any(t[2] for t in g):
            i.update(estado="pedir", dias=max(0, (hoje - calc.parse_data(data)).days))
        else:
            i["estado"] = "pagar"
        out.append(i)
    ordem = {"pedir": 1, "pedido": 2, "pagar": 3, "caiu": 4, "desistiu": 4}
    out.sort(key=lambda i: (i["dia"], i["id"]))
    fechados = [i for i in out if ordem[i["estado"]] == 4]
    return sorted((i for i in out if ordem[i["estado"]] < 4), key=lambda i: 0 if i["passou"] else ordem[i["estado"]]) + fechados[::-1]


def abertos(d, hoje):
    return [i for i in itens(d, hoje) if i["estado"] not in ("caiu", "desistiu")]


def usado(lista, fora=None):
    """{id da entrada: quanto dela já fechou reembolsos}, sem o reembolso `fora`."""
    u = {}
    for i in lista:
        if i["estado"] == "caiu" and i["id"] != fora:
            u[i["x"]["entrada"]] = round(u.get(i["x"]["entrada"], 0) + i["voltou"], 2)
    return u


def _palavras(t):
    return [p for p in re.split(r"[^a-z0-9]+", calc._sem_acento(t)) if len(p) > 3]


def entradas(d, i, hoje):
    """[{id, data, nome, valor, livre, sugere}]: os recebimentos que podem ser o reembolso, do mais parecido ao menos. O valor quase nunca
    é igual ao pago: a pessoa escolhe, e nada fecha sozinho."""
    ja, dia, nomes, out = usado(itens(d, hoje), i["id"]), hoje.isoformat(), set(_palavras(i["quem"])), []
    for l in d.get("lancamentos", []):
        data = str(l.get("data") or "")[:10]
        if (l.get("tipo") != "receita" or l.get("pulado") or l.get("ajuste") or l.get("dif_fatura") or not (l.get("pago") or l.get("cartao"))
                or not i["data"] <= data <= dia):
            continue
        valor = round(calc.num(l.get("valor")), 2)
        livre = round(valor - ja.get(l.get("id"), 0), 2)
        if livre <= 0:
            continue
        ps = _palavras(l.get("descricao"))
        p = abs(livre - i["espera"]) / max(livre, i["espera"])
        p -= 0.5 if l.get("categoria") == CATEGORIA else 0
        p -= 0.3 if any(t.startswith("reembols") or t in nomes for t in ps) else 0
        out.append({"id": l.get("id"), "data": data, "nome": str(l.get("descricao") or "").strip(), "valor": valor, "livre": livre,
                    "sugere": min(livre, i["valor"]), "pontos": math.floor(p * 10000 + 0.5)})
    out.sort(key=lambda e: str(e["id"]))
    out.sort(key=lambda e: e["data"], reverse=True)
    return sorted(out, key=lambda e: e["pontos"])


def ha(dias):
    return "hoje" if dias <= 0 else "ontem" if dias == 1 else f"há {dias} dias"


def estado_escrito(i):
    """A linha de estado da tela."""
    if i["estado"] == "pagar":
        return "Falta pagar o gasto"
    if i["estado"] == "pedir":
        return "Falta pedir"
    if i["estado"] == "pedido":
        return f"Pedido {ha(i['dias'])}"
    return "Não vai voltar" if i["estado"] == "desistiu" else f"Voltou {calc.fmt_brl(i['voltou'])}"


def avisos(d, hoje):
    """[{id, titulo, texto, n, valor}]: o que pede ação, uma linha para cada coisa: o prazo que passou e o que falta pedir."""
    if not ligado(d):
        return []
    ls, out = abertos(d, hoje), []
    passou = [i for i in ls if i["passou"]]
    falta = [i for i in ls if i["estado"] == "pedir" and i["dias"] >= FALTA_DIAS]
    if passou:
        i = passou[0]
        out.append({"id": "reembolso:prazo", "n": len(passou), "valor": round(sum(x["espera"] for x in passou), 2),
                    "titulo": "Um reembolso passou do prazo" if len(passou) == 1 else f"{len(passou)} reembolsos passaram do prazo",
                    "texto": f"{i['nome']} · {i['quem']} · pedido {ha(i['dias'])}" if len(passou) == 1 else ", ".join(x["nome"] for x in passou)})
    if falta:
        i = falta[0]
        out.append({"id": "reembolso:pedir", "n": len(falta), "valor": round(sum(x["espera"] for x in falta), 2),
                    "titulo": "Falta pedir um reembolso" if len(falta) == 1 else f"Falta pedir {len(falta)} reembolsos",
                    "texto": f"{i['nome']} · {i['quem']} · gasto {ha(i['dias'])}" if len(falta) == 1 else ", ".join(x["nome"] for x in falta)})
    return out


def voltas(d, hoje):
    """{id do lançamento: quanto voltou dele}: numa compra em parcelas, cada uma com a parte dela, e a soma é o que voltou."""
    out, por_id = {}, {l.get("id"): calc.num(l.get("valor")) for l in d.get("lancamentos", [])}
    for i in itens(d, hoje):
        if i["estado"] != "caiu":
            continue
        cents, soma, antes = round(min(i["voltou"], i["valor"]) * 100), 0, 0
        for k in i["ids"]:
            soma += por_id.get(k, 0)
            ate = math.floor(cents * soma / i["valor"] + 0.5) if i["valor"] else 0
            out[k], antes = (ate - antes) / 100, ate
    return out


def para_fora(i, d=None, hoje=None):
    """Um reembolso para o CorrerIA (com d, as entradas que podem ser ele)."""
    o = {"id": i["id"], "gasto": i["nome"], "data": i["data"], "valor": i["valor"], "de_quem": i["quem"], "situacao": estado_escrito(i)}
    if i["estado"] in ("caiu", "desistiu"):
        return {**o, "fechado_em": i["dia"], **({"voltou": i["voltou"], "entrada": i["x"]["entrada"]} if i["estado"] == "caiu" else {})}
    o["espera"] = i["espera"]
    if i["estado"] == "pedir":
        o["dias_desde_o_gasto"] = i["dias"]
    if i["estado"] == "pedido":
        o.update(pedido_em=i["dia"], passou_do_prazo=i["passou"])
    if i["prazo"]:
        o["prazo_dias"] = i["prazo"]
    if d is not None and i["estado"] != "pagar":
        es = entradas(d, i, hoje)[:5]
        if es:
            o["entradas_que_podem_ser"] = [{k: e[k] for k in ("id", "data", "nome", "valor", "livre")} for e in es]
    return o


def texto(d, hoje, fechados=False):
    if not ligado(d):
        return {"reembolsos": [], "aviso": "Reembolsos está desligado em Mais › Configurações › Opções › Fluxo de caixa."}
    ls = itens(d, hoje)
    vivos = [i for i in ls if i["estado"] not in ("caiu", "desistiu")]
    o = {"falta_cair": round(sum(i["espera"] for i in vivos), 2), "reembolsos": [para_fora(i, d, hoje) for i in vivos[:40]]}
    if fechados:
        o["fechados"] = [para_fora(i) for i in ls if i not in vivos][:40]
    return {**o, **({} if vivos else {"aviso": "Nenhum reembolso falta cair."})}
