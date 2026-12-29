"""Benefícios e milhas."""

import re
from datetime import date
from services import benefit_reading
from services import calc
from ai import chat
from integrations import shared_data
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import registers
from assistant import email_bills


def _ben_sozinho(d, a, hoje):
    """A chave, o A cada e o Horário do Procurar sozinho dos benefícios (o opcoesBen da tela)."""
    aj = d.setdefault("ajustes", {})
    mud = []
    if a.get("a_cada") is not None:
        try:
            aj["ben_dias"] = calc.numero_outro("dias", a["a_cada"])
        except ValueError:
            raise definitions.ErroFerramenta("a_cada: de 1 a 365 dias.") from None
        mud.append(f"a cada {aj['ben_dias']} dias")
    if a.get("horario") is not None:
        h = str(a["horario"]).strip()
        if not re.fullmatch(r"([01]\d|2[0-3]):(00|30)", h):
            raise definitions.ErroFerramenta("horario: HH:MM, de meia em meia hora (10:00, 10:30).")
        aj["ben_hora"] = h
        mud.append(f"às {h}")
    if isinstance(a.get("ligado"), bool):
        aj["ben_auto"] = a["ligado"]
        mud.append("ligado" if a["ligado"] else "desligado")
    como = (f"ligado, a cada {aj.get('ben_dias') or 30} dias, às {aj.get('ben_hora') or '10:00'}" if aj.get("ben_auto") is True
            else "desligado")
    ia = "" if aj.get("ia") is not False else " A IA está desligada: ligue o Usar IA em Configurações › Integrações."
    if not mud:
        return f"O Procurar sozinho dos benefícios está {como}." + ia
    return f"Procurar sozinho dos benefícios: {', '.join(mud)}. Agora está {como}." + ia


def _beneficio(d, v):
    v = str(v or "").strip()
    bs = [b for b in d.get("beneficios", []) if isinstance(b, dict)]
    b = next((x for x in bs if x.get("id") == v), None)
    if not b:
        n = values._norm(v)
        achados = [x for x in bs if n and (values._norm(x.get("nome")) == n or values._norm(f"{x.get('nome')} {x.get('pessoa') or ''}") == n)] or \
                  [x for x in bs if n and n in values._norm(f"{x.get('nome')} {x.get('pessoa') or ''}")]
        b = achados[0] if len(achados) == 1 else None
    if not b:
        nomes = ", ".join(f"{x.get('nome')}{' · ' + x['pessoa'] if x.get('pessoa') else ''} ({x.get('id')})" for x in bs) or "nenhum cadastrado"
        raise definitions.ErroFerramenta(f"Benefício não encontrado: {v}. Os de Mais › Benefícios: {nomes}.")
    return b


def _usar_beneficio(d, a, hoje):
    b = _beneficio(d, a.get("beneficio"))
    data = values._data(a.get("data"), hoje)
    if b.get("tipo") == "vantagem":
        raise definitions.ErroFerramenta(f"{b.get('nome')} é uma vantagem: não tem o que descontar.")
    milhas = b.get("tipo") == "milhas"
    if b.get("tipo") == "contagem" and a.get("quantidade") is None:
        qtd = 1.0
    elif a.get("quantidade") is None:
        raise definitions.ErroFerramenta("Diga a quantidade: " + ("as milhas resgatadas." if milhas else "o valor usado."))
    else:
        qtd = values._valor(a.get("quantidade"), "quantidade")
    if milhas:
        qtd = float(round(qtd))
    b["usos"] = (b.get("usos") or []) + [{"id": "u-" + shared_data.uid(), "data": data.isoformat(), "qtd": qtd}]
    b["usos"] = b["usos"][-200:]
    if milhas:
        m = calc.milhas_de(b, hoje)
        return f"Resgate anotado em {b.get('nome')}{' · ' + b['pessoa'] if b.get('pessoa') else ''}: {calc.fmt_num(qtd, 0)} milhas. Ficam {calc.fmt_num(m['saldo'], 0)}."
    cb = calc.ciclo_beneficio(b, hoje)
    resto = values._brl(cb["restante"] or 0) if b.get("tipo") == "saldo" else calc.fmt_num(cb["restante"] or 0, 0)
    return f"Uso anotado em {b.get('nome')} ({values._dm(data.isoformat())}). Restam {resto} neste período."


# Cadastrar, mudar e apagar um benefício, com as regras do salvarBeneficio da tela
MAX_BENEFICIOS = 200


