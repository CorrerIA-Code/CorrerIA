"""Comparar pelo sentido (os vetores do Gemini pelo CorrerIA; Sem a chave própria): o transporte (embeddings.py), o cache, a escolha, o Uso da IA, a
regra do item_offers e as rotas. Vetores falsos e servidores falsos: nenhum pedido sai para a rede."""
import json
import math
import os
import threading
import urllib.error
import urllib.request

from support import Scenario

MODEL = "gemini-embedding-001"
EMB = f"/gemini/models/{MODEL}:batchEmbedContents"
# os «sentidos» falsos: cada palavra puxa para um eixo; os nomes parecidos ficam perto, os outros longe
AXES = {"leite": 0, "integral": 1, "int": 1, "desnatado": 2, "batata": 3, "palha": 4, "ovo": 5, "ovos": 5, "ovomalte": 6,
         "achocolatado": 6, "arroz": 7, "farinha": 8, "cafe": 9, "condensado": 10}
WEIGHT = {"palha": 1.3, "farinha": 1.4, "condensado": 1.2}


def vector(text, dim=12):
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    v = [0.0] * dim
    for w in t.replace("-", " ").replace(".", " ").replace(",", " ").split():
        if w in AXES:
            v[AXES[w]] += WEIGHT.get(w, 1.0)
    v[11] += 0.05  # nenhum vetor zerado
    return v


def fake_gemini(stores, requests, code=200):
    def f(p):
        body = json.loads(p.body)
        requests.append((p.header_map, body))
        if code != 200:
            return code, {"error": {"message": "falso"}}
        return {"embeddings": [{"values": vector(r["content"]["parts"][0]["text"])} for r in body["requests"]]}
    stores.route_list[EMB] = f


def fake_correria(stores, requests, code=200):
    """Os vetores pela central do CorrerIA (a chave própria saiu)."""
    def f(p):
        requests.append(p.header_map)
        if code != 200:
            return code, {}
        return {"modelo": "gemini-embedding-001", "dim": 768, "vetores": [vector(t) for t in json.loads(p.body)["textos"]]}
    stores.route_list["/api/central/embeddings"] = f


def central(S, base, with_=True):
    os.makedirs(os.path.dirname(S.HUB_FILE), exist_ok=True)
    with open(S.HUB_FILE, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "url": base, "ip_url": None,
                   **({"embeddings": {"modelo": "gemini-embedding-001", "dim": 768, "rota": "/api/central/embeddings"}} if with_ else {})}, f)


