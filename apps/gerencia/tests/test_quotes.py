"""Cotações da B3 pela brapi: o stock_quotes.py e as partes do server.py (a chave em /data/brapi.json, o estado para a tela, atualizar agora e sozinho) e
as ferramentas do CorrerIA. A brapi é de mentira; papéis, preços e a chave inventados."""
import json
import os
import stat
import unittest
from datetime import date, datetime
import unittest.mock as mock

from tests.base import FakeServer, import_server
S = import_server()
from tests.test_integration import data as dados_base  # noqa: E402
from integrations import stock_quotes as C  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

KEY = "chave-de-teste-abcd"


def role(iid, ticker, qty_count, value=0):
    return {"id": iid, "nome": ticker, "banco": "", "tipo": "acoes", "valor": value, "data_valor": "2026-01-01", "indexador": "estimado", "taxa": 10,
            "liquidez": "diaria", "titular": "meu", "ticker": ticker, "qtd": qty_count}


class Base(unittest.TestCase):
    def setUp(self):
        self.price_values = {"BOLA3": 10.5, "CASA11": 100}
        self.status, self.used = {}, 0

        def route(t):
            def f(h, body):
                if h.headers.get("Authorization") != f"Bearer {KEY}":
                    return 401, {"error": True}
                if t in self.status:
                    return self.status[t], {"error": True}
                self.used += 1
                end, quota = h.end_headers, {"RateLimit-Limit": "1000", "RateLimit-Remaining": str(1000 - self.used), "RateLimit-Reset": str(20 * 86400)}
                h.end_headers = lambda: ([h.send_header(k, v) for k, v in quota.items()], end())
                return 200, {"results": [{"symbol": t, "longName": f"Empresa {t}", "regularMarketPrice": self.price_values[t], "regularMarketTime": "2026-11-13T20:07:00.000Z"}]}
            return f
        self.brapi = FakeServer({f"/quote/{t}": route(t) for t in ("BOLA3", "CASA11", "BBAS3", "RUIM3")})
        self.addCleanup(self.brapi.close)
        self.price_values.update(BBAS3=20, RUIM3="x")
        p = mock.patch.object(C, "BASE", self.brapi.url)
        p.start()
        self.addCleanup(p.stop)
        if os.path.exists(S.BRAPI_FILE):
            os.remove(S.BRAPI_FILE)
        self.addCleanup(lambda: os.path.exists(S.BRAPI_FILE) and os.remove(S.BRAPI_FILE))
        before = S.load()  # o servidor é um só para todos os testes: no fim, os dados voltam a ser os de antes
        self.addCleanup(lambda: S.save(before, version=False))
        d = dados_base()
        d["investimentos"] = [role("i1", "BOLA3", 100), role("i2", "casa11", "2,5", 7), role("i3", "BOLA3", 1),
                              {"id": "i4", "nome": "CDB", "tipo": "cdb", "valor": 500, "data_valor": "2026-01-01", "indexador": "cdi_pct", "taxa": 100}]
        S.save(d, version=False)


