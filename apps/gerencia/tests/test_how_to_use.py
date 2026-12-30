"""No servidor: a pergunta de como usar o app leva à IA os trechos do manual (o DOCS.md) e o que está ligado, a mensagem guarda as telas que a
resposta diz, e a ferramenta como_usar diz o mesmo ao CorrerIA. A busca no manual está em test_manual.py e o Abrir, em test_screen_how_to_use.py.
Dados inventados."""
import json
import unittest

from tests import test_chat as TC
from tests.test_chat import S, data

FLOW = ["Mais", "Configurações", "Opções", "Fluxo de caixa"]
QUESTION = "Como faço para dividir um gasto?"


class InConversation(unittest.TestCase):
    setUp, tearDown, request = TC.TestSendRealAI.setUp, TC.TestSendRealAI.tearDown, TC.TestSendRealAI.request

    def answers(self, text):
        self.resp = (200, {"service_response": {"data": {"resposta": text}}})

    def test_so_a_pergunta_de_como_usar_leva_o_manual(self):
        self.answers("Ligue **Dividir gastos** em Mais › Configurações › Opções › Fluxo de caixa.")
        ia = S.chat_send({"texto": QUESTION})["mensagens"][-1]
        self.assertEqual([list(c) for c in ia["caminhos"]], [FLOW])
        self.assertEqual(S.chat_state()["mensagens"][-1]["caminhos"], [FLOW], "ficam na conversa guardada")
        p = self.request()["instructions"]
        self.assertIn("responda só com o que o manual do GerencIA diz", p)
        self.assertIn("**Dividir gastos**: vem desligado", p)
        self.assertRegex(p, r'O que está ligado agora: \{"Usar IA":true,.*"Dividir gastos":false')
        ia = S.chat_send({"texto": "Quanto gastei com mercado este mês?"})["mensagens"][-1]
        self.assertNotIn("caminhos", ia)
        self.assertNotIn("Manual do GerencIA", self.request()["instructions"], "a pergunta dos dados não gasta nada a mais")

    def test_pela_conversa_do_correria(self):
        """O caminho de reserva (sem o Claude e o Gemini de lá): a IA daqui também responde pelo manual."""
        self.answers("Ligue em Mais › Configurações › Opções › Fluxo de caixa.")
        S.correria_conversation({"texto": QUESTION, "pessoa": {"nome": "Ana"}, "canal": "correria"})
        self.assertIn("Manual do GerencIA:\n[", self.request()["instructions"])
        S.correria_conversation({"texto": "Quanto gastei este mês?", "pessoa": {"nome": "Ana"}})
        self.assertNotIn("Manual do GerencIA", self.request()["instructions"])


class Simulated(unittest.TestCase):
    setUp, tearDown = TC.TestSendSimulated.setUp, TC.TestSendSimulated.tearDown

    def test_a_tela_ou_nao_achei(self):
        ia = S.chat_send({"texto": QUESTION})["mensagens"][-1]
        self.assertEqual((ia["texto"], ia["caminhos"]), ("Fica em Mais › Configurações › Opções › Fluxo de caixa.", [FLOW]))
        ia = S.chat_send({"texto": "Como faço para pilotar um submarino?"})["mensagens"][-1]
        self.assertEqual((ia["texto"], "caminhos" in ia), ("Não achei isso no manual do GerencIA.", False))


class TheTool(unittest.TestCase):
    def setUp(self):
        S.save(data(), version=False)

    def test_diz_o_manual_as_telas_e_o_que_esta_ligado(self):
        txt = S.use_tool({"nome": "como_usar", "argumentos": {"pergunta": "dividir um gasto"}, "cliente": "CorrerIA"})["texto"]
        self.assertIn("\nTelas: Mais › Configurações › Opções › Fluxo de caixa", txt)
        self.assertIn('\nO que está ligado agora: {"Usar IA":true', txt)
        self.assertEqual(S.CORRERIA_USAGE["ultimo"]["nome"], "como_usar")
        for a in ({"pergunta": " "}, {}):
            with self.assertRaises(S.ToolError) as e:
                S.use_tool({"nome": "como_usar", "argumentos": a})
            self.assertEqual(str(e.exception), "pergunta: o que a pessoa quer saber fazer no GerencIA.")

    def test_numbers_of_the_tables(self):
        """O manual manda olhar em Tabelas; a IA que responde por ele recebe o número de lá."""
        ask = lambda q: S.use_tool({"nome": "como_usar", "argumentos": {"pergunta": q}, "cliente": "CorrerIA"})["texto"]  # noqa: E731
        self.assertRegex(ask("qual o limite da educação no imposto de renda"), r"Os números de hoje, das tabelas que o manual cita: .*a educação abate até R\$\s?[\d.]+,\d\d por pessoa no ano")
        self.assertRegex(ask("quanto a LCI paga de imposto de renda"), r"LCI, LCA, CRI e CRA: .*aplicado a partir de 01/01/2027")
        self.assertNotIn("Os números de hoje", ask("dividir um gasto"))
        self.assertRegex(S.tables.numbers_for_ai(), r"Reembolso do plano de saúde: \d+ dias\. IOF da compra no exterior: [\d,]+%\.")

    def test_o_que_esta_ligado(self):
        """Cada chave com o nome da tela: a que tem o ajuste desligado, desligada; a que não tem o ajuste, como começa (ligada)."""
        d = S.load()
        for k in ("ia", "dividir", "email"):
            d["ajustes"][k] = k == "dividir"
        d["ajustes"].pop("prever_dia", None)
        turns_on = json.loads(S.what_is_enabled(d))
        self.assertEqual([turns_on[n] for n in ("Usar IA", "Dividir gastos", "Faturas por e-mail", "Prever o dia a dia", "Conta de luz", "Cotações da B3")], [False, True, False, True, False, False])
        self.assertEqual({k for _, k in S.SCREEN_KEYS} - set(S.DEFAULT_SETTINGS), {"prever_dia"}, "o ajuste de cada uma existe")


if __name__ == "__main__":
    unittest.main()
