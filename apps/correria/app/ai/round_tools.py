"""As rondas e as opções pelas ferramentas da IA."""
import json

from integrations import cloud_calendars
from integrations import house_speakers
from integrations import house_assist
from ai import central
from ai import model_list
from services import rounds
from services import last_one_out
from ai import app_tools, home_ai, providers
import context
from integrations import home_assistant
from services import config, home_alerts, incoming, round_steps
import settings
from board import screen

RONDAS_DESLIGADAS = "As Rondas estão desligadas (Configurações › Opções › Rondas; ou correria_mudar_opcoes com rondas true, se a pessoa pedir)."


def _rondas_ligadas():
    """As ferramentas das rondas com as Rondas desligadas: ValueError, que a IA lê."""
    if not config.rondas_ligadas():
        raise ValueError(RONDAS_DESLIGADAS)


def texto_rondas(pessoa=None, agora=None):
    """As rondas para a IA (a ferramenta correria_rondas): a última vez de cada uma, o aviso e as atrasadas."""
    if not config.rondas_ligadas():
        return RONDAS_DESLIGADAS
    disps = round_steps.rondas_disponiveis(pessoa) if context.FERR.tem() else []
    if not disps:
        return f"Nenhuma ronda disponível. {app_tools.LIGAR_APPS}"
    ult, prazos = round_steps.ultimas_de_todas(agora), config.ler_config()["ronda_prazos"]

    def ha(d):
        return "nunca" if d is None else "hoje" if d == 0 else "ontem" if d == 1 else f"há {d} dias"
    linhas = []
    for x in disps:
        p = prazos.get(x["id"], 0)
        aviso = f"aviso a cada {p} dias" if p else "sem aviso"
        u = ult.get(x["id"], {})
        if x.get("sem_onde"):
            linhas.append(f"- {x['nome']} ({aviso}): {ha(u.get(''))}")
        else:
            linhas.append(f"- {x['nome']} (por cômodo; {aviso}): " + ("; ".join(f"{c} {ha(u.get(c))}" for c in x.get("onde") or []) or "sem cômodos"))
    atras = round_steps.atrasadas_todas(disps, agora)
    linhas.append(("Atrasadas: " + "; ".join(a["nome"] + (f" ({a['onde']})" if a["onde"] else "") for a in atras) + ".") if atras else "Nenhuma ronda atrasada.")
    linhas.append("Uma ronda se faz na tela do CorrerIA, pelo botão das Rondas da Conversa, ou no WhatsApp e no Telegram, mandando «ronda».")
    return "\n".join(linhas)


def _nomes_de(ids):
    nomes = {p["id"]: p["nome"] for p in home_assistant.pessoas_ha()}
    return [nomes.get(i, i) for i in ids]


def _pessoas_por_nomes(lista, campo):
    """Os nomes das pessoas (ou «todos») → os person.*; um nome que não é de ninguém é ValueError."""
    ps = home_assistant.pessoas_ha()
    if not isinstance(lista, list) or not all(isinstance(x, str) for x in lista):
        raise ValueError(f"{campo}: uma lista com os nomes das pessoas da casa.")
    if any(house_assist.dobrar(x) in ("todos", "todas", "todo mundo") for x in lista):
        return [p["id"] for p in ps]
    ids = []
    for x in lista:
        alvo = house_assist.dobrar(x)
        p = next((p for p in ps if alvo in (p["id"], house_assist.dobrar(p["nome"]))), None) or next(
            (p for p in ps if house_assist.dobrar(p["nome"]).split()[:1] == alvo.split()[:1] and alvo), None)
        if not p:
            raise ValueError(f"{campo}: não achei «{x}» entre as pessoas da casa ({', '.join(q['nome'] for q in ps) or 'nenhuma'}).")
        ids.append(p["id"])
    return list(dict.fromkeys(ids))


