"""Desde quando o site de uma loja da internet existe, no registro do endereço. Com menos de 6 meses, a oferta ganha o Site novo e não conta como o
menor preço, na tela, na Conversa e nas ferramentas. O registro, as lojas e as datas são de mentira."""
import json
import os
import urllib.error
from unittest import mock

from support import Scenario, category, prod
from test_api_routes import RouteList

TODAY = "2026-12-26"
NEW_ONE, STALE_ITEM, NO_DATE = "lojanovinha.com.br", "lojaantiga.com.br", "lojamuda.com.br"
COFFEE = {"produto": "Café Pilão 500 g", "precos": {"merc-super-dia": 20.0, "onli-loja-novinha": 9.9, "onli-loja-antiga": 18.5}, "melhor": "onli-loja-novinha",
        "links": {"onli-loja-novinha": f"https://www.{NEW_ONE}/cafe", "onli-loja-antiga": f"https://{STALE_ITEM}/cafe"}, "base": {"quantidade": 500, "unidade": "g"}}
NETWORKS = [("onli-loja-novinha", "Loja Novinha", None), ("onli-loja-antiga", "Loja Antiga", None)]
PROMO = {"id": "o1", "rede": "onli-loja-novinha", "produto": "Fone Azul", "preco_normal": 100, "preco_oferta": 10, "fonte": f"https://www.{NEW_ONE}/fone"}
PROMO2 = {"id": "o2", "rede": "onli-loja-antiga", "produto": "Fone Verde", "preco_normal": 100, "preco_oferta": 80, "fonte": f"https://{STALE_ITEM}/fone"}


def offers(**more):
    return dict({"gerado_em": TODAY + "T08:00:00-03:00", "cep": "01001000", "lista": [json.loads(json.dumps(COFFEE))],
                 "categorias": [category("mercados", [("merc-super-dia", "Super Dia", 0.5)]), category("online", NETWORKS, [dict(PROMO), dict(PROMO2)])]}, **more)


