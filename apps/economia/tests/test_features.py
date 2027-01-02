"""A revisão das configurações: a Shopee desmarcada não consulta a API, os Folhetos nas opções do CorrerIA, a lista de ferramentas pelas chaves, os
`recursos` no correria.json e o aviso do InventarIA que não compartilha."""
import json
import os

from support import Scenario
from test_api_flows import Server

def read(file):
    with open(file, encoding="utf-8") as f:
        return json.load(f)


SHOPEE = {"data": {"productOfferV2": {"nodes": [
    {"productName": "Leite Integral Vaca Feliz 1L", "priceMin": "5.20", "ratingStar": "4.8", "productLink": "https://shopee.com.br/leite"}]}}}


class Shopee(Scenario):
    def test_desmarcada_nao_consulta(self):
        S = self.S
        S.write_secrets({"shopee": {"app_id": "1", "secret": "s"}})
        self.stores.route_list["/shopee"] = lambda p: SHOPEE
        cfg = self.config(categorias=["online"], lista=[{"produto": "Leite"}], online={"marketplaces": ["mercadolivre", "amazon"]})
        self.assertEqual(S.search_shopee(cfg, ["Leite"]), [])
        self.assertEqual(self.stores.requests_of("/shopee"), [], "nenhuma consulta à Shopee")
        self.assertFalse(S.features(cfg)["shopee"])
        cfg = self.config(categorias=["online"], lista=[{"produto": "Leite"}], online={"marketplaces": ["shopee"]})
        self.assertEqual(len(S.search_shopee(cfg, ["Leite"])), 1)
        self.assertTrue(self.stores.requests_of("/shopee"))
        self.assertEqual(S.online_mkts(cfg), [], "marcada e pela API: a IA não procura nela")


class Options(Scenario):
    def test_os_folhetos_nas_opcoes_do_correria(self):
        S = self.S
        cfg = self.config()
        self.assertIs(json.loads(S._tool_options({}, cfg, {}))["folhetos"], True)
        S._tool_change_options({"folhetos": False}, cfg, {})
        self.assertIs(cfg["opcoes"]["folhetos"], False)
        self.assertIs(json.loads(S._tool_options({}, cfg, {}))["folhetos"], False)
        with self.assertRaises(S.ToolError):
            S._tool_change_options({"folhetos": "sim"}, cfg, {})
        schema = next(f for f in S.CORRERIA_TOOLS if f["nome"] == "mudar_opcoes")["entrada"]["properties"]
        self.assertEqual(schema["folhetos"], {"type": "boolean"})

    def test_a_chave_desligada_de_antes_nao_esconde_as_listas(self):
        """A chave Listas saiu: há listas prontas quando a casa tem uma, e o item sem nenhuma vai para a padrão."""
        S = self.S
        lists = [{"id": "festa-1", "nome": "Festa", "comprados": ["Carvão"], "padrao": True}, {"id": "semanal", "nome": "Semanal", "comprados": []}]
        for args in ({"novo_nome": "Churrasco"}, {"recomecar": True}, {"apagar": True}):
            self.config(listas=json.loads(json.dumps(lists)), opcoes={"listas": False}, lista=[{"produto": "Carvão"}])
            cfg = S.load_config()
            self.assertEqual((cfg["opcoes"]["listas"], cfg["lista"][0]["listas"]), (True, ["festa-1"]))
            self.assertTrue(S._tool_edit_list({"lista": "Festa", **args}, cfg, {})[0].startswith("Lista "))

    def test_a_lista_de_ferramentas_pelas_chaves(self):
        S = self.S
        names = lambda cfg: [f["nome"] for f in S.enabled_tools(cfg)]  # noqa: E731
        every_one = [f["nome"] for f in S.CORRERIA_TOOLS]
        cfg = self.config(postos=True, correria=True, listas=[{"id": "s", "nome": "Semanal"}])  # O Esse preço está bom? vai com o Usar IA
        self.assertEqual(names(cfg), [n for n in every_one if n != "reclame_aqui"], "1.153.0: o Reclame Aqui vem com a chave do SerpApi")
        S.write_secrets({"serpapi": {"key": "chave-inventada"}})
        self.assertEqual(names(cfg), every_one)
        S.write_secrets({"serpapi": {}})
        without = names(self.config(postos=False, usar_ia=False, listas=[]))
        self.assertFalse({"combustivel", "abastecimentos", "abasteci", "apagar_abastecimento"} & set(without), "sem os Postos")
        self.assertNotIn("ler_arquivo", without)
        self.assertNotIn("avaliar_produto", without, "1.111.0: o Avaliar é da IA")
        self.assertNotIn("preco_bom", without, "1.118.0: só com o Esse preço está bom? ligado (1.125.0: o Usar IA)")
        self.assertEqual(len(without), len(every_one) - 9)
        self.assertEqual({"nova_lista", "editar_lista"} & set(without), {"nova_lista"}, "sem lista pronta nenhuma, só criar")
        desc = next(f for f in S.enabled_tools(self.config(postos=False)) if f["nome"] == "mudar_opcoes")["descricao"]
        self.assertNotIn("economia_combustivel", desc)
        self.assertIn("economia_combustivel", next(f for f in S.CORRERIA_TOOLS if f["nome"] == "mudar_opcoes")["descricao"], "a lista fixa fica")
        self.assertIn(" e online", S.correria_instructions(self.config(categorias=["mercados", "online"])))
        self.assertNotIn(" e online", S.correria_instructions(self.config(categorias=["mercados"])))


