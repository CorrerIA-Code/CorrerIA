"""Partes pequenas do servidor: números, tamanhos, links, datas, robots.txt, páginas de produto, nomes de loja."""
import json
import sys
import unittest

from support import APP, clean, server

if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import robots  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.S, self.folder, self.log = server()

    def tearDown(self):
        clean(self.folder)


class Numbers(Base):
    def test_numero_em_reais(self):
        n = self.S.number
        self.assertEqual(n("R$ 12,90"), 12.9)
        self.assertEqual(n("1.299,90"), 1299.9)
        self.assertEqual([n(t) for t in ("R$ 1.299", "12.900", "1299.90", "0.900")], [1299.0, 12900.0, 1299.9, 0.9], "sem os centavos, o ponto é o do milhar")
        self.assertEqual(n("4.875", price=False), 4.88, "a nota e a distância não têm milhar")
        self.assertEqual(n(7.456), 7.46)
        self.assertEqual(n("12.5"), 12.5)
        for v in (0, -3, "abc", None, ""):
            self.assertIsNone(n(v), v)

    def test_frete_e_total(self):
        S = self.S
        self.assertEqual(S.shipping_ok(0), 0)
        self.assertIsNone(S.shipping_ok(-1))
        self.assertEqual(S.shipping_ok("R$ 9,90"), 9.9, "frete em texto, como as lojas mostram")
        self.assertEqual(S.shipping_ok("9,90"), 9.9)
        self.assertEqual(S.shipping_ok("1.234,50"), 1234.5)
        self.assertEqual(S.shipping_ok("R$ 1.200"), 1200)
        self.assertEqual(S.shipping_ok("Grátis"), 0)
        self.assertIsNone(S.shipping_ok("-5,00"))
        self.assertIsNone(S.shipping_ok("a combinar"))
        self.assertEqual(S.total_value({"preco": "R$ 20,00", "frete": "R$ 9,90"}), 29.9, "o preço online soma o frete em texto")
        self.assertEqual(S.item_shipping("no carrinho"), "carrinho")
        self.assertEqual(S.item_shipping("9,90".replace(",", ".")), 9.9)
        self.assertEqual(S.total_value(10), 10)
        self.assertEqual(S.total_value({"preco": 10, "frete": 5}), 15)
        self.assertEqual(S.total_value({"preco": 10, "clube": 8}), 10, "sem ser sócio, vale o preço normal")
        self.assertEqual(S.total_value({"preco": 10, "clube": 8}, partner=True), 8)
        self.assertEqual(S.total_value({"preco": 10, "clube": 12}, partner=True), 10, "o do clube mais caro que o normal: o sócio paga o normal")
        self.assertEqual(S.total_value({"clube": 8}, partner=True), 8, "a loja que só diz o do clube")
        self.assertIsNone(S.total_value({"frete": 5}))

    def test_a_porcentagem_de_uma_oferta(self):
        pct = lambda src, by: self.S._pct({"preco_normal": src, "preco_oferta": by})  # noqa: E731
        self.assertEqual([pct(100, 20), pct(60, 45), pct("R$ 9,90", "R$ 6,60")], [80, 25, 33])
        self.assertEqual([pct(None, 20), pct(20, 20), pct(20, 25)], [0, 0, 0], "sem o preço normal, ou sem baixar, não há desconto")

    def test_as_medidas_numa_unidade_comum(self):
        """O preço por quilo, por litro ou por unidade sai daqui: um fator errado troca a loja mais barata."""
        per_measure = {("L", 500): (500, "l lt litro litros"), ("L", 0.5): (500, "ml"), ("kg", 500): (500, "kg"), ("kg", 0.5): (500, "g gr"),
                       ("un", 500): (500, "un und unid unidade unidades"), ("m", 500): (500, "m metro metros")}
        for (unit, how_much), (n, written) in per_measure.items():
            for u in written.split():
                with self.subTest(u=u):
                    self.assertEqual(self.S.measurement(n, u), (how_much, unit))

    def test_inteiro_texto_data(self):
        S = self.S
        self.assertEqual(S.integer("3.6"), 4)
        self.assertIsNone(S.integer(-2))
        self.assertEqual(S.clipped_text("  oi  "), "oi")
        self.assertIsNone(S.clipped_text(""))
        self.assertEqual(S.clipped_text("x" * 200, 10), "x" * 10)
        self.assertEqual(S.data_ok("2026-11-02"), "2026-11-02")
        self.assertIsNone(S.data_ok("02/11/2026"))
        self.assertEqual(S.br_price(1299.9), "R$ 1.299,90")
        self.assertEqual(S.br_date("2026-11-02"), "02/11/2026")

    def test_data_iso(self):
        S = self.S
        self.assertEqual(S.iso_date("válido até 29/10/2026"), "2026-10-29")
        self.assertEqual(S.iso_date("29/10/26"), "2026-10-29")
        self.assertEqual(S.iso_date("29/10")[5:], "10-29")
        self.assertIsNone(S.iso_date("31/02/2026"), "data que não existe")
        self.assertIsNone(S.iso_date("sem data"))


