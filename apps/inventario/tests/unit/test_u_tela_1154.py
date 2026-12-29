"""O Procurar do alto mostra só as listas de todas as abas e, em cada uma, só as linhas que casam; a busca de dentro de cada lista saiu. O app.js
lido como texto."""
import os
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def ler(nome):
    with open(os.path.join(WEB, nome), encoding="utf-8") as f:
        return f.read()


class Tela1154(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = helpers.screen_source()

    def test_procurar_no_alto_com_o_abrir_tudo_ao_lado(self):
        self.assertIn('const busca = campoBusca("pesq", "Procurar nas pesquisas", dobrar);', self.js)
        self.assertIn('return html`<div class="mscreen pesq">${busca}${procura ? "" : bar}${keyed(', self.js)

    def test_procurando_as_listas_de_todas_as_abas(self):
        self.assertIn('const procura = temBusca("pesq");', self.js)
        self.assertIn('const panel = procura ? html`<div class="more-panel pesq-tudo" id="pp" aria-label="${pesqNome()}">${pesqListas(T)}</div>`', self.js)
        for f in ("pesqNovListas()", "pesqRecLista()", "pesqParLista()"):
            self.assertIn(f, self.js[self.js.index("function pesqListas(T) {"):][:400])
        # o primeiro caractere e o campo vazio de novo desenham a tela; o X também; o loadPesq carrega as três
        self.assertIn('if ((k === "config" || k === "pesq") && antes !== temBusca(k)) { renderView(false); return; }', self.js)
        x = self.js[self.js.index('case "busca-x": {'):][:600]  # O X (e o Limpar) é quem apaga: o input do campo faz o resto
        self.assertIn('inp.value = ""; inp.focus();', x)
        self.assertIn('inp.dispatchEvent(new Event("input", { bubbles: true }));', x)
        self.assertIn('const abas = temBusca("pesq") ? pesqTabs().map(([k]) => k) : [pesqTab(base.tab)];', self.js)

    def test_linha_por_linha_e_sem_a_busca_de_cada_lista(self):
        self.assertIn('for (const sec of $$("#view #pp.pesq-tudo > section.panel")) {', self.js)
        self.assertIn('const lis = $$(".nlist > li[data-busca]", sec);', self.js)
        self.assertNotIn('k === "pesq" ? $$("#pp > section.panel")', self.js)
        for velho in ("buscaHtml(", "filtraBusca(", "newsAppsBusca", "NEWS_BUSCA", 'data-input="news-apps-busca"'):
            self.assertNotIn(velho, self.js)
        # cada lista, ao chegar, passa pela busca do alto
        for f in ("function renderNews()", "function renderRecAll()", "function renderParAll()", "function renderNewsApps()"):
            corpo = self.js[self.js.index(f):]
            self.assertIn("aplicarBuscas();", corpo[:corpo.index("\n}")])


if __name__ == "__main__":
    unittest.main()
