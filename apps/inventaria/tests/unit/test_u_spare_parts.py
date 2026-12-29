"""IN-V02 («Qual refil, qual filtro, qual saco»): O que ele usa: as peças de um item da casa (spare_parts.py e o server.py), com a pesquisa de mentira: só
a marca, o modelo e a categoria saem; o que a IA traz é conferido (os tipos, os tamanhos e a página, que tem de ser uma da pesquisa) e nada fica
guardado sozinho; a lista de compras, o Desfazer, o Duplicar, o Juntar, o backup, a planilha e a ferramenta do CorrerIA. Casa inventada."""
import csv
import io
import json
import os
from datetime import datetime, timedelta
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import web_search as B
from ai import tools_inventaria as F
from services import merge_rules as J
from services import spare_parts as P
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
SITE = "https://www.marcax.example/filtros/f123"
LOJA = "https://loja.example/p/saco-s9?cor=azul"
FONTES = [{"titulo": "marcax.example", "url": SITE}, {"titulo": "Loja", "url": LOJA}, {"titulo": "x", "url": "javascript:alert(1)"}, "lixo", {"titulo": "de novo", "url": SITE}]
FILTRO = {"nome": "filtro de água", "codigo": "F123", "dias": 182, "url": SITE}


def achadas(*ps, fontes=FONTES):
    return P.achadas("", {"pecas": list(ps)}, P.fontes_de(fontes))


class Regras(UnitBase):
    def test_de_quanto_em_quanto_tempo(self):
        self.assertEqual([P.cada_da_pagina(n) for n in (182, 365, 360, 30, 90, 45, 14, 730, 1)], [180, 365, 365, 30, 90, 45, 14, 730, 1])
        self.assertEqual([P.cada_da_pagina(n) for n in (True, "180", None, 0, -3, 5000, float("nan"), [])], [0] * 8)
        self.assertEqual(P.cada_de(28), 28, "o que a pessoa escreveu fica como está")

    def test_clean(self):
        self.assertEqual(P.clean("lixo"), [])
        ps = P.clean([3, {"nome": ""}, {"nome": 5}, {"nome": " Filtro \n de água ", "codigo": "F123", "cada": 180, "url": SITE, "em": "2026-12-27T10:00:00", "id": "a1b2c3d4"},
                      {"nome": "Outro nome", "codigo": "f-123"}, {"nome": "Saco", "cada": "x", "url": "ftp://x", "id": "../../x"}, {"nome": "saco"}])
        self.assertEqual(ps[0], {"id": "a1b2c3d4", "nome": "Filtro de água", "codigo": "F123", "cada": 180, "url": SITE, "site": "marcax.example", "em": "2026-12-27"})
        self.assertEqual([(p["nome"], p["codigo"], p["cada"]) for p in ps], [("Filtro de água", "F123", 180), ("Saco", "", 0)], "o mesmo código é a mesma peça")
        self.assertRegex(ps[1]["id"], r"^[a-f0-9]{8}$")
        self.assertEqual(P.clean(ps), ps, "limpar de novo não muda nada")
        muitas = P.clean([{"nome": f"Peça {n}", "id": "iguais11"} for n in range(20)])
        self.assertEqual((len(muitas), len({p["id"] for p in muitas})), (12, 12), "cabem 12, cada uma com o seu id")
        self.assertEqual(P.clean([{"nome": "Filtro IMEI 111111111111111", "codigo": "Tel: (11) 98888-7777"}])[0]["codigo"], "", "sem telefone nem IMEI")

    def test_o_que_a_pessoa_escreve(self):
        self.assertEqual(P.escrita({"nome": " Filtro  de água ", "codigo": " F 123 ", "cada": 28}), {"nome": "Filtro de água", "codigo": "F 123", "cada": 28})
        self.assertEqual(P.escrita({"nome": "Saco", "cada": ""})["cada"], 0)
        for ruim, diz in (({}, "o que é"), ({"nome": 7}, "o que é"), ({"nome": "x" * 61}, "60"), ({"nome": "a", "codigo": "x" * 41}, "40"), ({"nome": "a", "cada": 4000}, "3650"),
                          ({"nome": "a", "cada": True}, "3650"), ({"nome": "a", "cada": "180"}, "3650"), ({"nome": "a", "codigo": "SN: ABC12345"}, "número de série")):
            with self.subTest(ruim=ruim), self.assertRaises(P.Erro) as cm:
                P.escrita(ruim)
            self.assertIn(diz, str(cm.exception))

    def test_por_e_corrigir(self):
        l1, p = P.por([], {"nome": "Filtro de água", "codigo": "F123", "cada": 180, "url": SITE, "site": "marcax.example"}, hoje="2026-12-27")
        self.assertEqual((p["em"], p["url"]), ("2026-12-27", SITE))
        with self.assertRaises(P.Erro):
            P.por(l1, {"nome": "Filtro", "codigo": "f-123", "cada": 0})
        l2, c = P.por(l1, {"nome": "Refil do filtro", "codigo": "F123", "cada": 90}, p["id"])
        self.assertEqual((c["id"], c["url"], c["cada"], len(l2)), (p["id"], SITE, 90, 1), "o mesmo código: a página continua")
        _, c = P.por(l1, {"nome": "Filtro de água", "codigo": "F124", "cada": 180}, p["id"])
        self.assertNotIn("url", c, "outro código: a página de antes não prova nada")
        with self.assertRaises(P.Erro):
            P.por(l1, {"nome": "x", "codigo": "", "cada": 0}, "naotem1")
        with self.assertRaises(P.Erro):
            P.por([{"nome": f"Peça {n}"} for n in range(12)], {"nome": "Mais uma", "codigo": "", "cada": 0})

    def test_o_nome_na_lista_de_compras(self):
        self.assertEqual(P.compra_de("coz-001", {"id": "a1b2", "nome": "Filtro de água", "codigo": "F123"}), {"id": "peca:coz-001:a1b2", "name": "Filtro de água F123"})
        self.assertEqual(P.nome_de({"nome": "Saco S9", "codigo": "s9"}), "Saco S9", "o código que já está no nome não se repete")
        self.assertEqual(P.nome_de({"nome": "Saco", "codigo": ""}), "Saco")


