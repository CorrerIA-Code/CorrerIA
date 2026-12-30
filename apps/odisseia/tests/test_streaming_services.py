"""OdisseIA: os nomes das assinaturas que o GerencIA manda (um de mentira, com a chave) viram os streamings marcados, o que a pessoa decide manda, e
um título do Quero ver que entra num deles avisa uma vez, no Horário. Tudo inventado (Ana e Beto); o hoje é 24/11/2026."""
import datetime
import json
import os
import threading
import unittest
from datetime import datetime as DT
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock

from tests import support, test_leaving_soon as SAEM
from tests.support import S

from ai import tools_odisseia as F
from integrations import streaming_services as ST

R = S.R
TODAY, ANA, BETO = support.TODAY[:10], "person.ana", "person.beto"
tit = SAEM.tit
AS_10 = DT.fromisoformat(TODAY + "T10:00:00")


def where(*signs, free_of_charge=(), rent=()):
    return {"assinatura": list(signs), "gratis": list(free_of_charge), "alugar": list(rent), "comprar": []}


class FakeGerencia:
    """O GerencIA de mentira: só a rota das assinaturas, com a chave."""

    def __init__(self):
        self.names, self.status, self.requests, self.body = [], 200, [], None
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                owner.requests.append((self.path, self.headers.get("X-App")))
                st = owner.status if self.headers.get("Authorization") == "Bearer chave-de-teste" else 401
                b = owner.body if owner.body is not None else json.dumps({"versao": "1.203.0", "assinaturas": owner.names}).encode()
                self.send_response(st)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def publish(self, **more):
        os.makedirs(os.path.dirname(S.GERENCIA_FILE), exist_ok=True)
        with open(S.GERENCIA_FILE, "w", encoding="utf-8") as f:
            json.dump(dict({"app": "gerencia", "url": self.url, "ip_url": None, "chave": "chave-de-teste", "assinaturas": "/api/integracao/assinaturas"}, **more), f)

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class Names(unittest.TestCase):
    def test_o_nome_da_assinatura_diz_o_servico(self):
        one = lambda n: ST.from_subscriptions([n], ["Reserva Imovision", "Plex"])  # noqa: E731
        for name, service in (("Netflix Premium", "Netflix"), ("NETFLIX", "Netflix"), ("Amazon Prime", "Prime Video"), ("Prime", "Prime Video"), ("HBO Max", "HBO Max"), ("Max", "HBO Max"),
                              ("Plano Max anual", "HBO Max"), ("Disney+", "Disney+"), ("Disney Plus Padrão com Anúncios", "Disney+"), ("Globo Play", "Globoplay"), ("Apple One", "Apple TV+"),
                              ("Paramount Plus", "Paramount+"), ("Claro tv+ streaming", "Claro tv+"), ("Reserva Imovision mensal", "Reserva Imovision")):
            self.assertEqual(one(name), [service], name)
        for name in ("Claude Max", "iPhone 17 Pro Max", "Spotify Família", "Prime Gaming", "Academia do Beto", "", None):
            self.assertEqual(one(name), [], name)
        self.assertEqual(one("Combo Disney+ e HBO Max"), ["Disney+", "HBO Max"])

    def test_um_nome_so_para_o_mesmo_servico(self):
        t = R.clean_title(tit(1, "filme", "Rio Lua", plataforma="Apple TV", onde=where("Apple TV", "Claro video", "Netflix", rent=["Apple TV"])))
        self.assertEqual(t["onde"]["assinatura"], ["Apple TV+", "Claro tv+", "Netflix"])
        self.assertEqual((t["onde"]["alugar"], t["plataforma"]), (["Apple TV"], "Apple TV+"), "para alugar, a Apple TV é a loja")
        t2 = R.clean_title(tit(2, "serie", "Torre", plataforma="Max", onde=where("Amazon Prime Video with Ads", "Star Plus", "Netflix Standard with Ads", rent=["Claro video"])))
        self.assertEqual((t2["onde"]["assinatura"], t2["onde"]["alugar"], t2["plataforma"]), (["Prime Video", "Disney+", "Netflix"], ["Claro video"], "HBO Max"))
        R.apply_details(t, {"onde": where("Paramount Plus Premium")}, support.TODAY)
        self.assertEqual(t["onde"]["assinatura"], ["Paramount+"])

    def test_limpar(self):
        self.assertEqual(ST.clear_decisions({"Netflix": True, " Max ": False, "": True, "MUBI": "sim"}), {"Netflix": True, "HBO Max": False})
        self.assertEqual(ST.clear_decisions([1]), {})
        self.assertEqual(ST.clean_names(["Netflix", 7, " ", "Netflix"]), ["Netflix"])
        self.assertEqual(ST.clean_names("Netflix"), [])


