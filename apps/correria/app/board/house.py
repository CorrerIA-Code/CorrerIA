"""A casa no quadro: clima, luzes, aberturas, pilhas, segurança, aparelhos, energia e internet."""

import datetime
import json
import re
from data import tables
from integrations import air_quality
from integrations import ha_alerts
from integrations import backup_ha
from integrations.house_assist import TEMPO
from integrations.house_assist import _br
from integrations.house_assist import _num
from integrations.house_assist import dobrar
from integrations.house_assist import estado_txt
from board import catalog
from board import settings
from board import lines
from board import apps


def valor(s):
    """O estado de um sensor, do jeito que a tela mostra: o número com a unidade, ou o estado em palavras."""
    a = s.get("attributes") or {}
    bruto = str(s.get("state") or "")
    if bruto in ("unavailable", "unknown", ""):
        return "sem resposta"
    n, un = _num(bruto), str(a.get("unit_of_measurement") or "").strip()
    if n is not None and s.get("entity_id", "").split(".")[0] in ("sensor", "number", "input_number", "counter"):
        # O dinheiro como no resto do app (R$ 1.234,56; R$ 5,79/L)
        real = re.match(r"(?i)(?:R\$|BRL|reais)\s*(?=/|$)", un)
        if real:
            return lines._reais(n) + un[real.end():]
        # Abaixo de 10, as duas casas que o sensor tem (0,35 kWh); um menor ainda, até a primeira casa que não é zero (0,04 m³ não vira «0
        # m³»)
        casas = 1 if abs(n) >= 10 else next((c for c in range(2, 7) if round(n, c)), 2)
        txt = f"{n:.{casas}f}".rstrip("0").rstrip(".").replace(".", ",")
        return f"{txt}{'' if un in ('%', '°') else ' '}{un}".strip()
    return estado_txt(s)


def _de_potencia(s):
    """Um sensor que mede potência (W ou kW), pela unidade: o device_class às vezes falta."""
    a = s.get("attributes") or {}
    return str(s.get("entity_id", "")).startswith("sensor.") and str(a.get("unit_of_measurement") or "") in ("W", "kW")


def aparelhos(prefs, estados, do_aparelho=None):
    """Os aparelhos do painel Energia do Home Assistant (Aparelhos individuais), cada um com o sensor de potência dele: [{id, nome, topo}].
    A potência é a guardada com o aparelho (stat_rate) ou, sem ela, um sensor em W do mesmo aparelho (do_aparelho: {sensor de energia:
    sensor de potência}). topo: não está dentro de outro (included_in_stat), para a soma não contar duas vezes."""
    por_id = {s.get("entity_id"): s for s in estados or [] if isinstance(s, dict)}
    devs = [d for d in ((prefs or {}).get("device_consumption") if isinstance(prefs, dict) else None) or [] if isinstance(d, dict)]
    consumos = {str(d.get("stat_consumption") or "") for d in devs}
    out, vistos = [], set()
    for d in devs:
        cons = str(d.get("stat_consumption") or "")
        pot = next((d[k] for k in ("stat_rate", "stat_power") if isinstance(d.get(k), str) and d[k]), None) or (do_aparelho or {}).get(cons)
        e = por_id.get(pot)
        if not e or not _de_potencia(e) or pot in vistos:
            continue
        vistos.add(pot)
        nome = " ".join(str(d.get("name") or "").split()) or settings._nome_de(por_id.get(cons) or e)
        pai = str(d.get("included_in_stat") or "")
        out.append({"id": pot, "nome": nome[:60], "topo": not (pai and pai != cons and pai in consumos)})
    return out


def _potencias(estados, so=None, nomes=None):
    """[(nome, id, W)] dos sensores de potência que respondem, do maior para o menor. so: os ids que valem; sem eles, todos os que o Home
    Assistant diz que são de potência. nomes: o nome de cada um na Energia."""
    out, so, nomes = [], set(so or []), nomes or {}
    for s in estados:
        a = s.get("attributes") or {}
        un, w = str(a.get("unit_of_measurement") or ""), _num(s.get("state"))
        if not _de_potencia(s) or w is None or (s["entity_id"] not in so if so else a.get("device_class") != "power"):
            continue
        out.append((nomes.get(s["entity_id"]) or settings._nome_de(s), s["entity_id"], w * 1000 if un == "kW" else w))
    return sorted(out, key=lambda x: -x[2])


def _w(w):
    return f"{_br(w / 1000, 2)} kW" if w >= 1000 else f"{_br(w, 0)} W"


def automatico(energia):
    """(ids, nomes) do que uma lista pronta usa sem escolha: os aparelhos da Energia de cima (topo), ou nada (todos os de
    potência)."""
    topo = [a for a in energia or [] if a.get("topo")]
    return [a["id"] for a in topo], {a["id"]: a["nome"] for a in topo}


def tempo_de(estados):
    """A entidade do tempo (a primeira weather.* que responde, como o casa_estado), ou None."""
    w = sorted((s for s in estados or [] if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("weather.")
                and s.get("state") not in ("unavailable", "unknown", None)), key=lambda s: s["entity_id"])
    return w[0] if w else None


