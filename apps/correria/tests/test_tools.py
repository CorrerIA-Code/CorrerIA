"""ferramentas.py: as ferramentas de todos os apps juntas, com o app na frente do nome; um app que só responde com a IA
dele vira <app>_perguntar. Apps de mentira (FakeApp)."""
import json
import os
import socket
import time
import unittest
import unittest.mock as mock

from tests.base import FakeApp, FakeServer, temp_folder, screen_source
from integrations import apps as A
from ai import tools_correria as F


class TestTools(unittest.TestCase):
    def setUp(self):
        self.share = temp_folder(self)
        self.f = F.Tools(A.Apps(self.share, print, cache=0), print)
        self.cron = FakeApp("CronologIA")
        self.addCleanup(self.cron.close)
        self.cron.publish(self.share, "cronologia")

    def test_todas_com_o_app_na_frente(self):
        ids = [x["id"] for x in self.f.every_one()]
        self.assertEqual(ids, ["cronologia_resumo", "cronologia_lancar", "cronologia_apagar"])
        rows = self.f.instructions().split("\n")
        self.assertEqual(rows[0], "- CronologIA (um assunto): CronologIA: dicas.")
        # O contexto todo da família: os que estão com a integração desligada (com o assunto) e o que dizer deles
        self.assertEqual(len(rows), 4)
        self.assertTrue(rows[1].startswith("Módulos com a integração desligada (você não vê nem muda os dados deles): EconomIA (compras da casa:"), rows[1])
        for name in ("GerencIA (finanças da casa:", "InventarIA (inventário da casa:", "MemorIA (anotações em blocos", "ResolvIA (listas de tarefas da casa:"):
            self.assertIn(name, rows[1])
        self.assertNotIn("CronologIA (", rows[1], "o ligado não está entre os desligados")
        self.assertIn("diga que a integração dele com o CorrerIA está desligada e que ela liga no próprio módulo, em Mais › Configurações › Integrações › CorrerIA. Não procure isso nos outros módulos.", rows[1])
        self.assertIn("O nome de um módulo na pergunta, mesmo em minúsculas, sem acento ou pela metade (resolvia, memória", rows[2])
        self.assertIn('Para "o que tem no <app>", comece pela ferramenta de resumo ou de lista dele.', rows[2])
        # Quem procura é a IA: nada de "sugiro verificar no InventarIA"
        self.assertTrue(rows[3].startswith("Quem procura é você: nunca diga para a pessoa verificar, conferir ou procurar num módulo que está ligado."), rows[3])
        self.assertIn("é do inventário: busque lá", rows[3])
        self.assertIn("Só diga que não achou depois de procurar, e diga onde procurou.", rows[3])

    def test_1_43_pergunta_de_decisao_cruza_os_apps(self):
        """Com dois apps ou mais para cruzar, a instrução manda ler cada um antes de responder a um «posso comprar…?»."""
        self.assertEqual(self.f.cross_match(), "", "um app só: nada a cruzar")
        self.assertNotIn("Pergunta de decisão", self.f.instructions())
        tool_def = lambda n: {"nome": n, "titulo": n, "descricao": n, "entrada": {"type": "object", "properties": {}}, "grava": False, "apaga": False}  # noqa: E731
        for app, name, item_list in (("gerencia", "GerencIA", ["resumo", "previsao_mes", "lancar"]), ("inventario", "InventarIA", ["buscar_itens"])):
            a = FakeApp(name, tools=[tool_def(n) for n in item_list])
            self.addCleanup(a.close)
            a.publish(self.share, app)
        t = self.f.cross_match()
        self.assertIn("gerencia_resumo (o saldo em caixa e o que há investido); gerencia_previsao_mes (o gasto previsto no mês contra a média); "
                      "inventario_buscar_itens (se a casa já tem um igual ou parecido (e a garantia dele))", t)
        self.assertNotIn("economia_historico_precos", t, "só as ferramentas que existem")
        self.assertIn("primeiro a conclusão", t)
        self.assertTrue(self.f.instructions().endswith(t))

    def test_instrucoes_um_app_ligado_que_nao_responde(self):
        self.cron.key = "outra"  # o app recusa a chave
        self.f.apps._tool_def.clear()
        t = self.f.instructions()
        self.assertIn("Ligados, mas sem responder agora (se perguntarem por eles, diga isso): CronologIA.", t)
        self.assertNotIn("- CronologIA", t)

    def test_instrucoes_sem_nenhum_app_ligado(self):
        import shutil
        shutil.rmtree(self.share + "/cronologia")
        t = self.f.instructions()
        self.assertTrue(t.startswith("Módulos com a integração desligada"), t[:80])
        self.assertIn("CronologIA (agenda da família:", t)
        self.assertEqual(F.Tools(type("SemFamilia", (), {"item_list": lambda s: []})(), print).instructions(), "", "uns apps de teste sem a família: nada")

    def test_app_so_com_a_ia_dele_vira_perguntar(self):
        g = FakeServer({"/api/integracao/conversa": lambda h, c: (200, {"resposta": f"Resposta: {c['texto']} ({c['canal']})"})})
        self.addCleanup(g.close)
        os.makedirs(os.path.join(self.share, "gerencia"))
        with open(os.path.join(self.share, "gerencia", "correria.json"), "w") as fh:
            json.dump({"app": "gerencia", "nome": "GerencIA", "assunto": "finanças", "rota": "/api/integracao/conversa", "url": g.url, "chave": "k" * 30}, fh)
        every_one = self.f.every_one()
        p = self.f.find("gerencia_perguntar", every_one)
        self.assertEqual((p["grava"], p["entrada"]["required"]), (False, ["pergunta"]))
        self.assertEqual(self.f.use(p, {"pergunta": "Quanto gastei?"}, {"nome": "Ana"}, "Claude"), ("Resposta: Quanto gastei? (correria)", False))
        self.assertIn("- GerencIA (finanças)", self.f.instructions())

    def test_usar_e_erros(self):
        post_entry = self.f.find("cronologia_lancar")
        self.assertEqual(self.f.use(post_entry, {"descricao": "X"}, {}, "Claude"), ("Falta o valor.", True))
        _text, error = self.f.use(post_entry, {"descricao": "X", "valor": 2}, {}, "Claude")
        self.assertFalse(error)
        self.assertIsNone(self.f.find("cronologia_sacar"))
        self.cron.close()
        self.assertEqual(len(self.f.every_one()), 3, "a lista fica guardada por um minuto")
        self.assertEqual(self.f.use(post_entry, {"valor": 1}, {}, "Claude")[1], True, "mas chamar dá erro")
        self.f.apps._tool_def.clear()
        self.assertEqual(self.f.every_one(), [], "o app fora do ar sai da lista")
        self.assertIn("cronologia", self.f.errors)

    def stuck(self, app, name, with_ip=False):
        """Um app que aceita a ligação e nunca responde; .conta: quantas ligações chegaram."""
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.listen(20)
        self.addCleanup(s.close)
        url = f"http://127.0.0.1:{s.getsockname()[1]}"
        os.makedirs(os.path.join(self.share, app))
        with open(os.path.join(self.share, app, "correria.json"), "w", encoding="utf-8") as f:
            json.dump({"app": app, "nome": name, "url": url, "chave": "k" * 30, "ferramentas": "/api/integracao/ferramentas", **({"ip_url": url} if with_ip else {})}, f)

    def test_um_app_travado_nao_segura_os_outros(self):
        """Cada leitura esperava 15 s por app travado, um depois do outro, e de novo a cada pedido."""
        self.stuck("economia", "EconomIA", with_ip=True)
        self.stuck("inventario", "InventarIA")
        self.stuck("resolvia", "ResolvIA")
        with mock.patch.object(A, "LIST_WAIT", 1):
            t = time.time()
            self.assertEqual([x["id"] for x in self.f.every_one()], ["cronologia_resumo", "cronologia_lancar", "cronologia_apagar"], "o que responde, na hora")
            self.assertLess(time.time() - t, 2.5, "os três ao mesmo tempo (e o IP não é a mesma espera de novo)")
            self.assertEqual(self.f.errors, {"economia": "O EconomIA não respondeu agora.", "inventario": "O InventarIA não respondeu agora.", "resolvia": "O ResolvIA não respondeu agora."})
            t = time.time()
            self.assertEqual(len(self.f.every_one()), 3)
            self.assertIn("Ligados, mas sem responder agora (se perguntarem por eles, diga isso): EconomIA, InventarIA, ResolvIA.", self.f.instructions())
            self.assertLess(time.time() - t, .7, "a falha fica guardada: quem pergunta de novo não espera")
            # um minuto depois, pergunta de novo: o EconomIA já responde
            echo = FakeApp("EconomIA", key="k" * 30)
            self.addCleanup(echo.close)
            app = next(a for a in self.f.apps.item_list() if a["app"] == "economia")
            self.f.apps._failures["economia"] = (time.time() - 61, (app["chave"], app["url"]), A.NoResponse("O EconomIA não respondeu agora."))
            with mock.patch.object(A.Apps, "item_list", lambda s, force=False: [dict(app, url=echo.url)]):
                self.assertEqual([x["id"] for x in self.f.every_one()], ["economia_resumo", "economia_lancar", "economia_apagar"])
            self.assertEqual([k for k in ("economia", "inventario") if k in self.f.errors], ["inventario"])
        self.assertEqual(A.LIST_WAIT, 4)

    def test_resumo_args(self):
        self.assertEqual(F.args_summary({"valor": 10, "pago": True, "cartao": False, "obs": "", "x": None}), "valor: 10, pago, sem cartao")
        self.assertEqual(F.args_summary({"sites": ["moddb.com", "nexusmods.com"]}), "sites: moddb.com, nexusmods.com")


