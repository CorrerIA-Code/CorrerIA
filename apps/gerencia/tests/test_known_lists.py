"""As duas listas que vêm de tabela (data/tables.py): os bancos comuns, com a página de ofertas (services/known_banks.py), e as assinaturas, com a página de preços
(services/subscription_list.py). Bancos e serviços novos inventados."""
import copy
import unittest
import unittest.mock as mock

from tests.base import importar_servidor, pasta_temp
from tests.screen_base import Tela, base, sync_playwright

S = importar_servidor()
from data import tables  # noqa: E402
from integrations import brasilapi  # noqa: E402
from services import known_banks, promotion_search, rate_opportunities, subscription_list, subscription_tips  # noqa: E402

BANKS, SUBSCRIPTIONS = tables.TABLES.data(tables.BANKS), tables.TABLES.data(tables.SUBSCRIPTIONS)
MOON = {"codigo": "999", "ispb": "99999999", "nome": "Banco Lua", "apelidos": ["lua", "da lua"], "ofertas": "https://bancolua.exemplo.com.br/cdb"}
FILMS = {"id": "filmes_da_lua", "nome": "Filmes da Lua", "tipo": "video", "url": "https://filmesdalua.exemplo.com.br/planos", "onde": ["tvs", "switch"], "palavras": ["filmes da lua"], "exatas": ["lua"]}


class Lists(unittest.TestCase):
    def setUp(self):
        self.addCleanup(brasilapi.use_table, BANKS)
        self.addCleanup(subscription_list.use_table, SUBSCRIPTIONS)

    def refused(self, check, good, changes):
        check(good)
        for change in changes:
            data = copy.deepcopy(good)
            change(data)
            with self.subTest(data=str(data)[-160:]), self.assertRaises(ValueError):
                check(data)
        for data in (None, [], {}):
            with self.assertRaises(ValueError):
                check(data)


class BanksTest(Lists):
    def test_a_new_bank_from_the_table(self):
        self.assertEqual(rate_opportunities.pagina_pronta("Banco Lua"), "")
        brasilapi.use_table({**BANKS, "bancos": [*BANKS["bancos"], MOON]})
        self.assertEqual([rate_opportunities.pagina_pronta(n) for n in ("Banco Lua", "Lua Prime", "Banco da Lua", "Luar")], [MOON["ofertas"], MOON["ofertas"], MOON["ofertas"], ""])
        self.assertEqual(brasilapi.por_codigo("999"), {"codigo": "999", "ispb": "99999999", "nome": "Banco Lua", "oficial": "", "comum": True})

    def test_the_friendly_name_of_the_list_already_stored(self):
        file = pasta_temp(self) + "/bancos.json"
        brasilapi._gravar(file, {"bancos": [{"codigo": "077", "ispb": "00416968", "nome": "Inter", "oficial": "BCO INTER S.A.", "comum": True}, {"codigo": "999", "ispb": "99999999", "nome": "Banco Lua S.A.", "oficial": "BCO LUA S.A.", "comum": False}]})
        self.addCleanup(brasilapi.carregar_bancos, brasilapi.os.path.join(S.DATA_DIR, "bancos_br.json"))
        brasilapi.carregar_bancos(file)
        brasilapi.use_table({**BANKS, "bancos": [b for b in BANKS["bancos"] if b["nome"] != "Inter"] + [MOON]})
        self.assertEqual([(b["nome"], b["comum"]) for b in brasilapi.LISTA], [("Banco Inter S.A.", False), ("Banco Lua", True)])

    def test_a_wrong_table_does_not_enter(self):
        inter = next(i for i, b in enumerate(BANKS["bancos"]) if b["nome"] == "Inter")
        self.refused(known_banks.check_table, BANKS, [
            lambda d: d.pop("sugestoes"), lambda d: d["sugestoes"].append(3), lambda d: d["bancos"].append(dict(d["bancos"][0])), lambda d: d["bancos"].append("Banco Lua"), lambda d: d["bancos"][0].update(codigo="1"),
            lambda d: d["bancos"][0].update(ispb="123"), lambda d: d["bancos"][0].update(nome=" "), lambda d: d["bancos"][inter].update(ofertas="http://inter.co/x"), lambda d: d["bancos"][inter].update(ofertas="https://127.0.0.1/x"),
            lambda d: d["bancos"][inter].update(ofertas="https://ana:1@inter.co/x"), lambda d: d["bancos"][inter].update(ofertas="https://inter.co:8080/x"), lambda d: d["bancos"][inter].update(apelidos=["Inter!"]),
            lambda d: d["bancos"][inter].pop("apelidos"), lambda d: d["bancos"][inter].pop("ofertas"), lambda d: d.update(bancos=d["bancos"][:3])])


