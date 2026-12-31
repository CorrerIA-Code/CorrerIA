"""As páginas do quadro e o texto delas para a IA."""

import re
from integrations.house_assist import _num
from integrations import nasa_photo
from board import catalog
from board import settings
from board import house
from board import lines
from board import flights
from board import apps as board_apps
from board import leisure
from shared.text import fold_keep_spaces


def model_rows(kind, states, map_data=None, apps=None, limits=None):
    """As linhas de um quadro pronto (MODELOS). limites: os que a pessoa pôs nele (catalog.LIMITES)."""
    map_data = map_data or {}
    if kind == "clima":
        return house._weather(states, map_data)
    if kind == "luzes":
        return house._lights(states, map_data)
    if kind == "aberturas":
        return house._openings(states, map_data)
    if kind == "baterias":
        return house._battery_list(states, house._batteries((apps or {}).get("inventario:pilhas")))
    home = {"tocando": house._playing, "ar": house._air, "seguranca": house._security, "sem_resposta": house._without_answer}
    if kind in home:
        return home[kind](states, map_data)
    if kind == "casa_em_dia":
        return house._home_up_to_date(states, backup=(apps or {}).get("casa:backup"), urgent=(apps or {}).get("casa:urgente"), stale_since=(apps or {}).get("casa:urgente_sem_ler"))
    home177 = {"presenca": board_apps._presence, "movimento": house._movement, "ligados": house._enabled_items, "aspirador": house._vacuum_cleaner, "despertadores": house._wake_alarms}
    if kind in home177:
        return home177[kind](states, map_data)
    if kind == "energia_hoje":
        return house._energy_today((apps or {}).get("casa:energia_hoje"))
    home179 = {"alertas": house._alerts, "ar_casa": house._home_air, "internet": house._internet, "celulares": house._phones, "plantas": house._plants,
               "campainha": house._doorbell, "sol": house._sun}
    if kind in catalog.LIMITS:
        return home179[kind](states, map_data, limits)
    if kind in home179:
        return home179[kind](states, map_data)
    if kind == "agua_hoje":
        return house._energy_today((apps or {}).get("casa:agua_hoje"))
    if kind == "energia_mes":
        return house._energy_month((apps or {}).get("casa:energia_mes"))
    if kind == "gas_hoje":
        return house._energy_today((apps or {}).get("casa:gas_hoje"))
    if kind == "solar":
        return house._solar((apps or {}).get("casa:solar"))
    if kind == "rondas":
        return board_apps._rounds((apps or {}).get("correria:rondas"))
    if kind == "saude":
        return board_apps._home_health((apps or {}).get("correria:saude"))
    if kind == "encomendas":
        return (apps or {}).get("correria:encomendas") or [lines._nothing("Nenhuma encomenda a caminho")]
    if kind == "assuntos":
        return leisure.topic_rows((apps or {}).get("correria:assuntos"))
    if kind == "cotas":
        return flights._quotas((apps or {}).get("correria:cotas"))
    if kind == "atencao":
        return board_apps._attention(apps)
    if kind == "por_fazer":
        return board_apps._to_do((apps or {}).get("inventario"))
    if kind in board_apps.HOME_Q:
        return board_apps.HOME_Q[kind]((apps or {}).get("correria:casa"))
    apps = apps or {}
    if kind == "puladas":
        return board_apps._skipped(apps.get("cronologia:rotinas_esquecidas"))
    if kind == "novidades_jogos":
        return board_apps._game_news(apps.get("odisseia:novidades"))
    if kind == "combustivel":
        return house._fuel(apps.get("economia:combustivel"))
    if kind == "saldo":
        return house._balance(apps.get("gerencia:resumo"), apps.get("gerencia:previsao_mes"))
    if kind == "compras_semana":  # Duas leituras, como o Saldo e mês
        return board_apps._week_purchases(apps.get("economia:reposicao"), apps.get("economia:roteiro"))
    by_text = {"aniversarios": ("cronologia:agenda", board_apps._birthdays), "faturas": ("gerencia:contas_a_pagar", board_apps._statements),
                  "investimentos": ("gerencia:investimentos", board_apps._investments), "lista_compras": ("economia:lista", board_apps._shopping_list),
                  "continuar": ("odisseia:resumo", board_apps._continue), "metas": ("gerencia:metas", board_apps._goals),
                  "cambio": ("gerencia:cambio", house._exchange), "milhas": ("gerencia:beneficios", board_apps._miles), "a_venda": ("inventario:vendas", board_apps._on_sale),
                  "quero_ver": ("odisseia:buscar", board_apps._want_to_see), "amanha": ("cronologia:agenda_amanha", board_apps._tomorrow),
                  "gastos_mes": ("gerencia:gastos_mes", board_apps._expenses_month), "assinaturas": ("gerencia:assinaturas", board_apps._subscriptions),
                  "promocoes": ("economia:promocoes", board_apps._promotions), "por_pessoa": ("resolvia:por_pessoa", board_apps._per_person),
                  "lembretes": ("memoria:lembretes_hoje", board_apps._reminders),
                  "beneficios": ("gerencia:beneficios", board_apps._benefits), "fora_padrao": ("gerencia:fora_do_padrao", board_apps._off_default),
                  "cupons": ("economia:cupons", board_apps._coupons), "comece": ("resolvia:comece_por_aqui", board_apps._begin),
                  "semana": ("cronologia:agenda_semana", board_apps._week), "quero_jogar": ("odisseia:buscar_jogos", board_apps._i_want("jogo", "Nada em Quero jogar")),
                  "quero_ler": ("odisseia:buscar_livros", board_apps._i_want("livro", "Nada em Quero ler")),
                  "horas": ("gerencia:horas", board_apps._hours), "contas_hoje": ("gerencia:contas_a_pagar", board_apps._bills_today),
                  "subiram": ("gerencia:comparar_meses", board_apps._rose_items), "precos": ("economia:historico_precos", board_apps._prices),
                  "feriados": ("cronologia:feriados", board_apps._holidays),
                  "voo": ("cronologia:voos", flights._flight),
                  "cardapio": ("memoria:cardapio", board_apps._week_menu),
                  "jogos_gratis": ("odisseia:precos", leisure.free_games), "proximo_jogo": ("cronologia:jogos_do_time", leisure.next_match),
                  "amados": ("inventario:amados_e_odiados", board_apps._loved)}
    if kind in by_text:
        key, fn = by_text[kind]
        return fn(apps.get(key))
    if kind in catalog.FILTER:
        return board_apps._do_app(catalog.MODEL[kind][3], apps, *catalog.FILTER[kind])
    return board_apps._do_app(catalog.MODEL[kind][3], apps) if kind in catalog.MODEL else []


