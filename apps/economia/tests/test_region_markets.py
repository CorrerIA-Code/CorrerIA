"""Mercados da região que entregam. Os mercados do mapa entre o raio da casa e o de entrega (Mais › Lojas › Compras online), a entrega conferida pelo
site (a consulta da VTEX), em Online com a distância e o Como foi testado, a confirmação à mão (online.entrega_sim), o que não entrega fora das
acompanhadas, a busca direta e o texto da IA."""
import unittest
import urllib.parse
from unittest import mock
from datetime import datetime, timedelta, timezone

from support import Scenario, category

LAT, LON = -23.50, -46.65
KM = 0.009  # ~1 km em latitude


def grocery(name, km, site=None):
    t = {"name": name, "shop": "supermarket"}
    if site:
        t["website"] = site
    return {"type": "node", "lat": LAT - km * KM, "lon": LON, "tags": t}


class Region(Scenario):
    def setUp(self):
        super().setUp()
        b, lj = self.stores.base, self.stores
        self.osm = [grocery("Mercado do Bairro", 1.0, b + "/bairro"), grocery("Rede Entrega", 8.0, b + "/entrega"),
                    grocery("Rede Longe", 12.0, b + "/longe"), grocery("Rede Sem Site", 9.0), grocery("Rede Bloqueada", 7.0, b + "/bloqueia"),
                    grocery("Rede Comum", 6.0, b + "/comum")]
        lj.route_list["/overpass"] = lambda p: {"elements": self.osm}
        lj.vtex |= {"entrega", "longe"}
        lj.regions["entrega"] = "entrega01"  # entrega no CEP; a "longe" é VTEX mas não entrega
        lj.pages["/bloqueia/robots.txt"] = (403, "não", "text/plain")

    def cfg(self, **more):
        on = dict({"mercados_entrega": True, "entrega_km": 10}, **more.pop("online", {}))
        return self.config(raio_km=5, categorias=["mercados", "online"], online=on, **more)

    def test_entrega_km(self):
        S = self.S
        self.assertEqual(S.delivery_km({"raio_km": 5, "online": {"entrega_km": 20}}), 20)
        self.assertEqual(S.delivery_km({"raio_km": 5}), 15, "sem escolha: 15 km")
        self.assertEqual(S.delivery_km({"raio_km": 5, "online": {"entrega_km": 3}}), 15, "menor que o da casa não vale")
        self.assertEqual(S.delivery_km({"raio_km": 15, "online": {"entrega_km": 10}}), 20, "o primeiro maior que o da casa")
        self.assertIsNone(S.delivery_km({"raio_km": 60}))
        # Pelo Outro, qualquer distância maior que a da casa, até 200 km
        self.assertEqual([S.delivery_km({"raio_km": 5, "online": {"entrega_km": k}}) for k in (12, 7.5, 120, 201, 5, True, "20", None)], [12, 7.5, 120, 15, 15, 15, 15, 15])
        self.assertFalse(S.region_enabled({"raio_km": 5, "categorias": ["mercados"]}), "sem Online")
        self.assertFalse(S.region_enabled({"raio_km": 5, "online": {"mercados_entrega": False}}))

    def test_le_o_mapa_e_confere_a_entrega_pelo_site(self):
        S = self.S
        stores = S.region_groceries(self.cfg())
        by = {l["nome"]: l for l in stores}
        self.assertEqual(list(by), ["Rede Comum", "Rede Bloqueada", "Rede Entrega", "Rede Sem Site"],
                         "só entre o raio da casa (5 km) e o de entrega (10 km), da mais perto para a mais longe")
        self.assertIs(by["Rede Entrega"]["entrega"]["atende"], True)
        self.assertIn("✓ Entrega no CEP", " ".join(by["Rede Entrega"]["entrega"]["passos"]))
        self.assertEqual(by["Rede Entrega"]["distancia_km"], 8.0)
        for name, excerpt in (("Rede Sem Site", "Sem site"), ("Rede Bloqueada", "recusou"), ("Rede Comum", "não tem a consulta de entrega")):
            e = by[name]["entrega"]
            self.assertIsNone(e["atende"], name)
            self.assertIn(excerpt, e["passos"][0], name)
            self.assertEqual(e["passos"][-1], "Confirme se entrega.")
        n = len(self.stores.requests_of("/overpass"))
        S.region_groceries(self.cfg())
        self.assertEqual(len(self.stores.requests_of("/overpass")), n, "guardado por uma semana")
        stores = S.region_groceries(self.cfg(online={"entrega_km": 15}))
        self.assertIn("Rede Longe", [l["nome"] for l in stores], "outra distância: lê de novo")
        self.assertIs(next(l for l in stores if l["nome"] == "Rede Longe")["entrega"]["atende"], False, "a consulta diz que não entrega")

    def test_em_online_com_a_entrega_e_a_confirmacao(self):
        S = self.S
        cfg = self.cfg(online={"entrega_sim": ["Rede Comum"]})
        S.region_groceries(cfg)
        self.offers({"categorias": [category("mercados", [("merc-mercado-do-bairro", "Mercado do Bairro", 1.0)])], "lista": []})
        S.blend_result([], cfg)
        of = S.read_json(S.OFFERS)
        on = next(c for c in of["categorias"] if c["id"] == "online")
        names = {r["id"]: r["nome"] for r in on["redes"]}
        stores = {names[l["rede"]]: l for l in on["lojas"]}
        self.assertEqual(set(stores), {"Rede Comum", "Rede Bloqueada", "Rede Entrega", "Rede Sem Site"})
        self.assertTrue(all(l["regional"] for l in stores.values()))
        self.assertTrue(stores["Rede Comum"]["entrega"]["confirmada"])
        self.assertEqual(stores["Rede Entrega"]["distancia_km"], 8.0)
        # a busca direta: só a que o site diz que entrega, em Online
        cand = S.site_candidates(cfg)
        self.assertEqual(cand.get(self.stores.base + "/entrega"), ("Rede Entrega", "online"))
        self.assertNotIn(self.stores.base + "/comum", cand)
        # o texto da IA: a distância e as que entregam (pelo site ou confirmadas)
        txt = S.delivery_txt(cfg)
        self.assertIn("até 10 km do CEP", txt)
        self.assertIn("Rede Comum", txt)
        self.assertIn("Rede Entrega", txt)
        self.assertNotIn("Rede Sem Site", txt)

    def test_a_que_nao_entrega_fica_de_fora(self):
        S = self.S
        cfg = self.cfg(online={"entrega_km": 15})
        S.region_groceries(cfg)
        S.blend_result([], cfg)
        info, is_tracking = S.followed_networks(cfg, S.read_json(S.OFFERS))
        far = next(k for k, v in info.items() if v["nome"] == "Rede Longe")
        delivery = next(k for k, v in info.items() if v["nome"] == "Rede Entrega")
        self.assertFalse(is_tracking(far), "o site diz que não entrega")
        self.assertTrue(is_tracking(delivery))
        cfg2 = self.cfg(online={"entrega_km": 15, "entrega_sim": ["Rede Longe"]})
        self.assertTrue(S.followed_networks(cfg2, S.read_json(S.OFFERS))[1](far), "confirmada à mão: entra")

    def test_the_markets_people_look_for_on_google(self):
        """O Nearby do Google traz só os 20 mais perto: aqui vêm os mais procurados até a distância, sem o nome de nenhuma rede; o mapa fora (o
        OpenStreetMap costuma não responder) não impede."""
        S, lj = self.S, self.stores
        S.write_secrets({"google": {"key": "chave-google"}})
        del lj.route_list["/overpass"]
        requests = []

        def text(p):
            c = p.json()
            requests.append(c)
            if c["textQuery"] == "supermercado":
                return {"places": [{"id": "pl-b", "types": ["supermarket"], "displayName": {"text": "BISTEK SUPERMERCADOS"}, "location": {"latitude": LAT - 8 * KM, "longitude": LON},
                                    "shortFormattedAddress": "Rua B, 8"},
                                   {"id": "pl-x", "types": ["clothing_store"], "displayName": {"text": "Outra Loja"}, "location": {"latitude": LAT - 6 * KM, "longitude": LON}},
                                   {"id": "pl-f", "displayName": {"text": "Bistek Fechado"}, "location": {"latitude": LAT - 7 * KM, "longitude": LON}, "businessStatus": "CLOSED_PERMANENTLY"}]}
            return {"places": []}
        lj.route_list["/google/texto"] = text
        stores = S.region_groceries(self.cfg())
        self.assertEqual([(l["nome"], l["distancia_km"]) for l in stores], [("Bistek Supermercados", 8.0)])
        self.assertEqual(stores[0]["site"], "https://www.bistek.com.br", "o site da rede, quando o Google não traz")
        self.assertEqual([p["textQuery"] for p in requests], ["supermercado", "atacarejo"], "nenhuma rede escolhida por nós")
        self.assertEqual(requests[0]["locationBias"]["circle"]["radius"], 10000.0)

    def test_a_big_city_is_asked_a_bit_at_a_time(self):
        S, asked = self.S, []
        self.osm = [grocery(f"Rede {a}{b}lume", 5.5 + n / 10, site=f"https://rede{a}{b}lume.com.br") for n, (a, b) in enumerate((a, b) for a in "bcdf" for b in "aeiou")]
        self.stores.route_list["/overpass"] = lambda p: {"elements": self.osm}
        with mock.patch.object(S, "testa_entrega", lambda site, cep: asked.append(site) or {"atende": True, "passos": []}):
            found = S.region_groceries(self.cfg())
            self.assertEqual((len(found), len(asked), sum(1 for l in found if l["entrega"].get("espera"))), (20, 15, 5), "todos aparecem; os outros sites vão na próxima busca")
            found = S.region_groceries(self.cfg())
            self.assertEqual((len(asked), len(set(asked)), sum(1 for l in found if l["entrega"].get("espera"))), (20, 20, 0))
            S.region_groceries(self.cfg())
            self.assertEqual(len(asked), 20, "por sete dias, ninguém é perguntado de novo")

    def test_the_ones_with_a_site_come_first_in_a_big_city(self):
        S, b = self.S, self.stores.base
        self.osm = [grocery(f"Vendinha {n}", 5.5 + i / 10) for i, n in enumerate("Azul Verde Amarela Branca Lilás Rosa Cinza Preta Prata Dourada Bege Marrom Roxa Laranja".split())] + [grocery("Rede Entrega", 9.8, b + "/entrega")]
        asked = []
        self.stores.route_list["/overpass"] = lambda p: asked.append(urllib.parse.unquote_plus(p.body)) or {"elements": self.osm}
        found = S.region_groceries(self.cfg())
        self.assertEqual((len(found), found[-1]["nome"]), (15, "Rede Entrega"), "todos os que o mapa mostra")
        self.assertIn("brand", asked[0])
        self.assertNotRegex("".join(asked).lower(), "giassi|angeloni|bistek|atacad")

    def test_encontrar_lojas_diz_os_da_regiao(self):
        S = self.S
        self.cfg()
        r = S.refresh_map_stores({"categorias": ["mercados", "online"]})
        self.assertTrue(r["ok"], r)
        self.assertIn("Mercados que entregam, até 10 km: 4, 1 confirmado pelo site (veja em Online).", r["msg"])

    def test_a_silent_map_says_so_and_keeps_the_markets(self):
        S = self.S
        self.cfg()
        self.assertTrue(S.refresh_region({})["ok"])
        before = S.read_json(S.REGION_FILE)
        self.age(S.REGION_FILE)
        del self.stores.route_list["/overpass"]
        self.assertEqual(S.refresh_region({}), {"ok": False, "msg": "O mapa não respondeu agora. Os mercados de antes continuam. Tente de novo em alguns minutos."})
        self.assertEqual(S.read_json(S.REGION_FILE)["lojas"], before["lojas"])
        S.write_json(S.REGION_FILE, {})
        self.assertEqual(S.refresh_region({})["msg"], "O mapa não respondeu agora. Tente de novo em alguns minutos.")

    def age(self, path):
        """A leitura guardada fica com um dia a mais."""
        self.S.write_json(path, {**self.S.read_json(path), "em": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")})

    def test_desligado_nao_le_nada(self):
        S = self.S
        self.assertEqual(S.region_groceries(self.cfg(online={"mercados_entrega": False})), [])
        self.assertFalse(self.stores.requests_of("/overpass"))
        self.assertEqual(S.stored_region(self.cfg(online={"mercados_entrega": False})), [])

    def test_rota_atualizar(self):
        S = self.S
        self.cfg(online={"mercados_entrega": False})
        d = S.refresh_region({"entrega_km": 10, "mercados_entrega": True})
        self.assertTrue(d["ok"])
        self.assertEqual(d["msg"], "4 mercados até 10 km: 1 entrega no seu CEP, 3 sem resposta (confirme em Online).")
        self.assertTrue(any(c["id"] == "online" for c in S.read_json(S.OFFERS)["categorias"]))
        d = S.refresh_region({"mercados_entrega": False})
        self.assertEqual(d, {"ok": True, "msg": ""})
        self.osm = []
        d = S.refresh_region({"entrega_km": 20, "mercados_entrega": True})
        self.assertEqual(d["msg"], "Nenhum mercado com site entre 5 e 20 km.")


if __name__ == "__main__":
    unittest.main()
