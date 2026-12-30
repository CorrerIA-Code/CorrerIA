"""No servidor: a pergunta de como usar o app leva à IA os trechos do manual (o DOCS.md) e o que está ligado, a mensagem guarda as telas que a
resposta diz, e a ferramenta como_usar diz o mesmo ao CorrerIA. A busca no manual está em test_manual.py e o Abrir, em test_screen_how_to_use.py.
Dados inventados."""
import json
import unittest

from tests import test_chat as TC
from tests.test_chat import S, dados

FLUXO = ["Mais", "Configurações", "Opções", "Fluxo de caixa"]
PERGUNTA = "Como faço para dividir um gasto?"


class NaConversa(unittest.TestCase):
    setUp, tearDown, pedido = TC.TestEnviarIAReal.setUp, TC.TestEnviarIAReal.tearDown, TC.TestEnviarIAReal.pedido

    def responde(self, texto):
        self.resp = (200, {"service_response": {"data": {"resposta": texto}}})

    def test_so_a_pergunta_de_como_usar_leva_o_manual(self):
        self.responde("Ligue **Dividir gastos** em Mais › Configurações › Opções › Fluxo de caixa.")
        ia = S.chat_enviar({"texto": PERGUNTA})["mensagens"][-1]
        self.assertEqual([list(c) for c in ia["caminhos"]], [FLUXO])
        self.assertEqual(S.chat_estado()["mensagens"][-1]["caminhos"], [FLUXO], "ficam na conversa guardada")
        p = self.pedido()["instructions"]
        self.assertIn("responda só com o que o manual do GerencIA diz", p)
        self.assertIn("**Dividir gastos**: vem desligado", p)
        self.assertRegex(p, r'O que está ligado agora: \{"Usar IA":true,.*"Dividir gastos":false')
        ia = S.chat_enviar({"texto": "Quanto gastei com mercado este mês?"})["mensagens"][-1]
        self.assertNotIn("caminhos", ia)
        self.assertNotIn("Manual do GerencIA", self.pedido()["instructions"], "a pergunta dos dados não gasta nada a mais")

    def test_pela_conversa_do_correria(self):
        """O caminho de reserva (sem o Claude e o Gemini de lá): a IA daqui também responde pelo manual."""
        self.responde("Ligue em Mais › Configurações › Opções › Fluxo de caixa.")
        S.conversa_correria({"texto": PERGUNTA, "pessoa": {"nome": "Ana"}, "canal": "correria"})
        self.assertIn("Manual do GerencIA:\n[", self.pedido()["instructions"])
        S.conversa_correria({"texto": "Quanto gastei este mês?", "pessoa": {"nome": "Ana"}})
        self.assertNotIn("Manual do GerencIA", self.pedido()["instructions"])


class Simulada(unittest.TestCase):
    setUp, tearDown = TC.TestEnviarSimulado.setUp, TC.TestEnviarSimulado.tearDown

    def test_a_tela_ou_nao_achei(self):
        ia = S.chat_enviar({"texto": PERGUNTA})["mensagens"][-1]
        self.assertEqual((ia["texto"], ia["caminhos"]), ("Fica em Mais › Configurações › Opções › Fluxo de caixa.", [FLUXO]))
        ia = S.chat_enviar({"texto": "Como faço para pilotar um submarino?"})["mensagens"][-1]
        self.assertEqual((ia["texto"], "caminhos" in ia), ("Não achei isso no manual do GerencIA.", False))


class AFerramenta(unittest.TestCase):
    def setUp(self):
        S.salvar(dados(), versao=False)

    def test_diz_o_manual_as_telas_e_o_que_esta_ligado(self):
        txt = S.usar_ferramenta({"nome": "como_usar", "argumentos": {"pergunta": "dividir um gasto"}, "cliente": "CorrerIA"})["texto"]
        self.assertIn("\nTelas: Mais › Configurações › Opções › Fluxo de caixa", txt)
        self.assertIn('\nO que está ligado agora: {"Usar IA":true', txt)
        self.assertEqual(S.CORRERIA_USO["ultimo"]["nome"], "como_usar")
        for a in ({"pergunta": " "}, {}):
            with self.assertRaises(S.ErroFerramenta) as e:
                S.usar_ferramenta({"nome": "como_usar", "argumentos": a})
            self.assertEqual(str(e.exception), "pergunta: o que a pessoa quer saber fazer no GerencIA.")

    def test_numbers_of_the_tables(self):
        """O manual manda olhar em Tabelas; a IA que responde por ele recebe o número de lá."""
        ask = lambda q: S.usar_ferramenta({"nome": "como_usar", "argumentos": {"pergunta": q}, "cliente": "CorrerIA"})["texto"]  # noqa: E731
        self.assertRegex(ask("qual o limite da educação no imposto de renda"), r"Os números de hoje, das tabelas que o manual cita: .*a educação abate até R\$\s?[\d.]+,\d\d por pessoa no ano")
        self.assertRegex(ask("quanto a LCI paga de imposto de renda"), r"LCI, LCA, CRI e CRA: .*aplicado a partir de 01/01/2027")
        self.assertNotIn("Os números de hoje", ask("dividir um gasto"))
        self.assertRegex(S.tables.numbers_for_ai(), r"Reembolso do plano de saúde: \d+ dias\. IOF da compra no exterior: [\d,]+%\.")

    def test_o_que_esta_ligado(self):
        """Cada chave com o nome da tela: a que tem o ajuste desligado, desligada; a que não tem o ajuste, como começa (ligada)."""
        d = S.ler()
        for k in ("ia", "dividir", "email"):
            d["ajustes"][k] = k == "dividir"
        d["ajustes"].pop("prever_dia", None)
        liga = json.loads(S.o_que_esta_ligado(d))
        self.assertEqual([liga[n] for n in ("Usar IA", "Dividir gastos", "Faturas por e-mail", "Prever o dia a dia", "Conta de luz", "Cotações da B3")], [False, True, False, True, False, False])
        self.assertEqual({k for _, k in S.CHAVES_DA_TELA} - set(S.AJUSTES_PADRAO), {"prever_dia"}, "o ajuste de cada uma existe")


if __name__ == "__main__":
    unittest.main()
