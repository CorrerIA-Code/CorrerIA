"""Os cadastros que a IA lê e muda: bancos, cartões, categorias, metas e assinaturas."""

import re
from services import assinaturas
from integrations import brasilapi
from services import calc
from services import gratis
from integrations import integracao
from services import promocoes
from assistant import definitions
from assistant import values
from assistant import benefits
from assistant import email_bills


def _cadastros(d):
    contas = []
    # A cor do banco em cada conta, a da categoria e a do banco, para quem escolhe por aqui (o InventarIA pelo CorrerIA) mostrar o pontinho na cor
    cor_banco = {b.get("id"): b.get("cor") for b in d.get("bancos", []) if isinstance(b, dict) and b.get("cor")}
    for k, c in calc.mapa_contas(d).items():
        it = {"id": k, "nome": calc.nome_conta(c), "banco": c.get("banco_nome", "")}
        if cor_banco.get(c.get("banco")):
            it["cor"] = cor_banco[c.get("banco")]
        if c.get("pessoa"):
            it["pessoa"] = c["pessoa"]
        it["cartao_de_debito"] = c.get("debito") is not False
        if c.get("cartao"):
            it["cartao_de_credito"] = {"fecha_dia": c.get("fechamento"), "vence_dia": c.get("vencimento")}
            if calc.num(c.get("limite"), 0) > 0:
                it["cartao_de_credito"]["limite"] = round(calc.num(c.get("limite")), 2)
            adic = [{"pessoa": a.get("pessoa"), **({"limite": "o mesmo do cartão principal"} if a.get("mesmo_limite") is True else
                                                   {"limite": round(calc.num(a.get("limite")), 2)} if calc.num(a.get("limite"), 0) > 0 else {})}
                    for a in (c.get("adicionais") or []) if isinstance(a, dict) and a.get("pessoa")]
            if adic:
                it["cartao_de_credito"]["adicionais"] = adic
        if c.get("debito_global"):
            it["cartao_de_debito_global"] = {"moeda": c["debito_global"], "adicional": c.get("debito_global_adicional") is True}
            if c.get("debito_global_adicional") is True and c.get("debito_global_para"):
                it["cartao_de_debito_global"]["adicional_para"] = str(c["debito_global_para"])
        if c.get("credito_global"):
            it["cartao_de_credito_global"] = {"moeda": c["credito_global"], "adicional": c.get("credito_global_adicional") is True}
            if c.get("credito_global_adicional") is True and c.get("credito_global_para"):
                it["cartao_de_credito_global"]["adicional_para"] = str(c["credito_global_para"])
        contas.append(it)
    fixos = []
    for r in d.get("recorrencias", []):
        it = {"id": r.get("id"), "descricao": r.get("descricao", ""), "tipo": r.get("tipo", "despesa"), "valor": round(calc.num(r.get("valor")), 2),
              "dia": r.get("dia"), "repete": {1: "mensal", 12: "anual"}.get(calc.meses_fixo(r), "meses"), "desde": r.get("inicio")}
        if it["repete"] == "meses":
            it["cada"] = calc.meses_fixo(r)
        if calc.fds_de(r):
            it["fim_de_semana"] = {"seg": "seguinte", "sex": "anterior"}[calc.fds_de(r)]
        if r.get("fim"):
            it["ate"] = r["fim"]
        if r.get("gratis") and gratis.acaba(r):
            it["teste_gratis_ate"] = gratis.acaba(r).isoformat()
        if r.get("categoria"):
            it["categoria"] = values._nome_cat(d, r["categoria"])
        fixos.append(it)
    terceiros = sorted({i.get("terceiro") for i in d.get("investimentos", []) if i.get("titular") == "terceiros" and i.get("terceiro")})
    return values._json({"contas": contas, "categorias": [{"id": c.get("id"), "nome": c.get("nome", ""), "tipo": c.get("tipo", "despesa"), **({"cor": c["cor"]} if c.get("cor") else {}),
                                                  **({"limite": calc.limite_cat(c)} if calc.limite_cat(c) else {})}
                                                 for c in d.get("categorias", [])],
                  "bancos": [{"id": b.get("id"), "nome": b.get("nome", ""), **({"codigo": b["codigo"]} if b.get("codigo") else {}),
                              **({"cor": b["cor"]} if b.get("cor") else {})} for b in d.get("bancos", [])], "fixos": fixos,
                  "pessoas_terceiros": terceiros, "tipos_investimento": {k: v[0] for k, v in definitions.TIPOS_INV.items()}, "rendimentos": definitions.INDEXADORES})


