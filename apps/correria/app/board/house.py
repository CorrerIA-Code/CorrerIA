"""A casa no quadro: clima, luzes, aberturas, pilhas, segurança, aparelhos, energia e internet."""

import datetime
import json
import re
from data import tables
from integrations import air_quality
from integrations import ha_alerts
from integrations import backup_ha
from integrations.house_assist import TIME
from integrations.house_assist import _br
from integrations.house_assist import _num
from integrations.house_assist import state_txt
from board import catalog
from board import settings
from board import lines
from board import apps
from services import number_options
from shared.text import fold_keep_spaces


def value(s):
    """O estado de um sensor, do jeito que a tela mostra: o número com a unidade, ou o estado em palavras."""
    a = s.get("attributes") or {}
    raw = str(s.get("state") or "")
    if raw in ("unavailable", "unknown", ""):
        return "sem resposta"
    n, unit = _num(raw), str(a.get("unit_of_measurement") or "").strip()
    if n is not None and s.get("entity_id", "").split(".")[0] in ("sensor", "number", "input_number", "counter"):
        # O dinheiro como no resto do app (R$ 1.234,56; R$ 5,79/L)
        real = re.match(r"(?i)(?:R\$|BRL|reais)\s*(?=/|$)", unit)
        if real:
            return lines._brl(n) + unit[real.end():]
        # Abaixo de 10, as duas casas que o sensor tem (0,35 kWh); um menor ainda, até a primeira casa que não é zero (0,04 m³ não vira «0
        # m³»)
        homes = 1 if abs(n) >= 10 else next((c for c in range(2, 7) if round(n, c)), 2)
        txt = f"{n:.{homes}f}".rstrip("0").rstrip(".").replace(".", ",")
        return f"{txt}{'' if unit in ('%', '°') else ' '}{unit}".strip()
    return state_txt(s)


def _is_power(s):
    """Um sensor que mede potência (W ou kW), pela unidade: o device_class às vezes falta."""
    a = s.get("attributes") or {}
    return str(s.get("entity_id", "")).startswith("sensor.") and str(a.get("unit_of_measurement") or "") in ("W", "kW")


def devices(prefs, states, of_device=None):
    """Os aparelhos do painel Energia do Home Assistant (Aparelhos individuais), cada um com o sensor de potência dele: [{id, nome, topo}].
    A potência é a guardada com o aparelho (stat_rate) ou, sem ela, um sensor em W do mesmo aparelho (of_device: {sensor de energia:
    sensor de potência}). topo: não está dentro de outro (included_in_stat), para a soma não contar duas vezes."""
    by_id = {s.get("entity_id"): s for s in states or [] if isinstance(s, dict)}
    devs = [d for d in ((prefs or {}).get("device_consumption") if isinstance(prefs, dict) else None) or [] if isinstance(d, dict)]
    consumptions = {str(d.get("stat_consumption") or "") for d in devs}
    out, seen_items = [], set()
    for d in devs:
        cons = str(d.get("stat_consumption") or "")
        pot = next((d[k] for k in ("stat_rate", "stat_power") if isinstance(d.get(k), str) and d[k]), None) or (of_device or {}).get(cons)
        e = by_id.get(pot)
        if not e or not _is_power(e) or pot in seen_items:
            continue
        seen_items.add(pot)
        name = " ".join(str(d.get("name") or "").split()) or settings._name_of(by_id.get(cons) or e)
        parent = str(d.get("included_in_stat") or "")
        out.append({"id": pot, "nome": name[:60], "topo": not (parent and parent != cons and parent in consumptions)})
    return out


def _powers(states, so=None, names=None):
    """[(nome, id, W)] dos sensores de potência que respondem, do maior para o menor. so: os ids que valem; sem eles, todos os que o Home
    Assistant diz que são de potência. nomes: o nome de cada um na Energia."""
    out, so, names = [], set(so or []), names or {}
    for s in states:
        a = s.get("attributes") or {}
        unit, w = str(a.get("unit_of_measurement") or ""), _num(s.get("state"))
        if not _is_power(s) or w is None or (s["entity_id"] not in so if so else a.get("device_class") != "power"):
            continue
        out.append((names.get(s["entity_id"]) or settings._name_of(s), s["entity_id"], w * 1000 if unit == "kW" else w))
    return sorted(out, key=lambda x: -x[2])


def _w(w):
    return f"{_br(w / 1000, 2)} kW" if w >= 1000 else f"{_br(w, 0)} W"


def automatic(energy):
    """(ids, nomes) do que uma lista pronta usa sem escolha: os aparelhos da Energia de cima (topo), ou nada (todos os de
    potência)."""
    top = [a for a in energy or [] if a.get("topo")]
    return [a["id"] for a in top], {a["id"]: a["nome"] for a in top}


def time_of(states):
    """A entidade do tempo (a primeira weather.* que responde, como o casa_estado), ou None."""
    w = sorted((s for s in states or [] if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("weather.")
                and s.get("state") not in ("unavailable", "unknown", None)), key=lambda s: s["entity_id"])
    return w[0] if w else None


