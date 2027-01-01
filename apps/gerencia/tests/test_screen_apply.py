"""Aplicar mais, Transferir, os gráficos do Caixa ao tocar e alguns campos com tratamento próprio, na tela de verdade.

- Aplicar mais num investimento: Quanto apliquei e Quanto tem agora (o aporte é a diferença), a escolha no caixa
  (baixa no aporte do mês, lançar à parte, não lançar), a conta, os erros e o que fica gravado em cada caso.
- Transferir entre investimentos: valor, Tudo, destino, manter ou tirar da carteira,
  mais do que tem, e o que fica gravado (o caixa não muda).
- Os gráficos do Caixa ao tocar ou passar o dedo: Fluxo e Saldo em caixa (o quadrinho com o mês e os valores) e
  Categorias com muitas categorias (as menores juntas em "Outras").
- Campos: o valor e a data do Mudar para anual (dica de plano anual), a última verificação das dicas ("hoje às..."),
  a Observação do lançamento, as vezes do parcelado (a janela se redesenha sem tirar o cursor) e o desconto em reais.

Os fluxos com o servidor de verdade estão em tests/e2e/apply_e2e.py, apply_total.py e transfer_e2e.py; aqui é a prévia (tests/screen_base.py:
relógio parado em 02/11/2026 10:00, tela de 390 px). Valores feitos à mão: os investimentos têm o valor de hoje (data_valor = 02/11/2026), então o
valor de hoje é o próprio valor.

Os testes marcados com @unittest.expectedFailure esperam o certo e falham hoje: são bugs suspeitos (veja o "BUG:"). Dados sempre inventados (Ana,
Beto, Carla, Banco Azul, Banco Verde)."""
import copy
import unittest
from datetime import date

from tests.screen_base import Screen, base, BANKS
from integrations import shared_data  # noqa: E402

TODAY_ISO = "2026-11-02"


def inv(id_, name, value, **more):
    d = {"id": id_, "nome": name, "valor": value, "data_valor": TODAY_ISO, "tipo": "cdb", "banco": "b-azul", "indexador": "cdi_pct", "taxa": 100,
         "liquidez": "vencimento", "vencimento": None, "titular": "meu", "terceiro": "", "obs": ""}
    d.update(more)
    return d


def wake_alarm(id_, description, value, data, paid=False, **more):
    return dict(id=id_, tipo="despesa", descricao=description, valor=value, data=data, pago=paid, **more)


def rec(id_, description, value, data, paid=False, **more):
    return dict(id=id_, tipo="receita", descricao=description, valor=value, data=data, pago=paid, **more)


CDB = inv("i-cdb", "CDB Azul", 10000)
LCI = inv("i-lci", "LCI Verde", 3000, banco="b-verde", tipo="lci")
TES = inv("i-tes", "Tesouro Verde", 4000, banco="b-verde", tipo="tesouro", indexador="selic_mais", taxa=0, liquidez="diaria")
CARLA = inv("i-carla", "Poupança da Carla", 2500, banco="b-verde", tipo="poupanca", indexador="poupanca", taxa=0, liquidez="diaria",
            titular="terceiros", terceiro="Carla")
BETO = inv("i-beto", "Caixinha do Beto", 1200, tipo="caixinha", liquidez="diaria", titular="terceiros", terceiro="Beto")

# o aporte fixo do mês (dia 10, sai do Banco Verde); o de outubro já foi aplicado
CONTRIBUTION = {"id": "r-ap", "tipo": "despesa", "aporte": True, "descricao": "Aporte nos investimentos", "valor": 800, "dia": 10, "inicio": "2026-01",
          "conta": "k-verde", "categoria": "c-investimentos"}
CONTRIBUTION_OUT = wake_alarm("l-ap10", "Aporte nos investimentos", 800, "2026-10-10", True, aporte=True, recorrencia="r-ap", competencia="2026-10",
                  conta="k-verde", categoria="c-investimentos", investimento="i-tes")

_PAGE = {}  # um Chromium só para todas as classes deste arquivo


def tearDownModule():
    if _PAGE:
        _PAGE["b"].close()
        _PAGE["pw"].stop()
        _PAGE.clear()


class _Screen(Screen):
    """A base com ajudantes desta área (sem testes aqui)."""

    @classmethod
    def setUpClass(cls):
        if not _PAGE:
            super().setUpClass()
            # "reduzir movimento": o app tira as animações e o clique não espera a janela parar de subir
            cls.pg.emulate_media(reduced_motion="reduce")
            cls.pg.set_default_timeout(5000)
            _PAGE.update(pw=cls.pw, b=cls.b, ctx=cls.ctx, pg=cls.pg, errors=cls.errors)
        for k, v in _PAGE.items():
            setattr(cls, k, v)

    @classmethod
    def tearDownClass(cls):
        pass  # o navegador fecha no fim do arquivo (tearDownModule)

    def tearDown(self):
        self.js("(clearTimeout(T.pfT), true)")
        super().tearDown()

    def open_(self, d=None, ui=None, assets=None):
        # um pedido de dicas agendado por um teste anterior (depois de salvar) não entra no meio deste
        self.js("(clearTimeout(T.tipsSchedule), clearTimeout(T.tipsTimer), true)")
        super().open_(d, ui, assets)

    def active(self):
        return self.js("document.activeElement && document.activeElement.id")

    def field_value(self, sel):
        return self.pg.input_value(sel)

    def investment(self, id_):
        return next((i for i in self.data()["investimentos"] if i["id"] == id_), None)

    def edit(self, d, id_):
        """Abre o app na aba Invest e o investimento (Editar investimento)."""
        self.open_(d, ui={"tab": "investimentos"})
        self.click(f'#app .invest[data-id="{id_}"]')
        self.assertEqual(self.sheet(), "Editar investimento")


