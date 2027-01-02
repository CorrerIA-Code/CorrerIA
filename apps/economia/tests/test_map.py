"""Lojas do raio pelo mapa: OpenStreetMap (Overpass) e Google Places (Nearby e Text Search, com páginas), juntas por rede
e por lugar, a filial mais perto, o site pelo Google, cache de 7 dias, a casa do HA, apply_map no resultado,
o Encontrar lojas (refresh_map_stores), lojas sem localização (locate_unlocated), a cidade do CEP e Testar o Google."""
import json
import unittest.mock as mock
from datetime import datetime, timedelta, timezone

from support import Scenario, category

LAT, LON = -23.50, -46.65
KM = 0.009  # ~1 km em latitude


def place(name, km, kinds=("pharmacy",), primary=None, site=None, status="OPERATIONAL", pid=None, address=None):
    return {"id": pid or "pl-" + name.lower().replace(" ", "-"), "displayName": {"text": name}, "location": {"latitude": LAT - km * KM, "longitude": LON},
            "types": list(kinds), "primaryType": primary or kinds[0], "businessStatus": status, "websiteUri": site,
            "shortFormattedAddress": address or f"Rua {name}, 1"}


class MapBase(Scenario):
    def setUp(self):
        super().setUp()
        b = self.stores.base
        self.osm = [
            {"type": "node", "lat": LAT - 0.5 * KM, "lon": LON, "tags": {"name": "Farmácia Bem Estar", "amenity": "pharmacy", "website": b + "/bemestar",
                                                                        "addr:street": "Rua das Flores", "addr:housenumber": "100", "addr:suburb": "Centro"}},
            {"type": "way", "center": {"lat": LAT - 1.0 * KM, "lon": LON}, "tags": {"name": "Supermercado Solaris", "shop": "supermarket",
                                                                                   "contact:instagram": "https://www.instagram.com/solaris"}},
            {"type": "node", "lat": LAT - 0.2 * KM, "lon": LON, "tags": {"name": "Pet Farma Vet", "amenity": "pharmacy"}},
            {"type": "node", "lat": LAT - 0.7 * KM, "lon": LON, "tags": {"name": "Cão Feliz", "shop": "pet"}},
            {"type": "node", "lat": LAT, "lon": LON, "tags": {"amenity": "pharmacy"}},
            {"type": "node", "lat": LAT - 1.5 * KM, "lon": LON, "tags": {"brand": "Drogaria Margarida", "amenity": "pharmacy"}},
        ]
        self.stores.route_list["/overpass"] = self.overpass
        self.stores.route_list["/google/nearby"] = self.nearby
        self.stores.route_list["/google/texto"] = self.text
        self.texts = []

    def overpass(self, p):
        q = p.form()["data"]
        wants = {"pharmacy": 'amenity"="pharmacy' in q, "supermarket": "supermarket" in q, "pet": 'shop"="pet' in q}
        return {"elements": [e for e in self.osm if wants.get(e["tags"].get("amenity") or e["tags"].get("shop"), True)]}

    def nearby(self, p):
        if p.header_map.get("X-Goog-Api-Key") != "chave-google":
            return (403, {"error": {"code": 403, "message": "API key not valid"}})
        kinds = p.json()["includedTypes"]
        if "pharmacy" in kinds:
            return {"places": [place("DROGARIA MARGARIDA", 0.8, address="Rua XV, 10"), place("Clínica Vet Amigo", 0.4, ("pharmacy",), "veterinary_care"),
                               place("Farmácia Fechada", 0.3, status="CLOSED_PERMANENTLY")]}
        if "supermarket" in kinds:
            return {"places": [place("Supermercado Solaris", 1.0, ("supermarket",), site="https://solaris.com.br")]}
        return {"places": []}

    def text(self, p):
        c = p.json()
        self.texts.append(c)
        q = c["textQuery"]
        if "locationRestriction" in c:  # varredura
            if q == "supermercado" and "pageToken" not in c:
                return {"places": [place("Riomar Atacadista", 1.2, ("wholesaler",)), place("Mercado Longe", 5.0, ("supermarket",))], "nextPageToken": "p2"}
            if q == "supermercado":
                return {"places": [place("Mercadinho da Esquina", 0.3, ("grocery_store",))]}
            if q == "atacadista":
                return {"places": [place("Atacado de Pisos", 0.9, ("wholesaler",))]}
            return {"places": []}
        radius = c["locationBias"]["circle"]["radius"]
        if radius == 500.0 and q == "Mercadinho da Esquina":  # google_site
            return {"places": [place("Mercadinho da Esquina", 0.3, ("grocery_store",), site="https://mercadinhoesquina.com.br")]}
        if radius == 20000.0:  # locate_unlocated
            if q.startswith("Mercado Solaris Centro"):
                return {"places": [place("Mercado Solaris", 3.0, ("supermarket",), pid="pl-solaris-3"), place("Mercado Solaris Filial", 8.0, ("supermarket",))]}
            if q.startswith("Farmácia Longe"):
                return {"places": [place("Farmácia Longe", 25.0)]}
        return {"places": []}

    def with_google(self):
        self.S.write_secrets({"google": {"key": "chave-google"}})

    def sites_google(self):
        return [t["textQuery"] for t in self.texts if (t.get("locationBias") or {}).get("circle", {}).get("radius") == 500.0]


