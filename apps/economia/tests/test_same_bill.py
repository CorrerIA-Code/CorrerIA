"""O mais barato de um item com várias unidades, no servidor: a conta da tela (o costOf e o byCost do price-math.js). Um frete só por loja online, e o
parecido nunca ganha do produto certo. Na ferramenta da IA, na Conversa, na linha do Agora, na planilha e no Relatório. E a conta do servidor contra a
da tela, com a função de verdade dos dois lados, em casas sorteadas. Casa inventada."""
import io
import json
import os
import random
import shutil
import subprocess
import unittest
import zipfile

from support import Scenario, category

HERE = os.path.dirname(os.path.abspath(__file__))

COFFEE, WING = "Café Lume", "Coxinha da asa"


class SameBill(Scenario):
    def prepared(self, **coffee):
        self.config(lista=[{"produto": COFFEE, **coffee}, {"produto": WING}], categorias=["mercados", "online"], correria=True)
        self.offers({"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
            category("mercados", [("sol", "Mercado Sol", 0.8)]), category("online", [("onli-amazon", "Amazon", None), ("onli-loja-b", "Loja B", None)])], "lista": [
                {"produto": COFFEE, "precos": {"sol": 10, "onli-amazon": {"preco": 6, "frete": 9}}},
                {"produto": WING, "precos": {"sol": 20, "onli-loja-b": {"preco": 10, "frete": 0}}}]})
        self.S.write_json(self.S.loose.SIMILAR, {"coxinha da asa": ["Loja B"]})
        return {i["produto"]: i for i in self.S.list_data()[0]}

    def test_tres_unidades_pagam_um_frete(self):
        i = self.prepared(qtd=3)[COFFEE]
        self.assertEqual((i["mais_barato"]["loja"], i["mais_barato"]["preco"], i["mais_barato"]["total"]), ("Amazon", 15, 27), "3 × 6 + 9, e não 3 × 15")
        self.assertEqual([(p["loja"], p["total"]) for p in i["precos"]], [("Amazon", 27), ("Mercado Sol", 30)])
        self.assertEqual(i["economia"], 1, "3 reais nas 3")
        # O primeiro preço é o de uma: um CorrerIA de antes lê a linha e não sabe de quantas é
        self.assertIn("- 3 × Café Lume: mais barato no Amazon, R$ 9,00 (Mercado Sol R$ 10,00); esse é o preço de cada uma, e as 3 unidades dão R$ 27,00",
                      self.S.use_tool("lista", {}, "Claude"))
        self.assertIn("mais barato no Amazon por R$ 27,00 as 3 unidades (também Mercado Sol R$ 30,00)", self.S.chat_context("lista"))
        self.assertIn("3 unidades · R$ 27,00 ao todo · Amazon", self.S.use_tool("agora", {}, "Claude"))
        self.assertIn("Café Lume (na lista, 3 unidades), da busca de 02/11/2026: Amazon R$ 9,00 cada, R$ 27,00 as 3 unidades; "
                      "Mercado Sol R$ 10,00 cada, R$ 30,00 as 3 unidades.", self.S.use_tool("preco", {"produto": COFFEE}, "Claude"))

    def test_a_loja_que_nao_diz_o_frete(self):
        """Sem o frete escrito, as 3 unidades são 3 vezes o preço, sem tirar nem somar um frete que ninguém disse."""
        self.config(lista=[{"produto": COFFEE, "qtd": 3}], categorias=["online"])
        self.offers({"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("online", [("onli-a", "Loja A", None), ("onli-b", "Loja B", None)])],
                     "lista": [{"produto": COFFEE, "precos": {"onli-a": {"preco": 11}, "onli-b": {"preco": 10, "frete": 6}}}]})
        i = self.S.list_data()[0][0]
        self.assertEqual({p["loja"]: p["total"] for p in i["precos"]}, {"Loja A": 33, "Loja B": 36})
        self.assertEqual((i["mais_barato"]["loja"], i["economia"]), ("Loja A", 1), "3 reais nas 3")

    def test_uma_unidade_fica_como_era(self):
        i = self.prepared()[COFFEE]
        self.assertEqual(i["mais_barato"], {"loja": "Mercado Sol", "tipo": "Mercado", "preco": 10})
        self.assertEqual(i["economia"], 5)
        self.assertIn("- Café Lume: mais barato no Mercado Sol, R$ 10,00 (Amazon R$ 15,00)", self.S.use_tool("lista", {}, "Claude"))

    def test_o_parecido_nao_ganha(self):
        i = self.prepared()[WING]
        self.assertEqual((i["mais_barato"]["loja"], i["economia"]), ("Mercado Sol", None), "a Loja B só tem um parecido")
        self.assertIn("Coxinha da asa: mais barato no Mercado Sol, R$ 20,00 (Loja B R$ 10,00 de um parecido)", self.S.use_tool("lista", {}, "Claude"))
        self.assertIn("mais barato no Mercado Sol por R$ 20,00 (também Loja B R$ 10,00 de um parecido)", self.S.chat_context("lista"))
        self.assertIn("Mercado Sol R$ 20,00; Loja B R$ 10,00 (é um parecido, não o produto da lista)", self.S.use_tool("preco", {"produto": WING}, "Claude"))

    def similar_at_the_wholesaler(self, **coffee):
        """O Mercado Sol tem os dois; o Atacado Norte, o arroz e um parecido com o café, mais barato."""
        self.config(lista=[{"produto": COFFEE, **coffee}, {"produto": "Arroz Lume"}], categorias=["mercados"], correria=True, baixou_aviso=True)
        prices = {COFFEE: {"sol": 20, "norte": 9}, "Arroz Lume": {"sol": 10, "norte": 10.5}}
        self.offers({"versao": 2, "gerado_em": self.S.now(), "categorias": [category("mercados", [("norte", "Atacado Norte", 1.1), ("sol", "Mercado Sol", 0.8)])],
                     "lista": [{"produto": k, "precos": v, "vistos": {r: {"em": self.S.now()} for r in v}} for k, v in prices.items()]})
        self.S.write_json(self.S.loose.SIMILAR, {"cafe lume": ["Atacado Norte"]})

    def test_o_parecido_nao_entra_no_total_da_loja(self):
        self.similar_at_the_wholesaler()
        t = self.S.use_tool("roteiro", {}, "Claude")
        self.assertIn("- Mercado Sol: 2 itens, R$ 30,00\n- Atacado Norte: 1 item, R$ 10,50 (1 sem preço nela)", t)
        self.assertIn("- Mercado Sol: 2 itens, R$ 30,00", self.S.chat_context("lista"))
        cfg, of = self.S.load_config(), self.S.read_json(self.S.OFFERS)
        self.assertEqual(self.S._medicine_prices(cfg, of)["cafe lume"], {"sol": (20, "Mercado Sol")}, "num remédio, nem contra o preço máximo da Anvisa")
        best = self.S.list_states()["sensor.economia_melhor_loja"]
        self.assertEqual((best["state"], best["attributes"]["total"]), ("Mercado Sol", 30))

    def test_o_parecido_nao_baixa_o_preco_nem_entra_no_historico(self):
        self.similar_at_the_wholesaler(qtd=3)
        self.S.write_json(self.S.DAY_PRICES, {"cafe lume": {"nome": COFFEE, "dias": {f"2026-10-0{d}": [20.0, "Mercado Sol"] for d in range(1, 6)}}})
        self.assertEqual(self.S.below_average(self.S.load_config())[0], [], "os R$ 9,00 são de outro produto")
        today = self.S.today_br()
        self.S.note_prices()
        day = lambda: self.S.read_json(self.S.DAY_PRICES)["cafe lume"]["dias"][today]  # noqa: E731
        self.assertEqual(day(), [20.0, "Mercado Sol"], "sem a média, que só o certo faz")
        self.S.write_json(self.S.DAY_PRICES, {"cafe lume": {"nome": COFFEE, "dias": {today: [9.0, "Atacado Norte"]}}})
        self.S.note_prices()
        self.assertEqual(day(), [20.0, "Mercado Sol"], "o do Parecido, guardado mais cedo, sai")

    def test_so_ha_um_parecido(self):
        self.similar_at_the_wholesaler()
        self.S.write_json(self.S.loose.SIMILAR, {"cafe lume": ["Atacado Norte", "Mercado Sol"]})
        self.assertIn("- Café Lume: mais barato no Atacado Norte, R$ 9,00 (Mercado Sol R$ 20,00 de um parecido); é um parecido: nenhuma loja tem o produto certo",
                      self.S.use_tool("lista", {}, "Claude"))
        self.assertIn("só há um parecido, no Atacado Norte por R$ 9,00", self.S.chat_context("lista"))
        self.assertIn("R$ 9,00 · Atacado Norte · parecido", self.S.use_tool("agora", {}, "Claude"))
        self.S.write_json(self.S.DAY_PRICES, {"cafe lume": {"nome": COFFEE, "dias": {f"2026-10-0{d}": [20.0, "Mercado Sol"] for d in range(1, 6)}}})
        self.assertEqual(self.S.below_average(self.S.load_config())[0], [])

    def test_no_empate_a_loja_do_bairro(self):
        self.config(lista=[{"produto": COFFEE}], categorias=["mercados", "online"])
        self.offers({"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8)]), category("online", [("onli-amazon", "Amazon", None)])],
                     "lista": [{"produto": COFFEE, "precos": {"onli-amazon": {"preco": 10, "frete": 0}, "sol": 10}}]})
        self.assertEqual(self.S.list_data()[0][0]["mais_barato"]["loja"], "Mercado Sol")

    def test_o_meio_centavo_do_desconto_sobe(self):
        cfg = {"descontos": {"sol": {"pct": 3}}}
        self.assertEqual(self.S.store_value(cfg, "sol", 7.5), 7.28, "R$ 7,275, como na tela")
        self.assertEqual(self.S.store_value(cfg, "sol", {"preco": 7.5, "frete": 2.5}), 9.78, "o frete fica de fora")

    def test_a_planilha_e_o_relatorio(self):
        self.prepared(qtd=3)
        body = self.S.export_data("xlsx")[0]
        sheet = zipfile.ZipFile(io.BytesIO(body)).read("xl/worksheets/sheet1.xml").decode()
        self.assertIn("Mercado Sol R$ 10,00", sheet)
        self.assertIn("Loja B R$ 10,00 de um parecido", sheet)
        self.assertNotIn("Amazon R$", sheet, "a mais barata não volta nas Outras lojas")
        self.assertIn("<v>9.0</v>", sheet, "cada uma, com a parte dela do frete")
        self.assertIn({"produto": COFFEE, "loja": "Amazon", "preco": 9.0}, self.S.charts_data()["lista"])


