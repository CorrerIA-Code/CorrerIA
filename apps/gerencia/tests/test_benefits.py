"""Benefícios lidos pela IA (benefit_reading.py e o benefits_read do server.py): o trecho conferido na página e no texto, o
número que precisa estar no trecho (em algarismos ou por extenso), a moeda, os repetidos, de onde vem (fixo ou conta,
com o nível e o cartão), o pedido à IA e a rota, com a IA simulada e páginas de mentira. Dados inventados (Banco Azul,
Plano Sol)."""
import base64
import os
import json
import unittest
from pathlib import Path
from datetime import date
import unittest.mock as mock

from tests.base import FakeServer, Server, home_already_using, import_server, temp_folder
from tests.test_notices import Replacing
S = import_server()
from services import benefit_reading as B  # noqa: E402  (o import_server põe app no caminho)

PAGE = """<html><head><title>Cartão Azul Black</title><script>var x = "10 acessos";</script></head><body>
<h1>Benefícios do cartão Azul Black</h1><ul>
<li>6 acessos à sala VIP por ano, com 1 acompanhante</li>
<li>US$ 100 em créditos de uso por mês no app parceiro</li>
<li>Seguro viagem internacional para toda a família</li>
<li>Anuidade de R$ 1.200,00</li></ul></body></html>"""
JPG = base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 64).decode()
D = {"recorrencias": [{"id": "r-sol", "descricao": "Plano Sol"}],
     "bancos": [{"id": "b1", "nome": "Banco Azul", "contas": [{"id": "k1", "pessoa": "Ana", "nivel": "Prime", "cartao": True, "cartao_nivel": "Black"},
                                                               {"id": "k2", "pessoa": "Beto"}]}]}


class TestClear(unittest.TestCase):
    TEXT = "6 acessos à sala VIP por ano, com 1 acompanhante\nSeis entradas no lounge\nUS$ 100 em créditos de uso por mês\nCashback de 1%"

    def test_so_fica_o_que_esta_escrito(self):
        items, refused_items = B.clear({"beneficios": [
            {"nome": "Sala VIP", "tipo": "contagem", "total": 6, "renova": "ano", "condicao": "com 1 acompanhante", "trecho": "6 acessos à sala VIP por ano"},
            {"nome": "Milhas", "tipo": "vantagem", "trecho": "milhas em dobro"},  # não está no texto
            {"nome": "Créditos", "tipo": "saldo", "total": "100", "moeda": "", "renova": "mes", "trecho": "US$ 100 em créditos de uso por mês"}]}, self.TEXT)
        self.assertEqual(refused_items, 1)
        self.assertEqual(items, [
            {"nome": "Sala VIP", "tipo": "contagem", "renova": "ano", "trecho": "6 acessos à sala VIP por ano", "total": 6.0, "obs": "com 1 acompanhante"},
            {"nome": "Créditos", "tipo": "saldo", "renova": "mes", "trecho": "US$ 100 em créditos de uso por mês", "total": 100.0, "moeda": "USD"}])

    def test_o_numero_precisa_estar_no_trecho(self):
        items, _ = B.clear({"beneficios": [
            {"nome": "Sala VIP", "tipo": "contagem", "total": 8, "renova": "ano", "trecho": "6 acessos à sala VIP por ano"},
            {"nome": "Lounge", "tipo": "contagem", "total": 6, "renova": "ano", "trecho": "Seis entradas no lounge"},
            {"nome": "Cashback", "tipo": "saldo", "total": 0, "renova": "mes", "trecho": "Cashback de 1%"}]}, self.TEXT)
        self.assertEqual([(i["nome"], i["tipo"], i.get("total"), i["renova"]) for i in items],
                         [("Sala VIP", "vantagem", None, "nunca"), ("Lounge", "contagem", 6.0, "ano"), ("Cashback", "vantagem", None, "nunca")],
                         "8 não está no trecho: fica a vantagem, sem o número; seis por extenso vale")

    def test_sem_texto_para_conferir_e_repetidos(self):
        items, refused_items = B.clear({"beneficios": [
            {"nome": "Sala VIP", "tipo": "contagem", "total": 4, "renova": "ano", "trecho": ""},
            {"nome": "sala  vip", "tipo": "contagem", "total": 4, "renova": "ano", "trecho": ""},
            {"nome": "Bônus", "tipo": "saldo", "total": 50, "moeda": "EUR", "renova": "xx", "trecho": "R$ 50 de bônus"},
            {"nome": "", "tipo": "vantagem"}, "lixo"]})
        self.assertEqual(refused_items, 0, "do print não há texto para conferir")
        self.assertEqual([(i["nome"], i["tipo"], i.get("total"), i.get("moeda"), i["renova"]) for i in items],
                         [("Sala VIP", "contagem", 4.0, None, "ano"), ("Bônus", "saldo", 50.0, "BRL", "nunca")])
        self.assertEqual(len(B.clear({"beneficios": [{"nome": f"Vantagem {k}", "tipo": "vantagem"} for k in range(30)]})[0]), 30)

    def test_moeda_pelo_trecho(self):
        self.assertEqual(B._currency("", "$20 in credits"), "USD")
        self.assertEqual(B._currency("", "R$ 20 de crédito"), "BRL")
        self.assertEqual(B._currency("usd", "R$ 20"), "USD")
        self.assertEqual(B._currency("", "20 créditos"), "BRL")

    def test_validade_cartoes_e_observacao(self):
        from assistant import benefits as ab
        items, _ = B.clear({"beneficios": [
            {"nome": "Sala VIP", "tipo": "contagem", "total": 4, "renova": "ano", "condicao": "com 1 acompanhante",
             "validade": "2027-06-30", "cartoes": ["credito", "lixo"], "trecho": ""}]})
        self.assertEqual(items[0].get("validade"), "2027-06-30")
        self.assertEqual(items[0].get("cartoes"), ["credito"])
        self.assertEqual(items[0].get("obs"), "com 1 acompanhante")
        txt = ab.read_file_text("beneficios", {"beneficios": items})
        self.assertIn("vale até 2027-06-30", txt)
        self.assertIn("cartão de crédito", txt)
        self.assertIn("observação: com 1 acompanhante", txt)