class Route(Server):
    def test_a_rota_das_ferramentas(self):
        self.config(correria=True, postos=False, usar_ia=False, categorias=["mercados"])
        with open(os.path.join(self.folder, "share", "correria.json"), encoding="utf-8") as f:
            file = json.load(f)
        self.assertEqual(file["recursos"], {"online": False, "shopee": False, "postos": False, "repor": False, "folhetos": True, "ia": False, "listas": False, "preco_bom": False, "reclame_aqui": False})
        st, d = self.asks("GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer " + file["chave"], "X-App": "CorrerIA"})
        self.assertEqual(st, 200)
        names = [f["nome"] for f in d["ferramentas"]]
        self.assertNotIn("combustivel", names)
        self.assertNotIn("ler_arquivo", names)
        self.assertNotIn(" e online", d["instrucoes"])

    def test_os_recursos_no_correria_json(self):
        S = self.S
        cfg = self.config(correria=True, postos=False, categorias=["mercados"], repor={"inventario": True})
        S.publish_to_correria(cfg)
        d = read(S.CORRERIA_FILE)
        self.assertEqual(d["recursos"], {"online": False, "shopee": False, "postos": False, "repor": True, "folhetos": True, "ia": True, "listas": False, "preco_bom": True, "reclame_aqui": False})
        cfg = self.config(correria=True, postos=True, categorias=["mercados", "online"], opcoes={"folhetos": False}, usar_ia=False)
        S.correria_check(cfg)
        d = read(S.CORRERIA_FILE)
        self.assertEqual(d["recursos"], {"online": True, "shopee": False, "postos": True, "repor": False, "folhetos": False, "ia": False, "listas": False, "preco_bom": False, "reclame_aqui": False})
        os.remove(S.CORRERIA_FILE)
        S.correria_check(cfg)
        self.assertFalse(os.path.exists(S.CORRERIA_FILE), "nada mudou: não grava de novo")

    def test_o_inventaria_que_nao_compartilha(self):
        S = self.S
        cfg = self.config(repor={"inventario": True}, lista=[{"produto": "Leite"}])
        self.assertEqual(S.item_brands("Leite", cfg)["aviso_gostos"], "O InventarIA não está nesta casa.")
        self.assertNotIn("aviso_gostos", S.item_brands("Leite", self.config(lista=[{"produto": "Leite"}])), "desligado aqui: nada a dizer")