MARKETS = [("merc-sol", "Mercado Sol", 0.8), ("merc-norte", "Atacado Norte", 1.5), ("merc-lua", "Mercado Lua", 1.9), ("merc-longe", "Mercado Longe", 9)]
PHARMACIES = [("farm-vida", "Farmácia Vida", 0.5), ("farm-bem", "Farmácia Bem", 1.1)]
ONLINE = [("onli-amazon", "Amazon", None), ("onli-b", "Loja B", None), ("onli-c", "Loja C", None)]
STORES = [s[0] for s in MARKETS + PHARMACIES + ONLINE]
NAMES = {s[0]: s[1] for s in MARKETS + PHARMACIES + ONLINE}


def drawn_price(rnd, store):
    """Um preço como a busca grava. Os valores se repetem de propósito (o empate) e terminam em 5 (o meio centavo com o desconto)."""
    price = rnd.choice([10, 12, 7.5, 7.5, 10.05, round(rnd.uniform(5, 15), 2)])
    brand = {"obs": "Rex 500 g", "nome": "Produto Rex 500 g"} if rnd.random() < 0.12 else {}
    if store.startswith("onli"):
        return {"preco": price, "frete": rnd.choice([0, 0, 2.5, 5, 9, None, round(rnd.uniform(1, 9), 2)]), "prazo_dias": 2, **brand}
    if rnd.random() < 0.25:
        return {"preco": price, "clube": round(price * 0.8, 2), **brand}
    return {"preco": price, **brand} if brand else price


