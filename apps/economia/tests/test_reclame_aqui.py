"""A nota da loja da internet no Reclame Aqui, pelo SerpApi: a empresa casada pelo site antes do nome (sem certeza, nenhuma), guardada por 30 dias,
no Comparar preço da tela e na ferramenta do CorrerIA. O SerpApi é de mentira."""
import json
import os
from pathlib import Path

from support import Scenario, category
from test_api_flows import Server


def company(name, site="", **more):
    """Uma empresa como o SerpApi manda (o companies do engine=reclameaqui)."""
    return dict({"name": name, "company_id": "abc", "shortname": name.lower().replace(" ", "-"), "website": site,
                 "link": "https://www.reclameaqui.com.br/empresa/" + name.lower().replace(" ", "-") + "/", "location": "Exemplópolis - EX",
                 "reputation": "Ótima", "reputation_status": "great", "reputation_score": 8.4, "solved_rate": 90.2, "complaints": 1234}, **more)


class Base(Scenario):
    def setUp(self):
        super().setUp()
        self.S.write_secrets({"serpapi": {"key": "chave-serpapi"}})
        self.found, self.requests = {}, []

        def serp(p):
            self.requests.append(p.query["q"][0])
            self.assertEqual((p.query["engine"], p.query["tab"]), (["reclameaqui"], ["companies"]))
            r = self.found.get(p.query["q"][0], [])
            return {"companies": r} if isinstance(r, list) else r
        self.stores.route_list["/serpapi"] = serp


class Match(Base):
    def test_o_dominio(self):
        d = self.S.domain_of
        for u, leaves in (("https://www.loja.exemplo.com.br/x?y=1", "exemplo.com.br"), ("exemplo.com.br", "exemplo.com.br"), ("www.exemplo.com", "exemplo.com"),
                       ("https://pt.exemplo.com/a", "exemplo.com"), ("http://loja.exemplo.co.uk:8080/", "exemplo.co.uk"), ("https://exemplo.eco.br", "exemplo.eco.br"),
                       ("com.br", ""), ("localhost", ""), ("https://192.168.0.10/x", ""), ("", ""), (None, ""), ("uma loja", ""), ("https://[::1", "")):
            self.assertEqual(d(u), leaves, u)

    def test_o_dominio_da_loja(self):
        f = self.S._store_domain
        for name, link, leaves in (("Magalu", "https://www.google.com/shopping/product/1", "magazineluiza.com.br"), ("Magazine Luiza", None, "magazineluiza.com.br"),
                                ("Amazon", None, "amazon.com.br"), ("Amazonas Pneus", None, ""),  # não é a Amazon
                                ("Loja Lume", "https://www.lojalume.com.br/cafe/p", "lojalume.com.br"),
                                ("Loja Lume", "https://www.mercadolivre.com.br/lume/p/MLB1", ""), ("Loja Lume", "https://www.google.com/url?q=lume", ""),
                                ("Loja Lume", "https://www.outracoisa.com.br/cafe", ""), ("Loja Lume", None, ""), ("Loja Lume", "sem endereço", "")):
            self.assertEqual(f(name, link), leaves, (name, link))

    def test_a_empresa_certa(self):
        S = self.S
        name = lambda *a: (S._right_company(*a) or {}).get("name")  # noqa: E731
        several = [company("Lume Pneus", "lumepneus.com.br"), company("Loja Lume - Lojas Físicas", "www.lojalume.com.br", complaints=9000),
                  company("Loja Lume - Loja Online", "https://lojalume.com.br/", complaints=50)]
        self.assertEqual(name(several, "Loja Lume", "lojalume.com.br"), "Loja Lume - Loja Online", "do mesmo site, a da loja online")
        self.assertEqual(name(several + [company("Loja Lume", "lojalume.com.br", complaints=1)], "Loja Lume", "lojalume.com.br"), "Loja Lume", "a do mesmo nome, antes")
        self.assertEqual(name([company("A", "x.com.br", complaints=1), company("B", "x.com.br", complaints=7)], "Loja X", "x.com.br"), "B", "a com mais reclamações")
        self.assertIsNone(name(several, "Loja Lume", ""), "sem o site e sem o nome igual, nenhuma")
        self.assertEqual(name([company("LOJA LUME", "")], "Loja Lume", "lojalume.com.br"), "LOJA LUME", "o nome igual, sem site para comparar")
        self.assertEqual(name([company("Loja Lume", "lojalume.com")], "Loja Lume", "lojalume.com.br"), "Loja Lume", "o .com da mesma loja")
        self.assertIsNone(name([company("Loja Lume", "lumemoveis.com.br")], "Loja Lume", "lojalume.com.br"), "o nome igual com outro site é outra empresa")
        self.assertIsNone(name([company("Loja Lume"), company("Loja Lume")], "Loja Lume", ""), "duas com o mesmo nome: não dá para saber")
        self.assertIsNone(name([company("Loja Lume", link="https://exemplo.com/loja-lume"), None, {"name": "Loja Lume"}], "Loja Lume", ""), "o link tem de ser do Reclame Aqui")
        self.assertIsNone(name([company("Loja Lume", link="javascript://www.reclameaqui.com.br/%0aalert(1)")], "Loja Lume", ""), "e um endereço da internet, que o botão abre")
        self.assertIsNone(name(None, "Loja Lume", ""))