def tempo_info(estados, previsao=None, hoje=None, ar=None):
    """O tempo para desenhar, ou None sem a entidade:
    {un, agora: {cond, texto, temp?, sensacao?, umidade?, vento?}, dias: [{nome, curto, cond, texto, max?, min?, chuva?}]}.
    cond é a condição do Home Assistant (sunny, rainy…), de onde a tela tira o ícone. ar: a leitura do air_quality, que vai junto."""
    s = tempo_de(estados)
    if not s:
        return None
    a = s.get("attributes") or {}
    texto = lambda c: TEMPO.get(c, str(c or "sem previsão")).capitalize()  # noqa: E731
    cond = lambda c: c if isinstance(c, str) and re.fullmatch(r"[a-z-]{1,20}", c) else ""  # noqa: E731
    agora = {"cond": cond(s.get("state")), "texto": texto(s.get("state"))}
    for k, de in (("temp", "temperature"), ("sensacao", "apparent_temperature"), ("umidade", "humidity"), ("vento", "wind_speed")):
        n = _num(a.get(de))
        if n is not None:
            agora[k] = round(n)
    if "vento" in agora:
        agora["vento_un"] = str(a.get("wind_speed_unit") or "km/h")[:8]
    hoje = hoje or datetime.date.today()
    dias = []
    for i, d in enumerate([x for x in previsao or [] if isinstance(x, dict)][:catalog.DIAS_PREVISAO]):
        try:
            dia = datetime.date.fromisoformat(str(d.get("datetime") or "")[:10])
        except ValueError:
            dia = hoje + datetime.timedelta(days=i)
        nome = "Hoje" if dia <= hoje else "Amanhã" if dia == hoje + datetime.timedelta(days=1) else catalog.DIAS[dia.weekday()]
        x = {"nome": nome, "curto": "Hoje" if dia <= hoje else catalog.DIAS_CURTOS[dia.weekday()], "cond": cond(d.get("condition")), "texto": texto(d.get("condition"))}
        for k, de in (("max", "temperature"), ("min", "templow"), ("chuva", "precipitation_probability")):
            n = _num(d.get(de))
            if n is not None:
                x[k] = round(n)
        dias.append(x)
    return {"un": str(a.get("temperature_unit") or "°C")[:4], "agora": agora, "dias": dias, **({"ar": ar} if ar else {})}


def linhas_tempo(estados, previsao=None, hoje=None, ar=None):
    """A pronta Tempo: agora (a condição e a temperatura) e a previsão de hoje e dos próximos dias
    (weather.get_forecasts, que o servidor busca), com a mínima, a máxima e a chance de chuva."""
    s = tempo_de(estados)
    if not s:
        return []
    a = s.get("attributes") or {}
    un = str(a.get("temperature_unit") or "°C")
    t = _num(a.get("temperature"))
    cond = lambda c: TEMPO.get(c, str(c or "sem previsão")).capitalize()  # noqa: E731
    linhas = [{"nome": "Agora", "valor": cond(s.get("state")) + (f" · {_br(t, 0)} {un}" if t is not None else ""), "destaque": True}]
    if ar:
        linhas.append({"nome": "Qualidade do ar", "valor": air_quality.text(ar)})
    hoje = hoje or datetime.date.today()
    for i, d in enumerate([x for x in previsao or [] if isinstance(x, dict)][:catalog.DIAS_TEMPO]):
        try:
            dia = datetime.date.fromisoformat(str(d.get("datetime") or "")[:10])
        except ValueError:
            dia = hoje + datetime.timedelta(days=i)
        nome = "Hoje" if dia <= hoje else "Amanhã" if dia == hoje + datetime.timedelta(days=1) else catalog.DIAS[dia.weekday()]
        mx, mn, chuva = _num(d.get("temperature")), _num(d.get("templow")), _num(d.get("precipitation_probability"))
        v = cond(d.get("condition"))
        chove = d.get("condition") in ("rainy", "pouring", "lightning-rainy", "snowy-rainy")
        if chuva and chove:  # «Chuva (80%)», em vez de «Chuva · 80% de chuva»
            v += f" ({_br(chuva, 0)}%)"
        if mx is not None:
            v += f" · {_br(mn, 0)} a {_br(mx, 0)} {un}" if mn is not None else f" · {_br(mx, 0)} {un}"
        if chuva and not chove:
            v += f" · {_br(chuva, 0)}% de chuva"
        linhas.append({"nome": nome, "valor": v})
    return linhas


def _clima(estados, mapa):
    """Clima da casa: a temperatura (a média, com mais de um sensor no cômodo) e a umidade de cada cômodo."""
    temp, umid = {}, {}
    for s in estados:
        eid, a = str(s.get("entity_id") or ""), s.get("attributes") or {}
        area, n = mapa.get(eid), _num(s.get("state"))
        if not eid.startswith("sensor.") or not area or n is None or catalog.NAO_E_CLIMA.search(f"{eid} {settings._nome_de(s)}"):
            continue
        un, dc = str(a.get("unit_of_measurement") or ""), a.get("device_class")
        if dc == "temperature" or un in ("°C", "°F"):
            temp.setdefault(area, []).append((n, un or "°C"))
        elif dc == "humidity" and un == "%":
            umid.setdefault(area, []).append(n)
    linhas = []
    for area in sorted(set(temp) | set(umid), key=dobrar):
        # Cada parte com o ícone dela (PARTES); o valor em texto fica para quem ainda não desenha as partes
        partes = [{"ic": "temperatura", "texto": f"{_br(sum(x for x, _ in temp[area]) / len(temp[area]), 1)} {temp[area][0][1]}"}] if area in temp else []
        if area in umid:
            partes.append({"ic": "umidade", "texto": f"{_br(sum(umid[area]) / len(umid[area]), 0)}%"})
        # No cartão, a temperatura grande e a umidade embaixo (só a umidade: ela grande)
        cartao = {"ic": partes[0]["ic"], "grande": partes[0]["texto"].replace(" °C", "°").replace(" °F", "°"),
                  **({"pequeno": f"umidade {partes[1]['texto']}"} if len(partes) > 1 else {})}
        linhas.append({"nome": area, "valor": " · ".join(p["texto"] for p in partes), "partes": partes, "cartao": cartao})
    return linhas[:catalog.MAX_SENSORES]