class AppNames(unittest.TestCase):
    def test_1_158_o_nome_do_app_e_masculino_em_todo_texto(self):
        """«o CronologIA», como o próprio app se chama (e «o» para os oito): na tela, no que o servidor diz (as frases, os avisos e as ferramentas da
        IA) e na Documentação. Os comentários do código ficam de fora."""
        import ast
        import re
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        app = os.path.join(root, "app")
        bad = re.compile(r"(?<![\w*/])(?:[aàAÀ]|[dnDN]a|[pP]ela)\s+(?:\*\*|«|`)?(?:CronologIA|ResolvIA|MemorIA|GerencIA|InventarIA|EconomIA|OdisseIA|CorrerIA(?! Code))\b")

        def read(*p):
            with open(os.path.join(*p), encoding="utf-8") as f:
                return f.read()
        findings = {}
        for name in ("DOCS.md", "README.md"):
            findings[name] = bad.findall(read(root, *name.split("/")))
        js = re.sub(r"/\*.*?\*/", "", screen_source(), flags=re.S)
        findings["app.js"] = [m for ln in js.splitlines() for m in bad.findall(re.split(r"(?:^|\s)//\s", ln)[0])]
        for file in sorted(x for x in os.listdir(app) if x.endswith(".py")):
            tree = ast.parse(read(app, file))
            doc = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                   and n.body and isinstance(n.body[0], ast.Expr)}
            findings[file] = [m for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc for m in bad.findall(n.value)]
        self.assertEqual({k: v for k, v in findings.items() if v}, {})


if __name__ == "__main__":
    unittest.main()
