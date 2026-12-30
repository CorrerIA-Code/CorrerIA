"""O que a casa guarda não some sozinho: os Comprados, o histórico de preços, o preço pago e as listas prontas, numa casa de muitos anos."""
import json
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer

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


class ReadyLists(Scenario):
    def test_a_tela_nao_corta_o_que_a_casa_tem(self):
        page = read_screen()
        for cut in ("state.listas.length < 20", "state.listas.length >= 20", ".slice(-300)", "lst.slice(0, 40)", "historico.length > 300"):
            self.assertNotIn(cut, page)
