"""Instagram pela API oficial (Business Discovery, Graph API falsa em OFERTAS_GRAPH): a conta achada pela chave, o teste
com a validade da chave, os erros da Meta, os posts de oferta pela legenda (imagem e carrossel, até 8 dias), as lojas
com Instagram, a leitura pela IA guardada até vencer, e a chave que nunca vai para a IA nem para o Home Assistant."""
import json
import sys
from datetime import datetime, timedelta, timezone
from unittest import mock

from support import Scenario, category

IG = "17841400000000001"
TOKEN = "EAAG-chave-do-instagram-secreta"


class Base(Scenario):
    def setUp(self):
        super().setUp()
        self.accounts = {"solaris_oficial": self.posts()}
        self.error = None
        self.validity = {"expires_at": 0}
        self.stores.route_list["/graph/me/accounts"] = lambda p: self.resp(p, {"data": [{"name": "Página sem IG"}, {"name": "Minha página",
                                                                                   "instagram_business_account": {"id": IG, "username": "davicasa"}}]})
        self.stores.route_list["/graph/debug_token"] = lambda p: self.resp(p, {"data": self.validity})
        self.stores.route_list["/graph/" + IG] = self.discovery
        for n in ("p1", "c1", "c2"):
            self.stores.pages[f"/ig/{n}.jpg"] = (200, b"\xff\xd8" + n.encode() * 100, "image/jpeg")

    def resp(self, p, d):
        if self.error:
            return (400, {"error": self.error})
        self.assertEqual(p.query["access_token"], [TOKEN])
        return d

    def when(self, days):
        return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT12:00:00+0000")

    def posts(self):
        b = self.stores.base
        return [{"id": "1", "media_type": "IMAGE", "caption": "Ofertas de sexta! Picanha R$ 49,90", "media_url": b + "/ig/p1.jpg",
                 "permalink": "https://www.instagram.com/p/AAA/", "timestamp": self.when(1)},
                {"id": "2", "media_type": "CAROUSEL_ALBUM", "caption": "Encarte da semana", "permalink": "https://www.instagram.com/p/BBB/",
                 "timestamp": self.when(2), "children": {"data": [{"media_type": "IMAGE", "media_url": b + "/ig/c1.jpg"}, {"media_type": "VIDEO", "media_url": b + "/v.mp4"},
                                                                    {"media_type": "IMAGE", "media_url": b + "/ig/c2.jpg"}]}},
                {"id": "3", "media_type": "VIDEO", "caption": "promoção", "media_url": b + "/v.mp4", "timestamp": self.when(1)},
                {"id": "4", "media_type": "IMAGE", "caption": "Oferta antiga", "media_url": b + "/ig/p1.jpg", "timestamp": self.when(20)},
                {"id": "5", "media_type": "IMAGE", "caption": "Feliz aniversário, Maria!", "media_url": b + "/ig/p1.jpg", "timestamp": self.when(1)}]

    def discovery(self, p):
        fields = p.query["fields"][0]
        h = fields.split("business_discovery.username(", 1)[1].split(")", 1)[0]
        if h == "instagram":
            return self.resp(p, {"business_discovery": {"username": "instagram", "media_count": 8000}, "id": IG})
        if h not in self.accounts:
            return (400, {"error": {"code": 110, "error_subcode": 2207013, "message": "Cannot find User"}})
        self.assertIn("media.limit(12){id,caption,media_type,media_url,permalink,timestamp,children{media_type,media_url}}", fields)
        return self.resp(p, {"business_discovery": {"username": h, "media": {"data": self.accounts[h]}}, "id": IG})

    def key(self, ig=True):
        self.S.write_secrets({"instagram": dict({"token": TOKEN}, **({"ig_id": IG, "usuario": "davicasa"} if ig else {}))})


