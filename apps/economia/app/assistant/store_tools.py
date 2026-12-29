"""Ferramentas: lojas, cupons e clubes."""
import secrets

from services import spending_limit
from ai import search_prompts
from assistant import common
from data import config, export
from helpers import dates, money, text_economia as text
from integrations import google_routes, postal_code, serpapi, store_rating, tomtom
from search import silent_stores
from services import month_limit, offers, restock
import settings
from stores import names, site_age, store_list
from assistant import schema


def _aplicar_loja(cfg, rede, ativa, manter=False, mkt=None):
    """Mais › Lojas: inativa, a rede vai para lojas.ignorar; ativa, sai de lá (e, a de fora do raio, fica em lojas.manter).
    A loja online (mkt, o id dela) sai das marcadas e volta para elas, como na tela: deixada pelo CorrerIA, a busca seguia nela."""
    lj = cfg.setdefault("lojas", {})
    ign = [r for r in lj.get("ignorar") or [] if r != rede]
    man = [r for r in lj.get("manter") or [] if r != rede]
    if mkt:
        cfg["online"] = dict(cfg.get("online") or {}, marketplaces=[m for m in search_prompts.mkts_marcados(cfg) if m != mkt] + ([mkt] if ativa else []))
        if ativa:  # como o marcaMkt da página: as linhas da loja saem das escondidas, menos a loja dentro do iFood ou do Rappi
            ign = [r for r in ign if not str(r).startswith("onli-") or names.mkt_id(str(r)[5:].replace("-", " ")) != mkt or str(r).startswith(("onli-ifood-", "onli-rappi-"))]
    if not ativa:
        ign.append(rede)
    elif manter and not mkt:
        man.append(rede)
    lj["ignorar"], lj["manter"] = ign, man


def _ferr_lojas(a, cfg, of):
    info, acompanha = export.redes_acompanhadas(cfg, of)
    cat = a.get("categoria") if a.get("categoria") in schema.CATS_CORRERIA else None
    if not info:
        return "Nenhuma loja: a primeira busca do EconomIA é que acha as lojas perto do CEP. Comece uma com economia_buscar_agora."
    ativas, inativas, mudas = [], [], silent_stores.sem_resposta()
    for rid, i in sorted(info.items(), key=lambda x: (str(x[1]["tipo"]), x[1]["dist"] is None, x[1]["dist"] or 0, text.norm(x[1]["nome"]))):
        if cat and i["cat"] != cat:
            continue
        linha = f'- {i["nome"]} ({i["tipo"]}' + (f', {str(round(i["dist"], 1)).replace(".", ",")} km' if money.numero(i["dist"]) else "") + ")"
        if acompanha(rid) and text.norm(i["nome"]) in mudas:
            linha += f": sem resposta desde {dates.br_data(mudas[text.norm(i['nome'])])[:5]}"
        (ativas if acompanha(rid) else inativas).append(linha)
    nenhuma = cat in (None, "online") and "online" in (cfg.get("categorias") or settings.CATEGORIAS) and not search_prompts.mkts_marcados(cfg)
    if not ativas and not inativas:
        return search_prompts.SEM_LOJA_ONLINE if nenhuma else "Nenhuma loja desse tipo na última busca."
    return "\n".join([f"Acompanhadas ({len(ativas)}):"] + (ativas or ["- nenhuma"]) + ([f"Inativas ({len(inativas)}):", *inativas] if inativas else [])
                     + ([search_prompts.SEM_LOJA_ONLINE] if nenhuma else []))


