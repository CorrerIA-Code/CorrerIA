"""As assinaturas em promoção (promotion_search.py e o server.py): o catálogo, os aparelhos do InventarIA, a página oficial lida e conferida (o trecho
escrito na página, por tempo limitado e mais barato que o preço de sempre), a IA só quando a página muda, o aviso no celular, na Agora e no
CronologIA. Serviços, itens e preços inventados nas páginas de mentira (Ana, TV da sala); os nomes do catálogo são os das assinaturas de verdade."""
import json
import os
import re
import unittest
from datetime import date, timedelta
import unittest.mock as mock

from tests.base import FakeServer, Server, home_already_using, import_server, temp_folder
from tests.test_notices import Replacing
S = import_server()
from integrations import shared_data  # noqa: E402
from services import promotion_search as P  # noqa: E402

TODAY = date(2026, 11, 2)
REAL_DEVICES = S.device_promos  # os testes trocam por aparelhos fixos

PROMO_PAGE = """<html><head><script>var dados = {"preco": "R$ 49,90 por m\\u00eas no plano Premium", "outro": "sem pre\\u00e7o"};</script></head><body>
<h2>Planos</h2><p>Plano Padrão: R$ 29,90 por mês</p>
<p>Oferta por tempo limitado: Padrão por R$ 9,90 por mês nos 3 primeiros meses, depois R$ 29,90, até 30/11/2099, para novos assinantes</p>
</body></html>"""
PLANS_ONLY_PAGE = "<html><body><p>Plano Básico: R$ 19,90 por mês</p><p>Plano Família: R$ 34,90 por mês</p></body></html>"
PAGE_WITHOUT_BRL = "<html><body><p>Plans start at $8.99/month</p></body></html>"


class TestCatalog(unittest.TestCase):
    def test_cada_assinatura_tem_pagina_oficial_e_onde_funciona(self):
        ids = [c["id"] for c in P.CATALOG]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 25)
        for c in P.CATALOG:
            self.assertTrue(c["url"].startswith("https://"), c["id"])
            self.assertLessEqual(set(c["onde"]), set(P.DEVICE_NAMES), c["id"])
            self.assertIn(c["tipo"], P.KINDS)
            re.compile(c["padrao"])
        names = {c["nome"] for c in P.CATALOG}
        self.assertLessEqual({"YouTube Premium", "Netflix", "Prime Video", "HBO Max", "Disney+", "Rakuten Viki", "Blacknut", "Paramount+",
                         "Crunchyroll", "GeForce NOW", "Globoplay", "Boosteroid", "Xbox Game Pass"}, names, "as mais comuns estão no catálogo")


class TestDevices(unittest.TestCase):
    ITEMS = [{"nome": "TV LG 55 polegadas"}, {"nome": "Smart TV Samsung Crystal 50"}, {"nome": "Celular Moto G84"}, {"nome": "PlayStation 5"},
             {"nome": "Geladeira Samsung"}, {"nome": "iPhone 13"}, {"nome": "Fire TV Stick"}, {"nome": "Xbox Series S"}, {"nome": ""}, "lixo",
             {"nome": "Galaxy Tab A8"}, {"nome": "TV Sala TCL"}, {"nome": "Nintendo Switch OLED"}, {"nome": "Apple TV 4K"}, {"nome": "Roku Express"}]

    def test_pelos_nomes_dos_itens(self):
        a = P.devices(self.ITEMS)
        self.assertEqual(a, {"tv_lg": ["TV LG 55 polegadas"], "tv_samsung": ["Smart TV Samsung Crystal 50"], "android": ["Celular Moto G84", "Galaxy Tab A8"],
                             "playstation": ["PlayStation 5"], "ios": ["iPhone 13"], "fire_tv": ["Fire TV Stick"], "xbox": ["Xbox Series S"],
                             "android_tv": ["TV Sala TCL"], "switch": ["Nintendo Switch OLED"], "apple_tv": ["Apple TV 4K"], "roku": ["Roku Express"]},
                         "a geladeira Samsung não é TV")
        self.assertEqual(P.devices(None), {})

    def test_as_que_funcionam_nos_aparelhos(self):
        inside, outside = P.service_list({"tv_lg": ["TV"], "playstation": ["PS5"]})
        ids_d, ids_f = {c["id"] for c in inside}, {c["id"] for c in outside}
        self.assertLessEqual({"netflix", "ps_plus", "game_pass", "geforce_now", "ea_play"}, ids_d)
        self.assertEqual(ids_f, {"nintendo", "apple_arcade", "play_pass"}, "todo celular roda o que tem app no Android e no iPhone")
        self.assertEqual(P.service_list({})[1], [], "sem aparelhos, todas")
        self.assertEqual(P.device_names({"xbox": 1, "tv_samsung": 1, "android": 1}), ["TV Samsung", "Xbox", "celular (Android)"])
        self.assertEqual(P.device_names({"tv_lg": 1}), ["TV LG", "celular"])

    def test_quanto_ja_paga(self):
        d = {"recorrencias": [{"descricao": "Netflix", "valor": 44.9, "inicio": "2026-01", "tipo": "despesa"},
                              {"descricao": "Spotify Família", "valor": 360, "freq": "anual", "inicio": "2026-03", "tipo": "despesa"},
                              {"descricao": "Disney+", "valor": 30, "inicio": "2025-01", "fim": "2026-05", "tipo": "despesa"},
                              {"descricao": "Netflix (reembolso)", "valor": 10, "inicio": "2026-01", "tipo": "receita"}, "x"]}
        self.assertEqual(P.whose_payer(d, TODAY), {"netflix": 44.9, "spotify": 30.0}, "o anual por mês; o que acabou e a receita ficam de fora")


class TestPage(unittest.TestCase):
    def test_texto_com_os_precos_do_javascript(self):
        t = P.text_page(PROMO_PAGE)
        self.assertIn("Plano Padrão: R$ 29,90 por mês", t)
        self.assertIn("R$ 49,90 por mês no plano Premium", t, "o preço que vem num JSON dentro do <script>")
        self.assertNotIn("sem preço", t)
        self.assertEqual(P.text_page('<script>{"a": "R$ 1,00", "b": "R$ \\x"}</script><p>R$ 1,00</p>').count("R$ 1,00"), 1, "sem repetir")
        self.assertEqual(len(P.text_page("<script>" + ",".join(f'"R$ {i},00"' for i in range(200)) + "</script>", max_extras=5).splitlines()), 5)
        self.assertTrue(P.excerpts(t))
        self.assertEqual(P.excerpts(P.text_page(PAGE_WITHOUT_BRL)), "")
        self.assertEqual(P.subscription_snippets("A  b"), P.subscription_snippets("a b"))
        self.assertIn("Netflix", P.prompt(P.BY_ID["netflix"], "R$ 1"))


TEXT = ("Planos\nPlano Padrão: R$ 29,90 por mês\nPlano Premium: R$ 49,90 por mês\nAnual: 12x R$ 22,90 por mês. Compromisso de 12 meses\n"
         "Oferta por tempo limitado: Padrão por R$ 9,90 por mês nos 3 primeiros meses, depois R$ 29,90, até 30/11/2026, para novos assinantes\n"
         "Black Friday: 3 meses por R$ 59,70 no Premium\nAssine por apenas R$ 29,90 por mês")


