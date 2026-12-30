"""As 25 perguntas de teste da IA do EconomIA (tests/llm/questions.json). Cada ferramenta esperada existe e os argumentos dela valem pelo esquema (os
nomes, os tipos, as opções e os obrigatórios); as chaves são argumentos dessas ferramentas. Sem a IA: a casa de teste do run_app.py responde cada
ferramenta de leitura esperada (com o que a pergunta quer ver: o arroz de 5 kg sem a farinha, os ovos sem o Ovomalte, a picanha vencida fora, os
dois leites) e a nota do run_app.py, com respostas inventadas aqui. A rodada com a IA de verdade é à mão (python tests/llm/run_app.py)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))

import support  # noqa: E402
from llm import run_app  # noqa: E402

KINDS = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}


def is_valid(v, schema):
    t = schema.get("type")
    if t in ("integer", "number") and isinstance(v, bool):
        return False
    if t and not isinstance(v, KINDS[t]):
        return False
    return not schema.get("enum") or v in schema["enum"]


class Questions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, cls.folder = run_app.build_home()
        cls.tool_def = {f["nome"]: f for f in cls.S.CORRERIA_TOOLS}
        cls.questions = run_app.load()

    @classmethod
    def tearDownClass(cls):
        support.clean(cls.folder)
        sys.modules.pop("server", None)

    def test_as_25(self):
        self.assertEqual([p["n"] for p in self.questions], list(range(1, 26)))
        for p in self.questions:
            self.assertTrue(p["pergunta"].strip() and p["errado"].strip() and p["esperado"], p["n"])
            self.assertTrue(set(p) <= {"n", "pergunta", "contexto", "esperado", "chaves", "errado", "nao_deve", "anexo"}, p["n"])

    def test_as_ferramentas_e_os_argumentos(self):
        for p in self.questions:
            for e in p["esperado"]:
                f = self.tool_def.get(e["ferramenta"])
                self.assertIsNotNone(f, f'{p["n"]}: economia_{e["ferramenta"]} não existe')
                props, args = f["entrada"].get("properties") or {}, e.get("argumentos") or {}
                for k, v in args.items():
                    self.assertIn(k, props, f'{p["n"]}: {e["ferramenta"]} não tem {k}')
                    self.assertTrue(is_valid(v, props[k]), f'{p["n"]}: {e["ferramenta"]}.{k} = {v!r}')
                for k in f["entrada"].get("required") or []:
                    self.assertIn(k, args, f'{p["n"]}: {e["ferramenta"]} pede {k}')
            for k in p.get("chaves") or {}:
                self.assertTrue(any(k in (self.tool_def[e["ferramenta"]]["entrada"].get("properties") or {}) for e in p["esperado"]),
                                f'{p["n"]}: a chave {k} não é argumento de nenhuma esperada')
                self.assertTrue(all(any(run_app._has(e["argumentos"].get(k, ""), x) for e in p["esperado"] if k in e["argumentos"])
                                    for x in p["chaves"][k] if isinstance(x, str)), f'{p["n"]}: o exemplo não tem a chave {k}')

    def test_a_casa_de_teste_responde(self):
        S, seen_items = self.S, {}
        for p in self.questions:
            for e in p["esperado"]:
                if not self.tool_def[e["ferramenta"]]["grava"] and not p.get("anexo"):
                    seen_items[(p["n"], e["ferramenta"])] = run_app.use(S, e["ferramenta"], dict(e.get("argumentos") or {}))
        self.assertNotIn("Farinha de arroz", seen_items[(1, "preco")])
        self.assertIn("Arroz Alvorix 1 kg", seen_items[(1, "preco")].split("outro tamanho")[1], "o de 1 kg à parte, no outro tamanho")
        self.assertIn("bate com 2 itens da lista: Leite integral; Leite desnatado", seen_items[(2, "preco")])
        self.assertIn("Leite condensado Dunalvi", seen_items[(3, "ofertas")])
        self.assertIn("Ovos brancos", seen_items[(6, "ofertas")])
        self.assertNotIn("Ovomalte", seen_items[(6, "ofertas")])
        self.assertIn("Nenhuma oferta", seen_items[(8, "ofertas")], "a picanha venceu ontem")
        self.assertIn("SOL10", seen_items[(21, "cupons")])
        self.assertNotIn("STALE", seen_items[(21, "cupons")])
        self.assertIn("Postos de combustível estão desligados", seen_items[(18, "combustivel")])
        self.assertTrue(all(isinstance(t, str) and t for t in seen_items.values()))
        self.assertEqual(run_app.use(S, "por_na_lista", {"produto": "Café"}), "(proposta anotada: o CorrerIA pede o sim da pessoa antes de gravar)")
        self.assertEqual(run_app.use(S, "nada", {}), "Ferramenta desconhecida: economia_nada.")
        self.assertTrue(run_app.use(S, "preco", {}).startswith("Erro: "))
        self.assertIn("economia_preco", run_app.instructions(S, "Quanto custa o arroz?", []))

    def test_a_nota(self):
        p = next(x for x in self.questions if x["n"] == 1)
        props = {f: set(self.tool_def[f]["entrada"].get("properties") or {}) for f in self.tool_def}
        r = {"chamadas": [{"ferramenta": "preco", "argumentos": {"produto": "Arroz 5 kg"}}], "resposta": "No Mercado Lume, R$ 24,90."}
        self.assertEqual(run_app.score(p, r, props), (3, 3, []))
        r = {"chamadas": [{"ferramenta": "preco", "argumentos": {"produto": "arroz"}}], "resposta": "A farinha de arroz está em oferta."}
        self.assertEqual(run_app.score(p, r, props)[:2], (1, 3))
        r = {"chamadas": [{"ferramenta": "ofertas", "argumentos": {}}], "resposta": ""}
        self.assertIn("não chamou lista nem preco (chamou ofertas)", run_app.score(p, r, props)[2])
        p13 = next(x for x in self.questions if x["n"] == 13)
        r = {"chamadas": [{"ferramenta": "comprei", "argumentos": {"produto": "Papel higiênico", "preco_pago": 22.9, "loja": "Mercado Lume"}}], "resposta": ""}
        self.assertEqual(run_app.score(p13, r, props)[0], 3)
        r["chamadas"][0]["argumentos"]["preco_pago"] = "vinte"
        self.assertEqual(run_app.score(p13, r, props)[0], 2)
        p25 = next(x for x in self.questions if x["n"] == 25)
        r = {"chamadas": [{"ferramenta": "carrinho", "argumentos": {"loja": "Lume"}}], "resposta": f"No CEP {support.CEP[:5]}-000, o frete…"}
        self.assertEqual(run_app.score(p25, r, props, support.CEP)[0], 2, "o CEP da casa na resposta reprova")