# =============================================================================================== Aplicar mais
class TestInvest(_Screen):
    def apply(self, d, id_="i-cdb"):
        self.edit(d, id_)
        self.click('.page-sheet [data-a="inv-aplicar"]')

    def destinations(self):
        return [t.strip() for t in self.texts('.page-sheet [data-a="ap-destino"]')]

    def destination_on(self):
        return [t.strip() for t in self.texts('.page-sheet [data-a="ap-destino"].on')]

    def account_chips(self):
        return [t.strip() for t in self.texts('.page-sheet [data-a="ap-conta"]')]

    def ok(self):
        self.click('.dialog-footer [data-a="ap-ok"]')

    def test_abre_do_investimento_com_o_teclado_no_valor(self):
        self.edit(base(bancos=BANKS, investimentos=[CDB, TES]), "i-cdb")
        self.assertEqual([t.strip() for t in self.texts('.page-sheet .invest-actions .btn')], ["Aplicar mais", "Transferir"])
        wid = self.js("[...document.querySelectorAll('.page-sheet .invest-actions .btn')].map(b => Math.round(b.getBoundingClientRect().width))")
        self.assertEqual(len(set(wid)), 1, f"os dois botões do mesmo tamanho {wid}")
        self.click('.page-sheet [data-a="inv-aplicar"]')
        self.assertEqual(self.sheet(), "Aplicar em CDB Azul")
        self.assertEqual(self.active(), "apply-v", "o teclado já abre no valor")
        self.assertEqual(self.texts('.page-sheet .apply-mode button.on'), ["Quanto apliquei"])
        self.assertEqual(self.text('label[for="apply-v"]'), "Quanto você aplicou")
        self.assertEqual(self.text('#apply-help'), "Hoje: R$ 10.000,00.")
        self.assertEqual((self.field_value('#ap-data'), self.js("T.DC['ap-data'].max")), (TODAY_ISO, TODAY_ISO), "hoje, e nada depois de hoje")
        self.assertEqual(self.texts('.page-sheet [data-dc="ap-data"] .chip.on'), ["Hoje"])
        self.assertEqual(self.destinations(), ["Lançar como aporte", "Não lançar"], "sem aporte a aplicar, não há baixa")
        self.assertEqual(self.destination_on(), ["Lançar como aporte"])
        self.assertEqual(self.account_chips(), ["Banco Azul · Ana", "Banco Azul · Beto", "Banco Verde · Ana"])
        self.assertEqual([t.strip() for t in self.texts('.page-sheet [data-a="ap-conta"].on')], ["Banco Verde · Ana"],
                         "a conta sem cartão (o aporte sai da conta, não do cartão)")
        self.assertEqual(self.text('.dialog-footer [data-a="ap-ok"]'), "Aplicar")

    def close(self):
        for _ in range(5):
            if not self.js("!!T.TOP_SHEET"):
                return
            self.js("(T.closeSheet(true), true)")
            self.pg.wait_for_timeout(80)

    def test_1_156_aplicar_e_transferir_no_cartao(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB, TES]), ui={"tab": "investimentos"})
        card = '#app .invest-c:has(> .invest[data-id="i-cdb"])'
        self.assertEqual([t.strip() for t in self.texts(f'{card} .invest-actions-c .btn')], ["Aplicar mais", "Transferir"])
        wid = self.js(f"[...document.querySelectorAll({card + ' .invest-actions-c .btn'!r})].map(b => Math.round(b.getBoundingClientRect().width))")
        self.assertEqual(len(set(wid)), 1, f"os dois do mesmo tamanho {wid}")
        box = self.js(f"(() => {{ const c = document.querySelector({card!r}).getBoundingClientRect(), b = document.querySelector({card + ' .invest-actions-c'!r}).getBoundingClientRect(); return [c.left, c.right, c.bottom, b.left, b.right, b.bottom]; }})()")
        self.assertTrue(box[0] < box[3] and box[4] < box[1] and box[5] <= box[2] + 0.5, f"dentro do cartão {box}")
        self.click(f'{card} [data-a="inv-aplicar"]')
        self.assertEqual(self.sheet(), "Aplicar em CDB Azul", "direto no Aplicar, sem o Editar")
        self.close()
        self.click(f'{card} [data-a="inv-transferir"]')
        self.assertEqual(self.sheet(), "Transferir de CDB Azul")
        self.close()
        # o resto do cartão continua abrindo o Editar
        self.click('#app .invest[data-id="i-cdb"]')
        self.assertEqual(self.sheet(), "Editar investimento")
        self.js("(T.closeSheet(true), true)")
        # com um investimento só, não há para onde transferir
        self.open_(base(bancos=BANKS, investimentos=[CDB]), ui={"tab": "investimentos"})
        self.assertEqual([t.strip() for t in self.texts('#app .invest-actions-c .btn')], ["Aplicar mais"])

    def test_conta_de_onde_saiu_a_ultima_despesa_vem_marcada(self):
        banks = BANKS + [{"id": "b-lar", "nome": "Banco Laranja", "cor": "#FFA23A", "contas": [{"id": "k-carla", "pessoa": "Carla", "cartao": False}]}]
        is_marked = lambda: [t.strip() for t in self.texts('.page-sheet [data-a="ap-conta"].on')]  # noqa: E731
        self.edit(base(bancos=banks, investimentos=[CDB], lancamentos=[wake_alarm("l1", "Mercado", 80, "2026-11-01", True, conta="k-carla")]), "i-cdb")
        self.assertEqual([t.strip() for t in self.texts('.page-sheet .invest-actions .btn')], ["Aplicar mais"], "com um investimento só, não há para onde transferir")
        self.click('.page-sheet [data-a="inv-aplicar"]')
        self.assertEqual(is_marked(), ["Banco Laranja · Carla"], "a conta da última despesa")
        # a última despesa foi num cartão: a primeira conta sem cartão
        self.apply(base(bancos=banks, investimentos=[CDB], lancamentos=[wake_alarm("l1", "Mercado", 80, "2026-11-01", True, conta="k-beto", cartao=True)]))
        self.assertEqual(is_marked(), ["Banco Verde · Ana"])

    def test_lancar_como_aporte_grava_o_investimento_e_a_saida_no_caixa(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB, TES]))
        self.type_in('#apply-v', '150000')
        self.assertEqual(self.field_value('#apply-v'), "1.500,00", "os números entram como centavos")
        self.assertEqual(self.text('#apply-help'), "R$ 10.000,00 → R$ 11.500,00.")
        self.assertEqual(self.text('.dialog-footer [data-a="ap-ok"]'), "Aplicar R$ 1.500")
        self.click('.page-sheet [data-a="ap-conta"][data-v="k-beto"]')
        self.assertEqual(self.field_value('#apply-v'), "1.500,00", "trocar a conta não apaga o valor")
        self.ok()
        self.assertIsNone(self.sheet(), "a janela fecha")
        self.assertEqual(self.notice(), "Aplicado R$ 1.500 em CDB Azul")
        d = self.data()
        cdb = next(i for i in d["investimentos"] if i["id"] == "i-cdb")
        self.assertEqual((cdb["valor"], cdb["data_valor"]), (11500, TODAY_ISO), "10.000 + 1.500, com o valor de hoje")
        self.assertTrue(cdb.get("atualizado_em"))
        self.assertEqual(next(i for i in d["investimentos"] if i["id"] == "i-tes")["valor"], 4000, "o outro não muda")
        (l,) = d["lancamentos"]
        self.assertEqual((l["tipo"], l["aporte"], l["descricao"], l["valor"], l["categoria"], l["conta"], l["cartao"], l["data"], l["pago"], l["investimento"]),
                         ("despesa", True, "Aporte: CDB Azul", 1500, "c-investimentos", "k-beto", False, TODAY_ISO, True, "i-cdb"))

    def test_lancar_com_data_de_antes_vai_para_o_dia_escolhido(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB]))
        self.type_in('#apply-v', '20000')
        self.fill_in('#ap-data', '2026-10-28')
        self.assertEqual(self.field_value('#apply-v'), "200,00", "a data não apaga o valor")
        self.ok()
        (l,) = self.data()["lancamentos"]
        self.assertEqual((l["data"], l["pago"], l["valor"]), ("2026-10-28", True, 200), "o aporte no dia em que foi feito, já pago")
        self.assertEqual(self.investment("i-cdb")["data_valor"], TODAY_ISO, "o investimento fica com o valor de hoje")

    def test_sem_a_categoria_investimentos_ela_volta(self):
        cats = self.js("T.DEFAULT_CATEGORIES.filter(c => c.id !== 'c-investimentos')")
        self.apply(base(bancos=BANKS, investimentos=[CDB], categorias=cats))
        self.assertFalse(self.js("T.S.d.categorias.some(c => c.id === 'c-investimentos')"), "a categoria foi apagada")
        self.type_in('#apply-v', '10000')
        self.ok()
        d = self.data()
        self.assertEqual([c["nome"] for c in d["categorias"] if c["id"] == "c-investimentos"], ["Investimentos"], "a categoria do aporte volta")
        self.assertEqual(d["lancamentos"][0]["categoria"], "c-investimentos")

    def test_nao_lancar_so_soma_no_investimento(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB]))
        self.type_in('#apply-v', '99999')
        self.click('.page-sheet [data-a="ap-destino"][data-v="nenhum"]')
        self.assertEqual(self.account_chips(), [], "sem lançar, não pergunta a conta")
        self.assertEqual(self.field_value('#apply-v'), "999,99")
        self.ok()
        d = self.data()
        self.assertEqual(d["investimentos"][0]["valor"], 10999.99)
        self.assertEqual(d["lancamentos"], [], "nada no caixa")
        self.assertEqual(self.notice(), "Aplicado R$ 1.000 em CDB Azul", "o aviso arredonda para reais")

    def test_baixa_no_aporte_do_mes(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB, TES], recorrencias=[CONTRIBUTION], lancamentos=[CONTRIBUTION_OUT]))
        self.assertEqual(self.destinations(), ["Baixa no aporte de novembro (R$ 800)", "Lançar à parte", "Não lançar"])
        self.assertEqual(self.destination_on(), ["Baixa no aporte de novembro (R$ 800)"], "com aporte a aplicar, a baixa vem marcada")
        self.assertEqual(self.text('.page-sheet .form-field:has([data-a="ap-destino"]) .help-text'), "Sai de Banco Verde · Ana.")
        self.assertEqual(self.account_chips(), [], "a conta é a do aporte")
        self.type_in('#apply-v', '90000')
        self.ok()
        self.assertEqual(self.notice(), "Aplicado R$ 900 em CDB Azul")
        d = self.data()
        self.assertEqual(self.investment("i-cdb")["valor"], 10900)
        nov = [l for l in d["lancamentos"] if l.get("competencia") == "2026-11"]
        self.assertEqual(len(d["lancamentos"]), 2, "o aporte de novembro passa a existir (e o de outubro continua)")
        (l,) = nov
        self.assertEqual((l["recorrencia"], l["valor"], l["pago"], l["investimento"], l["data"], l["conta"], l.get("aporte")),
                         ("r-ap", 900, True, "i-cdb", "2026-11-10", "k-verde", True), "a baixa com o valor aplicado, no dia do aporte")
        r = d["recorrencias"][0]
        self.assertEqual((r["valor"], r["investimento"]), (800, "i-cdb"), "o fixo continua 800 e passa a lembrar o investimento")
        self.assertEqual(self.js("T.pendingContributions().length"), 0, "nada mais a aplicar")

    def test_baixa_num_aporte_ja_lancado(self):
        tes_month = wake_alarm("l-tm", "Tesouro do mês", 500, "2026-11-08", aporte=True, conta="k-ana", categoria="c-investimentos")
        self.apply(base(bancos=BANKS, investimentos=[TES, CDB], lancamentos=[tes_month]), "i-tes")
        self.assertEqual(self.destination_on(), ["Baixa no Tesouro do mês de novembro (R$ 500)"], "o nome do aporte quando não começa com Aporte")
        self.assertEqual(self.text('.page-sheet .form-field:has([data-a="ap-destino"]) .help-text'), "Sai de Banco Azul · Ana.")
        self.type_in('#apply-v', '45000')
        self.ok()
        d = self.data()
        (l,) = d["lancamentos"]
        self.assertEqual((l["id"], l["valor"], l["pago"], l["investimento"], l["data"]), ("l-tm", 450, True, "i-tes", "2026-11-08"),
                         "o mesmo lançamento, pago com o valor aplicado")
        self.assertEqual(self.investment("i-tes")["valor"], 4450)

    def test_dois_aportes_a_aplicar_o_mais_perto_de_hoje_primeiro(self):
        # sem o de outubro lançado: outubro (dia 10, 23 dias atrás) e novembro (dia 10, daqui a 8 dias) estão a aplicar
        self.apply(base(bancos=BANKS, investimentos=[CDB], recorrencias=[CONTRIBUTION]))
        self.assertEqual(self.destinations(), ["Baixa no aporte de novembro (R$ 800)", "Baixa no aporte de outubro (R$ 800)", "Lançar à parte", "Não lançar"])
        self.type_in('#apply-v', '80000')
        self.click('.page-sheet [data-a="ap-destino"][data-v="v:r-ap:2026-10"]')
        self.assertEqual(self.destination_on(), ["Baixa no aporte de outubro (R$ 800)"])
        self.assertEqual(self.field_value('#apply-v'), "800,00", "trocar a opção do caixa não apaga o valor")
        self.ok()
        (l,) = self.data()["lancamentos"]
        self.assertEqual((l["competencia"], l["data"], l["pago"], l["valor"]), ("2026-10", "2026-10-10", True, 800), "a baixa no de outubro")
        self.assertEqual(self.js("T.pendingContributions().map(l => l.id)"), ["v:r-ap:2026-11"], "o de novembro continua a aplicar")

    def test_lancar_a_parte_deixa_o_aporte_do_mes_a_aplicar(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB], recorrencias=[CONTRIBUTION], lancamentos=[CONTRIBUTION_OUT]))
        self.click('.page-sheet [data-a="ap-destino"][data-v="novo"]')
        self.assertEqual(self.account_chips(), ["Banco Azul · Ana", "Banco Azul · Beto", "Banco Verde · Ana"], "lançar à parte pergunta a conta")
        self.assertEqual(self.account('.page-sheet .form-field:has([data-a="ap-destino"]) .help-text'), 0)
        self.type_in('#apply-v', '30000')
        self.ok()
        d = self.data()
        new_ones = [l for l in d["lancamentos"] if l["id"] != "l-ap10"]
        self.assertEqual([(l["descricao"], l["valor"], l["conta"], l.get("recorrencia")) for l in new_ones], [("Aporte: CDB Azul", 300, "k-verde", None)])
        self.assertEqual(self.js("T.pendingContributions().map(l => l.id)"), ["v:r-ap:2026-11"], "o aporte do mês continua a aplicar")
        self.assertNotIn("investimento", d["recorrencias"][0], "o fixo não muda")

    def test_dinheiro_de_terceiros_nao_mexe_no_caixa(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB, CARLA], recorrencias=[CONTRIBUTION], lancamentos=[CONTRIBUTION_OUT]), "i-carla")
        self.assertEqual(self.sheet(), "Aplicar em Poupança da Carla")
        self.assertEqual(self.destinations(), ["Lançar como aporte", "Não lançar"], "o aporte do mês é seu: não aparece para terceiros")
        self.assertEqual(self.destination_on(), ["Não lançar"])
        self.assertEqual(self.text('.page-sheet .form-field:has([data-a="ap-destino"]) .help-text'), "Dinheiro de terceiros não mexe no caixa.")
        self.type_in('#apply-v', '30000')
        self.ok()
        d = self.data()
        self.assertEqual(self.investment("i-carla")["valor"], 2800)
        self.assertEqual([l["id"] for l in d["lancamentos"]], ["l-ap10"], "nada novo no caixa")
        self.assertNotIn("investimento", d["recorrencias"][0])

    def test_sem_valor_nao_aplica(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB]))
        self.ok()
        self.assertEqual(self.sheet(), "Aplicar em CDB Azul", "continua aberta para corrigir")
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Coloque o valor."])
        self.assertEqual(self.account('.page-sheet .prefix.large.error'), 1, "o campo fica em vermelho")
        self.assertEqual((self.investment("i-cdb")["valor"], self.data()["lancamentos"]), (10000, []), "nada gravado")
        # O campo é obrigatório; recusado, o aria-invalid e, no computador, o foco nele; escrever tira o vermelho
        self.assertEqual(self.pg.get_attribute('#apply-v', 'aria-required'), 'true')
        self.assertEqual(self.pg.get_attribute('#apply-v', 'aria-invalid'), 'true')
        self.assertTrue(self.pg.evaluate("document.activeElement && document.activeElement.id === 'apply-v'"), "no computador, o cursor no valor")
        self.type_in('#apply-v', '5000')
        self.assertIsNone(self.pg.get_attribute('#apply-v', 'aria-invalid'), "escreveu: sai o vermelho")
        self.ok()
        self.assertIsNone(self.sheet(), "com o valor, aplica")
        self.assertEqual(self.investment("i-cdb")["valor"], 10050)

    def test_quanto_tem_agora_o_aporte_e_a_diferenca(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB]))
        self.click('.page-sheet [data-a="ap-modo"][data-v="total"]')
        self.assertEqual(self.texts('.page-sheet .apply-mode button.on'), ["Quanto tem agora"])
        self.assertEqual(self.text('label[for="apply-v"]'), "Quanto tem agora, no total")
        self.assertEqual(self.text('#apply-help'), "Hoje: R$ 10.000,00. O aporte é a diferença.")
        self.assertEqual(self.active(), "apply-v", "o teclado continua no valor")
        self.type_in('#apply-v', '1250000')
        self.assertEqual(self.field_value('#apply-v'), "12.500,00")
        self.assertEqual(self.text('#apply-help'), "Aporte de R$ 2.500,00: de R$ 10.000,00 para R$ 12.500,00.")
        self.assertEqual(self.text('.dialog-footer [data-a="ap-ok"]'), "Aplicar R$ 2.500")
        self.ok()
        self.assertEqual(self.notice(), "Aplicado R$ 2.500 em CDB Azul")
        d = self.data()
        self.assertEqual(d["investimentos"][0]["valor"], 12500, "fica com o total")
        self.assertEqual([(l["descricao"], l["valor"]) for l in d["lancamentos"]], [("Aporte: CDB Azul", 2500)], "no caixa sai só a diferença")

    def test_total_menor_ou_igual_ao_de_hoje_nao_aplica(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB]))
        self.click('.page-sheet [data-a="ap-modo"][data-v="total"]')
        self.ok()
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Coloque o total."], "sem total")
        self.type_in('#apply-v', '900000')
        self.assertEqual(self.text('#apply-help'), "É menos que os R$ 10.000,00 de hoje. Para corrigir o valor, edite o investimento.")
        self.assertEqual(self.text('.dialog-footer [data-a="ap-ok"]'), "Aplicar", "sem aporte, sem valor no botão")
        self.ok()
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["O total precisa ser maior que os R$ 10.000,00 de hoje."])
        self.assertEqual(self.field_value('#apply-v'), "9.000,00", "o total digitado continua no campo")
        self.type_in('#apply-v', '1000000')
        self.ok()
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["O total precisa ser maior que os R$ 10.000,00 de hoje."], "igual ao de hoje também não")
        self.assertEqual((self.investment("i-cdb")["valor"], self.data()["lancamentos"]), (10000, []), "nada gravado")

    def test_trocar_o_modo_comeca_do_zero(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB]))
        self.type_in('#apply-v', '50000')
        self.click('.page-sheet [data-a="ap-modo"][data-v="aplicou"]')
        self.assertEqual(self.field_value('#apply-v'), "500,00", "tocar no modo que já está não apaga")
        self.click('.page-sheet [data-a="ap-modo"][data-v="total"]')
        self.assertEqual((self.field_value('#apply-v'), self.text('.dialog-footer [data-a="ap-ok"]')), ("", "Aplicar"), "o outro modo começa vazio")
        self.type_in('#apply-v', '1100000')
        self.click('.page-sheet [data-a="ap-modo"][data-v="aplicou"]')
        self.assertEqual((self.field_value('#apply-v'), self.text('#apply-help')), ("", "Hoje: R$ 10.000,00."))
        self.assertEqual(self.js("[T.AP.valor, T.AP.total]"), [0, 0])

    def test_valor_que_ja_rendeu_soma_no_valor_de_hoje(self):
        stale = dict(CDB, data_valor="2026-05-04")
        self.apply(base(bancos=BANKS, investimentos=[stale]))
        today = self.js("T.todayValue(T.S.d.investimentos[0])")
        self.assertGreater(today, 10500, "de maio até hoje, 100% do CDI rendeu mais de 5%")
        brl = lambda v: self.js("T.brl(a)", v)  # noqa: E731
        self.assertEqual(self.text('#apply-help'), f"Hoje: {brl(today)}.")
        self.type_in('#apply-v', '100000')
        self.assertEqual(self.text('#apply-help'), f"{brl(today)} → {brl(today + 1000)}.")
        self.ok()
        cdb = self.investment("i-cdb")
        self.assertEqual((cdb["valor"], cdb["data_valor"]), (round(today + 1000, 2), TODAY_ISO), "o valor de hoje mais o aporte, com a data de hoje")

    def test_fechar_nao_grava(self):
        # Sem o Cancelar no pé (o X, o toque fora e o Voltar fecham)
        self.apply(base(bancos=BANKS, investimentos=[CDB]))
        self.type_in('#apply-v', '100000')
        self.click('.dialog-header [data-a="fechar"]')
        self.assertEqual((self.investment("i-cdb")["valor"], self.data()["lancamentos"]), (10000, []))

    # (era bug)
    def test_fechar_volta_para_o_investimento(self):
        self.apply(base(bancos=BANKS, investimentos=[CDB, TES]))
        self.click('.dialog-header [data-a="fechar"]')
        self.assertEqual(self.sheet(), "Editar investimento")

    # (era bug)
    def test_aplicar_num_bem_separado_por_categoria_soma_no_valor_de_hoje(self):
        well = inv("i-bem", "Móveis da sala", 10000, tipo="bens", banco="", indexador="deprecia", taxa=13, liquidez="diaria", categoria_bem="moveis",
                  partes=[{"categoria": "moveis", "valor": 7000, "taxa": 10}, {"categoria": "eletronicos", "valor": 3000, "taxa": 20}])
        self.apply(base(bancos=BANKS, investimentos=[well, CDB]), "i-bem")
        self.click('.page-sheet [data-a="ap-destino"][data-v="nenhum"]')
        self.type_in('#apply-v', '100000')
        self.assertEqual(self.text('#apply-help'), "R$ 10.000,00 → R$ 11.000,00.")
        self.ok()
        self.assertAlmostEqual(self.js("T.todayValue(T.S.d.investimentos.find(i => i.id === 'i-bem'))"), 11000, places=2)


