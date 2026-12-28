"""O que cada app da casa põe no quadro."""

import datetime
import re
from services import indicadores
from integrations.casa import _br
from integrations.casa import _num
from integrations.casa import dobrar
from board import catalog
from board import settings
from board import house
from board import lines


def _do_app(app, apps, filtro=None, vazio="Tudo em dia", pelo_total=False):
    """O quadro pronto de um app: as linhas da ferramenta agora dele ({linhas: [{texto, detalhe?, tom?}], total});
    nada para agora, «Tudo em dia»; o app fora (não ligado no CorrerIA ou sem resposta), nenhuma linha. Filtro, só
    as linhas de um tipo (FILTRO), e vazio, o que diz sem nenhuma. Pelo_total, o «E mais» conta pelo total do app,
    menos os outros (o que ele diz que não é deste quadro)."""
    v = (apps or {}).get(app)
    if not isinstance(v, dict):
        return []
    todas = [l for l in v.get("linhas") or [] if isinstance(l, dict) and l.get("texto") and (not filtro or filtro(l))]
    # O tipo da linha (remédio, conta, série…) vira o ícone dela no cartão
    linhas = [{"nome": l["texto"], "valor": l.get("detalhe") or "", **({"tom": l["tom"]} if l.get("tom") else {}),
               **({"cartao": {"ic": l["tipo"]}} if l.get("tipo") in catalog.IC_TIPO else {})} for l in todas][:catalog.MAX_SENSORES]
    total = (v.get("total") or 0) - (v.get("outros") or 0 if filtro else 0) if pelo_total or not filtro else len(todas)
    falta = total - len(linhas)
    if falta > 0 and len(linhas) == catalog.MAX_SENSORES:
        linhas[-1] = {"nome": f"E mais {falta + 1}", "valor": ""}
    elif falta > 0 and pelo_total and linhas:  # um recall na frente tirou o lugar da última
        linhas.append({"nome": f"E mais {falta}", "valor": ""})
    # «Nenhuma garantia vencendo» só com todas as linhas do app na mão (as atrasadas vêm na frente: sem nenhuma, não há)
    if filtro and falta <= 0 and lines._cortou(v, atrasadas=filtro({"tom": "atrasado"})):
        onde = f"veja no {v.get('nome') or 'app'}"
        if linhas:  # um app de antes manda 8 de 13: com três manutenções entre elas, o quadro parecia completo
            linhas = [*linhas[:catalog.MAX_SENSORES - 1], {"nome": f"Pode haver mais: {onde}", "valor": ""}]
        vazio = f"São muitos itens: {onde}"
    return linhas or [lines._nada(vazio)]