class Transport(Scenario):
    def test_o_cache(self):
        sen = self.S.embeddings
        self.assertEqual(sen.cache_key("m", 768, " Leite  Integral "), sen.cache_key("m", 768, "leite integral"))
        self.assertNotEqual(sen.cache_key("m", 768, "leite"), sen.cache_key("outro", 768, "leite"), "outro modelo, outro vetor")
        self.assertNotEqual(sen.cache_key("m", 768, "leite"), sen.cache_key("m", 256, "leite"))
        file = os.path.join(self.folder, "vet.json")
        c = sen.Cache(file)
        c.put("m", 3, [("leite", [3, 4, 0])])
        v = sen.Cache(file).grab("m", 3, "LEITE")
        self.assertTrue(all(abs(a - b) < 0.001 for a, b in zip(v, [0.6, 0.8, 0])), v)
        self.assertIsNone(c.grab("m", 3, "arroz"))
        if os.name != "nt":
            self.assertEqual(os.stat(file).st_mode & 0o777, 0o600)
        c.MAX = 2
        c.put("m", 3, [("a", [1, 0, 0]), ("b", [0, 1, 0])])
        self.assertIsNone(c.grab("m", 3, "leite"), "o mais velho sai")
        with open(file, "w", encoding="utf-8") as f:
            f.write("quebrado")
        self.assertIsNone(sen.Cache(file).grab("m", 3, "a"))
        c.d = {sen.cache_key("m", 3, "x"): "!!"}
        self.assertIsNone(c.grab("m", 3, "x"))
        self.assertAlmostEqual(sen.cosine(sen.unit_price([1, 1]), sen.unit_price([1, 1])), 1.0)
        self.assertAlmostEqual(sen.cosine(sen.unit_price([1, 0]), sen.unit_price([0, 0])), 0.0)

    def test_pelo_gemini_em_lotes_e_uma_vez(self):
        sen, requests = self.S.embeddings, []
        fake_gemini(self.stores, requests)
        c = sen.Cache(os.path.join(self.folder, "vet.json"))
        texts = [f"Produto {i}" for i in range(250)] + ["Produto 1", "  "]
        out = sen.vectors(texts, lambda batch: sen.via_gemini(batch, "chave-teste", MODEL), c, MODEL)
        self.assertEqual(len(out), 250)
        self.assertEqual([len(b["requests"]) for _, b in requests], [100, 100, 50], "de 100 em 100")
        hdr, body = requests[0]
        self.assertEqual(hdr.get("X-Goog-Api-Key") or hdr.get("x-goog-api-key"), "chave-teste")
        self.assertEqual(body["requests"][0], {"model": "models/gemini-embedding-001", "content": {"parts": [{"text": "Produto 0"}]},
                                                "taskType": "SEMANTIC_SIMILARITY", "outputDimensionality": 768})
        sen.vectors(texts, lambda batch: sen.via_gemini(batch, "chave-teste", MODEL), c, MODEL)
        self.assertEqual(len(requests), 3, "o mesmo nome não é pedido de novo")
        self.assertAlmostEqual(math.sqrt(sum(x * x for x in out["Produto 0"])), 1.0, places=5)

    def test_a_espera_pedida_torta(self):
        """A cobertura: a resposta de erro que não se lê e o Retry-After que não é número: a espera de sempre."""

        class Err:
            headers = {"Retry-After": "logo"}

            def read(self, _n):
                raise OSError("caiu")

        self.assertEqual(self.S.embeddings._waits(Err(), 30), (30.0, {}))

    def test_os_erros_do_gemini(self):
        sen = self.S.embeddings
        for code, msg in ((403, r"recusou a chave \(403\)"), (500, "erro 500")):
            fake_gemini(self.stores, [], code)
            with self.assertRaisesRegex(sen.SemanticError, msg) as e:
                sen.via_gemini(["leite"], "x", MODEL)
            self.assertEqual(e.exception.code, code)
        self.stores.route_list[EMB] = lambda p: (429, {"error": {}})
        with self.assertRaises(sen.SemanticError) as e:
            sen.via_gemini(["leite"], "x", MODEL)
        self.assertEqual((e.exception.code, e.exception.waits), (429, 30), "sem Retry-After, 30 s")
        self.stores.route_list[EMB] = lambda p: {"embeddings": [{"values": []}]}
        with self.assertRaisesRegex(sen.SemanticError, "sem os vetores"):
            sen.via_gemini(["leite"], "x", MODEL)
        os.environ["SENTIDO_GEMINI"] = "http://127.0.0.1:9/nada"
        with self.assertRaisesRegex(sen.SemanticError, "Sem conexão"):
            sen.via_gemini(["leite"], "x", MODEL)

    def test_pelo_correria(self):
        sen, requests = self.S.embeddings, []

        def central(p):
            requests.append((p.header_map, json.loads(p.body)))
            return {"modelo": "gemini-embedding-001", "dim": 768, "vetores": [vector(t) for t in json.loads(p.body)["textos"]]}
        self.stores.route_list["/api/central/embeddings"] = central
        c = {"versao": 1, "url": "http://127.0.0.1:9", "ip_url": self.stores.base, "embeddings": {"modelo": "gemini-embedding-001", "dim": 768,
                                                                                                    "rota": "/api/central/embeddings"}}
        model, vs = sen.via_correria(["Leite integral", "x" * 3000], c, "chave-do-app", "economia")
        self.assertEqual((model, len(vs)), ("gemini-embedding-001", 2), "o url não responde: o ip_url")
        hdr, body = requests[0]
        self.assertEqual((hdr.get("Authorization"), hdr.get("X-App")), ("Bearer chave-do-app", "economia"))
        self.assertEqual((body["tipo"], len(body["textos"][1])), ("SEMANTIC_SIMILARITY", 2000))
        for code, body_r, msg, waits in ((401, {}, "a chave não confere ou a opção Dividir com os outros módulos está desligada", None), (403, {}, "a chave não confere", None),
                                             (429, {"espera": 12}, "pediu para esperar", 12), (503, {"erro": "Sem a chave do Gemini no CorrerIA."}, "Sem a chave do Gemini", None)):
            self.stores.route_list["/api/central/embeddings"] = lambda p, c_=code, r_=body_r: (c_, r_)
            with self.assertRaisesRegex(sen.SemanticError, msg) as e:
                sen.via_correria(["leite"], c, "k", "economia")
            self.assertEqual((e.exception.code, e.exception.waits), (code, waits))
        self.stores.route_list["/api/central/embeddings"] = lambda p: {"vetores": []}
        with self.assertRaisesRegex(sen.SemanticError, "sem os vetores"):
            sen.via_correria(["leite"], c, "k", "economia")
        with self.assertRaisesRegex(sen.SemanticError, "ainda não tem a chave"):
            sen.via_correria(["leite"], {"url": self.stores.base}, "k", "economia")
        with self.assertRaisesRegex(sen.SemanticError, "Sem conexão com o CorrerIA"):
            sen.via_correria(["leite"], dict(c, ip_url=None), "k", "economia")