MAX_METAS = 100
SEM_COMO = {"origem": "a conta ou o fixo de onde vem saiu", "cartao": "a conta não tem esse cartão", "faturas": "ainda sem gastos nos últimos 3 meses"}


def _metas(d, hoje):
    """As oportunidades de Mais › Benefícios (as cadastradas, o próximo nível das contas e o das milhas) com o
    andamento de cada uma: o calc.progresso_meta, o mesmo da tela. {metas: [{id, ganha, tipo, pede, tem, falta, pct, ja,
    periodo?, plano?, programa?, sem_como_saber?}]}; o gasto e o plano por ano (ou a cada 3 meses) viram por mês, como na tela."""
    ms = [m for m in d.get("metas", []) if isinstance(m, dict)] + calc.metas_conta(d) + calc.metas_milhas(d, hoje)
    mil = {b.get("id"): b for b in d.get("beneficios", []) if isinstance(b, dict) and b.get("id")}
    out = []
    for m in ms[:60]:
        pr = calc.progresso_meta(m, d, hoje)
        it = {"id": m.get("id"), "ganha": str(m.get("ganha") or ""), "tipo": m.get("tipo"), "pede": pr["pede"], "tem": pr["tem"], "falta": pr["falta"],
              "pct": pr["pct"], "ja": pr["ja"]}
        if m.get("tipo") == "milhas":
            it["programa"] = str(mil.get(m.get("milhas"), {}).get("nome") or "")
        elif m.get("tipo") in ("gasto", "plano"):
            it["por"] = "mês"
        if m.get("plano"):
            it["plano"] = m["plano"]
        if pr["sem"]:
            it["sem_como_saber"] = SEM_COMO.get(pr["sem"], pr["sem"])
        out.append(it)
    return values._json({"metas": out})


_COR = re.compile(r"^#[0-9a-fA-F]{6}$")


def _gastos_mes(d, a, hoje):
    """Os gastos de um mês por categoria, como o gráfico Por categoria do Caixa (o caixaCategorias do cash-categories.js): as
    ocorrências da competência (o calc.gastos_comp, igual ao lancamentosCompetencia: a compra no cartão pela data dela,
    os fixos que faltam lançar e os descontos dos recebimentos), só as despesas e sem os ajustes de saldo. A categoria que
    não existe mais conta como Sem categoria. {mes, total, categorias: [{nome, cor, valor, limite?}]}: da maior para a menor, até 12
    (o total é o do mês todo); cor é a da categoria (#RRGGBB, o corOk), ou "" sem categoria. O Limite por mês de cada
    uma e, com O mês fecha noutro dia, o mês do caixa, como na tela (era o do calendário)."""
    ym = str(a.get("mes") or "").strip() or calc.comp_ym(d, hoje)
    if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", ym):
        raise definitions.ErroFerramenta("mes: um mês, AAAA-MM.")
    cats = {c.get("id"): c for c in d.get("categorias", []) if isinstance(c, dict) and c.get("id")}
    soma = {}
    for k, v in calc.gastos_comp(d, ym).items():
        k = k if k in cats else ""
        soma[k] = soma.get(k, 0.0) + v
    out = []
    for k, v in sorted(soma.items(), key=lambda kv: -kv[1])[:12]:
        c = cats.get(k) or {}
        cor = str(c.get("cor") or "")
        out.append({"nome": str(c.get("nome") or "").strip() or "Sem categoria", "cor": cor if _COR.match(cor) else "", "valor": round(v, 2),
                    **({"limite": calc.limite_cat(c)} if calc.limite_cat(c) else {})})
    return values._json({"mes": ym, "total": round(sum(soma.values()), 2), "categorias": out})


def _e_assinatura(d, r):
    """O fixo é uma assinatura? A da categoria Assinaturas (c-assinaturas, a que o app usa ao cadastrar uma promoção como
    fixo) ou o nome que o app reconhece: o catálogo das dicas (assinaturas.CATALOGO) e o das promoções (promocoes.CATALOGO,
    o promocoes.de_quem_paga)."""
    cat = next((c for c in d.get("categorias", []) if isinstance(c, dict) and c.get("id") == r.get("categoria")), None)
    if r.get("categoria") == "c-assinaturas" or (cat and values._norm(cat.get("nome")) == "assinaturas"):
        return True
    if assinaturas.identificar(r.get("descricao")):
        return True
    n = assinaturas.normal(r.get("descricao"))
    return bool(n) and any(re.search(c["padrao"], n) for c in promocoes.CATALOGO)


