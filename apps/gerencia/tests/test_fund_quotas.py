"""A cota dos fundos pela CVM: o cvm.py (baixar e ler), o fund_quotas.py (ligar, procurar, buscar uma vez por dia, pôr o valor) e as ferramentas do
CorrerIA. A CVM é de mentira, com as colunas dos arquivos de verdade; fundos, CNPJ e cotas inventados."""
import http.server
import io
import json
import os
import threading
import unittest
import unittest.mock as mock
import zipfile
from datetime import date, datetime

from tests.base import import_server
S = import_server()
from tests.test_integration import data as dados_base  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402
from integrations import cvm, fund_quotas as Q  # noqa: E402

LUME, BRISA, STALE = "00000000000191", "00000000000272", "00000000000353"
NOW = datetime(2026, 11, 16, 9, 0)
DAILY = "TP_FUNDO_CLASSE;CNPJ_FUNDO_CLASSE;ID_SUBCLASSE;DT_COMPTC;VL_TOTAL;VL_QUOTA;VL_PATRIM_LIQ;CAPTC_DIA;RESG_DIA;NR_COTST"


def dotted(c):
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"


def zipped(**files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for name, lines in files.items():
            z.writestr(name + ".csv", "\r\n".join(lines).encode("latin-1"))
    return b.getvalue()


def quota(cnpj, day, value, sub=""):
    return f"CLASSES - FIF;{dotted(cnpj)};{sub};{day};1.00;{value};1.00;0.00;0.00;1"


CLASSES = ["ID_Registro_Fundo;ID_Registro_Classe;CNPJ_Classe;Tipo_Classe;Denominacao_Social;Situacao",
           f"1;10;{LUME};Classes de Cotas de Fundos FIF;LUME AÇÕES FIF RESPONSABILIDADE LIMITADA;Em Funcionamento Normal",
           "2;20;272;Classes de Cotas de Fundos FIF;BRISA RENDA FIXA FIF;Em Funcionamento Normal",  # o CNPJ sem os zeros da frente
           f"3;30;{STALE};Classes de Cotas de Fundos FIF;VELHO FIF;Cancelado",
           "4;40;00000000000434;Classes de Cotas de Fundos FII;LUME IMOBILIÁRIO;Em Funcionamento Normal", "torta"]
SUBCLASSES = ["ID_Registro_Classe;ID_Subclasse;Denominacao_Social;Situacao", "20;ABCDE1;SUBCLASSE A;Em Funcionamento Normal", "20;ABCDE2;SUBCLASSE B;Cancelado"]


class FakeCvm:
    """Os arquivos da CVM num servidor local, com o Last-Modified de cada um."""

    def __init__(self):
        self.files, self.asked, self.status = {}, [], None
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                since = self.headers.get("If-Modified-Since")
                name = self.path.rsplit("/", 1)[-1]
                body, stamp = outer.files.get(name, (None, ""))
                code = outer.status or (404 if body is None else 304 if since == stamp else 200)
                outer.asked.append((name, code))
                self.send_response(code)
                if code == 200:
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Last-Modified", stamp)
                self.end_headers()
                if code == 200:
                    self.wfile.write(body)

            def log_message(self, *a):
                pass
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.http.server_port}/FI"

    def close(self):
        self.http.shutdown()
        self.http.server_close()

    def daily(self, month, stamp, *lines, header=DAILY):
        self.files[f"inf_diario_fi_{month}.zip"] = (zipped(**{f"inf_diario_fi_{month}": [header, *lines]}), stamp)


def fund(iid, cnpj, n, sub="", value=0):
    return {"id": iid, "nome": iid, "banco": "", "tipo": "fundo", "valor": value, "data_valor": "2026-01-01", "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria",
            "titular": "meu", "cnpj": cnpj, "subclasse": sub, "qtd": n}


