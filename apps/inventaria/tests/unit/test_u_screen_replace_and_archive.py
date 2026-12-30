"""Substituir e Arquivar um consumível na tela. O app.js, o style.css, o index.html e a prévia lidos como texto: o derive com os arquivados fora da
lista, o bloco da ficha, a janela, os Arquivados (N), o tipo do Buscar e os Pareceres."""
import os
import unittest

from _boot import helpers

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
WEB = os.path.join(ROOT, "app", "web")


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


class Screen1157(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = helpers.screen_source()
        cls.css = read(WEB, "style.css")
        cls.html = read(WEB, "index.html")
        cls.prev = read(ROOT, "preview", "preview.js")

    def body(self, start, n=2500):
        return self.js[self.js.index(start):][:n]

    def test_derive_tira_os_arquivados(self):
        self.assertIn("const aliveItems = S.items.filter((i) => !i.archived), fileItems = cons ? S.items.filter((i) => i.archived && i.room === cons.id) : [];", self.js)
        self.assertIn("const allItems = [...items, ...fileItems]", self.js)
        self.assertIn("for (const i of allItems) byId.set(i.id, i);", self.js, "a ficha de um arquivado abre")

    def test_a_ficha_e_a_janela(self):
        self.assertIn('<div class="inews item-files" data-slot="item-arq">${fileHtml(it)}</div>', self.js)
        a = self.body("function fileHtml(it) {")
        for t in ('"item-reativar", "archive-restore", "Voltar a usar", " primary"', '"item-substituir", "swap", "Substituir"', '"item-arquivar", "archive", "Arquivar"', "no lugar:"):
            self.assertIn(t, a)
        j = self.body("function openReplace(it) {", 14000)
        for t in ('aria-required="true"', 'refuse(form.nome)', "api/items/${encodeURIComponent(it.id)}/substitute", 'value="" checked>${icTxt("plus", "Um novo")}', 'value="" checked>${icTxt("check", "A mesma")}',
                  "onAction: () => undoReplacement(res, before)", "storeFields(entry)"):
            self.assertIn(t, j)
        d = self.body("async function undoReplacement(res, before) {", 900)
        self.assertIn("if (res.criado) {", d)
        self.assertIn('else if (before) { r = await API.post("api/items/bulk", { items: [before] });', d)  # Volta como estava, com o dia em que foi arquivado
        for c in ('case "item-substituir": if (item) openReplace(item); break;', 'case "item-arquivar": if (item) archiveItem(item, true); break;',
                  'case "item-reativar": if (item) archiveItem(item, false); break;'):
            self.assertIn(c, self.js)
        self.assertIn('<symbol id="i-swap"', self.html)
        self.assertIn(":is(.item-sale, .item-files, .item-lent, .item-car-row) .sale-b { display: grid", self.css)

    def test_arquivados_no_fim_no_buscar_e_nos_pareceres(self):
        self.assertIn('<details class="news-out archived"', self.js)
        self.assertIn("Arquivados (${int(its.length)})", self.js)
        self.assertIn('D.arqItems.length && ["arquivados", "Consumíveis arquivados"]', self.js)
        self.assertIn('else if (kind === "arquivados") list = D.arqItems;', self.js)
        self.assertIn('<details class="news-out research-file"', self.js)
        self.assertIn("const file = D.arqItems.filter((it) => res[it.id])", self.js)

    def test_a_previa_imita_o_servidor(self):
        self.assertIn("(archive|substitute)$/", self.prev)
        self.assertIn("return { antigo: clone(it), novo: clone(nv), criado: created, reativado: reactivated, rev: bump() };", self.prev)


class SheetPaper(unittest.TestCase):
    """O papel e a letra do bloco do MemorIA na folha da ficha."""

    def test_o_servidor_guarda_o_papel_e_a_letra(self):
        from _boot import server as S
        out = {"anotacoes": [
            {"bloco_id": "b1", "bloco": "Geladeira", "papel": "quadriculado", "letra": "normal", "texto": "Ana trocou o filtro."},
            {"bloco_id": "b2", "bloco": "Rex", "papel": "pontilhado", "letra": "mao"},
            {"bloco_id": "b3", "bloco": "Aurora", "papel": "liso"},
            {"bloco_id": "b4", "bloco": "Velho"},
            {"bloco_id": "b5", "bloco": "Errado", "papel": "<b>", "letra": 1}]}
        got = [(a["papel"], a["letra"]) for a in S.memoria_notes(out)]
        self.assertEqual(got, [("quadriculado", "normal"), ("pontilhado", "mao"), ("liso", "mao"), ("pautado", "mao"), ("pautado", "mao")],
                         "sem o papel (um MemorIA de antes) ou fora da lista, o pautado; a letra, à mão")

    def test_a_folha_com_a_classe_do_papel(self):
        js = helpers.screen_source()
        self.assertIn('const PAPER_ROLES = ["pautado", "quadriculado", "pontilhado", "liso"];', js)
        self.assertIn('const role = PAPER_ROLES.includes(a.papel) ? a.papel : "pautado";', js)
        self.assertIn('<div class="page-sheet paper-${role}${a.letra === "normal" ? " normal" : ""}', js)

    def test_o_css_de_cada_papel_e_a_letra(self):
        css = read(WEB, "style.css")
        for t in (".page-sheet:not(.paper-pautado)::before { content: none; }", ".page-sheet.paper-quadriculado {", ".page-sheet.paper-pontilhado { background: radial-gradient(",
                  ".page-sheet.paper-liso { background: var(--surface-2); }", '.page-sheet:not(.normal) .dialog-t, .page-sheet:not(.normal) .dialog-x { font-family: "Caveat",',
                  '@font-face { font-family: "Caveat"; src: url("fonts/caveat.woff2") format("woff2");'):
            self.assertIn(t, css)
        self.assertTrue(os.path.isfile(os.path.join(WEB, "fonts", "caveat.woff2")))
        self.assertTrue(os.path.isfile(os.path.join(WEB, "fonts", "OFL-Caveat.txt")), "a licença da fonte vai junto")
        self.assertIn("family=Caveat:wght@400;700", read(ROOT, "tools", "build_preview.py"), "na prévia, do Google Fonts")


if __name__ == "__main__":
    unittest.main()
