"""Ferramentas: as opções do app."""
import json
import re

from integrations import anp
from ai import search_prompts
from assistant import common
from data import export
from flyers import weekly
from helpers import money, text_economia as text
from integrations import postal_code
from services import ethanol, fuel, generics, offers, options, restock
from stores import benefits, names, region, routine
from assistant import schema


def _ferr_opcoes(a, cfg, of):
    p = cfg.get("perfil") if isinstance(cfg.get("perfil"), dict) else {}
    pets = p.get("pets") if isinstance(p.get("pets"), dict) else {}
    op = cfg.get("opcoes") if isinstance(cfg.get("opcoes"), dict) else {}
    info, _ = export.redes_acompanhadas(cfg, of)
    return json.dumps({
        "tem_cep": bool(postal_code.cep_digitos(cfg.get("cep"))), "raio_km": cfg.get("raio_km") or 2, "tipos": cfg.get("categorias") or [],
        "casa": {"adultos": p.get("adultos", 0), "criancas": p.get("criancas", 0), "bebes": p.get("bebes", 0), "cachorros": pets.get("cachorro", 0), "gatos": pets.get("gato", 0)},
        "nunca_mostrar": p.get("nunca_produtos") or [], "clubes": [(info.get(c) or {}).get("nome") or c for c in cfg.get("clubes") or []],
        "listas_prontas": op.get("listas") is True, "itens_sem_preco": op.get("itens_sem_preco") is not False, "encartes": op.get("encartes_auto") is not False,
        "folhetos": options.opcao("folhetos", cfg), **({"nenhum_folheto_desde": since} if (since := weekly.none_since(cfg)) else {}), "backup_sozinho": options.opcao("backup_auto", cfg),
        "lojas_diretas": op.get("lojas_diretas") is not False, "remedios_do_cronologia": (cfg.get("repor") or {}).get("cronologia") is True,
        "consumiveis_do_inventario": (cfg.get("repor") or {}).get("inventario") is True,
        "receitas_do_memoria": (cfg.get("repor") or {}).get("memoria") is True, "limite_do_mercado": restock.repor_ligado(cfg, "limite"),
        "ja_tem_em_casa": restock.repor_ligado(cfg, "casa"),
        "alergias_da_familia": restock.repor_ligado(cfg, "alergia"),
        "remedio_mais_barato": restock.repor_ligado(cfg, "generico"),
        "icms_do_remedio": (cfg.get("repor") or {}).get("icms") or "o da tabela",
        "foto_do_que_compram": restock.repor_ligado(cfg, "fotos"),
        "hora_de_sair_do_cronologia": (cfg.get("repor") or {}).get("sair") is True, "sensores": cfg.get("sensores") is True,
        "descontos": {(info.get(r) or {}).get("nome") or str(r).removeprefix("nome:"): d for r, d in (cfg.get("descontos") or {}).items() if money.desconto_pct(cfg, r)} if isinstance(cfg.get("descontos"), dict) else {},
        "combustiveis": [anp.nome_produto(k) for k in fuel.combustiveis_cfg(cfg)],
        "postos": fuel.postos_on(cfg), "distancia_postos_km": fuel.comb_raio(cfg), "buscar_preco_a_cada_dias": fuel.comb_cada(cfg),
        "etanol_compensa_ate_pct": ethanol.ethanol_limit(cfg),
        "encontrar_lojas_a_cada_dias": routine.lojas_cada(cfg), "avisar_lojas_novas": cfg.get("lojas_aviso") is True,
        "beneficios_a_cada_dias": benefits.ben_cada(cfg), "avisar_beneficios_novos": cfg.get("ben_aviso") is True,
        "usar_ia": cfg.get("usar_ia") is not False,
        "mercados_que_entregam": search_prompts.entrega_ligada(cfg), "distancia_entrega_km": region.entrega_km(cfg),
        "avisar_item_que_baixou": cfg.get("baixou_aviso") is True}, ensure_ascii=False)