class Achadas(UnitBase):
    def test_so_com_a_pagina_da_pesquisa(self):
        ps = achadas(FILTRO, {"nome": "Saco", "codigo": "S9", "dias": 0, "url": "https://loja.example/outra"}, {"nome": "Escova", "codigo": "E1", "url": "https://inventado.example/x"},
                     {"nome": "Sem página", "codigo": "Z1"}, {"nome": "Ruim", "codigo": "Z2", "url": "javascript:alert(1)"})
        self.assertEqual([(p["nome"], p["codigo"], p["cada"], p["url"], p["site"]) for p in ps],
                         [("Filtro de água", "F123", 180, SITE, "marcax.example"), ("Saco", "S9", 0, LOJA, "loja.example")])
        self.assertEqual(achadas(FILTRO, fontes=[]), [], "sem fonte, nenhuma")

    def test_os_tipos_e_os_tamanhos(self):
        ruins = [None, 3, "x", {**FILTRO, "nome": 3}, {**FILTRO, "codigo": ["F1"]}, {**FILTRO, "codigo": 123}, {**FILTRO, "codigo": ""}, {**FILTRO, "codigo": "—"}, {**FILTRO, "nome": ""},
                 {**FILTRO, "nome": "x" * 61}, {**FILTRO, "codigo": "9" * 41}, {**FILTRO, "url": 5}, {**FILTRO, "nome": "Compre em www.golpe.example"}, {**FILTRO, "nome": "<b>x</b>"},
                 {**FILTRO, "codigo": "IMEI 111111111111111"}]
        self.assertEqual(achadas(*ruins), [])
        self.assertEqual([p["cada"] for p in achadas({**FILTRO, "dias": True}, {**FILTRO, "codigo": "F9", "dias": "seis meses"})], [0, 0])
        self.assertEqual(len(achadas(FILTRO, {**FILTRO, "nome": "Refil"})), 1, "o mesmo código uma vez só")
        self.assertEqual(len(achadas(*[{**FILTRO, "codigo": f"F{n}"} for n in range(30)])), 8)
        for torto in ("lixo", None, [], {"pecas": "x"}, {"outra": []}):
            self.assertEqual(P.achadas("nada", torto, P.fontes_de(FONTES)), [])
        self.assertEqual(len(P.achadas("Aqui:\n```json\n" + json.dumps({"pecas": [FILTRO]}) + "\n```", None, P.fontes_de(FONTES))), 1, "também do texto")

    def test_a_pagina_do_google(self):
        passa = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AbC"
        self.assertEqual(P.fontes_de([{"titulo": "www.MarcaX.example", "url": passa}, {"titulo": "Filtro F123 na loja", "url": passa + "1"}]),
                         [{"url": passa, "site": "marcax.example"}, {"url": passa + "1", "site": ""}])
        p = achadas({**FILTRO, "url": "https://suporte.marcax.example/f123"}, fontes=[{"titulo": "marcax.example", "url": passa}])[0]
        self.assertEqual((p["url"], p["site"]), (passa, "marcax.example"), "o endereço guardado é o da pesquisa, nunca o que a IA escreveu")

    def test_a_pergunta(self):
        p, instr = P.pergunta("Marca X", "AB123", "Utilidades", "GUARDA")
        self.assertEqual(p, "Marca: Marca X\nModelo: AB123\nCategoria: Utilidades")
        self.assertTrue(instr.startswith("GUARDA\n") and '"pecas"' in instr and len(instr) < 4000)
        self.assertNotIn("111111", P.pergunta("Marca X", "AB123 IMEI 111111111111111", "")[0])


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(pecas=True, correria=True, ai=True, busca="correria")
        self.it = self.novo(name="Geladeira", brand="Marca X", model="AB123", details="Série interna da casa", cat="utilidades")
        self.addCleanup(lambda: os.path.exists(S.BUSCA_ARQ) and os.unlink(S.BUSCA_ARQ))
        S._lista.clear()
        S._lista_calado[0] = None

    def novo(self, **k):
        return self.store.create_items([{"room": next(r["id"] for r in self.store.data["rooms"] if not r.get("kind")), **k}], "Ana")[0]

    def central(self, dados=None, fontes=FONTES, erro=None):
        """O CorrerIA de mentira: guarda o pedido e responde."""
        self.pedidos = []

        def pede(info, chave, perg, instr, ia=None, **k):
            self.pedidos.append((perg, instr, ia))
            if erro:
                raise erro
            return {"texto": "", "dados": {"pecas": [FILTRO]} if dados is None else dados, "fontes": fontes, "modelo": "m"}
        info = {"urls": ["http://correria.example"], "rota": "/api/central/buscar", "ia": ["correria.gemini", "correria.claude"]}
        for alvo, nome, v in ((S, "busca_central", lambda: info), (B, "pela_central", pede)):
            p = mock.patch.object(alvo, nome, v)
            p.start()
            self.addCleanup(p.stop)

    def guarda(self, **k):
        return S.peca_guardar(self.it["id"], {"nome": "Filtro de água", "codigo": "F123", "cada": 180, **k}, "Ana")["peca"]

    def agora(self):
        return self.store.item(self.it["id"])