def weather_info(states, forecast=None, today=None, air=None):
    """O tempo para desenhar, ou None sem a entidade:
    {un, agora: {cond, texto, temp?, sensacao?, umidade?, vento?}, dias: [{nome, curto, cond, texto, max?, min?, chuva?}]}.
    cond é a condição do Home Assistant (sunny, rainy…), de onde a tela tira o ícone. ar: a leitura do air_quality, que vai junto."""
    s = time_of(states)
    if not s:
        return None
    a = s.get("attributes") or {}
    text = lambda c: TIME.get(c, str(c or "sem previsão")).capitalize()  # noqa: E731
    cond = lambda c: c if isinstance(c, str) and re.fullmatch(r"[a-z-]{1,20}", c) else ""  # noqa: E731
    now = {"cond": cond(s.get("state")), "texto": text(s.get("state"))}
    for k, src in (("temp", "temperature"), ("sensacao", "apparent_temperature"), ("umidade", "humidity"), ("vento", "wind_speed")):
        n = _num(a.get(src))
        if n is not None:
            now[k] = round(n)
    if "vento" in now:
        now["vento_un"] = str(a.get("wind_speed_unit") or "km/h")[:8]
    today = today or datetime.date.today()
    days = []
    for i, d in enumerate([x for x in forecast or [] if isinstance(x, dict)][:catalog.FORECAST_DAYS]):
        try:
            day = datetime.date.fromisoformat(str(d.get("datetime") or "")[:10])
        except ValueError:
            day = today + datetime.timedelta(days=i)
        name = "Hoje" if day <= today else "Amanhã" if day == today + datetime.timedelta(days=1) else catalog.DAYS[day.weekday()]
        x = {"nome": name, "curto": "Hoje" if day <= today else catalog.SHORT_DAYS[day.weekday()], "cond": cond(d.get("condition")), "texto": text(d.get("condition"))}
        for k, src in (("max", "temperature"), ("min", "templow"), ("chuva", "precipitation_probability")):
            n = _num(d.get(src))
            if n is not None:
                x[k] = round(n)
        days.append(x)
    return {"un": str(a.get("temperature_unit") or "°C")[:4], "agora": now, "dias": days, **({"ar": air} if air else {})}


def time_rows(states, forecast=None, today=None, air=None):
    """A pronta Tempo: agora (a condição e a temperatura) e a previsão de hoje e dos próximos dias
    (weather.get_forecasts, que o servidor busca), com a mínima, a máxima e a chance de chuva."""
    s = time_of(states)
    if not s:
        return []
    a = s.get("attributes") or {}
    unit = str(a.get("temperature_unit") or "°C")
    t = _num(a.get("temperature"))
    cond = lambda c: TIME.get(c, str(c or "sem previsão")).capitalize()  # noqa: E731
    rows = [{"nome": "Agora", "valor": cond(s.get("state")) + (f" · {_br(t, 0)} {unit}" if t is not None else ""), "destaque": True}]
    if air:
        rows.append({"nome": "Qualidade do ar", "valor": air_quality.text(air)})
    today = today or datetime.date.today()
    for i, d in enumerate([x for x in forecast or [] if isinstance(x, dict)][:catalog.WEATHER_DAYS]):
        try:
            day = datetime.date.fromisoformat(str(d.get("datetime") or "")[:10])
        except ValueError:
            day = today + datetime.timedelta(days=i)
        name = "Hoje" if day <= today else "Amanhã" if day == today + datetime.timedelta(days=1) else catalog.DAYS[day.weekday()]
        mx, mn, rain = _num(d.get("temperature")), _num(d.get("templow")), _num(d.get("precipitation_probability"))
        v = cond(d.get("condition"))
        rains = d.get("condition") in ("rainy", "pouring", "lightning-rainy", "snowy-rainy")
        if rain and rains:  # «Chuva (80%)», em vez de «Chuva · 80% de chuva»
            v += f" ({_br(rain, 0)}%)"
        if mx is not None:
            v += f" · {_br(mn, 0)} a {_br(mx, 0)} {unit}" if mn is not None else f" · {_br(mx, 0)} {unit}"
        if rain and not rains:
            v += f" · {_br(rain, 0)}% de chuva"
        rows.append({"nome": name, "valor": v})
    return rows


def _weather(states, map_data):
    """Clima da casa: a temperatura (a média, com mais de um sensor no cômodo) e a umidade de cada cômodo."""
    temp, humidity = {}, {}
    for s in states:
        eid, a = str(s.get("entity_id") or ""), s.get("attributes") or {}
        area, n = map_data.get(eid), _num(s.get("state"))
        if not eid.startswith("sensor.") or not area or n is None or catalog.NOT_WEATHER.search(f"{eid} {settings._name_of(s)}"):
            continue
        unit, dc = str(a.get("unit_of_measurement") or ""), a.get("device_class")
        if dc == "temperature" or unit in ("°C", "°F"):
            temp.setdefault(area, []).append((n, unit or "°C"))
        elif dc == "humidity" and unit == "%":
            humidity.setdefault(area, []).append(n)
    rows = []
    for area in sorted(set(temp) | set(humidity), key=fold_keep_spaces):
        # Cada parte com o ícone dela (PARTES); o valor em texto fica para quem ainda não desenha as partes
        parts = [{"ic": "temperatura", "texto": f"{_br(sum(x for x, _ in temp[area]) / len(temp[area]), 1)} {temp[area][0][1]}"}] if area in temp else []
        if area in humidity:
            parts.append({"ic": "umidade", "texto": f"{_br(sum(humidity[area]) / len(humidity[area]), 0)}%"})
        # No cartão, a temperatura grande e a umidade embaixo (só a umidade: ela grande)
        card = {"ic": parts[0]["ic"], "grande": parts[0]["texto"].replace(" °C", "°").replace(" °F", "°"),
                  **({"pequeno": f"umidade {parts[1]['texto']}"} if len(parts) > 1 else {})}
        rows.append({"nome": area, "valor": " · ".join(p["texto"] for p in parts), "partes": parts, "cartao": card})
    return rows[:catalog.MAX_SENSORS]


