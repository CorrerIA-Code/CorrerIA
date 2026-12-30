"""As regras de privacidade do AGENTS.md, conferidas no que sai do app de verdade (todos os pedidos que chegam às lojas
falsas, aos serviços e ao Home Assistant falso): o e-mail da pessoa nunca sai, cada chave só vai para o serviço dela (a
senha da Shopee nem isso: só a assinatura), as chaves não ficam no config.json nem no arquivo exportado, e as fotos
lidas pela IA não ficam na pasta de mídia."""
import base64
import json
import os

from support import Scenario, category, kept

EMAIL = "davi.souza@exemplo.com.br"
KEYS = {"brave": "chave-brave-secreta", "google": "chave-google-secreta", "shopee": "senha-shopee-secreta", "instagram": "token-instagram-secreto",
          "aliexpress": "segredo-aliexpress-secreto", "serpapi": "chave-serpapi-secreta"}


class Privacy(Scenario):
    def setUp(self):
        super().setUp()
        S, lj = self.S, self.stores
        S.write_secrets({"brave": {"key": KEYS["brave"]}, "google": {"key": KEYS["google"]},
                          "shopee": {"app_id": "18300000001", "secret": KEYS["shopee"]}, "aliexpress": {"app_key": "512345", "secret": KEYS["aliexpress"]},
                          "serpapi": {"key": KEYS["serpapi"]},
                          "instagram": {"token": KEYS["instagram"], "ig_id": "99", "usuario": "casa"}})
        lj.route_list["/brave"] = lambda p: {"web": {"results": [{"url": "https://www.mercadosol.exemplo", "title": "Mercado Sol"}]}}
        lj.route_list["/google/nearby"] = lambda p: {"places": []}
        lj.route_list["/google/texto"] = lambda p: {"places": []}
        lj.route_list["/overpass"] = lambda p: {"elements": [{"type": "node", "lat": -23.504, "lon": -46.65, "tags": {"name": "Mercado Solaris", "shop": "supermarket"}}]}
        lj.route_list["/shopee"] = lambda p: {"data": {"productOfferV2": {"nodes": []}}}
        lj.route_list["/aliexpress"] = lambda p: {"aliexpress_affiliate_product_query_response": {"resp_result": {"resp_code": 405}}}
        lj.route_list["/serpapi"] = lambda p: {"organic_results": [], "shopping_results": []}
        lj.route_list["/serpapi/account"] = lambda p: {"searches_per_month": 250, "this_month_usage": 1, "total_searches_left": 249}
        lj.route_list["/graph/99"] = lambda p: {"business_discovery": {"username": "instagram", "media": {"data": []}}, "id": "99"}
        lj.route_list["/graph/debug_token"] = lambda p: {"data": {"expires_at": 0}}
        self.ha.ai_answers("", {"lojas": [{"rede": "Mercado Solaris", "distancia_km": 1.0}], "lista": [], "ofertas": [], "cupons": []})
        self.config(email=EMAIL, usuario=EMAIL, categorias=["mercados", "online"], lista=[{"produto": "Leite integral"}],
                    lojas={"adicionar": [{"nome": "Açougue Boi", "categoria": "mercados", "site": "@boi"}]})

    def all_that_left(self):
        return json.dumps(self.stores.requests, ensure_ascii=False, default=str) + self.ha.all_that_arrived()

    def runs_all(self):
        S = self.S
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        S.map_stores(S.load_config(), ["mercados"], force=True)
        S.probe_stores(S.load_config())
        S.product_by_ean("7896004000855", S.load_config())
        for f in (S.testar_brave, S.testar_google, S.testar_shopee, S.testar_aliexpress, S.testar_serpapi, S.testar_instagram, lambda: S.testar_ia("busca")):
            f()

    def test_o_email_do_dono_nunca_sai(self):
        self.runs_all()
        has_left = self.all_that_left()
        self.assertIn("Leite integral", has_left, "a conferência vê o que sai")
        self.assertNotIn(EMAIL, has_left)
        self.assertNotIn("davi.souza", has_left.lower())
        self.assertNotIn("@exemplo.com.br", has_left.lower())

    def test_cada_chave_so_vai_para_o_seu_servico(self):
        self.runs_all()
        owners = {"brave": "/brave", "google": "/google/", "instagram": "/graph/", "serpapi": "/serpapi"}
        for name, key in KEYS.items():
            with self.subTest(chave=name):
                self.assertNotIn(key, self.ha.all_that_arrived(), "nem para a IA nem para o Home Assistant")
                outside = [p[1] for p in self.stores.requests if key in json.dumps(p, ensure_ascii=False, default=str) and not p[1].startswith(owners.get(name, "/nunca"))]
                self.assertEqual(outside, [], f"a chave {name} só vai para o serviço dela")
        self.assertTrue(self.stores.requests_of("/shopee"), "a Shopee foi consultada (só com a assinatura)")
        self.assertTrue(self.stores.requests_of("/aliexpress"), "o AliExpress foi consultado (só com a assinatura)")

    def test_chaves_fora_do_config_e_da_pagina(self):
        S = self.S
        cfg_txt = repr(kept(S, S.CONFIG))
        for key in KEYS.values():
            self.assertNotIn(key, cfg_txt)
            self.assertNotIn(key.encode(), S.download_database(), "nem o banco que se baixa")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(oct(os.stat(S.SECRETS).st_mode & 0o777), "0o600")
        exported = S.export_data("json")[0].decode()
        for key in list(KEYS.values()) + [EMAIL]:
            self.assertNotIn(key, exported, "o arquivo exportado não leva chave nem e-mail")

    def test_fotos_nao_ficam_na_pasta_de_midia(self):
        S, ha = self.S, self.ha
        self.offers({"categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0)])]})
        ha.ai_answers("foto ou mensagem", {"itens": [{"produto": "Café"}]})
        ha.ai_answers("Ler os encartes", {"ofertas": [{"produto": "Café", "preco": 9.9}]})
        jpg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"\0" * 200).decode()
        for job in (S.reading_starts({"imagens": [jpg]}), S.flyer_starts({"imagens": [jpg], "loja": "Mercado Sol"})):
            self.waits(lambda: S.READINGS[job]["status"] != "lendo", msg="a leitura não terminou")
        self.assertEqual(os.listdir(os.path.join(S.MEDIA, "economia")), [], "as fotos saem da pasta de mídia depois de lidas")
        attachments = [a for c in ha.ai_calls for a in c.get("attachments") or []]
        self.assertEqual(len(attachments), 2)
        self.assertTrue(all(a["media_content_id"].startswith("media-source://media_source/local/economia/") for a in attachments))