def _nomes_das_caixas(ids):
    """O nome de cada caixa escolhida; sem a resposta do Home Assistant, o id."""
    try:
        nomes = {x["id"]: x["nome"] for x in home_alerts.CAIXAS.ver()["caixas"]} if settings.TOKEN else {x["id"]: x["nome"] for x in home_alerts.CAIXAS_EXEMPLO["caixas"]}
    except Exception as e:  # noqa: BLE001
        settings.log("Falar nas caixas:", e)
        nomes = {}
    return [nomes.get(i, i) for i in ids]


def _caixas_por_nomes(nomes):
    """Os ids das caixas pelos nomes que a IA mandou; ValueError com as que há."""
    if not isinstance(nomes, list) or not all(isinstance(x, str) for x in nomes):
        raise ValueError("caixas: uma lista com os nomes das caixas da casa.")
    todas = home_alerts.caixas_tela()["caixas"] if nomes else []
    ids = []
    for n in nomes:
        x = next((x for x in todas if house_assist.dobrar(n) in (house_assist.dobrar(x["nome"]), x["id"])), None)
        if not x:
            raise ValueError(f"caixas: não achei «{n}» ({', '.join(q['nome'] for q in todas) or 'nenhuma caixa para recado no Home Assistant'}).")
        ids.append(x["id"])
    return list(dict.fromkeys(ids))


def texto_opcoes():
    """Correria_opcoes."""
    c = config.ler_config()
    return json.dumps({
        "usar_ia": c["ia_on"], "casa": c["casa"], "sensores": c["sensores"], "tela_cheia": c["cheia"], "youtube": c["youtube_on"], "visita_em_casa": c["visita_on"], "com_visita": screen.visita_agora(c), "rondas": config.rondas_ligadas(c), "quadros": c["quadros_on"], "procurar_na_casa_toda": c["procurar_on"], "mandar_do_celular": c["mandar_on"], "apagar_conversas_dias": c["apagar_dias"], "recolher_minutos": c["recolher"],
        "resumo_do_dia": c["resumo"], "resumo_da_semana": c["resumo_semana"], "horario_resumo": c["resumo_hora"],
        "resumo_para": _nomes_de(c["resumo_para"]), "aviso_das_rondas": c["ronda_aviso"], "horario_rondas": c["ronda_hora"], "rondas_para": _nomes_de(c["ronda_para"]), "backup_sozinho": c["backup_auto"],
        "aviso_app_parado": c["avisa_parado"], "aviso_modelo_novo": c["modelo_aviso"], "modelo_novo_para": _nomes_de(c["modelo_para"]),
        "aviso_correcao_urgente": c["urgente_aviso"], "aviso_acesso_estranho": c["acesso_aviso"], "telas_dentro_do_claude": c["mcp_telas"],
        "aviso_saiu_e_esqueceu": c["saiu_aviso"], "saiu_conta": c["saiu_conta"], "saiu_para": _nomes_de(c["saiu_para"]),
        "aviso_chegou_em_casa": c["chegada_on"],  # Quem é acompanhado, só na tela, por quem administra
        "aviso_despertador": c["desp_on"], "despertador_horario": c["desp_hora"], "despertador_antes": c["desp_folga"], "despertador_para": _nomes_de(c["desp_para"]),
        "falar_nas_caixas": c["falar_on"], "caixas": _nomes_das_caixas(c["falar_onde"]) if c["falar_onde"] else [], "caixas_falam": c["falar_que"], "caixas_sininho": c["falar_sino"],
        "caixas_silencio": f"{c['falar_de']}-{c['falar_ate']}" if c["falar_de"] else "nunca",
        **{f"{prov}_{k}": v for prov in model_list.FIXOS if c[f"{prov}_chave"] for k, v in (("modelo", context.MODELOS.nome(prov, c[f"{prov}_modelo"])), ("mais_novo", c[f"{prov}_novo"]))
           if prov != "openrouter" or k == "modelo"},
        "whatsapp": config.wa_ligado(c), "telegram": c["telegram_on"], "radio": c["radio_on"], "conector_mcp": c["mcp"], "pessoas_da_casa": [p["nome"] for p in home_assistant.pessoas_ha()],
        "aprovar_no_celular": c["aprovar"], "quem_aprova": _nomes_de(c["aprovar_para"]) or "quem conectou a IA", "listas_em_planilhas": c["planilhas_on"],
        **({"agendas_de_fora": [cloud_calendars.TIPOS[k].nome for k in context.AGENDAS.ligados()]} if context.AGENDAS.disponivel else {}),
        "emails_do_governo": context.EMAILS.escolhas()["on"],
        "so_na_tela": "O Usar IA, o WhatsApp, o Telegram (e quem conversa por ele), o conector MCP (com o aviso de acesso estranho), o Aprovar no celular, a Conta do Google, a Conta do Outlook, o túnel, os tokens e os números das pessoas mudam só na tela."},
        ensure_ascii=False)


