"""A tabela de preços da Anvisa (cmed.py) e o que a lista e as ferramentas dizem dela. A planilha e a página são de mentira (fake_cmed.py), com o
mesmo cabeçalho das de verdade."""
import json
import os
import sys
import time
import unittest
import zipfile
from datetime import datetime, timedelta
import unittest.mock as mock

from support import APP
from fake_cmed import HEADER, COM30, ROWS, WITHOUT, Anvisa, code_id, row, spreadsheet
from test_api_routes import RouteList

if APP not in sys.path:
    sys.path.insert(0, APP)
from integrations import cmed  # noqa: E402
from services import official_tables  # noqa: E402

DAY = "2026-12-29"
ES = official_tables.medicine_icms("ES", DAY)
LOS = "Losartana 50 mg 30 comprimidos"


def base(case_item, rows=None):
    """A base feita da planilha de mentira, numa pasta do teste."""
    import tempfile
    folder = tempfile.TemporaryDirectory()
    file = os.path.join(folder.name, "p.xlsx")
    with open(file, "wb") as f:
        f.write(spreadsheet(rows))
    cmed.assemble(file, os.path.join(folder.name, "b.db"), "20261224112947124")
    b = cmed.Base(os.path.join(folder.name, "b.db"))
    case_item.addCleanup(folder.cleanup)
    case_item.addCleanup(b.closes)
    return b


class TheSpreadsheet(unittest.TestCase):
    def writes(self, datum):
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        file = os.path.join(d, "p.xlsx")
        with open(file, "wb") as f:
            f.write(datum)
        return file

    def test_o_link_da_mais_nova_so_no_mesmo_site(self):
        p = ('<a href="/cmed/arquivos/lista_pmc_20260110_101010101.xlsx/@@download/file">x</a><a href="/cmed/arquivos/lista_pmc_20261224_112947124.xlsx/@@download/file">x</a>'
             '<a href="/cmed/arquivos/lista_pf_20261225_101010101.xlsx">x</a><a href="https://outro.exemplo/lista_pmc_20991231_000000000.xlsx">x</a>')
        self.assertEqual(cmed.find_link(p, "https://www.exemplo/cmed/precos"), ("https://www.exemplo/cmed/arquivos/lista_pmc_20261224_112947124.xlsx/@@download/file", "20261224112947124"))
        self.assertEqual(cmed.find_link("<a href='x'>nada</a>", "https://www.exemplo/cmed"), (None, ""))

    def test_the_link_by_what_it_is_and_not_by_the_name_of_the_file(self):
        page = "https://www.exemplo/cmed/precos"
        for link, version in (('<a class="x" href="arquivos/PMC-2027-01-15.xlsx">Baixar</a>', "20270115"), ("<a href='/a/planilha_nova.xlsx/@@download/file' title='x'><b>PMC</b> - xls (15/01/2027)</a>", "20270115"),
                              ('<a href="/a/xls_conformidade_15012027.xlsx">Preço Máximo ao Consumidor</a>', "20270115"), ('<a href="/a/Pre%C3%A7os%20m%C3%A1ximos%20ao%20consumidor_20270115_093000000.xlsx/view">xls</a>', "20270115093000000")):
            with self.subTest(link):
                url, found = cmed.find_link('<a href="/a/lista_pmvg_20280101_1.xlsx">PMVG - xls</a><a href="/a/lista_pf_20280101_1.xlsx">PF</a><a href="/a/pmc.pdf">PMC - pdf</a>' + link, page)
                self.assertEqual(found, version)
                self.assertTrue(url.startswith("https://www.exemplo/"))
        self.assertEqual(cmed.find_link('<a href="/a/x_20270115_1.xlsx">Preço máximo de venda ao governo (PMC e PMVG)</a>', page), (None, ""))
        first, second = (cmed.find_link(f'<a href="/a/{name}.xlsx">PMC</a>', page)[1] for name in ("lista", "lista-nova"))
        self.assertRegex(first, r"^x[0-9a-f]{12}$", "sem um dia, um código do nome")
        self.assertNotEqual(first, second)

    def test_le_as_colunas_pelo_nome_e_de_qualquer_jeito_de_guardar_o_texto(self):
        a, b = (list(cmed.read_spreadsheet(self.writes(spreadsheet(texts=t)))) for t in (True, False))
        self.assertEqual(a, b)
        self.assertEqual(len(a), len(ROWS))
        self.assertEqual((a[0]["subst"], a[0]["ean1"], a[0]["pmc 17"], a[0]["pmc 19.5"], a[0]["vendido"]), ("LOSARTANA POTÁSSICA", code_id(1), "78,20", "80,70", "Sim"))
        self.assertEqual(len({k for k in a[0] if k.startswith("pmc ")}), 13, "sem as colunas ALC")
        turnover = [HEADER[::-1], *(x[::-1] for x in ROWS)]
        self.assertEqual(list(cmed.read_spreadsheet(self.writes(spreadsheet(turnover[1:], turnover[0])))), a, "a ordem das colunas pode mudar")

    def test_o_que_nao_e_a_planilha(self):
        with self.assertRaisesRegex(ValueError, "colunas"):
            list(cmed.read_spreadsheet(self.writes(spreadsheet(header=["A", "B"]))))
        with self.assertRaises(zipfile.BadZipFile):
            list(cmed.read_spreadsheet(self.writes(b"<html>")))
        many_list = [["x"]] * 400
        with self.assertRaisesRegex(ValueError, "colunas"):
            list(cmed.read_spreadsheet(self.writes(spreadsheet(many_list, ["A"]))))
        for limit, v in (("OPEN_MAX", 500), ("MAX_ROWS", 3), ("TEXTS_MAX", 5)):
            with mock.patch.object(cmed, limit, v), self.assertRaisesRegex(ValueError, "grande demais"):
                list(cmed.read_spreadsheet(self.writes(spreadsheet())))
        with mock.patch.object(cmed, "CHUNK", 64), self.assertRaisesRegex(ValueError, "grande demais"):  # uma linha que não acaba
            list(cmed.read_spreadsheet(self.writes(spreadsheet())))

    def test_a_base_que_nao_se_fez_nao_estraga_a_de_antes(self):
        file = self.writes(spreadsheet())
        db = file + ".db"
        self.assertEqual(cmed.assemble(file, db, "v1"), len([x for x in ROWS if x[HEADER.index("RESTRIÇÃO HOSPITALAR")] != "Sim"]))
        with open(db + ".novo", "w"):  # o resto de uma vez que caiu no meio
            pass
        cmed.assemble(file, db, "v2")
        for bad in (spreadsheet([]), spreadsheet(header=["A"])):
            with self.assertRaises(ValueError):
                cmed.assemble(self.writes(bad), db, "v3")
        b = cmed.Base(db)
        self.addCleanup(b.closes)
        self.assertEqual((b.version, os.path.exists(db + ".novo")), ("v2", False))