def luzes_de(estados):
    """As luzes, sem os grupos de luzes."""
    return [s for s in estados if str(s.get("entity_id") or "").startswith("light.") and not (s.get("attributes") or {}).get("entity_id")]


def _luzes(estados, mapa):
    """Luzes acesas: quantas de quantas e cada uma acesa, com o cômodo."""
    luzes = luzes_de(estados)
    if not luzes:
        return []
    acesas = sorted((s for s in luzes if s.get("state") == "on"), key=lambda s: (dobrar(mapa.get(s["entity_id"]) or "~"), dobrar(settings._nome_de(s))))
    return [{"nome": "Acesas", "valor": f"{len(acesas)} de {len(luzes)}" if acesas else "nenhuma", "destaque": True}] + \
        [{"nome": settings._nome_de(s), "valor": mapa.get(s["entity_id"]) or "acesa"} for s in acesas[:catalog.MAX_SENSORES - 1]]


ABERTA = {"door": "aberta", "window": "aberta", "garage_door": "aberta", "opening": "aberto", "gate": "aberto", "garage": "aberta"}


def aberturas_de(estados):
    """(quantas há, [(o estado, «aberta»)]): os sensores de abertura ligados, as portas da garagem e os portões abertos e as
    fechaduras destrancadas."""
    vistos, abertos = 0, []
    for s in estados:
        eid, st = str(s.get("entity_id") or ""), s.get("state")
        dom, dc = eid.split(".")[0], (s.get("attributes") or {}).get("device_class")
        if dom == "binary_sensor" and dc in ABERTA:
            vistos += 1
            if st == "on":
                abertos.append((s, ABERTA[dc]))
        elif dom == "cover" and dc in ("door", "garage", "gate", "window"):
            vistos += 1
            if st in ("open", "opening"):
                abertos.append((s, ABERTA[dc]))
        elif dom == "lock":
            vistos += 1
            if st in ("unlocked", "open", "opening"):
                abertos.append((s, "destrancada"))
    return vistos, abertos


def _aberturas(estados, mapa):
    """Portas e janelas: as abertas agora, com o cômodo."""
    vistos, abertos = aberturas_de(estados)
    if not vistos:
        return []
    return [{"nome": "Abertas agora", "valor": str(len(abertos)) if abertos else "tudo fechado", "destaque": True}] + \
        [{"nome": settings._nome_de(s), "valor": " · ".join(x for x in (mapa.get(s["entity_id"]), como) if x)} for s, como in abertos[:catalog.MAX_SENSORES - 1]]


def _pilhas(texto):
    """{sensor: «CR2032»} do inventario_pilhas em JSON; {} quando o InventarIA não o manda."""
    try:
        linhas = json.loads(texto or "{}").get("aparelhos") or []
        return {str(eid): _corta(a.get("pilha"), 24) for a in linhas if a.get("pilha") for eid in a.get("sensores") or []}
    except (ValueError, AttributeError, TypeError):
        return {}


def _baterias(estados, pilhas=None):
    """Baterias fracas: as de BATERIA_FRACA% ou menos (e as que o aparelho diz que estão fracas), a mais fraca antes.
    Com a pilha que o aparelho usa, do InventarIA (pilhas: {sensor: tipo})."""
    vistos, fracas = 0, []
    for s in estados:
        eid, a = str(s.get("entity_id") or ""), s.get("attributes") or {}
        if a.get("device_class") != "battery":
            continue
        if eid.startswith("sensor.") and str(a.get("unit_of_measurement") or "") == "%":
            n = _num(s.get("state"))
            if n is None:
                continue
            vistos += 1
            if n <= catalog.BATERIA_FRACA:
                fracas.append((n, s, f"{_br(n, 0)}%"))
        elif eid.startswith("binary_sensor."):
            vistos += 1
            if s.get("state") == "on":  # o sensor de bateria ligado é a bateria fraca
                fracas.append((-1, s, "fraca"))
    if not vistos:
        return []
    fracas.sort(key=lambda x: x[0])
    tipo = lambda s: (pilhas or {}).get(s["entity_id"])  # noqa: E731
    return [{"nome": "Fracas", "valor": str(len(fracas)) if fracas else f"todas acima de {catalog.BATERIA_FRACA}%", "destaque": True}] + \
        [{"nome": settings._nome_de(s), "valor": f"{v} · {tipo(s)}" if tipo(s) else v, "tom": "atrasado",
          "cartao": {"ic": "bateria", "grande": v, **({"pequeno": tipo(s)} if tipo(s) else {})},
          **({"n": round(n, 1), "de": 100} if n >= 0 else {})} for n, s, v in fracas[:catalog.MAX_SENSORES - 1]]  # A barra de 0 a 100


def _corta(t, n=40):
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def _vivo(s):
    return s.get("state") not in ("unavailable", "unknown", None)


