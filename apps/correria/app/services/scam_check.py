"""É golpe?."""
import re
import time

from services import scam_signs
from ai import ai_correria as ia
from ai import provider_apis
from ai import answer, home_ai
from services import config, government_emails
import context
import settings
from shared.text import fold_keep_spaces

# ----------------------------------------------------------------
# A resposta é montada pelo scam_signs.py, com os fatos conferidos daqui, e não pela IA: ela só lê o print e acha trechos. A mensagem suspeita é
# dado: não vai para a IA da conversa, nem agora nem nas próximas perguntas (golpe.NA_HISTORIA)
SCAM_ASKS, SCAM_PHOTO, SCAM_SEC = {}, {}, 600  # {chave: quando perguntou sem mandar a mensagem}; {chave: (quando, as fotos)}: só na memória


def scam_signals(text, do_print=False):
    """A resposta do scam_signs.py para uma mensagem. Sem a IA, ou se ela não responde, vão os fatos e os sinais achados daqui."""
    findings = {}
    if config.load_config()["ia_on"]:
        try:
            findings = scam_signs.checks(government_emails.emails_ai(scam_signs.instructions(text), scam_signs.STRUCTURE, "golpe", "é golpe?"), text)
        except (ia.AiError, provider_apis.ProviderError, OSError, ValueError) as e:
            settings.log("É golpe?: a IA não leu a mensagem:", e)
    return scam_signs.check(text, from_ai=findings, do_print=do_print, of_list=context.SAFE_BROWSING.lines(text))["texto"]


def is_scam(key, text, photos=(), before="", forwarded=False):
    """A resposta do «É golpe?», ou None: a mensagem não é sobre isso e segue o caminho dela. fotos: as desta mensagem. antes: a última
    mensagem da pessoa, para o «é golpe?» que vem depois. encaminhada: a que a pessoa encaminhou no WhatsApp vale sem a pergunta, se há um sinal."""
    now = time.time()
    for d in (SCAM_ASKS, SCAM_PHOTO):
        for k in [k for k, v in list(d.items()) if now - (v[0] if isinstance(v, tuple) else v) > SCAM_SEC]:
            d.pop(k, None)
    asked = SCAM_ASKS.pop(key, None) is not None
    photos = [f for f in photos if len(str(f.get("b64") or "")) < 8_000_000][:3]
    if photos:
        while len(SCAM_PHOTO) >= 10:
            SCAM_PHOTO.pop(next(iter(SCAM_PHOTO)))
        SCAM_PHOTO[key] = (now, photos)
    question, msg = scam_signs.separate(text)
    has = scam_signs.has_something_to_check(msg)
    if photos and (question or asked):
        return _screenshot_scam(key, photos, msg if has else "")
    if question == "forte" and (has or len(msg) >= 40) or question == "fraca" and has or asked and (has or forwarded or len(msg) >= 60):
        return _text_scam(key, msg)
    if question == "forte":
        if key in SCAM_PHOTO:
            return _screenshot_scam(key, SCAM_PHOTO[key][1], "")
        if before != scam_signs.IN_STORY and scam_signs.has_something_to_check(before):
            return _text_scam(key, before)
        SCAM_ASKS[key] = now
        return scam_signs.ALREADY_SAID if before == scam_signs.IN_STORY else scam_signs.ASKS
    if has:
        SCAM_PHOTO.pop(key, None)  # a próxima «é golpe?» é sobre esta mensagem, não sobre a foto de antes
    if forwarded and scam_signs.suspicious(msg):
        return _text_scam(key, msg)
    return None


def _text_scam(key, msg):
    answer.STEPS[key] = "Conferindo a mensagem…"
    return scam_signals(msg)


def _screenshot_scam(key, photos, msg):
    answer.STEPS[key] = "Lendo o print…"
    SCAM_PHOTO.pop(key, None)
    try:
        read_data = home_ai.read_ai_file(list(photos), scam_signs.READ_PRINT)
    except (ia.AiError, provider_apis.ProviderError) as e:
        SCAM_ASKS[key] = time.time()  # o texto que vier depois é o da mensagem
        return f"Não consegui ler o print. {e} Cole o texto da mensagem aqui."
    if len(read_data) < 8 or re.match(r"sem texto\b", fold_keep_spaces(read_data)):
        SCAM_ASKS[key] = time.time()
        return "Não achei texto no print. Cole a mensagem aqui."
    answer.STEPS[key] = "Conferindo a mensagem…"
    return scam_signals(f"{msg}\n{read_data}".strip(), do_print=True)


def is_scam_text(args):
    """A correria_e_golpe: a mesma resposta, para a IA contar."""
    msg = str(args.get("mensagem") or "").strip()
    if not msg:
        raise ValueError("mensagem: o texto da mensagem suspeita, como chegou.")
    return f"{scam_signals(msg)}\n\n({scam_signs.FOR_AI})"
