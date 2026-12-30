"""O que chega pelo Telegram: a escuta do bot, quem pode conversar, o código que liga uma pessoa e os botões. Quem responde é o incoming.py, o mesmo do WhatsApp.

O bot pergunta ao Telegram se há algo (getUpdates), então funciona sem endereço público, com e sem o Home Assistant. Cada pessoa tem a sua fila: uma
resposta demorada não segura a dos outros."""
import re
import threading
import time
from collections import deque

import context
import settings
from ai import answer
from data import tables
from helpers import messengers
from integrations import home_assistant, telegram, telegram_account
from services import config, incoming, messages, round_steps, topic_follow

NOT_LINKED = "Este bot só conversa com quem a casa ligou: peça o código a quem administra o CorrerIA."
WRONG_CODE = "Esse código não vale mais. Peça outro a quem administra o CorrerIA."
LATE = "O CorrerIA estava parado quando você escreveu. Mande de novo, se ainda precisar."
GREETING = "Oi, {name}! Pergunte ou peça algo aos módulos, em texto, áudio, foto ou PDF."
LATE_AFTER = settings.PENDING_VALID  # como uma mudança à espera: depois disto, «liga a luz» já não é um pedido de agora
MAX_QUEUE = 30  # de uma pessoa, à espera da vez
RETRY, RETRY_MAX = 5, 60
CODE_TRIES, DAY = 5, 24 * 3600
MAX_STRANGERS = 1000
TITLES = {"sim": "Sim", "nao": "Não", **dict(incoming.ROUND_BUTTONS)}
# O que a pessoa manda e o CorrerIA não entende. O que não está aqui é aviso do próprio Telegram (fixou uma mensagem, trocou a foto) e fica sem resposta
UNSUPPORTED = ("animation", "audio", "contact", "dice", "live_photo", "location", "paid_media", "poll", "rich_message", "sticker", "story", "venue", "video", "video_note")


def _dict(value):
    return value if isinstance(value, dict) else {}


def _name_of(account):
    name = " ".join(str(account.get(k) or "") for k in ("first_name", "last_name"))
    return " ".join("".join(c for c in name if c.isprintable()).split())[:60] or "Sem nome"


def from_message(message, address):
    """A mensagem do Telegram no formato do webhook da Meta, que o incoming.py lê; None: um aviso do Telegram, não uma mensagem da pessoa."""
    base = {"id": str(message.get("message_id")), "from": address, **({"context": {"forwarded": True}} if message.get("forward_origin") else {})}
    caption = {"caption": str(message.get("caption") or "")}
    document, voice, audio = (_dict(message.get(k)) for k in ("document", "voice", "audio"))
    if isinstance(message.get("text"), str):
        return {**base, "type": "text", "text": {"body": re.sub(r"^/(\w+)(?:@\w+)?", r"\1", message["text"])}}  # «/ronda» é o jeito do Telegram de dizer «ronda»
    if voice or str(audio.get("mime_type") or "").startswith("audio/ogg"):
        return {**base, "type": "audio", "audio": {"id": (voice or audio).get("file_id")}}
    if any(message.get(k) for k in UNSUPPORTED):
        return {**base, "type": "other"}
    if document:
        return {**base, "type": "document", "document": {"id": document.get("file_id"), "mime_type": document.get("mime_type"), "filename": document.get("file_name"), **caption}}
    sizes = [_dict(p) for p in message.get("photo") or []]
    if sizes:
        best = max(sizes, key=lambda p: int(p.get("width") or 0) * int(p.get("height") or 0))
        return {**base, "type": "image", "image": {"id": best.get("file_id"), "mime_type": "image/jpeg", **caption}}
    return None


def from_tap(tap, address):
    """O toque num botão, no mesmo formato. O título é o daqui: o que vem com o toque é de fora."""
    data = str(tap.get("data") or "")
    action, _, change = data.partition(":")
    if action not in TITLES or (change and not re.fullmatch(r"[0-9a-f]{8}", change)):
        return None
    return {"id": str(tap.get("id")), "from": address, "type": "interactive", "interactive": {"button_reply": {"id": data, "title": TITLES[action]}}}


