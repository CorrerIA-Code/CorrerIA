"""O que a casa guarda não some sozinho: os Comprados, o histórico de preços, o preço pago e as listas prontas, numa casa de muitos anos."""
import json
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

from support import Scenario, category, read_screen


class NothingLeaves(Scenario):
    def test_os_comprados_nao_tem_limite(self):
        S = self.S
        gift = {"produto": "Presente do ano passado", "compras": ["2025-12-20"], "saiu": "2025-12-20"}
        cfg = {"historico": [gift] + [{"produto": f"Produto {i}", "compras": ["2026-10-01", "2026-11-01"], "saiu": "2026-11-01"} for i in range(2000)]}
        for i in range(50):
            S.goes_to_history(cfg, {"produto": f"Novo {i}", "compras": ["2026-12-01"]}, "2026-12-02")
        self.assertEqual(len(cfg["historico"]), 2051)
        self.assertIn(gift, cfg["historico"], "comprado uma vez só, e continua lá")

    def test_a_tela_grava_uma_casa_de_muitos_anos(self):
        """A configuração vai inteira a cada mudança: com 9 mil comprados passa dos 2 MB de um pedido comum."""
        S = self.S
        cfg = self.config(lista=[{"produto": "Arroz"}], listas=[{"id": f"l{i}", "nome": f"Lista {i}"} for i in range(60)],
                          historico=[{"produto": f"Produto comprado número {i}", "compras": [f"2025-{m:02d}-10" for m in range(1, 13)], "saiu": "2025-12-10"} for i in range(9000)])
        body = json.dumps(dict(S.load_config(), lista=[{"produto": "Arroz"}, {"produto": "Feijão"}])).encode()
        self.assertGreater(len(body), 2 * 1024 * 1024)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Panel)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/api/config", data=body, method="PUT", headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                self.assertEqual(r.status, 200)
        finally:
            srv.shutdown()
            srv.server_close()
        after = S.load_config()
        self.assertEqual((len(after["lista"]), len(after["historico"]), len(after["listas"])), (2, 9000, len(cfg["listas"])))

    def test_o_historico_de_precos_guarda_todos_os_produtos(self):
        S = self.S
        old = {f"produto {i}": {"nome": f"Produto {i}", "dias": {f"2025-{m:02d}-{d:02d}": [10 + d / 10, "Mercado Sol"] for m in range(1, 13) for d in (1, 8, 15, 22)}} for i in range(3000)}
        S.write_json(S.DAY_PRICES, old)
        self.config(lista=[{"produto": f"Item {i}"} for i in range(163)])
        S.write_json(S.OFFERS, {"versao": 2, "gerado_em": S.dates.now(), "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 1.0)])],
                                "lista": [{"produto": f"Item {i}", "precos": {"merc-sol": 9.9}} for i in range(163)]})
        t = time.time()
        S.note_prices()
        took = time.time() - t
        kept = S.read_json(S.DAY_PRICES, {})
        self.assertEqual((len(kept), len(kept["produto 0"]["dias"])), (3163, 48))
        self.assertLess(took, 20, "anotar os preços do dia numa casa de anos")


