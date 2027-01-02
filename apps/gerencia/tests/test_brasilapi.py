"""BrasilAPI: o brasilapi.py (feriados por ano e bancos guardados em /data, sem depender da internet), o que o server.py faz com eles e as
ferramentas do CorrerIA. A BrasilAPI é de mentira; os bancos cadastrados, inventados."""
import json
import os
import unittest
from datetime import date, datetime, timedelta
import unittest.mock as mock

from tests.base import Server, FakeServer, import_server, temp_folder
from tests.fakes import closed_port
S = import_server()
from integrations import brasilapi as B  # noqa: E402
from services import month_dates  # noqa: E402
from shared import holidays  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

HOL_2026 = [{"date": k, "name": v, "type": "national", "weekday": ""} for k, v in holidays.calculated(2026).items()]
BANKS = ([{"ispb": "00000000", "name": "BCO DO BRASIL S.A.", "code": 1, "fullName": "Banco do Brasil S.A."},
           {"ispb": "00416968", "name": "BANCO INTER", "code": 77, "fullName": "Banco Inter S.A."},
           {"ispb": "00038166", "name": "Bacen", "code": None, "fullName": "Banco Central do Brasil"},
           {"ispb": "11111111", "name": "BCO DUPLICADO", "code": 77},
           {"ispb": "22222222", "name": "", "code": 999}, "lixo", {"code": True, "name": "X"},
           {"ispb": "62232889", "name": "BCO DAYCOVAL S.A", "code": 707, "fullName": "Banco Daycoval S.A."}]
          + [{"ispb": f"{90000000 + i}", "name": f"BCO TESTE {i} S.A.", "code": 800 + i} for i in range(25)])


