"""As rondas e as opções pelas ferramentas da IA."""
import json

from integrations import cloud_calendars
from integrations import house_speakers
from ai import answer_care, central
from ai import model_list
from services.number_options import COPIES, NUMBERS
from shared import house_numbers
from services import rounds
from services import last_one_out
from ai import app_tools, home_ai, providers
import context
from integrations import home_assistant
from services import config, home_alerts, incoming, round_steps
import settings
from board import screen
from shared.text import fold_keep_spaces

DISABLED_ROUNDS = "As Rondas estão desligadas (Configurações › Opções › Rondas; ou correria_mudar_opcoes com rondas true, se a pessoa pedir)."


def _enabled_rounds():
    """As ferramentas das rondas com as Rondas desligadas: ValueError, que a IA lê."""
    if not config.enabled_rounds():
        raise ValueError(DISABLED_ROUNDS)


def rounds_text(person=None, now=None):
    """As rondas para a IA (a ferramenta correria_rondas): a última vez de cada uma, o aviso e as atrasadas."""
    if not config.enabled_rounds():
        return DISABLED_ROUNDS
    devs_list = round_steps.available_rounds(person) if context.TOOL_DEF.has() else []
    if not devs_list:
        return f"Nenhuma ronda disponível. {app_tools.ENABLE_APPS}"
    last, due_dates = round_steps.latest_of_all(now), config.load_config()["ronda_prazos"]

    def ha(d):
        return "nunca" if d is None else "hoje" if d == 0 else "ontem" if d == 1 else f"há {d} dias"
    rows = []
    for x in devs_list:
        p = due_dates.get(x["id"], 0)
        notice = f"aviso a cada {p} dias" if p else "sem aviso"
        u = last.get(x["id"], {})
        if x.get("sem_onde"):
            rows.append(f"- {x['nome']} ({notice}): {ha(u.get(''))}")
        else:
            rows.append(f"- {x['nome']} (por cômodo; {notice}): " + ("; ".join(f"{c} {ha(u.get(c))}" for c in x.get("onde") or []) or "sem cômodos"))
    behind = round_steps.all_late(devs_list, now)
    rows.append(("Atrasadas: " + "; ".join(a["nome"] + (f" ({a['onde']})" if a["onde"] else "") for a in behind) + ".") if behind else "Nenhuma ronda atrasada.")
    rows.append("Uma ronda se faz na tela do CorrerIA, pelo botão das Rondas da Conversa, ou no WhatsApp e no Telegram, mandando «ronda».")
    return "\n".join(rows)


def _names_of(ids):
    names = {p["id"]: p["nome"] for p in home_assistant.ha_people()}
    return [names.get(i, i) for i in ids]


def _people_by_names(item_list, field):
    """Os nomes das pessoas (ou «todos») → os person.*; um nome que não é de ninguém é ValueError."""
    ps = home_assistant.ha_people()
    if not isinstance(item_list, list) or not all(isinstance(x, str) for x in item_list):
        raise ValueError(f"{field}: uma lista com os nomes das pessoas da casa.")
    if any(fold_keep_spaces(x) in ("todos", "todas", "todo mundo") for x in item_list):
        return [p["id"] for p in ps]
    ids = []
    for x in item_list:
        target = fold_keep_spaces(x)
        p = next((p for p in ps if target in (p["id"], fold_keep_spaces(p["nome"]))), None) or next(
            (p for p in ps if fold_keep_spaces(p["nome"]).split()[:1] == target.split()[:1] and target), None)
        if not p:
            raise ValueError(f"{field}: não achei «{x}» entre as pessoas da casa ({', '.join(q['nome'] for q in ps) or 'nenhuma'}).")
        ids.append(p["id"])
    return list(dict.fromkeys(ids))