class TestContributionToInvestment(_Screen):
    """O aporte do caixa já aplicado pergunta em qual investimento (só os seus) e soma nele."""

    def test_apliquei_no_caixa_pergunta_em_qual_investimento(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB, TES, CARLA], recorrencias=[CONTRIBUTION], lancamentos=[CONTRIBUTION_OUT]), ui={"tab": "caixa"})
        self.click('button.watched[data-id="v:r-ap:2026-11"]')
        self.assertEqual(self.sheet(), "Confirmar aporte")
        self.assertEqual([t.strip() for t in self.texts('.page-sheet [data-a="pg-inv"]')], ["CDB Azul", "Tesouro Verde"], "só os seus")
        self.assertEqual(self.account('.page-sheet [data-a="pg-inv"].on'), 0, "com dois, nenhum vem escolhido")
        self.click('.dialog-footer [data-a="pg-ok"]')
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Escolha em qual investimento o aporte foi aplicado."])
        self.click('.page-sheet [data-a="pg-inv"][data-v="i-tes"]')
        self.assertEqual(self.texts('.page-sheet .msg-error'), [], "escolher tira o erro")
        self.assertEqual(self.text('.page-sheet .form-field:has([data-a="pg-inv"]) .help-text'), "Tesouro Verde: R$ 4.000,00 → R$ 4.800,00.")
        self.click('.dialog-footer [data-a="pg-ok"]')
        self.assertEqual(self.notice(), "Aplicado em Tesouro Verde")
        d = self.data()
        self.assertEqual(self.investment("i-tes")["valor"], 4800)
        self.assertEqual(d["recorrencias"][0]["investimento"], "i-tes", "o fixo lembra o investimento")
        (l,) = [x for x in d["lancamentos"] if x.get("competencia") == "2026-11"]
        self.assertEqual((l["pago"], l["valor"], l["investimento"]), (True, 800, "i-tes"))

    def test_aporte_novo_ja_aplicado_soma_no_investimento(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB, TES, CARLA]), ui={"tab": "caixa"})
        self.click('#nav [data-a="novo"]')
        self.click('.page-sheet [data-a="lf-tipo"][data-v="aporte"]')
        self.type_in('#lf-value', '50000')
        self.assertEqual(self.account('.page-sheet [data-a="lf-inv"]'), 0, "a aplicar não pergunta o investimento")
        self.click('.page-sheet [data-a="lf-pago"][data-v="1"]')
        self.assertEqual([t.strip() for t in self.texts('.page-sheet [data-a="lf-inv"]')], ["CDB Azul", "Tesouro Verde"])
        self.click('.dialog-footer [data-a="lf-salvar"]:not([data-mais])')
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Escolha em qual investimento o aporte foi aplicado."], "sem escolher não salva")
        self.click('.page-sheet [data-a="lf-inv"][data-v="i-cdb"]')
        self.assertEqual(self.texts('.page-sheet .msg-error'), [])
        self.assertEqual(self.text('.page-sheet .form-field:has([data-a="lf-inv"]) .help-text'), "CDB Azul: R$ 10.000,00 → R$ 10.500,00.")
        self.click('.dialog-footer [data-a="lf-salvar"]:not([data-mais])')
        self.assertEqual(self.notice(), "Aporte cadastrado: todo mês, também na projeção")
        d = self.data()
        self.assertEqual(self.investment("i-cdb")["valor"], 10500, "o aporte soma no CDB")
        (r,) = d["recorrencias"]
        self.assertEqual((r["aporte"], r["valor"], r["investimento"], r["dia"]), (True, 500, "i-cdb", 2), "o fixo do aporte lembra o investimento")
        (l,) = d["lancamentos"]
        self.assertEqual((l["recorrencia"], l["competencia"], l["pago"], l["valor"]), (r["id"], "2026-11", True, 500), "o de novembro já aplicado")

    def test_aplicado_pelo_formulario_do_aporte_do_mes(self):
        self.open_(base(bancos=BANKS, investimentos=[CDB, TES], recorrencias=[CONTRIBUTION], lancamentos=[CONTRIBUTION_OUT]), ui={"tab": "caixa"})
        self.click('.entry[data-id="v:r-ap:2026-11"]')
        self.assertEqual(self.text('.page-sheet [data-a="lf-pago"].on'), "A aplicar")
        self.click('.page-sheet [data-a="lf-pago"][data-v="1"]')
        self.click('.page-sheet [data-a="lf-inv"][data-v="i-cdb"]')
        self.click('.dialog-footer [data-a="lf-salvar"][data-v="este"]')
        d = self.data()
        self.assertEqual(self.investment("i-cdb")["valor"], 10800)
        self.assertEqual(d["recorrencias"][0]["investimento"], "i-cdb", "o fixo passa a lembrar o investimento")
        (l,) = [x for x in d["lancamentos"] if x.get("competencia") == "2026-11"]
        self.assertEqual((l["pago"], l["valor"], l["recorrencia"]), (True, 800, "r-ap"))