class TestClear(unittest.TestCase):
    def promo(self, **x):
        base = {"plano": "Padrão", "preco": 9.9, "meses": 3, "depois": 29.9, "ate": "2026-11-30", "quem": "novos assinantes",
                "trecho": "Padrão por R$ 9,90 por mês nos 3 primeiros meses"}
        base.update(x)
        return base

    def clear(self, promos, plans=None, **kw):
        plans = plans if plans is not None else [{"plano": "Padrão", "mensal": 29.9, "trecho": "Plano Padrão: R$ 29,90 por mês"}]
        return P.clear({"planos": plans, "promocoes": promos}, TEXT, TODAY, **kw)

    def test_a_promocao_conferida(self):
        read_data, rec = self.clear([self.promo()])
        self.assertEqual(rec, 0)
        self.assertEqual(read_data["planos"], [{"plano": "Padrão", "mensal": 29.9}])
        self.assertEqual(read_data["promocoes"], [{"plano": "Padrão", "preco": 9.9, "meses": 3, "normal": 29.9, "ate": "2026-11-30", "quem": "novos assinantes",
                                              "trecho": "Padrão por R$ 9,90 por mês nos 3 primeiros meses"}])

    def test_o_que_nao_vale(self):
        read_data, rec = self.clear([
            self.promo(trecho="Padrão por R$ 7,90 por mês", preco=7.9),                       # não está escrito
            self.promo(trecho="12x R$ 22,90 por mês", preco=22.9, meses=12, depois=0),       # o anual de sempre: nada diz que é por tempo limitado
            self.promo(trecho="Assine por apenas R$ 29,90 por mês", preco=29.9, meses=0, depois=0, ate=""),  # não é mais barato
            self.promo(ate="2026-10-01"),                                                     # já acabou
            "lixo", self.promo(preco=0, total=0)])
        self.assertEqual(read_data["promocoes"], [])
        self.assertEqual(rec, 2, "o trecho que não está na página e o preço zero")

    def test_o_total_a_data_e_quem_conferidos(self):
        read_data, _ = self.clear([self.promo(plano="Premium", preco=0, total=59.7, meses=3, depois=0, ate="2026-12-31", quem="todo mundo",
                                          trecho="Black Friday: 3 meses por R$ 59,70 no Premium")],
                              plans=[{"plano": "Premium", "mensal": 49.9, "trecho": "Plano Premium: R$ 49,90 por mês"}])
        self.assertEqual(read_data["promocoes"], [{"plano": "Premium", "preco": 19.9, "meses": 3, "normal": 49.9, "ate": "", "quem": "",
                                              "trecho": "Black Friday: 3 meses por R$ 59,70 no Premium", "total": 59.7}],
                         "o total dividido pelos meses; a data e o quem que não estão escritos saem")

    def test_o_preco_de_sempre_de_antes_e_os_repetidos(self):
        read_data, _ = self.clear([self.promo(depois=0), self.promo(depois=0)], plans=[], before={"padrao": 29.9})
        self.assertEqual([(x["normal"], x["preco"]) for x in read_data["promocoes"]], [(29.9, 9.9)], "o preço de sempre da leitura anterior; sem repetir")
        read_data, _ = self.clear([self.promo(depois=0, plano="Outro")], plans=[])
        self.assertEqual(read_data["promocoes"][0]["normal"], 0, "sem saber o preço de sempre, vale pelo tempo limitado")
        read_data, rec = self.clear([], plans=[{"plano": "X", "mensal": 5, "trecho": "não está"}, {"plano": "Padrão", "mensal": 29.9, "trecho": "Plano Padrão: R$ 29,90"},
                                            {"plano": "padrão", "mensal": 29.9, "trecho": "Plano Padrão: R$ 29,90"}, {"plano": "Y", "mensal": 0}, "z"])
        self.assertEqual((read_data["planos"], rec), ([{"plano": "Padrão", "mensal": 29.9}], 1))
        self.assertEqual(P.clear(None, "", TODAY), ({"planos": [], "promocoes": []}, 0))

    def test_1_136_o_preco_na_pagina_sem_a_frase_igual(self):
        read_data, rec = self.clear([self.promo(trecho="Padrão sai R$9,90/mês por 3 meses (oferta)")],
                                plans=[{"plano": "Padrão", "mensal": 29.9, "trecho": "Padrão custa R$29,90 mensais"}])
        self.assertEqual(rec, 0)
        self.assertEqual(read_data["planos"], [{"plano": "Padrão", "mensal": 29.9}], "o plano: o R$ 29,90 está na página")
        offer = TEXT.splitlines()[4]
        self.assertEqual([(x["preco"], x["meses"], x["normal"], x["ate"], x["trecho"]) for x in read_data["promocoes"]],
                         [(9.9, 3, 29.9, "2026-11-30", offer[:160])], "o trecho vira o pedaço da página com o preço")
        read_data, rec = self.clear([self.promo(trecho="o anual sai R$22,90", preco=22.9, meses=12, depois=0, ate="")], plans=[])
        self.assertEqual((read_data["promocoes"], rec), ([], 0), "o preço está na página, mas não diz que é por tempo limitado")
        read_data, rec = self.clear([self.promo(trecho="Padrão por R$ 7,90", preco=7.9)], plans=[{"plano": "Y", "mensal": 7.9, "trecho": "Y R$7,90"}])
        self.assertEqual((read_data, rec), ({"planos": [], "promocoes": []}, 2), "o preço que não está na página continua de fora")

    def test_1_136_o_pedaco_da_pagina_com_o_preco(self):
        self.assertTrue(P._price_excerpt(29.9, TEXT).startswith("Oferta por tempo limitado"), "o que diz que é por tempo limitado primeiro")
        self.assertEqual(P._price_excerpt(49.9, TEXT), "Plano Premium: R$ 49,90 por mês", "sem ele, o primeiro")
        self.assertEqual(P._price_excerpt(5, TEXT), "")
        long = "x" * 300 + " Promoção: R$ 12,90 no primeiro mês " + "y" * 300
        t = P._price_excerpt(12.9, long)
        self.assertTrue(len(t) <= 160 and "R$ 12,90" in t and t.startswith("Promoção") and not t.endswith("y"), "da linha comprida, só o pedaço em volta do R$")
        self.assertEqual(P._price_excerpt(1.5, "x" * 300 + "R$ 1,50"), "R$ 1,50", "sem espaço antes: do R$")

    def test_textos_e_ids(self):
        x = {"plano": "Padrão", "preco": 9.9, "meses": 3, "normal": 29.9}
        self.assertEqual(P.row("HBO Max", x), "HBO Max: R$ 9,90 por mês por 3 meses (depois R$ 29,90)")
        self.assertEqual(P.row("X", {"preco": 5, "meses": 1}), "X: R$ 5,00 por mês por 1 mês")
        self.assertEqual(P.row("X", {"preco": 5, "onde": "Loja Exemplo"}), "X: R$ 5,00 por mês, em Loja Exemplo", "1.136.0: a de um parceiro diz onde")
        self.assertEqual(P.promo_id("hbo_max", x), P.promo_id("hbo_max", dict(x, plano="padrao")))
        self.assertNotEqual(P.promo_id("hbo_max", x), P.promo_id("hbo_max", dict(x, preco=8.9)))
        self.assertEqual(P.counting({"promocoes": [{"ate": "2026-11-01"}, {"ate": ""}, {"ate": "2026-12-01"}]}, TODAY), [{"ate": ""}, {"ate": "2026-12-01"}])
        self.assertEqual(P.counting(None), [])

    def test_a_ia_simulada(self):
        r = P.mocked(TEXT)
        self.assertEqual([p["plano"] for p in r["planos"]], ["Padrão", "Premium"])
        self.assertEqual(r["promocoes"], [{"plano": "Padrão", "preco": 9.9, "meses": 3, "depois": 29.9, "ate": "2026-11-30", "quem": "novos assinantes",
                                           "trecho": TEXT.splitlines()[4][:160]}])


# Uma assinatura de jogos inventada, vendida só por vários meses, com o anual «economize» escrito
PERIOD_TEXT = """Nuvem Jogos
R$ 60,00 / 3 meses
Ou assine anualmente e economize 30%
R$ 140,00 / ano
Jogue os títulos da coleção."""