def assinaturas_de_agora(d, hoje):
    """Os fixos de despesa que são assinaturas e valem agora (começou e não acabou, como o promocoes.de_quem_paga; sem os aportes)."""
    ym = hoje.isoformat()[:7]
    return [r for r in d.get("recorrencias", []) if isinstance(r, dict) and r.get("tipo") != "receita" and not r.get("aporte")
            and calc.ativa_em(dict(r, freq="mensal"), ym) and _e_assinatura(d, r)]


_VALOR_NO_NOME = re.compile(r"(?:R\$|US\$|€)\s*\d[\d.,]*|\b\d[\d.]*,\d{2}\b")


def nomes_assinaturas(d, hoje):
    """Só os nomes das assinaturas de agora, para o OdisseIA saber quais streamings a casa paga (/api/integracao/assinaturas).
    Nunca o valor (nem o que a pessoa escreveu no nome), a data, a conta, o cartão ou quem paga."""
    nomes = {}
    for r in assinaturas_de_agora(d, hoje):
        n = re.sub(r"\s+", " ", _VALOR_NO_NOME.sub(" ", str(r.get("descricao") or ""))).strip(" -·,;:()")[:80]
        if n:
            nomes.setdefault(values._norm(n), n)
    return [nomes[k] for k in sorted(nomes)]


def texto_assinaturas(d, hoje, planos=None):
    """As assinaturas nos fixos de despesa que valem agora (começou e não acabou, como o promocoes.de_quem_paga;
    sem os aportes), em JSON: {total_mes, assinaturas: [{nome, valor_mes, dia?, plano?}]}, da mais cara para a mais barata.
    valor_mes: o calc.mensal_recorrencia (a anual dividida por 12); dia: o da cobrança, só nas de todo mês; plano: o que as dicas
    acharam na página oficial (planos: {id do fixo: plano}, do dicas_estado do savings_tips.py)."""
    planos = planos or {}
    out = []
    for r in assinaturas_de_agora(d, hoje):
        it = {"nome": str(r.get("descricao") or "").strip() or "Assinatura", "valor_mes": round(calc.mensal_recorrencia(r), 2)}
        dia = int(calc.num(r.get("dia")))
        if calc.meses_fixo(r) == 1 and 1 <= dia <= 31:
            it["dia"] = dia
        if planos.get(r.get("id")):
            it["plano"] = str(planos[r["id"]])
        out.append(it)
    out.sort(key=lambda x: (-x["valor_mes"], values._norm(x["nome"])))
    return values._json({"total_mes": round(sum(x["valor_mes"] for x in out), 2), "assinaturas": out})


def _meta(d, v):
    v = str(v or "").strip()
    ms = [m for m in d.get("metas", []) if isinstance(m, dict)]
    m = next((x for x in ms if x.get("id") == v), None)
    if not m:
        achadas = [x for x in ms if values._norm(v) and values._norm(x.get("ganha")) == values._norm(v)] or [x for x in ms if values._norm(v) and values._norm(v) in values._norm(x.get("ganha"))]
        m = achadas[0] if len(achadas) == 1 else None
    if not m:
        nomes = ", ".join(f"{x.get('ganha')} ({x.get('id')})" for x in ms) or "nenhuma cadastrada"
        raise definitions.ErroFerramenta(f"Oportunidade não encontrada: {v}. As de Mais › Benefícios: {nomes}.")
    return m


def _cartoes(a, conta):
    """Os cartões de uma oportunidade (o débito e o crédito da conta); Vazio ou sem mandar, nenhum (no gasto,
    todo gasto da conta), como a tela de início."""
    tem = calc.cartoes_da_conta(conta)
    q = a.get("cartoes")
    if q is None:
        return []
    if not isinstance(q, list) or any(x not in calc.CARTOES_META for x in q):
        raise definitions.ErroFerramenta("cartoes: uma lista com debito, credito, os dois ou vazia (nenhum).")
    fora = [x for x in q if x not in tem]
    if fora:
        raise definitions.ErroFerramenta(f"Essa conta não tem {'cartão de crédito' if 'credito' in fora else 'débito'}.")
    return [x for x in calc.CARTOES_META if x in q]