def _ferr_mudar_loja(a, cfg, of):
    nome = " ".join(str(a.get("loja") or "").split())[:80]
    if not nome:
        raise schema.ErroFerramenta('Falta "loja": o nome da loja, como em economia_lojas.')
    if not isinstance(a.get("acompanhar"), bool):
        raise schema.ErroFerramenta('Falta "acompanhar": true (volta a acompanhar) ou false (deixa de acompanhar).')
    info, acompanha = export.redes_acompanhadas(cfg, of)
    n, fora = text.norm(nome), {}

    def acha():
        return [r for r, i in info.items() if text.norm(i["nome"]) == n] or [r for r, i in info.items() if n in text.norm(i["nome"])]
    achadas = acha()
    if not achadas and "online" in (cfg.get("categorias") or settings.CATEGORIAS):
        # A loja online que a última busca não trouxe: a desmarcada sai da busca, e o CorrerIA precisa achá-la para voltar
        fora = {"onli-" + text.slug(m, 30): {"nome": m, "tipo": "Online", "cat": "online", "dist": None, "loja": False, "regional": False} for m in store_list.MARKETPLACES.values()}
        info.update(fora)
        achadas = acha()
    if not achadas:
        raise schema.ErroFerramenta(f'Não achei a loja "{nome}". Veja os nomes em economia_lojas.')
    if len(achadas) > 1:
        raise schema.ErroFerramenta("Mais de uma loja com esse nome: " + ", ".join(sorted(info[r]["nome"] for r in achadas)[:8]) + ".")
    rede, quer = achadas[0], a["acompanhar"]
    if acompanha(rede) == quer:
        return f'{info[rede]["nome"]} já {"é acompanhada" if quer else "está inativa"}.', None
    mkt = names.mkt_id(info[rede]["nome"]) if info[rede]["cat"] == "online" else None
    _aplicar_loja(cfg, rede, quer, manter=True, mkt=mkt)
    if quer and not fora and not export.redes_acompanhadas(cfg, of)[1](rede):
        raise schema.ErroFerramenta(f'{info[rede]["nome"]} não volta por aqui: o tipo de loja dela está desligado (Configurações › Casa) ou a opção dela em Mais › Lojas › Online.')
    return (f'{info[rede]["nome"]}: ' + ("acompanhada de novo; " + ("os preços dela vêm na próxima busca." if fora else "as ofertas e os preços dela voltam.")
                                       if quer else "inativa; as ofertas e os preços dela saem.")), \
        dict({"tipo": "loja", "produto": info[rede]["nome"], "rede": rede, "ativa": quer, "manter": True}, **({"mkt": mkt} if mkt else {}))


def _ferr_cupons(a, cfg, of):
    _, cupons = offers._ofertas_vivas(cfg, of)
    if not cupons:
        return "Nenhum cupom válido nas lojas acompanhadas."
    return "\n".join(["Cupons válidos:"] + [
        f'- {k["_loja"]}: {k["beneficio"]}' + (f' (código {k["codigo"]})' if k.get("codigo") else "") + (f' ({k["condicao"]})' if k.get("condicao") else "")
        + (f' até {dates.br_data(k["valido_ate"])}' if dates.data_ok(k.get("valido_ate")) else "") + (", guardado pela pessoa" if k.get("_meu") else "")
        for k in cupons[:20]])