class Inbox:
    def __init__(self):
        self.problem = ""  # por que a escuta parou, para o cartão
        self._lock, self._turn, self._wake = threading.Lock(), 0, threading.Event()
        self._queues, self._strangers, self._told_late = {}, {}, {}

    # ---- a escuta
    def restart(self):
        """Começa, para ou troca de bot, conforme a chave e o token de agora. A escuta de antes vê que passou a vez dela e sai, sem tratar o que chegar."""
        with self._lock:
            self._turn += 1
            self._wake.set()
            turn, wake, self.problem = self._turn, threading.Event(), ""
            self._wake = wake
        bot = context.TELEGRAM.bot() if config.load_config()["telegram_on"] else None
        if bot:
            threading.Thread(target=self.listen, args=(bot, turn, wake), daemon=True).start()

    def listen(self, bot, turn, wake):
        offset, failures = None, 0
        while turn == self._turn:
            asked = time.monotonic()
            try:
                found = bot.updates(offset)
            except telegram.TelegramError as e:
                if turn != self._turn:
                    return
                if str(e) != self.problem:
                    settings.log("Telegram:", e.technical)
                self.problem, failures = str(e), failures + 1
                if str(e) == telegram.BAD_TOKEN:
                    return  # só outro token resolve, e ele recomeça a escuta
                wake.wait(e.wait or min(RETRY_MAX, RETRY * failures))
                continue
            if turn != self._turn:
                return
            self.problem, failures = "", 0
            for update in found:
                self._receive_safely(update, bot)
            # Depois de uma semana sem nada, o número da mensagem seguinte recomeça de outro lugar: sem nada à espera, o offset não vale mais
            offset = found[-1]["update_id"] + 1 if found else None
            if not found and time.monotonic() - asked < 1:
                wake.wait(1)

    def _receive_safely(self, update, bot):
        try:
            self.receive(update, bot)
        except Exception as e:  # noqa: BLE001  (uma mensagem com problema não derruba a escuta; o texto do erro pode levar o que a pessoa escreveu)
            settings.log("Telegram: erro ao receber uma mensagem:", type(e).__name__)

    def receive(self, update, bot):
        """Uma novidade do Telegram: a mensagem ou o toque num botão. Grupo e canal ficam sem resposta."""
        tap, message = _dict(update.get("callback_query")), _dict(update.get("message"))
        sender = _dict((tap or message).get("from"))
        chat = _dict((_dict(tap.get("message")) or message).get("chat"))
        if not isinstance(sender.get("id"), int) or sender.get("is_bot") or chat.get("type", "private" if tap else "") != "private":
            return
        address, person = messengers.telegram_address(sender["id"]), context.TELEGRAM.person_of(sender["id"])
        seen = f"tg:{bot.token.partition(':')[0]}:{tap.get('id') or message.get('message_id')}"
        if not person:
            if message:
                self._stranger(message, sender, address, seen, bot)
            return
        if messages.already_seen(seen):  # o app reiniciou antes de dizer ao Telegram que recebeu, e ela veio de novo
            return
        taste, _, item = str(tap.get("data") or "").partition(":")
        if tap and taste in topic_follow.BUTTONS:  # o Gostei de uma novidade: não é conversa, e a IA não entra
            self._queue(address, lambda: bot.answer_tap(str(tap.get("id")), address, _dict(tap.get("message")).get("message_id"), topic_follow.tapped(taste, item)))
            return
        m = from_tap(tap, address) if tap else from_message(message, address)
        if not m:
            return
        date = message.get("date")
        late = isinstance(date, int) and bot.clock - date > LATE_AFTER
        self._queue(address, lambda: self._answer(bot, m, person, late, _dict(tap.get("message")).get("message_id")))

    # ---- a vez de cada pessoa
    def _queue(self, address, work):
        with self._lock:
            waiting = self._queues.get(address)
            if waiting is not None:
                if len(waiting) < MAX_QUEUE:
                    waiting.append(work)
                return
            self._queues[address] = deque([work])
        threading.Thread(target=self._drain, args=(address,), daemon=True).start()

    def _drain(self, address):
        while True:
            with self._lock:
                if not self._queues[address]:
                    del self._queues[address]
                    return
                work = self._queues[address].popleft()
            try:
                work()
            except Exception as e:  # noqa: BLE001  (a mensagem seguinte da pessoa ainda é tratada)
                settings.log("Telegram: erro ao tratar uma mensagem:", type(e).__name__)
                messages.record("erro", "CorrerIA", settings.ERROR_TXT, channel="telegram")

    def _answer(self, bot, m, person, late, tapped):
        address, c = m["from"], config.load_config()
        if not c["telegram_on"] or context.TELEGRAM.person_of(messengers.telegram_account(address)) != person:
            return  # desligado, ou desligaram a pessoa, com a mensagem ainda na fila
        who = home_assistant.person_by_id(person)
        text = (m.get("text") or {}).get("body") or ""
        with settings.number_locks[address], bot.typing(address):
            if m["type"] == "interactive":
                bot.answer_tap(m["id"], address, tapped)
            if re.match(r"start\b", text):
                incoming.submit(bot, address, who, GREETING.format(name=who["nome"]))
            elif late:
                if bot.clock - self._told_late.get(address, 0) > 60:  # uma vez por leva
                    self._told_late[address] = bot.clock
                    incoming.submit(bot, address, who, LATE)
            else:
                incoming.answer_message(bot, m, address, who, c)

    # ---- quem ainda não conversa
    def _stranger(self, message, sender, address, seen, bot):
        """Quem ninguém ligou: ou manda o código, ou recebe uma frase só. Nada disso chega à IA."""
        code = telegram_account.code_in(message.get("text"))
        if not self._may_answer(sender["id"], bool(code)):
            return
        name = _name_of(sender)
        if code:
            person = context.TELEGRAM.link(code, sender["id"], name)
            if person:
                messages.already_seen(seen)
                who = home_assistant.person_by_id(person)
                messages.record("recebida", who["nome"], "Ligou o Telegram.", channel="telegram")
                incoming.submit(bot, address, who, GREETING.format(name=who["nome"]))
                return
        else:
            messages.record("bloqueada", name, message.get("text") or message.get("caption") or "[sem texto]", channel="telegram")
        try:
            bot.send_text(address, WRONG_CODE if code else NOT_LINKED)
        except telegram.TelegramError as e:
            settings.log("Telegram:", e.technical)

    def _may_answer(self, account, code):
        """A frase vai uma vez por dia a cada conta; os códigos, até CODE_TRIES a cada dez minutos. Assim ninguém de fora ocupa o bot nem adivinha um código."""
        now, key = time.time(), (account, code)
        since, times = self._strangers.get(key, (now, 0))
        if now - since > (telegram_account.CODE_LASTS if code else DAY):
            since, times = now, 0
        if times >= (CODE_TRIES if code else 1):
            return False
        self._strangers[key] = (since, times + 1)
        while len(self._strangers) > MAX_STRANGERS:
            self._strangers.pop(next(iter(self._strangers)))
        return True


