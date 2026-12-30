"""Os quadros do lazer: os jogos grátis e em promoção, o próximo jogo do time e os assuntos acompanhados. Jogos, times e lojas inventados."""
import json
import unittest
import unittest.mock as mock
from datetime import date

from tests import test_followed_topics as TF
from tests.base import BOARD as board
from board import leisure

S = TF.S
TODAY = date(2027, 1, 8)
PRICES = ("Menor preço (IsThereAnyDeal, no Brasil; conferido em 2027-01-08):\n"
          "- Farol: O Retorno: R$ 1.019,90 na Loja Sol (−75%); o menor de todos: R$ 17,90 — EM PROMOÇÃO\n- Vento: R$ 99,00 na Loja Lua; o menor de todos\n"
          "- Costa: US$ 4,99 (−50%); o menor de todos — EM PROMOÇÃO\n"
          "Grátis na Epic agora: Coral (até 08/01); Rio (Edição Lua) (até 14/01)\n"
          "Jogos grátis nas lojas marcadas (GamerPower.com): Mar; Azul (Steam e GOG, até 30/01) https://jogos.exemplo.com/1; Serra (GOG) https://jogos.exemplo.com/2")
FOOTBALL = ("Agora:\n- sexta, 08/01/2027, às 16:00: Time Azul 1 x 0 Time Verde (Brasileirão), jogando agora\n"
            "Próximos jogos do Time Azul:\n- adiado: Time Azul x Time Lilás (Copa Sol)\n- terça, 12/01/2027, às 21:30: Time Rosa x Time Azul (Brasileirão)\n"
            "- sábado, 16/01/2027, sem horário: Time Azul x Time Cinza\nÚltimos placares:\n- domingo, 03/01/2027, às 18:30: Time Laranja 1 x 2 Time Azul (Brasileirão)\n"
            "- quarta, 30/12/2026, às 20:00: Time Azul 0 x 0 Time Preto (Brasileirão)")


def rows(found):
    return [(x["nome"], x["valor"], x.get("tom")) for x in found]


class TestReadings(unittest.TestCase):
    def test_os_gratis_primeiro_com_a_loja_e_ate_quando(self):
        self.assertEqual(rows(leisure.free_games(PRICES, TODAY)), [
            ("Coral", "grátis · Epic, até 08/01", "hoje"), ("Rio (Edição Lua)", "grátis · Epic, até 14/01", None), ("Mar; Azul", "grátis · Steam e GOG, até 30/01", None),
            ("Serra", "grátis · GOG", None), ("Farol: O Retorno", "R$ 1.019,90 na Loja Sol · −75%", None), ("Costa", "US$ 4,99 · −50%", None)])
        none = "Menor preço (CheapShark, em dólar; ainda não conferido):\n- nenhum jogo com preço ainda.\nGrátis na Epic agora: nenhum no momento.\nJogos grátis nas lojas marcadas (GamerPower.com): nenhum no momento."
        self.assertEqual(leisure.free_games(none), [board._nothing("Nenhum jogo grátis nem em promoção")])
        for bad in (None, "", 3):
            self.assertEqual(leisure.free_games(bad), [])

    def test_o_jogo_de_agora_o_proximo_e_o_ultimo_placar(self):
        self.assertEqual(rows(leisure.next_match(FOOTBALL, TODAY)), [
            ("Time Azul 1 x 0 Time Verde", "jogando agora · Brasileirão", "hoje"), ("Time Rosa x Time Azul", "ter 12/01 às 21:30 · Brasileirão", None),
            ("Time Laranja 1 x 2 Time Azul", "último placar, 03/01 · Brasileirão", None)])
        only = lambda text: rows(leisure.next_match("Próximos jogos do Time Azul:\n- " + text, TODAY))  # noqa: E731
        self.assertEqual(only("sexta, 08/01/2027, às 20:00: Time Azul x Time Cinza (Copa Sol)"), [("Time Azul x Time Cinza", "hoje às 20:00 · Copa Sol", "hoje")])
        self.assertEqual(only("sábado, 16/01/2027, sem horário: Time Azul x Time Cinza"), [("Time Azul x Time Cinza", "16/01, sem horário", None)])
        self.assertEqual(only("adiado: Time Azul x Time Lilás (Copa Sol)"), [("Time Azul x Time Lilás", "adiado · Copa Sol", None)])
        self.assertEqual([x["nome"] for x in leisure.next_match(FOOTBALL[FOOTBALL.index("Últimos"):], TODAY)], ["Nenhum jogo marcado", "Time Laranja 1 x 2 Time Azul"])
        self.assertEqual(leisure.next_match("Nenhum jogo do Time Azul nos próximos 90 dias."), [board._nothing("Nenhum jogo nos próximos 90 dias")])
        self.assertEqual(leisure.next_match(None), [])

    def test_todo_assunto_mostra_pelo_menos_uma(self):
        got = leisure.topic_rows([("mods", [f"Mod {i}" for i in range(9)]), ("livros", ["Livro A"]), ("concursos", [])])
        self.assertEqual([x["valor"] for x in got], ["mods"] * 6 + ["livros", ""])
        self.assertEqual((got[0]["nome"], got[6]["nome"], got[-1]["nome"]), ("Mod 0", "Livro A", "E mais 3"), "o que não coube é dito")
        self.assertEqual(leisure.topic_rows([("mods", [])]), [board._nothing("Nada de novo nos assuntos")])
        self.assertEqual(leisure.topic_rows([]), [board._nothing("Nenhum assunto acompanhado")])
        self.assertEqual(leisure.topic_rows(None), [])


