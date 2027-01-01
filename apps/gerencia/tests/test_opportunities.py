"""Oportunidades de investimento (rate_opportunities.py, a conta no calc.py e as partes do server.py): a tabela do Tesouro
Direto e os dados abertos de reserva, as páginas de ofertas lidas pela IA (simulada) com o trecho conferido, o equivalente
em CDB, o alvo de cada família, a comparação com os seus investimentos e o aviso no celular no horário, como o aviso de
prazos do ResolvIA. O Tesouro, as páginas e o Home Assistant são de mentira; pessoas, bancos e taxas inventados."""
import json
import os
import unittest
from datetime import date, datetime, timedelta
import unittest.mock as mock

from tests.base import INDICES, Server, FakeServer, empty_out, import_server
from tests.test_notices import Replacing, fake_ha, fake_ws
S = import_server()
from integrations import notify_gerencia as A  # noqa: E402  (o import_server põe app no caminho)
from services import calc  # noqa: E402
from services import rate_opportunities as O  # noqa: E402

TODAY = date(2026, 11, 2)
CSV = ("Título;Rendimento anual do título;Investimento mínimo;Preço unitário de investimento;Vencimento do Título\r\n"
       "Tesouro Selic 2031;SELIC + 0,0950%;R$ 180,40;R$ 18.040,10;01/03/2031\r\n"
       "Tesouro Prefixado 2032;13,71%;R$ 35,20;R$ 501,40;01/01/2032\r\n"
       "\"Tesouro IPCA+ 2032\";\"IPCA + 7,04%\";\"R$ 38,90\";\"R$ 2.594,33\";\"15/08/2032\"\r\n"
       "Tesouro IPCA+ 2040;IPCA + 6,88%;R$ 34,10;R$ 1.704,85;15/08/2040\r\n"
       "Tesouro Renda+ Aposentadoria Extra 2030;IPCA + 6,95%;R$ 38,00;R$ 1.268,40;15/12/2049\r\n"
       "Tesouro Reserva 2036;SELIC;R$ 1,00;R$ 10,812345;01/01/2036\r\n"
       "Linha estragada;sem taxa;;;\r\n").encode("cp1252")
DATA = ("Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;PU Compra Manha\n"
         "Tesouro IPCA+;15/08/2032;05/11/2026;6,90;7,02;2500,00\n"
         "Tesouro IPCA+;15/08/2032;06/11/2026;7,01;7,13;2510,00\n"
         "Tesouro Selic;01/03/2031;06/11/2026;0,0950;0,11;18000,00\n"
         "Tesouro Prefixado;01/01/2026;06/11/2026;0,00;13,1;1000,00\n"
         "Tesouro IGPM+ com Juros Semestrais;01/01/2031;06/11/2026;6,1;6,2;4000,00\n"
         "Tesouro Prefixado;01/01/2032;04/11/2026;13,9;14,0;500,00\n").encode("cp1252")
PAGE = """<html><body><h1>Investimentos do Banco Sol</h1>
<ul><li>CDB Banco Sol 130% do CDI, liquidez diária</li><li>LCA Banco Sol 95% do CDI vence em 10/11/2027</li>
<li>CDB Banco Sol IPCA + 7,5% vence em 15/05/2030</li><li>Fundo Multimercado Sol: 120% do CDI no ano</li>
<li>Caixinha Banco Sol 115% do CDI (clientes Sol Mais)</li></ul></body></html>"""


def title_list():
    return O.read_invest(CSV)


def data(**aj):
    d = S.empty()
    d["indices"].update(INDICES)
    d["ajustes"].update(aj)
    return d


# ---------------------------------------------------------------------------------------------------------------
class TestTreasury(unittest.TestCase):
    def test_tabela_investir(self):
        t = title_list()
        self.assertEqual([(x["nome"], x["familia"], x["indexador"], x["taxa"], x["vencimento"]) for x in t], [
            ("Tesouro Selic 2031", "selic", "selic_mais", 0.095, "2031-03-01"),
            ("Tesouro Prefixado 2032", "pre", "pre", 13.71, "2032-01-01"),
            ("Tesouro IPCA+ 2032", "ipca", "ipca_mais", 7.04, "2032-08-15"),
            ("Tesouro IPCA+ 2040", "ipca", "ipca_mais", 6.88, "2040-08-15"),
            ("Tesouro Renda+ Aposentadoria Extra 2030", "renda", "ipca_mais", 6.95, "2049-12-15"),
            ("Tesouro Reserva 2036", "selic", "selic_mais", 0.0, "2036-01-01")], "aspas e a linha estragada")
        self.assertEqual((t[0]["id"], t[2]["id"], t[0]["minimo"], t[0]["preco"]), ("td:tesouro-selic-2031", "td:tesouro-ipca-mais-2032", 180.4, 18040.1))
        self.assertEqual(O.read_invest(CSV.decode("cp1252").encode("utf-8"))[2]["nome"], "Tesouro IPCA+ 2032", "também em UTF-8")

    def test_rendimento(self):
        self.assertEqual(O.yield_value("SELIC + 0,1064%"), ("selic_mais", 0.1064))
        self.assertEqual(O.yield_value(" selic "), ("selic_mais", 0.0))
        self.assertEqual(O.yield_value("IPCA + 7,82%"), ("ipca_mais", 7.82))
        self.assertEqual(O.yield_value("15,10%"), ("pre", 15.1))
        self.assertEqual(O.yield_value("SELIC + 0,109%"), ("selic_mais", 0.109), "três casas: não é 109%")
        self.assertEqual(O.yield_value("IPCA + 7,125%"), ("ipca_mais", 7.125))
        self.assertEqual(O.yield_value("13,875%"), ("pre", 13.875))
        self.assertIsNone(O.yield_value("IGP-M + 6%"))
        self.assertIsNone(O.yield_value(""))

    def test_dados_abertos_ficam_com_o_dia_mais_novo(self):
        t, day = O.read_transparent(DATA.splitlines(keepends=True))
        self.assertEqual(day, "2026-11-06")
        self.assertEqual([(x["nome"], x["taxa"]) for x in t], [("Tesouro IPCA+ 2032", 7.01), ("Tesouro Selic 2031", 0.095)],
                         "sem o que não está à venda (taxa 0), o IGP-M e os dias velhos")
        self.assertEqual(t[0]["id"], title_list()[2]["id"], "o mesmo título das duas fontes tem o mesmo id")

    def test_the_open_data_are_read_by_the_name_of_each_column(self):
        lines = ["Data Base;Tipo Título;PU Base Manhã;Taxa Compra Manhã;Data Vencimento\n", "06/11/2026;Tesouro IPCA+;2000,00;7,01;15/08/2032\n", "curta;x;y;z\n"]
        t, day = O.read_transparent(lines)
        self.assertEqual((day, [(x["nome"], x["taxa"]) for x in t]), ("2026-11-06", [("Tesouro IPCA+ 2032", 7.01)]))
        with self.assertRaisesRegex(ValueError, "«data base»"):
            O.read_transparent(["Tipo Titulo;Data Vencimento;Dia;Taxa Compra Manha\n", "Tesouro Selic;01/03/2031;06/11/2026;0,1\n"])

    def test_the_card_of_the_open_data_says_where_the_file_is(self):
        file = lambda url, day="2026-11-06T10:00:00", kind="CSV": {"format": kind, "url": url, "last_modified": day}  # noqa: E731
        card = lambda *files: {"result": {"resources": [*files]}}  # noqa: E731
        good = "https://www.tesouro.exemplo/novo.csv"
        self.assertEqual(O.open_data_file(card(file("https://www.tesouro.exemplo/velho.csv", "2025-01-01"), file("https://www.tesouro.exemplo/ajuda.pdf", kind="PDF"), file(good)), "tesouro.exemplo"), good)
        for bad in (None, {}, {"result": []}, card(), card("x"), card(file("http://www.tesouro.exemplo/a.csv")), card(file("https://outro.exemplo/a.csv")), card(file("https://tesouro.exemplo.outro.com/a.csv")),
                    card(file("https://u:p@www.tesouro.exemplo/a.csv"))):
            with self.assertRaises(ValueError):
                O.open_data_file(bad, "tesouro.exemplo")

    def test_so_selic_prefixado_e_ipca(self):
        self.assertEqual([x["nome"] for x in O.of_treasury(title_list())],
                         ["Tesouro Selic 2031", "Tesouro Reserva 2036", "Tesouro Prefixado 2032", "Tesouro IPCA+ 2032", "Tesouro IPCA+ 2040"])
        self.assertEqual(O.of_treasury(None), [])