class Base(SAEM.Base):
    def setUp(self):
        super().setUp()
        self.g = FakeGerencia()
        self.addCleanup(self.g.close)
        S.GERENCIA_FAILURE["dito"] = False

    def of_home(self):
        return ST.of_home(S.read()["ajustes"])

    def state(self):
        return self.ask_for("GET", "/api/estado")[1]


class FromGerencia(Base):
    def test_ja_vem_marcados_e_a_pessoa_manda(self):
        self.home(tit(1, "filme", "Rio Lua", onde=where("Univer Vídeo", free_of_charge=["Pluto TV"])))
        self.assertFalse(S.gerencia_return(), "sem o arquivo do GerencIA, nada muda")
        self.assertEqual(self.state()["streamings"], [*ST.known(), "Pluto TV", "Univer Vídeo"], "os conhecidos do Brasil e os dos títulos da casa")
        self.g.publish()
        self.g.names = ["Netflix Premium", "HBO Max", "Spotify", "Univer Vídeo", 7]
        self.assertTrue(S.gerencia_return())
        self.assertEqual(self.g.requests, [("/api/integracao/assinaturas", "OdisseIA")])
        a = self.state()["ajustes"]
        self.assertEqual((a["servicos_gerencia"], a["servicos"], self.of_home()), (["Netflix", "HBO Max", "Univer Vídeo"], {}, ["Netflix", "HBO Max", "Univer Vídeo"]))
        self.assertNotIn("Spotify", S.DATABASE.text("dados"), "o que não é streaming nem fica guardado")
        self.assertFalse(S.gerencia_return(), "a mesma leitura não grava de novo")
        self.ask_for("POST", "/api/ajustes", {"servicos": {"Netflix": False, "Prime Video": True, "HBO Max": True}})
        self.assertEqual(S.read()["ajustes"]["servicos"], {"Netflix": False, "Prime Video": True}, "só o que difere do GerencIA é decisão")
        self.assertEqual(self.of_home(), ["Prime Video", "HBO Max", "Univer Vídeo"])
        self.g.names = ["Netflix Premium", "Disney+"]
        S.gerencia_return()
        self.assertEqual(self.of_home(), ["Prime Video", "Disney+"], "a nova entra marcada, a cancelada sai, e a decisão fica")
        self.ask_for("POST", "/api/ajustes", {"servicos": {"Netflix": True, "Prime Video": False}})
        self.assertEqual((S.read()["ajustes"]["servicos"], self.of_home()), ({}, ["Netflix", "Disney+"]), "voltou ao que o GerencIA diz")
        for crooked in ({}, [], {"Netflix": "sim"}, {" ": True}):
            self.assertEqual(self.ask_for("POST", "/api/ajustes", {"servicos": crooked})[0], 400)

    def test_fechado_vale_a_ultima_leitura(self):
        self.g.publish()
        self.g.names = ["Netflix"]
        S.gerencia_return()
        for line_break in ({"status": 401}, {"status": 503}, {"status": 200, "body": b"<html>"}, {"status": 200, "body": b'{"assinaturas": 3}'}, {"status": 200, "body": b"[]"}):
            self.g.__dict__.update(line_break)
            with mock.patch.object(S, "log") as log:
                S.GERENCIA_FAILURE["dito"] = False
                self.assertEqual((S.gerencia_return(), S.gerencia_return()), (False, False), line_break)
                self.assertEqual(log.call_count, 1, "um aviso só no registro")
            self.assertEqual(self.of_home(), ["Netflix"], line_break)
        self.g.publish(url="http://127.0.0.1:9", ip_url=self.g.url)
        self.g.__dict__.update(status=200, body=None, names=["Disney+"])
        self.assertTrue(S.gerencia_return(), "o segundo endereço vale")
        for without in ({"assinaturas": None}, {"assinaturas": "http://fora/x"}, {"chave": ""}, {"url": None}):
            self.g.publish(**without)
            self.g.requests.clear()
            self.assertEqual((S.gerencia_return(), self.g.requests), (False, []), "um GerencIA de antes da 1.203.0, ou um arquivo torto")
        self.assertEqual(self.of_home(), ["Disney+"])

    def test_os_dados_que_nao_abriram_ficam_como_estao(self):
        self.g.publish()
        self.g.names = ["Netflix"]
        with open(S.DATABASE.file, "w", encoding="utf-8") as f:
            f.write("{quebrado")
        self.assertFalse(S.gerencia_return())
        self.assertEqual(S.entered_back(AS_10), 0)

    def test_o_laco_nunca_para(self):
        class End(Exception):
            pass
        with mock.patch.object(S.time, "sleep", side_effect=[None, End]), mock.patch.object(S, "gerencia_return", side_effect=ValueError("oi")), mock.patch("services.streaming_list.refresh"), \
                mock.patch.object(S, "entered_back") as back, mock.patch.object(S, "log") as log:
            with self.assertRaises(End):
                S.streamings_loop()
        self.assertEqual((back.call_count, log.call_count), (1, 1))


