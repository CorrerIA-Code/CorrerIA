"""O que a casa ama e o que odeia, lido do /api/integracao/consumiveis do InventarIA. Os amados ganham o coração, o porquê e a conta do preço na
lista; os odiados nunca são sugeridos (os preços, os tamanhos, os similares, as promoções, a busca, a Conversa e as ferramentas). Uma casa
inventada: as marcas Rex, Zeta e Ômega."""
import json
import threading
import time
import urllib.request
from unittest import mock

from support import Scenario, category
from test_api_flows import Server
from test_purchases import InventariaFalso

TASTES = [
    {"nome": "Sabonete Rex Aveia", "categoria": "Higiene", "gosto": "amei", "porque": "Não resseca a pele"},
    {"nome": "Detergente Beta", "categoria": "Limpeza", "gosto": "odiei", "porque": "Cheiro forte"},
    {"nome": "Sabonete Rex Aveia", "gosto": "amei"},  # repetido: fica o primeiro
    {"nome": "", "gosto": "amei"}, {"nome": "Leite", "gosto": "talvez"}, "x",
]
DISLIKED = [{"tipo": "marca", "nome": "Zeta", "porque": "Mancha a roupa"}, {"tipo": "produto", "nome": "Amaciante Ômega"},
           {"tipo": "outro", "nome": "Nada"}, {"tipo": "marca", "nome": "Detergente Beta"}]


def home(**kw):
    return dict({"cep": "01001000", "raio_km": 2, "categorias": ["mercados"], "repor": {"inventario": True},
                 "lista": [{"produto": "Sabonete", "compras": []}, {"produto": "Sabão em pó", "compras": []},
                           {"produto": "Sabão em pó Zeta", "compras": []}]}, **kw)


def offers():
    return {"categorias": [category("mercados", [("merc-a", "Mercado A", 1.0), ("merc-b", "Mercado B", 1.5), ("merc-c", "Mercado C", 2.0)],
                                     offers=[{"id": "o1", "rede": "merc-a", "produto": "Amaciante Ômega 2 L", "preco_oferta": 9},
                                              {"id": "o2", "rede": "merc-a", "produto": "Amaciante Alfa 2 L", "preco_oferta": 8}])],
            "lista": [{"produto": "Sabonete", "precos": {"merc-a": {"preco": 5.0, "obs": "Sabonete Rex Aveia 90 g"},
                                                         "merc-b": {"preco": 3.5, "obs": "Sabonete Gama 90 g"}, "merc-c": 4.0}},
                      {"produto": "Sabão em pó", "precos": {"merc-a": {"preco": 10.0, "obs": "Sabão em pó Zeta 1 kg"},
                                                            "merc-b": {"preco": 12.0, "obs": "Sabão em pó Alfa 1 kg"}},
                       "tamanhos": [{"rede": "merc-a", "embalagem": "Zeta 2 kg", "preco": 18}, {"rede": "merc-b", "embalagem": "Alfa 2 kg", "preco": 20}],
                       "similares": [{"rede": "merc-b", "nome": "Detergente Beta 500 ml", "preco": 3}, {"rede": "merc-b", "nome": "Lava-roupas Alfa", "preco": 15}]},
                      {"produto": "Sabão em pó Zeta", "precos": {"merc-a": {"preco": 10.0, "obs": "Sabão em pó Zeta 1 kg"}}}]}