class Batches(Scenario):
    def test_quantos_textos_cabem_e_o_correria_que_diz(self):
        from ai import embeddings as sen
        self.assertEqual([sen.batch_of(c) for c in ({"limites": {"textos_por_pedido": 250}}, {}, None, {"limites": {"textos_por_pedido": "9"}})], [250, 100, 100, 100])
        sizes, cache = [], type("Empty", (), {"grab": lambda *a: None, "put": lambda *a: None})()

        def ask_for(batch):
            sizes.append(len(batch))
            return "m", [[1.0, 0.0]] * len(batch)
        self.assertEqual(len(sen.vectors([f"Item {n}" for n in range(600)], ask_for, cache, "m", size=250)), 600)
        self.assertEqual(sizes, [250, 250, 100])


class Rule(Scenario):
    """O item_offers com os vetores falsos (a função no lugar da rede)."""

    def of(self, *names):
        return [{"produto": n, "preco_oferta": 9.9} for n in names]

    def vet(self, texts):
        return {self.S.embeddings.clean_text(t): self.S.embeddings.unit_price(vector(t)) for t in texts}

    def names(self, r):
        return [o["produto"] for o in r[0]]

    def test_o_sentido_aceita_recusa_e_deixa_as_letras(self):
        S = self.S
        ofs = self.of("Leite UHT Int. Bemtal 1 litro", "Leite condensado Dunalvi 395 g", "Ovomalte achocolatado 400 g")
        self.assertEqual(self.names(S.offers_for_item("Leite integral", ofs)), [], "pelas letras, o «Int.» não é integral")
        self.assertEqual(self.names(S.offers_for_item("Leite integral", ofs, self.vet)), ["Leite UHT Int. Bemtal 1 litro"],
                         "pelo sentido, é: o tipo inteiro no nome e o sentido acima da medida aceita")
        self.assertEqual(self.names(S.offers_for_item("Ovo", ofs, self.vet)), [], "«ovo» não é «Ovomalte»: nem candidato")
        # as letras batem, o sentido diz que não (abaixo da recusa)
        bp = self.of("Batata palha Bemtal 1 kg", "Batata inglesa Corvelo 1 kg")
        self.assertEqual(self.names(S.offers_for_item("Batata", bp)), ["Batata palha Bemtal 1 kg", "Batata inglesa Corvelo 1 kg"])
        self.assertEqual(self.names(S.offers_for_item("Batata", bp, self.vet)), ["Batata inglesa Corvelo 1 kg"])
        # sem os vetores (erro, desligado): as letras, como antes
        self.assertEqual(self.names(S.offers_for_item("Batata", bp, lambda t: None)), ["Batata palha Bemtal 1 kg", "Batata inglesa Corvelo 1 kg"])
        self.assertEqual(self.names(S.offers_for_item("Batata", bp, lambda t: {})), ["Batata palha Bemtal 1 kg", "Batata inglesa Corvelo 1 kg"])

    def test_a_folga_sobre_o_outro_item_da_lista(self):
        S = self.S
        ofs = self.of("Leite UHT Int. Bemtal 1 litro")

        def almost(texts):  # o desnatado quase tão perto quanto o integral: sem folga, as letras decidem
            v = self.vet(texts)
            v["Leite desnatado"] = S.embeddings.unit_price([1.0, 0.9, 0.3] + [0.0] * 8 + [0.05])
            return v
        self.assertEqual(self.names(S.offers_for_item("Leite integral", ofs, almost, ["Leite integral", "Leite desnatado"])), [])
        self.assertEqual(self.names(S.offers_for_item("Leite integral", ofs, self.vet, ["Leite integral", "Leite desnatado"])),
                         ["Leite UHT Int. Bemtal 1 litro"], "com folga, o sentido decide")

    def test_o_meio_fica_com_as_letras(self):
        S = self.S
        ofs = self.of("Leite integral Bemtal 1 L")

        def middle(texts):
            v = self.vet(texts)
            v[S.embeddings.clean_text("Leite integral Bemtal 1 L")] = S.embeddings.unit_price([1.0, 0.4] + [0.0] * 9 + [0.5])
            return v
        self.assertEqual(self.names(S.offers_for_item("Leite integral", ofs, middle)), ["Leite integral Bemtal 1 L"], "entre os dois: as letras")


