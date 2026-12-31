"""O Telegram pela API oficial de bots (https://core.telegram.org/bots/api): conferir o token, ouvir por getUpdates, mandar o texto com o formato e os
botões e baixar o arquivo que a pessoa mandou.

O token vai no endereço de cada pedido. Por isso nenhum erro daqui leva o endereço, o que a rede disser passa pelo _clean, e um redirecionamento não é
seguido: ele levaria o token a outro lugar."""
import contextlib
import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime

from data import tables
from helpers import messengers, telegram_text
from integrations import whatsapp
from shared import internet, key_domains

TOKEN_RE = re.compile(r"\d{3,30}:[A-Za-z0-9_-]{16,300}")  # vai no endereço: só o que não muda o caminho
MAX_ANSWER = 5 * 1024 * 1024
LISTEN_SECONDS = 50  # o Telegram segura a resposta até chegar algo ou passar isto
MAX_WAIT = 30  # o quanto uma resposta espera quando o Telegram pede calma
UPDATES = ["message", "callback_query"]

NO_ANSWER = "O Telegram não respondeu. Espere um pouco e tente de novo."
BAD_TOKEN = "O Telegram recusou o token. Copie de novo no @BotFather."
OTHER_PROGRAM = "Outro programa usa esse bot. Crie um só para o CorrerIA."
REFUSED = "O Telegram não aceitou o pedido. Tente de novo."
NO_FILE = "O Telegram não entregou o arquivo. Mande de novo, por favor."
BIG_FILE = "O arquivo é grande demais. Mande um menor."
REASONS = {401: BAD_TOKEN, 404: BAD_TOKEN, 409: OTHER_PROGRAM, 403: "A pessoa bloqueou o bot no Telegram.", 429: "Muitas mensagens em pouco tempo. Espere um pouco."}
_NETWORK = (urllib.error.URLError, http.client.HTTPException, OSError, ValueError)


class TelegramError(messengers.MessengerError):
    """code: o status da resposta, ou None sem resposta. wait: os segundos que o Telegram pediu para esperar."""

    def __init__(self, message, code=None, technical="", wait=0):
        super().__init__(message, code, technical)
        self.wait = wait

    def says(self, words):
        return words in self.technical.lower()


_open = urllib.request.build_opener(internet.NoRedirect).open


