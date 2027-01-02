"""Mais › Gráficos › Ordem dos cartões e, 1.151.0, a do Relatório (guardada à parte; o PDF sai nela). As contas do graficos.py (o padrão, a ordem
guardada, os escondidos, um cartão novo no fim e ligado, os desconhecidos e os repetidos fora), a rota api/graficos/ordem e o Começar do zero, que
guarda a ordem."""
import json
import re
import sys
import threading
import unittest
import urllib.error
import urllib.request
import zlib
import unittest.mock as mock

from support import APP, Scenario

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import charts_economia as G  # noqa: E402
from test_charts import read_pdf  # noqa: E402
from shared.card_order import chart_cards  # noqa: E402
from shared.card_order import charts_order  # noqa: E402
from shared.card_order import order_to_store  # noqa: E402

ALWAYS = ["pago_acima", "economia", "gasto", "inflacao", "reposicao", "combustivel"]
# Três itens com preço em dois meses, o mínimo para o cartão da inflação da casa
PRICES = {k: {"nome": k, "dias": {"2026-11-05": [10.0, "Mercado Sol"], "2026-12-05": [11.0, "Mercado Sol"]}} for k in ("cafe", "arroz", "leite")}


class Accounts(unittest.TestCase):
    def test_o_padrao_e_a_ordem_de_hoje_com_todos(self):
        self.assertEqual(list(G.CARD_GRAPHS), ALWAYS, "a ordem de sempre é a do blocos")
        self.assertEqual([b["id"] for b in G.blocks(G.data({}, PRICES, {}, [], {}, "2026-12-14", comb={}))], ALWAYS, "a mesma da tela")
        for empty in (None, {}, {"graficos_ordem": [], "graficos_ocultos": []}, "x", {"graficos_ordem": "gasto", "graficos_ocultos": 3}):
            self.assertEqual(G.cards_to_show(empty), ALWAYS, empty)
            self.assertEqual(charts_order((empty or {}).get("graficos_ordem") if isinstance(empty, dict) else empty, G.CARD_GRAPHS), ALWAYS)

    def test_a_ordem_salva(self):
        self.assertEqual(charts_order(["gasto", "reposicao"], G.CARD_GRAPHS), ["gasto", "reposicao", "pago_acima", "economia", "inflacao", "combustivel"],
                         "a guardada primeiro; os que ela não tem, na ordem de sempre")
        self.assertEqual(G.cards_to_show({"graficos_ordem": ["combustivel", "economia", "pago_acima", "gasto", "reposicao"]}),
                         ["combustivel", "economia", "pago_acima", "gasto", "reposicao", "inflacao"], "a casa com a ordem guardada antes da 1.164.0: o novo entra no fim, ligado")

    def test_os_escondidos(self):
        cfg = {"graficos_ordem": ["gasto", "pago_acima"], "graficos_ocultos": ["pago_acima", "combustivel"]}
        self.assertEqual(G.cards_to_show(cfg), ["gasto", "economia", "inflacao", "reposicao"], "sem os escondidos, na ordem da casa")
        self.assertEqual(charts_order(cfg["graficos_ordem"], G.CARD_GRAPHS), ["gasto", "pago_acima", "economia", "inflacao", "reposicao", "combustivel"],
                         "o escondido continua com o lugar dele na ordem")
        self.assertEqual(G.cards_to_show({"graficos_ocultos": ALWAYS}), [], "todos escondidos")

    def test_um_cartao_novo_entra_no_fim_ligado(self):
        all_items = G.CARD_GRAPHS + ("novo",)
        cfg = {"graficos_ordem": ["gasto", "economia", "pago_acima", "inflacao", "reposicao", "combustivel"], "graficos_ocultos": ["economia"]}
        self.assertEqual(G.cards_to_show(cfg, all_items=all_items), ["gasto", "pago_acima", "inflacao", "reposicao", "combustivel", "novo"])
        self.assertEqual(charts_order([], all_items), ALWAYS + ["novo"], "a ordem de sempre (vazia) o põe no lugar dele")
        self.assertEqual(order_to_store(ALWAYS, all_items), [], "a ordem de sempre fica vazia")

    def test_os_desconhecidos_e_os_repetidos_saem(self):
        self.assertEqual(chart_cards(["gasto", "velho", 3, None, "gasto", {"id": "economia"}, "economia"], G.CARD_GRAPHS), ["gasto", "economia"])
        self.assertEqual(chart_cards("gasto", G.CARD_GRAPHS), [])
        cfg = {"graficos_ordem": ["velho", "reposicao", "reposicao"], "graficos_ocultos": ["velho", "gasto", "gasto"]}
        self.assertEqual(G.cards_to_show(cfg), ["reposicao", "pago_acima", "economia", "inflacao", "combustivel"])

    def test_o_que_vai_para_o_config(self):
        self.assertEqual(order_to_store(ALWAYS, G.CARD_GRAPHS), [], "a ordem de sempre fica vazia")
        self.assertEqual(order_to_store(["pago_acima", "economia"], G.CARD_GRAPHS), [], "o começo da ordem de sempre também")
        self.assertEqual(order_to_store(["economia", "x", "pago_acima"], G.CARD_GRAPHS), ["economia", "pago_acima"])
        self.assertEqual(order_to_store(None, G.CARD_GRAPHS), [])

    def test_o_relatorio_tem_a_ordem_dele(self):
        """Os números, os gráficos e os itens; a dos Gráficos não muda o Relatório, e a dele não muda os Gráficos."""
        rel = ["compras", "numeros"] + ALWAYS + ["itens"]
        self.assertEqual(list(G.REL_CARDS), rel)
        self.assertEqual(G.cards_to_show({}, "relatorio"), rel)
        cfg = {"graficos_ordem": ["gasto"], "graficos_ocultos": ["economia"], "relatorio_ordem": ["itens", "gasto", "numeros"], "relatorio_ocultos": ["gasto"]}
        self.assertEqual(G.cards_to_show(cfg, "relatorio"), ["itens", "numeros", "compras", "pago_acima", "economia", "inflacao", "reposicao", "combustivel"])
        self.assertEqual(G.cards_to_show(cfg), ["gasto", "pago_acima", "inflacao", "reposicao", "combustivel"])
        self.assertEqual(order_to_store(rel, G.REL_CARDS), [])
        self.assertEqual(chart_cards(["numeros", "itens", "gasto"], G.CARD_GRAPHS), ["gasto"], "os números e os itens são só do Relatório")

    def test_o_pdf_sai_na_ordem_e_sem_os_escondidos(self):
        d = G.data({}, PRICES, {}, [], {}, "2026-12-14", comb={}, trips=[{"dia": "2026-12-10", "loja": "Mercado Solaris", "total": 21.9, "itens": ["Café Serra Azul"]}])
        d["lista"] = [{"produto": "Café Serra Azul", "loja": "Mercado Solaris", "preco": 21.9}]
        names = {"Compras dos últimos 12 meses": "compras", "Pago a mais": "numeros", "Pago acima do menor preço": "pago_acima", "Economia de verdade": "economia", "Gasto por mês e por loja": "gasto", "A inflação da sua casa": "inflacao",
                 "Reposição: real × planejada": "reposicao", "Combustível": "combustivel", "Itens": "itens"}

        def has_left(**k):
            texts = [t for p in read_pdf(G.generate_pdf(d, items=True, **k)) for t in p]
            return [names[t] for t in texts if t in names], texts
        self.assertEqual(has_left()[0], list(G.REL_CARDS), "sem dizer, a de sempre")
        order = ["itens", "combustivel", "numeros", "gasto"]
        self.assertEqual(has_left(card_list=order)[0], order)
        self.assertEqual(G.generate_pdf(d, card_list=["itens", "gasto"]), G.generate_pdf(d, card_list=["gasto"]), "os itens, só com o Mostrar itens")
        nothing_val = has_left(card_list=[])
        self.assertEqual((nothing_val[0], "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões." in nothing_val[1]), ([], True), "a frase da tela")
        self.assertFalse([x for x in has_left(card_list=["numeros"])[1] if x.startswith("Todos os cartões")])
        sentence, blocks = "O gráfico aparece com 2 compras com o preço pago e o preço de mais de uma loja no dia.", G.blocks
        self.assertIn(sentence, " ".join(nothing_cuts := has_left()[1]), "a frase do gráfico sem dados inteira")
        self.assertFalse([x for x in nothing_cuts if x.endswith("…")])
        twofold = sentence + " " + sentence
        with mock.patch.object(G, "blocks", lambda *a, **k: [dict(b, vazio=twofold) for b in blocks(*a, **k)]):
            rows = has_left(card_list=["economia"])[1]
        self.assertEqual((twofold in " ".join(rows), twofold in rows), (True, False), "a comprida, em mais de uma linha")

        # o primeiro cartão começa 14 embaixo do cartão do alto (que vai de 32 a 120): os números, no quadro deles; um com título, no
        # quadro do ícone, 13 acima da letra
        def height(text, card_list):
            m = re.search(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", p := G.generate_pdf(d, items=True, card_list=card_list))
            ops = zlib.decompress(p[m.end():m.end() + int(m.group(1))])
            return 841.89 - float(re.search(rb" ([\d.]+) Td \(" + re.escape(text.encode("cp1252")) + rb"\) Tj", ops).group(1))
        self.assertAlmostEqual(height("Pago a mais", ["numeros", "gasto"]), 120 + 14 + 20, delta=0.5)
        for name, card_list in (("Itens", ["itens", "numeros"]), ("Economia de verdade", ["economia", "itens"])):
            self.assertAlmostEqual(height(name, card_list), 120 + 14 + 13, delta=0.5, msg=name)
        # os números depois de uma lista comprida: inteiros na folha seguinte, nunca por cima do pé
        d["lista"] *= 38
        sheets = read_pdf(G.generate_pdf(d, items=True, card_list=["itens", "numeros"]))
        self.assertEqual([("Itens" in p, "Pago a mais" in p) for p in sheets], [(True, False), (False, True)])


class Route(Scenario):
    def setUp(self):
        super().setUp()
        S = self.S
        self.srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Panel)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.config(lista=[{"produto": "Café Serra Azul"}])

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def asks(self, method, full_path, body=None, hdr=None):
        data = json.dumps(body).encode() if body is not None else None
        h = dict({"Content-Type": "application/json"} if data is not None else {}, **(hdr or {}))
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{full_path}", data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    def test_grava_so_as_duas_listas_limpas(self):
        S = self.S
        rev = S.load_config()["rev"]
        st, j = self.asks("POST", "/api/graficos/ordem", {"graficos_ordem": ["gasto", "velho", "gasto", "pago_acima"], "lista": []})
        self.assertEqual((st, j), (200, {"ok": True, "rev": rev + 1, "graficos_ordem": ["gasto", "pago_acima"]}))
        cfg = S.load_config()
        self.assertEqual((cfg["graficos_ordem"], cfg["lista"], "graficos_ocultos" in cfg), (["gasto", "pago_acima"], [{"produto": "Café Serra Azul"}], False),
                         "só a ordem muda; a lista que veio no pedido não")
        st, j = self.asks("POST", "/api/graficos/ordem", {"graficos_ocultos": ["combustivel", "x", "combustivel"]})
        self.assertEqual((st, j["graficos_ocultos"], S.load_config()["graficos_ordem"]), (200, ["combustivel"], ["gasto", "pago_acima"]),
                         "o escondido não mexe na ordem")
        self.assertEqual(G.cards_to_show(S.load_config()), ["gasto", "pago_acima", "economia", "inflacao", "reposicao"])
        # Voltar à ordem de sempre: só a ordem (o escondido continua escondido)
        st, j = self.asks("POST", "/api/graficos/ordem", {"graficos_ordem": []})
        self.assertEqual((st, S.load_config()["graficos_ordem"], S.load_config()["graficos_ocultos"]), (200, [], ["combustivel"]))
        self.asks("POST", "/api/graficos/ordem", {"graficos_ordem": ALWAYS})
        self.assertEqual(S.load_config()["graficos_ordem"], [], "a ordem de sempre fica vazia")

    def test_a_do_relatorio_pela_mesma_rota(self):
        S = self.S
        st, j = self.asks("POST", "/api/graficos/ordem", {"relatorio_ordem": ["itens", "x", "numeros"], "relatorio_ocultos": ["gasto"]})
        self.assertEqual((st, j["relatorio_ordem"], j["relatorio_ocultos"], "graficos_ordem" in j), (200, ["itens", "numeros"], ["gasto"], False))
        cfg = S.load_config()
        self.assertEqual((cfg["relatorio_ordem"], cfg["relatorio_ocultos"], "graficos_ordem" in cfg), (["itens", "numeros"], ["gasto"], False))
        # o Baixar PDF: na ordem da casa e sem os escondidos
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/relatorio.pdf?itens=0", timeout=30) as r:
            texts = [t for p in read_pdf(r.read()) for t in p]
        self.assertNotIn("Gasto por mês e por loja", texts)
        self.assertLess(texts.index("Pago a mais"), texts.index("Economia de verdade"))
        self.asks("POST", "/api/graficos/ordem", {"relatorio_ordem": ["economia", "numeros"]})
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/relatorio.pdf?itens=0", timeout=30) as r:
            texts = [t for p in read_pdf(r.read()) for t in p]
        self.assertLess(texts.index("Economia de verdade"), texts.index("Pago a mais"))

    def test_pedido_invalido(self):
        S = self.S
        rev = S.load_config()["rev"]
        for body in ({}, {"outra": 1}, {"graficos_ordem": "gasto"}, {"graficos_ocultos": {"a": 1}}, {"graficos_ordem": ["gasto"] * 51},
                      {"graficos_ordem": [], "graficos_ocultos": None}, {"relatorio_ordem": "gasto"}, {"relatorio_ocultos": ["gasto"] * 51}):
            st, j = self.asks("POST", "/api/graficos/ordem", body)
            self.assertEqual((st, j), (400, {"erro": "Pedido inválido."}), body)
        self.assertEqual(S.load_config()["rev"], rev, "nada gravado")

    def test_a_pagina_com_a_revisao_de_antes_junta(self):
        """Outro aparelho mudou a ordem: o Salvar da página com a revisão de antes junta (o diário), sem conflito."""
        S = self.S
        cfg = S.load_config()
        self.asks("POST", "/api/graficos/ordem", {"graficos_ordem": ["reposicao"], "graficos_ocultos": ["gasto"]}, hdr={"X-Pagina": "celular-beto"})
        pc = dict(cfg, lista=[{"produto": "Café Serra Azul"}, {"produto": "Arroz Doce Lar"}])
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/config", data=json.dumps(pc).encode(), method="PUT",
                                     headers={"Content-Type": "application/json", "X-Pagina": "pc-ana"})
        with self.assertRaises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(req, timeout=20)
        self.assertEqual(refused.exception.code, 409, "a página recebe a ordem nova e junta com a lista dela")
        new_item = json.loads(refused.exception.read())["config"]
        self.assertEqual((new_item["graficos_ordem"], new_item["graficos_ocultos"]), (["reposicao"], ["gasto"]))
        # a mesma página que gravou a ordem não dá conflito no Salvar seguinte
        self.asks("POST", "/api/graficos/ordem", {"graficos_ordem": ["economia"]}, hdr={"X-Pagina": "pc-ana"})
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/config", data=json.dumps(dict(new_item, graficos_ordem=["economia"])).encode(), method="PUT",
                                     headers={"Content-Type": "application/json", "X-Pagina": "pc-ana"})
        with urllib.request.urlopen(req, timeout=20) as r:
            self.assertEqual(r.status, 200)
        self.assertEqual(S.load_config()["graficos_ordem"], ["economia"])

    def test_o_comecar_do_zero_guarda_a_ordem(self):
        S = self.S
        self.asks("POST", "/api/graficos/ordem", {"graficos_ordem": ["gasto"], "graficos_ocultos": ["economia"], "relatorio_ordem": ["itens"], "relatorio_ocultos": ["gasto"]})
        st, _j = self.asks("POST", "/api/zerar", {})
        self.assertEqual(st, 200)
        cfg = S.load_config()
        self.assertEqual((cfg["graficos_ordem"], cfg["graficos_ocultos"], cfg.get("lista")), (["gasto"], ["economia"], None))
        self.assertEqual((cfg["relatorio_ordem"], cfg["relatorio_ocultos"]), (["itens"], ["gasto"]))


if __name__ == "__main__":
    unittest.main()