class Choice(Scenario):
    def central(self, url=None, with_=True):
        central(self.S, url or self.stores.base, with_)

    def test_o_modo(self):
        S = self.S
        self.config()
        self.assertIsNone(S.semantic_mode(S.load_config()), "sem nada: as letras")
        self.assertIsNone(S._meaning_of(S.load_config()))
        self.assertEqual(S.semantic_status(S.load_config())["correria"], {"ok": False, "msg": "Ligue o Usar com o CorrerIA, aqui em Integrações."})
        self.config(correria=True)
        self.assertEqual(S.semantic_status(S.load_config())["correria"]["msg"],
                         "No CorrerIA, ligue Dividir com os outros módulos em Configurações › Integrações › Chaves para os módulos.")
        self.central(with_=False)
        self.assertIsNone(S.semantic_mode(S.load_config()), "o central.json sem os embeddings")
        self.central()
        self.assertEqual(S.semantic_mode(S.load_config()), "correria", "sem escolha, o CorrerIA quando dá")
        self.assertEqual(S.semantic_status(S.load_config())["correria"], {"ok": True, "msg": ""})
        self.config(correria=True, sentido="desligado")
        self.assertIsNone(S.semantic_mode(S.load_config()))
        self.config(correria=True, usar_ia=False)  # O Achar parecidos fica no cartão da IA e vai com o Usar IA
        self.assertIsNone(S.semantic_mode(S.load_config()), "sem o Usar IA: as letras")
        self.assertEqual(S.semantic_status(S.load_config())["escolha"], "", "nenhuma escolhida (o config() grava tudo de novo)")
        # A chave própria não vale mais
        self.config(correria=True, sentido="chave")
        self.assertEqual((S.semantic_mode(S.load_config()), S.semantic_status(S.load_config())["escolha"]), ("correria", ""), "a chave de antes: o CorrerIA")
        self.assertFalse(hasattr(S, "_gemini_tela") or hasattr(S, "gemini_chave"), "sem a leitura da chave")

    def test_a_migracao_da_chave_propria(self):
        """Ao iniciar, a chave própria do Gemini sai. Quem a escolheu passa ao CorrerIA, quando a central dele oferece o uso; senão, Desligado. A
        chave guardada é apagada; as outras ficam."""
        S = self.S
        S.write_secrets({"gemini": {"key": "AIza-teste-1234"}, "brave": {"key": "b"}})
        self.config(correria=True, sentido="chave", preco_bom="chave")
        self.central()  # com os embeddings, sem o buscar
        rev = S.load_config()["rev"]
        S.gemini_migrate()
        c = S.load_config()
        self.assertEqual((c["sentido"], c["preco_bom"]), ("correria", "chave"), "o sentido tem a central; 1.125.0: o preço bom não tem mais escolha")
        self.assertEqual(S.secret_keys(), {"brave": {"key": "b"}}, "só a chave do Gemini sai")
        self.assertIn("Gemini: a chave própria foi apagada (1.121.0)", self.log)
        self.assertGreater(c["rev"], rev)
        self.assertEqual([(m["chave"], m["valor"], m["rev"]) for m in S.JOURNAL[-1:]], [("sentido", "correria", c["rev"])],
                         "no diário: a página com a revisão de antes não perde a troca")
        rev, n = c["rev"], len(self.log)
        S.gemini_migrate()
        self.assertEqual((S.load_config()["rev"], len(self.log)), (rev, n), "de novo: nada muda")
        self.config(sentido="chave")  # sem o CorrerIA: desligado
        S.gemini_migrate()
        self.assertEqual(S.load_config()["sentido"], "desligado")

    def test_the_model_that_changed(self):
        """O CorrerIA trocou de modelo: os vetores de um e de outro não se misturam, e sem as medidas do novo a comparação é pelas letras."""
        S, asked, life = self.S, [], self.S.model_lifecycle
        self.addCleanup(life.use_table, life._now["data"])
        self.addCleanup(S._SEMANTIC.update, medidas=None, erro=None)

        def answer(p):
            asked.append(json.loads(p.body)["textos"])
            return {"modelo": self.model, "dim": 768, "vetores": [vector(t) for t in asked[-1]]}
        self.stores.route_list["/api/central/embeddings"] = answer
        self.config(correria=True)
        self.central()
        self.model = "gemini-embedding-001"
        cfg = S.load_config()
        S.semantic_vectors(cfg, ["Leite integral"])
        self.assertEqual(S.measures(), {"aceita": 0.86, "recusa": 0.7, "margem": 0.04})
        self.model = "gemini-embedding-2"
        self.assertIsNone(S.semantic_vectors(cfg, ["Leite integral", "Arroz"]))
        self.assertEqual(asked[1:], [["Arroz"], ["Leite integral"]], "o que estava guardado é do modelo antigo: pede de novo")
        self.assertEqual(S.semantic_status(cfg)["erro"], S.NOT_MEASURED)
        life.use_table({**life._now["data"], "medidas": {**life._now["data"]["medidas"], self.model: {"aceita": 0.6, "recusa": 0.4, "margem": 0.1}}})
        self.assertEqual(sorted(S.semantic_vectors(cfg, ["Leite integral", "Batata"])), ["Batata", "Leite integral"])
        self.assertEqual((S.measures()["aceita"], S.semantic_status(cfg)["erro"]), (0.6, None))
        life.use_table({**life._now["data"], "medidas": {}})
        total = len(asked)
        self.assertIsNone(S.semantic_vectors(cfg, ["Ovos"]))
        self.assertEqual(len(asked), total, "o central.json já diz um modelo sem medidas: nada é pedido")

    def test_the_task_goes_in_the_text_of_the_new_model(self):
        asked = []
        fake_gemini(self.stores, asked)
        self.stores.route_list["/gemini/models/gemini-embedding-2:batchEmbedContents"] = self.stores.route_list[EMB]
        self.S.embeddings.via_gemini(["Leite"], "x", "gemini-embedding-2")
        self.assertEqual(asked[0][1]["requests"][0], {"model": "models/gemini-embedding-2", "content": {"parts": [{"text": "task: sentence similarity | query: Leite"}]}, "outputDimensionality": 768})

    def test_pelo_correria(self):
        S, requests = self.S, []

        def f(p):
            requests.append(p.header_map)
            return {"modelo": "gemini-embedding-001", "dim": 768, "vetores": [vector(t) for t in json.loads(p.body)["textos"]]}
        self.stores.route_list["/api/central/embeddings"] = f
        self.config(correria=True)
        self.central()
        vs = S.semantic_vectors(S.load_config(), ["Leite integral"])
        self.assertEqual(list(vs), ["Leite integral"])
        self.assertEqual(requests[0]["Authorization"], "Bearer " + S.correria_key())
        self.assertIn("Gemini pelo CorrerIA", S.usage_summary()["hoje"]["ias"])
        self.assertIsNotNone(S._SEMANTIC_CACHE.grab("gemini-embedding-001", 768, "leite integral"), "guardado com o modelo que voltou")
        self.stores.route_list["/api/central/embeddings"] = lambda p: (403, {})
        S._SEMANTIC_CACHE.d = {}
        self.assertIsNone(S.semantic_vectors(S.load_config(), ["Arroz"]))
        self.assertEqual(S.semantic_status(S.load_config())["erro"], S.ENABLE_IN_CORRERIA, "1.121.0: na tela, o que fazer")
        self.assertIn("comparar pelo sentido: O CorrerIA recusou o pedido: a chave não confere ou a opção Dividir com os outros módulos está desligada lá.", self.log)

    def test_o_item_da_lista_pelo_sentido(self):
        S = self.S
        fake_correria(self.stores, [])
        self.config(correria=True, lista=[{"produto": "Leite integral"}, {"produto": "Leite desnatado"}])
        self.central()
        cfg = S.load_config()
        with self.assertRaises(S.AmbiguousError):
            S._index_in_list(cfg, "leite")
        self.assertEqual(S._best_by_meaning(cfg, "leite integral Bemtal", [(0, "Leite integral"), (1, "Leite desnatado")]), 0)
        self.assertIsNone(S._best_by_meaning(S.load_config() | {"sentido": "desligado"}, "x", [(0, "a")]))


