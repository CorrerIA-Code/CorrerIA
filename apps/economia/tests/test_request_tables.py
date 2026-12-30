"""O que cabe num pedido ao Google e ao Brave, e a frase de cada erro da Shopee e do AliExpress: tudo vem de tabela. O número novo vale sem reiniciar, e a tabela que não
confere não entra. Serviços de mentira."""
import copy
import time
import unittest
from unittest import mock

from fake_tables import bundled
from support import Scenario
from test_api_routes import RouteList


class RequestTables(Scenario):
    def change(self, name, edit):
        """A tabela com uma mudança, valendo agora como a que desce da internet."""
        table = copy.deepcopy(bundled(name))
        edit(table["data"])
        tables = self.S.official_tables.TABLES
        tables.valid[name](table["data"])
        patch = mock.patch.object(tables, "data", lambda asked, real=tables.data: table["data"] if asked == name else real(asked))
        patch.start()
        self.addCleanup(patch.stop)

    def test_o_google_diz_quantos_lugares_e_paginas_cabem(self):
        S, asked = self.S, []

        def places(p):
            asked.append(p.json())
            return {"places": [{"displayName": {"text": f"Mercado {len(asked)}"}, "location": {"latitude": -23.5, "longitude": -46.6}, "types": ["supermarket"]}], "nextPageToken": "x"}
        self.stores.route_list["/google/nearby"] = self.stores.route_list["/google/texto"] = places
        S.google_stores(-23.5, -46.6, 1000, ["farmacias"], "k")
        S.google_scan(-23.5, -46.6, 1000, ["mercados"], "k")
        self.assertEqual((asked[0]["maxResultCount"], {a["pageSize"] for a in asked[1:]}, len(asked[1:])), (20, {20}, 3 * len(S.GOOGLE_SEARCH["mercados"])))
        asked.clear()
        self.change("google-limits", lambda d: (d["servicos"]["lojas_perto"].update(por_pedido=10), d["servicos"]["lojas_texto"].update(por_pedido=12, paginas=2)))
        S.google_stores(-23.5, -46.6, 1000, ["farmacias"], "k")
        S.google_scan(-23.5, -46.6, 1000, ["mercados"], "k")
        self.assertEqual((asked[0]["maxResultCount"], {a["pageSize"] for a in asked[1:]}, len(asked[1:])), (10, {12}, 2 * len(S.GOOGLE_SEARCH["mercados"])), "o Google baixou: a casa acompanha")

    def test_as_distancias_de_uma_cidade_grande_vao_no_que_cabe(self):
        S, asked = self.S, []
        S.write_secrets({"google": {"key": "k"}})
        places = {f"merc-{i}": (-23.5 + i / 1000, -46.6) for i in range(180)}

        def post(url, body, key, fields):
            asked.append(len(body["destinations"]))
            return [{"destinationIndex": i, "distanceMeters": 1000, "duration": "60s", "condition": "ROUTE_EXISTS"} for i in range(len(body["destinations"]))]
        with mock.patch.object(S, "_stores_with_place", lambda cfg, of: places), mock.patch.object(S, "home", lambda cfg=None: (-23.5, -46.6)), mock.patch.object(S, "_routes_post", post):
            self.assertEqual((len(S.store_routes({}, {})), asked), (180, [180]), "numa vez só")
            S.os.remove(S.ROUTES_FILE)
            self.change("google-limits", lambda d: d["servicos"]["distancias"].update(por_pedido=100))
            self.assertEqual([len(S.store_routes({}, {})) for _ in range(3)], [100, 180, 180])
            self.assertEqual(asked, [180, 100, 80])
            S.os.remove(S.ROUTES_FILE)
            with mock.patch.object(S.google_quota, "state", lambda kind: {"restam": 7}):
                self.assertEqual(len(S.store_routes({}, {})), 7, "perto do fim do mês, só o que ainda é grátis")

    def test_a_espera_do_brave_vem_da_tabela(self):
        S, waits = self.S, []
        stores = [{"nome": f"Mercado Lume{i}"} for i in range(3)]
        cfg = self.config(ia=False)
        with mock.patch.object(S, "brave_key", lambda: "k"), mock.patch.object(S, "site_via_brave", lambda *a: None), mock.patch.object(time, "sleep", waits.append):
            S.sites_by_ai(cfg, stores)
            self.assertEqual(waits, [1 / bundled("service-limits")["data"]["brave"]["por_segundo"]] * 3)
            waits.clear()
            self.change("service-limits", lambda d: d["brave"].update(por_segundo=2))
            S.sites_by_ai(cfg, stores, force=True)
        self.assertEqual(waits, [0.5] * 3)

    def test_o_codigo_novo_de_uma_loja_diz_o_que_fazer(self):
        S = self.S
        S.write_secrets({"shopee": {"app_id": "1", "secret": "s"}, "aliexpress": {"app_key": "1", "secret": "s"}})
        self.stores.route_list["/shopee"] = lambda p: {"errors": [{"message": "blocked", "extensions": {"code": 10099}}]}
        self.stores.route_list["/aliexpress"] = lambda p: {"error_response": {"code": "NewCode", "msg": "blocked"}}
        self.assertIn("Veja o motivo no Registro", S.testar_shopee()["msg"])
        self.assertIn("Veja o motivo no Registro", S.testar_aliexpress()["msg"])
        self.change("service-errors", lambda d: (d["shopee"].update({"10099": "A Shopee pausou a sua conta de afiliado."}), d["aliexpress"].update({"NewCode": "O AliExpress pausou a sua conta de afiliado."})))
        self.assertEqual([S.testar_shopee()["msg"], S.testar_aliexpress()["msg"]], ["A Shopee pausou a sua conta de afiliado.", "O AliExpress pausou a sua conta de afiliado."])

    def test_a_tabela_que_nao_confere_nao_entra(self):
        valid = self.S.official_tables.TABLES.valid
        for name, edits in (("google-limits", (lambda d: d["servicos"]["lojas_perto"].pop("por_pedido"), lambda d: d["servicos"]["rotas"].update(por_pedido="25"), lambda d: d["servicos"]["lojas_texto"].update(paginas=0),
                                               lambda d: d["servicos"]["distancias"].update(por_pedido=10**9))),
                            ("service-limits", (lambda d: d.pop("brave"), lambda d: d["brave"].update(por_segundo=0), lambda d: d["brave"].update(por_segundo=True), lambda d: d.pop("open_facts"))),
                            ("service-errors", (lambda d: d.pop("shopee"), lambda d: d.update(aliexpress={}), lambda d: d["shopee"].update({"1": "curta"}), lambda d: d["shopee"].update({"1": "<b>uma frase com marca</b>"}),
                                                lambda d: d["aliexpress"].update({"com espaço": "Uma frase que serve para mostrar."})))):
            valid[name](bundled(name)["data"])
            for edit in edits:
                data = copy.deepcopy(bundled(name)["data"])
                edit(data)
                with self.subTest(name=name, data=str(data)[-90:]), self.assertRaises(ValueError):
                    valid[name](data)

    def test_marketplace_e_o_que_a_tabela_diz(self):
        S = self.S
        for name in ("Temu", "Shein", "Loja da Ana na Shopee", "Magazine Luiza Centro"):
            self.assertTrue(S.is_marketplace(name), name)
        self.assertFalse(S.is_marketplace("Mercado Sol"))
        self.assertEqual((S.mkt_id("Temu"), S.mkt_id("Shein")), ("temu", "shein"))


class DayCap(RouteList):
    def test_o_passo_de_travar_a_cota_faz_a_conta_com_a_tabela(self):
        free = bundled("google-limits")["data"]["servicos"]["lojas_perto"]["gratis"]
        self.assertEqual(self.asks("GET", "/api/integracoes")[1]["google"]["lojas_gratis"], free, "também sem a chave, que é quando a pessoa lê os passos")
        self.S.write_secrets({"google": {"key": "g-k"}})
        self.assertEqual(self.asks("GET", "/api/integracoes")[1]["google"]["lojas_gratis"], free)


if __name__ == "__main__":
    unittest.main()