class TestOriginAndRequest(unittest.TestCase):
    def test_de_onde_vem(self):
        self.assertEqual(B.source_name(D, "fixo:r-sol"), "Plano Sol")
        self.assertEqual(B.source_name(D, "conta:k1"), "Banco Azul, nível Prime, cartão Black")
        self.assertEqual(B.source_name(D, "conta:k2"), "Banco Azul")
        d = json.loads(json.dumps(D))
        next(c for bc in d["bancos"] for c in bc["contas"] if c["id"] == "k2").update(debito_global="USD", credito_global="EUR")
        self.assertEqual(B.source_name(d, "conta:k2"), "Banco Azul, cartão de débito global em USD, cartão de crédito global em EUR", "1.62.0")
        self.assertEqual((B.source_name(D, "conta:x"), B.source_name(D, "fixo:x"), B.source_name(D, "")), ("", "", ""))

    def test_pedido_a_ia(self):
        p = B.prompt("Banco Azul, cartão Black", "https://exemplo.com/black", "trecho da página")
        self.assertIn("Você lê a página https://exemplo.com/black (de: Banco Azul, cartão Black)", p)
        self.assertIn("os benefícios são só os de Banco Azul, cartão Black; os outros, mais caros, entram em \"oportunidades\"", p)
        self.assertIn("A pessoa paga hoje R$ 110,00 por mês: num \"plano\", só os que custam mais que isso.", B.prompt("Plano Sol", price=110))
        self.assertIn("Use só o que estiver escrito na página", p)
        self.assertTrue(p.endswith("Trechos da página:\n<<<\ntrecho da página\n>>>"))
        a = B.prompt("", attachment=True)
        self.assertIn("Você lê a imagem ou o PDF anexado e lista", a)
        self.assertNotIn("só os de", a)
        self.assertTrue(a.endswith("]}"), "sem texto, o pedido acaba no formato")

    def test_o_que_e_e_o_site(self):
        """Cada benefício diz o que é (a IA pode usar o que sabe) e o site oficial (só https)."""
        self.assertEqual(B.about({"descricao": " Clube  de restaurantes ", "site": "https://clube.exemplo.com/x"}),
                         {"descricao": "Clube de restaurantes", "url": "https://clube.exemplo.com/x"})
        self.assertEqual((B.about({"site": "http://x.com"}), B.about({"site": "javascript:alert(1)"}), B.about(None), B.about({"url": "https://a.exemplo.com"})),
                         ({}, {}, {}, {"url": "https://a.exemplo.com"}))
        self.assertEqual(B.about({"descricao": "x" * 5000})["descricao"], "x" * 4000)
        p = B.prompt("Banco Azul", "", "texto")
        self.assertIn('"descricao": o que é e para que serve', p)
        self.assertIn('Não use o que você sabe de memória (só na "descricao" e no "site")', p)
        self.assertIn('"descricao":"","site":""', p)
        self.assertIn('Use o que o site oficial de Banco Azul diz hoje', B.prompt("Banco Azul", memoria=True), "a regra continua trocada sem a página")
        e = B.explain_prompt("Clube Sabor", "Banco Azul, nível Prime", today="18/11/2026")
        self.assertTrue(e.startswith('Pesquise na internet e explique, para quem nunca ouviu falar, o benefício "Clube Sabor" (de Banco Azul, nível Prime), como ele é hoje (18/11/2026)'))
        self.assertIn("não o que você lembra de antes", e, "1.76.1: pesquisando, e não de memória")
        self.assertTrue(e.endswith('{"descricao":"","site":""}'))
        self.assertEqual(B.simulated_explanation(" Clube Sabor ")["descricao"], "Clube Sabor: benefício de exemplo, explicado pela IA simulada.")
        it, _ = B.clear({"beneficios": [{"nome": "Clube Sabor", "tipo": "vantagem", "trecho": "", "descricao": "Dois pratos pelo preço de um", "site": "https://clube.exemplo.com"}]})
        self.assertEqual((it[0]["descricao"], it[0]["url"]), ("Dois pratos pelo preço de um", "https://clube.exemplo.com"))

    def test_limpar_proximo(self):
        lp = B.clear_next
        self.assertEqual(lp({"proximo_nivel": {"nivel": " Black ", "valor": "100.000", "trecho": ""}}), {"nivel": "Black", "valor": 100000, "trecho": ""})
        self.assertIsNone(lp({"proximo_nivel": {"nivel": "Black", "valor": 0}}))
        self.assertIsNone(lp({"proximo_nivel": {"nivel": "", "valor": 5}}))
        self.assertIsNone(lp({"proximo_nivel": "Black"}))
        self.assertIsNone(lp([]))
        self.assertIsNone(lp({"proximo_nivel": {"nivel": "Black", "valor": 100000, "trecho": "Black com R$ 90 mil"}}), "o valor precisa estar no trecho")
        self.assertIsNone(lp({"proximo_nivel": {"nivel": "Black", "valor": 100000, "trecho": "R$ 100 mil"}}, "outro texto"), "e o trecho no texto")
        self.assertIsNotNone(lp({"proximo_nivel": {"nivel": "Black", "valor": 100000, "trecho": "R$ 100 mil"}}, "Black com R$ 100 mil investidos"))
        self.assertIn("\"proximo_nivel\":{\"nivel\":\"\",\"valor\":0,\"trecho\":\"\"}", B.prompt("Banco Azul", "", "x", account=True))
        self.assertNotIn("proximo_nivel", B.prompt("Plano Sol", "", "x"))

    def test_pedido_so_com_o_banco_e_o_nivel(self):
        """Sem print, texto nem página, só o banco e o nível da pessoa (a tela pede para conferir). Pesquisando no site oficial de hoje, com a data,
        e não de memória (os bancos trocam os nomes e os valores dos níveis)."""
        p = B.prompt("Banco Azul, nível Prime, cartão Black", memoria=True, today="18/11/2026")
        self.assertTrue(p.startswith("Pesquise na internet, no site oficial do banco ou da empresa, os benefícios que a pessoa ganha com Banco Azul, nível Prime, cartão Black:"))
        self.assertIn("Hoje é 18/11/2026. Use o que o site oficial de Banco Azul, nível Prime, cartão Black diz hoje", p)
        self.assertIn("não use o que você lembra de antes", p)
        self.assertIn(date.today().strftime("%d/%m/%Y"), B.prompt("Banco Azul", memoria=True), "sem a data, a de hoje")
        self.assertIn("com o nome que o banco usa hoje", B.prompt("Banco Azul", memoria=True, account=True))
        self.assertNotIn('ex.: \"Black\"', B.prompt("Banco Azul", memoria=True, account=True), "sem um nome de exemplo, que puxava o de antes")
        self.assertIn("os de um nível acima entram em \"oportunidades\"", p)
        self.assertNotIn("Não use o que você sabe de memória", p)
        self.assertNotIn("Você lê", p)
        self.assertTrue(p.endswith("]}"), "nada depois do formato")

    def test_trechos_da_pagina(self):
        text = "Menu\n" + "Abra sua conta. " * 400 + "\n6 acessos à sala VIP por ano\n" + "Rodapé. " * 400
        t = B.excerpts(text)
        self.assertIn("sala VIP", t)
        self.assertLess(len(t), 1000)
        self.assertEqual(B.excerpts("Nada aqui"), "Nada aqui", "sem nenhuma palavra de benefício, vai o começo do texto")

    def test_ia_simulada(self):
        r = B.mocked(B.SAMPLE_ATTACHMENT + "\nFrete grátis\nCashback de 1%\nOutra coisa")
        self.assertEqual([(b["nome"], b["tipo"], b["total"], b["renova"]) for b in r["beneficios"]],
                         [("Sala VIP", "contagem", 6, "ano"), ("Créditos de uso", "saldo", 100.0, "mes"), ("Seguro viagem", "vantagem", 0, "nunca"),
                          ("Frete grátis", "vantagem", 0, "nunca"), ("Cashback", "vantagem", 0, "nunca")])