class TestOffers(unittest.TestCase):
    URL = "https://www.bancosol.exemplo/investimentos"

    def text(self):
        return S.subscription_tips.html_text(PAGE)

    def test_a_ia_simulada_e_a_limpeza(self):
        text = self.text()
        ofs, refused = O.clear_offers(O.simulated(text), text, self.URL, TODAY)
        self.assertEqual(refused, 0)
        self.assertEqual([(o["nome"], o["produto"], o["indexador"], o["taxa"], o["vencimento"], o["liquidez"], o["familia"]) for o in ofs], [
            ("CDB Banco Sol", "cdb", "cdi_pct", 130.0, "", "diaria", "pos"),
            ("LCA Banco Sol", "lca", "cdi_pct", 95.0, "2027-11-10", "", "pos"),
            ("CDB Banco Sol", "cdb", "ipca_mais", 7.5, "2030-05-15", "", "ipca"),
            ("Caixinha (Banco Sol)", "conta", "cdi_pct", 115.0, "", "", "pos")], "o fundo fica de fora")
        self.assertEqual(ofs[3]["condicao"], "clientes Sol Mais", "a condição da taxa vai junto")
        self.assertEqual({o["fonte"] for o in ofs}, {"bancosol.exemplo"})
        self.assertEqual(len({o["id"] for o in ofs}), 4)

    def test_nome_e_condicao_da_ia(self):
        text = "Caixinha Turbo do Banco Lua: até 120% do CDI para clientes Lua Prime. Caixinhas: 100% do CDI."
        ofs, _ = O.clear_offers({"ofertas": [
            {"emissor": "Banco Lua", "nome": "Caixinha Turbo", "produto": "conta", "indexador": "cdi_pct", "taxa": 120,
             "condicao": "clientes Lua Prime.", "trecho": "até 120% do CDI para clientes Lua Prime"},
            {"emissor": "Banco Lua", "nome": "Caixinha do Banco Lua", "produto": "conta", "indexador": "cdi_pct", "taxa": 100, "trecho": "Caixinhas: 100% do CDI"}]},
            text, self.URL, TODAY)
        self.assertEqual([(o["nome"], o["condicao"]) for o in ofs], [("Caixinha Turbo (Banco Lua)", "clientes Lua Prime"), ("Caixinha do Banco Lua", "")],
                         "o banco junto do nome (quando ainda não está nele)")
        self.assertEqual(O.notice_row(dict(ofs[0], eq={"grupo": "pos", "valor": 120.0}, meus=None)),
                         "Caixinha Turbo (Banco Lua): 120% do CDI (clientes Lua Prime)")

    def test_paginas_prontas(self):
        pages = [b["ofertas"] for b in O.known_banks.rows() if "ofertas" in b]
        self.assertEqual([O.clean_url(p) for p in pages], pages)
        self.assertEqual(len(set(pages)), len(pages))
        cases = {"Nubank": "nubank.com.br", "Nu": "nubank.com.br", "NuBank Ultravioleta": "nubank.com.br", "Banco Inter": "inter.co", "inter": "inter.co",
                 "Mercado Pago": "mercadopago.com.br", "PagSeguro": "pagbank.com.br", "Pag Bank": "pagbank.com.br",
                 "Interamericano": "", "Banco Coral": "", "Nuvem": "", "": ""}
        for name, dom in cases.items():
            with self.subTest(nome=name):
                self.assertEqual(O.domain(O.ready_page(name)), dom)

    def test_paginas_dos_bancos(self):
        d = {"bancos": [{"id": "b1", "nome": "Nubank"}, {"id": "b2", "nome": "Banco Coral", "ofertas": "https://bancocoral.exemplo/cdb"},
                        {"id": "b3", "nome": "Banco Lua"}, {"id": "b4", "nome": "Nu Pagamentos"}, {"id": "b5", "nome": "Inter", "ofertas": "https://inter.co/outra"},
                        {"id": "b6", "nome": " "}, "lixo"]}
        pgs, without = O.pages_of_banks(d)
        self.assertEqual(pgs, [{"banco": "Nubank", "url": "https://nubank.com.br/nu/caixinhas"}, {"banco": "Banco Coral", "url": "https://bancocoral.exemplo/cdb"},
                                {"banco": "Inter", "url": "https://inter.co/outra"}], "a página do banco vale sobre a pronta; a mesma página uma vez só")
        self.assertEqual(without, ["Banco Lua"])
        many = {"bancos": [{"id": f"b{k}", "nome": f"Banco {k}", "ofertas": f"https://b{k}.exemplo"} for k in range(12)]}
        many_pgs, many_without = O.pages_of_banks(many)
        self.assertEqual(len(many_pgs), O.MAX_PAGES)
        self.assertEqual(many_without, ["Banco 10", "Banco 11"], "do 11º banco com página em diante, vai para a busca na internet")
        self.assertEqual(O.banks_for_search(many, {}), ["Banco 10", "Banco 11"])

    def test_as_paginas_postas_a_mao_vao_para_o_banco(self):
        d = {"bancos": [{"id": "b1", "nome": "Banco Coral"}, {"id": "b2", "nome": "Nubank"}, {"id": "b3", "nome": "Lua", "ofertas": "https://lua.exemplo/a"}]}
        O.migrate_pages(d, ["https://www.bancocoral.exemplo/cdb", "https://nubank.com.br/nu/caixinhas", "https://lua.exemplo/b",
                             "https://www.mercadopago.com.br/cofrinhos", "javascript:alert(1)"])
        self.assertEqual([b.get("ofertas") for b in d["bancos"]], ["https://www.bancocoral.exemplo/cdb", None, "https://lua.exemplo/a"],
                         "a pronta do Nubank já vale; o banco com página fica com a dele; a do Mercado Pago, sem o banco, sai")

    def test_so_o_que_a_pagina_confirma(self):
        text = self.text()
        good = {"emissor": "Banco Sol", "produto": "cdb", "indexador": "cdi_pct", "taxa": 130, "trecho": "CDB Banco Sol 130% do CDI"}
        ofs, rec = O.clear_offers({"ofertas": [
            good, dict(good),  # repetida
            dict(good, taxa=140),  # o número não está no trecho
            dict(good, trecho="CDB Banco Sol 140% do CDI", taxa=140),  # o trecho não está na página
            dict(good, produto="debenture"), dict(good, indexador="igpm"), dict(good, taxa=900),
            dict(good, taxa="130", vencimento="2020-01-01"), "lixo"]}, text, self.URL, TODAY)
        self.assertEqual([(o["taxa"], o["vencimento"]) for o in ofs], [(130.0, "")], "o vencimento que já passou some")
        self.assertEqual(rec, 5)
        self.assertEqual(O.clear_offers([], text, self.URL), ([], 0))
        self.assertEqual(O.clear_offers({"ofertas": "x"}, text, self.URL), ([], 0))

    def test_trechos_e_enderecos(self):
        self.assertIn("130% do CDI", O.rate_excerpts(self.text()))
        self.assertEqual(O.rate_excerpts("Bem-vindo ao banco. Abra sua conta."), "")
        shelf = "\n".join(f"CDB Banco {i} rende {i}% do CDI, vence em 10/0{i % 9 + 1}/2031, a partir de R$ 100,00" for i in range(100, 400))
        self.assertIn("rende 101% do CDI", O.rate_excerpts(shelf), "a vitrine comprida, com uma taxa embaixo da outra")
        self.assertEqual(O.clean_url(" https://banco.exemplo/x "), "https://banco.exemplo/x")
        self.assertEqual(O.clean_url("ftp://banco.exemplo"), "")
        self.assertEqual(O.clean_url("https://" + "a" * 500), "")
        self.assertEqual(O.domain("https://www.banco.exemplo/a"), "banco.exemplo")
        self.assertIn(self.URL, O.offers_prompt(self.URL, "CDB 120% do CDI"))