def _speaker_names(ids):
    """O nome de cada caixa escolhida; sem a resposta do Home Assistant, o id."""
    try:
        names = {x["id"]: x["nome"] for x in home_alerts.SPEAKERS.view()["caixas"]} if settings.TOKEN else {x["id"]: x["nome"] for x in home_alerts.SAMPLE_SPEAKERS["caixas"]}
    except Exception as e:  # noqa: BLE001
        settings.log("Falar nas caixas:", e)
        names = {}
    return [names.get(i, i) for i in ids]


def _speakers_by_names(names):
    """Os ids das caixas pelos nomes que a IA mandou; ValueError com as que há."""
    if not isinstance(names, list) or not all(isinstance(x, str) for x in names):
        raise ValueError("caixas: uma lista com os nomes das caixas da casa.")
    every_one = home_alerts.speakers_screen()["caixas"] if names else []
    ids = []
    for n in names:
        x = next((x for x in every_one if fold_keep_spaces(n) in (fold_keep_spaces(x["nome"]), x["id"])), None)
        if not x:
            raise ValueError(f"caixas: não achei «{n}» ({', '.join(q['nome'] for q in every_one) or 'nenhuma caixa para recado no Home Assistant'}).")
        ids.append(x["id"])
    return list(dict.fromkeys(ids))


def options_text():
    """Correria_opcoes."""
    c = config.load_config()
    return json.dumps({
        "usar_ia": c["ia_on"], "casa": c["casa"], "sensores": c["sensores"], "tela_cheia": c["cheia"], "youtube": c["youtube_on"], "visita_em_casa": c["visita_on"], "com_visita": screen.visit_now(c), "rondas": config.enabled_rounds(c), "quadros": c["quadros_on"], "procurar_na_casa_toda": c["procurar_on"], "mandar_do_celular": c["mandar_on"], "apagar_conversas_dias": c["apagar_dias"], "recolher_minutos": c["recolher"],
        "nao_avisar_entre": f"{c['quieto_de']}-{c['quieto_ate']}" if c["quieto_de"] else "nunca", "capricho_da_resposta": c["capricho"], "numeros": [*house_numbers.describe(NUMBERS, c["numeros"]), *house_numbers.describe(COPIES, c)],
        "resumo_do_dia": c["resumo"], "resumo_da_semana": c["resumo_semana"], "horario_resumo": c["resumo_hora"],
        "resumo_para": _names_of(c["resumo_para"]), "aviso_das_rondas": c["ronda_aviso"], "horario_rondas": c["ronda_hora"], "rondas_para": _names_of(c["ronda_para"]), "backup_sozinho": c["backup_auto"], 
        "aviso_app_parado": c["avisa_parado"], "aviso_modelo_novo": c["modelo_aviso"], "modelo_novo_para": _names_of(c["modelo_para"]),
        "aviso_correcao_urgente": c["urgente_aviso"], "aviso_acesso_estranho": c["acesso_aviso"], "telas_dentro_do_claude": c["mcp_telas"],
        "aviso_saiu_e_esqueceu": c["saiu_aviso"], "saiu_conta": c["saiu_conta"], "saiu_para": _names_of(c["saiu_para"]),
        "aviso_chegou_em_casa": c["chegada_on"],  # Quem é acompanhado, só na tela, por quem administra
        "aviso_despertador": c["desp_on"], "despertador_horario": c["desp_hora"], "despertador_antes": c["desp_folga"], "despertador_para": _names_of(c["desp_para"]),
        "falar_nas_caixas": c["falar_on"], "caixas": _speaker_names(c["falar_onde"]) if c["falar_onde"] else [], "caixas_falam": c["falar_que"], "caixas_sininho": c["falar_sino"],
        "caixas_silencio": f"{c['falar_de']}-{c['falar_ate']}" if c["falar_de"] else "nunca",
        **{f"{prov}_{k}": v for prov in model_list.RECURRINGS if c[f"{prov}_chave"] for k, v in (("modelo", context.MODELS.name(prov, c[f"{prov}_modelo"])), ("mais_novo", c[f"{prov}_novo"]))
           if prov != "openrouter" or k == "modelo"},
        "whatsapp": config.wa_enabled(c), "telegram": c["telegram_on"], "radio": c["radio_on"], "conector_mcp": c["mcp"], "pessoas_da_casa": [p["nome"] for p in home_assistant.ha_people()],
        "aprovar_no_celular": c["aprovar"], "quem_aprova": _names_of(c["aprovar_para"]) or "quem conectou a IA", "listas_em_planilhas": c["planilhas_on"],
        **({"agendas_de_fora": [cloud_calendars.KINDS[k].name for k in context.CALENDARS.enabled()]} if context.CALENDARS.is_available else {}),
        "emails_do_governo": context.EMAILS.choices()["on"],
        "so_na_tela": "O Usar IA, o WhatsApp, o Telegram (e quem conversa por ele), o conector MCP (com o aviso de acesso estranho), o Aprovar no celular, a Conta do Google, a Conta do Outlook, o túnel, os tokens e os números das pessoas mudam só na tela."},
        ensure_ascii=False)


