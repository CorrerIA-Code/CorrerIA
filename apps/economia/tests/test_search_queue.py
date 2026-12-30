"""A fila das buscas e o estado de cada item.

Nada é recusado: o que não começa agora espera na fila, cada item tem o seu estado (fila, buscando,
pronto, erro), a busca presa solta a vez depois do tempo dela, e «não achei» só quando alguma loja respondeu. E o
item que a loja escreve de outro jeito é achado pela busca mais solta e fica «parecido». Produtos inventados; as lojas são as falsas
(apoio.LojasFalsas)."""
import threading
import time

from support import Scenario, prod

ITEM_LIST = [{"produto": "Café Sol 500 g"}, {"produto": "Sabão Coral 1 kg"}, {"produto": "Ração Rex 2 kg"}]


class Base(Scenario):
    def setUp(self):
        super().setUp()
        self.stores.catalog["giassi"] = [prod("Café Sol Tradicional 500g", 19.90, "Mercearia/Café"),
                                         prod("Sabão em Pó Coral 1kg", 12.50, "Limpeza/Roupa")]
        self.stores.catalog["angeloni"] = [prod("Café Sol Tradicional 500g", 18.90, "Mercearia/Café", link="/cafe-sol-ang/p")]
        self.config(lista=ITEM_LIST, usar_ia=False)
        self.addCleanup(self.S.QUEUE.clear)

    def item_list(self):
        return {i["produto"]: i for i in (self.S.read_json(self.S.OFFERS) or {}).get("lista") or []}

    def items(self):
        return self.S.search_state()["itens"]


