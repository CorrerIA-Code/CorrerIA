"""As rondas, no limite: a pergunta e o texto do tamanho exato, a etapa livre, os cômodos quando o InventarIA não responde, e a resposta da IA arrumada. Casa inventada (Sala, Cozinha)."""
import types
import unittest

from tests.base import import_server
import_server()
from services import rounds as R  # noqa: E402

LIVRE = {"ferramenta": "resolvia_tarefas", "app": "resolvia", "nome_app": "ResolvIA", "titulo": "Ver tarefas"}


class TheEditor(unittest.TestCase):
    def check(self, *stages, before=None, advanced=True, rooms=("Sala", "Cozinha"), **data):
        readings = {"resolvia_tarefas": {k: LIVRE[k] for k in ("app", "nome_app", "titulo")}, "economia_lista": {"app": "economia", "nome_app": "EconomIA", "titulo": "Ver a lista"}}
        return R.check_round({"nome": "Noite", "etapas": list(stages), **data}, before, advanced, readings, list(rooms))

    def refusal(self, says, *stages, **k):
        with self.assertRaisesRegex(ValueError, says):
            self.check(*stages, **k)

    def free(self, **more):
        return {"ferramenta": "resolvia_tarefas", "pergunta": "Falta algo?", **more}

    def test_the_question(self):
        """Uma pergunta só, de 5 a 4 mil letras."""
        for good in ("Pão ?", "x" * 3999 + "?"):
            self.assertEqual(self.check(self.free(pergunta=good))["etapas"][0]["pergunta"], good)
        for bad, says in (("Vai?", "Escreva a pergunta"), ("x" * 4000 + "?", "até 4000 letras"), ("Vai? Vem?", "uma pergunta só"), ("Vamos lá", "uma pergunta só")):
            self.refusal(says, self.free(pergunta=bad))

    def test_the_sizes(self):
        self.assertEqual(self.check(self.free(), nome="TV")["nome"], "TV")
        self.refusal("Dê um nome", self.free(), nome="T")
        text = "y" * 4000
        r = self.check(self.free(pedido=text), resumo=text)
        self.assertEqual((r["etapas"][0]["pedido"], r["resumo"]), (text, text))
        self.refusal("O que a IA lê", self.free(pedido=text + "y"))
        self.refusal("O objetivo", self.free(), resumo=text + "y")
        when = "só na Sala " + "z" * 3989
        self.assertEqual(self.check(self.free(quando=when), onde=True)["etapas"][0]["so"], ["Sala"])
        self.refusal("Quando perguntar fica", self.free(quando=when + "z"), onde=True)

    def test_a_free_stage(self):
        """O nome é o que a pessoa deu ou o da leitura; cada uma com o seu código; sem o modo avançado, a guardada não troca de leitura."""
        r = self.check(self.free(titulo="  Pia  cheia "), self.free(), self.free(titulo=None))
        self.assertEqual([(e["id"], e["titulo"]) for e in r["etapas"]], [("livre", "Pia cheia"), ("livre_2", "Ver tarefas"), ("livre_3", "Ver tarefas")])
        changed = {"id": "livre", "ferramenta": "economia_lista", "pergunta": "Comprou?"}
        self.assertEqual([self.check(changed, before=r, advanced=a)["etapas"][0]["ferramenta"] for a in (False, True)], ["resolvia_tarefas", "economia_lista"])
        self.refusal("só no modo avançado", self.free(), advanced=False)
        self.refusal("de Pia, escreva o nome de um cômodo", self.free(titulo="Pia", quando="só no sótão"), onde=True)

    def test_each_ready_stage_once(self):
        ids = [c["de"] for c in R.catalog()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("mais.por_pessoa", ids)
        self.assertNotIn("mes.por_pessoa", ids, "a que veio do Mais não se repete em cada ronda")
        self.assertIn("casa.feita", ids)


class TheRound(unittest.TestCase):
    def setUp(self):
        self.addCleanup(R.build, None)
        self.addCleanup(setattr, R, "ROOMS", R.ROOMS)
        R.ROOMS = []

    def tools(self, *ids, items=(), summary=None):
        fs = [{"id": i} for i in ids]
        return types.SimpleNamespace(every_one=lambda: fs, apps=types.SimpleNamespace(item_list=lambda: list(items)), use=lambda f, args, person, src: (summary, None) if summary else ("", "não respondeu"))

    def test_what_is_kept_of_a_free_stage(self):
        R.build({"rondas": {"m1": {"nome": "Noite", "etapas": [{**LIVRE, "id": "pia", "pergunta": "Vai?", "pedido": "as da pia"}, {"ferramenta": "x"}, 5]}, "casa": {"etapas": [{"de": "casa.feita"}]}}})
        full, bare = R.ROUNDS["m1"]["etapas"]
        self.assertEqual({k: full[k] for k in ("id", "grupo", "titulo", "app", "nome_app", "precisa")}, {"id": "pia", "grupo": "ResolvIA", "titulo": "Ver tarefas", "app": "resolvia", "nome_app": "ResolvIA", "precisa": "resolvia_tarefas"})
        self.assertEqual({k: bare[k] for k in ("id", "grupo", "titulo", "app", "nome_app")}, {"id": "livre", "grupo": "", "titulo": "", "app": "", "nome_app": ""})
        self.assertEqual((R.ROUNDS["m1"]["nome"], R.ROUNDS["casa"]["nome"]), ("Noite", "Ronda da casa"), "a pronta sem nome guardado fica com o dela")

    def test_the_rooms(self):
        """Os do InventarIA; com ele ligado e mudo, os das rondas de antes; sem ele, a pessoa escreve."""
        inventory = [{"app": "inventario", "ferramentas": ["resumo"]}]
        rooms = lambda *ids, **k: (lambda r: (r["onde"], r["livre"]))(next(x for x in R.available(self.tools("resolvia_tarefas", *ids, **k), None, ["Varanda", "", "Varanda", "Sala"]) if x["id"] == "casa"))  # noqa: E731
        self.assertEqual(rooms("inventario_resumo", items=inventory), (["Varanda", "Sala"], False))
        self.assertEqual(rooms(items=[{"app": "economia", "ferramentas": ["lista"]}]), ([], True))
        self.assertEqual(rooms(items=[{"app": "inventario", "ferramentas": []}]), ([], True))
        self.assertEqual(rooms("inventario_resumo", items=inventory, summary='{"comodos": [5, {"nome": "Cozinha"}, {"id": 1}]}'), (["Cozinha"], False))
        self.assertEqual(rooms("inventario_resumo", items=inventory), (["Cozinha"], False), "os da última leitura boa")

    def test_who_each_stage_belongs_to(self):
        apps = lambda *ids: {e["app"] for r in R.available(self.tools(*ids)) for e in r["etapas"]}  # noqa: E731
        self.assertEqual(apps("resolvia_tarefas"), {"ResolvIA"})
        self.assertIn("Home Assistant", apps("resolvia_tarefas", "casa_estado"))

    def test_the_hours(self):
        says = lambda **a: R.app_options(self.tools(items=[{"app": "gerencia", "ferramentas": ["x"], "novos": [{"tipo": "horas"}], **a}]))  # noqa: E731
        self.assertEqual([says(), says(app="economia"), says(ferramentas=[]), says(novos=[{"tipo": "milhas"}]), says(novos=None)], [{"horas"}, set(), set(), set(), set()])

    def test_the_rule_of_a_stage(self):
        """O contexto fixo é das prontas da ronda da casa; a livre e a de outra ronda não têm."""
        stage = {"id": "x", "grupo": "Tarefas", "app": "resolvia"}
        says = [bool(R.rule_list(rid, {**stage, **more}, "Sala")) for rid, more in (("casa", {}), ("casa", {"livre": True}), ("mes", {}), ("mes", {"da": "casa"}), ("m1", {"da": "m1", "livre": True}))]
        self.assertEqual(says, [True, False, False, True, False])

    def test_two_questions_in_one(self):
        stage = lambda i, group, **k: {"id": i, "grupo": group, **k}  # noqa: E731
        R.ROUNDS["m9"] = {"etapas": [stage("a", "Tarefas", se_tem=True), stage("b", "Tarefas"), stage("c", "Tarefas", se_tem=True), stage("d", "Tarefas", pedido="leia"), stage("e", "Rotinas", se_tem=True), stage("f", "Itens")]}
        ids = list("abcdef")
        self.assertEqual([R.merge_with("m9", ids, i, 0) for i in (0, 2, 4, 5)], [1, None, None, None])
        self.assertIsNone(R.merge_with("m9", ids, 0, 2))

    def test_the_answer_in_order(self):
        """A frase depois da lista numa linha só vira um parágrafo; a de um item sozinho fica com ele."""
        tidy = lambda t: R.tidy(t, "casa", "feita", "Sala", ask=False)  # noqa: E731
        self.assertEqual(tidy("Há duas: - Lâmpada - Pia. Quer ver mais"), "Há duas:\n\n- Lâmpada\n- Pia\n\nQuer ver mais")
        self.assertEqual(tidy("- Lâmpada. Quer ver mais"), "- Lâmpada. Quer ver mais")
        self.assertEqual(tidy("- Lâmpada"), "- Lâmpada")
