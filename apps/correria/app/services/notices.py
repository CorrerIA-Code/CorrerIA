"""Os avisos no celular: as rondas atrasadas, o resumo do dia e o recado."""
import http.client
import json
import os
import re
import threading
import time
import urllib.request
from datetime import datetime

from integrations import notify_correria as notices
from integrations import house_assist
from services import data_panel as backups
from ai import ai_correria as ia
from ai import provider_apis
from integrations import whatsapp
from ai import answer, mcp_server, screen_chat
import context
from data import store
from integrations import home_assistant, sensors
from helpers.cut import cut_lines
from services import config, round_steps, state
import settings
from shared.text import fold_keep_spaces


def _overdue_for_screen(behind):
    """atrasados: os nomes (o cômodo ou, sem cômodo, a ronda); atrasados_de: [{ronda, onde}], para a tela saber de qual ronda é."""
    behind = behind or []
    return {"atrasados": [a["onde"] or a.get("nome") or "" for a in behind], "atrasados_de": [{"ronda": a.get("ronda", "casa"), "onde": a["onde"]} for a in behind]}


def notice_text(behind):
    """O texto do aviso (no sino e no celular): uma frase por ronda atrasada. Só a Ronda da casa: a frase de sempre."""
    sentences, seen_items = [], []
    for a in behind:
        if a.get("ronda", "casa") in seen_items:
            continue
        rid = a.get("ronda", "casa")
        seen_items.append(rid)
        group = [b for b in behind if b.get("ronda", "casa") == rid]
        if a["onde"]:
            f = overdue_text([b["onde"] for b in group], a.get("prazo") or config.load_config()["ronda_prazos"].get(rid, 0))
            sentences.append(f if rid == "casa" else f"{a.get('nome') or 'Ronda'}: {f[0].lower()}{f[1:]}")
        else:
            sentences.append(f"{a.get('nome') or 'Ronda'}: " + ("ainda não foi feita." if a.get("dias") is None else f"sem fazer há mais de {a.get('prazo')} dias."))
    return " ".join(sentences)


def _notice_title(behind):
    return "Ronda da casa" if all(a.get("ronda", "casa") == "casa" for a in behind) else "Rondas"


def check_rounds():
    """De hora em hora (e quando uma ronda acaba ou o prazo muda): guarda os atrasados para a tela e avisa no sino do Home
    Assistant (um aviso só, que muda com a lista e some quando não há mais nenhum)."""
    behind = round_steps.all_late(round_steps.available_rounds() if context.TOOL_DEF.has() and config.enabled_rounds() else [])
    before = settings.STATE.get("rondas_atrasadas")
    settings.STATE["rondas_atrasadas"] = behind
    names = [(a["ronda"], a["onde"]) for a in behind]
    if not settings.TOKEN or names == [(a.get("ronda", "casa"), a["onde"]) for a in before or []]:
        return behind
    if names:
        mcp_server._try(home_assistant.ha_post, "/services/persistent_notification/create",
                {"notification_id": "correria_ronda", "title": "CorrerIA · " + _notice_title(behind), "message": notice_text(behind)})
    elif before:
        mcp_server._try(home_assistant.ha_post, "/services/persistent_notification/dismiss", {"notification_id": "correria_ronda"})
    return behind


_phones_cache = {"t": 0, "v": None}


def people_with_phone(force=False):
    """As pessoas da casa com os celulares de cada uma (notify.mobile_app_*), guardadas por 60 s. Fora do Home Assistant, []."""
    if not settings.TOKEN:
        return []
    if not force and _phones_cache["v"] is not None and time.time() - _phones_cache["t"] < 60:
        return _phones_cache["v"]
    states, at = home_assistant.STATES.read(0 if force else 60)
    v = notices.people_list(states, home_assistant.ha_get("/services"), lambda m: home_assistant.ha_text("/template", {"template": m}))
    _phones_cache.update(t=at, v=v)
    return v