def _tocando(estados, mapa):
    """Tocando agora: quantos tocam e, em cada um, o título e o artista (ou o app)."""
    tocadores = [s for s in estados if str(s.get("entity_id") or "").startswith("media_player.") and _vivo(s)]
    if not tocadores:
        return []
    tocando = sorted((s for s in tocadores if s.get("state") == "playing"), key=lambda s: (dobrar(mapa.get(s["entity_id"]) or "~"), dobrar(settings._nome_de(s))))

    def oque(s):
        a = s.get("attributes") or {}
        return _corta(" · ".join(str(x) for x in (a.get("media_title"), a.get("media_artist") or a.get("media_series_title") or a.get("app_name")) if x)) or "tocando"
    return [{"nome": "Tocando", "valor": f"{len(tocando)} de {len(tocadores)}" if tocando else "nada agora", "destaque": True}] + \
        [{"nome": settings._nome_de(s), "valor": oque(s), "tom": "tocando"} for s in tocando[:catalog.MAX_SENSORES - 1]]  # O título não vira alerta


MODO_AR = {"cool": "esfriando", "heat": "aquecendo", "heat_cool": "automático", "auto": "automático", "dry": "secando", "fan_only": "ventilando"}
# O ícone de cada modo no cartão (quem desenha escolhe o desenho e a animação)
IC_AR = {"cool": "frio", "heat": "calor", "heat_cool": "auto", "auto": "auto", "dry": "seco", "fan_only": "vento"}


def _ar(estados, mapa):
    """Ar-condicionado: quantos estão ligados e, em cada um, o modo e a temperatura escolhida (e a de agora)."""
    ares = [s for s in estados if str(s.get("entity_id") or "").startswith("climate.") and _vivo(s)]
    if not ares:
        return []
    ligados = sorted((s for s in ares if s.get("state") != "off"), key=lambda s: dobrar(settings._nome_de(s)))

    def como(s):
        a = s.get("attributes") or {}
        alvo, atual = _num(a.get("temperature")), _num(a.get("current_temperature"))
        partes = [MODO_AR.get(s.get("state"), estado_txt(s))]
        if alvo is not None:
            partes.append(f"{_br(alvo, 1)}°")
        if atual is not None:
            partes.append(f"agora {_br(atual, 1)}°")
        return " · ".join(partes)

    def cartao(s):
        """O cartão de um ar ligado: o ícone do modo, o modo, a temperatura escolhida (grande) e a de agora."""
        a = s.get("attributes") or {}
        alvo, atual = _num(a.get("temperature")), _num(a.get("current_temperature"))
        return {"ic": IC_AR.get(s.get("state"), "ligado"), "titulo": MODO_AR.get(s.get("state"), estado_txt(s)),
                **({"grande": f"{_br(alvo, 1)}°"} if alvo is not None else {}), **({"pequeno": f"agora {_br(atual, 1)}°"} if atual is not None else {})}
    return [{"nome": "Ligados", "valor": f"{len(ligados)} de {len(ares)}" if ligados else "todos desligados", "destaque": True}] + \
        [{"nome": settings._nome_de(s), "valor": como(s), "cartao": cartao(s)} for s in ligados[:catalog.MAX_SENSORES - 1]]


def _seguranca(estados, mapa):
    """Fechaduras e alarme: o alarme em destaque e cada fechadura, as destrancadas antes."""
    alarmes = [s for s in estados if str(s.get("entity_id") or "").startswith("alarm_control_panel.") and _vivo(s)]
    trancas = [s for s in estados if str(s.get("entity_id") or "").startswith("lock.") and _vivo(s)]
    if not alarmes and not trancas:
        return []
    linhas = [{"nome": settings._nome_de(s), "valor": estado_txt(s), "destaque": True} for s in alarmes[:2]]
    abertas = [s for s in trancas if s.get("state") in ("unlocked", "open", "opening", "jammed")]
    if trancas:
        linhas.append({"nome": "Fechaduras", "valor": (f"{len(abertas)} destrancada" + ("s" if len(abertas) > 1 else "")) if abertas else "todas trancadas",
                       **({} if alarmes else {"destaque": True})})
    linhas += [{"nome": settings._nome_de(s), "valor": estado_txt(s)} for s in sorted(trancas, key=lambda s: (s.get("state") == "locked", dobrar(settings._nome_de(s))))]
    return linhas[:catalog.MAX_SENSORES]


# os domínios que não contam como um aparelho sem resposta (o que não é aparelho, ou some e volta sozinho)
SEM_RESPOSTA_FORA = (*catalog.FORA_DO_QUADRO, "button", "event", "image", "camera", "select", "number", "text", "input_button", "sun", "weather", "calendar", "todo", "stt", "wake_word")


def _sem_resposta(estados, mapa):
    """Sem resposta: quantos aparelhos o Home Assistant não alcança e quais, com o cômodo."""
    mudos = sorted((s for s in estados if s.get("state") == "unavailable" and str(s.get("entity_id") or "").split(".")[0] not in SEM_RESPOSTA_FORA),
                   key=lambda s: (dobrar(mapa.get(s["entity_id"]) or "~"), dobrar(settings._nome_de(s))))
    return [{"nome": "Sem resposta", "valor": str(len(mudos)) if mudos else "tudo respondendo", "destaque": True}] + \
        [{"nome": settings._nome_de(s), "valor": mapa.get(s["entity_id"]) or "", "tom": "atrasado"} for s in mudos[:catalog.MAX_SENSORES - 1]]  # Em vermelho