class Account(Base):
    def test_testar_acha_a_conta_e_diz_a_validade(self):
        S = self.S
        self.assertEqual(S.testar_instagram(), {"ok": False, "msg": "Falta a chave do Instagram."})
        self.assertFalse(S.insta_ready())
        self.key(ig=False)
        self.assertEqual(S.insta_key(), (TOKEN, None))
        r = S.testar_instagram()
        self.assertEqual(r, {"ok": True, "msg": "Pronta: conta @davicasa. Consigo ler os posts das contas comerciais das lojas. A chave não vence."})
        self.assertEqual(S.secret_keys()["instagram"], {"token": TOKEN, "ig_id": IG, "usuario": "davicasa"}, "a conta fica guardada")
        self.assertTrue(S.insta_ready())
        end = int(datetime(2027, 1, 15, 15, tzinfo=timezone.utc).timestamp())
        self.validity = {"expires_at": end}
        self.assertTrue(S.testar_instagram()["msg"].endswith("A chave vale até 15/01/2027."))
        self.validity = {"expires_at": None, "data_access_expires_at": end}
        self.assertTrue(S.testar_instagram()["msg"].endswith("A chave vale até 15/01/2027."))
        self.validity = {}
        self.assertTrue(S.testar_instagram()["msg"].endswith("lojas."))

    def test_the_key_that_expired_in_a_search(self):
        """A chave que venceu no meio da rotina: o cartão e a busca dizem o que parou e onde pôr outra, até uma leitura dar certo."""
        S = self.S
        self.key()
        self.error = {"code": 4, "message": "Application request limit reached"}
        S.insta_posts("solaris_oficial", {}, True)
        self.assertEqual((S.key_refusal("instagram"), S._silent_notice()), ({}, []), "o limite de consultas não é a chave")
        self.error = {"code": 190, "message": "Session has expired"}
        S.insta_posts("solaris_oficial", {}, True)
        said = S.key_refusal("instagram")["recusada"]
        self.assertIn("venceu ou foi cancelada. Gere outra e cole em Mais › Configurações › Integrações", said)
        self.assertEqual(S._silent_notice(), [said])
        self.error = None
        S.insta_posts("solaris_oficial", {}, True)
        self.assertEqual((S.key_refusal("instagram"), S._silent_notice()), ({}, []))

    def test_a_conta_na_segunda_leva_de_paginas(self):
        asked = []

        def pages(p):
            asked.append("".join(p.query.get("after", [])))
            return {"data": [{"name": "Só página"}], "paging": {"cursors": {"after": "seguinte"}, "next": "https://graph.exemplo/x"}} if not asked[-1] else \
                {"data": [{"name": "Minha página", "instagram_business_account": {"id": IG, "username": "casa_da_ana"}}]}
        self.stores.route_list["/graph/me/accounts"] = pages
        self.assertEqual((self.S.insta_account(TOKEN), asked), ((IG, "casa_da_ana"), ["", "seguinte"]))

    def test_sem_conta_profissional_e_erros_da_meta(self):
        S = self.S
        self.key(ig=False)
        self.stores.route_list["/graph/me/accounts"] = lambda p: {"data": [{"name": "Só página"}]}
        self.assertIn("não achei conta profissional do Instagram", S.testar_instagram()["msg"])
        self.key()
        cases = [({"code": 190, "message": "Session has expired"}, "A chave do Instagram venceu ou foi cancelada"),
                 ({"code": 4, "message": "Application request limit reached"}, "O Instagram pediu para esperar"),
                 ({"code": 10, "message": "Permission denied"}, "a chave não tem as permissões instagram_basic"),
                 ({"code": 100, "message": "Invalid parameter"}, r"^O Instagram recusou o pedido. Veja o motivo no Registro do EconomIA.$")]
        for error, msg in cases:
            self.error = error
            r = S.testar_instagram()
            self.assertFalse(r["ok"])
            self.assertRegex(r["msg"], msg)
        self.assertTrue(any("(400: Invalid parameter)" in str(m) for m in self.log), "1.144.0: o código e o texto do Instagram no Registro")
        self.error = None
        self.stores.route_list["/graph/" + IG] = lambda p: {"id": IG}
        self.assertEqual(S.testar_instagram(), {"ok": False, "msg": "O Instagram não respondeu como esperado."})
        with self.assertRaisesRegex(S.SearchError, "conta não encontrada ou não é comercial"):
            self.stores.route_list["/graph/" + IG] = self.discovery
            S.graph_get(IG, {"fields": "business_discovery.username(nao_existe){username}"}, TOKEN)

    def test_the_version_comes_from_the_table(self):
        S, asked = self.S, []
        self.stores.route_list["/v31.0/me/accounts"] = lambda p: asked.append(p.query["access_token"]) or {"data": []}
        S.api_versions.use_table({**S.TABLES.data("api-versions"), "meta_graph": "v31.0"})
        with mock.patch.object(sys.modules["flyers.instagram"], "GRAPH", self.stores.base + "/{v}"):
            self.assertEqual(S.graph_get("me/accounts", {}, TOKEN), {"data": []})
        self.assertEqual(asked, [[TOKEN]])

    def test_handle(self):
        S = self.S
        for u, h in (("https://www.instagram.com/Mercado_BoiDourado/", "mercado_boidourado"), ("@solaris.oficial.", "solaris.oficial"),
                     ("instagram.com/solaris?igsh=1", "solaris"), ("https://www.instagram.com/p/AAA/", None), ("https://www.instagram.com/reel/x", None),
                     ("@a", None), ("https://solaris.com.br", None), (None, None)):
            self.assertEqual(S.insta_handle(u), h, u)