class Bot:
    """O bot da casa. send_text, send_buttons e download são os mesmos nomes do WhatsApp, para o incoming.py servir aos dois."""

    def __init__(self, token, base, timeout=20):
        self.token, self.base, self.timeout, self.smaller = str(token or ""), base.rstrip("/"), timeout, 0
        self.clock = time.time()  # a hora do Telegram na última resposta: a da casa pode estar errada depois de faltar luz

    @property
    def max_text(self):
        """As letras de uma mensagem: as da tabela, ou menos, se o Telegram já recusou esse tamanho."""
        limit = tables.service_limit("telegram", "letras")
        return min(limit, self.smaller) if self.smaller else limit

    def _clean(self, text):
        return str(text).replace(self.token, "•••").replace(urllib.parse.quote(self.token), "•••") if self.token else str(text)

    def _read(self, request, timeout, limit):
        """(status, os bytes). limit: o que passa dele não é lido."""
        key_domains.to("telegram", request.full_url)
        try:
            with _open(request, timeout=timeout) as response:
                data = response.read(limit + 1)
                if response.length and len(data) <= limit:  # com um limite, o read não reclama do que chegou pela metade
                    raise http.client.IncompleteRead(b"", response.length)
                self._set_clock(response)
                return response.status, data
        except urllib.error.HTTPError as e:
            with e:
                try:
                    return e.code, e.read(limit + 1)
                except (http.client.HTTPException, OSError):
                    return e.code, b""

    def _set_clock(self, response):
        try:
            self.clock = parsedate_to_datetime(response.headers["Date"]).timestamp()
        except (TypeError, ValueError):
            self.clock = time.time()

    def call(self, method, body=None, timeout=None):
        """Um método da API: o result dele, ou TelegramError."""
        if not self.token:
            raise TelegramError("Falta o token do bot, em Configurações › Integrações › Telegram.")
        request = urllib.request.Request(f"{self.base}/bot{self.token}/{method}", data=json.dumps(body or {}).encode(), method="POST", headers={"Content-Type": "application/json"})
        try:
            status, data = self._read(request, timeout or self.timeout, MAX_ANSWER)
        except _NETWORK as e:
            raise TelegramError(NO_ANSWER, technical=f"{method}: sem resposta ({self._clean(getattr(e, 'reason', None) or type(e).__name__)})") from None
        try:
            answer = json.loads(data)
        except ValueError:
            answer = {}
        answer = answer if isinstance(answer, dict) else {}
        if status == 200 and answer.get("ok") is True:
            return answer.get("result")
        parameters = answer.get("parameters") if isinstance(answer.get("parameters"), dict) else {}
        wait = parameters.get("retry_after")
        raise TelegramError(REASONS.get(status, REFUSED if 400 <= status < 500 else NO_ANSWER), status, f"{method}: o Telegram respondeu {status}: {self._clean(answer.get('description') or 'sem dizer o motivo')[:200]}",
                            wait if isinstance(wait, int) and wait > 0 else 0)

    def check(self):
        """O bot deste token: {id, username, name}. TelegramError com um token recusado ou com um bot que outro programa usa."""
        me = self.call("getMe")
        if not isinstance(me, dict) or not isinstance(me.get("id"), int) or not re.fullmatch(r"\w{3,64}", str(me.get("username") or "")):
            raise TelegramError(NO_ANSWER, technical="getMe: a resposta não tem o bot")
        if (self.call("getWebhookInfo") or {}).get("url"):  # um endereço posto por outro programa: tirar faria ele parar
            raise TelegramError(OTHER_PROGRAM)
        return {"id": me["id"], "username": me["username"], "name": str(me.get("first_name") or me["username"])[:64]}

    def updates(self, offset=None):
        """O que chegou; espera até LISTEN_SECONDS. offset: o número seguinte ao da última já tratada, que o Telegram então esquece."""
        body = {"timeout": LISTEN_SECONDS, "allowed_updates": UPDATES, **({"offset": offset} if offset is not None else {})}
        found = self.call("getUpdates", body, timeout=LISTEN_SECONDS + 15)
        return [u for u in found if isinstance(u, dict) and isinstance(u.get("update_id"), int)] if isinstance(found, list) else []

    def send_text(self, to, text):
        self._send(to, text)

    def send_buttons(self, to, text, buttons, silent=False):
        """O texto com os botões embaixo, um ao lado do outro: [(id, título)]. silent: sem tocar, para a que vem logo depois de outra."""
        self._send(to, text, {"inline_keyboard": [[{"text": title, "callback_data": key} for key, title in buttons]]}, silent)

    def _send(self, to, text, keyboard=None, silent=False):
        pending = telegram_text.cut(*telegram_text.parse(whatsapp.to_whatsapp(text)), self.max_text) or [("…", [])]
        while pending:
            part, spans = pending.pop(0)
            body = {"chat_id": messengers.telegram_account(to), "text": part, "entities": telegram_text.entities(part, spans), "link_preview_options": {"is_disabled": True},
                    **({"disable_notification": True} if silent else {}), **({"reply_markup": keyboard} if keyboard and not pending else {})}
            try:
                self._send_one(body)
            except TelegramError as e:
                if not e.says("too long") or self.max_text < 200:
                    raise
                self.smaller = self.max_text // 2
                pending = [piece for whole in ((part, spans), *pending) for piece in telegram_text.cut(*whole, self.max_text)]

    def _send_one(self, body):
        try:
            self.call("sendMessage", body)
        except TelegramError as e:
            if not 0 < e.wait <= MAX_WAIT:
                raise
            time.sleep(e.wait)
            self.call("sendMessage", body)

    @contextlib.contextmanager
    def typing(self, to):
        """O «digitando…» enquanto a resposta não vem: o Telegram o apaga em cinco segundos."""
        done = threading.Event()

        def keep():
            with contextlib.suppress(TelegramError):
                while not done.is_set():
                    self.call("sendChatAction", {"chat_id": messengers.telegram_account(to), "action": "typing"})
                    done.wait(4)
        threading.Thread(target=keep, daemon=True).start()
        try:
            yield
        finally:
            done.set()

    def answer_tap(self, tap, to, message, said=""):
        """O toque num botão: o relógio dele para, e os botões saem da mensagem, que já teve a resposta. Um toque antigo o Telegram recusa, e tudo bem. said: a frase
        que aparece por um instante."""
        for method, body in (("answerCallbackQuery", {"callback_query_id": tap, **({"text": said} if said else {})}), ("editMessageReplyMarkup", {"chat_id": messengers.telegram_account(to), "message_id": message})):
            if all(body.values()):
                with contextlib.suppress(TelegramError):
                    self.call(method, body)

    def download(self, file):
        """O arquivo que a pessoa mandou: (os bytes, ""). O Telegram não diz o tipo aqui; vale o da mensagem."""
        try:
            path = str((self.call("getFile", {"file_id": str(file or "")}) or {}).get("file_path") or "")
        except TelegramError as e:
            raise TelegramError(BIG_FILE if e.says("too big") else NO_FILE, e.code, e.technical) from None
        if not path or ".." in path or path.startswith("/"):
            raise TelegramError(NO_FILE, technical="getFile: a resposta não tem o caminho do arquivo")
        most = tables.service_limit("telegram", "arquivo_mb") * 1024 * 1024
        try:
            status, data = self._read(urllib.request.Request(f"{self.base}/file/bot{self.token}/{urllib.parse.quote(path)}"), 60, most)
        except _NETWORK as e:
            raise TelegramError(NO_FILE, technical=f"o arquivo não desceu ({self._clean(getattr(e, 'reason', None) or type(e).__name__)})") from None
        if status != 200:
            raise TelegramError(NO_FILE, status, f"o arquivo não desceu: o Telegram respondeu {status}")
        if len(data) > most:
            raise TelegramError(BIG_FILE)
        return data, ""