class TestPeriod1163(unittest.TestCase):

    def test_os_precos_com_o_periodo(self):
        self.assertEqual(P.date_ranges(PERIOD_TEXT), [(60.0, 3, "R$ 60,00 / 3 meses"), (140.0, 12, "R$ 140,00 / ano")])
        self.assertEqual(P.date_ranges("R$ 99,90 por 6 meses\nR$ 19,90/mês\nR$ 50,00 no semestre\nR$ 5,00 hoje"),
                         [(99.9, 6, "R$ 99,90 por 6 meses"), (19.9, 1, "R$ 19,90/mês"), (50.0, 6, "R$ 50,00 no semestre")])

    def test_o_preco_por_mes_que_a_ia_calculou(self):
        read_data, rec = P.clear({"planos": [{"plano": "Nuvem Jogos", "mensal": 20, "trecho": "R$ 20,00 por mês"}]}, PERIOD_TEXT, TODAY)
        self.assertEqual(rec, 0, "o preço de 3 meses está na página")
        self.assertEqual(read_data["planos"], [{"plano": "Nuvem Jogos", "mensal": 20.0, "total": 60.0, "meses": 3, "pct": 0, "trecho": "R$ 60,00 / 3 meses"}])
        self.assertEqual(read_data["promocoes"], [])

    def test_o_anual_com_o_desconto_escrito(self):
        ia = {"planos": [{"plano": "Nuvem Jogos", "mensal": 0, "total": 60, "meses": 3, "trecho": "x"},
                         {"plano": "Nuvem Jogos anual", "mensal": 0, "total": 140, "meses": 12, "trecho": "x"}]}
        read_data, rec = P.clear(ia, PERIOD_TEXT, TODAY)
        self.assertEqual(rec, 0)
        self.assertEqual([(x["plano"], x["mensal"], x["pct"]) for x in read_data["planos"]], [("Nuvem Jogos", 20.0, 0), ("Nuvem Jogos anual", 11.67, 30)])
        self.assertEqual(read_data["promocoes"], [{"plano": "Nuvem Jogos anual", "preco": 11.67, "meses": 12, "normal": 20.0, "ate": "", "quem": "",
                                              "trecho": "R$ 140,00 / ano", "total": 140.0, "pct": 30, "periodo": True}])
        self.assertEqual(P.row("Nuvem Jogos", read_data["promocoes"][0]),
                         "Nuvem Jogos: R$ 11,67 por mês no plano de 12 meses (R$ 140,00), 30% a menos")
        self.assertEqual(P.row("Nuvem Jogos", dict(read_data["promocoes"][0], pct=0, onde="Loja Exemplo")),
                         "Nuvem Jogos: R$ 11,67 por mês no plano de 12 meses (R$ 140,00), em Loja Exemplo")

    def test_sem_o_desconto_escrito_fica_so_nos_planos(self):
        text = PERIOD_TEXT.replace("Ou assine anualmente e economize 30%", "Ou assine anualmente")
        ia = {"planos": [{"plano": "Mensal", "mensal": 20, "trecho": "x"}, {"plano": "Anual", "mensal": 11.67, "total": 140, "meses": 12, "trecho": "x"}]}
        read_data, _ = P.clear(ia, text, TODAY)
        self.assertEqual([x["plano"] for x in read_data["planos"]], ["Mensal", "Anual"])
        self.assertEqual(read_data["promocoes"], [], "o anual de sempre não é promoção")
        read_data, _ = P.clear(ia, text.replace("R$ 140,00", "R$ 230,00"), TODAY)
        self.assertEqual([x["plano"] for x in read_data["planos"]], ["Mensal"], "o total que não está na página sai")

    def test_o_que_nao_confere(self):
        ia = {"planos": [{"plano": "A", "mensal": 0, "total": 75, "meses": 3, "trecho": "x"},   # outro total
                         {"plano": "B", "mensal": 0, "total": 60, "meses": 6, "trecho": "x"},   # outros meses
                         {"plano": "C", "mensal": 25, "trecho": "x"}]}                          # nenhum preço da página é 25 vezes os meses
        read_data, rec = P.clear(ia, PERIOD_TEXT, TODAY)
        self.assertEqual((read_data["planos"], rec), ([], 3))
        most_expensive = PERIOD_TEXT.replace("R$ 140,00", "R$ 230,00")
        read_data, _ = P.clear({"planos": [{"plano": "M", "mensal": 0, "total": 60, "meses": 3}, {"plano": "Anual", "mensal": 0, "total": 230, "meses": 12}]}, most_expensive, TODAY)
        self.assertEqual(read_data["promocoes"], [], "o anual que não sai mais barato por mês")

    def test_a_pagina_e_lida_de_novo_com_a_regra_nova(self):
        import hashlib
        self.assertNotEqual(P.subscription_snippets("a"), hashlib.sha1(b"a").hexdigest()[:16])
        self.assertIn(P.READING, ("1.164.1",))


# Uma assinatura de vídeo inventada com o anual parcelado em 12x na página (R$ sem o espaço) e o preço mensal só num objeto do JSON, sem o R$ junto
# do número (como a página de uma assinatura de verdade, feita em JavaScript)
INSTALLMENT_PAGE = """<html><body><h2>Escolha o plano</h2>
<p>Anual parcelado Economize 25%</p><p>Mensal</p>
<div>Essencial 12x R$17,40 /mês Compromisso de 12 meses. Preço anual total: R$ 208,80.</div>
<div>Completo 12x R$ 27,60 /mês Compromisso de 12 meses. Preço anual total: R$ 331,20.</div>
<script>window.__DADOS__ = {"Mensal": [
 {"productName": {"richTextHtml": "<p>Essencial</p>", "plainText": "Essencial"}, "price": {"format": "{{currency}} {{amount}}/{{period}}",
  "currencyCode": "BRL", "amount": {"richTextHtml": "<p>23,20</p>", "plainText": "23,20"}, "period": {"plainText": "m\\u00eas"}}},
 {"productName": {"plainText": "Completo"}, "price": {"currencyCode": "BRL", "amount": {"plainText": "36,80"}, "period": {"plainText": "m\\u00eas"}}}],
 "Anual": [{"productName": {"plainText": "Essencial"}, "price": {"currencyCode": "BRL", "amount": {"plainText": "17,40"}, "period": {"plainText": "m\\u00eas"}}}]};</script>
</body></html>"""
AI_INSTALLMENTS = {"planos": [{"plano": "Essencial", "mensal": 0, "total": 208.8, "meses": 12, "trecho": "x"},
                           {"plano": "Completo", "mensal": 27.6, "total": 0, "meses": 12, "trecho": "x"},   # a parcela, sem o total
                           {"plano": "Essencial", "mensal": 23.2, "trecho": "Essencial R$ 23,20/mês"},
                           {"plano": "Completo", "mensal": 36.8, "trecho": "x"}]}
# a promoção de um parceiro (uma operadora inventada) que a busca achou fora do site oficial
CARRIER_SOURCE = "https://www.operadora.exemplo.com.br/apps/jogos"
CARRIER_OFFER = {"plano": "Blacknut", "preco": 17.4, "meses": 2, "depois": 31.8, "ate": "", "quem": "", "fonte": CARRIER_SOURCE,
                    "trecho": "Blacknut por R$ 17,40/mês nos dois primeiros meses, depois R$ 31,80/mês"}