class TestReadOrigin(unittest.TestCase):
    """Sem De onde vêm, a IA recebe as contas e os fixos e diz de qual vem cada um; o que ela deixa vazio, o app acha pelo nome do banco ou do fixo
    escrito no benefício."""
    D2 = {"recorrencias": [{"id": "r-sol", "descricao": "Plano Sol", "tipo": "despesa"}, {"id": "r-sal", "descricao": "Salário", "tipo": "receita"},
                           {"id": "r-ap", "descricao": "Aporte", "aporte": True}, {"id": "r-velho", "descricao": "Plano Lua", "fim": "2020-01"},
                           {"id": "r-sol2", "descricao": "Plano Sol Família"}, {"id": "r-x", "descricao": " "}, "lixo"],
          "bancos": [{"id": "b1", "nome": "Banco Azul", "contas": [{"id": "k1", "pessoa": "Ana"}, {"id": "k2", "pessoa": "Beto"}]},
                     {"id": "b2", "nome": "Verde", "contas": [{"id": "k3"}]}, {"id": "b3", "nome": "Sem conta", "contas": []}, "lixo"]}

    def test_as_origens(self):
        self.assertEqual(B.origins(self.D2, date(2026, 11, 2)), [
            ("conta:k1", "Banco Azul · Ana"), ("conta:k2", "Banco Azul · Beto"), ("conta:k3", "Verde"),
            ("fixo:r-sol", "Plano Sol"), ("fixo:r-sol2", "Plano Sol Família")], "sem os recebimentos, os aportes e os que acabaram")
        many = {"bancos": [{"nome": "B", "contas": [{"id": f"k{i}"} for i in range(60)]}]}
        self.assertEqual(len(B.origins(many)), 60, "todas as contas")

    def test_pelo_nome(self):
        h = date(2026, 11, 2)
        self.assertEqual(B.source_by_name(self.D2, "Créditos do Plano Sol Família", h), "fixo:r-sol2", "o fixo mais comprido")
        self.assertEqual(B.source_by_name(self.D2, "Sala VIP do Plano Sol", h), "fixo:r-sol")
        self.assertEqual(B.source_by_name(self.D2, "Pontos do Banco Azul da Beto", h), "conta:k2", "a conta da pessoa citada")
        self.assertEqual(B.source_by_name(self.D2, "Cashback Azul", h), "conta:k1", "sem a pessoa, a primeira conta; sem o «banco» do começo")
        self.assertEqual(B.source_by_name(self.D2, "Seguro do cartão Verde", h), "conta:k3")
        self.assertEqual(B.source_by_name(self.D2, "Azulejo grátis", h), "", "a palavra inteira")
        self.assertEqual(B.source_by_name(self.D2, "Plano Lua", h), "", "o fixo que acabou não vale")
        self.assertEqual(B.source_by_name(self.D2, "Frete grátis", h), "")
        self.assertEqual(B.source_by_name(self.D2, "", h), "")

    def test_pedido_e_limpar(self):
        opc = B.origins(self.D2)
        p = B.prompt(text="Frete grátis", options=opc)
        self.assertIn("[conta:k1] Banco Azul · Ana; [conta:k2] Banco Azul · Beto", p)
        self.assertIn('"site":"","origem":""}', p)
        self.assertIn('"trecho":"","origem":""}', p)
        for without in (B.prompt("Plano Sol", text="x", options=opc), B.prompt("Banco Azul", memoria=True, options=opc), B.prompt(text="x")):
            self.assertNotIn('"origem"', without, "com a origem escolhida (ou só o que a IA sabe dela), sem a lista")
        valid = {c for c, _ in opc}
        bs, _ = B.clear({"beneficios": [{"nome": "Frete", "trecho": "Frete", "origem": "conta:k2"}, {"nome": "Cashback", "trecho": "x", "origem": "conta:inventada"}]},
                         None, valid)
        self.assertEqual([b.get("origem") for b in bs], ["conta:k2", None], "só um código da lista")
        ms, _ = B.clear_goals({"oportunidades": [{"tipo": "investido", "valor": 5000, "ganha": "Sala VIP", "trecho": "R$ 5000", "origem": "fixo:r-sol"},
                                                  {"tipo": "gasto", "valor": 300, "ganha": "Milhas", "trecho": "R$ 300", "origem": "fixo:nao"}]}, None, valid)
        self.assertEqual([m.get("origem") for m in ms], ["fixo:r-sol", None])
        self.assertEqual(B.clear({"beneficios": [{"nome": "Frete", "trecho": "Frete", "origem": "conta:k2"}]})[0][0].get("origem"), None, "sem a lista, nada")

    def test_dar_origens(self):
        items = [{"nome": "Frete", "origem": "conta:k2"}, {"nome": "Pontos", "obs": "no Banco Azul"}, {"nome": "Seguro"}, {"nome": "Sala", "origem": "conta:sumiu"}]
        goals = [{"ganha": "Mais espaço", "plano": "Plano Sol"}]
        B.give_origins(self.D2, items, goals, date(2026, 11, 2))
        self.assertEqual([(x.get("origem"), x.get("de")) for x in items + goals], [
            ("conta:k2", "Banco Azul · Beto"), ("conta:k1", "Banco Azul · Ana"), (None, None), (None, None), ("fixo:r-sol", "Plano Sol")])