class Base(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.stores.sites.update({NEW_ONE: "2026-12-01", STALE_ITEM: "2009-03-15", NO_DATE: None})
        self.config(usar_ia=False, categorias=["mercados", "online"], lista=[{"produto": COFFEE["produto"]}])

    def questions(self):
        return [c.rsplit("/", 1)[-1] for _, c, _ in self.stores.requests if c.startswith("/registro/") and not c.endswith(".json")]

    def stashes(self, **sites):
        self.S.write_json(self.S.SITES_SINCE, {k.replace("_", "."): {"desde": d, "em": at} for k, (d, at) in sites.items()})


class Log(Base):
    def test_menos_de_6_meses(self):
        f = self.S.new_site
        for since, today, leaves in (("2026-12-01", TODAY, True), ("2026-06-27", TODAY, True), ("2026-06-26", TODAY, False), ("2009-03-15", TODAY, False),
                                 ("2026-07-01", "2027-01-01", False), ("2026-07-02", "2027-01-01", True), ("2026-08-31", "2027-02-28", True),
                                 (None, TODAY, False), ("", None, False), ("2026-12-01", None, True)):
            self.assertEqual(f(since, today), leaves, (since, today))

    def test_o_site_de_um_link(self):
        for link, leaves in ((f"https://www.{NEW_ONE}/x", NEW_ONE), ("https://loja.exemplo.net.br", "exemplo.net.br"), ("https://m.exemplo.com/a", "exemplo.com"),
                          ("https://www.google.com/shopping/product/1", ""), ("https://produto.mercadolivre.com.br/MLB-1", ""),
                          ("https://ana.myshopify.com/x", ""), ("https://beto.lojaintegrada.com.br", ""), ("", ""), (None, "")):
            self.assertEqual(self.S.site_do_link(link), leaves, link)

    def test_uma_pergunta_por_ano_e_o_novo_todo_mes(self):
        S = self.S
        self.assertEqual(S.store_since("Loja Antiga", f"https://www.{STALE_ITEM}/a"), {"site": STALE_ITEM, "desde": "2009-03-15", "novo": False})
        self.assertEqual(S.store_since("Loja Novinha", f"https://{NEW_ONE}/a"), {"site": NEW_ONE, "desde": "2026-12-01", "novo": True})
        self.assertEqual(S.store_since("Loja Muda", f"https://{NO_DATE}/a"), {"site": NO_DATE, "desde": None, "novo": False})
        self.assertEqual(S.store_since("Não existe", "https://naoexiste.com/a"), {"site": "naoexiste.com", "desde": None, "novo": False})
        self.assertEqual(self.questions(), [STALE_ITEM, NEW_ONE, NO_DATE, "naoexiste.com"])
        self.assertIn("/registro/com/v1/domain/naoexiste.com", [c for _, c, _ in self.stores.requests], "o .com, no registro dele")
        for d, does in (("2027-01-24", []), ("2027-01-26", [NEW_ONE, NO_DATE]), ("2027-11-01", [NO_DATE]), ("2027-12-27", [STALE_ITEM, NO_DATE])):
            S.today_br, self.stores.requests[:] = (lambda d=d: d), []
            for x in (STALE_ITEM, NEW_ONE, NO_DATE):
                S.site_since(x)
            self.assertEqual(self.questions(), does, d)

    def test_so_o_dominio_vai_para_fora(self):
        self.S.site_since(STALE_ITEM)
        _, full_path, hdr = self.stores.requests[-1]
        self.assertEqual(full_path, "/registro/domain/" + STALE_ITEM)
        self.assertEqual(hdr.get("User-Agent"), "EconomIA (Home Assistant)")
        self.assertNotIn("Cookie", hdr)

    def test_o_que_o_registro_nao_atende(self):
        S = self.S
        for link in ("https://loja.io/x", "https://www.google.com/shopping/1", "https://ana.myshopify.com/x", None):
            self.assertIsNone(S.store_since("Loja da Ana", link)["desde"], link)
        self.assertEqual(self.questions(), [])
        self.stores.sites["amazon.com.br"] = "1999-01-01"
        self.assertEqual(S.store_since("Amazon", "https://www.google.com/shopping/1")["desde"], "1999-01-01", "o marketplace pelo nome")

    def test_a_recusa_espera_e_o_guardado_vale(self):
        S, times = self.S, []

        def refusal(p):
            times.append(p.full_path)
            return 429, "", "text/plain", {"Retry-After": "60"}
        self.stores.route_list["/registro/domain/" + NEW_ONE] = self.stores.route_list["/registro/domain/" + STALE_ITEM] = refusal
        with self.assertRaises(S.MutedSite):
            S.site_since(NEW_ONE)
        with self.assertRaises(S.MutedSite):
            S.site_since(STALE_ITEM)
        self.assertEqual(len(times), 1, "recusou: o mesmo registro espera")
        self.assertGreater(max(S.REGISTRY.paused.values()), S.time.time() + 6 * 3600 - 60)
        self.stores.sites["exemplo.com"] = "1995-08-14"
        self.assertEqual(S.site_since("exemplo.com")["desde"], "1995-08-14", "o outro registro continua")
        self.stashes(lojanovinha_com_br=("2026-12-01", "2026-10-01"))
        self.assertEqual(S.site_since(NEW_ONE), {"site": NEW_ONE, "desde": "2026-12-01", "novo": True}, "vencido, mas a data não muda")

    def test_as_respostas_estranhas(self):
        S = self.S
        for r, leaves in ((lambda p: {"events": [None, {"eventAction": "registration", "eventDate": "ontem"}]}, None), (lambda p: {"events": None}, None),
                       (lambda p: [1], None), (lambda p: (400, ""), None)):
            self.stores.route_list["/registro/domain/" + NEW_ONE] = r
            self.assertEqual(S.REGISTRY.created(NEW_ONE) or None, leaves)
        for r in (lambda p: (500, ""), lambda p: (200, "<html>")):
            self.stores.route_list["/registro/domain/" + NEW_ONE] = r
            with self.assertRaises(S.MutedSite):
                S.REGISTRY.created(NEW_ONE)
        with mock.patch.object(S.REGISTRY.opener, "open", side_effect=urllib.error.URLError("sem rede")), self.assertRaises(S.MutedSite):
            S.REGISTRY.created(NEW_ONE)
        self.assertEqual(S.REGISTRY.paused, {})
        S.write_json(S.SITES_SINCE, [1])
        self.assertEqual(S.sites_since(), {})

    def test_o_arquivo_tem_limite_e_sai_no_zero(self):
        S = self.S
        S.SITES_MAX = 2
        S.write_json(S.SITES_SINCE, {"a.com": {"desde": None, "em": "2026-01-01"}, "b.com": {"desde": None, "em": "2026-02-01"}, "lixo": 1})
        S.site_since(STALE_ITEM)
        self.assertEqual(sorted(S.sites_since()), ["b.com", STALE_ITEM])
        self.assertIn("sites_desde.json", S.OUT_AT_ZERO)


class Brand(Base):
    def setUp(self):
        super().setUp()
        self.stashes(lojanovinha_com_br=("2026-12-01", TODAY), lojaantiga_com_br=("2009-03-15", TODAY))

    def test_na_lista_nas_promocoes_e_nos_tamanhos(self):
        S, of = self.S, offers()
        of["lista"][0].update(tamanhos=[{"rede": "onli-loja-novinha", "quantidade": 250, "preco": 3, "fonte": f"https://{NEW_ONE}/250"}],
                              similares=[{"rede": "onli-loja-novinha", "produto": "Café X", "preco": 2, "fonte": f"https://{NEW_ONE}/x"}])
        before = json.dumps(of)
        r = S.mark_new_sites(of)
        self.assertEqual(json.dumps(of), before, "uma cópia: o ofertas.json não muda")
        i = r["lista"][0]
        self.assertEqual((i["a_parte"], i["sites_novos"]), ({"onli-loja-novinha": "novo"}, {"onli-loja-novinha": "2026-12-01"}))
        self.assertEqual((i["tamanhos"][0]["site_novo"], i["similares"][0]["site_novo"]), ("2026-12-01", "2026-12-01"))
        self.assertEqual([o.get("site_novo") for o in r["categorias"][1]["ofertas"]], ["2026-12-01", None])
        self.assertEqual(S.mark_new_sites(r), r, "marcar de novo dá o mesmo")

    def test_o_preco_falso_nao_deixa_o_certo_a_parte(self):
        of = offers()
        of["lista"][0].update(precos={"merc-super-dia": 20.0, "onli-loja-novinha": 2.0}, a_parte={"merc-super-dia": "kit"})
        self.assertEqual(self.S.mark_new_sites(of)["lista"][0]["a_parte"], {"onli-loja-novinha": "novo"})
        of["lista"][0].update(precos={"merc-super-dia": 20.0, "merc-outro": 21.0, "onli-loja-novinha": 2.0}, a_parte={"merc-outro": "tamanho"})
        self.assertEqual(self.S.mark_new_sites(of)["lista"][0]["a_parte"], {"merc-outro": "tamanho", "onli-loja-novinha": "novo"})

    def test_o_unico_preco_tambem_nao_conta(self):
        of = offers()
        of["lista"][0]["precos"] = {"onli-loja-novinha": 9.9}
        self.offers(of)
        i = self.S.list_data()[0][0]
        self.assertIsNone(i["mais_barato"])
        self.assertEqual(i["precos"][0]["site_novo"], "2026-12-01")

    def test_o_que_nao_e_oferta(self):
        S = self.S
        self.assertIsNone(S.mark_new_sites(None))
        of = {"lista": [None, {"produto": "Leite"}], "categorias": [None, {}]}
        self.assertEqual(S.mark_new_sites(of), of)
        self.assertEqual(S._offer_sites(of), [])

    def test_a_loja_do_bairro_nunca(self):
        of = offers()
        of["lista"][0]["links"]["merc-super-dia"] = f"https://{NEW_ONE}/x"
        self.assertNotIn("merc-super-dia", self.S.mark_new_sites(of)["lista"][0]["a_parte"])

    def test_a_lista_a_conversa_e_as_ferramentas(self):
        S = self.S
        self.offers(offers())
        i = S.list_data()[0][0]
        self.assertEqual((i["mais_barato"]["loja"], i["mais_barato"]["preco"]), ("Loja Antiga", 18.5))
        cfg, of = S.load_config(), S.without_disliked(S.read_json(S.OFFERS, {}))
        notice = "fora do mais barato, em site novo: Loja Novinha R$ 9,90 (o site existe desde 01/12/2026)"
        conversation = S.chat_context("lista")
        self.assertIn("mais barato no Loja Antiga", conversation)
        self.assertIn(notice, conversation)
        self.assertIn("(também Super Dia R$ 20,00)", conversation, "e não repete a do site novo")
        self.assertIn("site novo (existe desde 01/12/2026): confira bem a loja antes de comprar", conversation)
        self.assertLess(conversation.index("Fone Verde"), conversation.index("Fone Azul"), "o maior desconto é de um site novo: por último")
        item_list = S._tool_list({}, cfg, of)
        self.assertIn(notice, item_list)
        self.assertIn("R$ 18,50", item_list)
        self.assertIn("site novo, fora do mais barato", S._tool_price({"produto": "Café Pilão 500 g"}, cfg, of))
        promos = S._tool_offers({"categoria": "online"}, cfg, of)
        self.assertLess(promos.index("Fone Verde"), promos.index("Fone Azul"))
        self.assertIn("site novo (existe desde 01/12/2026)", promos)

    def test_o_item_so_com_o_site_novo(self):
        S, of = self.S, offers()
        of["lista"][0]["precos"] = {"onli-loja-novinha": 9.9}
        self.offers(of)
        cfg = S.load_config()
        for t in (S.chat_context("lista"), S._tool_list({}, cfg, S.without_disliked(of))):
            self.assertIn("fora do mais barato, em site novo: Loja Novinha R$ 9,90", t)
            self.assertNotIn("sem preço na última busca", t)

    def test_as_ofertas_da_lista_e_o_sensor(self):
        S, of = self.S, offers()
        of["categorias"][1]["ofertas"] = [dict(PROMO, id="o3", produto="Café Pilão 500 g", preco_oferta=9.9, preco_normal=30, valido_ate="2026-12-31"),
                                          dict(PROMO2, id="o4", produto="Café Pilão 500 g", preco_oferta=18, preco_normal=20, valido_ate="2026-12-31")]
        self.config(usar_ia=False, categorias=["mercados", "online"], lista=[{"produto": COFFEE["produto"]}], lojas_perfil="todas")
        self.offers(of)
        cfg = S.load_config()
        self.assertEqual([x["loja"] for x in S.list_offers(cfg, S.without_disliked(of))[0]], ["Loja Antiga"])
        self.assertEqual([x["loja"] for x in json.loads(S._tool_promotions({}, cfg, S.without_disliked(of)))["itens"]], ["Loja Antiga"])
        self.assertEqual(S.list_states(cfg)["binary_sensor.economia_oferta"]["attributes"]["maior_desconto"], 10)

    def test_o_historico_de_hoje(self):
        """O preço do dia foi anotado antes de se saber que o site é novo: sai, e entra o menor dos outros."""
        S = self.S
        os.remove(S.SITES_SINCE)
        self.offers(offers())
        k = S.norm(COFFEE["produto"])
        self.assertEqual(S.read_json(S.DAY_PRICES)[k]["dias"][TODAY][:2], [9.9, "Loja Novinha"])
        self.assertEqual(S.check_sites(), [NEW_ONE])
        self.assertEqual(S.read_json(S.DAY_PRICES)[k]["dias"][TODAY][:2], [18.5, "Loja Antiga"])
        of = offers()
        of["lista"][0]["precos"] = {"onli-loja-novinha": 9.9}
        S.write_json(S.DAY_PRICES, {k: {"nome": "Café", "dias": {TODAY: [9.9, "Loja Novinha"]}}})
        self.offers(of)
        self.assertEqual(S.read_json(S.DAY_PRICES), {}, "sem outro preço, o dia fica sem nenhum")


class FewAtATime(Base):
    def test_depois_da_busca_e_no_laco(self):
        S, of = self.S, offers()
        of["categorias"][1]["ofertas"] += [dict(PROMO, id=f"x{n}", rede="onli-loja-novinha", fonte=f"https://loja{n}.com.br/x") for n in range(12)]
        self.offers(of)
        S._search_sites([COFFEE["produto"]])
        self.assertEqual(self.questions(), [NEW_ONE, STALE_ITEM], "o Buscar o preço pergunta só as do item")
        S._search_sites()
        self.assertEqual(len(self.questions()), 2 + 6)
        self.assertEqual(S.sites_on_the_spot(), [])
        self.assertEqual(len(self.questions()), 2 + 6 + 3, "o resto, três por minuto")
        with mock.patch.object(S, "_is_busy", lambda: True):
            S.sites_on_the_spot()
        self.assertEqual(len(self.questions()), 11, "numa busca, espera")
        for _ in range(4):
            S.sites_on_the_spot()
        self.assertEqual(sorted(set(self.questions())), sorted(self.questions()))
        self.assertEqual(len(self.questions()), 14)
        self.assertFalse(S._SITES["falta"])

    def test_o_registro_fora_do_ar_fica_para_depois(self):
        S, of = self.S, offers()
        of["categorias"][1]["ofertas"].append(dict(PROMO, id="x", fonte="https://loja.com/x"))
        self.stores.sites["loja.com"] = "2001-01-01"
        self.stores.route_list["/registro/domain/" + NEW_ONE] = lambda p: (503, "")
        self.offers(of)
        self.assertEqual(S.check_sites(), [])
        self.assertEqual(sorted(S.sites_since()), ["loja.com"], "o .br não respondeu; o .com, sim")
        self.assertEqual(S.sites_on_the_spot(), [])
        self.assertEqual(sorted(S.sites_since()), ["loja.com"], "espera 10 minutos")
        self.assertTrue(any("o registro do .br não respondeu" in m for m in self.log))
        del self.stores.route_list["/registro/domain/" + NEW_ONE]
        S._SITES["de_novo"] = 0
        self.assertEqual(S.sites_on_the_spot(), [NEW_ONE])

    def test_o_erro_nao_atrapalha_a_busca(self):
        with mock.patch.object(self.S, "check_sites", side_effect=RuntimeError("quebrou")):
            self.S._search_sites()
        self.assertTrue(any("sites das lojas: quebrou" in m for m in self.log))

    def test_as_buscas_perguntam(self):
        S, done_list = self.S, []
        with mock.patch.object(S, "check_sites", lambda maximum=6, items=None: done_list.append(items)):
            self.config(cep="", categorias=["mercados"])
            S.search_items(["Café"])
            self.assertEqual(done_list, [], "a busca que falhou não pergunta")
            self.config(usar_ia=False, categorias=["mercados"], lista=[{"produto": COFFEE["produto"]}])
            self.stores.catalog["giassi"] = [prod("Café Pilão Tradicional 500g", 19.90, "Mercearia/Café")]
            S.search_items([COFFEE["produto"]])
            self.assertEqual(done_list, [[COFFEE["produto"]]])
            S.fetch()
            self.assertEqual(done_list, [[COFFEE["produto"]], None])


class Compare(Base):
    def compares(self, price_values, offer):
        S = self.S
        self.offers(offers())
        ent = {offer["produto"]: {"precos": {r: v for r, (v, _) in price_values.items()}, "links": {r: u for r, (_, u) in price_values.items()}}}
        networks = [{"id": r, "nome": r[5:].replace("-", " ").title()} for r in price_values]
        with mock.patch.object(S, "search_scripts", lambda *a, **k: ([({"id": "online", "redes": networks}, ent)], {}, [])):
            S.compare_offer(S.offer_id(offer))
        return S.SEARCH["avisos"]

    def test_o_site_novo_nao_e_o_menor(self):
        S = self.S
        price_values = {"onli-loja-novinha": (5.0, f"https://{NEW_ONE}/f"), "onli-loja-terceira": (70.0, "https://lojaterceira.com.br/f")}
        self.assertEqual(self.compares(price_values, PROMO2), ["Fone Verde: mais barato em Loja Terceira."])
        comp = next(iter(S.screen_comparisons().values()))["precos"]
        self.assertEqual([(p["loja"], p.get("site_novo")) for p in comp], [("Loja Novinha", "2026-12-01"), ("Loja Terceira", None)])
        self.assertNotIn("site_novo", json.dumps(S.comparisons()), "o guardado não muda")
        self.assertEqual(self.compares({"onli-loja-novinha": (5.0, f"https://{NEW_ONE}/f")}, PROMO2), ["Fone Verde: a oferta é o menor preço."])

    def test_a_oferta_de_um_site_novo_nao_e_o_menor_preco(self):
        self.stashes(lojanovinha_com_br=("2026-12-01", TODAY))
        self.assertEqual(self.compares({"onli-loja-antiga": (70.0, f"https://{STALE_ITEM}/f")}, PROMO), [])


class Tool(Base):
    def calls(self, **a):
        return self.S.chamar_ferramenta("site_da_loja", a, "CorrerIA") if hasattr(self.S, "chamar_ferramenta") else self.S._tool_site(a, self.S.load_config(), self.S.read_json(self.S.OFFERS, {}))

    def test_a_resposta(self):
        self.offers(offers())
        self.assertEqual(self.calls(site=f"https://www.{NEW_ONE}/x"), f"O site {NEW_ONE} existe desde 01/12/2026: tem menos de 6 meses. Peça para a pessoa "
                                                                   "conferir bem a loja antes de comprar.")
        self.assertEqual(self.calls(loja="Loja Antiga"), f"O site {STALE_ITEM} existe desde 15/03/2009.")
        self.assertEqual(self.calls(loja="Loja Qualquer"), "Não consegui saber desde quando o site de Loja Qualquer existe.")
        self.assertEqual(self.calls(site="ana.myshopify.com"), "Não consegui saber desde quando o site myshopify.com existe.")
        with self.assertRaises(self.S.ToolError):
            self.calls()
        self.stores.route_list["/registro/domain/exemplo.com.br"] = lambda p: (500, "")
        with self.assertRaisesRegex(self.S.ToolError, "Não consegui saber agora"):
            self.calls(site="exemplo.com.br")


class Route(RouteList):
    def test_a_janela_da_loja(self):
        route = "/api/site-da-loja"
        self.stores.sites.update({NEW_ONE: self.S.today_br(), STALE_ITEM: "2009-03-15"})
        self.stores.route_list["/registro/domain/foradoar.com.br"] = lambda p: (500, "")
        self.assertEqual(self.asks("POST", route, {"link": "x"})[0], 400)
        self.assertEqual(self.asks("POST", route, raw=b"{")[0], 400)
        self.assertEqual(self.asks("POST", route, {"loja": "Loja Antiga", "link": f"https://{STALE_ITEM}/x"}), (200, {"ok": True, "site": STALE_ITEM, "desde": "2009-03-15", "novo": False}))
        self.assertEqual(self.asks("POST", route, {"loja": "Loja Novinha", "link": f"https://{NEW_ONE}/x"})[1]["novo"], True)
        self.assertEqual(self.asks("POST", route, {"loja": "Loja da Ana"}), (200, {"ok": True, "site": "", "desde": None, "novo": False}))
        st, r = self.asks("POST", route, {"loja": "Fora", "link": "https://foradoar.com.br"})
        self.assertEqual((st, r["ok"]), (200, False))
        self.assertIn("Não consegui saber agora", r["msg"])

    def test_o_comparar_preco_no_estado(self):
        self.S.write_json(self.S.COMPARISONS, {"o1": {"em": TODAY, "precos": [{"loja": "Loja Novinha", "preco": 5, "equivale": 5, "online": True, "fonte": f"https://{NEW_ONE}/f"}, None]}})
        self.S.write_json(self.S.SITES_SINCE, {NEW_ONE: {"desde": self.S.today_br(), "em": self.S.today_br()}})
        self.assertEqual(self.asks("GET", "/api/estado")[1]["comparacoes"]["o1"]["precos"][0]["site_novo"], self.S.today_br())