class TestInstallmentPurchase1164(unittest.TestCase):
    """Preços, planos e páginas inventados."""

    def test_o_preco_do_json_sem_o_rs(self):
        t = P.text_page(INSTALLMENT_PAGE)
        self.assertIn("Essencial R$ 23,20/mês", t)
        self.assertIn("Completo R$ 36,80/mês", t)
        self.assertNotIn("Essencial R$ 17,40/mês", t, "o preço que a página já escreve para aquele plano não se repete")
        self.assertEqual(P._price_excerpt(23.2, t), "Essencial R$ 23,20/mês")

        def js(s):
            return P.text_page(f"<p>Planos</p><script>{s}</script>")
        self.assertIn("Plano Família R$ 31,80/ano", js('{"name": "Plano Família", "priceInCents": 3180, "currency": "BRL", "interval": "year"}'))
        self.assertIn("R$ 31,80", js('{"price": 31.8, "priceCurrency": "BRL"}'))
        self.assertIn("R$ 31,80", js('{\\"price\\": \\"31,80\\", \\"currency\\": \\"R$\\"}'), "o JSON dentro de uma string do JavaScript")
        self.assertNotIn("R$", js('{"price": 3180, "currency": "BRL"}'), "o inteiro sem centavos (reais ou centavos?) fica de fora")
        self.assertNotIn("R$", js('{"price": "31,80", "currency": "USD"}'), "outra moeda")
        self.assertIn("Plano R$ 14,90 /mês", P.text_page("<p>Plano R$ 14<sup>,90</sup>/mês</p>"), "o preço partido no HTML")

    def test_o_anual_parcelado_em_12x(self):
        t = P.text_page(INSTALLMENT_PAGE)
        pers = [(v, m) for v, m, _ in P.date_ranges(t)]
        self.assertIn((208.8, 12), pers, "12x R$17,40 (sem o espaço depois do R$): R$ 208,80 em 12 meses")
        self.assertIn((331.2, 12), pers)
        self.assertEqual([(v, m) for v, m, _ in P.date_ranges("Preço anual total: R$ 208,80\nTotal semestral de R$ 99,00\nR$ 17.40 per month\nR$ 208.80/year")],
                         [(208.8, 12), (99.0, 6), (17.4, 1), (208.8, 12)], "o período antes do preço; em inglês")
        read_data, rec = P.clear(AI_INSTALLMENTS, t, TODAY)
        self.assertEqual(rec, 0)
        self.assertEqual([(x["plano"], x["mensal"], x.get("meses"), x.get("pct")) for x in read_data["planos"]],
                         [("Essencial", 17.4, 12, 25), ("Completo", 27.6, 12, 25), ("Essencial", 23.2, None, None), ("Completo", 36.8, None, None)],
                         "cada período é um plano, com o mesmo nome; o desconto escrito na aba «Anual parcelado»")
        self.assertEqual([(x["preco"], x["normal"], x["total"], x["pct"], x["periodo"]) for x in read_data["promocoes"]],
                         [(17.4, 23.2, 208.8, 25, True), (27.6, 36.8, 331.2, 25, True)], "comparado com o mensal do mesmo plano")
        self.assertEqual(P.row("HBO Max", read_data["promocoes"][0]), "HBO Max: R$ 17,40 por mês no plano de 12 meses (R$ 208,80), 25% a menos")
        self.assertEqual(P.usual(read_data["planos"], {"outro": 9.5}), {"outro": 9.5, "essencial": 23.2, "completo": 36.8}, "o de sempre é o mensal")
        read_data, rec = P.clear({"planos": [dict(AI_INSTALLMENTS["planos"][0], total=250)]}, t, TODAY)
        self.assertEqual((read_data["planos"], rec), ([], 1), "o total que a página não escreve continua de fora")

    def test_sem_o_mensal_vale_o_desconto_escrito(self):
        so_html = re.sub(r"<script\b[^>]*>.*?</script[^>]*>", "", INSTALLMENT_PAGE, flags=re.S | re.I)
        read_data, _ = P.clear({"planos": AI_INSTALLMENTS["planos"][:2]}, P.text_page(so_html), TODAY)
        self.assertEqual([(x["preco"], x["normal"], x["pct"]) for x in read_data["promocoes"]], [(17.4, 0, 25), (27.6, 0, 25)])
        read_data, _ = P.clear({"planos": AI_INSTALLMENTS["planos"][:2]}, P.text_page(so_html.replace(" Economize 25%", "")), TODAY)
        self.assertEqual((len(read_data["planos"]), read_data["promocoes"]), (2, []), "sem o desconto escrito, o anual fica só nos planos")
        en = "Yearly Installments (Save 25%)\nMonthly\nEssencial 12x R$17.40/month. Annual total: R$208.80"
        read_data, rec = P.clear({"planos": AI_INSTALLMENTS["planos"][:1]}, en, TODAY)
        self.assertEqual((rec, [(x["preco"], x["pct"]) for x in read_data["promocoes"]]), (0, [(17.4, 25)]), "a página em inglês")

    def test_a_pagina_de_fora_sem_preco_nenhum_fica(self):
        serv = P.BY_ID["blacknut"]
        read_data, rec, _ = P.clear_search({"planos": [], "promocoes": [CARRIER_OFFER]}, serv, TODAY)
        self.assertEqual((rec, [(x["preco"], x["normal"], x["onde"]) for x in read_data["promocoes"]]), (0, [(17.4, 31.8, "exemplo.com.br")]))
        f = CARRIER_SOURCE
        shell_ui = P.text_page('<html><body><div id="app"></div><script src="/app.js"></script></body></html>')
        self.assertEqual(P.check_from_outside(read_data, {f: (f, shell_ui)}, serv), (read_data, 0), "a página feita em JavaScript, sem preço nenhum: fica")
        ok, outside = P.check_from_outside(read_data, {f: ("https://www.blacknut.com/pt-br/login", "Entrar\nSenha")}, serv)
        self.assertEqual((ok["promocoes"][0]["fonte"], outside), (f, 0), "a que vai para o login do site oficial: fica, com a página de onde veio")
        ok, outside = P.check_from_outside(read_data, {f: (f, "Plano Controle R$ 49,90/mês")}, serv)
        self.assertEqual((ok["promocoes"], outside), ([], 1), "a página com preços em reais, sem o da IA: sai")
        ok, outside = P.check_from_outside(read_data, {f: (f, "Blacknut: R$17,40/mês nos 2 primeiros meses")}, serv)
        self.assertEqual((len(ok["promocoes"]), outside), (1, 0), "o preço na página (R$17,40, sem o espaço)")

    def test_parceiros_com_o_preco_de_depois(self):
        servs = [P.BY_ID["blacknut"]]
        base = dict(CARRIER_OFFER, servico="Blacknut", onde="Operadora Exemplo")
        for excerpt in (CARRIER_OFFER["trecho"],
                       "Blacknut: 2 meses por R$ 17,40/mês, depois R$ 31,80/mês",
                       "Blacknut R$17,40/mês por 2 meses para novos usuários; depois R$31,80/mês"):
            item_list = P.clear_partners({"promocoes": [dict(base, trecho=excerpt)]}, servs, TODAY, {"blacknut": {"combo": 63.6}})
            self.assertEqual([(x["preco"], x["normal"], x["onde"]) for x in item_list], [(17.4, 31.8, "Operadora Exemplo")], excerpt)
        for excerpt in ("Blacknut R$ 17,40/mês, 31,80 pontos no clube",   # o de depois sem o R$
                       "Blacknut R$ 17,40/mês"):                        # nada diz que é por tempo limitado
            self.assertEqual(P.clear_partners({"promocoes": [dict(base, trecho=excerpt)]}, servs, TODAY), [], excerpt)


class FakeNotices:
    def __init__(self):
        self.sent = []

    def people_list(self, force=False):
        return [{"id": "person.ana", "nome": "Ana", "user_id": "u-ana", "celulares": ["mobile_app_ana"]}]

    def submit(self, targets, text, tag, group="gerencia-dicas", channel="Dicas de economia", full_path=""):
        self.sent.append((targets, text, tag, full_path, group, channel))
        return len(targets)


# O que a "busca da IA" devolve (inventado): a página da Paramount+ só mostra o preço em reais no navegador
PARAMOUNT_SEARCH = {"fonte": "https://www.paramountplus.com/br/planos/",
                   "planos": [{"plano": "Essencial", "mensal": 24.9, "trecho": "Essencial R$ 24,90/mês"},
                              {"plano": "Premium", "mensal": 8.99, "trecho": "Premium $8.99/month"}],
                   "promocoes": [{"plano": "Essencial", "preco": 12.45, "meses": 3, "depois": 24.9, "ate": "", "quem": "",
                                  "trecho": "Oferta por tempo limitado: Essencial por R$ 12,45/mês nos 3 primeiros meses, depois R$ 24,90"}]}