def _casa_em_dia(estados, agora=None, backup=None, urgente=None, stale_since=""):
    """Casa em dia: as atualizações pendentes (update.* ligado), as automações desligadas e o último backup (a mesma regra do
    casa_manutencao, no backup_ha.py). backup: o que o Home Assistant diz de onde ele está. urgente: a correção grave que falta nesta
    versão ({corrigido, seguranca}), que vem primeiro. stale_since: o dia em que as listas das falhas pararam de abrir."""
    ups = sorted((s for s in estados if str(s.get("entity_id") or "").startswith("update.") and s.get("state") == "on"), key=lambda s: dobrar(settings._nome_de(s)))
    autos = [s for s in estados if str(s.get("entity_id") or "").startswith("automation.") and s.get("state") == "off"]
    ha = next((s for s in ups if (s.get("attributes") or {}).get("title") == "Home Assistant Core"), None) if urgente else None
    ups = [s for s in ups if s is not ha]
    n = len(ups) + bool(urgente)
    linhas = [{"nome": "Atualizações", "valor": str(n) if n else "em dia", "destaque": True}]
    if urgente:
        nova = ha_alerts.versao(((ha or {}).get("attributes") or {}).get("latest_version"))
        nova = ha_alerts.por_extenso(nova) if nova and nova >= ha_alerts.versao(urgente["corrigido"]) else urgente["corrigido"]
        linhas.append({"nome": "Home Assistant", "valor": f"Atualize hoje · {nova}", "tom": "atrasado", "urgente": urgente})
    if stale_since:
        linhas.append({"nome": "Falhas graves do Home Assistant", "valor": f"sem resposta desde {stale_since[8:]}/{stale_since[5:7]}"})
    linhas += [{"nome": _corta((s.get("attributes") or {}).get("title") or settings._nome_de(s)), "valor": _corta((s.get("attributes") or {}).get("latest_version") or "", 20)}
               for s in ups[:3 if urgente else 4]]
    linhas.append({"nome": "Automações desligadas", "valor": str(len(autos)) if autos else "nenhuma"})
    bk = backup_ha.linha(estados, backup, agora)
    if bk:
        linhas.append({"nome": "Último backup", "valor": " · ".join(x for x in (bk["dia"] or "ainda não houve", bk["onde"][:1].upper() + bk["onde"][1:], *bk["motivos"]) if x),
                       **({"tom": bk["tom"]} if bk["tom"] else {}),
                       # o caminho para resolver fica fora do cartão (a linha no alto dos Gráficos): o que falta, e em que lugar
                       **({"backup": {"tipo": bk["tipo"], "lugar": bk.get("falhou", ""), "motivo": ". ".join(bk["motivos"])}} if bk["tipo"] else {})})
    return linhas[:catalog.MAX_SENSORES]


DINHEIRO = r"-?R\$\s?-?[\d.]+,\d{2}"


def _combustivel(texto):
    """Combustível: o texto da ferramenta combustivel do EconomIA (a pesquisa da ANP), uma linha por combustível: a
    média e o menor preço. Buscando, a linha que diz; sem o formato, nenhuma linha."""
    t = str(texto or "")
    if not t:
        return []
    linhas, prod = [], None
    for l in t.splitlines():
        m = re.match(r"^([^-][^:]{1,40}): média (R\$\s?[\d.,]+) em \d+ posto", l.strip())
        if m:
            prod = {"nome": m.group(1).strip(), "valor": m.group(2)}
            linhas.append(prod)
            continue
        m = re.match(r"^- (R\$\s?[\d.,]+):", l.strip())
        if m and prod and "·" not in prod["valor"]:
            prod["valor"] = f"{prod['valor']} · menor {m.group(1)}"
    if linhas:
        return linhas[:catalog.MAX_SENSORES]
    return [lines._nada("Buscando os preços na ANP")] if "buscando" in dobrar(t) else []


def _saldo(resumo, previsao):
    """Saldo e mês: da linha «Caixa:» do resumo do GerencIA (o saldo de hoje e o mês) e da primeira linha da
    previsao_mes (a previsão de gastos)."""
    linhas = []
    m = re.search(rf"Caixa: saldo de hoje ({DINHEIRO})\. Neste mês: entrou ({DINHEIRO}), saiu ({DINHEIRO}), a receber ({DINHEIRO}), "
                  rf"a pagar ({DINHEIRO})\. Atrasado: ({DINHEIRO})", str(resumo or ""))
    c = lambda ic: {"cartao": {"ic": ic}}  # noqa: E731 (o ícone de cada linha no cartão)
    if m:
        linhas = [{"nome": "Saldo de hoje", "valor": m.group(1), "destaque": True}, {"nome": "Entrou no mês", "valor": m.group(2), **c("entrada")},
                  {"nome": "Saiu no mês", "valor": m.group(3), **c("saida")}, {"nome": "A receber", "valor": m.group(4), **c("entrada")},
                  {"nome": "A pagar", "valor": m.group(5), **c("saida")}]
        if re.sub(r"\D", "", m.group(6)).strip("0"):
            linhas.append({"nome": "Atrasado", "valor": m.group(6), "tom": "atrasado", **c("conta")})
    p = re.search(rf"Previsão de gastos de [^:]+: ({DINHEIRO})", str(previsao or ""))
    if p:
        linhas.append({"nome": "Gastos previstos no mês", "valor": p.group(1), **c("dinheiro")})
    return linhas[:catalog.MAX_SENSORES]


MOVE = ("motion", "occupancy", "presence")


