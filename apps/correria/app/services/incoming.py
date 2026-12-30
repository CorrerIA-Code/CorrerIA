"""O que chega pelo WhatsApp e pelo Telegram: a mensagem, a foto e a ronda. O endereço de quem escreveu (de) diz o canal; o telegram_inbox.py entrega a
mensagem do Telegram no formato da Meta, e daqui em diante o caminho é um só."""
import base64
import contextlib
from shared import access_control
from shared import speech_text
import os
import re
import threading
import time

from helpers import messengers
from integrations import apps
from integrations import house_assist
from services import scam_signs
from ai import ai_correria as ia
from services import rounds
from integrations import whatsapp
from ai import answer, app_tools, mcp_server
import context
from integrations import home_assistant, whatsapp_account
from services import config, home_alerts, messages, round_steps, scam_check
import settings


def submit(wa, to, person, text, app=None, buttons=None):
    channel, name = messages.channel_of(to)
    try:
        if buttons:
            try:  # O Sim e o Não em botões; se o serviço recusar, vai o texto (escrever sim também vale)
                wa.send_buttons(to, text, buttons)
            except messengers.MessengerError as e:
                settings.log(f"{name} (botões):", e.technical)
                wa.send_text(to, text)
        else:
            wa.send_text(to, text)
        messages.record("enviada", person["nome"], whatsapp.to_whatsapp(text), app["nome"] if app else "", channel=channel)
    except messengers.MessengerError as e:
        messages.record("erro", name, str(e), channel=channel)
        settings.log(f"{name}:", e.technical)


@contextlib.contextmanager
def only_open_modules(address, person):
    """No Telegram, a pessoa só alcança os módulos que o login dela abre, como na tela. O WhatsApp não passa por essa escolha (o manual, Quem abre este módulo)."""
    if messengers.is_telegram(address):
        login = next((p["usuario"] for p in home_assistant.ha_people() if p["id"] == person["id"]), "")
        apps.without_opening(k for k, _, _ in apps.FAMILY if not access_control.opens(settings.SHARE_DIR, k, login))
    try:
        yield
    finally:
        apps.without_opening(())


def handle(m, profile_name, c):
    """Uma mensagem recebida: confere quem mandou, marca como lida, pergunta ao app e responde."""
    if messages.already_seen(m["id"]):
        return None
    src = str(m["from"])
    text = whatsapp.message_text(m)
    person = home_assistant.person_of_number(src, c)
    if not person:
        messages.record("bloqueada", profile_name or messages.mask(src), text if text is not None else f"[{m.get('type')}]")
        settings.log("WhatsApp: mensagem de um número sem cadastro (", messages.mask(src), ")")
        return None
    if not config.wa_enabled(c):  # O WhatsApp desligado no CorrerIA: nada é respondido nem guardado
        return None
    if not c["ligado"]:
        messages.record("recebida", person["nome"], (text or f"[{m.get('type')}]") + " (respostas pausadas)")
        return None
    wa = whatsapp_account.account(c)
    with settings.number_locks[messages.sender_key(src)]:
        try:
            wa.read(m["id"])
        except whatsapp.WhatsAppError:
            pass  # sem os tracinhos azuis: a resposta vai do mesmo jeito
        return answer_message(wa, m, src, person, c)