class TestCatalog(unittest.TestCase):
    NEW = ("assuntos", "jogos_gratis", "proximo_jogo")

    def test_entram_na_lista_e_ninguem_ganha_um_ligado(self):
        self.assertLessEqual(set(self.NEW), set(board.MODEL))
        self.assertEqual([l["id"] for l in board.clear(None)["listas"] if l["id"] in self.NEW], [], "numa casa nova e numa que já tinha o quadro, só entra o que a pessoa adicionar")
        self.assertEqual([l["id"] for l in board.clear({"listas": [{"pronta": "luzes"}]})["listas"] if l["id"] in self.NEW], [])
        self.assertLessEqual(len(board.BOARD_MODELS) + len(board.READY_LIST), board.MAX_LIST_COUNT)
        for kind in self.NEW:
            self.assertIn(board.IC_PAGE[kind], board.IC_KIND, kind)
            self.assertEqual(board.VIS[kind], "lista", kind)
        self.assertEqual((board.ONLY_WITH["jogos_gratis"], board.ONLY_WITH["proximo_jogo"]), ("odisseia.precos", "cronologia.futebol"))

    def test_a_opcao_desligada_no_modulo(self):
        house = [{"app": "odisseia", "recursos": {"precos": False}}, {"app": "cronologia", "recursos": {"futebol": False}}]
        self.assertTrue(S.board_disabled("jogos_gratis", house))
        self.assertTrue(S.board_disabled("proximo_jogo", house))
        self.assertFalse(S.board_disabled("proximo_jogo", [{"app": "cronologia", "recursos": {}}]), "um CronologIA que não diz")

    def test_a_previa_mostra_uma_casa_inventada(self):
        for kind in self.NEW:
            page = S.board_sample({"id": kind, "nome": "x", "pronta": kind, "ligada": True, "sensores": []}, kind)
            with self.subTest(kind):
                self.assertTrue(page["exemplo"])
                self.assertGreaterEqual(len(page["linhas"]), 2)
                self.assertEqual((page["vis"], page["ic"]), ("lista", board.IC_PAGE[kind]))


class TestTopics(TF.Base):
    def board(self):
        q = board.clear({"listas": [{"pronta": "assuntos"}]})
        q["listas"] = [dict(l, ligada=l["id"] == "assuntos") for l in q["listas"]]
        return next((p for p in S._board_of(q, [], {}) if p["id"] == "assuntos"), None)

    def test_o_que_a_ultima_busca_trouxe(self):
        self.assertEqual(self.board()["linhas"][0]["nome"], "Nenhum assunto acompanhado")
        doc = {"ligado": True, "assuntos": [{"id": "a1", "assunto": TF.MODS, "trouxe": 2}, {"id": "a2", "assunto": "livros novos", "trouxe": 0}],
               "novidades": [{"id": f"n{i}", "assunto": "a1", "nome": name, "em": em, "gosto": taste} for i, (name, em, taste) in
                             enumerate((("Velho", "2026-12-01T10:00", ""), ("City 17", "2026-12-29T10:00", "gostei"), ("Entropy", "2026-12-29T10:00", "dispenso")))]}
        with mock.patch.object(S.TOPICS, "news", lambda: doc["novidades"]), mock.patch.object(S.TOPICS, "items", lambda: doc["assuntos"]):
            self.assertEqual([(x["nome"], x["valor"]) for x in self.board()["linhas"]], [("City 17", TF.MODS)], "a de antes e a que não interessou ficam de fora")

    def test_some_com_os_assuntos_desligados(self):
        model = lambda: next(m for m in S.board_models() if m["tipo"] == "assuntos")  # noqa: E731
        self.assertTrue(model()["disponivel"])
        self.assertIn("Assuntos acompanhados (O que saiu de novo em cada assunto.)", board.models_text({}))
        self.t.turn_on(False)
        self.assertEqual((model()["disponivel"], model()["porque"]), (False, "Desligado no CorrerIA."))
        self.assertIsNone(self.board())
        self.t.turn_on(True)
        S.save_config({"ia_on": False})
        self.assertFalse(model()["disponivel"], "sem a IA daqui, ninguém pesquisa")


if __name__ == "__main__":
    unittest.main()
