"""Google Cloud Vision (identificar por foto) e SerpApi (Fotos da internet e Preço de mercado) no InventarIA."""
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock

from _boot import UnitBase, helpers, server as S
from assistant import definitions_inventaria as definitions  # noqa: E402
from shared import api_versions  # noqa: E402


class _FakeApi:
    """Servidor HTTP local simples para simular Google Cloud Vision e SerpApi."""

    def __init__(self):
        self.route_list = {}
        self.requests = []
        self._srv = None

    def __enter__(self):
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _resp(self, method):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n).decode("utf-8", "replace") if n else ""
                full_path = self.path.split("?", 1)[0]
                owner.requests.append((method, self.path, body))
                fn = owner.route_list.get(full_path)
                if not fn:
                    b = b'{"error": "not found"}'
                    self.send_response(404)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                    return
                r = fn(self.path, body)
                code_id, datum = r if isinstance(r, tuple) else (200, r)
                b = json.dumps(datum).encode("utf-8")
                self.send_response(code_id)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                self._resp("GET")

            def do_POST(self):
                self._resp("POST")

        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.base = f"http://127.0.0.1:{self._srv.server_address[1]}"
        threading.Thread(target=self._srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *a):
        self._srv.shutdown()
        self._srv.server_close()


class ExternalApisUnit(UnitBase):
    def setUp(self):
        super().setUp()
        self.tv = self.item("sal-007")
        self.photo = "vision1234567890.jpg"
        os.makedirs(S.PHOTOS_DIR, exist_ok=True)
        with open(os.path.join(S.PHOTOS_DIR, self.photo), "wb") as fp:
            fp.write(S._TEST_JPG)
        self.store.update_item(self.tv["id"], {"photos": [self.photo]}, "Ana")

    def test_the_version_of_the_vision_comes_from_the_table(self):
        with _FakeApi() as api, mock.patch.object(S, "VISION_API", api.base + "/{v}/images"), mock.patch.dict(api_versions._now, vision="v2"):
            S.write_secrets({"vision": {"key": "chave-vision"}})
            api.route_list["/v2/images"] = lambda p, c: {"responses": [{"labelAnnotations": []}]}
            self.assertTrue(S.testar_vision()["ok"])

    def test_vision_identificar_testar_cota_e_erros(self):
        with _FakeApi() as api, mock.patch.object(S, "VISION_API", api.base + "/vision"):
            # sem chave
            self.assertFalse(S.testar_vision()["ok"])

            S.write_secrets({"vision": {"key": "chave-vision"}})
            api.route_list["/vision"] = lambda p, c: {
                "responses": [{
                    "logoAnnotations": [{"description": "MarcaX"}],
                    "webDetection": {
                        "bestGuessLabels": [{"label": "Cafeteira Expressa 2000"}],
                        "webEntities": [{"description": "Cafeteira", "score": 0.9}, {"description": "Inox", "score": 0.6}],
                        "pagesWithMatchingImages": [{"pageTitle": "<b>Cafeteira Expressa</b> - Loja"}],
                    },
                }]
            }
            r = S.testar_vision()
            self.assertTrue(r["ok"])
            self.assertEqual(r["cota"]["usadas"], 1)
            self.assertEqual((r["cota"]["limite"], r["cota"]["gratis"]), (900, 1000), "para antes de o Google cobrar")

            # funciona mesmo com IA desligada
            self.store.settings["ai"] = False
            res = S.ai_identify_item({"item": self.tv["id"]})
            self.assertEqual(res["via"], "vision")
            self.assertIn("MarcaX", res["item"]["name"])
            self.assertIn("Cafeteira Expressa 2000", res["item"]["name"])
            self.assertEqual(S.vision_status()["cota"]["usadas"], 2)

            # Com a IA ligada, Vision entra só como pista auxiliar no prompt da IA (não devolve tags cruas em inglês)
            self.store.settings["ai"] = True
            seen_prompts = []
            def fake_generate(name, prompt, entity, files):
                seen_prompts.append(prompt)
                return {"name": "Cafeteira Expressa MarcaX", "brand": "MarcaX", "model": "EX-2000", "details": "Cafeteira em inox.", "cat": "cozinha", "value": 450, "resumo": "Cafeteira em inox."}
            with mock.patch.object(S, "photo_entity", return_value="ai_task.teste"), \
                 mock.patch.object(S, "MEDIA_ROOT", S.PHOTOS_DIR), \
                 mock.patch.object(S, "ai_generate", side_effect=fake_generate):
                res_ia = S.ai_identify_item({"item": self.tv["id"]})
            self.assertNotEqual(res_ia.get("via"), "vision")
            self.assertEqual(res_ia["item"]["name"], "Cafeteira Expressa MarcaX")
            self.assertEqual((res_ia["item"]["brand"], res_ia["item"]["model"]), ("MarcaX", "EX-2000"))
            self.assertEqual(res_ia["item"]["cat"], "cozinha")
            self.assertIn("MarcaX", seen_prompts[0])
            self.assertIn("confira olhando a foto real", seen_prompts[0])

            # no limite do mês (aqui, o que a pessoa pôs), nem pergunta: sem a IA, diz por quê; com ela, só fica sem a pista
            S.write_secrets({"vision": {"key": "chave-vision", "limite": S.vision_quota()["usadas"]}})
            asked = len(api.requests)
            self.assertEqual((S.vision_quota()["restam"], S.testar_vision()), (0, {"ok": False, "msg": S.VISION_ENDED}))
            self.store.settings["ai"] = False
            with self.assertRaisesRegex(S.ApiError, "Voltam no dia 1º"):
                S.ai_identify_item({"item": self.tv["id"]})
            self.assertEqual(len(api.requests), asked)
            S.write_secrets({"vision": {"key": "chave-vision"}})

            # resposta sem match com IA desligada -> 422
            self.store.settings["ai"] = False
            api.route_list["/vision"] = lambda p, c: {"responses": [{"webDetection": {}}]}
            self.assertApiError(422, S.ai_identify_item, {"item": self.tv["id"]})

            # erros HTTP e erro no payload
            api.route_list["/vision"] = lambda p, c: (403, {"error": {"message": "API key invalid"}})
            with self.assertLogs("inventaria", "INFO") as reg:  # O texto deles só no Registro
                r = S.testar_vision()
            self.assertEqual((r["ok"], r["msg"]), (False, "O Google recusou a chave do Vision. Confira a chave e se a API Cloud Vision está ligada no Google Cloud."))
            self.assertIn("403 API key invalid", " ".join(reg.output))
            api.route_list["/vision"] = lambda p, c: (500, {"error": {"message": "Internal"}})
            self.assertEqual(S.testar_vision()["msg"], "O Google Cloud Vision falhou. Tente de novo mais tarde.")
            with mock.patch.object(S, "VISION_API", f"http://127.0.0.1:{helpers.free_port()}/vision"):
                self.assertEqual(S.testar_vision()["msg"], "O Google Cloud Vision não respondeu. Tente de novo.")
            api.route_list["/vision"] = lambda p, c: (429, {"error": {"message": "Quota"}})
            self.assertFalse(S.testar_vision()["ok"])
            api.route_list["/vision"] = lambda p, c: {"responses": [{"error": {"message": "Bad image"}}]}
            self.assertEqual(S.testar_vision()["msg"], "O Google Cloud Vision não conseguiu ler esta foto. Tente outra.")

    def test_serpapi_conta_fotos_e_mercado(self):
        with _FakeApi() as api, mock.patch.object(S, "SERPAPI_API", api.base + "/serp"), \
                mock.patch.object(S, "SERPAPI_ACCOUNT", api.base + "/account"):
            self.assertFalse(S.testar_serpapi()["ok"])
            S.write_secrets({"serpapi": {"key": "chave-serp", "fotos": True, "mercado": True}})

            api.route_list["/account"] = lambda p, c: {"searches_per_month": 250, "this_month_usage": 15, "total_searches_left": 235}
            r = S.testar_serpapi()
            self.assertTrue(r["ok"])
            self.assertEqual(r["cota"]["restam"], 235)

            # Fotos da internet via Google Imagens
            api.route_list["/serp"] = lambda p, c: {
                "images_results": [
                    {"original": "https://exemplo.com/foto1.jpg", "link": "https://exemplo.com/prod1"},
                    {"thumbnail": "https://exemplo.com/foto2.jpg", "link": "https://exemplo.com/prod2"},
                ]
            }
            imgs = S.serpapi_find_images("TV 55", "4K")
            self.assertEqual(len(imgs["pairs"]), 2)
            self.assertEqual(S.serpapi_status()["cota"]["usadas"], 16)

            # O mês do plano virou sem ninguém testar a chave: a conta recomeça, e as buscas seguintes contam no mês novo
            api.route_list["/account"] = lambda p, c: {"searches_per_month": 250, "this_month_usage": 250, "total_searches_left": 0, "plan_renewal_date": "2027-01-16"}
            with mock.patch.object(S, "_current_day", lambda: "2027-01-15"):
                S.testar_serpapi()
                self.assertEqual(S.serpapi_status()["cota"]["restam"], 0, "ainda no mês dele")
            with mock.patch.object(S, "_current_day", lambda: "2027-01-16"):
                self.assertEqual(S.serpapi_status()["cota"]["restam"], 250)
                S.serpapi_find_images("TV 55", "4K")
                self.assertEqual((S.serpapi_status()["cota"]["usadas"], S.serpapi_status()["cota"]["restam"]), (1, 249))
            api.route_list["/account"] = lambda p, c: {"searches_per_month": 250, "this_month_usage": 16, "total_searches_left": 234}
            S.testar_serpapi()

            # Preço de mercado via Google Shopping (filtra acessório, modelo errado e extremos; estima usado em ~70% quando só há novos)
            self.store.settings["ai"] = False
            api.route_list["/serp"] = lambda p, c: {
                "shopping_results": [
                    {"title": "Capa controle TV 55", "extracted_price": 25.0, "source": "Loja A", "product_link": "https://loja.com/capa"},
                    {"title": "Smart TV 55 4K", "extracted_price": 2400.0, "source": "Amazon.com.br", "product_link": "https://amazon.com.br/dp/B000000001"},
                    {"title": "Smart TV 55 4K", "extracted_price": 2600.0, "source": "Magalu", "product_link": "https://magazineluiza.com.br/tv"},
                    {"title": "Smart TV 55 4K", "extracted_price": 2800.0, "source": "Casas Bahia", "product_link": "https://casasbahia.com.br/tv"},
                    {"title": "Smart TV 55 4K", "extracted_price": 9900.0, "source": "Loja Fora", "product_link": "https://lojafora.com.br/tv"},
                ]
            }
            m = S.research_market(self.tv["id"])
            self.assertEqual(m["preco_medio"], 1820.0)  # 70% de R$ 2.600
            self.assertEqual(m["preco_min"], 1680.0)
            self.assertEqual(m["preco_max"], 1960.0)
            self.assertEqual(m["resumo"], "Estimativa: 70% do preço de um novo, em 3 anúncios do Google Shopping, entre R$\u00a02.400,00 e R$\u00a02.800,00. " + S.ML_NOT_SEPARATED, "a resposta de mentira não traz os filtros de novo e usado")
            self.assertIn("R$\u00a02.400,00", m["resumo"])
            self.assertNotIn("9.900", m["resumo"])
            self.assertEqual(len(m["fontes"]), 3)
            self.assertEqual(S.serpapi_status()["cota"]["usadas"], 18)  # O Google Shopping e os usados do Mercado Livre

            # Quando há anúncios explicitamente usados, usa o preço direto sem desconto
            api.route_list["/serp"] = lambda p, c: {
                "shopping_results": [
                    {"title": "Smart TV 55 4K Usada", "second_hand_condition": "Usado", "extracted_price": 1700.0, "source": "OLX", "product_link": "https://olx.com.br/tv1"},
                    {"title": "Smart TV 55 4K Seminova", "extracted_price": 1900.0, "source": "ML", "product_link": "https://ml.com.br/tv2"},
                    {"title": "Smart TV 55 4K", "extracted_price": 2800.0, "source": "Loja Nova", "product_link": "https://lojanova.com.br/tv"},
                ]
            }
            mu = S.serpapi_find_grocery(self.tv)
            self.assertEqual(mu["preco_medio"], 1800.0)  # A média dos dois do meio
            self.assertEqual(mu["resumo"], "Preço de usado em 2 anúncios do Google Shopping, entre R$\u00a01.700,00 e R$\u00a01.900,00. Um novo sai por R$\u00a02.800,00. " + S.ML_NOT_SEPARATED)

            # Fallback para Amazon quando Google Shopping volta vazio
            def serp_fb(p, c):
                if "engine=google_shopping" in p:
                    return {"shopping_results": []}
                return {"organic_results": [
                    {"title": "Smart TV 55", "extracted_price": 2500.0, "link_clean": "https://www.amazon.com.br/dp/B000000002/"},
                ]}

            api.route_list["/serp"] = serp_fb
            m2 = S.serpapi_find_grocery(self.tv)
            self.assertEqual(m2["preco_medio"], 1750.0)  # 70% de 2500 (novo na Amazon)
            self.assertIn("em 1 anúncio da Amazon, por R$\u00a02.500,00", m2["resumo"])

            # Sem resultado, em português e sem o inglês do SerpApi
            api.route_list["/serp"] = lambda p, c: {"error": "Google hasn't returned any results for this query."}
            with self.assertRaises(S.ApiError) as cm:
                S.serpapi_ask(S.SERPAPI_API, {"q": "x"})
            self.assertEqual(cm.exception.status, 404)
            self.assertEqual(cm.exception.msg, "Nenhum preço encontrado para este item. Tente com a marca e o modelo no nome.")
            api.route_list["/serp"] = lambda p, c: {"error": "Unsupported parameter."}
            with self.assertRaises(S.ApiError) as cm:
                S.serpapi_ask(S.SERPAPI_API, {"q": "x"})
            self.assertNotIn("Unsupported", str(cm.exception))

            # Limite esgotado e erro de chave
            api.route_list["/account"] = lambda p, c: {"searches_per_month": 250, "plan_searches_left": 0}
            self.assertFalse(S.testar_serpapi()["ok"])
            api.route_list["/account"] = lambda p, c: (401, {"error": "Invalid API key"})
            self.assertFalse(S.testar_serpapi()["ok"])
            api.route_list["/account"] = lambda p, c: (429, {"error": "Limit"})
            self.assertFalse(S.testar_serpapi()["ok"])

    def test_rotas_integracoes_nao_vazam_chaves(self):
        class _H:
            def __init__(self, body=None):
                self._b = body
                self.out = None
                self.code_id = 200

            def read_body(self):
                return self._b

            def send_json(self, d, code_id=200):
                self.out, self.code_id = d, code_id

            def admins_only(self, path):  # Aqui, quem pede administra (o não está no integration/test_who_is_admin.py)
                pass

        h = _H({"vision": {"key": "segredo-vis"}, "serpapi": {"key": "segredo-serp", "fotos": True, "mercado": False}})
        S.r_integrations_put(h, {})
        self.assertTrue(h.out["vision"]["tem_chave"])
        self.assertTrue(h.out["serpapi"]["tem_chave"])
        self.assertFalse(h.out["serpapi"]["mercado"])
        self.assertNotIn("segredo-vis", str(h.out))
        self.assertNotIn("segredo-serp", str(h.out))

        # atualiza só opção mercado mantendo chave
        h2 = _H({"serpapi": {"mercado": True}})
        S.r_integrations_put(h2, {})
        self.assertTrue(h2.out["serpapi"]["mercado"])
        self.assertEqual(S.serpapi_key(), "segredo-serp")

        # GET não vaza chaves
        h3 = _H()
        S.r_integrations_get(h3, {})
        self.assertTrue(h3.out["vision"]["tem_chave"])
        self.assertNotIn("segredo", str(h3.out))

        # Apagar limpa chaves
        h4 = _H({"vision": None, "serpapi": None})
        S.r_integrations_put(h4, {})
        self.assertFalse(h4.out["vision"]["tem_chave"])
        self.assertFalse(h4.out["serpapi"]["tem_chave"])

    def test_ferramentas_preco_mercado_e_cotas(self):
        from ai import tools_inventaria as F
        with _FakeApi() as api, mock.patch.object(S, "SERPAPI_API", api.base + "/serp"), \
             mock.patch.object(S, "SERPAPI_ACCOUNT", api.base + "/account"):
            S.write_secrets({"vision": {"key": "k-vis"}, "serpapi": {"key": "k-serp", "fotos": True, "mercado": True}})
            self.store.settings["ai"] = False
            api.route_list["/account"] = lambda p, c: {"searches_per_month": 250, "this_month_usage": 12, "total_searches_left": 238}
            api.route_list["/serp"] = lambda p, c: {
                "shopping_results": [
                    {"title": "TV 55 4K", "extracted_price": 2400.0, "source": "Loja A", "product_link": "https://loja.com/a"},
                    {"title": "TV 55 4K", "extracted_price": 2600.0, "source": "Loja B", "product_link": "https://loja.com/b"},
                ]
            }
            names = {f["nome"] for f in definitions.item_list(only_enabled=True)}
            self.assertIn("preco_mercado", names)
            self.assertIn("cotas", names)
            res = json.loads(F.call_fn("preco_mercado", {"id": self.tv["id"]}))
            self.assertTrue(res["novo"])
            self.assertEqual(res["preco_medio"], 1750.0)  # 70% de R$ 2.500 (anúncios novos)
            res2 = json.loads(F.call_fn("preco_mercado", {"id": self.tv["id"]}))
            self.assertFalse(res2["novo"])
            quotas = json.loads(F.call_fn("cotas", {}))
            self.assertEqual(quotas["app"], "InventarIA")
            self.assertEqual({x["nome"] for x in quotas["apis"]}, {"Google Cloud Vision", "SerpApi"})
            # O saldo de verdade da conta (antes, um argumento a mais na chamada deixava sempre o guardado, e aqui, nada)
            self.assertEqual(next((x["usadas"], x["limite"], x["restam"]) for x in quotas["apis"] if x["nome"] == "SerpApi"), (12, 250, 238))
            self.assertNotIn("k-vis", str(quotas))
            self.assertNotIn("k-serp", str(quotas))


if __name__ == "__main__":
    unittest.main()