class Base(unittest.TestCase):
    def setUp(self):
        self.cvm = FakeCvm()
        self.addCleanup(self.cvm.close)
        self.cvm.files["registro_fundo_classe.zip"] = (zipped(registro_classe=CLASSES, registro_fundo=["x"], registro_subclasse=SUBCLASSES), "r1")
        self.cvm.daily("202611", "n1", quota(LUME, "2026-11-12", "10.5000000000"), quota(LUME, "2026-11-11", "10.4"), quota(LUME, "2026-11-13", "0.00"), quota(LUME, "2027-01-01", "99"),
                       quota(BRISA, "2026-11-12", "2.0"), quota(BRISA, "2026-11-12", "3.123456789012", "ABCDE1"), "torta", quota(LUME, "ontem", "1"), quota(LUME, "2026-11-14", "x"))
        p = mock.patch.object(cvm, "BASE", self.cvm.url)
        p.start()
        self.addCleanup(p.stop)
        for f in (Q.STATE_FILE, Q.LIST_FILE):
            self.addCleanup(lambda f=f: os.path.exists(f) and os.remove(f))
        before = S.load()  # o servidor é um só para todos os testes
        self.addCleanup(lambda: S.save(before, version=False))
        self.house(fund("lume", LUME, 100), fund("brisa", BRISA, "2,5", "ABCDE1"), {"id": "cdb", "nome": "CDB", "tipo": "cdb", "valor": 500, "data_valor": "2026-01-01"})

    def house(self, *investments):
        d = dados_base()
        d["investimentos"] = list(investments)
        S.save(d, version=False)

    def on(self):
        with mock.patch.object(Q.threading, "Thread"):
            return Q.change({"ligado": True})

    def one(self, iid):
        return next(i for i in S.load()["investimentos"] if i["id"] == iid)

    def months(self):
        return [(n[14:20], c) for n, c in self.cvm.asked if n.startswith("inf_diario")]


class TestFinding(Base):
    """O arquivo pela lista da pasta e as colunas pelo cabeçalho."""
    USUAL = "/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_202611.zip"

    def test_the_file_of_the_month(self):
        for files, end in (([], self.USUAL), (["inf_diario_fi_202610.zip", "inf_diario_fi_202611.zip"], self.USUAL), (["informe_classe_202611.zip", "informe_classe_202610.zip"], "/informe_classe_202611.zip"),
                           (["a_202611.zip", "b_202611.zip"], self.USUAL), (["leia.zip"], self.USUAL), (["x_2026110.zip"], self.USUAL)):
            self.assertTrue(cvm.daily_url("2026-11", files).endswith(end), files)
        self.assertEqual(cvm.daily_url("2026-11", ["inf_diario_fi_202610.zip"]), "", "a pasta diz que o mês ainda não existe")
        self.assertTrue(cvm.registry_url(["cad_fi_hist.zip", "registro_classe_novo.zip", "meta_registro_classe.zip"]).endswith("/FI/CAD/DADOS/registro_classe_novo.zip"))
        for files in ([], ["registro_fundo_classe.zip", "outra_classe.zip"], ["a_classe.zip", "b_classe.zip"]):
            self.assertTrue(cvm.registry_url(files).endswith("/registro_fundo_classe.zip"), files)

    def test_the_folder_is_only_names(self):
        page = b"""<a href="../">..</a> <a href="novo_202611.zip">x</a> <a href='https://outro.exemplo/mal_202611.zip'> <a href="../../x_202611.zip"> <a href=solto_202610.zip> <a href="leia.txt">"""
        self.cvm.files[""] = (page, "p")
        self.assertEqual(cvm.list_files(cvm.DAILY), ["novo_202611.zip", "solto_202610.zip"], "nunca outro site nem outra pasta")
        self.cvm.status = 503
        self.assertEqual(cvm.list_files(cvm.DAILY), [], "a pasta que não abre: vale o nome de sempre")

    def test_the_addresses_come_from_the_table(self):
        with mock.patch.object(cvm, "BASE", ""), mock.patch.object(cvm.tables, "address", lambda name: f"https://dados.cvm.gov.br/{name}"):
            self.assertEqual((cvm.daily_url("2026-11", []), cvm.registry_url([])), ("https://dados.cvm.gov.br/cvm_daily/inf_diario_fi_202611.zip", "https://dados.cvm.gov.br/cvm_registry/registro_fundo_classe.zip"))

    def read(self, header, *lines):
        return cvm.read_quotas(io.BytesIO(zipped(outro_nome=[header, *lines])), {(LUME, ""), (LUME, "A1")}, "2026-11-16")

    def test_a_column_that_changed_its_name(self):
        self.assertEqual(self.read("CD_SUBCLASSE;CNPJ_DA_CLASSE;DT_REFERENCIA;VALOR_COTA;VL_TOTAL", f"A1;{dotted(LUME)};2026-11-12;7.5;1"), {(LUME, "A1"): {"preco": 7.5, "em": "2026-11-12"}})
        self.assertEqual(self.read('"CNPJ_FUNDO";"CNPJ_CLASSE";DT_COMPTC;VL_QUOTA', f"x;{dotted(LUME)};2026-11-12;7.5"), {(LUME, ""): {"preco": 7.5, "em": "2026-11-12"}}, "quem tem cota é a classe")
        for header in ("CNPJ_CLASSE;DT_COMPTC;VL_COTA_A;VL_COTA_B", "CNPJ_CLASSE;DT_COMPTC;VL_TOTAL", "CNPJ_CLASSE;VL_QUOTA"):
            with self.subTest(header), self.assertRaisesRegex(cvm.Err, "diferente do esperado"):
                self.read(header, f"{dotted(LUME)};2026-11-12;1;2")

    def test_subclasses_without_their_column_never_mix(self):
        with self.assertRaisesRegex(cvm.Err, "diferente do esperado"):
            self.read("CNPJ_FUNDO_CLASSE;TIPO;DT_COMPTC;VL_QUOTA", f"{dotted(LUME)};A;2026-11-12;1.5", f"{dotted(LUME)};B;2026-11-12;2.5")
        self.assertEqual(len(self.read("CNPJ_FUNDO_CLASSE;TIPO;DT_COMPTC;VL_QUOTA", f"{dotted(LUME)};A;2026-11-12;1.5", f"{dotted(LUME)};A;2026-11-12;1.5")), 1, "a linha repetida não é outra cota")