def answer_message(wa, m, src, person, c):
    """A mensagem de quem pode conversar, no formato da Meta, na vez da pessoa: o texto, o botão, o áudio, a foto ou o PDF. wa: o WhatsApp ou o bot do Telegram."""
    with only_open_modules(src, person):
        channel, name = messages.channel_of(src)
        text, kind = whatsapp.message_text(m), m.get("type")
        if not c["ia_on"]:  # Sem a IA, nem o áudio vai para a fala para texto, nem a foto e o PDF para a IA de um app
            messages.record("recebida", person["nome"], text if text is not None else f"[{kind}]", channel=channel)
            submit(wa, src, person, config.AI_DISABLED, {"app": "_ia", "nome": "CorrerIA"})
            return None
        if kind in ("image", "document"):
            return handle_attachment(wa, m, src, person)
        if kind == "audio":
            try:
                raw, _ = wa.download((m.get("audio") or {}).get("id"))
                text = context.SPEECH.text(raw, "ogg", config.load_config()["fala"])
            except (messengers.MessengerError, speech_text.SpeechError) as e:
                messages.record("recebida", person["nome"], "[áudio]", channel=channel)
                if isinstance(e, messengers.MessengerError):  # O serviço não deu o áudio: o motivo fica no registro
                    settings.log(f"{name} (áudio):", e.technical)
                if isinstance(e, messengers.MessengerError) or e.once_more:
                    submit(wa, src, person, "Não consegui ouvir o áudio. Mande de novo ou escreva a pergunta, por favor.")
                    return None
                submit(wa, src, person, f"Não consegui ouvir o áudio: {str(e).rstrip('.')}. Escreva a pergunta, por favor.")
                return None
            messages.record("recebida", person["nome"], f"[áudio] {text}", channel=channel)
            return answer_text(wa, src, person, text, already_recorded=True)
        if text is None:
            messages.record("recebida", person["nome"], f"[{app_tools.LABEL.get(kind, kind)}]", channel=channel)
            submit(wa, src, person, app_tools.TEXT_ONLY)
            return None
        return answer_text(wa, src, person, text, change_info=whatsapp.button_change(m), forwarded=whatsapp.forwarded(m))


def answer_text(wa, src, person, text, already_recorded=False, change_info="", photos=(), forwarded=False):
    """Uma pergunta em texto (ou o que a pessoa disse no áudio): vai para o app do assunto e a resposta volta. mudanca: o código da mudança do botão
    tocado. fotos: as que vieram com ela; encaminhada: a pessoa encaminhou de outra conversa."""
    text = text.strip()[:2000]
    if not text:
        return None
    if not already_recorded:
        messages.record("recebida", person["nome"], text, channel=messages.channel_of(src)[0])
    if not config.load_config()["ia_on"]:  # Sem a IA, não há quem responda
        submit(wa, src, person, config.AI_DISABLED, {"app": "_ia", "nome": "CorrerIA"})
        return
    k = messages.conversation_key(src)
    if change_info and (waiting := answer.pending_id(k)) != change_info:  # O Sim é da mudança que está em cima dele
        submit(wa, src, person, answer.SWAPPED if waiting else answer.NO_WAIT, {"app": "_ia", "nome": "CorrerIA"})
        return
    says = None if change_info else scam_check.is_scam(k, text, photos, before=next((str(m.get("texto") or "") for m in reversed(messages.history_log(src)) if m.get("papel") == "eu"), ""), forwarded=forwarded)
    answer.STEPS.pop(k, None)
    if says is not None:  # O texto de fora não fica na conversa que a IA lê
        answer.store_pending(k, None)
        my_app = {"app": "_ia", "nome": "CorrerIA"}
        messages.store_conversation(src, text if says in (scam_signs.ASKS, scam_signs.ALREADY_SAID) else scam_signs.IN_STORY, scam_signs.strip_excerpts(says), my_app)
        submit(wa, src, person, says, my_app)
        return
    rw = whatsapp_round(src, person, text)  # «ronda», «próxima», «voltar» e «sair»
    if rw:
        messages.store_conversation(src, text, rw[0], {"app": "_ia", "nome": "CorrerIA"})
        submit(wa, src, person, rw[0], {"app": "_ia", "nome": "CorrerIA"}, buttons=rw[1])
        return
    confirm = []
    response, app = answer.answer_question(text, person, src, confirm, change_info)
    if app:
        messages.store_conversation(src, text, response, app, did_use=getattr(settings.CHANNEL, "did_use", None))
    in_round = k in round_steps.ACTIVE_ROUNDS
    submit(wa, src, person, response, app, buttons=answer.yes_no() if confirm else ROUND_BUTTONS if in_round else None)
    return None