class TestModule(Base):
    def test_codigo_e_quantidade(self):
        self.assertEqual([C.clean_ticker(x) for x in (" petr4 ", "MXRF11", "PETR4F", "bova-11", "AAPL34", "oi", "1234", "", None, "TOOLONGXX1")],
                         ["PETR4", "MXRF11", "PETR4", "BOVA11", "AAPL34", "", "", "", "", ""])
        self.assertEqual([C.quantity(x) for x in (10, "2,5", "3.25", 0, -1, "x", None, True, 1e12)], [10.0, 2.5, 3.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

    def test_cotacao_e_os_erros(self):
        self.assertEqual(C.quote("bola3", KEY), {"preco": 10.5, "em": "2026-11-13T20:07:00", "nome": "Empresa BOLA3"})
        self.assertEqual(self.brapi.requests[-1][1], "/quote/BOLA3", "a chave não vai no endereço")
        for t, tok, status, sentence, fatal in (("BOLA3", "errada", None, "recusou a chave", True), ("BOLA3", KEY, 429, "limite de consultas", True),
                                             ("BOLA3", KEY, 404, "não foi encontrado", False), ("BOLA3", KEY, 500, "erro (500)", False),
                                             ("RUIM3", KEY, None, "não trouxe o preço", False), ("??", KEY, None, "não parece um código", False)):
            self.status = {t: status} if status else {}
            with self.assertRaises(C.Err) as cm:
                C.quote(t, tok)
            self.assertIn(sentence, str(cm.exception))
            self.assertEqual(cm.exception.fatal, fatal, sentence)
        with self.assertRaises(C.Err) as cm:
            C.quote("BOLA3", KEY, base="http://127.0.0.1:9/brapi", timeout=2)
        self.assertEqual((str(cm.exception), cm.exception.fatal), ("Sem resposta da brapi.", True))

    def test_papeis_e_aplicar(self):
        d = S.load()
        self.assertEqual([(i["id"], t, q) for i, t, q in C.papers(d)], [("i1", "BOLA3", 100.0), ("i2", "CASA11", 2.5), ("i3", "BOLA3", 1.0)])
        self.assertEqual(C.apply(d, {"BOLA3": {"preco": 10.5, "em": "x"}}, "2026-11-15"), 2)
        i1, i2 = d["investimentos"][0], d["investimentos"][1]
        self.assertEqual((i1["valor"], i1["data_valor"], i1["cotacao"]), (1050.0, "2026-11-15", {"preco": 10.5, "em": "x"}))
        self.assertEqual((i2["valor"], i2["data_valor"]), (7, "2026-01-01"), "sem o preço dele, fica como estava")
        self.assertEqual(C.apply(d, {"BOLA3": {"preco": 10.5, "em": "x"}}, "2026-11-15"), 0, "nada mudou: nada a gravar")


class TestServer(Base):
    def test_sem_chave(self):
        self.assertEqual(S.quotes_state(), {"tem": False, "fim": "", "atualizado_em": "", "erro": "", "papeis": 3})
        self.assertFalse(S.live_quotes())
        with self.assertRaisesRegex(ValueError, "Ponha a chave"):
            S.refresh_quotes()
        for tok in ("", "curta", "com espaço no meio", "x" * 201):
            with self.assertRaisesRegex(ValueError, "Cole a chave"):
                S.change_quotes({"token": tok})
        with self.assertRaisesRegex(ValueError, "recusou a chave. A chave não foi guardada"):
            S.change_quotes({"token": "chave-errada-1234"})
        self.assertFalse(os.path.exists(S.BRAPI_FILE))

    def test_apagar_a_chave_durante_a_atualizacao(self):
        """Os preços demoram a chegar: a chave apagada nesse meio tempo voltava a ser guardada no fim."""
        S.change_quotes({"token": KEY})
        asked = C.quote

        def slow(*a, **k):
            S.change_quotes({"apagar": True})
            return asked(*a, **k)
        with mock.patch.object(C, "quote", slow):
            S.refresh_quotes()
        self.assertFalse(S.quotes_state()["tem"])

    def test_guardar_a_chave_atualiza_os_papeis(self):
        rev = S.load()["rev"]
        e = S.change_quotes({"token": f" {KEY} "})
        self.assertEqual((e["tem"], e["fim"], e["erro"], e["papeis"]), (True, "••••abcd", "", 3))
        self.assertTrue(e["atualizado_em"])
        self.assertNotIn(KEY, json.dumps(e), "a chave não volta para a tela")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(S.BRAPI_FILE).st_mode), 0o600)
        d = S.load()
        today = date.today().isoformat()
        self.assertEqual([(i["valor"], i["data_valor"]) for i in d["investimentos"]], [(1050.0, today), (250.0, today), (10.5, today), (500, "2026-01-01")])
        self.assertGreater(d["rev"], rev, "a tela vê a mudança pelo /api/rev")
        self.assertNotIn(KEY, json.dumps(d), "a chave fica fora dos dados (e das exportações)")
        self.assertEqual(len([p for p in self.brapi.requests if p[1] == "/quote/BOLA3"]), 2, "um pedido por código (a conferência e a atualização)")
        # um papel que a bolsa não conhece não para os outros; a chave recusada ou o limite, sim
        self.status = {"BOLA3": 404}
        self.price_values["CASA11"] = 110
        e = S.change_quotes({"atualizar": True})
        self.assertEqual(e["erro"], "BOLA3 não foi encontrado na B3.")
        self.assertEqual(S.load()["investimentos"][1]["valor"], 275.0)
        self.status = {"BOLA3": 429}
        self.price_values["CASA11"] = 120
        self.assertIn("limite de consultas", S.refresh_quotes()["erro"])
        self.assertEqual(S.load()["investimentos"][1]["valor"], 275.0, "parou no limite: o resto fica para a próxima")
        self.assertEqual(S.change_quotes({"apagar": True})["tem"], False)

    def test_do_41o_codigo_em_diante_o_valor_tambem_muda(self):
        codes = [f"AB{chr(65 + k // 26)}{chr(65 + k % 26)}3" for k in range(60)]
        d = S.load()
        d["investimentos"] = [role(f"p{k}", t, 10) for k, t in enumerate(codes)]
        S.save(d, version=False)
        with open(S.BRAPI_FILE, "w", encoding="utf-8") as f:
            json.dump({"token": KEY}, f)
        with mock.patch.object(C, "quote", side_effect=lambda t, tok, quota: {"preco": 5, "em": "x"}):
            S.refresh_quotes(25)
            first = S.quotes_state()["dias"]
            self.assertEqual((first[0], first[-1]["em"]), ({"codigo": codes[25], "em": "2026-01-01"}, date.today().isoformat()), "a tela diz o dia de cada um, o mais velho primeiro")
            S.refresh_quotes(25)
            S.refresh_quotes(10)
        self.assertEqual({i["valor"] for i in S.load()["investimentos"]}, {50}, "em três vezes, os 60")

    def test_na_hora_de_6_em_6_horas_nos_dias_de_semana(self):
        S._brapi_write({"token": KEY})
        friday, saturday = datetime(2026, 11, 13, 12, 0), datetime(2026, 11, 14, 12, 0)
        self.assertTrue(S.live_quotes(saturday), "nunca atualizou: atualiza, mesmo no sábado")
        S._brapi_write({"token": KEY, "em": "2026-11-13T07:00:00"})
        self.assertFalse(S.live_quotes(friday), "há 5 horas")
        self.assertTrue(S.live_quotes(datetime(2026, 11, 13, 13, 1)))
        self.assertFalse(S.live_quotes(saturday), "fim de semana: a bolsa está fechada")
        d = S.load()
        d["investimentos"] = d["investimentos"][3:]
        S.save(d, version=False)
        self.assertFalse(S.live_quotes(datetime(2026, 11, 13, 13, 1)), "sem papel com código, nada a buscar")
        S.change_quotes({"token": KEY})
        self.assertEqual([p[1] for p in self.brapi.requests], ["/quote/BBAS3"], "sem papel da casa, a conferência usa um qualquer; nada a atualizar")
        with open(S.BRAPI_FILE, "w", encoding="utf-8") as f:
            f.write("[1]")
        self.assertEqual(S._brapi_read(), {})
        with mock.patch.object(S, "refresh_quotes", side_effect=RuntimeError("x")):
            S.quotes_without_error()

    def test_rotas(self):
        from tests.base import Server
        s = Server(env={"GERENCIA_BRAPI": self.brapi.url})
        self.addCleanup(s.stop)
        self.assertEqual(s.get("/api/cotacoes")[2]["tem"], False)
        st, _, r = s.post("/api/cotacoes", {"token": "x"})
        self.assertEqual((st, r), (400, {"erro": "Cole a chave da brapi (o token do painel dela)."}))
        st, _, r = s.post("/api/cotacoes", {"token": KEY})
        self.assertEqual((st, r["fim"]), (200, "••••abcd"))