class SubscriptionsTest(Lists):
    def test_a_new_one_from_the_table(self):
        subscription_list.use_table({"promocoes": [*SUBSCRIPTIONS["promocoes"][:5], FILMS], "precos": [*SUBSCRIPTIONS["precos"][:1]]})
        self.assertEqual((len(promotion_search.CATALOGO), len(promotion_search.POR_ID), list(subscription_tips.POR_ID)), (6, 6, ["nabucasa"]), "quem saiu da tabela sai daqui")
        new = promotion_search.POR_ID["filmes_da_lua"]
        self.assertEqual(new["onde"], (*subscription_list.TVS, "switch"))
        bills = {"recorrencias": [{"tipo": "despesa", "descricao": name, "valor": 10, "freq": "mensal", "inicio": "2026-01"} for name in ("Filmes da Lua", "Lua", "Luar", "Clube da Lua")]}
        with mock.patch.object(promotion_search.calc, "ativa_em", lambda *a: True):
            self.assertEqual(promotion_search.de_quem_paga(bills), {"filmes_da_lua": 20}, "«Lua» só quando o nome é esse, inteiro")

    def test_how_each_name_is_known(self):
        for text, want in (("NABU CASA INC", "nabucasa"), ("NabuCasa", "nabucasa"), ("Office 365 Família", "microsoft365"), ("OFFICE365", "microsoft365"), ("m365", "microsoft365"), ("Anthropic", "claude"), ("Claudete", None), ("Spotify*Ana", "spotify")):
            with self.subTest(text):
                self.assertEqual((subscription_tips.identificar(text) or {}).get("id"), want)

    def test_a_wrong_table_does_not_enter(self):
        self.refused(subscription_list.check_table, SUBSCRIPTIONS, [
            lambda d: d.pop("precos"), lambda d: d["promocoes"].append(dict(d["promocoes"][0])), lambda d: d["promocoes"][0].update(id="Netflix!"), lambda d: d["promocoes"][0].update(url="http://www.netflix.com"),
            lambda d: d["promocoes"][0].update(url="https://netflix"), lambda d: d["promocoes"][0].update(onde=["geladeira"]), lambda d: d["promocoes"][0].update(onde=[["tvs"]]), lambda d: d["promocoes"][0].update(tipo="livros"),
            lambda d: d["promocoes"][0].update(palavras=["(a+)+$"]), lambda d: d["promocoes"][0].update(palavras=[]), lambda d: d["promocoes"][0].update(exatas="max"), lambda d: d["precos"][0].pop("curto"), lambda d: d["precos"].clear()])


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class ScreenTest(Tela):
    def test_the_new_bank_uses_the_table(self):
        self.abrir(base(bancos=[]))
        self.addCleanup(self.js, "(T.useOutsideRules(null), T.S.bancosBr = null, true)")
        self.js("(T.useOutsideRules({ common_banks: a }), T.S.bancosBr = null, T.abrirBanco(null), true)", {"bancos": [*BANKS["bancos"], MOON], "sugestoes": ["Banco Lua", *BANKS["sugestoes"]]})
        self.assertEqual(self.pg.inner_text(".banco-sug .chip >> nth=0").strip(), "Banco Lua")
        self.assertEqual(self.js("[T.paginaPronta('Lua'), T.bancoBrPorNome('Banco Lua').codigo]"), [MOON["ofertas"], "999"])


if __name__ == "__main__":
    unittest.main()