class Queue(Base):
    def test_duas_buscas_de_item_terminam_cada_uma_com_o_seu_preco(self):
        S = self.S
        release, original = threading.Event(), S.search_scripts

        def holds(cfg, cats, items, **kw):
            if "Café Sol 500 g" in items:
                release.wait(10)  # a primeira fica rodando enquanto a pessoa toca no segundo item
            return original(cfg, cats, items, **kw)
        S.search_scripts = holds
        self.assertEqual(S.request_search("itens", ["Café Sol 500 g"]), {"Café Sol 500 g": {"estado": "buscando", "msg": ""}})
        self.assertEqual(S.request_search("itens", ["Sabão Coral 1 kg"]), {"Sabão Coral 1 kg": {"estado": "fila", "msg": ""}},
                         "o segundo espera na fila; não para o primeiro")
        self.assertEqual(S.request_search("itens", ["Café Sol 500 g"]), {"Café Sol 500 g": {"estado": "buscando", "msg": ""}},
                         "tocar de novo no que está buscando só diz o andamento")
        st = S.search_state()
        self.assertEqual((st["rodando"], st["tipo"]), (True, "itens"))
        self.assertNotIn("expira", st)
        release.set()
        self.waits(lambda: all(e["estado"] == "pronto" for e in self.items().values()) and len(self.items()) == 2, 15)
        self.assertEqual(self.items(), {"Café Sol 500 g": {"estado": "pronto", "msg": ""}, "Sabão Coral 1 kg": {"estado": "pronto", "msg": ""}})
        item_list = self.item_list()
        self.assertEqual({k: S.total_value(v) for k, v in item_list["Café Sol 500 g"]["precos"].items()}, {"merc-giassi": 19.9, "merc-angeloni": 18.9})
        self.assertEqual({k: S.total_value(v) for k, v in item_list["Sabão Coral 1 kg"]["precos"].items()}, {"merc-giassi": 12.5},
                         "cada um com o seu preço")
        self.waits(lambda: not S.search_state()["rodando"])

    def test_a_busca_presa_solta_a_vez_depois_do_tempo(self):
        S = self.S
        never = threading.Event()
        self.addCleanup(never.set)
        S.fetch = lambda: never.wait(10)  # uma busca que nunca termina (e nunca solta a vez)
        self.assertEqual(S.request_search("tudo"), "agora")
        self.assertEqual(S.request_search("itens", ["Ração Rex 2 kg"])["Ração Rex 2 kg"]["estado"], "fila")
        S.SEARCH["expira"] = time.time() - 1  # passou do tempo
        self.waits(lambda: self.items().get("Ração Rex 2 kg", {}).get("estado") == "pronto", 15)
        self.assertEqual(self.items()["Ração Rex 2 kg"]["msg"], "Não achei preço. Tente com marca e tamanho.",
                         "as lojas responderam e não têm: aí sim, não achei")
        self.assertIn("a busca (tudo) passou do tempo sem terminar: solta a vez", self.log)
        # a busca presa, quando enfim acaba, não solta a vez da outra
        occasion = S.SEARCH["vez"]
        S._release(occasion - 5)
        self.assertEqual(S.SEARCH["vez"], occasion)

    def test_o_item_que_estava_buscando_quando_expirou_vira_erro(self):
        S = self.S
        S.SEARCH_ITEMS["cafe sol 500 g"] = {"nome": "Café Sol 500 g", "estado": "buscando", "msg": "", "em": time.time()}
        S.SEARCH.update(rodando=True, tipo="itens", expira=time.time() - 1)
        self.assertEqual(self.items()["Café Sol 500 g"], {"estado": "erro", "msg": S.DID_NOT_REPLY})
        self.assertEqual(S.SEARCH["erro"], "A busca demorou demais e parou. Tente de novo.")
        # o pronto e o erro somem depois de um tempo
        S.SEARCH_ITEMS["cafe sol 500 g"]["em"] = time.time() - S.ITEM_GUARD - 1
        self.assertEqual(self.items(), {})

    def test_comparar_e_buscar_tudo_entram_na_fila_na_ordem(self):
        S = self.S
        done_list, release = [], threading.Event()
        self.addCleanup(release.set)

        def everything():
            occasion = S.SEARCH["vez"]
            done_list.append("tudo")
            release.wait(10)
            S._release(occasion)

        def compare(oid):
            occasion = S.SEARCH["vez"]
            done_list.append(oid)
            done_list.append(S.search_state()["comparando"])  # a oferta que está rodando
            S._release(occasion)
        S.fetch, S.compare_offer = everything, compare
        self.assertEqual(S.request_search("tudo"), "agora")
        self.assertEqual(S.request_search("comparar", "o-1"), "fila")
        self.assertEqual(S.request_search("comparar", "o-1"), "fila", "o mesmo pedido não entra duas vezes")
        self.assertEqual(S.request_search("tudo"), "fila")
        self.assertEqual(S.search_state()["fila"], 2)
        self.assertEqual(S.search_state()["comparando"], ["o-1"], "a oferta na fila")
        self.assertEqual(S.search_state()["tudo"], "buscando")
        release.set()
        self.waits(lambda: done_list == ["tudo", "o-1", ["o-1"], "tudo"] and not S.SEARCH["rodando"])
        self.assertEqual((S.search_state()["fila"], S.search_state()["tudo"]), (0, ""))


class NoResponse(Base):
    def test_as_lojas_nao_responderam_nao_e_nao_achei(self):
        S = self.S
        S.VTEX_TEST = "http://127.0.0.1:9"  # os sites das lojas fora do ar
        S.search_items(["Café Sol 500 g"])
        self.assertEqual(S.SEARCH["erro"], S.DID_NOT_REPLY)
        self.assertNotIn("Café Sol 500 g", self.item_list(), "nada gravado como «sem preço»")

    def test_sem_os_sites_e_sem_a_ia(self):
        S, ha = self.S, self.ha
        from fake_ha import Err
        self.config(lista=ITEM_LIST)
        S.VTEX_TEST = "http://127.0.0.1:9"
        ha.ai_answers("os itens sem preço", Err(500, "boom"))
        S.search_items(["Café Sol 500 g"])
        self.assertTrue(S.SEARCH["erro"].startswith("As lojas não responderam, e a IA "), S.SEARCH["erro"])

    def test_o_erro_fica_so_no_item_dele(self):
        S = self.S
        S.VTEX_TEST = "http://127.0.0.1:9"
        S.request_search("itens", ["Café Sol 500 g"])
        self.waits(lambda: self.items().get("Café Sol 500 g", {}).get("estado") == "erro", 15)
        S.VTEX_TEST = self.stores.base + "/"
        S.request_search("itens", ["Sabão Coral 1 kg"])
        self.waits(lambda: self.items().get("Sabão Coral 1 kg", {}).get("estado") == "pronto", 15)
        self.assertEqual(self.items(), {"Café Sol 500 g": {"estado": "erro", "msg": S.DID_NOT_REPLY},
                                        "Sabão Coral 1 kg": {"estado": "pronto", "msg": ""}})


