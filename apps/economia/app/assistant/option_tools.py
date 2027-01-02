"""Ferramentas: as opções do app."""
import json
import re
from functools import partial
from typing import Callable, NamedTuple

from integrations import anp
from ai import search_prompts
from assistant import common, house_tools
from data import config, export
from flyers import weekly
from helpers import money, text_economia as text
from integrations import postal_code
from services.number_options import NUMBERS
from shared import house_numbers
from shared.text_sizes import NAME
from search import on_its_own
from services import dog_food, ethanol, food_rules, fuel, generics, keeping, offers, options, refuels, restock
from stores import benefits, names, region, routine
from assistant import schema


class Option(NamedTuple):
    name: str            # na ferramenta
    where: tuple         # o caminho na configuração
    valid: Callable      # o valor serve?
    accepts: str         # o que o erro diz que serve
    say: Callable        # a frase da resposta, pelo valor novo
    read: Callable       # o valor de agora, pela configuração
    start: object = None  # o de início, que não fica guardado

    def change(self, value, cfg):
        if not self.valid(value):
            raise schema.ToolError(f"{self.name}: {self.accepts}.")
        place = cfg
        for step in self.where[:-1]:
            if not isinstance(place.get(step), dict):
                place[step] = {}
            place = place[step]
        place.pop(self.where[-1], None)
        if value != self.start:
            place[self.where[-1]] = value
        return self.say(value)


def _at(cfg, where):
    for step in where:
        cfg = cfg.get(step) if isinstance(cfg, dict) else None
    return cfg


def _switch(name, *where, read=None, on=None, off=None, start=None):
    """Um liga e desliga. Sem o read, só o ligado à mão vale como ligado."""
    label = name.replace("_", " ")
    return Option(name, where, lambda v: isinstance(v, bool), "true ou false", lambda v: (on or f"{label} ligado") if v else (off or f"{label} desligado"),
                  read or (lambda cfg: _at(cfg, where) is True), start)


def _number(name, *where, low, high, accepts="", say, read, start=None):
    return Option(name, where, lambda v: type(v) is int and low <= v <= high, accepts or f"de {low} a {high}", say, read, start)


def _person(name, *where):
    return _number(name, "perfil", *where, low=0, high=20, say=lambda v: f"{name} {v}", read=lambda cfg: _at(cfg, ("perfil", *where)) or 0)


def _house_option(name, key, **more):
    return _switch(name, "opcoes", key, read=lambda cfg: options.option(key, cfg), **more)


def _read_limit(name, key):
    return _number(name, "opcoes", key, low=0, high=money.COUNT_LIMIT, accepts=f"de 1 a {money.COUNT_LIMIT}, ou 0 para sem limite", start=options.READ_LIMITS[key],
                   say=lambda v: f"{name.replace('_', ' ')}: {v or 'sem limite'}", read=lambda cfg: options.read_limit(key, cfg) or "sem limite")


def _every(name, key, label, read):
    """De quantos em quantos dias o módulo faz algo sozinho."""
    return _number(name, key, low=0, high=money.EVERY_LIMIT, accepts=f"de 1 a {money.EVERY_LIMIT} dias, ou 0 (nunca)", read=read,
                   say=lambda v: f"{label} a cada {v} {'dia' if v == 1 else 'dias'}" if v else f"{label} só quando pedido")


def _notice(name, key, label):
    return _switch(name, key, on=f"avisa {label} no celular", off=f"não avisa {label} no celular")


PEOPLE = (_person("adultos", "adultos"), _person("criancas", "criancas"), _person("bebes", "bebes"), _person("cachorros", "pets", "cachorro"), _person("gatos", "pets", "gato"))
HOUSE = (
    _house_option("itens_sem_preco", "itens_sem_preco"), _house_option("encartes", "encartes_auto"),
    _house_option("folhetos", "folhetos"),
    _read_limit("paginas_por_folheto", "folheto_paginas"), _read_limit("folhetos_por_busca", "folhetos_busca"), _read_limit("encartes_por_busca", "encartes_busca"),
    _number("avisar_quando_baixar_pct", "opcoes", "baixou_pct", low=options.DROP_SPAN[0], high=options.DROP_SPAN[1], start=options.DROP_PCT,
            say=lambda v: f"avisar quando baixar {v}%", read=options.drop_pct),
    _house_option("backup_sozinho", "backup_auto", start=True))