class CityMap(MapBase):
    def test_osm_e_google_juntos(self):
        S, lj = self.S, self.stores
        self.with_google()
        cfg = self.config(raio_km=2, categorias=["farmacias", "mercados"])
        m = S.map_stores(cfg, ["farmacias", "mercados", "online"])
        self.assertEqual(len(self.sites_google()), 3)
        names = {c: [(l["nome"], l["distancia_km"]) for l in v] for c, v in m.items()}
        self.assertEqual(names["farmacias"], [("Farmácia Bem Estar", 0.5), ("Drogaria Margarida", 0.8)],
                         "Pet Farma Vet e a veterinária ficam de fora, a fechada também; o nome em maiúsculas fica bonito; a filial mais perto")
        self.assertEqual(names["mercados"], [("Mercadinho da Esquina", 0.3), ("Supermercado Solaris", 1.0), ("Riomar Atacadista", 1.2)],
                         "atacarejo sem tipo de mercado entra; loja de pisos e a de 5 km não; a segunda página também")
        well = m["farmacias"][0]
        self.assertEqual((well["endereco"], well["site"], well["fonte"]), ("Rua das Flores, 100, Centro", lj.base + "/bemestar", "OpenStreetMap"))
        solaris = m["mercados"][1]
        self.assertEqual((solaris["site"], solaris["social"]), ("https://solaris.com.br", "https://www.instagram.com/solaris"), "site do Google, Instagram do mapa")
        self.assertEqual(m["mercados"][0]["site"], "https://mercadinhoesquina.com.br", "site achado pelo Google, loja por loja")
        q = lj.requests_of("/overpass")[-1]
        data = json.loads(json.dumps(__import__("urllib.parse").parse.parse_qs(q[3])))["data"][0]
        self.assertIn('nwr["amenity"="pharmacy"](around:2100,-23.500,-46.650);', data)
        self.assertIn("supermarket|convenience|wholesale", data)
        self.assertEqual(q[2]["User-Agent"], "EconomIA (+https://github.com/CorrerIA-Code/CorrerIA)", "os servidores pedem o nome do aplicativo e a página dele, sem nada da casa")
        nb = lj.requests_of("/google/nearby")[0]
        self.assertIn("places.websiteUri", nb[2]["X-Goog-Fieldmask"])
        self.assertEqual(json.loads(nb[3])["rankPreference"], "DISTANCE")
        kept = S.read_json(S.MAP_STORES)
        self.assertEqual(kept["fontes"], ["OpenStreetMap", "Google"])
        self.assertTrue(any(k.startswith("esquina@") or "esquina" in k for k in kept["sites"]))
        # guardado por 7 dias; forcar lê de novo
        n = len(lj.requests)
        self.assertEqual(S.map_stores(cfg, ["farmacias", "mercados"]), m)
        self.assertEqual(len(lj.requests), n, "do cache")
        S.map_stores(cfg, ["farmacias", "mercados"], force=True)
        self.assertGreater(len(lj.requests_of("/overpass")), 1)
        self.assertEqual(sorted(self.sites_google()), ["Drogaria Margarida", "Mercadinho da Esquina", "Riomar Atacadista"],
                         "só as lojas sem site e fora das redes conhecidas; o resultado fica guardado 30 dias")

    def test_so_openstreetmap_e_falhas(self):
        S, lj = self.S, self.stores
        cfg = self.config(raio_km=1, categorias=["farmacias", "petshops"])
        m = S.map_stores(cfg, ["farmacias", "petshops"])
        self.assertEqual([l["nome"] for l in m["petshops"]], ["Cão Feliz"])
        self.assertEqual(S.read_json(S.MAP_STORES)["fontes"], ["OpenStreetMap"])
        self.assertFalse(lj.requests_of("/google"), "sem chave: nada do Google")
        del lj.route_list["/overpass"]
        self.assertEqual(S.map_stores(cfg, ["farmacias", "petshops"], force=True), m, "o mapa não respondeu: fica o de antes")
        self.assertEqual(S.map_stores(cfg, ["online"]), {})
        S.TEST_HOME = None
        self.ha.states.pop("zone.home")
        self.assertEqual(S.map_stores(cfg, ["farmacias"], force=True), {})
        self.assertTrue(any("sem a localização da Casa" in str(x) for x in self.log))

    def test_casa_do_home_assistant(self):
        S, ha = self.S, self.ha
        S.TEST_HOME = None
        ha.states["zone.home"]["attributes"].update(latitude=-27.5, longitude=-48.5)
        self.assertEqual(S.home(), (-27.5, -48.5))
        self.assertTrue(ha.requests_of("/api/states/zone.home", "GET"))

    def test_google_recusa(self):
        S = self.S
        S.write_secrets({"google": {"key": "errada"}})
        with self.assertRaisesRegex(S.SearchError, r"^O Google recusou a chave. Confira em Mais › Configurações › Integrações › Mapas e trânsito.$"):
            S.google_stores(LAT, LON, 1000, ["farmacias"], "errada")
        self.assertEqual(S.testar_google(), {"ok": False, "msg": "O Google recusou a chave. Confira em Mais › Configurações › Integrações › Mapas e trânsito."})
        self.assertTrue(any("(403: API key not valid)" in str(m) for m in self.log), "1.144.0: o código e o texto do Google só no Registro")
        with self.assertRaisesRegex(S.SearchError, r"^O Google recusou o pedido. Veja o motivo no Registro do EconomIA.$"):
            S.google_post(self.stores.base + "/google/nao-existe", {}, "k", "places.id")

    def test_testar_google(self):
        S = self.S
        self.assertEqual(S.testar_google(), {"ok": False, "msg": "Falta a chave do Google."})
        self.with_google()
        r = S.testar_google()
        self.assertEqual((r["ok"], r["msg"]), (True, "Pronta: 1 farmácia a até 1 km, a mais perto é Drogaria Margarida (0,8 km)."))
        self.assertGreaterEqual(r["cota"]["usadas"], 1)

    def test_aplica_mapa_no_resultado(self):
        S = self.S
        cfg = self.config()
        cats = [category("farmacias", [("farm-drogaria-margarida", "DROGARIA MARGARIDA", None, {"fontes": ["Site"], "site": "https://www.facebook.com/margarida"}),
                                        ("farm-pet-center", "Pet Center", 0.3)])]
        map_data = {"farmacias": [{"nome": "Drogaria Margarida", "distancia_km": 0.8, "endereco": "Rua XV, 10", "lat": LAT, "lon": LON, "fonte": "Google",
                               "place_id": "pl-1"},
                              {"nome": "Farmácia Bem Estar", "distancia_km": 0.5, "endereco": "Rua das Flores", "site": "https://bemestar.com.br", "fonte": "OpenStreetMap"}],
                "mercados": [{"nome": "Mercadinho da Esquina", "distancia_km": 0.3, "fonte": "Google"}]}
        S.apply_map(cats, map_data, cfg, mark_new=True)
        farm = cats[0]
        self.assertEqual([r["nome"] for r in farm["redes"]], ["Drogaria Margarida", "Pet Center", "Farmácia Bem Estar"])
        stores = {l["rede"]: l for l in farm["lojas"]}
        self.assertNotIn("farm-pet-center", stores, "pet shop que veio só do mapa sai das farmácias")
        cat = stores["farm-drogaria-margarida"]
        self.assertEqual((cat["distancia_km"], cat["endereco"], cat["fontes"], cat["place_id"]), (0.8, "Rua XV, 10", ["Mapa", "Site"], "pl-1"))
        self.assertEqual((cat.get("site"), cat["social"]), (None, "https://www.facebook.com/margarida"), "rede social não é site")
        new_one = stores["farm-farmacia-bem-estar"]
        self.assertEqual((new_one["fontes"], new_one["nova"], new_one["site"]), (["Mapa"], True, "https://bemestar.com.br"))
        self.assertEqual([l["rede"] for l in farm["lojas"]], ["farm-farmacia-bem-estar", "farm-drogaria-margarida"], "da mais perto para a mais longe")
        self.assertEqual(cats[1]["id"], "mercados", "categoria que só o mapa tem entra")
        self.assertEqual(S.map_txt(dict(cfg, _mapa=map_data), "farmacias"),
                         "Lojas do raio, pelo mapa (são estas que existem perto da casa, com a distância certa): Drogaria Margarida (Rua XV, 10), 0,8 km; "
                         "Farmácia Bem Estar (Rua das Flores), 0,5 km. Procure o preço dos itens da lista nessas lojas e use esses nomes. "
                         "Em \"lojas\", não repita as do mapa: traga só outras do raio que achar.")
        self.assertEqual(S.map_txt(cfg, "farmacias"), "")

    def test_redes_sociais_e_categoria(self):
        S = self.S
        self.assertEqual(S.social_network("https://www.instagram.com/loja"), "o Instagram")
        self.assertEqual(S.social_network("https://wa.me/5547999"), "o WhatsApp")
        self.assertEqual(S.social_network("https://www.ifood.com.br/delivery/x"), "o iFood")
        self.assertIsNone(S.social_network("https://loja.com.br"))
        self.assertIsNone(S.social_network("não é link"))
        self.assertEqual(S.site_store("https://loja.com.br"), "https://loja.com.br")
        self.assertIsNone(S.site_store("https://linktr.ee/loja"))
        self.assertEqual(S.social_store("https://linktr.ee/loja"), "https://linktr.ee/loja")
        self.assertFalse(S.of_category("farmacias", "Farmácia Veterinária São Roque"))
        self.assertFalse(S.of_category("mercados", "Mercado Bom", "pharmacy"))
        self.assertTrue(S.of_category("mercados", "Agropecuária do Vale"), "agropecuária só sai das farmácias")
        self.assertTrue(S.of_category("petshops", "Pet Shop"))