def _desde(s, agora=None):
    """Há quanto tempo o estado mudou: «agora», «há 5 min», «há 2 h»."""
    try:
        t = datetime.datetime.fromisoformat(str(s.get("last_changed") or "").replace("Z", "+00:00"))
    except ValueError:
        return ""
    agora = agora or datetime.datetime.now(t.tzinfo)
    m = int((agora - t).total_seconds() // 60)
    return "agora" if m < 1 else f"há {m} min" if m < 60 else f"há {m // 60} h"


def _presenca(estados, mapa):
    """Quem está em casa: cada pessoa (person.*), em casa, fora ou o lugar (a zona) onde está."""
    gente = sorted((s for s in estados if str(s.get("entity_id") or "").startswith("person.")), key=lambda s: dobrar(settings._nome_de(s)))
    if not gente:
        return []
    onde = lambda st: "em casa" if st == "home" else "fora" if st == "not_home" else "sem notícia" if st in ("unknown", "unavailable", "", None) else str(st)  # noqa: E731
    em = sum(1 for s in gente if s.get("state") == "home")
    return [{"nome": "Em casa", "valor": f"{em} de {len(gente)}", "destaque": True}] + \
        [{"nome": settings._nome_de(s), "valor": onde(s.get("state")), **({"tom": "hoje"} if s.get("state") == "home" else {})} for s in gente[:catalog.MAX_SENSORES - 1]]


def _aniversarios(texto, hoje=None):
    """Aniversários: os eventos da agenda da CronologIA dos próximos 7 dias com «aniversário» (o cronologia_agenda, em JSON)."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("eventos"), list):
        return []
    evs = [e for e in d["eventos"] if isinstance(e, dict) and e.get("titulo")]
    if not evs:
        return [lines._nada("Nenhum aniversário nesta semana")]
    return lines._com_mais([{"nome": str(e["titulo"]), "valor": lines._dia_curto(e.get("data"), hoje), **({"tom": "hoje"} if lines._dia_curto(e.get("data"), hoje) == "hoje" else {}),
             "cartao": {"ic": "evento"}} for e in evs])


def _faturas(texto, hoje=None):
    """Faturas do cartão: as contas a pagar do GerencIA (o gerencia_contas_a_pagar, em JSON) que são fatura, sem as pagas."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("contas"), list):
        return []
    fs = [c for c in d["contas"] if isinstance(c, dict) and c.get("tipo") == "fatura" and c.get("situacao") != "paga"]
    if not fs:
        return [lines._nada("Nenhuma fatura a pagar")]
    return lines._com_mais([{"nome": str(c.get("descricao") or "Fatura"), "valor": f"{lines._reais(c.get('valor'))} · " + ("atrasada" if c.get("situacao") == "atrasada" else f"vence {lines._dia_curto(c.get('vencimento'), hoje)}"),
             **({"tom": "atrasado"} if c.get("situacao") == "atrasada" else {}), "cartao": {"ic": "fatura"}} for c in fs])


def _contas_hoje(texto, hoje=None):
    """Contas de hoje e amanhã: as contas a pagar do GerencIA (o gerencia_contas_a_pagar, em JSON, a mesma leitura das
    Faturas do cartão) atrasadas ou que vencem até amanhã, sem as pagas: as atrasadas primeiro, depois pelo vencimento."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("contas"), list):
        return []
    if hoje is None:
        try:
            hoje = datetime.date.fromisoformat(str(d.get("hoje"))[:10])
        except ValueError:
            hoje = datetime.date.today()

    def venc(c):
        try:
            return datetime.date.fromisoformat(str(c.get("vencimento"))[:10])
        except ValueError:
            return None
    cs = [c for c in d["contas"] if isinstance(c, dict) and c.get("situacao") != "paga"
          and (c.get("situacao") == "atrasada" or (venc(c) is not None and venc(c) <= hoje + datetime.timedelta(days=1)))]
    if not cs:
        return [lines._nada("Nenhuma conta para hoje ou amanhã")]
    cs.sort(key=lambda c: (c.get("situacao") != "atrasada", venc(c) or hoje))

    def linha(c):
        atrasada = c.get("situacao") == "atrasada" or (venc(c) or hoje) < hoje
        quando = "atrasada" if atrasada else "vence hoje" if venc(c) == hoje else "vence amanhã"
        tom = {"tom": "atrasado"} if atrasada else {"tom": "hoje"} if venc(c) == hoje else {}
        return {"nome": str(c.get("descricao") or "Conta"), "valor": f"{lines._reais(c.get('valor'))} · {quando}", **tom,
                "cartao": {"ic": "fatura" if c.get("tipo") == "fatura" else "conta"}}
    return lines._com_mais([linha(c) for c in cs])


HORAS_RE = re.compile(r"^Horas de [^:]+: ([\d.,]+) h em (\d+) de (\d+) dias úteis(?:, ([\d.,]+) h por dia útil)?\.$")
PREVISAO_RE = re.compile(r"^Previsão do mês: ([\d.,]+) h \([^)]*\), (R\$ [\d.,]+) no salário [^(]+?(?: \(entra em (\d{2}/\d{2})/\d{4}\))?\.$")


def _horas(texto):
    """Horas do mês: o Salário por hora do GerencIA 1.150.0 (o gerencia_horas, em texto): as horas lançadas no mês, os
    dias úteis, a média por dia útil, a previsão do mês e o que vai no salário. Com o Salário por hora desligado lá, sem página."""
    if not isinstance(texto, str) or "está desligado" in texto:
        return []
    out = []
    for linha in texto.splitlines():
        m = HORAS_RE.match(linha.strip())
        if m:
            out += [{"nome": "Horas lançadas", "valor": f"{m.group(1)} h", "destaque": True},
                    {"nome": "Dias úteis", "valor": f"{m.group(2)} de {m.group(3)}"}]
            out += [{"nome": "Por dia útil", "valor": f"{m.group(4)} h"}] if m.group(4) else []
            continue
        m = PREVISAO_RE.match(linha.strip())
        if m:
            out += [{"nome": "Previsão do mês", "valor": f"{m.group(1)} h"},
                    {"nome": "No salário", "valor": m.group(2) + (f" · entra {m.group(3)}" if m.group(3) else "")}]
    return out


def _investimentos(texto):
    """Investimentos: o patrimônio e o valor de hoje de cada investimento seu (o gerencia_investimentos, em JSON), do maior."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("investimentos"), list):
        return []
    pat = d.get("patrimonio") if isinstance(d.get("patrimonio"), dict) else {}
    meus = sorted((i for i in d["investimentos"] if isinstance(i, dict) and i.get("de_quem", "meu") == "meu" and _num(i.get("valor_hoje")) is not None),
                  key=lambda i: -_num(i["valor_hoje"]))
    linhas = [{"nome": "Patrimônio", "valor": lines._reais(pat.get("patrimonio")), "destaque": True}] if _num(pat.get("patrimonio")) is not None else []
    linhas += [{"nome": str(i.get("nome") or "Investimento"), "valor": lines._reais(i["valor_hoje"]), "n": round(_num(i["valor_hoje"]), 2)} for i in meus]
    return lines._com_mais(linhas) or [lines._nada("Nenhum investimento")]


# O nome vai até os dois-pontos de antes da lista ou do preço («Pilhas AA: em cartela: sem preço na última busca» era cortado em «Pilhas AA»); o
# preço, até os centavos (com «, visto em 21/12» depois, saía «R$ 4,89,»)
LISTA_RE = re.compile(r"^- (?:(\d+) × )?(?:(.+): (?=em |sem lista\b|mais barato no |sem preço)|([^:]+):)(.*)$")
BARATO_RE = re.compile(r"mais barato no (.+?), (R\$ \d[\d.]*(?:,\d\d)?)")


def _lista_compras(texto):
    """Lista de compras: os itens da lista do EconomIA (o economia_lista, em texto: «- 2 × Arroz: …; mais barato no Loja, R$ 5,49»)."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    if "está vazia" in texto:
        return [lines._nada("A lista está vazia")]
    out = []
    for linha in texto.splitlines():
        m = LISTA_RE.match(linha.strip())
        if not m:
            continue
        b = BARATO_RE.search(m.group(4))
        out.append({"nome": (f"{m.group(1)} × " if m.group(1) else "") + (m.group(2) or m.group(3)).strip(), "valor": f"{b.group(2)} · {b.group(1).strip()}" if b else "",  # O preço primeiro
                    "cartao": {"ic": "compras"}})
    return lines._com_mais(out)


def _continuar(texto):
    """Continuar assistindo: as séries em andamento do OdisseIA (o odisseia_resumo, em texto: depois de «Séries em andamento:»,
    «- id | Nome (ano) · série · … · parou em T1E3 · faltam 5»)."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    out, dentro = [], False
    for linha in texto.splitlines():
        linha = linha.strip()
        if linha == "Séries em andamento:":
            dentro = True
            continue
        if dentro and not linha.startswith("- "):
            break
        if dentro:
            partes = [p.strip() for p in linha[2:].split(" · ")]
            nome = re.sub(r"\s*\(\d{4}\)$", "", partes[0].split(" | ", 1)[-1])
            onde = " · ".join(p for p in partes[1:] if p.startswith(("parou em", "faltam")))
            out.append({"nome": nome, "valor": onde, "cartao": {"ic": "serie"}})
    return out[:catalog.MAX_SENSORES] or [lines._nada("Nenhuma série em andamento")]


def _metas(texto):
    """Metas: as oportunidades dos benefícios do GerencIA 1.117.0 (o gerencia_metas, em JSON), da mais perto de dar
    para a mais longe: o que ganha e quanto falta (as que já dão, em verde), com a barra do quanto já tem. As sem como saber
    (a conta saiu, sem faturas) ficam de fora."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("metas"), list):
        return []
    ms = sorted((m for m in d["metas"] if isinstance(m, dict) and m.get("ganha") and not m.get("sem_como_saber")),
                key=lambda m: (not m.get("ja"), -(_num(m.get("pct")) or 0)))
    if not ms:
        return [lines._nada("Nenhuma meta")]

    def falta(m):
        if m.get("ja"):
            return "já dá"
        if m.get("tipo") == "milhas":
            return f"faltam {_br(_num(m.get('falta')) or 0, 0)} qualificáveis"
        if m.get("tipo") == "plano":
            return f"{lines._reais(m.get('falta'))} a mais por mês"
        return f"faltam {lines._reais(m.get('falta'))}" + (" por mês" if m.get("por") == "mês" else "")
    return lines._com_mais([{"nome": str(m["ganha"]) + (f" · {m['programa']}" if m.get("programa") else ""), "valor": falta(m),
             **({"tom": "hoje"} if m.get("ja") else {}), **({"n": round(_num(m.get("pct")) or 0, 1)} if m.get("tipo") != "plano" else {})} for m in ms])


def _milhas(texto):
    """Milhas: os programas de milhas do gerencia_beneficios (a parte «Milhas (programa | de quem | saldo | nível | vencem |
    trocas que já dão)»): o saldo e o que vence."""
    if not isinstance(texto, str):
        return []
    out, dentro = [], False
    for linha in texto.splitlines():
        linha = linha.strip()
        if linha.startswith("Milhas ("):
            dentro = True
            continue
        if dentro and (not linha or "|" not in linha):
            break
        if dentro:
            p = [x.strip() for x in linha.split("|")]
            if len(p) < 5:
                continue
            vence = re.sub(r"(\d{4})-(\d{2})-(\d{2})", lambda m: f"{m.group(3)}/{m.group(2)}", p[4])
            out.append({"nome": p[0] + (f" · {p[1]}" if p[1] not in ("", "-") else ""), "valor": f"{p[2]} milhas" + (f" · vencem {vence}" if vence not in ("", "-") else "")})
    return lines._com_mais(out)


def _a_venda(texto):
    """À venda: os itens anunciados do inventario_vendas (em JSON), com o preço pedido."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("a_venda"), list):
        return []
    its = [i for i in d["a_venda"] if isinstance(i, dict) and i.get("nome")]
    if not its:
        return [lines._nada("Nada à venda agora")]
    linhas = [{"nome": "À venda", "valor": f"{d.get('total_a_venda') or len(its)}" + (f" · {lines._reais(d['soma_pedida'])}" if _num(d.get("soma_pedida")) else ""), "destaque": True}]
    linhas += [{"nome": str(i["nome"]), "valor": lines._reais(i["preco_pedido"]) if _num(i.get("preco_pedido")) else "sem preço"} for i in its]
    return lines._com_mais(linhas)


def _quero_ver(texto):
    """Quero ver: os filmes e as séries em Quero ver no OdisseIA (o odisseia_buscar, em texto: «- id | Nome (ano) · filme · …»)."""
    if not isinstance(texto, str):
        return []
    out = []
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha.startswith("- ") or " | " not in linha:
            continue
        partes = [p.strip() for p in linha[2:].split(" | ", 1)[1].split(" · ")]
        if len(partes) < 2 or partes[1] not in ("filme", "série"):
            continue
        m = re.match(r"^(.*?)\s*\((\d{4})\)$", partes[0])
        out.append({"nome": m.group(1) if m else partes[0], "valor": partes[1] + (f" · {m.group(2)}" if m else ""), "cartao": {"ic": "filme" if partes[1] == "filme" else "serie"}})
    return out[:catalog.MAX_SENSORES] or ([lines._nada("Nada em Quero ver")] if texto.strip() else [])


def _amanha(texto, hoje=None):
    """Compromissos de amanhã: os eventos de amanhã da agenda da CronologIA (o cronologia_agenda, em JSON), pela hora."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("eventos"), list):
        return []
    amanha = ((hoje or datetime.date.today()) + datetime.timedelta(days=1)).isoformat()
    evs = sorted((e for e in d["eventos"] if isinstance(e, dict) and e.get("titulo") and str(e.get("data") or "") == amanha),
                 key=lambda e: (not e.get("dia_todo"), str(e.get("inicio") or "")))
    if not evs:
        return [lines._nada("Nada marcado para amanhã")]
    return lines._com_mais([{"nome": str(e["titulo"]), "valor": "dia todo" if e.get("dia_todo") else str(e.get("inicio") or ""), "cartao": {"ic": "evento"}} for e in evs])


def _gastos_mes(texto):
    """Gastos do mês: as categorias do gerencia_gastos_mes (GerencIA 1.118.0, em JSON), do maior, com a barra."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("categorias"), list):
        return []
    cats = [c for c in d["categorias"] if isinstance(c, dict) and c.get("nome") and _num(c.get("valor")) is not None]
    if not cats:
        return [lines._nada("Nenhum gasto no mês")]
    linhas = [{"nome": "Total", "valor": lines._reais(d.get("total")), "destaque": True}] if _num(d.get("total")) is not None else []
    return lines._com_mais(linhas + [{"nome": str(c["nome"]), "valor": lines._reais(c["valor"]), "n": round(_num(c["valor"]), 2)} for c in cats])


def _assinaturas(texto):
    """Assinaturas: o gerencia_assinaturas (GerencIA 1.118.0, em JSON): o total por mês e cada serviço, da mais cara."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("assinaturas"), list):
        return []
    its = [a for a in d["assinaturas"] if isinstance(a, dict) and a.get("nome") and _num(a.get("valor_mes")) is not None]
    if not its:
        return [lines._nada("Nenhuma assinatura")]
    linhas = [{"nome": "Por mês", "valor": lines._reais(d.get("total_mes")), "destaque": True}] if _num(d.get("total_mes")) is not None else []
    return lines._com_mais(linhas + [{"nome": str(a["nome"]) + (f" · {a['plano']}" if a.get("plano") else ""), "valor": lines._reais(a["valor_mes"]) + (f" · dia {a['dia']}" if a.get("dia") else ""),
                       "n": round(_num(a["valor_mes"]), 2)} for a in its])


def _promocoes(texto):
    """Promoções: o economia_promocoes (EconomIA 1.76.0, em JSON): os itens da lista em oferta agora, o preço e a loja."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("itens"), list):
        return []
    its = [i for i in d["itens"] if isinstance(i, dict) and i.get("produto") and _num(i.get("preco")) is not None]
    if not its:
        return [lines._nada("Nenhuma promoção agora")]
    def era(i):  # O preço de antes e quanto caiu
        p, a = _num(i.get("preco")), _num(i.get("preco_normal"))
        return f"era {lines._reais(a)}" + (f" (−{round((1 - p / a) * 100)}%)" if a and a > p else "") if a else ""
    return lines._com_mais([{"nome": str(i["produto"]), "valor": " · ".join(x for x in (lines._reais(i["preco"]), str(i.get("loja") or "").strip(), era(i)) if x),
             "cartao": {"ic": "compras"}} for i in its])


def _por_pessoa(texto):
    """Quem faz o quê: o resolvia_por_pessoa (ResolvIA 2.122.0, em JSON): as tarefas abertas de cada pessoa e as da casa."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("pessoas"), list):
        return []
    def linha(nome, p):
        at = int(_num(p.get("atrasadas")) or 0)
        n = int(_num(p.get("pendentes")) or 0)
        return {"nome": nome, "valor": f"{n} pendente{'s' if n != 1 else ''}" + (f" · {at} atrasada{'s' if at != 1 else ''}" if at else ""), "n": n,
                **({"tom": "atrasado"} if at else {})}
    out = [linha(str(p["nome"]), p) for p in d["pessoas"] if isinstance(p, dict) and p.get("nome")]
    if isinstance(d.get("da_casa"), dict) and _num(d["da_casa"].get("pendentes")):
        out.append(linha("Da casa", d["da_casa"]))
    return lines._com_mais(out) or [lines._nada("Nenhuma tarefa aberta")]


def _lembretes(texto):
    """Lembretes de hoje: o memoria_lembretes_hoje (MemorIA 1.71.0, em JSON): o que abre hoje, pela hora; o que já passou, por último."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("hoje"), list):
        return []
    its = sorted((x for x in d["hoje"] if isinstance(x, dict) and x.get("bloco")), key=lambda x: (bool(x.get("passou")), str(x.get("hora") or "")))
    if not its:
        return [lines._nada("Nada abre hoje")]
    return lines._com_mais([{"nome": str(x["bloco"]) + (f" · {x['titulo']}" if x.get("titulo") else ""), "valor": str(x.get("hora") or "") + (" · passou" if x.get("passou") else ""),
             "cartao": {"ic": "bloco"}} for x in its])


def _rondas(d):
    """Rondas para fazer: as atrasadas ([{ronda, nome, onde, dias, prazo}], as do aviso das rondas); a nunca feita primeiro."""
    if not isinstance(d, list):
        return []
    its = sorted((x for x in d if isinstance(x, dict) and x.get("nome")), key=lambda x: -(x["dias"] if isinstance(x.get("dias"), int) else 10 ** 6))
    if not its:
        return [lines._nada("Nenhuma ronda atrasada")]

    def quando(x):
        n = x.get("dias")
        return "nunca feita" if not isinstance(n, int) else f"há {n} dia{'s' if n != 1 else ''}"
    return lines._com_mais([{"nome": str(x["nome"]) + (f" · {x['onde']}" if x.get("onde") else ""), "valor": quando(x), "tom": "atrasado", "cartao": {"ic": "tarefa"}}
            for x in its])


def _saude(d):
    """Saúde da casa: a nota (0 a 100) em destaque e os números ruins de agora (o indicadores.saude do CorrerIA)."""
    if not isinstance(d, dict):
        return []
    aviso = lines._sem_estes(d.get("mudos"))  # Com quatro apps fechados, dizia «100 de 100» e «Nada pede atenção agora»
    if not isinstance(d.get("nota"), int):
        return aviso
    out = [{"nome": "Nota da casa", "valor": f"{d['nota']} de 100", "destaque": True}, *aviso]
    out += [{"nome": f"{x.get('titulo')} · {x.get('nome')}", "valor": str(x.get("valor") or ""), "tom": "atrasado", "cartao": {"ic": "aviso"}}
            for x in d.get("linhas") or [] if isinstance(x, dict)][:catalog.MAX_SENSORES - len(out)]
    return out if len(out) > 1 else [*out, lines._nada("Nada pede atenção agora")]


def _piorou(t):
    """O que piorou no mês: cada número que piorou do penúltimo para o último mês fechado, antes → agora."""
    aps = lines._casa_apps(t)
    if aps is None:
        return []
    g = indicadores.piorou(aps)
    out = [{"nome": f"{x['titulo']} · {x['nome']}", "valor": f"{x['antes']} → {x['agora']}", "tom": "atrasado", "cartao": {"ic": "aviso"}}
           for x in (g or {}).get("linhas") or []]
    return lines._com_mais(lines._sem_estes(indicadores.mudos(t, "o_que_piorou")) + out) or [lines._nada("Nada piorou no último mês")]


def _acaba(t):
    """O que acaba em 14 dias: os consumíveis, a reposição, as garantias e o caixa negativo de todos os apps."""
    aps = lines._casa_apps(t)
    if aps is None:
        return []
    g = indicadores.acaba(aps)
    out = [{"nome": f"{x['titulo']} · {x['nome']}", "valor": " · ".join(v for v in (x.get("valor"), x.get("detalhe")) if v)[:60],
            **({"tom": "atrasado"} if x.get("sinal") == "ruim" else {}), "cartao": {"ic": "repor"}} for x in (g or {}).get("linhas") or []]
    return lines._com_mais(lines._sem_estes(indicadores.mudos(t, "acaba_14_dias")) + out) or [lines._nada("Nada acaba nos próximos 14 dias")]


def _orcamento(t):
    """Orçamento × realizado (GerencIA): o gasto do mês de cada categoria contra a média dos 3 meses fechados (as barras)."""
    aps = lines._casa_apps(t)
    if aps is None:
        return []
    g = indicadores.orcamento(aps)
    if not g:
        return lines._sem_estes(indicadores.mudos(t, "orcamento_realizado")) or [lines._nada("Sem os gastos dos meses no GerencIA")]
    return lines._com_mais([{"nome": x["titulo"], "valor": f"{x['texto_realizado']} de {x['texto_orcamento']}", "n": x["realizado"],
             **({"tom": "atrasado"} if x.get("acima") else {})} for x in g["linhas"]])


def _itens(t, app, ids, nada):
    """As linhas dos números de um app (na ordem de ids); o ruim, em vermelho."""
    aps = lines._casa_apps(t)
    if aps is None:
        return []
    a = next((x for x in aps if x.get("app") == app), None)
    if not a:
        return []
    por = {x["id"]: x for x in a.get("itens") or [] if isinstance(x, dict) and x.get("id")}
    out = [{"nome": por[i]["titulo"], "valor": indicadores._fmt(por[i].get("valor"), por[i].get("unidade") or ""),
            **({"tom": "atrasado"} if por[i].get("sinal") == "ruim" else {})} for i in ids if i in por]
    return out if any(l.get("tom") for l in out) else [*out, lines._nada(nada)] if out else []


def _pendencias(t):
    return _itens(t, "resolvia", ("atrasados", "vencem_hoje", "paradas_30d", "pendentes"), "Nada atrasado")


def _paradas_mem(t):
    return _itens(t, "memoria", ("dias_sem_escrever", "blocos_parados_60d", "checklists_abertos_30d", "abrem_sem_escrita"), "As anotações estão em dia")


def _puladas(texto):
    """Mais puladas e esquecidas: o cronologia_rotinas_esquecidas (JSON; sem nenhuma, a frase)."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    d = house._json_de(texto)
    if not isinstance(d, dict):
        return [lines._nada("Nenhuma rotina esquecida")]
    out = [{"nome": str(x.get("nome") or ""), "valor": f"pulada {x.get('puladas')} de {x.get('vezes')}" if x.get("vezes") else str(x.get("taxa") or ""),
            "tom": "atrasado", "cartao": {"ic": "rotina"}} for x in d.get("mais_puladas") or [] if isinstance(x, dict)]
    out += [{"nome": str(x.get("nome") or ""), "valor": str(x.get("atraso") or x.get("ultima_vez") or "")[:40], "cartao": {"ic": "rotina"}}
            for x in d.get("esquecidas") or [] if isinstance(x, dict)]
    return lines._com_mais(out) or [lines._nada("Nenhuma rotina esquecida")]


def _novidades_jogos(texto):
    """Novidades dos jogos: o odisseia_novidades (em texto): o jogo e a novidade, as novas primeiro."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    jogo, novas, velhas = "", [], []
    for linha in texto.splitlines():
        if linha.startswith("- "):
            jogo = linha[2:].split(" (")[0].strip()
        elif linha.startswith("  · ") and jogo:
            s = linha[4:]
            nova = s.startswith("[nova] ")
            cab, _, resto = s.removeprefix("[nova] ").partition(": ")
            titulo = resto.split(" (fonte:")[0].split(". ")[0].strip()
            (novas if nova else velhas).append({"nome": f"{jogo} · {titulo}"[:80], "valor": ("Nova · " if nova else "") + cab.strip()[:40],
                                               "cartao": {"ic": "jogo"}})
    return lines._com_mais(novas + velhas) or [lines._nada("Nada novo dos jogos")]


TOTAL_MES_RE = re.compile(rf"^Gastos de (.+?): ({lines._BRL}); de (.+?): ({lines._BRL})(?:, ([+−])(\d+)%)?\.")
SUBIU_RE = re.compile(rf"^- (.+?): ({lines._BRL}) \(antes ({lines._BRL}); \+({lines._BRL})(?:, \+(\d+)%)?\)$")


def _subiram(texto):
    """Gastos que subiram: o gerencia_comparar_meses (GerencIA 1.96.0, em texto; sem argumentos, este mês contra o anterior,
    os dois até o dia de hoje): o total do mês e as categorias que mais subiram, em vermelho, com quanto a mais."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    ls = texto.splitlines()
    m = TOTAL_MES_RE.match(ls[0])
    if not m:
        return []
    if "Nenhum gasto nos dois" in ls[0]:
        return [lines._nada("Nenhum gasto nos dois meses")]
    out = [{"nome": "Este mês" + (" até hoje" if "(até o dia" in m[1] else ""), "valor": m[2] + (f" · {m[5]}{m[6]}%" if m[5] else ""),
            "destaque": True}]
    for s in (SUBIU_RE.match(x) for x in ls[1:]):
        if s and len(out) < catalog.MAX_SENSORES:
            out.append({"nome": s[1], "valor": f"+{s[4]}" + (f" · +{s[5]}%" if s[5] else "") + f" · antes {s[3]}", "tom": "atrasado",
                        "n": round(lines._brl_n(s[4]) or 0, 2)})
    return out if len(out) > 1 else [*out, lines._nada("Nenhuma categoria subiu")]


PRECOS_RE = re.compile(r"^(\d+) ite(?:m|ns) da lista com histórico de preços; (\d+) abaixo da média hoje")
PRECO_RE = re.compile(rf"^- (.+?): ({lines._BRL})(?: \((.+?)\))?, (?:na média|(\d+)% (abaixo|acima) da média) de \d+ dias? \(")


def _precos(texto):
    """Preço subiu ou caiu: o economia_historico_precos sem produto (EconomIA 1.58.0, em texto): os itens da lista com o preço
    de hoje contra a média dos dias guardados. Os que mais caíram (verde) e os que mais subiram (vermelho), depois os na média."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    if texto.startswith("Ainda não há"):
        return [{"nome": "Ainda juntando os preços", "valor": "o EconomIA guarda o menor preço a cada busca"}]
    caiu, subiu, igual = [], [], []
    for m in (PRECO_RE.match(x) for x in texto.splitlines()):
        if not m:
            continue
        loja = f" · {m[3]}" if m[3] else ""
        if m[5]:
            (caiu if m[5] == "abaixo" else subiu).append({"nome": m[1], "valor": f"{m[2]} · {m[4]}% {m[5]} da média{loja}",
                                                          "tom": "hoje" if m[5] == "abaixo" else "atrasado", "cartao": {"ic": "compras"}})
        else:
            igual.append({"nome": m[1], "valor": f"{m[2]} · na média{loja}", "cartao": {"ic": "compras"}})
    if not caiu + subiu + igual:
        return []
    c = PRECOS_RE.match(texto)
    total, abaixo = (int(c[1]), int(c[2])) if c else (len(caiu + subiu + igual), len(caiu))
    corpo = caiu[:4] + subiu[::-1][:4]  # a ferramenta vem do que mais caiu ao que mais subiu
    corpo = (corpo + igual)[:catalog.MAX_SENSORES - 1]
    return [{"nome": "Abaixo da média hoje", "valor": f"{abaixo} de {total}", "destaque": True}, *corpo]


REPOR_RE = re.compile(r"^- (.+?)(?: \((?:remédio do CronologIA|consumível do InventarIA)\))?: [^;]+; "
                      r"(?:(na hora de repor)|volta em (\d{2}/\d{2}/\d{4}))")
LOJA_RE = re.compile(rf"^- (.+?): (\d+) ite(?:m|ns), ({lines._BRL})")


def _compras_semana(repor, roteiro, hoje=None):
    """Compras da semana: a Reposição do EconomIA (o economia_reposicao, em texto), o que está na hora de repor (vermelho) e o
    que volta nos próximos 7 dias; e, em cima, o Roteiro (o economia_roteiro): a loja onde a lista sai mais barata e quanto
    economiza contra a mais cara com os mesmos itens."""
    if not any(isinstance(t, str) and t.strip() for t in (repor, roteiro)):
        return []
    hoje = hoje or datetime.date.today()
    out = []
    lojas = [m for m in (LOJA_RE.match(x) for x in str(roteiro or "").splitlines()) if m]
    if lojas:
        melhor = lojas[0]  # o Roteiro vem da que tem mais itens e, entre elas, a de menor total
        mais_cara = max((m for m in lojas if m[2] == melhor[2]), key=lambda m: lines._brl_n(m[3]) or 0)
        eco = (lines._brl_n(mais_cara[3]) or 0) - (lines._brl_n(melhor[3]) or 0)
        out.append({"nome": f"Mais barato: {melhor[1]}", "valor": melhor[3] + (f" · economiza {lines._reais(eco)}" if eco >= 0.01 else ""),
                    "destaque": True})
    agora, semana = [], []
    for m in (REPOR_RE.match(x) for x in str(repor or "").splitlines()):
        if not m:
            continue
        if m[2]:
            agora.append({"nome": m[1], "valor": "na hora de repor", "tom": "atrasado", "cartao": {"ic": "repor"}})
            continue
        try:
            d = datetime.datetime.strptime(m[3], "%d/%m/%Y").date()
        except ValueError:
            continue
        if (d - hoje).days <= 7:
            semana.append({"nome": m[1], "valor": f"volta {lines._dia_curto(d.isoformat(), hoje)}", "cartao": {"ic": "repor"}})
    out += (agora + semana) or ([lines._nada("Nada para repor nesta semana")] if str(repor or "").strip() else [])
    return lines._com_mais(out) if out else [lines._nada("Nada para comprar nesta semana")]


FERIADO_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}) \([^)]*\): (.+)$")
FOLGA = {0: "fim de semana de 3 dias", 4: "fim de semana de 3 dias", 1: "ponte na segunda", 3: "ponte na sexta", 2: "no meio da semana",
         5: "cai no sábado", 6: "cai no domingo"}