def send_notice(targets, title, message, tag, group="correria-rondas", channel="Rondas", open_="", screen="", buttons=()):
    """Manda para estes celulares; devolve quantos o Home Assistant aceitou. O toque abre o app (/app/<slug>) ou, com abrir, uma tela dele
    (como /rondas); tela: uma tela do Home Assistant; botoes: os do BOTOES.novos."""
    n, url = 0, state.shortcut()
    for target in targets:
        try:
            body = notices.body(title, message, tag, screen or url and url + open_, group=group, channel=channel)
            if buttons:
                body["data"]["actions"] = list(buttons)
            home_assistant.ha_post(f"/services/notify/{target}", body)
            n += 1
            settings.log(f"Aviso ({channel}) para {target}")
        except Exception as e:  # noqa: BLE001
            settings.log(f"Aviso ({channel}) para {target}:", e)
    return n


# O Resumo do dia e o da semana. No horário escolhido, a IA lê os apps só com as ferramentas de leitura (uma mudança proposta joga o resumo
# fora), e o texto vai para os celulares de quem recebe e, inteiro, para a Conversa de cada um. Pelo WhatsApp não vai: a regra das 24 horas
# da Meta. É um resumo para a casa toda: uma chamada à IA por dia, e mais uma aos domingos.
PHONE_LETTERS = 1500  # um aviso no celular leva uns 4 mil bytes, com os acentos e o endereço
SUMMARIES_FILE = os.path.join(settings.DATA_DIR, "resumos.json")
_READ_ONLY = ("Só leia: não proponha mudança nenhuma e não faça pergunta. Pule o assunto sem nada e o módulo que não respondeu, sem dizer que pulou. "
           "Sem saudação. Uma linha curta por assunto, começando pelo que pede uma ação.")
SUMMARY_REQUESTS = {
    "dia": ("Monte o resumo de hoje da casa, com as ferramentas que houver: os compromissos e os remédios de hoje, as tarefas que vencem hoje ou estão "
            "atrasadas, as contas que vencem hoje ou nos próximos 3 dias, a previsão do tempo de hoje, os consumíveis que acabam nos próximos 7 dias e "
            "os gastos fora do padrão do mês. " + _READ_ONLY + " Até 8 linhas. Sem nada em nenhum assunto, responda só «Dia livre: nada para hoje.»"),
    "semana": ("Monte o resumo da semana da casa, com as ferramentas que houver: os gastos do mês contra o mês anterior e o que está fora do padrão, as "
               "contas dos próximos 7 dias, as tarefas atrasadas e as paradas há mais de 30 dias, os compromissos dos próximos 7 dias, o placar das "
               "rotinas, os consumíveis que acabam nos próximos 7 dias e a energia de ontem contra o dia anterior. " + _READ_ONLY
               + " Até 10 linhas. Sem nada em nenhum assunto, responda só «Semana tranquila: nada pendente.»")}
APPS_SUMMARY = {"cronologia", "resolvia", "gerencia", "inventario", "casa"}  # Os apps dos assuntos do resumo (tool_scope.py)
TITLE_MODEL = "✨ Modelo novo de IA"
TITLE_LEAVING = "⏳ Um modelo de IA vai sair do ar"


def _my_phone(user_id):
    """Quem está na tela, para o Testar no meu celular; ValueError sem a pessoa ou sem o celular."""
    me = next((p for p in people_with_phone(True) if user_id and p["usuario"] == user_id), None)
    if not me:
        raise ValueError("Você não é uma pessoa da casa no Home Assistant.")
    if not me["celulares"]:
        raise ValueError("Nenhum celular seu recebe os avisos.")
    return me


SUMMARY_TITLES = {"dia": "☀️ Resumo do dia", "semana": "🗓️ Resumo da semana"}
# O aviso do dia que falhou na hora (a IA ou o Home Assistant fora do ar) vai de novo a cada 10 minutos, por até 2 horas
AGAIN_EVERY, AGAIN_UNTIL = 600, 7200