class Entered(Base):
    """O aviso de um título do Quero ver que entra num streaming da casa."""

    def item_list(self, *title_list, **settings):
        return self.home(*title_list, **dict({"ser_aviso": True, "ser_para": [ANA], "quem": True, "servicos": {"Netflix": True, "HBO Max": True}}, **settings))

    def enters(self, i, *service_list):
        d = S.read()
        next(t for t in d["titulos"] if t["id"] == f"t0000d{i:03d}")["onde"] = dict(where(*service_list), link="")
        S.save_titles(d)

    def msgs(self):
        return [(x[1], x[2]) for x in S.NOTICES.sent]

    def test_uma_vez_por_titulo_e_streaming(self):
        self.item_list(tit(1, "filme", "Rio Lua", onde=where("Netflix")), tit(2, "serie", "Torre"), tit(3, "filme", "Do Beto", quem=[BETO]), tit(4, "filme", "Já visto", situacao="visto"), tit(5, "jogo", "Ilha Azul"))
        self.assertEqual((S.entered_back(AS_10), self.msgs()), (0, []), "a primeira leitura não avisa nada")
        for i in (2, 3, 4):
            self.enters(i, "Netflix", "MUBI")
        self.assertEqual(S.entered_back(DT.fromisoformat(TODAY + "T09:50:00")), 0, "antes do Horário, só anota")
        self.assertEqual(S.entered_back(AS_10), 1)
        self.assertEqual(self.msgs(), [("OdisseIA · 🍿 Dá para ver agora", "Torre: Netflix")], "só o streaming da casa, só o que é da Ana")
        self.enters(2, "Netflix", "HBO Max")
        self.enters(1, "Netflix", "HBO Max")
        self.assertEqual(S.entered_back(AS_10 + datetime.timedelta(minutes=30)), 0, "um aviso por dia")
        tomorrow = AS_10 + datetime.timedelta(days=1)
        self.assertEqual(S.entered_back(tomorrow), 1)
        self.assertEqual(self.msgs()[-1], ("OdisseIA · 🍿 Dá para ver agora: 2 títulos", "Rio Lua: HBO Max\nTorre: HBO Max"))
        self.enters(2)
        S.entered_back(tomorrow)
        self.enters(2, "Netflix")
        self.assertEqual(S.entered_back(tomorrow + datetime.timedelta(days=1)), 0, "saiu e voltou: já avisou uma vez")

    def test_o_que_entra_de_noite_espera_o_dia_seguinte(self):
        self.item_list(tit(1, "filme", "Rio Lua"))
        S.entered_back(AS_10)
        self.enters(1, "Netflix")
        self.assertEqual(S.entered_back(DT.fromisoformat(TODAY + "T23:40:00")), 0)
        self.assertEqual(S.entered_back(AS_10 + datetime.timedelta(days=1)), 1)

    def test_o_streaming_que_acabou_de_ser_marcado_so_anota(self):
        self.item_list(tit(1, "filme", "Rio Lua", onde=where("Prime Video")), tit(2, "filme", "Torre"))
        S.entered_back(AS_10)
        self.ask_for("POST", "/api/ajustes", {"servicos": {"Prime Video": True}})
        self.assertEqual((S.entered_back(AS_10), self.msgs()), (0, []), "marcar o Prime não avisa tudo o que já estava lá")
        self.enters(2, "Prime Video")
        self.assertEqual(S.entered_back(AS_10), 1)
        self.assertEqual(self.msgs()[0][1], "Torre: Prime Video")

    def test_desligado_ou_sem_ninguem_so_anota(self):
        for setting in ({"ser_aviso": False}, {"ser_para": []}, {"servicos": {}}):
            S.NOTICES.sent.clear()
            self.item_list(tit(1, "filme", "Rio Lua"), **setting)
            S.entered_back(AS_10)
            self.enters(1, "Netflix")
            self.assertEqual(S.entered_back(AS_10), 0)
            d = S.read()
            d["ajustes"].update(ser_aviso=True, ser_para=[ANA], servicos={"Netflix": True, "HBO Max": True})
            S.save_titles(d)
            self.assertEqual((S.entered_back(AS_10), self.msgs()), (0, []), f"ligar depois não traz o de antes: {setting}")
            os.remove(S.ENTERED_FILE)

    def test_sem_celular_a_fila_fica_e_o_que_saiu_nao_avisa(self):
        self.item_list(tit(1, "filme", "Rio Lua"), tit(2, "filme", "Torre"), ser_para=[BETO])
        S.entered_back(AS_10)
        self.enters(1, "Netflix")
        self.enters(2, "Netflix")
        self.assertEqual(S.entered_back(AS_10), 0, "o Beto não tem celular")
        self.assertEqual(sorted(S.entered_read()["fila"]), ["t0000d001", "t0000d002"])
        d = S.read()
        d["ajustes"]["ser_para"] = [ANA]
        d["titulos"][1]["situacao"] = "visto"
        S.save_titles(d)
        with mock.patch.object(S.NOTICES, "people_list", side_effect=ValueError("sem o Home Assistant")):
            self.assertEqual(S.entered_back(AS_10), 0)
        self.assertEqual(S.entered_back(AS_10), 1)
        self.assertEqual(self.msgs(), [("OdisseIA · 🍿 Dá para ver agora", "Rio Lua: Netflix")])

    def test_texto_e_memoria_torta(self):
        t = S.entered_text([(f"Filme {i}", ["Netflix", "HBO Max"]) for i in range(9)])
        self.assertEqual((t["title"], t["message"].split("\n")[0], t["message"].split("\n")[-1]), ("🍿 Dá para ver agora: 9 títulos", "Filme 0: Netflix e HBO Max", "e mais 3"))
        for crooked in ("[]", "{", '{"casa": 3, "vistos": [], "fila": {"t1": 4}}'):
            with open(S.ENTERED_FILE, "w", encoding="utf-8") as f:
                f.write(crooked)
            self.assertEqual(S.entered_read(), {"casa": [], "vistos": {}, "fila": {}, "dia": ""})

    def test_pelas_opcoes(self):
        st, r = self.ask_for("POST", "/api/ajustes", {"ser_aviso": True, "ser_hora": "20:30", "ser_para": [ANA]})
        self.assertEqual((st, r["ajustes"]["ser_hora"], r["ajustes"]["ser_para"]), (200, "20:30", [ANA]))
        self.assertEqual(len(self.ask_for("GET", "/api/novidades/pessoas")[1]["pessoas"]), 2)
        self.assertEqual(self.ask_for("POST", "/api/avisos", {"acao": "testar", "qual": "ser"}), (200, {"celulares": 1}))
        self.assertEqual(self.msgs()[-1], ("OdisseIA · 🍿 Dá para ver agora", "Filme de exemplo: Netflix"))
        with mock.patch.object(S.NOTICES, "submit", return_value=0):
            self.assertIn("não aceitou", self.ask_for("POST", "/api/avisos", {"acao": "testar", "qual": "ser"})[1]["erro"])


