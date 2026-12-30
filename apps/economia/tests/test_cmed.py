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
from fake_cmed import CABECALHO, COM30, LINHAS, SEM, Anvisa, cod, linha, planilha
from test_api_routes import Rotas

if APP not in sys.path:
    sys.path.insert(0, APP)
from integrations import cmed  # noqa: E402
from services import official_tables  # noqa: E402

DAY = "2026-12-29"
ES = official_tables.medicine_icms("ES", DAY)
LOS = "Losartana 50 mg 30 comprimidos"


def base(caso, linhas=None):
    """A base feita da planilha de mentira, numa pasta do teste."""
    import tempfile
    pasta = tempfile.TemporaryDirectory()
    arq = os.path.join(pasta.name, "p.xlsx")
    with open(arq, "wb") as f:
        f.write(planilha(linhas))
    cmed.monta(arq, os.path.join(pasta.name, "b.db"), "20261224112947124")
    b = cmed.Base(os.path.join(pasta.name, "b.db"))
    caso.addCleanup(pasta.cleanup)
    caso.addCleanup(b.fecha)
    return b


class APlanilha(unittest.TestCase):
    def grava(self, dado):
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        arq = os.path.join(d, "p.xlsx")
        with open(arq, "wb") as f:
            f.write(dado)
        return arq

    def test_o_link_da_mais_nova_so_no_mesmo_site(self):
        p = ('<a href="/cmed/arquivos/lista_pmc_20260110_101010101.xlsx/@@download/file">x</a><a href="/cmed/arquivos/lista_pmc_20261224_112947124.xlsx/@@download/file">x</a>'
             '<a href="/cmed/arquivos/lista_pf_20261225_101010101.xlsx">x</a><a href="https://outro.exemplo/lista_pmc_20991231_000000000.xlsx">x</a>')
        self.assertEqual(cmed.acha_link(p, "https://www.exemplo/cmed/precos"), ("https://www.exemplo/cmed/arquivos/lista_pmc_20261224_112947124.xlsx/@@download/file", "20261224112947124"))
        self.assertEqual(cmed.acha_link("<a href='x'>nada</a>", "https://www.exemplo/cmed"), (None, ""))

    def test_the_link_by_what_it_is_and_not_by_the_name_of_the_file(self):
        page = "https://www.exemplo/cmed/precos"
        for link, version in (('<a class="x" href="arquivos/PMC-2027-01-15.xlsx">Baixar</a>', "20270115"), ("<a href='/a/planilha_nova.xlsx/@@download/file' title='x'><b>PMC</b> - xls (15/01/2027)</a>", "20270115"),
                              ('<a href="/a/xls_conformidade_15012027.xlsx">Preço Máximo ao Consumidor</a>', "20270115"), ('<a href="/a/Pre%C3%A7os%20m%C3%A1ximos%20ao%20consumidor_20270115_093000000.xlsx/view">xls</a>', "20270115093000000")):
            with self.subTest(link):
                url, found = cmed.acha_link('<a href="/a/lista_pmvg_20280101_1.xlsx">PMVG - xls</a><a href="/a/lista_pf_20280101_1.xlsx">PF</a><a href="/a/pmc.pdf">PMC - pdf</a>' + link, page)
                self.assertEqual(found, version)
                self.assertTrue(url.startswith("https://www.exemplo/"))
        self.assertEqual(cmed.acha_link('<a href="/a/x_20270115_1.xlsx">Preço máximo de venda ao governo (PMC e PMVG)</a>', page), (None, ""))
        first, second = (cmed.acha_link(f'<a href="/a/{name}.xlsx">PMC</a>', page)[1] for name in ("lista", "lista-nova"))
        self.assertRegex(first, r"^x[0-9a-f]{12}$", "sem um dia, um código do nome")
        self.assertNotEqual(first, second)

    def test_le_as_colunas_pelo_nome_e_de_qualquer_jeito_de_guardar_o_texto(self):
        a, b = (list(cmed.le_planilha(self.grava(planilha(textos=t)))) for t in (True, False))
        self.assertEqual(a, b)
        self.assertEqual(len(a), len(LINHAS))
        self.assertEqual((a[0]["subst"], a[0]["ean1"], a[0]["pmc 17"], a[0]["pmc 19.5"], a[0]["vendido"]), ("LOSARTANA POTÁSSICA", cod(1), "78,20", "80,70", "Sim"))
        self.assertEqual(len({k for k in a[0] if k.startswith("pmc ")}), 13, "sem as colunas ALC")
        virada = [CABECALHO[::-1], *(x[::-1] for x in LINHAS)]
        self.assertEqual(list(cmed.le_planilha(self.grava(planilha(virada[1:], virada[0])))), a, "a ordem das colunas pode mudar")

    def test_o_que_nao_e_a_planilha(self):
        with self.assertRaisesRegex(ValueError, "colunas"):
            list(cmed.le_planilha(self.grava(planilha(cabecalho=["A", "B"]))))
        with self.assertRaises(zipfile.BadZipFile):
            list(cmed.le_planilha(self.grava(b"<html>")))
        muitas = [["x"]] * 400
        with self.assertRaisesRegex(ValueError, "colunas"):
            list(cmed.le_planilha(self.grava(planilha(muitas, ["A"]))))
        for limite, v in (("ABERTA_MAX", 500), ("LINHAS_MAX", 3), ("TEXTOS_MAX", 5)):
            with mock.patch.object(cmed, limite, v), self.assertRaisesRegex(ValueError, "grande demais"):
                list(cmed.le_planilha(self.grava(planilha())))
        with mock.patch.object(cmed, "PEDACO", 64), self.assertRaisesRegex(ValueError, "grande demais"):  # uma linha que não acaba
            list(cmed.le_planilha(self.grava(planilha())))

    def test_a_base_que_nao_se_fez_nao_estraga_a_de_antes(self):
        arq = self.grava(planilha())
        db = arq + ".db"
        self.assertEqual(cmed.monta(arq, db, "v1"), len([x for x in LINHAS if x[CABECALHO.index("RESTRIÇÃO HOSPITALAR")] != "Sim"]))
        with open(db + ".novo", "w"):  # o resto de uma vez que caiu no meio
            pass
        cmed.monta(arq, db, "v2")
        for ruim in (planilha([]), planilha(cabecalho=["A"])):
            with self.assertRaises(ValueError):
                cmed.monta(self.grava(ruim), db, "v3")
        b = cmed.Base(db)
        self.addCleanup(b.fecha)
        self.assertEqual((b.versao, os.path.exists(db + ".novo")), ("v2", False))