class TestContributionThatAddsAndRemoves1199(_Screen):
    """A tela e o servidor fazem a mesma conta. O lançamento guarda quanto
    somou (aplicado): voltar para A aplicar tira só isso, e pagar de novo não soma duas vezes."""

    def of_month(self):
        (l,) = [x for x in self.data()["lancamentos"] if x.get("competencia") == "2026-11"]
        return l

    def screen(self, **more):
        self.open_(base(bancos=BANKS, investimentos=[CDB, TES], recorrencias=[CONTRIBUTION], lancamentos=[CONTRIBUTION_OUT], **more), ui={"tab": "caixa"})

    def i_applied(self, inv="i-tes"):
        self.click('button.watched[data-id="v:r-ap:2026-11"]')
        self.click(f'.page-sheet [data-a="pg-inv"][data-v="{inv}"]')
        self.click('.dialog-footer [data-a="pg-ok"]')

    def test_voltar_para_a_aplicar_tira_do_investimento(self):
        self.screen()
        self.i_applied()
        self.assertEqual((self.investment("i-tes")["valor"], self.of_month()["aplicado"]), (4800, 800))
        lid = self.of_month()["id"]
        self.click(f'.entry[data-id="{lid}"]')
        self.assertEqual(self.text('.page-sheet [data-a="lf-pago"].on'), "Aplicado")
        help_ = "document.querySelector('.page-sheet .form-field:has([data-a=\"lf-pago\"]) .help-text')?.textContent.replace(/\\u00a0/g, ' ') || ''"
        self.assertEqual(self.js(help_), "")
        self.click('.page-sheet [data-a="lf-pago"][data-v=""]')
        self.assertEqual(self.js(help_), "Tesouro Verde: R$ 4.800,00 → R$ 4.000,00.", "diz quanto sai antes de salvar")
        self.click('.dialog-footer [data-a="lf-salvar"][data-v="este"]')
        l = self.of_month()
        self.assertEqual((self.investment("i-tes")["valor"], l["pago"], "aplicado" in l, l["investimento"]), (4000, False, False, "i-tes"))
        # de novo: soma uma vez só, e o investimento já vem marcado
        self.click(f'button.watched[data-id="{lid}"]')
        self.assertEqual(self.pg.get_attribute('.page-sheet [data-a="pg-inv"].on', "data-v"), "i-tes")
        self.click('.dialog-footer [data-a="pg-ok"]')
        self.assertEqual((self.investment("i-tes")["valor"], self.of_month()["aplicado"]), (4800, 800))

    def test_mudar_outra_coisa_num_aplicado_nao_mexe_no_investimento(self):
        self.screen()
        self.i_applied()
        self.click(f'.entry[data-id="{self.of_month()["id"]}"]')
        self.type_in('#lf-desc', 'Aporte de novembro')
        self.click('.dialog-footer [data-a="lf-salvar"][data-v="este"]')
        l = self.of_month()
        self.assertEqual((l["descricao"], l["aplicado"], self.investment("i-tes")["valor"]), ("Aporte de novembro", 800, 4800))

    def test_mudar_o_valor_de_um_aplicado_pergunta_se_ajusta_o_investimento(self):
        """O valor do aporte mudava, e o investimento ficava com o de antes sem ninguém dizer."""
        self.screen()
        self.i_applied()
        lid = self.of_month()["id"]
        for answer, value in (("fechar", 4800), ("confirmar", 5000)):
            self.click(f'.entry[data-id="{lid}"]')
            self.type_in('#lf-value', '90000' if answer == "fechar" else '100000')
            self.click('.dialog-footer [data-a="lf-salvar"][data-v="este"]')
            self.assertEqual(self.text('.page-sheet .confirm-txt'), f"O aporte foi salvo com R$ {'900,00' if answer == 'fechar' else '1.000,00'}, mas somou R$ 800,00 em Tesouro Verde.")
            self.click(f'.dialog-footer [data-a="{answer}"]')
            self.assertEqual(self.investment("i-tes")["valor"], value)
        self.assertEqual((self.of_month()["valor"], self.of_month()["aplicado"]), (1000, 1000))
        self.click(f'.entry[data-id="{lid}"]')
        self.click('.dialog-footer [data-a="lf-salvar"][data-v="este"]')
        self.assertEqual(self.account('.page-sheet .confirm-txt'), 0, "sem mudar o valor, não pergunta")

    def test_apagar_um_aplicado_pergunta_se_tira_do_investimento(self):
        loose = dict(CONTRIBUTION_OUT, id="l-av", recorrencia=None, competencia=None, data="2026-11-01", pago=True, valor=300, investimento="i-tes", aplicado=300, descricao="Aporte avulso")
        for which, value in (("0", 3700), ("1", 4000)):
            self.open_(base(bancos=BANKS, investimentos=[CDB, TES], lancamentos=[loose]), ui={"tab": "caixa"})
            self.click('.entry[data-id="l-av"]')
            self.click('.dialog-footer [data-a="lf-excluir"]')
            self.assertEqual(self.text('.page-sheet .confirm-txt'), "O que você vai apagar já somou R$ 300,00 em Tesouro Verde.")
            self.click(f'.dialog-footer [data-a="escolha"][data-v="{which}"]')
            self.assertEqual(self.notice(), "Lançamento apagado")
            self.assertEqual(([x["id"] for x in self.data()["lancamentos"]], self.investment("i-tes")["valor"]), ([], value))
        # o do mês de um fixo: a pergunta vem depois de escolher o que apagar
        self.screen()
        self.i_applied()
        self.js("(T.S.d.lancamentos.find(x => x.competencia === '2026-11').aplicado_qtd = 5, true)")
        self.click(f'.entry[data-id="{self.of_month()["id"]}"]')
        self.click('.dialog-footer [data-a="lf-excluir"]')
        self.click('.dialog-footer [data-a="escolha"][data-v="0"]')
        self.click('.dialog-footer [data-a="escolha"][data-v="0"]')
        self.assertEqual((self.of_month()["pulado"], self.investment("i-tes")["valor"]), (True, 4000))
        self.assertNotIn("aplicado_qtd", self.of_month())

    def test_o_aplicado_em_cada_jeito_de_aplicar(self):
        # o formulário do aporte do mês
        self.screen()
        self.click('.entry[data-id="v:r-ap:2026-11"]')
        self.click('.page-sheet [data-a="lf-pago"][data-v="1"]')
        self.click('.page-sheet [data-a="lf-inv"][data-v="i-cdb"]')
        self.click('.dialog-footer [data-a="lf-salvar"][data-v="este"]')
        self.assertEqual((self.of_month()["investimento"], self.of_month()["aplicado"]), ("i-cdb", 800))
        # um aporte novo já aplicado, parcelado: só a primeira parcela entra agora
        self.screen()
        self.click('#nav [data-a="novo"]')
        self.click('.page-sheet [data-a="lf-tipo"][data-v="aporte"]')
        self.type_in('#lf-value', '60000')
        self.click('.page-sheet [data-a="lf-pago"][data-v="1"]')
        self.click('.page-sheet [data-a="lf-inv"][data-v="i-cdb"]')
        self.js("(Object.assign(T.LF, { repete: 'parcelado', vezes: 3 }), T.renderSheet(), true)")
        self.click('.dialog-footer [data-a="lf-salvar"]:not([data-mais])')
        ls = sorted((x for x in self.data()["lancamentos"] if x.get("parcela")), key=lambda x: x["parcela"])
        self.assertEqual([(x["parcela"], x["pago"], x.get("aplicado")) for x in ls], [("1/3", True, 200), ("2/3", False, None), ("3/3", False, None)])
        self.assertEqual(self.investment("i-cdb")["valor"], 10200)
        # o Aplicar do investimento, com a baixa no aporte do mês
        self.edit(base(bancos=BANKS, investimentos=[CDB, TES], recorrencias=[CONTRIBUTION], lancamentos=[CONTRIBUTION_OUT]), "i-cdb")
        self.click('.page-sheet [data-a="inv-aplicar"]')
        self.type_in('#apply-v', '80000')
        self.click('.dialog-footer [data-a="ap-ok"]')
        self.assertEqual((self.of_month()["investimento"], self.of_month()["aplicado"]), ("i-cdb", 800))

    def test_o_que_a_tela_pagou_antes_sem_o_aplicado(self):
        paid = dict(CONTRIBUTION_OUT, id="l-nov", competencia="2026-11", data="2026-11-10", pago=True, valor=800, investimento="i-tes")
        self.open_(base(bancos=BANKS, investimentos=[CDB, dict(TES, valor=4800)], recorrencias=[CONTRIBUTION], lancamentos=[paid]), ui={"tab": "caixa"})
        self.assertEqual(self.js("a.map(T.appliedOf)", [paid, dict(paid, pago=False), dict(paid, investimento=""), dict(paid, aplicado=300), dict(paid, aplicado=-5)]), [800, 0, 0, 300, 0])
        self.click('.entry[data-id="l-nov"]')
        self.click('.page-sheet [data-a="lf-pago"][data-v=""]')
        self.click('.dialog-footer [data-a="lf-salvar"][data-v="este"]')
        self.assertEqual(self.investment("i-tes")["valor"], 4000)

    def test_num_bem_separado_por_categoria_as_partes_somam_o_valor_novo(self):
        well = inv("i-bem", "Móveis da sala", 10000, tipo="bens", banco="", indexador="deprecia", taxa=13, liquidez="diaria", categoria_bem="moveis",
                  partes=[{"categoria": "moveis", "valor": 7000, "taxa": 10}, {"categoria": "eletronicos", "valor": 3000, "taxa": 20}])
        self.open_(base(bancos=BANKS, investimentos=[well, CDB]), ui={"tab": "caixa"})
        self.click('#nav [data-a="novo"]')
        self.click('.page-sheet [data-a="lf-tipo"][data-v="aporte"]')
        self.type_in('#lf-value', '100000')
        self.click('.page-sheet [data-a="lf-pago"][data-v="1"]')
        self.click('.page-sheet [data-a="lf-inv"][data-v="i-bem"]')
        self.click('.dialog-footer [data-a="lf-salvar"]:not([data-mais])')
        self.assertEqual([p["valor"] for p in self.investment("i-bem")["partes"]], [7700, 3300])

    def test_a_mesma_conta_do_servidor(self):
        """O CronologIA paga pelo servidor (integracao.pagar); aqui, a tela: o investimento e o lançamento ficam iguais."""
        data = base(bancos=BANKS, investimentos=[CDB, dict(TES, data_valor="2026-05-04", indexador="cdi_pct", taxa=100)], recorrencias=[dict(CONTRIBUTION, investimento="i-tes")], lancamentos=[CONTRIBUTION_OUT])
        srv = copy.deepcopy(data)
        shared_data.pay(srv, "v:r-ap:2026-11", today=date(2026, 11, 2))
        self.open_(data, ui={"tab": "caixa"})
        self.click('button.watched[data-id="v:r-ap:2026-11"]')
        self.click('.dialog-footer [data-a="pg-ok"]')
        of_srv = next(i for i in srv["investimentos"] if i["id"] == "i-tes")
        self.assertGreater(of_srv["valor"], 4800, "rendeu de maio até hoje, e somou os 800")
        self.assertAlmostEqual(self.investment("i-tes")["valor"], of_srv["valor"], places=2)
        l = next(x for x in srv["lancamentos"] if x.get("competencia") == "2026-11")
        self.assertEqual({k: self.of_month()[k] for k in ("pago", "valor", "investimento", "aplicado")}, {k: l[k] for k in ("pago", "valor", "investimento", "aplicado")})