class TestTools(Base):
    def test_cadastrar_e_mudar_a_quantidade(self):
        d = S.load()
        today = date(2026, 11, 15)
        t, changed = F.call_fn("novo_investimento", {"nome": "Bola", "tipo": "acoes", "codigo": "bola3", "quantidade": 50}, d, today)
        self.assertTrue(changed)
        self.assertIn("50 de BOLA3 (o valor acompanha a cotação", t)
        new_item = d["investimentos"][-1]
        self.assertEqual((new_item["ticker"], new_item["qtd"], new_item["valor"]), ("BOLA3", 50.0, 0))
        for args, error in (({"nome": "x", "tipo": "acoes", "codigo": "??", "quantidade": 1}, "codigo:"), ({"nome": "x", "tipo": "acoes", "codigo": "BOLA3"}, "juntos"),
                           ({"nome": "x", "tipo": "acoes", "quantidade": 3}, "juntos"), ({"nome": "x", "tipo": "cdb"}, "Falta o valor")):
            with self.assertRaisesRegex(definitions.ToolError, error):
                F.call_fn("novo_investimento", args, d, today)
        self.assertIn("O valor entra na próxima atualização", F.call_fn("atualizar_investimento", {"id": new_item["id"], "quantidade": 60}, d, today)[0])
        C.apply(d, {"BOLA3": {"preco": 10.5, "em": "x"}}, today.isoformat())
        t = F.call_fn("atualizar_investimento", {"id": new_item["id"], "quantidade": 80}, d, today)[0]
        self.assertEqual(t, "Atualizado: Bola: 80 de BOLA3 a R$ 10,50 = R$ 840,00 (antes R$ 630,00).")
        self.assertEqual((new_item["qtd"], new_item["valor"]), (80.0, 840.0))
        for args, error in (({"id": "i4", "quantidade": 2}, "não tem código"), ({"id": new_item["id"], "quantidade": 0}, "maior que zero"),
                           ({"id": new_item["id"], "quantidade": 2, "saldo": 1}, "Mande um só")):
            with self.assertRaisesRegex(definitions.ToolError, error):
                F.call_fn("atualizar_investimento", args, d, today)
        item_list = json.loads(F.call_fn("investimentos", {}, d, today)[0])["investimentos"]
        it = next(x for x in item_list if x["id"] == new_item["id"])
        self.assertEqual((it["codigo"], it["quantidade"], it["cotacao"]), ("BOLA3", 80.0, 10.5))
        self.assertNotIn("codigo", next(x for x in item_list if x["id"] == "i4"))

    def test_pela_ia_o_aporte_o_resgate_e_a_transferencia_mudam_a_quantidade(self):
        today = date(2026, 11, 15)
        paper = dict(role("i1", "BOLA3", 100, 1000), data_valor="2026-11-15", indexador="parado", cotacao={"preco": 10, "em": "x"})
        d = {"bancos": [], "investimentos": [paper, dict(role("i2", "", 0, 500), tipo="cdb", data_valor="2026-11-15", indexador="parado")], "indices": {}, "ajustes": {}}
        use = lambda name, **a: F.call_fn(name, a, d, today)[0]  # noqa: E731
        self.assertIn("a quantidade foi de 100 para 150 de BOLA3", use("atualizar_investimento", id="i1", aporte=500))
        use("atualizar_investimento", id="i1", resgate=250)
        self.assertEqual((paper["valor"], paper["qtd"]), (1250, 125))
        use("transferir_investimento", de="i2", para="i1", valor=100)
        self.assertEqual((paper["valor"], paper["qtd"]), (1350, 135))
        C.apply(d, {"BOLA3": {"preco": 10, "em": "y"}}, "2026-11-16")
        self.assertEqual(paper["valor"], 1350, "a cotação seguinte desfazia tudo")
        self.assertNotIn("quantidade", use("atualizar_investimento", id="i1", saldo=1400))
        self.assertEqual(paper["qtd"], 135, "o saldo é o preço de hoje: quanto se tem não muda")
        use("transferir_investimento", de="i1", para="i2", tudo=True)
        self.assertEqual((paper["valor"], paper["qtd"]), (0, 0))

    def test_pelo_correria_o_papel_novo_ja_busca_a_cotacao(self):
        S._brapi_write({"token": KEY})
        sent_posts = []
        with mock.patch.object(S.threading, "Thread", lambda *a, **k: mock.Mock(start=lambda: k.get("target") is S.quotes_without_error and sent_posts.append(k["target"]))):
            S.use_tool({"nome": "novo_investimento", "argumentos": {"nome": "Casa", "tipo": "acoes", "codigo": "CASA11", "quantidade": 3}, "cliente": "Claude"})
            S.use_tool({"nome": "investimentos", "argumentos": {}, "cliente": "Claude"})
        self.assertEqual(sent_posts, [S.quotes_without_error])

    def test_ferramenta_cotas_expoe_b3_para_correria(self):
        without = json.loads(S.use_tool({"nome": "cotas", "argumentos": {}, "cliente": "CorrerIA"})["texto"])
        self.assertEqual(without, {"app": "GerencIA", "apis": []})
        S.change_quotes({"token": KEY})
        with_ = json.loads(S.use_tool({"nome": "cotas", "argumentos": {}, "cliente": "CorrerIA"})["texto"])
        self.assertEqual(with_["app"], "GerencIA")
        self.assertEqual(len(with_["apis"]), 1)
        api_b3 = with_["apis"][0]
        self.assertIn("B3", api_b3["nome"])
        self.assertEqual(api_b3["periodo"], "mes")
        self.assertGreaterEqual(api_b3["usadas"], 1)
        self.assertEqual((api_b3["limite"], api_b3["restam"], api_b3["real"]), (1000, 1000 - api_b3["usadas"], True))
        with mock.patch.object(C, "read_quota", lambda headers, now=None: {}):
            S.change_quotes({"token": KEY})
        self.assertEqual(json.loads(S.use_tool({"nome": "cotas", "argumentos": {}, "cliente": "CorrerIA"})["texto"])["apis"], [], "sem o limite dito pela brapi, nenhum número inventado")