class TestInternetSearch(unittest.TestCase):
    """As ofertas dos bancos sem uma página que funcione, buscadas na internet pela IA (limpas como as das páginas: o trecho com a taxa, de um banco
    pedido, com a página e a data da publicação)."""
    BANKS = ["Banco Azul", "Corretora Verde"]

    def offer(self, **x):
        o = {"onde": "Banco Azul", "emissor": "Banco Sol", "produto": "cdb", "indexador": "cdi_pct", "taxa": 112,
             "fonte": "https://noticias.exemplo/vitrine", "data": TODAY.isoformat(), "trecho": "CDB Banco Sol: 112% do CDI"}
        o.update(x)
        return o

    def test_so_o_que_vale(self):
        ofs, rec = O.clear_search({"ofertas": [
            self.offer(),
            self.offer(onde="Corretora Verde Investimentos", emissor="", taxa=7.2, indexador="ipca_mais", trecho="LCA: IPCA + 7,20% ao ano",
                        produto="lca", data=(TODAY - timedelta(days=15)).isoformat()),
            self.offer(onde="Banco Roxo"),  # não é um banco pedido
            self.offer(fonte="http://noticias.exemplo/x"),  # sem https
            self.offer(fonte=""),
            self.offer(data=(TODAY - timedelta(days=16)).isoformat()),  # velha demais
            self.offer(data=(TODAY + timedelta(days=3)).isoformat()),  # no futuro
            self.offer(data=""),
            self.offer(taxa=120),  # o número não está no trecho
            self.offer(), "lixo"]}, self.BANKS, TODAY)
        self.assertEqual([(o["banco"], o["emissor"], o["origem"], o["taxa"], o["fonte"], o["url"], o["data"]) for o in ofs], [
            ("Banco Azul", "Banco Sol", "busca", 112.0, "noticias.exemplo", "https://noticias.exemplo/vitrine", "2026-11-02"),
            ("Corretora Verde", "Corretora Verde", "busca", 7.2, "noticias.exemplo", "https://noticias.exemplo/vitrine", "2026-10-18")],
            "sem o emissor, o banco; a repetida uma vez só")
        self.assertEqual(ofs[0]["trecho"], "CDB Banco Sol: 112% do CDI")
        self.assertEqual(rec, 7)
        tomorrow, _ = O.clear_search({"ofertas": [self.offer(data=(TODAY + timedelta(days=1)).isoformat())]}, self.BANKS, TODAY)
        self.assertEqual(len(tomorrow), 1, "amanhã vale (o fuso de quem publicou)")
        http, _ = O.clear_search({"ofertas": [self.offer(fonte="http://127.0.0.1/x")]}, self.BANKS, TODAY, so_https=False)
        self.assertEqual(len(http), 1, "nos testes, a página local")
        self.assertEqual(O.clear_search({"ofertas": "x"}, self.BANKS), ([], 0))
        self.assertEqual(O.clear_search([], self.BANKS), ([], 0))
        many_list = [self.offer(taxa=100 + k, trecho=f"CDB {100 + k}% do CDI") for k in range(50)]
        self.assertEqual(len(O.clear_search({"ofertas": many_list}, self.BANKS, TODAY)[0]), 50)

    def test_qual_banco(self):
        self.assertEqual(O._of_database("Banco Azul", self.BANKS), "Banco Azul")
        self.assertEqual(O._of_database("Azul", self.BANKS), "Banco Azul")
        self.assertEqual(O._of_database("a Corretora Verde S.A.", self.BANKS), "Corretora Verde")
        self.assertEqual(O._of_database("Azulão", self.BANKS), "", "a palavra inteira")
        self.assertEqual(O._of_database("", self.BANKS), "")
        self.assertEqual(O._of_database("Banco Azul", ["", "Banco Azul"]), "Banco Azul")

    def test_quais_bancos_vao_para_a_busca(self):
        d = {"bancos": [{"id": "b1", "nome": "Banco Azul"}, {"id": "b2", "nome": "Nubank"},
                        {"id": "b3", "nome": "Banco Coral", "ofertas": "https://coral.exemplo/cdb"}, {"id": "b4", "nome": "Inter"}, "lixo", {"nome": " "}]}
        read_items = {"https://nubank.com.br/nu/caixinhas": {"status": "ok"}, "https://coral.exemplo/cdb": {"status": "sem_acesso"},
                 "https://inter.co/pra-voce/investimentos/meu-porquinho/": {"status": "erro_ia"}}
        self.assertEqual(O.banks_for_search(d, read_items), ["Banco Azul", "Banco Coral"],
                         "sem página e a página que não abriu; a que leu e a IA que falhou, não")
        self.assertEqual(O.banks_for_search(d, None), ["Banco Azul"])
        many = {"bancos": [{"id": f"b{k}", "nome": f"Banco {k}"} for k in range(12)]}
        self.assertEqual(len(O.banks_for_search(many, {})), 12, "o nono em diante vai na pesquisa seguinte")

    def test_todas_e_o_pedido(self):
        c = {"busca": {"ofertas": [{"id": "of:1", "banco": "Banco Azul"}, {"id": "of:2", "banco": "Banco Roxo"}, "lixo"]}}
        self.assertEqual([o["id"] for o in O.every_one(c, [], ["Banco Azul"])], ["of:1"], "só a dos bancos que ainda vão para a busca")
        self.assertEqual(O.every_one(c, []), [])
        p = O.search_prompt(self.BANKS, TODAY)
        self.assertIn("Banco Azul; Corretora Verde", p)
        self.assertIn("02/11/2026", p)
        self.assertIn('"erro": "sem_busca"', p)
        self.assertTrue(O.check_on_page({"trecho": "112% do CDI", "taxa": 112}, "O CDB rende 112% do CDI."))
        self.assertFalse(O.check_on_page({"trecho": "112% do CDI", "taxa": 112}, "Faça login."))


