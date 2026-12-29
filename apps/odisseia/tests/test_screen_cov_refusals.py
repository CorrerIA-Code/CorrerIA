"""Quando o servidor recusa: cada botão diz a frase que veio, volta a valer, e a tela fica como estava. O Desfazer que não deu
também diz. A casa e os títulos são inventados."""
import unittest

from tests import test_screen as T
from tests.support import S
from tests.screen_states import SEM_REDE, Telas

SAGA = {"tipo": "filme", "id": 107, "nome": "A Grande Viagem 3", "saga": "A Grande Viagem", "col": 900, "capa": "/viagem3.jpg", "data": "2027-03-01"}


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class NasOpcoes(Telas):
    def test_as_chaves_e_as_escolhas(self):
        """Os botões das Opções: a escolha que não gravou não fica marcada."""
        S.mudar_ajustes({"novidades": True, "nov_cada": 7, "nov_aviso": True, "sai_aviso": True})

        def pessoas(j):
            j["pessoas"] = [{"id": "person.ana", "nome": "Ana", "eu": True, "celular": True}, {"id": "person.beto", "nome": "Beto", "eu": False, "celular": True}]
        self.troca["novidades/pessoas"] = pessoas
        self.troca["acesso"] = {"administra": True, "todos": True, "logins": [{"id": "a1", "nome": "Ana", "admin": True, "pode": True}, {"id": "b2", "nome": "Beto", "admin": False, "pode": True}]}
        pg = self.config("opcoes")
        for sel, rota in (("#novidades [data-a=nov-pessoa][data-v='person.beto']", "ajustes"), ("#novidades [data-a=nov-grandes][data-v='0']", "ajustes"),
                          ("#novidades [data-a=cada][data-v='15']", "ajustes"), ("#streamings [data-a=streaming][data-v='Netflix']", "ajustes"),
                          ("#novidades [data-a=nov-testar]", "novidades"), ("#sai [data-a=nov-testar]", "avisos"),
                          ("#quem-abre [data-a=acesso-todos][data-v='']", "acesso")):
            with self.subTest(sel):
                self.recusa(sel, rota)
                self.assertNotIn(" on", pg.get_attribute(sel, "class"), "não ficou marcado")
        # o Horário volta ao que está guardado quando a tela se desenha de novo
        self.troca["POST ajustes"] = "O horário não gravou."
        pg.select_option("#nov-hora", "18:30")
        self.avisou("O horário não gravou.")
        self.assertEqual(self.mandados[-1], ("ajustes", {"nov_hora": "18:30"}))
        self.assertEqual(S.ler()["ajustes"].get("nov_hora", "10:00"), "10:00")

    def test_o_outro_do_conferir_a_cada(self):
        S.mudar_ajustes({"novidades": True, "nov_cada": 7})
        pg = self.config("opcoes")
        pg.click("#novidades [data-a=cada][data-v=outro]")
        self.troca["POST ajustes"] = "Os dias não gravaram."
        pg.fill("#cada-nov_cada", "20")
        self.avisou("Os dias não gravaram.")
        self.assertEqual(pg.input_value("#cada-nov_cada"), "20", "o que se escreveu fica")
        # fora da faixa, a tela desenhada de novo continua dizendo
        pg.fill("#cada-nov_cada", "900")
        self.ve("#cada-nov_cada-erro", "De 1 a 365 dias.")
        self.troca.pop("POST ajustes")
        pg.click("#sai [data-a=aj][data-k=sai_aviso]")
        pg.wait_for_selector("#sai [data-a=aj][data-k=sai_aviso].on")
        self.ve("#cada-nov_cada-erro", "De 1 a 365 dias.")
        self.assertEqual(pg.get_attribute("#cada-nov_cada", "aria-invalid"), "true")

    def test_as_integracoes(self):
        """As chaves guardadas: o Apagar que o servidor recusa deixa a chave onde está."""
        def chaves(j):
            j["saidas"] = {"chave": True, "fim": "••••zzzz", "erro": "", "lida": True}
            j["gb"] = {"chave": True, "fim": "••••gggg", "erro": ""}
            j["ajustes"]["tipos"]["livro"] = True
        pg = self.config("integracoes", chaves)
        for sel, rota in (("#saidas [data-a=saidas-apagar]", "saidas"), ("#gb [data-a=gb-apagar]", "googlebooks"), ("#tmdb [data-a=chave-apagar]", "tmdb"), ("#igdb [data-a=igdb-apagar]", "igdb")):
            with self.subTest(sel):
                self.recusa(sel, rota)
                self.assertEqual(pg.locator(sel).count(), 1, "a chave continua")


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class NosTitulos(Telas):
    def casa(self):
        self.filme, self.serie = self.por(("filme", 101, "quero"), ("serie", 202, "quero"))

    def ficha(self, i):
        self.pg.click(f"#app [data-a=abrir][data-id='{i}']")
        self.pg.wait_for_selector(".folha .topo-tit")

    def test_a_ficha(self):
        pg = self.abrir()
        self.ficha(self.serie)
        # a temporada e o episódio: o que não gravou volta à caixa
        pg.select_option("#f-temp", "1")
        pg.wait_for_selector("#f-ep option[value='2']", state="attached")
        self.troca["POST titulo"] = "O episódio não gravou."
        pg.select_option("#f-ep", "2")
        self.avisou("O episódio não gravou.")
        self.assertEqual(pg.input_value("#f-temp"), "0", "volta ao que está guardado")
        self.troca.clear()
        pg.click(".folha [data-a=proximo]")
        pg.wait_for_function("() => document.querySelector('#f-ep') && document.querySelector('#f-ep').value === '1'")
        self.desfazer(frase="O episódio não voltou.")
        self.troca["POST titulo"] = "A temporada não gravou."
        pg.select_option("#f-temp", "0")
        self.avisou("A temporada não gravou.")
        self.assertEqual((pg.input_value("#f-temp"), pg.input_value("#f-ep")), ("1", "1"))
        self.troca.clear()
        self.assertEqual({t["id"]: t.get("ep") for t in S.ler()["titulos"]}[self.serie], 1)

    def test_apagar_e_voltar(self):
        pg = self.abrir()
        self.ficha(self.filme)
        pg.click(".folha [data-a=conf]")
        self.recusa(".folha [data-a=apagar]", "titulo")
        pg.click(".folha [data-a=apagar]")
        self.avisou("Apagado.")
        self.desfazer()
        self.assertEqual(len(S.ler()["titulos"]), 1)

    def test_a_situacao_pela_linha(self):
        """Em Mídias, a situação no fim da linha: a escolha que não gravou volta a valer; sem guardar os concluídos, o que terminou
        sai da lista, com o Desfazer."""
        pg = self.abrir(guardado={"odisseia-modo": "lista"})
        pg.click("#nav [data-v=buscar]")
        pg.click(f"#resultado [data-a=sit-rapida][data-id='{self.filme}']")
        pg.wait_for_selector(".folha [data-a=sit][data-v=visto]")
        self.recusa(".folha [data-a=sit][data-v=visto]", "titulo")
        self.assertEqual(S.ler()["titulos"][1]["situacao"], "quero")

    def test_concluido_sem_guardar(self):
        S.mudar_ajustes({"historico": False})
        jogo, = self.por(("jogo", 703, "quero"))
        pg = self.abrir()
        self.ficha(self.serie)
        fim = dict(next(t for t in S.ler()["titulos"] if t["id"] == self.serie))
        self.troca["POST titulo"] = lambda j: j.update(titulo=None, concluidos=[fim])
        pg.click(".folha [data-a=proximo]")
        self.avisou("Mar de Estrelas: concluído e fora da lista.")
        pg.wait_for_selector(".folha", state="detached")
        self.desfazer()
        self.assertTrue(jogo)

    def test_escrever_a_mao(self):
        pg = self.abrir()
        pg.click("#nav .add")
        pg.click(".folha [data-a=add-mao]")
        pg.fill("#mao-nome", "Filme da Ana")
        self.recusa(".folha [data-a=mao-salvar]", "titulo")
        self.assertEqual(pg.input_value("#mao-nome"), "Filme da Ana", "nada se perde")

    def test_por_e_tirar_pelo_marcador(self):
        """O marcador das capas do Adicionar põe e tira; o que o servidor recusa fica como estava."""
        pg = self.abrir()
        pg.click("#nav .add")
        pg.fill("#add-q", "farol")
        bt = ".cartazes .cz:has-text('Farol Distante') [data-a=cz-quero]"
        pg.wait_for_selector(bt)
        self.recusa(bt, "titulo")
        pg.click(bt)
        pg.wait_for_selector(bt + "[aria-pressed=true]")
        self.recusa(bt, "titulo")
        pg.click(bt)
        self.avisou("Farol Distante: fora da lista.")
        self.desfazer()


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class NosOutrosLugares(Telas):
    def casa(self):
        self.filme, self.jogo = self.por(("filme", 101, "visto"), ("jogo", 703, "quero"))

    def test_as_continuacoes(self):
        def saga(j):
            j["ajustes"]["sagas"] = True
            j["sagas"] = [dict(SAGA), dict(SAGA, tipo="jogo", id=702, nome="Torre do Relógio 4", saga="Saga da Torre", capa="torre4", data="2026-10-02"), dict(SAGA, id=108, nome="Sem capa", capa="")]
        with self.pg.expect_request("**/api/img/t_cover_big/torre4.jpg"):  # a capa do jogo vem do IGDB
            self.abrir(saga)
        self.ve("#sagas", "A Grande Viagem 3", "Torre do Relógio 4", "saiu em 02/10/2026", "sai ")
        self.recusa("#sagas [data-a=saga-quero] >> nth=1", "titulo")

    def test_o_aviso_de_que_voltou(self):
        pg = self.abrir(lambda j: j.update(voltou="2026-11-23T08:00:00"))
        self.recusa("#voltou [data-a=entendi]", "dados/entendi")
        pg.click("#voltou [data-a=entendi]")
        pg.wait_for_selector("#voltou", state="detached")

    def test_a_ordem_dos_cartoes(self):
        pg = self.abrir()
        pg.click("#app [data-a=gr-ordem-abrir]")
        chave = ".folha [data-a=gr-mostrar] >> nth=0"
        self.recusa(chave, "ajustes")
        self.assertEqual(pg.get_attribute(chave, "aria-checked"), "true")

    def test_as_pesquisas_da_ia(self):
        S.mudar_ajustes({"novidades": True})
        pg = self.abrir()
        self.ir("pesquisas")
        pg.wait_for_selector("#app [data-a=nov-conferir]")
        self.recusa("#app [data-a=nov-conferir] >> nth=0", "novidades")
        # sem rede: a frase no lugar da lista; a conexão volta, e a lista vem sozinha
        self.troca["novidades"] = SEM_REDE
        pg.click("#nav [data-v=mais]")
        self.ir("pesquisas")
        self.ve("#app", "Sem conexão com o Home Assistant.")
        self.troca.pop("novidades")
        pg.evaluate("dispatchEvent(new Event('online'))")
        pg.wait_for_selector("#app [data-a=nov-conferir]")
        self.nao_ve("#app", "Sem conexão")


if __name__ == "__main__":
    unittest.main()
