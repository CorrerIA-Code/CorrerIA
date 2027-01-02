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
from services.number_options import NUMBERS
from shared import house_numbers
from shared.text_sizes import NAME
from services import ethanol, food_rules, fuel, generics, offers, options, refuels, restock
from stores import benefits, names, region, routine
from assistant import schema


# quantos a IA lê: o nome na ferramenta e o da opção guardada
READ_LIMIT_NAMES = (("paginas_por_folheto", "folheto_paginas"), ("folhetos_por_busca", "folhetos_busca"), ("encartes_por_busca", "encartes_busca"))


def _tool_options(a, cfg, of):
    p = cfg.get("perfil") if isinstance(cfg.get("perfil"), dict) else {}
    pets = p.get("pets") if isinstance(p.get("pets"), dict) else {}
    op = cfg.get("opcoes") if isinstance(cfg.get("opcoes"), dict) else {}
    info, _ = export.followed_networks(cfg, of)
    return json.dumps({
        "tem_cep": bool(postal_code.cep_digits(cfg.get("cep"))), "raio_km": cfg.get("raio_km") or 2, "tipos": cfg.get("categorias") or [],
        "casa": {"adultos": p.get("adultos", 0), "criancas": p.get("criancas", 0), "bebes": p.get("bebes", 0), "cachorros": pets.get("cachorro", 0), "gatos": pets.get("gato", 0)},
        "nunca_mostrar": p.get("nunca_produtos") or [], "clubes": [(info.get(c) or {}).get("nome") or c for c in cfg.get("clubes") or []],
        "listas_prontas": op.get("listas") is True, "itens_sem_preco": op.get("itens_sem_preco") is not False, "encartes": op.get("encartes_auto") is not False,
        "folhetos": options.option("folhetos", cfg), **({"nenhum_folheto_desde": since} if (since := weekly.none_since(cfg)) else {}), "backup_sozinho": options.option("backup_auto", cfg),
        **{k: options.read_limit(key, cfg) or "sem limite" for k, key in READ_LIMIT_NAMES},
        **{key: house_numbers.get(NUMBERS, cfg.get("opcoes"), key) for key in NUMBERS},
        "lojas_diretas": op.get("lojas_diretas") is not False, "remedios_do_cronologia": (cfg.get("repor") or {}).get("cronologia") is True,
        "consumiveis_do_inventario": (cfg.get("repor") or {}).get("inventario") is True,
        "reposicao_entra_sozinha": restock.restock_enabled(cfg, "entra"),
        "receitas_do_memoria": (cfg.get("repor") or {}).get("memoria") is True, "limite_do_mercado": restock.restock_enabled(cfg, "limite"),
        "ja_tem_em_casa": restock.restock_enabled(cfg, "casa"),
        "alergias_da_familia": food_rules.switched(cfg),
        "remedio_mais_barato": restock.restock_enabled(cfg, "generico"),
        "icms_do_remedio": (cfg.get("repor") or {}).get("icms") or "o da tabela",
        "foto_do_que_compram": restock.restock_enabled(cfg, "fotos"),
        "hora_de_sair_do_cronologia": (cfg.get("repor") or {}).get("sair") is True, "sensores": cfg.get("sensores") is True,
        "descontos": {(info.get(r) or {}).get("nome") or str(r).removeprefix("nome:"): d for r, d in (cfg.get("descontos") or {}).items() if money.discount_pct(cfg, r)} if isinstance(cfg.get("descontos"), dict) else {},
        "combustiveis": [anp.product_name(k) for k in fuel.fuels_cfg(cfg)],
        "postos": fuel.gas_stations_on(cfg), "distancia_postos_km": fuel.comb_radius(cfg), "buscar_preco_a_cada_dias": fuel.comb_each(cfg),
        "etanol_compensa_ate_pct": ethanol.ethanol_limit(cfg), "etanol_pelos_abastecimentos_pct": refuels.measured_limit(cfg), "carros": refuels.car_names(cfg),
        "encontrar_lojas_a_cada_dias": routine.each_store(cfg), "avisar_lojas_novas": cfg.get("lojas_aviso") is True,
        "beneficios_a_cada_dias": benefits.ben_each(cfg), "avisar_beneficios_novos": cfg.get("ben_aviso") is True,
        "usar_ia": cfg.get("usar_ia") is not False,
        "mercados_que_entregam": search_prompts.delivery_enabled(cfg), "distancia_entrega_km": region.delivery_km(cfg),
        "quem_so_pede": [n for n in cfg.get("so_pedem") or [] if isinstance(n, str)], "avisar_item_que_baixou": cfg.get("baixou_aviso") is True, "avisar_quando_baixar_pct": options.drop_pct(cfg)}, ensure_ascii=False)