def lights_of(states):
    """As luzes, sem os grupos de luzes."""
    return [s for s in states if str(s.get("entity_id") or "").startswith("light.") and not (s.get("attributes") or {}).get("entity_id")]


def _lights(states, map_data):
    """Luzes acesas: quantas de quantas e cada uma acesa, com o cômodo."""
    lights = lights_of(states)
    if not lights:
        return []
    lit = sorted((s for s in lights if s.get("state") == "on"), key=lambda s: (fold_keep_spaces(map_data.get(s["entity_id"]) or "~"), fold_keep_spaces(settings._name_of(s))))
    return [{"nome": "Acesas", "valor": f"{len(lit)} de {len(lights)}" if lit else "nenhuma", "destaque": True}] + \
        [{"nome": settings._name_of(s), "valor": map_data.get(s["entity_id"]) or "acesa"} for s in lit[:catalog.MAX_SENSORS - 1]]


OPEN_ONE = {"door": "aberta", "window": "aberta", "garage_door": "aberta", "opening": "aberto", "gate": "aberto", "garage": "aberta"}


def openings_of(states):
    """(quantas há, [(o estado, «aberta»)]): os sensores de abertura ligados, as portas da garagem e os portões abertos e as
    fechaduras destrancadas."""
    seen_items, open_items = 0, []
    for s in states:
        eid, st = str(s.get("entity_id") or ""), s.get("state")
        dom, dc = eid.split(".")[0], (s.get("attributes") or {}).get("device_class")
        if dom == "binary_sensor" and dc in OPEN_ONE:
            seen_items += 1
            if st == "on":
                open_items.append((s, OPEN_ONE[dc]))
        elif dom == "cover" and dc in ("door", "garage", "gate", "window"):
            seen_items += 1
            if st in ("open", "opening"):
                open_items.append((s, OPEN_ONE[dc]))
        elif dom == "lock":
            seen_items += 1
            if st in ("unlocked", "open", "opening"):
                open_items.append((s, "destrancada"))
    return seen_items, open_items


def _openings(states, map_data):
    """Portas e janelas: as abertas agora, com o cômodo."""
    seen_items, open_items = openings_of(states)
    if not seen_items:
        return []
    return [{"nome": "Abertas agora", "valor": str(len(open_items)) if open_items else "tudo fechado", "destaque": True}] + \
        [{"nome": settings._name_of(s), "valor": " · ".join(x for x in (map_data.get(s["entity_id"]), how) if x)} for s, how in open_items[:catalog.MAX_SENSORS - 1]]


def _batteries(text):
    """{sensor: «CR2032»} do inventario_pilhas em JSON; {} quando o InventarIA não o manda."""
    try:
        rows = json.loads(text or "{}").get("aparelhos") or []
        return {str(eid): _cuts(a.get("pilha"), 24) for a in rows if a.get("pilha") for eid in a.get("sensores") or []}
    except (ValueError, AttributeError, TypeError):
        return {}


def _battery_list(states, batteries=None):
    """Baterias fracas: as que chegaram ao número da casa (Avisar a bateria com) e as que o aparelho diz que estão fracas, a mais fraca antes.
    Com a pilha que o aparelho usa, do InventarIA (pilhas: {sensor: tipo})."""
    seen_items, weak, low = 0, [], number_options.chosen("bateria_fraca")
    for s in states:
        eid, a = str(s.get("entity_id") or ""), s.get("attributes") or {}
        if a.get("device_class") != "battery":
            continue
        if eid.startswith("sensor.") and str(a.get("unit_of_measurement") or "") == "%":
            n = _num(s.get("state"))
            if n is None:
                continue
            seen_items += 1
            if n <= low:
                weak.append((n, s, f"{_br(n, 0)}%"))
        elif eid.startswith("binary_sensor."):
            seen_items += 1
            if s.get("state") == "on":  # o sensor de bateria ligado é a bateria fraca
                weak.append((-1, s, "fraca"))
    if not seen_items:
        return []
    weak.sort(key=lambda x: x[0])
    kind = lambda s: (batteries or {}).get(s["entity_id"])  # noqa: E731
    return [{"nome": "Fracas", "valor": str(len(weak)) if weak else f"todas acima de {low}%", "destaque": True}] + \
        [{"nome": settings._name_of(s), "valor": f"{v} · {kind(s)}" if kind(s) else v, "tom": "atrasado",
          "cartao": {"ic": "bateria", "grande": v, **({"pequeno": kind(s)} if kind(s) else {})},
          **({"n": round(n, 1), "de": 100} if n >= 0 else {})} for n, s, v in weak[:catalog.MAX_SENSORS - 1]]  # A barra de 0 a 100


def _cuts(t, n=40):
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def _alive(s):
    return s.get("state") not in ("unavailable", "unknown", None)