# As rondas pelo WhatsApp e pelo Telegram. «ronda» mostra as rondas; «ronda da noite» (ou «ronda da casa sala») começa; cada etapa chega com os botões
# Próxima e Sair; «voltar» volta uma. O que a pessoa responde no meio vai para a IA com o contexto da etapa. Nada é mandado sem a pessoa
# escrever (a regra das 24 horas da Meta): cada etapa é a resposta a uma mensagem dela.
WA_ROUND_RE = re.compile(r"^(?:quero |vamos |bora )?(?:fazer |faz |comecar |comeca |iniciar |inicia )?(?:a |as |uma )?rondas?\b[\s:,-]*(.*)$")
NEXT_RE = re.compile(r"^(proxima|proximo|seguir|segue|pular|pula|continuar|continua|avancar|avanca)$")
BACK_RE = re.compile(r"^(voltar|volta|anterior)$")
LEAVE_ROUND_RE = re.compile(r"^(sair|sai|parar|para|encerrar|chega)( d?a ronda)?$")
ROUND_BUTTONS = (("proxima", "Próxima"), ("sair", "Sair da ronda"))
WA_ROUNDS = {}  # "wa:<número>" -> a escolha que espera a resposta: {"rondas": [ids]} ou {"ronda": id}
WA_ROUND_HOURS = 2  # uma ronda parada há mais que isso acaba sozinha
_ARTICLE_RE = re.compile(r"^(da|do|de|das|dos|na|no|em|a|o)\s+")


def _strip_article(t):
    return _ARTICLE_RE.sub("", t.strip())


def _round_by_name(devs_list, rest):
    """(a ronda, o que sobrou do texto) pelo nome sem «Ronda» e sem o artigo («da noite», «noite», «de compras»); (None, resto) sem achar."""
    target = _strip_article(rest)
    for d in sorted(devs_list, key=lambda x: -len(x["nome"])):
        key = _strip_article(house_assist.fold(d["nome"]).replace("ronda", "", 1))
        if key and (target == key or target.startswith(key + " ")):
            return d, target[len(key):].strip()
    return None, rest


def _numbered_list(title, names, end):
    return "\n".join([title] + [f"{i}. {n}" for i, n in enumerate(names, 1)] + [end])


def whatsapp_round(src, person, text):
    """Uma mensagem que é das rondas: (a resposta, os botões) ou None (não é: segue para a IA)."""
    k = messages.conversation_key(src)
    if not config.enabled_rounds():  # As rondas desligadas: tudo segue para a IA
        round_steps.leave_round(k)
        WA_ROUNDS.pop(k, None)
        return None
    t = re.sub(r"\s+", " ", house_assist.fold(text)).strip().rstrip(".!?").strip()
    r = round_steps.ACTIVE_ROUNDS.get(k)
    if r and time.time() - r.get("em", 0) > WA_ROUND_HOURS * 3600:
        round_steps.leave_round(k)
        r = None
    esc = WA_ROUNDS.pop(k, None)
    if r:
        name = rounds.ROUNDS.get(r["id"], {}).get("nome", "Ronda")
        if LEAVE_ROUND_RE.match(t):
            round_steps.leave_round(k)
            return f"Saí da {name}.", None
        if NEXT_RE.match(t):
            if r["i"] + 1 >= len(r["etapas"]):
                round_steps.leave_round(k)
                round_steps.note_round(r["id"], r["onde"], person, len(r["etapas"]))
                threading.Thread(target=lambda: mcp_server._try(home_alerts.round_ended, r["id"], r["onde"], person), daemon=True).start()
                return f"{name}{' · ' + r['onde'] if r['onde'] else ''} concluída.", None
            r["i"] += 1
            return _wa_round_stage(k, src, r, person)
        if BACK_RE.match(t):
            r["i"] = max(0, r["i"] - 1)
            return _wa_round_stage(k, src, r, person)
    m = WA_ROUND_RE.match(t)
    if not m and not esc:
        return None
    devs_list = round_steps.available_rounds(person) if context.TOOL_DEF.has() else []
    if not devs_list:
        return (f"Nenhuma ronda disponível. {app_tools.ENABLE_APPS}", None) if m else None
    d, rest, of_room = None, "", False
    if m:
        rest = m.group(1).strip()
        if not rest:
            WA_ROUNDS[k] = {"rondas": [x["id"] for x in devs_list]}
            return _numbered_list("Qual ronda?", [x["nome"] for x in devs_list], "Responda com o número ou o nome."), None
        d, rest = _round_by_name(devs_list, rest)
        if not d:
            WA_ROUNDS[k] = {"rondas": [x["id"] for x in devs_list]}
            return _numbered_list("Não achei essa ronda. As que há:", [x["nome"] for x in devs_list], "Responda com o número ou o nome."), None
    elif "rondas" in esc:  # a resposta ao «Qual ronda?»
        ids = [i for i in esc["rondas"] if any(x["id"] == i for x in devs_list)]
        if t.isdigit():
            d = next((x for x in devs_list if 1 <= int(t) <= len(ids) and x["id"] == ids[int(t) - 1]), None)
        else:
            d, rest = _round_by_name(devs_list, t)
        if not d:
            return None
    else:  # a resposta ao «Qual cômodo?»
        d = next((x for x in devs_list if x["id"] == esc["ronda"]), None)
        if not d:
            return None
        rest, of_room = t, True
    where = ""
    if not d["sem_onde"]:
        target = _strip_article(rest)
        if target.isdigit() and 1 <= int(target) <= len(d["onde"]):
            where = d["onde"][int(target) - 1]
        elif target:
            where = (next((c for c in d["onde"] if house_assist.fold(c) == target), None) or next((c for c in d["onde"] if house_assist.fold(c).startswith(target)), None)
                    or (target.title()[:60] if d["livre"] else ""))
        if not where:
            if of_room and target:  # não é um cômodo: a mensagem é outra coisa
                return None
            WA_ROUNDS[k] = {"ronda": d["id"]}
            return (f"{d['nome']}: qual cômodo? Escreva o nome." if d["livre"]
                    else _numbered_list(f"{d['nome']}: qual cômodo?", d["onde"], "Responda com o número ou o nome.")), None
    stages = [e["id"] for e in d["etapas"] if rounds.valid_at(rounds.stage_of(d["id"], e["id"]), where)]
    if not stages:
        return "Nenhuma pergunta desta ronda vale neste cômodo.", None
    r = round_steps.ACTIVE_ROUNDS[k] = {"id": d["id"], "onde": where, "i": 0, "etapas": stages, "opcoes": d["opcoes"]}
    return _wa_round_stage(k, src, r, person)


