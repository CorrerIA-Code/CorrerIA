"""Lançamentos: listar, lançar, editar, dividir, marcar como pago e os reembolsos."""

from services import calc
from services import free_trials
from services import hourly_salary
from services import who_owes
from services import income_tax
from integrations import shared_data
from services import refund
from services import split_purchase
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values


def _descrever(d, l, contas=None):
    """Uma linha para a resposta: Mercado · R$ 45,90 · 08/11/2026 · Mercado · Banco Lua · Ana (cartão, fatura de 10/12) · pago."""
    contas = contas if contas is not None else calc.mapa_contas(d)
    partes = [l.get("descricao") or "Sem descrição", values._brl(calc.num(l.get("valor"))), values._dm(l.get("data"))]
    if l.get("parcela"):
        partes[0] += f" ({l['parcela']})"
    cat = values._nome_cat(d, l.get("categoria"))
    if cat:
        partes.append(cat)
    juntas = calc.partes_da_compra(d, l)
    if len(juntas) > 1:
        partes.append(f"parte de uma compra de {values._brl(sum(calc.num(x.get('valor')) for x in juntas))}")
    c = contas.get(l.get("conta"))
    if c:
        nome = calc.nome_conta(c)
        if l.get("cartao") and c.get("cartao"):
            dc = calc.data_caixa(l, contas, d)
            nome += f" (cartão de crédito, fatura de {values._dm(dc.isoformat())})" if dc else " (cartão de crédito)"
        partes.append(nome)
    partes.append(values._situacao(l))
    return " · ".join(partes)


def _pago_pela_data(d, l, hoje):
    dc = calc.data_caixa(l, calc.mapa_contas(d), d)
    return bool(dc and dc <= hoje)


def _lancamentos(d, a, hoje):
    de = values._data(a.get("de"), hoje.replace(day=1), "de") if a.get("de") else hoje.replace(day=1)
    ate = values._data(a.get("ate"), hoje, "ate") if a.get("ate") else calc._data_mes(hoje.year, hoje.month, 31)
    if ate < de:
        raise definitions.ErroFerramenta("O fim do período vem antes do começo.")
    if (ate - de).days > definitions.MAX_PERIODO:
        raise definitions.ErroFerramenta(f"Período grande demais (até {definitions.MAX_PERIODO} dias).")
    tipo = a.get("tipo") if a.get("tipo") in ("despesa", "receita") else None
    cat = values._categoria(d, a["categoria"], tipo or "despesa") if a.get("categoria") and tipo else None
    if a.get("categoria") and not tipo:  # sem tipo: a categoria pode ser dos dois
        n = values._norm(a["categoria"])
        achadas = [c.get("id") for c in d.get("categorias", []) if c.get("id") == a["categoria"] or values._norm(c.get("nome")) == n]
        if not achadas:
            achadas = [c.get("id") for c in d.get("categorias", []) if n in values._norm(c.get("nome"))]
        if not achadas:
            raise definitions.ErroFerramenta(f"Categoria não encontrada: {a['categoria']}.")
        cat = set(achadas)
    conta = values._conta(d, a.get("conta")) if a.get("conta") else None
    busca = values._norm(a.get("busca"))
    limite = max(1, min(int(calc.num(a.get("limite"), 200) or 200), definitions.MAX_LISTA))
    contas = calc.mapa_contas(d)
    achados = []
    for l in calc.ocorrencias_periodo(d, de, ate):  # Com o fixo que a regra do dia útil traz do mês vizinho, como o gastos_mes
        if tipo and l.get("tipo", "despesa") != tipo:
            continue
        if cat and l.get("categoria") not in (cat if isinstance(cat, set) else {cat}):
            continue
        if conta and l.get("conta") != conta:
            continue
        if busca and busca not in values._norm(l.get("descricao")) and busca not in values._norm(l.get("obs")):
            continue
        achados.append(l)
    achados.sort(key=lambda l: (str(l.get("data") or ""), str(l.get("descricao") or "")), reverse=True)
    entradas = saidas = 0.0
    por_cat = {}
    for l in achados:
        if l.get("ajuste"):
            continue
        v = calc.num(l.get("valor"))
        if calc.estorno(l):
            saidas -= v
        elif l.get("tipo") == "receita":
            entradas += v
        else:
            saidas += v
            nome = values._nome_cat(d, l.get("categoria")) or "Sem categoria"
            por_cat[nome] = por_cat.get(nome, 0) + v
    entradas, saidas = calc.sem_negativo(entradas, saidas)
    itens = []
    for l in achados[:limite]:
        virtual = bool(l.get("recorrencia")) and l.get("id") in (None, "", l.get("recorrencia"))  # o fixo ainda não lançado
        it = {"id": f"v:{l['recorrencia']}:{l['competencia']}" if virtual else (l.get("id") or ""),
              "data": l.get("data"), "tipo": "ajuste de saldo" if l.get("ajuste") else "desconto" if l.get("desconto") else
              "aporte" if l.get("aporte") else "estorno" if calc.estorno(l) else "recebimento" if l.get("tipo") == "receita" else "gasto",
              "descricao": l.get("descricao") or "", "valor": round(calc.num(l.get("valor")), 2),
              "categoria": values._nome_cat(d, l.get("categoria")), "situacao": values._situacao(l)}
        c = contas.get(l.get("conta"))
        if c:
            it["conta"] = calc.nome_conta(c) + (" · cartão de crédito" if l.get("cartao") and c.get("cartao") else "")
            dc = calc.data_caixa(l, contas, d)
            if dc and dc.isoformat() != it["data"]:
                it["data_caixa"] = dc.isoformat()
        for k in ("parcela", "obs"):
            if l.get(k):
                it[k] = l[k]
        if l.get("recorrencia"):
            it["fixo"] = "ainda não lançado" if virtual else True
        if l.get("desconto"):
            it["de"] = l.get("pai") or ""
            it.pop("id")
        itens.append(it)
    return values._json({"periodo": {"de": de.isoformat(), "ate": ate.isoformat()}, "encontrados": len(achados), "mostrando": len(itens),
                  "entradas": round(entradas, 2), "saidas": round(saidas, 2),
                  "gastos_por_categoria": {k: round(v, 2) for k, v in sorted(por_cat.items(), key=lambda x: -x[1])},
                  "lancamentos": itens})