class TheDose(unittest.TestCase):
    def test_a_substancia_sem_a_agua_e_sem_a_ordem(self):
        self.assertEqual(cmed.key("AMOXICILINA TRI-HIDRATADA;CLAVULANATO DE POTÁSSIO"), cmed.key("clavulanato de potássio + amoxicilina"))
        self.assertEqual(cmed.key("DIPIRONA MONOIDRATADA"), "dipirona")
        self.assertEqual(cmed.key("CLORETO DE SÓDIO"), "cloreto sodio")
        self.assertNotEqual(cmed.key("DICLOFENACO SÓDICO"), cmed.key("DICLOFENACO POTÁSSICO"))
        self.assertEqual(cmed.key(""), "")

    def test_as_doses(self):
        for t, d in (("50 mg", ["50000"]), ("1 g", ["1e+06"]), ("250 mg/5 ml", ["50000/ml"]), ("1.000 ui", ["1000ui"]), ("(50 + 1000) mg", ["1e+06", "50000"]), ("100 mcg/dose", ["100/dose"]), ("12,5 mg", ["12500"])):
            self.assertEqual(cmed.doses(t)[0], d, t)
        self.assertEqual(cmed.doses("1000 mg")[0], cmed.doses("1 g")[0])

    def test_a_apresentacao(self):
        a = cmed.presents(COM30)
        self.assertEqual(a, {"doses": "50000", "forma": "com", "quant": "30", "dose": "50 mg"})
        self.assertEqual(cmed.presents("500 MG/ML SOL OR CT FR GOT PLAS OPC X 20 ML")["quant"], "20ml")
        self.assertEqual(cmed.presents("50 MG/ML PO SUS OR CT FR VD X 100 ML")["forma"], "sus")
        self.assertEqual(cmed.presents("1 G PO SOL INJ CT FA VD")["forma"], "sol po inj")
        self.assertEqual(cmed.presents("500 MG COM LIB PROL CT BL X 30")["forma"], "com lib prol")
        self.assertEqual(cmed.presents("20 MG CAP CT 2 BL X 14")["quant"], "", "duas cartelas: não dá para saber")
        for bad in ("", "KIT COM 3 PARTES", "COM CT BL X 10", "50 MG COM", "3 X 50 MG COM CT BL X 10"):
            self.assertIsNone(cmed.presents(bad), bad)

    def test_o_nome_do_item(self):
        n = cmed.of_name("Losartana Potássica 50mg c/ 30 comprimidos")
        self.assertEqual((n["doses"], n["quant"], n["formas"]), ("50000", "30", [("com", "drg", "pas")]))
        self.assertEqual(cmed.of_name("Creme 20 mg/g 30 g")["quant"], "30g")
        self.assertEqual(cmed.of_name("Xarope 100 mg/5 ml 120 ml")["quant"], "120ml")
        self.assertEqual(cmed.of_name("Remédio 50 mg 30 comprimidos ou 60 comprimidos")["quant"], "", "duas quantidades: nenhuma")
        self.assertIsNone(cmed.of_name("Arroz"))

    def test_por_extenso(self):
        self.assertEqual([cmed.quant_txt(*x) for x in (("30", "com"), ("1", "cap"), ("20ml", "sol"), ("1.5g", "gel"), ("8", "sup"), ("", "com"))],
                         ["30 comprimidos", "1 cápsula", "20 ml", "1,5 g", "8 unidades", ""])
        self.assertEqual(cmed.search_name("AMOXICILINA TRI-HIDRATADA;CLAVULANATO DE POTÁSSIO", "(875 + 125) MG", "com", "14 comprimidos"), "Amoxicilina + clavulanato 875 mg + 125 mg 14 comprimidos")
        self.assertEqual(cmed.search_name("CLORIDRATO DE METFORMINA", "500 MG", "com lib prol", "30 comprimidos"), "Metformina 500 mg XR 30 comprimidos")
        self.assertEqual(cmed.search_name("CLORETO DE SÓDIO", "9 MG/ML", "sol nas", "30 ml"), "Cloreto de sódio 9 mg/ml nasal 30 ml")