def _periodo(a, m):
    """O período de um gasto ou de um plano, conferido: por mês, por ano ou (o Outro) de tantos meses, com o cada."""
    p = a.get("periodo") or m.get("periodo") or "mes"
    if p not in ("mes", "ano", "meses"):
        raise definitions.ErroFerramenta("periodo: mes, ano ou meses (com o cada).")
    if a.get("cada") is not None and p != "meses":
        raise definitions.ErroFerramenta("cada: só com periodo meses.")
    try:
        novo = calc.periodo_meta(p, a["cada"] if a.get("cada") is not None else m.get("cada"))
    except ValueError:
        raise definitions.ErroFerramenta("cada: de 2 a 120 meses.") from None
    m.pop("cada", None)
    m.update(novo)


def _texto_meta(m):
    cart = calc.nome_cartoes(m.get("cartoes")) if m["tipo"] == "investido" else ""
    quanto = values._brl(m["valor"]) + {"investido": " investidos" + (f" ({cart})" if cart else ""), "gasto": " gastos " + calc.no_cartoes(m.get("cartoes")), "plano": " no plano" + (f" {m['plano']}" if m.get("plano") else "")}[m["tipo"]]
    por = f" {calc.por_tempo(calc.cada_meses(calc.meses_meta(m)))}" if m.get("periodo") else ""
    return f"{m['ganha']}: com {quanto}{por}"


def _nova_meta(d, a, hoje):
    """O salvarMeta do goals.js: o que se ganha chegando a um valor (investido na conta, gasto na conta, o plano acima do fixo)."""
    tipo = a.get("tipo")
    if tipo not in ("investido", "gasto", "plano"):
        raise definitions.ErroFerramenta("tipo: investido, gasto ou plano.")
    ganha = values._texto(a.get("ganha"), 60)
    if not ganha:
        raise definitions.ErroFerramenta("Diga o que ganha.")
    valor = values._valor(a.get("valor"))
    origem = benefits._origem_beneficio(d, a.get("origem"))
    quer = "fixo:" if tipo == "plano" else "conta:"
    if not origem.startswith(quer):
        raise definitions.ErroFerramenta("origem: o nome de um fixo cadastrado (a assinatura)." if tipo == "plano" else "origem: o nome de um banco cadastrado em Bancos.")
    # O investido vale em toda conta; o gasto, nos cartões que a conta tem
    cartoes = _cartoes(a, calc.mapa_contas(d).get(origem[6:])) if tipo != "plano" else []
    ms = d.setdefault("metas", [])
    if len(ms) >= MAX_METAS:
        raise definitions.ErroFerramenta(f"Já há {MAX_METAS} oportunidades cadastradas.")
    m = {"id": "mt-" + integracao.uid(), "tipo": tipo, "origem": origem, "valor": valor, "ganha": ganha}
    if tipo == "gasto" or cartoes:
        m["cartoes"] = cartoes
    if tipo != "investido":
        _periodo(a, m)
    if tipo == "plano" and values._texto(a.get("plano"), 40):
        m["plano"] = values._texto(a.get("plano"), 40)
    ms.append(m)
    return f"Oportunidade cadastrada em Mais › Benefícios: {_texto_meta(m)}."


def _editar_meta(d, a, hoje):
    m = _meta(d, a.get("meta"))
    if a.get("apagar") is True:
        d["metas"] = [x for x in d.get("metas", []) if x is not m]
        return f"Oportunidade apagada: {m.get('ganha')}."
    if not any(k in a for k in ("valor", "ganha", "periodo", "cada", "cartoes")):
        raise definitions.ErroFerramenta("Nada a mudar: mande valor, ganha, periodo ou cartoes (ou apagar true).")
    if "cartoes" in a:
        if m.get("tipo") not in ("gasto", "investido"):
            raise definitions.ErroFerramenta("Os cartões são só de uma oportunidade do tipo gasto ou investido.")
        o = str(m.get("origem") or "")
        q = _cartoes(a, calc.mapa_contas(d).get(o[6:]) if o.startswith("conta:") else None)
        if q or m.get("tipo") == "gasto":
            m["cartoes"] = q
        else:  # o investido sem cartão não guarda a lista, como a tela
            m.pop("cartoes", None)
    if "valor" in a:
        m["valor"] = values._valor(a.get("valor"))
    if "ganha" in a:
        ganha = values._texto(a.get("ganha"), 60)
        if not ganha:
            raise definitions.ErroFerramenta("O que ganha não pode ficar vazio.")
        m["ganha"] = ganha
    if "periodo" in a or "cada" in a:
        if m.get("tipo") == "investido":
            raise definitions.ErroFerramenta("Uma oportunidade do tipo investido não tem período.")
        _periodo(a, m)
    return f"Oportunidade mudada: {_texto_meta(m)}."


