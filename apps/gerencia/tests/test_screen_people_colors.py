"""Na tela (a prévia): a cor de cada pessoa vem do `pessoas` da CronologIA (no state, S.pessoasCor), achada pelo nome (o inteiro sem acento nem
maiúsculas; senão, o primeiro nome que só uma tem). Com cor, o botão da pessoa tem o pontinho na cor dela e, marcado, o fundo com 18% da cor e a
borda na cor; sem cor, fica como antes. O Quem recebe pela `cor` que o servidor põe em cada pessoa. A régua contra o botão do mesmo papel; o tema
não muda; 390 e 1280 px. Pessoas inventadas (Ana, Beto, Carla) e o Rex."""
import os
import tempfile
import unittest

from tests.screen_base import Screen, base, BANKS, RULER
from tests.test_screen_invest import INVS

# o Beto é «Beto Souza» na CronologIA (o primeiro nome acha); a Carla não está lá; a Ana tem a cor pelo servidor (Quem recebe)
CRONOLOGIA = [{"nome": "Beto Souza", "cor": "azul"}, {"nome": "Rex", "cor": "ouro"}]
BLUE, PINK = "rgb(98, 181, 255)", "rgb(255, 119, 169)"
PEOPLE_LIST = [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "rosa"}, {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]
BUTTON = """(sel) => { const e = document.querySelector(sel); if (!e) return null; const d = e.querySelector('.boleto'), s = getComputedStyle(e);
  return { ponto: d ? getComputedStyle(d).backgroundColor : '', icone: !!e.querySelector('svg'), fundo: s.backgroundColor, borda: s.borderTopColor, letra: s.color }; }"""
INK = """([cor, perto, base]) => { const t = document.createElement('span');
  t.style.cssText = `display:block;border-top:1px solid ${cor};background:color-mix(in srgb, ${cor} 18%, ${base})`;
  document.querySelector(perto).append(t); const s = getComputedStyle(t), o = [s.borderTopColor, s.backgroundColor]; t.remove(); return o; }"""
THEME = "() => [document.documentElement.dataset.theme || '', getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()]"
DO_APP = "(perto) => { const t = document.createElement('span'); t.style.cssText = 'display:block;background:var(--accent)'; document.querySelector(perto).append(t); const c = getComputedStyle(t).backgroundColor; t.remove(); return c; }"


