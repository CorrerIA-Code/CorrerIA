"""A ferramenta que desliga cada opção e diz o que sobra (tools/options_off.py): de que opção um texto fala, o que é da própria chave e de onde vem cada sinal. Sem navegador."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import options_off as O  # noqa: E402
import options_off_code as C  # noqa: E402


class Written(C.Source):
    """O código de um módulo inventado."""

    def __init__(self, files):
        self.files = {f: text.split("\n") for f, text in files.items()}
        self.index()


CODE = Written({
    "apps/x/web/screens/list.js": "html`<button>Agrupar por cômodo</button><button>Falar</button>`\nhtml`<b>Ligue o Usar cômodos em Configurações</b>`\nhtml`<b>Resumo com IA</b>`",
    "apps/x/web/screens/settings.js": "toggle('Usar cômodos', on, { rooms_on: !on })\ntoggle('Resumo do dia', on, { summary_on: !on })",
    "apps/x/app/server.py": "if c['rooms_on']:\n    rooms()\nif c['summary_on'] and c['rooms_on']:\n    summary()",
})
ROOMS = {"tab": "Opções", "head": "Casa", "name": "Usar cômodos", "n": 1, "data": []}


def piece(text, sw="", head="", tap=False, icon="", label=""):
    return {"t": text, "l": label, "i": icon, "tap": tap, "head": head, "sw": sw}


def found(on, off, replies=(), **more):
    return O.compare(ROOMS, C.vocabulary(ROOMS, [ROOMS]), {"screens": on, "ways": list(on), "again": more.pop("again", on), "replies": []}, {"screens": off, "ways": list(off), "replies": list(replies)}, CODE, **more)


class Words(unittest.TestCase):
    def test_the_verb_of_the_switch_is_not_a_word_of_the_option(self):
        self.assertEqual(C.words_of("Usar cômodos"), {"comodo"})
        self.assertEqual(C.words_of("Usar IA"), {"IA"})
        self.assertEqual(C.words_of("Avisar no celular"), frozenset())
        self.assertEqual(C.words_of("Cômodos do InventarIA"), {"comodo"}, "o nome do módulo só vale quando é o único")
        self.assertEqual(C.words_of("Usar com o CorrerIA"), {"correria"})

    def test_the_plural_is_the_same_word_and_the_name_of_a_module_is_not_ia(self):
        self.assertTrue(C.says("Agrupar por cômodo", frozenset({"comodo"})))
        self.assertTrue(C.says("Resumo com IA", frozenset({"IA"})))
        self.assertFalse(C.says("Abra o CorrerIA", frozenset({"IA"})))
        self.assertFalse(C.says("a tia ia embora", frozenset({"IA"})))

    def test_a_name_that_serves_any_option_has_no_words(self):
        a, b = ({"head": h, "name": "Conferir preços"} for h in ("Promoções", "Reembolsos"))
        self.assertEqual(C.vocabulary(a, [a]), {"preco"})
        self.assertEqual(C.vocabulary(a, [a, b]), frozenset())


class Compare(unittest.TestCase):
    def test_a_text_with_the_word_of_the_option_is_a_case_and_the_data_of_the_house_is_not(self):
        r = found({}, {"Tarefas": [piece("Agrupar por cômodo", tap=True), piece("Pintar o cômodo da Ana")]})
        self.assertEqual([(f["what"], f["signals"], f["code"]) for f in r["found"]], [("Agrupar por cômodo", ["nome"], "apps/x/web/screens/list.js:1")])

    def test_its_own_switch_stays_and_the_text_that_only_says_it_is_off_is_told_apart(self):
        own = piece("Usar cômodos", sw="Usar cômodos", head="Casa")
        r = found({}, {"Mais › Configurações › Opções": [own], "Agora": [piece("Ligue o Usar cômodos em Configurações")]})
        self.assertEqual([(f["what"], f["signals"]) for f in r["found"]], [("Ligue o Usar cômodos em Configurações", ["aviso"])])
        r = found({}, {"Mais › Configurações › Integrações": [piece("Ligue o Usar cômodos em Configurações")]})
        self.assertEqual((r["found"], len(r["told"])), ([], 1), "nas Configurações, é o texto que diz como ligar")
        self.assertEqual(len(found({}, {"Agora": [own | {"sw": ""}]})["found"]), 1, "fora das Configurações, não é a chave")

    def test_what_left_most_screens_and_stayed_in_one(self):
        talk, screens = [piece("Falar", tap=True)], ("Agora", "Tarefas", "Mais")
        r = found({s: talk for s in screens}, {"Agora": talk, "Tarefas": [], "Mais": []})
        self.assertEqual([(f["what"], f["signals"], f["where"]) for f in r["found"]], [("Falar", ["some"], ["Agora"])])
        self.assertEqual(found({s: talk for s in screens}, {s: talk for s in screens})["found"], [])
        self.assertEqual(found({s: talk for s in screens}, {"Agora": talk, "Tarefas": [], "Mais": []}, again={"Agora": talk})["found"], [], "o que some sozinho de uma volta para a outra não conta")

    def test_who_still_speaks_of_a_screen_that_left_the_menu(self):
        code = Written({"apps/x/web/a.js": "`Pergunte na Conversa`\n`Conversa`"})
        on = {"Agora": [], "Conversa": []}
        r = O.compare(ROOMS | {"name": "Usar IA"}, frozenset({"IA"}), {"screens": on, "ways": list(on), "again": on, "replies": []},
                      {"screens": {"Agora": [piece("Pergunte na Conversa"), piece("A conversa da Ana")]}, "ways": ["Agora"], "replies": []}, code)
        self.assertEqual([(f["what"], f["signals"]) for f in r["found"]], [("Pergunte na Conversa", ["tela"])])

    def test_the_option_by_its_other_name(self):
        code = Written({"apps/x/web/a.js": "`Pontos para quem fizer`"})
        off = {"screens": {"Agora": [piece("Pontos para quem fizer"), piece("Ponto de ônibus da Ana")]}, "ways": ["Agora"], "replies": []}
        r = O.compare(ROOMS | {"name": "Usar recompensas"}, frozenset({"recompensa"}), {"screens": {"Agora": []}, "ways": ["Agora"], "again": {"Agora": []}, "replies": []}, off, code)
        self.assertEqual([(f["what"], f["signals"]) for f in r["found"]], [("Pontos para quem fizer", ["tela"])])

    def test_a_word_too_common_in_the_module_says_so(self):
        many = {"Agora": [piece(f"{w} cômodo") for w in ("Novo", "Editar", "Apagar", "Mover", "Abrir", "Ver")]}
        words = Written({"apps/x/web/a.js": "\n".join(f"`{p['t']}`" for p in many["Agora"])})
        r = O.compare(ROOMS, frozenset({"comodo"}), {"screens": many, "ways": ["Agora"], "again": many, "replies": []}, {"screens": many, "ways": ["Agora"], "replies": []}, words)
        self.assertEqual({s for f in r["found"] for s in f["signals"]}, {"nome?"})

    def test_a_button_that_answers_it_is_off(self):
        r = found({}, {}, [["Tarefas", "Falar", "A IA está desligada."], ["Tarefas", "Salvar", "Salvo"]])
        self.assertEqual([(f["what"], f["signals"], f["near"]) for f in r["found"]], [("Falar", ["toque"], "A IA está desligada.")])


class Code(unittest.TestCase):
    def test_the_key_and_who_reads_it_on_the_server(self):
        self.assertEqual(C.key_of(ROOMS, CODE), "rooms_on")
        self.assertEqual(C.key_of(ROOMS, CODE, ["summary_on"]), "summary_on", "o que mudou de valor ao virar vale mais")
        self.assertEqual(C.readers("rooms_on", CODE.server), {"apps/x/app/server.py": [1, 3]})
        self.assertEqual(C.readers("", CODE.server), {})

    def test_a_text_inside_a_call_of_the_template_is_found_and_a_comment_is_not(self):
        code = Written({"apps/x/web/a.js": "html`${row('rooms', on, 'Usar cômodos')} de ${n} itens`\n// Texto de comentário\n  x(); // outro comentário aqui"})
        self.assertEqual(code.find("Usar cômodos"), "apps/x/web/a.js:1")
        self.assertEqual([code.find(t) for t in ("Texto de comentário", "outro comentário aqui", "Pintar a sala")], ["", "", ""])
        self.assertFalse(O.is_house(ROOMS, code))
        self.assertTrue(O.is_house(ROOMS | {"name": "Lista da Ana"}, code))


class Exceptions(unittest.TestCase):
    def test_every_exception_says_why(self):
        for screen, text, why in O.EXCEPTIONS:
            with self.subTest(screen=screen, text=text):
                self.assertGreater(len(why), 20)
        self.assertTrue(O.excused("Mais › Sobre", "Conversa com IA"))
        self.assertFalse(O.excused("Agora", "Conversa com IA"))


if __name__ == "__main__":
    unittest.main()