def _tool_how_to_use(a, cfg, of):
    """O que o manual diz, com as telas de que ele fala e o que está ligado."""
    question = str(a.get("pergunta") or "").strip()[:500]
    if not question:
        raise schema.ToolError("pergunta: o que a pessoa quer saber fazer no EconomIA.")
    return schema.MANUAL.response(question, _tool_options({}, cfg, of))


def _tool_change_options(a, cfg, of):
    mud = []
    if a.get("cep") is not None:
        d = re.sub(r"\D", "", str(a["cep"]))
        if len(d) != 8:
            raise schema.ToolError("cep: os 8 números, como 01000-000.")
        cfg["cep"] = f"{d[:5]}-{d[5:]}"
        g = postal_code.cep_address(d)  # A BrasilAPI confere; Nem o CEP nem o endereço da casa voltam
        mud.append("CEP da casa trocado" + (" (a BrasilAPI conhece esse CEP)" if g and not g.get("nada") else " (a BrasilAPI não conhece esse CEP: confira os números)" if g else ""))
    if a.get("raio_km") is not None:
        r = a["raio_km"]
        if isinstance(r, bool) or not isinstance(r, (int, float)) or not 1 <= r <= money.RADIUS_MAX:
            raise schema.ToolError(f"raio_km: de 1 a {money.RADIUS_MAX}.")
        cfg["raio_km"] = r
        mud.append(f"raio de {str(r).replace('.', ',')} km")
    if a.get("tipos") is not None:
        # só textos: a IA pode mandar uma lista dentro da lista
        t = [x for x in dict.fromkeys(x for x in (a["tipos"] if isinstance(a["tipos"], list) else []) if isinstance(x, str))
             if x in ("mercados", "farmacias", "petshops", "online")]
        if not t:
            raise schema.ToolError("tipos: pelo menos um de mercados, farmacias, petshops e online.")
        cfg["categorias"] = t
        mud.append("lojas: " + ", ".join(t))
    p = cfg.setdefault("perfil", {}) if isinstance(cfg.get("perfil"), dict) else cfg.setdefault("perfil", {})
    for k, where, sub in (("adultos", "adultos", None), ("criancas", "criancas", None), ("bebes", "bebes", None), ("cachorros", "cachorro", "pets"), ("gatos", "gato", "pets")):
        if a.get(k) is None:
            continue
        v = a[k]
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 20:
            raise schema.ToolError(f"{k}: de 0 a 20.")
        (p.setdefault("pets", {}) if sub else p)[where] = v
        mud.append(f"{k} {v}")
    op = cfg.setdefault("opcoes", {})
    for k, key in (("listas_prontas", "listas"), ("itens_sem_preco", "itens_sem_preco"), ("encartes", "encartes_auto"), ("lojas_diretas", "lojas_diretas"),
                     ("folhetos", "folhetos")):
        if a.get(k) is not None:
            if not isinstance(a[k], bool):
                raise schema.ToolError(f"{k}: true ou false.")
            op[key] = a[k]
            mud.append(f"{k.replace('_', ' ')} {'ligado' if a[k] else 'desligado'}")
    for k, key in READ_LIMIT_NAMES:
        if a.get(k) is None:
            continue
        if not options.read_limit_ok(a[k]):
            raise schema.ToolError(f"{k}: de 1 a {money.COUNT_LIMIT}, ou 0 para sem limite.")
        op.pop(key, None)
        if a[k] != options.READ_LIMITS[key]:  # O de início não fica guardado
            op[key] = a[k]
        mud.append(f"{k.replace('_', ' ')}: {a[k] or 'sem limite'}")
    if a.get("avisar_quando_baixar_pct") is not None:
        n = a["avisar_quando_baixar_pct"]
        if type(n) is not int or not options.DROP_SPAN[0] <= n <= options.DROP_SPAN[1]:
            raise schema.ToolError(f"avisar_quando_baixar_pct: de {options.DROP_SPAN[0]} a {options.DROP_SPAN[1]}.")
        op.pop("baixou_pct", None)
        if n != options.DROP_PCT:  # O de início não fica guardado
            op["baixou_pct"] = n
        mud.append(f"avisar quando baixar {n}%")
    if a.get("backup_sozinho") is not None:  # Ligado de início, só o desligado fica guardado
        if not isinstance(a["backup_sozinho"], bool):
            raise schema.ToolError("backup_sozinho: true ou false.")
        op.pop("backup_auto", None)
        if not a["backup_sozinho"]:
            op["backup_auto"] = False
        mud.append(f"backup sozinho {'ligado' if a['backup_sozinho'] else 'desligado'}")
    try:
        for key, value, sentence in house_numbers.changes(NUMBERS, a):
            op[key] = value
            mud.append(sentence)
    except ValueError as e:
        raise schema.ToolError(str(e)) from e
    for k, key in (("remedios_do_cronologia", "cronologia"), ("consumiveis_do_inventario", "inventario"), ("reposicao_entra_sozinha", "entra"), ("receitas_do_memoria", "memoria"), ("limite_do_mercado", "limite"), ("ja_tem_em_casa", "casa"), ("alergias_da_familia", "alergia"), ("remedio_mais_barato", "generico"), ("foto_do_que_compram", "fotos"), ("hora_de_sair_do_cronologia", "sair")):
        if a.get(k) is not None:
            if not isinstance(a[k], bool):
                raise schema.ToolError(f"{k}: true ou false.")
            cfg.setdefault("repor", {})[key] = a[k]
            if key == "alergia":  # o desligado à mão não liga de novo sozinho
                cfg["repor"]["sem_alergia"] = not a[k]
            mud.append(f"{k.replace('_', ' ')} {'ligado' if a[k] else 'desligado'}")
    if a.get("icms_do_remedio") is not None:
        rate, columns = str(a["icms_do_remedio"]).strip().rstrip("% ").replace(",", "."), generics.rate_columns()
        if rate and rate not in columns:
            raise schema.ToolError("icms_do_remedio: " + (f"um destes, que estão na tabela da Anvisa: {', '.join(columns).replace('.', ',')}; vazio, o da tabela." if columns else
                                                                "ligue o remedio_mais_barato antes e espere a tabela da Anvisa baixar."))
        cfg.setdefault("repor", {}).pop("icms", None)
        if rate:
            cfg["repor"]["icms"] = rate
        mud.append(f"ICMS do remédio {rate.replace('.', ',')}%" if rate else "ICMS do remédio pela tabela")
    if a.get("sensores") is not None:
        if not isinstance(a["sensores"], bool):
            raise schema.ToolError("sensores: true ou false.")
        cfg["sensores"] = a["sensores"]
        mud.append(f"sensores {'ligados' if a['sensores'] else 'desligados'}")
    # O carro do Roteiro saiu; o guardado fica (o campo de antes é recusado com os outros que a ferramenta não tem: check_arguments)
    if a.get("combustiveis") is not None:
        item_list = a["combustiveis"] if isinstance(a["combustiveis"], list) else []
        ks = [anp.product(x) for x in item_list if isinstance(x, str)]
        if not item_list or not all(ks):
            raise schema.ToolError("combustiveis: pelo menos um de gasolina, gasolina aditivada, etanol, diesel, diesel s10, gnv e gás de cozinha.")
        cfg["combustiveis"] = [k for k, _ in anp.PRODUCTS_LIST if k in ks]
        mud.append("combustíveis: " + ", ".join(anp.product_name(k) for k in cfg["combustiveis"]))
    if a.get("carros") is not None:
        cfg["carros"] = refuels.car_names({"carros": a["carros"] if isinstance(a["carros"], list) else []})
        mud.append("carros da casa: " + (", ".join(cfg["carros"]) or "nenhum"))
    if a.get("etanol_compensa_ate_pct") is not None:
        v = a["etanol_compensa_ate_pct"]
        if type(v) is not int or not ethanol.ETHANOL_RANGE[0] <= v <= ethanol.ETHANOL_RANGE[1]:
            raise schema.ToolError("etanol_compensa_ate_pct: de %d a %d, em %% do preço da gasolina." % ethanol.ETHANOL_RANGE)
        cfg["etanol_ate"] = v
        mud.append(f"o etanol compensa até {v}% da gasolina")
    if a.get("postos") is not None:  # Os Postos de combustível do Onde
        if not isinstance(a["postos"], bool):
            raise schema.ToolError("postos: true ou false.")
        cfg["postos"] = a["postos"]
        mud.append("postos de combustível " + ("ligados" if a["postos"] else "desligados"))
    for k, key, name in (("buscar_preco_a_cada_dias", "comb_cada", "o preço do combustível"),
                           ("encontrar_lojas_a_cada_dias", "lojas_cada", "encontrar lojas"),
                           ("beneficios_a_cada_dias", "ben_cada", "procurar os benefícios")):
        if a.get(k) is not None:
            v = a[k]
            if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= money.EVERY_LIMIT:
                raise schema.ToolError(f"{k}: de 1 a {money.EVERY_LIMIT} dias, ou 0 (nunca).")
            cfg[key] = v
            mud.append(f"{name} a cada {v} {'dia' if v == 1 else 'dias'}" if v else f"{name} só quando pedido")
    for k, key, name in (("avisar_lojas_novas", "lojas_aviso", "as lojas novas"), ("avisar_beneficios_novos", "ben_aviso", "os benefícios novos"),
                           ("avisar_item_que_baixou", "baixou_aviso", "os itens da lista que baixaram de preço")):
        if a.get(k) is not None:
            if not isinstance(a[k], bool):
                raise schema.ToolError(f"{k}: true ou false.")
            cfg[key] = a[k]
            mud.append(f"{'avisa' if a[k] else 'não avisa'} {name} no celular")
    _routine(a, cfg, mud)
    # Os mercados que entregam, como em Configurações › Casa › Onde
    on = dict(cfg["online"]) if isinstance(cfg.get("online"), dict) else {}
    if a.get("mercados_que_entregam") is not None:
        if not isinstance(a["mercados_que_entregam"], bool):
            raise schema.ToolError("mercados_que_entregam: true ou false.")
        on["mercados_entrega"] = a["mercados_que_entregam"]
        mud.append("mercados da região que entregam " + ("ligados" if a["mercados_que_entregam"] else "desligados"))
    if a.get("distancia_entrega_km") is not None:
        v, radius = a["distancia_entrega_km"], cfg.get("raio_km")
        radius = radius if isinstance(radius, (int, float)) and radius else 2
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not radius < v <= region.DELIVERY_MAX:
            raise schema.ToolError(f"distancia_entrega_km: mais que os {names._km_txt(radius)} km das lojas de perto, até {region.DELIVERY_MAX}.")
        on["entrega_km"] = v
        mud.append(f"mercados que entregam até {names._km_txt(v)} km")
    if on:
        cfg["online"] = on
    if not mud:
        raise schema.ToolError("Nada a mudar: mande ao menos uma opção. As de agora estão em economia_opcoes.")
    search = " Para os preços da região nova, economia_buscar_agora." if a.get("cep") is not None or a.get("tipos") is not None or a.get("raio_km") is not None else ""
    return "Opções mudadas: " + "; ".join(mud) + "." + search, common._redoes("mudar_opcoes", dict(a), "opções")