class TestPeopleColor(Screen):
    def setUp(self):
        self.js("(T.S.pessoasCor = a, true)", CRONOLOGIA)
        self.addCleanup(lambda: self.js("(T.S.pessoasCor = [], true)"))

    def ruler(self, new_item, ref):
        """A régua da skill, sem o tamanho do ícone (o pontinho não é um ícone desenhado)."""
        return [x for x in self.js(RULER % (new_item, ref)) if not x.startswith("icone")]

    def photo(self, name):
        self.pg.screenshot(path=os.path.join(os.environ.get("GERENCIA_SHOTS") or tempfile.gettempdir(), name))

    def test_o_nome_acha_a_cor(self):
        self.open_()
        self.assertEqual(self.js("['Beto', 'beto souza', 'BÉTO', 'Rex', 'Carla', '', 'Beto Lima'].map(T.colorOfPerson)"),
                         ["#62B5FF", "#62B5FF", "#62B5FF", "#F2C14E", "", "", "#62B5FF"])
        self.js("(T.S.pessoasCor = [{nome: 'Bia Lima', cor: 'verde'}, {nome: 'Bia Rocha', cor: 'lilas'}, {nome: 'Rui', cor: 'roxo'}], true)")
        self.assertEqual(self.js("['Bia', 'Bia Rocha', 'Rui'].map(T.colorOfPerson)"), ["", "#B99BFF", ""], "dois com o mesmo primeiro nome: sem cor; cor fora da paleta: sem cor")
        self.js("(T.S.pessoasCor = undefined, true)")
        self.assertEqual(self.js("T.colorOfPerson('Beto')"), "", "sem a CronologIA, sem cor")

    def test_filtro_de_terceiros(self):
        for width in (390, 1280):
            with self.subTest(largura=width):
                self.pg.set_viewport_size({"width": width, "height": 900})
                self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
                self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos", "filtro": "terc"})
                theme0 = self.pg.evaluate(THEME)
                beto, carla = '#app [data-a="pessoa-f"][data-v="Beto"]', '#app [data-a="pessoa-f"][data-v="Carla"]'
                b, c = self.pg.evaluate(BUTTON, beto), self.pg.evaluate(BUTTON, carla)
                self.assertEqual([b["ponto"], b["icone"], c["ponto"], c["icone"]], [BLUE, False, "", True], "o Beto com o pontinho azul; a Carla com o ícone")
                self.assertEqual(self.ruler(beto, '#app [data-a="banco-f"][data-v="b-azul"]'), [], "a pessoa igual ao banco (o mesmo papel, com o pontinho)")
                self.click(beto)
                b = self.pg.evaluate(BUTTON, beto)
                self.assertEqual([b["borda"], b["fundo"]], self.pg.evaluate(INK, [BLUE, "#app .filter-chips", "transparent"]), "marcado: o fundo a 18% e a borda azuis")
                self.assertEqual(self.pg.evaluate(THEME), theme0, "o tema não muda")
                self.click(carla)
                self.assertEqual(self.pg.evaluate(BUTTON, carla)["fundo"], self.pg.evaluate(DO_APP, "#app .filter-chips"), "a Carla, sem cor, marcada na cor do app como antes")
                if width == 1280:  # a barra lateral: o quadrinho do Beto na cor dele, o da Carla como antes
                    self.assertEqual(self.js("[...document.querySelectorAll('.side-item[data-a=\"pessoa\"] .side-tile')].map(t => [t.textContent, t.classList.contains('third'), t.style.getPropertyValue('--c')])"),
                                     [["B", False, "#62B5FF"], ["C", True, ""]])
                    # Os valores da barra lateral com o R$
                    nums = self.js("[...document.querySelectorAll('.side-item .sl-num')].map(e => e.textContent)")
                    self.assertTrue(nums and all(n.startswith("R$ ") for n in nums), nums)
                self.photo(f"pessoas-cor-filtro-{width}.png")

    def test_grupos_por_dono(self):
        self.open_(base(bancos=BANKS, investimentos=INVS), ui={"tab": "investimentos"})
        self.assertEqual(self.js("T.groups(T.S.d.investimentos, 'dono').filter(g => g.k !== 'Meu').map(g => [g.k, g.cor])"),
                         [["Beto", "#62B5FF"], ["Carla", "var(--c3)"]], "o grupo do Beto na cor dele; o da Carla, a da ordem")

    def test_quem_recebe(self):
        self.js("(window.__od = T.api.avisoPessoas, T.api.avisoPessoas = async () => (a), T.S.avisoPessoas = undefined, T.S.avisoPedido = null, true)", {"pessoas": PEOPLE_LIST})
        self.addCleanup(lambda: self.js("(T.api.avisoPessoas = window.__od, T.S.avisoPessoas = undefined, T.S.avisoPedido = null, true)"))
        self.open_(base(bancos=BANKS, ajustes={"dicas_aviso": True, "dicas_para": ["person.ana"]}))
        self.go_to_more("config", "opcoes")
        self.pg.wait_for_selector("#op-dicas .who-p")
        ana, beto = '#op-dicas [data-v="person.ana"]', '#op-dicas [data-v="person.beto"]'
        a, b = self.pg.evaluate(BUTTON, ana), self.pg.evaluate(BUTTON, beto)
        self.assertEqual([a["ponto"], a["icone"], b["ponto"], b["icone"]], [PINK, False, "", True])
        self.assertEqual([a["borda"], a["fundo"]], self.pg.evaluate(INK, [PINK, "#op-dicas .sub-box", "transparent"]), "a Ana marcada no fundo e na borda rosa")
        self.click(beto)
        self.assertEqual(self.ruler(ana, beto), [], "a pessoa com cor igual à sem cor (as duas marcadas)")
        self.photo("pessoas-cor-quem-recebe-390.png")


if __name__ == "__main__":
    unittest.main()