class Sizes(Base):
    def test_medida_em_unidade_comum(self):
        m = self.S.measurement
        self.assertEqual(m(500, "ml"), (0.5, "L"))
        self.assertEqual(m(500, "g"), (0.5, "kg"))
        self.assertEqual(m(2, "Litros"), (2, "L"))
        self.assertEqual(m(12, "un"), (12, "un"))
        self.assertEqual(m(30, "m"), (30, "m"))
        self.assertIsNone(m(0, "kg"))
        self.assertIsNone(m(1, "caixa"))
        self.assertIsNone(m("x", "kg"))

    def test_tamanho_pelo_nome(self):
        t = self.S.name_size
        self.assertEqual(t("Leite Integral Tirol 1L"), (1, "L"))
        self.assertEqual(t("Leite 1L Caixa com 12"), (12, "L"))
        self.assertEqual(t("Sabão em Pó Omo 1,6kg"), (1.6, "kg"))
        self.assertEqual(t("Café Pilão 500g"), (0.5, "kg"))
        self.assertEqual(t("Água Mineral 1,5 L c/ 6"), (9, "L"))
        self.assertEqual(t("Papel Higiênico 12un"), (12, "un"))
        self.assertIsNone(t("Pão francês"))

    def test_o_ponto_do_milhar(self):
        t = self.S.name_size
        self.assertEqual(t("Água Sanitária Aurora 1.000ml"), (1, "L"), "não é 1 ml")
        self.assertEqual(t("Sabão em Pó Aurora 1.600 g"), (1.6, "kg"))
        self.assertEqual(t("Água Sanitária Aurora 1.000ml c/ 6"), (6, "L"))
        self.assertEqual(t("Leite Vaca Feliz 12x1.000ml"), (12, "L"))
        self.assertEqual(t("Suco Doce Lar Pack 6 Unidades 1.000ml"), (6, "L"))
        self.assertEqual(t("Leite Vaca Feliz 1.000 ml Pack 12 Unidades"), (12, "L"))
        self.assertEqual(t("Palito de Dente Aurora 1.000 Unidades"), (1000, "un"))
        self.assertEqual(t("Refrigerante Aurora 1.500 L"), (1.5, "L"), "em litro e quilo, o ponto pode ser a vírgula")
        self.assertEqual(t("Frango Aurora 2.300kg"), (2.3, "kg"))
        self.assertEqual(t("Fermento Aurora 0.500 g"), (0.0005, "kg"))
        self.assertEqual(t("Tempero Aurora 2.5 g"), (0.0025, "kg"))

    def test_desconto_nao_e_pacote(self):
        t = self.S.name_size
        self.assertEqual(t("Detergente 500ml com 10% de desconto"), (0.5, "L"))
        self.assertEqual(t("Detergente 500ml com 20 off"), (0.5, "L"))
        self.assertEqual(t("Detergente 500ml com 2 reais de desconto"), (0.5, "L"))

    def test_fmt_base_e_mesmo_tamanho(self):
        S = self.S
        self.assertEqual(S.fmt_base({"quantidade": 0.5, "unidade": "L"}), "500 ml")
        self.assertEqual(S.fmt_base({"quantidade": 0.25, "unidade": "kg"}), "250 g")
        self.assertEqual(S.fmt_base({"quantidade": 2, "unidade": "kg"}), "2 kg")
        self.assertEqual(S.fmt_base({"quantidade": 30, "unidade": "un", "rotulo": "comprimidos"}), "30 comprimidos")
        self.assertTrue(S.same_size(1.005, 1))
        self.assertFalse(S.same_size(1.02, 1))