def _origem_beneficio(d, v):
    """«fixo:<id>» ou «conta:<id>» pelo nome de um fixo ou de um banco cadastrado; vazio fica sem origem."""
    v = values._texto(v, 80)
    if not v:
        return ""
    if re.fullmatch(r"(fixo|conta):[A-Za-z0-9_-]+", v):
        return v
    n = values._norm(v)
    fixos = [r for r in d.get("recorrencias", []) if isinstance(r, dict) and values._norm(r.get("descricao")) == n]
    if len(fixos) == 1:
        return "fixo:" + fixos[0]["id"]
    b = email_bills._banco_por_nome(d, v)
    contas = [c for c in (b.get("contas") or []) if isinstance(c, dict) and c.get("id")] if b else []
    if contas:
        return "conta:" + contas[0]["id"]
    return ""


def _campos_beneficio(b, a, hoje, d=None):
    conta = b["tipo"] != "vantagem"
    if "cartoes" in a:
        o = str(b.get("origem") or "")
        if a.get("cartoes") and not o.startswith("conta:"):
            raise definitions.ErroFerramenta("Os cartões são só de um benefício que vem de um banco (origem).")
        q = registers._cartoes(a, calc.mapa_contas(d or {}).get(o[6:])) if o.startswith("conta:") else []
        if q:
            b["cartoes"] = q
        else:
            b.pop("cartoes", None)
    if a.get("garantia_meses") is not None:
        n = a["garantia_meses"]
        if not calc.garantia_meses(b):
            raise definitions.ErroFerramenta("garantia_meses: só num benefício de garantia estendida (o nome diz).")
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 120:
            raise definitions.ErroFerramenta("garantia_meses: um número de 1 a 120.")
        b["garantia_meses"] = n
    if "total" in a and conta:
        b["total"] = values._valor(a.get("total"), "total")
    if conta and not (b.get("total") or 0) > 0:
        raise definitions.ErroFerramenta("Falta o total: " + ("o valor do saldo." if b["tipo"] == "saldo" else "quantos usos."))
    if not conta:
        b.pop("total", None)
    if b["tipo"] == "saldo":
        if "moeda" in a and a.get("moeda") not in ("BRL", "USD"):
            raise definitions.ErroFerramenta("moeda: BRL ou USD.")
        b["moeda"] = a.get("moeda") or b.get("moeda") or "BRL"
    else:
        b.pop("moeda", None)
    if "renova" in a and a.get("renova") not in ("mes", "ano", "dias", "meses", "nunca"):
        raise definitions.ErroFerramenta("renova: mes, ano, dias ou meses (com o cada) ou nunca.")
    renova = (a.get("renova") or b.get("renova") or "nunca") if conta else "nunca"
    if a.get("cada") is not None and renova not in calc.OUTRO_ATE:
        raise definitions.ErroFerramenta("cada: só com renova dias ou meses.")
    try:
        nova = calc.renovacao(renova, a["cada"] if a.get("cada") is not None else b.get("cada") if renova == b.get("renova") else None)
    except ValueError as e:
        raise definitions.ErroFerramenta(f"cada: {str(e)[0].lower()}{str(e)[1:]}") from None
    b.pop("cada", None)
    b.update(nova)
    if "validade" in a:
        if values._texto(a.get("validade")):
            b["validade"] = values._data(a.get("validade"), hoje, "validade", padrao=False).isoformat()
        else:
            b.pop("validade", None)
    if "observacao" in a:
        if values._texto(a.get("observacao"), 80):
            b["obs"] = values._texto(a.get("observacao"), 80)
        else:
            b.pop("obs", None)
    if "descricao" in a:
        if values._texto(a.get("descricao"), 200):
            b["descricao"] = values._texto(a.get("descricao"), 200)
        else:
            b.pop("descricao", None)
    if "site" in a:
        site = str(a.get("site") or "").strip()
        if not site:
            b.pop("url", None)
        elif benefit_reading.SITE_RE.fullmatch(site) and len(site) <= 300:
            b["url"] = site
        else:
            raise definitions.ErroFerramenta("site: o endereço do site, começando com https://")


def _texto_beneficio(b):
    if b["tipo"] == "vantagem":
        quanto = "vantagem"
    elif b["tipo"] == "saldo":
        quanto = ("US$ " + calc.fmt_num(b["total"], 2)) if b.get("moeda") == "USD" else values._brl(b["total"])
    else:
        quanto = calc.fmt_num(b["total"], 0) + (" uso" if b["total"] == 1 else " usos")
    renova = f", renova {calc.renova_txt(b)}" if calc.renova_txt(b) else ""
    cart = calc.nome_cartoes(b.get("cartoes"))
    gar = calc.garantia_meses(b) if str(b.get("origem") or "").startswith("conta:") else 0
    if gar:
        quanto += f", até {gar} {'mês' if gar == 1 else 'meses'} a mais que a do fabricante"
    return (f"{b['nome']}: {quanto}{renova}{', no ' + cart if cart else ''}{', vale até ' + values._dm(b['validade']) if b.get('validade') else ''}"
            + (f". O que é: {b['descricao'].rstrip('.')}" if b.get("descricao") else ""))


