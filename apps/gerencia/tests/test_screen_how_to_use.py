"""Na tela: a resposta com o Abrir, que leva à tela, à aba e ao cartão certos; o endereço /ir/… que a Conversa do CorrerIA usa; e todo caminho
escrito no manual (o DOCS.md), aberto um por um. O pedido à IA e a ferramenta estão em test_how_to_use.py. A casa é inventada. Com GERENCIA_FOTOS,
as capturas vão para a pasta."""
import os
import unittest
from urllib.parse import quote

from tests import test_screen_new_item as N
from tests.base import RAIZ
from tests.screen_base import Tela, base
from shared import manual

MANUAL = manual.Manual("GerencIA", [os.path.join(RAIZ, "DOCS.md")])
PERGUNTA = "Como faço para dividir um gasto?"
FLUXO = ["Mais", "Configurações", "Opções", "Fluxo de caixa"]
RESPOSTA = "Primeiro, ligue **Dividir gastos** em Mais › Configurações › Opções › Fluxo de caixa. Depois, na despesa, ligue **Dividir este gasto** e diga com quem."
CONVERSA = [{"id": "m1", "papel": "eu", "texto": PERGUNTA}, {"id": "m2", "papel": "ia", "texto": RESPOSTA, "caminhos": [FLUXO]}]
TUDO = {k: True for k in ("ia", "integracao", "bens", "correria", "dicas", "oportunidades", "email", "compras", "openfinance", "hora_on", "financia", "reembolsos", "dividir", "sensores")}
# as telas do próprio Home Assistant, que o manual também escreve
DO_HA = {"Aplicativos", "Aplicativo complementar", "Pessoas"}
ABRE = """async (nomes) => { const mapa = abreCaminho.mapa(nomes), sabe = abreCaminho.sabe(nomes, mapa); if (!sabe) return 'sem tela';
  const el = await abreCaminho.ir(nomes, Object.assign(mapa, { espera: 600 })), d = t => t.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  return !sabe.resto.length || (el && d(el.textContent).includes(d(nomes[nomes.length - 1]))) ? '' : 'não achei'; }"""