class Similar(Base):
    def test_a_loja_escreve_de_outro_jeito(self):
        """O tipo do item não é o da loja ("Sabão em pó para lava-louças" contra "Detergente em Pó para Lava-Louças"):
        nada pelo nome inteiro; a busca mais solta acha, e o preço fica marcado como parecido nessa loja."""
        S = self.S
        S.vocab()["marcas"].add("brilhex")
        self.stores.catalog["giassi"] = [prod("Detergente em Pó para Lava-Louças Brilhex 1kg", 39.90, "Limpeza/Lava-Louças"),
                                         prod("Sabão em Barra Coral 5un", 9.90, "Limpeza/Roupa")]
        self.stores.catalog["angeloni"] = [prod("Sabão em Pó para Lava-Louças Brilhex 1kg", 41.90, "Limpeza/Lava-Louças", link="/lava-ang/p")]
        item = "Sabão em pó para lava louças Brilhex 1kg"
        self.config(lista=[{"produto": item}], usar_ia=False)
        S.search_items([item])
        self.assertIsNone(S.SEARCH["erro"])
        price_values = {k: S.total_value(v) for k, v in self.item_list()[item]["precos"].items()}
        self.assertEqual(price_values, {"merc-giassi": 39.9, "merc-angeloni": 41.9})
        self.assertEqual(S.read_json(S.SIMILAR), {S.norm(item): ["Giassi"]}, "só o da loja que escreve de outro jeito")
        self.assertTrue(any("nada pelo nome; parecido por" in m for m in self.log))
        self.assertEqual(self.item_list()[item].get("similares") or [], [], "o parecido não vira similar")

    def test_os_termos_cada_vez_mais_soltos(self):
        S = self.S
        S.vocab()["marcas"].add("brilhex")
        self.assertEqual(S.relaxed_terms("Detergente em pó Brilhex 3 em 1 com secante pote 1 kg"), [
            ("Detergente em pó Brilhex com secante", ["brilhex"]),  # sem o tamanho e a embalagem
            ("Detergente em pó Brilhex", ["brilhex"]),  # a marca e o tipo
            ("Detergente em pó", [])])  # só o tipo
        self.assertEqual(S.relaxed_terms("Café"), [], "uma palavra: nada mais solto")

    def test_o_casamento_solto(self):
        S = self.S
        names = ["Detergente em Pó Lava-Louças Brilhex 1kg", "Lava Roupas em Pó Brilhex 1kg", "Leite em Pó Integral 400g"]
        self.assertEqual(S.home_loose("pó lava louças", names), [True, False, False],
                         "lava-roupas não é lava-louças; leite em pó também não")
        self.assertEqual(S.home_loose("sabão em pó para lava louças", names[:1]), [True], "o tipo pode ser outro")
        self.assertEqual(S.home_loose("sabão lava", names[:1]), [False], "com menos de 3 palavras, todas")
        self.assertEqual(S.home_loose("pó lava louças brilhex", names, ["brilhex"]), [True, False, False])
        self.assertEqual(S.home_loose("pó lava louças", ["Detergente em Pó Lavagem Louças"]), [False], "lavagem não é lava")
        self.assertEqual(S.home_loose("leite em pó", ["Leite em Pó Integral 400g"], item="Leite em pó sem lactose"), [False],
                         "a restrição do item nunca fica de fora")
        self.assertEqual(S.home_loose("sabão", ["Sabão em Barra"]), [True])

    def test_o_nome_certo_tira_a_marca_de_parecido(self):
        S = self.S
        S.write_json(S.SIMILAR, {"cafe sol 500 g": ["Giassi", "Angeloni"], "outro": ["Giassi"]})
        S.store_similar({"Café Sol 500 g": {"Giassi": False, "Angeloni": True}, "Outro": {"Giassi": False}})
        self.assertEqual(S.read_json(S.SIMILAR), {"cafe sol 500 g": ["Angeloni"]})
        S.store_similar({})
        self.assertEqual(S.read_json(S.SIMILAR), {"cafe sol 500 g": ["Angeloni"]})