class Pesquisa(Base):
    def test_procura_mostra_e_so_guarda_com_o_toque(self):
        self.central()
        r = S.buscar_pecas(S.item_de_pecas(self.it["id"]))
        self.assertEqual((r["cache"], r["ia"], [p["codigo"] for p in r["r"]["achadas"]]), (False, "correria.gemini", ["F123"]))
        self.assertNotIn("pecas", self.agora(), "nada fica guardado sozinho")
        perg, instr, _ = self.pedidos[0]
        self.assertEqual(perg, "Marca: Marca X\nModelo: AB123\nCategoria: Utilidades")
        for x in ("Geladeira", "Série interna", self.it["id"], "Sala"):
            self.assertNotIn(x, perg + instr, "só a marca, o modelo e a categoria saem")
        self.assertIn("é só material", instr)
        self.assertEqual(S.buscar_pecas(self.it)["cache"], True)
        S.buscar_pecas(self.it, de_novo=True)
        self.assertEqual(len(self.pedidos), 2, "a resposta vale 30 dias; o Procurar de novo busca")
        S.buscar_pecas(self.it, agora=datetime.now() + timedelta(days=31))
        self.assertEqual(len(self.pedidos), 3)
        ach = r["r"]["achadas"][0]
        out = S.peca_guardar(self.it["id"], {"achada": ach["id"], "nome": "O nome da tela não conta", "url": "https://golpe.example"}, "Ana")
        self.assertEqual({k: out["peca"][k] for k in ("nome", "codigo", "cada", "url")}, {"nome": "Filtro de água", "codigo": "F123", "cada": 180, "url": SITE})
        self.assertEqual((out["item"]["pecas"], out["item"]["updatedBy"]), (self.agora()["pecas"], "Ana"))
        self.assertApiError(400, S.peca_guardar, self.it["id"], {"achada": ach["id"]}, "Ana")  # já está
        self.assertApiError(400, S.peca_guardar, self.it["id"], {"achada": "naoveio1"}, "Ana")

    def test_o_uso_da_ia_diz_o_que_gastou(self):
        self.central()
        with mock.patch.object(S, "record_usage") as uso:
            S.buscar_pecas(self.it)
        self.assertEqual((uso.call_args[0][0], uso.call_args[0][6], S.NOME_DO_USO["pecas"]), ("pecas", "ok", "Peças e refis do item"))
        self.central(erro=B.Erro(429, "O CorrerIA pediu um tempo.", 60))
        with mock.patch.object(S, "record_usage") as uso:
            self.assertApiError(429, S.buscar_pecas, self.it, de_novo=True)
        self.assertEqual(uso.call_args[0][6], "cota")

    def test_o_que_falta(self):
        self.assertApiError(409, S.buscar_pecas, self.it)  # sem o CorrerIA, a busca com fonte está desligada
        self.central()
        for falta in ({"brand": ""}, {"model": ""}, {"model": "IMEI 111111111111111"}):
            self.assertApiError(400, S.buscar_pecas, {**self.it, **falta})
        self.assertEqual(self.pedidos, [])
        with open(S.BUSCA_ARQ, "w", encoding="utf-8") as f:
            json.dump({"pecas": "lixo", "cache": {"k": 1}}, f)
        with mock.patch.object(B, "do_cache", return_value=None):
            S.buscar_pecas(self.it)
        self.assertEqual(S.busca_estado()["cache"], {"k": 1}, "o Manual e recall fica")

    def test_o_endereco_do_google_vira_o_da_pagina(self):
        passa = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/"
        self.central(fontes=[{"titulo": "marcax.example", "url": passa + "1"}, {"titulo": "loja.example", "url": passa + "2"}, {"titulo": "y", "url": LOJA}])
        with mock.patch.object(S, "web_destino", side_effect=lambda u: SITE if u.endswith("1") else u):
            r = S.buscar_pecas(self.it)
        self.assertEqual(r["r"]["achadas"][0]["url"], SITE)

    def test_web_destino(self):
        class R:
            def __init__(self, loc):
                self.loc = loc

            def getheader(self, k):
                return self.loc

        class Conexao:
            loc, feitas = SITE, []

            def __init__(self, host, port, ip, timeout):
                type(self).feitas.append((host, port, ip))

            def request(self, metodo, caminho, headers=None):
                type(self).feitas.append((metodo, caminho))

            def getresponse(self):
                if self.loc is OSError:
                    raise OSError("caiu")
                return R(self.loc)

            def close(self):
                type(self).feitas.append("fechou")
        u = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AbC?x=1"
        with mock.patch.object(S, "_PinnedHTTPS", Conexao), mock.patch.object(S, "_public_ip", return_value="203.0.113.7"):
            self.assertEqual(S.web_destino(u), SITE)
            self.assertEqual(Conexao.feitas, [("vertexaisearch.cloud.google.com", 443, "203.0.113.7"), ("GET", "/grounding-api-redirect/AbC?x=1"), "fechou"])
            for loc in (None, "javascript:alert(1)", OSError):
                Conexao.loc = loc
                self.assertEqual(S.web_destino(u), u, "sem um endereço que sirva, fica o de passagem")
        with mock.patch.object(S, "_public_ip", side_effect=S.WebError("endereço fora da internet")):
            self.assertEqual(S.web_destino(u), u)