def _hidden_store(cfg, of, hidden_id):
    """O nome da loja de uma oferta escondida: pela oferta, ou pelo começo do id, que é a loja, da que já saiu das Ofertas."""
    hidden_id, info = str(hidden_id), export.followed_networks(cfg, of)[0]
    offer = next((o for c in of.get("categorias") or [] if isinstance(c, dict) for o in c.get("ofertas") or []
                  if isinstance(o, dict) and offers.offer_id(o) == hidden_id), None)
    network = offer.get("rede") if offer else max((r for r in info if hidden_id.startswith((r + "-", r + "|"))), key=len, default="")
    return (info.get(network) or {}).get("nome") or (hidden_id.split("|", 1)[0] if "|" in hidden_id else "")


def _tool_hide(a, cfg, of):
    if isinstance(a.get("_ids"), list):  # mostrar de novo, refeito pelo apply_daily: os ids já achados, todos
        cfg["ocultas"] = [x for x in cfg.get("ocultas") or [] if x not in a["_ids"]]
        return "", None
    if a.get("_id"):  # refeito pelo apply_daily: o id já achado
        if a["_id"] not in cfg.setdefault("ocultas", []):
            cfg["ocultas"].append(a["_id"])
        return "", None
    prod = common._arg_text(a, "produto")
    show = a.get("mostrar") is True
    hidden = cfg.setdefault("ocultas", [])
    if show:
        k = text.norm(prod)
        found = [x for x in hidden if k in text.norm(str(x).split("|", 1)[-1]) or x == prod]
        if not found:
            raise schema.ToolError(f"Nenhuma oferta escondida com {prod}.")
        if a.get("loja"):
            store_names = {x: _hidden_store(cfg, of, x) for x in found}
            found = [x for x in found if text.norm(a["loja"]) in text.norm(store_names[x] or x)]
            if not found:
                raise schema.ToolError(f"Nenhuma oferta escondida com {prod} na loja {a['loja']}. Com esse nome, há escondida em: "
                                       + ", ".join(sorted({n for n in store_names.values() if n}) or ["uma loja que já saiu"]) + ".")
        for x in found:
            hidden.remove(x)
        return f"{'Volta a aparecer' if len(found) == 1 else f'Voltam a aparecer {len(found)} ofertas'}: {prod}.", common._redoes("esconder_oferta", {"_ids": list(found), "mostrar": True}, prod)
    every_one, _ = offers._live_offers(cfg, of)
    k = text.norm(prod)
    found = [o for o in every_one if text.norm(o["produto"]) == k] or [o for o in every_one if k in text.norm(o["produto"])]
    if a.get("loja"):
        found = [o for o in found if text.norm(a["loja"]) in text.norm(o["_loja"])]
    if not found:
        raise schema.ToolError(f"Nenhuma oferta à vista com {prod}. Veja as de agora em economia_ofertas.")
    if len(found) > 1 and len({(o["produto"], o["rede"]) for o in found}) > 1:
        raise schema.ToolError("Mais de uma oferta: " + "; ".join(f'{o["produto"]} ({o["_loja"]})' for o in found[:8]) + ". Diga o produto inteiro e a loja.")
    o = found[0]
    oid = o.get("id") or f'{o.get("rede")}|{o.get("produto")}'
    if oid not in hidden:
        hidden.append(oid)
    return f'Oferta escondida: {o["produto"]}, no {o["_loja"]} (fica em Escondidas).', common._redoes("esconder_oferta", {"_id": oid}, o["produto"])