def _feriados(texto, hoje=None):
    """Feriados e pontes: o cronologia_feriados (CronologIA 1.190.0, em texto: «AAAA-MM-DD (dia): nome»): os próximos e o que
    dão de folga. Na segunda ou na sexta, o fim de semana de 3 dias, e na terça ou na quinta, a ponte, em verde; no meio da
    semana e no fim de semana, sem cor."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    hoje = hoje or datetime.date.today()
    out = []
    for m in (FERIADO_RE.match(x.strip()) for x in texto.splitlines()):
        try:
            d = datetime.date.fromisoformat(m[1]) if m else None
        except ValueError:
            d = None
        if d is None or d < hoje:
            continue
        k, wd = (d - hoje).days, d.weekday()
        quando = "hoje" if k == 0 else "amanhã" if k == 1 else f"{catalog.DIAS_CURTOS[wd].lower()} {d:%d/%m}"
        out.append({"nome": m[2], "valor": f"{quando} · {FOLGA[wd]}", **({"tom": "hoje"} if wd in (0, 1, 3, 4) else {}), "cartao": {"ic": "evento"}})
    return out[:catalog.MAX_SENSORES] or [lines._nada("Nenhum feriado nacional à vista")]


CASA_Q = {"piorou": _piorou, "acaba": _acaba, "orcamento": _orcamento, "pendencias": _pendencias, "paradas_mem": _paradas_mem}


def _beneficios(texto):
    """Benefícios: a parte «Benefícios (nome | de onde | o que é | situação):» do gerencia_beneficios (em texto): o que sobra de cada um e até quando
    (25/12/2027; o GerencIA manda 2027-12-25); o vencido em vermelho."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    out, dentro = [], False
    for linha in texto.splitlines():
        t = linha.strip()
        if t.startswith("Benefícios ("):
            dentro = True
            continue
        if not t or t.endswith("):"):
            dentro = False
            continue
        p = [x.strip() for x in t.split(" | ")]
        if dentro and len(p) >= 4 and p[0]:
            venc = "(vencido)" in p[3]
            sobra = re.sub(r"\b(\d{4})-(\d\d)-(\d\d)\b", r"\3/\2/\1", p[3].replace(" (vencido)", ""))
            out.append({"nome": p[0], "valor": sobra, **({"tom": "atrasado"} if venc else {}), "cartao": {"ic": "beneficio"}})
    return lines._com_mais(out) or [lines._nada("Nenhum benefício")]


