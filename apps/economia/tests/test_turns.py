"""A vez das lojas e dos itens: o que não cabe numa busca vai na frente na seguinte, e nada fica de fora para sempre. A lista comprida, as muitas
lojas de uma cidade grande e o site das lojas que o mapa traz sem ele."""
import json
import re
import time
import urllib.parse
from unittest import mock

from support import Scenario, category

NAMES = ["Arroz", "Feijão", "Café", "Açúcar", "Sal", "Óleo", "Macarrão", "Farinha", "Leite", "Manteiga"]


def offer(name, price):
    return f'<script type="application/ld+json">{json.dumps({"@type": "Product", "name": name, "offers": {"price": price}})}</script>'


class Turns(Scenario):
    def setUp(self):
        super().setUp()
        for patch in (mock.patch.object(time, "sleep", lambda s: None),):
            patch.start()
            self.addCleanup(patch.stop)

    def names(self, n):
        return [f"{NAMES[i % len(NAMES)]} tipo {i + 1}" for i in range(n)]

    def items(self, n):
        return [{"produto": p} for p in self.names(n)]

    def search(self, how):
        """Uma busca: o que cada loja foi perguntada, na ordem."""
        asked = []
        self.S.reset_query()
        with mock.patch.object(self.S, "site_search", lambda origin, m, term, force=False: asked.append((origin, term)) or []), \
             mock.patch.object(self.S, "search_catalog", lambda urls, name, n=2: asked.append((urls[0], name)) or []), \
             mock.patch.object(self.S, "download_catalog", lambda origin, m: {"urls": [origin], "precos": {}}):
            how(self.S.load_config())
        return asked

    def test_a_lista_comprida_e_procurada_em_voltas(self):
        S, store = self.S, "https://loja-sol.com.br"
        S.write_json(S.SITE_STORES, {store: {"nome": "Mercado Sol", "paginas": True}})
        self.config(lista=self.items(163))
        rounds = [{term for _, term in self.search(S.search_catalogs)} for _ in range(5)]
        self.assertEqual([len(r) for r in rounds], [40] * 5)
        self.assertEqual(set.union(*rounds), set(self.names(163)), "em cinco buscas, a lista toda")
        self.assertEqual(rounds[0], set(self.names(40)), "a primeira segue a ordem da lista")
        self.assertFalse(set.intersection(*rounds[:4]), "nenhum repete antes de todos terem a vez")

    def test_a_tela_diz_o_que_ficou_e_o_preco_de_antes_continua(self):
        S, store = self.S, "https://loja-sol.com.br"
        S.write_json(S.SITE_STORES, {store: {"nome": "Mercado Sol", "paginas": True}})
        self.config(lista=self.items(60))
        self.search(S.search_catalogs)
        self.assertEqual(S.turns.notice(), ["Não coube tudo nesta busca: 20 itens em 1 loja ficaram para a próxima. Os preços de antes continuam."])
        last, first = self.names(60)[-1], self.names(60)[0]
        self.assertEqual((S._is_muted(last, "Mercado Sol"), S._is_muted(first, "Mercado Sol")), (True, False), "só o que ficou guarda o preço de antes")
        old = {"mercados": category("mercados", [("sol", "Mercado Sol", 1.0)])}
        before = {"lista": [{"produto": p, "precos": {"sol": 9.9}} for p in (first, last)]}
        stays, _ = S._what_stays(before, old, ["mercados"], [], {first, last})
        self.assertEqual({p: e["precos"] for p, e in stays.items()}, {last: {"sol": 9.9}})
        S.note_silent()
        self.assertEqual(S.no_response(), {}, "ficar para a próxima não é não responder")

    def test_muitas_lojas_com_busca_no_site(self):
        S = self.S
        S.write_json(S.SITE_STORES, {f"https://loja{i}.com.br": {"nome": f"Loja {i}", "busca": "/busca?q={}"} for i in range(20)})
        self.config(lista=self.items(20), categorias=["mercados", "online"])
        asked = self.search(S.search_sites)
        self.assertEqual(len(asked), 90, "o ritmo de sempre: 15 por loja, 90 no total")
        self.assertEqual(len({o for o, _ in asked}), 6)
        self.assertEqual(S.turns.notice(), ["Não coube tudo nesta busca: 5 itens em 6 lojas e 14 lojas inteiras ficaram para a próxima. Os preços de antes continuam."])
        seen = {o for o, _ in asked}
        for _ in range(3):
            seen |= {o for o, _ in self.search(S.search_sites)}
        self.assertEqual(len(seen), 20, "em quatro buscas, as vinte lojas")

    def test_um_item_so_passa_por_todas_as_lojas(self):
        S = self.S
        S.write_json(S.SITE_STORES, {f"https://loja{i}.com.br": {"nome": f"Loja {i}", "busca": "/busca?q={}"} for i in range(20)})
        self.config(lista=self.items(3), categorias=["mercados", "online"])
        asked = self.search(lambda cfg: S.search_sites(cfg, items=[self.names(1)[0]]))
        self.assertEqual(len({o for o, _ in asked}), 20)
        self.assertEqual(S.turns.notice(), [])

    def test_a_loja_que_nao_responde_vai_para_o_fim_da_fila(self):
        S = self.S
        S.write_json(S.SITE_STORES, {f"https://loja{i}.com.br": {"nome": f"Loja {i}", "busca": "/busca?q={}"} for i in range(12)})
        self.config(lista=self.items(15), categorias=["mercados", "online"])

        def mute(origin, m, term, force=False):
            asked.append(origin)
            raise OSError("fora do ar")
        firsts = []
        for _ in range(2):
            asked = []
            S.reset_query()
            with mock.patch.object(S, "site_search", mute):
                S.search_sites(S.load_config())
            firsts.append(set(asked))
        self.assertFalse(firsts[0] & firsts[1], "as seis mudas não tomam a vez das outras")

    def test_a_vez_da_loja_e_do_item_que_sairam_some(self):
        S = self.S
        S.write_json(S.SITE_STORES, {"https://a.com.br": {"nome": "Loja A", "busca": "/b?q={}"}, "https://b.com.br": {"nome": "Loja B", "busca": "/b?q={}"}})
        self.config(lista=self.items(2), categorias=["online"])
        self.search(S.search_sites)
        S.write_json(S.SITE_STORES, {"https://a.com.br": {"nome": "Loja A", "busca": "/b?q={}"}})
        self.config(lista=self.items(1), categorias=["online"])
        self.search(S.search_sites)
        self.assertEqual({o: set(v) for o, v in S.read_json(S.turns.TURNS, {})["busca"].items()}, {"https://a.com.br": {"", S.norm(self.names(1)[0])}})

    def test_paginas_de_ofertas(self):
        S, b = self.S, self.stores.base
        for i in range(10):
            self.stores.pages[f"/of{i}/"] = (200, "".join(offer(f"Arroz Marca{j} 5 kg", 20 + j) for j in range(3)) + "".join(
                f"<li>{n} R$ {5 + k},90</li>" for k, n in enumerate(["Leite Integral 1 L", "Café Torrado 500 g"])), "text/html")
        S.write_json(S.PROBE_FILE, {"mercados": {f"loja {i}": {"como": "ofertas_site", "url": f"{b}/of{i}/", "nome": f"Loja {i}"} for i in range(10)}})
        long_list = [{"produto": f"Coisa rara {i}"} for i in range(60)] + [{"produto": "Arroz 5 kg"}]
        cfg = self.config(lista=long_list)
        S.reset_query()
        res = S.search_offer_pages(cfg, ["mercados"], {})
        self.assertEqual(len(res), 8, "oito páginas abertas numa busca")
        self.assertIn("Arroz 5 kg", res[0][1], "o 61º item da lista também é procurado na página")
        self.assertEqual(S.turns.notice(), ["Não coube tudo nesta busca: 2 lojas inteiras ficaram para a próxima. Os preços de antes continuam."])
        S.reset_query()
        self.assertEqual(len(S.search_offer_pages(cfg, ["mercados"], {})), 10, "as lidas há pouco saem do que está guardado; as duas que faltavam, do site")
        self.assertEqual(S.turns.notice(), [])