def change_options(a):
    """Correria_mudar_opcoes, pelo salvar_config da tela (o mesmo que confere e põe para andar)."""
    body, mud = {}, []
    for k, c, label_text in (("casa", "casa", "a Casa"), ("sensores", "sensores", "os sensores"), ("tela_cheia", "cheia", "a Tela cheia"),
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
            body[c] = a[k]
            end = {"a": "a", "as": "as", "os": "os"}.get(label_text.split(" ", 1)[0], "o")
            mud.append(f"{label_text} {'ligad' if a[k] else 'desligad'}{end}")
    if "com_visita" in a:
        body["visita"] = a["com_visita"]
        mud.append("com visita: o dinheiro, os remédios e as contas saíram da Tela cheia até a meia-noite" if a["com_visita"] is True else "sem visita: a Tela cheia mostra tudo")
    if "apagar_conversas_dias" in a:
        body["apagar_dias"] = a["apagar_conversas_dias"]
        n = a["apagar_conversas_dias"]
        mud.append("as conversas paradas " + ("nunca saem" if n == 0 else f"saem em {n} {'dia' if n == 1 else 'dias'}"))
    if "nao_avisar_entre" in a:
        src, _, until = ("", "", "") if a["nao_avisar_entre"] == "nunca" else str(a["nao_avisar_entre"]).partition("-")
        body.update(quieto_de=src, quieto_ate=until)
        mud.append(f"os avisos que podem esperar não saem das {src} às {until}" if src else "os avisos saem a qualquer hora")
    if "capricho_da_resposta" in a:
        body["capricho"] = a["capricho_da_resposta"]
        mud.append(f"Capricho da resposta: {answer_care.CARE_NAMES.get(a['capricho_da_resposta'], '?')}")
    for key, value, sentence in house_numbers.changes(COPIES, a):
        body[key] = value
        mud.append(sentence)
    if "numeros" in a:
        asked = a["numeros"] if isinstance(a["numeros"], dict) and a["numeros"] else {"": None}
        mud += [house_numbers.change(NUMBERS, {}, k, v).rstrip(".") for k, v in asked.items()]
        body["numeros"] = asked
    if "recolher_minutos" in a:
        body["recolher"] = a["recolher_minutos"]
        mud.append(f"a Conversa recolhe em {a['recolher_minutos']} min na Tela cheia")
    for k, c, label_text in (("horario_resumo", "resumo_hora", "o Resumo"), ("horario_rondas", "ronda_hora", "o aviso das rondas"), ("despertador_horario", "desp_hora", "o aviso do despertador")):
        if k in a:
            body[c] = a[k]
            mud.append(f"{label_text} às {a[k]}")
    for k, c, label_text in (("resumo_para", "resumo_para", "o Resumo"), ("rondas_para", "ronda_para", "o aviso das rondas"),
                      ("modelo_novo_para", "modelo_para", "o aviso de modelo novo de IA"), ("saiu_para", "saiu_para", "o aviso ao sair de casa"), ("despertador_para", "desp_para", "o aviso do despertador")):
        if k in a:
            body[c] = _people_by_names(a[k], k)
            mud.append(f"{label_text} para {', '.join(_names_of(body[c])) or 'ninguém'}")
    if "despertador_antes" in a:
        body["desp_folga"] = a["despertador_antes"]
        mud.append(f"o despertador, pelo menos {a['despertador_antes']} min antes do compromisso")
    if "saiu_conta" in a:
        body["saiu_conta"] = a["saiu_conta"]
        mud.append("o aviso ao sair de casa conta " + (", ".join(last_one_out.IN_WORDS[t] for t in a["saiu_conta"] if t in last_one_out.KINDS) if isinstance(a["saiu_conta"], list) and a["saiu_conta"] else "nada"))
    if "caixas" in a:
        body["falar_onde"] = _speakers_by_names(a["caixas"])
        mud.append("as caixas que falam: " + (", ".join(_speaker_names(body["falar_onde"])) or "nenhuma"))
    if "caixas_falam" in a:
        body["falar_que"] = a["caixas_falam"]
        mud.append("as caixas falam " + (", ".join(house_speakers.IN_WORDS[t] for t in a["caixas_falam"] if t in house_speakers.KINDS) if isinstance(a["caixas_falam"], list) and a["caixas_falam"] else "nada"))
    if "caixas_silencio" in a:
        src, _, until = ("", "", "") if a["caixas_silencio"] == "nunca" else str(a["caixas_silencio"]).partition("-")
        body.update(falar_de=src, falar_ate=until)
        mud.append(f"as caixas em silêncio das {src} às {until}" if src else "as caixas sem horário de silêncio")
    enable = []  # O mais novo de cada IA, pelo mesmo teste do campo Modelo
    for prov in model_list.RECURRINGS:
        k = f"{prov}_mais_novo"
        if k in a:
            if not isinstance(a[k], bool):
                raise ValueError(f"{k}: true ou false.")
            if a[k] and not config.load_config()[f"{prov}_chave"]:
                raise ValueError(home_ai.missing_key(prov))
            if a[k]:
                enable.append(prov)
            else:
                body[f"{prov}_novo"] = False
            mud.append(f"O mais novo do {central.AI_NAME[prov]} {'ligado' if a[k] else 'desligado'}")
    if not body and not enable:
        raise ValueError("Nada a mudar: mande ao menos uma opção. As de agora estão em correria_opcoes.")
    for prov in enable:  # primeiro o que pode falhar: sem a resposta do modelo, as outras opções não mudam
        providers.hub_model({"provedor": prov, "modelo": providers.THE_NEWEST})
    if body:
        config.save_config(body)
    return "Opções mudadas: " + "; ".join(mud) + "."


def _find_round(ref):
    """A ronda pelo código ou pelo nome (sem «Ronda» e sem o artigo): (id, ronda). ValueError com as que há."""
    ref = str(ref or "").strip()
    if ref in rounds.ROUNDS:
        return ref, rounds.ROUNDS[ref]
    target = incoming._strip_article(fold_keep_spaces(ref).replace("ronda", "", 1).strip())
    for rid, r in rounds.ROUNDS.items():
        if target and target == incoming._strip_article(fold_keep_spaces(r["nome"]).replace("ronda", "", 1).strip()):
            return rid, r
    raise ValueError(f"Não achei a ronda «{ref}». As rondas: " + ", ".join(r["nome"] for r in rounds.ROUNDS.values()) + ".")


def _group_title(e):
    g, t = str(e.get("grupo") or ""), str(e.get("titulo") or "")
    return f"{g} › {t}" if g and fold_keep_spaces(g) != fold_keep_spaces(t) else t


def _stages(l, more=""):
    """Quantas etapas há numa lista: «1 etapa», «5 etapas prontas»."""
    return f"{len(l)} etapa{more}" if len(l) == 1 else f"{len(l)} etapas{more and more + 's'}"


def ready_steps_text(a):
    """Correria_etapas_prontas: o catálogo do Adicionar etapa."""
    _enabled_rounds()
    ids, is_on = {f["id"] for f in context.TOOL_DEF.every_one()}, round_steps.switched_on()
    app, search, rows = fold_keep_spaces(a.get("app") or ""), fold_keep_spaces(a.get("busca") or ""), []
    for c in rounds.catalog():
        is_enabled = all(f in ids for f in (c["precisa"], *c["tambem"])) and is_on(c["so_com"])
        if (not is_enabled and a.get("todas") is not True) or (app and app not in (c["app"], fold_keep_spaces(c["nome_app"]))):
            continue
        if search and search not in fold_keep_spaces(f"{c['titulo']} {c['grupo']} {c['pergunta']}"):
            continue
        rows.append(f"- {c['de']} · {c['nome_app']} · {_group_title(c)}: «{c['pergunta']}»" + ("" if is_enabled else " (o módulo ou a opção dele está desligado)"))
    if not rows:
        return "Nenhuma etapa pronta com isso" + ("" if a.get("todas") else " entre os módulos ligados") + "."
    return "\n".join([f"{_stages(rows, ' pronta')} (o código vai em etapa):", *rows])


def view_round_text(ref):
    """Correria_ver_ronda."""
    _enabled_rounds()
    rid, r = _find_round(ref)
    ids = {f["id"] for f in context.TOOL_DEF.every_one()}
    ed = next(x for x in rounds.to_editor(ids, round_steps.switched_on()) if x["id"] == rid)
    p = config.load_config()["ronda_prazos"].get(rid, 0)
    kind = "criada por você" if ed["minha"] else "pronta, mudada por você" if ed["mudada"] else "pronta"
    rows = [f"{r['nome']} (código {rid}; {kind}; {'por cômodo' if ed['onde'] else 'sem cômodo'}; {f'aviso a cada {p} dias' if p else 'sem aviso'}):"]
    if ed["resumo"]:
        rows.append(f"Objetivo: {ed['resumo']}")
    for i, e in enumerate(ed["etapas"], 1):
        rows.append(f"{i}. {e['id']} · {e['app']} · {_group_title(e)}: «{e['pergunta']}»" + (f" (quando: {e['quando']})" if e.get("quando") else "")
                      + ("" if e["ligada"] else " (o módulo ou a opção dele está desligado: a etapa fica guardada, fora da ronda e da tela)"))
    return "\n".join(rows)


def _stage_of(x, current):
    """Uma etapa do correria_editar_ronda ({etapa, pergunta?, quando?}) no formato do editor da tela."""
    x = {"etapa": x} if isinstance(x, str) else x
    ref = str((x or {}).get("etapa") or "").strip()
    target = fold_keep_spaces(ref)
    e = next((dict(a) for a in current if a["id"] == ref or fold_keep_spaces(a["titulo"]) == target), None)
    if not e:
        cat = rounds.catalog()
        c = next((c for c in cat if c["de"] == ref), None)
        if not c:
            findings = [c for c in cat if fold_keep_spaces(c["titulo"]) == target]
            if len(findings) > 1:
                raise ValueError(f"Mais de uma etapa pronta se chama «{ref}» ({', '.join(c['de'] for c in findings)}): mande o código.")
            c = findings[0] if findings else None
        if not c:
            raise ValueError(f"Não achei a etapa «{ref}». As prontas estão em correria_etapas_prontas; as da ronda, em correria_ver_ronda.")
        e = {"de": c["de"], "titulo": c["titulo"]}
    for k in ("pergunta", "quando"):
        if k in x:
            e[k] = str(x[k] or "")
    return e


def edit_round(a):
    """Correria_editar_ronda, pelo edit_rounds da tela (as mesmas regras: uma pergunta só, o Quando perguntar…)."""
    _enabled_rounds()
    action = a.get("acao")
    if action == "nova":
        before = set(rounds.ROUNDS)
        item_list = list(a.get("etapas") or []) + list(a.get("adicionar") or [])
        round_steps.edit_rounds({"acao": "salvar", "ronda": {"nome": a.get("nome"), "onde": a.get("por_comodo") is True, "resumo": a.get("objetivo") or "",
                                                   "etapas": [_stage_of(x, []) for x in item_list]}})
        new_one = next(iter(set(rounds.ROUNDS) - before), "")
        rid = new_one or _find_round(a.get("nome"))[0]  # o mesmo pedido de novo: o edit_rounds não cria outra igual
        txt = f"{'Ronda criada' if new_one else 'Essa ronda já existe, igual'}: {rounds.ROUNDS[rid]['nome']} ({_stages(rounds.ROUNDS[rid]['etapas'])})."
    else:
        rid, r = _find_round(a.get("ronda"))
        changed = rid in round_steps.read_mine()["rondas"]
        if action == "apagar":
            if rid in rounds.DEFAULT:
                raise ValueError(f"A {r['nome']} vem pronta: não se apaga." + (" Dá para voltar ao original (voltar_ao_original)." if changed else ""))
            round_steps.edit_rounds({"acao": "apagar", "id": rid})
            return f"Ronda apagada: {r['nome']}."
        if action == "voltar_ao_original":
            if rid not in rounds.DEFAULT:
                raise ValueError(f"A {r['nome']} foi criada por você: não tem original.")
            if not changed:
                raise ValueError(f"A {r['nome']} já está como veio.")
            round_steps.edit_rounds({"acao": "restaurar", "id": rid})
            return f"De volta ao original: {rounds.ROUNDS[rid]['nome']}."
        ed = next(x for x in rounds.to_editor() if x["id"] == rid)
        current = ed["etapas"]
        touches = any(k in a for k in ("nome", "objetivo", "por_comodo", "etapas", "adicionar", "tirar", "mudar_etapas"))
        if touches:
            stages = [_stage_of(x, current) for x in a["etapas"]] if "etapas" in a else [dict(e) for e in current]
            for t in a.get("tirar") or []:
                target = fold_keep_spaces(t)
                gone = [e for e in stages if e.get("id") == t] or [e for e in stages if fold_keep_spaces(e.get("titulo")) == target]
                if not gone:
                    raise ValueError(f"A {r['nome']} não tem a etapa «{t}». As dela estão em correria_ver_ronda.")
                if len(gone) > 1:
                    raise ValueError(f"A {r['nome']} tem {len(gone)} etapas «{t}»: mande o código de uma ({', '.join(str(e.get('id')) for e in gone)}).")
                stages = [e for e in stages if e is not gone[0]]
            for x in a.get("mudar_etapas") or []:
                new_item = _stage_of(x, stages)
                if "id" not in new_item:
                    raise ValueError(f"A {r['nome']} não tem a etapa «{x.get('etapa')}» para mudar: para pôr, use adicionar.")
                stages = [new_item if e.get("id") == new_item["id"] else e for e in stages]
            stages += [_stage_of(x, []) for x in a.get("adicionar") or []]
            round_steps.edit_rounds({"acao": "salvar", "ronda": {"id": rid, "nome": a.get("nome") or ed["nome"], "resumo": a["objetivo"] if "objetivo" in a else ed["resumo"],
                                                       "onde": a["por_comodo"] if "por_comodo" in a else ed["onde"], "etapas": stages}})
            txt = f"Ronda mudada: {rounds.ROUNDS[rid]['nome']} ({_stages(rounds.ROUNDS[rid]['etapas'])})."
        elif "avisar_dias" not in a:
            raise ValueError("Nada a mudar: mande nome, objetivo, por_comodo, etapas, adicionar, tirar, mudar_etapas ou avisar_dias.")
        else:
            txt = ""
    if "avisar_dias" in a:
        config.save_config({"ronda_prazo": {"ronda": rid, "dias": a["avisar_dias"]}})
        txt = (txt + " " if txt else "") + (f"Aviso: a cada {a['avisar_dias']} dias." if a["avisar_dias"] else "Sem aviso.")
    return txt
