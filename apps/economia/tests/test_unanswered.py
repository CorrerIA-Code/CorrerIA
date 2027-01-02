"""As três respostas de uma busca: achou, não há, ou não respondeu. A terceira chega ao fim da busca e à tela com o nome de quem não respondeu. Lojas inventadas."""
import importlib
import unittest
from unittest import mock

from page_functions import HAS_NODE, on_screen
from support import CEP, OneServer
from test_run_corners import RunHouse

WAIT = "Os folhetos ficam para a próxima busca."


class Sentences(OneServer):
    def setUp(self):
        self.A = self.S.answers
        self.S.silent_stores.reset_query()

    def test_what_is_silence(self):
        """O site que caiu, demorou ou deu erro dele não disse que não tem; o 404 e a recusa são uma resposta."""
        for reason, want in (("o site não respondeu", True), ("o site respondeu com erro 503", True), ("o site recusou o acesso de programas (erro 429)", True),
                             ("o site recusou o acesso de programas (erro 403)", False), ("abri a página da loja (4 KB), mas não achei folheto nela", False), (None, False)):
            self.assertEqual(self.A.is_silence(reason), want, reason)

    def test_who_goes_together(self):
        """A loja e o serviço de preço vão na mesma frase, sem repetir ninguém; sem preço de antes, ela não promete nenhum."""
        self.A.note_unanswered("Shopee", self.A.PRICES_STAY)
        self.A.note_unanswered("Shopee", self.A.PRICES_STAY)
        self.A.note_unanswered("Kimbino", WAIT)
        self.S.SILENT_STORES.append("Mercado Sol")
        self.assertEqual(self.S._silent_notice(), ["Mercado Sol e Shopee não responderam. Os preços de antes continuam.", f"Kimbino não respondeu. {WAIT}"])
        self.assertEqual(self.S._silent_notice(before=False)[0], "Mercado Sol e Shopee não responderam.")
        self.assertEqual(self.S.silent_stores.who_is_silent(), ["Mercado Sol", "Shopee", "Kimbino"])
        self.S.silent_stores.reset_query()
        self.assertEqual(self.S._silent_notice(), [], "a busca seguinte começa do zero")

    def test_a_service_that_stopped(self):
        """A Shopee que para no meio ficava só no Registro."""
        stop = self.S.serpapi._api_stopped
        self.assertFalse(stop(Exception("A Shopee recusou a consulta."), ["Café"], 0, "Shopee", "shopee"))
        self.assertEqual(self.S._silent_notice(), [], "a recusa de uma consulta é uma resposta")
        stop(Exception("A Shopee não respondeu."), ["Café"], 0, "Shopee", "shopee")
        self.assertEqual(self.S._silent_notice(), ["Shopee não respondeu. Os preços de antes continuam."])

    def test_a_source_that_breaks(self):
        W = importlib.import_module("search.without_ai")
        for what in ("search_flyers", "flyer_stores"):
            self.swap(W.weekly, **{what: mock.Mock(side_effect=OSError("caiu"))})
        W.search_scripts({"cep": CEP, "usar_ia": False, "lista": [], "opcoes": {"lojas_diretas": False}}, ["mercados"])
        self.assertEqual(self.S._silent_notice(), [f"O site dos folhetos não respondeu. {WAIT}"])


class ToTheAi(OneServer):
    def test_the_item_without_a_price(self):
        """A IA também diz quem não respondeu: o preço podia estar lá."""
        cfg, price = {"lista": [{"produto": "Café"}]}, self.S.price_tools._tool_price
        self.assertIn("Café está na lista, mas ficou sem preço na última busca. Kimbino não respondeu.", price({"produto": "Café"}, cfg, {"relatorio": {"sem_resposta": ["Kimbino"]}}))
        self.assertNotIn("respond", price({"produto": "Café"}, cfg, {"relatorio": {"sem_resposta": []}}))