class NaTela(Tela):
    def setUp(self):
        self.pg.clock.set_system_time("2026-11-02T10:00:00-03:00")  # o relógio anda: o Abrir procura o lugar por um tempo

    def foto(self, nome):
        if os.environ.get("GERENCIA_FOTOS"):
            self.pg.wait_for_timeout(300)
            self.pg.screenshot(path=os.path.join(os.environ["GERENCIA_FOTOS"], f"ge-como-usar-{nome}.png"))

    def conversa(self, msgs):
        self.js("(window.__chat0 = window.__chat0 || T.api.chatEnviar, T.api.chatEnviar = () => Promise.resolve({ mensagens: a }), true)", msgs)
        self.addCleanup(self.js, "(T.api.chatEnviar = window.__chat0, true)")

    def test_a_resposta_com_o_abrir(self):
        self.conversa(CONVERSA)
        for largura, tema in ((390, "escuro"), (320, "claro"), (1280, "claro")):
            with self.subTest(largura=largura):
                self.pg.set_viewport_size({"width": largura, "height": 844 if largura < 1000 else 800})
                self.abrir(base())
                self.js("(localStorage.setItem('gerencia.fechadas', JSON.stringify(['op-caixa'])), T.store.set('tema', a), T.render(), true)", tema)
                self.js("(T.abrirChat(), true)")
                self.pg.wait_for_selector("#ch-txt")
                self.pg.fill("#ch-txt", PERGUNTA)
                self.pg.click('#folhas [data-a="ch-enviar"]:not([disabled])')
                self.pg.wait_for_selector(".ch-tela")
                self.assertEqual(self.pg.inner_text(".ch-tela").split("\n"), ["Fluxo de caixa", "Mais › Configurações › Opções", "Abrir"])
                self.assertTrue(self.js("""(() => { const r = s => document.querySelector(s).getBoundingClientRect(), f = r('#folhas .folha'), t = r('.ch-tela'), b = r('.ch-tela .btn');
                    return t.left >= f.left && t.right <= f.right && b.right <= t.right && b.left >= t.left && b.height >= 44 && document.querySelector('.folha-corpo').scrollWidth <= document.querySelector('.folha-corpo').clientWidth; })()"""), "nada passa da largura")
                self.assertTrue(self.js("(b => getComputedStyle(b).backgroundColor)(document.querySelector('.ch-tela .btn'))") in ("rgba(0, 0, 0, 0)", "transparent"), "o Abrir é de contorno")
                self.foto(f"resposta-{largura}")
                self.pg.click('.ch-tela [data-a="ch-abrir"]')
                self.pg.wait_for_selector("#op-caixa")
                self.pg.wait_for_function("() => { const r = document.querySelector('#op-caixa h2').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }")
                self.assertIsNone(self.folha(), "a Conversa fechou")
                self.assertEqual(self.texto("#app .mais-abas .on"), "Opções")
                self.assertTrue(self.pg.is_visible('#op-caixa [data-k="dividir"]'), "o cartão está aberto")
                self.assertFalse(self.dados()["ajustes"].get("dividir"), "nada é ligado sozinho")
                self.foto(f"abriu-{largura}")

    def test_sem_a_tela_nao_ha_o_abrir(self):
        """Um caminho que esta casa não tem (os Financiamentos desligados) não vira botão, e a resposta comum também não."""
        self.abrir(base())
        self.conversa([CONVERSA[0], {"id": "m2", "papel": "ia", "texto": "Fica em Mais › Financiamentos.", "caminhos": [["Mais", "Financiamentos"]]}, {"id": "m3", "papel": "ia", "texto": "O saldo é R$ 10,00."}])
        self.js("(T.abrirChat(), true)")
        self.pg.wait_for_selector("#ch-txt")
        self.pg.fill("#ch-txt", "Onde ficam os financiamentos?")
        self.pg.click('#folhas [data-a="ch-enviar"]:not([disabled])')
        self.pg.wait_for_function("() => document.querySelectorAll('.ch-msg.ia').length === 2")
        self.assertEqual(self.conta(".ch-tela"), 0)

    def test_todo_caminho_do_manual_existe_na_tela(self):
        d = base()
        d["ajustes"].update(TUDO)
        d["investimentos"].append({"id": "i-tv", "nome": "TV", "tipo": "bens", "valor": 2000, "data_valor": "2026-11-02", "indexador": "deprecia", "taxa": 10, "liquidez": "diaria", "titular": "meu"})
        self.abrir(d)
        self.js("(T.S.atalho = T.S.atalho || '/app/teste', true)")
        ruins = []
        for nomes in MANUAL.conhecidos():
            r = self.pg.evaluate(ABRE, list(nomes))
            if r and not (r == "sem tela" and nomes[2:3] and nomes[2] in DO_HA):
                ruins.append(f"{' › '.join(nomes)}: {r}")
        self.assertEqual(ruins, [])
        self.pg.evaluate(ABRE, ["Mais", "Relatório", "Financeiro"])
        self.assertEqual(self.texto("#app .mais-abas .on"), "Financeiro", "a aba do Relatório também abre")
        self.pg.evaluate(ABRE, ["Mais", "Relatório"])
        self.assertEqual(self.texto("#app .mais-abas .on"), "Patrimônio")


@unittest.skipUnless(N.sync_playwright, "precisa do playwright")
class PeloHomeAssistant(unittest.TestCase):
    """O Abrir da Conversa do CorrerIA: /ir/Mais/Configurações/Opções/Fluxo de caixa, que o Home Assistant passa para a página, no servidor de verdade."""
    setUpClass = classmethod(N.TestJanelaDoCorreria.setUpClass.__func__)
    tearDownClass = classmethod(N.TestJanelaDoCorreria.tearDownClass.__func__)
    tearDown = N.TestJanelaDoCorreria.tearDown
    fr = N.TestJanelaDoCorreria.fr

    def test_o_endereco_abre_o_cartao(self):
        self.pg.evaluate("() => abrir('')")
        self.fr.wait_for_selector('#nav [data-a="novo"]')
        self.fr.evaluate("() => localStorage.setItem('gerencia.fechadas', JSON.stringify(['op-caixa']))")
        for p in ("/ir/%", "/ir/Mais/Foguetes", "/ir/" + "/".join(quote(n) for n in FLUXO)):  # um endereço quebrado não faz nada
            self.pg.evaluate("p => ordem({type: 'home-assistant/properties', route: {prefix: '/app/teste', path: p}}, '*')", p)
        self.fr.wait_for_selector('#op-caixa [data-k="dividir"]')
        self.fr.wait_for_function("() => { const r = document.querySelector('#op-caixa h2').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }")


if __name__ == "__main__":
    unittest.main()