class ADose(unittest.TestCase):
    def test_a_substancia_sem_a_agua_e_sem_a_ordem(self):
        self.assertEqual(cmed.chave("AMOXICILINA TRI-HIDRATADA;CLAVULANATO DE POTÁSSIO"), cmed.chave("clavulanato de potássio + amoxicilina"))
        self.assertEqual(cmed.chave("DIPIRONA MONOIDRATADA"), "dipirona")
        self.assertEqual(cmed.chave("CLORETO DE SÓDIO"), "cloreto sodio")
        self.assertNotEqual(cmed.chave("DICLOFENACO SÓDICO"), cmed.chave("DICLOFENACO POTÁSSICO"))
        self.assertEqual(cmed.chave(""), "")

    def test_as_doses(self):
        for t, d in (("50 mg", ["50000"]), ("1 g", ["1e+06"]), ("250 mg/5 ml", ["50000/ml"]), ("1.000 ui", ["1000ui"]), ("(50 + 1000) mg", ["1e+06", "50000"]), ("100 mcg/dose", ["100/dose"]), ("12,5 mg", ["12500"])):
            self.assertEqual(cmed.doses(t)[0], d, t)
        self.assertEqual(cmed.doses("1000 mg")[0], cmed.doses("1 g")[0])

    def test_a_apresentacao(self):
        a = cmed.apresenta(COM30)
        self.assertEqual(a, {"doses": "50000", "forma": "com", "quant": "30", "dose": "50 mg"})
        self.assertEqual(cmed.apresenta("500 MG/ML SOL OR CT FR GOT PLAS OPC X 20 ML")["quant"], "20ml")
        self.assertEqual(cmed.apresenta("50 MG/ML PO SUS OR CT FR VD X 100 ML")["forma"], "sus")
        self.assertEqual(cmed.apresenta("1 G PO SOL INJ CT FA VD")["forma"], "sol po inj")
        self.assertEqual(cmed.apresenta("500 MG COM LIB PROL CT BL X 30")["forma"], "com lib prol")
        self.assertEqual(cmed.apresenta("20 MG CAP CT 2 BL X 14")["quant"], "", "duas cartelas: não dá para saber")
        for ruim in ("", "KIT COM 3 PARTES", "COM CT BL X 10", "50 MG COM", "3 X 50 MG COM CT BL X 10"):
            self.assertIsNone(cmed.apresenta(ruim), ruim)

    def test_o_nome_do_item(self):
        n = cmed.do_nome("Losartana Potássica 50mg c/ 30 comprimidos")
        self.assertEqual((n["doses"], n["quant"], n["formas"]), ("50000", "30", [("com", "drg", "pas")]))
        self.assertEqual(cmed.do_nome("Creme 20 mg/g 30 g")["quant"], "30g")
        self.assertEqual(cmed.do_nome("Xarope 100 mg/5 ml 120 ml")["quant"], "120ml")
        self.assertEqual(cmed.do_nome("Remédio 50 mg 30 comprimidos ou 60 comprimidos")["quant"], "", "duas quantidades: nenhuma")
        self.assertIsNone(cmed.do_nome("Arroz"))

    def test_por_extenso(self):
        self.assertEqual([cmed.quant_txt(*x) for x in (("30", "com"), ("1", "cap"), ("20ml", "sol"), ("1.5g", "gel"), ("8", "sup"), ("", "com"))],
                         ["30 comprimidos", "1 cápsula", "20 ml", "1,5 g", "8 unidades", ""])
        self.assertEqual(cmed.nome_da_busca("AMOXICILINA TRI-HIDRATADA;CLAVULANATO DE POTÁSSIO", "(875 + 125) MG", "com", "14 comprimidos"), "Amoxicilina + clavulanato 875 mg + 125 mg 14 comprimidos")
        self.assertEqual(cmed.nome_da_busca("CLORIDRATO DE METFORMINA", "500 MG", "com lib prol", "30 comprimidos"), "Metformina 500 mg XR 30 comprimidos")
        self.assertEqual(cmed.nome_da_busca("CLORETO DE SÓDIO", "9 MG/ML", "sol nas", "30 ml"), "Cloreto de sódio 9 mg/ml nasal 30 ml")


