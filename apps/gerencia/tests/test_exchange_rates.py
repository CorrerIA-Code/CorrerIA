"""Câmbio do Banco Central: o exchange_rates.py (a PTAX de venda), a cotação guardada no server.py, a rota, a ferramenta cambio e o lancar com moeda. O Banco
Central é de mentira e as cotações, inventadas."""
import json
import os
import unittest
import urllib.parse
from datetime import date, datetime, timedelta
import unittest.mock as mock

from tests.base import FakeServer, import_server
S = import_server()
from tests.test_integration import data as dados_base  # noqa: E402
from integrations import exchange_rates as C  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402
from assistant import energy  # noqa: E402

ROUTE = "/CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)"
SALE = {"USD": 5.4321, "EUR": 5.9, "GBP": 6.8}
CURRENCIES = {k: {"valor": v, "data": "2026-11-27"} for k, v in SALE.items()}


class Base(unittest.TestCase):
    def setUp(self):
        self.outside = set()

        def route(h, body):
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query)
            code_id = q["@moeda"][0].strip("'")
            if code_id in self.outside:
                return 500, {}
            return 200, {"value": [{"cotacaoVenda": 1.0, "dataHoraCotacao": "2026-11-26 13:09:00.0", "tipoBoletim": "Fechamento"},
                                   {"cotacaoVenda": SALE[code_id], "dataHoraCotacao": "2026-11-27 13:04:25.3", "tipoBoletim": "Fechamento"},
                                   {"cotacaoVenda": 2.0, "dataHoraCotacao": "2026-11-27 10:04:00.0", "tipoBoletim": "Abertura"},
                                   {"cotacaoVenda": True, "dataHoraCotacao": "2026-11-28 10:00:00.0"}, "x"]}
        self.bc = FakeServer({ROUTE: route})
        self.addCleanup(self.bc.close)
        p = mock.patch.object(C, "BASE", self.bc.url)
        p.start()
        self.addCleanup(p.stop)
        if os.path.exists(S.EXCHANGE_FILE):
            os.remove(S.EXCHANGE_FILE)
        self.addCleanup(lambda: os.path.exists(S.EXCHANGE_FILE) and os.remove(S.EXCHANGE_FILE))


class TestModule(Base):
    def test_ptax_o_boletim_mais_recente(self):
        self.assertEqual(C.ptax("EUR", date(2026, 11, 28)), (5.9, "2026-11-27"))
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.bc.requests[-1][1]).query)
        self.assertEqual((q["@moeda"], q["@dataInicial"], q["@dataFinalCotacao"], q["$format"]), (["'EUR'"], ["'11-18-2026'"], ["'11-28-2026'"], ["json"]))
        self.assertEqual(C.every_one(date(2026, 11, 28)), CURRENCIES)
        self.outside = {"GBP"}
        self.assertEqual(sorted(C.every_one()), ["EUR", "USD"])
        for bad in ({}, {"value": []}, {"value": [{"cotacaoVenda": 0, "dataHoraCotacao": "2026-11-27 13:00"}]}, []):
            with self.assertRaises(C.Err):
                C.from_answer(bad)
        with self.assertRaises(C.Err):
            C.ptax("JPY")
        with self.assertRaises(C.Err) as cm:
            C.ptax("USD", base="http://127.0.0.1:9/ptax", timeout=2)
        self.assertEqual(str(cm.exception), "Sem resposta do Banco Central.")

    def test_moeda_pelo_nome(self):
        self.assertEqual([C.currency(x) for x in ("usd", "Dólar", "dolares", "EUR", "euros", "libra", "£", "reais", "iene", None)],
                         ["USD", "USD", "USD", "EUR", "EUR", "GBP", "GBP", "BRL", "", ""])