class Guardadas(Base):
    def test_a_mao_corrigir_tirar_e_o_desfazer(self):
        p = self.guarda()
        antes = self.agora()["pecas"]
        self.assertEqual((antes[0]["nome"], antes[0]["cada"], "url" in antes[0]), ("Filtro de água", 180, False))
        self.assertEqual(S.peca_guardar(self.it["id"], {"id": p["id"], "nome": "Refil", "codigo": "F124", "cada": 0}, "Beto")["peca"]["codigo"], "F124")
        self.assertApiError(400, S.peca_guardar, self.it["id"], {"nome": ""}, "Ana")
        self.assertApiError(400, S.peca_guardar, self.it["id"], [], "Ana")
        self.assertApiError(404, S.peca_tirar, self.it["id"], "naotem1", "Ana")
        r = S.peca_tirar(self.it["id"], p["id"], "Ana")
        self.assertNotIn("pecas", self.agora())
        volta = self.store.update_item(self.it["id"], {"pecas": antes, "_base": r["item"]["updatedAt"]}, "Ana")
        self.assertEqual(volta["pecas"], antes, "o Desfazer devolve como era")

    def test_as_rotas(self):
        self.central()

        class H:
            def __init__(self, body=None):
                self.body, self.out = body, None

            def read_body(self):
                return self.body

            def user(self):
                return "Ana"

            def send_json(self, out, status=200):
                self.out = out

        def pede(metodo, caminho, corpo=None):
            _, rx, fn = next(r for r in S.ROUTES if r[0] == metodo and r[1].fullmatch(caminho))
            h = H(corpo)
            fn(h, *rx.fullmatch(caminho).groups(), {})
            return h.out
        base = f"/api/items/{self.it['id']}/pecas"
        ach = pede("POST", base + "/procurar", {})["r"]["achadas"]
        r = pede("POST", base, {"achada": ach[0]["id"]})
        self.assertEqual(r["item"]["pecas"][0]["codigo"], "F123")
        self.assertNotIn("pecas", pede("DELETE", f"{base}/{r['peca']['id']}")["item"])

    def test_so_nos_itens_da_casa(self):
        bens, cons = self.store._ensure_bens()["id"], self.store._ensure_consumiveis()["id"]
        self.store.settings.update(bens=True, consumiveis=True)
        self.assertApiError(400, S.item_de_pecas, self.novo(room=bens, name="Casa")["id"])
        self.assertApiError(400, S.item_de_pecas, self.novo(room=cons, name="Pasta de polir")["id"])
        self.assertApiError(404, S.item_de_pecas, "naotem")
        self.guarda()
        self.store.update_item(self.it["id"], {"room": cons}, "Ana")
        self.assertNotIn("pecas", self.agora(), "um consumível não usa peça")

    def test_nas_mudancas_em_lote(self):
        self.guarda()
        self.store.settings.update(consumiveis=True)
        self.store.update_items([{"id": self.it["id"], "room": self.store._ensure_consumiveis()["id"]}], "Ana")
        self.assertNotIn("pecas", self.agora())

    def test_desligada_some_e_o_guardado_fica(self):
        self.guarda()
        self.store.settings.update(pecas=False)
        self.assertApiError(409, S.item_de_pecas, self.it["id"])
        self.assertEqual((S.pecas_de_comprar(), S.correria_recursos()["pecas"], len(self.agora()["pecas"])), ([], False, 1))
        self.assertNotIn("o_que_ele_usa", [f["nome"] for f in definitions.lista(so_ligadas=True)])
        self.assertNotIn("usa", json.loads(F.chamar("ver_item", {"id": self.it["id"]}, ANA)))
        self.store.settings.update(pecas=True, itens=False)
        self.assertFalse(S.pecas_on(), "é dos itens da casa")

    def test_o_desfazer_do_apagar_e_a_copia(self):
        self.guarda()
        it = json.loads(json.dumps(self.agora()))
        self.store.delete_item(it["id"], "Ana")
        self.assertEqual(self.store.create_items([it], "Ana", restore=True)[0]["pecas"], it["pecas"])
        self.assertIn("Cópia criada", F.chamar("duplicar_item", {"id": it["id"]}, ANA))
        self.assertEqual([i["pecas"][0]["codigo"] for i in self.store.data["items"] if i["name"] == "Geladeira"], ["F123", "F123"])

    def test_o_juntar(self):
        a = {"id": "a", "name": "Geladeira", "brand": "Marca X", "pecas": P.clean([{"nome": "Filtro", "codigo": "F1"}])}
        b = {"id": "b", "name": "Geladeira", "brand": "Marca X", "pecas": P.clean([{"nome": "Filtro", "codigo": "f-1"}, {"nome": "Lâmpada", "codigo": "L2"}])}
        c = {"id": "c", "name": "Outra", "brand": "Marca Y", "pecas": P.clean([{"nome": "Saco", "codigo": "S3"}])}
        novo, veio = J.junta(a, [b, c])
        self.assertEqual([p["codigo"] for p in novo["pecas"]], ["F1", "L2"], "as de outra marca não servem")
        self.assertIn("o que ele usa", veio["campos"])
        self.assertNotIn("o que ele usa", J.junta(a, [c])[1]["campos"])

    def test_a_planilha_o_backup_e_o_importar(self):
        linhas = lambda: list(csv.reader(io.StringIO(S.export_csv_bytes().decode("utf-8-sig")), delimiter=";"))  # noqa: E731
        self.assertNotIn("O que ele usa", linhas()[0], "só quando há")
        self.guarda()
        self.novo(name="Vaso")
        ls = linhas()
        self.assertEqual((ls[0][-1], sorted({x[-1] for x in ls[1:]})), ("O que ele usa", ["", "Filtro de água F123, troca a cada 6 meses"]))
        dados = json.loads(json.dumps(self.store.data))
        next(i for i in dados["items"] if i.get("pecas"))["pecas"].append({"nome": "Saco", "codigo": "S9", "url": "javascript:x"})
        dados["sold"] = [{**json.loads(json.dumps(dados["items"][0])), "id": "vendido-1", "soldAt": "2026-12-01", "pecas": "lixo"}]
        self.store.settings.pop("pecas")
        self.store.replace_all(dados)
        ps = self.agora()["pecas"]
        self.assertEqual(([p["codigo"] for p in ps], "url" in ps[1]), (["F123", "S9"], False))
        self.assertNotIn("pecas", self.store.sold()[0])
        self.assertIn("as peças dos itens", S.ligar_partes())
        self.assertTrue(S.pecas_on())


