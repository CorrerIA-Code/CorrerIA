"""A conversa com o Chrome do leitor de página pelo DevTools (CDP): uma ligação só, com hora para acabar, e os comandos de uma aba à parte."""
import json
import time

from integrations import chrome

MAX_MESSAGE = 40 * 1024 * 1024  # a página vem cortada em caracteres; em bytes, no JSON, ela cresce


class DevTools:
    def __init__(self, port, path, until):
        """until: até quando (time.monotonic) qualquer comando espera."""
        self.until, self.number = until, 0
        self.idle = set()  # os quadros da página sem nenhum pedido à internet em andamento
        self.sock, self.buffer = chrome._cdp_ligar(f"ws://127.0.0.1:{port}{path}", max(1, until - time.monotonic()))

    def _send(self, method, params, tab):
        self.number += 1
        body = {"id": self.number, "method": method, "params": params or {}, **({"sessionId": tab} if tab else {})}
        chrome._ws_enviar(self.sock, 1, json.dumps(body).encode("utf-8"))
        return self.number

    def call(self, method, params=None, tab=""):
        """O resultado do comando. tab: a sessão da aba; sem ela, o navegador. TimeoutError no fim do tempo, ValueError na recusa dele."""
        number = self._send(method, params, tab)
        while (left := self.until - time.monotonic()) > 0:
            self.sock.settimeout(left)
            message = json.loads(chrome._ws_ler_mensagem(self.sock, self.buffer, MAX_MESSAGE))
            self._notice(message)
            if message.get("id") == number:
                if "error" in message:
                    raise ValueError(str((message["error"] or {}).get("message") or "erro no comando do navegador"))
                return message.get("result") or {}
        raise TimeoutError("o navegador demorou demais")

    def _notice(self, message):
        """Os avisos que o Chrome manda sozinho, no meio das respostas."""
        event, frame = message.get("params") or {}, (message.get("params") or {}).get("frameId")
        if message.get("method") == "Page.javascriptDialogOpening":  # um alert() pararia a página para sempre
            self._send("Page.handleJavaScriptDialog", {"accept": False}, message.get("sessionId"))
        elif message.get("method") == "Page.lifecycleEvent" and event.get("name") == "init":
            self.idle.discard(frame)
        elif message.get("method") == "Page.lifecycleEvent" and event.get("name") == "networkIdle":
            self.idle.add(frame)

    def close(self):
        self.sock.close()
