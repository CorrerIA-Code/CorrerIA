"""O bot da casa no Telegram e quem conversa com ele: o token, as contas ligadas e o código que liga cada pessoa.

Tudo fica em /data/telegram.json (600), fora do Exportar e das Versões. O código de ligar vale uma vez, por dez minutos, e só na memória; o que se
guarda dele é o hash. Só quem administra mexe aqui (services/access.py)."""
import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time

from helpers import messengers
from integrations import telegram
from shared import safe_files

CODE_LASTS = 600
CODE_LETTERS = "BCDFGHJKLMNPQRSTVWXZ23456789"  # sem vogal, nenhuma palavra passa por código; sem 0, 1, I e O, ninguém confunde ao digitar
CODE_SIZE = 8
MAX_WRONG = 30  # códigos errados até os que estão valendo caírem


def code_in(text):
    """O código que uma mensagem traz, sozinho ou depois do /start do link; "" sem nenhum."""
    text = re.sub(r"^/start(?:@\w+)?\s+", "", str(text or "").strip())
    found = re.sub(r"[\s-]", "", text).upper() if len(text) <= 2 * CODE_SIZE else ""
    return found if len(found) == CODE_SIZE and all(c in CODE_LETTERS for c in found) else ""


def _digest(code):
    return hashlib.sha256(code.encode()).digest()


class TelegramAccount:
    """address: o endereço da API; log: o registro do app; now: a hora, que os testes trocam."""

    def __init__(self, path, address, log, now=time.time):
        self.path, self.address, self.log, self.now = path, address, log, now
        self.lock = threading.RLock()
        self._codes, self._wrong = {}, 0  # {pessoa: (o hash do código, até quando vale)}

    def read(self):
        """{"token", "bot": {id, username, name}, "people": {person.x: {id, name, since}}}"""
        try:
            data = safe_files.ler_json(self.path)
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        token = str(data.get("token") or "")
        people = data.get("people") if isinstance(data.get("people"), dict) else {}
        return {"token": token if telegram.TOKEN_RE.fullmatch(token) else "", "bot": data.get("bot") if isinstance(data.get("bot"), dict) else {},
                "people": {who: p for who, p in people.items() if isinstance(p, dict) and isinstance(p.get("id"), int)}}

    def _write(self, data):
        safe_files.gravar(self.path, json.dumps(data, ensure_ascii=False), 0o600)

    def bot(self):
        """O bot de agora, ou None sem o token."""
        token = self.read()["token"]
        return telegram.Bot(token, self.address()) if token else None

    def set_token(self, token):
        """Confere o token no Telegram e guarda. Quem já está ligado continua: a conta da pessoa é a mesma em qualquer bot."""
        token = "".join(str(token or "").split())
        if not telegram.TOKEN_RE.fullmatch(token):
            raise ValueError("Esse token parece incompleto. Copie inteiro a linha que o @BotFather mandou, com os números e os dois-pontos.")
        try:
            bot = telegram.Bot(token, self.address()).check()
        except telegram.TelegramError as e:
            self.log("Telegram (conferir):", e.technical)
            raise ValueError(str(e)) from None
        with self.lock:
            self._codes.clear()
            self._write({**self.read(), "token": token, "bot": bot})

    def forget(self):
        """O token e quem estava ligado saem daqui. O bot continua no Telegram, até a pessoa apagar lá."""
        with self.lock:
            self._codes.clear()
            with contextlib.suppress(FileNotFoundError):
                os.remove(self.path)

    def new_code(self, person):
        """Um código para ligar esta pessoa; o de antes dela cai."""
        code = "".join(secrets.choice(CODE_LETTERS) for _ in range(CODE_SIZE))
        with self.lock:
            self._wrong = 0
            self._codes[person] = (_digest(code), self.now() + CODE_LASTS)
        return code

    def link(self, code, account, name):
        """A conta que mandou o código fica ligada à pessoa dele. A pessoa, ou "" com um código errado, vencido ou já usado."""
        with self.lock:
            self._codes = {who: c for who, c in self._codes.items() if c[1] > self.now()}
            person = next((who for who, (digest, _) in self._codes.items() if hmac.compare_digest(digest, _digest(code))), "")
            if not person:
                self._wrong += 1
                if self._wrong >= MAX_WRONG:
                    self._codes.clear()
                return ""
            del self._codes[person]
            data = self.read()
            if not data["token"]:
                return ""
            data["people"] = {who: p for who, p in data["people"].items() if p["id"] != account}  # uma conta é de uma pessoa só
            data["people"][person] = {"id": account, "name": name, "since": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(self.now()))}
            self._write(data)
            return person

    def unlink(self, person):
        """A conta desta pessoa: o endereço dela, para o que estava em andamento parar; "" se não estava ligada."""
        with self.lock:
            data = self.read()
            self._codes.pop(person, None)
            gone = data["people"].pop(person, None)
            if gone:
                self._write(data)
            return messengers.telegram_address(gone["id"]) if gone else ""

    def person_of(self, account):
        """De quem é esta conta do Telegram; "" quando ninguém ligou."""
        return next((who for who, p in self.read()["people"].items() if p["id"] == account), "")
