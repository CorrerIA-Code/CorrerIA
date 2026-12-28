"""Perguntar o preço às lojas com busca direta."""

from ai import meaning
from helpers import money, text
from integrations import mercado_livre
from matching import barcodes, loose, match, sections, size, vocabulary
from search import brands, focused, results, silent_stores
from services import shopping_list
import settings
import state
from stores import direct as stores_direct


def busca_direta(cfg, itens=None, cats=("mercados",), relaxar=False):
    """Pergunta a cada loja com busca direta o preço de cada item da lista. Devolve [(categoria, parcial)]."""
    nomes = itens or shopping_list.nomes_da_lista(cfg)
    vet, rivais = meaning._sentido_de(cfg), shopping_list.nomes_da_lista(cfg)  # O sentido, só com ele ligado
    if not nomes or not cfg.get("cep"):
        return []
    todas = {k: v for k, v in stores_direct.todas_diretas().items() if (v.get("categoria") or "mercados") in cats or not v.get("fixa")}
    achados, lojas, sims = {}, {}, {}  # categoria -> item -> loja -> [candidatos]; categoria -> lojas; similares do mesmo jeito
    parecidos = {}  # Item -> loja -> achado pela busca solta
    com_sim = barcodes.quer_similares(cfg)
    relaxar = relaxar and len(nomes) <= focused.MAX_FOCADA  # A busca solta, só no Buscar item (veja termos_relaxados)
    ean_item = barcodes.eans_da_lista(cfg)  # o código de barras lido na hora de pôr na lista
    for nome, e in ean_item.items():
        barcodes.guarda_casados(nome, [e])
    setores = results.setores_da_lista(cfg)
    pend, das_lojas = [], {}  # A busca solta que falta, (loja, item, códigos de barras); loja -> (loja, categoria, região, unidade)
    for k, loja, cat_id, reg, unidade in brands._diretas_do_cep(cfg, cats, todas):  # O mesmo laço do Escolher a marca
        state.BUSCA["etapa"] = "preços no site · " + loja["nome"]
        das_lojas[k] = (loja, cat_id, reg, unidade)
        erros, respondeu = 0, False  # Os erros seguidos (o DESISTE)
        for nome in nomes:
            if erros >= silent_stores.DESISTE:
                silent_stores._procurou(nome, loja["nome"], "falhou")
                continue
            try:
                alts = vocabulary.alternativas(nome)  # "coxinha da asa ou asinha": busca cada lado
                res = results.unicos([c for a in alts for c in stores_direct.busca_vtex(k, a, reg)])
                erros, respondeu = 0, True
                cand = loose._casa_busca(nome, res, vet, rivais, segunda=True)
                nucleos = [t for t in (match.termo_nucleo(a) for a in alts) if t]
                if not cand and nucleos:  # "álcool perfumado": busca "álcool" e fica com os que combinam
                    res = results.unicos(res + [c for t in nucleos for c in stores_direct.busca_vtex(k, t, reg, 40)])
                    cand = loose._casa_busca(nome, res, vet, rivais, segunda=True)
                if not cand and vocabulary.corrige_texto(nome):  # "Álcool de lompeza": busca como "Álcool de limpeza"
                    corr = vocabulary.corrige_texto(nome)
                    res2 = stores_direct.busca_vtex(k, corr, reg)
                    cand = loose._casa_busca(corr, res2, vet, rivais, segunda=True)
                    res = results.unicos(res + res2)
                eans = set((barcodes.casados().get(text.norm(nome)) or {}).get("eans") or [])
                e_item = ean_item.get(text.norm(nome))
                if e_item and not any(c.get("ean") == e_item for c in res):  # o produto do código de barras, pelo próprio código
                    res = results.unicos(res + [c for c in stores_direct.busca_vtex(k, e_item, reg, 5) if c.get("ean") == e_item])
                cand += [c for c in res if c.get("ean") in eans and c not in cand]  # o mesmo produto achado antes, por código de barras
                cand, firmes = sections.filtra_secao(nome, k, cand, eans, setores.get(text.norm(nome)), cat_id)
                if relaxar and not cand:  # Nada pelo nome: a busca solta (depois, quando se sabe a categoria do item)
                    pend.append((k, nome, eans))
                    continue
                if relaxar:  # O galão e o fardo, quando só vieram as embalagens pequenas
                    cand = results.unicos(cand + loose._maiores(k, nome, reg, cand))
                silent_stores._procurou(nome, loja["nome"], "achou" if cand else "nada")
                # só o casamento firme (nome ou vocabulário inicial) ensina o código de barras e a seção
                barcodes.guarda_casados(nome, [c.get("ean") for c in firmes], k, [c.get("secao") for c in firmes])
                if cand and text.norm(nome) in com_sim:
                    s = sections.similares_vtex(k, reg, nome, cand)
                    if s:
                        sims.setdefault(cat_id, {}).setdefault(nome, {})[k] = s
            except Exception as e:  # noqa: BLE001
                settings.log(f"busca direta {loja['nome']} '{nome}': {e}")
                silent_stores._procurou(nome, loja["nome"], "falhou")
                erros += silent_stores._peso_erro(e)
                continue
            if cand:
                achados.setdefault(cat_id, {}).setdefault(nome, {})[k] = cand
                parecidos.setdefault(nome, {})[loja["nome"]] = False
        if erros >= silent_stores.DESISTE or not respondeu:
            silent_stores._emudeceu(loja["nome"])
        lojas.setdefault(cat_id, []).append({"rede": loja["nome"], "endereco": unidade or None, "distancia_km": None, "site": loja["site"], "fontes": ["Site"]})
    # 1.110.2 (a simulação: a ração no «Arroz integral», o sabonete «Coco» da farmácia no «Coco ralado», a «Manteiga Ghee» da
    # seção de saúde na «Manteiga»): com a categoria do item (a escolhida ou a das lojas que mais o acharam pelo nome), sai o
    # achado numa seção de bicho ou de saúde que não é dele, e a busca solta fica só nas lojas da categoria do item
    eans_de = {nome: set((barcodes.casados().get(text.norm(nome)) or {}).get("eans") or []) for nome in nomes}

    def poda(filtro, soltar):
        """Tira de cada loja o que o filtro não deixa; a loja que fica sem nada vai para a busca solta (soltar) ou fica sem."""
        for cat_id, por_item in achados.items():
            for nome, por_loja in por_item.items():
                for k in list(por_loja):
                    fica = filtro(nome, cat_id, por_loja[k])
                    if len(fica) < len(por_loja[k]):
                        por_loja[k] = fica
                    if not fica:
                        del por_loja[k]
                        parecidos[nome][das_lojas[k][0]["nome"]] = False
                        if relaxar and soltar:
                            pend.append((k, nome, eans_de[nome]))
                        else:
                            silent_stores._procurou(nome, das_lojas[k][0]["nome"], "nada")
    # o tipo do item em segundo, depois de outro tipo («Pão Bisnaguinha»), só vale quando nenhuma loja tem o item com o tipo na
    # frente: aí o «Lenço desinfetante» é outro produto
    frente = {nome for por_item in achados.values() for nome, por_loja in por_item.items()
              if any(match.tipo_na_frente(nome, c) for cs in por_loja.values() for c in cs)}
    poda(lambda nome, cat_id, cs: [c for c in cs if nome not in frente or c.get("ean") in eans_de[nome] or match.tipo_na_frente(nome, c)], False)
    # 1.112.2 (a simulação: o «Abacaxi em calda» sozinho numa loja): o tipo com um "de|em <x>" ou um uso que os nomes vistos não
    # decidem sai quando outra loja tem o tipo sem isso (o «Abacaxi Pérola»)
    simples = {nome for por_item in achados.values() for nome, por_loja in por_item.items()
               if any(not match.qualificado_demais(nome, c) for cs in por_loja.values() for c in cs)}
    match.SIMPLES_ACHADOS.update({text.norm(nome): nome in simples for nome in nomes})  # a Shopee, logo depois, faz o mesmo
    poda(lambda nome, cat_id, cs: [c for c in cs if nome not in simples or c.get("ean") in eans_de[nome] or not match.qualificado_demais(nome, c)], False)
    achou_cat, secs = {}, {}
    for cat_id, por_item in achados.items():
        for nome, por_loja in por_item.items():
            for k, cs in por_loja.items():
                achou_cat.setdefault(nome, {}).setdefault(cat_id, set()).add(k)
                secs.setdefault(nome, []).extend(c.get("secao") for c in cs)
    cat_item = {nome: sections.categoria_do_item(nome, setores, achou_cat.get(nome), secs.get(nome)) for nome in nomes}
    poda(lambda nome, cat_id, cs: sections.sem_secao_de_fora(nome, cs, eans_de[nome], cat_item[nome], cat_id), True)
    cats_ok = {nome: {cat_item[nome]} | {c for c, por_item in achados.items() if por_item.get(nome)} for nome in nomes}
    for k, nome, eans in pend:
        loja, cat_id, reg, _ = das_lojas[k]
        if loja["nome"] in silent_stores.MUDAS:
            silent_stores._procurou(nome, loja["nome"], "falhou")
            continue
        cand = []
        if not cat_item[nome] or cat_id in cats_ok[nome] or cat_id not in results.SETORES:
            state.BUSCA["etapa"] = "preços no site · " + loja["nome"]
            try:  # cada vez mais solto (termos_relaxados), e o que vier é parecido; não ensina o código de barras nem a seção
                cand, _ = sections.filtra_secao(nome, k, loose.relaxa_vtex(k, nome, reg), eans, cat_item[nome], cat_id)
                if cand and text.norm(nome) in com_sim:
                    s = sections.similares_vtex(k, reg, nome, cand)
                    if s:
                        sims.setdefault(cat_id, {}).setdefault(nome, {})[k] = s
            except Exception as e:  # noqa: BLE001
                settings.log(f"busca direta {loja['nome']} '{nome}': {e}")
                silent_stores._procurou(nome, loja["nome"], "falhou")
                continue
        silent_stores._procurou(nome, loja["nome"], "achou" if cand else "nada")
        if cand:
            achados.setdefault(cat_id, {}).setdefault(nome, {})[k] = cand
            parecidos.setdefault(nome, {})[loja["nome"]] = True
    for k, (loja, cat_id, _, unidade) in das_lojas.items():
        n = sum(1 for por_loja in (achados.get(cat_id) or {}).values() if k in por_loja)
        settings.log(f"busca direta {loja['nome']}{' (' + unidade + ')' if unidade else ''}: {n} de {len(nomes)} item(ns) com preço")
    loose.guarda_parecidos(parecidos)
    out = []
    cfg_itens = dict(cfg, lista=[{"produto": n} for n in nomes])
    for cat_id, ls in lojas.items():
        lista_bruta, ofertas = [], []
        for nome, por_loja in (achados.get(cat_id) or {}).items():
            s = {todas[k]["nome"]: v for k, v in ((sims.get(cat_id) or {}).get(nome) or {}).items()}
            ent, ofs = montar_item(nome, {todas[k]["nome"]: cands for k, cands in por_loja.items()}, similares=s)
            lista_bruta.append(ent)
            ofertas += ofs
        out.append(results.normalizar(cat_id, {"lojas": ls, "cupons": [], "ofertas": ofertas, "lista": lista_bruta, "_via": "site"}, cfg_itens))
    return out