class TestOpportunities(unittest.TestCase):
    """Na mesma leitura, o que a pessoa ganha a mais cumprindo uma condição (investindo, gastando no cartão, um plano mais caro), conferido como os
    benefícios: o trecho escrito lá e o valor no trecho. Bancos e planos inventados."""
    TEXT = ("Anuidade grátis com R$ 50 mil investidos\nSala VIP gastando R$ 3.000 por mês no cartão\n"
             "Plano Família por R$ 34,99 por mês, até 5 pessoas\nCashback de 1%")

    def test_o_valor_em_algarismos_ou_com_mil(self):
        for excerpt, value, ok in (("com R$ 50 mil investidos", 50000, True), ("R$ 50.000,00 investidos", 50000, True), ("R$ 1,5 mil", 1500, True),
                                  ("com R$ 50 mil investidos", 5000, False), ("Plano por R$ 34,99", 34.99, True), ("sem número", 10, False),
                                  # Os níveis mais altos dos bancos pedem milhões
                                  ("Private a partir de R$ 5 milhões", 5000000, True), ("R$ 1,5 milhão investido", 1500000, True), ("com um milhão investido", 1000000, True),
                                  ("com R$ 5 milhões", 5000, False), ("dez mil pontos", 10000, True), ("paga mil vezes", 0, False)):
            with self.subTest(trecho=excerpt, valor=value):
                self.assertEqual(B.has_value(excerpt, value), ok)

    def test_limpar_so_o_escrito_e_com_o_valor_no_trecho(self):
        ia = {"oportunidades": [
            {"tipo": "investido", "valor": 50000, "periodo": "mes", "ganha": "Sem anuidade", "trecho": "Anuidade grátis com R$ 50 mil investidos"},
            {"tipo": "gasto", "valor": "3.000", "periodo": "mes", "ganha": "Sala VIP", "trecho": "Sala VIP gastando R$ 3.000 por mês"},
            {"tipo": "plano", "valor": 34.99, "periodo": "mes", "ganha": "Até 5 pessoas", "plano": "Família", "trecho": "Plano Família por R$ 34,99 por mês"},
            {"tipo": "gasto", "valor": 5000, "ganha": "Milhas em dobro", "trecho": "milhas em dobro gastando R$ 5 mil"},  # não está no texto
            {"tipo": "investido", "valor": 80000, "ganha": "Nível Black", "trecho": "Anuidade grátis com R$ 50 mil investidos"},  # o valor não está no trecho
            {"tipo": "investido", "valor": 50000, "ganha": "Sem anuidade", "trecho": "Anuidade grátis com R$ 50 mil investidos"},  # repetida
            {"tipo": "outro", "valor": 1, "ganha": "x"}, {"tipo": "gasto", "valor": 0, "ganha": "Zero"}, {"tipo": "gasto", "valor": 10, "ganha": ""}, "lixo"]}
        goals, refused = B.clear_goals(ia, self.TEXT)
        self.assertEqual(goals, [
            {"tipo": "investido", "valor": 50000.0, "ganha": "Sem anuidade", "trecho": "Anuidade grátis com R$ 50 mil investidos"},
            {"tipo": "gasto", "valor": 3000.0, "ganha": "Sala VIP", "trecho": "Sala VIP gastando R$ 3.000 por mês", "periodo": "mes"},
            {"tipo": "plano", "valor": 34.99, "ganha": "Até 5 pessoas", "trecho": "Plano Família por R$ 34,99 por mês", "periodo": "mes", "plano": "Família"}])
        self.assertEqual(refused, 2)
        self.assertEqual(B.clear_goals({"oportunidades": [{"tipo": "gasto", "valor": 3, "ganha": "Algo", "periodo": "ano"}]})[0][0]["periodo"], "ano",
                         "do print não há texto para conferir")
        self.assertEqual(B.clear_goals({"beneficios": []}), ([], 0))
        self.assertEqual(B.clear_goals([]), ([], 0))

    def test_pedido_e_ia_simulada(self):
        self.assertIn('"oportunidades"', B.prompt("Banco Azul"))
        r = B.mocked(self.TEXT + "\nPlano Premium por R$ 1.200 por ano")
        self.assertEqual([b["nome"] for b in r["beneficios"]], ["Cashback"], "as condições não são benefícios")
        self.assertEqual([(m["tipo"], m["valor"], m["ganha"], m["periodo"]) for m in r["oportunidades"]],
                         [("investido", 50000, "Sem anuidade", ""), ("gasto", 3000, "Sala VIP", "mes"),
                          ("plano", 34.99, "Plano Família", "mes"), ("plano", 1200, "Plano Premium", "ano")])


class TestCardWarranty(unittest.TestCase):
    """Os cartões com garantia estendida, no integracao.json, para a Garantia do cartão do InventarIA."""
    TODAY = date(2026, 12, 27)

    @staticmethod
    def ben(name="Garantia estendida", **more):
        return dict({"id": "bn-g", "nome": name, "origem": "conta:k1", "tipo": "vantagem", "renova": "nunca", "desde": "2026-01-01", "usos": []}, **more)

    def card_list(self, *bs):
        return S.calc.warranty_cards(dict(D, beneficios=list(bs)), self.TODAY)

    def test_o_nome_diz_que_e_de_garantia(self):
        for name in ("Garantia estendida", "GARANTIA ESTENDIDA ORIGINAL", "Extensão de garantia", "Extensão da garantia original", "Garantia em dobro", "Dobro da garantia",
                     "Garantia a mais", "Seguro garantia estendida", "Garantia adicional"):
            self.assertEqual(S.calc.warranty_months(self.ben(name)), 12, name)
        for name in ("Garantia de preço", "Proteção de preço", "Sala VIP", "Garantia", "Seguro viagem estendido", ""):
            self.assertEqual(S.calc.warranty_months(self.ben(name)), 0, name)
        self.assertEqual(S.calc.warranty_months(self.ben(garantia_meses=24)), 24)
        for bad in (0, 601, "24", True, None):
            self.assertEqual(S.calc.warranty_months(self.ben(garantia_meses=bad)), 12, bad)
        self.assertEqual(S.calc.warranty_months(self.ben(tipo="milhas")), 0)
        # o de partida vem da tabela
        from services import benefit_math
        from shared.live_tables import bundled
        names = bundled("suggested-names")
        self.addCleanup(benefit_math.use_names, names)
        benefit_math.use_names({**names, "garantia_meses": 18})
        self.assertEqual((S.calc.warranty_months(self.ben()), S.calc.warranty_months(self.ben(garantia_meses=24))), (18, 24))

    def test_so_o_cartao_de_credito_que_vale(self):
        self.assertEqual(self.card_list(self.ben()), [{"id": "k1", "nome": "Banco Azul · Ana", "nivel": "Black", "meses": 12}])
        self.assertEqual(self.card_list(self.ben(), self.ben(id="b2", garantia_meses=24, cartoes=["credito"]))[0]["meses"], 24, "dois no mesmo cartão: o maior")
        for b in (self.ben(origem="conta:k2"), self.ben(origem="conta:nada"), self.ben(origem="fixo:r-sol"), self.ben(origem=""),
                  self.ben(cartoes=["debito"]), self.ben(validade="2026-12-01"), self.ben("Sala VIP")):
            self.assertEqual(self.card_list(b), [], b)

    def test_vai_no_integracao_json(self):
        read = lambda: json.loads(Path(S.CONNECTION.share_file).read_text(encoding="utf-8"))  # noqa: E731
        before = json.loads(json.dumps(S.load()))
        self.addCleanup(lambda: (S.save(before, version=False), S.publish_integration()))
        S.save(dict(json.loads(json.dumps(before)), bancos=D["bancos"], beneficios=[]), version=False)
        S.publish_integration()
        self.assertEqual(read()["cartoes_garantia"], [], "a lista vai vazia: o InventarIA sabe que este GerencIA a publica")
        stale = S.was_published(S.load())
        d = S.load()
        d["beneficios"] = [self.ben(garantia_meses=24)]
        S.save(d, version=False)
        S.publish_if_changed(stale, S.load())
        self.assertEqual(read()["cartoes_garantia"], [{"id": "k1", "nome": "Banco Azul · Ana", "nivel": "Black", "meses": 24}], "o benefício novo vai na hora")