class Posts(Base):
    def test_posts_de_oferta(self):
        S = self.S
        self.key()
        cache = {}
        posts, error = S.insta_posts("solaris_oficial", cache)
        self.assertIsNone(error)
        self.assertEqual(len(posts), 5)
        enc = S.flyer_posts(posts)
        self.assertEqual([(p["id"], p["imgs"]) for p in enc], [("1", [self.stores.base + "/ig/p1.jpg"]),
                                                               ("2", [self.stores.base + "/ig/c1.jpg", self.stores.base + "/ig/c2.jpg"])],
                         "só imagem e carrossel, dos últimos 8 dias, com legenda de oferta; o vídeo do carrossel fica de fora")
        n = len(self.stores.requests)
        S.insta_posts("solaris_oficial", cache)
        self.assertEqual(len(self.stores.requests), n, "guardado por 12 horas")
        S.insta_posts("solaris_oficial", cache, force=True)
        self.assertGreater(len(self.stores.requests), n)
        posts, error = S.insta_posts("nao_existe", cache)
        self.assertEqual(posts, [])
        self.assertIn("não é comercial", error)
        self.assertIn("erro", cache["contas"]["nao_existe"])

    def test_lojas_com_instagram(self):
        S = self.S
        cfg = {"raio_km": 2, "lojas": {"ignorar": ["merc-ignorada"], "adicionar": [{"nome": "Solaris, Centro", "categoria": "mercados", "site": "@solaris_oficial"},
                                                                                  {"nome": "Sem Insta", "categoria": "mercados", "site": "https://x.com.br"}]}}
        cats = [category("mercados", [("merc-boi", "Boi Dourado", 1.0, {"social": "https://www.instagram.com/boidourado/"}),
                                       ("merc-solaris", "Solaris", 1.0, {"instagram_perfil": "@solaris_oficial"}),
                                       ("merc-ignorada", "Ignorada", 1.0, {"social": "https://instagram.com/ignorada"}),
                                       ("merc-longe", "Longe", 9.0, {"social": "https://instagram.com/longe"})]),
                category("petshops", [("pets-cao", "Cão", 1.0, {"social": "https://instagram.com/cao"})])]
        r = S.instagram_stores(cfg, ["mercados"], cats)
        self.assertEqual(r, [{"nome": "Solaris", "categoria": "mercados", "handle": "solaris_oficial"},
                             {"nome": "Boi Dourado", "categoria": "mercados", "handle": "boidourado"}])

    def test_le_os_posts_novos_e_guarda(self):
        S, ha = self.S, self.ha
        self.key()
        cfg = self.config(lista=[{"produto": "Picanha"}, {"produto": "Café"}],
                          lojas={"adicionar": [{"nome": "Solaris", "categoria": "mercados", "site": "https://www.instagram.com/solaris_oficial/"}]})
        until = (datetime.strptime(S.today_br(), "%Y-%m-%d") + timedelta(days=3)).strftime("%Y-%m-%d")

        def le(body):
            if "Picanha R$ 49,90" in body["instructions"]:
                return {"validade": until, "ofertas": [{"produto": "Picanha Bovina kg", "preco": 49.9, "unidade": "kg"}],
                        "lista": [{"item": 1, "precos": [{"preco": 49.9}]}, {"item": 9, "precos": [{"preco": 1}]}]}
            return {"validade": None, "ofertas": []}
        ha.ai_answers(("Ler os encartes", "Legenda do post", "Solaris"), le)
        out = S.search_instagram(cfg, ["mercados"], {})
        self.assertEqual(len(ha.ai_calls), 2, "os 2 posts de oferta")
        self.assertIn("Legenda do post: Ofertas de sexta!", ha.ai_calls[0]["instructions"])
        self.assertEqual(len(ha.ai_calls[1]["attachments"]), 2, "o carrossel com as 2 imagens")
        self.assertEqual(len(out), 1, "o post sem ofertas não entra")
        cat, partial = out[0]
        store = cat["lojas"][0]
        self.assertEqual((store["fontes"], store["instagram"], store["instagram_ate"]), (["Instagram"], "https://www.instagram.com/p/AAA/", until))
        self.assertEqual(partial["Picanha"]["precos"], {"merc-solaris": 49.9})
        read_set = S.read_json(S.INSTAGRAM)["lidos"]
        self.assertEqual(read_set["1"]["ate"], until)
        self.assertIsNone(read_set["2"]["r"], "sem ofertas: guardado como lido, sem resultado")
        self.assertEqual(read_set["2"]["ate"], (datetime.fromisoformat(self.when(2)[:10]) + timedelta(days=7)).date().isoformat(),
                         "sem validade: 7 dias depois do post")
        # na próxima busca: o que já foi lido, sem IA
        out = S.search_instagram(cfg, ["mercados"], {})
        self.assertEqual((len(out), len(ha.ai_calls)), (1, 2))
        self.assertEqual(S.search_instagram(cfg, ["mercados"], {"mercados": ["Solaris"]}), [], "loja com preço pelo site fica de fora")
        self.assertEqual(len(S.search_instagram(cfg, ["mercados"], {}, read=False)), 1)
        # a chave só vai para a Graph API
        self.assertNotIn(TOKEN, ha.all_that_arrived())
        self.assertFalse([p for p in self.stores.requests if TOKEN in json.dumps(p) and not p[1].startswith("/graph/")])

    def test_post_vencido_e_limite_por_busca(self):
        S, ha = self.S, self.ha
        self.key()
        cfg = self.config(lista=[{"produto": "Picanha"}], lojas={"adicionar": [{"nome": "Solaris", "categoria": "mercados", "site": "@solaris_oficial"}]})
        ha.ai_answers(("Ler os encartes", "Legenda do post"), {"validade": "2020-01-01", "ofertas": [{"produto": "Picanha", "preco": 40}]})
        self.assertEqual(S.search_instagram(cfg, ["mercados"], {}, max_new=1), [])
        self.assertEqual(len(ha.ai_calls), 1, "até max_novos posts novos por busca")
        self.assertIsNone(S.read_json(S.INSTAGRAM)["lidos"]["1"]["r"], "vencido: não guarda as ofertas")
        self.assertEqual(S.search_instagram(self.config(opcoes={"folhetos": False}), ["mercados"], {}), [])
        self.assertEqual(S.search_instagram(self.config(usar_ia=False, lojas=cfg["lojas"]), ["mercados"], {}), [])
        self.assertEqual(len(ha.ai_calls), 1)