CORES_CATEGORIA = ["#FF5A4F", "#FF8A65", "#FFA23E", "#F2C14E", "#8BD45F", "#4ED3A6", "#3CCBDA", "#62B5FF", "#8F9BFF", "#B99BFF", "#FF77A9"]


def _nova_categoria(d, a, hoje):
    tipo = a.get("tipo")
    if tipo not in ("despesa", "receita"):
        raise definitions.ErroFerramenta("tipo: despesa (gasto) ou receita (recebimento).")
    nome = values._texto(a.get("nome"), 40)
    if not nome:
        raise definitions.ErroFerramenta("Falta o nome da categoria.")
    cats = d.setdefault("categorias", [])
    igual = next((c for c in cats if values._norm(c.get("nome")) == values._norm(nome) and c.get("tipo", "despesa") == tipo), None)
    if igual:
        raise definitions.ErroFerramenta(f"Já existe a categoria {igual.get('nome')} ({igual.get('id')}).")
    usadas = [str(c.get("cor") or "").upper() for c in cats]
    cor = min(CORES_CATEGORIA, key=lambda x: (usadas.count(x.upper()), CORES_CATEGORIA.index(x)))
    c = {"id": "c-" + integracao.uid(), "nome": nome, "tipo": tipo, "cor": cor}
    if a.get("limite") is not None:
        _por_limite(c, a["limite"])
    cats.append(c)
    return (f"Categoria criada: {nome} ({'gasto' if tipo == 'despesa' else 'recebimento'}"
            + (f", limite de {values._brl(c['limite'])} por mês" if c.get("limite") else "") + f"). id: {c['id']}")


def _por_limite(c, v):
    """O Limite por mês na categoria (0 tira)."""
    if c.get("tipo", "despesa") != "despesa":
        raise definitions.ErroFerramenta("O limite vale só para as categorias de gasto.")
    c["limite"] = values._valor(v, "limite", zero=True)
    if not c["limite"]:
        del c["limite"]


def _cor(v):
    c = next((h for n, h, _ in calc.CORES_APP if values._norm(n) == values._norm(v)), None)
    if not c:
        raise definitions.ErroFerramenta("cor: " + ", ".join(c[0] for c in calc.CORES_APP) + ".")
    return c