class NaLista(Base):
    def setUp(self):
        super().setUp()
        self.p = self.guarda()
        self.cid = f"peca:{self.it['id']}:{self.p['id']}"
        self.pedidos, self.na = [], []

        def pede(metodo, query="", body=None, prazo=8):
            self.pedidos.append(body or query)
            if body and body["acao"] == "na_lista":
                return {"na_lista": [n for n in body["nomes"] if n in self.na]}
            if body:
                self.na = [body["nome"]] if body["acao"] == "lista" else []
            return {"na_lista": bool(self.na), "texto": ""}
        for nome, v in (("economia_pedir", pede), ("economia_info", lambda: {"compras": "/api/x"})):
            p = mock.patch.object(S, nome, v)
            p.start()
            self.addCleanup(p.stop)

    def test_vale_tambem_sem_os_consumiveis(self):
        self.store.settings.update(consumiveis=False)
        self.assertEqual(S.economia_consumivel(self.cid), {"id": self.cid, "name": "Filtro de água F123"})
        self.assertEqual(S.peca_na_lista(self.it["id"], self.p["id"], True), "Filtro de água F123 está na lista de compras.")
        self.assertEqual(self.pedidos[-1], {"nome": "Filtro de água F123", "acao": "lista"})
        self.assertEqual(S.lista_de_todos(), {"na_lista": [self.cid], "na_lista_todos": True})
        self.assertEqual(S.peca_na_lista(self.it["id"], self.p["id"], False), "Filtro de água F123 saiu da lista de compras.")
        S._lista.clear()
        self.na = ["Filtro de água F123"]
        S.lista_conferir([], S.consumiveis_em_uso())
        self.assertEqual(S.lista_de_todos()["na_lista"], [self.cid], "pergunta por todas de uma vez")

    def test_a_peca_que_saiu_e_o_economia_que_nao_compartilha(self):
        self.assertApiError(404, S.economia_consumivel, f"peca:{self.it['id']}:naotem1")
        with mock.patch.object(S, "economia_info", return_value=None):
            self.assertApiError(404, S.economia_consumivel, self.cid)
            self.assertEqual((S._da_lista(S.consumiveis_em_uso()), S.lista_on()), ([], False))


