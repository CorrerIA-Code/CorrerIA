"""No Substituir, os quadrinhos «Trazer de mensagem ou foto». O app.js, o style.css, o index.html e a prévia lidos como texto (o resto, no
e2e_replace_ai)."""
import os
import unittest

from _boot import helpers

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
WEB = os.path.join(ROOT, "app", "web")


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


class Screen1161(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = helpers.screen_source()
        cls.css = read(WEB, "style.css")
        cls.html = read(WEB, "index.html")
        cls.prev = read(ROOT, "preview", "preview.js")
        i = cls.js.index("function openReplace(it) {")
        cls.sb = cls.js[i:cls.js.index("\n/* ", i)]

    def test_os_quadrinhos_da_familia_so_com_a_ia(self):
        self.assertIn('${aiOn() ? html`<div class="field imp-field" data-sb-ler><span class="lbl">${oti("scan")}Trazer de mensagem ou foto</span>', self.sb)
        for t in ('data-sb-imp="texto">${ic("paste")}<span>Colar mensagem</span>', 'data-sb-imp="arquivos">${ic("image")}<span>Escolher fotos ou PDF</span>',
                  'data-sb-imp="camera"', "<small>Precisa de endereço seguro</small>"):  # O texto da família
            self.assertIn(t, self.sb)
        self.assertNotIn("imp-help", self.sb)
        self.assertNotIn("Em http a câmera", self.js)
        self.assertIn('<symbol id="i-paste"', self.html)

    def test_le_e_preenche_sem_gravar(self):
        for t in ('API.post("api/ai/consumivel", { texto: text, antigo: it.id, anexos:', 'form.nome.value = x.name || "";',
                  'input[name="sb-dur"][value="${+x.dur}"]', 'toast("Preenchido pela IA: confira e toque em Substituir")',
                  'inp.accept = "image/*,application/pdf"; inp.multiple = MULTI_PICK;', 'camera((files) => readWith({ files }), { max: Infinity, title: "Digitalizar com IA" })'):
            self.assertIn(t, self.sb)
        self.assertIn('if (k === "texto") pasteMessage((text) => readWith({ texto: text }));', self.sb, "a mesma janela do Novo item")
        self.assertIn('if (!message) { refuse(field); return; }', self.js, "a mensagem vazia é recusada")

    def test_o_substituir_leva_o_que_a_ia_leu_e_as_fotos(self):
        self.assertIn('if (!id && L.lido) { extra.details = L.lido.details; if (L.lido.cat) extra.cat = L.lido.cat; extra.source = "ia"; }', self.sb)
        self.assertIn("extra.photos.push(await uploadPhoto(", self.sb)
        self.assertIn('const newList = attachments.filter((a) => a.blob)', self.sb, "as fotos, os PDFs não")
        self.assertIn('data-sb-rm="${i}" tabindex="-1"', self.sb, "o X de cada foto fora do Tab")

    def test_o_estilo_e_a_previa(self):
        self.assertRegex(self.css, r"\.imp-tiles \{ display: grid; grid-template-columns: repeat\(3, minmax\(0, 1fr\)\);")
        self.assertIn(".imp-tile {\n  min-height: 100px;", self.css, "os três da mesma altura")
        self.assertNotRegex(self.css, r"\.imp-tile[^{]*:hover", "passar o mouse não pinta nada")
        self.assertIn('path === "api/ai/consumivel"', self.prev)
        self.assertIn('source: body.source || "manual" }, false);', self.prev)


if __name__ == "__main__":
    unittest.main()
