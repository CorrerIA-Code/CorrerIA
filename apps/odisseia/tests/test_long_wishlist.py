"""Uma casa com muitos jogos: a lista de desejos inteira da Steam, todos os jogos da Battle.net e o preço de cada um conferido em voltas. Tudo inventado."""
import json
import time
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from tests import test_stores
from tests.support import S

LJ, PR = S.LJ, S.PR


def price(value, cut=0):
    return {"fonte": "itad", "atual": {"valor": value, "moeda": "BRL", "loja": "Loja", "corte": cut, "link": "", "em": ""}, "menor": {"valor": value, "moeda": "BRL", "loja": "", "corte": 0, "link": "", "em": ""},
            "link": "", "em": ""}


class LongWishlist(test_stores.Base):
    WISHES = 905

    def setUp(self):
        super().setUp()
        self.adjust(loja_steam=True, precos=True)
        with S.STORES_LOCK:
            b = S.library_read()
            b["lojas"]["steam"] = {"jogos": [], "desejos": [{"id": f"steam:{i}", "appid": i, "nome": f"Jogo Inventado {i}", "preco": None, "gratis": False} for i in range(1, self.WISHES + 1)],
                                   "em": "2026-11-24T08:00:00"}
            S.DATABASE.write("biblioteca", b)
        self.now = datetime(2026, 11, 24, 10, 0)
        self.asked, self.on_sale = [], set()
        for name, fake in (("now_iso", lambda: self.now.isoformat(timespec="seconds")), ("itad_key", lambda: "chave")):
            p = mock.patch.object(S, name, fake)
            p.start()
            self.addCleanup(p.stop)

        def prices(key, ids, now):
            self.asked.append(list(ids))
            return {k: price(9.9, 80) if k in self.on_sale else price(50) for k in ids}
        for name, fake in (("itad_ids", lambda key, targets, cache: {a["k"]: "u" + a["k"] for a in targets}), ("itad_prices", prices)):
            p = mock.patch.object(PR, name, fake)
            p.start()
            self.addCleanup(p.stop)

    def tick(self, minutes=10):
        self.now += timedelta(minutes=minutes)
        S.stores_round(self.now)

    def test_todos_os_jogos_sao_vistos_um_tanto_por_vez(self):
        self.adjust(pre_cada=1, pre_hora="09:00", pre_aviso=True, pre_para=["person.ana"])
        last = f"d:{PR.norm(f'Jogo Inventado {self.WISHES}')}"
        self.on_sale = {last}
        self.tick()
        self.assertEqual(len(self.asked[0]), 200, "o que o serviço de preços aceita de uma vez")
        p = self.ask_for("GET", "/api/precos")[1]
        self.assertEqual((p["ultima"]["jogos"], p["faltam"], len(p["alvos"])), (200, 705, 905))
        self.assertIn("A conferência continua: faltam 705 jogos.", self.tool("precos"))
        for _ in range(4):
            self.tick()
        self.assertEqual([len(x) for x in self.asked], [200, 200, 200, 200, 105])
        self.assertEqual(len({k for x in self.asked for k in x}), 905, "ninguém fica de fora, nem repete")
        p = self.ask_for("GET", "/api/precos")[1]
        self.assertEqual((p["ultima"], p["faltam"], len(p["jogos"])), ({"at": "2026-11-24T10:10:00", "jogos": 905, "promo": 1}, 0, 905))
        self.assertEqual(len(S.NOTICES.sent), 1, "um aviso só, no fim da volta")
        self.assertIn(f"Jogo Inventado {self.WISHES}", S.NOTICES.sent[0][2])
        self.tick()
        self.assertEqual(len(self.asked), 5, "acabou a volta: só amanhã")
        text = self.tool("precos")
        self.assertIn("Estes são 40 de 905 jogos com preço: para outro, peça pelo nome (jogo).", text)
        self.assertNotIn("A conferência continua", text)

    def test_a_promocao_de_cada_parte_vai_num_aviso_so(self):
        self.adjust(pre_cada=1, pre_hora="09:00", pre_aviso=True, pre_para=["person.ana"])
        self.on_sale = {f"d:{PR.norm(f'Jogo Inventado {i}')}" for i in (3, 450, 900)}
        for _ in range(3):
            self.tick()
        self.assertEqual(S.NOTICES.sent, [], "a volta ainda não acabou")
        for _ in range(2):
            self.tick()
        self.assertEqual(len(S.NOTICES.sent), 1)
        for i in (3, 450, 900):
            self.assertIn(f"Jogo Inventado {i}", S.NOTICES.sent[0][2])

    def test_a_falha_no_meio_espera_e_continua_de_onde_parou(self):
        self.adjust(pre_cada=7, pre_hora="09:00")
        self.tick()
        with mock.patch.object(PR, "itad_prices", side_effect=LJ.StoreError("Sem conexão com o IsThereAnyDeal.", "rede")):
            self.tick()
        n = len(self.asked)
        self.tick()
        self.assertEqual(len(self.asked), n, "depois de uma falha, espera")
        self.tick(6 * 60)
        self.assertEqual(len(self.asked), n + 1)
        self.assertFalse(set(self.asked[0]) & set(self.asked[1]), "os que já foram vistos não passam na frente")

    def test_o_conferir_agora_comeca_a_volta_e_o_laco_acaba(self):
        S.prices_check()
        for _ in range(4):
            self.tick()
        self.assertEqual(len({k for x in self.asked for k in x}), 905)

    def test_a_cheapshark_procura_os_que_nao_conhece_aos_poucos(self):
        with mock.patch.object(S, "itad_key", lambda: ""), mock.patch.object(PR, "cs_stores", lambda: {"1": "Loja"}), mock.patch.object(S, "PRICES_MAX", 50), \
             mock.patch.object(LJ, "ask_for", lambda shop, method, url, *a, **k: [{"gameID": url.split("steamAppID=")[1], "external": "x"}]), \
             mock.patch.object(PR, "cs_prices", lambda ids, names, now: {k: price(50) for k, v in ids.items() if v}):
            S.prices_check()
            p = S.prices_state()
            self.assertEqual((len(p["jogos"]), p["faltam"]), (20, 885), "20 jogos novos por vez; os outros continuam na frente da fila")
            for _ in range(45):
                self.now += timedelta(minutes=10)
                S.prices_check(auto=True, again=True)
            self.assertEqual((len(S.prices_state()["jogos"]), S.prices_state()["faltam"]), (905, 0))

    def test_o_arquivo_e_o_tempo(self):
        t = time.time()
        for _ in range(5):
            S.prices_check(auto=True, again=True)
            self.now += timedelta(minutes=10)
        S.prices_state()
        self.assertLess(time.time() - t, 20)
        kept = S.prices_read()
        self.assertEqual(len(kept["vistos"]), 905)
        with S.STORES_LOCK:  # a lista de desejos encolheu: o que era dos outros sai do arquivo
            b = S.library_read()
            b["lojas"]["steam"]["desejos"] = b["lojas"]["steam"]["desejos"][:10]
            S.DATABASE.write("biblioteca", b)
        S.prices_check()
        kept = S.prices_read()
        self.assertEqual((len(kept["vistos"]), len(kept["jogos"])), (10, 10))


class WholeLibrary(unittest.TestCase):
    def test_a_lista_de_desejos_da_steam_inteira(self):
        asked = []

        def steam(shop, method, url, *a, **k):
            if "GetWishlist" in url:
                return {"response": {"items": [{"appid": i} for i in range(1, 706)]}}
            ids = [x["appid"] for x in json.loads(LJ.urllib.parse.parse_qs(LJ.urllib.parse.urlsplit(url).query)["input_json"][0])["ids"]]
            asked.append(len(ids))
            return {"response": {"store_items": [{"appid": i, "name": f"Jogo Inventado {i}"} for i in ids]}}
        with mock.patch.object(LJ, "ask_for", steam):
            wishes = LJ.steam_wishlist("7656119")
        self.assertEqual((len(wishes), wishes[-1]["nome"]), (705, "Jogo Inventado 705"))
        self.assertEqual((max(asked), len(asked)), (50, 15), "em partes de 50")

    def test_todos_os_jogos_colados_da_battlenet(self):
        text = json.dumps({"gameAccounts": [{"titleId": i, "localizedGameName": f"Jogo Inventado {i}"} for i in range(1, 721)]})
        self.assertEqual(len(LJ.battlenet_list(text)), 720)


if __name__ == "__main__":
    unittest.main()
