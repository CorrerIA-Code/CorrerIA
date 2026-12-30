"""As páginas do quadro e o texto delas para a IA."""

import re
from integrations.house_assist import _num
from integrations.house_assist import dobrar
from integrations import nasa_photo
from board import catalog
from board import settings
from board import house
from board import lines
from board import flights
from board import apps as board_apps


def linhas_modelo(tipo, estados, mapa=None, apps=None, limites=None):
    """As linhas de um quadro pronto (MODELOS). limites: os que a pessoa pôs nele (catalog.LIMITES)."""
    mapa = mapa or {}
    if tipo == "clima":
        return house._clima(estados, mapa)
    if tipo == "luzes":
        return house._luzes(estados, mapa)
    if tipo == "aberturas":
        return house._aberturas(estados, mapa)
    if tipo == "baterias":
        return house._baterias(estados, house._pilhas((apps or {}).get("inventario:pilhas")))
    casa = {"tocando": house._tocando, "ar": house._ar, "seguranca": house._seguranca, "sem_resposta": house._sem_resposta}
    if tipo in casa:
        return casa[tipo](estados, mapa)
    if tipo == "casa_em_dia":
        return house._casa_em_dia(estados, backup=(apps or {}).get("casa:backup"), urgente=(apps or {}).get("casa:urgente"), stale_since=(apps or {}).get("casa:urgente_sem_ler"))
    casa177 = {"presenca": board_apps._presenca, "movimento": house._movimento, "ligados": house._ligados, "aspirador": house._aspirador, "despertadores": house._despertadores}
    if tipo in casa177:
        return casa177[tipo](estados, mapa)
    if tipo == "energia_hoje":
        return house._energia_hoje((apps or {}).get("casa:energia_hoje"))
    casa179 = {"alertas": house._alertas, "ar_casa": house._ar_casa, "internet": house._internet, "celulares": house._celulares, "plantas": house._plantas,
               "campainha": house._campainha, "sol": house._sol}
    if tipo in catalog.LIMITES:
        return casa179[tipo](estados, mapa, limites)
    if tipo in casa179:
        return casa179[tipo](estados, mapa)
    if tipo == "agua_hoje":
        return house._energia_hoje((apps or {}).get("casa:agua_hoje"))
    if tipo == "energia_mes":
        return house._energia_mes((apps or {}).get("casa:energia_mes"))
    if tipo == "gas_hoje":
        return house._energia_hoje((apps or {}).get("casa:gas_hoje"))
    if tipo == "solar":
        return house._solar((apps or {}).get("casa:solar"))
    if tipo == "rondas":
        return board_apps._rondas((apps or {}).get("correria:rondas"))
    if tipo == "saude":
        return board_apps._saude_da_casa((apps or {}).get("correria:saude"))
    if tipo == "encomendas":
        return (apps or {}).get("correria:encomendas") or [lines._nada("Nenhuma encomenda a caminho")]
    if tipo == "cotas":
        return flights._cotas((apps or {}).get("correria:cotas"))
    if tipo == "atencao":
        return board_apps._atencao(apps)
    if tipo == "por_fazer":
        return board_apps._por_fazer((apps or {}).get("inventario"))
    if tipo in board_apps.CASA_Q:
        return board_apps.CASA_Q[tipo]((apps or {}).get("correria:casa"))
    apps = apps or {}
    if tipo == "puladas":
        return board_apps._puladas(apps.get("cronologia:rotinas_esquecidas"))
    if tipo == "novidades_jogos":
        return board_apps._novidades_jogos(apps.get("odisseia:novidades"))
    if tipo == "combustivel":
        return house._combustivel(apps.get("economia:combustivel"))
    if tipo == "saldo":
        return house._saldo(apps.get("gerencia:resumo"), apps.get("gerencia:previsao_mes"))
    if tipo == "compras_semana":  # Duas leituras, como o Saldo e mês
        return board_apps._compras_semana(apps.get("economia:reposicao"), apps.get("economia:roteiro"))
    pelo_texto = {"aniversarios": ("cronologia:agenda", board_apps._aniversarios), "faturas": ("gerencia:contas_a_pagar", board_apps._faturas),
                  "investimentos": ("gerencia:investimentos", board_apps._investimentos), "lista_compras": ("economia:lista", board_apps._lista_compras),
                  "continuar": ("odisseia:resumo", board_apps._continuar), "metas": ("gerencia:metas", board_apps._metas),
                  "cambio": ("gerencia:cambio", house._cambio), "milhas": ("gerencia:beneficios", board_apps._milhas), "a_venda": ("inventario:vendas", board_apps._a_venda),
                  "quero_ver": ("odisseia:buscar", board_apps._quero_ver), "amanha": ("cronologia:agenda_amanha", board_apps._amanha),
                  "gastos_mes": ("gerencia:gastos_mes", board_apps._gastos_mes), "assinaturas": ("gerencia:assinaturas", board_apps._assinaturas),
                  "promocoes": ("economia:promocoes", board_apps._promocoes), "por_pessoa": ("resolvia:por_pessoa", board_apps._por_pessoa),
                  "lembretes": ("memoria:lembretes_hoje", board_apps._lembretes),
                  "beneficios": ("gerencia:beneficios", board_apps._beneficios), "fora_padrao": ("gerencia:fora_do_padrao", board_apps._fora_padrao),
                  "cupons": ("economia:cupons", board_apps._cupons), "comece": ("resolvia:comece_por_aqui", board_apps._comece),
                  "semana": ("cronologia:agenda_semana", board_apps._semana), "quero_jogar": ("odisseia:buscar_jogos", board_apps._quero("jogo", "Nada em Quero jogar")),
                  "quero_ler": ("odisseia:buscar_livros", board_apps._quero("livro", "Nada em Quero ler")),
                  "horas": ("gerencia:horas", board_apps._horas), "contas_hoje": ("gerencia:contas_a_pagar", board_apps._contas_hoje),
                  "subiram": ("gerencia:comparar_meses", board_apps._subiram), "precos": ("economia:historico_precos", board_apps._precos),
                  "feriados": ("cronologia:feriados", board_apps._feriados),
                  "voo": ("cronologia:voos", flights._voo),
                  "amados": ("inventario:amados_e_odiados", board_apps._amados)}
    if tipo in pelo_texto:
        chave, fn = pelo_texto[tipo]
        return fn(apps.get(chave))
    if tipo in catalog.FILTRO:
        return board_apps._do_app(catalog.MODELO[tipo][3], apps, *catalog.FILTRO[tipo])
    return board_apps._do_app(catalog.MODELO[tipo][3], apps) if tipo in catalog.MODELO else []