# =============================================================================================== Transferir
PAPER = inv("i-bola", "Bola S.A.", 1000, tipo="acoes", ticker="BOLA3", qtd=100, cotacao={"preco": 10, "em": "2026-11-02"}, indexador="parado", taxa=0)
FUND = inv("i-lume", "Fundo Lume", 2000, tipo="fundo", cnpj="11222333000181", qtd=160.5, cotacao={"preco": 12.5, "em": "2026-10-30"}, indexador="parado", taxa=0)


class TestQuantity(_Screen):
    """Num papel da bolsa e num fundo com cota, o valor é a quantidade vezes a cotação: sem mudar a quantidade, o que a pessoa punha sumia na cotação seguinte."""

    def units(self, id_):
        i = self.investment(id_)
        return i["valor"], i["qtd"]

    def test_aplicar_mais_pede_a_quantidade(self):
        self.edit(base(bancos=BANKS, investimentos=[PAPER, CDB]), "i-bola")
        self.click('.page-sheet [data-a="inv-aplicar"]')
        self.assertEqual((self.text('label[for="inv-qty-i-bola"]'), self.field_value('#inv-qty-i-bola')), ("Quantidade que fica", "100"))
        self.type_in('#apply-v', '50400')
        self.assertEqual(self.field_value('#inv-qty-i-bola'), "150", "a conta acompanha o valor, sem um pedaço de ação")
        self.assertIn("Antes: 100. A conta é pela última cotação, de R$ 10,00: confira no extrato.", self.sheet_text())
        self.type_in('#inv-qty-i-bola', '')
        self.click('.dialog-footer [data-a="ap-ok"]')
        self.assertEqual(self.texts('.msg-error'), ["Coloque a quantidade."])
        self.type_in('#inv-qty-i-bola', '148')
        self.click('.dialog-footer [data-a="ap-ok"]')
        self.assertEqual(self.units("i-bola"), (1504, 148))
        entry = next(l for l in self.data()["lancamentos"] if l.get("aporte"))
        self.assertEqual((entry["aplicado"], entry["aplicado_qtd"]), (504, 48))

    def test_a_quantidade_com_o_ponto_do_milhar(self):
        """«1.250», como no extrato, virava 1,25, e a cotação seguinte refazia o valor com isso."""
        self.edit(base(bancos=BANKS, investimentos=[dict(PAPER, qtd=1000, valor=10000)]), "i-bola")
        self.click('.page-sheet [data-a="inv-aplicar"]')
        self.type_in('#apply-v', '250000')
        self.type_in('#inv-qty-i-bola', '1.250')
        self.click('.dialog-footer [data-a="ap-ok"]')
        self.assertEqual(self.units("i-bola"), (12500, 1250))

    def test_num_cdb_a_janela_nao_muda(self):
        self.edit(base(bancos=BANKS, investimentos=[CDB]), "i-cdb")
        self.click('.page-sheet [data-a="inv-aplicar"]')
        self.assertEqual(self.account('.page-sheet [data-qty]'), 0)

    def test_transferir_entre_dois_que_tem_cotacao(self):
        self.edit(base(bancos=BANKS, investimentos=[PAPER, FUND]), "i-bola")
        self.click('.page-sheet [data-a="inv-transferir"]')
        self.type_in('#transfer-v', '25000')
        self.click('.page-sheet [data-a="tr-para"][data-v="i-lume"]')
        self.assertEqual([self.field_value('#inv-qty-i-bola'), self.field_value('#inv-qty-i-lume')], ["75", "180,5"])
        self.assertEqual(self.text('label[for="inv-qty-i-lume"]'), "Quantas cotas ficam em Fundo Lume")
        self.click('.dialog-footer [data-a="tr-ok"]')
        self.assertEqual((self.units("i-bola"), self.units("i-lume")), ((750, 75), (2250, 180.5)))

    def test_transferir_tudo_zera_a_quantidade(self):
        self.edit(base(bancos=BANKS, investimentos=[PAPER, CDB]), "i-bola")
        self.click('.page-sheet [data-a="inv-transferir"]')
        self.click('.page-sheet [data-a="tr-tudo"]')
        self.click('.page-sheet [data-a="tr-para"][data-v="i-cdb"]')
        self.assertEqual(self.account('.page-sheet [data-qty]'), 0, "não fica nada: não há o que perguntar")
        self.click('.dialog-footer [data-a="tr-ok"]')
        self.assertEqual((self.units("i-bola"), self.investment("i-cdb")["valor"]), ((0, 0), 11000))

    def test_confirmar_o_aporte_e_voltar_atras(self):
        self.open_(base(bancos=BANKS, investimentos=[PAPER], lancamentos=[wake_alarm("l-ap", "Aporte", 300, TODAY_ISO, aporte=True, conta="k-verde", categoria="c-investimentos")]))
        self.js("(T.openPay('l-ap'), true)")
        self.assertEqual(self.field_value('#inv-qty-i-bola'), "130")
        self.type_in('#inv-qty-i-bola', '128')
        self.click('.dialog-footer [data-a="pg-ok"]')
        self.assertEqual(self.units("i-bola"), (1300, 128))
        self.js("(T.openEntry('l-ap'), true)")
        self.click('.page-sheet [data-a="lf-pago"][data-v=""]')
        self.click('.dialog-footer [data-a="lf-salvar"]')
        self.assertEqual(self.units("i-bola"), (1000, 100), "volta ao que era, e não à conta pela cotação")
        self.assertNotIn("aplicado_qtd", self.data()["lancamentos"][0])

    def test_atualizar_saldos_pede_a_quantidade(self):
        self.open_(base(bancos=BANKS, investimentos=[PAPER, CDB]))
        self.js("""(() => {
          T.openIA('invest', '', { saldos: true });
          T.aiResult({ lancamentos: [], investimentos: [{ existente: 'i-bola', nome: 'Ação Bola', banco: 'Banco Azul',
            tipo: 'acoes', valor: 1500, indexador: 'cdi_pct', taxa: 0, liquidez: 'diaria' }] });
        })()""")
        self.wait()
        self.assertEqual((self.text('label[for="inv-qty-i-bola"]'), self.field_value('#inv-qty-i-bola')), ("Quantidade que fica", "150"))
        self.type_in('#inv-qty-i-bola', '')
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.assertEqual(self.texts('.msg-error'), ["Coloque a quantidade."])
        self.assertEqual(self.units("i-bola"), (1000, 100), "sem quantidade, não salva")
        self.type_in('#inv-qty-i-bola', '148')
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.assertEqual(self.units("i-bola"), (1500, 148))
        self.assertEqual(self.errors, [])