class Edges(Base):
    """Erro sem JSON da Graph API, validade que não dá para saber, teste que quebra, raio inválido, nada para ler,
    imagens que não baixam e a IA que falha no meio."""

    def test_erro_sem_json_e_validade_desconhecida(self):
        S = self.S
        self.key()
        self.stores.route_list["/graph/" + IG] = lambda p: (502, "<html>Bad Gateway</html>", "text/html")
        with self.assertRaisesRegex(S.SearchError, r"^O Instagram recusou o pedido. Veja o motivo no Registro do EconomIA.$"):
            S.graph_get(IG, {"fields": "x"}, TOKEN)
        self.error = {"code": 190}
        self.assertEqual(S.insta_validity(TOKEN), "", "a validade não dá para saber: não diz nada")

    def test_teste_que_quebra(self):
        S = self.S
        self.key()
        S.graph_get = lambda *a, **k: (_ for _ in ()).throw(ValueError("resposta estranha"))
        self.assertEqual(S.testar_instagram(), {"ok": False, "msg": "Não consegui testar agora. Tente de novo."})
        self.assertIn("Não consegui testar agora. Tente de novo. (Instagram: resposta estranha)", self.log)

    def test_lojas_com_raio_invalido(self):
        S = self.S
        cats = [category("mercados", [("merc-boi", "Boi", 1.5, {"social": "https://www.instagram.com/boi/"}),
                                       ("merc-longe", "Longe", 2.5, {"social": "https://www.instagram.com/longe/"})])]
        self.assertEqual([x["handle"] for x in S.instagram_stores({"raio_km": "x"}, None, cats)], ["boi"], "raio inválido: 2 km")

    def test_nenhuma_loja_com_instagram(self):
        S = self.S
        self.key()
        self.assertEqual(S.search_instagram(self.config(), ["mercados"], {}), [])
        self.assertFalse(self.stores.requests_of("/graph/"))

    def test_conta_com_erro_e_imagens_que_nao_baixam(self):
        S, ha = self.S, self.ha
        self.key()
        self.accounts["solaris_oficial"] = [dict(p, media_url=self.stores.base + "/sumiu.jpg") for p in self.posts()[:1]]
        stores = {"adicionar": [{"nome": "Sem Conta", "categoria": "mercados", "site": "@nao_existe"},
                               {"nome": "Solaris", "categoria": "mercados", "site": "@solaris_oficial"}]}
        self.assertEqual(S.search_instagram(self.config(lojas=stores), ["mercados"], {}), [])
        self.assertEqual(ha.ai_calls, [], "a imagem não baixou: nada para a IA")
        self.assertTrue(any("Instagram de Sem Conta (@nao_existe): conta não encontrada" in str(m) for m in self.log))

    def test_a_internet_que_cai_nao_tira_os_encartes_ja_lidos(self):
        S, ha = self.S, self.ha
        self.key()
        ha.ai_answers(("Ler os encartes", "Legenda do post"), {"validade": (datetime.now() + timedelta(days=3)).date().isoformat(), "ofertas": [{"produto": "Picanha", "preco": 49.9}]})
        one = {"nome": "Solaris", "categoria": "mercados", "site": "@solaris_oficial"}
        self.assertTrue(S.search_instagram(self.config(lojas={"adicionar": [one]}), ["mercados"], {}))
        for_real, S.graph_get = S.graph_get, lambda *a, **k: (_ for _ in ()).throw(TimeoutError("timed out"))
        both = self.config(lojas={"adicionar": [{"nome": "Lua", "categoria": "mercados", "site": "@lua_oficial"}, one]})
        out = S.search_instagram(both, ["mercados"], {})
        self.assertEqual({r["nome"] for cat, _ in out for r in cat["redes"]}, {"Solaris"}, "uma loja sem resposta derrubava as ofertas de todas")
        self.assertIn("Instagram de Lua (@lua_oficial): o Instagram não respondeu", self.log)
        S.graph_get = for_real
        self.assertNotIn("lua_oficial", S.read_json(S.INSTAGRAM)["contas"], "não fica guardado: a próxima busca pergunta de novo")

    def test_ia_que_falha_para_a_loja(self):
        S, ha = self.S, self.ha
        self.key()
        ha.ai_answers(("Ler os encartes", "Legenda do post", "Solaris"), __import__("fake_ha").Err(500, "falhou"))
        cfg = self.config(lojas={"adicionar": [{"nome": "Solaris", "categoria": "mercados", "site": "@solaris_oficial"}]})
        self.assertEqual(S.search_instagram(cfg, ["mercados"], {}), [])
        self.assertEqual(len(ha.ai_calls), 1, "a IA falhou: não tenta o outro post da mesma loja")
        self.assertTrue(any("Instagram de Solaris: A IA recusou o pedido. Resposta dela: «falhou»." in str(m) for m in self.log))
        self.assertEqual(S.read_json(S.INSTAGRAM).get("lidos"), {}, "nada fica como lido")