def _movimento(estados, mapa, agora=None):
    """Movimento agora: os sensores de movimento, ocupação e presença ligados, com o cômodo e desde quando."""
    sens = [s for s in estados if str(s.get("entity_id") or "").startswith("binary_sensor.") and (s.get("attributes") or {}).get("device_class") in MOVE]
    if not sens:
        return []
    on = sorted((s for s in sens if s.get("state") == "on"), key=lambda s: (dobrar(mapa.get(s["entity_id"]) or "~"), dobrar(settings._nome_de(s))))
    return [{"nome": "Com movimento", "valor": f"{len(on)} de {len(sens)}" if on else "nenhum", "destaque": True}] + \
        [{"nome": mapa.get(s["entity_id"]) or settings._nome_de(s), "valor": apps._desde(s, agora) or "agora"} for s in on[:catalog.MAX_SENSORES - 1]]


def _ligados(estados, mapa):
    """Ligados agora: as tomadas e os interruptores (switch) e os ventiladores (fan) ligados, com o cômodo."""
    tudo = [s for s in estados if str(s.get("entity_id") or "").split(".")[0] in ("switch", "fan")]
    if not tudo:
        return []
    on = sorted((s for s in tudo if s.get("state") == "on"), key=lambda s: (dobrar(mapa.get(s["entity_id"]) or "~"), dobrar(settings._nome_de(s))))
    return [{"nome": "Ligados", "valor": f"{len(on)} de {len(tudo)}" if on else "nenhum", "destaque": True}] + \
        [{"nome": settings._nome_de(s), "valor": mapa.get(s["entity_id"]) or "ligado"} for s in on[:catalog.MAX_SENSORES - 1]]


ASPIRA = {"cleaning": "limpando", "docked": "na base", "returning": "voltando para a base", "idle": "parado", "paused": "pausado",
          "error": "com erro", "unavailable": "sem resposta"}


def _aspirador(estados, mapa):
    """Aspirador: o que cada robô (vacuum.*) está fazendo e a bateria."""
    out = []
    for s in sorted((s for s in estados if str(s.get("entity_id") or "").startswith("vacuum.")), key=lambda s: dobrar(settings._nome_de(s))):
        b = _num((s.get("attributes") or {}).get("battery_level"))
        st = str(s.get("state") or "")
        out.append({"nome": settings._nome_de(s), "valor": ASPIRA.get(st, st) + (f" · bateria {int(b)}%" if b is not None else ""),
                    **({"tom": "atrasado"} if st == "error" else {}), **({"n": round(b, 1)} if b is not None else {})})
    return out[:catalog.MAX_SENSORES]


def _despertadores(estados, mapa, agora=None):
    """Despertadores: o próximo alarme do celular de cada pessoa (o sensor next_alarm do app do Home Assistant, achado pelo
    rastreador da pessoa: device_tracker.x e sensor.x_next_alarm). O nome do aparelho nunca aparece: sem a pessoa, fica de fora."""
    por_id = {s.get("entity_id"): s for s in estados}
    agora = agora or datetime.datetime.now().astimezone()
    achados = []
    for p in (s for s in estados if str(s.get("entity_id") or "").startswith("person.")):
        for t in (p.get("attributes") or {}).get("device_trackers") or []:
            s = por_id.get(f"sensor.{str(t).split('.', 1)[-1]}_next_alarm")
            try:
                dt = datetime.datetime.fromisoformat(str((s or {}).get("state") or "").replace("Z", "+00:00")).astimezone(agora.tzinfo)
            except ValueError:
                continue
            if dt >= agora - datetime.timedelta(minutes=1):
                achados.append((dt, settings._nome_de(p)))
                break
    def quando(dt):
        d = (dt.date() - agora.date()).days
        dia = "hoje" if d == 0 else "amanhã" if d == 1 else catalog.DIAS_CURTOS[dt.weekday()].lower() if d < 7 else dt.strftime("%d/%m")
        return f"{dia} {dt:%H:%M}"
    return [{"nome": n, "valor": quando(dt)} for dt, n in sorted(achados)][:catalog.MAX_SENSORES]


def _energia_hoje(dados):
    """O que cada medidor de energia gastou no dia, com o do dia anterior: dados é a lista [{nome, hoje, antes, un}], do maior para o menor."""
    if not isinstance(dados, list) or not dados:
        return []
    return [{"nome": d["nome"], "valor": f"{_br(d['hoje'], 1)} {d['un']}" + (f" · ontem {_br(d['antes'], 1)}" if d.get("antes") is not None else ""),
             "n": round(d["hoje"], 2), **({"ref": round(d["antes"], 2)} if isinstance(d.get("antes"), (int, float)) else {})}  # A marca de ontem
            for d in dados if isinstance(d, dict) and d.get("nome") and isinstance(d.get("hoje"), (int, float))][:catalog.MAX_SENSORES]


def _json_de(texto):
    try:
        v = json.loads(texto) if isinstance(texto, str) else texto
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def _hora_de(iso, agora=None):
    """«hoje 14:03», «amanhã 05:12», «ontem 22:10» ou «12/11 08:00», na hora daqui; "" sem a data."""
    try:
        t = datetime.datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
    except ValueError:
        return ""
    agora = agora or datetime.datetime.now().astimezone()
    t = t.astimezone(agora.tzinfo) if t.tzinfo else t
    d = (t.date() - agora.date()).days
    return ("hoje" if d == 0 else "amanhã" if d == 1 else "ontem" if d == -1 else t.strftime("%d/%m")) + f" {t:%H:%M}"