class EndOfTheSearch(RunHouse):
    def found(self):
        self.scripts = ([({"id": "mercados", "redes": [], "lojas": [], "cupons": [], "contas": [], "ofertas": [{"rede": "merc-x", "produto": "Café", "id": "x"}]}, {})], {}, {})

    def said(self, **cfg):
        """Os avisos da busca com um item sem preço, que a IA não respondeu."""
        self.found()
        with mock.patch.object(self.R.results, "normalize", lambda cat, raw, cfg: ({"id": cat, "redes": [], "lojas": [], "cupons": [], "contas": [], "ofertas": []}, {})), \
                mock.patch.object(self.R.requests, "call_ai_task", lambda *a, **k: {}), \
                mock.patch.object(self.R.focused, "focused_search", mock.Mock(side_effect=self.S.SearchError("A cota acabou."))):
            return self.run_it(True, lista=[{"produto": "Chá"}], **cfg)["avisos"]

    def test_the_ai_that_did_not_look_for_the_missing(self):
        """O item dizia «a última busca não achou», e ninguém o tinha procurado na internet."""
        self.assertIn("A IA não respondeu. Os itens sem preço ficam para a próxima busca.", self.said())
        self.assertEqual(self.S.read_json(self.S.OFFERS)["relatorio"]["sem_resposta"], ["A IA"], "a tela lê do relatório, também amanhã")

    def test_without_ai(self):
        self.found()
        self.run_it(False)
        self.assertEqual(self.S.read_json(self.S.OFFERS)["relatorio"]["sem_resposta"], [])

    def test_the_flyer_of_a_site(self):
        """O site que não abriu dizia «não achei encarte»."""
        store = {"rede": "merc-sol", "site": "https://sol.exemplo.com", "distancia_km": 1}
        cat = {"id": "mercados", "redes": [{"id": "merc-sol", "nome": "Mercado Sol"}], "lojas": [store]}
        for error, want in ((self.S.answers.DidNotReply("não consegui abrir o site", "sol.exemplo.com"), {"encarte_sem_resposta": "sol.exemplo.com"}), (self.S.SearchError("não achei encarte"), {"site_sem_encarte": True})):
            search = self.R.FullSearch({"cep": CEP, "raio_km": 2, "lista": []}, ["mercados"])
            search.new_list, search.manuals = [dict(cat, lojas=[dict(store)])], set()
            self.swap(self.R.store_site, "read_flyer", mock.Mock(side_effect=error))
            search.flyers_found_on_the_way()
            self.assertEqual({k: v for k, v in search.new_list[0]["lojas"][0].items() if k not in store}, want)


class SiteOfTheStore(OneServer):
    def test_who_did_not_answer(self):
        S, W = self.S, importlib.import_module("flyers.store_site")
        self.swap(W.aggregators, aggreg_allows=lambda u: True)
        store, cfg = {"nome": "Mercado Sol", "site": "https://sol.exemplo.com/ofertas", "categoria": "mercados"}, {"lista": []}
        for came, want in ((mock.Mock(side_effect=OSError("caiu")), "sol.exemplo.com"), (mock.Mock(side_effect=S.urllib.error.HTTPError("u", 404, "x", {}, None)), None),
                           (lambda u, *a, **k: (b"%PDF-1", "application/pdf"), "A IA")):
            self.swap(W.web, download=came)
            self.swap(W.requests, call_ai_task=mock.Mock(side_effect=S.SearchError("A cota acabou.")))
            with self.assertRaises(S.SearchError) as e:
                W.read_flyer(store, cfg)
            self.assertEqual(getattr(e.exception, "who", None), want)


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnTheScreen(OneServer):
    def test_the_same_sentence(self):
        for names in ([], ["Kimbino"], ["Kimbino", "Shopee"], ["Mercado Sol", "Kimbino", "A IA"]):
            self.assertEqual(on_screen({"cfg": {}, "run": f"didNotReply({names})"}), [self.S.answers.did_not_reply(names) if names else ""])

    def test_the_line_of_the_store(self):
        """Mais › Lojas diz o que ficou por saber do folheto; da loja que não está nos sites, nada."""
        flyers = [{"loja": "Mercado Sol", "sem_resposta": ["Kimbino"], "erro": None}, {"loja": "Mercado Lua", "erro": "não consegui baixar as páginas do folheto"}, {"loja": "Mercado Mar", "sem_folheto": True, "erro": None}]
        of = {"versao": 2, "categorias": [], "lista": [], "relatorio": {"folhetos": flyers}}
        text = "['Mercado Sol', 'Mercado Lua', 'Mercado Mar'].map(n => { const t = flyerNotice(n); return t ? t.values.join('') : ''; })"
        self.assertEqual(on_screen({"cfg": {"opcoes": {"folhetos": True}}, "of": of, "run": text}), [["Kimbino não respondeu. O folheto fica para a próxima busca", "Não consegui baixar as páginas do folheto", ""]])
        self.assertEqual(on_screen({"cfg": {"opcoes": {"folhetos": False}}, "of": of, "run": text}), [["", "", ""]])


if __name__ == "__main__":
    unittest.main()