class Tools(Base):
    def uses(self, name, **a):
        return S.use_tool({"nome": name, "argumentos": a})["texto"]

    def test_as_mesmas_coisas_pelo_correria(self):
        self.home(tit(1, "filme", "Rio Lua", onde=where("Netflix", "MUBI")), tit(2, "filme", "Torre", onde=where("HBO Max", rent=["Netflix"])), tit(3, "serie", "Mar Alto", onde=where(free_of_charge=["Pluto TV"])),
                  tit(4, "jogo", "Ilha Azul"), tit(5, "livro", "O Farol"))
        self.assertIn("Torre", self.uses("sugerir", quantos=10), "sem nenhum marcado, tudo como antes")
        with self.assertRaisesRegex(F.ToolError, "Nenhum streaming da casa marcado"):
            self.uses("buscar", da_para_ver_agora=True)
        self.assertNotIn("Nos streamings da casa", self.uses("ver", titulo="Torre"))
        self.assertIn("Prime Video marcado nos streamings da casa; Netflix marcado", self.uses("mudar_opcoes", marcar_streamings=["amazon prime video", "netflix"]))
        op = json.loads(self.uses("opcoes"))
        self.assertEqual((op["streamings_da_casa"], op["streamings_do_gerencia"], op["avisar_quando_entra"], op["avisar_antes_de_sair"]), (["Netflix", "Prime Video"], [], False, False))
        txt = self.uses("sugerir", quantos=10)
        self.assertEqual([n for n in ("Rio Lua", "Torre", "Mar Alto", "Ilha Azul", "O Farol") if n in txt], ["Rio Lua", "Ilha Azul", "O Farol"], "o jogo e o livro não têm streaming: continuam")
        self.assertIn("Torre", self.uses("sugerir", servico="max"), "pedindo um serviço, vale ele")
        self.assertIn("só nos streamings da casa (Netflix, Prime Video)", self.uses("sugerir", tipo="serie"))
        txt = self.uses("buscar", da_para_ver_agora=True)
        self.assertTrue(txt.startswith("1 títulos:") and "assinatura: Netflix, MUBI" in txt, txt)
        self.assertIn("Nos streamings da casa: Netflix.", self.uses("ver", titulo="Rio Lua"))
        self.assertIn("Nos streamings da casa: em nenhum.", self.uses("ver", titulo="Torre"))
        self.assertIn("desmarcado", self.uses("mudar_opcoes", desmarcar_streamings=["prime"], avisar_quando_entra=True))
        self.assertEqual((self.of_home(), S.read()["ajustes"]["ser_aviso"]), (["Netflix"], True))
        with self.assertRaisesRegex(F.ToolError, "Não conheço o streaming «Rádio Lua». Os que dá para marcar: Netflix, "):
            self.uses("mudar_opcoes", marcar_streamings=["Rádio Lua"])


if __name__ == "__main__":
    unittest.main()