class Note(Base):
    def test_pelo_site_e_guardada_por_30_dias(self):
        S = self.S
        self.found["magazineluiza.com.br"] = [company("Magazine Luiza - Loja Online", "www.magazineluiza.com.br"), company("Outra", "outra.com.br")]
        r = S.reclame_aqui("Magalu", "https://www.google.com/shopping/product/1")
        self.assertEqual(r["empresa"], {"nome": "Magazine Luiza - Loja Online", "link": "https://www.reclameaqui.com.br/empresa/magazine-luiza---loja-online/",
                                        "site": "magazineluiza.com.br", "reputacao": "Ótima", "selo": "great", "nota": 8.4, "resolve": 90.2, "reclamacoes": 1234})
        self.assertEqual(S.reclame_aqui("Magazine Luiza"), r, "a mesma loja, por outro nome")
        self.assertEqual(self.requests, ["magazineluiza.com.br"], "uma consulta só, por 30 dias")
        g = S.read_json(S.RECLAME_AQUI, {})
        del g["magazineluiza.com.br"]["empresa"]["selo"]
        S.write_json(S.RECLAME_AQUI, g)
        self.assertEqual((S.reclame_aqui("Magalu")["empresa"]["selo"], len(self.requests)), ("great", 1), "a de uma versão antiga ganha o código, sem outra consulta")
        g["magazineluiza.com.br"]["hora"] -= S.RECLAME_TTL
        S.write_json(S.RECLAME_AQUI, g)
        S.reclame_aqui("Magalu")
        self.assertEqual(len(self.requests), 2, "depois de 30 dias, pergunta de novo")

    def test_pelo_nome_quando_o_site_nao_acha(self):
        S = self.S
        self.found["Loja Lume"] = [company("Loja Lume", "", reputation="RA1000", reputation_status="ra1000")]
        r = S.reclame_aqui("Loja Lume (loja oficial)", "https://www.lojalume.com.br/p")
        self.assertEqual((r["empresa"]["reputacao"], self.requests), ("RA1000", ["lojalume.com.br", "Loja Lume"]))

    def test_sem_certeza_nao_mostra_e_guarda(self):
        S = self.S
        self.found["Loja Lume"] = [company("Lume Pneus", "lumepneus.com.br")]
        for _ in range(2):
            self.assertIsNone(S.reclame_aqui("Loja Lume")["empresa"])
        self.assertEqual(self.requests, ["Loja Lume"], "a que não achou também fica guardada")

    def test_sem_nota_e_status_novo(self):
        S = self.S
        without = company("Loja Lume", "", reputation="Sem reputação", reputation_status="no_index", complaints=0)
        del without["reputation_score"], without["solved_rate"]
        self.found.update({"Loja Lume": [without], "Loja Sol": [company("Loja Sol", reputation="Outra", reputation_status="novo")],
                             "Loja Lua": [company("Loja Lua", reputation=None, reputation_status=None)]})
        self.assertEqual({k: S.reclame_aqui("Loja Lume")["empresa"][k] for k in ("reputacao", "nota", "resolve", "reclamacoes")},
                         {"reputacao": "Sem reputação", "nota": None, "resolve": None, "reclamacoes": 0})
        self.found.update({"Loja Mar": [company("Loja Mar", reputation=None, reputation_status="selo_novo")], "Loja Rio": [company("Loja Rio", reputation="", reputation_status="great")]})
        found = [S.reclame_aqui(f"Loja {n}")["empresa"] for n in ("Sol", "Lua", "Mar", "Rio")]
        self.assertEqual([(e["reputacao"], e["selo"]) for e in found], [("Outra", "novo"), ("Sem reputação", ""), ("Selo novo", "selo_novo"), ("Ótima", "great")])

    def test_a_que_nao_resolve_nada(self):
        """O 0 é resposta, e é a que mais interessa: não some como o que não veio."""
        S = self.S
        self.found["Loja Lume"] = [company("Loja Lume", reputation="Não recomendada", reputation_status="not_recommended", reputation_score=0, solved_rate=0.0, complaints=37)]
        e = S.reclame_aqui("Loja Lume")["empresa"]
        self.assertEqual((e["reputacao"], e["nota"], e["resolve"], e["reclamacoes"]), ("Não recomendada", 0, 0, 37))
        self.assertIn("Não recomendada, nota 0 de 10, resolve 0% das reclamações, 37 reclamações.", S.TOOL_IMPL["reclame_aqui"]({"loja": "Loja Lume"}, S.load_config(), {}))

    def test_erros_nao_ficam_guardados(self):
        S = self.S
        self.found["Loja Lume"] = {"error": "Your account has run out of searches."}
        with self.assertRaisesRegex(S.SerpApiError, "Acabou o limite"):
            S.reclame_aqui("Loja Lume")
        self.found["Loja Lume"] = {"error": "Reclame Aqui hasn't returned any results for this query."}
        self.assertIsNone(S.reclame_aqui("Loja Lume")["empresa"], "respondeu que não tem: não é erro")
        S.write_secrets({})
        with self.assertRaisesRegex(S.SerpApiError, "Falta a chave"):
            S.reclame_aqui("Loja Lume")

    def test_as_mais_antigas_saem(self):
        S = self.S
        S.RECLAME_MAX = 2
        for i, n in enumerate(("Loja Um", "Loja Dois", "Loja Tres")):
            S.reclame_aqui(n)
            g = S.read_json(S.RECLAME_AQUI, {})
            g[S.norm(n)]["hora"] += i
            S.write_json(S.RECLAME_AQUI, g)
        self.assertEqual(set(S.read_json(S.RECLAME_AQUI, {})), {"loja dois", "loja tres"})

    def test_o_comecar_do_zero_e_o_tirar_a_chave_limpam(self):
        S = self.S
        self.config()
        S.reclame_aqui("Loja Lume")
        self.assertTrue(os.path.exists(S.RECLAME_AQUI))
        S.reset()
        self.assertFalse(os.path.exists(S.RECLAME_AQUI))