class Base(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.outside = False

        def hol(year):
            def route(h, body):
                if self.outside:
                    return 500, {}
                return 200, [dict(x, date=f"{year}" + x["date"][4:]) for x in HOL_2026]
            return route
        self.api = FakeServer({"/feriados/v1/2026": hol(2026), "/feriados/v1/2027": hol(2027),
                                  "/banks/v1": lambda h, c: (500, {}) if self.outside else (200, BANKS)})
        self.dir = temp_folder()
        self.hol_file, self.ban_file = os.path.join(self.dir, "feriados.json"), os.path.join(self.dir, "bancos_br.json")
        self.item_list, self.holidays = B.ITEM_LIST, month_dates.HOLIDAYS

    def tearDown(self):
        self.api.close()
        B.ITEM_LIST, month_dates.HOLIDAYS = self.item_list, self.holidays

    def read(self, file):
        with open(file, encoding="utf-8") as f:
            return json.load(f)


class TestHolidays(Base):
    def test_da_api(self):
        f = B.api_holidays(2026, base=self.api.url)
        self.assertEqual(f, holidays.calculated(2026))
        self.assertIn("GerencIA", self.api.requests[0][2].get("User-Agent"), "com o nome do app: sem ele a BrasilAPI recusa")
        with self.assertRaises(B.Err):
            B.api_holidays(2026, base=f"http://127.0.0.1:{closed_port()}")
        with mock.patch.object(B, "_get", return_value=[{"date": "2025-01-01", "name": "Outro ano"}, {"date": "2026-01-01"}]):
            with self.assertRaises(B.Err):
                B.api_holidays(2026)

    def test_busca_uma_vez_por_ano_e_o_proximo_em_dezembro(self):
        self.assertEqual(B.years_needed(date(2026, 11, 30)), [2026])
        self.assertEqual(B.years_needed(date(2026, 12, 1)), [2026, 2027])
        self.assertEqual(B.refresh_holidays(self.hol_file, date(2026, 11, 5), base=self.api.url), [2026])
        self.assertEqual(month_dates.HOLIDAYS[2026]["2026-04-21"], "Tiradentes")
        self.assertEqual(B.refresh_holidays(self.hol_file, date(2026, 11, 6), base=self.api.url), [], "já tem o ano")
        self.assertEqual(len(self.api.requests), 1)
        self.assertEqual(B.refresh_holidays(self.hol_file, date(2026, 12, 2), base=self.api.url), [2027], "em dezembro, o ano que vem")
        self.assertEqual(sorted(self.read(self.hol_file)["anos"]), ["2026", "2027"])
        self.assertEqual(B.screen_holidays(date(2026, 12, 2)), {"2026": month_dates.HOLIDAYS[2026], "2027": month_dates.HOLIDAYS[2027]})
        month_dates.HOLIDAYS = {}
        self.assertEqual(sorted(B.load_holidays(self.hol_file)), [2026, 2027], "o que ficou guardado volta ao abrir")

    def test_sem_internet_segue_pela_conta_e_espera_para_tentar_de_novo(self):
        self.outside = True
        month_dates.HOLIDAYS = {}
        self.assertEqual(B.refresh_holidays(self.hol_file, date(2026, 11, 5), base=self.api.url), [])
        self.assertIn("falhou_em", self.read(self.hol_file))
        self.assertEqual(month_dates.holiday(date(2026, 4, 21)), "Tiradentes", "a conta do calc.py")
        self.outside = False
        self.assertEqual(B.refresh_holidays(self.hol_file, date(2026, 11, 5), base=self.api.url), [], "espera RETRY_HOURS")
        c = self.read(self.hol_file)
        c["falhou_em"] = (datetime.now() - timedelta(hours=B.RETRY_HOURS + 1)).isoformat(timespec="seconds")
        B._write(self.hol_file, c)
        self.assertEqual(B.refresh_holidays(self.hol_file, date(2026, 11, 5), base=self.api.url), [2026])
        self.assertNotIn("falhou_em", self.read(self.hol_file))

    def test_arquivo_ruim_e_anos_estranhos(self):
        with open(self.hol_file, "w", encoding="utf-8") as f:
            f.write("{quebrado")
        self.assertEqual(B.load_holidays(self.hol_file), {})
        B._write(self.hol_file, {"anos": {"2026": {"2026-01-01": "Ano-novo"}, "abc": {"x": "y"}, "2027": {}, "2028": "x"}})
        self.assertEqual(B.load_holidays(self.hol_file), {2026: {"2026-01-01": "Ano-novo"}})
        B._write(self.hol_file, ["lista"])
        self.assertEqual(B.load_holidays(self.hol_file), {})

    def test_o_servidor_manda_os_feriados_para_a_tela_e_busca_na_rotina(self):
        with mock.patch.object(S, "HOLIDAYS_FILE", self.hol_file), mock.patch.object(S, "BR_BANKS_FILE", self.ban_file), \
                mock.patch.object(B, "BASE", self.api.url):
            S.brasilapi_refresh()
            self.assertIn(date.today().year, month_dates.HOLIDAYS)
            self.assertGreater(len(B.ITEM_LIST), 20)
            with mock.patch.object(B, "refresh_holidays", side_effect=OSError("disco cheio")):
                S.brasilapi_refresh()  # só registra


class TestBanks(Base):
    def test_da_api(self):
        l = B.api_banks(base=self.api.url)
        self.assertEqual(l[0], {"codigo": "001", "ispb": "00000000", "nome": "Banco do Brasil", "oficial": "BCO DO BRASIL S.A.", "comum": True})
        nu = B.by_code("077", l)
        self.assertEqual((nu["nome"], nu["oficial"], nu["ispb"]), ("Inter", "BANCO INTER", "00416968"), "o primeiro, o nome amigável")
        self.assertEqual(B.by_code("707", l)["nome"], "Banco Daycoval S.A", "o oficial arrumado")
        self.assertIsNone(B.by_code("999", l), "sem nome fica de fora")
        self.assertEqual([b["codigo"] for b in l], sorted(b["codigo"] for b in l))
        with mock.patch.object(B, "_get", return_value=BANKS[:3]):
            with self.assertRaises(B.Err):
                B.api_banks()

    def test_arrumar(self):
        self.assertEqual(B._tidy("BCO DO BRASIL S.A."), "Banco do Brasil S.A.")
        self.assertEqual(B._tidy("PAGSEGURO INTERNET IP S.A."), "Pagseguro Internet IP S.A.")
        self.assertEqual(B._tidy("BCO DA AMAZONIA E CIA"), "Banco da Amazonia e CIA")

    def test_uma_vez_por_mes(self):
        self.assertTrue(B.refresh_banks(self.ban_file, base=self.api.url))
        self.assertEqual(B.ITEM_LIST[0]["oficial"], "BCO DO BRASIL S.A.")
        self.assertFalse(B.refresh_banks(self.ban_file, base=self.api.url), "buscou há pouco")
        c = self.read(self.ban_file)
        c["buscado_em"] = (datetime.now() - timedelta(days=B.BANKS_DAYS + 1)).isoformat(timespec="seconds")
        B._write(self.ban_file, c)
        self.outside = True
        self.assertFalse(B.refresh_banks(self.ban_file, base=self.api.url))
        self.assertTrue(self.read(self.ban_file)["bancos"], "a lista de antes fica")
        self.assertEqual(B.load_banks(self.ban_file)[0]["oficial"], "BCO DO BRASIL S.A.")
        self.assertFalse(B.refresh_banks(self.ban_file, base=self.api.url), "falhou: espera")

    def test_sem_lista_vale_a_dos_comuns(self):
        self.assertEqual([b["nome"] for b in B.load_banks(self.ban_file)][:3], ["Banco do Brasil", "Banco do Nordeste", "Banestes"])
        B._write(self.ban_file, {"bancos": [{"codigo": "1", "nome": "x"}, "x"]})
        self.assertEqual(len(B.load_banks(self.ban_file)), len(B.known_banks.rows()))

    def test_procurar_e_achar(self):
        B.load_banks(self.ban_file)
        self.assertEqual(B.by_code("1")["nome"], "Banco do Brasil")
        self.assertEqual(B.by_code("00416968")["nome"], "Inter", "pelo ISPB")
        for bad in ("", None, "1234", "abc"):
            self.assertIsNone(B.by_code(bad))
        self.assertEqual(B.per_name("inter")["codigo"], "077")
        self.assertEqual(B.per_name("Inter da Ana")["codigo"], "077", "um comum dentro do nome")
        self.assertEqual(B.per_name("Banco XP da Ana")["codigo"], "348", "o mais comprido")
        self.assertIsNone(B.per_name("Banco Sol"))
        self.assertIsNone(B.per_name(""))
        self.assertEqual([b["codigo"] for b in B.search_for("341")], ["341"])
        self.assertEqual(B.search_for("999"), [])
        self.assertEqual([b["nome"] for b in B.search_for("banco do")], ["Banco do Brasil", "Banco do Nordeste"])
        self.assertEqual(B.search_for(" "), [])

    def test_o_banco_cadastrado(self):
        B.load_banks(self.ban_file)
        cad = [{"id": "b1", "nome": "Banco Sol"}, {"id": "b2", "nome": "Inter da Ana"}, {"id": "b3", "nome": "Conta da Bia", "codigo": "001"}, "x"]
        self.assertEqual(B.registered(cad, code="077")["id"], "b2", "sem código, pelo nome")
        self.assertEqual(B.registered(cad, code="00000000")["id"], "b3", "pelo ISPB, o código guardado")
        self.assertEqual(B.registered(cad, name="Banco do Brasil")["id"], "b3")
        self.assertIsNone(B.registered(cad, code="341"))
        self.assertIsNone(B.registered(cad, name="Banco Sol"), "fora da lista oficial: quem acha é o nome, na tela")
        self.assertIn("cadastrado como «Inter da Ana»", B.row(B.by_code("077"), cad))


class TestOnServer(Base):
    def setUp(self):
        super().setUp()
        B.ITEM_LIST = B.api_banks(base=self.api.url)

    def test_banco_visto_pela_ia(self):
        d = {"bancos": [{"id": "b1", "nome": "Banco Coral", "codigo": "077"}, {"id": "b2", "nome": "Banco Sol"}]}
        v = lambda **it: S.seen_bank(it, d)  # noqa: E731
        self.assertEqual(v(banco="Banco Inter S.A.", banco_codigo="077"), "Banco Coral", "o código do PIX")
        self.assertEqual(v(banco="", banco_codigo="00416968"), "Banco Coral", "o ISPB")
        self.assertEqual(v(banco="BANCO INTER"), "Banco Coral", "o nome oficial")
        self.assertEqual(v(banco="BCO DO BRASIL S.A."), "Banco do Brasil", "sem cadastro: o nome da lista, para o + Banco")
        self.assertEqual(v(banco="Itaú", banco_codigo="001"), "Banco do Brasil", "o código vale mais que o nome")
        self.assertEqual(v(banco="Banco Sol"), "Banco Sol")
        self.assertEqual(v(banco="Cartão Lua", banco_codigo="999"), "Cartão Lua")
        items = S.ai_clean_cash({"itens": [{"tipo": "receita", "descricao": "Pix da Bia", "valor": 50, "banco": "Financeira Lua S.A.",
                                              "banco_codigo": "0707"}]}, dict(d, categorias=[]))
        self.assertEqual(items[0]["banco"], "Financeira Lua S.A.", "código com 4 dígitos não vale; o oficial completo não é o curto")
        items = S.ai_clean_cash({"itens": [{"tipo": "receita", "descricao": "Pix da Bia", "valor": 50, "banco_codigo": "077"}]}, dict(d, categorias=[]))
        self.assertEqual(items[0]["banco"], "Banco Coral")
        self.assertIn("banco_codigo", S.AI_RULES_CASH)
        self.assertIn("banco_codigo", S.AI_RULES_AUTO)

    def test_ferramentas(self):
        d = {"bancos": [{"id": "b1", "nome": "Conta Laranja", "codigo": "077", "contas": []}], "lancamentos": [], "recorrencias": [],
             "investimentos": [], "categorias": []}
        t, changed = F.call_fn("bancos_do_brasil", {"busca": "banco inter"}, d)
        self.assertFalse(changed)
        self.assertEqual(t, "077 · Inter (BANCO INTER) · ISPB 00416968 · cadastrado como «Conta Laranja»")
        self.assertIn("001 · Banco do Brasil", F.call_fn("bancos_do_brasil", {"busca": "00000000"}, d)[0])
        self.assertIn("Nenhum banco", F.call_fn("bancos_do_brasil", {"busca": "Banco Sol"}, d)[0])
        t, _ = F.call_fn("novo_banco", {"banco": "Banco do Brasil", "pessoa": "Beto"}, d)
        self.assertIn("(código 001)", t)
        self.assertEqual((d["bancos"][-1]["codigo"], d["bancos"][-1]["ispb"]), ("001", "00000000"))
        F.call_fn("novo_banco", {"banco": "Conta do Beto", "codigo": "707"}, d)
        self.assertEqual(d["bancos"][-1]["codigo"], "707")
        F.call_fn("novo_banco", {"banco": "Banco Coral"}, d)
        self.assertNotIn("codigo", d["bancos"][-1])
        with self.assertRaises(definitions.ToolError):
            F.call_fn("novo_banco", {"banco": "Banco Lua", "codigo": "999"}, d)
        t, _ = F.call_fn("editar_banco", {"banco": "Banco Coral", "codigo": "1"}, d)
        self.assertIn("código 001", t)
        t, _ = F.call_fn("editar_banco", {"banco": "Banco Coral", "codigo": ""}, d)
        self.assertNotIn("codigo", d["bancos"][-1])
        self.assertEqual([b.get("codigo") for b in json.loads(F.call_fn("cadastros", {}, d)[0])["bancos"]], ["077", "001", "707", None])
        self.assertIn("bancos_do_brasil", [f["nome"] for f in definitions.item_list()])


class TestRoutes(unittest.TestCase):
    """O servidor de verdade, com a BrasilAPI de mentira: os feriados guardados vão para a tela no /api/state e a lista dos
    bancos, no /api/bancos/lista."""

    @classmethod
    def setUpClass(cls):
        cls.api = FakeServer({f"/feriados/v1/{a}": (200, [dict(x, date=f"{a}" + x["date"][4:]) for x in HOL_2026])
                                 for a in (date.today().year, date.today().year + 1)} | {"/banks/v1": (200, BANKS)})
        cls.s = Server(env={"GERENCIA_BRASILAPI": cls.api.url})

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        cls.api.close()

    def test_state_e_lista(self):
        import time
        for _ in range(100):  # a rotina busca logo ao subir
            if any(p[1] == "/banks/v1" for p in self.api.requests):
                break
            time.sleep(0.1)
        time.sleep(0.3)
        _, _, st = self.s.get("/api/state")
        self.assertEqual(st["feriados"][str(date.today().year)][f"{date.today().year}-12-25"], "Natal")
        _, _, l = self.s.get("/api/bancos/lista")
        nu = next(b for b in l["bancos"] if b["codigo"] == "077")
        self.assertEqual(nu, {"codigo": "077", "ispb": "00416968", "nome": "Inter", "oficial": "BANCO INTER", "comum": True})


class TestAddress(unittest.TestCase):
    """A BrasilAPI e o Banco Central, no endereço que a tabela service-addresses diz agora."""

    def test_the_address_of_the_table(self):
        from integrations import central_bank, exchange_rates
        opened = []

        def opens(req, timeout=0):
            opened.append(req.full_url)
            raise OSError("sem rede")
        new = {"brasilapi": "https://nova.brasilapi.com.br/api", "bcb_series": "https://nova.bcb.gov.br/serie", "bcb_ptax": "https://nova.bcb.gov.br/ptax"}
        with mock.patch.object(B, "BASE", ""), mock.patch.object(central_bank, "BCB", ""), mock.patch.object(exchange_rates, "BASE", ""), \
                mock.patch.object(S.tables, "address", new.get), mock.patch("urllib.request.urlopen", opens):
            for call in (lambda: B._get("/banks/v1"), lambda: central_bank.bcb_last(432), lambda: exchange_rates.ptax("USD")):
                with self.assertRaises(Exception):
                    call()
        self.assertEqual([url.split("?")[0].split("(")[0] for url in opened],
                         ["https://nova.brasilapi.com.br/api/banks/v1", "https://nova.bcb.gov.br/serie/bcdata.sgs.432/dados/ultimos/1", "https://nova.bcb.gov.br/serie/bcdata.sgs.432/dados",
                          "https://nova.bcb.gov.br/ptax/CotacaoMoedaPeriodo"])

    def test_the_version_comes_from_the_table(self):
        """Os feriados, os bancos, o extrato, os preços da luz e os dados abertos pedem com a versão de agora, sem reiniciar."""
        from integrations import pluggy
        from services import aneel, investment_offers
        from shared import api_versions
        asked = []

        def opens(req, *_more, **_options):
            asked.append(getattr(req, "full_url", req))
            raise OSError("sem rede")
        client = pluggy.Client("id", "segredo")
        client.read = lambda path: asked.append(path) or {}
        now = dict(brasilapi_holidays="v2", brasilapi_banks="v3", pluggy_transactions="v4", ckan="5")
        with mock.patch.dict(api_versions._now, now), mock.patch.object(B, "_get", opens), mock.patch("urllib.request.urlopen", opens), mock.patch.object(aneel, "TEST_SITE", ""), \
                mock.patch.object(investment_offers, "_open_url", opens):
            client.entries("conta", "2026-12-01", "2026-12-30")
            for call in (lambda: B.api_holidays(2026), B.api_banks, lambda: aneel.ask_for("aneel_rates", "package_show", id="x"), investment_offers._open_data_address):
                with self.assertRaises(Exception):
                    call()
        self.assertEqual([x.split("?")[0].split(".gov.br")[-1] for x in asked], ["/v4/transactions", "/feriados/v2/2026", "/banks/v3", "/api/5/action/package_show", "/ckan/api/5/action/package_show"])

    def test_only_from_their_sites(self):
        check, good = S.tables.TABLES.valid["service-addresses"], S.tables.TABLES.data("service-addresses")
        for name in ("brasilapi", "bcb_series", "bcb_ptax"):
            with self.subTest(name), self.assertRaises(ValueError):
                check({**good, name: "https://bcb.gov.br.exemplo.org/x"})