# ---------------------------------------------------------------------------------------------------------------
class TestAccount(unittest.TestCase):
    """equivalente, passes_target e compare_mine (calc.py; os mesmos no app.js, conferidos em test_screen.py)."""

    def test_equivalente_em_cdb(self):
        e = lambda **x: calc.equivalent(x, INDICES, TODAY)  # noqa: E731
        self.assertEqual(e(indexador="cdi_pct", taxa=110), {"grupo": "pos", "valor": 110.0})
        self.assertEqual(e(indexador="selic_mais", taxa=0.1), {"grupo": "pos", "valor": round(((1.1375 * 1.001) - 1) / 0.1365 * 100, 2)})
        self.assertEqual(e(indexador="pre", taxa=13.71), {"grupo": "pre", "valor": 13.71})
        self.assertEqual(e(indexador="ipca_mais", taxa=7.04), {"grupo": "ipca", "valor": 7.04})
        self.assertIsNone(e(indexador="estimado", taxa=10))

    def test_lci_e_lca_pelo_ir_do_prazo(self):
        e = lambda due_d: calc.equivalent({"indexador": "cdi_pct", "taxa": 90, "produto": "lci", "vencimento": due_d}, INDICES, TODAY)["valor"]  # noqa: E731
        self.assertEqual(e(""), round(90 / 0.85, 2), "sem vencimento, 15%")
        self.assertEqual(e("2026-12-01"), round(90 / 0.775, 2), "até 180 dias, 22,5%")
        self.assertEqual(e("2027-07-01"), round(90 / 0.8, 2), "até 360 dias, 20%")
        self.assertEqual(e("2028-01-10"), round(90 / 0.825, 2), "até 720 dias, 17,5%")
        self.assertEqual(e("2029-01-10"), round(90 / 0.85, 2), "mais de 720 dias, 15%")
        ipca = calc.equivalent({"indexador": "ipca_mais", "taxa": 6, "produto": "lca"}, INDICES, TODAY)["valor"]
        self.assertEqual(ipca, round((((1.045 * 1.06 - 1) / 0.85 + 1) / 1.045 - 1) * 100, 2), "o IPCA + que um CDB precisaria ter")
        de_2027 = calc.equivalent({"indexador": "cdi_pct", "taxa": 90, "produto": "lca"}, INDICES, date(2027, 1, 4))["valor"]
        self.assertEqual(de_2027, round(90 * 0.95 / 0.85, 2), "vista em 2027, paga 5%")

    def test_sem_alvo_melhor_que_os_seus(self):
        invs = [{"nome": "CDB Lua", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 104, "valor": 1000},
                {"nome": "Da Carla", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 150, "valor": 900, "titular": "terceiros"}]
        p = lambda rate, aj=None: calc.passes_target({"indexador": "cdi_pct", "taxa": rate}, aj or {}, INDICES, TODAY, invs)  # noqa: E731
        self.assertEqual((p(105), p(104), p(90)), ("meus", "", ""), "só o que rende mais que o seu melhor (o de terceiros não conta)")
        self.assertEqual(p(105, {"op_cdi": 110}), "", "com alvo, vale o alvo")
        self.assertEqual(p(112, {"op_cdi": 110}), "alvo")
        self.assertEqual(calc.passes_target({"indexador": "pre", "taxa": 20}, {}, INDICES, TODAY, invs), "", "sem prefixado seu")
        self.assertEqual(calc.passes_target({"indexador": "estimado"}, {}, INDICES, TODAY, invs), "")

    def test_quanto_rende_em_um_ano(self):
        self.assertEqual(calc.yields_in_a_year("pos", 118, 10000, INDICES), round(10000 * 1.18 * 0.1365 * 0.825, 2))
        self.assertEqual(calc.yields_in_a_year("pre", 13.71, 10000, INDICES), round(10000 * 0.1371 * 0.825, 2))
        self.assertEqual(calc.yields_in_a_year("ipca", 7, 10000, INDICES), round(10000 * (1.045 * 1.07 - 1) * 0.825, 2))

    def test_alvo(self):
        cdb = {"indexador": "cdi_pct", "taxa": 120}
        self.assertTrue(calc.passes_target(cdb, {"op_cdi": 120}, INDICES, TODAY), "igual ao alvo passa")
        self.assertFalse(calc.passes_target(cdb, {"op_cdi": 120.5}, INDICES, TODAY))
        self.assertFalse(calc.passes_target(cdb, {"op_cdi": None, "op_pre": 10}, INDICES, TODAY), "sem alvo da família")
        self.assertFalse(calc.passes_target(cdb, {"op_cdi": True}, INDICES, TODAY))
        self.assertTrue(calc.passes_target({"indexador": "cdi_pct", "taxa": 100, "produto": "lci"}, {"op_cdi": 117}, INDICES, TODAY), "LCI de 100% = CDB de 117,6%")

    def test_comparar_com_os_seus(self):
        invs = [{"nome": "CDB Lua", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 104, "valor": 1000},
                {"nome": "LCI Lua", "tipo": "lci", "indexador": "cdi_pct", "taxa": 92, "valor": 500},
                {"nome": "Poupança", "tipo": "poupanca", "indexador": "poupanca", "valor": 300},
                {"nome": "Da Carla", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 150, "valor": 900, "titular": "terceiros"},
                {"nome": "Zerado", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 150, "valor": 0},
                {"nome": "IPCA Sol", "tipo": "tesouro", "indexador": "ipca_mais", "taxa": 6.2, "valor": 800}]
        m = calc.compare_mine({"indexador": "cdi_pct", "taxa": 106}, invs, INDICES, TODAY)
        self.assertEqual((m["n"], m["abaixo"], m["melhor"]["nome"]), (3, 2, "LCI Lua"), "a LCI de 92% vale um CDB de 108%; a de terceiros e a zerada ficam fora")
        self.assertEqual(calc.compare_mine({"indexador": "pre", "taxa": 13}, invs, INDICES, TODAY), None, "nenhum prefixado")
        self.assertEqual(calc.compare_mine({"indexador": "ipca_mais", "taxa": 7}, invs, INDICES, TODAY), {"n": 1, "abaixo": 1, "melhor": {"nome": "IPCA Sol", "valor": 6.2}})
        self.assertIsNone(calc.compare_mine({"indexador": "parado"}, invs, INDICES, TODAY))