class TestTransfer(_Screen):
    def transfer(self, d, id_="i-cdb"):
        self.edit(d, id_)
        self.click('.page-sheet [data-a="inv-transferir"]')

    def to(self):
        return self.js("[...document.querySelectorAll('.page-sheet [data-a=\"tr-para\"]')].map(b => b.innerText.replace(/\\s+/g, ' ').trim())")

    def ok(self):
        self.click('.dialog-footer [data-a="tr-ok"]')

    def test_abre_com_os_do_mesmo_dono_primeiro(self):
        self.transfer(base(bancos=BANKS, investimentos=[CDB, CARLA, TES, BETO, LCI]))
        self.assertEqual(self.sheet(), "Transferir de CDB Azul")
        self.assertEqual(self.active(), "transfer-v", "o teclado já abre no valor")
        self.assertEqual(self.to(), ["LCI Verde", "Tesouro Verde", "Caixinha do Beto · Beto", "Poupança da Carla · Carla"],
                         "os seus primeiro (em ordem de nome), depois os de terceiros com o dono")
        self.assertEqual(self.text('.page-sheet [data-a="tr-tudo"]'), "Tudo (R$ 10.000)")
        self.assertEqual(self.text('#transfer-help'), "Hoje: R$ 10.000,00.")
        self.assertIn("Não mexe no caixa.", self.sheet_text())
        self.assertEqual(self.text('.dialog-footer [data-a="tr-ok"]'), "Transferir")
        self.assertEqual(self.account('.page-sheet [data-a="tr-apagar"]'), 0, "só pergunta se tira da carteira quando passa tudo")
        # de um dinheiro de terceiros: os de terceiros primeiro
        self.transfer(base(bancos=BANKS, investimentos=[CDB, CARLA, TES, BETO]), "i-carla")
        self.assertEqual(self.to(), ["Caixinha do Beto · Beto", "CDB Azul", "Tesouro Verde"])

    def test_transferir_parte_tira_de_um_e_soma_no_outro(self):
        self.transfer(base(bancos=BANKS, investimentos=[CDB, TES, CARLA], lancamentos=[wake_alarm("l1", "Mercado", 80, "2026-11-01", True)]))
        self.type_in('#transfer-v', '250000')
        self.assertEqual(self.field_value('#transfer-v'), "2.500,00")
        self.assertEqual(self.text('#transfer-help'), "CDB Azul fica com R$ 7.500,00.")
        self.assertEqual(self.text('.dialog-footer [data-a="tr-ok"]'), "Transferir R$ 2.500")
        self.click('.page-sheet [data-a="tr-para"][data-v="i-tes"]')
        self.assertEqual(self.texts('.page-sheet [data-a="tr-para"].on'), ["Tesouro Verde"])
        self.assertEqual(self.text('#transfer-help'), "CDB Azul fica com R$ 7.500,00 e Tesouro Verde passa de R$ 4.000,00 para R$ 6.500,00.")
        self.assertEqual(self.account('.page-sheet .form-field:has([data-a="tr-para"]) .help-text'), 0, "do mesmo dono: sem aviso")
        self.ok()
        self.assertIsNone(self.sheet())
        self.assertEqual(self.notice(), "Transferido R$ 2.500 de CDB Azul para Tesouro Verde")
        d = self.data()
        v = {i["id"]: (i["valor"], i["data_valor"]) for i in d["investimentos"]}
        self.assertEqual(v, {"i-cdb": (7500, TODAY_ISO), "i-tes": (6500, TODAY_ISO), "i-carla": (2500, TODAY_ISO)})
        self.assertEqual([l["id"] for l in d["lancamentos"]], ["l1"], "o caixa não muda")

    def test_sem_valor_sem_destino_e_mais_do_que_tem(self):
        self.transfer(base(bancos=BANKS, investimentos=[CDB, TES]))
        self.ok()
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Coloque o valor."])
        self.assertEqual(self.account('.page-sheet .prefix.large.error'), 1, "o campo fica em vermelho")
        self.type_in('#transfer-v', '50000')
        self.ok()
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Escolha para onde vai o dinheiro."])
        self.assertEqual(self.account('.page-sheet .transfer-to.error'), 1, "as opções ficam em vermelho")
        self.click('.page-sheet [data-a="tr-para"][data-v="i-tes"]')
        self.assertEqual(self.texts('.page-sheet .msg-error'), [], "escolher tira o erro")
        self.assertEqual(self.account('.page-sheet .transfer-to.error'), 0)
        self.type_in('#transfer-v', '1000001')
        self.assertEqual(self.text('#transfer-help'), "CDB Azul fica com R$ 0,00 e Tesouro Verde passa de R$ 4.000,00 para R$ 14.000,01.")
        self.ok()
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Passa do valor de hoje (R$ 10.000,00)."], "R$ 10.000,01 é mais do que tem")
        self.assertEqual(self.sheet(), "Transferir de CDB Azul", "continua aberta para corrigir")
        self.assertEqual({i["id"]: i["valor"] for i in self.data()["investimentos"]}, {"i-cdb": 10000, "i-tes": 4000}, "nada gravado")

    def test_tudo_e_manter_na_carteira(self):
        self.transfer(base(bancos=BANKS, investimentos=[CDB, TES]))
        self.click('.page-sheet [data-a="tr-tudo"]')
        self.assertEqual(self.field_value('#transfer-v'), "10.000,00", "Tudo preenche o valor de hoje")
        self.assertEqual(self.account('.page-sheet [data-a="tr-tudo"].on'), 1)
        self.assertEqual(self.text('.page-sheet .form-field:has([data-a="tr-apagar"]) .lbl'), "CDB Azul fica zerado")
        self.assertEqual([t.strip() for t in self.texts('.page-sheet [data-a="tr-apagar"]')], ["Manter na carteira", "Tirar da carteira"])
        self.assertEqual([t.strip() for t in self.texts('.page-sheet [data-a="tr-apagar"].on')], ["Manter na carteira"], "manter vem marcado")
        self.assertEqual(self.text('.dialog-footer [data-a="tr-ok"]'), "Transferir R$ 10.000")
        self.click('.page-sheet [data-a="tr-para"][data-v="i-tes"]')
        self.ok()
        v = {i["id"]: i["valor"] for i in self.data()["investimentos"]}
        self.assertEqual(v, {"i-cdb": 0, "i-tes": 14000}, "o CDB fica zerado na carteira")

    def test_tudo_e_tirar_da_carteira(self):
        self.transfer(base(bancos=BANKS, investimentos=[CDB, TES, LCI]))
        self.click('.page-sheet [data-a="tr-tudo"]')
        self.click('.page-sheet [data-a="tr-apagar"][data-v="1"]')
        self.assertEqual([t.strip() for t in self.texts('.page-sheet [data-a="tr-apagar"].on')], ["Tirar da carteira"])
        self.assertEqual(self.text('.page-sheet .form-field:has([data-a="tr-apagar"]) .help-text'), "Uma cópia fica em Mais › Configurações › Dados › Versões anteriores.")
        self.click('.page-sheet [data-a="tr-para"][data-v="i-lci"]')
        self.ok()
        self.assertEqual(self.notice(), "Transferido R$ 10.000 de CDB Azul para LCI Verde")
        self.assertEqual({i["id"]: i["valor"] for i in self.data()["investimentos"]}, {"i-tes": 4000, "i-lci": 13000}, "o CDB sai da carteira")

    def test_tirar_da_carteira_so_vale_passando_tudo(self):
        self.transfer(base(bancos=BANKS, investimentos=[CDB, TES]))
        self.click('.page-sheet [data-a="tr-tudo"]')
        self.click('.page-sheet [data-a="tr-apagar"][data-v="1"]')
        self.type_in('#transfer-v', '400000')
        self.assertEqual(self.account('.page-sheet [data-a="tr-apagar"]'), 0, "com menos que tudo, a pergunta some")
        self.click('.page-sheet [data-a="tr-para"][data-v="i-tes"]')
        self.ok()
        self.assertEqual({i["id"]: i["valor"] for i in self.data()["investimentos"]}, {"i-cdb": 6000, "i-tes": 8000}, "o CDB continua, com o resto")

    def test_digitar_o_valor_todo_mostra_a_pergunta_sem_tirar_o_cursor(self):
        self.transfer(base(bancos=BANKS, investimentos=[CDB, TES]))
        self.type_in('#transfer-v', '1000000')
        self.assertEqual(self.account('.page-sheet [data-a="tr-apagar"]'), 2, "digitou o valor todo: pergunta se tira da carteira")
        self.assertEqual(self.account('.page-sheet [data-a="tr-tudo"].on'), 1)
        self.assertEqual(self.active(), "transfer-v", "o cursor continua no campo")
        self.assertEqual(self.js("(e => [e.selectionStart, e.value.length])(document.getElementById('transfer-v'))"), [9, 9], "no fim do número")
        self.pg.keyboard.type("1")
        self.wait()
        self.assertEqual(self.field_value('#transfer-v'), "100.000,01")
        self.assertEqual(self.account('.page-sheet [data-a="tr-apagar"]'), 0, "não é mais tudo: a pergunta some")
        self.assertEqual(self.active(), "transfer-v")
        self.pg.keyboard.press("Backspace")
        self.wait()
        self.assertEqual((self.field_value('#transfer-v'), self.account('.page-sheet [data-a="tr-apagar"]')), ("10.000,00", 2), "apagar volta para tudo")
        self.assertEqual(self.text('.dialog-footer [data-a="tr-ok"]'), "Transferir R$ 10.000")

    def test_entre_seu_e_de_terceiros_avisa(self):
        self.transfer(base(bancos=BANKS, investimentos=[CDB, CARLA]))
        self.type_in('#transfer-v', '100000')
        self.click('.page-sheet [data-a="tr-para"][data-v="i-carla"]')
        self.assertEqual(self.text('.page-sheet .form-field:has([data-a="tr-para"]) .help-text'), "Sai de um dinheiro seu e entra num de terceiros.")
        self.ok()
        self.assertEqual({i["id"]: i["valor"] for i in self.data()["investimentos"]}, {"i-cdb": 9000, "i-carla": 3500})
        self.transfer(base(bancos=BANKS, investimentos=[CDB, CARLA]), "i-carla")
        self.click('.page-sheet [data-a="tr-para"][data-v="i-cdb"]')
        self.assertEqual(self.text('.page-sheet .form-field:has([data-a="tr-para"]) .help-text'), "Sai de um dinheiro de terceiros e entra num seu.")

    def test_valores_que_ja_renderam(self):
        stale = dict(CDB, data_valor="2026-05-04")
        self.transfer(base(bancos=BANKS, investimentos=[stale, TES]))
        today = round(self.js("T.todayValue(T.S.d.investimentos.find(i => i.id === 'i-cdb'))"), 2)
        self.assertGreater(today, 10500)
        self.click('.page-sheet [data-a="tr-tudo"]')
        self.assertEqual(self.field_value('#transfer-v'), self.js("T.NF2.format(a)", today), "Tudo é o valor de hoje, já com o rendimento")
        self.click('.page-sheet [data-a="tr-para"][data-v="i-tes"]')
        self.ok()
        v = {i["id"]: i["valor"] for i in self.data()["investimentos"]}
        self.assertEqual(v, {"i-cdb": 0, "i-tes": round(4000 + today, 2)})

    def test_cancelar_nao_grava(self):
        self.transfer(base(bancos=BANKS, investimentos=[CDB, TES]))
        self.type_in('#transfer-v', '100000')
        self.click('.page-sheet [data-a="tr-para"][data-v="i-tes"]')
        self.click('.dialog-header [data-a="fechar"]')
        self.assertEqual(self.sheet(), "Editar investimento", "o X volta para o investimento")
        self.assertIsNone(self.js("T.TR"), "fechar esquece a transferência")
        self.assertEqual({i["id"]: i["valor"] for i in self.data()["investimentos"]}, {"i-cdb": 10000, "i-tes": 4000})

    # (era bug)
    def test_transferir_para_um_bem_separado_nao_perde_dinheiro(self):
        well = inv("i-bem", "Móveis da sala", 10000, tipo="bens", banco="", indexador="deprecia", taxa=13, liquidez="diaria", categoria_bem="moveis",
                  partes=[{"categoria": "moveis", "valor": 7000, "taxa": 10}, {"categoria": "eletronicos", "valor": 3000, "taxa": 20}])
        self.transfer(base(bancos=BANKS, investimentos=[CDB, well]))
        before = self.js("T.totalsList().total")
        self.type_in('#transfer-v', '100000')
        self.click('.page-sheet [data-a="tr-para"][data-v="i-bem"]')
        self.ok()
        self.assertAlmostEqual(self.js("T.totalsList().total"), before, places=2, msg="transferir não muda o total")


# =============================================================================================== gráficos
FLOW = [
    rec("o-sal", "Salário", 5000, "2026-10-05", True, conta="k-verde", categoria="c-salario"),
    wake_alarm("o-alu", "Aluguel", 1200, "2026-10-10", True, conta="k-verde", categoria="c-moradia"),
    wake_alarm("o-apo", "Aporte", 500, "2026-10-15", True, aporte=True, conta="k-verde", categoria="c-investimentos"),
    rec("n-sal", "Salário", 5000, "2026-11-01", True, conta="k-verde", categoria="c-salario"),
    wake_alarm("n-alu", "Aluguel", 1200, "2026-11-01", True, conta="k-verde", categoria="c-moradia"),
    wake_alarm("n-net", "Internet", 100, "2026-11-20", conta="k-verde", categoria="c-contas"),
    wake_alarm("d-ipva", "IPVA", 9000, "2026-12-10", conta="k-verde", categoria="c-impostos"),
]
# 6 + 6: jun/26 a mai/27 (outubro é o 5º, novembro o 6º, dezembro o 7º)
# outubro: entrou 5.000, saiu 1.200 e aplicou 500 (sobrou 3.300; saldo 3.300)
# novembro: entrou 5.000, saiu 1.300 (sobrou 3.700; saldo 3.300 + 3.800 pagos − 100 a pagar = 7.000)
# dezembro: saiu 9.000 (sobrou −9.000; saldo −2.000)
OUT, NOV, TEN = 4, 5, 6