class TestSearch(unittest.TestCase):
    def test_a_fonte_tem_de_ser_do_site_do_servico(self):
        ea = {"url": "https://www.ea.com/pt-br/ea-play"}
        self.assertTrue(P.official_source(ea, "https://www.ea.com/pt-br/ea-play"))
        self.assertTrue(P.official_source(ea, "https://help.ea.com/br/artigo"))
        self.assertTrue(P.official_source({"url": "https://globoplay.globo.com/assine/"}, "https://ajuda.globo.com/planos"), "o mesmo site, outro endereço")
        self.assertTrue(P.official_source({"url": "https://loja.exemplo.com.br/x"}, "https://www.exemplo.com.br/planos"))
        self.assertFalse(P.official_source({"url": "https://loja.exemplo.com.br/x"}, "https://outro.com.br/planos"), "com.br: o site é exemplo.com.br")
        for f in ("https://tecnoblog.net/ea-play-preco", "http://www.ea.com/pt-br", "https://ea.com.golpe.net/x", "", "ea.com/pt-br"):
            self.assertFalse(P.official_source(ea, f), f)
        self.assertFalse(P.official_source({"url": ""}, "https://ea.com"))

    def test_o_que_a_busca_achou_conferido(self):
        read_data, rec, source = P.clear_search(PARAMOUNT_SEARCH, P.BY_ID["paramount"], TODAY)
        self.assertEqual(source, "https://www.paramountplus.com/br/planos/")
        self.assertEqual(read_data["planos"], [{"plano": "Essencial", "mensal": 24.9}], "o de dólar fica de fora")
        self.assertEqual([(x["preco"], x["meses"], x["normal"]) for x in read_data["promocoes"]], [(12.45, 3, 24.9)])
        self.assertEqual(rec, 1)
        self.assertEqual(P.clear_search("lixo", P.BY_ID["paramount"], TODAY), ({"planos": [], "promocoes": []}, 0, ""))

    def test_1_143_fora_do_site_oficial_com_onde_foi_visto(self):
        """Sem o preço no site oficial, a busca traz o de outras páginas (uma notícia, uma loja), com onde foi visto."""
        read_data, rec, source = P.clear_search(dict(PARAMOUNT_SEARCH, fonte="https://comparador.exemplo/paramount"), P.BY_ID["paramount"], TODAY)
        self.assertEqual((source, rec), ("https://comparador.exemplo/paramount", 1), "o de dólar continua fora")
        self.assertEqual(read_data["planos"], [{"plano": "Essencial", "mensal": 24.9, "onde": "comparador.exemplo", "fonte": "https://comparador.exemplo/paramount"}])
        self.assertEqual([(x["preco"], x["onde"]) for x in read_data["promocoes"]], [(12.45, "comparador.exemplo")])
        # cada preço com a página dele: o site oficial vale mais (o plano repetido fica o dele) e vem primeiro
        mixed = {"planos": [{"plano": "Essencial", "mensal": 26.9, "fonte": "https://noticias.exemplo.com.br/paramount", "trecho": "Essencial sai por R$ 26,90 por mês"},
                            {"plano": "Essencial", "mensal": 24.9, "fonte": "https://www.paramountplus.com/br/planos/", "trecho": "Essencial R$ 24,90/mês"},
                            {"plano": "Premium", "mensal": 34.9, "fonte": "http://noticias.exemplo.com.br/x", "trecho": "Premium R$ 34,90"},
                            {"plano": "Premium", "mensal": 34.9, "trecho": "Premium R$ 34,90"}],
                 "promocoes": [{"plano": "Essencial", "preco": 9.9, "meses": 2, "fonte": "https://loja.exemplo.com.br/oferta",
                                "trecho": "Oferta por tempo limitado: Paramount+ Essencial por R$ 9,90 nos 2 primeiros meses"},
                               {"plano": "Essencial", "preco": 9.9, "meses": 2, "fonte": "https://outra.exemplo.com/oferta",
                                "trecho": "Promoção: Essencial por R$ 9,90 nos 2 primeiros meses"}]}
        read_data, rec, source = P.clear_search(mixed, P.BY_ID["paramount"], TODAY)
        self.assertEqual(source, "https://www.paramountplus.com/br/planos/")
        self.assertEqual(read_data["planos"], [{"plano": "Essencial", "mensal": 24.9}], "o do site oficial; sem https nem página: fora")
        self.assertEqual(rec, 2)
        self.assertEqual([(x["preco"], x["normal"], x["onde"]) for x in read_data["promocoes"]], [(9.9, 24.9, "exemplo.com.br")], "a repetida, uma vez")
        read_data, rec, _ = P.clear_search(dict(mixed, fonte=""), P.BY_ID["paramount"], TODAY, so_https=False)
        self.assertEqual(rec, 1, "nos testes (so_https desligado), o http vale")
        self.assertIn("primeiro no site oficial (https://www.paramountplus.com/br/", P.search_prompt(P.BY_ID["paramount"]))
        self.assertIn("notícias desta semana", P.search_prompt(P.BY_ID["paramount"]))

    def test_1_143_conferido_na_pagina_de_fora(self):
        read_data, _, _ = P.clear_search(dict(PARAMOUNT_SEARCH, fonte="https://comparador.exemplo/paramount"), P.BY_ID["paramount"], TODAY)
        f = "https://comparador.exemplo/paramount"
        ok, outside = P.check_from_outside(read_data, {f: (f, "Essencial: R$ 24,90 por mês\nOferta: R$ 12,45 nos 3 primeiros meses")}, P.BY_ID["paramount"])
        self.assertEqual((len(ok["planos"]), len(ok["promocoes"]), outside), (1, 1, 0), "o preço está na página")
        ok, outside = P.check_from_outside(read_data, {f: (f, "Essencial: R$ 29,90 por mês")}, P.BY_ID["paramount"])
        self.assertEqual((ok, outside), ({"planos": [], "promocoes": []}, 2), "a página abre sem o preço: sai")
        ok, outside = P.check_from_outside(read_data, {f: None}, P.BY_ID["paramount"])
        self.assertEqual((ok, outside), (read_data, 0), "a que não abre fica, com o trecho da IA")
        ok, _ = P.check_from_outside(read_data, {f: ("https://www.paramountplus.com/br/planos/", "R$ 24,90 e R$ 12,45")}, P.BY_ID["paramount"])
        self.assertEqual(ok["planos"], [{"plano": "Essencial", "mensal": 24.9}], "redirecionou para o site oficial: é dele")
        self.assertNotIn("onde", ok["promocoes"][0])
        self.assertIn("Use a busca na web agora.", P.search_prompt(P.BY_ID["paramount"]))
        self.assertIn("https://www.paramountplus.com/br/", P.search_prompt(P.BY_ID["paramount"]))


# O que a busca das promoções de parceiros devolve (lojas e endereços inventados; os nomes, os do catálogo)
PARTNERS = {"promocoes": [
    {"servico": "Disney+", "onde": "Loja Exemplo", "fonte": "https://loja.exemplo.com.br/disney", "plano": "Padrão", "preco": 14.95, "meses": 3,
     "depois": 0, "ate": "", "quem": "", "trecho": "Oferta por tempo limitado: Disney+ Padrão por R$ 14,95 por mês nos 3 primeiros meses"},
    {"servico": "disney plus", "onde": "Outra Loja", "fonte": "https://outra.exemplo.com/d", "plano": "padrão", "preco": 14.95, "meses": 3,
     "trecho": "Promoção: Padrão por R$ 14,95 nos 3 primeiros meses"},                                  # a mesma: uma vez só
    {"servico": "Spotify", "onde": "", "fonte": "https://www.spotify.com/br-pt/premium/", "plano": "Individual", "preco": 5.9, "meses": 2,
     "trecho": "Oferta: Individual por R$ 5,90 nos 2 primeiros meses"},                                 # no site oficial: sem o onde
    {"servico": "Netflix", "onde": "", "fonte": "https://banco.exemplo.com/netflix", "plano": "Padrão", "preco": 9.9, "meses": 3,
     "trecho": "Black Friday: Netflix Padrão por R$ 9,90 por mês nos 3 primeiros meses"},              # o onde vazio: o site
    {"servico": "Cine Lua", "fonte": "https://x.exemplo.com", "preco": 1, "trecho": "Oferta R$ 1,00"},   # não é do catálogo
    {"servico": "HBO Max", "fonte": "http://x.exemplo.com", "preco": 1, "trecho": "Oferta R$ 1,00"},    # sem https
    {"servico": "HBO Max", "fonte": "https://x.exemplo.com", "preco": 1, "trecho": "Oferta 1,00"},       # sem R$
    {"servico": "HBO Max", "fonte": "https://x.exemplo.com", "plano": "Básico", "preco": 29.9, "trecho": "HBO Max Básico R$ 29,90 por mês"},  # o de sempre
    {"servico": "Nintendo Switch Online", "fonte": "https://x.exemplo.com", "plano": "Individual", "preco": 1, "trecho": "Oferta R$ 1,00"},  # fora dos aparelhos
    "lixo"]}


class TestPartners(unittest.TestCase):
    def test_conferidas_pelo_trecho(self):
        servs = [P.BY_ID[k] for k in ("disney", "spotify", "netflix", "hbo_max")]
        item_list = P.clear_partners(PARTNERS, servs, TODAY, {"disney": {"padrao": 29.9}})
        self.assertEqual([(x["servico"], x["preco"], x["meses"], x["normal"], x["onde"]) for x in item_list],
                         [("spotify", 5.9, 2, 0, ""), ("netflix", 9.9, 3, 0, "exemplo.com"), ("disney", 14.95, 3, 29.9, "Loja Exemplo")])
        self.assertEqual(item_list[-1]["fonte"], "https://loja.exemplo.com.br/disney")
        self.assertEqual(P.clear_partners("lixo", servs, TODAY), [])
        self.assertEqual(P.clear_partners({"promocoes": "x"}, servs, TODAY), [])
        self.assertEqual(len(P.clear_partners({"promocoes": [dict(PARTNERS["promocoes"][0], preco=1 + i / 100, trecho=f"Oferta: Padrão por R$ {1 + i / 100:.2f}".replace(".", ","))
                                                               for i in range(30)]}, servs, TODAY)), P.MAX_PARTNERS)
        pr = P.partners_prompt(servs)
        self.assertIn("Disney+, Spotify, Netflix, HBO Max.", pr)
        self.assertIn("Use a busca na web agora.", pr)