def _ferr_como_usar(a, cfg, of):
    """O que o manual diz, com as telas de que ele fala e o que está ligado."""
    pergunta = str(a.get("pergunta") or "").strip()[:500]
    if not pergunta:
        raise schema.ErroFerramenta("pergunta: o que a pessoa quer saber fazer no EconomIA.")
    return schema.MANUAL.resposta(pergunta, _ferr_opcoes({}, cfg, of))


def _ferr_mudar_opcoes(a, cfg, of):
    mud = []
    if a.get("cep") is not None:
        d = re.sub(r"\D", "", str(a["cep"]))
        if len(d) != 8:
            raise schema.ErroFerramenta("cep: os 8 números, como 01000-000.")
        cfg["cep"] = f"{d[:5]}-{d[5:]}"
        g = postal_code.cep_endereco(d)  # A BrasilAPI confere; Nem o CEP nem o endereço da casa voltam
        mud.append("CEP da casa trocado" + (" (a BrasilAPI conhece esse CEP)" if g and not g.get("nada") else " (a BrasilAPI não conhece esse CEP: confira os números)" if g else ""))
    if a.get("raio_km") is not None:
        r = a["raio_km"]
        if isinstance(r, bool) or not isinstance(r, (int, float)) or not 1 <= r <= 30:
            raise schema.ErroFerramenta("raio_km: de 1 a 30.")
        cfg["raio_km"] = r
        mud.append(f"raio de {str(r).replace('.', ',')} km")
    if a.get("tipos") is not None:
        # só textos: a IA pode mandar uma lista dentro da lista
        t = [x for x in dict.fromkeys(x for x in (a["tipos"] if isinstance(a["tipos"], list) else []) if isinstance(x, str))
             if x in ("mercados", "farmacias", "petshops", "online")]
        if not t:
            raise schema.ErroFerramenta("tipos: pelo menos um de mercados, farmacias, petshops e online.")
        cfg["categorias"] = t
        mud.append("lojas: " + ", ".join(t))
    p = cfg.setdefault("perfil", {}) if isinstance(cfg.get("perfil"), dict) else cfg.setdefault("perfil", {})
    for k, onde, sub in (("adultos", "adultos", None), ("criancas", "criancas", None), ("bebes", "bebes", None), ("cachorros", "cachorro", "pets"), ("gatos", "gato", "pets")):
        if a.get(k) is None:
            continue
        v = a[k]
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 20:
            raise schema.ErroFerramenta(f"{k}: de 0 a 20.")
        (p.setdefault("pets", {}) if sub else p)[onde] = v
        mud.append(f"{k} {v}")
    op = cfg.setdefault("opcoes", {})
    for k, chave in (("listas_prontas", "listas"), ("itens_sem_preco", "itens_sem_preco"), ("encartes", "encartes_auto"), ("lojas_diretas", "lojas_diretas"),
                     ("folhetos", "folhetos")):
        if a.get(k) is not None:
            if not isinstance(a[k], bool):
                raise schema.ErroFerramenta(f"{k}: true ou false.")
            op[chave] = a[k]
            mud.append(f"{k.replace('_', ' ')} {'ligado' if a[k] else 'desligado'}")
    if a.get("backup_sozinho") is not None:  # Ligado de início, só o desligado fica guardado
        if not isinstance(a["backup_sozinho"], bool):
            raise schema.ErroFerramenta("backup_sozinho: true ou false.")
        op.pop("backup_auto", None)
        if not a["backup_sozinho"]:
            op["backup_auto"] = False
        mud.append(f"backup sozinho {'ligado' if a['backup_sozinho'] else 'desligado'}")
    for k, chave in (("remedios_do_cronologia", "cronologia"), ("consumiveis_do_inventario", "inventario"), ("receitas_do_memoria", "memoria"), ("limite_do_mercado", "limite"), ("ja_tem_em_casa", "casa"), ("alergias_da_familia", "alergia"), ("remedio_mais_barato", "generico"), ("foto_do_que_compram", "fotos"), ("hora_de_sair_do_cronologia", "sair")):
        if a.get(k) is not None:
            if not isinstance(a[k], bool):
                raise schema.ErroFerramenta(f"{k}: true ou false.")
            cfg.setdefault("repor", {})[chave] = a[k]
            mud.append(f"{k.replace('_', ' ')} {'ligado' if a[k] else 'desligado'}")
    if a.get("icms_do_remedio") is not None:
        rate, columns = str(a["icms_do_remedio"]).strip().rstrip("% ").replace(",", "."), generics.rate_columns()
        if rate and rate not in columns:
            raise schema.ErroFerramenta("icms_do_remedio: " + (f"um destes, que estão na tabela da Anvisa: {', '.join(columns).replace('.', ',')}; vazio, o da tabela." if columns else
                                                                "ligue o remedio_mais_barato antes e espere a tabela da Anvisa baixar."))
        cfg.setdefault("repor", {}).pop("icms", None)
        if rate:
            cfg["repor"]["icms"] = rate
        mud.append(f"ICMS do remédio {rate.replace('.', ',')}%" if rate else "ICMS do remédio pela tabela")
    if a.get("sensores") is not None:
        if not isinstance(a["sensores"], bool):
            raise schema.ErroFerramenta("sensores: true ou false.")
        cfg["sensores"] = a["sensores"]
        mud.append(f"sensores {'ligados' if a['sensores'] else 'desligados'}")
    # O carro do Roteiro saiu; o guardado fica (o campo de antes é recusado com os outros que a ferramenta não tem: conferir_argumentos)
    if a.get("combustiveis") is not None:
        lista = a["combustiveis"] if isinstance(a["combustiveis"], list) else []
        ks = [anp.produto(x) for x in lista if isinstance(x, str)]
        if not lista or not all(ks):
            raise schema.ErroFerramenta("combustiveis: pelo menos um de gasolina, gasolina aditivada, etanol, diesel, diesel s10 e gnv.")
        cfg["combustiveis"] = [k for k, _ in anp.PRODUTOS if k in ks]
        mud.append("combustíveis: " + ", ".join(anp.nome_produto(k) for k in cfg["combustiveis"]))
    if a.get("etanol_compensa_ate_pct") is not None:
        v = a["etanol_compensa_ate_pct"]
        if type(v) is not int or not ethanol.ETHANOL_RANGE[0] <= v <= ethanol.ETHANOL_RANGE[1]:
            raise schema.ErroFerramenta("etanol_compensa_ate_pct: de %d a %d, em %% do preço da gasolina." % ethanol.ETHANOL_RANGE)
        cfg["etanol_ate"] = v
        mud.append(f"o etanol compensa até {v}% da gasolina")
    if a.get("postos") is not None:  # Os Postos de combustível do Onde
        if not isinstance(a["postos"], bool):
            raise schema.ErroFerramenta("postos: true ou false.")
        cfg["postos"] = a["postos"]
        mud.append("postos de combustível " + ("ligados" if a["postos"] else "desligados"))
    for k, chave, nome in (("buscar_preco_a_cada_dias", "comb_cada", "o preço do combustível"),
                           ("encontrar_lojas_a_cada_dias", "lojas_cada", "encontrar lojas"),
                           ("beneficios_a_cada_dias", "ben_cada", "procurar os benefícios")):
        if a.get(k) is not None:
            v = a[k]
            if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= money.CADA_MAX:
                raise schema.ErroFerramenta(f"{k}: de 1 a {money.CADA_MAX} dias, ou 0 (nunca).")
            cfg[chave] = v
            mud.append(f"{nome} a cada {v} {'dia' if v == 1 else 'dias'}" if v else f"{nome} só quando pedido")
    for k, chave, nome in (("avisar_lojas_novas", "lojas_aviso", "as lojas novas"), ("avisar_beneficios_novos", "ben_aviso", "os benefícios novos"),
                           ("avisar_item_que_baixou", "baixou_aviso", "os itens da lista que baixaram de preço")):
        if a.get(k) is not None:
            if not isinstance(a[k], bool):
                raise schema.ErroFerramenta(f"{k}: true ou false.")
            cfg[chave] = a[k]
            mud.append(f"{'avisa' if a[k] else 'não avisa'} {nome} no celular")
    # Os mercados que entregam, como em Configurações › Casa › Onde
    on = dict(cfg["online"]) if isinstance(cfg.get("online"), dict) else {}
    if a.get("mercados_que_entregam") is not None:
        if not isinstance(a["mercados_que_entregam"], bool):
            raise schema.ErroFerramenta("mercados_que_entregam: true ou false.")
        on["mercados_entrega"] = a["mercados_que_entregam"]
        mud.append("mercados da região que entregam " + ("ligados" if a["mercados_que_entregam"] else "desligados"))
    if a.get("distancia_entrega_km") is not None:
        v, raio = a["distancia_entrega_km"], cfg.get("raio_km")
        raio = raio if isinstance(raio, (int, float)) and raio else 2
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not raio < v <= region.ENTREGA_KM[-1]:
            raise schema.ErroFerramenta(f"distancia_entrega_km: mais que os {names._km_txt(raio)} km das lojas de perto, até {region.ENTREGA_KM[-1]}.")
        on["entrega_km"] = v
        mud.append(f"mercados que entregam até {names._km_txt(v)} km")
    if on:
        cfg["online"] = on
    if not mud:
        raise schema.ErroFerramenta("Nada a mudar: mande ao menos uma opção. As de agora estão em economia_opcoes.")
    busca = " Para os preços da região nova, economia_buscar_agora." if a.get("cep") is not None or a.get("tipos") is not None or a.get("raio_km") is not None else ""
    return "Opções mudadas: " + "; ".join(mud) + "." + busca, common._refaz("mudar_opcoes", dict(a), "opções")