class TestStopped(Base):
    def test_the_quota_that_stopped_says_where_to_look(self):
        self.on()
        with mock.patch.object(Q.working_days, "since", lambda day, today=None: 7):
            state = Q.update(NOW)
            self.assertEqual((state["paradas"], state["consulta"]), ([], Q.tables.address("cvm_fund_page")))
        self.assertEqual(Q._stopped({LUME: {"em": "2026-11-12"}}, {LUME: "Lume", BRISA: "Brisa"}, date(2026, 11, 26)), [{"chave": LUME, "nome": "Lume", "em": "2026-11-12", "dias": 8}],
                         "sem o fim de semana e os feriados; quem nunca teve cota fica no sem_cota")
        self.assertEqual(Q._stopped({LUME: {"em": "2026-11-12"}}, {LUME: "Lume"}, date(2026, 11, 25)), [], "no sétimo dia útil (o 20/11 é feriado), ainda não")
        with mock.patch.object(Q.working_days, "since", lambda day, today=None: 9):
            self.assertEqual({x["nome"] for x in Q.state()["paradas"]}, {"lume", "brisa"})
            Q.change({"ligado": False})
            self.assertEqual(Q.state()["paradas"], [])


class TestRead(Base):
    def test_the_newest_quota_that_counts(self):
        file, stamp = cvm.download(cvm.daily_url("2026-11", []))
        with file:
            q = cvm.read_quotas(file, {(LUME, ""), (BRISA, "ABCDE1"), (STALE, "")}, "2026-11-16")
        self.assertEqual((stamp, q), ("n1", {(LUME, ""): {"preco": 10.5, "em": "2026-11-12"}, (BRISA, "ABCDE1"): {"preco": 3.123456789, "em": "2026-11-12"}}))

    def test_the_older_columns_and_a_strange_file(self):
        self.cvm.daily("202401", "v", f"FI;{dotted(LUME)};2024-01-02;1;7.5;1", header="TP_FUNDO;CNPJ_FUNDO;DT_COMPTC;VL_TOTAL;VL_QUOTA;NR_COTST")
        file, _ = cvm.download(cvm.daily_url("2024-01", []))
        with file:
            self.assertEqual(cvm.read_quotas(file, {(LUME, "")}, "2026-11-16"), {(LUME, ""): {"preco": 7.5, "em": "2024-01-02"}})
        for raw in (b"nada", zipped(outro=["x"]), zipped(inf_diario_fi_1=["A;B"]), zipped(inf_diario_fi_1=[])):
            with self.assertRaisesRegex(cvm.Err, "diferente do esperado"):
                cvm.read_quotas(io.BytesIO(raw), {(LUME, "")}, "2026-11-16")
        good = self.cvm.files["inf_diario_fi_202611.zip"][0]
        with mock.patch.object(cvm, "MAX_READ", 10), self.assertRaises(cvm.Err):
            cvm.read_quotas(io.BytesIO(good), {(LUME, "")}, "2026-11-16")
        with mock.patch.object(cvm, "MAX_DOWNLOAD", 10), self.assertRaises(cvm.Err):
            cvm.download(cvm.daily_url("2026-11", []))

    def test_download_not_changed_missing_and_down(self):
        self.assertEqual(cvm.download(cvm.daily_url("2026-11", []), "n1"), (None, "n1"))
        self.assertEqual(cvm.download(cvm.daily_url("2026-10", [])), (None, ""))
        self.cvm.status = 503
        with self.assertRaisesRegex(cvm.Err, "não respondeu"):
            cvm.download(cvm.daily_url("2026-11", []))
        with self.assertRaisesRegex(cvm.Err, "não respondeu"):
            cvm.download("http://127.0.0.1:9/x", timeout=2)

    def test_what_is_a_cnpj_and_a_subclass(self):
        self.assertEqual([cvm.clean_cnpj(x) for x in (dotted(LUME), LUME, "191", None)], [LUME, LUME, "", ""])
        self.assertEqual([cvm.clean_subclass(x) for x in (" abcde1 ", "", None, "a b")], ["ABCDE1", "", "", ""])
        self.assertEqual([Q.quantity(x) for x in ("2,12345678", 3, True, "x", 0, None)], [2.12345678, 3.0, 0.0, 0.0, 0.0, 0.0])