class RouteList(Scenario):
    def setUp(self):
        super().setUp()
        S = self.S
        self.srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Panel)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.config()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def asks(self, method, full_path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{full_path}", data=json.dumps(body).encode() if body is not None else None,
                                     method=method, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return json.loads(e.read())

    def test_a_escolha_no_diario(self):
        """A escolha gravada pelo servidor entra no diário: a página que grava com a revisão de antes (e sem ela, como a página velha) não dá
        conflito e não perde a escolha."""
        S = self.S
        rev = S.load_config()["rev"]
        self.asks("PUT", "/api/integracoes", {"sentido": "desligado"})
        cfg = dict(S.load_config(), rev=rev, lista=[{"produto": "Café Vale 500 g"}])
        cfg.pop("sentido")
        j = self.asks("PUT", "/api/config", cfg)
        self.assertTrue(j.get("ok"), j)
        self.assertEqual((S.load_config()["sentido"], S.load_config()["lista"]), ("desligado", [{"produto": "Café Vale 500 g"}]))

    def test_a_chave_pela_tela(self):
        """Só Pelo CorrerIA ou Desligado; sem as rotas da chave própria."""
        S = self.S
        j = self.asks("GET", "/api/integracoes")
        self.assertNotIn("gemini", j, "sem a chave própria na tela")
        self.assertEqual((j["sentido"]["escolha"], j["sentido"]["modo"], j["sentido"]["correria"]["ok"]), ("", "", False))
        j = self.asks("PUT", "/api/integracoes", {"gemini": {"key": "AIza teste 9876"}, "sentido": "chave"})
        self.assertNotIn("gemini", S.secret_keys(), "a chave não é mais guardada")
        self.assertNotIn("gemini", j)
        self.assertNotEqual(S.load_config().get("sentido"), "chave", "a chave própria não é uma escolha")
        self.assertEqual(self.asks("POST", "/api/integracoes/testar", {"servico": "sentido"})["msg"], "Ligue o Usar com o CorrerIA, aqui em Integrações.")
        j = self.asks("PUT", "/api/integracoes", {"sentido": "desligado"})
        self.assertEqual((j["sentido"]["escolha"], S.load_config()["sentido"]), ("desligado", "desligado"))
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"sentido": "outra"})["sentido"]["escolha"], "desligado", "valor fora da lista: nada muda")
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"sentido": "correria"})["sentido"]["escolha"], "correria")

    def test_o_teste_pelo_correria(self):
        S = self.S
        self.stores.route_list["/api/central/embeddings"] = lambda p: {"modelo": "gemini-embedding-001", "dim": 3, "vetores": [[1, 0, 0]]}
        self.config(correria=True)
        os.makedirs(os.path.dirname(S.HUB_FILE), exist_ok=True)
        with open(S.HUB_FILE, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "url": self.stores.base, "embeddings": {"modelo": "gemini-embedding-001", "dim": 768, "rota": "/api/central/embeddings"}}, f)
        self.assertEqual(self.asks("POST", "/api/integracoes/testar", {"servico": "sentido"}), {"ok": True, "msg": "Pronto para comparar."})
        for code, body, msg in ((503, {"erro": "O CorrerIA ainda não tem a chave do Gemini."}, S.ENABLE_IN_CORRERIA), (403, {}, S.ENABLE_IN_CORRERIA),
                                   (401, {}, "O CorrerIA não reconheceu o EconomIA. Desligue e ligue de novo o Usar com o CorrerIA, aqui em Integrações."),
                                   (429, {"espera": 45}, "O limite do dia no CorrerIA acabou. Tente de novo em 45 s."),
                                   (429, {}, "O limite do dia no CorrerIA acabou. Tente de novo em 30 s."),
                                   (500, {}, "O Gemini pelo CorrerIA não respondeu. Tente de novo.")):
            self.stores.route_list["/api/central/embeddings"] = lambda p, c=code, b=body: (c, b)
            self.assertEqual(self.asks("POST", "/api/integracoes/testar", {"servico": "sentido"}), {"ok": False, "msg": msg}, code)
        j = self.asks("POST", "/api/integracoes/testar", {"servico": "gemini"})
        self.assertNotEqual(j.get("msg"), "Pronto para comparar.", "1.121.0: o teste da chave própria saiu")


