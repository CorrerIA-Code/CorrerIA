"""Ferramentas: a Minha lista e a compra."""
import re
import secrets

from integrations import cmed
from assistant import common
from data import config, export
from helpers import dates, money, text
from integrations import inventory, purchases
from services import allergy, at_home, generics, list_sync, offers, popular_pharmacy, price_history, restock, shopping_list, spending
from stores import site_age
from assistant import schema


def _ferr_lista(a, cfg, of):
    itens, gerado = export.dados_lista(cfg, of)
    crus = {text.norm(config.nome_item(i)): i for i in cfg.get("lista") or [] if config.nome_item(i)}
    bases, gratis = offers._bases_da_lista(of), popular_pharmacy.de_graca_da_casa(cfg)
    casa = at_home.em_casa([i["produto"] for i in itens], cfg)["itens"]
    alerg = allergy.alergias(allergy._alerg_itens(cfg.get("lista") or []), cfg)["itens"]
    ritmo = price_history.baixas_da_casa(cfg)
    remedios = generics.genericos(allergy._alerg_itens(cfg.get("lista") or []), cfg, of)["itens"]
    falta = restock.falta_comprar(cfg)
    if not itens:
        return "A lista de compras está vazia."
    linhas = [f"Lista de compras ({len(itens)} itens)." + (f" Preços da última busca, de {dates.br_data(gerado[:10])}." if dates.data_ok(str(gerado or "")[:10]) else "")]
    # Com as listas prontas ligadas, em qual lista está cada item (sempre há uma lista padrão)
    prontas = {x["id"]: str(x["nome"]) for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")} \
        if (cfg.get("opcoes") or {}).get("listas") is True else None
    if prontas is not None:
        pad = config.lista_padrao(cfg)
        nomes_p = [f"{n} (padrão)" if pad and lid == pad["id"] else n for lid, n in prontas.items()]
        linhas.append("Listas prontas: " + (", ".join(nomes_p) + "." if nomes_p else "nenhuma. Crie uma com economia_nova_lista."))
    for i in itens:
        partes = []
        if prontas is not None:
            cru = crus.get(text.norm(i["produto"]))
            em = [prontas[x] for x in (cru.get("listas") or []) if x in prontas] if isinstance(cru, dict) else []
            partes.append("em " + " e ".join(em) if em else "sem lista")
        if i["mais_barato"]:
            # Os outros sem o mais barato e sem os à parte (antes, o à parte mais barato aparecia como outro), e o tamanho de sempre com o preço por
            # quilo, litro ou unidade
            mb, tam = i["mais_barato"], bases.get(text.norm(i["produto"]))
            outros = ", ".join(f'{p["loja"]} {money.br_preco(p["preco"])}{dates.visto_txt(p, " ")}' for p in [p for p in i["precos"] if p is not mb and not p.get("a_parte")][:2])
            partes.append(f'mais barato no {mb["loja"]}, {money.br_preco(mb["preco"])}{dates.visto_txt(mb)}' + (f" ({outros})" if outros else "")
                          + (f", {offers.tam_txt(tam)}" if tam else "") + (f" ({offers.por_medida_txt(mb['preco'], tam)})" if offers.por_medida_txt(mb["preco"], tam) else ""))
        elif not site_age.sites_novos_txt(i):
            partes.append("sem preço na última busca")
        if site_age.sites_novos_txt(i):
            partes.append(site_age.sites_novos_txt(i))
        if gratis.get(text.norm(i["produto"])):
            partes.append(popular_pharmacy.de_graca_txt(gratis[text.norm(i["produto"])]))
        b = ritmo.get(text.norm(i["produto"]))
        if b and (b["agora"] or b["esperar"]):
            partes.append("o preço está na baixa" if b["agora"] else "dá para esperar a próxima baixa")
        if remedios.get(i["produto"]):
            partes.append(cmed.frase(remedios[i["produto"]], money.br_preco))
        if casa.get(i["produto"]):
            partes.append(at_home.em_casa_txt(casa[i["produto"]]))
        if alerg.get(i["produto"]):
            partes.append(alerg[i["produto"]]["txt"].rstrip("."))
        if i["compras"]:
            n = len(i["compras"])
            partes.append(("comprado 1 vez" if n == 1 else f"comprado {n} vezes") + f', a última em {dates.br_data(i["compras"][-1])}'
                          + (f', a cada {i["compra_a_cada_dias"]} dias' if i["compra_a_cada_dias"] else ""))
        if text.norm(i["produto"]) not in falta:
            partes.append("já comprado")
        linhas.append(f'- {i["quantidade"]} × {i["produto"]}: ' if i["quantidade"] > 1 else f'- {i["produto"]}: ')
        linhas[-1] += "; ".join(partes) + common._prazo(crus.get(text.norm(i["produto"])))
    return "\n".join(linhas)


def _ferr_por(a, cfg, of):
    prod = common._texto_arg(a, "produto")
    k = text.norm(prod)
    lista = cfg.setdefault("lista", [])
    alvo = shopping_list._lista_pronta(a, cfg)
    ja = next((i for i in lista if text.norm(config.nome_item(i)) == k), None)
    if ja is not None:
        # O comprado nesta rodada volta a faltar, como no Pôr na lista da tela (poeNaSel)
        if alvo and isinstance(ja, dict) and (alvo["id"] not in (ja.get("listas") or []) or k in restock._comprados_da(alvo)):
            ja["listas"] = [x for x in ja.get("listas") or [] if x != alvo["id"]] + [alvo["id"]]
            shopping_list._volta_a_faltar(alvo, k)
            return f'Pus {ja["produto"]} na lista {alvo["nome"]}.', {"tipo": "lista", "produto": ja["produto"], "lista": alvo["id"]}
        return f"{config.nome_item(ja)} já está na lista" + (f' {alvo["nome"]}' if alvo else "") + ".", None
    hist = cfg.get("historico") or []
    h = next((x for x in hist if isinstance(x, dict) and text.norm(x.get("produto")) == k), None)
    item = {"produto": h["produto"] if h else prod, "compras": sorted(c for c in (h.get("compras") or []) if dates.data_ok(c)) if h else []}
    if h and h.get("ean"):
        item["ean"] = h["ean"]
    if h and h.get("foto"):
        item["foto"] = h["foto"]
    if h and h.get("similares") is True:
        item["similares"] = True
    if alvo:
        item["listas"] = [alvo["id"]]
    cfg["historico"] = [x for x in hist if x is not h]
    lista.append(item)
    n = len(item["compras"])
    return (f'Pus {item["produto"]} na lista' + (f' {alvo["nome"]}' if alvo else "") + (f", de volta do histórico com {n} compra(s)" if h and n else "")
            + ". O preço vem na próxima busca do app." + at_home._aviso_em_casa(item["produto"], cfg) + allergy._aviso_alergia(item, cfg)), {"tipo": "novo", "produto": item["produto"], "item": item}


def _ferr_tirar(a, cfg, of):
    i = shopping_list._indice_na_lista(cfg, common._texto_arg(a, "produto"))
    item = cfg["lista"].pop(i)
    if not isinstance(item, dict):
        item = {"produto": config.nome_item(item), "compras": []}
    hoje = dates.hoje_br()
    shopping_list.vai_pro_historico(cfg, item, hoje)
    return f'Tirei {item["produto"]} da lista. Ficou no histórico, com as compras.', {"tipo": "saiu", "produto": item["produto"], "data": hoje}


def _ferr_comprei(a, cfg, of, cons=None, avisar=None):
    """cons: os consumíveis do InventarIA, lidos antes; avisar: a lista onde vai o aviso ao InventarIA, mandado depois. O usar_ferramenta passa os
    dois, para não falar com o InventarIA (até 6 s) segurando a _cfg_trava; sem eles, tudo é feito aqui. Com outros, a compra de vários itens (o
    Comprar agora da tela) e o total dela."""
    if a.get("desfazer") is True:
        return _ferr_desfaz_compra(a, cfg, cons, avisar)
    outros = [" ".join(x.split()) for x in a["outros"] if isinstance(x, str) and x.strip()] if isinstance(a.get("outros"), list) else []
    total = a.get("total_pago")
    if not outros:
        if total is not None:
            raise schema.ErroFerramenta("total_pago é da compra de vários itens (outros). De um item só, preco_pago (o total dele) ou preco_cada (o de uma unidade).")
        return _comprei_um(a, cfg, cons, avisar)
    for k in ("preco_pago", "preco_cada", "quantidade", "dura_dias"):
        if a.get(k) is not None:
            raise schema.ErroFerramenta(f"{k} é de um item só. Com outros, o total_pago.")
    if total is not None:
        total = spending._valor_pago(total)
        if not total:
            raise schema.ErroFerramenta("total_pago: quanto custou a compra, um número maior que zero.")
    data = spending._data_da_compra(a)
    # os itens achados antes de anotar qualquer um: um nome que não está na lista não deixa a compra pela metade
    nomes = list(dict.fromkeys(config.nome_item(cfg["lista"][shopping_list._indice_na_lista(cfg, n)]) for n in [common._texto_arg(a, "produto"), *outros[:spending.PAGO_ITENS]]))
    textos, muds = [], []
    for n in nomes:
        t, mud = _comprei_um({"produto": n, "data": data}, cfg, cons, avisar)
        textos.append(t)
        if mud:
            muds.append(mud)
    if total:
        loja = " ".join(str(a.get("loja") or "").split())[:60]
        spending.gasto_registrar(data, loja, total, "compra")
        textos.append(f"Total da compra: {money.br_preco(total)}" + (f" ({loja})" if loja else "") + ".")
    return "\n".join(textos), muds or None


# O que o desfazer do comprei devolve: {nome (norm): {dia, rep, desde, con, dura_ate}}, como o de_la do _comprou_la. Só na memória: a tela do
# CorrerIA desfaz segundos depois; sem ele (o app reabriu no meio), só a compra sai
COMPREI_ANTES = {}


def _ferr_desfaz_compra(a, cfg, cons, avisar):
    """A compra de hoje marcada por engano. O item volta a faltar, e a Reposição e o consumível do InventarIA, a contar
    de antes, como o Desfazer da tela e o reabrir na lista do Home Assistant."""
    if any(a.get(k) is not None for k in ("data", "dura_dias", "preco_pago", "preco_cada", "quantidade", "loja", "outros", "total_pago")):
        raise schema.ErroFerramenta("desfazer vai só com o produto, e vale para a compra de hoje.")
    nome, hoje = config.nome_item(cfg["lista"][shopping_list._indice_na_lista(cfg, common._texto_arg(a, "produto"))]), dates.hoje_br()
    _, rep, con = list_sync._reabriu_la(cfg, {"de_la": COMPREI_ANTES}, text.norm(nome), hoje)
    if not shopping_list.reabre_item(cfg, nome, hoje) and not rep:
        return f"{nome} não tem compra de hoje.", None
    if con and avisar is not None:
        avisar.append(("desfazer", *con))
    elif con:
        inventory.inventario_desfazer(*con)
    return f"Desfeita a compra de {nome}: volta a faltar.", {"tipo": "reabriu", "produto": nome, "data": hoje, **({"repor": dict(rep)} if rep else {})}


def _inv_soube(rs):
    """O fim da frase da compra: o InventarIA já sabe ou, 1.153.6, a compra vai depois."""
    return next((f" {r['aviso']}" for r in rs if r.get("aviso")), " O InventarIA já sabe." if any(r.get("ok") for r in rs) else "")


def _comprei_um(a, cfg, cons, avisar):
    i = shopping_list._indice_na_lista(cfg, common._texto_arg(a, "produto"))
    hoje, data = dates.hoje_br(), spending._data_da_compra(a)
    total, preco, n = spending._preco_do_comprei(a, cfg["lista"][i])
    loja = " ".join(str(a.get("loja") or "").split())[:60]
    cada = purchases._dias_em_cada(a.get("dura_dias")) if a.get("dura_dias") is not None else None
    if a.get("dura_dias") is not None and not cada:  # antes de anotar o preço: a compra recusada não deixa nada
        raise schema.ErroFerramenta("dura_dias vale de 1 a 3650.")
    if total:  # o preço vale também para uma compra já anotada (a nota chegou depois). O gasto antes, como no pago_guardar
        spending.gasto_registrar(data, loja, total, "item", config.nome_item(cfg["lista"][i]))
        spending.anotar_pago(config.nome_item(cfg["lista"][i]), data, preco, loja)
    lista = cfg["lista"]
    if not isinstance(lista[i], dict):
        lista[i] = {"produto": config.nome_item(lista[i]), "compras": []}
    item = lista[i]
    compras = item.setdefault("compras", [])
    pagou = ""
    if total:
        peso = bool(n) and n != int(n)
        pagou = f" Pago: {money.br_preco(total)}"
        if preco != total:  # as contas à vista: quem disse o preço de um e ele entrou como o total vê e corrige
            pagou += (f" por {spending._qtd_txt(n)}{' kg' if peso else ''}" if n else "") + f", {money.br_preco(preco)} {'o quilo' if peso else 'cada'}"
        pagou += (f" ({loja})" if loja else "") + "."
    marcou = data == hoje and shopping_list.marca_comprado(cfg, item["produto"])
    if data in compras:
        return (f'A compra de {item["produto"]} em {dates.br_data(data)} já estava anotada.' + pagou,
                {"tipo": "compra", "produto": item["produto"], "data": data} if marcou else None)
    compras.append(data)
    compras.sort()
    volta = {"dia": hoje}  # O que o desfazer devolve
    # Como o Comprei hoje da tela: a Reposição do item (o igual ou o parecido) recomeça da compra, com a duração dita (dura_dias), e o consumível do
    # InventarIA volta a contar de hoje
    extra = ""
    reps = restock.itens_reposicao(cfg)
    con = None
    if restock.repor_ligado(cfg, "inventario") and data == hoje:
        if cons is None:
            cons = inventory.consumiveis_inventario()["itens"]
        con = (purchases.consumivel_de(item["produto"], cons) or {}).get("nome")
    r = purchases._repor_do_nome(cfg, reps, item["produto"])
    if not r and cada and len(reps) < 200:
        r = {"id": "r" + secrets.token_hex(4), "nome": con or item["produto"], "cada": 1, "unidade": "dia", "desde": data}
        if con:
            r["origem"] = "inventario"
        reps = [*reps, r]
    if r:
        r["id"] = r.get("id") or "r" + secrets.token_hex(4)
        volta.update(rep=r["id"], desde=r["desde"])
        r["desde"] = data
        if cada:
            r["cada"], r["unidade"] = cada[0], restock.REPOR_ARG[cada[1]]
        cfg["reposicao"] = reps
        extra = f" Na Reposição, {r['nome']} volta em {dates.br_data(restock.repor_proxima(r))}."
    if con:
        volta.update(con=con, dura_ate=next((c.get("dura_ate") or "" for c in cons if c["nome"] == con), ""))
        dias = int(a["dura_dias"]) if cada else None
        if avisar is not None:
            avisar.append((con, dias))
        else:
            extra += _inv_soube([inventory.inventario_comprado(con, dias)])
    mud = {"tipo": "compra", "produto": item["produto"], "data": data}
    if r:
        mud["repor"] = dict(r)
    if data == hoje:
        COMPREI_ANTES[text.norm(item["produto"])] = volta
    return (f'Anotei a compra de {item["produto"]} em {dates.br_data(data)}' + common._prazo(item) + "." + pagou + extra), mud


def _ferr_por_acabando(a, cfg, of, cons=None):
    """O Pôr todos na lista dos cartões Para repor e Acabando no InventarIA do Agora, de uma vez: o que está para repor
    (repor_no_agora) e ainda não está na lista (a contagem recomeça de hoje, como no Pôr na lista da tela) e os consumíveis do InventarIA
    que acabaram ou acabam em até 7 dias, na lista dita ou na padrão (o _ferr_por de cada um). `cons`: os consumíveis lidos
    fora da _cfg_trava; o diário guarda os nomes (`_nomes`, `_repor`), para refazer sem ler o InventarIA de novo."""
    de = text.norm(str(a.get("de") or "tudo"))
    if de not in ("tudo", "reposicao", "inventario"):
        raise schema.ErroFerramenta("de vale tudo, reposicao ou inventario.")
    alvo, hoje = shopping_list._lista_pronta(a, cfg), dates.hoje_br()
    if isinstance(a.get("_nomes"), list):  # refeito pelo diário, na configuração de uma página com a revisão de antes
        nomes, repor = [str(x) for x in a["_nomes"]], {str(x) for x in a.get("_repor") or []}
    else:
        na = restock._nomes_na_lista(cfg, alvo)
        vez = sorted((r for r in restock.itens_reposicao(cfg) if restock.repor_no_agora(r, hoje)), key=lambda r: (restock.repor_proxima(r), text.norm(r["nome"])))
        rep = [r for r in vez if text.norm(r["nome"]) not in na] if de != "inventario" else []
        pula = na | (restock._nomes_das_vezes(vez) if de == "tudo" else set())
        inv = [c for c in restock.consumiveis_acabando(cfg, cons) if text.norm(c["nome"]) not in pula] if de != "reposicao" else []
        nomes, repor = [], {r["id"] for r in rep if r.get("id")}
        for n in [r["nome"] for r in rep] + [c["nome"] for c in inv]:
            if text.norm(n) not in {text.norm(x) for x in nomes}:
                nomes.append(n)
    if not nomes:
        onde = {"reposicao": "para repor", "inventario": "acabando no InventarIA"}.get(de, "para repor nem acabando no InventarIA")
        return f"Nada {onde} fora da lista" + (f' {alvo["nome"]}' if alvo else "") + ".", None
    for n in nomes:
        _ferr_por(dict({"produto": n}, **({"lista": alvo["nome"]} if alvo else {})), cfg, of)
    for r in restock.itens_reposicao(cfg):
        if r.get("id") in repor:
            r["desde"] = hoje
    args = dict({"de": de, "_nomes": nomes, "_repor": sorted(repor)}, **({"lista": alvo["nome"]} if alvo else {}))
    return (f'Pus {len(nomes)} {"item" if len(nomes) == 1 else "itens"} na lista' + (f' {alvo["nome"]}' if alvo else "") + ": " + ", ".join(nomes)
            + ". O preço vem na próxima busca do app."), common._refaz("por_acabando", args, f"{len(nomes)} itens")


def _ferr_mudar(a, cfg, of):
    i = shopping_list._indice_na_lista(cfg, common._texto_arg(a, "produto"))
    item = cfg["lista"][i]
    if not isinstance(item, dict):
        item = cfg["lista"][i] = {"produto": config.nome_item(item), "compras": []}
    campos, mud = {}, []
    if a.get("quantidade") is not None:
        q = a["quantidade"]
        if isinstance(q, bool) or not isinstance(q, int) or not 1 <= q <= 99:
            raise schema.ErroFerramenta("quantidade: de 1 a 99.")
        campos["qtd"] = q
        mud.append(f"{q} {'unidade' if q == 1 else 'unidades'}")
    if a.get("setor") is not None:
        if text.norm(a["setor"]) in ("automatico", "auto"):  # O Automático da tela
            campos["setor"] = None
            mud.append("onde comprar automático")
        else:
            s = common.SETOR_DE.get(text.norm(a["setor"]))
            if not s:
                raise schema.ErroFerramenta("setor: mercado, farmacia, petshop ou automatico.")
            campos["setor"] = s
            mud.append(f"comprar no {common.NOME_SETOR[s]}" if s != "farmacias" else "comprar na farmácia")
    if a.get("lista"):  # O Mover para a lista do Selecionar
        if (cfg.get("opcoes") or {}).get("listas") is not True:
            raise schema.ErroFerramenta("As listas prontas estão desligadas no EconomIA (Mais › Configurações › Opções › Listas prontas).")
        alvo = shopping_list._lista_pronta(a, cfg)
        campos["listas"] = [alvo["id"]]
        mud.append(f'na lista {alvo["nome"]}')
    if not campos:
        raise schema.ErroFerramenta("Diga o que muda: quantidade, setor ou lista.")
    common._aplicar_campos(item, campos)
    return f'{item["produto"]}: {", ".join(mud)}.', {"tipo": "campos", "produto": item["produto"], "campos": campos}


def _ferr_nova_lista(a, cfg, of):
    if (cfg.get("opcoes") or {}).get("listas") is not True:
        raise schema.ErroFerramenta("As listas prontas estão desligadas no EconomIA (Mais › Configurações › Opções › Listas prontas).")
    nome = " ".join(str(a.get("nome") or "").split())[:30]
    if not nome:
        raise schema.ErroFerramenta("Falta o nome da lista.")
    listas = cfg.setdefault("listas", [])
    if any(isinstance(x, dict) and text.norm(x.get("nome")) == text.norm(nome) for x in listas):
        raise schema.ErroFerramenta(f"Já tem uma lista {nome}.")
    nova = {"id": (re.sub(r"\s+", "-", text.norm(nome))[:24] or "lista") + "-" + secrets.token_hex(2), "nome": nome}
    if not listas or a.get("padrao") is True:
        for x in listas:
            if isinstance(x, dict):
                x.pop("padrao", None)
        nova["padrao"] = True
    listas.append(nova)
    config.normalizar_listas_padrao(cfg)
    return f"Lista pronta criada: {nome}" + (" (padrão)" if nova.get("padrao") else "") + ". Para pôr itens nela, economia_por_na_lista com lista.", {"tipo": "nova_lista", "produto": nome, "lista_pronta": nova}


def _ferr_escolher(a, cfg, of):
    i = shopping_list._indice_na_lista(cfg, common._texto_arg(a, "produto"))
    item = cfg["lista"][i]
    if not isinstance(item, dict):
        item = cfg["lista"][i] = {"produto": config.nome_item(item), "compras": []}
    if a.get("automatico") is True:
        if not item.get("escolha"):
            return f"{config.nome_item(item)} já estava no mais barato.", None
        item.pop("escolha", None)
        return f"{config.nome_item(item)}: volta ao mais barato.", common._refaz("escolher_loja", {"produto": config.nome_item(item), "automatico": True}, config.nome_item(item))
    if not a.get("loja") and not a.get("_rede"):
        raise schema.ErroFerramenta("Diga a loja, ou automatico true.")
    rede, nome = (a["_rede"], a["_rede"]) if a.get("_rede") else common._rede_por_nome(cfg, of, a.get("loja"))
    item["escolha"] = {"rede": rede, "q": None, "obs": ""}
    return f"Escolhido: {nome} para {config.nome_item(item)}.", common._refaz("escolher_loja", {"produto": config.nome_item(item), "_rede": rede}, config.nome_item(item))


def _ferr_editar_lista(a, cfg, of):
    listas = [x for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id")]
    k = text.norm(a.get("lista") or "")
    alvo = next((x for x in listas if x["id"] == a.get("lista") or text.norm(x.get("nome")) == k), None) or next((x for x in listas if k and k in text.norm(x.get("nome"))), None)
    if not alvo:
        raise schema.ErroFerramenta("Lista não encontrada. As listas prontas: " + (", ".join(x.get("nome") or "" for x in listas) or "nenhuma") + ".")
    args = {"lista": alvo["id"]}
    if a.get("apagar") is True:
        cfg["listas"] = [x for x in cfg.get("listas") or [] if not (isinstance(x, dict) and x.get("id") == alvo["id"])]
        for it in cfg.get("lista") or []:
            if isinstance(it, dict) and alvo["id"] in (it.get("listas") or []):
                it["listas"] = [x for x in it["listas"] if x != alvo["id"]]
                if not it["listas"]:
                    it.pop("listas")
        rot = cfg.get("roteiro") if isinstance(cfg.get("roteiro"), dict) else {}
        if isinstance(rot.get("listas"), list):
            rot["listas"] = [x for x in rot["listas"] if x != alvo["id"]]
        return f"Lista {alvo.get('nome')} apagada (os itens continuam na lista de compras).", common._refaz("editar_lista", dict(args, apagar=True), alvo.get("nome") or "lista")
    mud = []
    if a.get("novo_nome") is not None:
        nome = " ".join(str(a["novo_nome"]).split())[:30]
        if not nome:
            raise schema.ErroFerramenta("O nome novo ficou vazio.")
        if any(x is not alvo and text.norm(x.get("nome")) == text.norm(nome) for x in listas):
            raise schema.ErroFerramenta(f"Já tem uma lista {nome}.")
        alvo["nome"] = nome
        args["novo_nome"] = nome
        mud.append(f"agora se chama {nome}")
    if a.get("recomecar") is True:
        alvo["comprados"] = []
        args["recomecar"] = True
        mud.append("pronta para a próxima compra")
    if not mud:
        raise schema.ErroFerramenta("Diga o que muda: novo_nome, recomecar ou apagar.")
    return f"Lista {alvo.get('nome')}: " + ", ".join(mud) + ".", common._refaz("editar_lista", args, alvo.get("nome") or "lista")