def _ferr_roteiro(a, cfg, of):
    """O Roteiro: as lojas acompanhadas e o total da lista em cada uma (a conta da melhor loja). Só o que falta comprar, como na tela."""
    ordem, n, info = offers.totais_por_loja(cfg, of, so_falta=True)
    _, acompanha = export.redes_acompanhadas(cfg, of)
    lojas = [r for r in info if acompanha(r)]
    if not lojas:
        return "Nenhuma loja acompanhada. Veja as lojas em economia_lojas."
    linhas = ["Lojas acompanhadas: " + "; ".join(
        info[r]["nome"] + (f' ({str(round(info[r]["dist"], 1)).replace(".", ",")} km)' if isinstance(info[r]["dist"], (int, float)) else "") for r in lojas) + "."]
    todos = sum(1 for i in cfg.get("lista") or [] if config.nome_item(i))
    if not ordem:
        linhas.append("A lista de compras está vazia." if not todos else "Tudo comprado." if not n else
                      "Nenhum item da lista tem preço nas lojas físicas. Para buscar os preços, use economia_buscar_agora.")
        return "\n".join(linhas)
    descontos = [f'{info[r]["nome"]} {str(money.desconto_pct(cfg, r, info[r]["nome"])).replace(".", ",").removesuffix(",0")}%' for r in info if acompanha(r) and money.desconto_pct(cfg, r, info[r]["nome"])]
    linhas.append(f"Total {'do que falta comprar' if n < todos else 'da lista'} em cada loja física (de {n} {'item' if n == 1 else 'itens'}"
                  + (f"; {todos - n} já {'comprado' if todos - n == 1 else 'comprados'} fora da conta" if n < todos else "")
                  + "; com a quantidade; o clube só onde é sócia"
                  + (f"; com o desconto fixo de {', '.join(descontos)}" if descontos else "") + "):")
    falta, nas = restock.nomes_para_comprar(cfg), {info[r]["nome"] for r in lojas}
    velho = any(p.get("visto") and p["loja"] in nas for i in export.dados_lista(cfg, of)[0] if text.norm(i["produto"]) in falta for p in i["precos"])
    linhas += [f'- {info[r]["nome"]}: {t["itens"]} {"item" if t["itens"] == 1 else "itens"}, {money.br_preco(t["total"])}' + (f' ({n - t["itens"]} sem preço nela)' if n > t["itens"] else "") for r, t in ordem[:15]]
    if velho:
        linhas.append("Alguns preços são de antes da última busca: o dia de cada um está em economia_lista.")
    lim = month_limit.limite_mercado(cfg)
    if lim.get("limite"):  # Quanto sobra do limite do mês
        linhas.append(spending_limit.texto(lim, lim["ate"], money.br_preco))
    # De carro, pelo TomTom ou pelo Routes do Google: a ida de cada loja e a melhor ordem das de menor total
    rl = google_routes.rotas_lojas(cfg, of)
    if rl:
        linhas.append("De carro, da casa até a loja (só a ida), pelo Google: "
                      + "; ".join(f'{info[r]["nome"]} {names._km_txt(rl[r]["km"])} km, {names._min_txt(rl[r]["min"])}' for r in lojas if r in rl) + ".")
    if google_routes.tem_rotas():
        top = [r for r, _ in ordem[:3] if r in rl or tomtom.key()]
        ro = google_routes.rota_roteiro(cfg, of, top) if len(top) > 1 else None
        if ro:
            top = ro["ordem"]
            linhas.append(f"Para passar nas {len(top)} de menor total, a melhor ordem: " + " › ".join(info[r]["nome"] for r in ro["ordem"])
                          + f', {names._km_txt(ro["km"])} km e {names._min_txt(ro["min"])}, ida e volta, de carro' + (f' ({ro["credito"]}).' if ro.get("credito") else '.'))
    if google_routes.erro_das_rotas():
        linhas.append(google_routes.erro_das_rotas())
    return "\n".join(linhas)


def _ferr_guardar_cupom(a, cfg, of):
    info, acompanha = export.redes_acompanhadas(cfg, of)
    loja = text.norm(a.get("loja") or "")
    redes = [r for r in info if acompanha(r)] or list(info)
    rede = next((r for r in redes if text.norm(info[r]["nome"]) == loja), None) or next((r for r in redes if loja and loja in text.norm(info[r]["nome"])), None)
    if not rede:
        nomes = ", ".join(sorted(info[r]["nome"] for r in redes)[:30]) or "nenhuma"
        raise schema.ErroFerramenta((f"Loja não encontrada: {a['loja']}." if str(a.get("loja") or "").strip() else "Falta a loja.") + f" As lojas acompanhadas: {nomes}.")
    ben = " ".join(str(a.get("beneficio") or "").split())[:120]
    if not ben:
        raise schema.ErroFerramenta("Falta o beneficio (o desconto).")
    ate = str(a.get("valido_ate") or "").strip() or None
    if ate and not dates.data_ok(ate):
        raise schema.ErroFerramenta("valido_ate: AAAA-MM-DD.")
    codigo = " ".join(str(a.get("codigo") or "").split())[:40] or None
    meus = cfg.setdefault("cupons_meus", [])
    if any(isinstance(k, dict) and k.get("rede") == rede and text.norm(k.get("beneficio")) == text.norm(ben) and (k.get("codigo") or None) == codigo for k in meus):
        raise schema.ErroFerramenta("Esse cupom já está guardado.")
    k = {"id": "meu-" + secrets.token_hex(4), "rede": rede, "beneficio": ben, "codigo": codigo, "condicao": " ".join(str(a.get("condicao") or "").split())[:160],
         "valido_ate": ate, "produto": " ".join(str(a.get("produto") or "").split())[:80], "criado": dates.hoje_br()}
    meus.append(k)
    return (f"Cupom guardado: {info[rede]['nome']}, {ben}" + (f" (código {codigo})" if codigo else "") + (f", até {dates.br_data(ate)}" if ate else "") + "."), \
        {"tipo": "cupom", "produto": ben, "cupom": k}