PERIGO = {"smoke": "fumaça", "gas": "gás", "carbon_monoxide": "monóxido", "moisture": "vazamento"}


def _alertas(estados, mapa):
    """Alertas da casa: os sensores de fumaça, gás, monóxido e vazamento (binary_sensor); disparados em vermelho."""
    sens = [s for s in estados if str(s.get("entity_id") or "").startswith("binary_sensor.") and (s.get("attributes") or {}).get("device_class") in PERIGO]
    if not sens:
        return []
    on = [s for s in sens if s.get("state") == "on"]
    if not on:
        return [{"nome": "Tudo certo", "valor": f"{len(sens)} sensor{'es' if len(sens) != 1 else ''}", "destaque": True}]
    return [{"nome": "Alertas", "valor": str(len(on)), "destaque": True, "tom": "atrasado"}] + \
        [{"nome": mapa.get(s["entity_id"]) or settings._nome_de(s), "valor": PERIGO[s["attributes"]["device_class"]], "tom": "atrasado"} for s in on[:catalog.MAX_SENSORES - 1]]


AR_CASA = {"carbon_dioxide": ("CO₂", "ppm", "co2"), "pm25": ("PM2,5", "µg/m³", "pm25")}


def _ar_casa(estados, mapa, limites=None):
    """Ar da casa: o CO₂ e a poeira fina (PM2,5) de cada sensor, com bom, médio ou ruim (o ruim primeiro, em vermelho). limites: os que a pessoa pôs no quadro."""
    out, lim = [], tables.limits(limites)
    for s in estados:
        dc = (s.get("attributes") or {}).get("device_class")
        v = _num(s.get("state"))
        if not str(s.get("entity_id") or "").startswith("sensor.") or dc not in AR_CASA or v is None:
            continue
        rot, un, k = AR_CASA[dc]
        nivel = "bom" if v < lim[f"{k}_bom"] else "médio" if v < lim[f"{k}_medio"] else "ruim"
        out.append((nivel != "ruim", dobrar(mapa.get(s["entity_id"]) or settings._nome_de(s)),
                    {"nome": mapa.get(s["entity_id"]) or settings._nome_de(s), "valor": f"{rot} {_br(v, 0)} {un} · {nivel}", **({"tom": "atrasado"} if nivel == "ruim" else {})}))
    return [x[2] for x in sorted(out, key=lambda x: x[:2])][:catalog.MAX_SENSORES]


def _energia_mes(dados):
    """Energia do mês: o consumo do mês até agora de cada medidor (as estatísticas do Home Assistant, que o server.py lê:
    [{nome, mes, un, reais?}]), com os reais pelo preço do kWh do GerencIA."""
    if not isinstance(dados, list) or not dados:
        return []
    return [{"nome": d["nome"], "valor": f"{_br(d['mes'], 0)} {d.get('un') or 'kWh'}" + (f" · {lines._reais(d['reais'])}" if d.get("reais") else ""),
             "n": round(d["mes"], 1)} for d in dados if isinstance(d, dict) and d.get("nome") and isinstance(d.get("mes"), (int, float))][:catalog.MAX_SENSORES]


def _internet(estados, mapa):
    """Internet: o download, o upload e o ping do teste de velocidade do Home Assistant (os sensores com «download», «upload» e
    «ping» no nome)."""
    def acha(palavra, ms):
        for s in estados:
            eid, a = str(s.get("entity_id") or ""), s.get("attributes") or {}
            un = str(a.get("unit_of_measurement") or "")
            if eid.startswith("sensor.") and palavra in dobrar(f"{eid} {a.get('friendly_name') or ''}") and _num(s.get("state")) is not None \
                    and ((un == "ms") if ms else ("bit/s" in un or un.lower() in ("mbps", "kbps", "gbps"))):
                return _num(s["state"]), un
        return None
    linhas = []
    for nome, palavra, ms in (("Download", "download", False), ("Upload", "upload", False), ("Ping", "ping", True)):
        v = acha(palavra, ms)
        if v:
            linhas.append({"nome": nome, "valor": f"{_br(v[0], 0 if ms or v[0] >= 10 else 1)} {v[1]}"})
    return linhas


def _celulares(estados, mapa):
    """Celulares da casa: a bateria do celular de cada pessoa (o sensor battery_level do app do Home Assistant, achado pelo
    rastreador dela, como os Despertadores); carregando, diz; com 20% ou menos e sem carregar, em vermelho."""
    por_id = {s.get("entity_id"): s for s in estados}
    out = []
    for p in sorted((s for s in estados if str(s.get("entity_id") or "").startswith("person.")), key=lambda s: dobrar(settings._nome_de(s))):
        for t in (p.get("attributes") or {}).get("device_trackers") or []:
            slug = str(t).split(".", 1)[-1]
            b = _num((por_id.get(f"sensor.{slug}_battery_level") or {}).get("state"))
            if b is None:
                continue
            carga = str((por_id.get(f"sensor.{slug}_battery_state") or {}).get("state") or "").lower() in ("charging", "full")
            out.append({"nome": settings._nome_de(p), "valor": f"{int(b)}%" + (" · carregando" if carga else ""), "n": round(b, 1), "de": 100,
                        **({"tom": "atrasado"} if b <= catalog.BATERIA_FRACA and not carga else {})})
            break
    return out[:catalog.MAX_SENSORES]