class Paths(Scenario):
    """O sentido também nos preços das lojas (_home_search), nas ferramentas ofertas e preco e no histórico do Esse preço está bom?; com ele
    desligado, as letras e nenhum pedido."""

    def vet(self, texts):
        return {self.S.embeddings.clean_text(t): self.S.embeddings.unit_price(vector(t)) for t in texts}

    def res(self, *names):
        return [{"nome": n, "busca_em": n} for n in names]

    def test_os_precos_das_lojas(self):
        S = self.S
        res = self.res("Batata palha Bemtal 1 kg", "Batata inglesa Corvelo 1 kg")
        self.assertEqual([c["nome"] for c in S._home_search("Batata", res)], [c["nome"] for c in res], "sem o sentido: as letras")
        self.assertEqual([c["nome"] for c in S._home_search("Batata", res, self.vet, ["Batata", "Arroz"], monday=True)],
                         ["Batata inglesa Corvelo 1 kg"], "o sentido tira a armadilha")
        self.assertEqual(S._home_search("Batata", [], self.vet), [])
        # o que o sentido não decide fica como as letras disseram, o «parecido» também
        self.assertEqual(S._by_meaning("Leite integral", ["Leite integral Bemtal 1 L"], ["parecido"], lambda t: None, []), ["parecido"])

        def middle(texts):
            v = self.vet(texts)
            v[S.embeddings.clean_text("Leite integral Bemtal 1 L")] = S.embeddings.unit_price([1.0, 0.4] + [0.0] * 9 + [0.5])
            return v
        self.assertEqual(S._by_meaning("Leite integral", ["Leite integral Bemtal 1 L"], ["parecido"], middle, []), ["parecido"])

    def offers_and_history(self):
        self.offers({"gerado_em": "2026-12-01T10:00:00", "categorias": [{"id": "mercados", "nome": "Mercados", "singular": "Mercado",
                      "redes": [{"id": "m-sol", "nome": "Mercado Solaris"}], "lojas": [{"rede": "m-sol", "distancia_km": 1}],
                      "ofertas": [{"rede": "m-sol", "produto": "Batata palha Bemtal 1 kg", "preco_oferta": 9.9, "preco_normal": 12.9},
                                  {"rede": "m-sol", "produto": "Batata inglesa Corvelo 1 kg", "preco_oferta": 5.9, "preco_normal": 7.9}],
                      "cupons": []}]})
        today = self.S.today_br()
        self.S.write_json(self.S.DAY_PRICES, {"batata": {"nome": "Batata", "dias": {today: [6.5]}}})

    def test_as_ferramentas_e_o_historico(self):
        S, requests = self.S, []
        fake_correria(self.stores, requests)
        self.offers_and_history()
        self.config(sentido="desligado", lista=[{"produto": "Batata"}])
        self.assertIsNone(S._meaning_of(S.load_config()))
        self.assertIn("Batata palha", S.use_tool("ofertas", {"busca": "batata"}, "CorrerIA"), "desligado: as letras")
        self.assertIn("Batata palha", S.use_tool("preco", {"produto": "batata"}, "CorrerIA"))
        self.assertEqual(S._product_hist("Batata palha Bemtal 1 kg"), [6.5], "pelas letras, a batata da lista é a palha")
        self.assertEqual(requests, [], "desligado: nenhum pedido")
        self.config(correria=True, lista=[{"produto": "Batata"}])
        central(S, self.stores.base)
        r = S.use_tool("ofertas", {"busca": "batata"}, "CorrerIA")
        self.assertIn("Batata inglesa", r)
        self.assertNotIn("Batata palha", r, "o sentido tira a armadilha")
        r = S.use_tool("preco", {"produto": "batata"}, "CorrerIA")
        self.assertIn("Batata inglesa", r)
        self.assertNotIn("Batata palha", r)
        self.assertEqual(S._product_hist("Batata palha Bemtal 1 kg", S._meaning_of(S.load_config())), [])
        self.assertEqual(S._product_hist("Batata inglesa Corvelo 1 kg", S._meaning_of(S.load_config())), [6.5])
        self.assertEqual(len(requests), 1, "um pedido só: o resto do cache")