def _ferr_cep(a, cfg, of):
    """O endereço de um CEP (a BrasilAPI). Só o CEP mandado; sem cep, pede o CEP (antes
     devolvia o endereço da casa), e o da casa não vem marcado como tal."""
    cep = common._texto_arg(a, "cep", False, 20)
    if not cep:
        raise schema.ErroFerramenta("Qual CEP? Mande cep com os 8 números, como 01000-000. O CEP e o endereço da casa não saem do EconomIA.")
    if not postal_code.cep_digitos(cep):
        raise schema.ErroFerramenta("cep: os 8 números, como 01000-000.")
    g = postal_code.cep_endereco(cep)
    if g is None:
        return "A BrasilAPI não respondeu agora (sem internet?). Tente de novo daqui a pouco."
    if g.get("nada"):
        return f"O CEP {g['cep']} não existe na BrasilAPI. Confira os números."
    return f"CEP {g['cep']}: {postal_code.endereco_txt(g)}."


def _ferr_reclame(a, cfg, of):
    """Economia_reclame_aqui: a nota da loja, guardada por 30 dias ou perguntada agora ao SerpApi."""
    nome = " ".join(str(a.get("loja") or "").split())[:80]
    if len(text.norm(nome)) < 2:
        raise schema.ErroFerramenta("Mande o nome da loja.")
    try:
        r = store_rating.reclame_aqui(nome, common._link_da_loja(nome, cfg, of), a.get("site"))
    except serpapi.ErroSerpApi as e:
        raise schema.ErroFerramenta(str(e)) from e
    e = r["empresa"]
    if not e:
        return f"Não achei a loja {nome} no Reclame Aqui com certeza de que é ela."
    br = lambda n: f"{n:g}".replace(".", ",")  # noqa: E731
    partes = [e["reputacao"]] + ([f"nota {br(e['nota'])} de 10"] if e["nota"] is not None else [])
    if e["resolve"] is not None and e["reclamacoes"] != 0:
        partes.append(f"resolve {br(e['resolve'])}% das reclamações")
    if e["reclamacoes"] is not None:
        partes.append(f"{e['reclamacoes']} " + ("reclamação" if e["reclamacoes"] == 1 else "reclamações"))
    return f"{e['nome']}" + (f" ({e['site']})" if e["site"] else "") + " no Reclame Aqui: " + ", ".join(partes) + f". {e['link']}"


def _ferr_site(a, cfg, of):
    """Economia_site_da_loja: desde quando existe o site que a pessoa disse ou o da loja com esse nome."""
    nome, site = " ".join(str(a.get("loja") or "").split())[:80], store_rating.dominio_de(a.get("site"))
    if not site and len(text.norm(nome)) < 2:
        raise schema.ErroFerramenta("Mande o nome da loja ou o site dela.")
    try:
        r = site_age.site_desde(site) if site and site not in site_age.PLATAFORMAS else site_age.loja_desde(nome, a.get("site") or common._link_da_loja(nome, cfg, of))
    except site_age.SiteMudo as e:
        raise schema.ErroFerramenta(settings.com_motivo(site_age.SITE_MUDO, e)) from e
    if not r["desde"]:
        return f"Não consegui saber desde quando o site {'de ' + nome if nome else site} existe."
    return f"O site {r['site']} existe desde {dates.br_data(r['desde'])}" + (
        ": tem menos de 6 meses. Peça para a pessoa conferir bem a loja antes de comprar." if r["novo"] else ".")


