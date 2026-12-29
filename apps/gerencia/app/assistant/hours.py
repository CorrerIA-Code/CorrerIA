"""As horas trabalhadas e o salário por hora."""

from datetime import date
from services import calc
from services import hourly_salary
from integrations import shared_data
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import analysis
from assistant import fixed


def _sem_horas(d):
    c = hourly_salary.config(d)
    if not c["ligado"]:
        raise definitions.ErroFerramenta("O Salário por hora está desligado: ligue em Mais › Configurações › Integrações (ou com gerencia_salario_por_hora).")
    if not hourly_salary._fixo(d, c):
        raise definitions.ErroFerramenta("Falta escolher o fixo do salário (gerencia_salario_por_hora com fixo).")
    if c["valor"] <= 0:
        raise definitions.ErroFerramenta("Falta o valor da hora (gerencia_salario_por_hora com valor_hora).")
    return c


def _dia_h(iso):
    dt = date.fromisoformat(iso)
    return f"{DIAS_SEMANA_CURTO[dt.weekday()]}, {values._dm(iso)[:5]}"


DIAS_SEMANA_CURTO = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def _horas(d, a, hoje):
    """O Ver horas da tela, em texto."""
    c = hourly_salary.config(d)
    if not c["ligado"]:
        return "O Salário por hora está desligado (Mais › Configurações › Integrações). Com ele, um fixo de recebimento vem das horas lançadas."
    ym, e, r = values._ym_mes(a.get("mes"), hoje), hourly_salary.estado(d, hoje), hourly_salary._fixo(d, c)
    linhas = sorted((x for x in hourly_salary.lances(d) if str(x.get("data") or "")[:7] == ym), key=lambda x: x["data"])
    tot = hourly_salary.do_mes(d, ym)
    out = [f"Salário por hora: {values._brl(c['valor'])} a hora, estimativa de {hourly_salary.fmt_h(c['estimativa'])} h por mês"
           + (f", no fixo {r.get('descricao')} ({r['id']})." if r else ". Falta escolher o fixo do salário.")]
    entra = hourly_salary._entra(d, r, calc._ym_mais(ym, 1)) if r else ""
    quando = f" (entra em {values._dm(entra)})" if entra else ""
    if ym == e["mes"]:
        out.append(f"Horas de {hourly_salary.nome_mes(ym)}: {hourly_salary.fmt_h(e['horas'])} h em {e['uteis']} de {e['uteis_mes']} dias úteis"
                   + (f", {hourly_salary.fmt_h(e['media'])} h por dia útil." if e["media"] else "."))
        out.append(f"Previsão do mês: {hourly_salary.fmt_h(e['previsao'])} h ({'pela média' if e['fonte'] == 'media' else 'pela estimativa'}), "
                   f"{values._brl(e['projetado'])} no salário de {hourly_salary.nome_mes(ym)}{quando}.")
    else:
        out.append(f"Horas de {hourly_salary.nome_mes(ym)} de {ym[:4]}: {hourly_salary.fmt_h(tot)} h, {values._brl(calc._r2(tot * c['valor']))} no salário{quando}.")
    if linhas:
        out.append("Lançadas:")
        out += [f"- {_dia_h(x['data'])}: {hourly_salary.fmt_lance(x['horas'])} h" + (f" · {x['obs']}" if x.get("obs") else "") + f" · id: {x['id']}" for x in linhas]
    else:
        out.append("Nenhuma hora lançada nesse mês.")
    # O que a tela mostra nos Avisos do Agora e no Ver horas
    faltam = [x for x in hourly_salary.dias_sem_horas(d, hoje) if x[:7] == ym]
    if faltam:
        out.append(f"{analysis._dias_sem_horas(len(faltam))}: {analysis._lista_dias(faltam, 62)}.")
    livres = sorted(x for x in hourly_salary.folgas(d) if x[:7] == ym)
    if livres:
        out.append(f"Não trabalhei: {analysis._lista_dias(livres, 62)}.")
    return "\n".join(out)


def _lancar_horas(d, a, hoje):
    c = _sem_horas(d)
    h = hourly_salary.horas_de(a.get("horas"))
    if h is None:
        raise definitions.ErroFerramenta(f"Horas inválidas: {a.get('horas')}. Como 8, 7,5 ou 7:30, até {hourly_salary.MAX_HORAS}.")
    dia = values._data(a.get("data"), hoje)
    if dia > hoje:
        raise definitions.ErroFerramenta("Só dá para lançar horas até hoje.")
    o = {"id": shared_data.uid(), "data": dia.isoformat(), "horas": h}
    obs = values._texto(a.get("obs"), hourly_salary.MAX_OBS)
    if obs:
        o["obs"] = obs
    d.setdefault("horas", []).append(o)
    d["horas"] = hourly_salary.limpar_lances(d["horas"])
    hourly_salary.aplicar(d, hoje, shared_data.uid)
    e = hourly_salary.estado(d, hoje)
    ym = o["data"][:7]
    tot = hourly_salary.do_mes(d, ym)
    fim = (f" Previsão de {hourly_salary.nome_mes(ym)}: {hourly_salary.fmt_h(e['previsao'])} h, {values._brl(e['projetado'])} no salário."
           if ym == e["mes"] else f" Total de {hourly_salary.nome_mes(ym)}: {hourly_salary.fmt_h(tot)} h, {values._brl(calc._r2(tot * c['valor']))}.")
    return f"Lançadas {hourly_salary.fmt_lance(h)} h em {_dia_h(o['data'])}." + fim + f" id: {o['id']}"