def board_pages(q, states, map_data=None, energy=None, forecast=None, apps=None, air=None):
    """O que o painel mostra: [{id, titulo, bloco, linhas: [{nome, valor, n?, destaque?}]}], uma por lista ligada que tem o que mostrar, na
    ordem das listas. energia: os aparelhos da Energia do Home Assistant. previsao: os dias da previsão do tempo. O Placar vai como {id,
    titulo, bloco, placar: true}: a CronologIA desenha o dela."""
    q, map_data = settings.clear(q), map_data or {}
    auto = house.automatic(energy)
    states = [s for s in states or [] if isinstance(s, dict)]
    if not q["ligado"]:
        return []
    by_id = {s.get("entity_id"): s for s in states if isinstance(s, dict)}
    out = []
    for l in q["listas"]:
        if not l["ligada"]:
            continue
        rows, total = [], None
        so, names = ([s["id"] for s in l["sensores"]], {}) if l["sensores"] else auto
        if l.get("pronta") == "placar":
            out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "placar": True, **({"tamanho": "compacto"} if l.get("tamanho") == "compacto" else {})})
            continue
        if l.get("pronta") in catalog.RECURRINGS:  # A seguir, Depois, Tarefas do dia e a folha: a CronologIA desenha a dela
            out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "fixo": l["pronta"]})
            continue
        if l.get("pronta") == "fotos":  # Quantas fotos há e o código da lista; a tela sorteia (GET /api/fotos)
            if (apps or {}).get("correria:fotos"):
                out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "fotos": apps["correria:fotos"]})
            continue
        if l.get("pronta") == "nasa":  # A cópia da foto, com o título, o crédito e a explicação
            if (apps or {}).get("correria:nasa"):
                out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "nasa": apps["correria:nasa"]})
            continue
        if l.get("pronta") in catalog.MODEL:  # Os quadros prontos (apps: o agora de cada app, {app: {linhas, total}})
            rows = model_rows(l["pronta"], states, map_data, apps, l.get("limites"))
            if rows:
                out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "linhas": rows, **_shape(l)})
            continue
        if l.get("pronta") == "tempo":
            rows = house.time_rows(states, forecast, air=air)
            info = house.weather_info(states, forecast, air=air)
            if rows and info:  # O tempo para desenhar a previsão; as linhas ficam para quem lê texto
                out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "linhas": rows, "tempo": info})
                continue
        elif l.get("pronta") == "energia":
            pot = house._powers(states, so, names)
            if pot:
                total = sum(p[2] for p in pot)
                rows = [{"nome": "Agora", "valor": house._w(total), "destaque": True}]
                rows += [{"nome": n, "valor": house._w(w), "n": round(w, 1)} for n, _, w in pot[:catalog.MAX_SENSORS - 1] if w > 0]
        elif l.get("pronta") == "comodos":
            grand_total = {}
            for _, eid, w in house._powers(states, so, names):
                area = map_data.get(eid) or "Outros"
                grand_total[area] = grand_total.get(area, 0) + w
            order = sorted((a for a in grand_total if a != "Outros"), key=lambda a: -grand_total[a]) + (["Outros"] if "Outros" in grand_total else [])
            if any(a != "Outros" for a in grand_total):
                rows = [{"nome": a, "valor": house._w(grand_total[a]), "n": round(grand_total[a], 1)} for a in order[:catalog.MAX_SENSORS]]
        else:
            for s in l["sensores"]:
                e = by_id.get(s["id"])
                rows.append({"nome": s.get("nome") or (settings._name_of(e) if e else s["id"]), "valor": house.value(e) if e else "não existe mais"})
            _bars(rows, [by_id.get(s["id"]) for s in l["sensores"]])
        if rows:
            page_no = {"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "linhas": rows, **(_shape(l) if l.get("pronta") not in catalog.NO_STYLE else {})}
            if total is not None:  # A Energia agora leva a soma de tudo (também do que não coube nas linhas), para a rosca
                page_no["energia"] = {"total": round(total, 1), "valor": house._w(total)}
            out.append(page_no)
    return out


PER_PAGE, WITH_SUMMARY, FLIGHTS_A_PAGE = catalog.MAX_SENSORS, 15, 4  # quantas linhas cabem numa página da Tela cheia: as da pessoa, as que têm um resumo no alto e os voos, que são cartões


def for_screen(pages):
    """As páginas da Tela cheia, que não rola: a comprida vira duas ou mais, com «(2 de 3)» no título. Nos Gráficos, a lista vai inteira."""
    out = []
    for p in pages:
        rows = p.get("linhas") or []
        hero = [r for r in rows if r.get("destaque")]
        most = FLIGHTS_A_PAGE if any(r.get("voo") for r in rows) else WITH_SUMMARY if hero else PER_PAGE
        if len(rows) <= most:
            out.append(p)
            continue
        others = [r for r in rows if not r.get("destaque")]
        most = max(1, most - len(hero))
        chunks = [others[n:n + most] for n in range(0, len(others), most)]
        out += [{**p, "id": p["id"] if n == 0 else f"{p['id']}~{n + 1}", "titulo": f"{p['titulo']} ({n + 1} de {len(chunks)})", "linhas": hero + chunk} for n, chunk in enumerate(chunks)]
    return out


def _shape(l):
    """O estilo e as colunas que a página leva, só quando não são o de sempre; em cartões, o ícone do quadro
    (IC_PAGE; uma lista da pessoa, o do sensor). Os cartões levam sempre as colunas; sem elas, a tela e a
    CronologIA desenham duas, e os cartões numa coluna só apareciam em duas."""
    e, c = catalog.style_of(l)
    p = l.get("pronta") or ""
    if e == "proprio":  # O desenho de cada quadro (VIS); o do Ar-condicionado são os cartões, em 2 colunas
        return {"estilo": "proprio", "vis": catalog.VIS[p], "ic": catalog.IC_PAGE.get(p, "sensor"), **({"colunas": c} if catalog.VIS[p] == "cartoes" else {})}
    return {**({"estilo": e, "ic": catalog.IC_PAGE.get(p, "sensor")} if e != "linhas" else {}),
            **({"colunas": c} if c != 1 or e == "cartoes" else {})}


def _bars(rows, states):
    """As barras de uma lista da pessoa (o n de cada linha), só quando todos são números da mesma unidade, sem negativos:
    potência com potência, temperatura com temperatura. Outra mistura fica sem barras."""
    nums, ones = [], set()
    for e in states:
        if not e:
            return
        n = _num(e.get("state"))
        if n is None or n < 0 or e.get("entity_id", "").split(".")[0] not in ("sensor", "number", "input_number", "counter"):
            return
        nums.append(n)
        ones.add(str((e.get("attributes") or {}).get("unit_of_measurement") or ""))
    if len(nums) < 2 or len(ones) != 1 or not max(nums):
        return
    for l, n in zip(rows, nums):
        l["n"] = round(n, 3)


def sensor_list(states, search="", map_data=None, limit=40, power=False):
    """Os sensores para escolher: [{id, nome, valor, area}], pelo nome, o id ou a área (sem acento). potencia: só os de potência, para as listas
    prontas da energia."""
    map_data, pal = map_data or {}, re.findall(r"[a-z0-9]{2,}", fold_keep_spaces(search))
    states = [s for s in states or [] if isinstance(s, dict)]
    out = []
    for s in states:
        eid = str(s.get("entity_id") or "") if isinstance(s, dict) else ""
        if not catalog.ID_RE.match(eid) or eid.split(".")[0] in catalog.OFF_BOARD or (power and not house._is_power(s)):
            continue
        name, area = settings._name_of(s), map_data.get(eid) or ""
        where = fold_keep_spaces(f"{name} {eid.replace('_', ' ').replace('.', ' ')} {area}")
        if all(p in where for p in pal):
            out.append({"id": eid, "nome": name, "valor": house.value(s), "area": area})
    out.sort(key=lambda x: (x["id"].split(".")[0] != "sensor", fold_keep_spaces(x["nome"])))
    return out[:limit]


def models_text(q, enabled_apps=None, disabled=()):
    """Os quadros prontos que ainda dá para adicionar (para a IA): o nome e o que mostra; os dos apps, só com o app ligado.
    Desligados, os tipos cujo recurso está desligado no app (ONLY_WITH), também ficam de fora."""
    has = {l.get("pronta") for l in settings.clear(q)["listas"]}
    free_list = [m for m in catalog.BOARD_MODELS if m[0] not in has and m[0] not in disabled and (not m[3] or enabled_apps is None or m[3] in enabled_apps)]
    return "Quadros prontos para adicionar (correria_mudar_quadro com lista = o nome): " +"; ".join(f"{m[1]} ({m[2]})" for m in free_list) if free_list else ""


def text(q, states, map_data=None, energy=None, forecast=None, apps=None, enabled_apps=None, disabled=(), air=None):
    """Para a IA (correria_quadro): as listas, ligadas ou não, com os sensores e os valores de agora."""
    q = settings.clear(q)
    pgs = {p["id"]: p for p in board_pages(dict(q, ligado=True, listas=[dict(l, ligada=True) for l in q["listas"]]), states, map_data, energy, forecast, apps, air)}
    auto = "os aparelhos da Energia do Home Assistant" if house.automatic(energy)[0] else "todos os sensores de potência"
    duration, muted_list = catalog.time_txt, (apps or {}).get("correria:mudos") or {}
    out = [f"Quadro (as listas dos Gráficos do CorrerIA e da Tela cheia). Na Tela cheia: {'ligado' if q['ligado'] else 'desligado'}; "
           "nove blocos (três colunas, cada uma com o de cima, o do meio e o de baixo); cada bloco troca de lista no seu tempo. "
           "Acontecendo agora, A seguir, Depois, Tarefas do dia, a Folha do MemorIA e o Placar são do CronologIA e só aparecem na Tela cheia "
           "(o Placar também nos Gráficos); com o Acontecendo agora num bloco, o A seguir fica sem ele."]
    for b in catalog.BLOCKS:
        out.append(f"{catalog.BLOCK_NAME[b]} ({b}, troca a cada {duration(q['trocas'][b])}):")
        for l in [l for l in q["listas"] if l["bloco"] == b] or [None]:
            if l is None:
                out.append("- nenhuma lista")
                continue
            p, is_muted = pgs.get(l["id"]), muted_list.get(catalog.MODEL.get(l.get("pronta"), ("",) * 4)[3])  # O app do quadro não respondeu
            n = len(l["sensores"])
            ready = " (quadro pronto)" if l.get("pronta") in catalog.MODEL else "" if not l.get("pronta") or l["pronta"] in catalog.NO_SENSORS else \
                f" (pronta, com {n} sensor{'es' if n != 1 else ''} escolhido{'s' if n != 1 else ''})" if n else f" (pronta, automática: {auto})"
            shows_own = "o Placar do CronologIA" if l.get("pronta") == "placar" else \
                "o CronologIA desenha, só na Tela cheia e só com algo acontecendo" if l.get("pronta") == "agora" else \
                "o CronologIA desenha, só na Tela cheia" if l.get("pronta") in catalog.RECURRINGS else \
                f"{p['fotos']['n']} fotos, uma de cada vez, só na Tela cheia" if p and p.get("fotos") else \
                "nenhuma foto" if l.get("pronta") == "fotos" else \
                nasa_photo.describe(p["nasa"]) if p and p.get("nasa") else \
                "a foto de hoje não chegou" if l.get("pronta") == "nasa" else \
                "; ".join(f"{x['nome']} {x['valor']}".rstrip() for x in p["linhas"]) if p else \
                "desligado no módulo" if l.get("pronta") in disabled else \
                lines.did_not_answer([is_muted]) if is_muted else "o valor aparece só na tela" if l.get("pronta") in catalog.ON_SCREEN_ONLY else "nada para mostrar agora"
            out.append(f"- {l['nome']}{ready}{'' if l['ligada'] else ' (desligada)'}: {shows_own}")
    free_list = models_text(q, enabled_apps, disabled)
    return "\n".join(out + ([free_list] if free_list else []))


def find_sensor(v, states):
    """O id de um sensor pelo id ou pelo nome (sem acento); ValueError quando não acha ou há mais de um."""
    v = str(v or "").strip()
    by_id = {s.get("entity_id") for s in states if isinstance(s, dict)}
    if v in by_id:
        return v
    findings = sensor_list(states, v, limit=200)
    exact = [a for a in findings if fold_keep_spaces(a["nome"]) == fold_keep_spaces(v)]
    findings = exact or findings
    if len(findings) == 1:
        return findings[0]["id"]
    if not findings:
        raise ValueError(f"Não achei o sensor «{v}» no Home Assistant.")
    raise ValueError(f"Mais de um sensor com «{v}»: " + "; ".join(f"{a['nome']} ({a['id']})" for a in findings[:6]) + ". Mande o id.")