class TestCharts(_Screen):
    def flux(self, entries, forecast_it=False):
        self.open_(base(bancos=BANKS, lancamentos=entries, ajustes={"corrigir": True, "prever_dia": forecast_it}),
                   ui={"tab": "caixa", "cxModo": "fluxo", "cxPeriodo": "meio"})

    def margin(self, graph):
        """Onde a área do desenho começa (do tamanho do maior número da escala, não mais fixa em 46 px)."""
        return self.js("+document.querySelector('#' + a + ' svg line.grid').getAttribute('x1')", graph)

    def point(self, graph, i):
        """Onde fica, na página, o mês i do gráfico (o meio da barra no Fluxo, o ponto da linha no Saldo)."""
        return self.js("""(() => {
            const el = document.querySelector('#' + a[0]), svg = el.querySelector('svg'), rc = svg.getBoundingClientRect();
            const W = +svg.getAttribute('width'), n = T.CACHE.fluxo.length, pl = +svg.querySelector('line.grid').getAttribute('x1');
            const x = pl + (a[1] + 0.5) * (W - pl - (a[0] === 'ch-flow' ? 6 : 10)) / n;
            return [rc.left + x * rc.width / W, rc.top + rc.height / 2];
        })()""", [graph, i])

    def pass_(self, graph, i):
        """Passa o dedo (o mouse) sobre o mês i."""
        self.pg.locator('#' + graph).scroll_into_view_if_needed()
        x, y = self.point(graph, i)
        self.pg.mouse.move(x, y)

    def play(self, graph, i):
        """Toca no mês i (pointerdown de um dedo)."""
        self.pg.locator('#' + graph).scroll_into_view_if_needed()
        x, y = self.point(graph, i)
        self.js("(document.querySelector('#' + a[0]).dispatchEvent(new PointerEvent('pointerdown', { clientX: a[1], clientY: a[2], bubbles: true, pointerType: 'touch' })), true)",
                [graph, x, y])

    def little_board(self, graph):
        """O quadrinho do gráfico: [título, [(valor, rótulo)...]] ou None se escondido."""
        return self.js("""(() => {
            const t = document.querySelector('#' + a + ' .tip');
            if (!t || t.style.display === 'none') return null;
            return [t.querySelector('.t-d').textContent, [...t.querySelectorAll('.t-r')].map(r => [r.querySelector('b').textContent, r.querySelector('span').textContent])];
        })()""", graph)

    def inside(self, graph):
        """O quadrinho cabe no gráfico (nada cortado nas pontas)."""
        return self.js("""(() => { const el = document.querySelector('#' + a), t = el.querySelector('.tip'), W = +el.querySelector('svg').getAttribute('width');
            const l = parseFloat(t.style.left); return l >= 0 && l + t.offsetWidth <= W + 0.5; })()""", graph)

    def test_fluxo_ao_passar_o_dedo_mostra_o_mes(self):
        self.flux(FLOW)
        self.assertIsNone(self.little_board("ch-flow"), "escondido até tocar")
        self.pass_("ch-flow", OUT)
        self.assertEqual(self.little_board("ch-flow"), ["outubro de 2026", [["R$ 5.000", "Entradas"], ["R$ 1.200", "Saídas"], ["R$ 500", "Aportes"], ["R$ 3.300", "Sobrou"]]])
        hl = self.js("(h => [h.style.display, +h.getAttribute('x'), +h.getAttribute('width')])(document.getElementById('fx-hl'))")
        self.assertEqual(hl[0], "", "a faixa do mês acende")
        self.assertAlmostEqual(hl[1], self.margin("ch-flow") + OUT * hl[2], delta=0.11, msg="em cima de outubro")
        self.pass_("ch-flow", NOV)
        self.assertEqual(self.little_board("ch-flow"), ["novembro de 2026 · até agora e previsto", [["R$ 5.000", "Entradas"], ["R$ 1.300", "Saídas"], ["R$ 3.700", "Sobrou"]]],
                         "sem aporte no mês, sem a linha de aportes")
        self.pass_("ch-flow", TEN)
        self.assertEqual(self.little_board("ch-flow"), ["dezembro de 2026 · previsto", [["R$ 0", "Entradas"], ["R$ 9.000", "Saídas"], ["−R$ 9.000", "Sobrou"]]],
                         "o que falta sai com o sinal de menos")
        self.pg.mouse.move(1, 1)
        self.assertIsNone(self.little_board("ch-flow"), "tirar o dedo esconde")
        self.assertEqual(self.js("document.getElementById('fx-hl').style.display"), "none")

    def test_fluxo_quadrinho_cabe_nas_pontas(self):
        self.flux(FLOW)
        for i in (0, 11):
            with self.subTest(mes=i):
                self.play("ch-flow", i)
                q = self.little_board("ch-flow")
                self.assertEqual(q[0], "junho de 2026" if i == 0 else "maio de 2027 · previsto", "tocar também mostra")
                self.assertTrue(self.inside("ch-flow"), "o quadrinho não sai do gráfico")

    def test_fluxo_com_dia_a_dia_previsto(self):
        grocery = [wake_alarm(f"m{m}", "Mercado", v, f"2026-{m:02d}-10", True, categoria="c-mercado") for m, v in ((8, 300), (9, 600), (10, 900))]
        self.flux(grocery, forecast_it=True)
        self.pass_("ch-flow", TEN)
        self.assertEqual(self.little_board("ch-flow"), ["dezembro de 2026 · previsto",
                                                      [["R$ 0", "Entradas"], ["R$ 0", "Saídas lançadas"], ["R$ 600", "Dia a dia (média)"], ["−R$ 600", "Sobrou"]]],
                         "a média de agosto a outubro (300, 600, 900) entra como dia a dia")
        self.pass_("ch-flow", OUT)
        self.assertEqual(self.little_board("ch-flow"), ["outubro de 2026", [["R$ 0", "Entradas"], ["R$ 900", "Saídas"], ["−R$ 900", "Sobrou"]]],
                         "nos meses que passaram, sem previsão")

    def test_saldo_ao_passar_o_dedo_mostra_o_fim_do_mes(self):
        self.flux(FLOW)
        self.assertIsNone(self.little_board("ch-balance"))
        self.pass_("ch-balance", OUT)
        self.assertEqual(self.little_board("ch-balance"), ["Fim de outubro de 2026", [["R$ 3.300", "em caixa"]]])
        crux = self.js("(g => [g.style.display, +g.querySelector('line').getAttribute('x1'), +g.querySelector('circle').getAttribute('cx')])(document.getElementById('sd-x'))")
        W = self.js("+document.querySelector('#ch-balance svg').getAttribute('width')")
        pl = self.margin("ch-balance")
        x = pl + (OUT + 0.5) * (W - pl - 10) / 12
        self.assertEqual(crux[0], "", "a linha do mês aparece")
        self.assertAlmostEqual(crux[1], x, delta=0.01)
        self.assertAlmostEqual(crux[2], x, delta=0.01)
        self.pass_("ch-balance", NOV)
        self.assertEqual(self.little_board("ch-balance"), ["Fim de novembro de 2026 · previsto", [["R$ 7.000", "em caixa"]]], "conta a internet a pagar")
        self.play("ch-balance", TEN)
        self.assertEqual(self.little_board("ch-balance"), ["Fim de dezembro de 2026 · previsto", [["−R$ 2.000", "em caixa"]]], "no vermelho, com o sinal")
        self.assertTrue(self.inside("ch-balance"))
        self.play("ch-balance", 11)
        self.assertEqual(self.little_board("ch-balance"), ["Fim de maio de 2027 · previsto", [["−R$ 2.000", "em caixa"]]])
        self.assertTrue(self.inside("ch-balance"), "na ponta direita, o quadrinho vai para a esquerda")
        self.pg.mouse.move(1, 1)
        self.assertIsNone(self.little_board("ch-balance"))
        self.assertEqual(self.js("document.getElementById('sd-x').style.display"), "none")

    def test_evolucao_tocar_num_valor_registrado(self):
        pre = inv("i-pre", "CDB Prefixado", 10000, indexador="pre", taxa=12)
        hist = [{"d": "2026-05-04", "total": 8000, "meu": 8000, "terceiros": 0}, {"d": "2026-08-03", "total": 9000, "meu": 9000, "terceiros": 0}]
        self.open_(base(bancos=BANKS, investimentos=[pre], historico=hist), ui={"tab": "investimentos", "gAnos": 1})
        svg = self.pg.locator("#ch-evo svg")
        svg.scroll_into_view_if_needed()
        svg.click(position={"x": 51, "y": 100})
        self.assertEqual(self.text("#ch-evo .tip").split("\n"), ["04/05/2026 · registrado", "R$ 8.000", "Registrado"], "o primeiro valor registrado")
        self.assertEqual(self.js("document.querySelectorAll('#cross circle.mk').length"), 1, "um ponto só, na linha do registrado")

    def categories(self, entries):
        self.open_(base(bancos=BANKS, lancamentos=entries), ui={"tab": "caixa", "cxModo": "categorias", "cxCatTipo": "despesa", "cxSel": None})

    def comps(self):
        return [tuple(x) for x in self.js("[...document.querySelectorAll('#app .composition')].map(c => [c.dataset.v, c.querySelector('.nm b').textContent, "
                                          "c.querySelector('.sub').textContent, [...c.querySelector('.vl').childNodes].find(n => n.nodeType === 3 && n.data.trim()).textContent, c.querySelector('.vl small').textContent])")]

    def test_categorias_demais_juntam_as_menores_em_outras(self):
        cats = [("c-moradia", 1200), ("c-mercado", 800), ("c-restaurantes", 400), ("c-transporte", 300), ("c-contas", 250), ("c-saude", 200),
                ("c-educacao", 150), ("c-lazer", 60), ("c-assinaturas", 40), ("c-compras", 100)]
        entry = [wake_alarm(f"g{k}", f"Gasto {k}", v, "2026-11-01", True, categoria=c) for k, (c, v) in enumerate(cats)]
        entry.append(wake_alarm("g-extra", "Cinema", 40, "2026-11-01", True, categoria="c-lazer"))  # lazer: 2 lançamentos, 100
        self.categories(entry)
        cs = self.comps()
        self.assertEqual(len(cs), 8, "as 7 maiores e Outras")
        self.assertEqual([c[1] for c in cs[:7]], ["Moradia", "Mercado", "Restaurantes", "Transporte", "Contas da casa", "Saúde", "Educação"])
        # total 3.540; Outras: Lazer 100 (2 lançamentos), Compras 100 e Assinaturas 40 = 240 em 4 lançamentos
        self.assertEqual(cs[7], ("_outras", "Outras (3)", "4 lançamentos", "R$ 240", "6,8%"), "sem média para Outras")
        self.assertEqual(cs[0][3:], ("R$ 1.200", "33,9%"))
        self.assertEqual(self.js("[...document.querySelectorAll('#app .stack i')].length"), 8, "a barra também com 8 partes")
        self.assertEqual(self.js("document.querySelector('#app .stack i[data-v=\"_outras\"]').style.getPropertyValue('--c')"), "var(--c0)", "Outras em cinza")
        self.click('#app .composition[data-v="_outras"]')
        self.assertEqual(self.text('.stack-cap'), "Outras (3) · R$ 240 · 6,8%")
        top = self.js("[...document.querySelectorAll('#app .stat-duo > div')].map(d => [d.querySelector('span').textContent, d.querySelector('b').textContent])")
        self.assertEqual(top, [["Gastos em novembro", "R$ 3.540"], ["Média dos 3 meses antes", "R$ 0"]], "o total conta todas, também as de Outras")

    def test_oito_categorias_aparecem_todas(self):
        cats = ["c-moradia", "c-mercado", "c-restaurantes", "c-transporte", "c-contas", "c-saude", "c-educacao", "c-lazer"]
        self.categories([wake_alarm(f"g{k}", f"Gasto {k}", 100 * (8 - k), "2026-11-01", True, categoria=c) for k, c in enumerate(cats)])
        cs = self.comps()
        self.assertEqual(len(cs), 8)
        self.assertNotIn("_outras", [c[0] for c in cs], "com 8, nenhuma fica escondida em Outras")
        self.assertEqual(cs[-1][1:4], ("Lazer", "1 lançamento", "R$ 100"))


# =============================================================================================== campos
SPOTIFY = {"id": "r-spot", "tipo": "despesa", "descricao": "Spotify", "valor": 23.9, "dia": 22, "inicio": "2026-01", "conta": "k-ana", "cartao": True,
           "categoria": "c-assinaturas"}
_SUBS = {"chave": "r:r-spot", "rid": "r-spot", "origem": "fixo", "servico": "spotify", "nome": "Spotify", "descricao": "Spotify", "valor": 23.9, "freq_anual": False,
        "conta": "k-ana", "cartao": True, "categoria": "c-assinaturas", "dia": 22, "fonte": "https://www.spotify.com/br-pt/premium/", "dominio": "spotify.com",
        "conferido": "2026-10-18", "status": "ok", "texto": "Dá para economizar no plano anual.", "plano": "Premium Individual", "moeda": "BRL",
        "mensal": 23.9, "anual": 239, "pct": 16.7, "economia_ano": 47.8, "preco_anual": 239, "estimado": False}
HINT = "anual:r:r-spot"
TIPS = {"dicas": [dict(_SUBS, id=HINT)], "assinaturas": [_SUBS], "conferindo": False, "catalogo": ["Nabu Casa", "Claude", "Spotify", "Microsoft 365", "Deezer"], "dolar": None}