class TestServer(Base):
    def test_guarda_e_so_busca_de_novo_quando_fica_velho(self):
        e = S.exchange_state()
        self.assertEqual(e["moedas"], CURRENCIES)
        n = len(self.bc.requests)
        self.assertEqual(S.exchange_state()["moedas"], CURRENCIES)
        self.assertEqual(len(self.bc.requests), n, "dentro do prazo, nada é buscado")
        with open(S.EXCHANGE_FILE, encoding="utf-8") as f:
            c = json.load(f)
        c["buscado_em"] = (datetime.now() - timedelta(hours=S.EXCHANGE_HOURS + 1)).isoformat()[:19]
        with open(S.EXCHANGE_FILE, "w", encoding="utf-8") as f:
            json.dump(c, f)
        self.assertEqual(S.exchange_state(fetch=False)["moedas"], CURRENCIES)
        self.assertEqual(len(self.bc.requests), n)
        self.outside = {"USD", "EUR", "GBP"}
        self.assertEqual(S.exchange_state()["moedas"], CURRENCIES, "sem resposta, vale a guardada")
        self.assertEqual(len(self.bc.requests), n + 3)
        with open(S.EXCHANGE_FILE, "w", encoding="utf-8") as f:
            f.write("[1]")
        self.assertEqual(S.exchange_state()["moedas"], {})

    def test_rota_e_ferramentas_pelo_correria(self):
        from tests.base import Server
        s = Server(env={"GERENCIA_PTAX": self.bc.url})
        self.addCleanup(s.stop)
        self.assertEqual(s.get("/api/cambio")[2]["moedas"], CURRENCIES)
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        S.save(dados_base(), version=False)
        t = S.use_tool({"nome": "cambio", "argumentos": {"valor": 20, "moeda": "USD"}})["texto"].split("\n")
        self.assertEqual(t[0], "US$ 20,00 são R$ 108,64 pela cotação de 27/11/2026.")
        with self.assertRaises(ValueError):
            S.use_tool({"nome": "cambio", "argumentos": {"valor": 20, "moeda": "JPY"}})
        n = len(S.load()["lancamentos"])
        t = S.use_tool({"nome": "lancar", "argumentos": {"tipo": "despesa", "descricao": "Hotel", "valor": 100, "moeda": "EUR", "data": "2026-11-20"}})["texto"]
        new_item = S.load()["lancamentos"]
        self.assertEqual(len(new_item), n + 1)
        l = next(x for x in new_item if x["descricao"] == "Hotel")
        self.assertEqual((l["valor"], l["obs"]), (590.0, "€ 100,00 a R$ 5,9000 (Banco Central, 27/11)"))
        self.assertIn("590,00", t)

    def test_a_cotacao_e_buscada_fora_da_trava(self):
        """Com o Banco Central fora, a PTAX demora 3 × 15 s: buscada dentro da trava dos dados, a tela esperava junto."""
        import threading
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        S.save(dados_base(), version=False)
        free = []

        def fake_exchange(fetch=True):
            t = threading.Thread(target=lambda: free.append(S.LOCK.acquire(timeout=0) and (S.LOCK.release() or True)))
            t.start()
            t.join()
            return {"moedas": CURRENCIES, "buscado_em": ""}
        with mock.patch.object(S, "exchange_state", fake_exchange):
            S.use_tool({"nome": "lancar", "argumentos": {"tipo": "despesa", "descricao": "Hotel", "valor": 10, "moeda": "USD", "data": "2026-11-20"}})
        self.assertEqual(free, [True], "outro pedido grava enquanto a cotação chega")
        self.assertEqual(next(x for x in S.load()["lancamentos"] if x["descricao"] == "Hotel")["valor"], 54.32)