class LocateStores(MapBase):
    def test_encontrar_lojas(self):
        S = self.S
        self.with_google()
        self.config(raio_km=2, categorias=["farmacias", "mercados"], usar_ia=False)
        self.assertEqual(S.refresh_map_stores({"categorias": ["online"]}), {"ok": False, "msg": "Marque farmácias, mercados ou pet shops."})
        r = S.refresh_map_stores({"raio_km": "2"})
        self.assertEqual(r["msg"], "Achei 3 mercados e 2 farmácias até 2 km (OpenStreetMap e Google).")
        self.assertEqual((r["ok"], r["lojas"], r["teste"]), (True, {"mercados": 3, "farmacias": 2}, True))
        of = S.read_json(S.OFFERS)
        farm = next(c for c in of["categorias"] if c["id"] == "farmacias")
        self.assertTrue(all(l.get("nova") for l in farm["lojas"]), "registradas, esperando a próxima busca")
        self.waits(lambda: not S.PROBE["rodando"] and S.PROBE["terminou_em"], 30, "o teste de preço das lojas não terminou")
        self.assertTrue(S.PROBE["resumo"].startswith("Testei 5 lojas:"), S.PROBE["resumo"])
        sources = S.read_json(S.PROBE_FILE)
        self.assertEqual(sorted(sources), ["farmacias", "mercados"])
        self.assertEqual(sources["mercados"]["supermercado solaris"]["instagram"], "solaris")
        self.assertTrue(all(l.get("preco_fonte") for c in S.read_json(S.OFFERS)["categorias"] for l in c["lojas"]), "cada loja com o resultado do teste")

    def test_sem_casa_e_mapa_vazio(self):
        S = self.S
        self.config(categorias=["farmacias"])
        self.stores.route_list["/overpass"] = lambda p: {"elements": []}
        self.assertEqual(S.refresh_map_stores({})["msg"], "O mapa não tem lojas nessa distância. Aumente a distância e tente de novo.")
        S.TEST_HOME = None
        self.ha.states.pop("zone.home")
        self.assertEqual(S.refresh_map_stores({})["msg"], "Não achei a localização da Casa no Home Assistant. Confira em Configurações › Sistema › Geral.")