def mudar_opcoes(a):
    """Correria_mudar_opcoes, pelo salvar_config da tela (o mesmo que confere e põe para andar)."""
    corpo, mud = {}, []
    for k, c, rot in (("casa", "casa", "a Casa"), ("sensores", "sensores", "os sensores"), ("tela_cheia", "cheia", "a Tela cheia"),
                      ("youtube", "youtube_on", "o YouTube da Tela cheia"), ("radio", "radio_on", "a Rádio"), ("visita_em_casa", "visita_on", "a Visita em casa"),
                      ("rondas", "rondas_on", "as Rondas"), ("quadros", "quadros_on", "os Quadros"),
                      ("procurar_na_casa_toda", "procurar_on", "o Procurar na casa toda"), ("mandar_do_celular", "mandar_on", "o Mandar do celular"), ("resumo_do_dia", "resumo", "o Resumo do dia"), ("resumo_da_semana", "resumo_semana", "o Resumo da semana"),
                      ("aviso_das_rondas", "ronda_aviso", "o aviso das rondas no celular"), ("backup_sozinho", "backup_auto", "o Criar backup sozinho"),
                      ("aviso_app_parado", "avisa_parado", "o aviso de módulo parado"), ("aviso_modelo_novo", "modelo_aviso", "o aviso de modelo novo de IA"),
                      ("aviso_correcao_urgente", "urgente_aviso", "o aviso de correção urgente do Home Assistant"),
                      ("aviso_saiu_e_esqueceu", "saiu_aviso", "o aviso ao sair de casa"), ("aviso_despertador", "desp_on", "o aviso do despertador"),
                      ("falar_nas_caixas", "falar_on", "o Falar nas caixas da casa"), ("caixas_sininho", "falar_sino", "o sininho antes da voz")):
        if k in a:
            if not isinstance(a[k], bool):
                raise ValueError(f"{k}: true ou false.")
            corpo[c] = a[k]
            fim = {"a": "a", "as": "as", "os": "os"}.get(rot.split(" ", 1)[0], "o")
            mud.append(f"{rot} {'ligad' if a[k] else 'desligad'}{fim}")
    if "com_visita" in a:
        corpo["visita"] = a["com_visita"]
        mud.append("com visita: o dinheiro, os remédios e as contas saíram da Tela cheia até a meia-noite" if a["com_visita"] is True else "sem visita: a Tela cheia mostra tudo")
    if "apagar_conversas_dias" in a:
        corpo["apagar_dias"] = a["apagar_conversas_dias"]
        n = a["apagar_conversas_dias"]
        mud.append("as conversas paradas " + ("nunca saem" if n == 0 else f"saem em {n} {'dia' if n == 1 else 'dias'}"))
    if "recolher_minutos" in a:
        corpo["recolher"] = a["recolher_minutos"]
        mud.append(f"a Conversa recolhe em {a['recolher_minutos']} min na Tela cheia")
    for k, c, rot in (("horario_resumo", "resumo_hora", "o Resumo"), ("horario_rondas", "ronda_hora", "o aviso das rondas"), ("despertador_horario", "desp_hora", "o aviso do despertador")):
        if k in a:
            corpo[c] = a[k]
            mud.append(f"{rot} às {a[k]}")
    for k, c, rot in (("resumo_para", "resumo_para", "o Resumo"), ("rondas_para", "ronda_para", "o aviso das rondas"),
                      ("modelo_novo_para", "modelo_para", "o aviso de modelo novo de IA"), ("saiu_para", "saiu_para", "o aviso ao sair de casa"), ("despertador_para", "desp_para", "o aviso do despertador")):
        if k in a:
            corpo[c] = _pessoas_por_nomes(a[k], k)
            mud.append(f"{rot} para {', '.join(_nomes_de(corpo[c])) or 'ninguém'}")
    if "despertador_antes" in a:
        corpo["desp_folga"] = a["despertador_antes"]
        mud.append(f"o despertador, pelo menos {a['despertador_antes']} min antes do compromisso")
    if "saiu_conta" in a:
        corpo["saiu_conta"] = a["saiu_conta"]
        mud.append("o aviso ao sair de casa conta " + (", ".join(last_one_out.EM_PALAVRAS[t] for t in a["saiu_conta"] if t in last_one_out.TIPOS) if isinstance(a["saiu_conta"], list) and a["saiu_conta"] else "nada"))
    if "caixas" in a:
        corpo["falar_onde"] = _caixas_por_nomes(a["caixas"])
        mud.append("as caixas que falam: " + (", ".join(_nomes_das_caixas(corpo["falar_onde"])) or "nenhuma"))
    if "caixas_falam" in a:
        corpo["falar_que"] = a["caixas_falam"]
        mud.append("as caixas falam " + (", ".join(house_speakers.EM_PALAVRAS[t] for t in a["caixas_falam"] if t in house_speakers.TIPOS) if isinstance(a["caixas_falam"], list) and a["caixas_falam"] else "nada"))
    if "caixas_silencio" in a:
        de, _, ate = ("", "", "") if a["caixas_silencio"] == "nunca" else str(a["caixas_silencio"]).partition("-")
        corpo.update(falar_de=de, falar_ate=ate)
        mud.append(f"as caixas em silêncio das {de} às {ate}" if de else "as caixas sem horário de silêncio")
    ligar = []  # O mais novo de cada IA, pelo mesmo teste do campo Modelo
    for prov in model_list.FIXOS:
        k = f"{prov}_mais_novo"
        if k in a:
            if not isinstance(a[k], bool):
                raise ValueError(f"{k}: true ou false.")
            if a[k] and not config.ler_config()[f"{prov}_chave"]:
                raise ValueError(home_ai.falta_chave(prov))
            if a[k]:
                ligar.append(prov)
            else:
                corpo[f"{prov}_novo"] = False
            mud.append(f"O mais novo do {central.NOME_IA[prov]} {'ligado' if a[k] else 'desligado'}")
    if not corpo and not ligar:
        raise ValueError("Nada a mudar: mande ao menos uma opção. As de agora estão em correria_opcoes.")
    for prov in ligar:  # primeiro o que pode falhar: sem a resposta do modelo, as outras opções não mudam
        providers.central_modelo({"provedor": prov, "modelo": providers.O_MAIS_NOVO})
    if corpo:
        config.salvar_config(corpo)
    return "Opções mudadas: " + "; ".join(mud) + "."


