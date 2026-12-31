"""Na tela: o Vou pedir de volta na despesa, Mais › Reembolsos com o Já pedi, O dinheiro caiu e o Não vai voltar, os Avisos do Agora; e as contas da
tela contra as do refund.py. Pessoas e valores inventados; o relógio parado em 02/11/2026."""
import copy
import json
import os
import sys
import unittest
from datetime import date

from tests.screen_base import BANKS, WIDTH, RULER, Screen, base, spaces

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from services import refund as R  # noqa: E402

PHOTOS = os.environ.get("GE_FOTOS", "")
TODAY = date(2026, 11, 2)
PLAN_DATA = {"a": "plano"}
COMPANY = {"a": "empresa", "prazo": 30}


def expense(id, name, value, data, refund_payment=PLAN_DATA, **x):
    return {"id": id, "tipo": "despesa", "descricao": name, "valor": value, "categoria": "c-saude", "conta": "k-ana", "cartao": False, "data": data, "pago": True, "obs": "",
            **({"reembolso": refund_payment} if refund_payment is not False else {}), **x}


def input_data(id, name, value, data, category="", account="k-ana", **x):
    return {"id": id, "tipo": "receita", "descricao": name, "valor": value, "categoria": category, "conta": account, "cartao": False, "data": data, "pago": True, "obs": "", **x}


RECURRING = {"id": "r-tel", "tipo": "despesa", "descricao": "Telefone", "valor": 60, "dia": 1, "inicio": "2026-01", "fim": None, "categoria": "", "conta": "k-ana", "cartao": False, "obs": ""}
HOME = [
    expense("l-consulta", "Consulta da Ana", 400, "2026-10-20"),
    expense("l-fisio", "Fisioterapia", 600, "2026-09-20", {"a": "plano", "pedido": "2026-09-25"}),
    expense("l-hotel", "Hotel da reunião em outra cidade", 890.5, "2026-10-15", {"a": "empresa", "prazo": 60, "pedido": "2026-10-21"}, categoria="c-transporte"),
    expense("l-jantar", "Jantar do Beto", 120, "2026-10-31", {"a": "pessoa", "nome": "Beto", "prazo": 0}, categoria="c-lazer"),
    expense("l-exame", "Exame", 200, "2026-09-10", {"a": "plano", "pedido": "2026-09-11", "entrada": "l-dep", "ok": "2026-10-01"}),
    expense("l-vacina", "Vacina", 90, "2026-09-12", {"a": "plano", "desistiu": "2026-10-02"}),
    input_data("l-dep", "Pix do plano", 150, "2026-10-01", "c-reembolso"),
    input_data("l-pix", "Depósito", 320, "2026-10-28"),
    input_data("l-sal", "Salário", 5000, "2026-10-30", "c-salario"),
]