class AConsulta(unittest.TestCase):
    def setUp(self):
        self.b = base(self)

    def ve(self, nome, ean="", uf="ES"):
        x = self.b.consulta(nome, ean, official_tables.medicine_icms(uf, DAY))
        return x and (x["genericos"], x["maximo"], x["receita"])

    def test_pelo_nome(self):
        self.assertEqual(self.ve(LOS), (3, None, True), "o máximo muda de laboratório para laboratório: sem ele no nome, não há")
        self.assertEqual(self.ve("Losartana 50 mg Lume 30 comprimidos"), (3, 38.2, True))
        self.assertEqual(self.ve("Cozalume 50 mg 30 comprimidos"), (3, 78.2, True))
        self.assertEqual(self.ve("Cozalume 50 mg 60 comprimidos"), (1, 150.0, True), "outra quantidade, outro preço")
        self.assertEqual(self.ve("Cozalume 50 mg"), (3, None, True), "sem a quantidade, nenhum preço máximo")
        self.assertEqual(self.ve("Zartalume 50 mg 30 comprimidos"), (3, 44.0, True))
        self.assertEqual(self.ve("Losartana + hidroclorotiazida 50 mg + 12,5 mg 30 comprimidos"), (1, None, True))
        self.assertEqual(self.ve("Cetoconazol creme 20 mg/g 30 g"), (1, None, False))

    def test_na_duvida_nada(self):
        for nome in ("Losartana", "Losartana 25 mg", "Losartana + hidroclorotiazida 50 mg", "Losartana 50 mg para cachorro", "Losartana xarope 50 mg", "Losartana 50 mg manipulada",
                     "Losartana HCT 50 mg", "Losartana 50 mg 45 comprimidos", "Arroz 5 kg", "Vitamina 50 mg", ""):
            self.assertIsNone(self.b.consulta(nome, "", ES), nome)

    def test_a_forma(self):
        self.assertEqual(self.ve("Glifalume XR 500 mg 30 comprimidos"), (1, 12.0, True))
        self.assertEqual(self.ve("Metformina 500 mg 30 comprimidos"), (1, None, True))
        self.assertEqual(self.b.consulta("Metformina XR 500 mg 30 comprimidos", "", ES)["busca"], "Metformina 500 mg XR 30 comprimidos")
        self.assertEqual(self.ve("Loselume 20 mg 28 cápsulas"), (0, 120.0, True))

    def test_pelo_codigo_de_barras(self):
        x = self.b.consulta("Remédio da pressão", cod(1), ES)
        self.assertEqual((x["genericos"], x["maximo"], x["quantos"], x["nome_diz"], x["lab"]), (3, 78.2, "30 comprimidos", False, False))
        self.assertTrue(self.b.consulta("Cozalume 50 mg 30 comprimidos", cod(1), ES)["lab"])
        self.assertEqual(self.ve(LOS, "7899999999999"), (3, None, True), "o código que não está na tabela: pelo nome")

    def test_o_estado(self):
        for uf, v in (("ES", 78.2), ("SP", 79.2), ("RJ", 83.2), ("AL", 81.7), ("", None), ("XX", None)):
            self.assertEqual(self.ve("Cozalume 50 mg 30 comprimidos", "", uf)[1], v, uf)
        self.assertEqual(self.ve("Losartana 50 mg Lume 30 comprimidos", "", "SP")[1], 33.2, "o genérico tem 12% em São Paulo")
        rates = {r for uf in official_tables.STATES for r in official_tables.medicine_icms(uf, DAY) if r}
        self.assertLessEqual(rates, set(self.b.aliquotas))

    def test_liberado_e_isento_sem_o_maximo(self):
        self.assertEqual(self.ve("Dipirona gotas 500 mg/ml 20 ml"), (2, None, False))
        self.assertEqual(self.ve("Novalume 1 g 10 comprimidos", cod(31)), (0, None, False))
        self.assertEqual(self.ve("Metformina 500 mg 30 comprimidos", cod(41)), (1, None, True))

    def test_o_que_a_farmacia_vende_e_generico(self):
        alvo = self.b.consulta("Cozalume 50 mg 30 comprimidos", "", ES)["alvo"]
        for produto, eh in (("Losartana Potássica 50mg Genérico Lume 30 Comprimidos", True), ("Losartana 50 mg c/ 30", True), ("Losartana 50 mg 60 comprimidos", False), ("Losartana 100 mg 30 comprimidos", False),
                            ("Zartalume 50 mg 30 comprimidos", False), ("Losartana 50 mg", False), ("Shampoo", False), ("Dipirona 50 mg 30 comprimidos", False)):
            self.assertEqual(self.b.e_generico(produto, alvo), eh, produto)
        self.assertFalse(self.b.e_generico(LOS, dict(alvo, quant="")))

    def test_o_codigo_repetido_em_duas_apresentacoes(self):
        b = base(self, [linha("LOSARTANA POTÁSSICA", "LUME", "LOSARTANA POTÁSSICA", COM30, "Genérico", 38, cod(1)),
                        linha("LOSARTANA POTÁSSICA", "LUME", "LOSARTANA POTÁSSICA", COM30.replace("30", "60"), "Genérico", 70, cod(1))])
        self.assertIsNone(b.consulta("Caixa branca", cod(1), ES))

    def test_a_frase(self):
        reais = lambda v: f"R$ {v:.2f}".replace(".", ",")  # noqa: E731
        x = {"genericos": 3, "receita": True, "maximo": 78.2, "quantos": "", "acima_nomes": ["Drogaria Sol"], "conferir": True, "mais_barato": {"nome": "Losartana Lume", "preco": 12.4, "loja": "Farmácia Lua"}}
        self.assertEqual(cmed.frase(x, reais), "há 3 genéricos com a mesma substância e dose, o mais barato por R$ 12,40 no Farmácia Lua (Losartana Lume); com receita, a troca é com o farmacêutico "
                         "ou o médico; preço máximo por lei R$ 78,20, e passa dele o preço de Drogaria Sol; confirmar se é o mesmo laboratório")
        self.assertEqual(cmed.frase({"genericos": 1, "receita": False, "maximo": None}, reais), "há 1 genérico com a mesma substância e dose")
        self.assertEqual(cmed.frase({"genericos": 0, "receita": True, "maximo": 5, "quantos": "20 ml"}, reais), "preço máximo por lei R$ 5,00 (20 ml)")