class ManyStores(Scenario):
    def places(self, n, kind="Farmácia"):
        return [{"nome": f"{kind} {chr(65 + i // 26)}{chr(97 + i % 26)}lume", "categoria": "farmacias", "endereco": f"Rua {i}", "distancia_km": round(0.1 * (i // 10 + 1), 1),
                 "fonte": "OpenStreetMap", "lat": -23.5 + i * 0.004, "lon": -46.6} for i in range(n)]

    def test_todas_as_lojas_da_distancia(self):
        S = self.S
        cfg = self.config(raio_km=5, categorias=["farmacias"])
        with mock.patch.object(S, "home", lambda cfg=None: (-23.5, -46.6)), mock.patch.object(S, "osm_stores", lambda *a, **k: self.places(78)):
            stores = S.map_stores(cfg, ["farmacias"], force=True)
        self.assertEqual(len(stores["farmacias"]), 78)
        self.assertEqual([l["distancia_km"] for l in stores["farmacias"]], sorted(l["distancia_km"] for l in stores["farmacias"]), "da mais perto para a mais longe")
        cats = []
        S.apply_map(cats, stores, cfg)
        self.assertEqual(len(cats[0]["lojas"]), 78, "e todas entram na tela")
        self.assertIn("Lojas do raio, pelo mapa (as 25 mais perto, de 78, com a distância certa)", S.map_txt(dict(cfg, _mapa=stores), "farmacias"))
        self.assertIn("(são estas que existem perto da casa, com a distância certa)", S.map_txt(dict(cfg, _mapa={"farmacias": stores["farmacias"][:3]}), "farmacias"))

    def test_o_site_de_cada_uma_e_perguntado_em_voltas(self):
        S, asked = self.S, []
        cfg = self.config(raio_km=5, categorias=["farmacias"])
        with mock.patch.object(S, "home", lambda cfg=None: (-23.5, -46.6)), mock.patch.object(S, "osm_stores", lambda *a, **k: self.places(78)), \
             mock.patch.object(S, "google_key", lambda: "k"), mock.patch.object(S, "google_stores", lambda *a: []), mock.patch.object(S, "google_scan", lambda *a: []), \
             mock.patch.object(S, "google_site", lambda name, *a: asked.append(name) or {"site": f"https://{S.slug(name)}.com.br"}):
            left = []
            for _ in range(3):
                stores = S.map_stores(cfg, ["farmacias"], force=True)["farmacias"]
                left.append(S.read_json(S.MAP_STORES, {})["sem_site"])
        self.assertEqual((left, len(asked), len(set(asked))), ([48, 18, 0], 78, 78), "nenhuma é perguntada duas vezes antes de todas")
        self.assertTrue(all(l["site"] for l in stores))

    def test_o_teste_das_lojas_diz_de_quantas_falta_o_site(self):
        S, asked = self.S, []
        cfg = self.config(raio_km=5, categorias=["farmacias"], ia=False)
        stores = [{"nome": l["nome"], "endereco": None} for l in self.places(40)]
        with mock.patch.object(S, "brave_key", lambda: "k"), mock.patch.object(time, "sleep", lambda s: None), \
             mock.patch.object(S, "site_via_brave", lambda name, city, key: asked.append(name)):
            left = []
            for _ in range(3):
                left.append(S.left_to_ask(stores, cfg))
                S.sites_by_ai(cfg, stores)
        self.assertEqual((left, len(asked), len(set(asked))), ([25, 10, 0], 40, 40))
        with mock.patch.object(S, "tracked_stores", lambda cfg, cats: [("farmacias", "f", l["nome"], dict(l, lat=None)) for l in self.places(3)]), \
             mock.patch.object(S, "sites_by_ai", lambda *a, **k: {}), mock.patch.object(S, "left_to_ask", lambda *a: 48), \
             mock.patch.object(S, "testa_preco_loja", lambda *a: {"como": "nenhum", "passos": []}), mock.patch.object(S, "refreshes_direct", lambda *a, **k: None):
            S.probe_stores(cfg)
        self.assertTrue(S.PROBE["resumo"].endswith("Falta procurar o site de 48 lojas: toque de novo em Encontrar lojas."), S.PROBE["resumo"])

    def test_o_site_testado_ha_mais_tempo_vai_antes(self):
        S, tested = self.S, []
        S.write_json(S.SITE_STORES, {f"https://loja{i}.com.br": {"nome": f"Loja {i}", "em": f"2026-01-{i + 1:02d}T00:00:00+00:00"} for i in range(9)})
        cands = {f"https://loja{i}.com.br": (f"Loja {i}", "mercados") for i in range(8, -1, -1)} | {"https://nova.com.br": ("Loja nova", "mercados")}
        with mock.patch.object(S, "site_candidates", lambda cfg: cands), mock.patch.object(S, "testa_site", lambda o, cep: tested.append(o) or {"vtex": False, "permite": False, "em": S.dates.now()}):
            S.refreshes_direct(self.config(), max_novas=6)
        self.assertEqual([re.sub(r"\D", "", urllib.parse.urlsplit(o).netloc) for o in tested], ["", "0", "1", "2", "3", "4"])
