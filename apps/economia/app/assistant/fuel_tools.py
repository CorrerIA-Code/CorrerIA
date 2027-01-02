"""Ferramentas: o preço dos combustíveis e do botijão, com o que abastecer e os abastecimentos da casa."""
import secrets

from assistant import common, schema
from helpers import dates, money, text_economia as text
from integrations import anp
from services import ethanol, fuel, fuel_choice, kitchen_gas, refuels
from stores import names

FUEL_NAMES = "gasolina, gasolina aditivada, etanol, diesel, diesel s10 ou gnv"
SHOWN_REFUELS = 20


def _day(iso):
    return f"{iso[8:10]}/{iso[5:7]}"


def _station_line(x, date_of_all):
    where = ", ".join(v for v in (x["rua"], x["bairro"], x.get("cidade"), f"a {str(x['km']).replace('.', ',')} km" if x.get("km") is not None else "") if v)
    when = f", pago pela casa em {_day(x['data'])}" if x.get("pago") else f", {_day(x['data'])}" if x["data"] != date_of_all else ""
    return f"- {money._brl3(x['preco'])}: {x['posto']}" + (f" ({where})" if where else "") + when


def _fuel_lines(products, most):
    out = []
    for p in products:
        out.append(f"{p['nome']}: média {money._brl3(p['media'])} em {p['n']} posto{'s' if p['n'] != 1 else ''} (coleta de {_day(p['data'])}). Os mais baratos:")
        out += [_station_line(x, p["data"]) for x in p["postos"][:most]]
    return out


def _gas_lines(state, cfg, most):
    """O botijão: a média da cidade, as revendas mais baratas e, com ele na Reposição, quando trocar."""
    gas, days = state.get("gas"), kitchen_gas.days_to_swap(cfg)
    if not gas:
        return []
    return [f"Gás de cozinha, o botijão de 13 kg buscado na revenda: média {money._brl3(gas['media'])} em {gas['n']} revenda{'s' if gas['n'] != 1 else ''} de {state['cidade']} "
            f"(coleta de {_day(gas['data'])}). As mais baratas:", *[_station_line(x, gas["data"]) for x in gas["postos"][:most]],
            *([f"Pela Reposição, {kitchen_gas.days_txt(days)}."] if days is not None else [])]


def _choice_lines(state, cfg, prod):
    """Com o que abastecer e se vale ir até os postos mais longe."""
    pick = fuel_choice.answer(state, cfg)
    out = []
    if prod in ("", "gasolina", "etanol") and pick and pick["abasteca"]:
        out.append(f"Na média, o etanol custa {ethanol.share_txt(pick['pct'])} da gasolina. No carro desta casa, compensa até {pick['limite']}%: abasteça com {pick['abasteca']}.")
    if not prod or pick and prod == pick["abasteca"]:
        out += [f"Até o {s['posto']}: {s['ida']}" for s in fuel_choice.stations(state, cfg, pick) if s.get("ida")][:3]
    return out


def _nothing_found(state, prod):
    if state["buscando"]:
        return f"Estou buscando os preços {'do botijão' if prod == anp.GAS else 'dos postos'} na ANP (o arquivo é grande): pergunte de novo daqui a um minuto."
    if prod == anp.GAS:
        return f"A pesquisa da ANP não tem revenda de gás de cozinha em {state['cidade']} nas últimas semanas."
    return state["erro"] or (f"A ANP não tem {anp.product_name(prod).lower()} pesquisado em {state['cidade']} nas últimas semanas." if prod
                             else f"A ANP não tem postos pesquisados em {state['cidade']} nas últimas semanas.")


def _tool_fuel(a, cfg, of):
    prod = anp.product(a.get("produto")) if a.get("produto") not in (None, "") else ""
    if a.get("produto") not in (None, "") and not prod:
        raise schema.ToolError(f"produto: {FUEL_NAMES}; ou gás de cozinha.")
    e = fuel.fuel_state(fetch=True, map_data=False)  # O mapa que não abriu, só no Atualizar da tela
    if not e["cidade"]:
        raise schema.ToolError(e["erro"])
    sel = fuel.fuels_cfg(cfg)
    ps = [p for p in e["produtos"] if (p["produto"] == prod if prod else p["produto"] in sel)]
    gas = _gas_lines(e, cfg, 5 if prod else 3) if prod == anp.GAS or not prod and anp.GAS in sel else []
    if not ps and not gas:
        return _nothing_found(e, prod)
    near = f"a até {names._km_txt(e['raio_km'])} km de casa" if e.get("raio_km") else f"em {e['cidade']}"
    out = [f"Preços dos postos {near} pela pesquisa semanal da ANP (nem todo posto entra toda semana):", *_fuel_lines(ps, 5 if prod else 3), *_choice_lines(e, cfg, prod)] if ps else []
    out += gas
    if e["erro"]:
        out.append(e["erro"] + (" Os preços são os da última leitura." if fuel.COMB["falhou"] else ""))
    if e["velho"]:
        out.append(e["velho"])
    if e["buscando"]:
        out.append("Estou atualizando com o arquivo desta semana: daqui a um minuto pode ter mudado.")
    return "\n".join(out)