def _editar_categoria(d, a, hoje):
    """O nome, a cor ou apagar uma categoria (Mais › Categorias): apagada, os lançamentos e os fixos dela ficam sem."""
    cats = d.setdefault("categorias", [])
    v, n = str(a.get("categoria") or "").strip(), values._norm(a.get("categoria"))
    tipo = a.get("tipo") if a.get("tipo") in ("despesa", "receita") else None
    achadas = [c for c in cats if c.get("id") == v] or [c for c in cats if values._norm(c.get("nome")) == n and (not tipo or c.get("tipo", "despesa") == tipo)]
    if not achadas:
        raise definitions.ErroFerramenta(f"Categoria não encontrada: {v or '(vazio)'}. Veja as de agora em gerencia_cadastros.")
    if len(achadas) > 1:
        raise definitions.ErroFerramenta(f"Há duas categorias {achadas[0].get('nome')}: diga o tipo (despesa ou receita).")
    c = achadas[0]
    if c.get("id") == calc.SALARIO and (a.get("apagar") is True or (a.get("nome") is not None and values._texto(a.get("nome"), 40) != "Salário")):
        raise definitions.ErroFerramenta("O Salário é uma categoria fixa: dá para mudar só a cor.")
    if a.get("apagar") is True:
        usam = 0
        for l in d.get("lancamentos", []) + d.get("recorrencias", []):
            if l.get("categoria") == c.get("id"):
                l["categoria"] = ""
                usam += 1
        cats.remove(c)
        return f"Categoria apagada: {c.get('nome')}." + (f" {usam} {'lançamento ficou' if usam == 1 else 'lançamentos ficaram'} sem categoria." if usam else "")
    mudou = []
    if a.get("nome") is not None:
        nome = values._texto(a.get("nome"), 40)
        if not nome:
            raise definitions.ErroFerramenta("O nome novo está vazio.")
        if any(x is not c and values._norm(x.get("nome")) == values._norm(nome) and x.get("tipo", "despesa") == c.get("tipo", "despesa") for x in cats):
            raise definitions.ErroFerramenta(f"Já existe a categoria {nome}.")
        mudou.append(f"{c.get('nome')} → {nome}")
        c["nome"] = nome
    if a.get("cor") is not None:
        c["cor"] = _cor(a["cor"])
        mudou.append("cor " + next(n for n, h, _ in calc.CORES_APP if h == c["cor"]))
    if a.get("limite") is not None:
        _por_limite(c, a["limite"])
        mudou.append(f"limite de {values._brl(c['limite'])} por mês" if c.get("limite") else "sem limite")
    if a.get("indicador") is not None:
        if a["indicador"] not in definitions._INDICADOR["enum"]:
            raise definitions.ErroFerramenta("indicador: " + ", ".join(definitions._INDICADOR["enum"]) + ".")
        if c.get("tipo", "despesa") != "despesa":
            raise definitions.ErroFerramenta("O «No CorrerIA» vale só para as categorias de gasto.")
        if a["indicador"] == "automatico":
            c.pop("indicador", None)
        else:
            c["indicador"] = a["indicador"]
        mudou.append("no CorrerIA: " + {"automatico": "pelo nome", "mercado": "mercado", "farmacia": "farmácia",
                                         "combustivel": "combustível", "nenhum": "nenhum"}[a["indicador"]])
    if not mudou:
        raise definitions.ErroFerramenta("Diga o que muda: nome, cor, limite, indicador ou apagar.")
    return f"Categoria mudada ({c.get('nome')}): " + ", ".join(mudou) + "."


DA_CONTA_1105 = ("adicionais", "debito_global", "credito_global", "debito_global_adicional_para", "credito_global_adicional_para")
MOEDAS_GLOBAL = {"USD": "dólar", "EUR": "euro", "GBP": "libra"}


def _cartoes_da_conta(c, a):
    """Os cartões adicionais e o cartão global de uma conta, como o salvarBanco do bank-form.js."""
    mudou = []
    if a.get("adicionais") is not None:
        if not isinstance(a["adicionais"], list):
            raise definitions.ErroFerramenta("adicionais: uma lista de {pessoa, limite ou mesmo_limite}; vazia tira todos.")
        if a["adicionais"] and not c.get("cartao"):
            raise definitions.ErroFerramenta("Essa conta não tem cartão de crédito: mande cartao_de_credito true junto.")
        antes = {values._norm(x.get("pessoa")): x.get("id") for x in c.get("adicionais") or [] if isinstance(x, dict)}
        novos = []
        for x in a["adicionais"][:8]:
            pessoa = values._texto((x or {}).get("pessoa"), 40) if isinstance(x, dict) else ""
            if not pessoa:
                raise definitions.ErroFerramenta("adicionais: cada um com a pessoa.")
            if any(values._norm(n["pessoa"]) == values._norm(pessoa) for n in novos):
                raise definitions.ErroFerramenta(f"adicionais: {pessoa} aparece duas vezes.")
            n = {"id": antes.get(values._norm(pessoa)) or "a-" + integracao.uid(), "pessoa": pessoa}
            if x.get("mesmo_limite") is True:
                n["mesmo_limite"] = True
            elif x.get("limite") is not None:
                n["limite"] = values._valor(x.get("limite"), "limite")
            novos.append(n)
        if novos:
            c["adicionais"] = novos
            mudou.append("adicionais: " + ", ".join(n["pessoa"] + (" com o mesmo limite" if n.get("mesmo_limite") else f" ({values._brl(n['limite'])})" if n.get("limite") else "") for n in novos))
        else:
            c.pop("adicionais", None)
            mudou.append("sem cartões adicionais")
    for g, rot in (("debito_global", "débito global"), ("credito_global", "crédito global")):
        if a.get(g) is not None:
            if a[g] == "nenhum":
                for k in (g, g + "_adicional", g + "_para"):
                    c.pop(k, None)
                mudou.append(f"sem cartão de {rot}")
            elif a[g] in MOEDAS_GLOBAL:
                c[g] = a[g]
                mudou.append(f"cartão de {rot} em {MOEDAS_GLOBAL[a[g]]}")
            else:
                raise definitions.ErroFerramenta(f"{g}: USD, EUR, GBP ou nenhum.")
        k = g + "_adicional_para"
        if a.get(k) is not None:
            para = values._texto(a.get(k), 30)
            if para and not c.get(g):
                raise definitions.ErroFerramenta(f"Essa conta não tem cartão de {rot}: mande {g} com a moeda junto.")
            if para:
                c[g + "_adicional"], c[g + "_para"] = True, para
                mudou.append(f"adicional do {rot} para {para}")
            elif c.get(g + "_adicional"):
                c.pop(g + "_adicional", None)
                c.pop(g + "_para", None)
                mudou.append(f"sem adicional do {rot}")
    return mudou


