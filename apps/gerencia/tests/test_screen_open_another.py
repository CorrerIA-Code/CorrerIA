"""O botão em toda janela que cria, além do lançamento e do investimento: a Nova categoria, o Novo banco, a Nova oportunidade, o Novo benefício
(também as milhas) e o Lançar horas. Com contorno, à esquerda do Adicionar verde, do mesmo tamanho; grava, deixa a janela aberta e limpa, com o
que se repete, avisa «Adicionado. Pode adicionar o próximo.» e não põe entrada nova no histórico. Não aparece ao editar nem no Duplicar. O relógio
da tela fica em 02/11/2026. Dados inventados (Ana, Beto, Carla, Banco Azul)."""
import unittest

from tests.screen_base import BANKS, Screen, base, sync_playwright
from tests.test_screen_hours import is_enabled

ADDED = "Adicionado. Pode adicionar o próximo."
ANOTHER_ONE = '#sheets .dialog-footer .btn.other'
CDB = {"id": "i-cdb", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "valor": 1000, "data_valor": "2026-11-01", "indexador": "cdi_pct",
       "taxa": 100, "liquidez": "diaria", "vencimento": None, "titular": "meu", "terceiro": ""}
BAKERY = {"id": "l1", "tipo": "despesa", "descricao": "Padaria", "valor": 12.5, "categoria": "c-mercado", "conta": "k-verde", "cartao": False,
           "data": "2026-11-01", "pago": True, "obs": ""}


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestAddAndOpenAnother(Screen):
    maxDiff = None

    def foot(self):
        """Os botões do pé da janela de cima: [ação, nome, é o outro, é o verde]."""
        return self.js("[...document.querySelectorAll('#sheets .dialog-footer .btn')].map(b => [b.dataset.a, b.textContent.trim(), b.classList.contains('other'), b.classList.contains('pri')])")

    def open_dialog(self, expr, d=None):
        self.open_(d or base(bancos=BANKS, investimentos=[CDB], lancamentos=[BAKERY], metas=[], beneficios=[]))
        self.js(f"({expr}, true)")
        self.wait()

    def other(self):
        """Toca no Adicionar e abrir outro e confere o de sempre: o aviso, a janela aberta, nenhuma janela nem entrada a mais."""
        title, h = self.sheet(), self.js("history.length")
        self.click(ANOTHER_ONE)
        self.assertEqual(self.notice(), ADDED)
        self.assertEqual((self.sheet(), self.levels_list(), self.js("history.length")), (title, 1, h), "a mesma janela, sem entrada no histórico")

    def test_o_pe_de_cada_janela_que_cria(self):
        dialogs = (("T.openCategory(null, 'despesa')", "cat-salvar"), ("T.openBank(null)", "b-salvar"), ("T.openGoal(null)", "fmeta-salvar"),
                   ("T.openBenefit(null)", "fben-salvar"), ("T.openEntry(null, { tipo: 'receita' })", "lf-salvar"), ("T.openInvestment(null)", "f-salvar"))
        # o ícone à vista, a altura (50 px) e a largura de cada botão do pé
        measure = """[...document.querySelectorAll('#sheets .dialog-footer .btn')].map(b => { const s = b.querySelector(':scope > svg');
          return [!!s && s.getBoundingClientRect().width > 0, b.offsetHeight, Math.round(b.getBoundingClientRect().width)]; })"""
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        for w in (390, 320):
            self.pg.set_viewport_size({"width": w, "height": 700})
            for expr, action in dialogs:
                self.open_dialog(expr)
                name = "Adicionar e abrir outro" if action == "lf-salvar" else "Adicionar e abrir outro"
                self.assertEqual(self.foot(), [[action, name, True, False], [action, "Adicionar", False, True]], expr)
                (ic1, h1, l1), (ic2, h2, l2) = self.js(measure)
                self.assertEqual((ic1, ic2, h1, h2), (True, True, 50, 50), f"{w} px, {expr}: com o ícone, nos 50 px")
                self.assertEqual(l1, l2, f"{w} px, {expr}: os dois do mesmo tamanho")

    def test_ao_editar_nao_aparece(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB], lancamentos=[BAKERY], categorias=[{"id": "c-pet", "nome": "Pet", "tipo": "despesa", "cor": "#FF77A9"}],
                        metas=[{"id": "mt-1", "tipo": "investido", "origem": "conta:k-ana", "valor": 5000, "ganha": "Sala VIP"}],
                        beneficios=[{"id": "bn-1", "nome": "Frete grátis", "origem": "", "tipo": "vantagem", "renova": "nunca", "desde": "2026-01-01", "usos": []}]))
        for expr in ("T.openCategory('c-pet')", "T.openBank('b-azul')", "T.openGoal('mt-1')", "T.openBenefit('bn-1')", "T.openEntry('l1')", "T.openInvestment('i-cdb')"):
            self.js(f"({expr}, true)")
            self.wait()
            self.assertEqual(self.account(ANOTHER_ONE), 0, expr)
            self.assertEqual(self.account('#sheets .dialog-footer [data-mais]'), 0, expr)
            self.js("T.closeSheet(true)")
        # o banco que se cadastra por cima do Conferir lançamentos volta para ele: sem o outro
        self.js("(T.openBank(null, 'Banco Roxo', true), true)")
        self.wait()
        self.assertEqual(self.foot(), [["b-salvar", "Adicionar", False, True]])

    def test_o_duplicar_nao_tem(self):
        """O Duplicar do lançamento e o do investimento mostravam o outro; a cópia é uma só."""
        self.open_dialog("T.openEntry('l1')")
        self.click('#sheets .dialog-footer [data-a="lf-duplicar"]')
        self.assertEqual(self.sheet(), "Nova despesa")
        self.assertEqual(self.foot(), [["lf-salvar", "Adicionar", False, True]])
        self.click('#sheets .dialog-footer [data-a="lf-salvar"]')
        self.assertIsNone(self.sheet())
        self.assertEqual([l["descricao"] for l in self.data()["lancamentos"]], ["Padaria", "Padaria"])
        self.js("(T.openInvestment('i-cdb'), true)")
        self.wait()
        self.click('#sheets .dialog-footer [data-a="f-duplicar"]')
        self.assertEqual(self.sheet(), "Duplicar investimento")
        self.assertEqual(self.foot(), [["f-salvar", "Adicionar", False, True]])
        self.js("(T.openEntry(null, { tipo: 'despesa' }), true)")
        self.wait()
        self.assertEqual(self.account(ANOTHER_ONE), 1, "uma janela nova depois do Duplicar tem o outro de novo")

    def test_nova_categoria(self):
        self.open_dialog("T.openCategory(null, 'despesa')")
        self.click('#sheets [data-a="cat-tipo"][data-v="receita"]')
        self.fill_in("#cat-nome", "Aluguel recebido")
        self.other()
        self.assertEqual(self.js("[T.FC.id, T.FC.nome, T.FC.tipo, document.activeElement.id]"), [None, "", "receita", "cat-nome"], "a próxima, do mesmo tipo")
        self.assertEqual(self.pg.input_value("#cat-nome"), "")
        self.click('#sheets [data-a="cat-salvar"]:not([data-mais])')
        self.assertEqual(self.pg.input_value("#cat-nome"), "", "sem nome: o erro, e a janela fica")
        self.assertEqual(self.text("#sheets .msg-error"), "Dê um nome.")
        self.fill_in("#cat-nome", "Bicos")
        self.click('#sheets [data-a="cat-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.notice(), "Categoria criada")
        new_list = [(c["nome"], c["tipo"]) for c in self.data()["categorias"] if c["nome"] in ("Aluguel recebido", "Bicos")]
        self.assertEqual(new_list, [("Aluguel recebido", "receita"), ("Bicos", "receita")])

    def test_novo_banco_com_as_mesmas_pessoas(self):
        self.open_dialog("T.openBank(null)")
        self.fill_in("#b-name", "Banco Roxo")
        self.fill_in('#sheets [data-fbc="pessoa"][data-i="0"]', "Carla")
        self.click('#sheets [data-a="bc-add"]')
        self.fill_in('#sheets [data-fbc="pessoa"][data-i="1"]', "Beto")
        color = self.js("T.FB.cor")
        self.other()
        self.assertEqual(self.js("[T.FB.id, T.FB.nome, T.FB.contas.map(c => c.pessoa), document.activeElement.id]"), [None, "", ["Carla", "Beto"], "b-name"])
        self.assertNotEqual(self.js("T.FB.cor"), color)
        self.fill_in("#b-name", "Banco Lilás")
        self.click('#sheets [data-a="b-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        bs = {b["nome"]: [c["pessoa"] for c in b["contas"]] for b in self.data()["bancos"]}
        self.assertEqual((bs["Banco Roxo"], bs["Banco Lilás"]), (["Carla", "Beto"], ["Carla", "Beto"]))
        ids = [c["id"] for n in ("Banco Roxo", "Banco Lilás") for b in self.data()["bancos"] if b["nome"] == n for c in b["contas"]]
        self.assertEqual(len(set(ids)), 4, "cada conta com o seu id")

    def test_nova_oportunidade(self):
        self.open_dialog("T.openGoal(null)")
        self.fill_in("#fmeta-gain", "Sala VIP")
        self.click('#sheets [data-a="fmeta-seg"][data-k="tipo"][data-v="gasto"]')
        self.click('#sheets [data-a="fmeta-origem"][data-v="conta:k-ana"]')
        self.click('#sheets [data-a="fmeta-seg"][data-k="periodo"][data-v="ano"]')
        self.fill_in("#fmeta-value", "3000")
        self.other()
        self.assertEqual(self.js("[T.FMETA.id, T.FMETA.ganha, T.FMETA.valor, T.FMETA.tipo, T.FMETA.origem, T.FMETA.periodo, document.activeElement.id]"),
                         [None, "", "", "gasto", "conta:k-ana", "ano", "fmeta-gain"], "a próxima com o mesmo Como, a conta e o período")
        self.fill_in("#fmeta-gain", "Upgrade de quarto")
        self.fill_in("#fmeta-value", "5000")
        self.click('#sheets [data-a="fmeta-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        self.assertEqual([(m["ganha"], m["tipo"], m["origem"], m["valor"], m.get("periodo")) for m in self.data()["metas"]],
                         [("Sala VIP", "gasto", "conta:k-ana", 3000, "ano"), ("Upgrade de quarto", "gasto", "conta:k-ana", 5000, "ano")])

    def test_novo_beneficio_e_milhas(self):
        self.open_dialog("T.openBenefit(null)")
        self.fill_in("#fben-nome", "Sala VIP")
        self.click('#sheets [data-a="fben-seg"][data-k="tipo"][data-v="saldo"]')
        self.click('#sheets [data-a="fben-seg"][data-k="moeda"][data-v="USD"]')
        self.click('#sheets [data-a="origem-modo"][data-f="fben"][data-v="conta"]')
        self.click('#sheets [data-a="fben-origem"][data-v="conta:k-ana"]')
        self.fill_in("#fben-total", "50")
        self.other()
        self.assertEqual(self.js("[T.FBEN.id, T.FBEN.nome, T.FBEN.total, T.FBEN.tipo, T.FBEN.moeda, T.FBEN.origem, document.activeElement.id]"),
                         [None, "", "", "saldo", "USD", "conta:k-ana", "fben-nome"], "o próximo com o mesmo tipo e o mesmo De onde vem")
        # as milhas também
        self.click('#sheets [data-a="fben-seg"][data-k="tipo"][data-v="milhas"]')
        self.fill_in("#fben-nome", "Programa Azul")
        self.fill_in("#fben-balance", "12000")
        self.other()
        self.assertEqual(self.js("[T.FBEN.nome, T.FBEN.tipo, T.FBEN.saldo || '', T.FBEN.era]"), ["", "milhas", "", ""], "um programa novo, que ainda troca de tipo")
        self.assertEqual(self.foot(), [["fben-salvar", "Adicionar e abrir outro", True, False], ["fben-salvar", "Adicionar", False, True]])
        self.fill_in("#fben-nome", "Programa Verde")
        self.click('#sheets [data-a="fben-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        self.assertEqual([(b["nome"], b["tipo"]) for b in self.data()["beneficios"]], [("Sala VIP", "saldo"), ("Programa Azul", "milhas"), ("Programa Verde", "milhas")])
        self.assertEqual(self.data()["beneficios"][1]["saldo"], 12000)

    def test_lancar_horas(self):
        self.open_(is_enabled())
        self.js("(T.openHours(null), true)")
        self.wait()
        self.assertEqual(self.foot(), [["horas-salvar", "Adicionar e abrir outro", True, False], ["horas-salvar", "Adicionar", False, True]])
        self.type_in("#hf-hours", "8")
        self.type_in("#hf-obs", "Projeto azul")
        self.other()
        self.assertEqual(self.js("[T.HF.horas, T.HF.data, T.HF.obs, document.activeElement.id]"), ["", "2026-11-02", "Projeto azul", "hf-hours"],
                         "as próximas no mesmo dia e com a mesma observação")
        self.type_in("#hf-hours", "2")
        self.click('#sheets [data-a="horas-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.js("T.S.d.horas.map(x => [x.horas, x.obs])"), [[8, "Projeto azul"], [2, "Projeto azul"]])


if __name__ == "__main__":
    unittest.main()