RESTOCKING = (
    _switch("remedios_do_cronologia", "repor", "cronologia"), _switch("consumiveis_do_inventario", "repor", "inventario"), _switch("reposicao_entra_sozinha", "repor", "entra"),
    _switch("receitas_do_memoria", "repor", "memoria"), _switch("limite_do_mercado", "repor", "limite"), _switch("compra_vira_gasto", "repor", "gasto"), _switch("ja_tem_em_casa", "repor", "casa", read=lambda cfg: restock.restock_enabled(cfg, "casa")),
    _switch("alergias_da_familia", "repor", "alergia", read=food_rules.switched), _switch("remedio_mais_barato", "repor", "generico", read=lambda cfg: restock.restock_enabled(cfg, "generico")),
    _switch("foto_do_que_compram", "repor", "fotos"), _switch("hora_de_sair_do_cronologia", "repor", "sair"))
OUTSIDE = (
    _switch("manter_lojas_em_dia", "lojas_em_dia", read=lambda cfg: cfg.get("lojas_em_dia") is not False, on="as lojas e os benefícios ficam em dia sozinhos",
            off="as lojas e os benefícios só quando pedido"),
    _every("buscar_precos_a_cada_dias", "busca_cada", "procurar os preços", on_its_own.every),
    _switch("sensores", "sensores", on="sensores ligados", off="sensores desligados"),
    _number("etanol_compensa_ate_pct", "etanol_ate", low=ethanol.ETHANOL_RANGE[0], high=ethanol.ETHANOL_RANGE[1], read=ethanol.ethanol_limit,
            accepts="de %d a %d, em %% do preço da gasolina" % ethanol.ETHANOL_RANGE, say=lambda v: f"o etanol compensa até {v}% da gasolina"),
    _switch("postos", "postos", read=fuel.gas_stations_on, on="postos de combustível ligados", off="postos de combustível desligados"),
    _every("buscar_preco_a_cada_dias", "comb_cada", "o preço do combustível", fuel.comb_each),
    _notice("avisar_lojas_novas", "lojas_aviso", "as lojas novas"), _notice("avisar_beneficios_novos", "ben_aviso", "os benefícios novos"),
    _notice("avisar_quem_esta_no_mercado", "mercado_aviso", "quando alguém vai às compras"),
    _notice("avisar_item_que_baixou", "baixou_aviso", "os itens da lista que baixaram de preço"),
    _switch("mercados_que_entregam", "online", "mercados_entrega", read=search_prompts.delivery_enabled,
            on="mercados da região que entregam ligados", off="mercados da região que entregam desligados"))


def _tool_options(a, cfg, of):
    p, repor = cfg.get("perfil") if isinstance(cfg.get("perfil"), dict) else {}, cfg.get("repor") or {}
    info, _ = export.followed_networks(cfg, of)
    return json.dumps({
        "tem_cep": bool(postal_code.cep_digits(cfg.get("cep"))), "raio_km": cfg.get("raio_km") or 2, "tipos": cfg.get("categorias") or [],
        "casa": {o.name: o.read(cfg) for o in PEOPLE},
        "nunca_mostrar": p.get("nunca_produtos") or [], "clubes": [(info.get(c) or {}).get("nome") or c for c in cfg.get("clubes") or []],
        **{o.name: o.read(cfg) for o in HOUSE}, **({"nenhum_folheto_desde": since} if (since := weekly.none_since(cfg)) else {}),
        **{key: house_numbers.get(NUMBERS, cfg.get("opcoes"), key) for key in NUMBERS},
        **{o.name: o.read(cfg) for o in RESTOCKING}, "icms_do_remedio": repor.get("icms") or "o da tabela",
        "descontos": {(info.get(r) or {}).get("nome") or str(r).removeprefix("nome:"): d for r, d in (cfg.get("descontos") or {}).items() if money.discount_pct(cfg, r)} if isinstance(cfg.get("descontos"), dict) else {},
        "combustiveis": [anp.product_name(k) for k in fuel.fuels_cfg(cfg)], "distancia_postos_km": fuel.comb_radius(cfg),
        "etanol_pelos_abastecimentos_pct": refuels.measured_limit(cfg), "carros": refuels.car_names(cfg),
        **{o.name: o.read(cfg) for o in OUTSIDE}, "usar_ia": options.is_ai_enabled(cfg), "distancia_entrega_km": region.delivery_km(cfg),
        **{f"dias_de_{key}": [WEEK[d] for d in (cfg.get("cotidiano") or {}).get(key) or [] if d in WEEK] for key in ("mercado", "feira")},
        "leitura_da_ia": options.reading_level(cfg), **{name: read(cfg) for name, (_, _, read) in STORE_DAYS.items()}, "lojas_diretas": True,
        "listas_prontas": config.default_list(cfg) is not None, "quanto_dura": {k["nome"]: k["dias"] for k in keeping.kinds_now(cfg)}, "racao_dos_cachorros": [d.get("gramas") or d.get("porte") for d in dog_food.dogs_of(cfg)[0]], "quem_so_pede": [n for n in cfg.get("so_pedem") or [] if isinstance(n, str)]}, ensure_ascii=False)


