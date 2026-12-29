"""O CorrerIA de verdade (apps/correria/app/server.py) com os apps de mentira dos testes dele, para o teste do relógio no emulador: o site do house.mjs manda
as rotas do relógio para cá. Na porta de controle, o teste recomeça a casa, pergunta o que os apps receberam e faz um app não responder.
Uso: python android/tests/correria.py <porta> <porta de controle>"""
import json
import importlib.util
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "apps", "correria"))
sys.dont_write_bytecode = True
if not importlib.util.find_spec("playwright"):  # os testes de tela, de onde vem a casa, pedem o navegador; aqui nenhuma tela abre
    sys.modules.update({"playwright": mock.MagicMock(), "playwright.sync_api": mock.MagicMock()})
from tests.test_watch_app import NoRelogio, S  # noqa: E402
from integrations import apps as A  # noqa: E402


class House(NoRelogio):
    """A casa dos testes do relógio, com a Conversa de verdade e uma IA que só sabe três respostas. Os nomes dos métodos são os do NoRelogio e do servidor."""
    said = ""

    def runTest(self):
        """O unittest pede um teste; aqui a casa só fica no ar."""

    def conversa(self, corpo, pessoa, login):
        self.said = str(corpo.get("texto") or "")
        return S.conversar_uma_vez(corpo, pessoa, login)

    def ia(self, _instrucoes):
        if "lâmpada" in self.said:
            return {"chamar": [{"ferramenta": "resolvia_concluir_tarefa", "argumentos": {"id": "todo.casa:t1", "concluida": True}, "resumo": "Marcar como feita a tarefa Trocar a lâmpada"}]}
        return {"resposta": "Você gastou R$ 300,00 no mercado." if "gastei" in self.said else "Você tem dentista às 15h. E o lixo é hoje."}


def start():
    house = House()
    house.setUp()
    house.rel.apps = lambda: house.t.ferr.apps
    for name, fake in (("RELOGIO", house.rel), ("SHARE_DIR", house.share), ("APPS", A.Apps(house.share, S.log, cache=0)), ("AGENTE", S.ia.Agente(S.FERR, house.ia, S.log)),
                       ("ler_config", lambda read=S.ler_config: dict(read(), ia_on=True))):
        p = mock.patch.object(S, name, fake)
        p.start()
        house.addCleanup(p.stop)
    return house


class Control(BaseHTTPRequestHandler):
    house = None

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if self.path == "/restart":
            Control.house.doCleanups()
            Control.house = start()
        elif self.path == "/refuse":
            Control.house.recusa = str(d.get("app") or "")
        r = json.dumps({"received": Control.house.feitos}, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(r)))
        self.end_headers()
        self.wfile.write(r)


if __name__ == "__main__":
    Control.house = start()
    print("READY", flush=True)
    control = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2])), Control)
    threading.Thread(target=control.serve_forever, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), S.Tela).serve_forever()
