"""O Adicionar e abrir outro no Novo cômodo, na Nova categoria, no Odiar uma marca ou produto, no Novo app e também na janela que o CorrerIA abre (o
aviso adicionado, sem fechar); o Agrupar por Nenhum num grupo só, que fecha; o ícone dos botões fica (sem o display: none)."""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def body(js, head, n=6000):
    i = js.index(head)
    return js[i:i + n]


class Screen1179(unittest.TestCase):
    def setUp(self):
        self.js = helpers.screen_source()
        self.css = read("style.css")

    def test_o_outro_nas_janelas_de_criar(self):
        button = '<button type="button" class="btn other" data-outro>${ic("plus")}Adicionar e abrir outro</button>'
        for head in ("function openRoomNew", "function openCatName", "function openDislike", "function openNewPc"):
            f = body(self.js, head, 8000)
            self.assertIn(button, f, head)
            self.assertRegex(f, re.escape('if (e.target.closest("[data-outro]")) go(true);') + r"|enableForm\(entry, form, go\);", head)
            self.assertIn('toast("Adicionado. Pode adicionar o próximo.");', f, head)
        self.assertIn('if (e.target.closest("[data-outro]")) go(true);', body(self.js, "function enableForm"))
        # a categoria: só na nova; o pé com os dois botões do mesmo tamanho (a regra de todo pé de janela)
        self.assertIn('${id ? "" : html`<button type="button" class="btn other" data-outro>', body(self.js, "function openCatName"))
        self.assertIn("  display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 8px;", self.css[self.css.index("\n.dlg-f {"):][:200])
        for stale in ("so-salvar", "dois-pe", "pe-apagar", "leave-bts", "app-news-f"):
            self.assertNotIn(stale, self.js + self.css, stale)

    def test_o_outro_na_janela_do_correria(self):
        self.assertIn("const other = !item && !dup;", self.js)
        self.assertIn("dialogAdded(res.item.name, res.item.id);", self.js)
        self.assertIn("dialogAdded(res.room.name, res.room.id);", self.js)
        f = body(self.js, "function dialogAdded", 400)
        self.assertIn("if (!DIALOG || !JAN.aberta) return;", f)
        self.assertIn('notifyOutside({ novo: "adicionado", tipo: JAN.tipo,', f)
        # o que já foi avisado não vira o salvo quando a janela fecha
        self.assertIn('!before.has("i" + i.id) && !JAN.vistos.has(i.id)', self.js)
        self.assertIn('!before.has("r" + x.id) && !JAN.vistos.has(x.id)', self.js)

    def test_o_nenhum_num_grupo_so(self):
        self.assertIn('groupMarkup("comodo-fechados", `${id}::${zone || "todos"}`, "Itens", "grid"', self.js)
        self.assertIn('groupMarkup("bens-fechados", "-", "Bens", "car"', self.js)
        self.assertIn('groupMarkup("vendas-fechados", "-", "À venda", "tag"', self.js)
        self.assertIn('groupMarkup("busca-fechados", "-", items ? "Itens" : "Resultados", items ? "package" : "search"', self.js)  # Em Itens, Itens
        self.assertNotIn('<section class="zone">${rows(list)}</section>', self.js)

    def test_amados_e_odiados_em_abas(self):
        f = body(self.js, "function viewLoved", 5000)
        self.assertIn('<div class="tabs-wrap"><div class="more-tabs loved-tabs" role="tablist" aria-label="Gostos">', f)
        self.assertIn('role="tab" id="taste-tab-${k}" aria-controls="taste-tab-panel" aria-selected="${k === v}"', f)
        self.assertIn('<div class="more-panel" id="taste-tab-panel" role="tabpanel" aria-labelledby="taste-tab-${v}">', f)
        self.assertNotIn("amados-seg", self.js)
        self.assertIn('case "amados-ver": setLovedView(b.dataset.v); break;', self.js)
        self.assertIn("(loved ? setLovedView : research ? setResearchTab : setMoreTab)(keys[j]);", self.js)

    def test_os_botoes_ficam_com_o_icone(self):
        self.assertIsNone(re.search(r"\.sec-action\.two-cols > \.btn svg \{ display: none", self.css))


if __name__ == "__main__":
    unittest.main()