def _apagar_horas(d, a, hoje):
    ls = hourly_salary.lances(d)
    if a.get("id"):
        x = next((y for y in ls if y.get("id") == str(a["id"])), None)
        if not x:
            raise definitions.ErroFerramenta(f"Horas não encontradas: {a['id']}. Veja os ids em gerencia_horas.")
    elif a.get("data"):
        dia = values._data(a["data"], hoje).isoformat()
        achados = [y for y in ls if y.get("data") == dia]
        if not achados:
            raise definitions.ErroFerramenta(f"Nenhuma hora lançada em {values._dm(dia)}.")
        if len(achados) > 1:
            raise definitions.ErroFerramenta(f"{values._dm(dia)} tem {len(achados)} linhas: diga o id (" + ", ".join(f"{hourly_salary.fmt_lance(y['horas'])} h: {y['id']}" for y in achados) + ").")
        x = achados[0]
    else:
        raise definitions.ErroFerramenta("Diga o id (de gerencia_horas) ou a data.")
    d["horas"] = [y for y in ls if y is not x]
    hourly_salary.aplicar(d, hoje, shared_data.uid)
    return f"Apagadas {hourly_salary.fmt_lance(x['horas'])} h de {_dia_h(x['data'])}."


def _nao_trabalhei(d, a, hoje):
    """O Não trabalhei e o Desfazer dele. As folgas ficam nos ajustes das horas (horas.limpar_folgas)."""
    _sem_horas(d)
    v = a.get("datas") if isinstance(a.get("datas"), list) else [a.get("datas")]
    v = [x for x in v if x not in (None, "")]
    if not v:
        raise definitions.ErroFerramenta("Falta dizer os dias (datas).")
    dias = sorted({values._data(x, hoje, "data", padrao=False) for x in v})
    livres = hourly_salary.folgas(d)
    if a.get("desfazer") is True:
        mud = [x.isoformat() for x in dias if x.isoformat() in livres]
        if not mud:
            raise definitions.ErroFerramenta("Nenhum desses dias está como Não trabalhei. Veja os dias em gerencia_horas.")
        d["ajustes"]["hora_folgas"] = hourly_salary.limpar_folgas(sorted(livres - set(mud)))
        return f"Desfeito o Não trabalhei: {analysis._lista_dias(mud, 62)}."
    if dias[-1] > hoje:
        raise definitions.ErroFerramenta("Só dá para marcar até hoje.")
    com = {str(x.get("data") or "")[:10] for x in hourly_salary.lances(d)}
    fora = [f"{_dia_h(x.isoformat())} ({'com horas lançadas' if x.isoformat() in com else 'fim de semana ou feriado'})"
            for x in dias if x.isoformat() in com or not calc.dia_util(x)]
    mud = [x.isoformat() for x in dias if x.isoformat() not in com and calc.dia_util(x)]
    if not mud:
        raise definitions.ErroFerramenta(f"Nada para marcar: {', '.join(fora)}.")
    d["ajustes"]["hora_folgas"] = hourly_salary.limpar_folgas(sorted(livres | set(mud)))
    return f"Não trabalhei: {analysis._lista_dias(mud, 62)}." + (f" Ficaram de fora: {', '.join(fora)}." if fora else "")


def _salario_por_hora(d, a, hoje):
    aj = d.setdefault("ajustes", {})
    mud = []
    if a.get("fixo") not in (None, ""):
        r = fixed._fixo(d, a["fixo"])
        if r.get("tipo") != "receita":
            raise definitions.ErroFerramenta(f"{r.get('descricao')} é um gasto: escolha um fixo de recebimento.")
        aj["hora_fixo"] = r["id"]
        mud.append(f"fixo {r.get('descricao')}")
    if a.get("valor_hora") is not None:
        v = calc.num(a["valor_hora"], -1)
        if not 0 <= v <= hourly_salary.MAX_VALOR:
            raise definitions.ErroFerramenta("valor_hora inválido.")
        aj["hora_valor"] = calc._r2(v)
        mud.append(f"hora a {values._brl(v)}")
    if a.get("estimativa_mes") is not None:
        v = calc.num(a["estimativa_mes"], -1)
        if not 0 <= v <= hourly_salary.MAX_MES:
            raise definitions.ErroFerramenta("estimativa_mes: de 0 a 744 horas.")
        aj["hora_mes"] = calc._r2(v)
        mud.append(f"estimativa de {hourly_salary.fmt_h(v)} h")
    if isinstance(a.get("ligado"), bool):
        aj["hora_on"] = a["ligado"]
        if a["ligado"] and not aj.get("hora_fixo"):
            r = next((x for x in d.get("recorrencias", []) if x.get("tipo") == "receita"), None)
            if r:
                aj["hora_fixo"] = r["id"]
        mud.append("ligado" if a["ligado"] else "desligado")
    if not mud:
        raise definitions.ErroFerramenta("Diga o que muda: ligado, fixo, valor_hora ou estimativa_mes.")
    hourly_salary.aplicar(d, hoje, shared_data.uid)
    e = hourly_salary.estado(d, hoje)
    fim = (f" Previsão de {hourly_salary.nome_mes(e['mes'])}: {hourly_salary.fmt_h(e['previsao'])} h, {values._brl(e['projetado'])} no salário."
           if e["pronto"] else (" Falta o fixo ou o valor da hora." if e["ligado"] else ""))
    return f"Salário por hora: {', '.join(mud)}." + fim