class Correria(Base):
    def test_a_ferramenta(self):
        S = self.S
        cfg = self.config(lojas={"adicionar": [{"nome": "Loja Sol", "categoria": "mercados", "site": "https://lojasol.com.br"}]})
        self.assertIn("reclame_aqui", [f["nome"] for f in S.enabled_tools(cfg)])
        self.assertIs(S.features(cfg)["reclame_aqui"], True)
        # o site da loja vem do link de um preço dela, do cadastro ou do que a pessoa diz
        self.offers({"categorias": [category("online", [("onli-loja-lume", "Loja Lume", None)])],
                      "lista": [{"produto": "Café", "precos": {"onli-loja-lume": {"preco": 20}}, "links": {"onli-loja-lume": "https://www.lojalume.com.br/cafe"}}]})
        self.found.update({"lojalume.com.br": [company("Loja Lume", "lojalume.com.br")], "lojasol.com.br": [company("Loja Sol", "lojasol.com.br", complaints=1, solved_rate=None)],
                             "lojalua.com.br": [company("Loja Lua", "lojalua.com.br", reputation_score=None)]})
        self.assertEqual(S.use_tool("reclame_aqui", {"loja": "Loja Lume"}),
                         "Loja Lume (lojalume.com.br) no Reclame Aqui: Ótima, nota 8,4 de 10, resolve 90,2% das reclamações, 1234 reclamações. "
                         "https://www.reclameaqui.com.br/empresa/loja-lume/")
        self.assertIn("Ótima, nota 8,4 de 10, 1 reclamação. ", S.use_tool("reclame_aqui", {"loja": "Loja Sol"}))
        self.assertIn("Ótima, resolve 90,2%", S.use_tool("reclame_aqui", {"loja": "Loja Lua", "site": "lojalua.com.br"}))
        # o site que a pessoa diz vale mesmo sem o nome da loja nele: a nota é a dele, não a da outra de nome igual
        self.found.update({"cbstore.com.br": [company("Casa Aurora", "cbstore.com.br", reputation="Ruim", reputation_status="bad")],
                             "Casa Aurora": [company("Casa Aurora", "casaaurora.com.br")]})
        self.assertIn("Casa Aurora (cbstore.com.br) no Reclame Aqui: Ruim", S.use_tool("reclame_aqui", {"loja": "Casa Aurora", "site": "https://www.cbstore.com.br/x"}))
        self.assertIn("Casa Aurora (casaaurora.com.br) no Reclame Aqui: Ótima", S.use_tool("reclame_aqui", {"loja": "Casa Aurora", "site": "https://www.google.com.br/x"}))
        # o marketplace é achado pelo nome, também com outro endereço dito
        self.found["magazineluiza.com.br"] = [company("Magazine Luiza", "magazineluiza.com.br")]
        self.assertIn("Magazine Luiza (magazineluiza.com.br) no Reclame Aqui", S.use_tool("reclame_aqui", {"loja": "Magalu", "site": "https://www.magalu.com"}))
        self.assertEqual(S.use_tool("reclame_aqui", {"loja": "Loja Nenhuma"}), "Não achei a loja Loja Nenhuma no Reclame Aqui com certeza de que é ela.")
        with self.assertRaisesRegex(S.ToolError, "nome da loja"):
            S.use_tool("reclame_aqui", {"loja": " "})
        S.write_secrets({})
        self.assertNotIn("reclame_aqui", [f["nome"] for f in S.enabled_tools(cfg)], "sem a chave do SerpApi, a ferramenta não aparece")
        with self.assertRaisesRegex(S.ToolError, "Falta a chave"):
            S.use_tool("reclame_aqui", {"loja": "Loja Lume"})

    def test_o_comparar_diz_quais_sao_da_internet(self):
        S = self.S
        ent = {"base": {"quantidade": 1, "unidade": "un"}, "precos": {"merc-lume": 20.0, "onli-loja-sol": {"preco": 18.0, "carrinho": True}},
               "links": {"onli-loja-sol": "https://lojasol.com.br/x"}}
        ps = S.compare_prices(ent, {"merc-lume": "Mercado Lume", "onli-loja-sol": "Loja Sol"}, {"produto": "Café Solar", "rede": "merc-solaris"}, "Mercado Solaris")
        self.assertEqual([(p["loja"], p.get("online"), p.get("fonte")) for p in ps], [("Loja Sol", True, "https://lojasol.com.br/x"), ("Mercado Lume", None, None)])