def _fora_padrao(texto):
    """Gastos fora do padrão: o gerencia_fora_do_padrao (em texto): o mais caro que o costume (com o quanto a mais), o que parece
    repetido e a compra grande."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    out = []
    for linha in texto.splitlines():
        m = re.match(r"^- (.+): (R\$ .+|\d+ vezes de .+)$", linha.strip())
        if not m:
            continue
        pct = re.search(r"\+(\d+)%\)", m.group(2))
        out.append({"nome": m.group(1), "valor": m.group(2).split(" (")[0] + (f" · +{pct.group(1)}%" if pct else ""), "cartao": {"ic": "aviso"}})
    return lines._com_mais(out) or [lines._nada("Nada fora do padrão")]


def _cupons(texto):
    """Cupons: o economia_cupons (em texto: «- Loja: benefício (código X) (condição) até dd/mm/aaaa»): a loja, o desconto, o
    código e a validade."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    out = []
    for linha in texto.splitlines():
        m = re.match(r"^- ([^:]+): (.+)$", linha.strip())
        if not m:
            continue
        loja, resto = m.groups()
        cod, ate = re.search(r"\(código ([^)]+)\)", resto), re.search(r" até (\d{2}/\d{2})(?:/\d{4})?", resto)
        ben = re.split(r" \(| até \d{2}/|, guardado pela pessoa", resto)[0].strip()
        out.append({"nome": f"{loja.strip()} · {ben}", "valor": " · ".join(x for x in (cod.group(1) if cod else "", f"até {ate.group(1)}" if ate else "") if x),
                    "cartao": {"ic": "beneficio"}})
    return lines._com_mais(out) or [lines._nada("Nenhum cupom válido")]