class TestServer(unittest.TestCase):
    def setUp(self):
        home_already_using(S.DATA_DIR)
        self.fake = FakeServer({"/netflix": (200, PROMO_PAGE), "/hbo_max": (200, PLANS_ONLY_PAGE), "/paramount": (200, PAGE_WITHOUT_BRL)})
        self.addCleanup(self.fake.close)
        self.av = FakeNotices()
        file = os.path.join(temp_folder(), "promocoes.json")
        Replacing(self, IA_MOCK=True, PROMOS_BASE=self.fake.url + "/", PROMOS_FILE=file, TIP_NOTICES=self.av,
               device_promos=lambda d: ({"tv_lg": ["TV da sala"], "playstation": ["PS5"]}, True))
        d = S.load()
        d["ajustes"].update(op_aviso=True, op_para=["person.ana"])  # O aviso das oportunidades
        d["recorrencias"] = [{"id": "r1", "descricao": "Netflix", "valor": 44.9, "inicio": "2026-01", "tipo": "despesa", "dia": 5}]
        S.save(d)

    def test_confere_avisa_e_mostra(self):
        S._check_promos(notify=True)
        est = S.promos_state(S.load(), fire=False)
        self.assertTrue(est["ligado"] and est["inventaria"])
        self.assertEqual(est["aparelhos"], ["TV LG", "PlayStation", "celular"])
        self.assertEqual(set(est["fora"]), {"Nintendo Switch Online", "Apple Arcade", "Google Play Pass"})
        st = {x["id"]: x["status"] for x in est["servicos"]}
        self.assertEqual((st["netflix"], st["hbo_max"], st["paramount"], st["disney"]), ("ok", "ok", "sem_precos", "sem_acesso"))
        self.assertEqual(len(est["promocoes"]), 1)
        p = est["promocoes"][0]
        self.assertEqual((p["nome"], p["preco"], p["meses"], p["normal"], p["quem"], p["paga"], p["visto"], p["url"]),
                         ("Netflix", 9.9, 3, 29.9, "novos assinantes", 44.9, date.today().isoformat(), P.BY_ID["netflix"]["url"]),
                         "a página que abre no toque é a oficial; você paga vem dos fixos")
        self.assertEqual(len(self.av.sent), 1)
        targets, text, tag, full_path, group, channel = self.av.sent[0]
        self.assertEqual((targets, text["title"], text["message"], tag, full_path, group, channel),
                         (["mobile_app_ana"], "🏷️ Assinatura em promoção", "• Netflix: R$ 9,90 por mês por 3 meses (depois R$ 29,90)",
                          "gerencia-promocoes", "/promocoes", "gerencia-oportunidades", "Assinaturas em promoção"))
        self.assertEqual(S.notify_promos(S.load()), 0, "cada promoção, uma vez")
        # a CronologIA e a Agora: a dos últimos 7 dias
        rec = S.recent_promos(S.load())
        av = shared_data.notices(S.load(), [], date.today(), rec)
        self.assertIn({"id": "promocoes", "tipo": "beneficio", "caminho": "/beneficios", "titulo": "Assinatura em promoção",
                       "texto": "Netflix: R$ 9,90 por mês por 3 meses"}, av)

    def test_1_70_busca_da_ia_quando_a_pagina_nao_traz_o_preco(self):
        S._check_promos()
        st = {k: v["status"] for k, v in S.promos_read()["servicos"].items()}
        self.assertEqual((st["paramount"], st["disney"]), ("sem_precos", "sem_acesso"), "a IA simulada sem a página da busca: não busca")
        self.fake.route_list["/paramount-busca"] = (200, json.dumps(PARAMOUNT_SEARCH))
        self.fake.route_list["/disney-busca"] = (200, json.dumps({"fonte": "https://www.disneyplus.com/pt-br/planos", "planos": [], "promocoes": []}))
        S._check_promos(force=True)
        read_items = S.promos_read()["servicos"]
        self.assertEqual((read_items["paramount"]["status"], read_items["paramount"]["via"], read_items["paramount"]["fonte"]), ("ok", "busca", PARAMOUNT_SEARCH["fonte"]))
        self.assertEqual((read_items["disney"]["status"], read_items["disney"]["via"]), ("busca_vazia", "busca"), "a busca não achou o preço por mês")
        est = S.promos_state(S.load(), fire=False)
        p = next(x for x in est["promocoes"] if x["servico"] == "paramount")
        self.assertEqual((p["preco"], p["url"], p.get("busca")), (12.45, PARAMOUNT_SEARCH["fonte"], True), "o toque abre a página onde a IA viu")
        sv = {x["id"]: x for x in est["servicos"]}
        self.assertTrue(sv["paramount"].get("busca"))
        self.assertNotIn("busca", sv["netflix"])
        # a busca de 3 em 3 dias (gasta mais a IA); a página que abre, todo dia
        yesterday = (date.today() - timedelta(days=1)).isoformat() + "T08:00:00"
        self.assertFalse(S._old_promo(dict(read_items["paramount"], em=yesterday)))
        self.assertTrue(S._old_promo(dict(read_items["netflix"], em=yesterday)))
        three_items = (date.today() - timedelta(days=3)).isoformat() + "T08:00:00"
        self.assertTrue(S._old_promo(dict(read_items["disney"], em=three_items)))
        # Fora do site oficial, a página é aberta para conferir o preço (aqui, a do servidor de mentira)
        news_story = self.fake.url + "/noticia"
        outside = {"planos": [{"plano": "Padrão", "mensal": 39.9, "fonte": news_story, "trecho": "Disney+ Padrão custa R$ 39,90 por mês"}],
                "promocoes": [{"plano": "Padrão", "preco": 19.9, "meses": 3, "fonte": news_story,
                               "trecho": "Oferta por tempo limitado: Disney+ Padrão por R$ 19,90 nos 3 primeiros meses"}]}
        self.fake.route_list["/disney-busca"] = (200, json.dumps(outside))
        self.fake.route_list["/noticia"] = (200, "<p>Disney+ Padrão custa R$ 39,90 por mês.</p><p>Oferta por tempo limitado: Disney+ Padrão por R$ 19,90 nos 3 primeiros meses.</p>")
        read = S.read_promo_page(P.BY_ID["disney"], S.load())
        self.assertEqual((read["status"], read["planos"][0]["onde"], read["promocoes"][0]["onde"]), ("ok", "127.0.0.1", "127.0.0.1"))
        S.promos_write(dict(S.promos_read(), servicos=dict(S.promos_read()["servicos"], disney=read)))
        p = next(x for x in S.promos_state(S.load(), fire=False)["promocoes"] if x["servico"] == "disney")
        self.assertEqual((p["url"], p["onde"], "fonte" in p), (news_story, "127.0.0.1", False), "o toque abre a página onde foi vista")
        self.assertIn(", em 127.0.0.1", P.row(p["nome"], p))
        self.fake.route_list["/noticia"] = (200, "<p>Disney+ Padrão custa R$ 44,90 por mês.</p>")
        self.assertEqual(S.read_promo_page(P.BY_ID["disney"], S.load())["status"], "nao_confere", "a página abre sem o preço: não confere")
        # a resposta estragada: fica o motivo de antes
        self.fake.route_list["/paramount-busca"] = (200, "não é JSON")
        self.assertEqual(S.read_promo_page(P.BY_ID["paramount"], S.load())["status"], "sem_precos")

    def test_1_164_o_anual_parcelado_e_a_pagina_de_fora_sem_preco(self):
        """A página oficial com o anual em 12x e o mensal só no JSON vira promoção (não «não bateram»); a busca com a página de fora feita em
        JavaScript (sem preço nenhum) fica."""
        response = {"planos": [AI_INSTALLMENTS["planos"][0], AI_INSTALLMENTS["planos"][2]]}
        Replacing(self, IA_MOCK=False, is_ai_available=lambda d: True, ai_call=lambda *a, **k: {"service_response": {"data": json.dumps(response)}})
        self.fake.route_list["/hbo_max"] = (200, INSTALLMENT_PAGE)
        read = S.read_promo_page(P.BY_ID["hbo_max"], S.load())
        self.assertEqual((read["status"], [(x["preco"], x["normal"], x["pct"]) for x in read["promocoes"]]), ("ok", [(17.4, 23.2, 25)]))
        Replacing(self, IA_MOCK=True)
        store = self.fake.url + "/loja-js"
        self.fake.route_list["/blacknut"] = (200, "<html><body><div id='app'></div></body></html>")
        self.fake.route_list["/blacknut-busca"] = (200, json.dumps({"planos": [], "promocoes": [dict(CARRIER_OFFER, fonte=store)]}))
        self.fake.route_list["/loja-js"] = (200, "<html><body><div id='app'></div><script src='/app.js'></script></body></html>")
        read = S.read_promo_page(P.BY_ID["blacknut"], S.load())
        self.assertEqual((read["status"], [(x["preco"], x["onde"]) for x in read["promocoes"]]), ("ok", [(17.4, "127.0.0.1")]))
        self.fake.route_list["/loja-js"] = (200, "<p>Plano Controle R$ 49,90/mês</p>")
        self.assertEqual(S.read_promo_page(P.BY_ID["blacknut"], S.load())["status"], "nao_confere", "a página com preços, sem o da IA: não confere")

    def test_1_70_busca_com_a_ia_de_verdade(self):
        requests, response = [], {"v": json.dumps(PARAMOUNT_SEARCH)}

        def call_fn(kind, payload, n, timeout=None, do_research=False):
            requests.append((kind, payload))
            if isinstance(response["v"], Exception):
                raise response["v"]
            return {"service_response": {"data": response["v"]}}
        Replacing(self, IA_MOCK=False, is_ai_available=lambda d: True, ai_call=call_fn)
        d = S.load()
        d["ajustes"]["ia_entidade"] = "ai_task.casa"
        read = S.read_promo_page(P.BY_ID["paramount"], d, {"planos": [{"plano": "Essencial", "mensal": 24.9}]})
        self.assertEqual((read["status"], read["via"], len(read["promocoes"])), ("ok", "busca", 1))
        self.assertEqual((requests[0][0], requests[0][1]["task_name"], requests[0][1]["entity_id"]), ("promocoes", "GerencIA: Pesquisar promoções de assinatura na internet", "ai_task.casa"),
                         "a de pesquisar vazia: a de conversar")
        d["ajustes"]["ia_pesquisa"] = "ai_task.pesquisa"  # A busca na web vai pela IA Para pesquisar na internet
        S.read_promo_page(P.BY_ID["paramount"], d, {"planos": [{"plano": "Essencial", "mensal": 24.9}]})
        self.assertEqual(requests[-1][1]["entity_id"], "ai_task.pesquisa")
        d["ajustes"]["ia_pesquisa"] = ""
        self.assertIn("Use a busca na web agora.", requests[0][1]["instructions"])
        response["v"] = '{"erro": "sem_busca"}'
        self.assertEqual(S.read_promo_page(P.BY_ID["paramount"], d)["status"], "sem_precos", "a IA que não busca na web: o motivo de antes")
        response["v"] = S.HaError("caiu")
        stale = {"planos": [{"plano": "A", "mensal": 1}]}
        self.assertEqual(S.read_promo_page(P.BY_ID["disney"], d, stale)["planos"], stale["planos"], "não abriu e a busca falhou: os planos de antes")
        del d["ajustes"]["ia_entidade"]
        response["v"] = None
        Replacing(self, ai_call=lambda *a, **k: {})
        self.assertEqual(S.read_promo_page(P.BY_ID["paramount"], d)["status"], "sem_precos", "a IA sem resposta")

    def test_1_136_promocoes_de_parceiros(self):
        """Uma busca na web só, para as assinaturas dos aparelhos."""
        S._check_promos()
        c = S.promos_read()
        self.assertEqual((c["parceiros"]["status"], c["parceiros"]["promocoes"]), ("sem_busca", []), "a IA simulada sem a página da busca: não busca")
        self.assertEqual(S.promos_state(S.load(), fire=False)["parceiros"], "sem_busca")
        self.fake.route_list["/parceiros"] = (200, json.dumps(PARTNERS))
        S._check_promos(force=True, notify=True)
        est = S.promos_state(S.load(), fire=False)
        self.assertEqual(est["parceiros"], "ok")
        pair = [x for x in est["promocoes"] if x.get("parceiro")]
        self.assertEqual(sorted((x["servico"], x["preco"], x.get("onde", ""), x["url"], bool(x.get("busca"))) for x in pair),
                         [("disney", 14.95, "Loja Exemplo", "https://loja.exemplo.com.br/disney", False),
                          ("spotify", 5.9, "", "https://www.spotify.com/br-pt/premium/", True)],
                         "a da Netflix é a mesma da página oficial: uma vez só; o toque abre onde a IA viu")
        self.assertTrue(all(x["visto"] == date.today().isoformat() for x in pair), "entram como novas")
        self.assertNotIn("fonte", pair[0])
        msg = self.av.sent[-1][1]["message"]
        self.assertIn("• Disney+: R$ 14,95 por mês por 3 meses, em Loja Exemplo", msg)
        # a busca de 3 em 3 dias; a que falhou, depois de 6 horas, com as de antes
        yesterday = (date.today() - timedelta(days=1)).isoformat() + "T08:00:00"
        self.assertFalse(S._old_partners(dict(S.promos_read()["parceiros"], em=yesterday)))
        self.assertFalse(S._old_partners({"em": yesterday, "status": "sem_busca"}))
        self.assertTrue(S._old_partners({"em": yesterday, "status": "erro_ia"}))
        self.assertTrue(S._old_partners(None))
        self.fake.route_list["/parceiros"] = (200, "não é JSON")
        stale = S.promos_read()["parceiros"]
        r = S.partner_promo([P.BY_ID["disney"]], S.load(), {}, stale)
        self.assertEqual((r["status"], r["promocoes"]), ("erro_ia", stale["promocoes"]))

    def test_1_136_parceiros_com_a_ia_de_verdade(self):
        requests, response = [], {"v": json.dumps(PARTNERS)}

        def call_fn(kind, payload, n, timeout=None, do_research=False):
            requests.append((kind, payload))
            if isinstance(response["v"], Exception):
                raise response["v"]
            return {"service_response": {"data": response["v"]}}
        Replacing(self, IA_MOCK=False, is_ai_available=lambda d: True, ai_call=call_fn)
        d = S.load()
        d["ajustes"]["ia_pesquisa"] = "ai_task.pesquisa"
        read_items = {"disney": {"planos": [{"plano": "Padrão", "mensal": 29.9}, "x"]}}
        r = S.partner_promo([P.BY_ID["disney"], P.BY_ID["netflix"]], d, read_items)
        self.assertEqual((r["status"], [(x["servico"], x["normal"]) for x in r["promocoes"]]), ("ok", [("netflix", 0), ("disney", 29.9)]))
        self.assertEqual((requests[0][1]["task_name"], requests[0][1]["entity_id"]), ("GerencIA: Pesquisar promoções de parceiros na internet", "ai_task.pesquisa"))
        self.assertIn("Disney+, Netflix.", requests[0][1]["instructions"])
        d["ajustes"]["ia_pesquisa"] = ""
        response["v"] = '{"erro": "sem_busca"}'
        self.assertEqual(S.partner_promo([P.BY_ID["disney"]], d, {})["status"], "sem_busca")
        self.assertNotIn("entity_id", requests[-1][1], "sem IA escolhida: a padrão do Home Assistant")
        response["v"] = S.HaError("caiu")
        self.assertEqual(S.partner_promo([P.BY_ID["disney"]], d, {})["status"], "erro_ia")
        Replacing(self, ai_call=lambda *a, **k: {})
        self.assertEqual(S.partner_promo([P.BY_ID["disney"]], d, {})["status"], "erro_ia", "a IA sem resposta")

    def test_a_ia_so_le_a_pagina_que_mudou(self):
        S._check_promos()
        with mock.patch.object(P, "mocked", wraps=P.mocked) as yes:
            S._check_promos()
            self.assertEqual(yes.call_count, 0, "lidas hoje: nem abre")
            S._check_promos(force=True)
            self.assertEqual(yes.call_count, 0, "abriu de novo, mas os preços são os mesmos: sem a IA")
            self.fake.route_list["/netflix"] = (200, PROMO_PAGE.replace("R$ 9,90", "R$ 8,90"))
            S._check_promos(force=True)
            self.assertEqual(yes.call_count, 1, "a página mudou: a IA lê")
        self.assertEqual(S.promos_state(S.load(), fire=False)["promocoes"][0]["preco"], 8.9)
        with mock.patch.object(P, "mocked", side_effect=ValueError("caiu")):
            self.fake.route_list["/netflix"] = (200, PROMO_PAGE.replace("R$ 9,90", "R$ 7,90"))
            S._check_promos(force=True)
        read_items = S.promos_read()["servicos"]
        self.assertEqual((read_items["netflix"]["status"], read_items["netflix"]["planos"]), ("erro_ia", [{"plano": "Padrão", "mensal": 29.9}]),
                         "a IA falhou: guarda os preços de sempre")
        with mock.patch.object(P, "mocked", return_value={"planos": [{"plano": "X", "mensal": 5, "trecho": "não está"}]}):
            self.fake.route_list["/netflix"] = (200, PROMO_PAGE.replace("R$ 9,90", "R$ 6,90"))
            S._check_promos(force=True)
        self.assertEqual(S.promos_read()["servicos"]["netflix"]["status"], "nao_confere")

    def test_ia_de_verdade(self):
        requests = []

        def call_fn(kind, payload, n, timeout=None, do_research=False):
            requests.append((kind, payload))
            return {"service_response": {"data": json.dumps(P.mocked(P.text_page(PROMO_PAGE)))}}
        Replacing(self, IA_MOCK=False, is_ai_available=lambda d: True, ai_call=call_fn)
        d = S.load()
        d["ajustes"]["ia_entidade"] = "ai_task.casa"
        read = S.read_promo_page(P.BY_ID["netflix"], d)
        self.assertEqual((read["status"], len(read["promocoes"])), ("ok", 1))
        self.assertEqual((requests[0][0], requests[0][1]["task_name"], requests[0][1]["entity_id"]), ("promocoes", "GerencIA: Ler promoções de assinatura de um site", "ai_task.casa"))
        Replacing(self, ai_call=lambda *a, **k: {})
        self.assertEqual(S.read_promo_page(P.BY_ID["netflix"], d)["status"], "erro_ia", "a IA sem resposta")
        Replacing(self, is_ai_available=lambda d: False)
        self.assertEqual(S.read_promo_page(P.BY_ID["netflix"], d, {"planos": [{"plano": "A", "mensal": 1}]}),
                         {"em": mock.ANY, "status": "sem_ia", "planos": [{"plano": "A", "mensal": 1}], "promocoes": []}, "sem IA, nem abre a página")

    def test_desligado_sem_ia(self):
        for aj in ({"ia": False},):
            d = S.load()
            d["ajustes"].update(aj)
            S.save(d)
            self.assertEqual(S.promos_state(S.load()), {"ligado": False}, aj)
            self.assertEqual(S.recent_promos(S.load()), [])
            self.assertEqual(S.notify_promos(S.load()), 0)
            self.assertFalse(S.promos_turn(S.load()))
            S._check_promos()
            self.assertEqual(S.promos_read(), {}, "nem confere")
            d = S.load()
            d["ajustes"].update(ia=True)
            S.save(d)
        d = S.load()
        d["ajustes"]["dicas"] = False
        S.save(d)
        self.assertTrue(S.promos_state(S.load(), fire=False)["ligado"], "1.64.2: não dependem das Dicas de economia")

    def test_sem_aviso_ligado_so_anota_e_quem_nao_tem_celular(self):
        d = S.load()
        d["ajustes"]["op_aviso"] = False
        S.save(d)
        S._check_promos(notify=True)
        self.assertEqual(self.av.sent, [])
        self.assertEqual(len(S.promos_read()["avisadas"]), 1, "anotada: ligando depois, não chega a antiga")
        Replacing(self, _phones_of=lambda to: (_ for _ in ()).throw(RuntimeError("sem HA")))
        c = S.promos_read()
        c["avisadas"] = {}
        S.promos_write(c)
        d["ajustes"]["op_aviso"] = True
        S.save(d)
        self.assertEqual(S.notify_promos(S.load()), 0, "sem ver as pessoas: tenta de novo depois")

    def test_no_horario_e_a_cada_tantos_dias_das_oportunidades(self):
        """Com o Avisar no celular das oportunidades, no Horário, a cada tantos dias (A cada)."""
        calls = []
        Replacing(self, start_promos=lambda **k: calls.append(k) or True, is_opportunity_notice_time=lambda d, now=None: True)
        self.assertTrue(S.promos_turn(S.load()))
        self.assertEqual(calls, [{"force": True, "notify": True}], "lê as páginas de novo e avisa")
        c = S.promos_read()
        c["dia"] = date.today().isoformat()
        S.promos_write(c)
        self.assertFalse(S.promos_turn(S.load()), "hoje já foi")
        d = S.load()
        d["ajustes"]["op_dias"] = 3
        S.save(d)
        c["dia"] = (date.today() - timedelta(days=2)).isoformat()
        S.promos_write(c)
        self.assertFalse(S.promos_turn(S.load()), "a cada 3 dias: há 2, ainda não")
        c["dia"] = (date.today() - timedelta(days=3)).isoformat()
        S.promos_write(c)
        self.assertTrue(S.promos_turn(S.load()))
        Replacing(self, is_opportunity_notice_time=lambda d, now=None: False)
        c["dia"] = ""
        S.promos_write(c)
        self.assertFalse(S.promos_turn(S.load()), "antes do horário")
        Replacing(self, is_opportunity_notice_time=lambda d, now=None: True)
        d["ajustes"]["op_aviso"] = False
        S.save(d)
        self.assertFalse(S.promos_turn(S.load()), "sem o aviso das oportunidades, só quando alguém olha")

    def test_iniciar_e_velhas(self):
        S._promos_checking.set()
        self.assertFalse(S.start_promos(), "já está conferindo")
        S._promos_checking.clear()
        self.assertTrue(S.start_promos(wait=True))
        self.assertFalse(S._promos_checking.is_set())
        self.assertTrue(S._old_promo(None))
        self.assertTrue(S._old_promo({"em": S.now_iso(), "status": "ok"}, force=True))
        self.assertFalse(S._old_promo({"em": S.now_iso(), "status": "ok"}))
        self.assertTrue(S._old_promo({"em": "2020-01-01T10:00:00", "status": "ok"}))
        self.assertFalse(S._old_promo({"em": S.now_iso(), "status": "sem_acesso"}), "o erro espera 6 horas")
        self.assertTrue(S._old_promo({"em": "2020-01-01T10:00:00", "status": "sem_acesso"}))
        yesterday = (date.today() - timedelta(days=1)).isoformat() + "T10:00:00"
        self.assertTrue(S._old_promo({"em": yesterday, "status": "ok"}), "todo dia: a de ontem")
        self.assertFalse(S._old_promo({"em": yesterday, "status": "ok"}, days=3), "a cada 3 dias: a de ontem ainda vale")
        self.assertTrue(S._old_promo({"em": "x", "status": "ok"}))
        est = S.promos_state(S.load())
        self.assertTrue(est["ligado"])
        with open(S.PROMOS_FILE, "w") as f:
            f.write("[]")
        self.assertEqual(S.promos_read(), {})

    def test_os_aparelhos_do_inventaria(self):
        Replacing(self, device_promos=REAL_DEVICES)
        d = S.load()
        S._devices.update(em=0.0)
        with mock.patch.object(S.ASSETS, "read", return_value={"itens": [{"nome": "Xbox Series S"}]}) as read:
            self.assertEqual(S.device_promos(d), ({"xbox": ["Xbox Series S"]}, True))
            self.assertEqual(read.call_args.kwargs, {"stash": False}, "1.64.1: sem trocar o que os Bens da casa guardaram")
            self.assertEqual(S.device_promos(d), ({"xbox": ["Xbox Series S"]}, True))
            self.assertEqual(read.call_count, 1, "guardados por 10 minutos")
        S._devices.update(em=0.0)
        with mock.patch.object(S.ASSETS, "read", side_effect=RuntimeError("sem InventarIA")):
            self.assertEqual(S.device_promos(d), ({}, False))
        S._devices.update(em=0.0)
        d["ajustes"]["bens"] = False
        self.assertEqual(S.device_promos(d), ({}, False), "Somar os bens desligado: sem o InventarIA")

    def test_erro_ao_conferir_nao_derruba(self):
        Replacing(self, load=lambda: (_ for _ in ()).throw(RuntimeError("disco")))
        S._check_promos(notify=True)
        self.assertFalse(S._promos_checking.is_set())


class TestRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = Server()

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop()

    def test_estado_e_conferir(self):
        st, _, r = self.srv.get("/api/promocoes")
        self.assertEqual((st, r["ligado"]), (200, True))
        self.assertEqual(len(r["servicos"]), len(P.CATALOG), "sem o InventarIA, todas")
        st, _, r = self.srv.post("/api/promocoes/conferir", {})
        self.assertEqual(st, 200)
        self.assertIn("conferindo", r)