def _playing(states, map_data):
    """Tocando agora: quantos tocam e, em cada um, o título e o artista (ou o app)."""
    players = [s for s in states if str(s.get("entity_id") or "").startswith("media_player.") and _alive(s)]
    if not players:
        return []
    playing = sorted((s for s in players if s.get("state") == "playing"), key=lambda s: (fold_keep_spaces(map_data.get(s["entity_id"]) or "~"), fold_keep_spaces(settings._name_of(s))))

    def what(s):
        a = s.get("attributes") or {}
        return _cuts(" · ".join(str(x) for x in (a.get("media_title"), a.get("media_artist") or a.get("media_series_title") or a.get("app_name")) if x)) or "tocando"
    return [{"nome": "Tocando", "valor": f"{len(playing)} de {len(players)}" if playing else "nada agora", "destaque": True}] + \
        [{"nome": settings._name_of(s), "valor": what(s), "tom": "tocando"} for s in playing[:catalog.MAX_SENSORS - 1]]  # O título não vira alerta


AIR_MODE = {"cool": "esfriando", "heat": "aquecendo", "heat_cool": "automático", "auto": "automático", "dry": "secando", "fan_only": "ventilando"}
# O ícone de cada modo no cartão (quem desenha escolhe o desenho e a animação)
IC_AIR = {"cool": "frio", "heat": "calor", "heat_cool": "auto", "auto": "auto", "dry": "seco", "fan_only": "vento"}


def _air(states, map_data):
    """Ar-condicionado: quantos estão ligados e, em cada um, o modo e a temperatura escolhida (e a de agora)."""
    airs = [s for s in states if str(s.get("entity_id") or "").startswith("climate.") and _alive(s)]
    if not airs:
        return []
    enabled = sorted((s for s in airs if s.get("state") != "off"), key=lambda s: fold_keep_spaces(settings._name_of(s)))

    def how(s):
        a = s.get("attributes") or {}
        target, current = _num(a.get("temperature")), _num(a.get("current_temperature"))
        parts = [AIR_MODE.get(s.get("state"), state_txt(s))]
        if target is not None:
            parts.append(f"{_br(target, 1)}°")
        if current is not None:
            parts.append(f"agora {_br(current, 1)}°")
        return " · ".join(parts)

    def card(s):
        """O cartão de um ar ligado: o ícone do modo, o modo, a temperatura escolhida (grande) e a de agora."""
        a = s.get("attributes") or {}
        target, current = _num(a.get("temperature")), _num(a.get("current_temperature"))
        return {"ic": IC_AIR.get(s.get("state"), "ligado"), "titulo": AIR_MODE.get(s.get("state"), state_txt(s)),
                **({"grande": f"{_br(target, 1)}°"} if target is not None else {}), **({"pequeno": f"agora {_br(current, 1)}°"} if current is not None else {})}
    return [{"nome": "Ligados", "valor": f"{len(enabled)} de {len(airs)}" if enabled else "todos desligados", "destaque": True}] + \
        [{"nome": settings._name_of(s), "valor": how(s), "cartao": card(s)} for s in enabled[:catalog.MAX_SENSORS - 1]]


def _security(states, map_data):
    """Fechaduras e alarme: o alarme em destaque e cada fechadura, as destrancadas antes."""
    alarms = [s for s in states if str(s.get("entity_id") or "").startswith("alarm_control_panel.") and _alive(s)]
    locks = [s for s in states if str(s.get("entity_id") or "").startswith("lock.") and _alive(s)]
    if not alarms and not locks:
        return []
    rows = [{"nome": settings._name_of(s), "valor": state_txt(s), "destaque": True} for s in alarms]
    open_ones = [s for s in locks if s.get("state") in ("unlocked", "open", "opening", "jammed")]
    if locks:
        rows.append({"nome": "Fechaduras", "valor": (f"{len(open_ones)} destrancada" + ("s" if len(open_ones) > 1 else "")) if open_ones else "todas trancadas",
                       **({} if alarms else {"destaque": True})})
    rows += [{"nome": settings._name_of(s), "valor": state_txt(s)} for s in sorted(locks, key=lambda s: (s.get("state") == "locked", fold_keep_spaces(settings._name_of(s))))]
    return rows[:catalog.MAX_SENSORS]


# os domínios que não contam como um aparelho sem resposta (o que não é aparelho, ou some e volta sozinho)
NO_EXTERNAL_RESPONSE = (*catalog.OFF_BOARD, "button", "event", "image", "camera", "select", "number", "text", "input_button", "sun", "weather", "calendar", "todo", "stt", "wake_word")


def _without_answer(states, map_data):
    """Sem resposta: quantos aparelhos o Home Assistant não alcança e quais, com o cômodo."""
    muted_list = sorted((s for s in states if s.get("state") == "unavailable" and str(s.get("entity_id") or "").split(".")[0] not in NO_EXTERNAL_RESPONSE),
                   key=lambda s: (fold_keep_spaces(map_data.get(s["entity_id"]) or "~"), fold_keep_spaces(settings._name_of(s))))
    return [{"nome": "Sem resposta", "valor": str(len(muted_list)) if muted_list else "tudo respondendo", "destaque": True}] + \
        [{"nome": settings._name_of(s), "valor": map_data.get(s["entity_id"]) or "", "tom": "atrasado"} for s in muted_list[:catalog.MAX_SENSORS - 1]]  # Em vermelho