def attempt(before, now):
    """A tentativa de hoje do aviso do dia: {dia, desde, em} e o que mais antes (a última que falhou) guardou; None enquanto
    não passam os 10 minutos dela."""
    today, t = now.strftime("%Y-%m-%d"), now.timestamp()
    if not isinstance(before, dict) or before.get("dia") != today:
        return {"dia": today, "desde": t, "em": t}
    return dict(before, em=t) if t - before["em"] >= AGAIN_EVERY else None


def generate_summary(kind):
    """O texto do resumo, pela IA com as ferramentas; None sem app com ferramentas ou sem a resposta da IA, e "" com uma
    resposta que não serve (propôs uma mudança)."""
    if not context.TOOL_DEF.has():
        return None
    settings.CHANNEL.kind = "resumo"
    try:
        info = {}
        engine = answer.conversation_engine("resumo")  # Com o Claude ou o Gemini direto, o Resumo também vai por ele
        r = context.AGENT.answer([{"papel": "eu", "texto": SUMMARY_REQUESTS[kind]}], {"id": "", "nome": "a casa"}, "correria", "CorrerIA",
                             focus=APPS_SUMMARY, info=info, **({"engine": engine} if engine else {}))
        answer.note_request(info)
    except (ia.AiError, provider_apis.ProviderError) as e:
        settings.log(f"Resumo ({kind}): a IA não respondeu:", e.technical)
        return None
    text = whatsapp.to_whatsapp(str(r.get("resposta") or "")).strip()
    if r.get("pendente") or not text or text in ia.FAILED_MSG:
        settings.log(f"Resumo ({kind}): a resposta da IA não serve (propôs uma mudança ou veio vazia).")
        return "" if r.get("pendente") else None
    return text


def deliver_summary(kind, text, folks, were=None):
    """O resumo na Conversa de cada pessoa e nos celulares dela; quantos avisos saíram. foram: quem já recebeu numa tentativa anterior (a
    pessoa, na Conversa, e cada celular); quem recebe agora entra nela."""
    were, n = [] if were is None else were, 0
    for p in folks:
        if p.get("usuario") and f"{kind} {p['id']}" not in were:
            were.append(f"{kind} {p['id']}")
            try:
                screen_chat._append_screen(p["usuario"], screen_chat._OPEN_ONE, [{"papel": "ia", "texto": f"*{SUMMARY_TITLES[kind].split(' ', 1)[1]}*\n{text}", "em": settings.now_iso(),
                                                           "app": "CorrerIA", "app_id": "_ia", "resumo": kind}])
            except backups.DataError as e:  # as conversas não abrem: o celular recebe assim mesmo
                settings.log("Resumo:", e)
        for cel in p["celulares"]:
            if f"{kind} {cel}" not in were and send_notice([cel], SUMMARY_TITLES[kind], cut_lines(text.replace("*", ""), PHONE_LETTERS, "O resto está na Conversa."), "correria-resumo-" + kind, group="correria-resumo", channel="Resumo"):
                were.append(f"{kind} {cel}")
                n += 1
    return n