def _achar_ronda(ref):
    """A ronda pelo código ou pelo nome (sem «Ronda» e sem o artigo): (id, ronda). ValueError com as que há."""
    ref = str(ref or "").strip()
    if ref in rounds.RONDAS:
        return ref, rounds.RONDAS[ref]
    alvo = incoming._sem_artigo(house_assist.dobrar(ref).replace("ronda", "", 1).strip())
    for rid, r in rounds.RONDAS.items():
        if alvo and alvo == incoming._sem_artigo(house_assist.dobrar(r["nome"]).replace("ronda", "", 1).strip()):
            return rid, r
    raise ValueError(f"Não achei a ronda «{ref}». As rondas: " + ", ".join(r["nome"] for r in rounds.RONDAS.values()) + ".")


def _grupo_titulo(e):
    g, t = str(e.get("grupo") or ""), str(e.get("titulo") or "")
    return f"{g} › {t}" if g and house_assist.dobrar(g) != house_assist.dobrar(t) else t


def _etapas(l, mais=""):
    """Quantas etapas há numa lista: «1 etapa», «5 etapas prontas»."""
    return f"{len(l)} etapa{mais}" if len(l) == 1 else f"{len(l)} etapas{mais and mais + 's'}"


def texto_etapas_prontas(a):
    """Correria_etapas_prontas: o catálogo do Adicionar etapa."""
    _rondas_ligadas()
    ids = {f["id"] for f in context.FERR.todas()}
    app, busca, linhas = house_assist.dobrar(a.get("app") or ""), house_assist.dobrar(a.get("busca") or ""), []
    for c in rounds.catalogo():
        ligada = all(f in ids for f in (c["precisa"], *c["tambem"]))
        if (not ligada and a.get("todas") is not True) or (app and app not in (c["app"], house_assist.dobrar(c["nome_app"]))):
            continue
        if busca and busca not in house_assist.dobrar(f"{c['titulo']} {c['grupo']} {c['pergunta']}"):
            continue
        linhas.append(f"- {c['de']} · {c['nome_app']} · {_grupo_titulo(c)}: «{c['pergunta']}»" + ("" if ligada else " (o módulo está desligado)"))
    if not linhas:
        return "Nenhuma etapa pronta com isso" + ("" if a.get("todas") else " entre os módulos ligados") + "."
    return "\n".join([f"{_etapas(linhas, ' pronta')} (o código vai em etapa):", *linhas])


