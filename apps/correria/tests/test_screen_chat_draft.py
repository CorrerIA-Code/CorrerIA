"""O que a pessoa está escrevendo na Conversa, no Chromium: o envio que falha e o toque num botão não o apagam. Conversas inventadas."""
import unittest
from datetime import datetime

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

    def test_o_toque_num_botao_deixa_o_que_esta_escrito(self):
        """O Sim, o Não, o Desfazer e o «É para o …» respondem à última mensagem: o rascunho e os anexos à espera ficam na caixa. A pergunta pronta leva
        os anexos, e o rascunho fica."""
        now = datetime.now().isoformat(timespec="seconds")
        last = {"papel": "ia", "texto": "Certo.", "em": now, "app": "GerencIA", "app_id": "_ia"}
        cases = (("ch-resp", {"confirmar": True, "mudanca": "1a2b"}, "Sim", {"mudanca": "1a2b"}),
                 ("ch-desfazer", {"desfazer": True}, "Desfazer", {"desfazer": True}),
                 ("ch-para", {"outros": [{"app": "economia", "nome": "EconomIA"}]}, "É para o EconomIA.", {"para": "economia"}))
        for action, extra, text, body in cases:
            with self.subTest(action=action):
                self.chat([{"papel": "eu", "texto": "lança a feira", "em": now}, {**last, **extra}])
                self.pg.wait_for_selector(f'[data-a="{action}"]')
                self.pg.fill("#ch-txt", "lembrar de comprar ração")
                self.attach()
                self.pg.locator(f'[data-a="{action}"]').last.click()
                self.finish(json={"mensagens": [dict(last, texto="Feito!")], "conversa": "c1"})
                self.assertEqual({k: v for k, v in self.sent.pop().items() if k != "pedido"}, {"texto": text, **body})
                self.assertEqual(self.draft(), ["lembrar de comprar ração", ["lista.png"]])
        self.chat()
        self.pg.wait_for_selector('.chip[data-a="ch-sug"]')
        self.pg.fill("#ch-txt", "lembrar de comprar ração")
        self.attach()
        question = self.pg.get_attribute('.chip[data-a="ch-sug"]', "data-v")
        self.pg.evaluate("() => document.querySelector('.chip[data-a=ch-sug]').click()")
        self.finish(status=500, json={"erro": "A IA não respondeu."})
        sent = self.sent.pop()
        self.assertEqual([sent["texto"], sent["anexo"]["nome"]], [question, "lista.png"])
        self.assertEqual(self.draft(), ["lembrar de comprar ração", ["lista.png"]], "falhou: o rascunho não troca pela pergunta, que continua nos botões")

    def test_abrir_outra_conversa_mantem_os_anexos(self):
        """Trocar de conversa mantém o texto e os anexos à espera; começar uma nova limpa os dois."""
        now = datetime.now().isoformat(timespec="seconds")
        convs = [{"id": "c1", "titulo": "Compras", "em": now}, {"id": "c2", "titulo": "Contas", "em": now}]
        other = {"mensagens": [{"papel": "eu", "texto": "oi", "em": now}], "pessoa": "Ana", "ola": "", "conversa": "c2", "conversas": convs}
        fresh = {"mensagens": [], "pessoa": "Ana", "ola": "", "conversa": None, "conversas": convs}

        def setup(pg):
            self.answer("**/api/conversa", {"mensagens": [], "pessoa": "Ana", "ola": "", "conversa": "c1"}, pg)
            self.answer("**/api/conversas*", {"conversas": convs}, pg)
            self.api("**/api/conversa/abrir", post=other, pg=pg)
            self.api("**/api/conversa/nova", post=fresh, pg=pg)

        self.open_(before=setup)
        self.pg.fill("#ch-txt", "manda para a outra")
        self.attach()
        self.pg.click('[data-a="conversas"]')
        self.pg.wait_for_selector('[data-a="conv-abrir"][data-v="c2"]')
        self.pg.click('[data-a="conv-abrir"][data-v="c2"]')
        self.pg.wait_for_function("() => window.CORRERIA_TESTE.S.ch.conversa === 'c2'")
        self.assertEqual(self.draft(), ["manda para a outra", ["lista.png"]])
        self.assertEqual(self.pg.locator(".ch-prev").count(), 1)
        self.pg.click('[data-a="ch-nova"]')
        self.pg.wait_for_function("() => window.CORRERIA_TESTE.S.ch.conversa === null")
        self.assertEqual(self.draft(), ["", []])


if __name__ == "__main__":
    unittest.main()