def _comece(texto):
    """Por onde começar: o resolvia_comece_por_aqui (em texto: «- Tarefa (Lista; id …): motivo»): o que a IA do ResolvIA já
    escolheu, com a lista de cada uma (sem pedir de novo: não gasta a IA)."""
    if not isinstance(texto, str) or not texto.strip():
        return []
    out = []
    for linha in texto.splitlines():
        m = re.match(r"^- (.+?) \(([^;()]+); id [^)]*\)(?:: .*)?$", linha.strip())
        if m:
            out.append({"nome": m.group(1), "valor": m.group(2), "cartao": {"ic": "tarefa"}})
    t = texto.strip()
    vazio = "Tudo feito" if "já foram feitas" in t else "Nenhuma tarefa pendente" if t.startswith("Nenhuma tarefa") else "Nada escolhido ainda"
    return lines._com_mais(out) or [lines._nada(vazio)]


SEM_NA_SEMANA = ("Remédio", "Rotina da casa")  # os modelos da CronologIA que já estão na Agenda de hoje, todo dia


def _semana(texto, hoje=None):
    """Próximos 7 dias: os eventos da agenda da CronologIA (o cronologia_agenda sem período: de hoje a 7 dias, em JSON) a partir
    de amanhã, sem os remédios e as rotinas, pelo dia e pela hora."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("eventos"), list):
        return []
    hoje = hoje or datetime.date.today()
    evs = sorted((e for e in d["eventos"] if isinstance(e, dict) and e.get("titulo") and str(e.get("data") or "") > hoje.isoformat()
                  and e.get("modelo") not in SEM_NA_SEMANA),
                 key=lambda e: (str(e.get("data")), not e.get("dia_todo"), str(e.get("inicio") or "")))
    if not evs:
        return [lines._nada("Nada marcado nos próximos dias")]
    return lines._com_mais([{"nome": str(e["titulo"]), "valor": lines._dia_curto(e["data"], hoje) + ("" if e.get("dia_todo") or not e.get("inicio") else f" · {e['inicio']}"),
                       "cartao": {"ic": "evento"}} for e in evs])


def _quero(tipo, vazio):
    """Quero jogar e Quero ler: o odisseia_buscar com o tipo (em texto: «- id | Nome (ano) · jogo · quero jogar» ou, no livro,
    «… · livro · quero ler · Autor»): o nome e o ano (no livro, o autor)."""
    def ler(texto):
        if not isinstance(texto, str):
            return []
        out = []
        for linha in texto.splitlines():
            linha = linha.strip()
            if not linha.startswith("- ") or " | " not in linha:
                continue
            partes = [p.strip() for p in linha[2:].split(" | ", 1)[1].split(" · ")]
            if len(partes) < 2 or partes[1] != tipo:
                continue
            m = re.match(r"^(.*?)\s*\((\d{4})\)$", partes[0])
            extra = partes[3] if tipo == "livro" and len(partes) > 3 else (m.group(2) if m else "")
            out.append({"nome": m.group(1) if m else partes[0], "valor": extra, "cartao": {"ic": tipo}})
        return out[:catalog.MAX_SENSORES] or ([lines._nada(vazio)] if texto.strip() else [])
    return ler


# ---------- Atenção agora (atrasados de todos os apps) e Amados e odiados (InventarIA) ----------
def _atencao(apps):
    """Só o que está atrasado agora em CronologIA, GerencIA, ResolvIA e InventarIA (tom == 'atrasado'). O que está ligado e não respondeu
    (correria:mudos) fica dito: sem ele, «Tudo em dia agora» e o total enganavam."""
    if not isinstance(apps, dict):
        return []
    fontes = (("cronologia", "CronologIA"), ("gerencia", "GerencIA"), ("resolvia", "ResolvIA"), ("inventario", "InventarIA"))
    mudos = [nome for k, nome in fontes if k in (apps.get("correria:mudos") or {})]
    if not mudos and not any(isinstance(apps.get(k), dict) for k, _ in fontes):
        return []
    achados, mais = [], False
    for chave, nome_app in fontes:
        v = apps.get(chave)
        if not isinstance(v, dict):
            continue
        mais = mais or lines._cortou(v, atrasadas=True)
        for l in v.get("linhas") or []:
            if not isinstance(l, dict) or not l.get("texto") or l.get("tom") != "atrasado":
                continue
            det = str(l.get("detalhe") or "").strip()
            valor_txt = f"{det} · {nome_app}" if det else nome_app
            achados.append({
                "nome": str(l["texto"]),
                "valor": valor_txt,
                "tom": "atrasado",
                **({"cartao": {"ic": l["tipo"]}} if l.get("tipo") in catalog.IC_TIPO else {}),
            })
    aviso = [lines._nada(lines.nao_respondeu(mudos))] if mudos else []
    if not achados:
        return aviso or [lines._nada("Tudo em dia agora")]
    total = len(achados)
    linhas = [{"nome": "Pedem atenção agora", "valor": ("pelo menos " if mais else "") + f"{total} atrasado" + ("s" if total != 1 else ""),
               "destaque": True, "tom": "atrasado"}, *aviso]
    vagas = catalog.MAX_SENSORES - len(linhas)
    linhas += achados[:vagas]
    if total > vagas:
        linhas[-1] = {"nome": f"E mais {total - vagas + 1}", "valor": "", "tom": "atrasado"}
    return linhas


def _amados(texto):
    """Amados e odiados do InventarIA (inventario_amados_e_odiados em JSON): verdes os amados, vermelhos os odiados."""
    d = house._json_de(texto)
    if d is None:
        return []
    amados, odiados = [], []
    for it in d.get("amados") or []:
        if isinstance(it, dict) and it.get("nome") and not it.get("arquivado"):
            amados.append((str(it["nome"]), str(it.get("por_que") or "").strip()))
    for it in d.get("marcas_e_produtos_amados") or []:
        if isinstance(it, dict) and it.get("nome"):
            amados.append((str(it["nome"]), str(it.get("por_que") or "").strip()))
    for it in d.get("odiados") or []:
        if isinstance(it, dict) and it.get("nome") and not it.get("arquivado"):
            odiados.append((str(it["nome"]), str(it.get("por_que") or "").strip()))
    for it in d.get("marcas_e_produtos_odiados") or []:
        if isinstance(it, dict) and it.get("nome"):
            odiados.append((str(it["nome"]), str(it.get("por_que") or "").strip()))
    if not amados and not odiados:
        return [lines._nada("Nenhum item amado ou odiado ainda")]
    resumo = []
    if amados:
        resumo.append(f"{len(amados)} amado" + ("s" if len(amados) != 1 else ""))
    if odiados:
        resumo.append(f"{len(odiados)} odiado" + ("s" if len(odiados) != 1 else ""))
    linhas = [{"nome": "Gostos da casa", "valor": " · ".join(resumo), "destaque": True}]
    vagas = catalog.MAX_SENSORES - 1
    n_am = min(len(amados), max(vagas - len(odiados), vagas // 2 + 1))
    n_od = min(len(odiados), vagas - n_am)
    for nome, por in amados[:n_am]:
        linhas.append({"nome": nome, "valor": f"Amado · {por}" if por else "Amado", "tom": "hoje", "cartao": {"ic": "consumivel"}})
    for nome, por in odiados[:n_od]:
        linhas.append({"nome": nome, "valor": f"Odiado · {por}" if por else "Odiado", "tom": "atrasado", "cartao": {"ic": "aviso"}})
    return linhas


def _por_fazer(v):
    """InventarIA: por fazer: quantas notas faltam lançar e quantas novidades ninguém leu (o por_fazer que o
    limpar_agora do server.py tira do agora do InventarIA), cada número com os dois primeiros nomes. Um recall no meio das
    novidades deixa o número em vermelho. Os dois em zero, uma linha só; o app fora, nenhuma."""
    if not isinstance(v, dict):
        return []
    out = []
    for k, nome, icone in (("notas", "Notas por lançar", "nota"), ("novidades", "Novidades", "novidade")):  # os dois nomes cabem numa linha no quadrinho do celular
        x = (v.get("por_fazer") or {}).get(k)
        if not x:
            continue
        nomes, n = x.get("nomes") or [], x["n"]
        # um nome só, ou dois; com mais, os que couberam e quantos faltam
        quem = "" if not nomes else " e ".join(nomes) if n <= len(nomes) else f"{', '.join(nomes)} e mais\u00a0{n - len(nomes)}"
        out.append({"nome": nome, "valor": f"{n} · {quem}" if quem else str(n), **({"tom": "atrasado"} if x.get("recall") else {}),
                    "cartao": {"ic": "recall" if x.get("recall") else icone, "grande": str(n), **({"pequeno": quem} if quem else {})}})
    return out or [dict(lines._nada("Notas e novidades"), valor="Em dia")]