CNPJS = [f"{k:014d}" for k in range(1, 91)]


class TestManyFunds(unittest.TestCase):
    def test_the_41st_fund_also_changes(self):
        d = {"investimentos": [{"id": f"f{k}", "tipo": "fundo", "cnpj": CNPJS[k], "qtd": 10, "valor": 1} for k in range(90)]}
        self.assertEqual(len(Q.funds(d)), 90)
        self.assertEqual(Q.apply(d, {c: {"preco": 2, "em": "2026-11-12"} for c in CNPJS}), 90)


class TestUpdate(Base):
    def test_off_nothing_leaves(self):
        self.assertEqual(Q.state(), {"ligado": False, "fundos": 2, "sem_cota": [], "dia": "", "atualizado_em": "", "erro": "", "paradas": [], "consulta": Q.tables.address("cvm_fund_page")})
        self.assertFalse(Q.is_due(NOW))
        for c in ({"atualizar": True}, {"procurar": "lume"}):
            with self.assertRaisesRegex(ValueError, "Cota dos fundos"):
                Q.change(c)
        with self.assertRaises(ValueError):
            Q.change({"ligado": "sim"})
        self.assertEqual(self.cvm.asked, [])

    def test_the_value_with_the_day_of_the_quota(self):
        self.on()
        rev = S.load()["rev"]
        st = Q.update(NOW)
        self.assertEqual((st["fundos"], st["dia"], st["sem_cota"], st["erro"]), (2, "2026-11-12", [], ""))
        lume, brisa = self.one("lume"), self.one("brisa")
        self.assertEqual((lume["valor"], lume["data_valor"], lume["cotacao"]), (1050.0, "2026-11-12", {"preco": 10.5, "em": "2026-11-12"}))
        self.assertEqual((brisa["valor"], self.one("cdb")["valor"], S.load()["rev"]), (7.81, 500, rev + 1))
        self.assertEqual(self.months(), [("202611", 200)])
        with open(Q.STATE_FILE, encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["cotas"]), 2, "do arquivo inteiro, só os da casa")

    def test_once_a_day_and_only_when_it_changed(self):
        self.on()
        self.assertTrue(Q.is_due(NOW.replace(hour=3)), "nunca buscou")
        Q.update(NOW)
        self.assertFalse(Q.is_due(NOW.replace(hour=20)))
        self.assertFalse(Q.is_due(datetime(2026, 11, 17, 6, 0)), "antes das 7h")
        self.assertTrue(Q.is_due(datetime(2026, 11, 17, 7, 0)))
        rev = S.load()["rev"]
        Q.update(datetime(2026, 11, 17, 7, 0))
        self.assertEqual((self.months(), S.load()["rev"]), ([("202611", 200), ("202611", 304)], rev))
        self.house(fund("lume", LUME, 200))
        self.assertFalse(Q.is_due(datetime(2026, 11, 17, 8, 0)))
        Q.update(datetime(2026, 11, 17, 8, 0))
        self.assertEqual(self.one("lume")["valor"], 2100.0, "mudou só a quantidade: a cota guardada basta")

    def test_a_new_fund_and_one_that_cvm_does_not_have(self):
        self.on()
        Q.update(NOW)
        self.house(fund("lume", LUME, 1), fund("velho", STALE, 1))
        self.assertTrue(Q.is_due(NOW), "um fundo novo não espera o dia seguinte")
        st = Q.update(NOW)
        self.assertEqual((st["sem_cota"], self.months()[1:]), (["velho"], [("202611", 200), ("202610", 404)]), "procura no mês e no anterior")
        self.assertFalse(Q.is_due(NOW))
        Q.update(datetime(2026, 11, 17, 9, 0))
        self.assertEqual(self.months()[3:], [("202611", 304)], "o que não achou no mês passado não se procura todo dia")

    def test_the_first_days_of_the_month(self):
        self.on()
        Q.update(NOW)
        Q.update(datetime(2026, 12, 1, 9, 0))
        self.assertEqual(self.months()[1:], [("202612", 404)], "a cota de novembro continua valendo")
        self.assertEqual(self.one("lume")["valor"], 1050.0)
        self.house(fund("outra", BRISA, 10))
        Q.update(datetime(2026, 12, 1, 9, 5))
        self.assertEqual((self.one("outra")["valor"], self.months()[2:]), (20.0, [("202612", 404), ("202611", 200)]))

    def test_cvm_down_keeps_what_there_was_and_waits(self):
        self.on()
        Q.update(NOW)
        self.cvm.status = 500
        st = Q.update(datetime(2026, 11, 17, 7, 0))
        self.assertEqual((st["erro"], st["dia"], self.one("lume")["valor"]), (cvm.NO_ANSWER, "2026-11-12", 1050.0))
        self.assertFalse(Q.is_due(datetime(2026, 11, 17, 9, 0)))
        self.assertTrue(Q.is_due(datetime(2026, 11, 17, 10, 1)))
        with mock.patch.object(Q, "update", side_effect=RuntimeError("x")):
            Q.quietly()