def _tool_how_to_use(a, cfg, of):
    """O que o manual diz, com as telas de que ele fala e o que está ligado."""
    question = str(a.get("pergunta") or "").strip()[:500]
    if not question:
        raise schema.ToolError("pergunta: o que a pessoa quer saber fazer no EconomIA.")
    return schema.MANUAL.response(question, _tool_options({}, cfg, of))


def _change_cep(value, cfg):
    d = re.sub(r"\D", "", str(value))
    if len(d) != 8:
        raise schema.ToolError("cep: os 8 números, como 01000-000.")
    cfg["cep"] = f"{d[:5]}-{d[5:]}"
    g = postal_code.cep_address(d)  # A BrasilAPI confere; Nem o CEP nem o endereço da casa voltam
    return "CEP da casa trocado" + (" (a BrasilAPI conhece esse CEP)" if g and not g.get("nada") else " (a BrasilAPI não conhece esse CEP: confira os números)" if g else "")


def _change_radius(value, cfg):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 1 <= value <= money.RADIUS_MAX:
        raise schema.ToolError(f"raio_km: de 1 a {money.RADIUS_MAX}.")
    cfg["raio_km"] = value
    return f"raio de {str(value).replace('.', ',')} km"


def _change_kinds(value, cfg):
    # só textos: a IA pode mandar uma lista dentro da lista
    kinds = [x for x in dict.fromkeys(x for x in (value if isinstance(value, list) else []) if isinstance(x, str)) if x in ("mercados", "farmacias", "petshops", "online")]
    if not kinds:
        raise schema.ToolError("tipos: pelo menos um de mercados, farmacias, petshops e online.")
    cfg["categorias"] = kinds
    return "lojas: " + ", ".join(kinds)


def _change_house_number(key, value, cfg):
    try:
        [(_, number, sentence)] = house_numbers.changes(NUMBERS, {key: value})
    except ValueError as e:
        raise schema.ToolError(str(e)) from e
    cfg.setdefault("opcoes", {})[key] = number
    return sentence


ALONE = {"alergias_da_familia": "sem_alergia", "ja_tem_em_casa": "sem_casa", "remedio_mais_barato": "sem_generico"}


def _change_alone(option, value, cfg):
    said = option.change(value, cfg)
    cfg["repor"][ALONE[option.name]] = not value  # o desligado à mão não liga de novo sozinho
    return said


def _change_medicine_tax(value, cfg):
    rate, columns = str(value).strip().rstrip("% ").replace(",", "."), generics.rate_columns()
    if rate and rate not in columns:
        raise schema.ToolError("icms_do_remedio: " + (f"um destes, que estão na tabela da Anvisa: {', '.join(columns).replace('.', ',')}; vazio, o da tabela." if columns else
                                                      "ligue o remedio_mais_barato antes e espere a tabela da Anvisa baixar."))
    cfg.setdefault("repor", {}).pop("icms", None)
    if rate:
        cfg["repor"]["icms"] = rate
    return f"ICMS do remédio {rate.replace('.', ',')}%" if rate else "ICMS do remédio pela tabela"


def _change_fuels(value, cfg):
    item_list = value if isinstance(value, list) else []
    ks = [anp.product(x) for x in item_list if isinstance(x, str)]
    if not item_list or not all(ks):
        raise schema.ToolError("combustiveis: pelo menos um de gasolina, gasolina aditivada, etanol, diesel, diesel s10, gnv e gás de cozinha.")
    cfg["combustiveis"] = [k for k, _ in anp.PRODUCTS_LIST if k in ks]
    return "combustíveis: " + ", ".join(anp.product_name(k) for k in cfg["combustiveis"])


def _change_cars(value, cfg):
    cfg["carros"] = refuels.car_names({"carros": value if isinstance(value, list) else []})
    return "carros da casa: " + (", ".join(cfg["carros"]) or "nenhum")


def _change_delivery_distance(value, cfg):
    radius = money.home_radius(cfg)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not radius < value <= region.DELIVERY_MAX:
        raise schema.ToolError(f"distancia_entrega_km: mais que os {names._km_txt(radius)} km das lojas de perto, até {region.DELIVERY_MAX}.")
    cfg["online"] = dict(cfg["online"] if isinstance(cfg.get("online"), dict) else {}, entrega_km=value)
    return f"mercados que entregam até {names._km_txt(value)} km"


DAYS = {"domingo": "dom", "segunda": "seg", "terca": "ter", "quarta": "qua", "quinta": "qui", "sexta": "sex", "sabado": "sab"}
WEEK = {"dom": "domingo", "seg": "segunda", "ter": "terça", "qua": "quarta", "qui": "quinta", "sex": "sexta", "sab": "sábado"}