def _number_txt(v):
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".").removesuffix("0").removesuffix(",0")


def refuel_txt(x, cfg):
    """«02/01: 40 l de etanol por R$ 167,60 (R$ 4,19 o litro), no Posto da Ana, com 45.230 km»."""
    car = refuels.car_of(x, cfg)
    return (f"{dates.br_date(x['dia'])}: {_number_txt(x['litros'])} {'m³' if x['combustivel'] == 'gnv' else 'l'} de {anp.product_name(x['combustivel']).lower()} por {money.br_price(x['valor'])} "
            f"({money._brl3(x['valor'] / x['litros'])} o litro)" + (f", no {fuel_choice.pretty(x['posto'])}" if x.get("posto") else "") + (", com " + f"{x['km']:,.0f}".replace(",", ".") + " km" if x.get("km") else "")
            + (f", {car}" if car else "") + (", sem encher o tanque" if x.get("parcial") else ""))


def consumption_txt(cfg):
    out = []
    for c in refuels.consumption(cfg):
        if c["combustiveis"]:
            out.append(f"{c['carro'] or 'O carro'} faz " + "; ".join(f"{names._km_txt(v['km_l'])} km por litro com {k}, a {money.br_price(v['custo_km'])} o quilômetro" for k, v in c["combustiveis"].items())
                       + (f". O etanol compensa até {c['limite']}% da gasolina" if c["limite"] else "") + ".")
    return out


def _station_of(name, state):
    """(posto, rua) da pesquisa pelo nome que a pessoa disse, quando é um só; senão, o que ela disse."""
    said = text.norm(name)
    found = {(x["posto"], x["rua"]) for p in state.get("produtos") or [] for x in p["postos"] if said and said in text.norm(x["posto"])}
    return found.pop() if len(found) == 1 else (name, "")


def _car_named(name, cfg):
    cars = refuels.car_names(cfg)
    if len(cars) < 2:
        return ""
    found = [c for c in cars if text.norm(name) and text.norm(name) in text.norm(c)]
    if len(found) != 1:
        raise schema.ToolError(f"carro: diga qual foi abastecido, {', '.join(cars[:-1])} ou {cars[-1]}.")
    return found[0]


def _saved_refuel(cfg, entry_id):
    return next((x for x in refuels.read_refuels(cfg) if x["id"] == entry_id), None)


def _day_of(said):
    return said if dates.data_ok(said) else dates.iso_date(said)


def _tool_refuel(a, cfg, of, prices=None):
    """prices: o fuel_state lido antes, fora da trava da configuração."""
    old = _saved_refuel(cfg, str(a.get("id") or "")) if a.get("id") else {}
    if old is None:
        raise schema.ToolError("Não achei esse abastecimento. Os ids vêm do economia_abastecimentos.")
    entry = {**old, **{k: a[k] for k in ("combustivel", "litros", "valor", "km") if a.get(k) not in (None, "")}, "dia": _day_of(a["dia"]) if a.get("dia") else old.get("dia") or dates.today_br()}
    if not entry["dia"] or entry["dia"] > dates.today_br():
        raise schema.ToolError("dia: a data do abastecimento, até hoje, no formato AAAA-MM-DD.")
    if isinstance(a.get("encheu"), bool):
        entry["parcial"] = not a["encheu"]
    if a.get("posto"):
        entry["posto"], entry["rua"] = _station_of(common._arg_text(a, "posto"), prices or {})
    if a.get("carro") or not old:
        entry["carro"] = _car_named(a.get("carro"), cfg)
    done = refuels.new_refuel(cfg, entry, old.get("id") or secrets.token_hex(5))
    if not done:
        raise schema.ToolError(f"combustivel ({FUEL_NAMES}), litros e valor (o total pago, em reais) são obrigatórios, e o litro precisa sair entre R$ 1 e R$ 50.")
    return "\n".join([("Corrigido: " if old else "Anotado: ") + refuel_txt(done, cfg) + ".", *consumption_txt(cfg)]), {"tipo": "abasteci", "produto": done["combustivel"], "id": done["id"], "item": done}


def _tool_refuels(a, cfg, of):
    done = refuels.read_refuels(cfg)
    if not done:
        return "Nenhum abastecimento anotado. Com dois tanques cheios de cada combustível e os quilômetros do painel, dá para saber quanto o carro faz."
    return "\n".join([*consumption_txt(cfg), f"Abastecimentos ({len(done)}), do mais novo para o mais antigo:", *[f"- {refuel_txt(x, cfg)} (id {x['id']})" for x in done[::-1][:SHOWN_REFUELS]]])


def _tool_delete_refuel(a, cfg, of):
    old = _saved_refuel(cfg, str(a.get("id") or ""))
    if not old:
        raise schema.ToolError("Não achei esse abastecimento. Os ids vêm do economia_abastecimentos.")
    cfg["abastecimentos"] = [x for x in cfg["abastecimentos"] if not (isinstance(x, dict) and x.get("id") == old["id"])]
    return "Apagado: " + refuel_txt(old, cfg) + ".", {"tipo": "apagou_abastecimento", "produto": old["combustivel"], "id": old["id"]}
