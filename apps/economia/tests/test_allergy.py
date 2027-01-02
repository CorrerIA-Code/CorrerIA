"""O que o nome e o código de barras dizem (allergy_rules.py), o que se guarda da base e a rota da lista, a foto e as ferramentas do CorrerIA. Tudo
inventado (Ana, Beto e Davi; a marca Lume)."""
import json
import os
import sys
import unittest
import unittest.mock as mock

from support import APP
from test_api_routes import RouteList

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import allergy_rules  # noqa: E402
from services.official_tables import TABLES  # noqa: E402

DAVI = {"nome": "Davi", "evita": ["leite", "gluten"], "outras": ["kiwi"]}
ANA = {"nome": "Ana", "evita": ["lactose"], "outras": []}
BETO = {"nome": "Beto", "evita": ["amendoim", "mar"], "outras": []}
HOME = [DAVI, ANA, BETO]


def notifies(name, product, people):
    """As pessoas vêm no formato do CronologIA (evita); aqui, o que ela não pode é o nao_pode (94)."""
    return allergy_rules.notifies(name, product, [{"nome": p["nome"], "nao_pode": p["evita"], "evita": [], "outras": p["outras"]} for p in people])


def txt(name, product=None, people_list=HOME):
    x = notifies(name, product, people_list)
    return x and x["txt"]



