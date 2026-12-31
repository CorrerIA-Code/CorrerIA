"""O Resumo dos Gráficos num cartão que fecha (o Abrir tudo logo abaixo do título); as Anotações no MemorIA como uma folha de caderno; as Tarefas no
ResolvIA com o ✓ ao lado e o toque que abre a janela da tarefa no ResolvIA. O app.js e o style.css lidos como texto, e o texto da folha que vem do
MemorIA (memoria_notes)."""
import os
import unittest

from _boot import server as S

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


class Screen1156(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = helpers.screen_source()
        cls.css = read("style.css")

    def body(self, start, n=2500):
        return self.js[self.js.index(start):][:n]

    def test_resumo_dos_graficos_num_cartao(self):
        v = self.body("function viewCharts() {", 4000)
        row = v.index('<div class="fold-all-line"><button type="button" class="fold-all-button" data-cabecas="section.panel > h2 > .fold-btn" data-escopo=".mscreen.charts" hidden>')
        card = v.index('<section class="panel" id="g-kpis">')
        self.assertLess(row, card, "o Abrir tudo logo abaixo do título, antes do Resumo")
        self.assertIn('<h2>${sectionIcon("gauge")}Resumo</h2>', v)
        self.assertLess(card, v.index('<div class="kpis" style="${kpiN('), "os números dentro do cartão")
        # Sem itens com valor, só os gráficos novos (num return só deles); O chart-pair depois do Resumo e, no fim, Onde está o valor; Cada um é um
        # cartão (C), e o chart_cards os põe na Ordem dos cartões (a de sempre é essa: o e2e_card_order confere a tela)
        self.assertIn('C.kpis = html`<section class="panel" id="g-kpis">', v)
        self.assertLess(card, v.index('C.valor = html`<section class="panel value" id="g-valor" data-recolhida>', card))
        self.assertLess(v.index("C.valor = html`", card), v.index("${chartCards(C, names)}", card))
        self.assertIn("#view .mscreen > section.panel", self.js, "o foldPanels fecha o cartão")
        self.assertIn(".mscreen > .fold-all-line + #g-kpis { margin-top: 0; }", self.css)

    def test_tarefas_com_o_concluir_e_o_abrir(self):
        t = self.body("function tasksHtml(it) {")
        self.assertIn('class="tchk" data-act="tarefa-concluir"', t)
        self.assertIn('aria-label="Concluir: ${t.tarefa}"', t)
        self.assertIn('button type="button" class="tabre" data-act="tarefa-abrir"', t)
        self.assertIn("const opens = canOpen(t);", t, "sem a tela do ResolvIA (nem a da CronologIA), o nome não abre nada")
        c = self.body("async function completeTask(it, k) {", 700)
        self.assertIn("st.lista = st.lista.filter((x) => x !== t);", c, "some na hora")
        self.assertIn('API.post("api/resolvia/concluir", { item: it.id, lista: t.lista, uid: t.uid || "", tarefa: t.tarefa })', c)
        self.assertIn("loadTasks(it, true);", c)
        o = self.body("function openNewResolvia(it, t = null) {", 3000)
        self.assertIn("&editar=${encodeURIComponent(t.uid || t.tarefa)}&lista=${encodeURIComponent(t.lista)}", o)
        self.assertIn('if (t) toast("O ResolvIA não abriu. Tente de novo."); else openNewTask(it);', o)
        self.assertIn('case "tarefa-concluir": if (item) completeTask(item, +b.dataset.k); break;', self.js)
        self.assertIn("if (t && canOpen(t)) openTask(item, t);", self.js)
        self.assertIn(".tchk {", self.css)

    def test_anotacao_como_folha_de_caderno(self):
        a = self.body("function annotationsHtml(it) {", 3000)
        self.assertIn("const text = a.texto || a.trecho", a, "a folha inteira; de um MemorIA de antes, o trecho")
        self.assertIn('const long = text.length > 420 || text.split("\\n").length > 9;', a)
        self.assertIn('<div class="page-sheet paper-${role}${a.letra === "normal" ? " normal" : ""}${long ? " is-long" : ""}" id="dialog-${k}">', a)
        self.assertIn('data-act="folha-toda" aria-expanded="false" aria-controls="dialog-${k}"', a)
        f = self.body("function wholeSheet(b) {", 400)
        self.assertIn('f.classList.toggle("whole")', f)
        self.assertIn('"Ler menos" : "Ler tudo"', f)
        self.assertIn(".page-sheet { --ruling: 28px;", self.css)
        self.assertIn(".page-sheet::before {", self.css, "a margem na cor do bloco")
        self.assertIn(".page-sheet.is-long:not(.whole) .dialog-x { max-height: calc(var(--ruling) * 8);", self.css)
        self.assertIn(".dialog-x { margin: 0; font-size: 15px; white-space: pre-wrap;", self.css, "as linhas da folha ficam")


class SheetText(unittest.TestCase):
    def test_o_texto_com_as_linhas(self):
        out = {"anotacoes": [
            {"bloco_id": "b1", "bloco": "Geladeira", "cor": "azul", "folhas": 2, "titulo": "Troca do filtro",
             "trecho": "Ana trocou o filtro.", "texto": "Ana   trocou o filtro.\r\n\r\nO próximo  em março.\n  ", "atualizada": "2026-11-20T10:00:00Z"},
            {"bloco_id": "b2", "bloco": "Velho", "folhas": 0, "texto": "x" * 4100},
            {"bloco_id": "b3", "bloco": "Sem texto", "folhas": 1, "texto": 7}]}
        a, b, c = S.memoria_notes(out)
        self.assertEqual(a["texto"], "Ana trocou o filtro.\n\nO próximo em março.", "os espaços a mais saem, as linhas ficam")
        self.assertEqual((a["cor"], a["atualizada"]), ("azul", "2026-11-20"))
        self.assertEqual(len(b["texto"]), 4100, "a folha inteira")
        self.assertEqual(c["texto"], "7")


if __name__ == "__main__":
    unittest.main()