class Links(Base):
    def test_url_e_fonte(self):
        S = self.S
        self.assertTrue(S.url_ok("https://mercadosol.exemplo/x"))
        self.assertFalse(S.url_ok("ftp://x"))
        self.assertFalse(S.url_ok("https://" + "x" * 700))
        self.assertEqual(S.source_ok("mercadosol.exemplo/leite"), "https://mercadosol.exemplo/leite")
        self.assertIsNone(S.source_ok("não é link"))
        self.assertIsNone(S.source_ok(None))

    def test_slug_e_norm(self):
        S = self.S
        self.assertEqual(S.slug("Açougue & Aves!"), "acougue-aves")
        self.assertEqual(S.slug(""), "item")
        self.assertEqual(S.norm("  Álcool 46°  "), "alcool 46")
        # Só emoji ou outro alfabeto não é «nada»: cada um é ele mesmo (dois assim contavam como o mesmo item)
        self.assertEqual([S.norm(x) for x in ("🍌", "🍎 ", "寿司", "Молоко  Цельное", "Banana 🍌", "ß")], ["🍌", "🍎", "寿司", "молоко цельное", "banana", "ß"])
        self.assertEqual([S.norm(x) for x in ("", "  ", "--", "…", "—", "°", "「」")], [""] * 7, "a pontuação sozinha continua nada")

    def test_metade_de_emoji_nao_trava_o_gravar(self):
        """Um nome que a página cortou no meio de um emoji vinha com a metade dele, que não tem UTF-8: o gravar falhava e, com ele no histórico, nada
        mais era gravado."""
        import os
        S = self.S
        half = json.loads('"' + "a" * 119 + '\\ud83c"')
        file = os.path.join(self.folder, "x.json")
        S.write_json(file, {"produto": half, "outro": "🍌 inteiro"})
        self.assertEqual(S.read_json(file), {"produto": "a" * 119, "outro": "🍌 inteiro"})
        S.write_config({"lista": [], "historico": [{"produto": half, "compras": []}]})
        self.assertEqual(S.load_config()["historico"][0]["produto"], "a" * 119)
        self.assertEqual(json.loads(S.json_bytes({"n": half})), {"n": "a" * 119}, "e a resposta para a página também sai")

    def test_texto_url_e_cara_de_produto(self):
        S = self.S
        self.assertEqual(S.url_text("https://loja.com/detergente-ype-neutro-500ml/p"), "detergente ype neutro 500ml")
        self.assertGreater(S.looks_like_product("https://loja.com/detergente-ype-neutro-500ml/p"), 3)
        self.assertLess(S.looks_like_product("https://loja.com/categoria/limpeza"), 0)
        self.assertLess(S.looks_like_product("https://loja.com/minha-conta"), 0)


class Robots(Base):
    TXT = """
User-agent: Googlebot
Disallow: /

User-agent: *
User-agent: bingbot
Disallow: /checkout
Disallow: /*?busca=
Allow: /checkout/ajuda
Disallow: /api/*$
"""

    def test_so_as_regras_de_todos(self):
        r = robots.parse_rules(self.TXT)
        self.assertIn(("disallow", "/checkout"), r)
        self.assertNotIn(("disallow", "/"), r, "regra do Googlebot não vale para nós")
        self.assertTrue(robots.is_allowed(r, "/produto/leite"))
        self.assertFalse(robots.is_allowed(r, "/checkout/pagar"))
        self.assertTrue(robots.is_allowed(r, "/checkout/ajuda"), "Allow mais comprido vence")
        self.assertFalse(robots.is_allowed(r, "/s?busca=leite"))
        self.assertFalse(robots.is_allowed(r, "/api/x"))
        self.assertTrue(robots.is_allowed([], "/qualquer"))
        self.assertEqual(robots.parse_rules(""), [])