class TestNotifyWhich(unittest.TestCase):
    def rated(self, **aj):
        d = data(**aj)
        d["investimentos"] = [{"nome": "IPCA Sol", "tipo": "tesouro", "indexador": "ipca_mais", "taxa": 6.2, "valor": 800}]
        return O.rate(O.of_treasury(title_list()), d, TODAY)

    def test_ordem_e_o_que_passa(self):
        av = self.rated(op_ipca=7)
        self.assertEqual([(x["nome"], x["passa"]) for x in av], [
            ("Tesouro Selic 2031", ""), ("Tesouro Reserva 2036", ""), ("Tesouro Prefixado 2032", ""),
            ("Tesouro IPCA+ 2032", "alvo"), ("Tesouro IPCA+ 2040", "")])

    def test_sem_alvo_vale_o_que_rende_mais_que_os_seus(self):
        av = {x["nome"]: x["passa"] for x in self.rated()}
        self.assertEqual((av["Tesouro IPCA+ 2032"], av["Tesouro IPCA+ 2040"]), ("meus", "meus"), "acima do seu IPCA + 6,20%")
        self.assertEqual(av["Tesouro Prefixado 2032"], "", "sem prefixado seu: nada para comparar")
        self.assertEqual(self.rated(op_ipca=7.5)[3]["passa"], "", "o alvo escolhido vale sobre os seus")

    def test_cada_uma_uma_vez_e_de_novo_se_subir(self):
        av = self.rated(op_ipca=7)
        new_list, reg = O.to_notify(av, {})
        self.assertEqual(([x["nome"] for x in new_list], reg), (["Tesouro IPCA+ 2032"], {"td:tesouro-ipca-mais-2032": 7.04}))
        self.assertEqual(O.to_notify(av, reg), ([], reg), "já avisada")
        rose = [dict(x, eq={"grupo": "ipca", "valor": 7.14}) if x["passa"] else x for x in av]
        new_list, reg2 = O.to_notify(rose, reg)
        self.assertEqual((len(new_list), reg2), (1, {"td:tesouro-ipca-mais-2032": 7.14}), "subiu 0,10")
        almost = [dict(x, eq={"grupo": "ipca", "valor": 7.13}) if x["passa"] else x for x in av]
        self.assertEqual(O.to_notify(almost, reg)[0], [])
        self.assertEqual(O.to_notify(self.rated(op_ipca=8), reg), ([], {}), "deixou de passar: esquecida")

    def test_textos(self):
        av = {x["nome"]: x for x in self.rated(op_ipca=7)}
        self.assertEqual(O.notice_row(av["Tesouro IPCA+ 2032"]), "Tesouro IPCA+ 2032: IPCA + 7,04% (o seu melhor: IPCA + 6,20%)")
        self.assertEqual(O.notice_row(av["Tesouro Selic 2031"]), "Tesouro Selic 2031: Selic + 0,10%")
        lca = {"nome": "LCA Banco Sol", "indexador": "cdi_pct", "taxa": 95, "produto": "lca", "eq": {"grupo": "pos", "valor": 111.76}, "meus": None}
        self.assertEqual(O.notice_row(lca), "LCA Banco Sol: 95% do CDI, como CDB de 111,8% do CDI")
        self.assertEqual(O.rate_txt({"indexador": "selic_mais", "taxa": 0}), "Selic")
        self.assertEqual(O.rate_txt({"indexador": "cdi_mais", "taxa": 1.5}), "CDI + 1,50%")
        self.assertEqual(O.rate_txt({"indexador": "pre", "taxa": 13.7}), "13,70% ao ano")
        self.assertEqual(O.rate_txt({"indexador": "cdi_pct", "taxa": 112.5}), "112,5% do CDI")
        self.assertEqual(O.rate_txt({"indexador": "outro"}), "")
        self.assertEqual(O.value_txt("pre", 13.2), "13,20% ao ano")
        one = A.opportunities_text(["Tesouro IPCA+ 2032: IPCA + 7,04%"])
        self.assertEqual(one, {"title": "📈 Oportunidade de investimento", "message": "• Tesouro IPCA+ 2032: IPCA + 7,04%"})
        several = A.opportunities_text([f"T{k}" for k in range(7)])
        self.assertEqual((several["title"], several["message"].splitlines()[-1]), ("📈 Oportunidades de investimento: 7", "e mais 2"))


# ---------------------------------------------------------------------------------------------------------------
class TestSettings(unittest.TestCase):
    def test_padrao_e_limpeza(self):
        aj = S.empty()["ajustes"]
        self.assertEqual({k: aj[k] for k in aj if k.startswith("op_")}, {"op_cdi": None, "op_pre": None, "op_ipca": None,
                                                                       "op_aviso": False, "op_para": [], "op_hora": "10:00", "op_dias": 1, "op_simular": 10000})
        d = S.empty()
        d["ajustes"].update(op_cdi=120.456, op_pre="15", op_ipca=31, op_aviso="sim", op_hora="7:00", op_para=["person.ana", "x", "person.ana"], op_dias=45,
                            op_paginas=["https://bancocoral.exemplo/a", "https://b0.exemplo"])
        d["bancos"] = [{"id": "b1", "nome": "Banco Coral"}, {"id": "b2", "nome": "Banco Lua", "ofertas": "javascript:alert(1)"}, {"id": "b3", "nome": "Sol", "ofertas": " "}]
        n = S.normalize(d)
        aj = n["ajustes"]
        self.assertEqual((aj["op_cdi"], aj["op_pre"], aj["op_ipca"], aj["op_aviso"], aj["op_hora"], aj["op_para"]),
                         (120.46, None, None, False, "10:00", ["person.ana"]))
        self.assertNotIn("op_paginas", aj, "as páginas postas à mão saem (antes da 1.46.0)")
        self.assertEqual(n["bancos"], [{"id": "b1", "nome": "Banco Coral", "ofertas": "https://bancocoral.exemplo/a"}, {"id": "b2", "nome": "Banco Lua"}, {"id": "b3", "nome": "Sol"}],
                         "a do banco vai para ele; um endereço que não é http(s) sai")
        self.assertEqual(aj["op_dias"], 1, "de 1 a 30")
        self.assertEqual(aj["op_simular"], 10000)
        d["ajustes"]["op_simular"] = 50
        self.assertEqual(S.normalize(d)["ajustes"]["op_simular"], 10000, "a partir de R$ 100")
        d["ajustes"]["op_simular"] = 25000.5
        self.assertEqual(S.normalize(d)["ajustes"]["op_simular"], 25000.5)
        d["ajustes"]["op_dias"] = 7
        self.assertEqual(S.normalize(d)["ajustes"]["op_dias"], 7)


class TestBenefitsOnServer(unittest.TestCase):
    def test_a_lista_fica_guardada(self):
        d = S.empty()
        self.assertEqual(d["beneficios"], [])
        d["beneficios"] = [{"id": "bn-1", "nome": "Sala VIP", "tipo": "contagem", "total": 6}, "lixo"]
        self.assertEqual(S.normalize(d)["beneficios"], [{"id": "bn-1", "nome": "Sala VIP", "tipo": "contagem", "total": 6}])
        self.assertIn("beneficios", S.USER_FIELDS, "o PUT da tela grava os benefícios")

    def test_periodo(self):
        b = {"tipo": "contagem", "total": 6, "renova": "ano", "desde": "2026-03-15", "usos": [{"data": "2026-04-10", "qtd": 1}, {"data": "2026-01-10", "qtd": 1}]}
        self.assertEqual(calc.benefit_cycle(b, TODAY), {"inicio": "2026-03-15", "fim": "2027-03-15", "usado": 1.0, "restante": 5.0, "ate": "2027-03-14", "vencido": False})
        month = calc.benefit_cycle(dict(b, renova="mes", desde="2026-01-31"), date(2026, 3, 1))
        self.assertEqual((month["inicio"], month["fim"]), ("2026-02-28", "2026-03-31"), "31/01 + 1 mês = 28/02")
        balance = calc.benefit_cycle({"tipo": "saldo", "total": 100, "renova": "nunca", "desde": "2026-10-01", "validade": "2026-12-31",
                                      "usos": [{"data": "2026-10-05", "qtd": 30.5}]}, TODAY)
        self.assertEqual((balance["restante"], balance["ate"], balance["fim"]), (69.5, "2026-12-31", None))
        self.assertTrue(calc.benefit_cycle({"tipo": "vantagem", "validade": "2026-10-01"}, TODAY)["vencido"])
        self.assertIsNone(calc.benefit_cycle({"tipo": "vantagem"}, TODAY)["restante"])