class Refunds(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.pg.emulate_media(color_scheme="light")
        super().tearDown()

    def photo(self, name):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            self.pg.screenshot(path=f"{PHOTOS}/ge-rb-{name}.png")

    def widths(self, name, scroll=""):
        """390, 320 e 1280 px, no claro, e 390 no escuro: nada passa da largura nem é cortado."""
        for w in (320, 390, 1000, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.clientWidth === w", arg=w)
            if scroll:
                self.pg.locator(scroll).first.scroll_into_view_if_needed()
            r = self.js(WIDTH)
            self.assertEqual((r["passa"], r["fora"], [x for x in r["cortados"] if x != "Fechar tudo"]), (False, [], []), (name, w))  # o Fechar tudo da janela, em 320 px, fica só com o ícone
            self.photo(f"{name}-{w}")
            if PHOTOS and w in (390, 1280):
                self.pg.emulate_media(color_scheme="dark")
                self.photo(f"{name}-{w}-escuro")
                self.pg.emulate_media(color_scheme="light")
        self.pg.set_viewport_size({"width": 390, "height": 844})

    def home(self, *ls, is_enabled=True, recurrings=(), settings=None, **x):
        self.open_(base(bancos=BANKS, lancamentos=copy.deepcopy(list(ls)), recorrencias=copy.deepcopy(list(recurrings)), ajustes={"reembolsos": is_enabled, **(settings or {})}, **x))

    def entry(self, id):
        self.wait()
        return next((l for l in self.data()["lancamentos"] if l["id"] == id), None)

    def name(self, name):
        self.wait()
        return next(l for l in self.data()["lancamentos"] if l["descricao"] == name)

    def refund(self, id):
        return self.entry(id).get("reembolso")

    def item_list(self):
        return self.texts("#reembolsos .refund .op-t b")

    def save(self):
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')

    def closed(self):
        """A lista dos fechados, aberta (a escolha vale até sair do app: outro teste pode ter aberto)."""
        if not self.account("#reembolsos .collapsed.on"):
            self.click('#reembolsos [data-a="recolher"]')

    def undo(self):
        self.click("#toast button")
        self.wait()

    def brand(self, a, id):
        self.click(f'#reembolsos [data-a="{a}"][data-id="{id}"]')

    # ---- a chave e a lista
    def test_desligado_nao_aparece(self):
        self.home(*HOME, is_enabled=False)
        self.assertNotIn("reembolso", self.screen().lower())
        self.go_to("mais")
        self.assertEqual(self.account('#app .menu-row[data-v="reembolsos"]'), 0)
        self.js("T.openEntry('l-consulta')")
        self.assertNotIn("Vou pedir de volta", self.sheet_text())
        self.type_in("#lf-desc", "Consulta")
        self.save()
        self.assertEqual(self.refund("l-consulta"), PLAN_DATA, "salvar com a chave desligada não mexe no que estava")
        self.go_to_more("config", "opcoes")
        self.click('#op-caixa .sw[data-k="reembolsos"]')
        self.go_to_more("reembolsos")
        self.assertIn("Consulta", self.screen())

    def test_a_lista(self):
        self.home(*HOME)
        self.go_to_more("reembolsos")
        self.assertEqual(self.item_list(), ["Fisioterapia", "Consulta da Ana", "Jantar do Beto", "Hotel da reunião em outra cidade"])
        self.assertEqual(self.texts("#reembolsos .refund-st"), ["Pedido há 38 dias, passou do prazo", "Falta pedir", "Falta pedir", "Pedido há 12 dias"])
        self.assertEqual(self.text("#reembolsos .more-aside"), "R$ 2.010,50")
        self.assertIn("Beto · 31/10", self.text("#reembolsos"))
        self.assertEqual([self.account(f"#reembolsos .refund:nth-child({n}) .refund-btns .btn") for n in (1, 2)], [2, 3])
        self.assertEqual(self.js(RULER % ("#reembolsos .refund-btns .btn", "#reembolsos .refund:nth-child(2) .refund-btns .btn")), [])
        self.widths("lista")
        self.closed()
        t = self.text("#reembolsos .collapsed")
        for x in ("Fechados (2)", "Vacina", "Não vai voltar · 2 de outubro", "Voltou · 1 de outubro", "R$ 150,00"):
            self.assertIn(x, t)
        self.widths("fechados", "#reembolsos .collapsed .bank-row:last-child")
        self.type_in("#app .search-line input", "hotel")
        self.assertEqual(self.js("[...document.querySelectorAll('#reembolsos .refund')].filter(x => x.offsetHeight).length"), 1, "a busca esconde a linha com os botões dela")
        self.assertEqual(self.js("T.refunds().length"), 6)

    def test_vazia(self):
        self.home(input_data("l-1", "Pix", 10, "2026-10-01"))
        self.go_to_more("reembolsos")
        self.assertIn("ligue Vou pedir de volta nas Opções da despesa", self.screen())
        self.widths("vazia")
        self.click('#reembolsos [data-a="reemb-novo"]')
        self.assertIn("Vou pedir de volta", self.sheet_text())
        self.js("(T.closeSheet(true), true)")
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Nova despesa")
        self.assertEqual(self.js("T.LF.rbOn"), True)

    # ---- as ações da linha
    def test_ja_pedi(self):
        self.home(*HOME)
        self.go_to_more("reembolsos")
        self.brand("reemb-pedi", "l-consulta")
        self.assertIn("Se o dinheiro não cair em 30 dias, o Agora avisa.", self.sheet_text())
        self.widths("pedi")
        self.click('#sheets [data-a="dc"][data-v="2026-11-01"]')
        self.click('#sheets [data-a="reemb-pedi-ok"]')
        self.assertEqual(self.refund("l-consulta"), {"a": "plano", "pedido": "2026-11-01"})
        self.assertIn("Pedido ontem", self.texts("#reembolsos .refund-st"))
        self.undo()
        self.assertEqual(self.refund("l-consulta"), PLAN_DATA)
        self.brand("reemb-pedi", "l-jantar")
        self.assertNotIn("o Agora avisa", self.sheet_text())
        self.click('#sheets [data-a="reemb-pedi-ok"]')
        self.assertEqual(self.refund("l-jantar")["pedido"], "2026-11-02", "sem mexer, hoje")

    def test_o_dinheiro_caiu(self):
        self.home(*HOME)
        self.go_to_more("reembolsos")
        self.brand("reemb-caiu", "l-consulta")
        self.assertEqual(self.texts("#sheets .refund-e .op-t b"), ["Depósito", "Salário", "Lançar a entrada agora"], "da mais parecida para a menos; a que já fechou outro não aparece")
        self.click('#sheets [data-a="reemb-caiu-ok"]')
        self.assertIn("Escolha uma entrada.", self.sheet_text())
        self.click('#sheets [data-a="reemb-entrada"][data-v="l-pix"]')
        self.assertEqual(self.pg.input_value("#refund-value"), "320,00")
        self.widths("caiu")
        self.type_in("#refund-value", "32100")
        self.click('#sheets [data-a="reemb-caiu-ok"]')
        self.assertIn("Dessa entrada só sobram R$ 320,00.", self.sheet_text())
        self.type_in("#refund-value", "0")
        self.click('#sheets [data-a="reemb-caiu-ok"]')
        self.assertIn("Diga quanto voltou.", self.sheet_text())
        self.type_in("#refund-value", "30000")
        self.click('#sheets [data-a="reemb-caiu-ok"]')
        self.assertEqual(self.refund("l-consulta"), {"a": "plano", "entrada": "l-pix", "ok": "2026-11-02", "voltou": 300})
        self.assertEqual(self.entry("l-pix")["categoria"], "c-reembolso", "a entrada sem categoria passa a Reembolso")
        self.assertNotIn("Consulta da Ana", self.item_list())
        self.undo()
        self.assertEqual((self.refund("l-consulta"), self.entry("l-pix")["categoria"]), (PLAN_DATA, ""))
        self.brand("reemb-caiu", "l-consulta")
        self.click('#sheets [data-a="reemb-entrada"][data-v="l-sal"]')
        self.assertEqual(self.pg.input_value("#refund-value"), "400,00", "de um valor maior, o do gasto")
        self.click('#sheets [data-a="reemb-caiu-ok"]')
        self.assertEqual((self.refund("l-consulta")["voltou"], self.entry("l-sal")["categoria"]), (400, "c-salario"))
        self.brand("reemb-caiu", "l-fisio")
        self.assertIn("sobram R$ 4.600,00", self.sheet_text())

    def test_lancar_a_entrada_agora(self):
        self.home(expense("l-jantar", "Jantar", 120, "2026-10-31", {"a": "pessoa", "nome": "Beto", "prazo": 0}))
        self.go_to_more("reembolsos")
        self.brand("reemb-caiu", "l-jantar")
        self.assertEqual(self.account("#sheets .refund-e"), 0, "sem entradas, a janela já é a de lançar")
        self.type_in("#refund-value", "10000")
        self.click('#sheets [data-a="dc"][data-v="2026-11-01"]')
        self.click('#sheets [data-a="reemb-conta"][data-v="k-verde"]')
        self.assertEqual(self.pg.input_value("#refund-value"), "100,00")
        self.widths("lancar")
        self.click('#sheets [data-a="reemb-caiu-ok"]')
        e = self.name("Reembolso: Jantar")
        self.assertEqual((e["tipo"], e["valor"], e["categoria"], e["data"], e["conta"], e["pago"]), ("receita", 100, "c-reembolso", "2026-11-01", "k-verde", True))
        self.assertEqual(self.refund("l-jantar"), {"a": "pessoa", "nome": "Beto", "prazo": 0, "entrada": e["id"], "ok": "2026-11-02"})
        self.undo()
        self.assertEqual(len(self.data()["lancamentos"]), 1, "o Desfazer tira também a entrada lançada")

    def test_outras_entradas(self):
        self.home(expense("l-1", "Consulta", 400, "2026-10-01"), *[input_data(f"e-{n}", f"Pix {n}", 400 - n * 10, "2026-10-10") for n in range(7)])
        self.go_to_more("reembolsos")
        self.brand("reemb-caiu", "l-1")
        self.assertEqual(self.texts("#sheets .refund-e .op-t b"), [f"Pix {n}" for n in range(5)] + ["Lançar a entrada agora"])
        self.click('#sheets [data-a="recolher"]')
        self.click('#sheets [data-a="reemb-entrada"][data-v="e-6"]')
        self.assertEqual(self.pg.input_value("#refund-value"), "340,00")
        self.click('#sheets [data-a="reemb-caiu-ok"]')
        self.assertEqual(self.refund("l-1")["entrada"], "e-6")

    def test_dois_toques_em_nao_vai_voltar_deixam_o_desfazer(self):
        """O segundo toque trocava o aviso, com o Desfazer, por «Esse reembolso mudou em outro aparelho.»."""
        self.home(*HOME)
        self.go_to_more("reembolsos")
        self.js("((b) => (b.click(), b.click(), true))(document.querySelector('#reembolsos [data-a=\"reemb-nao\"][data-id=\"l-fisio\"]'))")
        self.wait()
        self.assertEqual(self.notice(), "Fechado: não vai voltar")
        self.click("#toast .toast-a")
        self.assertEqual(self.refund("l-fisio"), {"a": "plano", "pedido": "2026-09-25"})

    def test_nao_vai_voltar_e_reabrir(self):
        self.home(*HOME)
        self.go_to_more("reembolsos")
        self.brand("reemb-nao", "l-fisio")
        self.assertEqual(self.refund("l-fisio"), {"a": "plano", "pedido": "2026-09-25", "desistiu": "2026-11-02"})
        self.closed()
        self.click('#reembolsos .collapsed [data-id="l-fisio"]')
        self.assertIn("Fechado em 2 de novembro: não vai voltar.", self.sheet_text())
        self.click('#sheets [data-a="lf-reemb-abrir"]')
        self.assertIn("Dia do pedido", self.sheet_text())
        self.save()
        self.assertEqual(self.refund("l-fisio"), {"a": "plano", "pedido": "2026-09-25"})
        self.click('#reembolsos .collapsed [data-id="l-exame"]')
        self.assertIn("Voltou R$ 150,00. Fechado em 1 de outubro.", self.sheet_text())
        self.widths("form-fechado", '#sheets [data-a="lf-reemb-abrir"]')
        self.save()
        self.assertEqual(self.refund("l-exame")["entrada"], "l-dep", "salvar sem reabrir deixa fechado")

    def test_apagar_a_entrada_reabre_e_o_gasto_leva_junto(self):
        self.home(*HOME)
        self.js("T.openEntry('l-dep')")
        self.click('#sheets [data-a="lf-excluir"]')
        self.click('#sheets [data-a="confirmar"]')
        self.assertEqual(self.refund("l-exame"), {"a": "plano", "pedido": "2026-09-11"})
        self.go_to_more("reembolsos")
        self.assertIn("Exame", self.item_list())
        self.js("T.openEntry('l-exame')")
        self.click('#sheets [data-a="lf-excluir"]')
        self.click('#sheets [data-a="confirmar"]')
        self.wait()
        self.assertNotIn("Exame", self.item_list())

    def test_mudou_em_outro_aparelho(self):
        self.home(*HOME)
        self.go_to_more("reembolsos")
        self.brand("reemb-caiu", "l-consulta")
        self.click('#sheets [data-a="reemb-entrada"][data-v="l-pix"]')
        self.js("(T.S.d = T.normalize(Object.assign({}, T.S.d, { lancamentos: T.S.d.lancamentos.filter(l => l.id !== 'l-pix') })), true)")
        self.click('#sheets [data-a="reemb-caiu-ok"]')
        self.wait()
        self.assertEqual(self.notice(), "Essa entrada mudou em outro aparelho.")
        self.js("(T.closeSheet(true), T.changeRefund('l-exame', () => ({}), 'x'))")
        self.wait()
        self.assertEqual(self.notice(), "Esse reembolso mudou em outro aparelho.")
        self.js("(T.openAsked('nada'), T.openDropped('nada'), true)")
        self.assertIsNone(self.sheet())

    # ---- a despesa
    def new_one(self, name, value, category="c-saude"):
        self.js("T.openEntry(null, { tipo: 'despesa' })")
        self.type_in("#lf-desc", name)
        self.type_in("#lf-value", value)
        if category:
            self.click(f'#sheets [data-k="categoria"][data-v="{category}"]')
        self.click('#sheets .sw[data-k="lf-reemb"]')

    def test_na_despesa_nova(self):
        self.home()
        self.new_one("Consulta", "40000")
        self.assertEqual(self.text('#sheets [data-a="lf-reemb-a"].on'), "Plano de saúde", "na Saúde, já é o plano")
        self.assertEqual(self.text('#sheets [data-a="lf-reemb-prazo"].on'), "30 dias", "o da ANS")
        self.widths("form-plano", '#sheets [data-a="lf-reemb-a"]')
        self.click('#sheets [data-a="lf-reemb-quanto"][data-v="valor"]')
        self.save()
        self.assertIn("Diga o valor.", self.sheet_text())
        self.type_in("#lf-refund-waiting", "28000")
        self.save()
        self.wait()
        self.assertEqual(self.name("Consulta")["reembolso"], {"a": "plano", "espera": 280})
        self.js("(T.openEntry(T.S.d.lancamentos.find(l => l.descricao === 'Consulta').id), true)")
        self.click('#sheets [data-a="lf-reemb-prazo"][data-v="outro"]')
        self.assertEqual(self.pg.input_value("#lf-refund-deadline-n"), "30")
        self.type_in("#lf-refund-deadline-n", "0")
        self.save()
        self.assertIn("De 1 a 3650 dias.", self.sheet_text())
        self.type_in("#lf-refund-deadline-n", "45")
        self.widths("form-plano-contrato", "#lf-refund-deadline-n")
        self.save()
        self.wait()
        self.assertEqual(self.name("Consulta")["reembolso"], {"a": "plano", "espera": 280, "prazo": 45}, "o do contrato")
        self.js("(T.openEntry(T.S.d.lancamentos.find(l => l.descricao === 'Consulta').id), true)")
        self.click('#sheets [data-a="lf-reemb-prazo"][data-v="ans"]')
        self.save()
        self.wait()
        self.assertEqual(self.name("Consulta")["reembolso"], {"a": "plano", "espera": 280})

    def test_quem_devolve_e_o_prazo(self):
        self.home()
        self.new_one("Hotel", "90000", "c-transporte")
        self.assertEqual(self.text('#sheets [data-a="lf-reemb-a"].on'), "Empresa")
        self.click('#sheets [data-a="lf-reemb-prazo"][data-v="60"]')
        self.widths("form-empresa", '#sheets [data-a="lf-reemb-prazo"]')
        self.click('#sheets [data-a="lf-reemb-a"][data-v="outro"]')
        self.click('#sheets [data-a="lf-reemb-prazo"][data-v="outro"]')
        self.type_in("#lf-refund-deadline-n", "0")
        self.save()
        self.assertIn("Diga quem devolve.", self.sheet_text())
        self.assertIn("De 1 a 3650 dias.", self.sheet_text())
        self.widths("form-outro", "#lf-refund-deadline-n")
        self.type_in("#lf-reemb-nome", "Condomínio")
        self.type_in("#lf-refund-deadline-n", "4x5")
        self.save()
        self.wait()
        self.assertEqual(self.name("Hotel")["reembolso"], {"a": "outro", "nome": "Condomínio", "prazo": 45})
        self.new_one("Jantar", "10000", "c-lazer")
        self.click('#sheets [data-a="lf-reemb-a"][data-v="pessoa"]')
        self.widths("form-pessoa", '#sheets [data-a="lf-reemb-nome"]')
        self.click('#sheets [data-a="lf-reemb-nome"][data-v="Beto"]')
        self.click('#sheets [data-a="lf-reemb-prazo"][data-v="0"]')
        self.assertNotIn("Contados do dia do pedido.", self.sheet_text())
        self.click('#sheets [data-a="lf-salvar"][data-mais]')
        self.wait()
        self.assertEqual(self.name("Jantar")["reembolso"], {"a": "pessoa", "nome": "Beto", "prazo": 0})
        self.assertFalse(self.js("T.LF.rbOn"), "o próximo começa sem")
        self.js("(T.closeSheet(true), T.openEntry(T.S.d.lancamentos.find(l => l.descricao === 'Hotel').id), true)")
        self.assertEqual((self.pg.input_value("#lf-refund-deadline-n"), self.pg.input_value("#lf-reemb-nome")), ("45", "Condomínio"))
        self.click('#sheets .sw[data-k="lf-reemb"]')
        self.save()
        self.wait()
        self.assertNotIn("reembolso", self.name("Hotel"), "desligar tira")

    def test_o_pedido_e_o_duplicar(self):
        self.home(*HOME)
        self.js("T.openEntry('l-fisio')")
        self.widths("form-pedido", '[data-dc="lf-reemb-pedido"]')
        self.click('[data-dc="lf-reemb-pedido"] [data-v=""]')
        self.save()
        self.assertEqual(self.refund("l-fisio"), PLAN_DATA, "sem a data do pedido, falta pedir")
        self.js("T.openEntry('l-exame')")
        self.click('#sheets [data-a="lf-duplicar"]')
        self.save()
        self.wait()
        self.assertEqual([l["reembolso"] for l in self.data()["lancamentos"] if l["descricao"] == "Exame"][-1], PLAN_DATA, "a cópia começa do zero")

    def test_parcelado(self):
        self.home()
        self.new_one("Óculos", "90000")
        self.click('#sheets [data-k="repete"][data-v="parcelado"]')
        self.type_in('#sheets [data-lf="vezes"]', "3")
        self.assertIn("Vale para a compra inteira.", self.sheet_text())
        self.save()
        self.wait()
        ls = self.data()["lancamentos"]
        self.assertEqual([l["reembolso"] for l in ls], [PLAN_DATA] * 3)
        self.go_to_more("reembolsos")
        self.assertEqual((self.item_list(), self.text("#reembolsos .op-n")), (["Óculos"], "R$ 900,00"))
        self.assertIn("3 parcelas", self.text("#reembolsos .op-t"))
        self.brand("reemb-pedi", ls[0]["id"])
        self.click('#sheets [data-a="reemb-pedi-ok"]')
        self.wait()
        self.assertEqual({json.dumps(l["reembolso"]) for l in self.data()["lancamentos"]}, {json.dumps({"a": "plano", "pedido": "2026-11-02"})})
        self.js("T.openEntry(a)", ls[1]["id"])
        self.click('#sheets .sw[data-k="lf-reemb"]')
        self.save()
        self.wait()
        self.assertFalse([l for l in self.data()["lancamentos"] if "reembolso" in l], "de uma parcela, sai da compra inteira")

    def test_no_fixo(self):
        self.home(expense("l-set", "Telefone", 60, "2026-09-01", False, recorrencia="r-tel", competencia="2026-09"), recurrings=[RECURRING])
        self.js("T.openEntry('v:r-tel:2026-10')")
        self.click('#sheets .sw[data-k="lf-reemb"]')
        self.assertIn("Num fixo, vale deste mês em diante.", self.sheet_text())
        self.click('#sheets [data-a="lf-salvar"][data-v="todos"]')
        self.wait()
        self.assertEqual(self.data()["recorrencias"][0]["reembolso"], {"a": "empresa", "prazo": 30, "desde": "2026-10"})
        self.go_to_more("reembolsos")
        self.assertEqual(self.item_list(), [], "setembro é de antes e o mês não pago não entra")
        self.js("(T.persist(d => { d.recorrencias[0].cartao = true; }), true)")
        self.wait()
        self.assertEqual(self.item_list(), ["Telefone", "Telefone"], "no cartão, cada mês é um")
        self.brand("reemb-nao", "v:r-tel:2026-10")
        self.wait()
        x = self.data()["lancamentos"][-1]
        self.assertEqual((x["competencia"], x["reembolso"]), ("2026-10", {"a": "empresa", "prazo": 30, "desistiu": "2026-11-02"}), "o mês passa a estar lançado")
        self.js("T.openEntry('v:r-tel:2026-11')")
        self.click('#sheets .sw[data-k="lf-reemb"]')
        self.click('#sheets [data-a="lf-salvar"][data-v="este"]')
        self.wait()
        self.assertEqual((self.item_list(), self.data()["lancamentos"][-1]["reembolso"]), ([], None), "só este mês não pede")
        self.js("T.openEntry('v:r-tel:2026-12')")
        self.click('#sheets .sw[data-k="lf-reemb"]')
        self.click('#sheets [data-a="lf-salvar"][data-v="todos"]')
        self.wait()
        self.assertNotIn("reembolso", self.data()["recorrencias"][0])

    def test_o_fixo_novo(self):
        self.home()
        self.new_one("Plano do celular", "6000", "")
        self.click('#sheets [data-k="repete"][data-v="mensal"]')
        self.save()
        self.wait()
        d = self.data()
        self.assertEqual(d["recorrencias"][0]["reembolso"], {"a": "empresa", "prazo": 30, "desde": "2026-11"})
        self.assertNotIn("reembolso", d["lancamentos"][0], "o mês segue o fixo")
        self.go_to_more("reembolsos")
        self.assertEqual(self.item_list(), ["Plano do celular"])

    def test_o_imposto(self):
        go_to = {"quem": "Ana", "doc": ""}
        self.home(expense("l-1", "Exame", 200, "2026-09-10", dict(PLAN_DATA, entrada="e-1", ok="2026-10-01"), ir=go_to), expense("l-2", "Consulta", 200, "2026-09-10", ir=go_to), input_data("e-1", "Pix", 150, "2026-10-01"))
        self.js("T.openEntry('l-1')")
        self.assertIn("O reembolso que caiu já sai da conta.", self.sheet_text())
        self.assertEqual(self.account("#lf-go-back"), 0)
        self.js("(T.closeSheet(true), T.openEntry('l-2'), true)")
        self.assertEqual(self.account("#lf-go-back"), 1)

    # ---- o Agora
    def test_no_agora(self):
        self.home(*HOME)
        self.assertEqual([x for x in self.texts("#app .notices .op .op-t b") if "eembolso" in x], ["Um reembolso passou do prazo", "Falta pedir um reembolso"])
        self.assertIn("Fisioterapia · Plano de saúde · pedido há 38 dias", self.screen())
        self.assertEqual(self.js("T.refundNotices().map(x => x.n)"), [1, 1])
        self.widths("agora", "#app .notices")
        self.click('#app .notices [data-v="reembolsos"]')
        self.assertIn("Quanto falta cair", self.screen())
        self.home(*[expense(f"l-{n}", f"Consulta {n}", 100, "2026-10-01") for n in range(3)])
        self.assertIn("Falta pedir 3 reembolsos", self.screen())
        self.assertIn("Consulta 0, Consulta 1, Consulta 2", self.screen())
        self.assertEqual(self.js("T.refundNotices().reduce((s, x) => s + x.n, 0)"), 3)
        self.home(expense("l-1", "Consulta", 100, "2026-10-27"))
        self.assertEqual(self.js("T.refundNotices().length"), 0, "há 6 dias, não avisa")

    # ---- as contas
    def test_as_contas_iguais_as_do_servidor(self):
        parc = [expense(f"p-{n}", "Óculos", 33.33, f"2026-{8 + n:02d}-15", dict(COMPANY), cartao=True, pago=False, grupo="g-1", parcela=f"{n}/3") for n in (1, 2, 3)]
        garbage = [expense("x-1", "Lixo", 10, "2026-10-01", {"a": "vizinho"}), expense("x-2", "Prazo", 10, "2026-10-01", {"a": "pessoa", "nome": " Beto  da Ana ", "prazo": 999, "espera": 7.456, "pedido": "2026-02-31"}),
                expense("x-3", "Sem entrada", 10, "2026-10-01", {"a": "plano", "entrada": "nada", "ok": "2026-10-02", "voltou": 3}), input_data("x-4", "Receita", 10, "2026-10-01", reembolso=PLAN_DATA),
                expense("x-5", "Outubro", 10, "2026-10-01", None, recorrencia="r-tel", competencia="2026-10"), expense("x-6", "Nada", 10, "2026-10-01", None), expense("x-7", "Futuro", 10, "2026-12-01", pago=False),
                expense("x-8", "Parte", 100, "2026-09-01", {"a": "empresa", "prazo": 0, "entrada": "l-sal", "ok": "2026-11-01", "voltou": 70}), input_data("x-9", "Reembolso da Unimed", 90, "2026-10-25", account="k-beto"),
                input_data("x-10", "Estorno", 390, "2026-10-26", cartao=True, pago=False), input_data("x-11", "Plano devolveu", 33, "2026-10-26")]
        recurring = dict(RECURRING, cartao=True, reembolso={"a": "outro", "nome": "Firma", "prazo": 15, "desde": "2026-08"})
        d = base(bancos=BANKS, lancamentos=[*HOME, *parc, *garbage], recorrencias=[recurring, dict(RECURRING, id="r-2", tipo="receita", reembolso=PLAN_DATA)], ajustes={"reembolsos": True})
        self.use(d)
        here = copy.deepcopy(d)
        R.clear(here)
        screen = self.data()
        for k in ("lancamentos", "recorrencias"):
            self.assertEqual([(x["id"], x.get("reembolso", "sem")) for x in screen[k]], [(x["id"], x.get("reembolso", "sem")) for x in here[k]])
        fields = ("id", "ids", "data", "nome", "valor", "espera", "quem", "prazo", "dias", "passou", "voltou", "dia", "estado")
        ls = R.items(here, TODAY)
        self.assertEqual(self._raw("T.refunds().map(i => a.map(k => i[k]))", fields), [[i[k] for k in fields] for i in ls])
        self.assertGreater(len(ls), 13)
        self.assertEqual(self.js("T.refunds().map(T.refundState)"), [R.written_state(i) for i in ls])
        for i in ls:
            self.assertEqual(self.js("T.refundInflows(T.findRefund(a)).map(e => [e.id, e.valor, e.livre, e.sugere, e.pontos])", i["id"]),
                             [[e[k] for k in ("id", "valor", "livre", "sugere", "pontos")] for e in R.inputs(here, i, TODAY)], i["id"])
        t = self.js("T.refundNotices().map(x => { const e = document.createElement('div'); e.innerHTML = x.html; return [x.n, e.querySelector('b').textContent, e.querySelector('.op-t span').textContent]; })")
        self.assertEqual(t, [[x["n"], x["titulo"], spaces(x["texto"])] for x in R.notices(here, TODAY)])


if __name__ == "__main__":
    unittest.main()