def _wa_round_stage(k, src, r, person):
    r["em"] = time.time()
    answer.store_pending(k, None)  # mudou de etapa: o que esperava o sim da anterior não vale mais
    label_text, text, _names, confirm, _link = round_steps._round_stage(r, k, messages.history_log(src), person, *messages.channel_of(src))
    round_steps.store_round(k)
    return f"*{label_text}*\n{whatsapp.to_whatsapp(text)}", answer.yes_no() if confirm else ROUND_BUTTONS


# O álbum do WhatsApp e o do Telegram chegam como uma mensagem por foto (a legenda só na primeira). As fotos que chegam em seguida, até ALBUM_SEC segundos uma da
# outra, ficam juntas e a IA responde uma vez só, com todas à mão.
ALBUM = {}
ALBUM_SEC = float(os.environ.get("CORRERIA_ALBUM_SEG", "4"))
ALBUM_LOCK = threading.Lock()


def album_merge(wa, src, person, photo, caption):
    k = messages.conversation_key(src)
    with ALBUM_LOCK:
        a = ALBUM.get(k)
        if a and a.get("timer"):
            a["timer"].cancel()
        if not a:
            a = ALBUM[k] = {"fotos": [], "legendas": []}
        a["fotos"].append(photo)
        if caption:
            a["legendas"].append(caption)
        a.update(wa=wa, pessoa=person)
        if ALBUM_SEC > 0:
            a["timer"] = threading.Timer(ALBUM_SEC, album_close, (k, src))
            a["timer"].daemon = True
            a["timer"].start()
            return None
    return album_close(k, src)


def album_close(k, src):
    # na vez da pessoa, como o tratar: o álbum que fecha enquanto o «sim» de outra mensagem é tratado não pode guardar o pendente dele por
    # cima
    with settings.number_locks[messages.sender_key(src)]:
        with ALBUM_LOCK:
            a = ALBUM.pop(k, None)
        if not a:
            return None
        answer.store_photo(k, a["fotos"])
        n = min(len(a["fotos"]), answer.MAX_PHOTO_COUNT)
        text = "\n".join(a["legendas"])[:2000] or ("Mandei uma foto." if n == 1 else f"Mandei {n} fotos.")
        channel, name = messages.channel_of(src)
        try:
            with a["wa"].typing(src), only_open_modules(src, a["pessoa"]):
                return answer_text(a["wa"], src, a["pessoa"], text, already_recorded=True, photos=a["fotos"])
        except Exception as e:  # noqa: BLE001  (fora da linha do webhook: o erro vai para o registro)
            settings.log(f"{name}: erro ao responder às fotos:", e)
            messages.record("erro", "CorrerIA", str(e), channel=channel)
            return None