class WithServer(unittest.TestCase):
    def setUp(self):
        if os.path.exists(S.OPPORT_FILE):
            os.remove(S.OPPORT_FILE)
        empty_out(S.DATA_DIR)
        self.sent = []
        self.fake = FakeServer({"/tesouro.csv": (200, CSV), "/dados.csv": (200, DATA), "/pagina": (200, PAGE), "/vazia": (200, "<p>Abra sua conta</p>")})
        self.addCleanup(self.fake.close)
        Replacing(self, TIP_NOTICES=A.Notices(fake_ha(self.sent), fake_ws, lambda *a: None), IA_MOCK=True,
               TREASURY_URL=self.fake.url + "/tesouro.csv", TREASURY_DATA_URL=self.fake.url + "/dados.csv")
        S._oport_checking.clear()

    def save(self, banks=None, **aj):
        with S.LOCK:
            d = S.load()
            if banks is not None:
                d["bancos"] = banks
            d["indices"].update(INDICES)
            d["ajustes"].update(dict({"oportunidades": True}, **aj))  # A casa nova começa sem elas
            S.save(d, version=False)
        return S.load()

    def requests(self, full_path):
        return [p for p in self.fake.requests if p[1].split("?")[0] == full_path]


class TestTreasuryOnServer(WithServer):
    def test_tabela_do_site(self):
        c = S.refresh_treasury({})
        t = c["tesouro"]
        self.assertEqual((t["fonte"], t["erro"], t["dia"], len(t["titulos"])), ("investir", None, date.today().isoformat(), 6))
        self.assertEqual(self.requests("/dados.csv"), [], "a reserva não é usada")

    def test_sem_a_tabela_os_dados_abertos_duas_vezes_por_dia(self):
        self.fake.route_list["/tesouro.csv"] = (403, "bloqueado")
        t = S.refresh_treasury({})["tesouro"]
        self.assertEqual((t["fonte"], t["dia"], [x["nome"] for x in t["titulos"]]), ("dados", "2026-11-06", ["Tesouro IPCA+ 2032", "Tesouro Selic 2031"]))
        self.fake.route_list["/dados.csv"] = (500, "fora")
        t2 = S.refresh_treasury({"tesouro": t})["tesouro"]
        self.assertEqual(len(self.requests("/dados.csv")), 1, "o arquivo grande espera 12 horas")
        self.assertEqual((t2["erro"], len(t2["titulos"])), ("Não consegui ler as taxas do Tesouro Direto.", 2), "ficam as últimas taxas")

    def test_the_addresses_come_from_the_table_and_from_the_open_data(self):
        self.fake.route_list.update({"/tesouro.csv": (404, ""), "/ckan/api/3/action/package_show": (200, {"result": {"resources": [{"format": "CSV", "url": "https://tesourotransparente.gov.br/dados.csv"}]}})})
        address = {"treasury_today": self.fake.url + "/tesouro.csv", "treasury_dataset": self.fake.url + "/ckan/dataset/taxas"}.get
        opened, real = [], S._open_url
        Replacing(self, TREASURY_URL=None, TREASURY_DATA_URL=None, _open_url=lambda url, *a, **k: opened.append(url) or real(url.replace("https://tesourotransparente.gov.br", self.fake.url), *a, **k))
        with mock.patch.object(S.tables, "address", address):
            t = S.refresh_treasury({})["tesouro"]
        self.assertEqual((t["fonte"], t["erro"], t["dia"]), ("dados", None, "2026-11-06"))
        self.assertEqual([u.replace(self.fake.url, "") for u in opened], ["/tesouro.csv?download=true", "/ckan/api/3/action/package_show?id=taxas", "https://tesourotransparente.gov.br/dados.csv"])

    def test_no_table_takes_the_rates_from_another_site(self):
        check, good = S.tables.TABLES.valid["service-addresses"], S.tables.TABLES.data("service-addresses")
        check(good)
        for name in ("treasury_today", "treasury_dataset"):
            with self.assertRaises(ValueError):
                check({**good, name: "https://tesouro.exemplo.com/dataset/x"})

    def test_many_business_days_without_a_new_rate(self):
        for day, today, days in (("2026-11-06", date(2026, 11, 9), 0), ("2026-11-06", date(2026, 11, 12), 0), ("2026-11-06", date(2026, 11, 13), 4), ("2026-12-23", date(2026, 12, 30), 0), (None, date(2026, 11, 13), 0)):
            with self.subTest(day=day, today=today):
                self.assertEqual(S._days_without_rates(day, today), days, "o fim de semana e o feriado não contam")

    def test_tabela_sem_titulos_conta_como_erro(self):
        self.fake.route_list["/tesouro.csv"] = (200, "<html>manutenção</html>")
        self.fake.route_list["/dados.csv"] = (404, "")
        t = S.refresh_treasury({})["tesouro"]
        self.assertEqual((t["erro"], t.get("titulos")), ("Não consegui ler as taxas do Tesouro Direto.", None))


class TestPages(WithServer):
    def test_le_a_pagina_com_a_ia(self):
        d = self.save()
        p = S.fetch_offers_page(self.fake.url + "/pagina", d)
        self.assertEqual((p["status"], [o["nome"] for o in p["ofertas"]]), ("ok", ["CDB Banco Sol", "LCA Banco Sol", "CDB Banco Sol", "Caixinha (Banco Sol)"]))

    def test_situacoes(self):
        d = self.save()
        self.assertEqual(S.fetch_offers_page(self.fake.url + "/nao-existe", d)["status"], "sem_acesso")
        self.assertEqual(S.fetch_offers_page(self.fake.url + "/vazia", d)["status"], "sem_ofertas")
        self.assertEqual(S.fetch_offers_page(self.fake.url + "/pagina", self.save(ia=False))["status"], "ia_desligada")
        with mock.patch.object(O, "simulated", return_value={"ofertas": [{"emissor": "X", "produto": "cdb", "indexador": "cdi_pct", "taxa": 150, "trecho": "inventado 150%"}]}):
            self.assertEqual(S.fetch_offers_page(self.fake.url + "/pagina", self.save(ia=True))["status"], "nao_confere")
        with mock.patch.object(O, "simulated", side_effect=ValueError("A IA não devolveu resposta.")):
            self.assertEqual(S.fetch_offers_page(self.fake.url + "/pagina", d)["status"], "erro_ia")

    def test_pagina_velha(self):
        today = S.now_iso()
        self.assertFalse(S._stale_page({"em": today, "status": "ok"}, False))
        self.assertTrue(S._stale_page({"em": today, "status": "ok"}, True), "Conferir agora")
        self.assertTrue(S._stale_page({"em": (datetime.now() - timedelta(days=1)).isoformat(), "status": "ok"}, False))
        self.assertFalse(S._stale_page({"em": today, "status": "sem_acesso"}, False), "um erro espera uma hora")
        self.assertTrue(S._stale_page({"em": (datetime.now() - timedelta(hours=2)).isoformat(), "status": "sem_acesso"}, False))
        self.assertTrue(S._stale_page(None, False))