def montar_item(nome, por_rede, frete=None, similares=None):
    """Os produtos achados para um item da lista, de uma ou mais lojas, no formato da busca: o preço no tamanho de
    sempre, os outros tamanhos e as promoções. frete="carrinho" para loja online que só mostra o frete no carrinho."""
    por_rede = {r: cs for r, cs in ((r, mercado_livre.filtra_ml(nome, [c for c in cs if c["preco"] >= money.PRECO_MINIMO])) for r, cs in por_rede.items()) if cs}
    # tamanho de sempre: o do nome do item ou o mais comum entre os produtos achados
    base = size.tamanho_nome(nome)
    if not base:
        conta = {}
        for cands in por_rede.values():
            for c in cands:
                if c["tam"]:
                    conta[c["tam"]] = conta.get(c["tam"], 0) + 1
        base = max(conta, key=lambda t: (conta[t], -t[0])) if conta else None
    extra = {"frete": frete} if frete is not None else {}

    def _ex(c):
        e = dict(extra)
        if c.get("frete") is not None:
            e["frete"] = c["frete"]
        if c.get("prazo_dias") is not None:
            e["prazo_dias"] = c["prazo_dias"]
        return e

    precos, tamanhos, ofertas = [], [], []
    for rede, cands in por_rede.items():
        iguais = [c for c in cands if c["tam"] and c["tam"][1] == base[1] and money.mesmo_tamanho(c["tam"][0], base[0])] if base else cands
        if iguais:
            c = min(iguais, key=lambda x: x["preco"])
            precos.append(dict({"rede": rede, "preco": c["preco"], "obs": c.get("curto") or c["nome"], "fonte": c["link"]}, **_ex(c)))
        if base:
            outros = sorted((c for c in cands if c["tam"] and c["tam"][1] == base[1] and c not in iguais), key=lambda x: x["preco"] / x["tam"][0])
            for c in outros[:4]:
                tamanhos.append(dict({"rede": rede, "embalagem": (c.get("curto") or c["nome"])[:40], "quantidade": c["tam"][0], "unidade": c["tam"][1],
                                      "preco": c["preco"], "fonte": c["link"]}, **_ex(c)))
        for c in cands[:3]:
            if c.get("de"):
                ofertas.append(dict({"rede": rede, "produto": c["nome"], "preco_normal": c["de"], "preco_oferta": c["preco"], "tipo": "promo",
                                     "fonte": c["link"], "tamanho": {"quantidade": c["tam"][0], "unidade": c["tam"][1]} if c["tam"] else None}, **_ex(c)))
    ent = {"produto": nome, "precos": precos, "tamanhos": tamanhos}
    sim = [dict({"rede": rede, "nome": c["nome"][:80], "preco": c["preco"], "quantidade": c["tam"][0], "unidade": c["tam"][1], "fonte": c["link"]}, **extra)
           for rede, cs in (similares or {}).items() for c in cs if c.get("tam")]
    if sim:
        ent["similares"] = sim
    if base:
        ent["base"] = {"quantidade": base[0], "unidade": base[1]}
    return ent, ofertas
