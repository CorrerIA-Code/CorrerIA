"""CorrerIA: a nota de um item do InventarIA no Gmail de quem pediu: as palavras do nome, as procuras, os arquivos que servem, a ordem dos achados e
as rotas. Lojas, produtos, notas e pessoas inventados."""
import base64
import hashlib
import json
import os
import unittest
from datetime import datetime
import unittest.mock as mock

from tests.test_parcels import store
from tests.test_email_server import Base as EBase, S
from tests.test_server import request_url
from services import missing_receipt as N

PDF = b"%PDF-1.4 nota inventada"
XML = b'<?xml version="1.0"?><nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe1"></infNFe></NFe></nfeProc>'


class TheAccounts(unittest.TestCase):
    def test_as_palavras(self):
        for name, wants in (("Geladeira Aurora Frost Free 375 L Branca", ["geladeira", "aurora", "frost", "free"]), ("TV Solaris 55\" KD-55X80 4K", ["solaris", "kd-55x80"]),
                           ("Aspirador de pó", ["aspirador"]), ("Máquina de lavar 12kg da Lume", ["maquina", "lavar", "lume"]), ("", []), ("Mesa mesa MESA", ["mesa"])):
            self.assertEqual(N.words(name), wants, name)

    def test_as_procuras(self):
        q = N.queries("Geladeira Aurora Frost Free", "Loja Sol", "2024-03-14")
        self.assertTrue(all(x.endswith(N.OUT_MARK) for x in q))
        self.assertTrue(q[0].startswith("geladeira aurora has:attachment {filename:pdf filename:xml}"))
        self.assertIn("loja sol after:2024/03/04 before:2024/04/28", q[2])
        self.assertEqual(len(N.queries("Geladeira")), 2)
        self.assertEqual(N.queries("", "", "ontem"), [])

    def test_os_arquivos(self):
        part = lambda name, kind, **c: {"filename": name, "mimeType": kind, "body": {"size": 10, **c}}  # noqa: E731
        msg = {"payload": {"parts": [part("manual.pdf", "application/pdf", attachmentId="a"), part("foto.jpg", "image/jpeg", attachmentId="b"), {"parts": [part("danfe 1/2.PDF", "application/octet-stream", attachmentId="c")]},
                                     part("nfe.xml", "text/xml", data="eA"), part("grande.pdf", "application/pdf", attachmentId="d", size=N.MAX_BYTES + 1), part("", "application/pdf", attachmentId="e"), "x"]}}
        self.assertEqual([(a["nome"], a["tipo"]) for a in N.files(msg)], [("nfe.xml", "xml"), ("danfe 1 2.PDF", "pdf"), ("manual.pdf", "pdf")])
        self.assertEqual(N.files({}), [])

    def test_o_arquivo_que_nao_e_o_que_diz(self):
        self.assertTrue(N.serve("pdf", PDF))
        self.assertTrue(N.serve("xml", b"\xef\xbb\xbf" + XML))
        for kind, datum in (("pdf", b"MZ\x90"), ("xml", b"<html></html>"), ("xml", XML.replace(b"<nfeProc", b"<!DOCTYPE a><nfeProc")), ("xml", XML.replace(b"<nfeProc", b"<!entity a><nfeProc"))):
            self.assertFalse(N.serve(kind, datum), datum)

    def test_os_pontos(self):
        ps, stores = ["geladeira", "aurora"], ["sol"]
        with_ = N.point_list("Nota fiscal do seu pedido", "Geladeira Aurora", [{"nome": "danfe.pdf", "tipo": "pdf"}], ps, stores)
        without = N.point_list("Seu pedido", "Geladeira Aurora", [], ps, stores)
        self.assertGreater(with_, without)
        self.assertEqual(N.point_list("Oferta da semana", "Nada a ver", [], ps, stores), 0)