def _plantas(estados, mapa, limites=None):
    """Plantas: os sensores de umidade da terra (sensor moisture); as abaixo do limite (o do quadro ou o da tabela) pedem água (primeiro, em vermelho)."""
    seca = tables.limits(limites)["terra_seca"]
    sens = [s for s in estados if str(s.get("entity_id") or "").startswith("sensor.") and (s.get("attributes") or {}).get("device_class") == "moisture"
            and _num(s.get("state")) is not None]
    if not sens:
        return []
    secas = [s for s in sens if _num(s["state"]) < seca]
    linhas = [{"nome": "Pedem água", "valor": f"{len(secas)} de {len(sens)}" if secas else "nenhuma", "destaque": True}]
    for s in sorted(sens, key=lambda s: _num(s["state"])):
        v = _num(s["state"])
        linhas.append({"nome": settings._nome_de(s), "valor": f"{_br(v, 0)}%" + (" · regar" if v < seca else ""), "n": round(v, 1), "de": 100,
                       **({"tom": "atrasado"} if v < seca else {})})
    return linhas[:catalog.MAX_SENSORES]


def _campainha(estados, mapa, agora=None):
    """Campainha: quando cada uma tocou pela última vez (o event.* de campainha, com a hora no estado; ou um sensor com
    «campainha» ou «doorbell» no nome, pela última vez que ligou)."""
    out = []
    for s in estados:
        eid, a = str(s.get("entity_id") or ""), s.get("attributes") or {}
        nome = dobrar(f"{eid} {a.get('friendly_name') or ''}")
        if eid.startswith("event.") and (a.get("device_class") == "doorbell" or "campainha" in nome or "doorbell" in nome):
            quando = _hora_de(s.get("state"), agora)
        elif eid.startswith("binary_sensor.") and ("campainha" in nome or "doorbell" in nome):
            quando = "tocando agora" if s.get("state") == "on" else _hora_de(s.get("last_changed"), agora)
        else:
            continue
        out.append({"nome": settings._nome_de(s), "valor": quando or "ainda não tocou"})
    return out[:catalog.MAX_SENSORES]


def _sol(estados, mapa, agora=None):
    """Sol de hoje: o próximo nascer e o próximo pôr do sol (o sun.sun do Home Assistant)."""
    s = next((s for s in estados if s.get("entity_id") == "sun.sun"), None)
    if not s:
        return []
    a = s.get("attributes") or {}
    linhas = [{"nome": "Agora", "valor": "de dia" if s.get("state") == "above_horizon" else "de noite", "destaque": True}]
    for nome, k in (("Nasce", "next_rising"), ("Põe", "next_setting")):
        h = _hora_de(a.get(k), agora)
        if h:
            linhas.append({"nome": nome, "valor": h})
    return linhas if len(linhas) > 1 else []


CAMBIO_RE = re.compile(r"^- ([^:]+): R\$ ([\d.,]+)")


def _cambio(texto):
    """Câmbio: as cotações do Banco Central do gerencia_cambio («- Dólar: R$ 5,1234 (28/11)»)."""
    if not isinstance(texto, str):
        return []
    out = []
    for linha in texto.splitlines():
        m = CAMBIO_RE.match(linha.strip())
        if m:
            n = _num(m.group(2).replace(".", "").replace(",", "."))
            out.append({"nome": m.group(1).strip(), "valor": lines._reais(n) if n is not None else m.group(2)})
    return out[:catalog.MAX_SENSORES]


def fontes_solar(prefs):
    """Da Energia do Home Assistant (energy/get_prefs): ([geração solar], [o que veio da rede], [o que foi para a rede]), os
    medidores de cada um. A rede antiga tem flow_from/flow_to; a nova, stat_energy_from/stat_energy_to na própria fonte."""
    sol, de, para = [], [], []
    for s in (prefs or {}).get("energy_sources") or []:
        if not isinstance(s, dict):
            continue
        if s.get("type") == "solar" and s.get("stat_energy_from"):
            sol.append(s["stat_energy_from"])
        elif s.get("type") == "grid":
            de += [f["stat_energy_from"] for f in s.get("flow_from") or [] if isinstance(f, dict) and f.get("stat_energy_from")]
            para += [f["stat_energy_to"] for f in s.get("flow_to") or [] if isinstance(f, dict) and f.get("stat_energy_to")]
            de += [s["stat_energy_from"]] if s.get("stat_energy_from") else []
            para += [s["stat_energy_to"]] if s.get("stat_energy_to") else []
    return sol, de, para


def _solar(d):
    """Energia solar: {gerado, para_rede?, da_rede?, un} de hoje (o server.py soma o change de cada medidor no dia)."""
    if not isinstance(d, dict) or _num(d.get("gerado")) is None:
        return []
    un, g, pr, dr = d.get("un") or "kWh", _num(d["gerado"]), _num(d.get("para_rede")), _num(d.get("da_rede"))
    out = [{"nome": "Gerado hoje", "valor": f"{_br(g, 1)} {un}", "destaque": True}]
    if pr is not None:
        out += [{"nome": "Usado do sol", "valor": f"{_br(max(0.0, g - pr), 1)} {un}", "n": round(max(0.0, g - pr), 2)},
                {"nome": "Foi para a rede", "valor": f"{_br(pr, 1)} {un}", "n": round(pr, 2)}]
    if dr is not None:
        out.append({"nome": "Veio da rede", "valor": f"{_br(dr, 1)} {un}", "n": round(dr, 2)})
    return out
