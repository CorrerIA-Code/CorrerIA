"""O que os números dizem: comparar meses, o fora do padrão, a previsão, o agora e o fechar do mês."""

import re
from datetime import date
from datetime import timedelta
from services import calc
from services import yearly_bills
from services import hourly_salary
from services import cash_or_installments
from integrations import shared_data
from services import due_notices
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import investments
from assistant import fixed
from assistant import hours


MESES_NOME = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def _gastos_do_mes(d, ym, ate_dia):
    """{categoria: total} das despesas de um mês até um dia (sem os ajustes de saldo, os aportes, o pagamento de fatura e os pulados)."""
    out = {}
    for cid, v in calc.gastos_categorias(d, ym, ate_dia).items():  # A mesma conta do O que mais subiu
        nome = values._nome_cat(d, cid) or "Sem categoria"
        out[nome] = out.get(nome, 0.0) + v
    return out


def _comparar_meses(d, a, hoje):
    """Os gastos por categoria de um mês contra outro, o que mais subiu primeiro."""
    def ym_de(v, campo):
        s = str(v or "").strip()
        if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", s):
            raise definitions.ErroFerramenta(f"{campo}: um mês, AAAA-MM.")
        return s
    agora = hoje.isoformat()[:7]
    mes = ym_de(a["mes"], "mes") if a.get("mes") else agora
    com = ym_de(a["com"], "com") if a.get("com") else shared_data.add_ym(mes, -1)
    if mes == com:
        raise definitions.ErroFerramenta("Os dois meses são o mesmo.")
    if max(mes, com) > agora:
        raise definitions.ErroFerramenta("Um mês que ainda não chegou não tem gastos para comparar.")
    parcial = agora in (mes, com)
    dia = hoje.day if parcial else 31
    g1, g2 = _gastos_do_mes(d, mes, dia), _gastos_do_mes(d, com, dia)
    t1, t2 = sum(g1.values()), sum(g2.values())

    def nome(ym):
        return f"{MESES_NOME[int(ym[5:7]) - 1]} de {ym[:4]}" + (f" (até o dia {dia})" if parcial else "")

    def pct(v, antes):
        return f", {'+' if v >= antes else '−'}{abs(round((v - antes) / antes * 100))}%" if antes else ""
    linhas = [f"Gastos de {nome(mes)}: {values._brl(t1)}; de {nome(com)}: {values._brl(t2)}{pct(t1, t2)}."]
    if not g1 and not g2:
        return linhas[0] + " Nenhum gasto nos dois."
    dif = sorted(((g1.get(c, 0.0) - g2.get(c, 0.0), c) for c in set(g1) | set(g2)), key=lambda x: (-x[0], x[1]))
    subiu = [(v, c) for v, c in dif if v >= 0.005]
    caiu = [(v, c) for v, c in reversed(dif) if v <= -0.005]
    if subiu:
        linhas.append(f"Subiram ({len(subiu)}):")
        linhas += [f"- {c}: {values._brl(g1.get(c, 0))} (antes {values._brl(g2.get(c, 0))}; +{values._brl(v)}{pct(g1.get(c, 0), g2.get(c, 0))})" for v, c in subiu[:10]]
    else:
        linhas.append("Nenhuma categoria subiu.")
    if caiu:
        linhas.append(f"Caíram ({len(caiu)}):")
        linhas += [f"- {c}: {values._brl(g1.get(c, 0))} (antes {values._brl(g2.get(c, 0))}; −{values._brl(-v)})" for v, c in caiu[:10]]
    return "\n".join(linhas)


MAIS_CARO, MAIS_CARO_MIN = 1.3, 20.0     # 30% acima da média e pelo menos R$ 20 a mais
GRANDE, GRANDE_MIN, GRANDE_BASE = 3.0, 200.0, 5   # 3 vezes a mediana das compras, pelo menos R$ 200, com 5 compras para comparar


def _chave_gasto(texto):
    """A descrição sem o que muda de um mês para outro: o mês, os números (a parcela 3/10, o ano) e a pontuação."""
    return calc.chave_descricao(texto)