def _change_days(key, value, cfg):
    days = [DAYS.get(text.norm(str(d)).split("-")[0].split(" ")[0]) for d in value] if isinstance(value, list) else [None]
    if None in days:
        raise schema.ToolError(f"dias_de_{key}: os dias da semana, como sábado.")
    cfg["cotidiano"] = {**(cfg.get("cotidiano") if isinstance(cfg.get("cotidiano"), dict) else {}), key: list(dict.fromkeys(days))}
    return f"{key}: {', '.join(str(d) for d in value)}" if days else f"sem dia de {key}"


def _change_ready_lists(value, cfg):
    """A chave saiu: há listas prontas quando a casa cria uma. O true de antes cria a primeira; para ficar sem, é apagar as que há."""
    if value is not True:
        raise schema.ToolError("listas_prontas: não há mais o que desligar. Sem nenhuma lista pronta, a lista é uma só: apague as que há com economia_editar_lista.")
    if not config.default_list(cfg):
        cfg["listas"] = [{"id": "compras", "nome": "Compras", "comprados": []}]
        config.normalize_default_lists(cfg)
    return f'lista padrão: {config.default_list(cfg)["nome"]}'


STORE_DAYS = {"encontrar_lojas_a_cada_dias": ("lojas_cada", "encontrar lojas", routine.each_store), "beneficios_a_cada_dias": ("ben_cada", "procurar os benefícios", benefits.ben_each)}


def _change_store_days(name, value, cfg):
    """Os dias de cada busca das lojas, em Mais opções; 0 desliga o Manter as lojas em dia, que vale para as duas."""
    key, label, _ = STORE_DAYS[name]
    said = _every(name, key, label, None).change(value, cfg)
    cfg["lojas_em_dia"] = bool(value)
    return said if value else "as lojas e os benefícios só quando pedido"


def _change_always_direct(value, cfg):
    if value is not True:
        raise schema.ToolError("lojas_diretas: a busca direta vale sempre. Para não ver uma loja, economia_mudar_loja com ativa false.")
    return "a busca direta nas lojas vale sempre"


def _change_reading(value, cfg):
    level = text.norm(value)
    if level not in options.READING:
        raise schema.ToolError("leitura_da_ia: nada, pouco, normal ou tudo.")
    want = {k: v for k, v in options.READING[level].items() if v != options.READ_LIMITS.get(k)}
    cfg["opcoes"] = {**{k: v for k, v in (cfg.get("opcoes") or {}).items() if k not in options.READ_LIMITS}, **want}
    return f"a IA lê {level} em cada busca"


def _change_who_asks(value, cfg):
    names = [str(n).strip()[:NAME] for n in value if str(n).strip()] if isinstance(value, list) else []
    cfg["so_pedem"] = names
    return f"só pede, e espera um sim: {', '.join(names)}" if names else "todos põem direto na lista"


def _changes(table):
    return {o.name: o.change for o in table}


# quem muda cada opção, na ordem em que a resposta conta. O carro do Roteiro saiu; o guardado fica (o campo de antes é recusado: check_arguments)
CHANGES = {"cep": _change_cep, "raio_km": _change_radius, "tipos": _change_kinds, **_changes(PEOPLE), **_changes(HOUSE), **{key: partial(_change_house_number, key) for key in NUMBERS},
           **_changes(RESTOCKING), **{o.name: partial(_change_alone, o) for o in RESTOCKING if o.name in ALONE},
           "icms_do_remedio": _change_medicine_tax, **_changes(OUTSIDE[:1]), "combustiveis": _change_fuels, "carros": _change_cars, **_changes(OUTSIDE[1:]),
           "distancia_entrega_km": _change_delivery_distance, "dias_de_mercado": partial(_change_days, "mercado"), "dias_de_feira": partial(_change_days, "feira"),
           "quem_so_pede": _change_who_asks, "quanto_dura": house_tools.change_keep_days, "racao_dos_cachorros": house_tools.change_dogs, "listas_prontas": _change_ready_lists, "lojas_diretas": _change_always_direct,
           "leitura_da_ia": _change_reading, **{name: partial(_change_store_days, name) for name in STORE_DAYS}}


def _tool_change_options(a, cfg, of):
    said = [change(a[name], cfg) for name, change in CHANGES.items() if a.get(name) is not None]
    if not said:
        raise schema.ToolError("Nada a mudar: mande ao menos uma opção. As de agora estão em economia_opcoes.")
    search = " Para os preços da região nova, economia_buscar_agora." if a.get("cep") is not None or a.get("tipos") is not None or a.get("raio_km") is not None else ""
    return "Opções mudadas: " + "; ".join(said) + "." + search, common._redoes("mudar_opcoes", dict(a), "opções")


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
    oid = offers.offer_id(o)
    if oid not in hidden:
        hidden.append(oid)
    return f'Oferta escondida: {o["produto"]}, no {o["_loja"]} (fica em Escondidas).', common._redoes("esconder_oferta", {"_id": oid}, o["produto"])