def drawn_house(rnd, size):
    """(a configuração, as ofertas, os Parecidos) de uma casa com `size` itens."""
    items, found, similar = [], [], {}
    for k in range(size):
        name = f"Produto {chr(65 + k % 26)}{k}"
        stores = rnd.sample(STORES, rnd.randint(1, 7))
        entry = {"produto": name, "base": {"quantidade": 1, "unidade": "kg"}, "precos": {s: drawn_price(rnd, s) for s in stores}}
        if rnd.random() < 0.3:
            entry["tamanhos"] = [{"rede": s, "quantidade": rnd.choice([2, 2, 5]), "preco": round(rnd.uniform(9, 30), 2), **({"frete": 4} if s.startswith("onli") else {})}
                                 for s in rnd.sample(STORES, 3)]
        if rnd.random() < 0.1:
            entry["a_parte"] = {stores[0]: "kit"}
        if rnd.random() < 0.35:
            similar[name.lower()] = [NAMES[s] for s in rnd.sample(stores, max(1, len(stores) // 2))]
        n = rnd.choice([1, 1, 2, 3, 7])
        items.append({"produto": name, **({"qtd": n} if n > 1 else {}), **({"setor": rnd.choice(["mercados", "farmacias"])} if rnd.random() < 0.3 else {})})
        found.append(entry)
    cfg = {"raio_km": 2, "categorias": ["mercados", "online"] + (["farmacias"] if rnd.random() < 0.6 else []), "lista": items,
           "online": {"marketplaces": ["amazon"] if rnd.random() < 0.7 else []}, "clubes": rnd.sample(STORES[:4], 2),
           "lojas": {"ignorar": rnd.sample(STORES, 1), "manter": ["merc-longe"] if rnd.random() < 0.5 else []},
           "descontos": {s: {"pct": rnd.choice([3, 5, 7.5, 12.5])} for s in rnd.sample(STORES, 3)}}
    of = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "lista": found,
          "categorias": [category("mercados", MARKETS), category("farmacias", PHARMACIES), category("online", ONLINE)]}
    return cfg, of, similar


@unittest.skipUnless(shutil.which("node"), "sem o Node")
class UsualSize(Scenario):
    """A tela compara outro tamanho quando o de sempre falta nas lojas de rua, e diz qual é. Quem compara com o preço de antes, ou com o máximo do remédio,
    fica no de sempre: um pacote menor não é uma queda de preço."""

    def test_o_pacote_menor_nao_e_uma_queda_de_preco(self):
        from services import cheapest, generics, price_drop, price_history
        S, diaper = self.S, "Fralda"
        self.config(lista=[{"produto": diaper}], categorias=["mercados", "online"], correria=True)
        found = {"produto": diaper, "base": {"quantidade": 80, "unidade": "un"}, "precos": {"onli-amazon": {"preco": 89, "frete": 0}},
                 "tamanhos": [{"rede": "sol", "quantidade": 30, "preco": 42.9, "unidade": "un"}]}
        self.offers({"versao": 2, "gerado_em": S.dates.now(), "lista": [found], "categorias": [
            category("mercados", [("sol", "Mercado Sol", 0.8)]), category("online", [("onli-amazon", "Amazon", None)])]})
        S.write_json(price_history.DAY_PRICES, {"fralda": {"nome": diaper, "dias": {f"2026-10-{d:02d}": [89.0, "Amazon"] for d in range(10, 20)}}})
        cfg = S.load_config()
        self.assertEqual(cheapest.house_prices(cfg).ranked(diaper)[0]["preco"], 42.9, "na tela, o tamanho que há")
        self.assertEqual(price_drop.below_average(cfg)[0], [], "nenhum aviso")
        price_history.note_prices()
        self.assertEqual(S.read_json(price_history.DAY_PRICES, {})["fralda"]["dias"][S.dates.today_br()][:2], [89.0, "Amazon"], "o histórico segue no tamanho de sempre")
        self.assertEqual(generics._medicine_prices(cfg, S.read_json(S.settings.OFFERS, {})), {"fralda": {"onli-amazon": (89, "Amazon")}})


class SameAsTheScreen(Scenario):
    """O servidor e a tela, com a função de verdade dos dois lados: a mesma loja, na mesma ordem, e o mesmo centavo."""
    HOUSES, ITEMS = 12, 100

    def setUp(self):
        super().setUp()
        rnd, S = random.Random(20261102), self.S
        S.tastes.home_tastes = lambda cfg, already=False: {"amados": [], "odiados": [{"tipo": "marca", "nome": "Rex"}]}
        self.houses = []
        for _ in range(self.HOUSES):
            cfg, of, similar = drawn_house(rnd, self.ITEMS)
            self.houses.append({"cfg": cfg, "of": S.without_disliked(of, cfg), "similar": similar})
        r = subprocess.run(["node", os.path.join(HERE, "same-bill.mjs")], input=json.dumps(self.houses), capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.screen = json.loads(r.stdout)

    def each_house(self):
        for house, screen in zip(self.houses, self.screen):
            self.S.write_json(self.S.loose.SIMILAR, house["similar"])
            yield house["cfg"], house["of"], screen

    def test_a_mesma_loja_e_o_mesmo_centavo(self):
        seen, n_similar, n_tie = 0, 0, 0
        for cfg, of, screen in self.each_house():
            for i, j in zip(self.S.list_data(cfg, of)[0], screen, strict=True):
                n = i["quantidade"]
                mine = [[p["loja"], round(p.get("total") or p["preco"] * n, 2), self.S.unit_price(p, n), bool(p.get("parecido"))] for p in i["precos"] if not p.get("a_parte")]
                self.assertEqual((i["produto"], n, mine), (j["produto"], j["n"], j["precos"]))
                best = i["mais_barato"]
                self.assertEqual(best and best["loja"], j["certos"][0][0] if j["certos"] else None, i["produto"])
                seen += bool(best)
                n_similar += any(p[3] for p in j["precos"])
                n_tie += len(j["certos"]) > 1 and j["certos"][0][1] == j["certos"][1][1]
        self.assertGreater(seen, 800, "o sorteio tem de ter o que comparar")
        self.assertGreater(min(n_similar, n_tie), 30, f"e os casos que já deram errado: {n_similar} com Parecido, {n_tie} empates")

    def test_o_total_de_cada_loja(self):
        """O Roteiro da IA, a Conversa e o sensor: a soma do que a tela diz de cada item na loja."""
        for cfg, of, screen in self.each_house():
            stores = {}
            for j in screen:
                for name, total, _, _ in j["rua"]:
                    t = stores.setdefault(name, [0, 0])
                    t[0], t[1] = t[0] + 1, round(t[1] + total, 2)
            order, _, _, info = self.S.totals_by_store(cfg, of)
            self.assertEqual({info[r]["nome"]: [t["itens"], t["total"]] for r, t in order}, stores)
