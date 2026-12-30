"""O Telegram de mentira dos testes: os métodos da API de bots que o CorrerIA usa, com o getUpdates que segura a resposta e só esquece o que já foi confirmado."""
import itertools
import threading
import time

from tests import base

TOKEN = "123456789:" + "x" * 35  # montado aqui: um token inteiro escrito num arquivo parece de verdade para quem procura vazamentos
BOT = {"id": 123456789, "is_bot": True, "first_name": "Casa de Exemplo", "username": "casa_exemplo_bot"}
ANA = {"id": 700000001, "is_bot": False, "first_name": "Ana", "last_name": "Exemplo"}
BETO = {"id": 700000002, "is_bot": False, "first_name": "Beto"}
STRANGER = {"id": 799999999, "is_bot": False, "first_name": "Fulano"}
_numbers = itertools.count(1)


def message(sender=ANA, chat=None, **content):
    """Uma mensagem como o Telegram manda; sem o conteúdo, um texto."""
    n = next(_numbers)
    return {"update_id": 1000 + n, "message": {"message_id": n, "from": sender, "chat": chat or {"id": sender["id"], "type": "private"}, "date": int(time.time()),
                                               **(content or {"text": "oi"})}}


def tap(data, sender=ANA, message_id=50, **more):
    n = next(_numbers)
    return {"update_id": 1000 + n, "callback_query": {"id": str(9000 + n), "from": sender, "chat_instance": "1", "data": data,
                                                      "message": {"message_id": message_id, "chat": {"id": sender["id"], "type": "private"}}, **more}}


class FakeTelegram(base.FakeServer):
    """waiting: o que ainda não foi confirmado. calls: [(método, corpo)], sem o getUpdates. fail[método]: (status, resposta) no lugar da resposta boa."""
    NOTHING = {"ok": False, "error_code": 404, "description": "Not Found"}

    def __init__(self):
        super().__init__()
        self.waiting, self.calls, self.offsets, self.fail, self.files, self.webhook = [], [], [], {}, {}, ""
        self.arrived = threading.Condition()
        for method in ("getMe", "getWebhookInfo", "getUpdates", "sendMessage", "sendChatAction", "answerCallbackQuery", "editMessageReplyMarkup", "getFile"):
            self.route_list[f"/bot{TOKEN}/{method}"] = lambda h, body, method=method: self._answer(method, body or {})
        self.route_list[f"/bot{TOKEN[:-1]}y/getMe"] = (401, {"ok": False, "error_code": 401, "description": "Unauthorized"})

    def _answer(self, method, body):
        if method != "getUpdates":
            self.calls.append((method, body))
        failure = self.fail.get(method)
        if callable(failure):
            failure = failure(body)
        if failure:
            return failure
        result = {"getMe": BOT, "getWebhookInfo": {"url": self.webhook}, "sendMessage": {"message_id": next(_numbers)}}.get(method, True)
        if method == "getUpdates":
            result = self._updates(body)
        elif method == "getFile":
            result = {"file_id": body["file_id"], "file_path": f"photos/{body['file_id']}.jpg"}
        return 200, {"ok": True, "result": result}

    def _updates(self, body):
        with self.arrived:
            self.offsets.append(body.get("offset"))
            if "offset" in body:
                self.waiting = [u for u in self.waiting if u["update_id"] >= body["offset"]]
            self.arrived.wait_for(lambda: self.waiting, timeout=0.5)
            return list(self.waiting)

    def deliver(self, *updates):
        with self.arrived:
            self.waiting += updates
            self.arrived.notify_all()

    def file(self, name, data):
        self.route_list[f"/file/bot{TOKEN}/photos/{name}.jpg"] = (200, data)

    def sent(self):
        """[(para quem, o texto)] do que o bot mandou."""
        return [(body["chat_id"], body["text"]) for method, body in self.calls if method == "sendMessage"]

    def buttons(self):
        """Os botões de cada mensagem: [[(id, título)]]."""
        return [[(b["callback_data"], b["text"]) for b in body["reply_markup"]["inline_keyboard"][0]] for method, body in self.calls if method == "sendMessage" and "reply_markup" in body]
