"""Os fixos: criar, editar, encerrar e reabrir."""

from services import calc
from services import hourly_salary
from integrations import shared_data
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import entries


FDS_ARG = {"mantem": "", "seguinte": "seg", "anterior": "sex", "segunda": "seg", "sexta": "sex"}  # segunda e sexta: as de antes


def _fds(v):
    """O fim_de_semana das ferramentas virando o fds do fixo («» o dia mesmo, «seg» ou «sex»); O dia útil
    seguinte ou o anterior (o feriado também)."""
    v = str(v or "").strip().lower()
    if v not in FDS_ARG:
        raise definitions.ErroFerramenta("fim_de_semana: mantem, seguinte (o dia útil seguinte) ou anterior (o dia útil anterior).")
    return FDS_ARG[v]


def _quando_fixo(r):
    """Todo dia 10 (no fim de semana ou feriado, no dia útil seguinte); todo ano em 10/03; a cada 3 meses, dia 10."""
    base = (f"todo ano em {int(calc.num(r.get('dia'), 1)):02d}/{str(r.get('inicio') or '')[5:7]}" if calc.meses_fixo(r) == 12
            else calc.quando_fixo(r))
    f = calc.fds_de(r)
    return base + (f" ({calc.FDS_TXT[f]})" if f else "")


def _novo_fixo(d, a, hoje):
    tipo = a.get("tipo")
    if tipo not in ("despesa", "receita"):
        raise definitions.ErroFerramenta("tipo: despesa (gasto) ou receita (recebimento).")
    desc = values._texto(a.get("descricao"))
    if not desc:
        raise definitions.ErroFerramenta("Falta a descrição.")
    valor = values._valor(a.get("valor"))
    data = values._data(a.get("data"), hoje, padrao=False)
    cat = values._categoria(d, a.get("categoria"), tipo)
    conta = values._conta(d, a.get("conta"))
    cartao = tipo == "despesa" and a.get("cartao") is True
    if cartao and not (calc.mapa_contas(d).get(conta) or {}).get("cartao"):
        raise definitions.ErroFerramenta("Essa conta não tem cartão de crédito." if conta else "Diga a conta do cartão de crédito.")
    repete, cada = a.get("repete") or "mensal", a.get("cada")
    if repete not in ("mensal", "anual", "meses"):
        raise definitions.ErroFerramenta("repete: mensal, anual ou meses (de tantos em tantos meses, com o cada).")
    if repete == "mensal" and cada not in (None, "", 1):  # o cada sem o meses: sem este erro, o fixo ficaria de todo mês, calado
        repete = "meses"
    if repete == "anual" and cada not in (None, "", 1, 12):
        raise definitions.ErroFerramenta("repete anual é todo ano, sem o cada: a cada 2 anos é repete meses com cada 24.")
    try:
        freq = calc.repeticao(repete, cada)
    except ValueError:
        raise definitions.ErroFerramenta("cada: de 2 a 120 meses (24 = a cada 2 anos).") from None
    r = {"id": "r-" + shared_data.uid(), "tipo": tipo, "descricao": desc, "valor": valor, "categoria": cat, "conta": conta, "cartao": cartao,
         "obs": "", "dia": data.day, "inicio": data.isoformat()[:7], "fim": None, **freq}
    if a.get("fim_de_semana") is not None and _fds(a["fim_de_semana"]):
        r["fds"] = _fds(a["fim_de_semana"])
    if tipo == "despesa" and cat == "c-investimentos":
        r.update(aporte=True, cartao=False)
    entries._abate(d, a, r, {})
    entries._divide(d, a, r, {}, data.isoformat()[:7])
    entries._gratis(d, a, r, hoje)
    d["recorrencias"].append(r)
    if r.get("gratis"):
        return f"Teste grátis cadastrado: {desc}, até {values._dm(data.isoformat())}. Depois, {values._brl(valor)} {calc.cada_meses(calc.meses_fixo(r))}. O Agora avisa 3 dias antes. Id do fixo: {r['id']}."
    return (f"Fixo cadastrado: {desc} · {values._brl(valor)} · {_quando_fixo(r)}, a partir de {values._dm(data.isoformat())}"
            + (f" · {values._nome_cat(d, cat)}" if cat else "") + f". O deste mês: id v:{r['id']}:{data.isoformat()[:7]}.")


def _fixo(d, v):
    v = str(v or "").strip()
    rid = v.split(":")[1] if v.startswith("v:") and v.count(":") == 2 else v
    r = next((x for x in d.get("recorrencias", []) if x.get("id") == rid), None)
    if not r:
        n = values._norm(v)
        achados = [x for x in d.get("recorrencias", []) if n and values._norm(x.get("descricao")) == n]
        r = achados[0] if len(achados) == 1 else None
    if not r:
        fixos = ", ".join(f"{x.get('descricao')} ({x.get('id')})" for x in d.get("recorrencias", [])) or "nenhum"
        raise definitions.ErroFerramenta(f"Fixo não encontrado: {v}. Os fixos: {fixos}.")
    return r


