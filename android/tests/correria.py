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
from tests.test_relogio import NoRelogio, S  # noqa: E402
from integrations import apps as A  # noqa: E402


class Casa(NoRelogio):
    """A casa dos testes do relógio, com a Conversa de verdade e uma IA que só sabe três respostas."""
    dita = ""

    def runTest(self):
        """O unittest pede um teste; aqui a casa só fica no ar."""

    def conversa(self, corpo, pessoa, login):
        self.dita = str(corpo.get("texto") or "")
        return S.conversar_uma_vez(corpo, pessoa, login)

    def ia(self, _instrucoes):
        if "lâmpada" in self.dita:
            return {"chamar": [{"ferramenta": "resolvia_concluir_tarefa", "argumentos": {"id": "todo.casa:t1", "concluida": True}, "resumo": "Marcar como feita a tarefa Trocar a lâmpada"}]}
        return {"resposta": "Você gastou R$ 300,00 no mercado." if "gastei" in self.dita else "Você tem dentista às 15h. E o lixo é hoje."}


def comecar():
    c = Casa()
    c.setUp()
    c.rel.apps = lambda: c.t.ferr.apps
    for nome, com in (("RELOGIO", c.rel), ("SHARE_DIR", c.share), ("APPS", A.Apps(c.share, S.log, cache=0)), ("AGENTE", S.ia.Agente(S.FERR, c.ia, S.log)),
                      ("ler_config", lambda le=S.ler_config: dict(le(), ia_on=True))):
        p = mock.patch.object(S, nome, com)
        p.start()
        c.addCleanup(p.stop)
    return c


class Controle(BaseHTTPRequestHandler):
    casa = None

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if self.path == "/recomecar":
            Controle.casa.doCleanups()
            Controle.casa = comecar()
        elif self.path == "/recusa":
            Controle.casa.recusa = str(d.get("app") or "")
        r = json.dumps({"feitos": Controle.casa.feitos}, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(r)))
        self.end_headers()
        self.wfile.write(r)


if __name__ == "__main__":
    Controle.casa = comecar()
    print("PRONTO", flush=True)
    controle = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2])), Controle)
    threading.Thread(target=controle.serve_forever, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), S.Tela).serve_forever()