class FromOutside(Scenario):
    """O que vem de outro módulo, da IA ou da loja entra inteiro."""

    def test_a_nota_e_a_compra_com_centenas_de_itens(self):
        S = self.S
        names = [f"{a}{b}lume{c}{a}o" for a in "bcdfglmnprst" for b in "aeiou" for c in "bcdfglm"][:350]
        self.config(lista=[{"produto": n} for n in names])
        S.write_json(S.OFFERS, {"versao": 2, "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 1.0)])], "lista": []})
        today = S.today_br()
        self.assertEqual(len(S.invoice_view({"data": today, "itens": [{"nome": n} for n in names]})["certos"]), 350)
        self.assertEqual(len(S.purchases_many("saber_varios", names, "MemorIA")["itens"]), 350)
        S.store_paid({"data": today, "loja": "Mercado Sol", "total": 3500, "itens": [{"produto": n, "preco": 10} for n in names]})
        self.assertEqual(sum(1 for n in names if S.read_json(S.PAID_ALL, {}).get(S.norm(n))), 350)

    def test_o_gasto_de_anos_atras_continua(self):
        S = self.S
        S.write_json(S.EXPENSES, {"versao": 1, "dias": {f"{y}-03-10": [{"loja": "Mercado Sol", "total": 100.0, "fonte": "compra"}] for y in range(2016, 2026)}})
        S.expense_record(S.today_br(), "Mercado Sol", 50, "compra")
        self.assertEqual(len(S.read_json(S.EXPENSES)["dias"]), 11)

    def test_o_carrinho_leva_todos_os_itens(self):
        S, asked = self.S, []
        with mock.patch.object(S, "store_cart", lambda rid: "loja"), mock.patch.object(S, "vtex_seller", lambda k, cep: "1"), mock.patch.object(S, "vtex_sku", lambda k, link: asked.append(link)):
            self.config(cep="01001-000")
            with self.assertRaisesRegex(S.SearchError, "Nenhum item desta parada"):
                S.simulate_cart(S.load_config(), "loja", [{"produto": f"Item {i}"} for i in range(90)])
        self.assertEqual(len(asked), 90)

    def test_as_listas_do_sensor_vao_inteiras(self):
        S = self.S
        cfg = self.config(lista=[], reposicao=[{"id": f"r{i:05d}", "nome": f"Item Lume {i}", "cada": 1, "unidade": "dia", "desde": "2020-01-01"} for i in range(260)], repor={})
        at = S.list_states(cfg)[S.SENSOR_RESTOCK]["attributes"]
        self.assertEqual(len(at["itens"]) + at.get("mais", 0), 260)
        self.assertGreater(len(at["itens"]), 200)

    def test_a_ia_e_as_palavras_sem_maximo(self):
        S = self.S
        cfg = self.config(perfil={"nunca_produtos": [f"palavra{i}" for i in range(150)]})
        self.assertIn("aparece mais", S._tool_never({"palavra": "energético"}, cfg, {})[0])
        self.assertEqual(len(cfg["perfil"]["nunca_produtos"]), 151)
        club = S.clean_club({"clube": "Clube Lume", "beneficios": [{"titulo": f"Benefício {i}"} for i in range(20)]})
        self.assertEqual(len(club["beneficios"]), 20)

    def test_o_aviso_do_que_baixou_segue_a_porcentagem_da_casa(self):
        S = self.S
        self.assertEqual([S.drop_pct({"opcoes": o}) for o in ({}, {"baixou_pct": 20}, {"baixou_pct": 0}, {"baixou_pct": 91}, {"baixou_pct": "10"}, {"baixou_pct": True})], [5, 20, 5, 5, 5, 5])
        days = {f"2026-11-{d:02d}": [10.0, "Mercado Sol"] for d in range(1, 11)}
        S.write_json(S.DAY_PRICES, {S.norm(n): {"nome": n, "dias": days} for n in ("Café Lume", "Leite Lume")})
        S.write_json(S.OFFERS, {"versao": 2, "gerado_em": S.dates.now(), "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 1.0)])],
                                "lista": [{"produto": "Café Lume", "precos": {"merc-sol": 7.0}}, {"produto": "Leite Lume", "precos": {"merc-sol": 9.2}}]})
        low = lambda **o: [x["produto"] for x in S.below_average(self.config(lista=[{"produto": "Café Lume"}, {"produto": "Leite Lume"}], opcoes=o))[0]]  # noqa: E731
        self.assertEqual((low(), low(baixou_pct=20)), (["Café Lume", "Leite Lume"], ["Café Lume"]))
        cfg = self.config(lista=[])
        self.assertIn("avisar quando baixar 15%", S._tool_change_options({"avisar_quando_baixar_pct": 15}, cfg, {})[0])
        self.assertEqual(S.drop_pct(cfg), 15)


class ReadyLists(Scenario):
    def test_a_tela_nao_corta_o_que_a_casa_tem(self):
        page = read_screen()
        for cut in ("state.listas.length < 20", "state.listas.length >= 20", ".slice(-300)", "lst.slice(0, 40)", "historico.length > 300"):
            self.assertNotIn(cut, page)