class TheQuery(unittest.TestCase):
    def setUp(self):
        self.b = base(self)

    def sees(self, name, ean="", uf="ES"):
        x = self.b.query(name, ean, official_tables.medicine_icms(uf, DAY))
        return x and (x["genericos"], x["maximo"], x["receita"])

    def test_pelo_nome(self):
        self.assertEqual(self.sees(LOS), (3, None, True), "o máximo muda de laboratório para laboratório: sem ele no nome, não há")
        self.assertEqual(self.sees("Losartana 50 mg Lume 30 comprimidos"), (3, 38.2, True))
        self.assertEqual(self.sees("Cozalume 50 mg 30 comprimidos"), (3, 78.2, True))
        self.assertEqual(self.sees("Cozalume 50 mg 60 comprimidos"), (1, 150.0, True), "outra quantidade, outro preço")
        self.assertEqual(self.sees("Cozalume 50 mg"), (3, None, True), "sem a quantidade, nenhum preço máximo")
        self.assertEqual(self.sees("Zartalume 50 mg 30 comprimidos"), (3, 44.0, True))
        self.assertEqual(self.sees("Losartana + hidroclorotiazida 50 mg + 12,5 mg 30 comprimidos"), (1, None, True))
        self.assertEqual(self.sees("Cetoconazol creme 20 mg/g 30 g"), (1, None, False))

    def test_na_duvida_nada(self):
        for name in ("Losartana", "Losartana 25 mg", "Losartana + hidroclorotiazida 50 mg", "Losartana 50 mg para cachorro", "Losartana xarope 50 mg", "Losartana 50 mg manipulada",
                     "Losartana HCT 50 mg", "Losartana 50 mg 45 comprimidos", "Arroz 5 kg", "Vitamina 50 mg", ""):
            self.assertIsNone(self.b.query(name, "", ES), name)

    def test_a_forma(self):
        self.assertEqual(self.sees("Glifalume XR 500 mg 30 comprimidos"), (1, 12.0, True))
        self.assertEqual(self.sees("Metformina 500 mg 30 comprimidos"), (1, None, True))
        self.assertEqual(self.b.query("Metformina XR 500 mg 30 comprimidos", "", ES)["busca"], "Metformina 500 mg XR 30 comprimidos")
        self.assertEqual(self.sees("Loselume 20 mg 28 cápsulas"), (0, 120.0, True))

    def test_pelo_codigo_de_barras(self):
        x = self.b.query("Remédio da pressão", code_id(1), ES)
        self.assertEqual((x["genericos"], x["maximo"], x["quantos"], x["nome_diz"], x["lab"]), (3, 78.2, "30 comprimidos", False, False))
        self.assertTrue(self.b.query("Cozalume 50 mg 30 comprimidos", code_id(1), ES)["lab"])
        self.assertEqual(self.sees(LOS, "7899999999999"), (3, None, True), "o código que não está na tabela: pelo nome")

    def test_o_estado(self):
        for uf, v in (("ES", 78.2), ("SP", 79.2), ("RJ", 83.2), ("AL", 81.7), ("", None), ("XX", None)):
            self.assertEqual(self.sees("Cozalume 50 mg 30 comprimidos", "", uf)[1], v, uf)
        self.assertEqual(self.sees("Losartana 50 mg Lume 30 comprimidos", "", "SP")[1], 33.2, "o genérico tem 12% em São Paulo")
        rates = {r for uf in official_tables.STATES for r in official_tables.medicine_icms(uf, DAY) if r}
        self.assertLessEqual(rates, set(self.b.tax_rates))

    def test_liberado_e_isento_sem_o_maximo(self):
        self.assertEqual(self.sees("Dipirona gotas 500 mg/ml 20 ml"), (2, None, False))
        self.assertEqual(self.sees("Novalume 1 g 10 comprimidos", code_id(31)), (0, None, False))
        self.assertEqual(self.sees("Metformina 500 mg 30 comprimidos", code_id(41)), (1, None, True))

    def test_o_que_a_farmacia_vende_e_generico(self):
        target = self.b.query("Cozalume 50 mg 30 comprimidos", "", ES)["alvo"]
        for product, eh in (("Losartana Potássica 50mg Genérico Lume 30 Comprimidos", True), ("Losartana 50 mg c/ 30", True), ("Losartana 50 mg 60 comprimidos", False), ("Losartana 100 mg 30 comprimidos", False),
                            ("Zartalume 50 mg 30 comprimidos", False), ("Losartana 50 mg", False), ("Shampoo", False), ("Dipirona 50 mg 30 comprimidos", False)):
            self.assertEqual(self.b.is_generic(product, target), eh, product)
        self.assertFalse(self.b.is_generic(LOS, dict(target, quant="")))

    def test_o_codigo_repetido_em_duas_apresentacoes(self):
        b = base(self, [row("LOSARTANA POTÁSSICA", "LUME", "LOSARTANA POTÁSSICA", COM30, "Genérico", 38, code_id(1)),
                        row("LOSARTANA POTÁSSICA", "LUME", "LOSARTANA POTÁSSICA", COM30.replace("30", "60"), "Genérico", 70, code_id(1))])
        self.assertIsNone(b.query("Caixa branca", code_id(1), ES))

    def test_a_frase(self):
        brl = lambda v: f"R$ {v:.2f}".replace(".", ",")  # noqa: E731
        x = {"genericos": 3, "receita": True, "maximo": 78.2, "quantos": "", "acima_nomes": ["Drogaria Sol"], "conferir": True, "mais_barato": {"nome": "Losartana Lume", "preco": 12.4, "loja": "Farmácia Lua"}}
        self.assertEqual(cmed.sentence(x, brl), "há 3 genéricos com a mesma substância e dose, o mais barato por R$ 12,40 no Farmácia Lua (Losartana Lume); com receita, a troca é com o farmacêutico "
                         "ou o médico; preço máximo por lei R$ 78,20, e passa dele o preço de Drogaria Sol; confirmar se é o mesmo laboratório; quem pagou acima pode reclamar, com a nota, no Procon e na Anvisa")
        self.assertEqual(cmed.sentence({"genericos": 1, "receita": False, "maximo": None}, brl), "há 1 genérico com a mesma substância e dose")
        self.assertEqual(cmed.sentence({"genericos": 0, "receita": True, "maximo": 5, "quantos": "20 ml"}, brl), "preço máximo por lei R$ 5,00 (20 ml)")