class TestReadOnServer(unittest.TestCase):
    def setUp(self):
        home_already_using(S.DATA_DIR)
        self.fake = FakeServer({"/black": (200, PAGE), "/vazia": (200, "<html><body><div id=app></div></body></html>")})
        self.addCleanup(self.fake.close)
        Replacing(self, IA_MOCK=True)

    def save(self, **aj):
        with S.LOCK:
            d = S.load()
            d.update({k: v for k, v in D.items()})
            d["ajustes"].update(aj)
            S.save(d, version=False)

    def test_pagina(self):
        self.save()
        r = S.benefits_read({"origem": "conta:k1", "texto": self.fake.url + "/black"})
        self.assertEqual([(b["nome"], b["tipo"], b.get("total"), b.get("moeda"), b["renova"], b.get("obs")) for b in r["beneficios"]],
                         [("Sala VIP", "contagem", 6.0, None, "ano", "com 1 acompanhante"), ("Créditos de uso", "saldo", 100.0, "USD", "mes", None),
                          ("Seguro viagem", "vantagem", None, None, "nunca", None)])
        self.assertEqual((r["origem"], r["recusados"]), ("conta:k1", 0))
        self.assertEqual(r["oportunidades"], [], "a página não tem condição para ganhar mais")

    def test_sem_de_onde_vem_cada_um_tem_a_sua(self):
        """Sem De onde vêm, o que está escrito diz de onde vem cada um (a IA simulada não dá a origem: vale o nome)."""
        self.save()
        r = S.benefits_read({"texto": "Cashback de 2% no cartão do Banco Azul\nFrete grátis\nPlano Sol por R$ 130 por mês"})
        self.assertEqual([(b["nome"], b.get("origem"), b.get("de")) for b in r["beneficios"]],
                         [("Cashback", "conta:k1", "Banco Azul · Ana"), ("Frete grátis", None, None)])
        self.assertEqual([(m["tipo"], m.get("origem")) for m in r["oportunidades"]], [("plano", "fixo:r-sol")], "o nome do fixo no trecho")
        r = S.benefits_read({"origem": "fixo:r-sol", "texto": "Cashback de 2% no cartão do Banco Azul"})
        self.assertNotIn("origem", r["beneficios"][0], "com a origem escolhida, ela vale para todos")

    def test_so_oportunidades(self):
        self.save()
        r = S.benefits_read({"origem": "conta:k1", "texto": "Anuidade grátis com R$ 50 mil investidos"})
        self.assertEqual((r["beneficios"], [(m["tipo"], m["valor"], m["ganha"]) for m in r["oportunidades"]]), ([], [("investido", 50000, "Sem anuidade")]))
        with mock.patch.object(B, "mocked", return_value={"oportunidades": [{"tipo": "gasto", "valor": 5000, "ganha": "Milhas", "trecho": "milhas em dobro"}]}):
            with self.assertRaisesRegex(ValueError, "não estão no texto"):
                S.benefits_read({"texto": "Anuidade grátis com R$ 50 mil investidos"})

    def test_o_que_a_pagina_nao_confirma(self):
        self.save()
        with mock.patch.object(B, "mocked", return_value={"beneficios": [{"nome": "Milhas", "tipo": "vantagem", "trecho": "milhas em dobro"}]}):
            with self.assertRaisesRegex(ValueError, "A IA inventou benefícios que não estão na página"):
                S.benefits_read({"texto": self.fake.url + "/black"})

    def test_texto_imagem_e_erros(self):
        self.save()
        r = S.benefits_read({"texto": "Frete grátis\nCashback de 2% nas compras"})
        self.assertEqual([b["nome"] for b in r["beneficios"]], ["Frete grátis", "Cashback"])
        r = S.benefits_read({"anexo": {"b64": "data:image/jpeg;base64," + JPG}})
        self.assertEqual([b["nome"] for b in r["beneficios"]], ["Sala VIP", "Créditos de uso", "Seguro viagem"])
        cases = [({}, "Envie um print"), ({"texto": "Nada que sirva"}, "A IA não achou benefícios nem oportunidades aqui."),
                 ({"texto": self.fake.url + "/nao-existe"}, "Não consegui abrir a página"),
                 ({"texto": self.fake.url + "/vazia"}, "A página não mostrou o texto"),
                 ({"texto": "file:///data/senhas_pdf.json"}, "Cole um endereço que comece com https://."),
                 ({"anexo": {"b64": base64.b64encode(b"texto qualquer").decode()}}, "Envie uma imagem")]
        for body, msg in cases:
            with self.subTest(corpo=body), self.assertRaisesRegex(ValueError, msg):
                S.benefits_read(body)
        self.save(ia=False)
        with self.assertRaisesRegex(ValueError, "A IA está desligada"):
            S.benefits_read({"texto": "Frete grátis"})

    def test_so_a_conta(self):
        """Só a conta (o banco e o nível), sem nada para ler: o que a IA sabe, marcado para conferir; o número fica."""
        self.save()
        r = S.benefits_read({"origem": "conta:k1"})
        self.assertTrue(r["memoria"])
        self.assertEqual([(b["nome"], b["tipo"], b.get("total"), b["renova"]) for b in r["beneficios"]],
                         [("Cashback", "vantagem", None, "nunca"), ("Sala VIP", "contagem", 2, "ano"), ("Seguro viagem", "vantagem", None, "nunca")])
        self.assertEqual(r["oportunidades"], [])
        self.assertEqual((r["proximo"]["nivel"], r["proximo"]["valor"]), ("Ouro", 250000), "1.74.2: o próximo nível da conta e quanto pede")
        self.assertNotIn("memoria", S.benefits_read({"origem": "conta:k1", "texto": "Frete grátis"}), "com texto, como antes")
        with self.assertRaisesRegex(ValueError, "Envie um print"):
            S.benefits_read({"origem": "conta:nao-existe"})
        with mock.patch.object(B, "mocked", return_value={"beneficios": []}), \
                self.assertRaisesRegex(ValueError, "A IA não sabe os benefícios de Banco Azul, nível Prime, cartão Black. Mande um print"):
            S.benefits_read({"origem": "conta:k1"})

    def test_proximo_nivel(self):
        """Numa conta, o nível logo acima e quanto pede investido; do texto, só se estiver escrito, com o valor no trecho; a mesma condição não vem
        de novo como oportunidade; num fixo, não vem."""
        self.save()
        t = "Sala VIP liberada\nPróximo nível: Ouro, a partir de R$ 100 mil investidos"
        r = S.benefits_read({"origem": "conta:k1", "texto": t})
        self.assertEqual(r["proximo"], {"nivel": "Ouro", "valor": 100000, "trecho": "Próximo nível: Ouro, a partir de R$ 100 mil investidos"})
        self.assertNotIn("proximo", S.benefits_read({"origem": "fixo:r-sol", "texto": t}))
        r = S.benefits_read({"origem": "conta:k1", "texto": "Próximo nível: Ouro, a partir de R$ 100 mil investidos"})
        self.assertEqual((r["beneficios"], r["oportunidades"], r["proximo"]["nivel"]), ([], [], "Ouro"), "só o próximo nível já basta")
        fake = {"beneficios": [], "proximo_nivel": {"nivel": "Ouro", "valor": 100000, "trecho": "Ouro com R$ 90 mil"},
                 "oportunidades": [{"tipo": "investido", "valor": 100000, "ganha": "Nível Ouro", "trecho": "a partir de R$ 100 mil investidos"}]}
        with mock.patch.object(B, "mocked", return_value=fake):
            r = S.benefits_read({"origem": "conta:k1", "texto": "Ouro: a partir de R$ 100 mil investidos"})
        self.assertNotIn("proximo", r, "o trecho não está no texto")
        fake["proximo_nivel"]["trecho"] = "a partir de R$ 100 mil investidos"
        with mock.patch.object(B, "mocked", return_value=fake):
            r = S.benefits_read({"origem": "conta:k1", "texto": "Ouro: a partir de R$ 100 mil investidos"})
        self.assertEqual((r["proximo"]["nivel"], r["oportunidades"]), ("Ouro", []), "a mesma condição não vira oportunidade")

    def test_o_nivel_que_ja_tem_nao_e_oportunidade(self):
        """A conta já é Prime (cartão Black): "Banco Azul Prime com R$ 150 mil investidos" é o que ela já tem, não oportunidade; nem o próximo nível igual
        ao de agora. Outra condição continua."""
        self.save()
        fake = {"beneficios": [], "proximo_nivel": {"nivel": "Prime", "valor": 50000, "trecho": ""},
                 "oportunidades": [{"tipo": "investido", "valor": 150000, "ganha": "Banco Azul Prime", "trecho": ""},
                                   {"tipo": "gasto", "valor": 7000, "periodo": "mes", "ganha": "Prime", "trecho": ""},
                                   {"tipo": "gasto", "valor": 9000, "periodo": "mes", "ganha": "Cartão Black", "trecho": ""},
                                   {"tipo": "gasto", "valor": 15000, "periodo": "mes", "ganha": "Salas VIP", "trecho": ""},
                                   {"tipo": "investido", "valor": 500000, "ganha": "Nível Primeira Classe", "trecho": ""}]}
        with mock.patch.object(B, "mocked", return_value=fake):
            r = S.benefits_read({"origem": "conta:k1"})
        self.assertEqual([m["ganha"] for m in r["oportunidades"]], ["Salas VIP", "Nível Primeira Classe"])
        self.assertNotIn("proximo", r)
        self.assertEqual(B.account_levels(D, "conta:k1"), ["Prime", "Black"])
        self.assertEqual(B.account_levels(D, "conta:k1", only_counts=True), ["Prime"], "o próximo nível compara só com o da conta")
        self.assertEqual((B.account_levels(D, "conta:k2"), B.account_levels(D, "fixo:r-sol"), B.account_levels(D, "conta:x")), ([], [], []))
        self.assertIn("nem o que vale para o nível que ela já tem", B.prompt("Banco Azul, nível Prime", account=True, memoria=True))

    def test_explicar(self):
        """Explicar com IA (no formulário): o que é um benefício já cadastrado."""
        self.save()
        self.assertEqual(S.benefits_explain({"nome": "Clube Sabor", "origem": "conta:k1"}), {"descricao": "Clube Sabor: benefício de exemplo, explicado pela IA simulada."})
        with self.assertRaisesRegex(ValueError, "Dê um nome"):
            S.benefits_explain({"nome": " "})
        with mock.patch.object(B, "simulated_explanation", return_value={"descricao": ""}), self.assertRaisesRegex(ValueError, "A IA não sabe o que é Clube Sabor"):
            S.benefits_explain({"nome": "Clube Sabor"})
        self.save(ia=False)
        with self.assertRaisesRegex(ValueError, "A IA está desligada"):
            S.benefits_explain({"nome": "Clube Sabor"})

    def test_endereco_sem_https(self):
        self.save()
        open_items = []

        def open_(url, *a, **k):
            open_items.append(url)
            raise OSError("fora")
        with mock.patch.object(S, "_open_url", side_effect=open_), self.assertRaises(ValueError):
            S.benefits_read({"texto": "www.bancoazul.exemplo/black"})
        self.assertEqual(open_items, ["https://www.bancoazul.exemplo/black"])


