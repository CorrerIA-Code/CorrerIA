"""GerencIA: enquanto confere, as promoções, as oportunidades e as dicas dizem a da vez e quantas faltam ({atual, feitos, total}); acabou, o
progresso some. Casa inventada."""
import os
import unittest

from tests.base import home_already_using, import_server, temp_folder
from tests.test_notices import Replacing

S = import_server()
from services import promotion_search as P  # noqa: E402


class TestPromotions(unittest.TestCase):
    def setUp(self):
        home_already_using(S.DATA_DIR)
        file = os.path.join(temp_folder(), "promocoes.json")
        self.seen_items = []

        def le(s, d, stale=None):
            self.seen_items.append(dict(S._promos_prog))
            self.state = S.promos_state(S.load(), fire=False)
            return {"em": S.now_iso(), "status": "ok", "planos": [], "promocoes": []}

        def partners(inside, d, read_items, stale=None):
            self.seen_items.append(dict(S._promos_prog))
            return {"em": S.now_iso(), "status": "ok", "promocoes": []}
        Replacing(self, PROMOS_FILE=file, read_promo_page=le, partner_promo=partners,
               device_promos=lambda d: ({"tv_lg": ["TV da sala"]}, True))

    def test_a_da_vez_e_quantas_faltam(self):
        inside = P.service_list({"tv_lg": ["TV da sala"]})[0]
        S._promos_checking.set()
        S._check_promos(force=True)
        n = len(inside) + 1
        self.assertEqual(self.seen_items, [{"atual": s["nome"], "feitos": i, "total": n} for i, s in enumerate(inside)]
                         + [{"atual": "Promoções de parceiros", "feitos": n - 1, "total": n}])
        self.assertEqual(self.state["progresso"]["total"], n, "a tela vê o progresso enquanto confere")
        self.assertEqual(S._promos_prog, {}, "acabou: o progresso some")
        self.assertNotIn("progresso", S.promos_state(S.load(), fire=False))


class TestOpportunities(unittest.TestCase):
    def setUp(self):
        home_already_using(S.DATA_DIR)
        file = os.path.join(temp_folder(), "oportunidades.json")
        self.seen_items = []
        stashes = lambda: self.seen_items.append(dict(S._oport_prog))  # noqa: E731

        def treasury(c):
            stashes()
            return c

        def page(url, d):
            stashes()
            return {"em": S.now_iso(), "status": "sem_ofertas", "ofertas": []}

        def search(d, banks, stale=None):
            stashes()
            return {"em": S.now_iso(), "status": "ok", "bancos": banks, "ofertas": []}
        Replacing(self, OPPORT_FILE=file, refresh_treasury=treasury, fetch_offers_page=page, search_offers=search)
        d = S.load()
        d["ajustes"]["ia"] = True
        d["bancos"] = [{"id": "b1", "nome": "Banco Coral", "ofertas": "https://coral.exemplo.com/ofertas", "contas": []},
                       {"id": "b2", "nome": "Banco Sem Página", "contas": []}]
        S.save(d)

    def test_o_tesouro_cada_banco_e_a_busca(self):
        Replacing(self, is_ai_enabled=lambda d: True)
        S._oport_checking.set()
        S._check_opportunities(force=True)
        self.assertEqual([v["atual"] for v in self.seen_items][:2], ["Tesouro Direto", "Banco Coral"])
        self.assertEqual([v["feitos"] for v in self.seen_items][:2], [0, 1])
        self.assertTrue(all(v["total"] == 3 for v in self.seen_items), self.seen_items)
        if len(self.seen_items) > 2:
            self.assertEqual(self.seen_items[2], {"atual": "Busca na internet", "feitos": 2, "total": 3})
        self.assertEqual(S._oport_prog, {}, "acabou: o progresso some")


class TestTips(unittest.TestCase):
    def setUp(self):
        home_already_using(S.DATA_DIR)
        self.seen_items = []

        def source(serv, d):
            self.seen_items.append(dict(S._tips_progress))
            self.state = S.tips_state(S.load(), fire=False)
            return {"status": "ok", "planos": [], "conferido": S.now_iso()}
        Replacing(self, TIPS_FILE=os.path.join(temp_folder(), "dicas.json"), check_source=source,
               user_subscriptions=lambda d: [{"servico": k, "freq_anual": False, "valor": 20.0, "chave": k, "descricao": k.title()} for k in ("deezer", "spotify")])

    def test_cada_assinatura(self):
        S._verifying.set()
        Replacing(self, notify_tips=lambda d, quiet=False: 0)
        S._check(True)
        self.assertEqual([(v["feitos"], v["total"]) for v in self.seen_items], [(0, 2), (1, 2)])
        self.assertEqual({v["atual"] for v in self.seen_items}, {S.subscription_tips.BY_ID["deezer"]["curto"], S.subscription_tips.BY_ID["spotify"]["curto"]})
        self.assertEqual(self.state["progresso"]["total"], 2, "a tela vê o progresso enquanto confere")
        self.assertEqual(S._tips_progress, {})


if __name__ == "__main__":
    unittest.main()