class TestCheckAndState(WithServer):
    def test_conferir_e_o_que_a_tela_ve(self):
        url = self.fake.url + "/pagina"
        banks = [{"id": "b-lua", "nome": "Banco Lua", "ofertas": url}, {"id": "b-sol", "nome": "Banco Sol"}]
        d = self.save(banks=banks)
        S.start_opportunities(wait=True)
        e = S.oport_state(S.load(), fire=False)
        self.assertEqual([x["nome"] for x in e["titulos"]][:2], ["Tesouro Selic 2031", "Tesouro Reserva 2036"])
        self.assertEqual(len(e["ofertas"]), 4)
        self.assertEqual(e["paginas"], [{"banco": "Banco Lua", "url": url, "dominio": "127.0.0.1", "status": "ok", "ofertas": 4, "em": e["paginas"][0]["em"]}])
        self.assertEqual(e["sem_pagina"], ["Banco Sol"])
        self.assertNotIn("sugestoes", e)
        self.assertEqual((e["tesouro"]["fonte"], e["conferindo"]), ("investir", False))
        # de novo, sem forçar: nada é buscado (o Tesouro vale uma hora; a página, o dia)
        n = len(self.fake.requests)
        S.start_opportunities(wait=True)
        self.assertEqual(len(self.fake.requests), n)
        S.start_opportunities(force=True, wait=True)
        self.assertEqual(len(self.fake.requests), n + 2, "Conferir agora busca tudo")
        # o banco que saiu (ou ficou sem página) sai do que foi guardado; com a IA desligada, as páginas somem da tela
        self.save(banks=[{"id": "b-sol", "nome": "Banco Sol"}])
        S.start_opportunities(wait=True)
        self.assertEqual(S.oport_read()["paginas"], {})
        self.save(banks=banks, ia=False)
        e = S.oport_state(S.load(), fire=False)
        self.assertEqual((e["ofertas"], e["paginas"], e["sem_pagina"]), ([], [], []))
        self.assertEqual(d["bancos"][0]["ofertas"], url)

    def test_olhar_busca_o_que_esta_velho(self):
        with mock.patch.object(S, "start_opportunities", return_value=True) as ini:
            e = S.oport_state(self.save())
        ini.assert_called_once_with()
        self.assertTrue(e["conferindo"], "a tela pergunta de novo, mesmo que a busca termine antes da resposta")
        S.oport_write({"tesouro": {"em": S.now_iso(), "titulos": title_list()}})
        with mock.patch.object(S, "start_opportunities") as ini:
            S.oport_state(S.load())
        ini.assert_not_called()

    def test_uma_conferencia_por_vez(self):
        S._oport_checking.set()
        self.addCleanup(S._oport_checking.clear)
        self.assertFalse(S.start_opportunities())


class TestServerSearch(WithServer):
    """A busca na internet dos bancos sem uma página que funcione (a resposta da IA de mentira vem da página /busca; as páginas das ofertas: /vitrine
    confirma, /outra não tem o trecho, /fora não abre)."""
    def setUp(self):
        super().setUp()
        today = date.today().isoformat()
        u = self.fake.url
        self.response = {"ofertas": [
            {"onde": "Banco Azul", "emissor": "Banco Sol", "produto": "cdb", "indexador": "cdi_pct", "taxa": 112, "fonte": u + "/vitrine", "data": today, "trecho": "CDB Banco Sol 112% do CDI"},
            {"onde": "Banco Azul", "emissor": "Banco Lua", "produto": "lci", "indexador": "cdi_pct", "taxa": 93, "fonte": u + "/outra", "data": today, "trecho": "LCI Banco Lua 93% do CDI"},
            {"onde": "Banco Verde", "emissor": "", "produto": "cdb", "indexador": "pre", "taxa": 14.5, "fonte": u + "/fora", "data": today, "trecho": "CDB 14,50% ao ano"}]}
        self.fake.route_list.update({"/busca": (200, self.response), "/vitrine": (200, "<p>Vitrine: CDB Banco Sol 112% do CDI</p>"), "/outra": (200, "<p>Faça login</p>")})
        Replacing(self, OPPORT_SEARCH=u + "/busca")

    def test_busca_e_confere_as_paginas(self):
        d = self.save()
        b = S.search_offers(d, ["Banco Azul", "Banco Verde"])
        self.assertEqual(b["status"], "ok")
        self.assertEqual([(o["banco"], o["taxa"]) for o in b["ofertas"]], [("Banco Azul", 112.0), ("Banco Verde", 14.5)],
                         "a página que abre sem o trecho fica de fora; a que não abre fica")
        self.fake.route_list["/vitrine"] = (200, "<p>Faça login</p>")
        self.response["ofertas"] = self.response["ofertas"][:2]
        self.assertEqual(S.search_offers(d, ["Banco Azul"])["status"], "nao_confere")
        self.fake.route_list["/busca"] = (200, {"ofertas": []})
        self.assertEqual(S.search_offers(d, ["Banco Azul"])["status"], "sem_ofertas")
        self.fake.route_list["/busca"] = (200, {"erro": "sem_busca"})
        self.assertEqual(S.search_offers(d, ["Banco Azul"])["status"], "sem_busca")
        self.fake.route_list["/busca"] = (200, "não é JSON")
        stale = {"ofertas": [{"id": "of:1", "banco": "Banco Azul"}, {"id": "of:2", "banco": "Banco Roxo"}]}
        e = S.search_offers(d, ["Banco Azul"], stale)
        self.assertEqual((e["status"], [o["id"] for o in e["ofertas"]]), ("erro_ia", ["of:1"]), "a IA falhou: ficam as de antes")
        with mock.patch.object(S, "is_ai_available", return_value=False):
            self.assertEqual(S.search_offers(d, ["Banco Azul"])["status"], "sem_ia")
        Replacing(self, OPPORT_SEARCH="")
        self.assertEqual(S.search_offers(d, ["Banco Azul"])["status"], "sem_busca", "sem a resposta, a IA de mentira não busca")

    def test_busca_fora_do_mock(self):
        Replacing(self, IA_MOCK=False)
        d = self.save(ia_pesquisa="ai_task.busca")
        requests = []

        def call_fn(kind, payload, _, do_research=False):
            requests.append((kind, payload, do_research))
            return {"service_response": {"data": json.dumps({"ofertas": []})}}
        with mock.patch.object(S, "ai_call", side_effect=call_fn), mock.patch.object(S, "is_ai_available", return_value=True):
            self.assertEqual(S.search_offers(d, ["Banco Azul"])["status"], "sem_ofertas")
        self.assertEqual(requests[0][0], "ofertas")
        self.assertEqual(requests[0][1]["entity_id"], "ai_task.busca")
        self.assertFalse(requests[0][2], "1.173.0: pelo Home Assistant, sem o pesquisar do CorrerIA")
        self.assertIn("Banco Azul", requests[0][1]["instructions"])
        with mock.patch.object(S, "ai_call", return_value={}), mock.patch.object(S, "is_ai_available", return_value=True):
            self.assertEqual(S.search_offers(d, ["Banco Azul"])["status"], "erro_ia")

    def test_busca_velha(self):
        now = S.now_iso()
        b = {"em": now, "status": "ok", "bancos": ["A", "B"]}
        self.assertFalse(S._stale_search(b, ["B", "A"], False))
        self.assertTrue(S._stale_search(b, ["A"], False), "outros bancos")
        self.assertTrue(S._stale_search(b, ["A", "B"], True), "Conferir agora")
        self.assertTrue(S._stale_search(dict(b, em=(datetime.now() - timedelta(days=1)).isoformat()), ["A", "B"], False))
        self.assertFalse(S._stale_search(dict(b, status="erro_ia"), ["A", "B"], False), "um erro espera uma hora")
        self.assertTrue(S._stale_search(dict(b, status="erro_ia", em=(datetime.now() - timedelta(hours=2)).isoformat()), ["A", "B"], False))
        self.assertTrue(S._stale_search(None, ["A"], False))

    def test_conferir_e_o_que_a_tela_ve(self):
        banks = [{"id": "b-azul", "nome": "Banco Azul"}, {"id": "b-verde", "nome": "Banco Verde", "ofertas": self.fake.url + "/vazia"},
                  {"id": "b-lua", "nome": "Banco Lua", "ofertas": self.fake.url + "/pagina"}]
        self.save(banks=banks)
        S.start_opportunities(wait=True)
        e = S.oport_state(S.load(), fire=False)
        self.assertEqual(e["busca"]["status"], "ok")
        self.assertEqual(e["busca"]["bancos"], [{"banco": "Banco Azul", "ofertas": 1}, {"banco": "Banco Verde", "ofertas": 1}],
                         "o sem página e o da página sem ofertas")
        self.assertEqual(sorted(o.get("banco", "") for o in e["ofertas"] if o["origem"] == "busca"), ["Banco Azul", "Banco Verde"])
        self.assertEqual(len([o for o in e["ofertas"] if o["origem"] == "pagina"]), 4)
        av = S.oport_all(S.load(), S.oport_read())
        self.assertEqual(len([o for o in av if o.get("origem") == "busca"]), 2, "as da busca também para o aviso e o CorrerIA")
        n = len(self.requests("/busca"))
        S.start_opportunities(wait=True)
        self.assertEqual(len(self.requests("/busca")), n, "uma busca por dia")
        # o banco que ganhou uma página que funciona sai da busca; sem nenhum, a busca some
        self.save(banks=[banks[2]])
        S.start_opportunities(wait=True)
        self.assertNotIn("busca", S.oport_read())
        self.assertIsNone(S.oport_state(S.load(), fire=False)["busca"])
        # com outros bancos, a tela vê "pendente" até a busca nova; com a IA desligada, nada da busca
        S.oport_write(dict(S.oport_read(), busca={"em": S.now_iso(), "status": "ok", "bancos": ["Banco Roxo"], "ofertas": []}))
        self.save(banks=banks)
        with mock.patch.object(S, "start_opportunities", return_value=True):
            e = S.oport_state(S.load())
        self.assertEqual((e["busca"]["status"], e["conferindo"]), ("pendente", True))
        self.save(banks=banks, ia=False)
        self.assertEqual(S.oport_all(S.load(), S.oport_read()), O.every_one(S.oport_read(), []))