def _ferr_clube(a, cfg, of):
    if not isinstance(a.get("ligado"), bool):
        raise schema.ErroFerramenta("ligado: true (a casa é do clube) ou false.")
    rede, nome = (a["_rede"], a["_rede"]) if a.get("_rede") else common._rede_por_nome(cfg, of, a.get("loja"), so_acompanhadas=False)
    clubes = cfg.setdefault("clubes", [])
    if a["ligado"] == (rede in clubes):
        return f"{nome}: o preço de clube já estava {'ligado' if a['ligado'] else 'desligado'}.", None
    if a["ligado"]:
        clubes.append(rede)
    else:
        clubes.remove(rede)
    return f"Preço de clube {'ligado' if a['ligado'] else 'desligado'}: {nome}.", common._refaz("clube", {"_rede": rede, "ligado": a["ligado"]}, nome)


def _ferr_desconto(a, cfg, of):
    """O Desconto da linha da loja em Mais › Lojas: {pct, como} em cfg.descontos, pela rede."""
    if a.get("_rede"):
        rede, nome = a["_rede"], a.get("_nome") or a["_rede"]
    else:
        try:
            rede, nome = common._rede_por_nome(cfg, of, a.get("loja"), so_acompanhadas=False)
        except schema.ErroFerramenta:
            nome = text.texto(a.get("loja"), 60)  # Vale para qualquer loja, também a que a busca ainda não trouxe
            if not nome or not text.norm(nome):
                raise
            rede = money.desc_chave(nome)
    ds = cfg.get("descontos")
    if not isinstance(ds, dict):
        ds = cfg["descontos"] = {}
    volta = {"_rede": rede, "_nome": nome}
    if a.get("tirar") is True:
        if not money.desconto_pct(cfg, rede, nome):
            return f"{nome} não tinha desconto fixo.", None
        ds.pop(rede, None)
        ds.pop(money.desc_chave(nome), None)
        return f"Sem desconto fixo: {nome}.", common._refaz("desconto_loja", dict(volta, tirar=True), nome)
    pct = a.get("pct")
    if isinstance(pct, bool) or not isinstance(pct, (int, float)) or not 0.5 <= pct <= 50:
        raise schema.ErroFerramenta("pct: o desconto em %, de 0,5 a 50 (5 para 5%).")
    pct = round(float(pct), 1)
    como = text.texto(a.get("como"), 40) or ""
    ds[rede] = {"pct": pct, **({"como": como} if como else {})}
    pct_txt = str(pct).replace(".", ",").removesuffix(",0")
    return f"Desconto fixo de {pct_txt}% em {nome}" + (f" ({como})" if como else "") + ": vale no mais barato e no roteiro.", \
        common._refaz("desconto_loja", dict(volta, pct=pct, como=como), nome)


def _ferr_apagar_cupom(a, cfg, of):
    k = text.norm(a.get("cupom") or "")
    meus = [c for c in cfg.get("cupons_meus") or [] if isinstance(c, dict)]
    achados = [c for c in meus if c.get("id") == a.get("cupom") or (k and (k in text.norm(c.get("beneficio")) or k == text.norm(c.get("codigo"))))]
    if a.get("loja"):
        info, _ = export.redes_acompanhadas(cfg, of)
        achados = [c for c in achados if text.norm(a["loja"]) in text.norm((info.get(c.get("rede")) or {}).get("nome") or c.get("rede") or "")]
    if not achados:
        raise schema.ErroFerramenta("Cupom não encontrado." + (" Os guardados: " + "; ".join(c.get("beneficio") or "" for c in meus[:15]) + "." if meus else " Nenhum cupom guardado."))
    if len(achados) > 1:
        raise schema.ErroFerramenta("Mais de um cupom: " + "; ".join(c.get("beneficio") or "" for c in achados[:8]) + ". Diga a loja ou o benefício inteiro.")
    c = achados[0]
    cfg["cupons_meus"] = [x for x in cfg.get("cupons_meus") or [] if not (isinstance(x, dict) and x.get("id") == c["id"])]
    return f"Cupom apagado: {c.get('beneficio')}.", common._refaz("apagar_cupom", {"cupom": c["id"]}, c.get("beneficio") or "cupom")