class TestSearch(Base):
    def test_by_name_or_cnpj(self):
        self.on()
        lume = {"cnpj": LUME, "subclasse": "", "nome": "LUME AÇÕES FIF RESPONSABILIDADE LIMITADA"}
        self.assertEqual(Q.search("acoes  lume"), {"itens": [lume], "mais": False}, "sem acento, em qualquer ordem; o imobiliário não tem informe diário")
        self.assertEqual(Q.search("00.000.000/0001-91")["itens"], [lume])
        self.assertEqual([(x["cnpj"], x["subclasse"], x["nome"]) for x in Q.search("brisa")["itens"]],
                         [(BRISA, "ABCDE1", "BRISA RENDA FIXA FIF · SUBCLASSE A"), (BRISA, "", "BRISA RENDA FIXA FIF")])
        self.assertEqual(Q.search("velho")["itens"], [], "o cancelado")
        with mock.patch.object(Q, "MAX_FOUND", 1):
            self.assertEqual((len(Q.search("fif")["itens"]), Q.search("fif")["mais"]), (1, True))
        with self.assertRaisesRegex(ValueError, "3 letras"):
            Q.search("lu")
        self.assertEqual([n for n, _ in self.cvm.asked], ["", "registro_fundo_classe.zip"], "olha a pasta e baixa a lista uma vez só: ela fica guardada")

    def test_the_list_gets_old(self):
        self.on()
        self.cvm.status = 500
        with self.assertRaises(cvm.Err):
            Q.search("lume")
        self.cvm.status = None
        Q.search("lume")
        os.utime(Q.LIST_FILE, (1, 1))
        self.cvm.status = 500
        self.assertEqual(len(Q.search("lume")["itens"]), 1, "sem resposta, a de antes")