def _home_up_to_date(states, now=None, backup=None, urgent=None, stale_since=""):
    """Casa em dia: as atualizações pendentes (update.* ligado), as automações desligadas e o último backup (a mesma regra do
    casa_manutencao, no backup_ha.py). backup: o que o Home Assistant diz de onde ele está. urgente: a correção grave que falta nesta
    versão ({corrigido, seguranca}), que vem primeiro. stale_since: o dia em que as listas das falhas pararam de abrir."""
    ups = sorted((s for s in states if str(s.get("entity_id") or "").startswith("update.") and s.get("state") == "on"), key=lambda s: fold_keep_spaces(settings._name_of(s)))
    autos = [s for s in states if str(s.get("entity_id") or "").startswith("automation.") and s.get("state") == "off"]
    ha = next((s for s in ups if (s.get("attributes") or {}).get("title") == "Home Assistant Core"), None) if urgent else None
    ups = [s for s in ups if s is not ha]
    n = len(ups) + bool(urgent)
    rows = [{"nome": "Atualizações", "valor": str(n) if n else "em dia", "destaque": True}]
    if urgent:
        new_one = ha_alerts.version(((ha or {}).get("attributes") or {}).get("latest_version"))
        new_one = ha_alerts.spelled_out(new_one) if new_one and new_one >= ha_alerts.version(urgent["corrigido"]) else urgent["corrigido"]
        rows.append({"nome": "Home Assistant", "valor": f"Atualize hoje · {new_one}", "tom": "atrasado", "urgente": urgent})
    if stale_since:
        rows.append({"nome": "Falhas graves do Home Assistant", "valor": f"sem resposta desde {stale_since[8:]}/{stale_since[5:7]}"})
    rows += [{"nome": _cuts((s.get("attributes") or {}).get("title") or settings._name_of(s)), "valor": _cuts((s.get("attributes") or {}).get("latest_version") or "", 20)}
               for s in ups[:3 if urgent else 4]]
    rows.append({"nome": "Automações desligadas", "valor": str(len(autos)) if autos else "nenhuma"})
    bk = backup_ha.row(states, backup, now)
    if bk:
        rows.append({"nome": "Último backup", "valor": " · ".join(x for x in (bk["dia"] or "ainda não houve", bk["onde"][:1].upper() + bk["onde"][1:], *bk["motivos"]) if x),
                       **({"tom": bk["tom"]} if bk["tom"] else {}),
                       # o caminho para resolver fica fora do cartão (a linha no alto dos Gráficos): o que falta, e em que lugar
                       **({"backup": {"tipo": bk["tipo"], "lugar": bk.get("falhou", ""), "motivo": ". ".join(bk["motivos"])}} if bk["tipo"] else {})})
    return rows[:catalog.MAX_SENSORS]


MONEY = r"-?R\$\s?-?[\d.]+,\d{2}"


def _fuel(text):
    """Combustível: o texto da ferramenta combustivel do EconomIA (a pesquisa da ANP), uma linha por combustível: a
    média e o menor preço; com a gasolina e o etanol, com qual abastecer no carro da casa. Buscando, a linha que diz; sem o formato, nenhuma linha."""
    t = str(text or "")
    if not t:
        return []
    rows, prod = [], None
    for l in t.splitlines():
        m = re.match(r"^([^-][^:]{1,40}): média (R\$\s?[\d.,]+) em \d+ posto", l.strip())
        if m:
            prod = {"nome": m.group(1).strip(), "valor": m.group(2)}
            rows.append(prod)
            continue
        m = re.match(r"^- (R\$\s?[\d.,]+):", l.strip())
        if m and prod and "·" not in prod["valor"]:
            prod["valor"] = f"{prod['valor']} · menor {m.group(1)}"
    if rows:
        pick = re.search(r"abasteça com (\w+)", t)
        return rows[:catalog.MAX_SENSORS - 1] + ([{"nome": "Abasteça com", "valor": pick.group(1)}] if pick else [])
    return [lines._nothing("Buscando os preços na ANP")] if "buscando" in fold_keep_spaces(t) else []


def _balance(summary, forecast):
    """Saldo e mês: da linha «Caixa:» do resumo do GerencIA (o saldo de hoje e o mês) e da primeira linha da
    previsao_mes (a previsão de gastos)."""
    rows = []
    m = re.search(rf"Caixa: saldo de hoje ({MONEY})\. Neste mês: entrou ({MONEY}), saiu ({MONEY}), a receber ({MONEY}), "
                  rf"a pagar ({MONEY})\. Atrasado: ({MONEY})", str(summary or ""))
    c = lambda ic: {"cartao": {"ic": ic}}  # noqa: E731 (o ícone de cada linha no cartão)
    if m:
        rows = [{"nome": "Saldo de hoje", "valor": m.group(1), "destaque": True}, {"nome": "Entrou no mês", "valor": m.group(2), **c("entrada")},
                  {"nome": "Saiu no mês", "valor": m.group(3), **c("saida")}, {"nome": "A receber", "valor": m.group(4), **c("entrada")},
                  {"nome": "A pagar", "valor": m.group(5), **c("saida")}]
        if re.sub(r"\D", "", m.group(6)).strip("0"):
            rows.append({"nome": "Atrasado", "valor": m.group(6), "tom": "atrasado", **c("conta")})
    p = re.search(rf"Previsão de gastos de [^:]+: ({MONEY})", str(forecast or ""))
    if p:
        rows.append({"nome": "Gastos previstos no mês", "valor": p.group(1), **c("dinheiro")})
    return rows[:catalog.MAX_SENSORS]


MOVE = ("motion", "occupancy", "presence")