class TestTools(unittest.TestCase):
    def test_cambio_as_cotacoes_e_a_conversao(self):
        self.assertEqual(energy.exchange_text(CURRENCIES, {}).split("\n"),
                         ["Cotação de venda do Banco Central (PTAX):", "- Dólar: R$ 5,4321 (27/11/2026)", "- Euro: R$ 5,9000 (27/11/2026)", "- Libra: R$ 6,8000 (27/11/2026)",
                          f"No cartão ou na conta global o valor sai um pouco diferente: o banco usa a cotação dele, e a compra com o cartão tem {energy._iof_txt()} de IOF."])
        self.assertEqual(energy.exchange_text(CURRENCIES, {"valor": 50, "moeda": "libras"}).split("\n")[0], "£ 50,00 são R$ 340,00 pela cotação de 27/11/2026.")
        self.assertEqual(energy.exchange_text(CURRENCIES, {"valor": 10}).split("\n")[0], "US$ 10,00 são R$ 54,32 pela cotação de 27/11/2026.")
        self.assertEqual(energy.exchange_text(CURRENCIES, {"valor": 590, "moeda": "BRL", "para": "EUR"}).split("\n")[0], "R$ 590,00 são € 100,00 pela cotação de 27/11/2026.")
        for a, sentence in (({"valor": 1, "moeda": "JPY"}, "moeda: USD, EUR, GBP ou BRL."), ({"valor": 1, "moeda": "BRL", "para": "x"}, "para: USD, EUR ou GBP."),
                         ({"valor": 0, "moeda": "USD"}, "Valor inválido")):
            with self.assertRaises(definitions.ToolError) as cm:
                energy.exchange_text(CURRENCIES, a)
            self.assertIn(sentence, str(cm.exception))
        with self.assertRaises(definitions.ToolError) as cm:
            energy.exchange_text({}, {})
        self.assertIn("não respondeu", str(cm.exception))
        with self.assertRaises(definitions.ToolError) as cm:
            energy.exchange_text({"USD": CURRENCIES["USD"]}, {"valor": 1, "moeda": "GBP"})
        self.assertIn("Sem a cotação do libra", str(cm.exception))
        with self.assertRaises(LookupError):
            F.call_fn("cambio", {}, dados_base())

    def test_lancar_em_outra_moeda(self):
        d = dados_base()
        today = date(2026, 11, 28)
        _t, changed = F.call_fn("lancar", {"tipo": "despesa", "descricao": "Livro", "valor": 20, "moeda": "dólar", "obs": "presente"}, d, today, currencies=CURRENCIES)
        self.assertTrue(changed)
        l = d["lancamentos"][-1]
        self.assertEqual((l["valor"], l["obs"]), (108.64, "presente · US$ 20,00 a R$ 5,4321 (Banco Central, 27/11)"))
        self.assertNotIn("moeda", l)
        n = len(d["lancamentos"])
        for a, m, sentence in (({"moeda": "USD"}, None, "Sem a cotação do dólar"), ({"moeda": "JPY"}, CURRENCIES, "moeda: USD, EUR ou GBP")):
            with self.assertRaises(definitions.ToolError) as cm:
                F.call_fn("lancar", {"tipo": "despesa", "descricao": "Livro", "valor": 20, **a}, d, today, currencies=m)
            self.assertIn(sentence, str(cm.exception))
        self.assertEqual(len(d["lancamentos"]), n)
        F.call_fn("lancar", {"tipo": "despesa", "descricao": "Pão", "valor": 20, "moeda": "BRL"}, d, today)
        self.assertEqual(d["lancamentos"][-1]["valor"], 20.0)

    def test_parcelado_em_outra_moeda_o_total_tambem_vira_reais(self):
        """Com o total da compra, as parcelas saem dele: ele ficava em dólar, e US$ 300 em 3 vezes entravam como R$ 300."""
        d = dados_base()
        F.call_fn("lancar", {"tipo": "despesa", "descricao": "Curso", "valor": 100, "valor_total": 300, "parcelas": 3, "moeda": "USD"}, d, date(2026, 11, 28), currencies=CURRENCIES)
        ls = [x for x in d["lancamentos"] if x["descricao"] == "Curso"]
        self.assertEqual([x["valor"] for x in ls], [543.21] * 3)
        self.assertEqual(ls[0]["obs"], "US$ 100,00 a R$ 5,4321 (Banco Central, 27/11)")
