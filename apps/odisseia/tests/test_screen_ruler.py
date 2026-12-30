"""A régua da família (tests/screen_ruler.py) no OdisseIA: cada tela com nomes de 60 letras, em 320, 390 e 1280 px, nos dois temas."""
import os, sys, unittest
import unittest.mock as mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screen_ruler import Ruler
from tests import support
from tests.support import S


def clicks(*targets):
    """Cada alvo é um botão a tocar, um depois do outro (o que está à vista, na barra de baixo ou na do lado)."""
    def go_to(pg):
        for a in targets:
            pg.evaluate("(a) => { const L = [...document.querySelectorAll(a)], b = L.find((x) => x.getClientRects().length) || L[0]; if (!b) throw new Error('sem ' + a); b.click(); }", a)
            pg.wait_for_timeout(250)
    return go_to


def tab(v):
    return clicks("#nav [data-v=mais], #sidebar [data-v=mais]", "#app [data-a=ir-config]", f"#app [data-a=aba][data-v={v}]")


def more(t):
    return clicks("#nav [data-v=mais], #sidebar [data-v=mais]", f"#app [data-a=ir-{t}], #sidebar [data-v={t}]")


NAV = "#nav [data-v={0}], #sidebar [data-v={0}]"
SCREEN_LIST = [("Agora", clicks(NAV.format("agora"))), ("Mídias", clicks(NAV.format("buscar"))), ("Concluídos", clicks(NAV.format("vistos"))), ("Mais", clicks(NAV.format("mais"))), ("Categorias", more("categorias")),
         ("Gráficos", more("graficos")), ("Relatório", more("relatorio")), ("Integrações", tab("integracoes")), ("Dados", tab("dados")), ("Aparência", tab("aparencia")), ("Opções", tab("opcoes")), ("Sobre", clicks("#nav [data-v=mais], #sidebar [data-v=mais]", "#app [data-a=sobre]")),
         ("um título", clicks(NAV.format("agora"), "#app [data-a=abrir][data-id]"))]


class FamilyRuler(unittest.TestCase):
    def test_todas_as_telas(self):
        url = support.Server.do_upload()
        support.clear()
        support.pin_today(self)
        S.store_key(support.KEY)
        for t in ({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, {"tipo": "filme", "tmdb": 103, "situacao": "visto"}, {"tipo": "serie", "tmdb": 202, "situacao": "quero"}):
            S.add(t, "person.ana")
        with mock.patch.dict(os.environ, {"ODISSEIA_HOST": "a1b2c3d4-odisseia"}):  # com o Atalho no celular nas Opções
            # as cores também nas Integrações: há links dentro das caixas coloridas
            errors = Ruler(url + "/", SCREEN_LIST, is_ready="#app .card", outside=["Ana", "Beto"], accepted=[], colors=["Agora", "Mais", "Integrações", "Aparência", "Sobre", "Gráficos"]).measure()
        self.assertEqual(errors, [], "\n" + "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