def _despesas_do_mes(d, ym, ate_dia):
    """As despesas de um mês até um dia, uma a uma (as mesmas do _gastos_do_mes): [(chave, descrição, valor, data, fixo)]."""
    out = []
    for l in calc.juntar_compra(calc.ocorrencias_da_data(d, ym)):  # A compra separada por categoria é uma só
        dt = str(l.get("data") or "")[:10]
        if dt[:7] != ym or int(dt[8:10] or 0) > ate_dia or l.get("tipo") == "receita" or l.get("ajuste") or l.get("aporte") or l.get("vinculo") or l.get("pulado"):
            continue
        desc = " ".join(str(l.get("descricao") or "").split())
        k, v = _chave_gasto(desc), calc.num(l.get("valor"))
        if k and v > 0:
            out.append((k, desc, v, dt, bool(l.get("recorrencia"))))
    return out


def _fora_do_padrao(d, hoje):
    """O que foge do costume nos gastos do mês, só com a conta (sem a IA): mais caro que a média dos 3 meses anteriores,
    repetido (descrição, valor e dia iguais) e a compra grande que não é de costume."""
    ym = hoje.isoformat()[:7]
    agora = _despesas_do_mes(d, ym, hoje.day)
    antes = [_despesas_do_mes(d, shared_data.add_ym(ym, -i), 31) for i in (1, 2, 3)]
    por_mes = []
    for m in antes:
        t = {}
        for k, _, v, _, _ in m:
            t[k] = t.get(k, 0.0) + v
        por_mes.append(t)
    soma, nome = {}, {}
    for k, desc, v, _, _ in agora:
        soma[k] = soma.get(k, 0.0) + v
        nome.setdefault(k, desc)
    caro = []
    for k, v in soma.items():
        vs = [t[k] for t in por_mes if k in t]
        if len(vs) < 2:
            continue
        media = sum(vs) / len(vs)
        if v >= media * MAIS_CARO and v - media >= MAIS_CARO_MIN:
            caro.append((v - media, f"- {nome[k]}: {values._brl(v)} (a média de {len(vs)} meses é {values._brl(media)}; +{values._brl(v - media)}, +{round((v - media) / media * 100)}%)"))
    vistos, rep = {}, []
    for k, desc, v, dt, _ in agora:
        vistos.setdefault((k, round(v, 2), dt), []).append(desc)
    for (k, v, dt), ls in vistos.items():
        if len(ls) > 1 and v >= 5:
            rep.append((dt, f"- {ls[0]}: {len(ls)} vezes de {values._brl(v)} em {values._br_data(dt)}"))
    base = sorted(v for m in antes for _, _, v, _, _ in m)
    grande = []
    if len(base) >= GRANDE_BASE:
        mediana = base[len(base) // 2] if len(base) % 2 else (base[len(base) // 2 - 1] + base[len(base) // 2]) / 2
        conhecidas = set().union(*por_mes) if por_mes else set()
        for k, desc, v, dt, fixo in agora:
            if not fixo and k not in conhecidas and v >= GRANDE_MIN and v >= mediana * GRANDE:
                grande.append((-v, f"- {desc}: {values._brl(v)} em {values._br_data(dt)} (uma compra de costume fica perto de {values._brl(mediana)})"))
    n = len(caro) + len(rep) + len(grande)
    mes = f"{MESES_NOME[hoje.month - 1]} de {hoje.year} (até o dia {hoje.day})"
    if not n:
        return f"Nada fora do padrão nos gastos de {mes}."
    linhas = [f"Fora do padrão nos gastos de {mes}: {n}."]
    for titulo, ls in (("Mais caro que o costume", sorted(caro, key=lambda x: -x[0])), ("Parece repetido", sorted(rep)), ("Compra grande, fora do costume", sorted(grande))):
        if ls:
            linhas.append(f"{titulo} ({len(ls)}):")
            linhas += [t for _, t in ls[:10]]
    return "\n".join(linhas)


def _previsao_mes(d, hoje):
    """A previsão de gastos do mês, pela conta do calc.previsao_mes (a mesma do cartão do Agora)."""
    p = calc.previsao_mes(d, hoje)
    # O mês do caixa (O mês fecha); fora do dia 1, com o começo e o fim
    mes = f"{MESES_NOME[int(p['mes'][5:7]) - 1]} de {p['mes'][:4]}"
    if p["inicio"][8:] != "01":
        mes += f" (de {values._dm(p['inicio'])[:5]} a {values._dm(p['fim'])[:5]})"
    falta = p["dias_mes"] - p["dia"]
    # Primeiro, como o mês fecha (o cartão Fim do mês do Agora, calc.fim_do_mes)
    f = calc.fim_do_mes(d, hoje)
    res = round(f["resultado"])
    fecha = "fecha no zero" if not res else f"vai {'sobrar' if res > 0 else 'faltar'} {values._brl(abs(f['resultado']))}"
    sai = f"sai {values._brl(f['sai'])}" + (f" e mais {values._brl(f['dia_a_dia'])} do dia a dia" if f["dia_a_dia"] else "")
    linhas = [f"Fim de {mes}: {fecha} (entra {values._brl(f['entra'])}, {sai}).",
              f"Previsão de gastos de {mes}: {values._brl(p['previsto'])}.",
              f"- Até hoje (dia {p['dia']}): {values._brl(p['ate_hoje'])}",
              f"- Já marcado até o fim do mês (fixos, parcelas e contas lançadas): {values._brl(p['marcado'])}"]
    if p["meses_base"] and falta:
        linhas.append(f"- Dia a dia que ainda deve vir ({values._brl(p['por_dia'])} por dia, a média de {p['meses_base']} "
                      f"{'mês' if p['meses_base'] == 1 else 'meses'}, em {falta} {'dia' if falta == 1 else 'dias'}): {values._brl(p['dia_a_dia'])}")
    if p["meses_base"]:
        dif = p["previsto"] - p["media"]
        pct = f", {abs(round(dif / p['media'] * 100))}% {'acima' if dif >= 0 else 'abaixo'}" if p["media"] else ""
        linhas.append((f"A média dos últimos {p['meses_base']} meses foi" if p["meses_base"] > 1 else "O mês anterior com gastos somou") + f" {values._brl(p['media'])}{pct}.")
    else:
        linhas.append("Sem meses anteriores para comparar: a previsão é só o que já saiu e o que está marcado.")
    return "\n".join(linhas)


AGORA_MAX = 40  # as linhas do agora: cada quadro do CorrerIA mostra só um tipo, e poucas esconderiam as dele
AGORA_DIAS = 3
AVISO_TOM = {"erro": "atrasado", "senha": "atrasado", "venceu": "atrasado", "email": "hoje", "whatsapp": "hoje", "compra": "hoje", "vence": "hoje"}
# O que é cada aviso, para o ícone de cada linha no Agora do CorrerIA
AVISO_TIPO = {"email": "fatura", "senha": "fatura", "whatsapp": "fatura", "compra": "fatura", "venceu": "oportunidade", "vence": "oportunidade", "valores": "oportunidade",
              "indices": "oportunidade", "beneficio": "beneficio", "beneficio_para": "beneficio"}
SINAL_TIPO = {"renda": "aviso", "sobra": "saldo", "cartao": "aviso"}  # O ícone de cada sinal no Hoje do CorrerIA


def texto_agora(d, hoje, avisos=(), sinais=()):
    """O que vale agora, para o Agora do CorrerIA: {linhas: [{texto, detalhe?, tom?: atrasado|hoje}], total}. As contas atrasadas, as de
    hoje e as dos próximos dias (as do integracao.listar, as mesmas do CronologIA) e os avisos do Início."""
    itens = []
    for c in shared_data.listar(d, hoje, hoje + timedelta(days=AGORA_DIAS), hoje)["contas"]:
        if c["pago"]:
            continue
        v, valor = date.fromisoformat(c["vencimento"]), values._brl(c["valor"])
        if c.get("atrasada"):
            itens.append((0, c["vencimento"], {"texto": c["descricao"], "detalhe": f"atrasada · {valor} · venceu {values._dm(c['vencimento'])[:5]}", "tom": "atrasado", "tipo": "conta"}))
        elif v == hoje:
            itens.append((1, c["vencimento"], {"texto": c["descricao"], "detalhe": f"vence hoje · {valor}", "tom": "hoje", "tipo": "conta"}))
        else:
            itens.append((3, c["vencimento"], {"texto": c["descricao"], "detalhe": f"vence {'amanhã' if v == hoje + timedelta(days=1) else values._dm(c['vencimento'])[:5]} · {valor}", "tipo": "conta"}))
    for a in avisos or ():
        tom = AVISO_TOM.get(a.get("tipo"), "")
        if a.get("titulo"):
            itens.append((0 if tom == "atrasado" else 2, "~", {"texto": str(a["titulo"]), **({"detalhe": str(a["texto"])} if a.get("texto") else {}), **({"tom": tom} if tom else {}),
                                                        "tipo": AVISO_TIPO.get(a.get("tipo"), "aviso")}))
    for s in sinais or ():  # Os sinais vermelhos dos Gráficos (graficos.sinais), depois das contas de hoje
        itens.append((2, "~g", {"texto": s["titulo"], "detalhe": s["texto"], "tom": "atrasado", "tipo": SINAL_TIPO.get(s["id"], "aviso")}))
    e = hourly_salary.estado(d, hoje)
    if e["pronto"]:
        # O novo abre o Lançar horas do GerencIA pelo Adicionar do CorrerIA
        faltam = hourly_salary.dias_sem_horas(d, hoje)
        if faltam:  # A linha dos Avisos do Agora, com os dias
            itens.append((0, "~h", {"texto": _dias_sem_horas(len(faltam)), "detalhe": _lista_dias(faltam), "tom": "atrasado", "tipo": "horas"}))
        det = (f"{hourly_salary.fmt_h(e['horas'])} h lançadas · previsão de {hourly_salary.fmt_h(e['previsao'])} h · {values._brl(e['projetado'])}"
               if e["horas"] else f"nenhuma hora lançada · estimativa de {hourly_salary.fmt_h(e['previsao'])} h")
        sem = calc.dia_util(hoje) and hourly_salary.falta_hoje(d, hoje.isoformat())
        itens.append((1 if sem else 2, "~h", {"texto": f"Horas de {hourly_salary.nome_mes(e['mes'])}", "detalhe": ("hoje sem horas · " if sem else "") + det,
                                              **({"tom": "hoje"} if sem else {}), "tipo": "horas", "novo": "horas"}))
    for x in calc.limites_do_mes(d, hoje):  # A que chegou a 90% do Limite por mês; só informa (sem tom)
        if x["perto"]:
            itens.append((3, "~l", {"texto": f"{x['nome']} {calc.limite_como(x)}", "detalhe": f"{calc.fmt_brl(x['gasto'], 0)} de {calc.fmt_brl(x['limite'], 0)} neste mês", "tipo": "aviso"}))
    itens.sort(key=lambda x: (x[0], x[1]))
    return values._json({"linhas": [x[2] for x in itens[:AGORA_MAX]], "total": len(itens)})


def _dias_sem_horas(n):
    return "1 dia sem horas" if n == 1 else f"{n} dias sem horas"


def _lista_dias(dias, n=5):
    """«seg, 21/12 · ter, 22/12», os n primeiros e quantos mais."""
    return " · ".join([hours._dia_h(x) for x in dias[:n]] + ([f"mais {len(dias) - n}"] if len(dias) > n else []))


def _contas_a_pagar(d, a, hoje):
    de = values._data(a.get("de"), hoje, "de") if a.get("de") else hoje
    ate = values._data(a.get("ate"), hoje, "ate") if a.get("ate") else hoje + timedelta(days=45)
    try:
        r = shared_data.listar(d, de, ate, hoje)
    except ValueError as e:
        raise definitions.ErroFerramenta(str(e)) from None
    out = []
    for c in r["contas"]:
        it = {"id": c["id"], "tipo": c["tipo"], "descricao": c["descricao"], "valor": c["valor"], "vencimento": c["vencimento"],
              "situacao": "paga" if c["pago"] else "atrasada" if c.get("atrasada") else "a pagar"}
        for k in ("categoria", "conta"):
            if c.get(k):
                it[k] = c[k]
        if c.get("itens"):
            it["compras"] = c["itens"]
        if c.get("codigo"):  # O código do boleto nunca vai para a IA, só que ele está guardado e o que não bate
            it["codigo_do_boleto"] = c.get("codigo_aviso") or "Guardado: copie nas Contas a pagar do GerencIA ou do CronologIA."
        out.append(it)
    abertas = [c for c in out if c["situacao"] != "paga"]
    return values._json({"hoje": hoje.isoformat(), "a_pagar": round(sum(c["valor"] for c in abertas), 2),
                  "atrasadas": round(sum(c["valor"] for c in abertas if c["situacao"] == "atrasada"), 2), "contas": out})


def _mes_fecha(d, a, hoje):
    aj = d.setdefault("ajustes", {})
    modo = str(a.get("modo") or "")
    if modo not in calc.FECHA_MODOS:
        raise definitions.ErroFerramenta("modo: ultimo, dia ou salario.")
    if modo == "dia":
        dia = int(calc.num(a.get("dia"), calc.FECHA_DIA_PADRAO))
        if not 1 <= dia <= 28:
            raise definitions.ErroFerramenta("dia: de 1 a 28.")
        aj["mes_dia"] = dia
    if modo == "salario":
        v = a.get("recebimento") or aj.get("mes_fixo") or aj.get("hora_fixo")
        if not v:
            raise definitions.ErroFerramenta("Diga o fixo de recebimento (recebimento).")
        r = fixed._fixo(d, v)
        if r.get("tipo") != "receita":
            raise definitions.ErroFerramenta(f"{r.get('descricao')} é um gasto: escolha um fixo de recebimento.")
        aj["mes_fixo"] = r["id"]
    aj["mes_fecha"] = modo
    p = calc.previsao_mes(d, hoje)
    como = {"ultimo": "no último dia", "dia": f"no dia {aj.get('mes_dia')}", "salario": "no dia em que o salário entra"}[modo]
    return (f"O mês do caixa fecha {como}. O mês de agora ({MESES_NOME[int(p['mes'][5:7]) - 1]}) vai de {values._dm(p['inicio'])} "
            f"a {values._dm(p['fim'])}.")


def _guardar_ano(d, a, hoje):
    """O Ajustar das Contas do ano (o abrirContasAno da tela)."""
    aj = d.setdefault("ajustes", {})
    if a.get("investimento") is None and a.get("entradas") is None:
        raise definitions.ErroFerramenta("Diga o investimento, as entradas ou os dois.")
    if a.get("investimento") is not None:
        inv = None if values._norm(a["investimento"]) in ("nenhum", "") else investments._inv(d, a["investimento"], "investimento")
        if inv and inv.get("titular") == "terceiros":
            raise definitions.ErroFerramenta(f"{inv.get('nome')} é de outra pessoa: escolha um investimento da casa.")
        aj["ano_inv"] = inv["id"] if inv else ""
    if a.get("entradas") is not None:
        podem = {x["fixo"]: x for x in yearly_bills.entradas(d, hoje)}
        ids = [fixed._fixo(d, v)["id"] for v in a["entradas"]]
        ruim = next((i for i in ids if i not in podem), None)
        if ruim:
            raise definitions.ErroFerramenta(f"{fixed._fixo(d, ruim).get('descricao')} não é um recebimento de uma vez por ano.")
        aj["ano_conta"] = list(dict.fromkeys(ids))
    r = yearly_bills.resumo(d, hoje)
    if not r:
        return "Guardado. Falta cadastrar as contas do ano, como o IPVA e o IPTU: fixos com o Repetir em Todo ano."
    return f"Guardado. Para as contas do ano, {values._brl(r['mes'])} por mês." + (f" Em {r['inv'].get('nome')} já há {values._brl(r['guardado'])}." if r["inv"] else "")


def _avista(d, a, hoje):
    """A conta do À vista ou parcelado? (o abrirAVista da tela)."""
    n = a.get("parcelas")
    if not isinstance(n, int) or isinstance(n, bool) or not cash_or_installments.VEZES[0] <= n <= cash_or_installments.VEZES[1]:
        raise definitions.ErroFerramenta(f"parcelas: de {cash_or_installments.VEZES[0]} a {cash_or_installments.VEZES[1]}.")
    preco, total = calc.num(a.get("preco_a_vista")), calc.num(a.get("total_parcelado"))
    parcela = calc.num(a.get("valor_da_parcela")) or total / n
    if preco <= 0 or parcela <= 0:
        raise definitions.ErroFerramenta("Diga o preço à vista e o valor da parcela, os dois maiores que zero.")
    r = cash_or_installments.comparar(d, preco, n, parcela, hoje)
    return {"melhor": {"avista": "à vista", "parcelado": "parcelado", "tanto_faz": "dá quase na mesma"}[r["melhor"]], "diferenca": r["dif"],
            "valor_da_parcela": round(parcela, 2), "total_parcelado": r["total"], "a_vista_falta_no_mes": r["falta"], "mes": r["mes"],
            "como_conta": "A diferença já desconta o que o dinheiro renderia até pagar as parcelas, com o imposto. Parcelar só compensa se o dinheiro ficar investido."}


def _avisos_vence(d, a, hoje=None):
    """A chave, o Horário e o Quantos dias antes dos avisos do que vence (as mesmas da tela)."""
    aj, so = d.setdefault("ajustes", {}), a.get("assunto")
    if so not in (None, "", *due_notices.ASSUNTOS):
        raise definitions.ErroFerramenta("assunto: contas ou investimentos.")
    nome = {"contas": "Contas que vencem", "investimentos": "Investimentos que vencem"}
    if _muda_avisos(a):
        if not so:
            raise definitions.ErroFerramenta("Diga o assunto: contas ou investimentos.")
        if so != "contas" and (a.get("horario") is not None or a.get("dias_antes") is not None):
            raise definitions.ErroFerramenta("O horário e os dias antes valem só para as contas. O investimento avisa 7 dias antes e no dia, às 9h.")
        if a.get("horario") is not None and not due_notices.HORA_RE.fullmatch(str(a["horario"]).strip()):
            raise definitions.ErroFerramenta("horario: HH:MM (09:00).")
        n = a.get("dias_antes")
        if n is not None and (not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= due_notices.DIAS_ATE):
            raise definitions.ErroFerramenta(f"dias_antes: de 0 a {due_notices.DIAS_ATE}.")
        if a.get("horario") is not None:
            aj["conta_aviso_hora"] = str(a["horario"]).strip()
        if n is not None:
            aj["conta_aviso_dias"] = n
        if isinstance(a.get("ligado"), bool):
            aj[due_notices.ASSUNTOS[so]["on"]] = a["ligado"]
    return "\n".join(f"{nome[k]}: {due_notices.como_esta(aj, k)}." for k in ([so] if so else nome))


def _muda_avisos(a):
    return isinstance(a.get("ligado"), bool) or a.get("horario") is not None or a.get("dias_antes") is not None


def _projecao(d, a, hoje):
    """Os seus investimentos daqui a tantos meses (calc.valor_em, a projeção da tela), com o aporte de cada mês pela taxa média."""
    meses = int(calc.num(a.get("meses"), 12) or 12)
    if not 1 <= meses <= 480:
        raise definitions.ErroFerramenta("meses: de 1 a 480.")
    aporte = values._valor(a.get("aporte_mensal"), "aporte_mensal", zero=True) if a.get("aporte_mensal") is not None else 0.0
    ind, corrigir = d.get("indices", {}), calc.corrige_valores(d)
    meus = [i for i in d.get("investimentos", []) if i.get("titular") != "terceiros" and i.get("tipo") != "bens"]
    if not meus and not aporte:
        return "Nenhum investimento seu cadastrado para projetar."
    linhas, hoje_t, depois_t = [], 0.0, 0.0
    for i in meus:
        v0, v1 = calc.valor_hoje(i, ind, corrigir, hoje), calc.valor_em(i, ind, meses / 12, corrigir, hoje)
        hoje_t, depois_t = hoje_t + v0, depois_t + v1
        linhas.append((v1, f"- {i.get('nome', '')}: {values._brl(v0)} → {values._brl(v1)} ({calc.rotulo_taxa(i)})"))
    taxa = (sum(calc.valor_hoje(i, ind, corrigir, hoje) * calc.taxa_anual(i, ind) for i in meus) / hoje_t) if hoje_t else calc.taxa_anual({"indexador": "cdi", "taxa": 100}, ind)
    quando = f"{meses} {'mês' if meses == 1 else 'meses'}" + (f" ({meses // 12} {'ano' if meses == 12 else 'anos'})" if meses % 12 == 0 else "")
    out = [f"Hoje: {values._brl(hoje_t)}. Em {quando}, sem aportes: {values._brl(depois_t)} (+{values._brl(depois_t - hoje_t)}), antes do IR, com a taxa de hoje de cada um."]
    if aporte:
        m = (1 + taxa) ** (1 / 12) - 1
        dos_aportes = aporte * (((1 + m) ** meses - 1) / m if m else meses)
        out.append(f"Com {values._brl(aporte)} por mês: {values._brl(depois_t + dos_aportes)} ({values._brl(aporte * meses)} de aportes e {values._brl(dos_aportes - aporte * meses)} do que eles rendem, pela taxa média de {f'{taxa * 100:.1f}'.replace('.', ',')}% ao ano).")
    out += [t for _, t in sorted(linhas, key=lambda x: -x[0])[:15]]
    return "\n".join(out)
