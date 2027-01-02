"""O que cada um não pode comer, num lugar só (94), e o que a embalagem avisa (36): Não pode e Evita, por pessoa, na lista, nas ofertas e na busca. Casa inventada."""
import unittest
from unittest import mock

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

SALTY = {"product_type": "food", "nutrient_levels_tags": ["en:salt-in-high-quantity", "en:sugars-in-low-quantity"], "ingredients_text_pt": "milho, sal"}


class FoodPeople(Scenario):
    def house(self, people=None, **kw):
        self.config(**{"lista": [{"produto": "Leite integral"}, {"produto": "Arroz"}, {"produto": "Frango a passarinho"}], "correria": True, **({"comida": people} if people is not None else {}), **kw})
        return self.S.load_config()

    def notices(self, cfg=None):
        out = self.S.allergies(self.S._allerg_items((cfg or self.S.load_config())["lista"]))
        return {k: v["txt"] for k, v in out["itens"].items()}

    def test_sem_o_cronologia_avisa_na_lista(self):
        self.house([{"nome": "Beto", "nao_pode": ["leite"]}, {"nome": "Ana", "evita": ["leite"], "nao_pode": ["vegetariano"]}])
        self.assertEqual(self.notices(), {"Leite integral": "Tem leite: Beto não pode. Tem leite: Ana evita.", "Frango a passarinho": "Tem carne: Ana não pode."})

    def test_as_restricoes_de_antes_valem_para_a_casa_toda(self):
        """Quem marcou Sem lactose antes não via aviso nenhum no leite; agora vê, e as ofertas continuam escondidas."""
        cfg = self.house(perfil={"adultos": 2, "restricoes": ["lactose", "vegetariano"]})
        self.assertEqual(self.notices()["Leite integral"], "Tem lactose: a casa não pode.")
        self.assertEqual(self.S.whole_house(cfg), ["lactose", "vegetariano"])
        self.assertTrue(self.S.hidden_offer(cfg, {"produto": "Queijo", "rede": "sol", "tags": ["lactose"]}))
        self.assertIn("lactose, carne", ", ".join(self.S.describe_home(cfg)[2]))

    def test_o_que_um_nao_pode_nao_some_para_os_outros(self):
        cfg = self.house([{"nome": "Davi", "nao_pode": ["lactose"]}])
        self.assertFalse(self.S.hidden_offer(cfg, {"produto": "Queijo Lume", "rede": "sol", "tags": ["lactose"]}))
        self.offers({"versao": 2, "gerado_em": self.S.dates.now(), "lista": [], "categorias": [category("mercados", [("sol", "Mercado Sol", 1)], [{"rede": "sol", "produto": "Queijo Lume", "preco_oferta": 9}])]})
        self.assertEqual(self.S.of_offers(cfg)["Queijo Lume"]["txt"], "Tem lactose: Davi não pode.")

    def test_liga_sozinho_e_o_desligado_a_mao_fica(self):
        self.assertFalse(self.S.switched(self.house()), "ninguém marcou nada: nada a mostrar")
        self.assertTrue(self.S.switched(self.house([{"nome": "Beto", "nao_pode": ["ovo"]}])))
        self.S.use_tool("mudar_opcoes", {"alergias_da_familia": False}, "Claude")
        self.assertFalse(self.S.switched(self.S.load_config()))
        self.assertEqual(self.notices(), {})

    def test_as_do_cronologia_continuam_la_e_aparecem_aqui(self):
        self.house([{"nome": "Davi", "evita": ["acucar"]}])
        with mock.patch.object(self.S.inventory, "_integration_of", lambda app: {"alergias": [{"nome": "Davi", "evita": ["leite"], "outras": []}]} if app == "cronologia" else None):
            self.assertEqual(self.S.people(self.S.load_config()), [{"nome": "Davi", "nao_pode": ["leite"], "evita": ["acucar"], "outras": []}], "a mesma pessoa, uma vez só")
            self.assertEqual(self.notices()["Leite integral"], "Tem leite: Davi não pode.")
            self.assertIn("Davi: não pode leite (do CronologIA: muda-se lá)", self.S.use_tool("nao_pode_comer", {}, "Claude"))
        self.assertEqual(self.S.load_config()["comida"], [{"nome": "Davi", "evita": ["acucar"]}], "a alergia de lá não é copiada para cá")

    def test_o_que_a_embalagem_avisa(self):
        carla = {"nome": "Carla", "nao_pode": [], "evita": ["sal"], "outras": []}
        card = self.S.info_card(SALTY)
        self.assertEqual(self.S.notifies("Salgadinho Lume", card, [carla]), {"txt": "Tem muito sal: Carla evita.", "curto": "Muito sal", "tipo": "evita"})
        self.assertIsNone(self.S.notifies("Salgadinho Lume", self.S.info_card({"product_type": "food"}), [carla]), "sem a tabela nutricional, nada aparece")
        self.assertIsNone(self.S.notifies("Sabonete Lume", card, [carla]))

    def test_a_ficha_de_antes_e_lida_de_novo(self):
        old = {"em": self.S.today_br(), "p": {"tem": [], "tracos": [], "txt": "sal", "sem": [], "comida": True}}
        self.assertFalse(self.S._allerg_valid(old))
        self.assertTrue(self.S._allerg_valid({"em": self.S.today_br(), "p": self.S.info_card(SALTY)}))
        self.assertTrue(self.S._allerg_valid({"em": self.S.today_br(), "p": {}}), "o código que não está na base espera os 15 dias")

    def test_a_ferramenta(self):
        self.house()
        use = lambda **a: self.S.use_tool("nao_pode_comer", a, "Claude")  # noqa: E731
        self.assertEqual(use(), "Ninguém marcou nada.")
        self.assertIn("- Beto: não pode amendoim, kiwi; evita sal", use(pessoa="Beto", nao_pode=["amendoim"], evita=["sal"], outras=["kiwi"]))
        use(pessoa="beto", nao_pode=["sal"])
        self.assertEqual(self.S.own_people(self.S.load_config()), [{"nome": "Beto", "nao_pode": ["sal"], "evita": [], "outras": ["kiwi"]}], "uma coisa não fica nos dois")
        use(pessoa="A casa toda", nao_pode=["gluten"])
        self.assertEqual(self.S.whole_house(self.S.load_config()), ["gluten"])
        self.assertEqual(use(pessoa="Beto", apagar=True), "Beto saiu.")
        with self.assertRaisesRegex(self.S.ToolError, "nao_pode: uma lista de"):
            use(pessoa="Ana", nao_pode=["jiló"])


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnScreen(Scenario):
    def test_a_tela_le_as_pessoas_como_o_servidor(self):
        houses = [{"perfil": {"restricoes": ["acucar", "gluten", "outra"]}}, {"comida": [], "perfil": {"restricoes": ["gluten"]}},
                  {"comida": [{"nome": " Beto ", "nao_pode": ["leite", "xis"], "evita": ["leite", "sal"], "outras": ["kiwi", "a", 3]}, {"nome": "Ana"}, "torto"]}]
        cfgs = [self.config(**h) for h in houses]
        screen = on_screen(*[{"cfg": c, "run": "backup(state.comida)"} for c in cfgs])
        self.assertEqual(screen, [self.S.own_people(c) for c in cfgs])
        self.assertEqual(screen[2], [{"nome": "Beto", "nao_pode": ["leite"], "evita": ["sal"], "outras": ["kiwi"]}])

    def test_os_ids_sao_os_mesmos(self):
        self.assertEqual(on_screen({"cfg": self.config(), "run": "FOODS.map(function(f){ return f[0]; })"})[0], list(self.S.known_ids()))


if __name__ == "__main__":
    unittest.main()