class TestTable(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(json.dumps(TABLES.data("allergens")["alergias"]))
        self.addCleanup(allergy_rules.use_table, TABLES.data("allergens"))

    def test_a_new_food_without_a_new_version(self):
        new = {"id": "tremoco", "nome": "Tremoço", "icone": "bean", "frase": "tremoço", "etiquetas": ["en:lupin"], "tem": "tremocos?", "costuma": "mix de sementes", "sem": "sem tremocos?"}
        allergy_rules.check_table({"alergias": [*self.rows, new]})
        allergy_rules.use_table({"alergias": [*self.rows, new]})
        self.assertEqual(notifies("Tremoço em conserva", None, [{"nome": "Ana", "evita": ["tremoco"], "outras": []}])["txt"], "Tem tremoço: Ana não pode.")

    def test_a_wrong_table(self):
        first, *rest = self.rows
        for wrong in (None, {}, {"alergias": rest}, {"alergias": [first, *self.rows]}, *({"alergias": [{**first, **x}, *rest]} for x in ({"tem": "(a+)+"}, {"tem": "(leite"}, {"sem": None}, {"etiquetas": ["milk"]}, {"frase": ""}, {"id": "Leite 1"}))):
            with self.subTest(wrong=str(wrong)[:60]), self.assertRaises(ValueError):
                allergy_rules.check_table(wrong)


class Rules(unittest.TestCase):
    def test_o_que_o_nome_ja_diz(self):
        self.assertEqual(notifies("Leite integral 1L", None, [DAVI]), {"txt": "Tem leite: Davi não pode.", "curto": "Tem leite", "tipo": "tem"})
        self.assertEqual(txt("Leite integral 1L"), "Tem leite: Davi não pode. Tem lactose: Ana não pode.")
        self.assertEqual(txt("Leite zero lactose"), "Tem leite: Davi não pode.")
        self.assertEqual(txt("Pão francês"), "Tem glúten: Davi não pode.")
        self.assertEqual(txt("Pão de queijo", None, [DAVI]), "Tem leite: Davi não pode.")
        self.assertEqual(txt("Camarão rosa"), "Tem frutos do mar: Beto não pode.")
        self.assertEqual(txt("Kiwis"), "Tem kiwi: Davi não pode.")
        self.assertEqual(txt("Leite Lume", None, [DAVI, dict(DAVI, nome="Bia")]), "Tem leite: Davi e Bia não podem.")
        for name in ("Leite de coco 200 ml", "Arroz 5 kg", "Sabonete de leite", "Pão sem glúten", "Ração de peixe para gatos", "Ovo de Páscoa", ""):
            self.assertIsNone(txt(name), name)
        # as palavras da louça e da limpeza que também são de comida
        for name, has in (("Queijo prato", "leite"), ("Requeijão copo 200 g", "leite"), ("Pão de forma", "glúten"), ("Cerveja sem álcool", "glúten"), ("Macarrão cabelo de anjo", "glúten")):
            self.assertEqual(txt(name, None, [DAVI]), f"Tem {has}: Davi não pode.", name)
        for name in ("Prato fundo para pão", "Forma de pão", "Álcool 70% leite"):
            self.assertIsNone(txt(name), name)
        self.assertIsNone(txt("Ovo de Páscoa", None, [{"nome": "Ana", "evita": ["ovo"], "outras": []}]))

    def test_o_que_costuma_ter_manda_ler_o_rotulo(self):
        self.assertEqual(notifies("Bolo de laranja", None, HOME), {"txt": "Costuma ter leite e glúten. Leia o rótulo por causa de Davi e Ana.", "curto": "Leia o rótulo", "tipo": "costuma"})
        self.assertEqual(txt("Bolo sem lactose", None, [ANA]), None)

    def test_o_codigo_de_barras(self):
        f = allergy_rules.info_card({"allergens_tags": ["en:gluten"], "traces_tags": ["en:peanuts", 3], "product_type": "food"})
        self.assertEqual(f, {"tem": ["en:gluten"], "tracos": ["en:peanuts"], "txt": "", "sem": [], "comida": True, "altos": [], "carne": False})
        self.assertEqual(notifies("Biscoito Lume", f, HOME), {"txt": "Tem glúten: Davi não pode. Pode ter traços de amendoim: Beto não pode.", "curto": "Tem glúten", "tipo": "tem"})
        self.assertEqual(notifies("Barra Lume", allergy_rules.info_card({"traces_tags": ["en:peanuts"]}), [BETO])["curto"], "Traços de amendoim")
        # a base não sabe, ou não tem o código: nunca liberado
        for blank in ({}, allergy_rules.info_card({})):
            self.assertEqual(notifies("Tempero Lume", blank, [BETO]), {"txt": "Leia o rótulo por causa de Beto.", "curto": "Leia o rótulo", "tipo": "rotulo"})
        self.assertEqual(txt("Tempero Lume", allergy_rules.info_card({"ingredients_text_pt": "Sal, extrato de levedura, LEITE em pó, kiwi"}), [DAVI]), "Tem leite e kiwi: Davi não pode.")
        self.assertIsNone(txt("Tempero Lume", allergy_rules.info_card({"ingredients_text_pt": "Sal, salsa"})))
        self.assertEqual(txt("Bebida Lume", allergy_rules.info_card({"allergens_tags": ["en:milk"], "labels_tags": ["en:no-lactose"]}), [ANA]), None)
        self.assertIsNone(txt("Creme Lume", allergy_rules.info_card({"product_type": "beauty"})))
        self.assertIsNone(txt("Esponja Lume", {}))

    def test_as_pessoas_limpas(self):
        self.assertEqual(allergy_rules.people_list([DAVI, {"nome": " Ana ", "evita": ["nada"], "outras": [" x", "corante  azul"]}, {"nome": "", "evita": ["ovo"]}, "torto", {"nome": "Beto", "evita": "ovo"}]),
                         [DAVI, {"nome": "Ana", "evita": [], "outras": ["corante azul"]}])
        self.assertEqual(allergy_rules.people_list(None), [])

    def test_todo_alimento_tem_o_sem(self):
        self.assertEqual(set(allergy_rules.WITHOUT), set(allergy_rules.FOODS))


class InList(RouteList):
    def setUp(self):
        super().setUp()
        self.S.ALLERGENS_FILE = os.path.join(self.S.DATA, "alergenos.json")
        self.S._ALLERG["mudo"] = 0.0
        self.S.FACTS = self.S.open_facts.OpenFacts("EconomIA", self.S.FACTS.address, lambda: 3000)
        self.folder = os.path.join(self.S.SHARE_HOME, "cronologia")
        os.makedirs(self.folder, exist_ok=True)
        self.home(alergias=[DAVI])
        self.read_set = []
        self.base = {"7891000100103": {"allergens_tags": ["en:milk"], "product_type": "food"}, "7896004000008": {}}
        p = mock.patch.object(self.S, "_open_facts_read", self.le)
        p.start()
        self.addCleanup(p.stop)

    def home(self, **more):
        with open(os.path.join(self.folder, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "CronologIA", **more}, f)

    def le(self, ean, fields):
        self.read_set.append(ean)
        self.assertIn("allergens_tags", fields)
        return self.base.get(ean, {})

    def turns_on(self, item_list, **restock):
        cfg = self.S.load_config()
        cfg.update(lista=item_list, repor=dict({"alergia": True}, **restock))
        self.S.write_config(cfg)
        return cfg

    def test_desligado_sem_o_cronologia_e_sem_alergia(self):
        self.turns_on([{"produto": "Leite"}], alergia=False)
        self.assertTrue(self.S.allergies([("Leite", "", "")])["ligado"], "liga sozinho quando há o que mostrar (a letra G)")
        self.turns_on([{"produto": "Leite"}], alergia=False, sem_alergia=True)
        d = self.S.allergies([("Leite", "", "")])
        self.assertEqual((d["ligado"], d["itens"]), (False, {}), "o desligado à mão fica desligado")
        self.turns_on([{"produto": "Leite"}])
        self.home(alergias=[])
        self.assertIn("Diga o que cada um não pode comer", self.S.allergies([])["aviso"])
        self.home()
        self.assertIn("Atualize o CronologIA", self.S.allergies([])["aviso"])
        os.remove(os.path.join(self.folder, "integracao.json"))
        self.assertIn("Ninguém marcou nada", self.S.allergies([])["aviso"], "sem o CronologIA, a casa diz aqui")

    def test_todas_as_outras_alergias_do_cronologia_valem(self):
        other_ones = ["kiwi", "corante", "mel", "coco", "milho", "pimenta", "corante amarelo tartrazina das balas"]
        self.home(alergias=[dict(DAVI, outras=other_ones)])
        self.turns_on([])
        d = self.S.allergies([("Pimenta do reino", "", ""), ("Balas com corante amarelo tartrazina das balas", "", "")])
        self.assertEqual([x["curto"] for x in d["itens"].values()], ["Tem pimenta", "Tem corante"])

    def test_a_rota_le_a_base_uma_vez_e_guarda(self):
        self.turns_on([])
        items = [{"produto": "Doce Lume", "ean": "7891000100103"}, {"produto": "Leite"}, {"produto": "Leite de magnésia", "setor": "farmacias"}, {"produto": ""}, 3]
        st, j = self.asks("POST", "/api/alergias", {"itens": items})[:2]
        j = j if isinstance(j, dict) else json.loads(j)
        self.assertEqual((st, j["pessoas"], j["falta"]), (200, ["Davi"], 0))
        self.assertEqual({k: v["txt"] for k, v in j["itens"].items()}, {"Doce Lume": "Tem leite: Davi não pode.", "Leite": "Tem leite: Davi não pode."})
        self.asks("POST", "/api/alergias", {"itens": items})
        self.assertEqual(self.read_set, ["7891000100103"], "a segunda vez, do que ficou guardado")
        self.assertEqual(self.asks("POST", "/api/alergias", {"itens": "x"})[0], 400)

    def test_muitos_codigos_aos_poucos_e_a_base_fora_do_ar(self):
        self.turns_on([])
        eans = [f"{i:012d}" for i in range(100, 112)]
        profiles, missing = self.S.allergens(eans)
        self.assertEqual((len(self.read_set), missing, profiles[eans[0]]), (8, 4, {}))
        self.assertEqual(self.S.allergens(eans)[1], 0)
        self.assertEqual(len(self.read_set), 12)
        with mock.patch.object(self.S, "_open_facts_read", lambda *a: None):
            self.assertEqual(self.S.allergens(["999999999999"]), ({"999999999999": {}}, 0))
        self.read_set.clear()
        self.S.allergens(["888888888888"])
        self.assertEqual(self.read_set, [], "sem resposta: não insiste por 5 minutos")
        self.assertEqual(self.S.allergens(["888888888888"], 0)[0], {"888888888888": {}})

    def test_o_limite_do_minuto(self):
        """A base publica 15 leituras por minuto para cada casa, e a parte daqui são 5: a página para de pedir, e o resto vem na próxima vez."""
        self.turns_on([])
        now, eans = [0], [f"{i:012d}" for i in range(100, 107)]
        self.S.FACTS = facts = self.S.open_facts.OpenFacts("EconomIA", self.S.FACTS.address, lambda: 15, clock=lambda: now[0])
        self.assertEqual((self.S.allergens(eans)[1], len(self.read_set)), (2, 5))
        facts.asked = [0] * 5  # as leituras de mentira não passam por ele
        self.assertEqual((self.S.allergens(eans)[1], len(self.read_set)), (0, 5), "no limite: nem pergunta nem diz que falta")
        now[0] = 61
        self.assertEqual((self.S.allergens(eans)[1], len(self.read_set)), (0, 7))

    def test_as_ferramentas(self):
        self.turns_on([{"produto": "Doce Lume", "ean": "7891000100103"}, {"produto": "Arroz"}])
        t = self.S.use_tool("lista", {})
        self.assertIn("Doce Lume: sem preço na última busca; Tem leite: Davi não pode", t)
        self.assertNotIn("Arroz: sem preço na última busca; Tem", t)
        self.assertIn("Avise a pessoa: Tem glúten: Davi não pode.", self.S.use_tool("por_na_lista", {"produto": "Pão francês"}))
        self.assertIn('"alergias_da_familia": true', self.S.use_tool("opcoes", {}).replace("True", "true"))
        self.S.use_tool("mudar_opcoes", {"alergias_da_familia": False})
        self.assertFalse(self.S.load_config()["repor"]["alergia"])


if __name__ == "__main__":
    unittest.main()