class InServer(EBase):
    def setUp(self):
        super().setUp()
        self.clock[0] = datetime(2027, 1, 12, 9, 0).timestamp()
        self.enable_emails(("person.ana",))
        for k, v in {"Seu pedido foi enviado": (), "Nota fiscal da sua compra": [("NFe 1020.xml", "text/xml", XML), ("danfe.pdf", "application/pdf", PDF), ("virus.pdf", "application/pdf", b"MZ")]}.items():
            self.arrives(k[:4], **store(k, "Geladeira Aurora Frost Free por R$ 3.299,00. Veja em https://golpe.exemplo/x"), files=v)
        self.arrives("outro", **store("Seu pedido", "Tênis azul"))
        self.arrives("falso", **{**store("Nota fiscal", "Geladeira Aurora"), "air": "mx.google.com; dmarc=fail header.from=lojasol.exemplo"})
        self.swap("ha_people", lambda: [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}])

    def asks(self, route, body, app="inventario", key="k"):
        with mock.patch.object(S.CENTRAL, "app_key", side_effect=lambda a: "k" if a in ("inventario", "economia") else ""):
            st, b = request_url(self.url + "/api/central/nota/" + route, "POST", body, {"X-App": app, "Authorization": f"Bearer {key}"})
        return st, json.loads(b)

    def test_procurar_e_pegar(self):
        st, r = self.asks("procurar", {"quem": "u-ana", "nome": "Geladeira Aurora", "loja": "Loja Sol", "dia": "2027-01-10"})
        self.assertEqual((st, [(x["id"], x["assunto"], x["dia"], x["arquivos"]) for x in r["emails"]]),
                         (200, [("Nota", "Nota fiscal da sua compra", "2027-01-12", ["NFe 1020.xml", "danfe.pdf", "virus.pdf"]), ("Seu ", "Seu pedido foi enviado", "2027-01-12", [])]))
        self.assertEqual(r["emails"][0]["de"], "Loja Sol (envios.lojasol.exemplo)")
        st, r = self.asks("pegar", {"quem": "person.ana", "email": "Nota"})
        self.assertEqual((st, [(a["nome"], a["tipo"], base64.b64decode(a["b64"])) for a in r["arquivos"]]), (200, [("NFe 1020.xml", "xml", XML), ("danfe.pdf", "pdf", PDF)]))
        self.assertEqual((r["loja"], r["dia"]), ("Loja Sol", "2027-01-12"))
        self.assertIn("R$ 3.299,00", r["texto"])
        self.assertNotIn("golpe", r["texto"])

    def test_so_o_que_a_procura_mostrou(self):
        self.assertEqual(self.asks("pegar", {"quem": "u-ana", "email": "Nota"}), (400, {"erro": "Procure de novo: esse e-mail não está mais na lista."}))
        self.asks("procurar", {"quem": "u-ana", "nome": "Geladeira Aurora"})
        self.assertEqual(self.asks("pegar", {"quem": "u-ana", "email": "outro"})[0], 400)
        self.g.box.clear()
        self.assertEqual(self.asks("pegar", {"quem": "u-ana", "email": "Nota"}), (400, {"erro": "Esse e-mail não está mais no Gmail."}))

    def test_quem_pode(self):
        self.assertEqual(self.asks("procurar", {"quem": "u-beto", "nome": "Geladeira"}), (400, {"erro": "O e-mail ligado no CorrerIA é de outra pessoa."}))
        self.assertEqual(self.asks("procurar", {"nome": "Geladeira"})[0], 400)
        self.assertEqual(self.asks("procurar", {"quem": "u-ana"}, app="economia")[0], 403)
        self.assertEqual(self.asks("procurar", {"quem": "u-ana"}, key="errada")[0], 401)
        self.assertEqual(S.who_has_invoice(), [hashlib.sha256(b"u-ana").hexdigest()[:16]])
        self.correct("/api/emails/mudar", {"on": False})
        self.assertEqual(S.who_has_invoice(), [])
        self.assertIn("Ligue os e-mails no CorrerIA", self.asks("procurar", {"quem": "u-ana"})[1]["erro"])

    def test_sem_a_permissao_do_gmail(self):
        with mock.patch.object(self.account, "allows", return_value=False):
            self.assertEqual(self.asks("procurar", {"quem": "u-ana", "nome": "Geladeira"})[0], 502)

    def test_o_chrome_json_acompanha(self):
        file = os.path.join(S.SHARE_DIR, "correria", "chrome.json")
        S.publish_chrome()
        self.assertEqual(len(S.read_json(file)["nota"]), 1)
        self.correct("/api/emails/mudar", {"recebe": ["person.ana", "person.beto"]})
        S.note_changed()
        self.assertEqual(len(S.read_json(file)["nota"]), 2)
        with mock.patch.object(S, "publish_chrome") as p:
            S.note_changed()
        p.assert_not_called()


if __name__ == "__main__":
    unittest.main()