def texto_ver_ronda(ref):
    """Correria_ver_ronda."""
    _rondas_ligadas()
    rid, r = _achar_ronda(ref)
    ids = {f["id"] for f in context.FERR.todas()}
    ed = next(x for x in rounds.para_editor(ids) if x["id"] == rid)
    p = config.ler_config()["ronda_prazos"].get(rid, 0)
    tipo = "criada por você" if ed["minha"] else "pronta, mudada por você" if ed["mudada"] else "pronta"
    linhas = [f"{r['nome']} (código {rid}; {tipo}; {'por cômodo' if ed['onde'] else 'sem cômodo'}; {f'aviso a cada {p} dias' if p else 'sem aviso'}):"]
    if ed["resumo"]:
        linhas.append(f"Objetivo: {ed['resumo']}")
    for i, e in enumerate(ed["etapas"], 1):
        linhas.append(f"{i}. {e['id']} · {e['app']} · {_grupo_titulo(e)}: «{e['pergunta']}»" + (f" (quando: {e['quando']})" if e.get("quando") else "")
                      + ("" if e["ligada"] else " (o módulo está desligado: a etapa fica guardada, fora da ronda e da tela)"))
    return "\n".join(linhas)


def _etapa_de(x, atuais):
    """Uma etapa do correria_editar_ronda ({etapa, pergunta?, quando?}) no formato do editor da tela."""
    x = {"etapa": x} if isinstance(x, str) else x
    ref = str((x or {}).get("etapa") or "").strip()
    alvo = house_assist.dobrar(ref)
    e = next((dict(a) for a in atuais if a["id"] == ref or house_assist.dobrar(a["titulo"]) == alvo), None)
    if not e:
        cat = rounds.catalogo()
        c = next((c for c in cat if c["de"] == ref), None)
        if not c:
            achados = [c for c in cat if house_assist.dobrar(c["titulo"]) == alvo]
            if len(achados) > 1:
                raise ValueError(f"Mais de uma etapa pronta se chama «{ref}» ({', '.join(c['de'] for c in achados)}): mande o código.")
            c = achados[0] if achados else None
        if not c:
            raise ValueError(f"Não achei a etapa «{ref}». As prontas estão em correria_etapas_prontas; as da ronda, em correria_ver_ronda.")
        e = {"de": c["de"], "titulo": c["titulo"]}
    for k in ("pergunta", "quando"):
        if k in x:
            e[k] = str(x[k] or "")
    return e