def paginas(q, estados, mapa=None, energia=None, previsao=None, apps=None, ar=None):
    """O que o painel mostra: [{id, titulo, bloco, linhas: [{nome, valor, n?, destaque?}]}], uma por lista ligada que tem o que mostrar, na
    ordem das listas. energia: os aparelhos da Energia do Home Assistant. previsao: os dias da previsão do tempo. O Placar vai como {id,
    titulo, bloco, placar: true}: a CronologIA desenha o dela."""
    q, mapa = settings.limpar(q), mapa or {}
    auto = house.automatico(energia)
    estados = [s for s in estados or [] if isinstance(s, dict)]
    if not q["ligado"]:
        return []
    por_id = {s.get("entity_id"): s for s in estados if isinstance(s, dict)}
    out = []
    for l in q["listas"]:
        if not l["ligada"]:
            continue
        linhas, total = [], None
        so, nomes = ([s["id"] for s in l["sensores"]], {}) if l["sensores"] else auto
        if l.get("pronta") == "placar":
            out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "placar": True, **({"tamanho": "compacto"} if l.get("tamanho") == "compacto" else {})})
            continue
        if l.get("pronta") in catalog.FIXOS:  # A seguir, Depois, Tarefas do dia e a folha: a CronologIA desenha a dela
            out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "fixo": l["pronta"]})
            continue
        if l.get("pronta") == "fotos":  # Quantas cópias há e o código da lista; a tela sorteia (GET /api/fotos)
            if (apps or {}).get("correria:fotos"):
                out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "fotos": apps["correria:fotos"]})
            continue
        if l.get("pronta") == "nasa":  # A cópia da foto, com o título, o crédito e a explicação
            if (apps or {}).get("correria:nasa"):
                out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "nasa": apps["correria:nasa"]})
            continue
        if l.get("pronta") in catalog.MODELO:  # Os quadros prontos (apps: o agora de cada app, {app: {linhas, total}})
            linhas = linhas_modelo(l["pronta"], estados, mapa, apps, l.get("limites"))
            if linhas:
                out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "linhas": linhas, **_forma(l)})
            continue
        if l.get("pronta") == "tempo":
            linhas = house.linhas_tempo(estados, previsao, ar=ar)
            info = house.tempo_info(estados, previsao, ar=ar)
            if linhas and info:  # O tempo para desenhar a previsão; as linhas ficam para quem lê texto
                out.append({"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "linhas": linhas, "tempo": info})
                continue
        elif l.get("pronta") == "energia":
            pot = house._potencias(estados, so, nomes)
            if pot:
                total = sum(p[2] for p in pot)
                linhas = [{"nome": "Agora", "valor": house._w(total), "destaque": True}]
                linhas += [{"nome": n, "valor": house._w(w), "n": round(w, 1)} for n, _, w in pot[:catalog.MAX_SENSORES - 1] if w > 0]
        elif l.get("pronta") == "comodos":
            soma = {}
            for _, eid, w in house._potencias(estados, so, nomes):
                area = mapa.get(eid) or "Outros"
                soma[area] = soma.get(area, 0) + w
            ordem = sorted((a for a in soma if a != "Outros"), key=lambda a: -soma[a]) + (["Outros"] if "Outros" in soma else [])
            if any(a != "Outros" for a in soma):
                linhas = [{"nome": a, "valor": house._w(soma[a]), "n": round(soma[a], 1)} for a in ordem[:catalog.MAX_SENSORES]]
        else:
            for s in l["sensores"]:
                e = por_id.get(s["id"])
                linhas.append({"nome": s.get("nome") or (settings._nome_de(e) if e else s["id"]), "valor": house.valor(e) if e else "não existe mais"})
            _barras(linhas, [por_id.get(s["id"]) for s in l["sensores"]])
        if linhas:
            pag = {"id": l["id"], "titulo": l["nome"], "bloco": l["bloco"], "linhas": linhas, **(_forma(l) if l.get("pronta") not in catalog.SEM_ESTILO else {})}
            if total is not None:  # A Energia agora leva a soma de tudo (também do que não coube nas linhas), para a rosca
                pag["energia"] = {"total": round(total, 1), "valor": house._w(total)}
            out.append(pag)
    return out


def _forma(l):
    """O estilo e as colunas que a página leva, só quando não são o de sempre; em cartões, o ícone do quadro
    (IC_PAGINA; uma lista da pessoa, o do sensor). Os cartões levam sempre as colunas; sem elas, a tela e a
    CronologIA desenham duas, e os cartões numa coluna só apareciam em duas."""
    e, c = catalog.estilo_de(l)
    p = l.get("pronta") or ""
    if e == "proprio":  # O desenho de cada quadro (VIS); o do Ar-condicionado são os cartões, em 2 colunas
        return {"estilo": "proprio", "vis": catalog.VIS[p], "ic": catalog.IC_PAGINA.get(p, "sensor"), **({"colunas": c} if catalog.VIS[p] == "cartoes" else {})}
    return {**({"estilo": e, "ic": catalog.IC_PAGINA.get(p, "sensor")} if e != "linhas" else {}),
            **({"colunas": c} if c != 1 or e == "cartoes" else {})}


def _barras(linhas, estados):
    """As barras de uma lista da pessoa (o n de cada linha), só quando todos são números da mesma unidade, sem negativos:
    potência com potência, temperatura com temperatura. Outra mistura fica sem barras."""
    nums, uns = [], set()
    for e in estados:
        if not e:
            return
        n = _num(e.get("state"))
        if n is None or n < 0 or e.get("entity_id", "").split(".")[0] not in ("sensor", "number", "input_number", "counter"):
            return
        nums.append(n)
        uns.add(str((e.get("attributes") or {}).get("unit_of_measurement") or ""))
    if len(nums) < 2 or len(uns) != 1 or not max(nums):
        return
    for l, n in zip(linhas, nums):
        l["n"] = round(n, 3)


def sensores(estados, busca="", mapa=None, limite=40, potencia=False):
    """Os sensores para escolher: [{id, nome, valor, area}], pelo nome, o id ou a área (sem acento). potencia: só os de potência, para as listas
    prontas da energia."""
    mapa, pal = mapa or {}, re.findall(r"[a-z0-9]{2,}", dobrar(busca))
    estados = [s for s in estados or [] if isinstance(s, dict)]
    out = []
    for s in estados:
        eid = str(s.get("entity_id") or "") if isinstance(s, dict) else ""
        if not catalog.ID_RE.match(eid) or eid.split(".")[0] in catalog.FORA_DO_QUADRO or (potencia and not house._de_potencia(s)):
            continue
        nome, area = settings._nome_de(s), mapa.get(eid) or ""
        onde = dobrar(f"{nome} {eid.replace('_', ' ').replace('.', ' ')} {area}")
        if all(p in onde for p in pal):
            out.append({"id": eid, "nome": nome, "valor": house.valor(s), "area": area})
    out.sort(key=lambda x: (x["id"].split(".")[0] != "sensor", dobrar(x["nome"])))
    return out[:limite]


def modelos_texto(q, apps_ligados=None, desligados=()):
    """Os quadros prontos que ainda dá para adicionar (para a IA): o nome e o que mostra; os dos apps, só com o app ligado.
    Desligados, os tipos cujo recurso está desligado no app (SO_COM), também ficam de fora."""
    tem = {l.get("pronta") for l in settings.limpar(q)["listas"]}
    livres = [m for m in catalog.MODELOS_DO_QUADRO if m[0] not in tem and m[0] not in desligados and (not m[3] or apps_ligados is None or m[3] in apps_ligados)]
    return "Quadros prontos para adicionar (correria_mudar_quadro com lista = o nome): " +"; ".join(f"{m[1]} ({m[2]})" for m in livres) if livres else ""


def texto(q, estados, mapa=None, energia=None, previsao=None, apps=None, apps_ligados=None, desligados=(), ar=None):
    """Para a IA (correria_quadro): as listas, ligadas ou não, com os sensores e os valores de agora."""
    q = settings.limpar(q)
    pags = {p["id"]: p for p in paginas(dict(q, ligado=True, listas=[dict(l, ligada=True) for l in q["listas"]]), estados, mapa, energia, previsao, apps, ar)}
    auto = "os aparelhos da Energia do Home Assistant" if house.automatico(energia)[0] else "todos os sensores de potência"
    tempo, mudos = catalog.tempo_txt, (apps or {}).get("correria:mudos") or {}
    out = [f"Quadro (as listas dos Gráficos do CorrerIA e da Tela cheia). Na Tela cheia: {'ligado' if q['ligado'] else 'desligado'}; "
           "nove blocos (três colunas, cada uma com o de cima, o do meio e o de baixo); cada bloco troca de lista no seu tempo. "
           "Acontecendo agora, A seguir, Depois, Tarefas do dia, a Folha do MemorIA e o Placar são do CronologIA e só aparecem na Tela cheia "
           "(o Placar também nos Gráficos); com o Acontecendo agora num bloco, o A seguir fica sem ele."]
    for b in catalog.BLOCOS:
        out.append(f"{catalog.NOME_BLOCO[b]} ({b}, troca a cada {tempo(q['trocas'][b])}):")
        for l in [l for l in q["listas"] if l["bloco"] == b] or [None]:
            if l is None:
                out.append("- nenhuma lista")
                continue
            p, mudo = pags.get(l["id"]), mudos.get(catalog.MODELO.get(l.get("pronta"), ("",) * 4)[3])  # O app do quadro não respondeu
            n = len(l["sensores"])
            pronta = " (quadro pronto)" if l.get("pronta") in catalog.MODELO else "" if not l.get("pronta") or l["pronta"] in catalog.SEM_SENSORES else \
                f" (pronta, com {n} sensor{'es' if n != 1 else ''} escolhido{'s' if n != 1 else ''})" if n else f" (pronta, automática: {auto})"
            mostra = "o Placar do CronologIA" if l.get("pronta") == "placar" else \
                "o CronologIA desenha, só na Tela cheia e só com algo acontecendo" if l.get("pronta") == "agora" else \
                "o CronologIA desenha, só na Tela cheia" if l.get("pronta") in catalog.FIXOS else \
                f"{p['fotos']['n']} fotos do álbum, uma de cada vez, só na Tela cheia" if p and p.get("fotos") else \
                "nenhuma foto copiada do álbum" if l.get("pronta") == "fotos" else \
                nasa_photo.describe(p["nasa"]) if p and p.get("nasa") else \
                "a foto de hoje não chegou" if l.get("pronta") == "nasa" else \
                "; ".join(f"{x['nome']} {x['valor']}".rstrip() for x in p["linhas"]) if p else \
                "desligado no módulo" if l.get("pronta") in desligados else \
                lines.nao_respondeu([mudo]) if mudo else "o valor aparece só na tela" if l.get("pronta") in catalog.SO_NA_TELA else "nada para mostrar agora"
            out.append(f"- {l['nome']}{pronta}{'' if l['ligada'] else ' (desligada)'}: {mostra}")
    livres = modelos_texto(q, apps_ligados, desligados)
    return "\n".join(out + ([livres] if livres else []))


def achar_sensor(v, estados):
    """O id de um sensor pelo id ou pelo nome (sem acento); ValueError quando não acha ou há mais de um."""
    v = str(v or "").strip()
    por_id = {s.get("entity_id") for s in estados if isinstance(s, dict)}
    if v in por_id:
        return v
    achados = sensores(estados, v, limite=200)
    exatos = [a for a in achados if dobrar(a["nome"]) == dobrar(v)]
    achados = exatos or achados
    if len(achados) == 1:
        return achados[0]["id"]
    if not achados:
        raise ValueError(f"Não achei o sensor «{v}» no Home Assistant.")
    raise ValueError(f"Mais de um sensor com «{v}»: " + "; ".join(f"{a['nome']} ({a['id']})" for a in achados[:6]) + ". Mande o id.")
