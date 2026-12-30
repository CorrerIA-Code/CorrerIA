"""Quando o servidor recusa: cada botão diz a frase que veio, volta a valer, e a tela fica como estava. O Desfazer que não deu
também diz. A casa e os títulos são inventados."""
import unittest

from tests import test_screen as T
from tests.support import S
from tests.screen_states import NO_NETWORK, Screens

SAGA = {"tipo": "filme", "id": 107, "nome": "A Grande Viagem 3", "saga": "A Grande Viagem", "col": 900, "capa": "/viagem3.jpg", "data": "2027-03-01"}


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class InOptions(Screens):
    def test_as_chaves_e_as_escolhas(self):
        """Os botões das Opções: a escolha que não gravou não fica marcada."""
        S.change_settings({"novidades": True, "nov_cada": 7, "nov_aviso": True, "sai_aviso": True})

        def people_list(j):
            j["pessoas"] = [{"id": "person.ana", "nome": "Ana", "eu": True, "celular": True}, {"id": "person.beto", "nome": "Beto", "eu": False, "celular": True}]
        self.swap["novidades/pessoas"] = people_list
        self.swap["acesso"] = {"administra": True, "todos": True, "logins": [{"id": "a1", "nome": "Ana", "admin": True, "pode": True}, {"id": "b2", "nome": "Beto", "admin": False, "pode": True}]}
        pg = self.config("opcoes")
        for sel, route in (("#novidades [data-a=nov-pessoa][data-v='person.beto']", "ajustes"), ("#novidades [data-a=nov-grandes][data-v='0']", "ajustes"),
                          ("#novidades [data-a=cada][data-v='15']", "ajustes"), ("#streamings [data-a=streaming][data-v='Netflix']", "ajustes"),
                          ("#novidades [data-a=nov-testar]", "novidades"), ("#sai [data-a=nov-testar]", "avisos"),
                          ("#quem-abre [data-a=acesso-todos][data-v='']", "acesso")):
            with self.subTest(sel):
                self.refusal(sel, route)
                self.assertNotIn(" on", pg.get_attribute(sel, "class"), "não ficou marcado")
        # o Horário volta ao que está guardado quando a tela se desenha de novo
        self.swap["POST ajustes"] = "O horário não gravou."
        pg.select_option("#nov-hora", "18:30")
        self.did_notify("O horário não gravou.")
        self.assertEqual(self.sent_items[-1], ("ajustes", {"nov_hora": "18:30"}))
        self.assertEqual(S.read()["ajustes"].get("nov_hora", "10:00"), "10:00")

    def test_o_outro_do_conferir_a_cada(self):
        S.change_settings({"novidades": True, "nov_cada": 7})
        pg = self.config("opcoes")
        pg.click("#novidades [data-a=cada][data-v=outro]")
        self.swap["POST ajustes"] = "Os dias não gravaram."
        pg.fill("#every-nov_cada", "20")
        self.did_notify("Os dias não gravaram.")
        self.assertEqual(pg.input_value("#every-nov_cada"), "20", "o que se escreveu fica")
        # fora da faixa, a tela desenhada de novo continua dizendo
        pg.fill("#every-nov_cada", "900")
        self.sees("#every-nov_cada-error", "De 1 a 365 dias.")
        self.swap.pop("POST ajustes")
        pg.click("#sai [data-a=aj][data-k=sai_aviso]")
        pg.wait_for_selector("#sai [data-a=aj][data-k=sai_aviso].on")
        self.sees("#every-nov_cada-error", "De 1 a 365 dias.")
        self.assertEqual(pg.get_attribute("#every-nov_cada", "aria-invalid"), "true")

    def test_as_integracoes(self):
        """As chaves guardadas: o Apagar que o servidor recusa deixa a chave onde está."""
        def keys(j):
            j["saidas"] = {"chave": True, "fim": "••••zzzz", "erro": "", "lida": True}
            j["gb"] = {"chave": True, "fim": "••••gggg", "erro": ""}
            j["ajustes"]["tipos"]["livro"] = True
        pg = self.config("integracoes", keys)
        for sel, route in (("#saidas [data-a=saidas-apagar]", "saidas"), ("#gb [data-a=gb-apagar]", "googlebooks"), ("#tmdb [data-a=chave-apagar]", "tmdb"), ("#igdb [data-a=igdb-apagar]", "igdb")):
            with self.subTest(sel):
                self.refusal(sel, route)
                self.assertEqual(pg.locator(sel).count(), 1, "a chave continua")


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class InTitles(Screens):
    def home(self):
        self.movie, self.series = self.by(("filme", 101, "quero"), ("serie", 202, "quero"))

    def info_card(self, i):
        self.pg.click(f"#app [data-a=abrir][data-id='{i}']")
        self.pg.wait_for_selector(".page-sheet .top-heading")

    def test_a_ficha(self):
        pg = self.open_()
        self.info_card(self.series)
        # a temporada e o episódio: o que não gravou volta à caixa
        pg.select_option("#f-temp", "1")
        pg.wait_for_selector("#f-ep option[value='2']", state="attached")
        self.swap["POST titulo"] = "O episódio não gravou."
        pg.select_option("#f-ep", "2")
        self.did_notify("O episódio não gravou.")
        self.assertEqual(pg.input_value("#f-temp"), "0", "volta ao que está guardado")
        self.swap.clear()
        pg.click(".page-sheet [data-a=proximo]")
        pg.wait_for_function("() => document.querySelector('#f-ep') && document.querySelector('#f-ep').value === '1'")
        self.undo(sentence="O episódio não voltou.")
        self.swap["POST titulo"] = "A temporada não gravou."
        pg.select_option("#f-temp", "0")
        self.did_notify("A temporada não gravou.")
        self.assertEqual((pg.input_value("#f-temp"), pg.input_value("#f-ep")), ("1", "1"))
        self.swap.clear()
        self.assertEqual({t["id"]: t.get("ep") for t in S.read()["titulos"]}[self.series], 1)

    def test_apagar_e_voltar(self):
        pg = self.open_()
        self.info_card(self.movie)
        pg.click(".page-sheet [data-a=conf]")
        self.refusal(".page-sheet [data-a=apagar]", "titulo")
        pg.click(".page-sheet [data-a=apagar]")
        self.did_notify("Apagado.")
        self.undo()
        self.assertEqual(len(S.read()["titulos"]), 1)

    def test_a_situacao_pela_linha(self):
        """Em Mídias, a situação no fim da linha: a escolha que não gravou volta a valer; sem guardar os concluídos, o que terminou
        sai da lista, com o Desfazer."""
        pg = self.open_(kept={"odisseia-modo": "lista"})
        pg.click("#nav [data-v=buscar]")
        pg.click(f"#resultado [data-a=sit-rapida][data-id='{self.movie}']")
        pg.wait_for_selector(".page-sheet [data-a=sit][data-v=visto]")
        self.refusal(".page-sheet [data-a=sit][data-v=visto]", "titulo")
        self.assertEqual(S.read()["titulos"][1]["situacao"], "quero")

    def test_concluido_sem_guardar(self):
        S.change_settings({"historico": False})
        game, = self.by(("jogo", 703, "quero"))
        pg = self.open_()
        self.info_card(self.series)
        end = dict(next(t for t in S.read()["titulos"] if t["id"] == self.series))
        self.swap["POST titulo"] = lambda j: j.update(titulo=None, concluidos=[end])
        pg.click(".page-sheet [data-a=proximo]")
        self.did_notify("Mar de Estrelas: concluído e fora da lista.")
        pg.wait_for_selector(".page-sheet", state="detached")
        self.undo()
        self.assertTrue(game)

    def test_escrever_a_mao(self):
        pg = self.open_()
        pg.click("#nav .add")
        pg.click(".page-sheet [data-a=add-mao]")
        pg.fill("#mao-nome", "Filme da Ana")
        self.refusal(".page-sheet [data-a=mao-salvar]", "titulo")
        self.assertEqual(pg.input_value("#mao-nome"), "Filme da Ana", "nada se perde")

    def test_por_e_tirar_pelo_marcador(self):
        """O marcador das capas do Adicionar põe e tira; o que o servidor recusa fica como estava."""
        pg = self.open_()
        pg.click("#nav .add")
        pg.fill("#add-q", "farol")
        bt = ".posters .poster:has-text('Farol Distante') [data-a=cz-quero]"
        pg.wait_for_selector(bt)
        self.refusal(bt, "titulo")
        pg.click(bt)
        pg.wait_for_selector(bt + "[aria-pressed=true]")
        self.refusal(bt, "titulo")
        pg.click(bt)
        self.did_notify("Farol Distante: fora da lista.")
        self.undo()


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class InOtherPlaces(Screens):
    def home(self):
        self.movie, self.game = self.by(("filme", 101, "visto"), ("jogo", 703, "quero"))

    def test_as_continuacoes(self):
        def saga(j):
            j["ajustes"]["sagas"] = True
            j["sagas"] = [dict(SAGA), dict(SAGA, tipo="jogo", id=702, nome="Torre do Relógio 4", saga="Saga da Torre", capa="torre4", data="2026-10-02"), dict(SAGA, id=108, nome="Sem capa", capa="")]
        with self.pg.expect_request("**/api/img/t_cover_big/torre4.jpg"):  # a capa do jogo vem do IGDB
            self.open_(saga)
        self.sees("#sagas", "A Grande Viagem 3", "Torre do Relógio 4", "saiu em 02/10/2026", "sai ")
        self.refusal("#sagas [data-a=saga-quero] >> nth=1", "titulo")

    def test_o_aviso_de_que_voltou(self):
        pg = self.open_(lambda j: j.update(voltou="2026-11-23T08:00:00"))
        self.refusal("#voltou [data-a=entendi]", "dados/entendi")
        pg.click("#voltou [data-a=entendi]")
        pg.wait_for_selector("#voltou", state="detached")

    def test_a_ordem_dos_cartoes(self):
        pg = self.open_()
        pg.click("#app [data-a=gr-ordem-abrir]")
        key = ".page-sheet [data-a=gr-mostrar] >> nth=0"
        self.refusal(key, "ajustes")
        self.assertEqual(pg.get_attribute(key, "aria-checked"), "true")

    def test_as_pesquisas_da_ia(self):
        S.change_settings({"novidades": True})
        pg = self.open_()
        self.go_to("pesquisas")
        pg.wait_for_selector("#app [data-a=nov-conferir]")
        self.refusal("#app [data-a=nov-conferir] >> nth=0", "novidades")
        # sem rede: a frase no lugar da lista; a conexão volta, e a lista vem sozinha
        self.swap["novidades"] = NO_NETWORK
        pg.click("#nav [data-v=mais]")
        self.go_to("pesquisas")
        self.sees("#app", "Sem conexão com o Home Assistant.")
        self.swap.pop("novidades")
        pg.evaluate("dispatchEvent(new Event('online'))")
        pg.wait_for_selector("#app [data-a=nov-conferir]")
        self.does_not_see("#app", "Sem conexão")


if __name__ == "__main__":
    unittest.main()