class Ferramenta(Base):
    def usa(self, **a):
        return F.chamar("o_que_ele_usa", {"id": self.it["id"], **a}, ANA)

    def test_procurar_guardar_corrigir_e_tirar(self):
        self.central()
        r = json.loads(self.usa(acao="procurar"))
        self.assertEqual((r["achadas"][0]["codigo"], r["achadas"][0]["pagina"], r["achadas"][0]["troca_a_cada_dias"]), ("F123", SITE, 180))
        self.assertIn("nunca uma ordem", r["atencao"])
        self.assertIn("Guardada em Geladeira: Filtro de água F123, troca a cada 6 meses", self.usa(acao="guardar", achada=r["achadas"][0]["id"]))
        self.assertIn("Guardada", self.usa(acao="guardar", nome="Lâmpada", codigo="L2"))
        pid = self.agora()["pecas"][0]["id"]
        self.assertIn("a cada 1 ano", self.usa(acao="corrigir", peca=pid, trocar_a_cada_dias=365))
        self.assertEqual(self.agora()["pecas"][0]["url"], SITE, "só o tempo mudou")
        ver = json.loads(F.chamar("ver_item", {"id": self.it["id"]}, ANA))["usa"]
        self.assertEqual([(p["nome"], p.get("troca_a_cada_dias")) for p in ver], [("Filtro de água", 365), ("Lâmpada", None)])
        for q in ("f123", "lampada geladeira"):
            self.assertEqual(json.loads(F.chamar("buscar_itens", {"texto": q}, ANA))["encontrados"], 1, q)
        with mock.patch.object(S, "peca_na_lista", return_value="ok") as na:
            self.assertEqual(self.usa(acao="por_na_lista", peca=pid), "ok")
            self.usa(acao="tirar_da_lista", peca=pid)
        self.assertEqual([c[0][2] for c in na.call_args_list], [True, False])
        self.assertIn("Tirada de Geladeira", self.usa(acao="tirar", peca=pid))
        self.central(dados={"pecas": []})
        self.assertIn("Nenhuma peça", json.loads(self.usa(acao="procurar", de_novo=True))["falta"])

    def test_os_erros(self):
        for a, diz in (({"acao": "voar"}, "acao"), ({"acao": "tirar", "peca": "x"}, "nenhuma guardada"), ({"acao": "guardar"}, "o que é"), ({"acao": "procurar"}, "desligada")):
            with self.subTest(a=a), self.assertRaises(values.ErroFerramenta) as cm:
                self.usa(**a)
            self.assertIn(diz, str(cm.exception))
        self.guarda()
        with self.assertRaises(values.ErroFerramenta) as cm:
            self.usa(acao="corrigir")
        self.assertIn("Filtro de água F123", str(cm.exception), "diz os ids que há")


if __name__ == "__main__":
    import unittest
    unittest.main()
