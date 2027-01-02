"""A casa muda: o que a busca trouxe da antiga para de valer, e o que a pessoa escreveu fica. Casa inventada, com o CEP e o lugar trocados."""
import json
import os
import unittest
from unittest import mock

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

HERE, THERE = ("01001-000", "-23.5000,-46.6000"), ("20010-000", "-22.9000,-43.2000")
OFFERS = {"versao": 2, "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 0.5)])], "lista": [{"produto": "Café Lume 500 g", "precos": {"merc-mercado-sol": 9.9}}]}


class TheHouseMoves(Scenario):
    def setUp(self):
        super().setUp()
        self.lives(HERE)
        self.config(cep=HERE[0], categorias=["mercados"], lista=[{"produto": "Café Lume 500 g", "compras": ["2026-10-01"]}], clubes=["merc-mercado-sol"], descontos={"merc-mercado-sol": {"pct": 5}},
                    lojas={"ignorar": ["merc-mercado-lua"], "adicionar": [{"categoria": "mercados", "nome": "Mercado Azul"}]}, usar_ia=False)

    def lives(self, at):
        self.S.TEST_HOME = at[1]

    def moves(self, at, place=True):
        """O CEP novo, gravado como a tela grava, e o lugar no mapa."""
        self.S.write_config(dict(self.S.load_config(), cep=at[0]))
        if place:
            self.lives(at)

    def everything(self):
        """O que há guardado, arquivo por arquivo."""
        return {os.path.basename(p): bool(self.S.read_json(p)) for p in self.S.OF_ONE_HOME}

    def fills(self):
        for path in self.S.OF_ONE_HOME:
            self.S.write_json(path, OFFERS if path == self.S.OFFERS else {"mercados": {"mercado sol": {"nome": "Mercado Sol"}}})

    def test_with_another_mark_nothing_is_worth(self):
        for name, move in (("o CEP", lambda: self.moves(THERE, place=False)), ("o lugar", lambda: self.lives(THERE))):
            with self.subTest(name):
                self.lives(HERE)
                self.moves(HERE)
                self.fills()
                self.assertEqual(set(self.everything().values()), {True})
                move()
                self.assertEqual(set(self.everything().values()), {False})
                self.moves(HERE)
                self.assertEqual(set(self.everything().values()), {True}, "de volta à casa, sem ter buscado na outra, vale de novo")

    def test_what_the_person_wrote_stays(self):
        S = self.S
        before = {k: v for k, v in S.load_config().items() if k in ("lista", "lojas", "clubes", "descontos")}
        S.write_json(S.PAID_ALL, {"cafe lume 500 g": [["2026-10-01", 9.9, "Mercado Sol"]]})
        S.write_json(S.DAY_PRICES, {"cafe lume 500 g": {"nome": "Café Lume 500 g", "dias": {"2026-10-01": [9.9, "Mercado Sol"]}}})
        self.fills()
        self.moves(THERE)
        self.assertEqual({k: S.load_config()[k] for k in before}, before)
        self.assertTrue(S.read_json(S.PAID_ALL) and S.read_json(S.DAY_PRICES)["cafe lume 500 g"]["dias"]["2026-10-01"])

    def test_what_was_kept_before_the_mark_is_of_the_house_of_now(self):
        S = self.S
        for path in S.OF_ONE_HOME:
            S.write_as_is(path, OFFERS if path == S.OFFERS else {"mercados": {"mercado sol": {"nome": "Mercado Sol"}}})
        self.assertEqual(set(self.everything().values()), {True}, "sem marca, vale")
        self.moves(THERE)
        self.assertEqual(set(self.everything().values()), {False}, "e ficou marcado antes de o CEP mudar")

    def test_the_server_marks_what_has_no_mark(self):
        S = self.S
        S.write_as_is(S.OFFERS, OFFERS)
        S.mark_what_is_kept()
        self.lives(THERE)
        self.assertIsNone(S.read_json(S.OFFERS))

    def test_a_restored_backup_is_of_its_own_house(self):
        """Os dados do backup entram sem a marca, com a configuração deles."""
        S = self.S
        S.mark_what_is_kept()
        S.write_config(dict(S.load_config(), cep=THERE[0]), swap=True, data={"ofertas.json": OFFERS})
        self.lives(THERE)
        self.assertTrue(S.read_json(S.OFFERS))
        S.mark_what_is_kept()
        self.moves(HERE)
        self.assertIsNone(S.read_json(S.OFFERS))

    def test_a_few_steps_or_an_unknown_place_is_not_a_move(self):
        S = self.S
        self.fills()
        self.S.TEST_HOME = "-23.5010,-46.6000"
        self.assertTrue(S.read_json(S.OFFERS))
        self.assertTrue(S.same_home({"cep": "1"}, {"lugar": [1, 2]}) and S.same_home(None, {"cep": "1"}))
        self.assertFalse(S.same_home({"cep": "1", "lugar": [1, 2]}, {"cep": "2", "lugar": [1, 2]}))
        self.assertFalse(S.same_spot([1, 2], ["x"]))

    def test_the_mark_never_goes_out(self):
        self.fills()
        self.assertEqual(json.loads(json.dumps(self.S.read_json(self.S.OFFERS))), OFFERS)
        self.assertIn("casa", self.S.read_as_is(self.S.OFFERS))

    def test_a_search_that_was_running_is_of_the_old_house(self):
        """A busca começou numa casa e acabou com o CEP de outra: o que ela traz é da antiga."""
        S, cfg = self.S, self.S.load_config()
        found = S.normalize("mercados", {"lojas": [{"rede": "Mercado Sol", "distancia_km": 0.5}], "lista": [{"item": 1, "precos": [{"rede": "Mercado Sol", "preco": 9.9}]}]}, cfg)
        S.write_json(S.SITE_STORES, {"https://sol.exemplo": {"nome": "Mercado Sol"}})
        sites = S.read_json(S.SITE_STORES)
        self.moves(THERE, place=False)
        S.blend_result([found], cfg)
        S.write_json(S.SITE_STORES, sites)
        self.assertEqual((S.read_json(S.OFFERS), S.read_json(S.SITE_STORES)), (None, None))

    def test_without_ai_the_old_city_leaves(self):
        """Encontrar lojas e Buscar ofertas na cidade nova: só as dela, com ou sem resposta do mapa."""
        S = self.S
        self.offers(OFFERS)
        S.write_json(S.MAP_STORES, {"chave": "x", "em": S.now(), "lojas": {"mercados": [{"nome": "Mercado Sol", "distancia_km": 0.5}]}})
        S.write_json(S.SITE_STORES, {"https://sol.exemplo": {"nome": "Mercado Sol", "vtex": True, "permite": True}})
        S.VTEX_FOUND.clear()
        S._read["memo"] = False
        self.assertIn("Mercado Sol", [x["nome"] for x in S.all_direct().values()])
        self.moves(THERE)
        self.assertEqual(("Mercado Sol" in [x["nome"] for x in S.all_direct().values()], S.on_the_map(), S.nearby_stores(S.load_config())), (False, {}, []))
        with mock.patch.object(S, "osm_stores", side_effect=OSError("fora do ar")):
            self.assertEqual(S.map_stores(S.load_config(), ["mercados"]), {}, "o mapa mudo não traz as da outra cidade")
        here = [{"nome": "Mercado Lua", "categoria": "mercados", "distancia_km": 0.7, "fonte": "OpenStreetMap", "lat": -22.9, "lon": -43.2}]
        with mock.patch.object(S, "osm_stores", lambda *a, **k: [dict(x) for x in here]), mock.patch.object(S, "probe_stores", lambda cfg: None):
            S.fetch()
        found = {r["nome"] for c in S.read_json(S.OFFERS)["categorias"] for r in c["redes"]}
        self.assertEqual(("Mercado Lua" in found, "Mercado Sol" in found), (True, False))


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnTheScreen(unittest.TestCase):
    def test_saving_another_cep_brings_the_house_again(self):
        """A tela pergunta de novo o que vale só quando o CEP mudou; sem nada da casa nova, ficam as ofertas do exemplo, como antes da primeira busca."""
        run = """(async () => { MODE = 'addon'; const asked = []; BASE = backup(state); state.%s;
          fetch = (u) => { asked.push(u); return Promise.resolve({ok: true, status: 200, json: () => Promise.resolve(u === 'api/config' ? {config: {rev: 2}} : {ofertas: null, busca: {}})}); };
          renderUsage = renderSync = everything = useStores = useFlyers = loadsRoutes = renderList = () => {};
          await sendConfig(0); for (let i = 0; i < 20; i++) await null;
          return [asked, example, D.lista.length === EX.lista.length]; })()"""
        house = {"cfg": {"cep": "01001-000"}, "of": {"versao": 2, "lista": [], "categorias": [{"id": "mercados", "redes": [], "lojas": [], "ofertas": [], "cupons": []}]}}
        moved, same = on_screen({**house, "run": "(setSample(false), " + run % "cep = '20010-000'" + ")"}, {**house, "run": "(setSample(false), " + run % "raio_km = 5" + ")"})
        self.assertEqual((moved, same), ([["api/config", "api/estado"], True, True], [["api/config"], False, False]))


if __name__ == "__main__":
    unittest.main()
