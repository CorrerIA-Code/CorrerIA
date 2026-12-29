"""Na tela: o Vou pedir de volta na despesa, Mais › Reembolsos com o Já pedi, O dinheiro caiu e o Não vai voltar, os Avisos do Agora; e as contas da
tela contra as do refund.py. Pessoas e valores inventados; o relógio parado em 02/11/2026."""
import copy
import json
import os
import sys
import unittest
from datetime import date

from tests.screen_base import BANCOS, LARGURA, REGUA, Tela, base, espacos

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from services import refund as R  # noqa: E402

FOTOS = os.environ.get("GE_FOTOS", "")
HOJE = date(2026, 11, 2)
PLANO = {"a": "plano"}
EMPRESA = {"a": "empresa", "prazo": 30}


def gasto(id, nome, valor, data, reembolso=PLANO, **x):
    return {"id": id, "tipo": "despesa", "descricao": nome, "valor": valor, "categoria": "c-saude", "conta": "k-ana", "cartao": False, "data": data, "pago": True, "obs": "",
            **({"reembolso": reembolso} if reembolso is not False else {}), **x}


def entrada(id, nome, valor, data, categoria="", conta="k-ana", **x):
    return {"id": id, "tipo": "receita", "descricao": nome, "valor": valor, "categoria": categoria, "conta": conta, "cartao": False, "data": data, "pago": True, "obs": "", **x}


FIXO = {"id": "r-tel", "tipo": "despesa", "descricao": "Telefone", "valor": 60, "dia": 1, "inicio": "2026-01", "fim": None, "categoria": "", "conta": "k-ana", "cartao": False, "obs": ""}
CASA = [
    gasto("l-consulta", "Consulta da Ana", 400, "2026-10-20"),
    gasto("l-fisio", "Fisioterapia", 600, "2026-09-20", {"a": "plano", "pedido": "2026-09-25"}),
    gasto("l-hotel", "Hotel da reunião em outra cidade", 890.5, "2026-10-15", {"a": "empresa", "prazo": 60, "pedido": "2026-10-21"}, categoria="c-transporte"),
    gasto("l-jantar", "Jantar do Beto", 120, "2026-10-31", {"a": "pessoa", "nome": "Beto", "prazo": 0}, categoria="c-lazer"),
    gasto("l-exame", "Exame", 200, "2026-09-10", {"a": "plano", "pedido": "2026-09-11", "entrada": "l-dep", "ok": "2026-10-01"}),
    gasto("l-vacina", "Vacina", 90, "2026-09-12", {"a": "plano", "desistiu": "2026-10-02"}),
    entrada("l-dep", "Pix do plano", 150, "2026-10-01", "c-reembolso"),
    entrada("l-pix", "Depósito", 320, "2026-10-28"),
    entrada("l-sal", "Salário", 5000, "2026-10-30", "c-salario"),
]