def handle_attachment(wa, m, src, person):
    """Uma foto ou um documento (PDF): vai para o app do assunto que lê esse tipo (pela legenda, pela última conversa
    ou o primeiro), junto com a legenda; o app lê com a IA e responde."""
    kind = m.get("type")
    info = m.get(kind) or {}
    caption = str(info.get("caption") or "").strip()[:2000]
    mime = str(info.get("mime_type") or "").split(";")[0].strip().lower()
    name = str(info.get("filename") or "")[:120]
    label_text = app_tools.LABEL.get(kind, kind)
    k, (channel, canal_nome) = messages.conversation_key(src), messages.channel_of(src)
    messages.record("recebida", person["nome"], f"[{label_text}] {caption}".strip(), channel=channel)
    in_album = k in ALBUM  # A foto seguinte do mesmo álbum vai junto com a primeira
    # O print do «é golpe?» vai pelo mesmo caminho; o arquivo sem essa pergunta segue para o app das notas e contas
    print_ = mime in ia.READING["anexo"] and (time.time() - scam_check.SCAM_ASKS.get(k, 0) < scam_check.SCAM_SEC or bool(scam_signs.separate(caption)[0]))
    if in_album or print_ or answer.photo_for_tool(caption, mime, messages.last_app(src)):
        # Uma foto para guardar (numa tarefa): fica à mão e a IA com as ferramentas decide onde
        try:
            raw, goal_kind = wa.download(info.get("id"))
        except messengers.MessengerError as e:
            messages.record("erro", canal_nome, str(e), channel=channel)
            settings.log(f"{canal_nome} (arquivo):", e.technical)
            submit(wa, src, person, f"Não consegui pegar o arquivo. {e}")
            return None
        photo = {"tipo": goal_kind or mime, "nome": name or "foto", "b64": f"data:{goal_kind or mime};base64," + base64.b64encode(raw).decode()}
        return album_merge(wa, src, person, photo, caption)
    app = context.APPS.choose(caption, messages.last_app(src), kind=mime)
    if not app:
        submit(wa, src, person, app_tools.CANNOT_READ if context.APPS.item_list() else app_tools.NO_APP)
        return None
    answer.store_pending(k, None)  # uma foto no meio desfaz a mudança que esperava o sim
    try:
        raw, goal_kind = wa.download(info.get("id"))
    except messengers.MessengerError as e:
        messages.record("erro", canal_nome, str(e), channel=channel)
        settings.log(f"{canal_nome} (arquivo):", e.technical)
        submit(wa, src, person, f"Não consegui pegar o arquivo. {e}")
        return None
    attachment = {"tipo": goal_kind or mime, "nome": name, "b64": f"data:{goal_kind or mime};base64," + base64.b64encode(raw).decode()}
    scam_check.is_scam(k, "", [attachment])  # só guarda, para o «é golpe?» que vier logo depois
    try:
        response = context.APPS.ask(app, caption, messages.history_log(src), person, timeout=300, attachment=attachment)
    except apps.AppError as e:
        messages.record("erro", app["nome"], str(e), channel=channel)
        response = f"Não consegui falar com o {app['nome']} agora. Tente de novo daqui a pouco."
    messages.store_conversation(src, f"[{label_text}] {caption}".strip(), response, app)
    submit(wa, src, person, response, app)
    return None


def receive(body):
    """O que a Meta mandou no webhook (já com a assinatura conferida)."""
    c = config.load_config()
    for number_id, m, name in whatsapp.messages(body):
        if c["numero_id"] and number_id and number_id != c["numero_id"]:
            continue  # de outro número da mesma conta da Meta
        try:
            handle(m, name, c)
        except Exception as e:  # noqa: BLE001  (uma mensagem com problema não derruba as outras)
            settings.log("WhatsApp: erro ao tratar a mensagem:", e)
            messages.record("erro", "CorrerIA", str(e))
    for to, error in whatsapp.failures(body):
        messages.record("erro", "WhatsApp", f"Não chegou para {(home_assistant.person_of_number(to, c) or {}).get('nome') or messages.mask(to)}: {error}")