def editar_ronda(a):
    """Correria_editar_ronda, pelo editar_rondas da tela (as mesmas regras: uma pergunta só, o Quando perguntar…)."""
    _rondas_ligadas()
    acao = a.get("acao")
    if acao == "nova":
        antes = set(rounds.RONDAS)
        lista = list(a.get("etapas") or []) + list(a.get("adicionar") or [])
        round_steps.editar_rondas({"acao": "salvar", "ronda": {"nome": a.get("nome"), "onde": a.get("por_comodo") is True, "resumo": a.get("objetivo") or "",
                                                   "etapas": [_etapa_de(x, []) for x in lista]}})
        rid = next(iter(set(rounds.RONDAS) - antes))
        txt = f"Ronda criada: {rounds.RONDAS[rid]['nome']} ({_etapas(rounds.RONDAS[rid]['etapas'])})."
    else:
        rid, r = _achar_ronda(a.get("ronda"))
        mudada = rid in round_steps.ler_minhas()["rondas"]
        if acao == "apagar":
            if rid in rounds.PADRAO:
                raise ValueError(f"A {r['nome']} vem pronta: não se apaga." + (" Dá para voltar ao original (voltar_ao_original)." if mudada else ""))
            round_steps.editar_rondas({"acao": "apagar", "id": rid})
            return f"Ronda apagada: {r['nome']}."
        if acao == "voltar_ao_original":
            if rid not in rounds.PADRAO:
                raise ValueError(f"A {r['nome']} foi criada por você: não tem original.")
            if not mudada:
                raise ValueError(f"A {r['nome']} já está como veio.")
            round_steps.editar_rondas({"acao": "restaurar", "id": rid})
            return f"De volta ao original: {rounds.RONDAS[rid]['nome']}."
        ed = next(x for x in rounds.para_editor() if x["id"] == rid)
        atuais = ed["etapas"]
        mexe = any(k in a for k in ("nome", "objetivo", "por_comodo", "etapas", "adicionar", "tirar", "mudar_etapas"))
        if mexe:
            etapas = [_etapa_de(x, atuais) for x in a["etapas"]] if "etapas" in a else [dict(e) for e in atuais]
            for t in a.get("tirar") or []:
                alvo = house_assist.dobrar(t)
                fica = [e for e in etapas if not (e.get("id") == t or house_assist.dobrar(e.get("titulo")) == alvo)]
                if len(fica) == len(etapas):
                    raise ValueError(f"A {r['nome']} não tem a etapa «{t}». As dela estão em correria_ver_ronda.")
                etapas = fica
            for x in a.get("mudar_etapas") or []:
                novo = _etapa_de(x, etapas)
                if "id" not in novo:
                    raise ValueError(f"A {r['nome']} não tem a etapa «{x.get('etapa')}» para mudar: para pôr, use adicionar.")
                etapas = [novo if e.get("id") == novo["id"] else e for e in etapas]
            etapas += [_etapa_de(x, []) for x in a.get("adicionar") or []]
            round_steps.editar_rondas({"acao": "salvar", "ronda": {"id": rid, "nome": a.get("nome") or ed["nome"], "resumo": a["objetivo"] if "objetivo" in a else ed["resumo"],
                                                       "onde": a["por_comodo"] if "por_comodo" in a else ed["onde"], "etapas": etapas}})
            txt = f"Ronda mudada: {rounds.RONDAS[rid]['nome']} ({_etapas(rounds.RONDAS[rid]['etapas'])})."
        elif "avisar_dias" not in a:
            raise ValueError("Nada a mudar: mande nome, objetivo, por_comodo, etapas, adicionar, tirar, mudar_etapas ou avisar_dias.")
        else:
            txt = ""
    if "avisar_dias" in a:
        config.salvar_config({"ronda_prazo": {"ronda": rid, "dias": a["avisar_dias"]}})
        txt = (txt + " " if txt else "") + (f"Aviso: a cada {a['avisar_dias']} dias." if a["avisar_dias"] else "Sem aviso.")
    return txt