INBOX = Inbox()


# ---- a tela
def on_screen(c, log):
    """O cartão do Telegram: o fim do token, o bot, o que parou e as pessoas. O número da conta de cada um fica no servidor."""
    data = context.TELEGRAM.read()
    linked, chat = data["people"], tables.address("telegram_chat")
    house = [(p["id"], p["nome"]) for p in home_assistant.ha_people()]
    gone = [(who, home_assistant.person_by_id(who)["nome"]) for who in linked if who not in dict(house)]
    return {"on": c["telegram_on"], "token": config._end(data["token"]), "botfather": f"{chat}/BotFather", "problem": INBOX.problem,
            "bot": {"name": data["bot"].get("name"), "username": data["bot"].get("username"), "url": f"{chat}/{data['bot'].get('username')}"} if data["token"] else None,
            "people": [{"id": who, "name": name, "account": linked.get(who, {}).get("name") or "", "gone": who not in dict(house)} for who, name in house + gone],
            "messages": [r for r in log if messages.channel_for(r) == "telegram"][:30]}


def answer_screen(path, body):
    """POST /api/telegram/…, só de quem administra: {} quando a tela só relê o estado; None, a rota não existe."""
    person = str(body.get("person") or "")
    if path == "/api/telegram/token":
        context.TELEGRAM.set_token(body.get("token"))
        INBOX.restart()
    elif path == "/api/telegram/forget":
        for who in context.TELEGRAM.read()["people"]:
            unlink(who)
        context.TELEGRAM.forget()
        INBOX.restart()
    elif path == "/api/telegram/unlink":
        unlink(person)
    elif path == "/api/telegram/link":
        data = context.TELEGRAM.read()
        if not data["token"]:
            raise ValueError("Salve antes o token do bot.")
        if person not in [p["id"] for p in home_assistant.ha_people()]:
            raise ValueError("Essa pessoa não está mais na casa.")
        code = context.TELEGRAM.new_code(person)
        return {"person": person, "code": f"{code[:4]}-{code[4:]}", "url": f"{tables.address('telegram_chat')}/{data['bot'].get('username')}?start={code}", "seconds": telegram_account.CODE_LASTS}
    else:
        return None
    return {}


def unlink(person):
    """A pessoa não conversa mais: a mudança que esperava o Sim, a ronda e a conversa guardada saem junto."""
    address = context.TELEGRAM.unlink(person)
    if address:
        answer.store_pending(address, None)
        round_steps.leave_round(address)
        messages.forget(address)