class NaLista(Rotas):
    def setUp(self):
        super().setUp()
        S = self.S
        for nome, arq in (("CMED_BASE", "cmed.db"), ("CMED_ESTADO", "cmed.json"), ("CMED_OBRA", "cmed-obra")):
            setattr(S, nome, os.path.join(S.DATA, arq))
        self.addCleanup(self.limpa)
        self.limpa()
        a = Anvisa()
        a.__enter__()
        self.addCleanup(a.__exit__)
        self.a = a
        for alvo, v in (("CMED_PAGINA", a.pagina), ("combustivel_cidade", lambda cfg=None: ("Exemplópolis", "ES"))):
            p = mock.patch.object(S, alvo, v)
            p.start()
            self.addCleanup(p.stop)

    def limpa(self):
        S = self.S
        S._cmed_fecha()
        S.CMED.update(rodando=False, erro="", falhou=0.0, uf_mudo=0.0)
        S._robots_agreg.clear()
        for arq in (S.CMED_BASE, S.CMED_ESTADO):
            if os.path.exists(arq):
                os.remove(arq)

    def liga(self, lista, ligado=True, **mais):
        cfg = self.S.ler_config()
        cfg.update({"cep": "01001-000", "categorias": ["farmacias"], "lista": lista, "repor": {"generico": ligado}, **mais})
        return self.S.gravar_config(cfg)

    def baixa(self, **mais):
        t = self.S.cmed_comecar(self.S.ler_config(), **mais)
        if t:
            t.join(60)
            self.assertFalse(t.is_alive())
        return t

    def precos(self, precos, similares=(), ofertas=()):
        S = self.S
        redes = [{"id": "farm-sol", "nome": "Drogaria Sol"}, {"id": "farm-lua", "nome": "Farmácia Lua"}]
        S.gravar_json(S.OFERTAS, {"versao": 2, "gerado_em": S.agora(), "categorias": [{"id": "farmacias", "nome": "Farmácias", "singular": "farmácia", "redes": redes, "cupons": [], "ofertas": list(ofertas),
                                  "lojas": [{"rede": r["id"], "distancia_km": 1.0} for r in redes]}],
                                  "lista": [{"produto": n, "precos": p, "similares": list(similares)} for n, p in precos.items()]})

    def test_a_janela_so_com_os_genericos_iguais(self):
        S = self.S
        self.liga([{"produto": "Cozalume 50 mg 30 comprimidos"}])
        linhas = [{"nome": n} for n in ("Losartana Potássica 50mg Genérico Lume 30 Comprimidos", "Cozalume 50 mg 60 comprimidos", "Losartana 100 mg 30 comprimidos")]
        self.assertEqual(S.so_genericos({"linhas": linhas}, "Cozalume 50 mg 30 comprimidos")["linhas"], [], "sem a tabela, nada: na dúvida, não troca")
        self.baixa()
        self.assertEqual(S.so_genericos({"linhas": linhas, "em": "x"}, " Cozalume 50 mg  30 comprimidos"), {"linhas": linhas[:1], "em": "x"})
        self.assertEqual(S.so_genericos({"linhas": linhas}, ""), {"linhas": linhas}, "o Escolher a marca segue com todas")
        self.assertEqual(S.so_genericos({"estado": "fila"}, "Arroz 5 kg"), {"estado": "fila", "linhas": []})

    def test_desligado_nada_vai_para_a_internet(self):
        self.liga([{"produto": LOS}], ligado=False)
        self.assertIsNone(self.baixa())
        self.S.cmed_na_hora()
        self.assertEqual((self.S.genericos([(LOS, "", "")]), self.a.pedidos), ({"ligado": False, "buscando": False, "aviso": "", "tabela": "", "velha": False, "pagina": self.a.pagina, "uf": "", "icms": None, "itens": {}}, []))

    def test_baixa_uma_vez_e_so_troca_com_uma_nova(self):
        S = self.S
        self.liga([{"produto": LOS}])
        self.assertTrue(self.baixa())
        self.assertEqual(S.CMED["erro"], "")
        self.assertEqual(self.a.pedidos, ["/robots.txt", "/cmed/precos", "/cmed/precos/arquivos/lista_pmc_20261224_112947124.xlsx/@@download/file"])
        self.assertEqual((os.path.exists(S.CMED_BASE), os.path.exists(S.CMED_OBRA), S.cmed_guardado()), (True, False, {"conferido": S.hoje_br(), "versao": "20261224112947124"}))
        self.assertEqual(S.genericos([(LOS, "", "")])["tabela"], "2026-12-24")
        self.assertIsNone(self.baixa(), "uma vez por semana")
        # uma semana depois: confere a página; a mesma tabela não baixa de novo
        self.a.pedidos.clear()
        S.gravar_json(S.CMED_ESTADO, {"conferido": "2026-01-01", "versao": "20261224112947124"})
        self.assertTrue(self.baixa())
        self.assertEqual((self.a.pedidos, S.cmed_guardado()["conferido"]), (["/cmed/precos"], S.hoje_br()))
        # uma nova: troca a base que está aberta
        self.a.versao, self.a.arquivo = "20270115_090000000", planilha(LINHAS[:4])
        S.gravar_json(S.CMED_ESTADO, {"conferido": "2026-01-01", "versao": "20261224112947124"})
        self.assertTrue(self.baixa())
        r = S.genericos([(LOS, "", "")])
        self.assertEqual((r["tabela"], r["itens"][LOS]["genericos"]), ("2027-01-15", 2))

    def test_a_file_without_a_day_in_the_name(self):
        S = self.S
        self.liga([{"produto": LOS}])
        real = S.cmed.acha_link
        with mock.patch.object(S.cmed, "acha_link", lambda page, where: (real(page, where)[0], "xabc")):
            self.baixa()
            self.assertEqual((S.genericos([(LOS, "", "")])["tabela"], S.cmed_guardado()["versao"]), (S.hoje_br(), S.hoje_br().replace("-", "") + "xabc"), "vale o dia em que ela chegou")
            S.gravar_json(S.CMED_ESTADO, {"conferido": "2026-01-01", "versao": "20260101xabc"})
            self.a.pedidos.clear()
            self.baixa()
            self.assertEqual((self.a.pedidos, S.cmed_guardado()["versao"]), (["/cmed/precos"], "20260101xabc"), "a mesma não baixa de novo, e o dia dela fica")

    def test_the_table_with_more_than_sixty_days_says_its_day(self):
        S, brand = self.S, "Cozalume 50 mg 30 comprimidos"
        self.liga([{"produto": brand}])
        for days, old in ((60, False), (61, True)):
            day = (datetime.strptime(S.hoje_br(), "%Y-%m-%d") - timedelta(days=days)).date()
            self.limpa()
            self.a.versao = f"{day:%Y%m%d}_090000000"
            self.baixa()
            r = S.genericos([(brand, "", "")])
            with self.subTest(days):
                self.assertEqual((r["velha"], r["tabela"], r["itens"][brand].get("tabela_velha", "")), (old, day.isoformat(), f"{day:%d/%m/%Y}" if old else ""))
                self.assertEqual(f"pela tabela da Anvisa de {day:%d/%m/%Y}, que tem mais de 60 dias" in S.cmed.frase(r["itens"][brand], S.br_preco), old)

    def test_o_que_da_errado_fica_dito_e_espera(self):
        S = self.S
        self.liga([{"produto": LOS}])
        self.a.robots = "User-agent: *\nDisallow: /cmed\n"
        self.assertTrue(self.baixa())
        self.assertEqual((S.CMED["erro"], self.a.pedidos), (S.CMED_SEM_ABRIR, ["/robots.txt"]))
        self.assertIsNone(self.baixa(), "depois de um erro, espera 6 horas")
        self.a.robots = "User-agent: *\nDisallow: /cmed/precos/arquivos\n"
        S._robots_agreg.clear()
        self.baixa(de_novo=True)
        self.assertEqual(S.CMED["erro"], S.CMED_SEM_ABRIR)
        self.a.robots, self.a.sem_link = "", True
        S._robots_agreg.clear()
        self.baixa(de_novo=True)
        self.assertIn("Não achei a tabela", S.CMED["erro"])
        self.a.sem_link, self.a.arquivo = False, b"<html>fora do ar</html>"
        self.baixa(de_novo=True)
        self.assertIn("Não consegui ler", S.CMED["erro"])
        with mock.patch.object(S.cmed, "BAIXA_MAX", 10):
            self.baixa(de_novo=True)
        self.assertIn("grande demais", S.CMED["erro"])
        self.a.codigo = 500
        self.baixa(de_novo=True)
        self.assertEqual(S.CMED["erro"], S.CMED_SEM_ABRIR)
        self.assertEqual((S.genericos([(LOS, "", "")])["aviso"], os.path.exists(S.CMED_BASE), os.path.exists(S.CMED_OBRA)), (S.CMED_SEM_ABRIR, False, False))
        S.CMED["falhou"] = time.time() - S.CMED_ESPERA - 1
        self.a.codigo, self.a.arquivo = 200, planilha()
        S.cmed_na_hora()
        for _ in range(600):
            if not S.CMED["rodando"]:
                break
            time.sleep(0.05)
        self.assertEqual((S.CMED["erro"], os.path.exists(S.CMED_BASE)), ("", True))

    def test_desligar_no_meio_e_comecar_do_zero(self):
        S = self.S
        self.liga([{"produto": LOS}])
        de = S.subprocess.run

        def desliga(*a, **k):
            r = de(*a, **k)
            self.assertNotIn("SUPERVISOR_TOKEN", k["env"])
            self.assertEqual(a[0][1], "-I")
            self.liga([{"produto": LOS}], ligado=False)
            return r
        with mock.patch.object(S.subprocess, "run", desliga):
            self.baixa()
        self.assertEqual((os.path.exists(S.CMED_BASE), os.path.exists(S.CMED_ESTADO), S.CMED["erro"]), (False, False, ""))
        self.liga([{"produto": LOS}])
        self.baixa()
        self.assertTrue(S.genericos([(LOS, "", "")])["itens"])
        for arq in ("cmed.db", "cmed.json"):
            self.assertNotIn(arq, S.DADOS_COPIA)
        S.zerar()
        self.assertEqual((os.path.exists(S.CMED_BASE), os.path.exists(S.CMED_ESTADO), S._cmed_base()), (False, False, None))

    def test_a_base_estragada_sai(self):
        S = self.S
        self.liga([{"produto": LOS}])
        with open(S.CMED_BASE, "wb") as f:
            f.write(b"nada disso")
        self.assertEqual((S.genericos([(LOS, "", "")])["itens"], os.path.exists(S.CMED_BASE)), ({}, False))
        with open(S.CMED_BASE, "wb") as f:
            f.write(b"nada disso")
        with mock.patch.object(S.os, "remove", side_effect=OSError):
            self.assertIsNone(S._cmed_base())

    def test_os_precos_da_casa(self):
        S = self.S
        coza = "Cozalume 50 mg 30 comprimidos"
        self.liga([{"produto": coza}, {"produto": LOS, "ean": cod(10)}])
        self.baixa()
        gen = "Losartana Potássica 50mg Genérico Lume 30 comprimidos"
        # acima do máximo: 78,20 em SC; o frete não conta no preço do remédio
        self.precos({coza: {"farm-sol": 81.9, "farm-lua": {"preco": 77.0, "frete": 9.9}}, LOS: {"farm-sol": 45.0}},
                    similares=[{"rede": "farm-lua", "nome": gen, "preco": 13.5, "quantidade": 30, "unidade": "un"}, {"rede": "sumiu", "nome": gen, "preco": 1.0}])
        r = S.genericos([(coza, "", ""), (LOS, cod(10), ""), ("Losartana 50 mg", "", "petshops"), ("Novalume 1 g 10 comprimidos", "", ""), ("Arroz", "", "")])
        x = r["itens"][coza]
        self.assertEqual((r["uf"], x["genericos"], x["maximo"], x["acima"], x["acima_nomes"], x["conferir"], x["quantos"]), ("ES", 3, 78.2, ["farm-sol"], ["Drogaria Sol"], False, ""))
        self.assertEqual(x["mais_barato"], {"nome": gen, "preco": 13.5, "loja": "Farmácia Lua"})
        y = r["itens"][LOS]
        self.assertEqual((y["maximo"], y["acima"], y["conferir"]), (38.2, ["farm-sol"], True), "o código diz o laboratório e o nome não: confira")
        self.assertEqual(set(r["itens"]), {coza, LOS})
        # a oferta da farmácia e a busca do Escolher a marca também contam; o que não sai menos que o item, não aparece
        self.precos({coza: {"farm-sol": 70.0}}, ofertas=[{"rede": "farm-sol", "produto": gen, "preco_oferta": 12.4}, {"rede": "farm-sol", "produto": "Losartana 100 mg 30 comprimidos", "preco_oferta": 5}])
        self.assertEqual(S.genericos([(coza, "", "")])["itens"][coza]["mais_barato"], {"nome": gen, "preco": 12.4, "loja": "Drogaria Sol"})
        self.precos({coza: {"farm-sol": 11.0}}, ofertas=[{"rede": "farm-sol", "produto": gen, "preco_oferta": 12.4}])
        self.assertIsNone(S.genericos([(coza, "", "")])["itens"][coza]["mais_barato"])
        self.precos({coza: {"farm-sol": 70.0}})
        S.guarda_marcas(LOS, {"item": LOS, "em": S.agora(), "linhas": [{"chave": "x", "nome": gen, "preco": 11.9, "loja": "Farmácia Lua"}, 3], "lojas": ["Farmácia Lua"]})
        self.assertEqual(S.genericos([(coza, "", "")])["itens"][coza]["mais_barato"]["preco"], 11.9)
        S.guarda_marcas(LOS, {"item": LOS, "em": "2026-01-01T00:00:00+00:00", "linhas": [{"chave": "x", "nome": gen, "preco": 11.9, "loja": "Farmácia Lua"}]})
        self.assertIsNone(S.genericos([(coza, "", "")])["itens"][coza]["mais_barato"], "o de mais de uma semana, não")

    def test_o_icms_que_a_pessoa_escolheu(self):
        S, coza, gen = self.S, "Cozalume 50 mg 30 comprimidos", "Losartana 50 mg Lume 30 comprimidos"
        self.liga([{"produto": coza}])
        self.baixa()

        def maximum(own=None, uf="ES"):
            cfg = dict(S.ler_config(), repor={"generico": True, "icms": own})
            with mock.patch.object(S, "uf_da_casa", lambda cfg: uf):
                r = S.genericos([(coza, "", ""), (gen, "", "")], cfg)
            return [r["itens"][n]["maximo"] for n in (coza, gen)], r["icms"]
        self.assertEqual(maximum(), ([78.2, 38.2], {"tabela": "17", "conferida": S.TABLES.updated("medicine-icms"), "opcoes": S.rate_columns()}))
        self.assertEqual(maximum("22")[0], [83.2, 43.2])
        for wrong in ("16", "22%", 22, ["22"]):
            self.assertEqual(maximum(wrong)[0], [78.2, 38.2], "só vale o que a planilha tem")
        self.assertEqual(maximum("22", "SP")[0], [83.2, 33.2], "o dos genéricos continua o da tabela")
        self.assertEqual(maximum("22", ""), ([None, None], None), "sem o estado, nenhum preço máximo")

    def test_o_unico_generico_e_ele_mesmo(self):
        self.liga([])
        self.baixa()
        self.assertEqual(self.S.genericos([("Metformina 500 mg 30 comprimidos", "", "")])["itens"], {})

    def test_o_estado_da_casa(self):
        S = self.S
        cfg = self.liga([])
        self.assertEqual((S.uf_da_casa({}), S.uf_da_casa(cfg)), ("", "ES"))
        vezes = []
        with mock.patch.object(S, "combustivel_cidade", lambda cfg=None: vezes.append(1) or (None, None)):
            self.assertEqual((S.uf_da_casa(cfg), S.uf_da_casa(cfg), len(vezes)), ("", "", 1), "o serviço mudo não é perguntado a toda hora")

    def test_a_rota(self):
        S = self.S
        self.liga([{"produto": LOS}])
        itens = [{"produto": LOS}, {"produto": ""}, 3]
        with mock.patch.object(S, "cmed_comecar") as c:
            st, j = self.pede("POST", "/api/genericos", {"itens": itens, "de_novo": True})[:2]
            self.assertEqual((st, c.call_args.kwargs), (200, {"de_novo": True}))
        self.baixa()
        j = self.pede("POST", "/api/genericos", {"itens": itens})[1]
        j = j if isinstance(j, dict) else json.loads(j)
        self.assertEqual({k: (v["genericos"], v["busca"]) for k, v in j["itens"].items()}, {LOS: (3, LOS)})
        self.assertEqual(self.pede("POST", "/api/genericos", {"itens": "x"})[0], 400)
        self.assertEqual(self.pede("POST", "/api/genericos", "{")[0], 400)

    def test_as_ferramentas(self):
        S = self.S
        coza = "Cozalume 50 mg 30 comprimidos"
        self.liga([{"produto": coza}, {"produto": "Arroz"}])
        self.baixa()
        self.precos({coza: {"farm-sol": 81.9}})
        for t in (S.usar_ferramenta("lista", {}), S.usar_ferramenta("preco", {"produto": "Cozalume"})):
            self.assertIn("há 3 genéricos com a mesma substância e dose; com receita, a troca é com o farmacêutico ou o médico; preço máximo por lei R$ 78,20, e passa dele o preço de Drogaria Sol", t.replace("\xa0", " "))
        self.assertIn("há 3 genéricos", S.usar_ferramenta("preco", {"produto": LOS}), "o que não está na lista também")
        self.assertIn('"remedio_mais_barato": true', S.usar_ferramenta("opcoes", {}).replace("True", "true"))
        self.assertIn("ICMS do remédio 20,5%", S.usar_ferramenta("mudar_opcoes", {"icms_do_remedio": "20,5%"}))
        self.assertEqual((S.ler_config()["repor"]["icms"], json.loads(S.usar_ferramenta("opcoes", {}))["icms_do_remedio"]), ("20.5", "20.5"))
        with self.assertRaisesRegex(S.ErroFerramenta, "um destes.*17,5"):
            S.usar_ferramenta("mudar_opcoes", {"icms_do_remedio": "16"})
        self.assertIn("pela tabela", S.usar_ferramenta("mudar_opcoes", {"icms_do_remedio": ""}))
        self.assertNotIn("icms", S.ler_config()["repor"])
        with mock.patch.object(S, "rate_columns", lambda: []), self.assertRaisesRegex(S.ErroFerramenta, "ligue o remedio_mais_barato"):
            S.usar_ferramenta("mudar_opcoes", {"icms_do_remedio": "17"})
        S.usar_ferramenta("mudar_opcoes", {"remedio_mais_barato": False})
        self.assertFalse(S.ler_config()["repor"]["generico"])
        self.assertNotIn("genéricos", S.usar_ferramenta("lista", {}))


class APlanilhaDeMentira(unittest.TestCase):
    def test_o_cabecalho_da_de_verdade(self):
        self.assertEqual((len(CABECALHO), CABECALHO[41], CABECALHO[42], CABECALHO[-3], LINHAS[9][-2]), (74, "PMC 12 %", "PMC 12 %  ALC", "COMERCIALIZAÇÃO 2025", VERM := "Tarja Vermelha"))
        self.assertNotEqual(VERM, SEM)


if __name__ == "__main__":
    unittest.main()