def _novo_beneficio(d, a, hoje):
    nome = values._texto(a.get("nome"), 60)
    if not nome:
        raise definitions.ErroFerramenta("Falta o nome do benefício.")
    if a.get("tipo") not in ("saldo", "contagem", "vantagem"):
        raise definitions.ErroFerramenta("tipo: saldo (um valor para gastar), contagem (uma quantidade de usos) ou vantagem.")
    if not values._texto(a.get("descricao"), 200):
        raise definitions.ErroFerramenta("Falta a descricao: o que é, para que serve e como usar, pelo que a pessoa mandou e pelo que você sabe.")
    bs = d.setdefault("beneficios", [])
    if len(bs) >= MAX_BENEFICIOS:
        raise definitions.ErroFerramenta(f"Já há {MAX_BENEFICIOS} benefícios cadastrados.")
    if any(isinstance(x, dict) and x.get("tipo") != "milhas" and values._norm(x.get("nome")) == values._norm(nome) for x in bs):
        raise definitions.ErroFerramenta(f"Já há um benefício «{nome}». Para mudar, use gerencia_editar_beneficio.")
    b = {"id": "bn-" + shared_data.uid(), "nome": nome, "origem": _origem_beneficio(d, a.get("origem")), "tipo": a["tipo"],
         "renova": "nunca", "desde": hoje.isoformat(), "usos": []}
    _campos_beneficio(b, a, hoje, d)
    bs.append(b)
    return f"Benefício cadastrado em Mais › Benefícios: {_texto_beneficio(b)}."


def _editar_beneficio(d, a, hoje):
    b = _beneficio(d, a.get("beneficio"))
    if a.get("apagar") is True:
        d["beneficios"] = [x for x in d.get("beneficios", []) if x is not b]
        return f"Benefício apagado: {b.get('nome')}."
    if b.get("tipo") == "milhas":
        raise definitions.ErroFerramenta(f"{b.get('nome')} é um programa de milhas: o saldo muda pelo gerencia_atualizar_milhas.")
    if not any(k in a for k in ("nome", "total", "moeda", "renova", "cada", "validade", "observacao", "descricao", "site", "cartoes", "garantia_meses")):
        raise definitions.ErroFerramenta("Nada a mudar: mande nome, total, moeda, renova, validade, observacao, descricao, site, cartoes ou garantia_meses (ou apagar true).")
    if "nome" in a:
        nome = values._texto(a.get("nome"), 60)
        if not nome:
            raise definitions.ErroFerramenta("O nome não pode ficar vazio.")
        b["nome"] = nome
    b.setdefault("tipo", "contagem")
    _campos_beneficio(b, a, hoje, d)
    return f"Benefício mudado: {_texto_beneficio(b)}."


def texto_arquivo_lido(o_que, r):
    """O que a IA daqui leu do arquivo, em texto, para a IA do CorrerIA propor a mudança (nada foi gravado)."""
    if o_que == "beneficios":
        out = []
        for b in (r.get("beneficios") or [])[:12]:
            if b.get("tipo") == "vantagem":
                quanto = "vantagem"
            elif b.get("tipo") == "saldo":
                quanto = ("US$ " + calc.fmt_num(b.get("total") or 0, 2)) if b.get("moeda") == "USD" else values._brl(b.get("total") or 0)
            else:
                quanto = calc.fmt_num(b.get("total") or 0, 0) + " (contagem)"
            renova = f", renova {calc.renova_txt(b)}" if calc.renova_txt(b) else ""
            out.append(f"- {b.get('nome')}: {quanto}{renova} [tipo {b.get('tipo')}]" + (f"; o que é: {b['descricao']}" if b.get("descricao") else "")
                       + (f"; site: {b['url']}" if b.get("url") else "")
                       # De onde vem (a conta ou o fixo), com o código para a origem do gerencia_novo_beneficio
                       + (f"; origem: {b['origem']} ({b.get('de') or ''})" if b.get("origem") else ""))
        if not out:
            return "A IA não achou benefícios no arquivo."
        return ("Benefícios lidos do arquivo (nada foi cadastrado; para cadastrar, gerencia_novo_beneficio, um para cada, com o que é "
                "em descricao e, quando houver, a origem):\n" + "\n".join(out))
    lanc, invs = r.get("lancamentos") or [], r.get("investimentos") or []
    out = [f"- {x.get('descricao') or 'Sem descrição'}: {values._brl(float(x.get('valor') or 0))} ({'recebimento' if x.get('tipo') == 'receita' else 'gasto'}"
           + (f", {values._dm(x['data'])}" if x.get("data") else "") + (f", parcela {x['parcela_atual']}/{x['parcelas_total']}" if x.get("parcelas_total") else "") + ")"
           for x in lanc[:20]]
    out += [f"- investimento {x.get('nome') or ''}: {values._brl(float(x.get('valor') or x.get('aporte') or 0))}" for x in invs[:5]]
    if len(lanc) > 20:
        out.append(f"- e mais {len(lanc) - 20}")
    if not out:
        return ("Não há gastos, recebimentos nem investimentos no arquivo. Se for um saldo, um crédito, um vale ou um benefício, leia de novo "
                "com o_que beneficios ou cadastre com gerencia_novo_beneficio pelo que a pessoa disse.")
    return "Lido do arquivo (nada foi lançado; para lançar, gerencia_lancar):\n" + "\n".join(out)