def notify_summary(now=None):
    """Uma vez por dia, a partir do horário escolhido: o Resumo do dia e, aos domingos, o da semana. Devolve quantos avisos saíram (None:
    desligado, não era a hora ou já foi hoje). O dia só fica feito depois de mandar; na falha, tenta de novo com o texto que a IA já
    escreveu e só para quem não recebeu."""
    c = config.load_config()
    now = now or datetime.now()
    today = now.strftime("%Y-%m-%d")
    kinds = (["dia"] if c["resumo"] else []) + (["semana"] if c["resumo_semana"] and now.weekday() == 6 else [])
    if not settings.TOKEN or not c["ia_on"] or not kinds or not c["resumo_para"] or now.strftime("%H:%M") < c["resumo_hora"] or settings.STATE.get("resumo_dia") == today:
        return None
    d = store.read_json(SUMMARIES_FILE)
    if d.get("dia") == today:  # o app reiniciou depois de mandar
        settings.STATE["resumo_dia"] = today
        return None
    t = attempt(d.get("tentando"), now)
    if not t:
        return None
    texts, were = t.setdefault("textos", {}), t.setdefault("foram", [])
    store.write_file(SUMMARIES_FILE, json.dumps({**d, "tentando": t}))  # antes de chamar a IA: um erro no meio espera os 10 minutos
    n, missing, new_item = 0, False, False
    try:
        folks = [p for p in people_with_phone(True) if p["id"] in c["resumo_para"]]
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Resumo: não consegui ver os celulares das pessoas:", e)
        folks, missing = [], True
    for kind in kinds if folks else []:
        try:
            if texts.get(kind) is None:
                texts[kind] = generate_summary(kind)
                if kind == "dia" and texts[kind]:  # O sensor do Resumo do dia (a hora e o texto)
                    d.update(em=datetime.now().astimezone().isoformat(timespec="seconds"), texto=texts[kind])
                    new_item = True
            if texts[kind]:
                n += deliver_summary(kind, texts[kind], folks, were)
        except Exception as e:  # noqa: BLE001 - o que ninguém previu também é uma falha: as 2 horas valem, e não o dia inteiro
            settings.log(f"Resumo ({kind}): não deu certo:", repr(e))
            missing = True
        missing = missing or texts.get(kind) is None or bool(texts[kind]) and any(f"{kind} {cel}" not in were for p in folks for cel in p["celulares"])
    if missing and t["em"] - t["desde"] < AGAIN_UNTIL:
        d["tentando"] = t
    else:
        settings.STATE["resumo_dia"] = d["dia"] = today
        d.pop("tentando", None)
    store.write_file(SUMMARIES_FILE, json.dumps(d))
    if new_item:
        threading.Thread(target=sensors.publish_app_sensors, daemon=True).start()
    return n


def testar_resumo(user_id):
    """O Testar no meu celular: o resumo de hoje, montado agora, só para quem está na tela."""
    me = _my_phone(user_id)
    text = generate_summary("dia")
    if not text:
        raise ValueError("A IA não montou o resumo agora. Confira se há um módulo ligado e a IA do Home Assistant, e tente de novo.")
    if not deliver_summary("dia", text, [me]):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(me["celulares"]), "texto": text}


ALL_RE = re.compile(r"^(todos|todas|todo mundo|a casa toda|a casa|geral)$")


def send_message_note(to, message, person=None):
    """A casa_avisar: um recado para os celulares de uma pessoa da casa (ou de todos, menos de quem manda). casa.ErroCasa diz o que não vale
    (a pessoa que não existe, sem celular)."""
    try:
        folks = people_with_phone()
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        raise house_assist.HomeError("Não consegui ver as pessoas da casa no Home Assistant.") from e
    src = str((person or {}).get("nome") or "").strip()
    target = fold_keep_spaces(to).strip()
    if ALL_RE.match(target):
        who = [p for p in folks if p["celulares"] and p["id"] != (person or {}).get("id")]
        if not who:
            raise house_assist.HomeError("Nenhuma outra pessoa da casa tem celular para receber avisos.")
    else:
        who = [p for p in folks if fold_keep_spaces(p["nome"]).strip() == target] or [p for p in folks if fold_keep_spaces(p["nome"]).split()[:1] == [target]]
        if len(who) > 1:
            raise house_assist.HomeError(f"Há mais de uma pessoa com esse nome: {', '.join(p['nome'] for p in who)}. Diga qual.")
        if not who:
            raise house_assist.HomeError(f"{to} não é uma pessoa da casa. As pessoas: {', '.join(p['nome'] for p in folks) or 'nenhuma'}.")
        if not who[0]["celulares"]:
            raise house_assist.HomeError(f"{who[0]['nome']} não tem celular para receber avisos.")
        who = who[:1]
    were = []
    for p in who:
        n = 0
        for target_ in p["celulares"]:
            try:
                home_assistant.ha_post(f"/services/notify/{target_}", notices.body("💬 Recado" + (f" de {src}" if src else ""), message, f"correria-recado-{int(time.time())}", state.shortcut(),
                                                                 group="correria-recados", channel="Recados"))
                n += 1
            except Exception as e:  # noqa: BLE001
                settings.log(f"Recado para {target_}:", e)
        if n:
            were.append(p["nome"])
    if not were:
        raise house_assist.HomeError("O Home Assistant não aceitou o recado.")
    settings.log(f"Recado{' de ' + src if src else ''} para {', '.join(were)}")
    return f"Recado enviado para {' e '.join(were)}: «{message}»."


