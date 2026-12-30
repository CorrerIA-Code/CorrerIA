"""O filtro das ferramentas de cada pergunta (tool_scope.py) com as 25 perguntas de teste (tests/llm/questions.json) e a família de mentira com os nomes
de verdade (tests/llm/family.py): cada pergunta leva as ferramentas que precisa, e nunca todas. E o ia.Agente: traz o app que faltou, pela
ferramenta de trazer ou pelo nome; a continuação leva as ferramentas da resposta anterior; o tamanho de cada rodada fica no info."""
import os
import sys
import unittest
from datetime import datetime

from tests.base import import_server

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ia"))
from tests.llm import family  # noqa: E402
from ai import tool_scope as E  # noqa: E402
from ai import ai_correria as I  # noqa: E402
from services import rounds  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
NOW = datetime(2026, 12, 14, 9, 30)


class FakeAI:
    def __init__(self, *responses):
        self.queue, self.requests = list(responses), []

    def __call__(self, instructions):
        self.requests.append(instructions)
        return self.queue.pop(0)


class TestQuestions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        S = import_server()
        cls.own = [(p[0], lambda a, foot: "ok (teste)") for p in S.TOOL_DEF.own]
        cls.item_list = family.questions()

    def tool_def(self, q=None):
        q = q or {}
        return family.tools(disabled=q.get("desligados", ()), is_offline=q.get("fora_do_ar", ()), own=self.own)

    def test_sao_as_25_com_o_esperado(self):
        self.assertEqual([q["n"] for q in self.item_list], list(range(1, 31)))
        for q in self.item_list:
            self.assertTrue(q["pergunta"] and isinstance(q["apps"], list) and isinstance(q["ferramentas"], list) and q["errado"], q["n"])

    def test_o_filtro_leva_o_que_cada_pergunta_precisa_e_nunca_tudo(self):
        """A guarda principal do filtro: para cada pergunta, as ferramentas esperadas vão na primeira rodada, e não vai tudo."""
        parts = []
        for q in self.item_list:
            if q.get("sem_ia"):
                continue
            with self.subTest(n=q["n"], pergunta=q["pergunta"]):
                tool_def = self.tool_def(q)
                every_one = family.all_from_agent(tool_def)
                hist, attachment, focus = family.build(q, tool_def)
                esc = E.choose(every_one, hist, attachment=attachment, focus=focus)
                self.assertEqual(set(q["ferramentas"]) - esc["ids"], set(), esc["motivo"])
                for a in q["apps"]:
                    self.assertTrue(any(i.split("_", 1)[0] == a for i in esc["ids"]), (a, esc["motivo"]))
                self.assertTrue(esc["filtrou"])
                goes = sum(E.dimension(f) for f in every_one if f["id"] in esc["ids"])
                parts.append(goes / sum(E.dimension(f) for f in every_one))
        self.assertLess(max(parts), 0.6, "nenhuma pergunta leva mais que 60% do catálogo")
        self.assertLess(sum(parts) / len(parts), 0.35, "na média, um terço do catálogo ou menos")

    def test_cada_etapa_das_rondas_leva_as_ferramentas_dela(self):
        """O pedido de cada etapa pronta cita as ferramentas que ela usa («Use resolvia_tarefas»): todas vão, com o app da etapa."""
        tool_def = self.tool_def()
        every_one = family.all_from_agent(tool_def)
        ids = {f["id"] for f in every_one}
        n = 0
        for rid, r in rounds.ROUNDS.items():
            for e in r["etapas"]:
                ped = rounds.request(rid, e["id"], "Sala" if r.get("por_comodo") else "", tool_def.every_one(), 1, 3)
                if not ped:
                    continue
                with self.subTest(ronda=rid, etapa=e["id"]):
                    esc = E.choose(every_one, [{"papel": "eu", "texto": ped}], focus={e["app"]})
                    cited = {m.group(0) for m in E.ID_RE.finditer(ped)} & ids
                    self.assertEqual((cited | ({e["precisa"]} & ids)) - esc["ids"], set())
                    n += 1
        self.assertGreater(n, 20)

    def test_largo_ou_sem_pista_vai_o_resumo_de_cada_app(self):
        every_one = family.all_from_agent(self.tool_def())
        esc = E.choose(every_one, [{"papel": "eu", "texto": "oi, tudo bem?"}])
        self.assertIn("o resumo de cada módulo", esc["motivo"])
        self.assertLessEqual({"gerencia_resumo", "economia_lista", "inventario_resumo", "odisseia_resumo", "memoria_resumo"}, esc["ids"])
        self.assertNotIn("gerencia_lancar", esc["ids"], "nunca tudo")
        self.assertEqual(esc["apps"], set())

    def test_continuacao_e_conversa_de_antes(self):
        every_one = family.all_from_agent(self.tool_def())
        hist = [{"papel": "eu", "texto": "Quais filmes a Ana quer ver?"}, {"papel": "ia", "app": "OdisseIA", "texto": "Dois filmes."},
                {"papel": "eu", "texto": "e o Beto?"}]
        self.assertIn("odisseia", E.choose(every_one, hist)["apps"], "a resposta anterior, pelo nome do app embaixo dela")
        hist[1] = {"papel": "ia", "texto": "Dois filmes."}
        hist[-1]["texto"] = "Tem alguma coisa nova sobre isso que vocês sabem dizer para a gente hoje à noite?"
        esc = E.choose(every_one, hist)
        self.assertIn("conversa: odisseia", esc["motivo"], "sem pista nesta: as mensagens de antes da pessoa")

    def test_as_de_mudar_o_correria_vem_quando_pedidas(self):
        """O núcleo leva as de ler do CorrerIA e a de lembrar; as de mudar o quadro, as rondas e as opções, só quando a pergunta fala delas."""
        every_one = family.all_from_agent(self.tool_def())
        esc = E.choose(every_one, [{"papel": "eu", "texto": "Quanto tenho de saldo?"}])
        self.assertLessEqual({"correria_quadro", "correria_rondas", "correria_lembrar", "correria_indicadores_da_casa"}, esc["ids"])
        self.assertFalse({"correria_mudar_quadro", "correria_editar_ronda", "correria_mudar_opcoes"} & esc["ids"])
        esc = E.choose(every_one, [{"papel": "eu", "texto": "Põe o quadro da energia no bloco de cima"}])
        self.assertIn("correria_mudar_quadro", esc["ids"])
        esc = E.choose(every_one, [{"papel": "eu", "texto": "Use correria_rondas e correria_mudar_opcoes."}])
        self.assertIn("correria_mudar_opcoes", esc["ids"], "citada pelo nome: só ela")
        self.assertNotIn("correria_editar_ronda", esc["ids"])

    def test_catalogo_pequeno_vai_inteiro(self):
        cat = family.test_catalog()
        so = {"resolvia": dict(cat["resolvia"], ferramentas=cat["resolvia"]["ferramentas"][:5])}
        tool_def = family.tools(catalog=so)
        every_one = family.all_from_agent(tool_def)
        esc = E.choose(every_one, [{"papel": "eu", "texto": "oi"}])
        self.assertEqual((esc["filtrou"], esc["ids"]), (False, {f["id"] for f in every_one}))