def _editar_banco(d, a, hoje):
    """O banco (nome, cor, observação) e uma conta dele (de quem é, o cartão e os dias da fatura, o limite), como Mais › Bancos."""
    b = next((x for x in d.get("bancos", []) if x.get("id") == a.get("banco")), None) or email_bills._banco_por_nome(d, a.get("banco"))
    if not b:
        raise definitions.ErroFerramenta(f"Banco não encontrado: {a.get('banco') or '(vazio)'}. Veja os de agora em gerencia_cadastros.")
    mudou = []
    if a.get("nome") is not None:
        nome = values._texto(a.get("nome"), 40)
        if not nome:
            raise definitions.ErroFerramenta("O nome novo está vazio.")
        if any(x is not b and values._norm(x.get("nome")) == values._norm(nome) for x in d.get("bancos", [])):
            raise definitions.ErroFerramenta(f"Já existe o banco {nome}.")
        mudou.append(f"nome {nome}")
        b["nome"] = nome
    if a.get("codigo") is not None:  # O código oficial
        if str(a["codigo"]).strip():
            oficial = _codigo_banco(a["codigo"])
            b.update(codigo=oficial["codigo"], ispb=oficial.get("ispb") or "")
            mudou.append(f"código {oficial['codigo']}")
        else:
            b.pop("codigo", None)
            b.pop("ispb", None)
            mudou.append("sem código")
    if a.get("cor") is not None:
        b["cor"] = _cor(a["cor"])
        mudou.append("cor " + next(n for n, h, _ in calc.CORES_APP if h == b["cor"]))
    if a.get("obs") is not None:
        b["obs"] = values._texto(a.get("obs"), 200)
        mudou.append("observação")
    da_conta = [k for k in ("pessoa", "cartao_de_credito", "fecha_dia", "vence_dia", "limite", *DA_CONTA_1105) if a.get(k) is not None]
    if da_conta or a.get("conta"):
        contas = [c for c in b.get("contas") or [] if isinstance(c, dict)]
        v = str(a.get("conta") or "").strip()
        c = next((x for x in contas if x.get("id") == v), None) or next((x for x in contas if v and values._norm(x.get("pessoa")) == values._norm(v)), None) \
            or (contas[0] if len(contas) == 1 and not v else None)
        if not c:
            raise definitions.ErroFerramenta(f"Diga a conta de {b.get('nome')}: " + "; ".join(f"{x.get('pessoa') or 'sem pessoa'} ({x.get('id')})" for x in contas) + ".")
        if not da_conta:
            raise definitions.ErroFerramenta("Diga o que muda na conta: pessoa, cartao_de_credito, fecha_dia, vence_dia, limite, adicionais ou o cartão global.")
        if a.get("pessoa") is not None:
            pessoa = values._texto(a.get("pessoa"), 40)
            if any(x is not c and values._norm(x.get("pessoa")) == values._norm(pessoa) for x in contas):
                raise definitions.ErroFerramenta(f"{b.get('nome')} já tem a conta {'de ' + pessoa if pessoa else 'sem pessoa'}.")
            c["pessoa"] = pessoa
            mudou.append(f"a conta é de {pessoa}" if pessoa else "a conta fica sem pessoa")
        if a.get("cartao_de_credito") is not None:
            c["cartao"] = a["cartao_de_credito"] is True
            mudou.append("com cartão de crédito" if c["cartao"] else "sem cartão de crédito")
        for k, campo, rot in (("fecha_dia", "fechamento", "fecha dia"), ("vence_dia", "vencimento", "vence dia")):
            if a.get(k) is not None:
                c[campo] = min(31, max(1, int(calc.num(a.get(k), 1) or 1)))
                mudou.append(f"{rot} {c[campo]}")
        if a.get("limite") is not None:
            c["limite"] = values._valor(a.get("limite"), "limite")
            mudou.append(f"limite {values._brl(c['limite'])}")
        if any(a.get(k) is not None for k in ("fecha_dia", "vence_dia", "limite")) and not c.get("cartao"):
            raise definitions.ErroFerramenta("Essa conta não tem cartão de crédito: mande cartao_de_credito true junto.")
        mudou += _cartoes_da_conta(c, a)
    if not mudou:
        raise definitions.ErroFerramenta("Diga o que muda: nome, cor, obs ou, na conta, pessoa, cartao_de_credito, fecha_dia, vence_dia ou limite.")
    return f"{b.get('nome')}: " + ", ".join(mudou) + "."


