"""O que a pessoa está escrevendo na Conversa, no Chromium: o envio que falha não o apaga. Conversas inventadas."""
import unittest

from tests.test_screen_states import Base

PHOTO = {"nome": "lista.png", "b64": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="}


class ChatDraft(Base):
    def setUp(self):
        super().setUp()
        self.publish_app()
        self.held, self.sent = [], []

    def chat(self, messages=()):
        """A Conversa com estas mensagens; o que ela envia fica à espera, em self.held."""
        def conversation(route):
            if route.request.method != "POST":
                return route.fulfill(json={"mensagens": list(messages), "pessoa": "Ana", "ola": "", "conversa": "c1"})
            self.sent.append(route.request.post_data_json)
            return self.held.append(route)
        self.open_(before=lambda pg: pg.route("**/api/conversa", conversation))

    def draft(self):
        return self.pg.evaluate("() => { const c = window.CORRERIA_TESTE.S.ch; return [c.texto, c.anexos.map(a => a.nome)]; }")

    def attach(self):
        self.pg.evaluate("a => { const T = window.CORRERIA_TESTE; T.S.ch.anexos = [a]; T.render(); }", PHOTO)

    def finish(self, **answer):
        self.pg.wait_for_function("() => window.CORRERIA_TESTE.S.ch.enviando")
        while not self.held:
            self.pg.wait_for_timeout(20)
        self.held.pop().fulfill(**answer)
        self.pg.wait_for_function("() => !window.CORRERIA_TESTE.S.ch.enviando")

    def test_o_envio_que_falha_nao_apaga_o_que_foi_escrito_enquanto_esperava(self):
        self.chat()
        self.pg.fill("#ch-txt", "Quanto gastei?")
        self.attach()
        self.pg.click('[data-a="ch-enviar"]')
        self.pg.wait_for_function("() => document.querySelector('#ch-txt').value === ''")
        self.pg.fill("#ch-txt", "E no mês passado?")
        self.finish(status=500, json={"erro": "A IA não respondeu."})
        self.assertEqual(self.draft(), ["Quanto gastei?\nE no mês passado?", ["lista.png"]])
        self.assertEqual(self.pg.input_value("#ch-txt"), "Quanto gastei?\nE no mês passado?")
        # sem nada escrito no meio, só a pergunta volta, como sempre
        self.pg.fill("#ch-txt", "Quanto gastei?")
        self.pg.click('[data-a="ch-enviar"]')
        self.finish(status=500, json={"erro": "A IA não respondeu."})
        self.assertEqual(self.draft(), ["Quanto gastei?", ["lista.png"]])


if __name__ == "__main__":
    unittest.main()