def _novo_programa_milhas(d, a, hoje):
    """O salvarMilhas da tela, num programa novo: o nome, de quem é, o saldo de hoje, o nível e o que vence."""
    nome = values._texto(a.get("nome"), 40)
    if not nome:
        raise definitions.ErroFerramenta("Diga o programa.")
    saldo = calc.num(a.get("saldo"), -1)
    if isinstance(a.get("saldo"), bool) or saldo < 0:
        raise definitions.ErroFerramenta("saldo: as milhas de hoje, 0 ou mais.")
    pessoa = values._texto(a.get("pessoa"), 40)
    bs = d.setdefault("beneficios", [])
    if len(bs) >= MAX_BENEFICIOS:
        raise definitions.ErroFerramenta(f"Já há {MAX_BENEFICIOS} benefícios cadastrados.")
    if any(isinstance(x, dict) and x.get("tipo") == "milhas" and values._norm(x.get("nome")) == values._norm(nome) and values._norm(x.get("pessoa")) == values._norm(pessoa) for x in bs):
        raise definitions.ErroFerramenta(f"Já há o programa «{nome}»{' de ' + pessoa if pessoa else ''}. Para o saldo, use gerencia_atualizar_milhas.")
    b = {"id": "bn-" + shared_data.uid(), "tipo": "milhas", "nome": nome, "origem": "", "saldo": int(round(saldo)), "saldo_em": hoje.isoformat(), "usos": []}
    if pessoa:
        b["pessoa"] = pessoa
    if values._texto(a.get("nivel"), 40):
        b["nivel"] = values._texto(a.get("nivel"), 40)
    if values._texto(a.get("observacao"), 80):
        b["obs"] = values._texto(a.get("observacao"), 80)
    lotes = []
    for l in a.get("vencem") if isinstance(a.get("vencem"), list) else []:
        q = calc.num((l or {}).get("quantidade"), 0) if isinstance(l, dict) else 0
        if not q > 0:
            raise definitions.ErroFerramenta("vencem: cada um com quantidade (maior que zero) e data.")
        lotes.append({"qtd": int(round(q)), "data": values._data(l.get("data"), hoje, "data", padrao=False).isoformat()})
    if lotes:
        b["vencem"] = sorted(lotes, key=lambda x: x["data"])[:6]
    bs.append(b)
    return (f"Programa de milhas cadastrado: {nome}{' · ' + pessoa if pessoa else ''}, {calc.fmt_num(b['saldo'], 0)} milhas"
            + (f"; {len(b.get('vencem', []))} lote(s) com data para vencer" if lotes else "") + ".")


def _atualizar_milhas(d, a, hoje):
    b = _beneficio(d, a.get("beneficio"))
    if b.get("tipo") != "milhas":
        raise definitions.ErroFerramenta(f"{b.get('nome')} não é um programa de milhas.")
    saldo = calc.num(a.get("saldo"), -1)
    if saldo < 0:
        raise definitions.ErroFerramenta("saldo: as milhas de hoje, 0 ou mais.")
    antes = calc.milhas_de(b, hoje)["saldo"]
    # o saldo dito já tem os resgates de hoje: eles não descontam de novo (o milhas_de tira os de saldo_em em diante)
    hoje_ja = sum(calc.num(u.get("qtd")) for u in b.get("usos") or [] if isinstance(u, dict) and (calc.parse_data(u.get("data")) or date.min) >= hoje)
    b.update(saldo=int(round(saldo + hoje_ja)), saldo_em=hoje.isoformat())
    return f"Saldo de {b.get('nome')}{' · ' + b['pessoa'] if b.get('pessoa') else ''}: {calc.fmt_num(saldo, 0)} milhas (antes, {calc.fmt_num(antes, 0)})."


def texto_beneficios(d, hoje):
    """A ferramenta beneficios: o mesmo texto do resumo."""
    L = chat.beneficios_linhas(d, hoje)
    return "\n".join(L).strip() if L else "Nenhum benefício em Mais › Benefícios."
