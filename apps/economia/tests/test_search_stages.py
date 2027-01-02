"""A busca é gravada por etapa: a cota da IA que acaba no meio, ou o módulo que reinicia, não leva o que já tinha vindo. Lojas inventadas, sem internet."""
import importlib
import unittest

from test_run_corners import RunHouse, shop


class Stages(RunHouse):
    def setUp(self):
        self.Q = importlib.import_module("search.queue")
        self.release = self.Q._release  # a casa de teste troca por uma que não faz nada
        super().setUp()
        self.swap(self.R.time, "sleep", lambda s: None)
        self.swap(self.R.search_prompts, "online_via_ai", lambda cfg: True)
        self.swap(self.R.options, "option", lambda name, cfg=None: False)

    def answers(self, *by_turn):
        """A IA responde a cada categoria por vez; um erro na lista é levantado."""
        left, self.asked = list(by_turn), 0

        def ask(*a, **k):
            self.asked += 1
            r = left.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        self.swap(self.R.requests, "call_ai_task", ask)

    def kept(self):
        found = self.S.read_json(self.S.OFFERS, {})
        return sorted(o["produto"] for c in found.get("categorias") or [] for o in c.get("ofertas") or [])

    def page(self, product, store="Sol"):
        return {"lojas": [shop(store, 1)], "ofertas": [{"rede": f"Mercado {store}", "produto": product, "preco": 20}], "lista": []}

    def test_a_cota_que_acaba_no_meio(self):
        """Os mercados ficam, as farmácias seguem com o de antes, e a IA não é perguntada de novo à toa."""
        quota = self.R.settings.QuotaError
        self.answers(self.page("Arroz"), quota(), quota())
        state = self.run_it(True, categorias=["mercados", "farmacias", "petshops"])
        self.assertEqual((state["erro"], self.kept(), self.asked), (None, ["Arroz"], 3))
        self.assertIn("Farmácias: A IA chegou ao limite de uso por agora.", state["avisos"][0])
        self.assertIn("Pet shops: A IA chegou ao limite de uso por agora.", state["avisos"][0])

    def test_cada_etapa_ja_fica_gravada(self):
        seen = []
        ask = self.page("Arroz")

        def second(*a, **k):
            seen.append(self.kept())
            return ask if len(seen) == 1 else self.page("Ração", "Lua")
        self.swap(self.R.requests, "call_ai_task", second)
        self.run_it(True, categorias=["mercados", "petshops"])
        self.assertEqual(seen, [[], ["Arroz"]], "ao perguntar dos pet shops, os mercados já estavam no disco")

    def test_o_modulo_que_reinicia_no_meio(self):
        """A tela diz que a busca parou, e não Ofertas atualizadas; a que terminou não deixa nada."""
        with self.Q.state.lock:
            self.Q._occupy("tudo")
        self.R.state.SEARCH.update(rodando=False, erro=None)  # o processo novo
        self.Q.tell_it_stopped()
        self.assertEqual(self.R.state.SEARCH["erro"], self.Q.STOPPED)
        self.R.state.SEARCH.update(erro=None)
        self.Q.tell_it_stopped()
        self.assertIsNone(self.R.state.SEARCH["erro"], "dito uma vez")
        with self.Q.state.lock:
            self.Q._occupy("tudo")
        self.release(self.R.state.SEARCH["vez"])
        self.Q.tell_it_stopped()
        self.assertIsNone(self.R.state.SEARCH["erro"])


if __name__ == "__main__":
    unittest.main()