def _editar_fixo(d, a, hoje):
    r = _fixo(d, a.get("id"))
    antes = dict(r)
    mud = []
    if a.get("descricao") not in (None, ""):
        r["descricao"] = values._texto(a["descricao"], 60)
        mud.append("descrição")
    if a.get("valor") is not None:
        c = hourly_salary.config(d)
        if c["ligado"] and c["fixo"] == r.get("id"):
            raise definitions.ErroFerramenta("O valor desse fixo vem das horas: mude o valor da hora ou a estimativa do mês em gerencia_salario_por_hora.")
        r["valor"] = values._valor(a["valor"])
        mud.append("valor")
    if a.get("dia") is not None:
        dia = int(calc.num(a["dia"], 0))
        if not 1 <= dia <= 31:
            raise definitions.ErroFerramenta("dia: de 1 a 31.")
        r["dia"] = dia
        mud.append("dia")
    if a.get("fim_de_semana") is not None:
        f = _fds(a["fim_de_semana"])
        if f:
            r["fds"] = f
        else:
            r.pop("fds", None)
        mud.append("fim de semana")
    if a.get("categoria") is not None:
        r["categoria"] = values._categoria(d, a["categoria"], r.get("tipo", "despesa"))
        mud.append("categoria")
    if a.get("conta") is not None:
        r["conta"] = values._conta(d, a["conta"])
        if not r["conta"]:
            r["cartao"] = False
        mud.append("conta")
    if isinstance(a.get("cartao"), bool):
        if a["cartao"] and not (calc.mapa_contas(d).get(r.get("conta")) or {}).get("cartao"):
            raise definitions.ErroFerramenta("A conta desse fixo não tem cartão de crédito.")
        r["cartao"] = a["cartao"] and r.get("tipo") == "despesa"
        mud.append("cartão")
    if "abate_no_imposto" in a or "gasto_de" in a:
        entries._abate(d, a, r, {})
        mud.append("abate no imposto")
    if any(k in a for k in definitions._DIVIDE):
        entries._divide(d, a, r, {}, hoje.isoformat()[:7])
        mud.append("divisão")
    if any(k in a for k in definitions._GRATIS):
        entries._gratis(d, a, r, hoje)
        mud.append("teste grátis" if r.get("gratis") else "não é mais teste grátis")
    if not mud:
        raise definitions.ErroFerramenta("Diga o que muda: descricao, valor, dia, fim_de_semana, categoria, conta, cartao, abate_no_imposto, gasto_de, dividir_com ou teste_gratis.")
    if (antes.get("dia"), calc.fds_de(antes)) != (r.get("dia"), calc.fds_de(r)):
        calc.realinhar(d, antes, r, hoje.isoformat()[:7])  # Os meses já lançados e não pagos vão para o dia novo
    quando = "todo ano" if calc.meses_fixo(r) == 12 else calc.quando_fixo(r)
    if calc.fds_de(r):
        quando += f" ({calc.FDS_TXT[calc.fds_de(r)]})"
    return (f"Fixo mudado ({', '.join(mud)}): {r.get('descricao')} · {values._brl(calc.num(r.get('valor')))} · {quando}"
            + (f" · {values._nome_cat(d, r.get('categoria'))}" if r.get("categoria") else "") + ". Os meses já lançados ficam como foram.")


def _encerrar_fixo(d, a, hoje):
    r = _fixo(d, a.get("id"))
    rid, volta = r["id"], ""
    if a.get("apagar_tudo") is True:
        n = len([x for x in d["lancamentos"] if x.get("recorrencia") == rid and not x.get("pulado")])
        d["recorrencias"] = [x for x in d["recorrencias"] if x.get("id") != rid]
        d["lancamentos"] = [x for x in d["lancamentos"] if x.get("recorrencia") != rid]
        for x in d["recorrencias"] + d["lancamentos"]:  # as despesas descontadas deste recebimento ficam por conta própria
            if x.get("vinculo") == rid:
                x.pop("vinculo", None)
        return f"Fixo apagado: {r.get('descricao')}" + (f", com os {n} meses que ele já tinha lançado." if n else ".")
    ym = values._ym_de(a.get("a_partir"), hoje)
    if ym <= (r.get("inicio") or ""):
        d["recorrencias"] = [x for x in d["recorrencias"] if x.get("id") != rid]
    else:
        y, m = int(ym[:4]), int(ym[5:7]) - 1
        r["fim"] = f"{y - (m == 0):04d}-{(m - 1) % 12 + 1 if m else 12:02d}"
        volta = f" Para desfazer: gerencia_reabrir_fixo, id {rid}."
    d["lancamentos"] = [x for x in d["lancamentos"] if not (x.get("recorrencia") == rid and (x.get("competencia") or "") >= ym and not x.get("pago"))]
    return f"Fixo encerrado: {r.get('descricao')} não aparece mais a partir de {ym[5:]}/{ym[:4]}. O que já foi lançado antes continua.{volta}"


def _reabrir_fixo(d, a, hoje):
    """O Desfazer de encerrar um fixo."""
    r = _fixo(d, a.get("id"))
    if not r.pop("fim", None):
        raise definitions.ErroFerramenta(f"{r.get('descricao')} não está encerrado.")
    return f"Fixo de volta: {r.get('descricao')} vale todo mês de novo. id: {r['id']}"