class Tastes(Scenario):
    def setUp(self):
        super().setUp()
        self.inv = InventariaFalso([])
        self.inv.extra = {"gostos": TASTES, "odiados": DISLIKED}
        self.inv.turns_on(self.S)
        self.addCleanup(self.inv.closes)

    def test_os_gostos_limpos_do_inventaria(self):
        self.config(**home())
        g = self.S.home_tastes(wait=True)
        self.assertEqual(g["amados"], [{"nome": "Sabonete Rex Aveia", "porque": "Não resseca a pele", "categoria": "Higiene"}])
        self.assertEqual(g["odiados"], [{"tipo": "produto", "nome": "Detergente Beta", "porque": "Cheiro forte"},
                                        {"tipo": "marca", "nome": "Zeta", "porque": "Mancha a roupa"},
                                        {"tipo": "produto", "nome": "Amaciante Ômega"}],
                         "o tipo que não vale sai; a marca com o nome de um produto já odiado não repete")
        self.config(**home(repor={"inventario": False}))
        self.assertEqual(self.S.home_tastes(), self.S.NO_TASTES, "com os Consumíveis do InventarIA desligados, nada")
        self.assertEqual(self.S.home_tastes(already=True), self.S.NO_TASTES, "e nada a esperar")

    def test_o_nome_comprido_e_a_lista_comprida_valem_inteiros(self):
        """Com 80 letras, a última palavra vinha pela metade; e do 201º odiado em diante, nenhum valia."""
        long = "Ração Seca Bom Bicho para Gatos Adultos Castrados Sabor Salmão com Arroz Integral e Vegetais 10,1 kg"
        self.inv.extra = {"gostos": [], "odiados": [{"tipo": "marca", "nome": f"Marca {i}"} for i in range(230)] + [{"tipo": "produto", "nome": long}]}
        self.config(**home())
        od = self.S.home_tastes(wait=True)["odiados"]
        self.assertEqual(len(od), 231)
        self.assertEqual(self.S.disliked_at(long, od)["nome"], long)
        self.assertIn("a marca Marca 229; " + long, self.S.chat_context("lista"), "a Conversa nunca sugere nenhum deles: só os 30 primeiros iam para a IA")

    def test_a_abertura_da_pagina_nao_espera_o_inventaria(self):
        """O InventarIA que aceita a conexão e não responde segurava o api/estado por até 12 segundos."""
        S, release, times = self.S, threading.Event(), []
        self.config(**home())
        for_real = S.consumiveis_inventaria

        def slow():
            times.append(1)
            release.wait(10)
            return for_real()
        with mock.patch.object(S, "consumiveis_inventaria", slow):
            t = time.time()
            self.assertIsNone(S.home_tastes(already=True), "ainda não veio")
            self.assertIsNone(S.home_tastes(already=True))
            self.assertLess(time.time() - t, 2)
            self.waits(lambda: times)
            self.assertEqual(len(times), 1, "uma leitura só, em segundo plano")
            release.set()
            g = self.waits(lambda: S.home_tastes(already=True))
        self.assertEqual([a["nome"] for a in g["amados"]], ["Sabonete Rex Aveia"])

    def test_a_leitura_que_falha_nao_trava_as_proximas(self):
        S = self.S
        self.config(**home())
        with mock.patch.object(S, "consumiveis_inventaria", side_effect=RuntimeError("x")):
            with self.assertRaises(RuntimeError):
                S.home_tastes()
        self.assertFalse(S.TASTES["lendo"])
        self.assertEqual(S.home_tastes(already=True), S.NO_TASTES, "até a leitura seguinte, sem amados nem odiados")

    def test_os_odiados_nunca_sao_sugeridos(self):
        self.config(**home())
        of = offers()
        self.offers(of)
        s = self.S.without_disliked(self.S.read_json(self.S.OFFERS), self.S.load_config())
        l = {i["produto"]: i for i in s["lista"]}
        self.assertEqual(sorted(l["Sabão em pó"]["precos"]), ["merc-b"], "o preço da marca odiada sai")
        self.assertEqual([t["embalagem"] for t in l["Sabão em pó"]["tamanhos"]], ["Alfa 2 kg"])
        self.assertEqual([t["nome"] for t in l["Sabão em pó"]["similares"]], ["Lava-roupas Alfa"])
        self.assertEqual(sorted(l["Sabonete"]["precos"]), ["merc-a", "merc-b", "merc-c"], "o preço sem o nome fica")
        self.assertEqual(sorted(l["Sabão em pó Zeta"]["precos"]), ["merc-a"], "a marca escrita no próprio item: a pessoa pediu")
        self.assertEqual([o["id"] for o in s["categorias"][0]["ofertas"]], ["o2"], "a promoção do produto odiado sai")
        self.assertEqual(self.S.read_json(self.S.OFFERS), of, "o ofertas.json não muda")
        self.assertIs(self.S.without_disliked(None, tastes=self.S.NO_TASTES), None)
        # a busca não traz; a Conversa sabe dos dois
        # a Zeta fica de fora do «Não traga»: o Sabão em pó Zeta da lista pede ela
        self.assertIn("Não traga: o produto Detergente Beta, o produto Amaciante Ômega.", self.S.focused_instructions(self.S.load_config(), ["Sabonete"], ["mercados"]))
        ctx = self.S.chat_context("lista")
        self.assertIn("Vocês amam: Sabonete Rex Aveia (Não resseca a pele).", ctx)
        self.assertIn("Nunca sugira (odiados): Detergente Beta; a marca Zeta; Amaciante Ômega.", ctx)
        self.assertNotIn("Zeta 1 kg", ctx.split("Lista de compras")[1].split("Sabão em pó Zeta")[0], "o preço odiado não vai à IA")

    def test_the_search_takes_the_next_cheapest(self):
        """O mais barato da loja era um odiado: o preço dele entrava, ou saía depois e o item ficava sem preço, com outros na mesma loja."""
        S = self.S
        self.config(**dict(home(), lista=[{"produto": "Amaciante", "compras": []}]))

        def found(name, price, short=None):
            return {"nome": name, "curto": short, "preco": price, "de": None, "tam": (2, "L"), "link": ""}
        omega, alfa = found("Amaciante Concentrado Ômega 2 L", 7.0, "Confort 2 L"), found("Amaciante Concentrado Alfa 2 L", 8.0, "Alfa 2 L")
        prices = S.build_item("Amaciante", {"Mercado A": [omega, alfa], "Mercado B": [omega]})[0]["precos"]
        self.assertEqual([(p["rede"], p["preco"]) for p in prices], [("Mercado A", 8.0), ("Mercado B", 7.0)], "na loja só com o odiado, ele vem com o nome")
        _, found_list = S.normalize("mercados", {"lojas": [{"nome": "Mercado A", "distancia_km": 1}, {"nome": "Mercado B", "distancia_km": 1}], "lista": [
            {"produto": "Amaciante", "precos": prices}]}, S.load_config())
        saved = found_list["Amaciante"]["precos"]
        self.assertEqual(sorted(v["nome"] for v in saved.values()), [alfa["nome"], omega["nome"]], "o nome inteiro fica guardado, com a marca e o tamanho")
        alive = S.without_disliked({"lista": [{"produto": "Amaciante", "precos": saved}]}, S.load_config())["lista"][0]
        self.assertEqual([v["preco"] for v in alive["precos"].values()], [8.0])
        self.assertNotIn("so_odiado", alive)

    def test_only_the_hated_one(self):
        """O preço de antes só diz a marca e o tamanho: com o nome do item, é reconhecido; e o item diz por que ficou sem preço."""
        S = self.S
        self.config(**dict(home(), lista=[{"produto": "Detergente", "compras": []}, {"produto": "Sabonete", "compras": []}]))
        of = dict(offers(), lista=[{"produto": "Detergente", "precos": {"merc-a": {"preco": 2.0, "obs": "Beta 500 ml"}, "merc-b": {"preco": 2.5, "obs": "Beta 500 ml"}}},
                                   {"produto": "Sabonete", "precos": {"merc-a": {"preco": 3.0, "obs": "Gama 90 g"}}}])
        self.offers(of)
        cfg = S.load_config()
        l = {i["produto"]: i for i in S.without_disliked(of, cfg)["lista"]}
        self.assertEqual((l["Detergente"]["precos"], l["Detergente"]["so_odiado"]), ({}, "Detergente Beta"))
        self.assertNotIn("so_odiado", l["Sabonete"])
        why = "só achei Detergente Beta, que está nos odiados"
        self.assertIn(why, S.chat_context("lista"))
        self.assertIn(why, S._tool_list({}, cfg, S.without_disliked(of, cfg)))
        self.assertIn(f"Detergente está na lista, mas {why}.", S._tool_price({"produto": "Detergente"}, cfg, S.without_disliked(of, cfg)))

    def test_os_sensores_do_home_assistant_tambem_nao(self):
        """O sensor da oferta ligava, e a automação avisava, por um produto que a casa odeia; e a melhor loja somava o preço dele."""
        S = self.S
        self.config(**dict(home(), lista=[{"produto": "Amaciante", "compras": []}, {"produto": "Sabão em pó", "compras": []}]))
        self.offers(offers())
        e = S.list_states()
        self.assertEqual([o["produto"] for o in e["binary_sensor.economia_oferta"]["attributes"]["ofertas"]], ["Amaciante Alfa 2 L"], "sem o Amaciante Ômega")
        best = e["sensor.economia_melhor_loja"]
        self.assertEqual((best["state"], best["attributes"]["total"]), ("Mercado B", 12.0), "o do Mercado A é o Zeta, odiado")

    def test_o_amado_de_cada_item(self):
        self.config(**home())
        cfg = self.S.load_config()
        am = self.S.list_loved(cfg, offers())
        self.assertEqual(am, {"Sabonete": {"nome": "Sabonete Rex Aveia", "porque": "Não resseca a pele", "redes": ["merc-a"]}},
                         "o item parecido com o amado, e as lojas cujo preço é ele")
        self.assertEqual(self.S.list_loved(cfg, {}), {"Sabonete": {"nome": "Sabonete Rex Aveia", "porque": "Não resseca a pele", "redes": []}}, "sem preço: o coração e o porquê")
        self.assertEqual(self.S.list_loved(cfg, offers(), tastes=self.S.NO_TASTES), {})
        # o que a IA e o CorrerIA leem da lista: o amado, com a loja e o preço dele
        items, _ = self.S.list_data(cfg, offers())
        am = {i["produto"]: i.get("amado") for i in items}
        self.assertEqual(am["Sabonete"]["nome"], "Sabonete Rex Aveia")
        self.assertEqual((am["Sabonete"]["porque"], am["Sabonete"]["preco"]), ("Não resseca a pele", 5.0))
        self.assertIsNone(am["Sabão em pó"])
        self.assertEqual(am["Sabonete"]["loja"], "Mercado A")
        self.offers(offers())
        self.assertIn("vocês amam Sabonete Rex Aveia (Não resseca a pele), R$ 5,00 no Mercado A", self.S.chat_context("lista"))


class TastesViaAPI(Server):
    @classmethod
    def prepares(cls):
        cls.inv = InventariaFalso([])
        cls.inv.extra = {"gostos": TASTES, "odiados": DISLIKED}
        cls.inv.turns_on(cls.S)
        cls.S.write_config(home())
        cls.S.write_json(cls.S.OFFERS, offers())

    @classmethod
    def tearDownClass(cls):
        cls.inv.closes()
        super().tearDownClass()

    def get(self, full_path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{full_path}", timeout=10) as r:
            return json.loads(r.read())

    def test_a_tela_recebe_os_amados_e_as_ofertas_sem_os_odiados(self):
        g = self.get("/api/gostos")
        self.assertEqual([a["nome"] for a in g["amados"]], ["Sabonete Rex Aveia"])
        e = self.get("/api/estado")
        self.assertEqual(e["amados"]["Sabonete"]["redes"], ["merc-a"])
        l = {i["produto"]: i for i in e["ofertas"]["lista"]}
        self.assertEqual(sorted(l["Sabão em pó"]["precos"]), ["merc-b"])
