"""A Conversa com as ferramentas do CorrerIA: o que já foi comprado, a consulta quando a pergunta pede, e a mudança que só acontece com o toque. Casa inventada."""
import unittest

from test_api_routes import RouteList

COFFEE, MILK = "Café Lume", "Leite Aurora"


class ChatTools(RouteList):
    def setUp(self):
        super().setUp()
        self.asked = []
        self.config(lista=[{"produto": COFFEE, "listas": ["s"]}, {"produto": MILK, "listas": ["s"]}], listas=[{"id": "s", "nome": "Semanal", "padrao": True, "comprados": ["leite aurora"]}],
                    opcoes={"listas": True, "usar_ia": True})

    def answers(self, *by_turn):
        left = list(by_turn)

        def ask(task, instructions, usage_info=""):
            self.asked.append(instructions)
            return left.pop(0)
        self.S.call_ai_task = ask

    def chat(self, said):
        return self.S.talk({"mensagens": [{"de": "eu", "texto": said}]})

    def test_ela_sabe_o_que_ja_foi_comprado(self):
        rows = self.S.chat_context("lista").split("\n")
        self.assertIn("já comprado", next(x for x in rows if x.startswith(f"- {MILK}")))
        self.assertNotIn("já comprado", next(x for x in rows if x.startswith(f"- {COFFEE}")))

    def test_por_de_novo_o_que_ja_foi_comprado(self):
        self.answers({"resposta": "Ponho de novo.", "acoes": [{"tipo": "por_na_lista", "produto": "leite aurora"}, {"tipo": "por_na_lista", "produto": COFFEE}]})
        actions = self.chat("Põe o leite de novo")["acoes"]
        self.assertEqual([(a["tipo"], a.get("ferramenta"), a["texto"]) for a in actions], [("ferramenta", "por_na_lista", f"Pôr na lista de novo: {MILK}")], "o café já está lá, por comprar")
        st, r = self.asks("POST", "/api/chat", {"fazer": {"ferramenta": "por_na_lista", "entrada": actions[0]["entrada"]}})
        self.assertEqual((st, r["config"]["listas"][0]["comprados"]), (200, []), r)

    def test_ela_consulta_quando_a_pergunta_pede(self):
        """O gasto do mês não vai junto: a IA pede, e responde com ele. Uma consulta que não existe não é feita."""
        self.S.expense_record(self.S.today_br(), "Mercado Sol", 130, "compra")
        self.answers({"consultar": [{"ferramenta": "indicadores", "entrada": {}}, {"ferramenta": "apagar_tudo", "entrada": {}}, {"ferramenta": "cep", "entrada": {}}]},
                     {"resposta": "Neste mês, R$ 130."})
        self.assertEqual(self.chat("Quanto eu gasto por mês?")["resposta"], "Neste mês, R$ 130.")
        self.assertEqual(len(self.asked), 2)
        self.assertIn("[indicadores]", self.asked[1])
        self.assertIn("130", self.asked[1])
        self.assertNotIn("[apagar_tudo]", self.asked[1])
        self.assertNotIn("[cep]", self.asked[1], "o CEP da casa não sai")

    def test_ela_nao_consulta_para_sempre(self):
        more = {"consultar": [{"ferramenta": "historico_precos", "entrada": {"produto": COFFEE}}]}
        self.answers(more, more, {**more, "resposta": "Não achei."})
        self.assertEqual(self.chat("O café está caro?")["resposta"], "Não achei.")
        self.assertIn("sem consultar mais nada", self.asked[2])

    def test_a_mudanca_so_com_o_toque(self):
        """«São dois cafés»: o botão diz o que vai ser feito, e nada muda antes dele."""
        self.answers({"resposta": "Dois cafés.", "mudancas": [{"ferramenta": "mudar_item", "entrada": {"produto": COFFEE, "quantidade": 2}, "frase": "Café: 2 unidades"},
                                                             {"ferramenta": "nao_existe", "entrada": {}}, {"ferramenta": "lista", "entrada": {}}, "x"]})
        action, = self.chat("São dois cafés")["acoes"]
        self.assertEqual((action["texto"], action["detalhe"].split(": ", 1)[1]), ("Café: 2 unidades", f"produto {COFFEE}; quantidade 2"))
        self.assertNotIn("qtd", self.S.load_config()["lista"][0])
        st, r = self.asks("POST", "/api/chat", {"fazer": action})
        self.assertEqual((st, r["config"]["lista"][0]["qtd"]), (200, 2), r)
        self.assertIn(COFFEE, r["texto"])

    def test_a_mudanca_que_nao_da(self):
        for wrong in ({"ferramenta": "apagar_tudo"}, {"ferramenta": "lista", "entrada": {}}, {"ferramenta": "mudar_item", "entrada": {"produto": "Abacaxi", "quantidade": 2}}):
            st, r = self.asks("POST", "/api/chat", {"fazer": wrong})
            self.assertEqual(st, 400, wrong)
            self.assertTrue(r["erro"], wrong)

    def test_sem_a_ia_nada_e_feito(self):
        self.config(opcoes={"usar_ia": False}, usar_ia=False)
        self.assertEqual(self.asks("POST", "/api/chat", {"fazer": {"ferramenta": "mudar_item", "entrada": {}}})[0], 400)


if __name__ == "__main__":
    unittest.main()