def _movement(states, map_data, now=None):
    """Movimento agora: os sensores de movimento, ocupação e presença ligados, com o cômodo e desde quando."""
    sens = [s for s in states if str(s.get("entity_id") or "").startswith("binary_sensor.") and (s.get("attributes") or {}).get("device_class") in MOVE]
    if not sens:
        return []
    on = sorted((s for s in sens if s.get("state") == "on"), key=lambda s: (fold_keep_spaces(map_data.get(s["entity_id"]) or "~"), fold_keep_spaces(settings._name_of(s))))
    return [{"nome": "Com movimento", "valor": f"{len(on)} de {len(sens)}" if on else "nenhum", "destaque": True}] + \
        [{"nome": map_data.get(s["entity_id"]) or settings._name_of(s), "valor": apps._since(s, now) or "agora"} for s in on[:catalog.MAX_SENSORS - 1]]


def _enabled_items(states, map_data):
    """Ligados agora: as tomadas e os interruptores (switch) e os ventiladores (fan) ligados, com o cômodo."""
    everything = [s for s in states if str(s.get("entity_id") or "").split(".")[0] in ("switch", "fan")]
    if not everything:
        return []
    on = sorted((s for s in everything if s.get("state") == "on"), key=lambda s: (fold_keep_spaces(map_data.get(s["entity_id"]) or "~"), fold_keep_spaces(settings._name_of(s))))
    return [{"nome": "Ligados", "valor": f"{len(on)} de {len(everything)}" if on else "nenhum", "destaque": True}] + \
        [{"nome": settings._name_of(s), "valor": map_data.get(s["entity_id"]) or "ligado"} for s in on[:catalog.MAX_SENSORS - 1]]


VACUUMS = {"cleaning": "limpando", "docked": "na base", "returning": "voltando para a base", "idle": "parado", "paused": "pausado",
          "error": "com erro", "unavailable": "sem resposta"}


def _vacuum_cleaner(states, map_data):
    """Aspirador: o que cada robô (vacuum.*) está fazendo e a bateria."""
    out = []
    for s in sorted((s for s in states if str(s.get("entity_id") or "").startswith("vacuum.")), key=lambda s: fold_keep_spaces(settings._name_of(s))):
        b = _num((s.get("attributes") or {}).get("battery_level"))
        st = str(s.get("state") or "")
        out.append({"nome": settings._name_of(s), "valor": VACUUMS.get(st, st) + (f" · bateria {int(b)}%" if b is not None else ""),
                    **({"tom": "atrasado"} if st == "error" else {}), **({"n": round(b, 1)} if b is not None else {})})
    return out[:catalog.MAX_SENSORS]


def _wake_alarms(states, map_data, now=None):
    """Despertadores: o próximo alarme do celular de cada pessoa (o sensor next_alarm do app do Home Assistant, achado pelo
    rastreador da pessoa: device_tracker.x e sensor.x_next_alarm). O nome do aparelho nunca aparece: sem a pessoa, fica de fora."""
    by_id = {s.get("entity_id"): s for s in states}
    now = now or datetime.datetime.now().astimezone()
    findings = []
    for p in (s for s in states if str(s.get("entity_id") or "").startswith("person.")):
        for t in (p.get("attributes") or {}).get("device_trackers") or []:
            s = by_id.get(f"sensor.{str(t).split('.', 1)[-1]}_next_alarm")
            try:
                dt = datetime.datetime.fromisoformat(str((s or {}).get("state") or "").replace("Z", "+00:00")).astimezone(now.tzinfo)
            except ValueError:
                continue
            if dt >= now - datetime.timedelta(minutes=1):
                findings.append((dt, settings._name_of(p)))
                break
    def when(dt):
        d = (dt.date() - now.date()).days
        day = "hoje" if d == 0 else "amanhã" if d == 1 else catalog.SHORT_DAYS[dt.weekday()].lower() if d < 7 else dt.strftime("%d/%m")
        return f"{day} {dt:%H:%M}"
    return [{"nome": n, "valor": when(dt)} for dt, n in sorted(findings)][:catalog.MAX_SENSORS]


def _energy_today(data):
    """O que cada medidor de energia gastou no dia, com o do dia anterior: dados é a lista [{nome, hoje, antes, un}], do maior para o menor."""
    if not isinstance(data, list) or not data:
        return []
    return [{"nome": d["nome"], "valor": f"{_br(d['hoje'], 1)} {d['un']}" + (f" · ontem {_br(d['antes'], 1)}" if d.get("antes") is not None else ""),
             "n": round(d["hoje"], 2), **({"ref": round(d["antes"], 2)} if isinstance(d.get("antes"), (int, float)) else {})}  # A marca de ontem
            for d in data if isinstance(d, dict) and d.get("nome") and isinstance(d.get("hoje"), (int, float))][:catalog.MAX_SENSORS]


def _json_of(text):
    try:
        v = json.loads(text) if isinstance(text, str) else text
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def _time_of(iso, now=None):
    """«hoje 14:03», «amanhã 05:12», «ontem 22:10» ou «12/11 08:00», na hora daqui; "" sem a data."""
    try:
        t = datetime.datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
    except ValueError:
        return ""
    now = now or datetime.datetime.now().astimezone()
    t = t.astimezone(now.tzinfo) if t.tzinfo else t
    d = (t.date() - now.date()).days
    return ("hoje" if d == 0 else "amanhã" if d == 1 else "ontem" if d == -1 else t.strftime("%d/%m")) + f" {t:%H:%M}"