class SilentMap(MapBase):
    """Os dois servidores do mapa: o segundo entra sozinho, e com os dois mudos valem as lojas de antes, com o aviso."""

    def setUp(self):
        super().setUp()
        self.first, self.spare = self.stores.base + "/primeiro", self.stores.base + "/reserva"
        self.stores.route_list.update({"/primeiro": self.overpass, "/reserva": self.overpass})
        self.S.overpass.TEST_SERVERS, self.S.overpass.REST = (self.first, self.spare), 0

    def asked(self):
        return [len(self.stores.requests_of(x)) for x in ("/primeiro", "/reserva")]

    def ask(self):
        return len(self.S.overpass.ask('nwr["amenity"="pharmacy"]'))

    def age(self, path, days):
        self.S.write_json(path, {**self.S.read_json(path), "em": (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")})

    def test_the_second_one_answers_for_the_first(self):
        found = self.ask()
        self.assertEqual((found > 0, self.asked()), (True, [1, 0]), "o primeiro respondeu: um pedido só")
        for n, bad in enumerate(((429, "muitos pedidos", "text/plain"), (504, "<html>", "text/html"), {"elements": [], "remark": "runtime error: Query timed out"}, {"outra": 1}, {"elements": []}), 1):
            with self.subTest(bad=bad):
                self.stores.route_list["/primeiro"] = lambda p, bad=bad: bad
                self.assertEqual((self.ask(), self.asked()), (found, [1 + n, n]))
        self.assertFalse(any("nwr" in str(x) or "-23" in str(x) for x in self.log), "o pedido e o lugar da casa não vão para o Registro")

    def test_the_one_that_just_failed_goes_last(self):
        self.S.overpass.REST = 600
        self.stores.route_list["/primeiro"] = lambda p: (429, "", "text/plain")
        self.ask()
        self.ask()
        self.assertEqual(self.asked(), [1, 2], "quem recusou não é incomodado de novo")

    def test_nothing_there_is_not_silence(self):
        self.stores.route_list["/primeiro"] = lambda p: {"elements": []}
        for spare in (lambda p: {"elements": []}, lambda p: (504, "", "text/html")):
            self.stores.route_list["/reserva"] = spare
            self.assertEqual(self.ask(), 0)
        self.stores.route_list["/primeiro"] = self.stores.route_list["/reserva"]
        with self.assertRaises(self.S.overpass.SilentMap):
            self.ask()

    def test_the_addresses_come_from_the_table(self):
        S = self.S
        S.overpass.TEST_SERVERS = ()
        with mock.patch.object(S.official_tables, "address", {"overpass": self.first, "overpass_spare": self.spare}.__getitem__):
            self.assertGreater(self.ask(), 0)

    def test_with_both_silent_the_stores_stay_and_the_screen_says(self):
        S = self.S
        cfg = self.config(raio_km=2, categorias=["farmacias", "mercados"], usar_ia=False)
        cats = ["farmacias", "mercados"]
        self.assertEqual(S.silent_notice(cfg, ["online"], {}), [], "sem loja de perto, ninguém pergunta ao mapa")
        self.assertEqual(S.silent_notice(cfg, cats, {}), ["O mapa não respondeu: faltam as lojas perto de casa. Busque de novo mais tarde."])
        before = S.map_stores(cfg, cats)
        self.assertEqual(S.silent_notice(cfg, cats, before), [], "respondeu há pouco")
        self.stores.route_list["/primeiro"] = self.stores.route_list["/reserva"] = lambda p: (504, "", "text/html")
        self.age(S.MAP_STORES, 8)
        self.assertEqual(S.map_stores(cfg, cats), before)
        self.assertEqual(S.silent_notice(cfg, cats, before), ["O mapa não respondeu. As lojas perto de casa continuam as de antes."])
        self.assertEqual(S.refresh_map_stores({}), {"ok": False, "msg": "O mapa não respondeu agora. As lojas que você já tem continuam. Tente de novo em alguns minutos."})
        S.write_json(S.MAP_STORES, {})
        self.assertEqual(S.refresh_map_stores({})["msg"], "O mapa não respondeu agora. Tente de novo em alguns minutos.")
        S.TEST_HOME = None
        self.ha.states.pop("zone.home")
        self.assertEqual(S.silent_notice(cfg, cats, {}), [], "sem saber onde é a casa, o que falta é outra coisa")

    def test_with_google_the_stores_only_the_open_map_has_stay(self):
        S = self.S
        self.with_google()
        cfg = self.config(raio_km=2, categorias=["farmacias", "mercados"], usar_ia=False)
        S.map_stores(cfg, ["farmacias", "mercados"])
        self.stores.route_list["/primeiro"] = self.stores.route_list["/reserva"] = lambda p: (504, "", "text/html")
        with mock.patch.object(S.price_test, "probe_stores"):
            r = S.refresh_map_stores({})
        self.assertEqual(r["msg"], "Achei 3 mercados e 2 farmácias até 2 km (Google). O OpenStreetMap não respondeu: as lojas que só ele mostra continuam como estavam.")
        self.assertIn("Farmácia Bem Estar", [l["nome"] for l in S.read_json(S.MAP_STORES)["lojas"]["farmacias"]], "só o OpenStreetMap a tem")


class NoGeolocation(MapBase):
    def test_localiza_pelo_google(self):
        S = self.S
        self.config()
        S.write_json(S.FLYERS, {"_cep": {"cep": "01001000", "cidade": "Exemplópolis", "uf": "ES"}})
        self.offers({"categorias": [category("mercados", [("merc-solaris", "Mercado Solaris Centro", None, {"fontes": ["Site"]}),
                                                            ("merc-perto", "Mercado Perto", 1.0)]),
                                     category("farmacias", [("farm-longe", "Farmácia Longe", None)]),
                                     category("online", [("onli-amazon", "Amazon", None)])]})
        self.assertEqual(S.locate_unlocated(S.load_config()), 0, "sem a chave do Google: nada")
        self.with_google()
        self.assertEqual(S.locate_unlocated(S.load_config()), 1)
        queries = [t["textQuery"] for t in self.texts]
        self.assertEqual(queries, ["Mercado Solaris Centro Exemplópolis", "Farmácia Longe Exemplópolis"], "só as físicas sem localização, com a cidade")
        of = S.read_json(S.OFFERS)
        k = next(l for c in of["categorias"] for l in c["lojas"] if l["rede"] == "merc-solaris")
        self.assertEqual((k["distancia_km"], k["place_id"], k["fontes"]), (3.0, "pl-solaris-3", ["Mapa", "Site"]), "a filial mais perto, até 20 km")
        far = next(l for c in of["categorias"] for l in c["lojas"] if l["rede"] == "farm-longe")
        self.assertIsNone(far["distancia_km"], "a 25 km não conta: continua sem localização")
        self.assertTrue(S.read_json(S.PLACES)["farmacia longe"]["nada"])
        S.locate_unlocated(S.load_config())
        self.assertEqual(len(self.texts), 2, "a resposta (também o 'não achei') fica guardada 30 dias")


class Edges(MapBase):
    """O nome da rede, o Google que falha sem dizer o motivo, a varredura ou o site que falham no meio, lugares sem nome
    ou fechados, raio inválido, nome com erro de digitação no mapa, e as lojas sem localização com erros e limite."""

    def test_nome_da_rede(self):
        S = self.S
        self.assertEqual([S.store_key(n) for n in ("Supermercado Vale - Exemplópolis", "Droga Raia", "Farmácia", "Drogaria Flor | Centro")],
                         ["vale", "raia", "farmacia", "flor"], "só palavras de loja: fica o nome inteiro")
        self.assertEqual([S.direct_name(n) for n in ("Giassi Supermercados", "Angeloni Exemplópolis", "Mercado Novo")], ["Giassi", "Angeloni", "Mercado Novo"],
                         "a loja com busca direta escrita do jeito dela")

    def test_google_sem_motivo(self):
        S = self.S
        self.stores.route_list["/google/nearby"] = lambda p: (500, "<html>erro</html>", "text/html")
        with self.assertRaisesRegex(S.SearchError, "^O Google não respondeu. Tente de novo.$"):
            S.google_stores(LAT, LON, 1000, ["online", "farmacias"], "k")
        self.assertEqual(len(self.stores.requests_of("/google/nearby")), 1, "online não tem tipo no Google: nem pergunta")
        self.stores.route_list["/google/texto"] = lambda p: (502, "", "text/html")
        with self.assertRaisesRegex(S.SearchError, "^O Google não respondeu. Tente de novo.$"):
            S.google_post(S.GOOGLE_TEXT, {}, "k", "places.id")

    def test_google_que_falha_no_meio(self):
        S = self.S
        self.with_google()
        cfg = self.config(raio_km="perto", categorias=["mercados"])
        S.google_stores = lambda *a, **k: (_ for _ in ()).throw(S.SearchError("O Google recusou a chave (403)."))
        S.google_scan = lambda *a, **k: (_ for _ in ()).throw(OSError("caiu"))
        S.google_site = lambda *a, **k: (_ for _ in ()).throw(OSError("sem rede"))
        m = S.map_stores(cfg, ["mercados"])
        self.assertEqual([l["nome"] for l in m["mercados"]], ["Supermercado Solaris"], "fica o OpenStreetMap")
        self.assertEqual(S.read_json(S.MAP_STORES)["fontes"], ["OpenStreetMap"])
        self.assertIn(",2000,", S.read_json(S.MAP_STORES)["chave"], "raio inválido: 2 km")
        for msg in ("mapa: O Google recusou a chave (403).", "mapa: busca por texto no Google: caiu", "mapa: site de Supermercado Solaris no Google: sem rede"):
            self.assertTrue(any(msg == str(x) for x in self.log), msg)

    def test_varredura_ignora_lugar_sem_nome_ou_fechado(self):
        S = self.S
        no_name = dict(place("x", 0.2, ("supermarket",)), displayName={"text": ""})
        no_location = dict(place("Mercado Sem Local", 0.2, ("supermarket",)), location={})
        self.stores.route_list["/google/texto"] = lambda p: {"places": [no_name, no_location, place("Mercado Fechado", 0.2, ("supermarket",), status="CLOSED_PERMANENTLY"),
                                                                  place("Mercado Aberto", 0.2, ("supermarket",))]}
        out = S.google_scan(LAT, LON, 1000, ["mercados"], "k")
        self.assertEqual({l["nome"] for l in out}, {"Mercado Aberto"})

    def test_site_pelo_google_so_bem_perto(self):
        S = self.S
        self.stores.route_list["/google/texto"] = lambda p: {"places": [place("Mercadinho", 1.0, site="https://longe.com.br"), dict(place("Mercadinho", 0.1), location={}),
                                                                  place("Outro Nome", 0.1, site="https://outro.com.br"),
                                                                  place("Mercadinho", 0.2, site="https://www.instagram.com/mercadinho/")]}
        self.assertEqual(S.google_site("Mercadinho", LAT, LON, "k"),
                         {"site": None, "social": "https://www.instagram.com/mercadinho/", "place_id": "pl-mercadinho"},
                         "a 1 km não é a mesma loja; o Instagram vai como rede social")
        self.stores.route_list["/google/texto"] = lambda p: {"places": []}
        self.assertEqual(S.google_site("Mercadinho", LAT, LON, "k"), {})

    def test_nome_com_erro_no_mapa_e_site_da_rede_social(self):
        S = self.S
        cats = [category("farmacias", [("farm-drogaria-margaridda", "Drogaria Margaridda", None, {"fontes": ["Site"], "site": "https://www.instagram.com/margarida/"})])]
        map_data = {"farmacias": [{"nome": "Drogaria Margarida", "categoria": "farmacias", "distancia_km": 0.8, "fonte": "Google", "lat": LAT, "lon": LON,
                               "site": "https://margarida.com.br", "endereco": "Rua XV, 10"}]}
        S.same_store = (lambda orig: (lambda a, b: orig(a, b) and "margaridda" not in S.norm(a + b)))(S.same_store)
        S.same_place = lambda *a: True
        S.apply_map(cats, map_data, self.config())
        r, l = cats[0]["redes"][0], cats[0]["lojas"][0]
        self.assertEqual((r["nome"], r["curto"]), ("Drogaria Margarida", "Drogaria Margari"), "o nome do Google corrige o digitado")
        self.assertEqual((l["social"], l["site"], l["distancia_km"]), ("https://www.instagram.com/margarida/", "https://margarida.com.br", 0.8),
                         "a rede social sai do site; o site do mapa entra")

    def test_encontrar_lojas_com_raio_invalido_e_erro_ao_localizar(self):
        S = self.S
        self.config(raio_km=1, categorias=["farmacias"], usar_ia=False)
        S.locate_unlocated = lambda cfg: (_ for _ in ()).throw(RuntimeError("quebrou"))
        S.probe_stores = lambda cfg: None
        r = S.refresh_map_stores({"raio_km": "um"})
        self.assertTrue(r["msg"].endswith("até 1 km (OpenStreetMap)."), r["msg"])
        self.assertTrue(any("lojas sem localização: quebrou" == str(x) for x in self.log))

    def test_sem_localizacao_com_erros_e_limite(self):
        S = self.S
        self.with_google()
        self.config()
        self.offers({"categorias": [category("mercados", [(f"merc-{i}", f"Mercado Sem Lugar {i}", None) for i in range(3)])]})
        self.stores.route_list["/google/texto"] = lambda p: (500, {"error": {"message": "interno"}})
        self.assertEqual(S.locate_unlocated(S.load_config(), maximum=2), 0)
        self.assertEqual(len(self.stores.requests_of("/google/texto")), 2, "até o máximo de consultas por vez")
        self.assertTrue(any(str(x).startswith("onde fica Mercado Sem Lugar 0: O Google não respondeu.") for x in self.log))
        self.assertEqual(S.read_json(S.PLACES), {}, "o erro não fica guardado como \"não achei\"")
        self.stores.route_list["/google/texto"] = lambda p: {"places": [place("Mercado Sem Lugar 0", 1.0, status="CLOSED_PERMANENTLY"), place("Outra Loja", 1.0)]}
        S.locate_unlocated(S.load_config(), maximum=1)
        self.assertTrue(S.read_json(S.PLACES)["mercado sem lugar 0"]["nada"], "fechada ou de outro nome: não achou")
        S.TEST_HOME = None
        self.ha.states.pop("zone.home")
        self.assertEqual(S.locate_unlocated(S.load_config()), 0, "sem a casa: nada")


class MergeSources(MapBase):
    """O que vem do OpenStreetMap e do Google junto: a varredura que salva quando o Nearby falha e a filial mais perto
    de uma fonte que troca o endereço e a distância da outra."""

    def store(self, name, km, source, **kw):
        return dict({"nome": name, "categoria": "farmacias", "distancia_km": km, "fonte": source, "endereco": f"Rua {source}, {km}",
                     "lat": LAT - km * KM, "lon": LON, "place_id": None, "site": None, "social": None}, **kw)

    def test_varredura_salva_quando_o_nearby_falha(self):
        S = self.S
        self.with_google()
        S.osm_stores = lambda *a: []
        S.google_stores = lambda *a: (_ for _ in ()).throw(S.SearchError("O Google recusou a chave (500)."))
        S.google_scan = lambda *a: [self.store("Drogaria Margarida", 0.8, "Google", place_id="pl-1", site="https://margarida.com.br")]
        m = S.map_stores(self.config(), ["farmacias"], force=True)
        self.assertEqual([l["nome"] for l in m["farmacias"]], ["Drogaria Margarida"])
        self.assertEqual(S.read_json(S.MAP_STORES)["fontes"], ["OpenStreetMap", "Google"])

    def test_filial_mais_perto_de_outra_fonte(self):
        S = self.S
        self.with_google()
        S.osm_stores = lambda *a: [self.store("Drogaria Margarida", 0.4, "OpenStreetMap", site="https://margarida.com.br")]
        S.google_stores = lambda *a: [self.store("DROGARIA MARGARIDA", 1.6, "Google", place_id="pl-longe")]
        S.google_scan = lambda *a: []
        m = S.map_stores(self.config(), ["farmacias"], force=True)
        self.assertEqual(len(m["farmacias"]), 1, "a mesma rede uma vez")
        l = m["farmacias"][0]
        self.assertEqual((l["distancia_km"], l["endereco"], l["site"]), (0.4, "Rua OpenStreetMap, 0.4", "https://margarida.com.br"),
                         "fica a filial mais perto, com o site que só uma fonte tinha")

    def test_o_telefone_e_o_horario_sao_da_filial_mais_perto(self):
        S = self.S
        self.with_google()
        near = dict(self.store("Drogaria Margarida", 0.4, "OpenStreetMap"), horas={"seg": "08:00-20:00"})
        S.osm_stores = lambda *a: [near]
        S.google_stores = lambda *a: [dict(self.store("Drogaria Margarida", 1.6, "Google"), fone="(11) 5555-0199", horas={"seg": "00:00-24:00"})]
        S.google_scan = lambda *a: []
        row = S.map_stores(self.config(), ["farmacias"], force=True)["farmacias"][0]
        self.assertEqual((row["horas"], row.get("fone")), ({"seg": "08:00-20:00"}, None), "o telefone da filial de longe não serve")
        S.google_stores = lambda *a: [dict(self.store("Drogaria Margarida", 0.4, "Google"), fone="(11) 5555-0101")]
        row = S.map_stores(self.config(), ["farmacias"], force=True)["farmacias"][0]
        self.assertEqual((row["fone"], row["horas"]), ("(11) 5555-0101", {"seg": "08:00-20:00"}), "no mesmo lugar, um completa o outro")
        cats = [category("farmacias", [("farm-drogaria-margarida", "Drogaria Margarida", None, {"fontes": ["Site"]})])]
        S.apply_map(cats, {"farmacias": [row]}, self.config())
        self.assertEqual(cats[0]["lojas"][0]["fone"], "(11) 5555-0101")


class CepCity(Scenario):
    def test_cidade(self):
        S = self.S
        cache = {}
        self.assertEqual(S.cep_city("01001-000", cache), ("Exemplópolis", "ES"))
        self.assertEqual(cache["_cep"], {"cep": "01001000", "cidade": "Exemplópolis", "uf": "ES"})
        S.TEST_FLYERS = None
        requests = []
        S.http_json = lambda u, timeout=15: requests.append(u) or {"localidade": "Vila Exemplo", "uf": "ES"}
        self.assertEqual(S.cep_city("01001000", cache), ("Exemplópolis", "ES"), "guardada")
        self.assertEqual(S.cep_city("02000000", cache), ("Vila Exemplo", "ES"))
        self.assertEqual(requests, ["https://viacep.com.br/ws/02000000/json/"], "o ViaCEP só com o CEP, nada mais")
        S.http_json = lambda u, timeout=15: (_ for _ in ()).throw(OSError("sem rede"))
        self.assertEqual(S.cep_city("01000000", {}), (None, None))
