"""O Procurar do alto mostra só as listas de todas as abas e, em cada uma, só as linhas que casam; a busca de dentro de cada lista saiu. O app.js
lido como texto."""
import os
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


class Screen1154(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = helpers.screen_source()

    def test_procurar_no_alto_com_o_abrir_tudo_ao_lado(self):
        self.assertIn('const search = searchField("pesq", "Procurar nas pesquisas", fold);', self.js)
        self.assertIn('return html`<div class="mscreen research">${search}${query ? "" : bar}${keyed(', self.js)

    def test_procurando_as_listas_de_todas_as_abas(self):
        self.assertIn('const query = hasSearch("pesq");', self.js)
        self.assertIn('const panel = query ? html`<div class="more-panel research-everything" id="pp" aria-label="${researchName()}">${researchLists(T)}</div>`', self.js)
        for f in ("researchNewsLists()", "researchRecList()", "researchPairList()"):
            self.assertIn(f, self.js[self.js.index("function researchLists(T) {"):][:400])
        # o primeiro caractere e o campo vazio de novo desenham a tela; o X também; o load_research carrega as três
        self.assertIn('if ((k === "config" || k === "pesq") && before !== hasSearch(k)) { renderView(false); return; }', self.js)
        x = self.js[self.js.index('case "busca-x": {'):][:600]  # O X (e o Limpar) é quem apaga: o input do campo faz o resto
        self.assertIn('inp.value = ""; inp.focus();', x)
        self.assertIn('inp.dispatchEvent(new Event("input", { bubbles: true }));', x)
        self.assertIn('const tabs = hasSearch("pesq") ? researchTabs().map(([k]) => k) : [researchTab(base.tab)];', self.js)

    def test_linha_por_linha_e_sem_a_busca_de_cada_lista(self):
        self.assertIn('for (const sec of $$("#view #pp.research-everything > section.panel")) {', self.js)
        self.assertIn('const lis = $$(".nlist > li[data-busca]", sec);', self.js)
        self.assertNotIn('k === "pesq" ? $$("#pp > section.panel")', self.js)
        for stale in ("buscaHtml(", "filtraBusca(", "newsAppsBusca", "NEWS_BUSCA", 'data-input="news-apps-busca"'):
            self.assertNotIn(stale, self.js)
        # cada lista, ao chegar, passa pela busca do alto
        for f in ("function renderNews()", "function renderRecAll()", "function renderParAll()", "function renderNewsApps()"):
            body = self.js[self.js.index(f):]
            self.assertIn("applySearches();", body[:body.index("\n}")])


if __name__ == "__main__":
    unittest.main()