class TestQuota(unittest.TestCase):
    """A cota do plano, pelo cabeçalho de cada resposta."""
    NOW = datetime(2027, 1, 5, 10)

    def read(self, limit, left, reset=None):
        return C.read_quota({k: v for k, v in (("RateLimit-Limit", limit), ("RateLimit-Remaining", left), ("RateLimit-Reset", reset)) if v is not None}, self.NOW)

    def test_what_the_header_says(self):
        self.assertEqual(self.read("1000", "940", str(10 * 86400)), {"limite": 1000, "restam": 940, "renova": "2027-01-15T10:00:00"})
        self.assertEqual(self.read("1000;w=2592000", " 0 ", str(int(datetime(2027, 1, 20).timestamp()))), {"limite": 1000, "restam": 0, "renova": "2027-01-20T00:00:00"}, "o próprio dia, em vez dos segundos")
        self.assertEqual(self.read("1000", "3", "60")["restam"], 3, "a cota que volta em um minuto ainda é a do plano")
        self.assertEqual(self.read("1000", "3"), {"limite": 1000, "restam": 3, "renova": ""})
        self.assertEqual(self.read("1000", "3", "99999999999999"), {"limite": 1000, "restam": 3, "renova": ""})
        for limit, left, reset in (("20", "19", "60"), (None, None, None), ("0", "0", None), ("x", "1", None), ("1000", None, None), ("10", "11", None), ("1" * 13, "1", None)):
            self.assertEqual(self.read(limit, left, reset), {}, f"{limit} {left} {reset}: a trava por minuto, ou nada que valha")

    def test_when_it_ends(self):
        self.assertEqual(C._over({"limite": 1000, "restam": 0, "renova": "2027-01-21T10:00:00"}), "O limite de consultas da brapi acabou. Volta em 21/01.")
        self.assertEqual(C._over({}), "O limite de consultas da brapi acabou.")
        self.assertIn("pediu um tempo", C._over({"limite": 1000, "restam": 500, "renova": ""}))

    def quota(self, **plan):
        return S._brapi_quota({"plano": {"limite": 1000, "restam": 400, "renova": "2027-01-15T10:00:00", **plan}, "cota": {"mes": S.now_iso()[:7], "usadas": 9}}, self.NOW)

    def test_the_quota_on_the_screen(self):
        self.assertEqual(self.quota(), {"usadas": 600, "limite": 1000, "restam": 400, "renova": "2027-01-15T10:00:00", "real": True})
        self.assertEqual(self.quota(renova="2027-01-05T09:00:00"), {"usadas": 0, "limite": 1000, "restam": 1000, "renova": "", "real": True}, "já voltou")
        for bad in ({"limite": None}, {"limite": 0, "restam": 0}, {"restam": 1001}, {"restam": True}, {"limite": "1000"}):
            self.assertEqual(self.quota(**bad), {"usadas": 9, "limite": None, "restam": None, "renova": "", "real": False}, bad)

    def test_a_short_quota_slows_down(self):
        pause = lambda codes, **plan: S._pace({"plano": {"limite": 1000, "restam": 1000, "renova": "2027-02-04T10:00:00", **plan}}, codes, self.NOW)[0].total_seconds() / 3600  # noqa: E731
        self.assertEqual((pause(5), pause(0)), (6, 6))
        self.assertAlmostEqual(pause(20), 30 * 24 / 49, msg="30 dias para 49 voltas")
        self.assertEqual(pause(20, restam=20), 720, "nenhuma consulta: espera a cota")
        self.assertEqual((pause(20, renova=""), S._pace({}, 40, self.NOW)[0].total_seconds() / 3600), (6, 6))

    def test_more_codes_than_the_quota_take_turns(self):
        plan = {"plano": {"limite": 1000, "restam": 50, "renova": "2027-01-15T10:00:00"}}
        pause, some = S._pace(plan, 120, self.NOW)
        self.assertEqual((pause.total_seconds() / 3600, some), (8, 1), "30 consultas em 10 dias: uma de 8 em 8 horas")
        pause, some = S._pace({"plano": {**plan["plano"], "restam": 220}}, 300, self.NOW)
        self.assertEqual((some, round(pause.total_seconds() / 3600, 1)), (5, 6), "200 consultas em 40 vezes: 5 de cada vez")
        self.assertEqual(S._in_turn({"vez": {"A": "2027-01-02", "B": "2027-01-01"}}, ["A", "B", "C", "B"]), ["C", "B", "A"], "o que nunca foi buscado e, depois, o mais velho")


if __name__ == "__main__":
    unittest.main()