class ProductPages(Base):
    def published(self, product):
        """O que a página com este produto publica para os buscadores."""
        return next(iter(self.S.produtos_publicados(f'<script type="application/ld+json">{json.dumps(product)}</script>')), None)

    def test_produto_ld(self):
        p = self.published({"@type": "Product", "name": "Leite Tirol 1L", "brand": {"name": "Tirol"},
                          "offers": {"@type": "Offer", "price": "4.99", "availability": "https://schema.org/InStock"}})
        self.assertEqual(p["preco"], 4.99)
        self.assertTrue(p["disponivel"])
        without = self.published({"@type": "Product", "name": "X", "offers": {"price": "4.99", "availability": "http://schema.org/OutOfStock"}})
        self.assertIsNone(without)
        agg = self.published({"@type": "Product", "name": "Y", "offers": {"@type": "AggregateOffer", "lowPrice": 3.5,
                                                                         "offers": [{"price": 3.5}, {"price": 4.2}]}})
        self.assertEqual(agg["preco"], 3.5)
        self.assertIsNone(self.published({"@type": "Organization"}))
        self.assertIsNone(self.published("x"))

    def test_sem_tags(self):
        self.assertEqual(self.S.strip_tags("<p>Leite <b>R$&nbsp;4,99</b></p>"), "Leite R$ 4,99")

    def test_extrai_json_da_resposta_da_ia(self):
        S = self.S
        self.assertEqual(S.extracts_json({"a": 1}), {"a": 1})
        self.assertEqual(S.extracts_json('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(S.extracts_json('Aqui está: {"a": [1, 2,]} pronto'), {"a": [1, 2]})
        self.assertEqual(S.extracts_json(json.dumps(json.dumps({"a": 2}))), {"a": 2})
        with self.assertRaises(S.SearchError):
            S.extracts_json(None)
        with self.assertRaises(S.SearchError):
            S.extracts_json("sem json nenhum")


class Stores(Base):
    def test_chave_e_mesma_loja(self):
        S = self.S
        self.assertEqual(S.store_key("Droga Raia"), "raia")
        self.assertEqual(S.store_key("Supermercado Vale - Exemplópolis"), "vale")
        self.assertTrue(S.same_store("Droga Raia", "Raia"))
        self.assertTrue(S.same_store("Mercado Sol Supermercados", "Mercado Sol"))
        self.assertFalse(S.same_store("Mercado Sol", "Mercado Lua"))

    def test_mesmo_lugar(self):
        S = self.S
        a, b = {"lat": -23.50, "lon": -46.65}, {"lat": -23.5005, "lon": -46.6502}
        self.assertTrue(S.same_place(a, b, "Supermercado Primavera", "Supermercado Primaveira"))
        self.assertFalse(S.same_place(a, {"lat": -23.52, "lon": -46.65}, "Mercado Vale", "Mercado Vale"), "longe demais")
        self.assertFalse(S.same_place(a, {"lat": None}, "x", "x"))

    def test_km_entre(self):
        self.assertAlmostEqual(self.S.km_between(-23.50, -46.65, -23.51, -46.65), 1.1, places=1)

    def test_marketplace(self):
        S = self.S
        self.assertTrue(S.is_marketplace("Mercado Livre"))
        self.assertTrue(S.is_marketplace("Magazine Luiza"))
        self.assertFalse(S.is_marketplace("Mercado Sol"))
        self.assertEqual(S.mkt_id("Magazine Luiza"), "magalu")
        self.assertEqual(S.mkt_id("Amazon.com.br"), "amazon")
        self.assertIsNone(S.mkt_id("Mercado Sol"))

    def test_nome_bonito(self):
        S = self.S
        self.assertEqual(S.pretty_name("DROGARIA DROGÃO EXEMPLÓPOLIS"), "Drogaria Drogão Exemplópolis")
        self.assertEqual(S.pretty_name("CASA DE CARNES DO ZÉ"), "Casa de Carnes do Zé")
        self.assertEqual(S.pretty_name("Mercado Sol"), "Mercado Sol")

    def test_categoria_do_preco(self):
        S = self.S
        cats = ["mercados", "farmacias", "petshops", "online"]
        self.assertEqual(S.price_category({"rede": "Droga Raia"}, cats), "farmacias")
        self.assertEqual(S.price_category({"rede": "Pet Lua"}, cats), "petshops")
        self.assertEqual(S.price_category({"rede": "Amazon"}, cats), "online")
        self.assertEqual(S.price_category({"rede": "Loja X", "frete": 10}, cats), "online")
        self.assertEqual(S.price_category({"rede": "Mercado Sol"}, cats), "mercados")
        self.assertEqual(S.price_category({"rede": "Mercado Sol", "categoria": "farmacias"}, cats), "farmacias")


class ListItem(Base):
    def test_casar_item_pela_resposta_da_ia(self):
        S = self.S
        names = ["Leite integral", "Café Pilão 500 g", "Papel higiênico"]
        self.assertEqual(S.match_item({"item": 2}, names), "Café Pilão 500 g")
        self.assertEqual(S.match_item({"produto": "leite integral"}, names), "Leite integral")
        self.assertEqual(S.match_item({"produto": "Papel higiênico (base: 12 rolos)"}, names), "Papel higiênico")
        self.assertEqual(S.match_item({"produto": "Cafés Pilão 500 g"}, names), "Café Pilão 500 g", "plural e acento")
        self.assertIsNone(S.match_item({"produto": "Cafés Pilão"}, names), "precisa de 3 de cada 4 palavras do item")
        self.assertIsNone(S.match_item({"produto": "Detergente"}, names))

    def test_ritmo(self):
        S = self.S
        self.assertEqual(S.pace_info({"compras": ["2026-10-01"]}), (None, None))
        _days, prev = S.pace_info({"compras": ["2026-10-01", "2026-10-11", "2026-10-21"]})
        self.assertEqual(prev, "2026-10-31")


if __name__ == "__main__":
    unittest.main()


class Version(Base):
    """A versão fica só no config.yaml."""

    def test_le_do_config_yaml(self):
        import os
        import re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "config.yaml"), encoding="utf-8") as f:
            awaited = re.search(r'^version:\s*"?([\d.]+)', f.read(), re.M).group(1)
        self.assertEqual(self.S.VERSION, awaited)
        self.assertEqual(self.S.Panel.server_version, "EconomIA/" + awaited)
        with open(os.path.join(root, "app", "www", "index.html"), encoding="utf-8") as f:
            self.assertIn(f'var VERSION = "{awaited}";', f.read(), "a página montada tem a mesma versão")