class Route(Server):
    def test_a_nota_pela_tela(self):
        S = self.S
        self.config(correria=True)
        self.assertIs(self.asks("GET", "/api/estado")[1]["reclame_aqui"], False)
        tool_def = lambda: json.loads(Path(os.path.join(self.folder, "share", "correria.json")).read_text(encoding="utf-8"))["recursos"]["reclame_aqui"]  # noqa: E731
        self.assertIs(tool_def(), False)
        st, d = self.asks("POST", "/api/reclame-aqui", {"loja": "Loja Lume"})
        self.assertEqual((st, d["ok"]), (200, False))
        self.assertIn("Falta a chave do SerpApi", d["msg"])
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"serpapi": {"key": "chave-nova"}})[0], 200)
        self.assertIs(self.asks("GET", "/api/estado")[1]["reclame_aqui"], True)
        self.assertIs(tool_def(), True, "o CorrerIA fica sabendo na hora")
        self.stores.route_list["/serpapi"] = lambda p: {"companies": [company("Loja Lume", "lojalume.com.br")]}
        st, d = self.asks("POST", "/api/reclame-aqui", {"loja": "Loja Lume", "link": "https://lojalume.com.br/cafe"})
        self.assertEqual((st, d["ok"], d["empresa"]["nota"], d["empresa"]["site"]), (200, True, 8.4, "lojalume.com.br"))
        self.assertNotIn("chave-nova", json.dumps(d))
        for body in ({}, {"loja": ""}, {"loja": None}):
            self.assertEqual(self.asks("POST", "/api/reclame-aqui", body)[0], 400)
        self.assertTrue(os.path.exists(S.RECLAME_AQUI))
        self.asks("PUT", "/api/integracoes", {"serpapi": None})
        self.assertFalse(os.path.exists(S.RECLAME_AQUI), "sem a chave, as notas guardadas saem")
        self.assertIs(tool_def(), False)