DAYS = {"domingo": "dom", "segunda": "seg", "terca": "ter", "quarta": "qua", "quinta": "qui", "sexta": "sex", "sabado": "sab"}


def _routine(a, cfg, said):
    """Os dias de mercado e de feira, e quem só pede, como em Configurações."""
    for field, key, name in (("dias_de_mercado", "mercado", "mercado"), ("dias_de_feira", "feira", "feira")):
        if a.get(field) is not None:
            days = [DAYS.get(text.norm(str(d)).split("-")[0].split(" ")[0]) for d in a[field]] if isinstance(a[field], list) else [None]
            if None in days:
                raise schema.ToolError(f"{field}: os dias da semana, como sábado.")
            cfg["cotidiano"] = {**(cfg.get("cotidiano") if isinstance(cfg.get("cotidiano"), dict) else {}), key: list(dict.fromkeys(days))}
            said.append(f"{name}: {', '.join(str(d) for d in a[field])}" if days else f"sem dia de {name}")
    if a.get("quem_so_pede") is not None:
        names = [str(n).strip()[:NAME] for n in a["quem_so_pede"] if str(n).strip()] if isinstance(a["quem_so_pede"], list) else []
        cfg["so_pedem"] = names
        said.append(f"só pede, e espera um sim: {', '.join(names)}" if names else "todos põem direto na lista")
