"""Na tela, o Claude e o Gemini do CorrerIA nas caixas Para conversar e Para ler fotos e PDFs (a de pesquisar sem eles), a escolhida que saiu só com
o nome na caixa e o porquê no alto do cartão, e o Uso da IA com o nome, os tokens de verdade, o custo e a nota do CorrerIA. A de pesquisar com
eles quando o CorrerIA pesquisa (o pesquisar das entities) e, no Uso da IA, a busca com fonte («Claude pelo CorrerIA») também do CorrerIA. O que a
tela faz de verdade está no e2e_central."""
import os
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")

def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")

def body(js, head, n=6000):
    i = js.index(head)
    return js[i:i + n]

class Screen1184(unittest.TestCase):
    def setUp(self):
        self.js = helpers.screen_source()

    def test_as_caixas(self):
        f = body(self.js, "function renderAiPanel(slot, st)")
        self.assertIn("const toResearch = ents.filter((e) => !e.central || e.pesquisar)", f)
        self.assertIn("toResearch.map((e) => opt(e, st.search))", f, "a de pesquisar com o CorrerIA só quando ele pesquisa (1.188.0)")
        self.assertIn("${hasLeft(st.search, toResearch)}", f)
        self.assertIn("${hasLeft(st.chat)}", f)
        self.assertIn("${hasLeft(st.selected)}", f)
        self.assertFalse("não encontrada" in self.js, "a escolhida que saiu: só o nome (o sufixo cortava em 390 px)")
        self.assertIn('html`<option value="${sel}" .selected=${live(true)}>${IA_CENTRAL[sel]}</option>`', f)

    def test_o_porque_no_alto_do_cartao(self):
        f = body(self.js, "function aiReasonText(st)", 1500)
        self.assertIn('case "gone": return st.gone;', f)
        self.assertIn('(st.gone ? ` ${st.gone}` : "")', f, "a de fotos pronta: o cartão ainda diz da de conversar")
        n = body(self.js, "async function needAi()", 1400)
        self.assertIn('const outside = st.reason === "error" || st.reason === "gone";', n)
        self.assertIn('if (outside && !DIALOG) { toast(aiReasonText(st), { error: true }); return false; }', n, "sem a janela de configurar o Home Assistant")
        self.assertIn('${outside ? "" : html`<p>${ofHome().ha ? "Configure no Home Assistant:" : "Como configurar:"}</p>', n, "1.226.2: na janela do CorrerIA, só o porquê")

    def test_o_uso_da_ia(self):
        self.assertIn("if (IA_CENTRAL[id]) return IA_CENTRAL[id];", body(self.js, "function aiName(id)", 300))
        f = body(self.js, "function renderUsage(slot)", 7000)
        self.assertIn('${IA_CENTRAL[c.entity] ? "" : "≈ "}${thousandTokens(c.tokens)} tokens', f, "os tokens de verdade, sem o ≈")
        self.assertIn("c.custo_usd > 0 && usdRequest(c.custo_usd)", f)
        self.assertIn("Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos.", self.js)
        self.assertIn("daCentral: (id) => !!IA_CENTRAL[id] || Object.values(IA_CENTRAL).includes(id)", self.js, "1.188.0: também a busca com fonte")
        self.assertIn("ids = everyOne.filter(id => !fromCentral(id))", self.js, "o Claude pelo CorrerIA não leva ao Claude Console")
        self.assertIn("const usdRequest = v => `US$\\u00a0${(v >= 0.01 ? v.toFixed(2) : v.toFixed(4)).replace('.', ',')}`;", self.js)

if __name__ == "__main__":
    unittest.main()