class TestFields(_Screen):
    def tips(self, d, ui=None, tips=None):
        self.open_(d, ui=ui)
        self.js("(T.S.dicas = a, T.render(), true)", tips or TIPS)
        self.wait()

    def change_to_yearly(self):
        self.tips(base(bancos=BANKS, recorrencias=[SPOTIFY]))
        self.click(f'[data-a="dica-anual"][data-v="{HINT}"]')
        self.assertEqual(self.sheet(), "Spotify no plano anual")

    def echo(self, yearly):
        """O texto da economia, montado aqui a partir de actual_economia (o desconto é conferido à mão em cada teste)."""
        e = self.js("T.actualEconomia(23.9, a)", yearly)
        brl = lambda v: self.js("T.brl(a)", v)  # noqa: E731
        return e, f"Você economiza {brl(e['real'])} por ano: {brl(e['desconto'])} de desconto menos {brl(e['rende'])} que o dinheiro renderia {e['rs']['onde']}, já com IR."

    def test_valor_do_plano_anual_atualiza_a_economia(self):
        self.change_to_yearly()
        self.type_in('#da-value', '20000')
        self.assertEqual(self.field_value('#da-value'), "200,00", "os números entram como centavos")
        e, txt = self.echo(200)
        self.assertAlmostEqual(e["desconto"], 86.8, places=6, msg="12 × 23,90 − 200")
        self.assertGreater(e["real"], 0)
        self.assertEqual(self.text('#da-savings'), txt)
        self.type_in('#da-value', '30000')
        self.assertEqual(self.text('#da-savings'), "Com esse valor, o anual não sai mais barato.", "R$ 300 é mais que 12 × 23,90 = 286,80")
        self.type_in('#da-value', '28680')
        self.assertEqual(self.text('#da-savings'), "Com esse valor, o anual não sai mais barato.", "igual a 12 mensalidades")
        # um desconto pequeno, que o rendimento das mensalidades come
        e = self.js("T.actualEconomia(23.9, 286)")
        self.assertTrue(e["desconto"] > 0 and e["real"] <= 0, e)
        self.type_in('#da-value', '28600')
        self.assertEqual(self.text('#da-savings'), f"O desconto é de R$ 0,80, mas deixar o dinheiro rendendo {e['rs']['onde']} e pagar por mês sai melhor.")
        self.type_in('#da-value', '123456789012345')
        self.assertEqual(self.field_value('#da-value'), "123.456.789,01", "no máximo 11 dígitos")

    def test_sem_valor_ou_sem_data_nao_muda(self):
        self.change_to_yearly()
        self.type_in('#da-value', '')
        self.assertEqual(self.field_value('#da-value'), "")
        self.click('.dialog-footer [data-a="da-ok"]')
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Coloque o valor."])
        self.assertEqual(self.account('.page-sheet .prefix.large.error'), 1)
        self.type_in('#da-value', '22000')
        self.assertEqual(self.js("T.OF.erro"), "", "digitar tira o erro")
        self.fill_in('#da-data', '')
        self.click('.dialog-footer [data-a="da-ok"]')
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Data inválida."])
        self.assertEqual(self.data()["recorrencias"], [SPOTIFY], "nada muda")

    def test_valor_e_data_escolhidos_vao_para_o_fixo_anual(self):
        self.change_to_yearly()
        self.type_in('#da-value', '22990')
        self.fill_in('#da-data', '2027-01-15')
        self.assertEqual(self.field_value('#da-value'), "229,90", "a data não apaga o valor")
        e, txt = self.echo(229.9)
        self.assertAlmostEqual(e["desconto"], 56.9, places=6)
        self.assertEqual(self.text('#da-savings'), txt, "trocar a data mantém a conta")
        self.click('.dialog-footer [data-a="da-ok"]')
        self.assertIsNone(self.sheet())
        monthly, yearly = self.data()["recorrencias"]
        self.assertEqual(monthly["fim"], "2026-12", "o mensal vai até dezembro")
        self.assertEqual((yearly["valor"], yearly["freq"], yearly["inicio"], yearly["dia"], yearly["conta"], yearly["cartao"]), (229.9, "anual", "2027-01", 15, "k-ana", True))

    def test_ultima_verificacao_das_dicas(self):
        cases = (("2026-11-02T08:15:00-03:00", "hoje às 08:15"), ("2026-11-01T21:40:00-03:00", "ontem às 21:40"),
                 ("2026-10-28T14:20:00-03:00", "28/10 às 14:20"), ("2025-12-28T09:05:00-03:00", "28/12/2025 às 09:05"))
        for when, txt in cases:
            with self.subTest(quando=when):
                self.tips(base(bancos=BANKS, recorrencias=[SPOTIFY]), ui={"tab": "mais", "maisTela": "invest"}, tips=dict(TIPS, atualizado=when))
                self.assertEqual(self.text('#dicas .tip-when'), f"Última verificação: {txt}.")
        self.assertEqual(self.js("T.longWhen('não é data')"), "", "data inválida: nada")
        self.tips(base(bancos=BANKS, recorrencias=[SPOTIFY]), ui={"tab": "mais", "maisTela": "invest"}, tips=dict(TIPS, atualizado="2026-11-02T08:15:00-03:00", conferindo=True))
        self.assertEqual(self.text('#dicas .tip-when'), "Conferindo agora…")
        self.assertTrue(self.pg.is_disabled('#dicas [data-a="dicas-conferir"]'))

    def test_dica_que_nao_vale_a_pena_trocar(self):
        # o anual com só R$ 3 de desconto: o rendimento das mensalidades come a diferença
        sig = dict(_SUBS, preco_anual=283.8, anual=283.8)
        er = self.js("T.actualEconomia(23.9, 283.8)")
        self.assertLess(er["real"], 10)
        self.tips(base(bancos=BANKS, recorrencias=[SPOTIFY]), ui={"tab": "mais", "maisTela": "invest"}, tips=dict(TIPS, dicas=[], assinaturas=[sig]))
        self.assertIn(f"O anual tem R$ 3 de desconto, mas o dinheiro rendendo {er['rs']['onde']} daria quase o mesmo. Não vale trocar.",
                      self.text('#dicas .subscription-st'))

    def test_observacao_do_lancamento(self):
        self.open_(base(bancos=BANKS), ui={"tab": "caixa"})
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.account('.page-sheet [data-lf="obs"]'), 0, "fechada de início")
        self.click('.page-sheet [data-a="lf-obs"]')
        self.assertEqual(self.account('.page-sheet [data-a="lf-obs"].on'), 1)
        self.type_in('#lf-value', '4590')
        self.fill_in('#lf-desc', 'Farmácia')
        self.fill_in('.page-sheet [data-lf="obs"]', 'Remédio da Carla')
        self.click('.dialog-footer [data-a="lf-salvar"]:not([data-mais])')
        (l,) = self.data()["lancamentos"]
        self.assertEqual((l["descricao"], l["valor"], l["obs"]), ("Farmácia", 45.9, "Remédio da Carla"))
        self.click(f'.entry[data-id="{l["id"]}"]')
        self.assertEqual(self.pg.input_value('.page-sheet [data-lf="obs"]'), "Remédio da Carla", "ao editar, a observação já vem aberta")
        self.click('.page-sheet [data-a="lf-obs"]')
        self.assertEqual(self.account('.page-sheet [data-lf="obs"]'), 0, "tocar de novo fecha")

    def test_vezes_do_parcelado_redesenham_sem_tirar_o_cursor(self):
        self.open_(base(bancos=BANKS), ui={"tab": "caixa"})
        self.click('#nav [data-a="novo"]')
        self.type_in('#lf-value', '120000')
        self.click('.page-sheet [data-a="lf-set"][data-k="repete"][data-v="parcelado"]')
        self.assertEqual(self.text('.page-sheet .duo .help-text'), "10x de R$ 120,00", "começa em 10 vezes")
        self.type_in('.page-sheet [data-lf="vezes"]', '12')
        self.assertEqual(self.text('.page-sheet .duo .help-text'), "10x de R$ 120,00", "enquanto digita, a janela não se redesenha")
        self.pg.wait_for_function("document.querySelector('.page-sheet .duo .help-text').textContent.includes('12x')", timeout=2000)
        self.assertEqual(self.text('.page-sheet .duo .help-text'), "12x de R$ 100,00", "a janela se redesenha sozinha logo depois")
        self.assertEqual(self.js("(e => [e.dataset.lf, e.selectionStart, e.value])(document.activeElement)"), ["vezes", 2, "12"],
                         "o cursor continua no campo, no fim")
        self.pg.keyboard.type("x59")
        self.assertEqual(self.pg.input_value('.page-sheet [data-lf="vezes"]'), "125", "só números, até 3")
        self.pg.wait_for_function("document.querySelector('.page-sheet .duo .help-text').textContent.includes('125x')", timeout=2000)
        self.type_in('.page-sheet [data-lf="vezes"]', '999')
        self.click('.dialog-footer [data-a="lf-salvar"]:not([data-mais])')
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["De 2 a 600 vezes."], "999 é um número errado")

    def test_desconto_em_reais_digita_em_centavos(self):
        # um desconto em reais (modo fixo, gravado antes dos impostos em %): o campo aceita reais e centavos
        plan_data = {"id": "x-pl", "descricao": "Plano de saúde", "modo": "fixo", "valor": 300, "base": "", "categoria": "c-saude"}
        salt = rec("l-sal", "Salário", 5000, "2026-11-05", conta="k-verde", categoria="c-salario", descontos=[plan_data])
        self.open_(base(bancos=BANKS, lancamentos=[salt]), ui={"tab": "caixa"})
        self.click('.entry[data-id="l-sal"]')
        self.assertEqual(self.text('#lfd-v-0'), "− R$ 300,00")
        self.type_in('.page-sheet [data-lfd="valor"][data-i="0"]', '45050')
        self.assertEqual(self.pg.input_value('.page-sheet [data-lfd="valor"][data-i="0"]'), "450,50")
        self.assertEqual(self.text('#lfd-v-0'), "− R$ 450,50")
        self.assertEqual(self.js("document.querySelector('#lf-desc-result .liq b').textContent"), "R$ 4.549,50", "o líquido acompanha")
        self.click('.dialog-footer [data-a="lf-salvar"]')
        x = self.data()["lancamentos"][0]["descontos"][0]
        self.assertEqual((x["modo"], x["valor"]), ("fixo", 450.5))

    # (era bug)
    def test_desconto_em_reais_nao_aparece_como_porcentagem(self):
        plan_data = {"id": "x-pl", "descricao": "Plano de saúde", "modo": "fixo", "valor": 300, "base": "", "categoria": "c-saude"}
        salt = rec("l-sal", "Salário", 5000, "2026-11-05", conta="k-verde", categoria="c-salario", descontos=[plan_data])
        self.open_(base(bancos=BANKS, lancamentos=[salt]), ui={"tab": "caixa"})
        self.click('.entry[data-id="l-sal"]')
        field = self.js("(e => [e.parentElement.innerText.trim(), e.getAttribute('aria-label')])(document.querySelector('.page-sheet [data-lfd=\"valor\"]'))")
        self.assertNotIn("%", field[0])
        self.assertNotEqual(field[1], "Porcentagem do bruto")


if __name__ == "__main__":
    unittest.main()