DANGER = {"smoke": "fumaça", "gas": "gás", "carbon_monoxide": "monóxido", "moisture": "vazamento"}


def _alerts(states, map_data):
    """Alertas da casa: os sensores de fumaça, gás, monóxido e vazamento (binary_sensor); disparados em vermelho."""
    sens = [s for s in states if str(s.get("entity_id") or "").startswith("binary_sensor.") and (s.get("attributes") or {}).get("device_class") in DANGER]
    if not sens:
        return []
    on = [s for s in sens if s.get("state") == "on"]
    if not on:
        return [{"nome": "Tudo certo", "valor": f"{len(sens)} sensor{'es' if len(sens) != 1 else ''}", "destaque": True}]
    return [{"nome": "Alertas", "valor": str(len(on)), "destaque": True, "tom": "atrasado"}] + \
        [{"nome": map_data.get(s["entity_id"]) or settings._name_of(s), "valor": DANGER[s["attributes"]["device_class"]], "tom": "atrasado"} for s in on[:catalog.MAX_SENSORS - 1]]


AR_CASA = {"carbon_dioxide": ("CO₂", "ppm", "co2"), "pm25": ("PM2,5", "µg/m³", "pm25")}


def _home_air(states, map_data, limits=None):
    """Ar da casa: o CO₂ e a poeira fina (PM2,5) de cada sensor, com bom, médio ou ruim (o ruim primeiro, em vermelho). limites: os que a pessoa pôs no quadro."""
    out, lim = [], tables.limits(limits)
    for s in states:
        dc = (s.get("attributes") or {}).get("device_class")
        v = _num(s.get("state"))
        if not str(s.get("entity_id") or "").startswith("sensor.") or dc not in AR_CASA or v is None:
            continue
        label_text, unit, k = AR_CASA[dc]
        level = "bom" if v < lim[f"{k}_bom"] else "médio" if v < lim[f"{k}_medio"] else "ruim"
        out.append((level != "ruim", fold_keep_spaces(map_data.get(s["entity_id"]) or settings._name_of(s)),
                    {"nome": map_data.get(s["entity_id"]) or settings._name_of(s), "valor": f"{label_text} {_br(v, 0)} {unit} · {level}", **({"tom": "atrasado"} if level == "ruim" else {})}))
    return [x[2] for x in sorted(out, key=lambda x: x[:2])][:catalog.MAX_SENSORS]


def _energy_month(data):
    """Energia do mês: o consumo do mês até agora de cada medidor (as estatísticas do Home Assistant, que o server.py lê:
    [{nome, mes, un, reais?}]), com os reais pelo preço do kWh do GerencIA."""
    if not isinstance(data, list) or not data:
        return []
    return [{"nome": d["nome"], "valor": f"{_br(d['mes'], 0)} {d.get('un') or 'kWh'}" + (f" · {lines._brl(d['reais'])}" if d.get("reais") else ""),
             "n": round(d["mes"], 1)} for d in data if isinstance(d, dict) and d.get("nome") and isinstance(d.get("mes"), (int, float))][:catalog.MAX_SENSORS]


def _internet(states, map_data):
    """Internet: o download, o upload e o ping do teste de velocidade do Home Assistant (os sensores com «download», «upload» e
    «ping» no nome)."""
    def finds(word, ms):
        for s in states:
            eid, a = str(s.get("entity_id") or ""), s.get("attributes") or {}
            unit = str(a.get("unit_of_measurement") or "")
            if eid.startswith("sensor.") and word in fold_keep_spaces(f"{eid} {a.get('friendly_name') or ''}") and _num(s.get("state")) is not None \
                    and ((unit == "ms") if ms else ("bit/s" in unit or unit.lower() in ("mbps", "kbps", "gbps"))):
                return _num(s["state"]), unit
        return None
    rows = []
    for name, word, ms in (("Download", "download", False), ("Upload", "upload", False), ("Ping", "ping", True)):
        v = finds(word, ms)
        if v:
            rows.append({"nome": name, "valor": f"{_br(v[0], 0 if ms or v[0] >= 10 else 1)} {v[1]}"})
    return rows


def _phones(states, map_data):
    """Celulares da casa: a bateria do celular de cada pessoa (o sensor battery_level do app do Home Assistant, achado pelo
    rastreador dela, como os Despertadores); carregando, diz; com 20% ou menos e sem carregar, em vermelho."""
    by_id = {s.get("entity_id"): s for s in states}
    out = []
    for p in sorted((s for s in states if str(s.get("entity_id") or "").startswith("person.")), key=lambda s: fold_keep_spaces(settings._name_of(s))):
        for t in (p.get("attributes") or {}).get("device_trackers") or []:
            slug = str(t).split(".", 1)[-1]
            b = _num((by_id.get(f"sensor.{slug}_battery_level") or {}).get("state"))
            if b is None:
                continue
            workload = str((by_id.get(f"sensor.{slug}_battery_state") or {}).get("state") or "").lower() in ("charging", "full")
            out.append({"nome": settings._name_of(p), "valor": f"{int(b)}%" + (" · carregando" if workload else ""), "n": round(b, 1), "de": 100,
                        **({"tom": "atrasado"} if b <= number_options.chosen("bateria_fraca") and not workload else {})})
            break
    return out[:catalog.MAX_SENSORS]