class TestAgentWithFilter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        S = import_server()
        cls.own = [(p[0], lambda a, foot: "ok (teste)") for p in S.TOOL_DEF.own]

    def agent(self, *responses, **k):
        self.tool_def = family.tools(own=self.own, **k)
        self.ia = FakeAI(*responses)
        return I.Agent(self.tool_def, self.ia, print, do_research=lambda q: "achei (teste)", memories=lambda: [])

    def test_traz_o_app_que_faltou_e_ganha_uma_rodada(self):
        ag = self.agent({"chamar": [{"ferramenta": "gerencia_resumo", "argumentos": {}}]},
                         {"chamar": [{"ferramenta": I.MORE_ID, "argumentos": {"app": "OdisseIA"}}]},
                         {"chamar": [{"ferramenta": I.MORE_ID, "argumentos": {"app": "xadrez"}}]},
                         {"chamar": [{"ferramenta": "odisseia_buscar", "argumentos": {"texto": "Rio Lua"}}]},
                         {"resposta": "A Ana quer ver Rio Lua."})
        info = {}
        r = ag.answer([{"papel": "eu", "texto": "Quanto tenho de saldo? E aquela outra coisa da Ana?"}], ANA, "correria", "CorrerIA", NOW, info=info)
        self.assertEqual(r["resposta"], "A Ana quer ver Rio Lua.")
        p1, _p2, p3, p4, _p5 = self.ia.requests
        self.assertNotIn("odisseia_buscar |", p1, "a OdisseIA não veio na primeira")
        self.assertIn(f"{I.MORE_ID} | lê | CorrerIA: Traz todas as ferramentas de um módulo", p1)
        self.assertIn("chame correria_mais_ferramentas com o módulo", p1)
        self.assertIn("- OdisseIA (filmes, séries, jogos e livros", p1, "os apps de fora vão com o nome e o assunto")
        self.assertIn("Pronto: as ferramentas do OdisseIA estão na lista agora.", p3)
        self.assertIn("odisseia_buscar |", p3)
        self.assertIn("ERRO: esse módulo não está entre os que faltam", p4)
        self.assertEqual(len(info["letras"]), 5, "uma rodada a mais, depois de trazer um app")
        self.assertLess(info["letras"][0], info["letras"][2], "o pedido cresce com o app que veio")
        self.assertEqual([u["ferramenta"] for u in info["usou"]], ["gerencia_resumo", "odisseia_buscar"])
        self.assertIn("OdisseIA", info["apps"])
        self.assertLess(info["ferramentas"], info["todas"])

    def test_chamar_pelo_nome_traz_o_app(self):
        ag = self.agent({"chamar": [{"ferramenta": "memoria_buscar", "argumentos": {"texto": "senha do wi-fi"}}]}, {"resposta": "Está na folha Casa."})
        info = {}
        ag.answer([{"papel": "eu", "texto": "Quanto tenho de saldo?"}], ANA, "correria", "CorrerIA", NOW, info=info)
        self.assertIn(("memoria_buscar", {"texto": "senha do wi-fi"}), self.tool_def.apps.calls, "a chamada vale")
        self.assertIn("memoria_nova_folha |", self.ia.requests[1], "e o app veio inteiro")

    def test_a_continuacao_leva_as_ferramentas_de_antes(self):
        ag = self.agent({"resposta": "R$ 690,10."})
        hist = [{"papel": "eu", "texto": "Estou gastando mais com mercado este mês?"},
                {"papel": "ia", "app": "GerencIA", "texto": "Sim: R$ 812,40.", "usou": [{"ferramenta": "gerencia_comparar_meses", "argumentos": {"mes": "2026-12"}}]},
                {"papel": "eu", "texto": "E no mês passado?"}]
        ag.answer(hist, ANA, "correria", "CorrerIA", NOW)
        p = self.ia.requests[0]
        self.assertIn('IA (GerencIA) [usou: gerencia_comparar_meses {"mes":"2026-12"}]: Sim: R$ 812,40.', p)
        self.assertIn("Numa continuação curta («e no mês passado?», «e a Carla?»", p)
        self.assertIn("gerencia_comparar_meses |", p)
        self.assertIn("Pedido de análise («análise», «como estamos», «o que piorou»", p)
        self.assertIn("chame primeiro correria_indicadores_da_casa", p)

    def test_o_arquivo_lido_traz_as_de_gravar_do_app(self):
        ag = self.agent({"chamar": [{"ferramenta": "economia_ler_arquivo", "argumentos": {"nota": True}}]}, {"resposta": "Li a nota."})
        photo = [{"tipo": "image/jpeg", "nome": "nota.jpg", "b64": "data:image/jpeg;base64,/9j/"}]
        ag.answer([{"papel": "eu", "texto": "Mandei uma foto."}], ANA, "correria", "CorrerIA", NOW, photo="foto JPG", attachment=photo)
        p1, p2 = self.ia.requests
        self.assertNotIn("economia_comprei |", p1)
        self.assertIn("economia_ler_arquivo com nota true", p1, "a regra da nota cita as que vêm depois da leitura")
        self.assertIn("o gasto no gerencia_lancar", p1)
        self.assertIn("economia_comprei |", p2, "leu o arquivo: as de gravar do EconomIA vêm")

    def test_usou_curto(self):
        long_text = {"texto": "x" * 300, "lista": list(range(9)), "sub": {"a": "y" * 90}}
        u = I.used_short([{"ferramenta": "memoria_nova_folha", "argumentos": long_text}, {"ferramenta": "memoria_nova_folha", "argumentos": long_text},
                          {"ferramenta": I.MORE_ID, "argumentos": {"app": "memoria"}}, "lixo", {"ferramenta": ""},
                          {"ferramenta": "a_1", "argumentos": "nao"}, {"ferramenta": "a_2"}, {"ferramenta": "a_3"}, {"ferramenta": "a_4"}])
        self.assertEqual(u[0], {"ferramenta": "memoria_nova_folha", "argumentos": {"texto": "x" * 80, "lista": [0, 1, 2, 3, 4], "sub": {"a": "y" * 80}}})
        self.assertEqual([x["ferramenta"] for x in u], ["memoria_nova_folha", "a_1", "a_2", "a_3"], "sem repetir e sem a de trazer apps, até 4")
        self.assertEqual(u[1]["argumentos"], {})

    def test_app_pedido(self):
        names = {"inventario": "InventarIA", "odisseia": "OdisseIA", "casa": "Casa"}
        still_missing = list(names)
        for request, awaited in (("inventário", "inventario"), ("InventarIA", "inventario"), ("odisseia", "odisseia"), ("Casa", "casa"),
                                 ("xa", None), ("gerencia", None), (3, None)):
            self.assertEqual(I.app_request({"app": request}, still_missing, names), awaited, request)
        self.assertIsNone(I.app_request("nada", still_missing, names))


if __name__ == "__main__":
    unittest.main()