class TestRealAi(unittest.TestCase):
    """Fora da IA simulada: os anexos vão pela pasta media do Home Assistant (e são apagados depois), a entidade escolhida
    vai no pedido, e uma IA que não aceita PDF recebe o texto tirado do arquivo."""

    def setUp(self):
        home_already_using(S.DATA_DIR)
        self.media = temp_folder()
        Replacing(self, IA_MOCK=False, MEDIA_ROOT=self.media, is_ai_available=lambda d: True)
        self.requests = []
        with S.LOCK:
            d = S.load()
            d.update({k: v for k, v in D.items()})
            d["ajustes"]["ia_entidade"] = "ai_task.claude"
            S.save(d, version=False)

    def ia(self, *responses):
        """A IA falsa (o _ia_pedir, por baixo do ia_chamar de verdade, que põe os anexos na pasta media e apaga depois):
        guarda o pedido (e os arquivos que estavam na pasta) e devolve as respostas na ordem."""
        queue = list(responses)

        def call_fn(kind, payload, n, timeout=None, files=(), do_research=False):  # O pesquisar só vale pelo CorrerIA
            folder = os.path.join(self.media, S.AI_TMP_REPORT)
            self.requests.append((kind, payload, n, sorted(os.listdir(folder)) if os.path.isdir(folder) else []))
            r = queue.pop(0)
            if isinstance(r, Exception):
                raise r
            return {"service_response": {"data": r}}
        Replacing(self, _ai_ask=call_fn)

    def test_print_vai_pela_pasta_media_e_e_apagado(self):
        self.ia({"beneficios": [{"nome": "Sala VIP", "tipo": "contagem", "total": 4, "renova": "ano", "trecho": "4 acessos"}]})
        r = S.benefits_read({"origem": "conta:k1", "anexo": {"b64": JPG}})
        self.assertEqual([b["nome"] for b in r["beneficios"]], ["Sala VIP"])
        kind, payload, n, in_folder = self.requests[0]
        self.assertEqual((kind, n, payload["entity_id"], payload["task_name"]), ("beneficios", 1, "ai_task.claude", "GerencIA: ler benefícios"))
        self.assertEqual(len(in_folder), 1, "o print estava na pasta durante a leitura")
        self.assertEqual(payload["attachments"][0]["media_content_type"], "image/jpeg")
        self.assertTrue(payload["attachments"][0]["media_content_id"].startswith("media-source://media_source/local/gerencia/ia-temp/"))
        self.assertEqual(os.listdir(os.path.join(self.media, S.AI_TMP_REPORT)), [], "e saiu depois")

    def test_assinatura_manda_o_preco_de_agora(self):
        """Lendo os planos de uma assinatura, a IA sabe quanto a pessoa paga, para trazer só os planos mais caros."""
        with S.LOCK:
            d = S.load()
            d["recorrencias"] = [{"id": "r-sol", "descricao": "Plano Sol", "valor": 1320, "freq": "anual", "inicio": "2026-01"}]
            S.save(d, version=False)
        self.ia({"beneficios": [], "oportunidades": [{"tipo": "plano", "valor": 130, "periodo": "mes", "ganha": "Mais espaço", "plano": "2 TB",
                                                       "trecho": "2 TB por R$ 130 por mês"}]})
        r = S.benefits_read({"origem": "fixo:r-sol", "texto": "Plano Sol 1 TB: R$ 110 por mês. 2 TB por R$ 130 por mês."})
        self.assertEqual([m["plano"] for m in r["oportunidades"]], ["2 TB"])
        self.assertIn("A pessoa paga hoje R$ 110,00 por mês", self.requests[0][1]["instructions"], "o anual, por mês")

    def test_apagado_mesmo_quando_a_ia_falha(self):
        self.ia(S.HaError("A IA caiu."))
        with self.assertRaisesRegex(ValueError, "A IA caiu."):
            S.benefits_read({"anexo": {"b64": JPG}})
        self.assertEqual(os.listdir(os.path.join(self.media, S.AI_TMP_REPORT)), [])

    def test_ia_que_nao_aceita_pdf_recebe_o_texto(self):
        pdf = base64.b64encode(b"%PDF-1.4 fatura").decode()
        self.ia(S.HaError("Formato não aceito."), {"beneficios": [{"nome": "Frete grátis", "tipo": "vantagem", "trecho": "Frete grátis"}]})
        with mock.patch.object(S, "pdf_text", return_value="Frete grátis em todas as compras"):
            r = S.benefits_read({"anexo": {"b64": pdf}})
        self.assertEqual([b["nome"] for b in r["beneficios"]], ["Frete grátis"])
        self.assertEqual([p[2] for p in self.requests], [1, 0], "a segunda vez sem anexo")
        self.assertIn("Frete grátis em todas as compras", self.requests[1][1]["instructions"])
        self.ia(S.HaError("Formato não aceito."), S.HaError("De novo não."))
        with mock.patch.object(S, "pdf_text", return_value="Frete grátis"), self.assertRaisesRegex(ValueError, "De novo não."):
            S.benefits_read({"anexo": {"b64": pdf}})
        self.ia(S.HaError("Formato não aceito."))
        with mock.patch.object(S, "pdf_text", return_value=""), self.assertRaisesRegex(ValueError, "Formato não aceito."):
            S.benefits_read({"anexo": {"b64": pdf}})

    def test_so_a_conta_vai_pelo_que_a_ia_sabe(self):
        self.ia({"beneficios": [{"nome": "Sala VIP", "tipo": "contagem", "total": 4, "renova": "ano", "trecho": ""}]})
        r = S.benefits_read({"origem": "conta:k1"})
        self.assertEqual([(b["nome"], b["total"]) for b in r["beneficios"]], [("Sala VIP", 4)], "sem trecho para conferir, o número fica")
        _kind, payload, n, _ = self.requests[0]
        self.assertIn("Use o que o site oficial de Banco Azul, nível Prime, cartão Black diz hoje", payload["instructions"])
        self.assertEqual(n, 0)
        self.assertNotIn("attachments", payload)
        # Sem nada para ler, pesquisa no site oficial de hoje, pela IA Para pesquisar na internet (de memória, a IA trazia um nível que o banco já
        # trocou de nome e de valor); com um texto, pela de conversar, como antes
        d = S.load()
        d["ajustes"].update(ia_entidade="ai_task.conversa", ia_pesquisa="ai_task.pesquisa")
        S.save(d, version=False)
        self.ia({"beneficios": [{"nome": "Sala VIP", "tipo": "contagem", "total": 4, "renova": "ano", "trecho": ""}]},
                {"beneficios": [{"nome": "Frete grátis", "tipo": "vantagem", "trecho": "Frete grátis"}]})
        S.benefits_read({"origem": "conta:k1"})
        S.benefits_read({"origem": "conta:k1", "texto": "Frete grátis"})
        self.assertEqual([p[1].get("entity_id") for p in self.requests[-2:]], ["ai_task.pesquisa", "ai_task.conversa"])
        self.assertNotIn("Nível Black", self.requests[-2][1]["instructions"], "sem um nome de exemplo, que puxava o de antes")

    def test_site_so_fica_se_abrir(self):
        """O site que a IA disse só fica se abrir (ela pode inventar o endereço)."""
        opens = {"https://clube.exemplo.com": True, "https://inventado.exemplo.com": False}
        self.ia({"beneficios": [{"nome": "Clube Sabor", "tipo": "vantagem", "trecho": "", "descricao": "Restaurantes", "site": "https://clube.exemplo.com"},
                                {"nome": "Seguro", "tipo": "vantagem", "trecho": "", "descricao": "Viagem", "site": "https://inventado.exemplo.com"}]},
                {"descricao": "Restaurantes", "site": "https://inventado.exemplo.com"}, {"descricao": "Restaurantes", "site": "https://clube.exemplo.com"},
                S.HaError("A IA caiu."))
        with mock.patch.object(S, "_site_opens", side_effect=lambda u: opens[u]):
            r = S.benefits_read({"origem": "conta:k1"})
            self.assertEqual([b.get("url") for b in r["beneficios"]], ["https://clube.exemplo.com", None])
            self.assertEqual(S.benefits_explain({"nome": "Clube Sabor"}), {"descricao": "Restaurantes"})
            self.assertEqual(S.benefits_explain({"nome": "Clube Sabor"}), {"descricao": "Restaurantes", "url": "https://clube.exemplo.com"})
            with self.assertRaisesRegex(ValueError, "A IA caiu."):
                S.benefits_explain({"nome": "Clube Sabor"})
        self.assertIn('o benefício "Clube Sabor"', self.requests[1][1]["instructions"])
        d = S.load()  # O Explicar com IA vai pela IA Para pesquisar na internet
        d["ajustes"].update(ia_entidade="ai_task.conversa", ia_pesquisa="ai_task.pesquisa")
        S.save(d, version=False)
        self.ia({"descricao": "Restaurantes", "site": ""})
        S.benefits_explain({"nome": "Clube Sabor"})
        self.assertEqual(self.requests[-1][1].get("entity_id"), "ai_task.pesquisa")
        # Sem achar na internet, ou com a IA de pesquisar fora do ar, pelo que a IA de conversar sabe
        self.requests.clear()
        self.ia({"descricao": "", "site": ""}, {"descricao": "Saldo da carteira da loja de apps.", "site": ""})
        self.assertEqual(S.benefits_explain({"nome": "Saldo Loja de Apps"}), {"descricao": "Saldo da carteira da loja de apps."})
        self.assertEqual([p[1].get("entity_id") for p in self.requests], ["ai_task.pesquisa", "ai_task.conversa"])
        self.assertIn("Pesquise na internet", self.requests[0][1]["instructions"])
        self.assertIn("Use o que você sabe dele", self.requests[1][1]["instructions"])
        self.ia(S.HaError("A busca caiu."), {"descricao": "Restaurantes", "site": ""})
        self.assertEqual(S.benefits_explain({"nome": "Clube Sabor"}), {"descricao": "Restaurantes"})
        self.ia({"descricao": ""}, S.HaError("A IA caiu."))
        with self.assertRaisesRegex(ValueError, "A IA caiu."):
            S.benefits_explain({"nome": "Clube Sabor"})
        self.ia({"descricao": ""}, {"descricao": ""})
        with self.assertRaisesRegex(ValueError, "A IA não sabe o que é Clube Sabor"):
            S.benefits_explain({"nome": "Clube Sabor"})
        fake = FakeServer({"/ok": (200, "<html>ok</html>")})
        self.addCleanup(fake.close)
        self.assertEqual((S._site_opens(fake.url + "/ok"), S._site_opens(fake.url + "/nao")), (True, False))
        S._check_sites([])
        Replacing(self, is_ai_available=lambda d: False)
        with self.assertRaisesRegex(ValueError, "Nenhuma IA configurada"):
            S.benefits_explain({"nome": "Clube Sabor"})

    def test_texto_vai_sem_anexo_e_sem_resposta_avisa(self):
        self.ia(None)
        with self.assertRaisesRegex(ValueError, "A IA não devolveu resposta"):
            S.benefits_read({"texto": "Frete grátis\nCashback de 2%"})
        self.assertNotIn("attachments", self.requests[0][1])

    def test_sem_a_pasta_media(self):
        Replacing(self, MEDIA_ROOT=os.path.join(self.media, "nao-existe"))
        self.ia({"beneficios": []})
        with self.assertRaisesRegex(ValueError, "^Não consegui preparar o arquivo para a IA. "
                                                "Confira se há espaço livre e reinicie o GerencIA em Configurações › Aplicativos do Home Assistant.$"):
            S.benefits_read({"anexo": {"b64": JPG}})
        self.assertEqual(self.requests, [], "nem chamou a IA")
        # A pasta existe, mas o app não consegue gravar nela (cheia, sem permissão): o mesmo texto, não o do sistema
        Replacing(self, MEDIA_ROOT=self.media)
        with mock.patch.object(S.os, "makedirs", side_effect=OSError(28, "No space left on device")):
            with self.assertRaisesRegex(ValueError, "^Não consegui preparar o arquivo para a IA\\."):
                S.benefits_read({"anexo": {"b64": JPG}})
        self.assertEqual(self.requests, [], "nem chamou a IA")

    def test_sem_ia_no_home_assistant(self):
        Replacing(self, is_ai_available=lambda d: False)
        with self.assertRaisesRegex(ValueError, "Nenhuma IA configurada"):
            S.benefits_read({"texto": "Frete grátis"})

    def test_anexos_ruins(self):
        cases = [({"anexo": {"b64": "não é base64!"}}, "Arquivo inválido"),
                 ({"anexos": [{"b64": JPG}, {"b64": base64.b64encode(b"%PDF-1.4 x").decode()}]}, "Envie um PDF por vez")]
        for body, msg in cases:
            with self.subTest(msg=msg), self.assertRaisesRegex(ValueError, msg):
                S._attachments(body)
        self.assertEqual([m for _, m in S._attachments({"anexos": [{"b64": JPG}, {"b64": JPG}, {}, "lixo"]})], ["image/jpeg", "image/jpeg"])


class TestRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = Server()

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop()

    def test_ler(self):
        st, _, r = self.srv.post("/api/beneficios/ler", {"texto": "6 acessos à sala VIP por ano"})
        self.assertEqual((st, [b["nome"] for b in r["beneficios"]]), (200, ["Sala VIP"]))
        st, _, r = self.srv.post("/api/beneficios/explicar", {"nome": "Clube Sabor"})
        self.assertEqual((st, r["descricao"]), (200, "Clube Sabor: benefício de exemplo, explicado pela IA simulada."), "1.75.0")
        st, _, r = self.srv.post("/api/beneficios/ler", {})
        self.assertEqual((st, r["erro"]), (400, "Envie um print, uma foto ou um PDF, ou cole o texto ou o endereço da página."))
        st, _, r = self.srv.get("/api/ia/uso")
        self.assertEqual(st, 200)
        self.assertIn("beneficios", str(r), "conta no Uso da IA")


if __name__ == "__main__":
    unittest.main()