class Reembolsos(Tela):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.pg.emulate_media(color_scheme="light")
        super().tearDown()

    def foto(self, nome):
        if FOTOS:
            self.pg.wait_for_timeout(350)
            self.pg.screenshot(path=f"{FOTOS}/ge-rb-{nome}.png")

    def larguras(self, nome, rolar=""):
        """390, 320 e 1280 px, no claro, e 390 no escuro: nada passa da largura nem é cortado."""
        for w in (320, 390, 1000, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.clientWidth === w", arg=w)
            if rolar:
                self.pg.locator(rolar).first.scroll_into_view_if_needed()
            r = self.js(LARGURA)
            self.assertEqual((r["passa"], r["fora"], [x for x in r["cortados"] if x != "Fechar tudo"]), (False, [], []), (nome, w))  # o Fechar tudo da janela, em 320 px, fica só com o ícone
            self.foto(f"{nome}-{w}")
            if FOTOS and w in (390, 1280):
                self.pg.emulate_media(color_scheme="dark")
                self.foto(f"{nome}-{w}-escuro")
                self.pg.emulate_media(color_scheme="light")
        self.pg.set_viewport_size({"width": 390, "height": 844})

    def casa(self, *ls, ligado=True, fixos=(), ajustes=None, **x):
        self.abrir(base(bancos=BANCOS, lancamentos=copy.deepcopy(list(ls)), recorrencias=copy.deepcopy(list(fixos)), ajustes={"reembolsos": ligado, **(ajustes or {})}, **x))

    def lanc(self, id):
        self.esperar()
        return next((l for l in self.dados()["lancamentos"] if l["id"] == id), None)

    def nome(self, nome):
        self.esperar()
        return next(l for l in self.dados()["lancamentos"] if l["descricao"] == nome)

    def reemb(self, id):
        return self.lanc(id).get("reembolso")

    def lista(self):
        return self.textos("#reembolsos .reemb .op-t b")

    def salvar(self):
        self.clicar('#folhas [data-a="lf-salvar"]:not([data-mais])')

    def fechados(self):
        """A lista dos fechados, aberta (a escolha vale até sair do app: outro teste pode ter aberto)."""
        if not self.conta("#reembolsos .recolhido.on"):
            self.clicar('#reembolsos [data-a="recolher"]')

    def desfazer(self):
        self.clicar("#toast button")
        self.esperar()

    def marca(self, a, id):
        self.clicar(f'#reembolsos [data-a="{a}"][data-id="{id}"]')

    # ---- a chave e a lista
    def test_desligado_nao_aparece(self):
        self.casa(*CASA, ligado=False)
        self.assertNotIn("reembolso", self.tela().lower())
        self.ir("mais")
        self.assertEqual(self.conta('#app .menu-row[data-v="reembolsos"]'), 0)
        self.js("T.abrirLancamento('l-consulta')")
        self.assertNotIn("Vou pedir de volta", self.folha_texto())
        self.digitar("#lf-desc", "Consulta")
        self.salvar()
        self.assertEqual(self.reemb("l-consulta"), PLANO, "salvar com a chave desligada não mexe no que estava")
        self.ir_mais("config", "opcoes")
        self.clicar('#op-caixa .sw[data-k="reembolsos"]')
        self.ir_mais("reembolsos")
        self.assertIn("Consulta", self.tela())

    def test_a_lista(self):
        self.casa(*CASA)
        self.ir_mais("reembolsos")
        self.assertEqual(self.lista(), ["Fisioterapia", "Consulta da Ana", "Jantar do Beto", "Hotel da reunião em outra cidade"])
        self.assertEqual(self.textos("#reembolsos .reemb-st"), ["Pedido há 38 dias, passou do prazo", "Falta pedir", "Falta pedir", "Pedido há 12 dias"])
        self.assertEqual(self.texto("#reembolsos .mais-aside"), "R$ 2.010,50")
        self.assertIn("Beto · 31/10", self.texto("#reembolsos"))
        self.assertEqual([self.conta(f"#reembolsos .reemb:nth-child({n}) .reemb-btns .btn") for n in (1, 2)], [2, 3])
        self.assertEqual(self.js(REGUA % ("#reembolsos .reemb-btns .btn", "#reembolsos .reemb:nth-child(2) .reemb-btns .btn")), [])
        self.larguras("lista")
        self.fechados()
        t = self.texto("#reembolsos .recolhido")
        for x in ("Fechados (2)", "Vacina", "Não vai voltar · 2 de outubro", "Voltou · 1 de outubro", "R$ 150,00"):
            self.assertIn(x, t)
        self.larguras("fechados", "#reembolsos .recolhido .banco-row:last-child")
        self.digitar("#app .busca-linha input", "hotel")
        self.assertEqual(self.js("[...document.querySelectorAll('#reembolsos .reemb')].filter(x => x.offsetHeight).length"), 1, "a busca esconde a linha com os botões dela")
        self.assertEqual(self.js("T.reembolsos().length"), 6)

    def test_vazia(self):
        self.casa(entrada("l-1", "Pix", 10, "2026-10-01"))
        self.ir_mais("reembolsos")
        self.assertIn("ligue Vou pedir de volta nas Opções da despesa", self.tela())
        self.larguras("vazia")
        self.clicar('#reembolsos [data-a="reemb-novo"]')
        self.assertIn("Vou pedir de volta", self.folha_texto())
        self.js("(T.fecharFolha(true), true)")
        self.clicar('#nav [data-a="novo"]')
        self.assertEqual(self.folha(), "Nova despesa")
        self.assertEqual(self.js("T.LF.rbOn"), True)

    # ---- as ações da linha
    def test_ja_pedi(self):
        self.casa(*CASA)
        self.ir_mais("reembolsos")
        self.marca("reemb-pedi", "l-consulta")
        self.assertIn("Se o dinheiro não cair em 30 dias, o Agora avisa.", self.folha_texto())
        self.larguras("pedi")
        self.clicar('#folhas [data-a="dc"][data-v="2026-11-01"]')
        self.clicar('#folhas [data-a="reemb-pedi-ok"]')
        self.assertEqual(self.reemb("l-consulta"), {"a": "plano", "pedido": "2026-11-01"})
        self.assertIn("Pedido ontem", self.textos("#reembolsos .reemb-st"))
        self.desfazer()
        self.assertEqual(self.reemb("l-consulta"), PLANO)
        self.marca("reemb-pedi", "l-jantar")
        self.assertNotIn("o Agora avisa", self.folha_texto())
        self.clicar('#folhas [data-a="reemb-pedi-ok"]')
        self.assertEqual(self.reemb("l-jantar")["pedido"], "2026-11-02", "sem mexer, hoje")

    def test_o_dinheiro_caiu(self):
        self.casa(*CASA)
        self.ir_mais("reembolsos")
        self.marca("reemb-caiu", "l-consulta")
        self.assertEqual(self.textos("#folhas .reemb-e .op-t b"), ["Depósito", "Salário", "Lançar a entrada agora"], "da mais parecida para a menos; a que já fechou outro não aparece")
        self.clicar('#folhas [data-a="reemb-caiu-ok"]')
        self.assertIn("Escolha uma entrada.", self.folha_texto())
        self.clicar('#folhas [data-a="reemb-entrada"][data-v="l-pix"]')
        self.assertEqual(self.pg.input_value("#reemb-valor"), "320,00")
        self.larguras("caiu")
        self.digitar("#reemb-valor", "32100")
        self.clicar('#folhas [data-a="reemb-caiu-ok"]')
        self.assertIn("Dessa entrada só sobram R$ 320,00.", self.folha_texto())
        self.digitar("#reemb-valor", "0")
        self.clicar('#folhas [data-a="reemb-caiu-ok"]')
        self.assertIn("Diga quanto voltou.", self.folha_texto())
        self.digitar("#reemb-valor", "30000")
        self.clicar('#folhas [data-a="reemb-caiu-ok"]')
        self.assertEqual(self.reemb("l-consulta"), {"a": "plano", "entrada": "l-pix", "ok": "2026-11-02", "voltou": 300})
        self.assertEqual(self.lanc("l-pix")["categoria"], "c-reembolso", "a entrada sem categoria passa a Reembolso")
        self.assertNotIn("Consulta da Ana", self.lista())
        self.desfazer()
        self.assertEqual((self.reemb("l-consulta"), self.lanc("l-pix")["categoria"]), (PLANO, ""))
        self.marca("reemb-caiu", "l-consulta")
        self.clicar('#folhas [data-a="reemb-entrada"][data-v="l-sal"]')
        self.assertEqual(self.pg.input_value("#reemb-valor"), "400,00", "de um valor maior, o do gasto")
        self.clicar('#folhas [data-a="reemb-caiu-ok"]')
        self.assertEqual((self.reemb("l-consulta")["voltou"], self.lanc("l-sal")["categoria"]), (400, "c-salario"))
        self.marca("reemb-caiu", "l-fisio")
        self.assertIn("sobram R$ 4.600,00", self.folha_texto())

    def test_lancar_a_entrada_agora(self):
        self.casa(gasto("l-jantar", "Jantar", 120, "2026-10-31", {"a": "pessoa", "nome": "Beto", "prazo": 0}))
        self.ir_mais("reembolsos")
        self.marca("reemb-caiu", "l-jantar")
        self.assertEqual(self.conta("#folhas .reemb-e"), 0, "sem entradas, a janela já é a de lançar")
        self.digitar("#reemb-valor", "10000")
        self.clicar('#folhas [data-a="dc"][data-v="2026-11-01"]')
        self.clicar('#folhas [data-a="reemb-conta"][data-v="k-verde"]')
        self.assertEqual(self.pg.input_value("#reemb-valor"), "100,00")
        self.larguras("lancar")
        self.clicar('#folhas [data-a="reemb-caiu-ok"]')
        e = self.nome("Reembolso: Jantar")
        self.assertEqual((e["tipo"], e["valor"], e["categoria"], e["data"], e["conta"], e["pago"]), ("receita", 100, "c-reembolso", "2026-11-01", "k-verde", True))
        self.assertEqual(self.reemb("l-jantar"), {"a": "pessoa", "nome": "Beto", "prazo": 0, "entrada": e["id"], "ok": "2026-11-02"})
        self.desfazer()
        self.assertEqual(len(self.dados()["lancamentos"]), 1, "o Desfazer tira também a entrada lançada")

    def test_outras_entradas(self):
        self.casa(gasto("l-1", "Consulta", 400, "2026-10-01"), *[entrada(f"e-{n}", f"Pix {n}", 400 - n * 10, "2026-10-10") for n in range(7)])
        self.ir_mais("reembolsos")
        self.marca("reemb-caiu", "l-1")
        self.assertEqual(self.textos("#folhas .reemb-e .op-t b"), [f"Pix {n}" for n in range(5)] + ["Lançar a entrada agora"])
        self.clicar('#folhas [data-a="recolher"]')
        self.clicar('#folhas [data-a="reemb-entrada"][data-v="e-6"]')
        self.assertEqual(self.pg.input_value("#reemb-valor"), "340,00")
        self.clicar('#folhas [data-a="reemb-caiu-ok"]')
        self.assertEqual(self.reemb("l-1")["entrada"], "e-6")

    def test_nao_vai_voltar_e_reabrir(self):
        self.casa(*CASA)
        self.ir_mais("reembolsos")
        self.marca("reemb-nao", "l-fisio")
        self.assertEqual(self.reemb("l-fisio"), {"a": "plano", "pedido": "2026-09-25", "desistiu": "2026-11-02"})
        self.fechados()
        self.clicar('#reembolsos .recolhido [data-id="l-fisio"]')
        self.assertIn("Fechado em 2 de novembro: não vai voltar.", self.folha_texto())
        self.clicar('#folhas [data-a="lf-reemb-abrir"]')
        self.assertIn("Dia do pedido", self.folha_texto())
        self.salvar()
        self.assertEqual(self.reemb("l-fisio"), {"a": "plano", "pedido": "2026-09-25"})
        self.clicar('#reembolsos .recolhido [data-id="l-exame"]')
        self.assertIn("Voltou R$ 150,00. Fechado em 1 de outubro.", self.folha_texto())
        self.larguras("form-fechado", '#folhas [data-a="lf-reemb-abrir"]')
        self.salvar()
        self.assertEqual(self.reemb("l-exame")["entrada"], "l-dep", "salvar sem reabrir deixa fechado")

    def test_apagar_a_entrada_reabre_e_o_gasto_leva_junto(self):
        self.casa(*CASA)
        self.js("T.abrirLancamento('l-dep')")
        self.clicar('#folhas [data-a="lf-excluir"]')
        self.clicar('#folhas [data-a="confirmar"]')
        self.assertEqual(self.reemb("l-exame"), {"a": "plano", "pedido": "2026-09-11"})
        self.ir_mais("reembolsos")
        self.assertIn("Exame", self.lista())
        self.js("T.abrirLancamento('l-exame')")
        self.clicar('#folhas [data-a="lf-excluir"]')
        self.clicar('#folhas [data-a="confirmar"]')
        self.esperar()
        self.assertNotIn("Exame", self.lista())

    def test_mudou_em_outro_aparelho(self):
        self.casa(*CASA)
        self.ir_mais("reembolsos")
        self.marca("reemb-caiu", "l-consulta")
        self.clicar('#folhas [data-a="reemb-entrada"][data-v="l-pix"]')
        self.js("(T.S.d = T.normalizar(Object.assign({}, T.S.d, { lancamentos: T.S.d.lancamentos.filter(l => l.id !== 'l-pix') })), true)")
        self.clicar('#folhas [data-a="reemb-caiu-ok"]')
        self.esperar()
        self.assertEqual(self.aviso(), "Essa entrada mudou em outro aparelho.")
        self.js("(T.fecharFolha(true), T.mudarReemb('l-exame', () => ({}), 'x'))")
        self.esperar()
        self.assertEqual(self.aviso(), "Esse reembolso mudou em outro aparelho.")
        self.js("(T.abrirPedi('nada'), T.abrirCaiu('nada'), true)")
        self.assertIsNone(self.folha())

    # ---- a despesa
    def nova(self, nome, valor, categoria="c-saude"):
        self.js("T.abrirLancamento(null, { tipo: 'despesa' })")
        self.digitar("#lf-desc", nome)
        self.digitar("#lf-valor", valor)
        if categoria:
            self.clicar(f'#folhas [data-k="categoria"][data-v="{categoria}"]')
        self.clicar('#folhas .sw[data-k="lf-reemb"]')

    def test_na_despesa_nova(self):
        self.casa()
        self.nova("Consulta", "40000")
        self.assertEqual(self.texto('#folhas [data-a="lf-reemb-a"].on'), "Plano de saúde", "na Saúde, já é o plano")
        self.assertEqual(self.texto('#folhas [data-a="lf-reemb-prazo"].on'), "30 dias", "o da ANS")
        self.larguras("form-plano", '#folhas [data-a="lf-reemb-a"]')
        self.clicar('#folhas [data-a="lf-reemb-quanto"][data-v="valor"]')
        self.salvar()
        self.assertIn("Diga o valor.", self.folha_texto())
        self.digitar("#lf-reemb-espera", "28000")
        self.salvar()
        self.esperar()
        self.assertEqual(self.nome("Consulta")["reembolso"], {"a": "plano", "espera": 280})
        self.js("(T.abrirLancamento(T.S.d.lancamentos.find(l => l.descricao === 'Consulta').id), true)")
        self.clicar('#folhas [data-a="lf-reemb-prazo"][data-v="outro"]')
        self.assertEqual(self.pg.input_value("#lf-reemb-prazo-n"), "30")
        self.digitar("#lf-reemb-prazo-n", "0")
        self.salvar()
        self.assertIn("De 1 a 365 dias.", self.folha_texto())
        self.digitar("#lf-reemb-prazo-n", "45")
        self.larguras("form-plano-contrato", "#lf-reemb-prazo-n")
        self.salvar()
        self.esperar()
        self.assertEqual(self.nome("Consulta")["reembolso"], {"a": "plano", "espera": 280, "prazo": 45}, "o do contrato")
        self.js("(T.abrirLancamento(T.S.d.lancamentos.find(l => l.descricao === 'Consulta').id), true)")
        self.clicar('#folhas [data-a="lf-reemb-prazo"][data-v="ans"]')
        self.salvar()
        self.esperar()
        self.assertEqual(self.nome("Consulta")["reembolso"], {"a": "plano", "espera": 280})

    def test_quem_devolve_e_o_prazo(self):
        self.casa()
        self.nova("Hotel", "90000", "c-transporte")
        self.assertEqual(self.texto('#folhas [data-a="lf-reemb-a"].on'), "Empresa")
        self.clicar('#folhas [data-a="lf-reemb-prazo"][data-v="60"]')
        self.larguras("form-empresa", '#folhas [data-a="lf-reemb-prazo"]')
        self.clicar('#folhas [data-a="lf-reemb-a"][data-v="outro"]')
        self.clicar('#folhas [data-a="lf-reemb-prazo"][data-v="outro"]')
        self.digitar("#lf-reemb-prazo-n", "0")
        self.salvar()
        self.assertIn("Diga quem devolve.", self.folha_texto())
        self.assertIn("De 1 a 365 dias.", self.folha_texto())
        self.larguras("form-outro", "#lf-reemb-prazo-n")
        self.digitar("#lf-reemb-nome", "Condomínio")
        self.digitar("#lf-reemb-prazo-n", "4x5")
        self.salvar()
        self.esperar()
        self.assertEqual(self.nome("Hotel")["reembolso"], {"a": "outro", "nome": "Condomínio", "prazo": 45})
        self.nova("Jantar", "10000", "c-lazer")
        self.clicar('#folhas [data-a="lf-reemb-a"][data-v="pessoa"]')
        self.larguras("form-pessoa", '#folhas [data-a="lf-reemb-nome"]')
        self.clicar('#folhas [data-a="lf-reemb-nome"][data-v="Beto"]')
        self.clicar('#folhas [data-a="lf-reemb-prazo"][data-v="0"]')
        self.assertNotIn("Contados do dia do pedido.", self.folha_texto())
        self.clicar('#folhas [data-a="lf-salvar"][data-mais]')
        self.esperar()
        self.assertEqual(self.nome("Jantar")["reembolso"], {"a": "pessoa", "nome": "Beto", "prazo": 0})
        self.assertFalse(self.js("T.LF.rbOn"), "o próximo começa sem")
        self.js("(T.fecharFolha(true), T.abrirLancamento(T.S.d.lancamentos.find(l => l.descricao === 'Hotel').id), true)")
        self.assertEqual((self.pg.input_value("#lf-reemb-prazo-n"), self.pg.input_value("#lf-reemb-nome")), ("45", "Condomínio"))
        self.clicar('#folhas .sw[data-k="lf-reemb"]')
        self.salvar()
        self.esperar()
        self.assertNotIn("reembolso", self.nome("Hotel"), "desligar tira")

    def test_o_pedido_e_o_duplicar(self):
        self.casa(*CASA)
        self.js("T.abrirLancamento('l-fisio')")
        self.larguras("form-pedido", '[data-dc="lf-reemb-pedido"]')
        self.clicar('[data-dc="lf-reemb-pedido"] [data-v=""]')
        self.salvar()
        self.assertEqual(self.reemb("l-fisio"), PLANO, "sem a data do pedido, falta pedir")
        self.js("T.abrirLancamento('l-exame')")
        self.clicar('#folhas [data-a="lf-duplicar"]')
        self.salvar()
        self.esperar()
        self.assertEqual([l["reembolso"] for l in self.dados()["lancamentos"] if l["descricao"] == "Exame"][-1], PLANO, "a cópia começa do zero")

    def test_parcelado(self):
        self.casa()
        self.nova("Óculos", "90000")
        self.clicar('#folhas [data-k="repete"][data-v="parcelado"]')
        self.digitar('#folhas [data-lf="vezes"]', "3")
        self.assertIn("Vale para a compra inteira.", self.folha_texto())
        self.salvar()
        self.esperar()
        ls = self.dados()["lancamentos"]
        self.assertEqual([l["reembolso"] for l in ls], [PLANO] * 3)
        self.ir_mais("reembolsos")
        self.assertEqual((self.lista(), self.texto("#reembolsos .op-n")), (["Óculos"], "R$ 900,00"))
        self.assertIn("3 parcelas", self.texto("#reembolsos .op-t"))
        self.marca("reemb-pedi", ls[0]["id"])
        self.clicar('#folhas [data-a="reemb-pedi-ok"]')
        self.esperar()
        self.assertEqual({json.dumps(l["reembolso"]) for l in self.dados()["lancamentos"]}, {json.dumps({"a": "plano", "pedido": "2026-11-02"})})
        self.js("T.abrirLancamento(a)", ls[1]["id"])
        self.clicar('#folhas .sw[data-k="lf-reemb"]')
        self.salvar()
        self.esperar()
        self.assertFalse([l for l in self.dados()["lancamentos"] if "reembolso" in l], "de uma parcela, sai da compra inteira")

    def test_no_fixo(self):
        self.casa(gasto("l-set", "Telefone", 60, "2026-09-01", False, recorrencia="r-tel", competencia="2026-09"), fixos=[FIXO])
        self.js("T.abrirLancamento('v:r-tel:2026-10')")
        self.clicar('#folhas .sw[data-k="lf-reemb"]')
        self.assertIn("Num fixo, vale deste mês em diante.", self.folha_texto())
        self.clicar('#folhas [data-a="lf-salvar"][data-v="todos"]')
        self.esperar()
        self.assertEqual(self.dados()["recorrencias"][0]["reembolso"], {"a": "empresa", "prazo": 30, "desde": "2026-10"})
        self.ir_mais("reembolsos")
        self.assertEqual(self.lista(), [], "setembro é de antes e o mês não pago não entra")
        self.js("(T.persistir(d => { d.recorrencias[0].cartao = true; }), true)")
        self.esperar()
        self.assertEqual(self.lista(), ["Telefone", "Telefone"], "no cartão, cada mês é um")
        self.marca("reemb-nao", "v:r-tel:2026-10")
        self.esperar()
        x = self.dados()["lancamentos"][-1]
        self.assertEqual((x["competencia"], x["reembolso"]), ("2026-10", {"a": "empresa", "prazo": 30, "desistiu": "2026-11-02"}), "o mês passa a estar lançado")
        self.js("T.abrirLancamento('v:r-tel:2026-11')")
        self.clicar('#folhas .sw[data-k="lf-reemb"]')
        self.clicar('#folhas [data-a="lf-salvar"][data-v="este"]')
        self.esperar()
        self.assertEqual((self.lista(), self.dados()["lancamentos"][-1]["reembolso"]), ([], None), "só este mês não pede")
        self.js("T.abrirLancamento('v:r-tel:2026-12')")
        self.clicar('#folhas .sw[data-k="lf-reemb"]')
        self.clicar('#folhas [data-a="lf-salvar"][data-v="todos"]')
        self.esperar()
        self.assertNotIn("reembolso", self.dados()["recorrencias"][0])

    def test_o_fixo_novo(self):
        self.casa()
        self.nova("Plano do celular", "6000", "")
        self.clicar('#folhas [data-k="repete"][data-v="mensal"]')
        self.salvar()
        self.esperar()
        d = self.dados()
        self.assertEqual(d["recorrencias"][0]["reembolso"], {"a": "empresa", "prazo": 30, "desde": "2026-11"})
        self.assertNotIn("reembolso", d["lancamentos"][0], "o mês segue o fixo")
        self.ir_mais("reembolsos")
        self.assertEqual(self.lista(), ["Plano do celular"])

    def test_o_imposto(self):
        ir = {"quem": "Ana", "doc": ""}
        self.casa(gasto("l-1", "Exame", 200, "2026-09-10", dict(PLANO, entrada="e-1", ok="2026-10-01"), ir=ir), gasto("l-2", "Consulta", 200, "2026-09-10", ir=ir), entrada("e-1", "Pix", 150, "2026-10-01"))
        self.js("T.abrirLancamento('l-1')")
        self.assertIn("O reembolso que caiu já sai da conta.", self.folha_texto())
        self.assertEqual(self.conta("#lf-ir-volta"), 0)
        self.js("(T.fecharFolha(true), T.abrirLancamento('l-2'), true)")
        self.assertEqual(self.conta("#lf-ir-volta"), 1)

    # ---- o Agora
    def test_no_agora(self):
        self.casa(*CASA)
        self.assertEqual([x for x in self.textos("#app .avisos .op .op-t b") if "eembolso" in x], ["Um reembolso passou do prazo", "Falta pedir um reembolso"])
        self.assertIn("Fisioterapia · Plano de saúde · pedido há 38 dias", self.tela())
        self.assertEqual(self.js("T.avisosReembolso().map(x => x.n)"), [1, 1])
        self.larguras("agora", "#app .avisos")
        self.clicar('#app .avisos [data-v="reembolsos"]')
        self.assertIn("Quanto falta cair", self.tela())
        self.casa(*[gasto(f"l-{n}", f"Consulta {n}", 100, "2026-10-01") for n in range(3)])
        self.assertIn("Falta pedir 3 reembolsos", self.tela())
        self.assertIn("Consulta 0, Consulta 1, Consulta 2", self.tela())
        self.assertEqual(self.js("T.avisosReembolso().reduce((s, x) => s + x.n, 0)"), 3)
        self.casa(gasto("l-1", "Consulta", 100, "2026-10-27"))
        self.assertEqual(self.js("T.avisosReembolso().length"), 0, "há 6 dias, não avisa")

    # ---- as contas
    def test_as_contas_iguais_as_do_servidor(self):
        parc = [gasto(f"p-{n}", "Óculos", 33.33, f"2026-{8 + n:02d}-15", dict(EMPRESA), cartao=True, pago=False, grupo="g-1", parcela=f"{n}/3") for n in (1, 2, 3)]
        lixo = [gasto("x-1", "Lixo", 10, "2026-10-01", {"a": "vizinho"}), gasto("x-2", "Prazo", 10, "2026-10-01", {"a": "pessoa", "nome": " Beto  da Ana ", "prazo": 999, "espera": 7.456, "pedido": "2026-02-31"}),
                gasto("x-3", "Sem entrada", 10, "2026-10-01", {"a": "plano", "entrada": "nada", "ok": "2026-10-02", "voltou": 3}), entrada("x-4", "Receita", 10, "2026-10-01", reembolso=PLANO),
                gasto("x-5", "Outubro", 10, "2026-10-01", None, recorrencia="r-tel", competencia="2026-10"), gasto("x-6", "Nada", 10, "2026-10-01", None), gasto("x-7", "Futuro", 10, "2026-12-01", pago=False),
                gasto("x-8", "Parte", 100, "2026-09-01", {"a": "empresa", "prazo": 0, "entrada": "l-sal", "ok": "2026-11-01", "voltou": 70}), entrada("x-9", "Reembolso da Unimed", 90, "2026-10-25", conta="k-beto"),
                entrada("x-10", "Estorno", 390, "2026-10-26", cartao=True, pago=False), entrada("x-11", "Plano devolveu", 33, "2026-10-26")]
        fixo = dict(FIXO, cartao=True, reembolso={"a": "outro", "nome": "Firma", "prazo": 15, "desde": "2026-08"})
        d = base(bancos=BANCOS, lancamentos=[*CASA, *parc, *lixo], recorrencias=[fixo, dict(FIXO, id="r-2", tipo="receita", reembolso=PLANO)], ajustes={"reembolsos": True})
        self.usar(d)
        aqui = copy.deepcopy(d)
        R.limpar(aqui)
        tela = self.dados()
        for k in ("lancamentos", "recorrencias"):
            self.assertEqual([(x["id"], x.get("reembolso", "sem")) for x in tela[k]], [(x["id"], x.get("reembolso", "sem")) for x in aqui[k]])
        campos = ("id", "ids", "data", "nome", "valor", "espera", "quem", "prazo", "dias", "passou", "voltou", "dia", "estado")
        ls = R.itens(aqui, HOJE)
        self.assertEqual(self._cru("T.reembolsos().map(i => a.map(k => i[k]))", campos), [[i[k] for k in campos] for i in ls])
        self.assertGreater(len(ls), 13)
        self.assertEqual(self.js("T.reembolsos().map(T.estadoReemb)"), [R.estado_escrito(i) for i in ls])
        for i in ls:
            self.assertEqual(self.js("T.entradasReemb(T.acharReemb(a)).map(e => [e.id, e.valor, e.livre, e.sugere, e.pontos])", i["id"]),
                             [[e[k] for k in ("id", "valor", "livre", "sugere", "pontos")] for e in R.entradas(aqui, i, HOJE)], i["id"])
        t = self.js("T.avisosReembolso().map(x => { const e = document.createElement('div'); e.innerHTML = x.html; return [x.n, e.querySelector('b').textContent, e.querySelector('.op-t span').textContent]; })")
        self.assertEqual(t, [[x["n"], x["titulo"], espacos(x["texto"])] for x in R.avisos(aqui, HOJE)])


if __name__ == "__main__":
    unittest.main()