def _lancar(d, a, hoje):
    tipo = a.get("tipo")
    if tipo not in ("despesa", "receita"):
        raise definitions.ErroFerramenta("tipo: despesa (gasto) ou receita (recebimento).")
    desc = values._texto(a.get("descricao"))
    if not desc:
        raise definitions.ErroFerramenta("Falta a descrição.")
    valor = values._valor(a.get("valor"))
    data = values._data(a.get("data"), hoje)
    # Sem categoria no pedido, a que a casa costuma dar a essa descrição (aprendida do que já foi lançado e corrigido)
    sem_cat = a.get("categoria") is None or str(a.get("categoria")).strip() == ""
    cat = (calc.categoria_aprendida(d, tipo, desc) if sem_cat else "") or values._categoria(d, a.get("categoria"), tipo)
    conta = values._conta(d, a.get("conta"))
    contas = calc.mapa_contas(d)
    cartao = a.get("cartao") is True  # numa receita, o estorno
    if cartao and not (contas.get(conta) or {}).get("cartao"):
        raise definitions.ErroFerramenta("Essa conta não tem cartão de crédito." if conta else "Diga a conta do cartão de crédito.")
    base = {"tipo": tipo, "descricao": desc, "valor": valor, "categoria": cat, "conta": conta, "cartao": cartao, "obs": values._texto(a.get("obs"), 500)}
    if tipo == "despesa" and cat == "c-investimentos":  # aplicação nos investimentos: uma saída do tipo Aporte
        base.update(aporte=True, cartao=False)
    _abate(d, a, base, {})
    total = int(calc.num(a.get("parcelas"), 0) or 0)
    atual = int(calc.num(a.get("parcela_atual"), 1) or 1)
    if total and not 2 <= total <= 120:
        raise definitions.ErroFerramenta("parcelas: de 2 a 120.")
    if total and not 1 <= atual <= total:
        raise definitions.ErroFerramenta("parcela_atual: de 1 até o total de parcelas.")
    # Com o total da compra (a nota do InventarIA manda), as parcelas somam o total, como na tela: os centavos da diferença ficam na última
    ultima = valor
    if a.get("valor_total") is not None:
        if not total:
            raise definitions.ErroFerramenta("valor_total: só em parcelas. Sem parcelas, use valor.")
        cents = round(values._valor(a.get("valor_total"), "valor_total") * 100)
        if cents < total:
            raise definitions.ErroFerramenta("valor_total: pequeno demais para tantas parcelas.")
        valor = base["valor"] = cents // total / 100
        ultima = round((cents - cents // total * (total - 1)) / 100, 2)
    iguais = [x for x in calc.juntar_compra(d.get("lancamentos", [])) if not x.get("pulado") and x.get("data") == data.isoformat()
              and abs(calc.num(x.get("valor")) - valor) < 0.005 and values._norm(x.get("descricao")) == values._norm(desc)]
    novos = []
    if total:
        grupo = "g-" + shared_data.uid()
        for p in range(atual, total + 1):
            dt = calc._data_mes(data.year, data.month + (p - atual), data.day).isoformat()
            novos.append(dict(base, id=shared_data.uid(), data=dt, parcela=f"{p}/{total}", grupo=grupo, pago=False))
        novos[-1]["valor"] = ultima
        novos[0]["pago"] = a["pago"] if isinstance(a.get("pago"), bool) else _pago_pela_data(d, novos[0], hoje)
    else:
        l = dict(base, id=shared_data.uid(), data=data.isoformat())
        l["pago"] = a["pago"] if isinstance(a.get("pago"), bool) else _pago_pela_data(d, l, hoje)
        novos.append(l)
    compra = dict(base, valor=round(valor * (total - 1) + ultima, 2) if total else valor)
    _divide(d, a, compra, {})
    if compra.get("racha"):
        for x in novos:
            x["racha"] = dict(compra["racha"])
        if total and compra["racha"]["quanto"] == "valor":  # o valor é o da compra toda: um pedaço em cada parcela
            cents = round(compra["racha"]["valor"] * 100)
            for x in novos:
                x["racha"]["valor"] = cents // total / 100
            novos[-1]["racha"]["valor"] = round((cents - cents // total * (total - 1)) / 100, 2)
    d["lancamentos"].extend(novos)
    if len(novos) == 1:
        txt = "Lançado: " + _descrever(d, novos[0], contas) + f". id: {novos[0]['id']}"
    else:
        txt = (f"Lançadas {len(novos)} parcelas de {values._brl(valor)}{'' if ultima == valor else f', a última de {values._brl(ultima)}'} "
               f"({novos[0]['parcela']} a {novos[-1]['parcela']}), de "
               f"{values._dm(novos[0]['data'])} a {values._dm(novos[-1]['data'])}. A primeira: " + _descrever(d, novos[0], contas)
               + ". ids: " + ", ".join(x["id"] for x in novos))
    if iguais:
        txt += f"\nAtenção: já havia um lançamento igual (id {iguais[0].get('id')}). Se foi engano, apague um deles."
    return txt


def _achar_lanc(d, lid):
    lid = str(lid or "").strip()
    if not lid:
        raise definitions.ErroFerramenta("Falta o id.")
    if lid.startswith("f:"):
        raise definitions.ErroFerramenta("Isso é uma fatura de cartão: mude as compras dela, uma a uma.")
    try:
        return shared_data._achar(d, lid)
    except LookupError:
        raise definitions.ErroFerramenta(f"Não encontrei o lançamento {lid}. Busque o id com gerencia_lancamentos.") from None
    except ValueError:
        raise definitions.ErroFerramenta(f"Id inválido: {lid}.") from None


def _trava_luz(d, a, luz, hoje):
    """Com a Conta de luz ligada, o valor deste mês do fixo dela vem do consumo e muda sozinho até ser pago; como na tela, o valor só muda junto com
    o pago."""
    if "valor" not in a:
        return
    l = _achar_lanc(d, a.get("id"))
    pago = a["pago"] is True if "pago" in a else bool(l.get("pago"))
    # Todo mês ainda não pago do fixo, também os próximos (o valor entra pelo consumo quando o mês começa)
    if l.get("recorrencia") == luz and l.get("tipo") != "receita" and not pago:
        raise definitions.ErroFerramenta("O valor da conta de luz vem do consumo de energia e muda sozinho até ser pago. Para pôr "
                             "o valor da conta, mande pago: true junto (ou use marcar_pago com o valor).")


def _trava_horas(d, a, hoje):
    """O salário por hora, como a luz: o valor de um mês ainda não recebido vem das horas; só muda junto com o pago."""
    if "valor" not in a:
        return
    l = _achar_lanc(d, a.get("id"))
    if hourly_salary.travado(d, l, hoje) and a.get("pago") is not True:
        raise definitions.ErroFerramenta("O valor desse salário vem das horas lançadas e muda sozinho até ser recebido. Para pôr o valor "
                             "que entrou, mande pago: true junto (ou use marcar_pago com o valor).")


def _abate(d, a, l, fixo):
    """O Abate no imposto pelo CorrerIA, no lançamento l (o fixo: o dele). O CPF ou CNPJ que ele já tem fica."""
    if "abate_no_imposto" not in a and "gasto_de" not in a:
        return
    ir = income_tax.ir_de(l, {l.get("recorrencia"): fixo})
    if a.get("abate_no_imposto", bool(ir) or "gasto_de" in a) is not True:
        l["ir"] = None
        if not fixo.get("ir"):
            l.pop("ir")
        return
    if l.get("tipo") == "receita" or not income_tax.tipo(next((c for c in d.get("categorias", []) if c.get("id") == l.get("categoria")), None)):
        raise definitions.ErroFerramenta("abate_no_imposto: só numa despesa da categoria Saúde ou Educação.")
    l["ir"] = {"quem": "", "doc": "", **(ir or {}), **({"quem": values._texto(a["gasto_de"], 60)} if "gasto_de" in a else {})}


def _gratis(d, a, r, hoje):
    """O teste grátis pelo CorrerIA, no fixo r."""
    if not any(k in a for k in definitions._GRATIS):
        return
    if a.get("teste_gratis", True) is not True:
        r.pop("gratis", None)
        return
    if r.get("tipo") == "receita" or r.get("aporte") or r.get("vinculo"):
        raise definitions.ErroFerramenta("teste_gratis: só num gasto fixo.")
    dia, pagina = free_trials.acaba(r), free_trials.link(a.get("link_para_cancelar"))
    if not dia or dia < hoje:
        raise definitions.ErroFerramenta("teste_gratis: a data é o dia em que o teste acaba, de hoje em diante.")
    if a.get("link_para_cancelar") and not pagina:
        raise definitions.ErroFerramenta("link_para_cancelar: use o endereço da página, começando com https://.")
    r["gratis"] = {"link": pagina or (r.get("gratis") or {}).get("link") or ""}


def _divide(d, a, l, fixo, ym=""):
    """O Dividir com pelo CorrerIA, no lançamento l (o fixo: do mês ym em diante, o ym vazio não muda o começo)."""
    if not any(k in a for k in definitions._DIVIDE):
        return
    if d.get("ajustes", {}).get("dividir") is not True:
        raise definitions.ErroFerramenta("Dividir gastos está desligado. A pessoa liga em Mais › Configurações › Opções › Fluxo de caixa.")
    antes = l.get("racha") if ym else who_owes.racha_de(l, {l.get("recorrencia"): fixo})
    com = values._texto(a["dividir_com"], 60) if "dividir_com" in a else (antes or {}).get("com") or ""
    if not com:
        if "dividir_com" not in a:
            raise definitions.ErroFerramenta("Diga com quem dividir (dividir_com).")
        l.pop("racha", None)
        if not ym and fixo.get("racha"):
            l["racha"] = None
        return
    if l.get("tipo") == "receita" or l.get("aporte") or l.get("vinculo"):
        raise definitions.ErroFerramenta("dividir_com: só numa despesa.")
    x = {"com": com, "quanto": (antes or {}).get("quanto") or "metade", **{k: antes[k] for k in ("valor", "pagou") if antes and k in antes}}
    if "parte_de_quem_divide" in a:
        p = values._norm(a["parte_de_quem_divide"])
        x.pop("valor", None)
        if p in ("metade", "tudo"):
            x["quanto"] = p
        else:
            x.update(quanto="valor", valor=values._valor(a["parte_de_quem_divide"], "parte_de_quem_divide"))
    if x["quanto"] == "valor" and x["valor"] > calc.num(l.get("valor")):
        raise definitions.ErroFerramenta("parte_de_quem_divide: é mais do que o valor do gasto.")
    da_conta = (calc.mapa_contas(d).get(l.get("conta")) or {}).get("pessoa") or ""
    if "quem_pagou" in a:
        x["pagou"] = values._texto(a["quem_pagou"], 60)
    if not x.get("pagou") or values._norm(x["pagou"]) == values._norm(da_conta):
        x.pop("pagou", None)
    pagou = x.get("pagou") or da_conta
    if not pagou:
        raise definitions.ErroFerramenta("Diga quem pagou (quem_pagou): a conta não tem uma pessoa.")
    if values._norm(pagou) == values._norm(com):
        raise definitions.ErroFerramenta(f"{com} é quem pagou: diga outra pessoa em dividir_com.")
    if ym:
        x["desde"] = min(ym, str((antes or {}).get("desde") or ym))
    l["racha"] = x


def _acertar(d, a, hoje):
    """O Acertado do cartão Acerto (o acertar da tela)."""
    quem = {values._norm(a.get("quem_deve")), values._norm(a.get("quem_recebe"))}
    p = next((x for x in who_owes.acertos(d, hoje) if {values._norm(x["deve"]), values._norm(x["recebe"])} == quem), None)
    if not p:
        raise definitions.ErroFerramenta("Nada aberto entre essas duas pessoas. Veja em gerencia_acerto.")
    for i in p["itens"]:
        racha, l = {**who_owes.sem_desde(i["racha"]), "ok": hoje.isoformat()}, i["l"]
        if l.get("virtual"):  # o mês de um fixo no cartão passa a estar lançado
            d["lancamentos"].append(shared_data._materializar(l, racha=racha))
        else:
            l["racha"] = racha
    return f"Acertado: {p['deve']} e {p['recebe']}, {values._brl(p['valor'])} de {len(p['itens'])} {'gasto' if len(p['itens']) == 1 else 'gastos'}."


def _marcar_reemb(d, a, l):
    """O reembolso novo (ou o de antes, mudado) do lançamento l."""
    if l.get("tipo") == "receita" or l.get("aporte") or l.get("ajuste"):
        raise definitions.ErroFerramenta("Só uma despesa pode ser pedida de volta.")
    x = dict(refund.reembolso_de(l, {r.get("id"): r for r in d["recorrencias"]}) or {})
    for de, para in (("a_quem", "a"), ("nome", "nome"), ("espera", "espera"), ("prazo_dias", "prazo")):
        if a.get(de) is not None:
            x[para] = values._valor(a[de], de) if de == "espera" else a[de]
    if a.get("a_quem") == "plano" and a.get("prazo_dias") is None:
        x.pop("prazo", None)  # o da ANS, e não o de quem devolvia antes
    x = refund.limpar_um(x)
    if not x:
        raise definitions.ErroFerramenta("Diga quem devolve (a_quem): plano, empresa, pessoa ou outro.")
    if x["a"] in ("pessoa", "outro") and not x.get("nome"):
        raise definitions.ErroFerramenta("Diga o nome de quem devolve (nome).")
    return x


def _entrada_reemb(d, a, i, hoje):
    """(o id da entrada, quanto dela voltou ou None): a que a pessoa confirmou ou, sem ela, uma nova."""
    valor = values._valor(a["valor"]) if a.get("valor") is not None else None
    if values._texto(a.get("entrada"), 60):
        e = next((e for e in refund.entradas(d, i, hoje) if e["id"] == a["entrada"].strip()), None)
        if not e:
            raise definitions.ErroFerramenta("Essa entrada não serve: use o id de um recebimento de depois do gasto que ainda não fechou outro reembolso.")
        if valor and valor > e["livre"]:
            raise definitions.ErroFerramenta(f"Dessa entrada só sobram {values._brl(e['livre'])}.")
        l, voltou = _achar_lanc(d, e["id"]), valor or e["livre"]
        if l.get("categoria") in refund.SEM_CATEGORIA:
            l["categoria"] = _cat_reemb(d)
        return e["id"], voltou if voltou != e["valor"] else None
    if not valor:
        raise definitions.ErroFerramenta("Diga qual entrada é o reembolso (entrada) ou quanto entrou (valor).")
    dia = values._data(a.get("data"), hoje).isoformat()
    if not i["data"] <= dia <= hoje.isoformat():
        raise definitions.ErroFerramenta("data: do dia do gasto até hoje.")
    l = {"id": shared_data.uid(), "tipo": "receita", "descricao": f"Reembolso: {i['nome']}"[:120], "valor": valor, "categoria": _cat_reemb(d),
         "conta": values._conta(d, a.get("conta")), "cartao": False, "data": dia, "pago": True, "obs": ""}
    d["lancamentos"].append(l)
    return l["id"], None


def _cat_reemb(d):
    return refund.CATEGORIA if any(c.get("id") == refund.CATEGORIA for c in d["categorias"]) else ""


def _mudar_reemb(d, a, hoje):
    """A chave Vou pedir de volta, o Já pedi, O dinheiro caiu, o Não vai voltar e o Reabrir."""
    if not refund.ligado(d):
        raise definitions.ErroFerramenta("Os Reembolsos estão desligados em Mais › Configurações › Opções › Fluxo de caixa.")
    acao, dia = a.get("acao"), hoje.isoformat()
    if acao not in definitions._ACOES_REEMB:
        raise definitions.ErroFerramenta(f"acao: {', '.join(definitions._ACOES_REEMB[:-1])} ou {definitions._ACOES_REEMB[-1]}.")
    l = _achar_lanc(d, a.get("id"))
    i = next((i for i in refund.itens(d, hoje) if l["id"] in i["ids"]), None)
    if acao == "marcar":
        x = _marcar_reemb(d, a, l)
    elif not i:
        raise definitions.ErroFerramenta("Esse gasto não está marcado para pedir de volta: use a acao marcar.")
    else:
        x = {k: v for k, v in i["x"].items() if k not in ("entrada", "voltou", "ok", "desistiu")}
        if acao == "pedi":
            pedido = values._data(a.get("data"), hoje).isoformat()
            if not i["data"] <= pedido <= dia:
                raise definitions.ErroFerramenta("data: do dia do gasto até hoje.")
            x["pedido"] = pedido
        elif acao == "caiu":
            entrada, voltou = _entrada_reemb(d, a, i, hoje)
            x.update({"entrada": entrada, "ok": dia}, **({"voltou": voltou} if voltou else {}))
        elif acao == "nao_volta":
            x["desistiu"] = dia
        elif acao == "tirar":
            x = None
    ls = [y for y in d["lancamentos"] if l.get("grupo") and y.get("grupo") == l["grupo"]] or [values._real(d, l)]
    for y in ls:
        if x or y.get("recorrencia"):
            y["reembolso"] = dict(x) if x else None
        else:
            y.pop("reembolso", None)
    if not x:
        return f"Tirado dos reembolsos: {l.get('descricao', '')}."
    i = next(i for i in refund.itens(d, hoje) if ls[0]["id"] in i["ids"])
    return f"{i['nome']}: {refund.estado_escrito(i)}. Quem devolve: {i['quem']}. id: {i['id']}"


def _editar(d, a, hoje):
    l = _achar_lanc(d, a.get("id"))
    contas = calc.mapa_contas(d)
    antes = _descrever(d, l, contas)
    novo = {}
    if "descricao" in a:
        novo["descricao"] = values._texto(a["descricao"]) or l.get("descricao", "")
    if "valor" in a:
        novo["valor"] = values._valor(a["valor"])
    if "data" in a:
        novo["data"] = values._data(a["data"], hoje).isoformat()
    if "categoria" in a:
        novo["categoria"] = values._categoria(d, a["categoria"], l.get("tipo", "despesa"))
    if "conta" in a:
        novo["conta"] = values._conta(d, a["conta"])
    if "obs" in a:
        novo["obs"] = values._texto(a["obs"], 500)
    if "pago" in a:
        novo["pago"] = a["pago"] is True
    if "cartao" in a or "conta" in novo:
        cartao = (a.get("cartao") if "cartao" in a else l.get("cartao")) is True
        conta = novo.get("conta", l.get("conta"))
        if cartao and not (contas.get(conta) or {}).get("cartao"):
            if "cartao" in a:
                raise definitions.ErroFerramenta("Essa conta não tem cartão de crédito.")
            cartao = False
        novo["cartao"] = cartao
    if not novo and not any(k in a for k in (*definitions._ABATE, *definitions._DIVIDE)):
        raise definitions.ErroFerramenta("Diga o que muda (descricao, valor, data, categoria, conta, cartao, pago, abate_no_imposto, gasto_de, dividir_com ou obs).")
    if l.get("pulado"):
        raise definitions.ErroFerramenta("Esse lançamento foi apagado deste mês.")
    fixo = next((r for r in d["recorrencias"] if r.get("id") and r["id"] == l.get("recorrencia")), {})
    _abate(d, a, dict(l, **novo), fixo)  # o que não vale, antes de mudar
    _divide(d, a, dict(l, **novo), fixo)
    x = values._real(d, l)
    estava, tinha = bool(x.get("pago")), shared_data.aplicado(x)
    if any(k in novo and (novo[k] or "") != (x.get(k) or "") for k in ("data", "conta", "cartao")):
        x.pop("fatura", None)  # A compra paga que mudou de dia ou de cartão vai para a fatura de agora
    x.update(novo)
    _abate(d, a, x, fixo)
    _divide(d, a, x, fixo)
    if x.get("aporte"):
        x["cartao"] = False
    if "pago" in novo and shared_data.e_aporte(d, x):
        shared_data.somar_aporte(d, x, estava, tinha, hoje)
    _baixa_vinculados(d, x)  # como o Salvar da tela: o recebimento fixo leva junto as despesas vinculadas (o plano de saúde)
    calc.igualar_compra(d, x)
    return f"Alterado: {_descrever(d, x, contas)}. Antes: {antes}." + _texto_aporte(d, x, estava, tinha, hoje) + f" id: {x['id']}"


def _texto_aporte(d, x, estava, tinha, hoje):
    """O que o aporte marcado (ou desfeito) fez no investimento, para a resposta dizer."""
    if not shared_data.e_aporte(d, x):
        return ""
    inv = next((i for i in d.get("investimentos", []) if i.get("id") and i["id"] == x.get("investimento")), None)
    dif = round(shared_data.aplicado(x) - tinha, 2)
    if inv and dif:
        fica = calc.valor_hoje(inv, d.get("indices", {}), calc.corrige_valores(d), hoje)
        return f" {'Somou' if dif > 0 else 'Tirou'} {values._brl(abs(dif))} {'em' if dif > 0 else 'de'} {inv.get('nome', '')}, que fica com {values._brl(fica)}."
    if x.get("pago") and not estava and not inv and any(i.get("titular") != "terceiros" for i in d.get("investimentos", [])):
        return " Não somou em nenhum investimento: se a pessoa disser em qual entrou, mande de novo com investimento."
    return ""


def texto_dicas(valem, assinaturas, desligadas=False):
    """As dicas de economia para a IA: as que valem (o plano anual, com o que sobra por ano) e as assinaturas achadas."""
    if desligadas:
        return "As dicas de economia estão desligadas no GerencIA (Mais › Configurações › Opções)."
    if not assinaturas:
        return "O GerencIA não achou assinaturas nos fixos nem nas faturas: sem dicas por enquanto."
    L = []
    if valem:
        L.append(f"{len(valem)} {'dica' if len(valem) == 1 else 'dicas'} de economia (pagar o plano anual; o que sobra por ano, já com o que o dinheiro renderia):")
        L += [f"- {x['nome']}: paga {values._brl(x['valor'])} por mês; o anual custa {values._brl(x['preco_anual'])} e sobram uns {values._brl(x['real'])} por ano"
              + (f" (preço conferido em {values._dm(str(x['conferido'])[:10])})" if x.get("conferido") else "") for x in valem[:10]]
    else:
        L.append("Nenhuma dica de economia agora.")
    resto = [a for a in assinaturas if not any(v.get("chave") == a.get("chave") for v in valem)]
    if resto:
        L.append("As outras assinaturas que o GerencIA acompanha: " + "; ".join(f"{a['nome']} ({values._brl(a['valor'])})" for a in resto[:12]) + ".")
    return "\n".join(L)


def _baixa_vinculados(d, rec):
    """baixaVinculados da tela: a receita fixa recebida (ou desfeita) leva junto as despesas fixas e avulsas vinculadas a ela
    no mesmo mês (o mesmo dia, a mesma conta, fora do cartão)."""
    if not rec or not rec.get("recorrencia") or rec.get("tipo") != "receita":
        return
    ym = rec.get("competencia") or str(rec.get("data") or "")[:7]
    pago = bool(rec.get("pago"))
    for r in d.get("recorrencias", []):
        if r.get("tipo") == "receita" or r.get("vinculo") != rec["recorrencia"] or not calc.ativa_em(r, ym):
            continue
        x = next((y for y in d["lancamentos"] if y.get("recorrencia") == r.get("id") and y.get("competencia") == ym), None)
        if x:
            if not x.get("pulado"):
                x.update(pago=pago, data=rec.get("data"), conta=rec.get("conta") or x.get("conta", ""), cartao=False)
        elif pago:
            d["lancamentos"].append(shared_data._materializar(dict(r, data=rec.get("data"), recorrencia=r["id"], competencia=ym),
                                                             pago=True, conta=rec.get("conta") or r.get("conta", ""), cartao=False))
    for x in d["lancamentos"]:
        if x.get("tipo") != "receita" and not x.get("recorrencia") and x.get("vinculo") == rec["recorrencia"] and str(x.get("data") or "")[:7] == ym:
            x.update(pago=pago, data=rec.get("data"), conta=rec.get("conta") or x.get("conta", ""), cartao=False)


def _alterar_lote(d, a, hoje):
    """O Alterar do Caixa › Selecionar (lselAlterar e mutLote da tela): a categoria e a situação de vários, de um tipo só."""
    ids = a.get("ids")
    if not isinstance(ids, list) or not ids:
        raise definitions.ErroFerramenta("ids: a lista dos ids (de gerencia_lancamentos).")
    if "categoria" not in a and "pago" not in a:
        raise definitions.ErroFerramenta("Diga o que muda: categoria e/ou pago.")
    if "pago" in a and not isinstance(a["pago"], bool):
        raise definitions.ErroFerramenta("pago é true ou false.")
    ls = [_achar_lanc(d, i) for i in dict.fromkeys(str(x) for x in ids)]
    nao = [l for l in ls if str(l.get("id")).startswith("d:") or l.get("desconto") or (l.get("vinculo") and l.get("tipo") != "receita")
           or l.get("ajuste") or l.get("aporte") or l.get("pulado")]
    if nao:
        raise definitions.ErroFerramenta("Estes não mudam assim (desconto, despesa vinculada a um recebimento, ajuste, aporte ou apagado do mês): "
                             + "; ".join(_descrever(d, l) for l in nao) + ".")
    tipos = {l.get("tipo", "despesa") for l in ls}
    if len(tipos) > 1:
        raise definitions.ErroFerramenta("Uma seleção é de um tipo só: mande só despesas ou só receitas.")
    tipo = tipos.pop()
    if "pago" in a and any(l.get("cartao") for l in ls):
        raise definitions.ErroFerramenta("Compras no cartão não mudam a situação (quem paga é a fatura): tire-as do pedido ou mude só a categoria.")
    if a.get("pago") and (sem := [l for l in ls if not l.get("pago") and not (l.get("valor") or 0) > 0]):  # Entravam com R$ 0,00
        raise definitions.ErroFerramenta("Sem valor: " + "; ".join(_descrever(d, l) for l in sem) + ". Marque cada um com gerencia_marcar_pago, dizendo o valor.")
    cat = values._categoria(d, a["categoria"], tipo) if "categoria" in a else None
    n = 0
    for l in ls:
        muda = {}
        if cat is not None and (l.get("categoria") or "") != cat:
            muda["categoria"] = cat
        if "pago" in a and bool(l.get("pago")) != a["pago"]:
            muda["pago"] = a["pago"]
        if not muda:
            continue
        x = shared_data._materializar(l, **muda) if l.get("virtual") else l
        if l.get("virtual"):
            d["lancamentos"].append(x)
        else:
            x.update(muda)
        if "pago" in muda:
            _baixa_vinculados(d, x)
            calc.igualar_compra(d, x)
        n += 1
    if not n:
        return f"Nada mudou: os {len(ls)} já estavam assim."
    o_que = " e ".join(([f"categoria {next((c.get('nome') for c in d['categorias'] if c.get('id') == cat), cat) or 'sem categoria'}"] if cat is not None else [])
                       + ([("recebido" if a["pago"] else "a receber") if tipo == "receita" else ("pago" if a["pago"] else "a pagar")] if "pago" in a else []))
    return f"{n} {'lançamento alterado' if n == 1 else 'lançamentos alterados'} ({o_que})" + (f"; {len(ls) - n} já estavam assim." if n < len(ls) else ".")


def _apagar(d, a, hoje):
    l = _achar_lanc(d, a.get("id"))
    txt = _descrever(d, l)
    if l.get("recorrencia"):  # num fixo, só o daquele mês: a ocorrência fica marcada como pulada (como no app)
        x = shared_data._materializar(l, pulado=True) if l.get("virtual") else l
        if l.get("virtual"):
            d["lancamentos"].append(x)
        x["pulado"] = True
        return f"Apagado só deste mês (o fixo continua nos outros): {txt}"
    juntas = [x for x in split_purchase.de(d, l.get("compra")) if x.get("id") != l.get("id")]
    if a.get("compra_inteira") is True and juntas:
        n = split_purchase.tirar(d, l["compra"])
        return f"Apagada a compra inteira ({n} lançamentos): {txt}"
    d["lancamentos"] = [x for x in d["lancamentos"] if x.get("id") != l.get("id")]
    return f"Apagado: {txt}" + (". O resto da compra continua; para apagar tudo, use compra_inteira." if juntas else "")


def _marcar_pago(d, a, hoje):
    cid = str(a.get("id") or "").strip()
    pago = a.get("pago") is not False
    valor = values._valor(a["valor"]) if a.get("valor") not in (None, "", 0) else None
    banco = values._valor(a["total_no_banco"], "total_no_banco") if pago and a.get("total_no_banco") not in (None, "", 0) else None
    if cid.startswith("f:"):
        try:
            f = shared_data._achar_fatura(d, cid)
        except (LookupError, ValueError):
            raise definitions.ErroFerramenta(f"Fatura não encontrada: {cid}. Veja em gerencia_contas_a_pagar.") from None
        if valor is not None:
            raise definitions.ErroFerramenta("Uma fatura se paga inteira (sem valor). Para mudar um valor, edite a compra. Se o total do banco é outro, mande "
                                 "total_no_banco.")
        if banco and f["pago"]:
            raise definitions.ErroFerramenta("Essa fatura já está paga. Para mudar o total, desfaça antes (pago false) e marque de novo.")
        antes = len(d["lancamentos"])
        shared_data.pagar(d, cid, None, pago=pago, hoje=hoje)
        dif = shared_data.dif_da_fatura(d, f, banco, hoje) if banco else 0
        if len(d["lancamentos"]) < antes:  # o desfeito tirou a diferença: a fatura volta ao total das compras
            f = shared_data._achar_fatura(d, cid)
        return (f"{'Paga' if pago else 'Voltou para a pagar'}: {f['descricao']} · {values._brl(f['valor'] + dif)} · vence {values._dm(f['vencimento'])} ({f['itens']} compras)."
                + (f" {'Faltavam' if dif > 0 else 'Sobravam'} {values._brl(abs(dif))} aqui: entrou na fatura como Diferença da fatura." if dif else ""))
    if banco:
        raise definitions.ErroFerramenta("total_no_banco: só numa fatura.")
    l = _achar_lanc(d, cid)
    if l.get("pulado"):
        raise definitions.ErroFerramenta("Esse lançamento foi apagado deste mês.")
    if l.get("ajuste") or l.get("desconto"):
        raise definitions.ErroFerramenta("Esse lançamento não se paga.")
    estava, tinha, inv = bool(l.get("pago")), shared_data.aplicado(l), str(a.get("investimento") or "").strip()
    if inv and pago:
        if not shared_data.e_aporte(d, l):
            raise definitions.ErroFerramenta("investimento: só num aporte.")
        if not any(i.get("id") == inv and i.get("titular") != "terceiros" for i in d.get("investimentos", [])):
            raise definitions.ErroFerramenta(f"Investimento não encontrado: {inv}. Veja os ids em gerencia_investimentos.")
        if tinha and inv != l.get("investimento"):
            raise definitions.ErroFerramenta("Esse aporte já somou em outro investimento. Desfaça antes (pago false) e marque de novo.")
    if pago and not (valor or l.get("valor") or 0) > 0:  # Entrava com R$ 0,00
        raise definitions.ErroFerramenta(f"{l.get('descricao')} está sem valor: mande valor (quanto foi pago).")
    x = shared_data._marcar(d, l, pago, valor if pago else None, hoje=hoje, investimento=inv or None)
    if x is None:
        return f"Já estava a pagar: {_descrever(d, l)}."
    _baixa_vinculados(d, x)  # o salário recebido leva junto o plano vinculado (o mutPagar da tela)
    return ("Marcado: " if pago else "Desfeito: ") + _descrever(d, x) + "." + _texto_aporte(d, x, estava, tinha, hoje) + f" id: {x['id']}"