def _plants(states, map_data, limits=None):
    """Plantas: os sensores de umidade da terra (sensor moisture); as abaixo do limite (o do quadro ou o da tabela) pedem água (primeiro, em vermelho)."""
    seca = tables.limits(limits)["terra_seca"]
    sens = [s for s in states if str(s.get("entity_id") or "").startswith("sensor.") and (s.get("attributes") or {}).get("device_class") == "moisture"
            and _num(s.get("state")) is not None]
    if not sens:
        return []
    dry = [s for s in sens if _num(s["state"]) < seca]
    rows = [{"nome": "Pedem água", "valor": f"{len(dry)} de {len(sens)}" if dry else "nenhuma", "destaque": True}]
    for s in sorted(sens, key=lambda s: _num(s["state"])):
        v = _num(s["state"])
        rows.append({"nome": settings._name_of(s), "valor": f"{_br(v, 0)}%" + (" · regar" if v < seca else ""), "n": round(v, 1), "de": 100,
                       **({"tom": "atrasado"} if v < seca else {})})
    return rows[:catalog.MAX_SENSORS]


def _doorbell(states, map_data, now=None):
    """Campainha: quando cada uma tocou pela última vez (o event.* de campainha, com a hora no estado; ou um sensor com
    «campainha» ou «doorbell» no nome, pela última vez que ligou)."""
    out = []
    for s in states:
        eid, a = str(s.get("entity_id") or ""), s.get("attributes") or {}
        name = fold_keep_spaces(f"{eid} {a.get('friendly_name') or ''}")
        if eid.startswith("event.") and (a.get("device_class") == "doorbell" or "campainha" in name or "doorbell" in name):
            when = _time_of(s.get("state"), now)
        elif eid.startswith("binary_sensor.") and ("campainha" in name or "doorbell" in name):
            when = "tocando agora" if s.get("state") == "on" else _time_of(s.get("last_changed"), now) if _alive(s) else "sem resposta"
        else:
            continue
        out.append({"nome": settings._name_of(s), "valor": when or "ainda não tocou"})
    return out[:catalog.MAX_SENSORS]


def _sun(states, map_data, now=None):
    """Sol de hoje: o próximo nascer e o próximo pôr do sol (o sun.sun do Home Assistant)."""
    s = next((s for s in states if s.get("entity_id") == "sun.sun"), None)
    if not s:
        return []
    a = s.get("attributes") or {}
    rows = [{"nome": "Agora", "valor": "de dia" if s.get("state") == "above_horizon" else "de noite", "destaque": True}]
    for name, k in (("Nasce", "next_rising"), ("Põe", "next_setting")):
        h = _time_of(a.get(k), now)
        if h:
            rows.append({"nome": name, "valor": h})
    return rows if len(rows) > 1 else []


EXCHANGE_RE = re.compile(r"^- ([^:]+): R\$ ([\d.,]+)")


def _exchange(text):
    """Câmbio: as cotações do Banco Central do gerencia_cambio («- Dólar: R$ 5,1234 (28/11)»)."""
    if not isinstance(text, str):
        return []
    out = []
    for row in text.splitlines():
        m = EXCHANGE_RE.match(row.strip())
        if m:
            n = _num(m.group(2).replace(".", "").replace(",", "."))
            out.append({"nome": m.group(1).strip(), "valor": lines._brl(n) if n is not None else m.group(2)})
    return out[:catalog.MAX_SENSORS]


def solar_sources(prefs):
    """Da Energia do Home Assistant (energy/get_prefs): ([geração solar], [o que veio da rede], [o que foi para a rede]), os
    medidores de cada um. A rede antiga tem flow_from/flow_to; a nova, stat_energy_from/stat_energy_to na própria fonte."""
    sunshine, src, to = [], [], []
    for s in (prefs or {}).get("energy_sources") or []:
        if not isinstance(s, dict):
            continue
        if s.get("type") == "solar" and s.get("stat_energy_from"):
            sunshine.append(s["stat_energy_from"])
        elif s.get("type") == "grid":
            src += [f["stat_energy_from"] for f in s.get("flow_from") or [] if isinstance(f, dict) and f.get("stat_energy_from")]
            to += [f["stat_energy_to"] for f in s.get("flow_to") or [] if isinstance(f, dict) and f.get("stat_energy_to")]
            src += [s["stat_energy_from"]] if s.get("stat_energy_from") else []
            to += [s["stat_energy_to"]] if s.get("stat_energy_to") else []
    return sunshine, src, to


def _solar(d):
    """Energia solar: {gerado, para_rede?, da_rede?, un} de hoje (o server.py soma o change de cada medidor no dia)."""
    if not isinstance(d, dict) or _num(d.get("gerado")) is None:
        return []
    unit, g, pr, dr = d.get("un") or "kWh", _num(d["gerado"]), _num(d.get("para_rede")), _num(d.get("da_rede"))
    out = [{"nome": "Gerado hoje", "valor": f"{_br(g, 1)} {unit}", "destaque": True}]
    if pr is not None:
        out += [{"nome": "Usado do sol", "valor": f"{_br(max(0.0, g - pr), 1)} {unit}", "n": round(max(0.0, g - pr), 2)},
                {"nome": "Foi para a rede", "valor": f"{_br(pr, 1)} {unit}", "n": round(pr, 2)}]
    if dr is not None:
        out.append({"nome": "Veio da rede", "valor": f"{_br(dr, 1)} {unit}", "n": round(dr, 2)})
    return out