def overdue_text(names, days):
    return ((f"{names[0]} está" if len(names) == 1 else f"{len(names)} cômodos estão") + f" sem ronda há mais de {days} dias"
            + ("." if len(names) == 1 else ": " + ", ".join(names[:8]) + ("…" if len(names) > 8 else ".")))


def notify_rounds(now=None):
    """Uma vez por dia, a partir do horário escolhido: se há cômodo atrasado, avisa os celulares de quem recebe. Devolve quantos avisos saíram (None:
    não era a hora, ou já foi hoje). Nenhum saiu (o Home Assistant fora do ar)? Tenta de novo, como o Resumo."""
    c = config.load_config()
    now = now or datetime.now()
    today = now.strftime("%Y-%m-%d")
    if not settings.TOKEN or not config.enabled_rounds(c) or not any(c["ronda_prazos"].values()) or not c["ronda_aviso"] or not c["ronda_para"] or now.strftime("%H:%M") < c["ronda_hora"] or settings.STATE.get("ronda_avisado") == today:
        return None
    if store.read_json(settings.ROUNDS_FILE).get("avisado") == today:  # o app reiniciou depois de avisar
        settings.STATE["ronda_avisado"] = today
        return None
    t = attempt(settings.STATE.get("ronda_tentando"), now)
    if not t:
        return None
    settings.STATE["ronda_tentando"] = t
    behind = check_rounds()
    # Sem ninguém atrasado e com um módulo ligado que ainda não respondeu (a casa acabou de ligar), não dá para dizer que está tudo em dia
    n, failed = 0, not behind and bool(not context.TOOL_DEF.has() or round_steps.apps_without_answer())
    if behind:
        try:
            targets = [cel for p in people_with_phone(True) if p["id"] in c["ronda_para"] for cel in p["celulares"]]
            n = send_notice(list(dict.fromkeys(targets)), "🧭 " + _notice_title(behind), notice_text(behind), "correria-ronda")
            failed = not n  # também sem celular nenhum: o Home Assistant que acabou de ligar ainda não os conhece
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            settings.log("Aviso das rondas: não consegui ver os celulares das pessoas:", e)
            failed = True
    if failed and t["em"] - t["desde"] < AGAIN_UNTIL:
        return 0
    settings.STATE.update(ronda_avisado=today, ronda_tentando=None)
    with round_steps.ROUNDS_LOCK:
        d = store.read_json(settings.ROUNDS_FILE)
        store.write_file(settings.ROUNDS_FILE, {"historico": d.get("historico") if isinstance(d.get("historico"), list) else [], "avisado": today})
    return n


def testar_aviso_ronda(user_id):
    """O Testar no meu celular: um aviso de exemplo para os celulares de quem está na tela."""
    me = _my_phone(user_id)
    if not send_notice(me["celulares"], "🧭 Ronda da casa", "Teste: é assim que chega o aviso de cômodo sem ronda.", "correria-ronda-teste"):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(me["celulares"])}


def testar_aviso_modelo(user_id):
    """O mesmo, do aviso de modelo novo."""
    me = _my_phone(user_id)
    if not send_notice(me["celulares"], TITLE_MODEL, "Teste: é assim que chega o aviso de modelo novo.", "correria-modelo-teste", group="correria-modelo", channel="Modelos de IA", open_="/modelos"):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(me["celulares"])}