def _codigo_banco(v):
    """O banco da lista oficial pelo código ou pelo ISPB de um argumento; erro se não há."""
    b = brasilapi.por_codigo(v)
    if not b:
        raise definitions.ErroFerramenta(f"Código de banco desconhecido: {v}. Procure em gerencia_bancos_do_brasil.")
    return b


def _bancos_do_brasil(d, a, hoje):
    """A lista oficial dos bancos, pelo nome, pelo código ou pelo ISPB."""
    achados = brasilapi.procurar(a.get("busca"))
    if not achados:
        return f"Nenhum banco na lista oficial com «{values._texto(a.get('busca'), 60)}»."
    return "\n".join(brasilapi.linha(b, d.get("bancos")) for b in achados)


def _novo_banco(d, a, hoje):
    nome = values._texto(a.get("banco"), 40)
    if not nome:
        raise definitions.ErroFerramenta("Falta o nome do banco.")
    pessoa = values._texto(a.get("pessoa"), 40)
    cartao = a.get("cartao_de_credito") is True
    dia = lambda v, p: min(31, max(1, int(calc.num(v, p) or p)))  # noqa: E731
    if cartao and (a.get("fecha_dia") is None or a.get("vence_dia") is None):
        raise definitions.ErroFerramenta("Com cartão de crédito, diga fecha_dia e vence_dia (os dias da fatura).")
    conta = {"id": "k-" + integracao.uid(), "pessoa": pessoa, "cartao": cartao, "fechamento": dia(a.get("fecha_dia"), 1), "vencimento": dia(a.get("vence_dia"), 10)}
    if a.get("cartao_de_debito") is False:
        conta["debito"] = False
    if cartao and a.get("limite") is not None:
        conta["limite"] = values._valor(a.get("limite"), "limite")
    bancos = d.setdefault("bancos", [])
    b = next((x for x in bancos if values._norm(x.get("nome")) == values._norm(nome)), None)
    if b:
        if any(values._norm(c.get("pessoa")) == values._norm(pessoa) for c in b.get("contas") or []):
            raise definitions.ErroFerramenta(f"{b.get('nome')} já tem a conta {'de ' + pessoa if pessoa else 'sem pessoa'}. Para mudar o cartão, use a tela (Mais › Bancos).")
        b.setdefault("contas", []).append(conta)
        txt = f"Conta acrescentada em {b.get('nome')}"
    else:
        usadas = [str(x.get("cor") or "").upper() for x in bancos]
        cor = min(definitions.CORES_BANCO, key=lambda x: (usadas.count(x.upper()), definitions.CORES_BANCO.index(x)))
        novo = {"id": "b-" + integracao.uid(), "nome": nome, "cor": cor, "obs": "", "contas": [conta]}
        oficial = _codigo_banco(a.get("codigo")) if a.get("codigo") else brasilapi.por_nome(nome)
        if oficial:  # O código oficial, para reconhecer o banco num extrato ou num PIX
            novo.update(codigo=oficial["codigo"], ispb=oficial.get("ispb") or "")
        bancos.append(novo)
        txt = f"Banco cadastrado: {nome}" + (f" (código {oficial['codigo']})" if oficial else "")
    return (txt + (f", de {pessoa}" if pessoa else "") + (f", com cartão de crédito (fecha dia {conta['fechamento']}, vence dia {conta['vencimento']})" if cartao else "")
            + f". id da conta: {conta['id']}")