class InList(RouteList):
    def setUp(self):
        super().setUp()
        S = self.S
        for name, file in (("CMED_BASE", "cmed.db"), ("CMED_STATE", "cmed.json"), ("CMED_IN_WORKS", "cmed-obra")):
            setattr(S, name, os.path.join(S.DATA, file))
        self.addCleanup(self.clean)
        self.clean()
        a = Anvisa()
        a.__enter__()
        self.addCleanup(a.__exit__)
        self.a = a
        for target, v in (("CMED_PAGE", a.page), ("fuel_city", lambda cfg=None: ("Exemplópolis", "ES"))):
            p = mock.patch.object(S, target, v)
            p.start()
            self.addCleanup(p.stop)

    def clean(self):
        S = self.S
        S._cmed_close()
        S.CMED.update(rodando=False, erro="", falhou=0.0, uf_mudo=0.0)
        S._robots_agreg.clear()
        for file in (S.CMED_BASE, S.CMED_STATE):
            if os.path.exists(file):
                os.remove(file)

    def turns_on(self, item_list, is_enabled=True, **more):
        cfg = self.S.load_config()
        cfg.update({"cep": "01001-000", "categorias": ["farmacias"], "lista": item_list, "repor": {"generico": is_enabled, "sem_generico": not is_enabled}, **more})
        return self.S.write_config(cfg)

    def lowers(self, **more):
        t = self.S.cmed_start(self.S.load_config(), **more)
        if t:
            t.join(60)
            self.assertFalse(t.is_alive())
        return t

    def price_values(self, price_values, similar=(), offers=()):
        S = self.S
        networks = [{"id": "farm-sol", "nome": "Drogaria Sol"}, {"id": "farm-lua", "nome": "Farmácia Lua"}]
        S.write_json(S.OFFERS, {"versao": 2, "gerado_em": S.now(), "categorias": [{"id": "farmacias", "nome": "Farmácias", "singular": "farmácia", "redes": networks, "cupons": [], "ofertas": list(offers),
                                  "lojas": [{"rede": r["id"], "distancia_km": 1.0} for r in networks]}],
                                  "lista": [{"produto": n, "precos": p, "similares": list(similar)} for n, p in price_values.items()]})

    def test_a_janela_so_com_os_genericos_iguais(self):
        S = self.S
        self.turns_on([{"produto": "Cozalume 50 mg 30 comprimidos"}])
        rows = [{"nome": n} for n in ("Losartana Potássica 50mg Genérico Lume 30 Comprimidos", "Cozalume 50 mg 60 comprimidos", "Losartana 100 mg 30 comprimidos")]
        self.assertEqual(S.generics_only({"linhas": rows}, "Cozalume 50 mg 30 comprimidos")["linhas"], [], "sem a tabela, nada: na dúvida, não troca")
        self.lowers()
        self.assertEqual(S.generics_only({"linhas": rows, "em": "x"}, " Cozalume 50 mg  30 comprimidos"), {"linhas": rows[:1], "em": "x"})
        self.assertEqual(S.generics_only({"linhas": rows}, ""), {"linhas": rows}, "o Escolher a marca segue com todas")
        self.assertEqual(S.generics_only({"estado": "fila"}, "Arroz 5 kg"), {"estado": "fila", "linhas": []})

    def test_desligado_nada_vai_para_a_internet(self):
        self.turns_on([{"produto": LOS}], is_enabled=False)
        self.assertIsNone(self.lowers())
        self.S.cmed_right_away()
        self.assertEqual((self.S.generics([(LOS, "", "")]), self.a.requests), ({"ligado": False, "buscando": False, "aviso": "", "tabela": "", "velha": False, "pagina": self.a.page, "uf": "", "icms": None, "itens": {}}, []))

    def test_baixa_uma_vez_e_so_troca_com_uma_nova(self):
        S = self.S
        self.turns_on([{"produto": LOS}])
        self.assertTrue(self.lowers())
        self.assertEqual(S.CMED["erro"], "")
        self.assertEqual(self.a.requests, ["/robots.txt", "/cmed/precos", "/cmed/precos/arquivos/lista_pmc_20261224_112947124.xlsx/@@download/file"])
        self.assertEqual((os.path.exists(S.CMED_BASE), os.path.exists(S.CMED_IN_WORKS), S.cmed_stored()), (True, False, {"conferido": S.today_br(), "versao": "20261224112947124"}))
        self.assertEqual(S.generics([(LOS, "", "")])["tabela"], "2026-12-24")
        self.assertIsNone(self.lowers(), "uma vez por semana")
        # uma semana depois: confere a página; a mesma tabela não baixa de novo
        self.a.requests.clear()
        S.write_json(S.CMED_STATE, {"conferido": "2026-01-01", "versao": "20261224112947124"})
        self.assertTrue(self.lowers())
        self.assertEqual((self.a.requests, S.cmed_stored()["conferido"]), (["/cmed/precos"], S.today_br()))
        # uma nova: troca a base que está aberta
        self.a.version, self.a.file = "20270115_090000000", spreadsheet(ROWS[:4])
        S.write_json(S.CMED_STATE, {"conferido": "2026-01-01", "versao": "20261224112947124"})
        self.assertTrue(self.lowers())
        r = S.generics([(LOS, "", "")])
        self.assertEqual((r["tabela"], r["itens"][LOS]["genericos"]), ("2027-01-15", 2))

    def test_a_file_without_a_day_in_the_name(self):
        S = self.S
        self.turns_on([{"produto": LOS}])
        real = S.cmed.find_link
        with mock.patch.object(S.cmed, "find_link", lambda page, where: (real(page, where)[0], "xabc")):
            self.lowers()
            self.assertEqual((S.generics([(LOS, "", "")])["tabela"], S.cmed_stored()["versao"]), (S.today_br(), S.today_br().replace("-", "") + "xabc"), "vale o dia em que ela chegou")
            S.write_json(S.CMED_STATE, {"conferido": "2026-01-01", "versao": "20260101xabc"})
            self.a.requests.clear()
            self.lowers()
            self.assertEqual((self.a.requests, S.cmed_stored()["versao"]), (["/cmed/precos"], "20260101xabc"), "a mesma não baixa de novo, e o dia dela fica")

    def test_the_table_with_more_than_sixty_days_says_its_day(self):
        S, brand = self.S, "Cozalume 50 mg 30 comprimidos"
        self.turns_on([{"produto": brand}])
        for days, old in ((60, False), (61, True)):
            day = (datetime.strptime(S.today_br(), "%Y-%m-%d") - timedelta(days=days)).date()
            self.clean()
            self.a.version = f"{day:%Y%m%d}_090000000"
            self.lowers()
            r = S.generics([(brand, "", "")])
            with self.subTest(days):
                self.assertEqual((r["velha"], r["tabela"], r["itens"][brand].get("tabela_velha", "")), (old, day.isoformat(), f"{day:%d/%m/%Y}" if old else ""))
                self.assertEqual(f"pela tabela da Anvisa de {day:%d/%m/%Y}, que tem mais de 60 dias" in S.cmed.sentence(r["itens"][brand], S.br_price), old)

    def test_o_que_da_errado_fica_dito_e_espera(self):
        S = self.S
        self.turns_on([{"produto": LOS}])
        self.a.robots = "User-agent: *\nDisallow: /cmed\n"
        self.assertTrue(self.lowers())
        self.assertEqual((S.CMED["erro"], self.a.requests), (S.CMED_WITHOUT_OPEN, ["/robots.txt"]))
        self.assertIsNone(self.lowers(), "depois de um erro, espera 6 horas")
        self.a.robots = "User-agent: *\nDisallow: /cmed/precos/arquivos\n"
        S._robots_agreg.clear()
        self.lowers(once_more=True)
        self.assertEqual(S.CMED["erro"], S.CMED_WITHOUT_OPEN)
        self.a.robots, self.a.no_link = "", True
        S._robots_agreg.clear()
        self.lowers(once_more=True)
        self.assertIn("Não achei a tabela", S.CMED["erro"])
        self.a.no_link, self.a.file = False, b"<html>fora do ar</html>"
        self.lowers(once_more=True)
        self.assertIn("Não consegui ler", S.CMED["erro"])
        with mock.patch.object(S.cmed, "LOW_MAX", 10):
            self.lowers(once_more=True)
        self.assertIn("grande demais", S.CMED["erro"])
        self.a.code = 500
        self.lowers(once_more=True)
        self.assertEqual(S.CMED["erro"], S.CMED_WITHOUT_OPEN)
        self.assertEqual((S.generics([(LOS, "", "")])["aviso"], os.path.exists(S.CMED_BASE), os.path.exists(S.CMED_IN_WORKS)), (S.CMED_WITHOUT_OPEN, False, False))
        S.CMED["falhou"] = time.time() - S.CMED_WAIT - 1
        self.a.code, self.a.file = 200, spreadsheet()
        S.cmed_right_away()
        for _ in range(600):
            if not S.CMED["rodando"]:
                break
            time.sleep(0.05)
        self.assertEqual((S.CMED["erro"], os.path.exists(S.CMED_BASE)), ("", True))

    def test_desligar_no_meio_e_comecar_do_zero(self):
        S = self.S
        self.turns_on([{"produto": LOS}])
        src = S.subprocess.run

        def disables(*a, **k):
            r = src(*a, **k)
            self.assertNotIn("SUPERVISOR_TOKEN", k["env"])
            self.assertEqual(a[0][1], "-I")
            self.turns_on([{"produto": LOS}], is_enabled=False)
            return r
        with mock.patch.object(S.subprocess, "run", disables):
            self.lowers()
        self.assertEqual((os.path.exists(S.CMED_BASE), os.path.exists(S.CMED_STATE), S.CMED["erro"]), (False, False, ""))
        self.turns_on([{"produto": LOS}])
        self.lowers()
        self.assertTrue(S.generics([(LOS, "", "")])["itens"])
        for file in ("cmed.db", "cmed.json"):
            self.assertNotIn(file, S.BACKUP_DATA)
        S.reset()
        self.assertEqual((os.path.exists(S.CMED_BASE), os.path.exists(S.CMED_STATE), S._cmed_base()), (False, False, None))

    def test_a_base_estragada_sai(self):
        S = self.S
        self.turns_on([{"produto": LOS}])
        with open(S.CMED_BASE, "wb") as f:
            f.write(b"nada disso")
        self.assertEqual((S.generics([(LOS, "", "")])["itens"], os.path.exists(S.CMED_BASE)), ({}, False))
        with open(S.CMED_BASE, "wb") as f:
            f.write(b"nada disso")
        with mock.patch.object(S.os, "remove", side_effect=OSError):
            self.assertIsNone(S._cmed_base())

    def test_os_precos_da_casa(self):
        S = self.S
        coza = "Cozalume 50 mg 30 comprimidos"
        self.turns_on([{"produto": coza}, {"produto": LOS, "ean": code_id(10)}])
        self.lowers()
        gen = "Losartana Potássica 50mg Genérico Lume 30 comprimidos"
        # acima do máximo: 78,20 em SC; o frete não conta no preço do remédio
        self.price_values({coza: {"farm-sol": 81.9, "farm-lua": {"preco": 77.0, "frete": 9.9}}, LOS: {"farm-sol": 45.0}},
                    similar=[{"rede": "farm-lua", "nome": gen, "preco": 13.5, "quantidade": 30, "unidade": "un"}, {"rede": "sumiu", "nome": gen, "preco": 1.0}])
        r = S.generics([(coza, "", ""), (LOS, code_id(10), ""), ("Losartana 50 mg", "", "petshops"), ("Novalume 1 g 10 comprimidos", "", ""), ("Arroz", "", "")])
        x = r["itens"][coza]
        self.assertEqual((r["uf"], x["genericos"], x["maximo"], x["acima"], x["acima_nomes"], x["conferir"], x["quantos"]), ("ES", 3, 78.2, ["farm-sol"], ["Drogaria Sol"], False, ""))
        self.assertEqual(x["mais_barato"], {"nome": gen, "preco": 13.5, "loja": "Farmácia Lua"})
        self.assertEqual(len(x["laboratorios"]), 3, "um nome para cada genérico, para mostrar no balcão")
        self.assertTrue(all(lab.endswith("Farmacêutica Ltda") for lab in x["laboratorios"]), x["laboratorios"])
        self.assertEqual(S.recipe_row(S.load_config(), S.read_json(S.OFFERS), [coza, "Arroz"]), [f"Leve a receita: {coza}."])
        y = r["itens"][LOS]
        self.assertEqual((y["maximo"], y["acima"], y["conferir"]), (38.2, ["farm-sol"], True), "o código diz o laboratório e o nome não: confira")
        self.assertEqual(set(r["itens"]), {coza, LOS})
        # duas caixas juntas, no nome da loja ou no do item: o máximo é de uma, e a conta não se faz
        self.price_values({coza: {"farm-sol": {"preco": 140.0, "obs": "Cozalume 50 mg 2 caixas com 30 comprimidos"}, "farm-lua": 90.0}})
        self.assertEqual(S.generics([(coza, "", "")])["itens"][coza]["acima"], ["farm-lua"])
        for name in ("Cozalume 50 mg 2 caixas com 30 comprimidos", "Kit Cozalume 50 mg 30 comprimidos", "Cozalume 50 mg 30 comprimidos leve 2 pague 1"):
            self.price_values({name: {"farm-sol": 140.0}})
            self.assertEqual((S.generics([(name, "", "")])["itens"].get(name) or {"acima": []})["acima"], [], name)
        # a oferta da farmácia e a busca do Escolher a marca também contam; o que não sai menos que o item, não aparece
        self.price_values({coza: {"farm-sol": 70.0}}, offers=[{"rede": "farm-sol", "produto": gen, "preco_oferta": 12.4}, {"rede": "farm-sol", "produto": "Losartana 100 mg 30 comprimidos", "preco_oferta": 5}])
        self.assertEqual(S.generics([(coza, "", "")])["itens"][coza]["mais_barato"], {"nome": gen, "preco": 12.4, "loja": "Drogaria Sol"})
        self.price_values({coza: {"farm-sol": 11.0}}, offers=[{"rede": "farm-sol", "produto": gen, "preco_oferta": 12.4}])
        self.assertIsNone(S.generics([(coza, "", "")])["itens"][coza]["mais_barato"])
        self.price_values({coza: {"farm-sol": 70.0}})
        S.store_brands(LOS, {"item": LOS, "em": S.now(), "linhas": [{"chave": "x", "nome": gen, "preco": 11.9, "loja": "Farmácia Lua"}, 3], "lojas": ["Farmácia Lua"]})
        self.assertEqual(S.generics([(coza, "", "")])["itens"][coza]["mais_barato"]["preco"], 11.9)
        S.store_brands(LOS, {"item": LOS, "em": "2026-01-01T00:00:00+00:00", "linhas": [{"chave": "x", "nome": gen, "preco": 11.9, "loja": "Farmácia Lua"}]})
        self.assertIsNone(S.generics([(coza, "", "")])["itens"][coza]["mais_barato"], "o de mais de uma semana, não")

    def test_o_generico_so_das_lojas_da_casa_e_com_o_desconto(self):
        """A farmácia desligada não é indicada, e o desconto fixo da loja entra na conta do genérico como na do remédio."""
        S, coza, gen = self.S, "Cozalume 50 mg 30 comprimidos", "Losartana Potássica 50mg Genérico Lume 30 comprimidos"
        self.turns_on([{"produto": coza}])
        self.lowers()

        def found(**more):
            self.turns_on([{"produto": coza}], **{"descontos": {}, "lojas": {}, **more})
            self.price_values({coza: {"farm-sol": 12.0}}, similar=[{"rede": "farm-lua", "nome": gen, "preco": 13.0, "quantidade": 30, "unidade": "un"}])
            return S.generics([(coza, "", "")])["itens"][coza]["mais_barato"]

        self.assertIsNone(found(), "R$ 13,00 não é mais barato que R$ 12,00")
        self.assertEqual(found(descontos={"farm-lua": {"pct": 20}}), {"nome": gen, "preco": 10.4, "loja": "Farmácia Lua"})
        self.assertIsNone(found(descontos={"farm-lua": {"pct": 20}}, lojas={"ignorar": ["farm-lua"]}))

    def test_o_icms_que_a_pessoa_escolheu(self):
        S, coza, gen = self.S, "Cozalume 50 mg 30 comprimidos", "Losartana 50 mg Lume 30 comprimidos"
        self.turns_on([{"produto": coza}])
        self.lowers()

        def maximum(own=None, uf="ES"):
            cfg = dict(S.load_config(), repor={"generico": True, "icms": own})
            with mock.patch.object(S, "home_state_code", lambda cfg: uf):
                r = S.generics([(coza, "", ""), (gen, "", "")], cfg)
            return [r["itens"][n]["maximo"] for n in (coza, gen)], r["icms"]
        self.assertEqual(maximum(), ([78.2, 38.2], {"tabela": "17", "conferida": S.TABLES.updated("medicine-icms"), "opcoes": S.rate_columns()}))
        self.assertEqual(maximum("22")[0], [83.2, 43.2])
        for wrong in ("16", "22%", 22, ["22"]):
            self.assertEqual(maximum(wrong)[0], [78.2, 38.2], "só vale o que a planilha tem")
        self.assertEqual(maximum("22", "SP")[0], [83.2, 33.2], "o dos genéricos continua o da tabela")
        self.assertEqual(maximum("22", ""), ([None, None], None), "sem o estado, nenhum preço máximo")

    def test_o_unico_generico_e_ele_mesmo(self):
        self.turns_on([])
        self.lowers()
        self.assertEqual(self.S.generics([("Metformina 500 mg 30 comprimidos", "", "")])["itens"], {})

    def test_o_estado_da_casa(self):
        S = self.S
        cfg = self.turns_on([])
        self.assertEqual((S.home_state_code({}), S.home_state_code(cfg)), ("", "ES"))
        times = []
        with mock.patch.object(S, "fuel_city", lambda cfg=None: times.append(1) or (None, None)):
            self.assertEqual((S.home_state_code(cfg), S.home_state_code(cfg), len(times)), ("", "", 1), "o serviço mudo não é perguntado a toda hora")

    def test_a_rota(self):
        S = self.S
        self.turns_on([{"produto": LOS}])
        items = [{"produto": LOS}, {"produto": ""}, 3]
        with mock.patch.object(S, "cmed_start") as c:
            st, j = self.asks("POST", "/api/genericos", {"itens": items, "de_novo": True})[:2]
            self.assertEqual((st, c.call_args.kwargs), (200, {"once_more": True}))
        self.lowers()
        j = self.asks("POST", "/api/genericos", {"itens": items})[1]
        j = j if isinstance(j, dict) else json.loads(j)
        self.assertEqual({k: (v["genericos"], v["busca"]) for k, v in j["itens"].items()}, {LOS: (3, LOS)})
        self.assertEqual(self.asks("POST", "/api/genericos", {"itens": "x"})[0], 400)
        self.assertEqual(self.asks("POST", "/api/genericos", "{")[0], 400)

    def test_as_ferramentas(self):
        S = self.S
        coza = "Cozalume 50 mg 30 comprimidos"
        self.a.version = S.today_br().replace("-", "") + "_112947124"  # com mais de 60 dias, a frase diz também a idade da tabela
        self.turns_on([{"produto": coza}, {"produto": "Arroz"}])
        self.lowers()
        self.price_values({coza: {"farm-sol": 81.9}})
        for t in (S.use_tool("lista", {}), S.use_tool("preco", {"produto": "Cozalume"})):
            self.assertIn("há 3 genéricos com a mesma substância e dose; com receita, a troca é com o farmacêutico ou o médico; preço máximo por lei R$ 78,20, e passa dele o preço de Drogaria Sol", t.replace("\xa0", " "))
        self.assertIn("há 3 genéricos", S.use_tool("preco", {"produto": LOS}), "o que não está na lista também")
        self.assertIn('"remedio_mais_barato": true', S.use_tool("opcoes", {}).replace("True", "true"))
        self.assertIn("ICMS do remédio 20,5%", S.use_tool("mudar_opcoes", {"icms_do_remedio": "20,5%"}))
        self.assertEqual((S.load_config()["repor"]["icms"], json.loads(S.use_tool("opcoes", {}))["icms_do_remedio"]), ("20.5", "20.5"))
        with self.assertRaisesRegex(S.ToolError, "um destes.*17,5"):
            S.use_tool("mudar_opcoes", {"icms_do_remedio": "16"})
        self.assertIn("pela tabela", S.use_tool("mudar_opcoes", {"icms_do_remedio": ""}))
        self.assertNotIn("icms", S.load_config()["repor"])
        with mock.patch.object(S, "rate_columns", lambda: []), self.assertRaisesRegex(S.ToolError, "ligue o remedio_mais_barato"):
            S.use_tool("mudar_opcoes", {"icms_do_remedio": "17"})
        S.use_tool("mudar_opcoes", {"remedio_mais_barato": False})
        self.assertFalse(S.load_config()["repor"]["generico"])
        self.assertNotIn("genéricos", S.use_tool("lista", {}))


class TheFakeSpreadsheet(unittest.TestCase):
    def test_o_cabecalho_da_de_verdade(self):
        self.assertEqual((len(HEADER), HEADER[41], HEADER[42], HEADER[-3], ROWS[9][-2]), (74, "PMC 12 %", "PMC 12 %  ALC", "COMERCIALIZAÇÃO 2025", RED_SHORT := "Tarja Vermelha"))
        self.assertNotEqual(RED_SHORT, WITHOUT)


if __name__ == "__main__":
    unittest.main()