class TestTools(Base):
    def use(self, tool, **args):
        return S.use_tool({"nome": tool, "argumentos": args, "cliente": "Claude"})["texto"]

    def test_the_list_follows_the_switch(self):
        has = lambda: "procurar_fundo" in [f["nome"] for f in definitions.item_list(S.features(S.load()))]  # noqa: E731
        self.assertFalse(has())
        self.on()
        self.assertTrue(has())
        self.assertIn('"Cota dos fundos":true', S.what_is_enabled(S.load()))

    def test_search_register_and_change(self):
        with self.assertRaisesRegex(definitions.ToolError, "desligada"):
            self.use("procurar_fundo", nome="lume")
        d, today = S.load(), date(2026, 11, 16)
        new = {"nome": "Lume", "tipo": "fundo", "cnpj": dotted(LUME), "quantidade": 10}
        with self.assertRaisesRegex(definitions.ToolError, "desligada"):
            F.call_fn("novo_investimento", new, d, today)
        self.on()
        self.assertEqual(json.loads(self.use("procurar_fundo", nome="lume ações"))["itens"][0]["cnpj"], LUME)
        for bad, why in (({"quantidade": None}, "quantidade de cotas"), ({"tipo": "cdb"}, "só no tipo fundo"), ({"cnpj": "12"}, "14 números")):
            with self.assertRaisesRegex(definitions.ToolError, why):
                F.call_fn("novo_investimento", {**new, **bad}, d, today)
        self.assertIn("10 cotas (o valor acompanha a cota da CVM", F.call_fn("novo_investimento", new, d, today)[0])
        inv = d["investimentos"][-1]
        self.assertEqual((inv["cnpj"], inv["qtd"], inv["valor"]), (LUME, 10.0, 0))
        self.assertIn("quando a cota da CVM chegar", F.call_fn("atualizar_investimento", {"id": inv["id"], "quantidade": 11}, d, today)[0])
        Q.apply(d, {LUME: {"preco": 10.5, "em": "2026-11-12"}})
        text = F.call_fn("atualizar_investimento", {"id": inv["id"], "quantidade": 20}, d, today)[0]
        self.assertIn("20 cotas a R$ 10,50 = R$ 210,00, com a cota de 12/11/2026", text)
        self.assertEqual((inv["valor"], inv["data_valor"]), (210.0, "2026-11-12"))
        item = next(x for x in json.loads(F.call_fn("investimentos", {}, d, today)[0])["investimentos"] if x["id"] == inv["id"])
        self.assertEqual((item["cnpj"], item["quantidade"], item["cota"], item["cota_do_dia"]), (LUME, 20.0, 10.5, "2026-11-12"))

    def test_check_now(self):
        with self.assertRaisesRegex(Exception, "desligada"):
            S.check_now("fundos")
        self.on()
        with mock.patch.object(S.threading, "Thread") as t:
            self.assertIn("Buscando a cota", S.check_now("fundos"))
            self.assertIs(t.call_args.kwargs["target"], Q.quietly)
            self.use("novo_investimento", nome="Brisa", tipo="fundo", cnpj=BRISA, quantidade=1)
            self.assertIs(t.call_args.kwargs["target"], Q.quietly, "o fundo novo já busca a cota")
        self.house()
        with self.assertRaisesRegex(Exception, "Nenhum investimento"):
            S.check_now("fundos")

    def test_the_routes(self):
        from tests.base import Server
        s = Server(env={"GERENCIA_CVM": self.cvm.url})
        self.addCleanup(s.stop)
        self.assertEqual(s.get("/api/fundos")[2]["ligado"], False)
        self.assertEqual(s.post("/api/fundos", {"procurar": "lume"})[0], 400)
        self.assertEqual(s.post("/api/fundos", {"ligado": True})[2]["ligado"], True)
        self.assertEqual(s.post("/api/fundos", {"procurar": "lume"})[2]["itens"][0]["cnpj"], LUME)


if __name__ == "__main__":
    unittest.main()