class TestNotify(WithServer):
    def setUp(self):
        super().setUp()
        S.oport_write({"tesouro": {"em": S.now_iso(), "titulos": title_list()}})

    def test_vai_para_os_celulares_de_quem_foi_escolhido(self):
        d = self.save(op_aviso=True, op_para=["person.ana"], op_ipca=7, op_pre=13.5)
        with mock.patch.object(A.phone_notice, "app_address", return_value="/app/a1b2_gerencia"):
            self.assertEqual(S.notify_opportunity(d), 2, "os dois celulares da Ana")
        target, body = self.sent[0]
        self.assertEqual(target, "mobile_app_celular_da_ana")
        self.assertEqual(body["title"], "GerencIA · 📈 Oportunidades de investimento: 2")
        self.assertEqual(body["message"], "• Tesouro Prefixado 2032: 13,71% ao ano\n• Tesouro IPCA+ 2032: IPCA + 7,04%")
        self.assertEqual(body["data"], {"tag": "gerencia-oportunidades", "group": "gerencia-oportunidades", "channel": "Oportunidades de investimento", "notification_icon": "mdi:wallet-outline",
                                         "url": "/app/a1b2_gerencia/oportunidades", "clickAction": "/app/a1b2_gerencia/oportunidades"})
        self.assertEqual(S.notify_opportunity(d), 0, "cada uma uma vez")
        self.assertEqual(S.oport_read()["avisadas"], {"td:tesouro-prefixado-2032": 13.71, "td:tesouro-ipca-mais-2032": 7.04})

    def test_desligado_nao_anota_e_conferir_agora_so_anota(self):
        d = self.save(op_aviso=False, op_para=["person.ana"], op_ipca=7)
        self.assertEqual(S.notify_opportunity(d), 0)
        self.assertNotIn("avisadas", S.oport_read(), "ligando depois, o que já passa é avisado")
        self.assertEqual(S.notify_opportunity(d, quiet=True), 0)
        self.assertEqual(S.oport_read()["avisadas"], {"td:tesouro-ipca-mais-2032": 7.04})
        self.assertEqual(self.sent, [])

    def test_ninguem_escolhido_ou_home_assistant_fora(self):
        d = self.save(op_aviso=True, op_para=[], op_ipca=7)
        self.assertEqual(S.notify_opportunity(d), 0)
        broken = A.Notices(lambda *a, **k: (_ for _ in ()).throw(S.HaError("fora")), fake_ws, lambda *a: None)
        Replacing(self, TIP_NOTICES=broken)
        S.oport_write({"tesouro": {"em": S.now_iso(), "titulos": title_list()}})
        d = self.save(op_para=["person.ana"])
        self.assertEqual(S.notify_opportunity(d), 0)
        self.assertNotIn("avisadas", S.oport_read(), "tenta de novo depois")

    def test_a_cada_tantos_dias(self):
        d = self.save(op_dias=1)
        self.assertTrue(S.opportunity_notice_day(d, None, date(2026, 11, 2)), "nunca avisou")
        self.assertFalse(S.opportunity_notice_day(d, "2026-11-02", date(2026, 11, 2)), "já avisou hoje")
        self.assertTrue(S.opportunity_notice_day(d, "2026-11-01", date(2026, 11, 2)))
        d = self.save(op_dias=3)
        self.assertFalse(S.opportunity_notice_day(d, "2026-11-01", date(2026, 11, 3)))
        self.assertTrue(S.opportunity_notice_day(d, "2026-11-01", date(2026, 11, 4)), "três dias depois")

    def test_no_horario_uma_vez_por_dia_com_o_aviso_ligado(self):
        d = self.save(op_hora="10:00")
        self.assertFalse(S.is_opportunity_notice_time(d, datetime(2026, 11, 2, 9, 59)))
        self.assertTrue(S.is_opportunity_notice_time(d, datetime(2026, 11, 2, 10, 0)))
        S.start_opportunities(notify=True, wait=True)
        self.assertEqual(S.oport_read()["dia"], date.today().isoformat())

    def test_testar(self):
        Replacing(self, TOKEN="token-teste")
        with self.assertRaisesRegex(ValueError, "^Sua conta não está ligada a uma pessoa"):
            S.testar_oport("u-ninguem")
        with self.assertRaisesRegex(ValueError, r"^Nenhum celular ligado a você\.$"):
            S.testar_oport("u-beto")
        self.save(op_ipca=None)
        self.assertEqual(S.testar_oport("u-ana"), {"enviados": 2, "passam": 0})
        self.assertEqual(self.sent[-1][1]["message"], "Nada passou do que você quer agora. Quando passar, o aviso vem assim.")
        self.save(op_ipca=7)
        self.assertEqual(S.testar_oport("u-ana")["passam"], 1)
        self.assertIn("Tesouro IPCA+ 2032", self.sent[-1][1]["message"])
        Replacing(self, TOKEN=None)
        with self.assertRaisesRegex(ValueError, "Fora do Home Assistant"):
            S.testar_oport("u-ana")


class TestRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = FakeServer({"/tesouro.csv": (200, CSV)})
        cls.srv = Server({"GERENCIA_TESOURO": cls.fake.url + "/tesouro.csv"})

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop()
        cls.fake.close()

    def test_ver_conferir_e_testar(self):
        st, _, r = self.srv.post("/api/oportunidades/conferir", {"forcar": True})
        self.assertEqual(st, 200)
        for _ in range(100):
            st, _, r = self.srv.get("/api/oportunidades")
            if not r["conferindo"] and r["titulos"]:
                break
            import time
            time.sleep(0.05)
        self.assertEqual((st, len(r["titulos"]), r["tesouro"]["fonte"]), (200, 5, "investir"))
        st, _, r = self.srv.post("/api/oportunidades/testar")
        self.assertEqual((st, r["erro"]), (400, "Fora do Home Assistant não dá para avisar no celular."))


if __name__ == "__main__":
    unittest.main()