def _ferr_esconder(a, cfg, of):
    if isinstance(a.get("_ids"), list):  # mostrar de novo, refeito pelo aplicar_diario: os ids já achados, todos
        cfg["ocultas"] = [x for x in cfg.get("ocultas") or [] if x not in a["_ids"]]
        return "", None
    if a.get("_id"):  # refeito pelo aplicar_diario: o id já achado
        if a["_id"] not in cfg.setdefault("ocultas", []):
            cfg["ocultas"].append(a["_id"])
        return "", None
    prod = common._texto_arg(a, "produto")
    mostrar = a.get("mostrar") is True
    ocultas = cfg.setdefault("ocultas", [])
    if mostrar:
        k = text.norm(prod)
        achadas = [x for x in ocultas if k in text.norm(str(x).split("|", 1)[-1]) or x == prod]
        if a.get("loja"):
            achadas = [x for x in achadas if text.norm(a["loja"]) in text.norm(str(x).split("|", 1)[0])] or achadas
        if not achadas:
            raise schema.ErroFerramenta(f"Nenhuma oferta escondida com {prod}.")
        for x in achadas:
            ocultas.remove(x)
        return f"{'Volta a aparecer' if len(achadas) == 1 else f'Voltam a aparecer {len(achadas)} ofertas'}: {prod}.", common._refaz("esconder_oferta", {"_ids": list(achadas), "mostrar": True}, prod)
    todas, _ = offers._ofertas_vivas(cfg, of)
    k = text.norm(prod)
    achadas = [o for o in todas if text.norm(o["produto"]) == k] or [o for o in todas if k in text.norm(o["produto"])]
    if a.get("loja"):
        achadas = [o for o in achadas if text.norm(a["loja"]) in text.norm(o["_loja"])]
    if not achadas:
        raise schema.ErroFerramenta(f"Nenhuma oferta à vista com {prod}. Veja as de agora em economia_ofertas.")
    if len(achadas) > 1 and len({(o["produto"], o["rede"]) for o in achadas}) > 1:
        raise schema.ErroFerramenta("Mais de uma oferta: " + "; ".join(f'{o["produto"]} ({o["_loja"]})' for o in achadas[:8]) + ". Diga o produto inteiro e a loja.")
    o = achadas[0]
    oid = o.get("id") or f'{o.get("rede")}|{o.get("produto")}'
    if oid not in ocultas:
        ocultas.append(oid)
    return f'Oferta escondida: {o["produto"]}, no {o["_loja"]} (fica em Escondidas).', common._refaz("esconder_oferta", {"_id": oid}, o["produto"])
