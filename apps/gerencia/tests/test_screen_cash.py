"""A área Caixa na tela (app/www/app.js), do jeito que a pessoa usa: tocar, digitar, salvar e conferir.

Nova despesa, Novo recebimento e Novo aporte, editar e apagar, cartão e faturas, parcelas, fixos (todo mês e todo ano),
salário com descontos na fonte, despesa descontada do salário, Paguei/Recebi/Apliquei, Ajustar saldo, a lista do mês
(meses, filtros, números do topo, saldo), Categorias, Fluxo e os avisos de contas no Início.

Os cálculos puros (saldo, resumo do mês, faturas, materializar...) já estão em tests/test_screen.py: aqui é a tela.
O relógio está parado em 02/11/2026 (segunda-feira); o Banco Azul tem os cartões da Ana (fecha 5, vence 12) e do Beto
(fecha 25, vence 5) e o Banco Verde, uma conta da Ana sem cartão (tests/screen_base.py). Dados sempre inventados.

Os testes marcados com @unittest.expectedFailure esperam o certo e falham hoje: são bugs suspeitos (veja o "BUG:").
"""
import unittest
from datetime import date

from tests.screen_base import Screen, base, spaces, BANKS
from services import calc  # noqa: E402
from shared import holidays  # noqa: E402


def wake_alarm(id, description, value, date_text, paid=False, **more):
    return dict(id=id, tipo="despesa", descricao=description, valor=value, data=date_text, pago=paid, **more)


def rec(id, description, value, date_text, paid=False, **more):
    return dict(id=id, tipo="receita", descricao=description, valor=value, data=date_text, pago=paid, **more)


def recurring(id, description, value, day, start, kind="despesa", **more):
    return dict(id=id, tipo=kind, descricao=description, valor=value, dia=day, inicio=start, **more)


LIGHT = recurring("r-luz", "Luz", 150, 10, "2026-01", categoria="c-contas")
RECURRING_SALARY = recurring("r-sal", "Salário", 5000, 5, "2026-01", kind="receita", conta="k-verde", categoria="c-salario")
PLAN_DATA = recurring("r-plano", "Plano de saúde", 400, 20, "2026-01", categoria="c-saude", vinculo="r-sal")
INSS = {"id": "x-inss", "descricao": "INSS", "modo": "pct", "valor": 11, "base": "", "categoria": "c-impostos"}


_PAGE = {}  # um Chromium só para todas as classes deste arquivo (abrir um por classe custava ~0,6 s cada)


def tearDownModule():
    if _PAGE:
        _PAGE["b"].close()
        _PAGE["pw"].stop()
        _PAGE.clear()


class Box(Screen):
    """Ajudantes da área Caixa (sem testes aqui)."""

    @classmethod
    def setUpClass(cls):
        if not _PAGE:
            super().setUpClass()
            # "reduzir movimento" do celular: o app tira as animações (styles.css) e o clique não espera a janela parar de subir
            cls.pg.emulate_media(reduced_motion="reduce")
            _PAGE.update(pw=cls.pw, b=cls.b, ctx=cls.ctx, pg=cls.pg, errors=cls.errors)
        for k, v in _PAGE.items():
            setattr(cls, k, v)

    @classmethod
    def tearDownClass(cls):
        pass  # o navegador fecha no fim do arquivo (tearDownModule)

    def tearDown(self):
        # a janela que ia se redesenhar sozinha (depois de digitar) não se redesenha no meio do próximo teste
        self.js("(clearTimeout(T.pfT), true)")
        super().tearDown()

    def box(self, ui=None, **data):
        """Abre o app na aba Caixa com os bancos de exemplo e estes dados."""
        # descAberto (os descontos de um recebimento abertos na lista) não está no estado inicial da base: volta fechado
        self.open_(base(bancos=BANKS, **data), ui=dict({"tab": "caixa", "descAberto": None}, **(ui or {})))

    def new_one(self, kind="despesa"):
        """O Adicionar da aba Caixa (abre a Nova despesa) e, se pedir, troca para Recebimento ou Aporte."""
        self.click('#nav [data-a="novo"]')
        if kind != "despesa":
            self.click(f'.page-sheet [data-a="lf-tipo"][data-v="{kind}"]')

    def redraw(self):
        """Depois de digitar a data, as vezes ou uma descrição conhecida, a janela se redesenha sozinha logo depois: agora."""
        self.js("(clearTimeout(T.pfT), T.TOP_SHEET && T.renderSheet(), true)")

    def date_text(self, value):
        self.fill_in('#lf-data', value)
        self.redraw()

    def save(self, reach=None):
        """Salvar (no fixo: alcance 'este' para Só este mês, 'todos' para Todos os meses)."""
        self.click(f'.page-sheet [data-a="lf-salvar"][data-v="{reach}"]' if reach else '.page-sheet [data-a="lf-salvar"]:not([data-mais])')

    def situation(self):
        return self.text('.page-sheet [data-a="lf-pago"].on')

    def marked_items(self, sel):
        """Os botões escolhidos (acesos) na janela."""
        return self.texts(f'.page-sheet {sel}.on')

    def category(self, id):
        self.click(f'.page-sheet [data-a="lf-set"][data-k="categoria"][data-v="{id}"]')

    def repeat(self, how):
        self.click(f'.page-sheet [data-a="lf-set"][data-k="repete"][data-v="{how}"]')

    def entry(self, id):
        return next(l for l in self.data()["lancamentos"] if l["id"] == id)

    def entry_list(self):
        return sorted(self.data()["lancamentos"], key=lambda l: (l["data"], l["descricao"]))

    def ids(self):
        """Os lançamentos soltos na lista do caixa, na ordem da tela (sem os de dentro das faturas e dos recebimentos)."""
        return self.js("[...document.querySelectorAll('.cash-list .entry[data-a=\"lanc\"]')].map(e => e.dataset.id)")

    def statements(self):
        return self.texts('.cash-list .entry.invoice')

    def month(self, n):
        """Anda n meses na lista (negativo: para trás)."""
        for _ in range(abs(n)):
            self.click(f'[data-a="cx-mes"][data-v="{1 if n > 0 else -1}"]')

    def exclude(self):
        self.click('.page-sheet [data-a="lf-excluir"]')

    def options(self):
        return self.texts('.dialog-footer [data-a="escolha"]')

    def undo(self):
        """O Desfazer do aviso de baixo (depois de um Apagar)."""
        self.assertEqual(self.js("(b => b && b.textContent)(document.querySelector('#toast.on .toast-a'))"), "Desfazer")
        self.click('#toast .toast-a')
        self.wait()

    def choose(self, label):
        ops = self.options()
        self.assertIn(label, ops, "a opção existe")
        self.click('.dialog-footer [data-a="escolha"]', ops.index(label))

    def summary(self):
        """Os números do topo do mês (Entrou, Saiu, Sobrou) e as linhas pequenas embaixo deles."""
        return spaces(self.pg.locator('.cash-summary > div > b').all_text_contents()), spaces(self.pg.locator('.cash-summary > div > small').all_text_contents())


# ---------------------------------------------------------------------------------------------------------------
class TestUntilSameDay1199(Box):
    """No mês de hoje, no pé do Entrou, Saiu e Sobrou, o total dos gastos até hoje
    contra o do mês passado até o mesmo dia. É a conta do O que mais subiu (o expenses_categories), a mesma do servidor (calc.ate_mesmo_dia)."""
    NOV = [wake_alarm("n1", "Mercado", 2640, "2026-11-10", True, categoria="c-mercado"), wake_alarm("n2", "Cinema", 300, "2026-11-28", True, categoria="c-lazer"),
           rec("n3", "Freela", 900, "2026-11-08", True)]
    TEN = [wake_alarm("d1", "Mercado", 2000, "2026-12-05", True, categoria="c-mercado"), wake_alarm("d2", "Presente", 500, "2026-12-30", categoria="c-lazer"),
           wake_alarm("d3", "Aporte", 800, "2026-12-10", True, categoria="c-investimentos", aporte=True)]

    def setUp(self):
        self.pg.clock.set_fixed_time("2026-12-23T10:00:00-03:00")
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))

    def row(self):
        return self.js("(e => e && [e.textContent, (e.querySelector('b') || {}).className || ''])(document.querySelector('#app .cash-summary > .cash-same'))")

    def home(self, *entry_list, **aj):
        d = base(bancos=BANKS, lancamentos=[*entry_list])
        d["ajustes"].update(aj)
        self.open_(d, ui={"tab": "caixa"})
        # o servidor diz o mesmo
        when = date.fromisoformat(self.js("T.iso(T.today())"))
        self.assertEqual(self.js("T.untilSameDay()"), calc.until_same_day(self.js("T.S.d"), when))
        return self.row()

    def test_menos_mais_e_o_mesmo(self):
        self.assertEqual(self.home(*self.NOV, *self.TEN), ["Até o dia 23: R$ 640 a menos que em novembro", "incoming"])
        self.assertEqual(self.home(*self.NOV, *self.TEN, wake_alarm("d4", "Hotel", 1000.4, "2026-12-20", True)), ["Até o dia 23: R$ 360 a mais que em novembro", "outgoing"])
        self.assertEqual(self.home(*self.NOV, dict(self.TEN[0], valor=2640.3)), ["Até o dia 23: o mesmo que em novembro", ""], "a diferença de centavos")
        self.assertEqual(self.home(*self.NOV), ["Até o dia 23: R$ 2.640 a menos que em novembro", "incoming"], "nada gasto em dezembro")

    def test_sem_gasto_no_mes_passado_ate_o_dia_nao_aparece(self):
        self.assertIsNone(self.home(*self.TEN))
        self.assertIsNone(self.home(self.NOV[1], *self.TEN), "só depois do dia 23")

    def test_so_no_mes_de_hoje(self):
        self.home(*self.NOV, *self.TEN)
        for n in (-1, 1):
            self.month(n)
            self.assertIsNone(self.row())
            self.month(-n)
        self.assertIsNotNone(self.row())

    def test_os_valores_escondidos_e_o_lugar(self):
        self.home(*self.NOV, *self.TEN)
        place = self.js("""(() => { const r = document.querySelector('.cash-summary'), p = r.querySelector('.cash-same'), a = r.getBoundingClientRect(), b = p.getBoundingClientRect();
          return [r.lastElementChild === p, Math.abs(a.width - b.width) < 3, getComputedStyle(p).borderLeftWidth, getComputedStyle(p.querySelector('b')).fontSize, getComputedStyle(p).fontSize]; })()""")
        self.assertEqual(place, [True, True, "0px", "14px", "14px"], "no pé dos três números, na largura do cartão")
        self.js("(T.S.oculto = true, T.render(), true)")
        self.assertEqual(self.row()[0], "Até o dia 23: R$ ••••• a menos que em novembro")

    def test_com_o_mes_que_fecha_noutro_dia(self):
        # fecha no dia 25: no dia 23, dezembro ainda é o mês do Caixa; no dia 28, ele já mostra janeiro
        self.assertEqual(self.home(*self.NOV, *self.TEN, mes_fecha="dia", mes_dia=25)[1], "incoming")
        self.pg.clock.set_fixed_time("2026-12-28T10:00:00-03:00")
        self.assertIsNone(self.home(*self.NOV, *self.TEN, mes_fecha="dia", mes_dia=25))

    def test_o_mes_passado_mais_curto(self):
        self.pg.clock.set_fixed_time("2026-03-31T10:00:00-03:00")
        feb = wake_alarm("f1", "Mercado", 100, "2026-02-28", True)
        self.assertEqual(self.home(feb, wake_alarm("m1", "Mercado", 40, "2026-03-31", True)), ["Até o dia 31: R$ 60 a menos que em fevereiro", "incoming"])


# ---------------------------------------------------------------------------------------------------------------
class TestNewEntry(Box):
    """Nova despesa, Novo recebimento e Novo aporte: o que já vem preenchido, os erros e o que fica salvo."""

    def test_adicionar_no_caixa_abre_nova_despesa_de_hoje(self):
        self.box()
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Nova despesa")
        self.assertEqual(self.pg.input_value('#lf-data'), "2026-11-02", "a data começa em hoje")
        self.assertEqual(self.pg.input_value('#lf-value'), "", "o valor começa vazio")
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="repete"]'), ["Uma vez"])

    def test_salvar_sem_valor_mostra_erro_e_nao_lanca(self):
        self.box()
        self.new_one()
        self.save()
        self.assertEqual(self.sheet(), "Nova despesa", "a janela continua aberta")
        self.assertEqual(self.texts('.page-sheet .msg-error'), ["Coloque o valor."])
        self.assertEqual(self.account('.page-sheet .prefix.error'), 1, "o campo do valor fica marcado")
        self.assertEqual(self.data()["lancamentos"], [], "nada foi lançado")

    def test_despesa_de_hoje_comeca_paga(self):
        self.box()
        self.new_one()
        self.assertEqual(self.situation(), "Pago")
        self.type_in('#lf-value', '2500')
        self.save()
        self.assertTrue(self.data()["lancamentos"][0]["pago"], "gravada como paga")

    def test_despesa_com_data_futura_fica_a_pagar(self):
        self.box()
        self.new_one()
        self.date_text("2026-11-20")
        self.assertEqual(self.situation(), "A pagar", "vence depois de hoje: a pagar")
        self.type_in('#lf-value', '9990')
        self.save()
        l = self.data()["lancamentos"][0]
        self.assertEqual((l["data"], l["pago"], l["valor"]), ("2026-11-20", False, 99.9))

    def test_categorias_acompanham_o_tipo(self):
        self.box()
        self.new_one()
        cats = lambda: self.texts('.page-sheet [data-a="lf-set"][data-k="categoria"]')
        self.assertIn("Mercado", cats(), "na despesa, as categorias de gasto")
        self.assertNotIn("Salário", cats(), "sem as de recebimento")
        self.category("c-mercado")
        self.click('.page-sheet [data-a="lf-tipo"][data-v="receita"]')
        self.assertEqual(cats(), ["Salário", "Freelance", "Rendimentos", "Vendas", "Reembolso", "Outros recebimentos"], "no recebimento, só as de recebimento")
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="categoria"]'), [], "a categoria de gasto não passa para o recebimento")

    def test_sem_descricao_usa_o_nome_da_categoria(self):
        self.box()
        self.new_one()
        self.type_in('#lf-value', '4590')
        self.assertEqual(self.pg.input_value('#lf-value'), "45,90", "os números entram como centavos")
        self.category("c-mercado")
        self.save()
        l = self.data()["lancamentos"][0]
        self.assertEqual((l["descricao"], l["categoria"], l["valor"]), ("Mercado", "c-mercado", 45.9))
        self.assertEqual(self.notice(), "Lançado")
        self.assertIsNone(self.sheet(), "a janela fecha")

    def test_descricao_mostra_o_texto_todo(self):
        # A descrição cresce com o texto (nada cortado) e aumenta puxando o canto; o Enter não quebra a linha
        self.box()
        self.new_one()
        self.assertEqual(self.js("document.querySelector('#lf-desc').tagName"), "TEXTAREA")
        self.fill_in('#lf-desc', 'Compra grande no mercado do bairro com as coisas da festa de aniversário da Ana')
        self.pg.press('#lf-desc', 'Enter')
        info = self.js("(() => { const e = document.querySelector('#lf-desc'); return [e.value.includes(String.fromCharCode(10)), e.scrollHeight <= e.clientHeight + 2, e.clientHeight > 50]; })()")
        self.assertEqual(info, [False, True, True], "sem quebra de linha, o texto todo à vista")

    def test_descricao_ja_usada_traz_categoria_e_conta(self):
        self.box(lancamentos=[
            wake_alarm("l1", "Padaria Sol", 12.5, "2026-10-01", True, categoria="c-mercado", conta="k-beto", cartao=True),
            wake_alarm("l2", "Farmácia", 40, "2026-10-20", True, categoria="c-saude", conta="k-verde")])
        self.new_one()
        self.assertEqual(self.marked_items('[data-a="lf-conta"]'), ["Banco Verde · Ana"], "começa na conta da última despesa")
        self.fill_in('#lf-desc', 'padaria sol')
        self.redraw()
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="categoria"]'), ["Mercado"], "a categoria da última Padaria Sol")
        self.assertEqual(self.marked_items('[data-a="lf-conta"]'), ["Banco Azul · Beto"], "a conta da última Padaria Sol")
        self.assertEqual(self.marked_items('[data-a="lf-cartao"]'), ["Cartão de crédito"], "no cartão, como da outra vez")

    def test_1_98_categoria_aprendida_com_o_uso(self):
        """A categoria que a casa costuma dar à descrição (a mais usada; sem a igual, a da mesma primeira palavra), até a pessoa escolher; a conta da
        tela e a do calc.py são a mesma."""
        from services import calc
        ls = [wake_alarm("a1", "Padaria Sol", 10, "2026-08-01", True, categoria="c-lazer"),
              wake_alarm("a2", "Padaria Sol 2/3", 10, "2026-09-01", True, categoria="c-mercado"),
              wake_alarm("a3", "Padaria Sol de outubro", 10, "2026-10-01", True, categoria="c-mercado"),
              wake_alarm("b1", "Farmácia Sol", 30, "2026-09-02", True, categoria="c-saude"),
              wake_alarm("b2", "Farmácia Lua", 30, "2026-09-12", True, categoria="c-saude"),
              wake_alarm("b3", "Farmácia Mar", 30, "2026-10-02", True, categoria="c-saude"),
              wake_alarm("c1", "Feira", 30, "2026-10-03", True, categoria="c-outros-gastos"),
              wake_alarm("d1", "Acerto", 30, "2026-10-04", True, categoria="c-lazer", ajuste=True)]
        self.box(lancamentos=ls)
        d = self.data()
        for desc in ("padaria sol", "Padaria Sol 3/3", "Farmácia Nova", "Feira", "Acerto", "Bar", "", "2026", "Farm"):
            with self.subTest(desc=desc):
                self.assertEqual(self.js("T.learnedCategory('despesa', a)", desc), calc.learned_category(d, "despesa", desc))
        self.assertEqual([calc.learned_category(d, "despesa", x) for x in ("Padaria Sol 3/3", "Farmácia Nova", "Feira", "Acerto")], ["c-mercado", "c-saude", "", ""])
        self.assertEqual(self.js("T.descriptionKey(a)", "Luz de Março 2026 (3/10)"), calc.description_key("Luz de Março 2026 (3/10)"))
        self.new_one()
        self.fill_in('#lf-desc', 'Farmácia Nova')
        self.redraw()
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="categoria"]'), ["Saúde"])
        self.fill_in('#lf-desc', 'Padaria Sol')
        self.redraw()
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="categoria"]'), ["Mercado"], "a descrição mudou e ninguém escolheu: a categoria acompanha")
        self.click('.page-sheet [data-a="lf-set"][data-k="categoria"][data-v="c-lazer"]')
        self.fill_in('#lf-desc', 'Farmácia Nova')
        self.redraw()
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="categoria"]'), ["Lazer"], "a pessoa escolheu: fica a dela")

    def test_1_57_sem_cartao_de_debito_e_pix(self):
        banks = [dict(BANKS[0], contas=[dict(BANKS[0]["contas"][0], debito=False), BANKS[0]["contas"][1]]), BANKS[1]]
        self.open_(base(bancos=banks), ui={"tab": "caixa"})
        self.new_one()
        self.click('.page-sheet [data-a="lf-conta"][data-v="k-ana"]')
        self.assertEqual(self.texts('.page-sheet [data-a="lf-cartao"]'), ["Pix", "Cartão de crédito"], "a conta da Ana não tem cartão de débito")
        self.click('.page-sheet [data-a="lf-conta"][data-v="k-beto"]')
        self.assertEqual(self.texts('.page-sheet [data-a="lf-cartao"]'), ["Débito ou Pix", "Cartão de crédito"], "a do Beto tem")

    def test_categoria_sem_o_botao_de_nova(self):
        """A grade de categorias da janela só tem as categorias; a nova é criada em Mais › Categorias."""
        self.box()
        self.new_one()
        self.assertEqual(self.account('.page-sheet .chip.add'), 0, "sem o + Categoria")
        self.assertEqual(self.account('.page-sheet [data-a="lf-cat-nova"]'), 0)
        self.assertGreater(self.account('.page-sheet [data-a="lf-set"][data-k="categoria"]'), 0, "as categorias continuam")

    def test_novo_aporte_nasce_a_aplicar_e_todo_mes(self):
        self.open_(base(bancos=BANKS))
        self.click('#nav [data-a="novo"]')
        self.click('.choices [data-a="aporte-novo"]')
        self.assertEqual(self.sheet(), "Novo aporte")
        self.assertEqual(self.situation(), "A aplicar", "o compromisso nasce a aplicar")
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="repete"]'), ["Todo mês"])
        self.type_in('#lf-value', '80000')
        self.save()
        d = self.data()
        self.assertEqual(d["lancamentos"], [], "nada sai do caixa ainda")
        r = d["recorrencias"][0]
        self.assertEqual((r["aporte"], r["valor"], r["dia"], r["inicio"], r["categoria"], r["descricao"]),
                         (True, 800, 2, "2026-11", "c-investimentos", "Aporte nos investimentos"))
        self.assertEqual(self.notice(), "Aporte cadastrado: todo mês, também na projeção")

    def test_1_148_novo_aporte_com_a_ia(self):
        self.open_(base(bancos=BANKS))
        self.click('#nav [data-a="novo"]')
        self.click('.choices [data-a="aporte-novo"]')
        self.assertEqual(self.sheet(), "Novo aporte")
        self.assertTrue(self.account('.page-sheet .imp-field[data-modo="caixa"]'),
                        "o Trazer de mensagem ou imagem também no aporte")


class TestWeekend1152(Box):
    """10/01/2027 é um domingo; 10/04/2027 e 10/07/2027, sábados."""

    def fds(self, v):
        self.click(f'.page-sheet [data-a="lf-set"][data-k="fds"][data-v="{v}"]')

    def test_novo_fixo_na_segunda(self):
        self.box()
        self.new_one("receita")
        self.date_text("2026-12-10")
        self.type_in('#lf-value', '500000')
        self.fill_in('#lf-desc', 'Salário')
        self.assertEqual(self.account('.page-sheet .lf-fds'), 0, "Uma vez: sem o fim de semana")
        self.repeat("mensal")
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="fds"]'), ["No mesmo dia"])
        self.assertNotIn("cai num", self.sheet_text())
        self.fds("seg")
        self.assertIn("Em janeiro de 2027, o dia 10 cai num domingo: fica para segunda, 11.", self.sheet_text())
        self.assertNotIn("Vale ao salvar", self.sheet_text())
        self.save()
        r = self.data()["recorrencias"][0]
        self.assertEqual((r["dia"], r["fds"]), (10, "seg"))
        self.assertEqual(self.js("T.instance(T.S.d.recorrencias[0], '2027-01').data"), "2027-01-11")
        self.assertEqual(self.js("T.recurringDate(T.S.d.recorrencias[0], '2026-12')"), "2026-12-10", "no meio da semana, o dia mesmo")
        self.assertEqual(self.js("T.adjustWeekend('2027-01-10', 'nada')"), "2027-01-10")
        self.month(2)
        self.assertEqual(self.ids(), [f"v:{r['id']}:2027-01"])

    def test_todo_ano_e_o_fim_do_mes_que_vai_para_o_mes_seguinte(self):
        self.box()
        self.new_one()
        self.date_text("2027-01-31")
        self.type_in('#lf-value', '10000')
        self.repeat("anual")
        self.fds("seg")
        self.assertIn("Em janeiro de 2027, o dia 31 cai num domingo: fica para segunda, 1 de fevereiro.", self.sheet_text())
        self.save()
        r = self.data()["recorrencias"][0]
        self.assertEqual((r["freq"], r["fds"]), ("anual", "seg"))
        # o de janeiro de 2027 cai em fevereiro, e o mês das categorias também o conta em fevereiro
        self.assertEqual(self.js("T.periodEntries('2027-02').filter(o => o.recorrencia === a).map(o => o.data)", r["id"]), ["2027-02-01"])
        self.assertEqual(self.js("T.periodEntries('2027-01').filter(o => o.recorrencia === a).length", r["id"]), 0)

    def test_o_feriado_1165(self):
        """21/04/2027 (Tiradentes) é uma quarta. A conta dos feriados é a mesma do calc.py."""
        self.box()
        self.new_one()
        self.date_text("2027-04-21")
        self.type_in('#lf-value', '10000')
        self.repeat("mensal")
        self.assertEqual(self.texts('.page-sheet [data-a="lf-set"][data-k="fds"]'), ["No mesmo dia", "No dia útil seguinte", "No dia útil anterior"])
        self.fds("seg")
        self.assertIn("Em abril de 2027, o dia 21 é feriado (Tiradentes): fica para quinta, 22.", self.sheet_text())
        self.fds("sex")
        self.assertIn("Em abril de 2027, o dia 21 é feriado (Tiradentes): fica para terça, 20.", self.sheet_text())
        self.assertEqual(self.js("[T.adjustWeekend('2026-04-03', 'sex'), T.adjustWeekend('2026-02-15', 'seg'), T.adjustWeekend('2027-01-01', 'seg')]"),
                         ["2026-04-02", "2026-02-18", "2027-01-04"], "Sexta-feira Santa, Carnaval, Ano-novo")
        for a in (2023, 2024, 2026, 2030, 2038):
            self.assertEqual(self.js("T.computedHolidays(a)", a), holidays.calculated(a), a)
        self.assertEqual(self.js("T.holiday('x')"), "")
        # os da BrasilAPI (o servidor manda) valem no lugar da conta, ano a ano
        self.js("T.setHolidays({'2027': {'2027-03-03': 'Feriado inventado'}, 'abc': {}, '2028': {}})")
        self.assertEqual(self.js("[T.holiday('2027-03-03'), T.holiday('2027-04-21'), T.holiday('2026-04-21'), Object.keys(T.HOLIDAYS_API)]"),
                         ["Feriado inventado", "", "Tiradentes", ["2027"]])
        self.js("T.setHolidays(null)")
        self.assertEqual(self.js("T.holiday('2027-04-21')"), "Tiradentes")

    def test_fixo_que_ja_existe(self):
        abr = wake_alarm("m-abr", "Luz", 150, "2027-04-10", recorrencia="r-luz", competencia="2027-04")
        self.box(recorrencias=[dict(LIGHT)], lancamentos=[abr])
        self.js("(T.openEntry('v:r-luz:2027-01'), true)")
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="fds"]'), ["No mesmo dia"])
        self.assertEqual(self.pg.locator('.page-sheet .lf-fds .lbl').inner_text(), "Se cair no fim de semana ou feriado")
        self.fds("sex")
        self.assertIn("Em janeiro de 2027, o dia 10 cai num domingo: fica para sexta, 8. Vale no Salvar todos os meses.", self.sheet_text())
        self.save("todos")
        self.assertEqual(self.data()["recorrencias"][0]["fds"], "sex")
        self.assertEqual(self.entry("m-abr")["data"], "2027-04-09", "o de abril, já lançado e a pagar, vai junto para a sexta")
        self.assertEqual(self.js("T.instance(T.S.d.recorrencias[0], '2027-01').data"), "2027-01-08")
        self.js("(T.openEntry('v:r-luz:2027-07'), true)")
        t = self.sheet_text()
        self.assertIn("todo dia 10 (no fim de semana ou feriado, no dia útil anterior)", t)
        self.assertIn("Em julho de 2027, o dia 10 cai num sábado: fica para sexta, 9.", t)
        self.assertEqual(self.pg.input_value('#lf-data'), "2027-07-09")
        self.assertEqual(self.marked_items('[data-a="lf-set"][data-k="fds"]'), ["No dia útil anterior"])
        # Só este mês não muda o fixo
        self.fds("seg")
        self.save("este")
        self.assertEqual(self.data()["recorrencias"][0]["fds"], "sex")
        # e No mesmo dia, em Todos os meses, tira
        self.js("(T.openEntry('v:r-luz:2027-01'), true)")
        self.fds("")
        self.save("todos")
        self.assertNotIn("fds", self.data()["recorrencias"][0])
        self.assertEqual(self.entry("m-abr")["data"], "2027-04-10", "o de abril volta para o dia 10")


# ---------------------------------------------------------------------------------------------------------------
BAKERY = wake_alarm("l1", "Padaria", 12.5, "2026-11-01", True, conta="k-verde", categoria="c-mercado")


class TestEditDelete(Box):
    def test_tocar_no_lancamento_abre_para_editar(self):
        self.box(lancamentos=[BAKERY])
        self.click('.entry[data-id="l1"]')
        self.assertEqual(self.sheet(), "Despesa")
        self.assertEqual((self.pg.input_value('#lf-value'), self.pg.input_value('#lf-desc'), self.pg.input_value('#lf-data')),
                         ("12,50", "Padaria", "2026-11-01"), "com o que foi lançado")
        self.assertEqual(self.marked_items('[data-a="lf-conta"]'), ["Banco Verde · Ana"])
        # A lixeira no pé, à esquerda, só o ícone
        self.assertEqual(self.account('.dialog-header [data-a="lf-excluir"]'), 0, "sem a lixeira no alto")
        self.assertEqual(self.pg.eval_on_selector_all('.dialog-footer .btn', 'bs => bs.map(b => b.dataset.a)'), ["lf-excluir", "lf-duplicar", "lf-salvar"])
        self.assertEqual(self.pg.get_attribute('.dialog-footer [data-a="lf-excluir"]', 'aria-label'), "Apagar")
        self.assertEqual(self.account('.page-sheet [data-k="repete"]'), 0, "sem o Repetir, que é só do lançamento novo")
        self.assertEqual(self.texts('.dialog-footer .btn'), ["", "Duplicar", "Salvar"])

    def test_duplicar_abre_uma_nova_igual_e_salva_outra(self):
        self.box(lancamentos=[BAKERY])
        self.click('.entry[data-id="l1"]')
        self.click('.dialog-footer [data-a="lf-duplicar"]')
        self.assertEqual(self.sheet(), "Nova despesa")
        self.assertEqual((self.pg.input_value('#lf-value'), self.pg.input_value('#lf-desc')), ("12,50", "Padaria"))
        self.assertEqual(self.account('.page-sheet [data-a="lf-excluir"]'), 0, "a cópia ainda não existe: sem a lixeira")
        self.save()
        ls = self.data()["lancamentos"]
        self.assertEqual([(l["descricao"], l["valor"]) for l in ls], [("Padaria", 12.5), ("Padaria", 12.5)])
        self.assertNotEqual(ls[0]["id"], ls[1]["id"])

    def test_editar_muda_o_mesmo_lancamento(self):
        self.box(lancamentos=[BAKERY])
        self.click('.entry[data-id="l1"]')
        self.type_in('#lf-value', '1590')
        self.save()
        self.assertEqual([(l["id"], l["valor"], l["descricao"]) for l in self.data()["lancamentos"]], [("l1", 15.9, "Padaria")], "o mesmo, sem criar outro")
        self.assertEqual(self.notice(), "Salvo")
        self.assertIn("− R$ 15,90", self.text('.entry[data-id="l1"]'))

    def test_excluir_pede_confirmacao_e_apaga(self):
        self.box(lancamentos=[BAKERY])
        self.click('.entry[data-id="l1"]')
        self.exclude()
        self.assertEqual(self.sheet(), "Apagar lançamento?")
        self.assertIn("Padaria, R$ 12,50.", self.sheet_text())
        self.assertEqual(len(self.data()["lancamentos"]), 1, "nada apagado antes de confirmar")
        self.click('.dialog-footer [data-a="confirmar"]')
        self.assertEqual(self.data()["lancamentos"], [])
        self.assertEqual(self.notice(), "Lançamento apagado")
        self.assertEqual(self.ids(), [], "sai da lista")

    def test_cancelar_exclusao_nao_apaga(self):
        self.box(lancamentos=[BAKERY])
        self.click('.entry[data-id="l1"]')
        self.exclude()
        self.click('.dialog-footer [data-a="fechar"]')
        self.assertEqual([l["id"] for l in self.data()["lancamentos"]], ["l1"])
        self.assertEqual(self.ids(), ["l1"])

    # BUG: "Apagar lançamento?" (e "Apagar fixo", "Apagar parcela") abre no lugar da janela do lançamento (confirmar/escolher
    # chamam open_sheet sem "sobre"), então Cancelar, X e o Voltar do celular fecham tudo. Pelo AGENTS.md, uma janela aberta
    # de dentro de outra volta para ela. Reproduzir: Caixa › tocar num lançamento › lixeira › Cancelar: volta para a tela do
    # caixa, não para a Despesa.
    def test_cancelar_exclusao_volta_para_o_lancamento(self):
        self.box(lancamentos=[BAKERY])
        self.click('.entry[data-id="l1"]')
        self.exclude()
        self.click('.dialog-footer [data-a="fechar"]')
        self.assertEqual(self.sheet(), "Despesa", "o Cancelar volta para a janela de onde a confirmação saiu")

    def test_desfazer_pagamento_pelo_formulario(self):
        self.box(lancamentos=[BAKERY])
        self.assertEqual(self.account('.entry.completed[data-id="l1"] .watched.on'), 1, "pago: verde, com o visto")
        colors = """(() => { const r = document.documentElement, before = r.dataset.theme, e = document.querySelector('.watched.on'), out = ['dark', 'light'].map((t) => { r.dataset.theme = t; return getComputedStyle(e).color; });
          r.dataset.theme = before; return out; })()"""
        self.assertEqual(self.js(colors), ["rgb(28, 28, 28)", "rgb(255, 255, 255)"], "o visto escuro sobre o verde-claro do tema escuro e branco no claro")
        self.click('.entry[data-id="l1"]')
        self.click('.page-sheet [data-a="lf-pago"][data-v=""]')
        self.save()
        self.assertFalse(self.entry("l1")["pago"], "voltou para a pagar")
        self.assertEqual(self.account('button.watched[data-a="lanc-pagar"][data-id="l1"]'), 1, "volta o círculo para dar baixa")
        self.assertIn("Atrasada", self.text('.entry[data-id="l1"]'), "era de ontem")


# ---------------------------------------------------------------------------------------------------------------
class TestInstallments(Box):
    def split_installments(self, value, times, account=None, card=False):
        self.new_one()
        if account:
            self.click(f'.page-sheet [data-a="lf-conta"][data-v="{account}"]')
        if card:
            self.click('.page-sheet [data-a="lf-cartao"][data-v="1"]')
        self.type_in('#lf-value', value)
        self.fill_in('#lf-desc', 'Geladeira')
        self.repeat("parcelado")
        self.type_in('.page-sheet [data-lf="vezes"]', times)
        self.redraw()
        self.save()

    def test_parcelado_mostra_o_valor_de_cada_parcela(self):
        self.box()
        self.new_one()
        self.type_in('#lf-value', '100000')
        self.repeat("parcelado")
        self.type_in('.page-sheet [data-lf="vezes"]', '3')
        self.redraw()
        self.assertEqual(self.text('.page-sheet label[for="lf-value"]'), "Valor total", "o valor digitado é o da compra")
        self.assertIn("3x de R$ 333,33", self.sheet_text())

    def test_parcelas_viram_lancamentos_nos_meses_seguintes(self):
        self.box()
        self.split_installments('100000', '3')
        ls = self.entry_list()
        self.assertEqual([(l["parcela"], l["data"], l["valor"]) for l in ls],
                         [("1/3", "2026-11-02", 333.33), ("2/3", "2026-12-02", 333.33), ("3/3", "2027-01-02", 333.34)],
                         "uma por mês; a última leva os centavos que sobram")
        self.assertEqual([l["pago"] for l in ls], [True, False, False], "só a de hoje nasce paga")
        self.assertEqual(len({l["grupo"] for l in ls}), 1, "as três são da mesma compra")
        self.assertEqual(self.notice(), "3 parcelas lançadas")
        self.month(1)
        self.assertIn("parcela 2/3", self.text('.cash-list .entry[data-a="lanc"]'), "dezembro mostra a parcela 2/3")

    def test_parcelas_fora_da_faixa_dao_erro(self):
        self.box()
        self.new_one()
        self.type_in('#lf-value', '100000')
        self.repeat("parcelado")
        for times in ("1", "601"):
            with self.subTest(vezes=times):
                self.type_in('.page-sheet [data-lf="vezes"]', times)
                self.redraw()
                self.save()
                self.assertEqual(self.texts('.page-sheet .msg-error'), ["De 2 a 600 vezes."])
        self.assertEqual(self.data()["lancamentos"], [], "nada foi lançado")

    def test_parcelas_no_cartao_entram_uma_em_cada_fatura(self):
        self.box()
        self.split_installments('90000', '3', account="k-ana", card=True)
        self.assertTrue(all(l["cartao"] and l["conta"] == "k-ana" for l in self.entry_list()), "todas no cartão da Ana")
        for month, due in (("novembro", "12/11"), ("dezembro", "12/12"), ("janeiro", "12/01")):
            with self.subTest(mes=month):
                fat = self.statements()
                self.assertEqual(len(fat), 1, "uma fatura no mês")
                self.assertIn(f"Ana · vence {due} · 1 compra", fat[0])
                self.assertIn("− R$ 300,00", fat[0])
            self.month(1)

    def test_apagar_esta_e_as_proximas_parcelas(self):
        ps = [wake_alarm(f"p{k}", "Geladeira", 300, d, k == 1, parcela=f"{k}/3", grupo="g-gel")
              for k, d in ((1, "2026-11-02"), (2, "2026-12-02"), (3, "2027-01-02"))]
        self.box(lancamentos=ps)
        self.month(1)
        self.click('.entry[data-id="p2"]')
        self.exclude()
        self.assertEqual(self.sheet(), "Apagar parcela")
        self.assertEqual(self.options(), ["Só esta parcela", "Esta e as próximas"])
        self.choose("Esta e as próximas")
        self.assertEqual([l["id"] for l in self.data()["lancamentos"]], ["p1"], "fica só a primeira")
        self.assertEqual(self.notice(), "Parcelas apagadas")

    def test_apagar_so_esta_parcela(self):
        ps = [wake_alarm(f"p{k}", "Geladeira", 300, d, k == 1, parcela=f"{k}/3", grupo="g-gel")
              for k, d in ((1, "2026-11-02"), (2, "2026-12-02"), (3, "2027-01-02"))]
        self.box(lancamentos=ps)
        self.month(1)
        self.click('.entry[data-id="p2"]')
        self.exclude()
        self.assertIn("Geladeira, parcela 2/3.", self.sheet_text())
        self.choose("Só esta parcela")
        self.assertEqual([l["id"] for l in self.data()["lancamentos"]], ["p1", "p3"], "a de janeiro continua")
        self.assertEqual(self.notice(), "Parcela apagada")
        self.assertEqual(self.ids(), [], "dezembro sem a parcela")


# ---------------------------------------------------------------------------------------------------------------
class TestCard(Box):
    def on_card(self, account):
        self.box()
        self.new_one()
        self.click(f'.page-sheet [data-a="lf-conta"][data-v="{account}"]')
        self.click('.page-sheet [data-a="lf-cartao"][data-v="1"]')

    def statement(self):
        """O texto de ajuda: em que fatura a compra entra."""
        return next((t for t in self.texts('.page-sheet .help-text') if t.startswith("Entra na fatura")), None)

    def test_compra_no_cartao_diz_em_que_fatura_entra(self):
        self.on_card("k-ana")
        self.assertEqual(self.statement(), "Entra na fatura que vence em 12/11/2026 (fecha dia 5, vence dia 12).")
        self.assertEqual(self.text('.page-sheet #lf-data-l'), "Data da compra", "no cartão, a data é a da compra")

    def test_compra_no_dia_do_fechamento_vai_para_a_fatura_seguinte(self):
        self.on_card("k-ana")
        self.date_text("2026-11-04")
        self.assertIn("vence em 12/11/2026", self.statement(), "na véspera do fechamento: esta fatura")
        self.date_text("2026-11-05")
        self.assertIn("vence em 12/12/2026", self.statement(), "no dia do fechamento: a seguinte")

    def test_cartao_que_vence_antes_de_fechar_vai_para_o_outro_mes(self):
        self.on_card("k-beto")  # fecha dia 25, vence dia 5: a fatura que fecha em novembro vence em dezembro
        self.date_text("2026-11-02")
        self.assertIn("vence em 05/12/2026", self.statement())
        self.date_text("2026-11-25")
        self.assertIn("vence em 05/01/2027", self.statement(), "no dia do fechamento: a de janeiro")

    def test_compra_no_cartao_fica_a_pagar_ate_a_fatura(self):
        self.on_card("k-ana")
        self.assertEqual(self.situation(), "A pagar", "a fatura de 12/11 ainda não venceu")
        self.type_in('#lf-value', '4000')
        self.save()
        l = self.data()["lancamentos"][0]
        self.assertEqual((l["conta"], l["cartao"], l["pago"]), ("k-ana", True, False))

    def test_compra_no_cartao_entra_no_caixa_no_mes_da_fatura(self):
        self.on_card("k-ana")
        self.date_text("2026-11-06")
        self.type_in('#lf-value', '4000')
        self.fill_in('#lf-desc', 'Livraria')
        self.save()
        self.assertEqual((self.ids(), self.statements()), ([], []), "em novembro não sai nada")
        self.month(1)
        fat = self.statements()
        self.assertEqual(len(fat), 1)
        self.assertIn("Fatura Banco Azul\nAna · vence 12/12 · 1 compra", fat[0])
        self.assertEqual(self.ids(), [], "a compra fica dentro da fatura")


# ---------------------------------------------------------------------------------------------------------------
class TestRecurrings(Box):
    """Repetir todo mês ou todo ano: o fixo, o mês antes de lançado (v:<fixo>:<AAAA-MM>), pagar, editar e apagar."""

    def open_recurring(self, ym="2026-11", id="r-luz"):
        self.click(f'.entry[data-id="v:{id}:{ym}"]')

    def test_todo_mes_cria_o_fixo_com_dia_e_inicio(self):
        self.box()
        self.new_one()
        self.date_text("2026-11-10")
        self.type_in('#lf-value', '15000')
        self.fill_in('#lf-desc', 'Luz')
        self.repeat("mensal")
        self.assertIn("Todo dia 10, a partir de novembro.", self.sheet_text())
        self.save()
        d = self.data()
        r = d["recorrencias"][0]
        self.assertEqual((r["descricao"], r["valor"], r["dia"], r["inicio"], r.get("fim"), r.get("freq")), ("Luz", 150, 10, "2026-11", None, None))
        self.assertEqual(d["lancamentos"], [], "a pagar: o mês fica como fixo, sem lançamento")
        self.assertEqual(self.notice(), "Fixo cadastrado: aparece todo mês")
        self.assertEqual(self.ids(), [f"v:{r['id']}:2026-11"], "e já aparece no caixa de novembro")

    def test_fixo_pago_no_cadastro_ja_lanca_o_mes(self):
        self.box()
        self.new_one()
        self.type_in('#lf-value', '120000')
        self.fill_in('#lf-desc', 'Aluguel')
        self.repeat("mensal")
        self.save()
        d = self.data()
        r, l = d["recorrencias"][0], d["lancamentos"][0]
        self.assertEqual((l["recorrencia"], l["competencia"], l["pago"], l["valor"]), (r["id"], "2026-11", True, 1200))
        self.assertEqual(self.ids(), [l["id"]], "o fixo de novembro não aparece duas vezes")

    def test_fixo_aparece_antes_de_lancado_neste_mes_e_nos_seguintes(self):
        self.box(recorrencias=[LIGHT])
        row = self.text('.entry[data-id="v:r-luz:2026-11"]')
        self.assertIn("Contas da casa · fixo", row)
        self.assertIn("A pagar", row)
        for ym in ("2026-11", "2026-12", "2027-01"):
            with self.subTest(ym=ym):
                self.assertEqual(self.ids(), [f"v:r-luz:{ym}"])
            self.month(1)
        self.assertEqual(self.data()["lancamentos"], [], "sem lançar nada")

    def test_todo_ano_aparece_so_no_mes_da_data(self):
        self.box()
        self.new_one()
        self.date_text("2026-12-15")
        self.type_in('#lf-value', '180000')
        self.fill_in('#lf-desc', 'IPVA')
        self.repeat("anual")
        self.assertIn("Todo ano em 15 de dezembro.", self.sheet_text())
        self.save()
        r = self.data()["recorrencias"][0]
        self.assertEqual((r["freq"], r["dia"], r["inicio"]), ("anual", 15, "2026-12"))
        self.assertEqual(self.notice(), "Fixo cadastrado: aparece todo ano")
        months = []
        for _ in range(14):  # de novembro de 2026 a dezembro de 2027
            months.append(self.ids())
            self.month(1)
        self.assertEqual([k for k, ids in enumerate(months) if ids], [1, 13], "só nos dezembros")
        self.assertEqual(months[13], [f"v:{r['id']}:2027-12"])

    def test_fixo_aberto_mostra_que_o_mes_nao_foi_confirmado(self):
        self.box(recorrencias=[LIGHT])
        self.open_recurring()
        self.assertEqual(self.sheet(), "Despesa")
        t = self.sheet_text()
        self.assertIn("Gasto fixo, todo dia 10. Valor de cada mês: R$ 150,00. Falta confirmar este mês.", t)
        self.assertEqual(self.text('.page-sheet label[for="lf-value"]'), "Valor deste mês")
        self.assertEqual(self.texts('.dialog-footer .btn'), ["", "Salvar só este mês", "Salvar todos os meses"], "1.135.0: a lixeira na frente, só o ícone")

    def test_pagar_fixo_com_outro_valor_nao_muda_o_padrao(self):
        self.box(recorrencias=[LIGHT])
        self.click('button.watched[data-id="v:r-luz:2026-11"]')
        self.assertEqual(self.sheet(), "Confirmar pagamento")
        self.assertIn("Os próximos meses continuam com R$ 150,00.", self.sheet_text())
        self.type_in('#pay-v', '18000')
        self.click('.dialog-footer [data-a="pg-ok"]')
        d = self.data()
        l = d["lancamentos"][0]
        self.assertEqual((l["valor"], l["pago"], l["recorrencia"], l["competencia"], l["data"]), (180, True, "r-luz", "2026-11", "2026-11-10"))
        self.assertEqual(d["recorrencias"][0]["valor"], 150, "o valor padrão continua")
        self.month(1)
        self.assertIn("− R$ 150,00", self.text('.entry[data-id="v:r-luz:2026-12"]'), "dezembro com o padrão")

    def test_salvar_so_este_mes_nao_muda_o_padrao(self):
        self.box(recorrencias=[LIGHT])
        self.open_recurring()
        self.type_in('#lf-value', '12000')
        self.save("este")
        d = self.data()
        l = d["lancamentos"][0]
        self.assertEqual((l["valor"], l["recorrencia"], l["competencia"], l["pago"]), (120, "r-luz", "2026-11", False))
        self.assertEqual(d["recorrencias"][0]["valor"], 150, "o padrão continua")
        self.assertEqual(self.ids(), [l["id"]], "o mês lançado fica no lugar do fixo")

    def test_salvar_todos_os_meses_muda_os_proximos(self):
        self.box(recorrencias=[LIGHT])
        self.open_recurring()
        self.type_in('#lf-value', '17000')
        self.save("todos")
        d = self.data()
        self.assertEqual(d["recorrencias"][0]["valor"], 170, "o valor padrão mudou")
        self.assertEqual(d["lancamentos"], [], "sem lançar nada")
        self.month(1)
        self.assertIn("− R$ 170,00", self.text('.entry[data-id="v:r-luz:2026-12"]'))

    def test_mudar_o_dia_em_todos_os_meses_muda_o_dia_do_fixo(self):
        self.box(recorrencias=[LIGHT])
        self.open_recurring()
        self.date_text("2026-11-20")
        self.save("todos")
        self.assertEqual(self.data()["recorrencias"][0]["dia"], 20)
        self.month(1)
        self.assertEqual(self.pg.locator('.cash-group.day .cash-group-t b').all_text_contents(), ["dom, 20 de dez"], "dezembro no dia 20")

    def test_dois_toques_seguidos_gravam_uma_vez(self):
        """A janela só fecha depois de o servidor responder: o segundo toque nesse meio tempo lançava, pagava e aplicava de novo."""
        twice = "((b) => (b.click(), b.click(), true))(document.querySelector(a))"
        self.box(recorrencias=[dict(LIGHT)])
        self.new_one()
        self.type_in("#lf-value", "5000")
        self.fill_in("#lf-desc", "Farmácia")
        self.js(twice, '.page-sheet [data-a="lf-salvar"]:not([data-mais])')
        self.wait()
        self.assertEqual([l["descricao"] for l in self.data()["lancamentos"]], ["Farmácia"])
        self.click('[data-id="v:r-luz:2026-11"][data-a="lanc-pagar"]')
        self.js(twice, '.dialog-footer [data-a="pg-ok"]')
        self.wait()
        self.assertEqual([l["descricao"] for l in self.data()["lancamentos"] if l.get("recorrencia")], ["Luz"])
        self.new_one()
        self.type_in("#lf-value", "700")
        self.fill_in("#lf-desc", "Pão")
        self.save()
        self.assertEqual(len(self.data()["lancamentos"]), 3, "e a janela seguinte grava como sempre")

    def test_o_x_de_um_fixo_mudado_pergunta_qual_salvar(self):
        """O Salvar da pergunta gravava em todos os meses, sem dizer."""
        self.box(recorrencias=[dict(LIGHT)])
        for button, value, posted in (("Salvar só este mês", 150, [999]), ("Salvar todos os meses", 777, [999])):
            self.open_recurring() if button.endswith("este mês") else self.js("(T.openEntry('v:r-luz:2026-12'), true)")
            self.type_in("#lf-value", "99900" if button.endswith("este mês") else "77700")
            self.click('.page-sheet .dialog-header [data-a="fechar"]')
            self.assertEqual(self.texts(".leave-box .btn"), ["Salvar só este mês", "Salvar todos os meses", "Descartar"])
            self.click(f'.leave-box .btn >> text="{button}"')
            d = self.data()
            self.assertEqual((d["recorrencias"][0]["valor"], [l["valor"] for l in d["lancamentos"]]), (value, posted))
            self.assertIsNone(self.sheet())

    def test_mudar_so_o_nome_de_um_fixo_pago_noutro_dia_mantem_o_dia_do_fixo(self):
        """O banco disse que foi pago no dia 14: salvar o nome em todos os meses levava o fixo, e os meses já lançados, para o dia 14."""
        paid = wake_alarm("m-nov", "Luz", 150, "2026-11-14", recorrencia="r-luz", competencia="2026-11", paid=True)
        after = wake_alarm("m-dez", "Luz", 150, "2026-12-10", recorrencia="r-luz", competencia="2026-12")
        self.box(recorrencias=[dict(LIGHT)], lancamentos=[paid, after])
        self.js("(T.openEntry('m-nov'), true)")
        self.type_in('#lf-desc', 'Luz de casa')
        self.save("todos")
        r = self.data()["recorrencias"][0]
        self.assertEqual((r["descricao"], r["dia"]), ("Luz de casa", 10))
        self.assertEqual((self.entry("m-nov")["data"], self.entry("m-dez")["data"]), ("2026-11-14", "2026-12-10"))

    # (era bug: o fixo do dia 31 virava do dia 30 ao salvar num mês de 30 dias)
    def test_mudar_so_o_valor_de_um_fixo_do_dia_31_num_mes_de_30_dias_mantem_o_dia(self):
        self.box(recorrencias=[recurring("r-alug", "Aluguel", 1500, 31, "2026-01", categoria="c-moradia")])
        self.open_recurring(id="r-alug")
        self.type_in('#lf-value', '160000')
        self.save("todos")
        r = self.data()["recorrencias"][0]
        self.assertEqual(r["valor"], 1600)
        self.assertEqual(r["dia"], 31, "só o valor mudou: o aluguel continua no dia 31 (31/12, 31/01...)")

    def test_apagar_fixo_oferece_tres_escolhas(self):
        self.box(recorrencias=[LIGHT], lancamentos=[wake_alarm("l-out", "Luz", 140, "2026-10-10", True, recorrencia="r-luz", competencia="2026-10")])
        self.open_recurring()
        self.exclude()
        self.assertEqual(self.sheet(), "Apagar fixo")
        self.assertEqual(self.options(), ["Só o de novembro", "Parar a partir de novembro", "Apagar o fixo e o que ele já lançou (1)"])
        self.assertEqual(len(self.data()["recorrencias"]), 1, "nada muda antes de escolher")

    def test_apagar_so_este_mes_pula_o_mes(self):
        self.box(recorrencias=[LIGHT])
        self.open_recurring()
        self.exclude()
        self.choose("Só o de novembro")
        self.assertEqual(self.ids(), [], "novembro sem a Luz")
        d = self.data()
        l = d["lancamentos"][0]
        self.assertEqual((l["recorrencia"], l["competencia"], l["pulado"]), ("r-luz", "2026-11", True))
        self.assertEqual(len(d["recorrencias"]), 1, "o fixo continua")
        self.assertEqual(self.notice(), "Apagado deste mês")
        self.month(1)
        self.assertEqual(self.ids(), ["v:r-luz:2026-12"], "dezembro continua com a Luz")

    def test_parar_a_partir_do_mes_mantem_o_que_ja_foi_pago(self):
        light_power = recurring("r-luz", "Luz", 150, 10, "2026-09", categoria="c-contas")
        paid_items = [wake_alarm("l-set", "Luz", 140, "2026-09-10", True, recorrencia="r-luz", competencia="2026-09"),
                 wake_alarm("l-out", "Luz", 160, "2026-10-10", True, recorrencia="r-luz", competencia="2026-10")]
        ten = wake_alarm("l-dez", "Luz", 155, "2026-12-10", False, recorrencia="r-luz", competencia="2026-12")
        self.box(recorrencias=[light_power], lancamentos=paid_items + [ten])
        self.month(1)
        self.click('.entry[data-id="l-dez"]')
        self.exclude()
        self.choose("Parar a partir de dezembro")
        d = self.data()
        self.assertEqual(d["recorrencias"][0]["fim"], "2026-11", "o último mês é novembro")
        self.assertEqual(sorted(l["id"] for l in d["lancamentos"]), ["l-out", "l-set"],
                         "setembro e outubro, pagos, continuam; o de dezembro, ainda a pagar, sai junto com o fixo")
        self.assertEqual(self.notice(), "Fixo encerrado: o que já foi lançado continua")
        self.assertEqual(self.ids(), [], "dezembro sem a Luz")
        self.month(-1)
        self.assertEqual(self.ids(), ["v:r-luz:2026-11"], "novembro ainda tem")

    def test_apagar_o_fixo_e_o_que_ele_lancou(self):
        self.box(recorrencias=[LIGHT], lancamentos=[
            wake_alarm("l-out", "Luz", 160, "2026-10-10", True, recorrencia="r-luz", competencia="2026-10"),
            wake_alarm("l-merc", "Mercado", 80, "2026-11-01", True)])
        self.open_recurring()
        self.exclude()
        self.choose("Apagar o fixo e o que ele já lançou (1)")
        d = self.data()
        self.assertEqual(d["recorrencias"], [])
        self.assertEqual([l["id"] for l in d["lancamentos"]], ["l-merc"], "o resto do caixa fica")
        self.assertEqual(self.notice(), "Fixo apagado")
        self.assertEqual(self.ids(), ["l-merc"])

    def test_apagar_fixo_anual_so_deste_ano(self):
        ipva = recurring("r-ipva", "IPVA", 1200, 15, "2025-11", freq="anual", categoria="c-impostos")
        self.box(recorrencias=[ipva])
        self.click('.entry[data-id="v:r-ipva:2026-11"]')
        self.exclude()
        self.assertEqual(self.sheet(), "Apagar fixo")
        self.assertIn("IPVA é um gasto fixo, todo ano.", self.sheet_text())
        self.assertEqual(self.options(), ["Só o de 2026", "Parar a partir de novembro de 2026", "Apagar o fixo"])
        self.choose("Só o de 2026")
        self.assertEqual(self.notice(), "Apagado deste ano")
        l = self.data()["lancamentos"][0]
        self.assertEqual((l["recorrencia"], l["competencia"], l["pulado"]), ("r-ipva", "2026-11", True))
        self.assertEqual(self.ids(), [], "novembro sem o IPVA")

    def test_parar_um_fixo_no_mes_em_que_comecou_apaga_o_fixo(self):
        new_item = recurring("r-acad", "Academia", 120, 10, "2026-11", categoria="c-saude")
        self.box(recorrencias=[new_item])
        self.click('.entry[data-id="v:r-acad:2026-11"]')
        self.exclude()
        self.choose("Parar a partir de novembro")
        self.assertEqual(self.data()["recorrencias"], [], "nada ficou antes de novembro: o fixo sai")
        self.assertEqual(self.ids(), [])

    def test_so_deste_mes_num_fixo_ja_lancado_marca_o_lancamento_como_pulado(self):
        nov = wake_alarm("l-nov", "Luz", 150, "2026-11-10", False, recorrencia="r-luz", competencia="2026-11", categoria="c-contas")
        self.box(recorrencias=[LIGHT], lancamentos=[nov])
        self.click('.entry[data-id="l-nov"]')
        self.exclude()
        self.choose("Só o de novembro")
        l = self.data()["lancamentos"]
        self.assertEqual([(x["id"], x.get("pulado")) for x in l], [("l-nov", True)], "o mesmo lançamento, pulado")
        self.assertEqual(self.ids(), [])

    def test_recebimento_fixo_apagado_solta_o_gasto_descontado_dele(self):
        self.box(recorrencias=[RECURRING_SALARY, PLAN_DATA])
        self.click('.entry[data-id="v:r-sal:2026-11"]')
        self.exclude()
        self.assertIn("um recebimento fixo, todo mês", self.sheet_text())
        self.choose("Apagar o fixo")
        d = self.data()
        self.assertEqual([r["id"] for r in d["recorrencias"]], ["r-plano"])
        self.assertNotIn("vinculo", d["recorrencias"][0], "o plano de saúde fica por conta própria")

    def test_fixo_parado_sai_da_lista_de_fixos(self):
        self.box(recorrencias=[LIGHT, recurring("r-net", "Internet", 99.9, 20, "2026-01", categoria="c-contas")])
        self.go_to_more("caixa")
        self.assertEqual(self.account('#fixos .bank-row'), 2)
        self.click('#fixos .bank-row[data-id="r-luz"]')  # abre o do próximo mês (dezembro)
        self.exclude()
        self.choose("Parar a partir de dezembro")
        recurrings = self.texts('#fixos .bank-row')
        self.assertEqual(len(recurrings), 1, "a Luz parada sai da lista")
        self.assertIn("Internet", recurrings[0])


# ---------------------------------------------------------------------------------------------------------------
SALARY = rec("l-sal", "Salário", 5000, "2026-11-02", True, conta="k-verde", categoria="c-salario", descontos=[INSS])


class TestUndo(Box):
    """Depois de apagar, o aviso tem o Desfazer (como nos outros apps da família): volta tudo como era."""

    def test_lancamento_volta_no_mesmo_lugar(self):
        grocery = wake_alarm("l2", "Mercado", 80, "2026-11-03", True)
        self.box(lancamentos=[BAKERY, grocery])
        before = self.data()["lancamentos"]
        self.click('.entry[data-id="l1"]')
        self.exclude()
        self.click('.dialog-footer [data-a="confirmar"]')
        self.assertEqual([l["id"] for l in self.data()["lancamentos"]], ["l2"])
        self.undo()
        self.assertEqual(self.data()["lancamentos"], before, "o mesmo lançamento, na mesma posição")
        self.assertEqual(self.notice(), "Desfeito")
        self.assertEqual(self.js("document.querySelector('#toast .toast-a')"), None, "o Desfeito não tem outro Desfazer")
        self.assertIn("l1", self.ids())

    def open_recurring(self, ym="2026-11", id="r-luz"):
        self.click(f'.entry[data-id="v:{id}:{ym}"]')

    def test_fixo_so_deste_mes_e_parar(self):
        self.box(recorrencias=[LIGHT])
        self.open_recurring()
        self.exclude()
        self.choose("Só o de novembro")
        self.assertEqual(len(self.data()["lancamentos"]), 1, "a linha que pula o mês")
        self.undo()
        self.assertEqual(self.data()["lancamentos"], [], "a linha que pulava o mês sai")
        self.assertEqual(self.ids(), ["v:r-luz:2026-11"])
        self.open_recurring()
        self.exclude()
        self.choose("Parar a partir de novembro")
        self.undo()
        self.assertEqual(self.data()["recorrencias"][0].get("fim"), LIGHT.get("fim"), "o fixo volta a valer")

    def test_o_que_mudou_depois_fica(self):
        grocery = wake_alarm("l2", "Mercado", 80, "2026-11-03", True)
        self.box(lancamentos=[BAKERY, grocery])
        self.click('.entry[data-id="l1"]')
        self.exclude()
        self.click('.dialog-footer [data-a="confirmar"]')
        # outro aparelho muda o Mercado antes do Desfazer
        self.js("(T.persist(d => { d.lancamentos.find(l => l.id === 'l2').valor = 99; }), true)")
        self.wait()
        self.undo()
        d = {l["id"]: l["valor"] for l in self.data()["lancamentos"]}
        self.assertEqual(d, {"l1": 12.5, "l2": 99}, "a Padaria volta e o Mercado fica com o valor novo")

    def test_aviso_comum_sem_desfazer_e_some(self):
        self.box(lancamentos=[BAKERY])
        self.js("(T.toast('Salvo'), true)")
        self.assertEqual(self.notice(), "Salvo")
        self.assertEqual(self.js("document.getElementById('toast').classList.contains('with-action')"), False)


class TestSalary(Box):
    """Salário pelo bruto, impostos na fonte e a despesa descontada do salário (vínculo)."""

    def salary_with_inss(self):
        self.box()
        self.new_one("receita")
        self.type_in('#lf-value', '500000')
        self.open_discounts()
        self.click('.page-sheet [data-a="lf-desc-add"][data-v="0"]')  # INSS
        self.type_in('.page-sheet [data-lfd="valor"][data-i="0"]', '11')

    def test_descontos_na_fonte_mostram_bruto_e_liquido(self):
        self.salary_with_inss()
        self.assertEqual(self.text('.page-sheet label[for="lf-value"]'), "Valor bruto")
        self.assertEqual(self.pg.input_value('.page-sheet [data-lfd="descricao"][data-i="0"]'), "INSS")
        self.assertEqual(self.text('#lfd-v-0'), "− R$ 550,00", "11% de 5.000")
        self.assertEqual(self.text('#lf-desc-result').split("\n"),
                         ["Bruto", "R$ 5.000,00", "Descontos", "− R$ 550,00", "Líquido", "R$ 4.450,00", "cai na conta"])

    def test_1_158_1_descontos_embaixo_da_categoria_e_fecham(self):
        self.box()
        self.new_one("receita")
        # Sem o Salário, sem o campo
        self.assertEqual(self.account('.page-sheet .desc-sec'), 0, "sem categoria")
        self.click('.page-sheet [data-a="lf-set"][data-k="categoria"][data-v="c-freelance"]')
        self.assertEqual(self.account('.page-sheet .desc-sec'), 0, "noutra categoria")
        self.click('.page-sheet [data-a="lf-set"][data-k="categoria"][data-v="c-salario"]')
        self.assertEqual(self.account('.page-sheet .desc-sec'), 1, "no Salário")
        order = self.js("[...document.querySelectorAll('.dialog-body > *')].map(e => e.querySelector('#lf-value, #lf-desc')?.id || (e.querySelector('[data-k=\"categoria\"]') ? 'cat' : '') || (e.matches('.desc-sec') ? 'desc' : '')).filter(Boolean)")
        # Logo depois da Categoria
        self.assertLess(order.index("lf-desc"), order.index("cat"), order)
        self.assertEqual(order.index("desc") - order.index("cat"), 1, order)
        self.assertEqual(self.account('.page-sheet .desc-sec.shut'), 1, "vazio, começa fechado")
        self.assertEqual(self.account('.page-sheet [data-a="lf-desc-add"]:visible'), 0)
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#lf-desc-val')).display"), "inline", "fechado, diz o que tem")
        self.assertEqual(self.text('#lf-desc-val'), "· Nenhum")
        self.assertEqual(self.js("document.querySelector('.page-sheet .desc-sec > .lbl').getAttribute('aria-expanded')"), "false")
        self.assertEqual(self.account('.page-sheet .desc-sec > .lbl svg'), 1, "com o ícone, como os outros campos")
        self.type_in('#lf-value', '500000')
        self.open_discounts()
        self.assertEqual(self.account('.page-sheet .desc-sec.shut'), 0)
        self.click('.page-sheet [data-a="lf-desc-add"][data-v="0"]')  # INSS
        self.type_in('.page-sheet [data-lfd="valor"][data-i="0"]', '11')
        self.click('.page-sheet .desc-sec > .lbl')  # fecha
        self.assertEqual(self.account('.page-sheet .desc-sec.shut'), 1)
        self.assertEqual(self.text('#lf-desc-val'), "· INSS · − R$ 550,00", "fechado, quais e quanto")
        self.click('.page-sheet .desc-sec > .lbl')  # e abre de novo
        self.assertEqual(self.account('.page-sheet .desc-sec.shut'), 0)

    def test_tirar_um_imposto_e_mudar_o_nome(self):
        self.salary_with_inss()
        self.click('.page-sheet [data-a="lf-desc-add"][data-v="1"]')
        self.assertEqual(self.account('.page-sheet [data-a="lf-desc-rm"]'), 2)
        self.fill_in('.page-sheet [data-lfd="descricao"][data-i="1"]', "IR na fonte")
        self.click('.page-sheet [data-a="lf-desc-rm"][data-v="0"]')  # tira o INSS
        self.assertEqual(self.account('.page-sheet [data-a="lf-desc-rm"]'), 1)
        self.assertEqual(self.pg.input_value('.page-sheet [data-lfd="descricao"][data-i="0"]'), "IR na fonte", "fica o outro, com o nome escrito")
        self.type_in('.page-sheet [data-lfd="valor"][data-i="0"]', '150')
        self.assertEqual(self.text('#lf-desc-result').split("\n")[3], "− R$ 5.000,00", "a porcentagem para em 100%")
        self.type_in('.page-sheet [data-lfd="valor"][data-i="0"]', '15')
        self.assertEqual(self.text('#lf-desc-result').split("\n")[3], "− R$ 750,00", "15% de 5.000")
        self.save()
        self.assertEqual([x["descricao"] for x in self.data()["lancamentos"][0]["descontos"]], ["IR na fonte"])

    def test_imposto_fica_salvo_como_porcentagem_do_bruto(self):
        self.salary_with_inss()
        self.save()
        l = self.data()["lancamentos"][0]
        self.assertEqual(l["valor"], 5000, "o recebimento é o bruto")
        self.assertEqual([{k: x[k] for k in ("descricao", "modo", "valor", "categoria")} for x in l["descontos"]],
                         [{"descricao": "INSS", "modo": "pct", "valor": 11, "categoria": "c-impostos"}])

    def test_salario_na_lista_mostra_bruto_descontos_e_liquido(self):
        self.box(lancamentos=[SALARY])
        self.assertEqual(self.ids(), ["l-sal"], "o imposto não aparece solto")
        self.assertIn("+ R$ 5.000,00", self.text('.entry[data-id="l-sal"]'), "o salário pelo bruto")
        self.assertEqual(self.text('.desc-tog').split("\n"), ["1 desconto · líquido R$ 4.450,00", "− R$ 550,00"])
        self.click('.desc-tog')
        self.assertIn("INSS\nImpostos e taxas · 11% do bruto · já pago, na fonte\n− R$ 550,00", self.text('.desc-items .entry'))

    def test_imposto_sai_do_caixa_no_mesmo_dia(self):
        self.box(lancamentos=[SALARY])
        self.assertEqual(self.summary()[0], ["R$ 5.000", "R$ 550", "R$ 4.450"], "entrou o bruto, saiu o imposto")
        self.assertIn("R$ 4.450,00", self.text('.cash-balance'), "no saldo de hoje, o líquido")
        self.assertEqual(spaces(self.pg.locator('.cash-group.day .cash-group-v').all_text_contents()), ["+ R$ 4.450"], "no mesmo dia do salário")

    def test_despesa_descontada_do_salario_tem_baixa_com_ele(self):
        self.box(recorrencias=[RECURRING_SALARY])
        self.new_one()
        self.assertEqual(self.pg.locator('#lf-linked option').all_text_contents(),
                         ["Nenhum recebimento", "Salário (dia 5)"])
        self.pg.select_option('#lf-linked', 'r-sal')
        self.wait()
        self.assertEqual(self.text('.page-sheet .linked-st'), "Baixa com Salário")
        self.assertEqual(self.account('.page-sheet [data-a="lf-pago"]'), 0, "sem Pago e A pagar: segue o salário")
        self.assertEqual(self.account('.page-sheet [data-a="lf-conta"]'), 0, "sem conta: sai da conta do salário")
        self.type_in('#lf-value', '40000')
        self.fill_in('#lf-desc', 'Plano de saúde')
        self.save()
        l = self.data()["lancamentos"][0]
        self.assertEqual((l["vinculo"], l["conta"], l["pago"], l["cartao"]), ("r-sal", "k-verde", False, False), "o salário de novembro ainda não entrou")

    def test_receber_o_salario_da_baixa_na_despesa_ligada(self):
        self.box(recorrencias=[RECURRING_SALARY, PLAN_DATA])
        self.click('button.watched[data-id="v:r-sal:2026-11"]')
        self.assertEqual(self.sheet(), "Confirmar recebimento")
        self.assertEqual((self.text('label[for="pay-v"]'), self.text('#pay-less')), ("Quanto entrou, antes dos descontos", "Os descontos, R$ 400,00, saem deste valor."),
                         "quem punha o líquido descontava o plano duas vezes")
        self.click('.dialog-footer [data-a="pg-ok"]')
        plan_data = [l for l in self.data()["lancamentos"] if l.get("recorrencia") == "r-plano"]
        self.assertEqual([(l["pago"], l["data"], l["conta"], l["competencia"]) for l in plan_data], [(True, "2026-11-05", "k-verde", "2026-11")],
                         "pago no dia e na conta do salário")
        self.assertEqual(self.notice(), "Recebimento confirmado")

    def test_despesa_ligada_fica_dentro_do_salario(self):
        self.box(recorrencias=[RECURRING_SALARY, PLAN_DATA], lancamentos=[
            rec("l-sal", "Salário", 5000, "2026-11-02", True, conta="k-verde", categoria="c-salario", recorrencia="r-sal", competencia="2026-11"),
            wake_alarm("l-plano", "Plano de saúde", 400, "2026-11-02", True, conta="k-verde", categoria="c-saude", recorrencia="r-plano", competencia="2026-11", vinculo="r-sal")])
        self.assertEqual(self.ids(), ["l-sal"], "o plano não aparece solto")
        self.assertEqual(self.text('.desc-tog').split("\n"), ["1 desconto · líquido R$ 4.600,00", "− R$ 400,00"])
        self.click('.desc-tog')
        self.assertIn("Plano de saúde\nSaúde · fixo · já pago, descontado", self.text('.desc-items .entry'))
        self.assertIn("R$ 4.600,00", self.text('.cash-balance'))

    def test_receber_salario_com_descontos_abre_o_formulario(self):
        self.box(recorrencias=[dict(RECURRING_SALARY, descontos=[INSS])])
        self.click('button.watched[data-id="v:r-sal:2026-11"]')
        self.assertEqual(self.sheet(), "Confirmar recebimento")
        self.assertEqual(self.situation(), "Recebido")
        self.assertIn("Líquido\nR$ 4.450,00", self.text('#lf-desc-result'), "o líquido para conferir com o que caiu na conta")
        self.save("este")
        l = self.data()["lancamentos"][0]
        self.assertEqual((l["pago"], l["valor"], l["competencia"], [x["descricao"] for x in l["descontos"]]), (True, 5000, "2026-11", ["INSS"]))


# ---------------------------------------------------------------------------------------------------------------
NET = wake_alarm("l-net", "Internet", 99.9, "2026-11-20", False, conta="k-verde", categoria="c-contas")


class TestPay(Box):
    """O círculo do lado do valor: Paguei, Recebi, Apliquei."""

    def test_circulo_abre_confirmar_pagamento(self):
        self.box(lancamentos=[NET])
        self.assertIn("A pagar", self.text('.entry[data-id="l-net"]'))
        self.click('button.watched[data-id="l-net"]')
        self.assertEqual(self.sheet(), "Confirmar pagamento")
        self.assertIn("Internet · 20/11/2026", self.sheet_text())
        self.assertEqual(self.pg.input_value('#pay-v'), "99,90", "com o valor lançado")
        self.assertEqual(self.texts('.dialog-footer .btn'), ["Paguei"], "1.130.2: sem o Cancelar no pé")

    def test_paguei_com_outro_valor_fica_pago_e_verde(self):
        self.box(lancamentos=[NET])
        self.click('button.watched[data-id="l-net"]')
        self.type_in('#pay-v', '10500')
        self.click('.dialog-footer [data-a="pg-ok"]')
        l = self.entry("l-net")
        self.assertEqual((l["pago"], l["valor"], l["data"]), (True, 105, "2026-11-20"), "pago com o valor certo, na mesma data")
        self.assertIsNone(self.sheet())
        self.assertEqual(self.notice(), "Pagamento confirmado")
        self.assertEqual(self.account('.entry.completed[data-id="l-net"] .watched.on'), 1, "verde, com o visto")
        self.assertNotIn("A pagar", self.text('.entry[data-id="l-net"]'))

    def test_pagar_sem_valor_avisa(self):
        self.box(lancamentos=[NET])
        self.click('button.watched[data-id="l-net"]')
        self.type_in('#pay-v', '')
        self.click('.dialog-footer [data-a="pg-ok"]')
        self.assertEqual(self.notice(), "Coloque o valor.")
        self.assertEqual(self.sheet(), "Confirmar pagamento", "a janela continua aberta")
        self.assertFalse(self.entry("l-net")["pago"])

    def test_recebimento_pendente_pede_recebi(self):
        self.box(lancamentos=[rec("l-fr", "Freela", 400, "2026-11-28", False, categoria="c-freelance")])
        self.assertIn("A receber", self.text('.entry[data-id="l-fr"]'))
        btn = self.pg.locator('button.watched[data-id="l-fr"]')
        self.assertEqual(btn.get_attribute("aria-label"), "Recebi: Freela")
        self.click('button.watched[data-id="l-fr"]')
        self.assertEqual(self.sheet(), "Confirmar recebimento")
        self.assertEqual((self.text('label[for="pay-v"]'), self.account('#pay-less')), ("Quanto entrou", 0))
        self.assertEqual(self.texts('.dialog-footer .btn'), ["Recebi"])
        self.click('.dialog-footer [data-a="pg-ok"]')
        self.assertTrue(self.entry("l-fr")["pago"])
        self.assertEqual(self.notice(), "Recebimento confirmado")

    def test_aporte_aplicado_soma_no_investimento(self):
        inv = {"id": "i-cdb", "nome": "CDB Azul", "banco": "b-azul", "valor": 10000, "indexador": "parado", "tipo": "cdb", "data_valor": "2026-11-02"}
        ap = recurring("r-ap", "Aporte", 800, 6, "2026-01", aporte=True, categoria="c-investimentos")
        self.box(recorrencias=[ap], investimentos=[inv])
        self.assertIn("A aplicar", self.text('.entry[data-id="v:r-ap:2026-11"]'))
        self.click('button.watched[data-id="v:r-ap:2026-11"]')
        self.assertEqual(self.sheet(), "Confirmar aporte")
        self.assertEqual(self.marked_items('[data-a="pg-inv"]'), ["CDB Azul"], "o único investimento já vem escolhido")
        self.assertIn("CDB Azul: R$ 10.000,00 → R$ 10.800,00.", self.sheet_text())
        self.click('.dialog-footer [data-a="pg-ok"]')
        d = self.data()
        self.assertEqual(d["investimentos"][0]["valor"], 10800, "o aporte soma ao investimento")
        l = d["lancamentos"][0]
        self.assertEqual((l["pago"], l["valor"], l["investimento"], l["competencia"]), (True, 800, "i-cdb", "2026-11"))
        self.assertEqual(self.notice(), "Aplicado em CDB Azul")


# ---------------------------------------------------------------------------------------------------------------
class TestBalanceAdjust(Box):
    """Ajustar saldo: a diferença para o saldo do banco vira um lançamento de ajuste."""

    def with_thousand(self):
        self.box(lancamentos=[rec("l-sal", "Salário", 1000, "2026-11-01", True, categoria="c-salario")])
        self.click('[data-a="cx-ajuste"]')

    def settings(self):
        return [l for l in self.data()["lancamentos"] if l.get("ajuste")]

    def test_ajuste_para_mais_lanca_entrada_de_ajuste(self):
        self.with_thousand()
        self.assertEqual(self.sheet(), "Ajustar saldo")
        self.assertEqual(self.pg.input_value('#adjust-v'), "1.000,00", "começa com o saldo de hoje")
        self.type_in('#adjust-v', '125000')
        self.click('.dialog-footer [data-a="aj-ok"]')
        aj = self.settings()
        self.assertEqual([(l["tipo"], l["valor"], l["pago"], l["data"], l["descricao"]) for l in aj], [("receita", 250, True, "2026-11-02", "Ajuste de saldo")])
        self.assertIsNone(self.sheet())
        self.assertEqual(self.notice(), "Saldo ajustado")
        self.assertIn("R$ 1.250,00", self.text('.cash-balance'))

    def test_ajuste_para_menos_lanca_saida_de_ajuste(self):
        self.with_thousand()
        self.type_in('#adjust-v', '80000')
        self.click('.dialog-footer [data-a="aj-ok"]')
        self.assertEqual([(l["tipo"], l["valor"]) for l in self.settings()], [("despesa", 200)])
        self.assertIn("R$ 800,00", self.text('.cash-balance'))

    def test_ajuste_igual_ao_saldo_nao_lanca_nada(self):
        self.with_thousand()
        self.click('.dialog-footer [data-a="aj-ok"]')
        self.assertEqual(self.notice(), "O saldo já está certo.")
        self.assertEqual(self.settings(), [])
        self.assertIsNone(self.sheet())

    def test_ajuste_fica_fora_das_entradas_saidas_e_categorias(self):
        self.with_thousand()
        self.type_in('#adjust-v', '125000')
        self.click('.dialog-footer [data-a="aj-ok"]')
        self.assertEqual(self.summary()[0], ["R$ 1.000", "R$ 0", "R$ 1.000"], "Entrou continua R$ 1.000")
        aj = self.settings()[0]
        self.assertIn("Ajuste de saldo", self.text(f'.entry[data-id="{aj["id"]}"]'))
        self.assertEqual(self.account(f'.entry[data-id="{aj["id"]}"] .watched'), 0, "sem círculo nem visto")
        self.click('[data-a="cx-modo"][data-v="categorias"]')
        self.assertEqual(self.texts('#cx-por-recebimento .composition .nm b'), ["Salário"], "o ajuste não entra nas categorias")

    # (era bug: o saldo negativo aparecia sem o sinal)
    def test_ajuste_com_saldo_negativo_mostra_o_sinal(self):
        self.box(lancamentos=[wake_alarm("l-al", "Aluguel", 500, "2026-11-01", True)])
        self.click('[data-a="cx-ajuste"]')
        self.assertIn(self.pg.input_value('#adjust-v'), ("-500,00", "−500,00"), "o saldo de hoje é −R$ 500,00, não R$ 500,00")
        self.assertEqual(self.text('[data-a="aj-sinal"].on'), "Negativo")

    def test_ajuste_negativo_pelo_botao_e_pelo_sinal(self):
        self.box(lancamentos=[wake_alarm("l-al", "Aluguel", 500, "2026-11-01", True)])
        self.click('[data-a="cx-ajuste"]')
        self.type_in('#adjust-v', '30000')
        self.assertEqual(self.pg.input_value('#adjust-v'), "-300,00", "o sinal continua ao redigitar")
        self.click('[data-a="aj-ok"]')
        aj = self.settings()[0]
        self.assertEqual((aj["tipo"], aj["valor"]), ("receita", 200), "de −500 para −300: entra 200")

    def test_ajuste_positivo_quando_estava_negativo(self):
        self.box(lancamentos=[wake_alarm("l-al", "Aluguel", 500, "2026-11-01", True)])
        self.click('[data-a="cx-ajuste"]')
        self.click('[data-a="aj-sinal"][data-v="+"]')
        self.type_in('#adjust-v', '10000')
        self.click('[data-a="aj-ok"]')
        aj = self.settings()[0]
        self.assertEqual((aj["tipo"], aj["valor"]), ("receita", 600), "de −500 para +100: entra 600")


# ---------------------------------------------------------------------------------------------------------------
FARM = wake_alarm("l-farm", "Farmácia", 90, "2026-10-20", False, conta="k-ana", cartao=True, categoria="c-saude")
GAS_STATION = wake_alarm("l-posto", "Posto", 210, "2026-10-28", False, conta="k-ana", cartao=True, categoria="c-transporte")
BOOK = wake_alarm("l-livro", "Livraria", 60, "2026-10-10", False, conta="k-beto", cartao=True, categoria="c-educacao")


class TestStatements(Box):
    def test_compras_no_cartao_viram_uma_fatura_por_cartao_e_vencimento(self):
        self.box(lancamentos=[FARM, GAS_STATION, BOOK])
        fat = self.statements()
        self.assertEqual(len(fat), 2, "uma fatura por cartão")
        self.assertIn("Fatura Banco Azul\nBeto · vence 05/11 · 1 compra", fat[0])
        self.assertIn("− R$ 60,00", fat[0])
        self.assertIn("Fatura Banco Azul\nAna · vence 12/11 · 2 compras", fat[1])
        self.assertIn("− R$ 300,00", fat[1])
        self.assertIn("Aberta", fat[1])
        self.assertEqual(self.ids(), [], "as compras ficam dentro das faturas")
        self.assertEqual(self.pg.locator('.cash-group.day .cash-group-t b').all_text_contents(), ["qui, 5 de nov", "qui, 12 de nov"], "no dia do vencimento")

    def test_abrir_fatura_mostra_as_compras(self):
        self.box(lancamentos=[FARM, GAS_STATION])
        self.click('.entry.invoice')
        items = self.texts('.invoice-items .entry')
        self.assertEqual(len(items), 2)
        self.assertIn("Farmácia\nSaúde · 20/10", items[0], "com a data da compra")
        self.assertIn("Posto\nTransporte · 28/10", items[1])
        self.assertEqual(self.pg.get_attribute('.entry.invoice', 'aria-expanded'), "true", "a seta para baixo e o aria dizem que está aberta")
        self.click('.entry.invoice')
        self.assertEqual(self.account('.invoice-items'), 0, "tocar de novo fecha")
        self.assertEqual(self.pg.get_attribute('.entry.invoice', 'aria-expanded'), "false")

    def test_pagar_fatura_confirma_o_total(self):
        self.box(lancamentos=[FARM, GAS_STATION])
        self.click('button.watched[data-a="fatura-pagar"]')
        self.assertEqual(self.sheet(), "Pagar fatura")
        self.assertIn("Banco Azul · Ana · vence em 12/11/2026\nR$ 300,00 em 2 compras", self.sheet_text())
        self.assertEqual((self.pg.input_value("#pf-v"), self.text("#pf-difference")), ("300,00", ""), "o Total no banco já vem com o do app")
        self.assertEqual(self.texts('.dialog-footer .btn'), ["Paguei a fatura"])
        self.assertFalse(any(l["pago"] for l in self.data()["lancamentos"]), "nada pago antes de confirmar")

    def test_pagar_fatura_marca_todas_as_compras(self):
        self.box(lancamentos=[FARM, GAS_STATION, BOOK])
        self.click('button.watched[data-a="fatura-pagar"][data-v="k-ana|2026-11-12"]')
        self.click('.dialog-footer [data-a="pf-ok"]')
        paid_items = {l["id"]: l["pago"] for l in self.data()["lancamentos"]}
        self.assertEqual(paid_items, {"l-farm": True, "l-posto": True, "l-livro": False}, "só as compras daquela fatura")
        self.assertEqual(self.notice(), "Fatura paga")
        self.assertEqual(self.account('.entry.invoice.completed .watched.on'), 1, "a fatura fica verde, com o visto")

    def test_fixo_no_cartao_e_pago_com_a_fatura(self):
        stream = recurring("r-stream", "Streaming", 55.9, 15, "2026-01", conta="k-ana", cartao=True, categoria="c-assinaturas")
        self.box(recorrencias=[stream], lancamentos=[FARM])
        self.assertIn("vence 12/11 · 2 compras", self.statements()[0], "a assinatura de outubro entra na fatura de novembro")
        self.assertIn("− R$ 145,90", self.statements()[0])
        self.click('button.watched[data-a="fatura-pagar"]')
        self.click('.dialog-footer [data-a="pf-ok"]')
        d = self.data()
        st = [l for l in d["lancamentos"] if l.get("recorrencia") == "r-stream"]
        self.assertEqual([(l["competencia"], l["data"], l["pago"], l["cartao"], l["valor"]) for l in st], [("2026-10", "2026-10-15", True, True, 55.9)])
        self.assertTrue(self.entry("l-farm")["pago"])
        self.assertEqual(d["recorrencias"][0]["valor"], 55.9, "o fixo continua igual")

    # ---- A fatura conferida com o total do banco
    def bank_total(self, v):
        self.pg.fill("#pf-v", v)
        self.pg.dispatch_event("#pf-v", "input")
        self.wait()

    def test_faltam_na_fatura(self):
        self.box(lancamentos=[FARM, GAS_STATION])
        self.click('button.watched[data-a="fatura-pagar"]')
        self.bank_total("33490")
        self.assertEqual(self.pg.input_value("#pf-v"), "334,90")
        self.assertEqual(self.text("#pf-difference .help-text"), "Faltam R$ 34,90 aqui. Ao pagar, essa diferença entra na fatura.")
        self.assertEqual(self.account(".pf-shopping"), 0)
        self.click('[data-a="pf-compras"]')
        self.assertEqual(self.pg.input_value("#pf-v"), "334,90", "o que foi digitado continua")
        self.assertEqual(self.texts(".pf-shopping .entry-t b"), ["Farmácia", "Posto"], "pela data da compra")
        self.assertEqual(self.account(".pf-shopping .tag"), 0, "faltando, nenhuma é suspeita")
        self.assertEqual(self.text('[data-a="pf-compras"]'), "Esconder as compras")
        self.click('.dialog-footer [data-a="pf-ok"]')
        d = self.data()
        diff = next(l for l in d["lancamentos"] if l.get("dif_fatura"))
        self.assertEqual({k: diff[k] for k in ("tipo", "descricao", "valor", "categoria", "conta", "cartao", "data", "pago", "fatura")},
                         {"tipo": "despesa", "descricao": "Diferença da fatura", "valor": 34.9, "categoria": "c-outros-gastos", "conta": "k-ana",
                          "cartao": True, "data": "2026-11-02", "pago": True, "fatura": "2026-11-12"})
        self.assertTrue(all(l["pago"] for l in d["lancamentos"]))
        self.assertIn("− R$ 334,90", self.statements()[0], "a fatura fica com o total do banco")
        # o Desfazer do aviso leva os dois
        self.click("#toast button")
        d = self.data()
        self.assertEqual({l["id"]: l["pago"] for l in d["lancamentos"]}, {"l-farm": False, "l-posto": False})

    def test_sobram_na_fatura_e_mostra_a_que_pode_ser(self):
        twofold = wake_alarm("l-dobro", "Farmacia Sol", 90, "2026-10-21", False, conta="k-ana", cartao=True, categoria="c-saude")
        bread = wake_alarm("l-pao", "Padaria", 12, "2026-10-19", False, conta="k-ana", cartao=True, categoria="c-mercado")
        self.box(lancamentos=[bread, FARM, twofold, GAS_STATION])
        self.click('button.watched[data-a="fatura-pagar"]')
        self.bank_total("31200")
        self.assertEqual(self.text("#pf-difference .help-text"), "Sobram R$ 90,00 aqui. Ao pagar, essa diferença entra na fatura.")
        self.click('[data-a="pf-compras"]')
        self.assertEqual(self.texts(".pf-shopping .entry-t b"), ["Farmácia", "Farmacia Sol", "Padaria", "Posto"], "na frente, as que valem o que sobra")
        self.assertEqual(self.texts(".pf-shopping .tag"), ["Pode ser esta", "Pode ser esta"])
        self.bank_total("40000")
        self.assertEqual(self.text("#pf-difference .help-text"), "Sobram R$ 2,00 aqui. Ao pagar, essa diferença entra na fatura.")
        self.assertEqual(self.texts(".pf-shopping .entry-t b")[0], "Farmacia Sol", "a repetida, mesmo com outro valor sobrando")
        self.bank_total("40100")
        self.assertIn("Sobra R$ 1,00 aqui.", self.text("#pf-difference .help-text"))
        self.click('.dialog-footer [data-a="pf-ok"]')
        diff = next(l for l in self.data()["lancamentos"] if l.get("dif_fatura"))
        self.assertEqual((diff["tipo"], diff["valor"], diff["categoria"], diff["cartao"]), ("receita", 1, "c-outros-receb", True), "um estorno: desconta da fatura")
        self.assertIn("− R$ 401,00", self.statements()[0])

    def test_a_compra_abre_por_cima_e_volta_para_a_fatura(self):
        self.box(lancamentos=[FARM, GAS_STATION])
        self.click('button.watched[data-a="fatura-pagar"]')
        self.bank_total("21000")
        self.click('[data-a="pf-compras"]')
        self.click('.pf-shopping .entry[data-id="l-farm"]')
        self.assertEqual(self.sheet(), "Despesa")
        self.click('.dialog-header [data-a="fechar"]')
        self.assertEqual((self.sheet(), self.pg.input_value("#pf-v")), ("Pagar fatura", "210,00"), "o total digitado continua")
        self.assertEqual(self.account(".pf-shopping .entry"), 2, "e a lista aberta")

    def test_total_vazio_e_a_paga_em_outro_aparelho(self):
        self.box(lancamentos=[FARM])
        self.click('button.watched[data-a="fatura-pagar"]')
        self.bank_total("")
        self.assertEqual(self.text("#pf-difference"), "", "sem número, nada a dizer")
        self.click('.dialog-footer [data-a="pf-ok"]')
        self.assertEqual(self.notice(), "Coloque o total que está no banco.")
        self.assertFalse(self.entry("l-farm")["pago"])
        self.assertEqual(self.js("(() => { try { T.mutPayStatement(T.S.d, 'k-ana|2027-05-12', 10); return ''; } catch (e) { return e.message; } })()"),
                         "Essa fatura não está mais em aberto.")

    def test_a_diferenca_sem_as_categorias_e_o_dia_dela(self):
        """Sem a Outros (apagada), a diferença fica sem categoria. O dia é o último, até hoje, que cai na fatura."""
        self.box(lancamentos=[FARM])
        r = self.js("""(() => { const d = JSON.parse(JSON.stringify(T.S.d)); d.categorias = [];
            T.mutPayStatement(d, 'k-ana|2026-11-12', 100); return d.lancamentos.find(l => l.dif_fatura); })()""")
        self.assertEqual((r["categoria"], r["valor"], r["data"]), ("", 10, "2026-11-02"))
        self.assertEqual(self.js("T.dayInStatement(T.accountOf('k-ana'), '2026-10-12')"), "2026-10-04", "a de antes: o dia antes de fechar")
        self.assertEqual(self.js("T.dayInStatement(T.accountOf('k-ana'), '2027-01-12')"), "2027-01-04", "a que nem abriu")
        self.assertEqual(self.js("T.dayInStatement(T.accountOf('k-ana'), '2026-10-30')"), "2026-10-30", "um vencimento que o cartão não tem")

    def test_so_estorno_paga_sem_conferir(self):
        self.box(lancamentos=[rec("e1", "Estorno", 50, "2026-10-20", False, conta="k-ana", cartao=True)])
        self.click('button.watched[data-a="fatura-pagar"]')
        self.assertEqual((self.sheet(), self.account("#pf-v")), ("Pagar fatura", 0))
        self.click('.dialog-footer [data-a="confirmar"]')
        self.assertTrue(self.entry("e1")["pago"])


# ---------------------------------------------------------------------------------------------------------------
ITEM_LIST = [
    rec("l-sal", "Salário", 5000, "2026-11-01", True, conta="k-verde", categoria="c-salario"),
    rec("l-freela", "Freela", 400, "2026-11-28", False, categoria="c-freelance"),
    wake_alarm("l-alug", "Aluguel", 1200, "2026-11-01", True, categoria="c-moradia"),
    wake_alarm("l-net", "Internet", 99.9, "2026-11-20", False, categoria="c-contas", conta="k-verde"),
    wake_alarm("l-luz", "Luz", 150, "2026-10-30", False, categoria="c-contas"),
    wake_alarm("l-merc", "Mercado", 300, "2026-11-02", True, categoria="c-mercado"),
]


class TestCashList(Box):
    """A lista do mês: navegar, filtros, números do topo, dias e saldo."""

    def test_mudar_de_mes_e_voltar_para_hoje(self):
        self.box(lancamentos=ITEM_LIST)
        self.assertEqual(self.text('.month-name'), "Novembro de 2026", "abre no mês de hoje")
        self.month(1)
        self.assertEqual(self.text('.month-name'), "Dezembro de 2026\nvoltar para hoje")
        self.assertIn("Nada lançado em dezembro.", self.screen())
        self.month(-2)
        self.assertEqual(self.ids(), ["l-luz"], "outubro")
        self.click('.month-name')
        self.assertEqual(self.text('.month-name'), "Novembro de 2026")

    def test_numeros_do_topo_batem_com_os_lancamentos(self):
        self.box(lancamentos=ITEM_LIST)
        b, small = self.summary()
        self.assertEqual(b, ["R$ 5.000", "R$ 1.500", "R$ 3.500"], "entrou 5.000; saiu 1.200 + 300; sobrou 3.500")
        self.assertEqual(small, ["+ R$ 400 a receber", "+ R$ 100 a pagar", "previsto R$ 3.800"], "a Luz de outubro não conta em novembro")

    def test_filtros_tudo_entradas_saidas_e_a_pagar(self):
        self.box(lancamentos=ITEM_LIST)
        cases = (("entradas", ["l-sal", "l-freela"]), ("saidas", ["l-alug", "l-merc", "l-net"]), ("pendentes", ["l-luz", "l-net", "l-freela"]),  # a Luz de outubro, atrasada, vem primeiro
                 ("tudo", ["l-sal", "l-alug", "l-merc", "l-net", "l-freela"]))
        for filter_sel, awaited in cases:
            with self.subTest(filtro=filter_sel):
                self.click(f'[data-a="cx-filtro"][data-v="{filter_sel}"]')
                self.assertEqual(self.ids(), awaited)

    def test_filtro_escolhido_fica_guardado(self):
        self.box(lancamentos=ITEM_LIST)
        self.click('[data-a="cx-filtro"][data-v="entradas"]')
        self.go_to("inicio")
        self.go_to("caixa")
        self.assertEqual(self.texts('[data-a="cx-filtro"].on'), ["Entradas"])
        self.assertEqual(self.js("T.store.get('ui', {}).cxFiltro"), "entradas", "guardado para quando o app abrir de novo")

    def test_lista_agrupa_por_dia_com_a_soma_do_dia(self):
        self.box(lancamentos=ITEM_LIST)
        self.assertEqual(self.pg.locator('.cash-group.day .cash-group-t b').all_text_contents(), ["dom, 1 de nov", "Hoje, 2 de nov", "sex, 20 de nov", "sáb, 28 de nov"])
        self.assertEqual(spaces(self.pg.locator('.cash-group.day .cash-group-v').all_text_contents()), ["+ R$ 3.800", "− R$ 300", "− R$ 100", "+ R$ 400"])

    def test_saldo_de_hoje_do_fim_do_mes_e_dos_outros_meses(self):
        self.box(lancamentos=ITEM_LIST)
        self.assertEqual(self.text('.cash-balance').split("\n"), ["Saldo em caixa hoje", "R$ 3.500,00", "No fim do mês: R$ 3.650", "Ajustar saldo"],
                         "fim do mês: 3.500 + 400 − 99,90 − 150 (a Luz atrasada)")
        self.month(-1)
        self.assertEqual(self.text('.cash-balance').split("\n"), ["Saldo no fim do mês", "R$ 0,00"], "mês passado: sem Ajustar saldo")
        self.month(2)
        self.assertEqual(self.text('.cash-balance').split("\n"), ["Saldo previsto no fim do mês", "R$ 3.650,10"])


# ---------------------------------------------------------------------------------------------------------------
CATS = [
    wake_alarm("c1", "Aluguel", 1200, "2026-11-01", True, categoria="c-moradia"),
    wake_alarm("c2", "Feira", 200, "2026-11-01", True, categoria="c-mercado"),
    wake_alarm("c3", "Mercado", 100, "2026-11-02", True, categoria="c-mercado"),
    wake_alarm("c4", "Posto", 100, "2026-11-06", False, categoria="c-transporte", conta="k-ana", cartao=True),  # fatura de dezembro
    rec("c5", "Salário", 5000, "2026-11-01", True, categoria="c-salario"),
    rec("c6", "Freela", 500, "2026-11-01", True, categoria="c-freelance"),
]


class TestCategories(Box):
    def comps(self, card="#cx-por-categoria"):
        """Cada categoria de um cartão: nome, valor do mês e a porcentagem (com a variação, se houver)."""
        return self.js("[...document.querySelectorAll(a + ' .composition')].map(c => [c.querySelector('.nm b').textContent, "
                       "[...c.querySelector('.vl').childNodes].find(n => n.nodeType === 3 && n.data.trim()).textContent, c.querySelector('.vl small').textContent])", card)

    def test_gastos_e_recebimentos_por_categoria(self):
        # Os dois cartões
        self.box(ui={"cxModo": "categorias"}, lancamentos=CATS)
        self.assertEqual(self.account('[data-a="cx-cat-tipo"]'), 0, "sem a escolha Gastos ou Recebimentos")
        self.assertEqual(self.js("[...document.querySelectorAll('#app section.card.cash-sec')].map(s => [s.id, s.querySelector('.rot-t').textContent])"),
                         [["cx-por-categoria", "Gastos por categoria"], ["cx-por-recebimento", "Recebimentos por categoria"]])
        self.assertEqual(self.comps(), [["Moradia", "R$ 1.200", "75,0%"], ["Mercado", "R$ 300", "18,8%"], ["Transporte", "R$ 100", "6,3%"]])
        self.assertIn("2 lançamentos", self.texts('#cx-por-categoria .composition .sub')[1])
        self.assertEqual(spaces(self.pg.locator('#cx-por-categoria .stat-duo b').first.text_content()), "R$ 1.600", "gastos em novembro")
        self.assertEqual(self.comps("#cx-por-recebimento"), [["Salário", "R$ 5.000", "90,9%"], ["Freelance", "R$ 500", "9,1%"]])
        self.assertEqual(self.pg.locator('#cx-por-recebimento .stat-duo span').first.text_content(), "Recebimentos em novembro")
        self.assertEqual(self.account('#cx-por-recebimento .note-text'), 0, "o Pela data da compra só nos gastos")
        # o Abrir tudo e o Fechar tudo dos dois cartões
        dt = '#app .cash-fold-all > .fold-all-button'
        self.pg.wait_for_function("() => { const b = document.querySelector('#app .cash-fold-all > .fold-all-button'); return b && !b.hidden; }")
        self.click(dt)
        self.assertEqual(self.js("[...document.querySelectorAll('#app section.card.cash-sec')].map(s => s.classList.contains('folded'))"), [True, True])
        self.click(dt)
        self.assertEqual(self.js("[...document.querySelectorAll('#app section.card.cash-sec')].map(s => s.classList.contains('folded'))"), [False, False])

    def test_categorias_contam_pela_data_da_compra(self):
        self.box(ui={"cxModo": "categorias"}, lancamentos=[CATS[3]])
        self.assertEqual([c[0] for c in self.comps()], ["Transporte"], "compra de novembro no cartão: novembro, mesmo com a fatura em dezembro")
        self.assertIn("Pela data da compra.", self.screen())
        self.click('[data-a="cat-per"][data-v="outro"]')
        self.click('#sheets [data-a="cat-mes"][data-v="2026-12"]')
        self.assertIn("Nenhum gasto em dezembro.", self.screen())

    def test_o_periodo_em_botoes_1174(self):
        """O período no Filtros, em botões, no lugar do mês do alto."""
        entry = CATS + [wake_alarm("o1", "Mercado", 400, "2026-10-10", True, categoria="c-mercado"),
                       wake_alarm("s1", "Mercado", 200, "2026-09-10", True, categoria="c-mercado"),
                       wake_alarm("v1", "Mercado", 900, "2025-06-10", True, categoria="c-mercado")]
        self.box(ui={"cxModo": "categorias"}, lancamentos=entry)
        self.assertEqual(self.account('#app .month-nav'), 0, "sem o mês do alto")
        self.assertEqual(self.texts('#app [data-a="cat-per"]'), ["Mês atual", "Mês passado", "12 meses", "Outro"], "quatro, como no Fluxo")
        self.assertEqual(self.texts('#app [data-a="cat-per"].on'), ["Mês atual"], "de início, o mês atual")
        self.assertEqual(self.account('#app [data-a="cat-per"] .ic-s'), 4, "cada botão com o ícone")
        duo = lambda: self.texts('#cx-por-categoria .stat-duo > div')  # noqa: E731
        self.assertEqual(duo()[0].split("\n"), ["Gastos em novembro", "R$ 1.600"])
        self.click('#app [data-a="cat-per"][data-v="passado"]')
        self.assertEqual(duo()[0].split("\n"), ["Gastos em outubro", "R$ 400"])
        self.assertIn("Nenhum recebimento em outubro.", self.text('#cx-por-recebimento'))
        self.click('#app [data-a="cat-per"][data-v="12"]')
        self.assertEqual([d.split("\n") for d in duo()], [["Gastos de dez/25 a nov/26", "R$ 2.200"], ["Por mês", "R$ 183"]],
                         "com vários meses, a soma e quanto dá por mês, no lugar da média dos 3 meses antes; o de junho de 2025 fica de fora")
        self.assertEqual(self.comps()[1][:2], ["Mercado", "R$ 900"])
        self.assertIn("4 lançamentos · R$ 75 por mês", self.texts('#cx-por-categoria .composition .sub'))
        self.assertEqual(self.js("T.catDateRange()"), ["2025-12", "2026-11"])
        self.js("(T.S.ui.catPer = 'outro', T.S.ui.catMes = null, T.render(), true)")
        self.assertEqual(self.texts('#app [data-a="cat-per"].on'), ["Mês atual"], "o Outro sem mês é o Mês atual")
        self.click('#app [data-a="cat-per"][data-v="12"]')
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('gerencia.ui')).catPer"), "12", "o aparelho lembra")
        # o Outro: um mês escolhido na grade do ano
        self.click('#app [data-a="cat-per"][data-v="outro"]')
        self.assertEqual(self.sheet(), "Escolher o mês")
        self.click('#sheets [data-a="cat-ano"][data-v="-1"]')
        self.click('#sheets [data-a="cat-mes"][data-v="2025-06"]')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.texts('#app [data-a="cat-per"].on'), ["Junho de 2025"], "o botão diz o mês escolhido")
        self.assertEqual(duo()[0].split("\n"), ["Gastos em junho", "R$ 900"])
        self.click('#app [data-a="cat-per"][data-v="outro"]')
        self.assertEqual(self.account('#sheets .cal-m.on[data-v="2025-06"]'), 1, "a grade abre no ano do mês escolhido, com ele marcado")
        self.js("(T.closeSheet(true), true)")
        self.click('#app [data-a="cat-per"][data-v="mes"]')
        self.assertEqual(self.texts('#app [data-a="cat-per"]')[3], "Outro", "de volta ao nome Outro")

    def test_media_dos_3_meses_antes(self):
        entry = [wake_alarm(f"m{m}", "Mercado", v, f"2026-{m:02d}-10", True, categoria="c-mercado") for m, v in ((8, 300), (9, 600), (10, 900), (11, 300))]
        self.box(ui={"cxModo": "categorias"}, lancamentos=entry)
        self.assertEqual(spaces(self.pg.locator('#app .stat-duo b').all_text_contents()), ["R$ 300", "R$ 600"], "novembro e a média de agosto a outubro")
        self.assertEqual(self.texts('.composition .sub'), ["1 lançamento · média R$ 600"])
        self.assertEqual(self.comps()[0][2], "100,0% · ▼ 50%", "metade da média")

    def test_mais_de_8_categorias_juntam_o_resto_em_outras(self):
        """Com mais de 8, as 7 maiores e «Outras (n)»; sem categoria, em «Sem categoria»; acima da média, ▲."""
        cats = ["c-moradia", "c-mercado", "c-transporte", "c-saude", "c-contas", "c-restaurantes", "c-compras", "c-impostos", "c-educacao"]
        entry = [wake_alarm(f"g{k}", f"Gasto {k}", 1000 - 100 * k, "2026-11-03", True, categoria=c) for k, c in enumerate(cats)]
        entry.append(wake_alarm("g-sem", "Sem nada", 50, "2026-11-03", True))
        entry.append(wake_alarm("g-out", "Aluguel de outubro", 500, "2026-10-03", True, categoria="c-moradia"))
        self.box(ui={"cxModo": "categorias"}, lancamentos=entry)
        comps = self.comps()
        self.assertEqual(len(comps), 8)
        self.assertEqual(comps[-1][:2], ["Outras (3)", "R$ 550"], "Impostos (300), Educação (200) e Sem categoria (50)")
        self.assertEqual(comps[0][2], "18,3% · ▲ 500%", "a moradia de novembro contra a média dos 3 meses (500 / 3)")
        self.click('.composition[data-v="_outras"]')
        self.assertEqual(self.text('.stack-cap'), "Outras (3) · R$ 550 · 10,1%")
        self.assertIn("Nenhum recebimento em novembro.", self.text('#cx-por-recebimento'), "o cartão dos recebimentos, vazio")

    def test_lancamento_sem_categoria_fica_em_sem_categoria(self):
        self.box(ui={"cxModo": "categorias"}, lancamentos=[wake_alarm("s1", "Sem nada", 50, "2026-11-03", True),
                                                             wake_alarm("s2", "Presente", 30, "2026-11-03", True, categoria="c-que-saiu")])
        self.assertEqual([c[0] for c in self.comps()], ["Sem categoria", "Sem categoria"], "sem categoria e com uma que foi apagada")

    def test_tocar_numa_categoria_mostra_o_valor(self):
        self.box(ui={"cxModo": "categorias"}, lancamentos=CATS)
        self.assertEqual(self.text('.stack-cap'), "")
        self.click('.composition[data-v="c-mercado"]')
        self.assertEqual(self.text('.stack-cap'), "Mercado · R$ 300 · 18,8%")
        self.assertEqual(self.account('.composition.on[data-v="c-mercado"]'), 1)
        # Cada cartão com a sua parte tocada; tocar num recebimento solta a do gasto
        self.click('#cx-por-recebimento .composition[data-v="c-salario"]')
        self.assertEqual(self.text('#cx-por-recebimento .stack-cap'), "Salário · R$ 5.000 · 90,9%")
        self.assertEqual(self.text('#cx-por-categoria .stack-cap'), "")
        self.click('#cx-por-recebimento .composition[data-v="c-salario"]')
        self.assertEqual(self.account('.composition.on'), 0, "o segundo toque solta")


class TestCategoryLimit1201(Box):
    """O Limite por mês na janela da categoria de gasto; no Caixa › Categorias, quanto dele já foi, com a barra do limite; no Agora, uma linha a
    partir de 90%, fora do número vermelho, e o toque abre a categoria."""

    comps = TestCategories.comps

    def notices(self):
        """Os avisos do limite: quanto cada um soma no número, o título e a frase."""
        return self.js("T.limitNotices().map(x => { const e = document.createElement('div'); e.innerHTML = x.html; return [x.n, e.querySelector('b').textContent, e.querySelector('.op-t span').textContent]; })")

    def limits(self, **by):
        """Põe o limite nas categorias (mercado=800) e pinta de novo."""
        self.js("(T.S.d.categorias.forEach(c => { const v = a[c.id.slice(2)]; if (v) c.limite = v; }), T.render(), true)", by)

    def bar(self, cat):
        return self.js("(e => [e.classList.contains('over'), e.querySelector('.meter-bar i').style.width])(document.querySelector(`#cx-por-categoria .composition[data-v=\"${a}\"]`))", cat)

    def test_a_linha_diz_quanto_do_limite_ja_foi(self):
        self.box(ui={"cxModo": "categorias"}, lancamentos=CATS)
        self.limits(mercado=400, transporte=80, salario=9000)
        self.assertEqual(self.comps(), [["Moradia", "R$ 1.200", "75,0%"], ["Mercado", "R$ 300", "de R$ 400"], ["Transporte", "R$ 100", "de R$ 80 · R$ 20 acima"]],
                         "sem limite, a linha de sempre")
        self.assertEqual([self.bar(k) for k in ("c-moradia", "c-mercado", "c-transporte")], [[False, "100%"], [False, "75%"], [True, "100%"]], "a barra é a do limite")
        self.assertEqual(self.js("['.meter-bar i', '.vl small b'].map((s, i) => getComputedStyle(document.querySelector('.composition.over ' + s))[i ? 'color' : 'backgroundColor'])"),
                         self.js("(() => { const e = document.createElement('i'); e.style.color = 'var(--danger)'; document.body.append(e); const c = getComputedStyle(e).color; e.remove(); return [c, c]; })()"))
        self.assertEqual(self.comps("#cx-por-recebimento")[0], ["Salário", "R$ 5.000", "90,9%"], "recebimento não tem limite")
        self.limits(transporte=99.6)
        self.assertEqual(self.comps()[2][2], "de R$ 100 · R$ 0,40 acima", "menos de um real, com os centavos")
        self.click('#app [data-a="cat-per"][data-v="12"]')
        self.assertEqual(self.comps()[1][2], "18,8%", "com 12 meses, a linha é a de sempre: o limite é por mês")
        self.assertEqual(self.account('.composition.over'), 0)

    def test_a_que_tem_limite_nunca_vai_para_outras(self):
        cats = ["c-moradia", "c-mercado", "c-transporte", "c-saude", "c-contas", "c-restaurantes", "c-compras", "c-impostos", "c-educacao", "c-pets"]
        self.box(ui={"cxModo": "categorias"}, lancamentos=[wake_alarm(f"g{k}", f"Gasto {k}", 1000 - 90 * k, "2026-11-03", True, categoria=c) for k, c in enumerate(cats)])
        self.assertEqual([c[0] for c in self.comps()][-1], "Outras (3)")
        self.limits(educacao=400)
        self.assertEqual([c[0] for c in self.comps()][-2:], ["Educação", "Outras (2)"])
        self.limits(pets=400)
        self.assertEqual([c[0] for c in self.comps()][-3:], ["Impostos e taxas", "Educação", "Pets"], "sobrou uma só: fica com o nome dela")

    def test_o_limite_na_janela(self):
        self.box()
        self.js("(T.openCategory('c-mercado'), true)")
        field = '.page-sheet [data-fc="limite"]'
        self.assertEqual(self.pg.locator(field).input_value(), "")
        self.pg.fill(field, "1.250,50")
        self.click('.page-sheet [data-a="cat-salvar"]')
        lim = lambda i: self.js("(T.S.d.categorias.find(c => c.id === a) || {}).limite", i)  # noqa: E731
        self.assertEqual(lim("c-mercado"), 1250.5)
        self.js("(T.openCategory('c-mercado'), true)")
        self.assertEqual(self.pg.locator(field).input_value(), "1.250,50", "com os centavos")
        self.pg.fill(field, "800")
        self.click('.page-sheet [data-a="cat-salvar"]')
        self.js("(T.openCategory('c-mercado'), true)")
        self.assertEqual((lim("c-mercado"), self.pg.locator(field).input_value()), (800, "800"))
        self.pg.fill(field, "")
        self.click('.page-sheet [data-a="cat-salvar"]')
        self.assertIsNone(lim("c-mercado"), "vazio tira o limite")
        # a de recebimento não tem o campo, e a nova guarda o limite junto
        self.js("(T.openCategory('c-freelance'), true)")
        self.assertEqual(self.account(field), 0)
        self.js("(T.closeSheet(true), T.openCategory(null, 'despesa'), true)")
        self.pg.fill('#cat-nome', "Passeios")
        self.pg.fill(field, "300")
        self.click('.page-sheet [data-a="cat-salvar"]')
        self.assertEqual(self.js("(c => [c.nome, c.limite])(T.S.d.categorias[T.S.d.categorias.length - 1])"), ["Passeios", 300])

    def test_no_agora_a_partir_de_90_por_cento(self):
        how_many = "[T.numberNow(), document.querySelectorAll('.card.notices .op').length]"
        self.box(lancamentos=CATS)
        self.js("(T.goTo('inicio'), true)")
        before = self.js(how_many)
        self.limits(mercado=334, moradia=1200, transporte=80, salario=100)
        self.assertEqual(self.notices(), [
            [0, "Transporte passou do limite", "R$ 100 de R$ 80 neste mês"], [0, "Moradia chegou ao limite", "R$ 1.200 de R$ 1.200 neste mês"]], "300 de 334 é 89,8%")
        self.assertEqual(self.js(how_many), [before[0], before[1] + 2], "fora do número vermelho")
        self.limits(mercado=333)
        self.assertEqual(self.notices()[2], [0, "Mercado perto do limite", "R$ 300 de R$ 333 neste mês"])
        self.assertEqual(self.js("T.monthLimits().map(x => [x.c.id, x.v, x.lim])"),
                         [[x["id"], x["gasto"], x["limite"]] for x in calc.month_limits(self.js("T.S.d"), date(2026, 11, 2)) if x["perto"]], "a conta do servidor")
        # o toque abre a categoria no Caixa, com o cartão aberto
        self.js("(T.closedList().add('cx-por-categoria'), true)")
        self.click('[data-a="cat-limite"][data-v="c-mercado"]')
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.cxModo]"), ["caixa", "categorias"])
        self.assertEqual(self.account('#cx-por-categoria:not(.folded) .composition.on[data-v="c-mercado"]'), 1)
        self.assertEqual(self.text('#cx-por-categoria .stack-cap'), "Mercado · R$ 300 · 18,8%")

    def test_o_mes_e_o_do_caixa(self):
        """Com O mês fecha no dia 10, 2 de novembro é outubro."""
        self.box(ui={"cxModo": "categorias"}, ajustes={"mes_fecha": "dia", "mes_dia": 10}, lancamentos=[
            wake_alarm("a", "Feira", 95, "2026-10-20", True, categoria="c-mercado"), wake_alarm("b", "Feira", 500, "2026-10-05", True, categoria="c-mercado")])
        self.limits(mercado=100)
        self.assertEqual(self.comps(), [["Mercado", "R$ 95", "de R$ 100"]])
        self.assertEqual(self.notices(), [[0, "Mercado perto do limite", "R$ 95 de R$ 100 neste mês"]])
        self.assertEqual(self.js("T.monthLimits().map(x => x.v)"), [x["gasto"] for x in calc.month_limits(self.js("T.S.d"), date(2026, 11, 2))])


# ---------------------------------------------------------------------------------------------------------------
class TestFlow(Box):
    """Fluxo: períodos prontos e Outro (com a validação), a tabela por mês e Prever o dia a dia."""

    def table_months(self):
        return [t.strip() for t in self.pg.locator('.table tbody tr td:first-child').all_text_contents()]

    def flux(self, entries, forecast_it=True):
        self.box(ui={"cxModo": "fluxo"}, ajustes={"corrigir": True, "prever_dia": forecast_it}, lancamentos=entries)

    def test_1_156_periodo_dentro_do_filtros(self):
        self.flux([wake_alarm("f1", "Feira", 100, "2026-11-01", True)])
        self.assertEqual(self.texts('#app .card.upper-list.per-card .filters-body .chips.c4 .chip'), ["Último ano", "Meio a meio", "Próximo ano", "Outro"],
                         "os períodos dentro do Filtros, no cartão do alto")
        self.assertEqual(self.text('#filters-fluxo'), "Filtros")
        self.click('[data-a="cx-periodo"][data-v="futuro"]')
        self.click('#filters-fluxo')
        self.assertEqual(self.account('#app .per-card .chips'), 0, "fechado, sem os botões")
        self.assertEqual(self.text('#filters-fluxo .grouping-val'), "· Próximo ano", "fechado, o período escolhido ao lado")
        self.click('#filters-fluxo')
        self.assertEqual(self.texts('[data-a="cx-periodo"].on'), ["Próximo ano"])

    def other(self, behind, front):
        self.click('[data-a="cx-periodo"][data-v="outro"]')
        self.pg.fill('#per-behind', behind)
        self.pg.fill('#per-front', front)
        self.click('.dialog-footer [data-a="cx-per-ok"]')

    def test_periodos_prontos(self):
        self.flux([rec("l1", "Salário", 5000, "2026-11-01", True)])
        cases = (("meio", "Meio a meio", "jun/26", "mai/27 *"), ("passado", "Último ano", "dez/25", "nov/26"), ("futuro", "Próximo ano", "nov/26", "out/27 *"))
        for k, label, first, last in cases:
            with self.subTest(periodo=label):
                self.click(f'[data-a="cx-periodo"][data-v="{k}"]')
                self.assertEqual(self.texts('[data-a="cx-periodo"].on'), [label])
                m = self.table_months()
                self.assertEqual((len(m), m[0], m[-1]), (12, first, last), "12 meses; * nos previstos")
                self.assertEqual(self.account('#ch-flow .pt-net'), 12, "um ponto por mês no gráfico")

    def test_outro_com_atalho(self):
        self.flux([rec("l1", "Salário", 5000, "2026-11-01", True)])
        self.click('[data-a="cx-periodo"][data-v="outro"]')
        self.assertEqual(self.sheet(), "Período do fluxo")
        self.assertEqual(self.texts('.page-sheet [data-a="cx-per-pre"]'), ["24 meses atrás", "24 meses à frente", "36 meses atrás", "36 meses à frente", "12 + 12 meses", "24 + 12 meses"])
        self.click('.page-sheet [data-a="cx-per-pre"][data-v="24,0"]')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.texts('[data-a="cx-periodo"].on'), ["24 meses atrás"], "o botão mostra o período escolhido")
        m = self.table_months()
        self.assertEqual((len(m), m[0], m[-1]), (24, "dez/24", "nov/26"), "para trás conta o mês atual")

    def test_outro_com_meses_digitados(self):
        self.flux([rec("l1", "Salário", 5000, "2026-11-01", True)])
        self.other("12", "12")
        self.assertIsNone(self.sheet())
        self.assertEqual(self.texts('[data-a="cx-periodo"].on'), ["12 + 12 meses"])
        m = self.table_months()
        self.assertEqual((len(m), m[0], m[-1]), (24, "dez/25", "nov/27 *"))

    def test_outro_com_periodo_invalido_avisa_e_nao_muda(self):
        self.flux([rec("l1", "Salário", 5000, "2026-11-01", True)])
        self.click('[data-a="cx-periodo"][data-v="outro"]')
        # Os campos são de texto e o que não é dígito sai ao digitar: «-1» e «x» viram «1» e nada (1 mês só)
        cases = (("0", "1", "Escolha pelo menos 2 meses."), ("601", "0", "Até 600 meses de cada lado."), ("-1", "x", "Escolha pelo menos 2 meses."))
        for behind, front, msg in cases:
            with self.subTest(atras=behind, frente=front):
                self.pg.fill('#per-behind', behind)
                self.pg.fill('#per-front', front)
                self.click('.dialog-footer [data-a="cx-per-ok"]')
                self.assertEqual(self.notice(), msg)
                self.assertEqual(self.sheet(), "Período do fluxo", "a janela continua aberta para corrigir")
        self.click('.dialog-header [data-a="fechar"]')
        self.assertEqual(self.texts('[data-a="cx-periodo"].on'), ["Meio a meio"], "o período continua o de antes")
        self.assertEqual(len(self.table_months()), 12)

    def test_tabela_do_fluxo_bate_com_o_mes(self):
        self.flux([rec("l1", "Salário", 5000, "2026-11-01", True), wake_alarm("l2", "Aluguel", 1200, "2026-11-01", True),
                    wake_alarm("l3", "Internet", 99.9, "2026-11-20", False)], forecast_it=False)
        nov = self.js("[...document.querySelectorAll('.table tbody tr')].map(r => [...r.cells].map(c => c.textContent)).find(r => r[0] === 'nov/26')")
        self.assertEqual(nov, ["nov/26", "R$ 5.000", "R$ 1.300", "R$ 3.700", "R$ 3.700"],
                         "entrou 5.000; saiu 1.200 + 99,90 (a pagar conta); sobrou e saldo 3.700")

    def test_media_do_que_sobrou_comeca_no_primeiro_mes_com_lancamentos(self):
        self.flux([rec("l1", "Freela", 1000, "2026-10-05", True), rec("l2", "Salário", 2000, "2026-11-01", True),
                    wake_alarm("l3", "Aluguel", 500, "2026-11-01", True)], forecast_it=False)
        self.click('[data-a="cx-periodo"][data-v="passado"]')
        self.assertEqual(self.text('#app .stat-duo').split("\n")[:3], ["Sobrou por mês, em média", "R$ 1.250", "out/26 a nov/26"],
                         "(1.000 + 1.500) / 2: os meses antes de outubro, vazios, não puxam a média")

    def test_prever_dia_a_dia_pode_ser_desligado(self):
        self.flux([wake_alarm(f"m{m}", "Mercado", v, f"2026-{m:02d}-10", True, categoria="c-mercado") for m, v in ((8, 300), (9, 600), (10, 900))])
        self.assertIn("Média dos gastos que não são fixos nem parcelas: R$ 600 por mês.", self.screen())
        self.assertIn("Dia a dia (média)", self.text('#app .leg'))
        self.click('[data-a="ajuste"][data-k="prever_dia"]')
        self.assertIs(self.data()["ajustes"]["prever_dia"], False, "vale para todos os aparelhos")
        self.assertNotIn("Dia a dia (média)", self.text('#app .leg'))
        self.assertIn("fixos, parcelas e faturas já lançados", self.text('#app .stat-duo'))


# ---------------------------------------------------------------------------------------------------------------
class TestNotices(Box):
    """Os avisos do caixa no Início: atrasadas, as que vencem em até 5 dias e o caminho até elas."""

    def start(self, **data):
        self.open_(base(bancos=BANKS, **data), ui={"descAberto": None})

    def notices(self):
        return self.texts('#app .op[data-a="cx-ir"]')

    def test_conta_atrasada_aparece_nos_avisos(self):
        self.start(lancamentos=[wake_alarm("l-luz", "Luz", 150, "2026-10-30", False), wake_alarm("l-merc", "Mercado", 80, "2026-10-29", True)])
        av = self.notices()
        self.assertEqual(len(av), 1)
        self.assertIn("Uma conta atrasada\nLuz", av[0])
        self.assertIn("R$ 150", av[0])

    def test_conta_que_vence_em_ate_5_dias_aparece_nos_avisos(self):
        self.start(lancamentos=[wake_alarm("l-net", "Internet", 99.9, "2026-11-06", False), wake_alarm("l-agua", "Água", 80, "2026-11-08", False)])
        av = self.notices()
        self.assertEqual(len(av), 1)
        self.assertIn("Vence nos próximos 5 dias\nInternet", av[0])
        self.assertIn("R$ 100", av[0])
        self.assertNotIn("Água", av[0], "a de daqui a 6 dias fica de fora")

    def test_no_fim_do_mes_o_aviso_abre_a_lista_com_a_conta_do_mes_que_vem(self):
        self.pg.clock.set_fixed_time("2026-12-31T10:00:00-03:00")
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))
        self.start(lancamentos=[wake_alarm("l-net", "Internet", 99.9, "2027-01-02", False), wake_alarm("l-agua", "Água", 80, "2027-01-20", False),
                                 wake_alarm("l-gas", "Gás", 60, "2027-01-03", True)])
        self.assertIn("Vence nos próximos 5 dias\nInternet", self.notices()[0])
        self.click('#app .op[data-a="cx-ir"]')
        self.assertEqual((self.text(".month-name"), self.ids()), ("Dezembro de 2026", ["l-net"]), "a do dia 2; a do dia 20 e a já paga, não")
        self.click('[data-a="cx-filtro"][data-v="tudo"]')
        self.assertEqual(self.ids(), [], "nos outros filtros, só dezembro")

    def test_fatura_atrasada_aparece_pelo_nome_da_fatura(self):
        self.start(lancamentos=[wake_alarm("l1", "Farmácia", 90, "2026-09-20", False, conta="k-ana", cartao=True),
                                 wake_alarm("l2", "Posto", 60, "2026-09-25", False, conta="k-ana", cartao=True)])
        av = self.notices()
        self.assertEqual(len(av), 1)
        self.assertIn("Uma conta atrasada\nFatura Banco Azul · Ana", av[0], "uma fatura, não duas compras")
        self.assertIn("R$ 150", av[0])
        self.go_to("caixa")
        self.month(-1)
        self.assertIn("Atrasada", self.statements()[0], "a fatura de 12/10 está atrasada")

    def test_aporte_atrasado_aparece_nos_avisos(self):
        self.start(recorrencias=[recurring("r-ap", "Aporte", 800, 1, "2026-11", aporte=True, categoria="c-investimentos")])
        av = self.notices()
        self.assertEqual(len(av), 1)
        self.assertIn("Uma conta atrasada\nAporte", av[0], "o aporte é um compromisso, como as contas")

    def test_tocar_no_aviso_abre_o_caixa_em_a_pagar_e_receber(self):
        self.start(lancamentos=[wake_alarm("l-net", "Internet", 99.9, "2026-11-01", False), wake_alarm("l-merc", "Mercado", 80, "2026-11-01", True)])
        self.click('#app .op[data-a="cx-ir"]')
        self.assertEqual(self.js("T.S.ui.tab"), "caixa")
        self.assertEqual(self.texts('[data-a="cx-filtro"].on'), ["A pagar e receber"])
        self.assertEqual(self.ids(), ["l-net"])

    def test_1_56_1_os_indices_so_quando_pedem_uma_acao(self):
        # os índices não são um aviso: ficam em Mais › Invest; sem nada a fazer, nenhum cartão de Avisos
        self.start(investimentos=[{"id": "cdb-azul", "nome": "CDB Azul", "banco": "b-azul", "valor": 1000, "indexador": "parado", "tipo": "cdb", "data_valor": "2026-11-01", "titular": "meu"}])
        indices = lambda **x: self.js("(Object.assign(T.S.d.indices, a), T.render(), true)", x)
        indices(fonte="bcb", auto=True, atualizado_em="2026-11-02T09:00:00-03:00", erro=None)
        self.assertEqual(self.account('#app .op[data-ancora="indices"]'), 0, "índices em dia: fora dos Avisos")
        self.assertNotIn("Avisos", self.texts("#app .rot-t"), "nada a fazer: sem o cartão")
        indices(atualizado_em="2026-10-31T09:00:00-03:00")
        self.assertEqual(self.account('#app .op[data-ancora="indices"]'), 0, "há 2 dias: ainda em dia")
        # do Banco Central, mas parados há mais de 3 dias: aí sim, para conferir
        indices(atualizado_em="2026-10-28T09:00:00-03:00", erro="Sem resposta do Banco Central")
        self.assertEqual(self.texts('#app .op[data-ancora="indices"]'), ["Índices sem atualizar\nO Banco Central não responde desde 28/10"])
        self.assertIn("Avisos", self.texts("#app .rot-t"))
        self.click('#app .op[data-ancora="indices"]')
        self.assertEqual(self.js("T.S.ui.maisTela"), "invest", "toca e abre Mais › Invest, nos índices")
        self.start(investimentos=[{"id": "cdb-azul", "nome": "CDB Azul", "banco": "b-azul", "valor": 1000, "indexador": "parado", "tipo": "cdb", "data_valor": "2026-11-01", "titular": "meu"}])
        indices(fonte="manual", atualizado_em="2026-09-01T09:00:00-03:00", erro=None)
        self.assertEqual(self.account('#app .op[data-ancora="indices"]'), 0, "digitados à mão: nunca")

    # (era bug: o aviso abria o mês de hoje, sem a conta atrasada do mês passado)
    def test_tocar_no_aviso_mostra_a_conta_atrasada_do_mes_passado(self):
        self.start(lancamentos=[wake_alarm("l-luz", "Luz", 150, "2026-10-30", False)])
        self.click('#app .op[data-a="cx-ir"]')
        self.assertIn("l-luz", self.ids(), "a conta do aviso aparece no caixa")


# ---------------------------------------------------------------------------------------------------------------
class TestBills1192(Box):
    """Os centavos das parcelas, o estorno no cartão, o que é pago antes de vencer, a fatura do que já foi pago e o cartão que fecha no fim do mês,
    na tela; e a mesma conta nos dois lados (o app.js e o calc.py)."""

    def banks(self, closes=31, due=10):
        b = [dict(x, contas=[dict(c) for c in x["contas"]]) for x in BANKS]
        b[0]["contas"][0].update(fechamento=closes, vencimento=due)
        return b

    def balance(self):
        return round(self.js("T.cashBalance()"), 2)

    # ---- GE-F02
    def test_a_parcela_em_centavos_inteiros(self):
        for total, times, each in ((64.35, 3, 21.45), (1100.10, 6, 183.35), (100, 3, 33.33), (0.29, 2, 0.14), (1.15, 5, 0.23), (4.35, 1, 4.35)):
            with self.subTest(total=total, vezes=times):
                self.assertEqual(self.js("T.installmentOf(a[0], a[1])", [total, times]), each)
        self.box()
        self.new_one()
        self.type_in('#lf-value', '6435')
        self.fill_in('#lf-desc', 'Livros')
        self.repeat("parcelado")
        self.type_in('.page-sheet [data-lf="vezes"]', '3')
        self.redraw()
        self.assertIn("3x de R$ 21,45", self.sheet_text())
        self.save()
        self.assertEqual([l["valor"] for l in self.entry_list()], [21.45, 21.45, 21.45])

    # ---- GE-F06
    def test_o_estorno_na_fatura(self):
        self.box(lancamentos=[wake_alarm("c1", "Tênis", 500, "2026-11-03", conta="k-ana", cartao=True)])
        self.new_one("receita")
        self.click('.page-sheet [data-a="lf-conta"][data-v="k-verde"]')
        self.assertEqual(self.account('.page-sheet .lf-card-field'), 0, "a conta sem cartão não pergunta")
        self.click('.page-sheet [data-a="lf-conta"][data-v="k-ana"]')
        self.assertEqual(self.texts('.page-sheet .lf-card-field button'), ["Entrou na conta", "Estorno na fatura"])
        self.assertEqual(self.marked_items('[data-a="lf-cartao"]'), ["Entrou na conta"], "um recebimento comum, como sempre")
        self.click('.page-sheet [data-a="lf-cartao"][data-v="1"]')
        self.assertEqual(self.text('.page-sheet .lf-card-field .help-text'), "Desconta da fatura que vence em 12/11/2026 (fecha dia 5, vence dia 12).")
        self.assertEqual(self.text('.page-sheet #lf-data-l'), "Data do estorno")
        self.assertEqual(self.situation(), "A descontar", "como a compra: até a fatura")
        self.type_in('#lf-value', '20000')
        self.save()
        e = next(l for l in self.data()["lancamentos"] if l["tipo"] == "receita")
        self.assertEqual((e["descricao"], e["conta"], e["cartao"], e["pago"], e["valor"]), ("Estorno", "k-ana", True, False, 200))
        fat = self.statements()
        self.assertEqual(len(fat), 1)
        self.assertIn("Ana · vence 12/11 · 1 compra e 1 estorno", fat[0])
        self.assertIn("− R$ 300,00", fat[0])
        self.assertEqual(self.ids(), [], "o estorno fica dentro da fatura")
        self.assertEqual(self.summary()[0][:2], ["R$ 0", "R$ 0"], "nada entrou e nada saiu")
        self.assertEqual(self.js("(r => [r.aEntrar, r.aSair])(T.monthSummary('2026-11'))"), [0, 300])
        # pagar a fatura: sai o que sobrou dela
        self.click('button.watched[data-a="fatura-pagar"]')
        self.assertIn("R$ 300,00 em 1 compra e 1 estorno", self.sheet_text())

    def test_o_estorno_maior_que_as_compras(self):
        self.box(lancamentos=[wake_alarm("c1", "Tênis", 100, "2026-11-03", conta="k-ana", cartao=True), rec("e1", "Estorno", 250, "2026-11-04", conta="k-ana", cartao=True)])
        self.assertIn("+ R$ 150,00", self.statements()[0], "um crédito")
        self.assertEqual(self.js("(r => [r.aEntrar, r.aSair])(T.monthSummary('2026-11'))"), [150, 0])
        self.assertEqual(self.js("T.cashNotices(T.today()).length"), 0, "não é conta a pagar")

    def test_o_estorno_ao_editar_e_no_recebimento_fixo(self):
        self.box(lancamentos=[rec("e1", "Estorno", 50, "2026-11-04", conta="k-ana", cartao=True), rec("p1", "Pix", 80, "2026-11-01", True, conta="k-ana")],
                   recorrencias=[recurring("r-alu", "Aluguel do quarto", 900, 5, "2026-01", kind="receita", conta="k-ana")])
        self.click('.entry.invoice')
        self.click('.entry[data-id="e1"]')
        self.assertEqual(self.marked_items('[data-a="lf-cartao"]'), ["Estorno na fatura"])
        self.click('.page-sheet [data-a="lf-cartao"][data-v=""]')
        self.assertEqual(self.situation(), "A receber")
        self.save()
        self.assertFalse(self.entry("e1")["cartao"], "virou um recebimento na conta")
        self.click('.entry[data-id="v:r-alu:2026-11"]')
        self.assertEqual(self.account('.page-sheet .lf-card-field'), 0, "o recebimento de todo mês entra na conta")

    # ---- GE-F07
    def test_pago_antes_de_vencer_sai_do_saldo_na_hora(self):
        self.box(lancamentos=[rec("s", "Salário", 3000, "2026-11-01", True), wake_alarm("bol", "Boleto", 900, "2026-11-20"),
                                wake_alarm("c1", "Tênis", 500, "2026-11-10", conta="k-ana", cartao=True)])
        self.assertEqual(self.balance(), 3000)
        self.click('button.watched[data-id="bol"]')
        self.click('.dialog-footer [data-a="pg-ok"]')
        self.assertEqual((self.balance(), self.entry("bol")["pago_em"]), (2100, "2026-11-02"))
        self.month(1)
        self.click('button.watched[data-a="fatura-pagar"]')
        self.click('.dialog-footer [data-a="pf-ok"]')
        c1 = self.entry("c1")
        self.assertEqual((self.balance(), c1["pago_em"], c1["fatura"]), (1600, "2026-11-02", "2026-12-12"))
        self.assertEqual(self.js("[T.cashBalance('2026-11-20'), T.cashBalance('2026-12-12'), T.cashBalance('2027-01-31')]"), [1600, 1600, 1600], "não sai de novo no vencimento")
        self.assertIn("vence 12/12", self.statements()[0], "a fatura continua no mês dela")
        self.month(-1)
        self.click('.entry[data-id="bol"]')  # tocou sem querer: volta para a pagar
        self.click('.page-sheet [data-a="lf-pago"][data-v=""]')
        self.save()
        self.assertEqual((self.balance(), "pago_em" in self.entry("bol")), (2500, False))

    # ---- GE-F11
    def test_mudar_o_fecha_dia_nao_muda_o_que_ja_foi_pago(self):
        self.box(lancamentos=[rec("s", "Salário", 3000, "2026-10-01", True), wake_alarm("c1", "Tênis", 500, "2026-10-03", True, conta="k-ana", cartao=True),
                                             wake_alarm("c2", "Livro", 70, "2026-11-04", conta="k-ana", cartao=True)])
        self.assertEqual((self.balance(), self.entry("c1")["fatura"]), (2500, "2026-10-12"))
        d = self.data()
        d["bancos"][0]["contas"][0]["fechamento"] = 2
        self.js("T.persist(n => { n.bancos = a; })", d["bancos"])
        self.wait()
        self.assertEqual(self.balance(), 2500, "o que foi pago não muda")
        self.assertEqual(self.js("T.S.d.lancamentos.map(l => T.cashDate(l))"), ["2026-10-01", "2026-10-12", "2026-12-12"], "o que falta pagar segue o dia novo")

    def test_a_frase_do_fecha_dia_so_no_banco_que_ja_existe(self):
        self.box()
        helps = lambda: [t for t in self.texts('.page-sheet .help-text') if "Mudar o dia" in t]  # noqa: E731
        self.js("(T.openBank('b-azul'), T.FB.contas.forEach(c => { c._aba = 'cartoes'; }), T.renderSheet(), true)")
        self.wait()
        self.assertEqual(helps(), ["Mudar o dia vale para as compras em aberto. As já pagas ficam na fatura delas."] * 2, "uma em cada cartão")
        self.js("(T.closeSheet(true), T.openBank('', 'Banco Mar'), T.FB.contas.forEach(c => { c._aba = 'cartoes'; c.cartao = true; }), T.renderSheet(), true)")
        self.wait()
        self.assertEqual((self.account('.page-sheet [data-fbc="fechamento"]'), helps()), (1, []), "no banco novo, nada foi pago")

    # ---- GE-F01 e o espelho dos dois lados
    def test_a_mesma_fatura_nos_dois_lados(self):
        entry = []
        for n, (day, times) in enumerate((("2026-10-31", 14), ("2026-11-30", 14), ("2026-11-29", 5), ("2027-01-30", 14), ("2027-02-28", 14), ("2026-12-31", 14), ("2028-02-29", 3))):
            a, m, dd = (int(x) for x in day.split("-"))
            entry += [wake_alarm(f"p{n}-{k}", "Compra", 10, calc._month_date(a, m + k, dd).isoformat(), conta="k-ana", cartao=True, grupo=f"g{n}", parcela=f"{k + 1}/{times}")
                     for k in range(times)]
        for n, day in enumerate(("2026-10-30", "2026-10-31", "2026-11-29", "2026-11-30", "2026-12-30", "2026-12-31", "2027-02-27", "2027-02-28", "2028-02-28", "2028-02-29")):
            entry += [wake_alarm(f"a{n}", "Avulsa", 10, day, conta="k-ana", cartao=True), rec(f"e{n}", "Estorno", 5, day, conta="k-ana", cartao=True),
                     wake_alarm(f"q{n}", "Paga", 10, day, True, conta="k-ana", cartao=True, fatura="2026-12-10")]
        entry[3]["data"] = "2027-01-09"  # mudou à mão
        del entry[14:16]  # as primeiras parcelas não estão aqui (lidas de uma fatura pela metade)
        for closes, due in ((31, 10), (30, 10), (29, 5), (28, 28), (5, 12), (1, 31)):
            with self.subTest(fecha=closes, vence=due):
                d = base(bancos=self.banks(closes, due), lancamentos=entry)
                self.use(d)
                m = calc.accounts_map(d)
                self.assertEqual(self.js("Object.fromEntries(T.S.d.lancamentos.map(l => [l.id, T.cashDate(l)]))"),
                                 {l["id"]: calc.cash_date(l, m, d).isoformat() for l in entry})

    def test_as_mesmas_somas_nos_dois_lados(self):
        """O saldo e o mês com o estorno, o pago antes de vencer e o salário recebido antes, na tela e no servidor."""
        entry = [rec("s", "Salário", 5000, "2026-11-28", True, pago_em="2026-11-02", categoria="c-salario", descontos=[INSS]),
                wake_alarm("bol", "Boleto", 900, "2026-11-20", True, pago_em="2026-11-02"), wake_alarm("luz", "Luz", 130, "2026-11-25"),
                wake_alarm("c1", "Tênis", 500, "2026-11-03", conta="k-ana", cartao=True), rec("e1", "Estorno", 200, "2026-11-04", conta="k-ana", cartao=True),
                wake_alarm("c2", "Livro", 40, "2026-10-20", True, conta="k-ana", cartao=True, fatura="2026-11-12", pago_em="2026-11-01"),
                rec("e2", "Estorno", 90, "2026-10-21", True, conta="k-ana", cartao=True, fatura="2026-11-12")]
        d = base(bancos=self.banks(5, 12), lancamentos=entry)
        self.use(d)
        today = calc.parse_data("2026-11-02")
        c = calc.box(d, today)
        r = self.js("Object.assign({ saldo: T.cashBalance() }, T.monthSummary('2026-11'))")
        self.assertEqual([round(r[k], 2) for k in ("saldo", "entrou", "saiu", "aEntrar", "aSair")],
                         [c[k] for k in ("saldo", "entrou_mes", "saiu_mes", "a_receber_mes", "a_pagar_mes")])
        self.assertEqual((c["saldo"], c["saiu_mes"], c["a_pagar_mes"]), (5000 - 550 - 900 - 40, 550 + 900 + 40 - 90, 130 + 500 - 200))


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------------------------------------------
MARKET = wake_alarm("l-merc", "Mercado do bairro", 80, "2026-11-01", True, conta="k-verde", categoria="c-mercado")
FREELANCE = rec("l-free", "Freela", 700, "2026-11-03", False, conta="k-verde", categoria="c-salario")


class TestSelect(Box):
    """Caixa › Lançamentos › Selecionar (como no InventarIA, no ResolvIA e no MemorIA)."""

    def start(self):
        self.click('[data-a="lsel-comecar"]')

    def test_alterar_a_categoria_e_a_situacao_de_varios_com_desfazer(self):
        self.box(lancamentos=[BAKERY, MARKET, NET, FREELANCE], recorrencias=[LIGHT])
        self.assertEqual(self.text('.lsum'), "5 lançamentos\nSelecionar", "com o fixo do mês")
        self.start()
        self.assertEqual(self.text('.lsum .sel-n'), "Selecionar")
        self.assertEqual(self.account('.selbar [disabled]'), 2, "Apagar e Alterar só com algum marcado")
        # A marca é o primeiro da linha
        self.assertTrue(self.pg.evaluate("""() => {
            const r = document.querySelector('.entry[data-id="l1"]');
            const m = r.querySelector('.brand-logo'), i = r.querySelector('.home');
            return r.firstElementChild === m && m.getBoundingClientRect().left < i.getBoundingClientRect().left;
        }"""), "a marca na ponta esquerda, antes da inicial")
        self.click('.entry[data-id="l1"]')
        self.assertIsNone(self.sheet(), "selecionando, o toque marca (não abre)")
        self.assertEqual(self.account('.entry.outside[data-id="l-free"]'), 1, "uma seleção é de um tipo só")
        self.click('.entry[data-id="v:r-luz:2026-11"]')
        self.click('.entry[data-id="l-net"]')
        self.assertEqual(self.text('.lsum .sel-n'), "3 selecionados")
        self.assertIn("R$ 262,40", self.text('.lsum'), "a soma dos marcados")
        self.click('[data-a="lsel-alterar"]')
        self.assertEqual(self.sheet(), "Alterar 3 lançamentos")
        self.assertEqual(self.marked_items('[data-a="lt-set"]'), ["Manter", "Manter"], "tudo começa em Manter")
        # Cada escolha com o ícone (as categorias, com a bolinha da cor)
        self.assertEqual(self.js("[...document.querySelectorAll('.page-sheet [data-a=\"lt-set\"]')].filter(b => !b.querySelector('svg, .boleto')).map(b => b.textContent)"), [])
        self.assertEqual(self.account('.page-sheet [data-k="cat"][data-v="c-salario"]'), 0, "só as categorias de despesa")
        self.click('.page-sheet [data-a="lt-set"][data-k="cat"][data-v="c-contas"]')
        self.click('.page-sheet [data-a="lt-set"][data-k="sit"][data-v="pago"]')
        self.click('.page-sheet [data-a="lt-ok"]')
        self.assertEqual(self.notice(), "3 lançamentos alterados")
        ls = {l["id"]: l for l in self.data()["lancamentos"]}
        self.assertEqual((ls["l1"]["categoria"], ls["l-net"]["categoria"], ls["l-net"]["pago"]), ("c-contas", "c-contas", True))
        light_power = next(l for l in ls.values() if l.get("recorrencia") == "r-luz")
        self.assertEqual((light_power["categoria"], light_power["pago"], light_power["competencia"]), ("c-contas", True, "2026-11"), "o fixo do mês é lançado com a mudança")
        self.assertEqual(ls["l-merc"]["categoria"], "c-mercado", "o que não foi marcado fica")
        self.assertEqual(self.account('.lsum.sel'), 0, "depois de alterar, a seleção acaba")
        self.undo()
        ls = {l["id"]: l for l in self.data()["lancamentos"]}
        self.assertEqual((ls["l1"]["categoria"], ls["l-net"]["categoria"], ls["l-net"]["pago"]), ("c-mercado", "c-contas", False))
        self.assertFalse(any(l.get("recorrencia") == "r-luz" for l in ls.values()), "o fixo volta a não estar lançado")

    def test_todos_nenhum_e_o_voltar(self):
        self.box(lancamentos=[BAKERY, MARKET, FREELANCE])
        self.start()
        self.click('[data-a="lsel-todos"]')
        self.assertEqual(self.text('.lsum .sel-n'), "2 selecionados", "Todos: os do tipo do primeiro")
        self.assertIn("Nenhum", self.text('[data-a="lsel-todos"]'))
        self.click('[data-a="lsel-todos"]')
        self.assertEqual(self.text('.lsum .sel-n'), "Selecionar")
        self.click('.entry[data-id="l-free"]')
        self.assertEqual(self.account('.entry.outside'), 2, "marcado um recebimento, as despesas ficam de fora")
        self.go_back()
        self.assertEqual(self.account('.lsum.sel'), 0, "o Voltar do celular sai")
        self.assertEqual(self.account('button.watched[data-a="lanc-pagar"]'), 1, "e voltam os círculos")
        # segurar o dedo começa com ele marcado
        self.pg.dispatch_event('.entry[data-id="l-merc"]', "contextmenu")
        self.assertEqual(self.text('.lsum .sel-n'), "1 selecionado")
        self.click('[data-a="lsel-fim"]')
        self.assertEqual(self.account('.lsum.sel'), 0)
        # dentro da seleção, uma janela e o Voltar fecham só ela
        self.start()
        self.click('.entry[data-id="l1"]')
        self.click('[data-a="lsel-alterar"]')
        self.go_back()
        self.assertEqual((self.sheet(), self.text('.lsum .sel-n')), (None, "1 selecionado"))
        self.go_to("inicio")
        self.go_to("caixa")
        self.assertEqual(self.account('.lsum.sel'), 0, "saindo do Caixa, a seleção acaba")
        self.assertEqual(self.errors, [])

    def test_apagar_varios_com_fixo_e_parcela(self):
        pair = wake_alarm("l-p2", "Sofá", 300, "2026-11-08", False, conta="k-verde", categoria="c-compras", grupo="g-1", parcela="2/3")
        pair3 = wake_alarm("l-p3", "Sofá", 300, "2026-12-08", False, conta="k-verde", categoria="c-compras", grupo="g-1", parcela="3/3")
        self.box(lancamentos=[BAKERY, MARKET, pair, pair3], recorrencias=[LIGHT])
        self.start()
        for i in ("l1", "l-p2", "v:r-luz:2026-11"):
            self.click(f'.entry[data-id="{i}"]')
        self.click('[data-a="lsel-apagar"]')
        self.assertEqual(self.sheet(), "Apagar 3 lançamentos?")
        self.assertIn("R$ 462,50. O fixo sai só deste mês; a parcela, só ela.", self.sheet_text())
        self.click('.dialog-footer [data-a="confirmar"]')
        self.assertEqual(self.notice(), "3 lançamentos apagados")
        ls = self.data()["lancamentos"]
        self.assertEqual(sorted(l["id"] for l in ls if not l.get("pulado")), ["l-merc", "l-p3"], "a outra parcela fica")
        self.assertEqual([(l["recorrencia"], l["competencia"]) for l in ls if l.get("pulado")], [("r-luz", "2026-11")])
        self.assertEqual(len(self.data()["recorrencias"]), 1, "o fixo continua")
        self.undo()
        self.assertEqual(sorted(l["id"] for l in self.data()["lancamentos"]), ["l-merc", "l-p2", "l-p3", "l1"])

    def test_o_mais_com_o_filtro_entradas_abre_um_recebimento(self):
        """O PADROES.md, «O Adicionar sabe onde está»: no Caixa filtrado em Entradas, o + já abre um recebimento."""
        self.box(lancamentos=[BAKERY, FREELANCE], ui={"cxFiltro": "entradas"})
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Novo recebimento")
        self.click('.dialog-header [data-a="fechar"]')
        self.click('[data-a="cx-filtro"][data-v="saidas"]')
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Nova despesa")

    def test_desmarcar_e_apagar_dois_fixos_e_duas_parcelas(self):
        """Um segundo toque desmarca; os fixos (um ainda não lançado, um já lançado) saem só deste mês e as parcelas, só elas."""
        net_recurring = recurring("r-net", "Internet", 99.9, 20, "2026-01", categoria="c-contas")
        net_nov = wake_alarm("l-net-nov", "Internet", 99.9, "2026-11-20", False, recorrencia="r-net", competencia="2026-11", categoria="c-contas")
        p1 = wake_alarm("l-p1", "Sofá", 300, "2026-11-08", False, conta="k-verde", categoria="c-compras", grupo="g-1", parcela="1/3")
        p2 = wake_alarm("l-p2", "Mesa", 200, "2026-11-09", False, conta="k-verde", categoria="c-compras", grupo="g-2", parcela="1/2")
        self.box(lancamentos=[BAKERY, net_nov, p1, p2], recorrencias=[LIGHT, net_recurring])
        self.start()
        self.click('.entry[data-id="l1"]')
        self.assertEqual(self.text('.lsum .sel-n'), "1 selecionado")
        self.click('.entry[data-id="l1"]')
        self.assertEqual(self.text('.lsum .sel-n'), "Selecionar", "o segundo toque desmarca")
        for i in ("v:r-luz:2026-11", "l-net-nov", "l-p1", "l-p2"):
            self.click(f'.entry[data-id="{i}"]')
        self.click('[data-a="lsel-apagar"]')
        self.assertIn("Os fixos saem só deste mês; as parcelas, só elas.", self.sheet_text())
        self.click('.dialog-footer [data-a="confirmar"]')
        self.assertEqual(self.notice(), "4 lançamentos apagados")
        ls = {l["id"]: l for l in self.data()["lancamentos"]}
        self.assertTrue(ls["l-net-nov"]["pulado"], "o fixo já lançado fica pulado")
        self.assertEqual([l["competencia"] for l in ls.values() if l.get("recorrencia") == "r-luz"], ["2026-11"], "a Luz do mês, pulada")
        self.assertNotIn("l-p1", ls)
        self.assertNotIn("l-p2", ls)
        self.assertEqual(self.ids(), ["l1"])

    def test_a_conta_sem_valor_nao_vira_paga(self):
        """A do Paguei já pedia o valor; a de vários de uma vez entrava com R$ 0,00."""
        self.box(lancamentos=[BAKERY, dict(MARKET, pago=False, valor=0)])
        self.start()
        self.click('[data-a="lsel-todos"]')
        self.click('[data-a="lsel-alterar"]')
        self.click('.page-sheet [data-a="lt-set"][data-k="sit"][data-v="pago"]')
        self.click('.page-sheet [data-a="lt-ok"]')
        self.assertEqual(self.notice(), f"{MARKET['descricao']} está sem valor. Coloque o valor antes.")
        self.assertFalse(next(l for l in self.data()["lancamentos"] if l["id"] == MARKET["id"])["pago"])
        self.assertIsNotNone(self.sheet(), "a janela fica, para mudar só a categoria")

    def test_compras_do_cartao_mudam_so_a_categoria(self):
        self.box(lancamentos=[FARM, GAS_STATION])
        self.start()
        self.assertEqual(self.account('button.watched'), 0, "selecionando, sem o Paguei da fatura")
        self.click('.entry.invoice')
        self.click('[data-a="lsel-todos"]')
        self.assertEqual(self.text('.lsum .sel-n'), "2 selecionados", "as compras da fatura aberta")
        self.click('[data-a="lsel-alterar"]')
        self.assertEqual(self.account('.page-sheet [data-k="sit"]'), 0, "no cartão, quem paga é a fatura")
        self.click('.page-sheet [data-a="lt-set"][data-k="cat"][data-v="c-saude"]')
        self.click('.page-sheet [data-a="lt-ok"]')
        self.assertEqual({l["categoria"] for l in self.data()["lancamentos"]}, {"c-saude"})
        self.assertFalse(any(l["pago"] for l in self.data()["lancamentos"]))
        # nada a mudar: fecha sem gravar
        self.start()
        self.click('.entry[data-id="l-farm"]')  # a fatura continua aberta
        self.click('[data-a="lsel-alterar"]')
        self.click('.page-sheet [data-a="lt-ok"]')
        self.assertIsNone(self.sheet())


GAS = wake_alarm("l-gas", "Gás", 60, "2026-11-01", False, conta="k-verde", categoria="c-contas")


class TestGroupBy(Box):
    """Caixa › Lançamentos › Agrupar por, no padrão da família (o dos Consumíveis do InventarIA): Data (os dias, como sempre), Categoria, Conta e
    Situação; cada grupo com o ícone, o nome, quantos e a soma, que fecha pelo título; o título Agrupar por fecha o bloco, com o escolhido ao
    lado; o aparelho lembra."""

    def test_categoria_conta_situacao_e_o_que_fecha(self):
        self.box(lancamentos=[BAKERY, MARKET, NET, FREELANCE, FARM, GAS], recorrencias=[LIGHT])
        self.assertEqual(self.texts('.grouping-seg button'), ["Data", "Categoria", "Conta", "Situação", "Nenhum"], "1.156.0: o Nenhum por último")
        self.assertEqual(self.text('.grouping-seg .on'), "Data")
        self.assertGreater(self.account('.cash-group.day'), 0, "Data: os dias, cada um num grupo que fecha (1.156.0)")
        self.assertEqual(self.account('.cash-group:not(.day)'), 0)
        # Categoria: as compras do cartão saem da fatura, cada uma na sua categoria; a maior soma primeiro
        self.click('[data-a="cx-agrupar"][data-v="categoria"]')
        self.assertEqual(self.account('.cash-group.day'), 0)
        names = self.texts('.cash-group-t b')
        self.assertEqual(names[0], self.js("T.catOf('c-salario').nome"), "a maior soma primeiro (o Freela)")
        self.assertIn(self.js("T.catOf('c-saude').nome"), names, "a farmácia do cartão na categoria dela")
        self.assertEqual(self.account('.entry.invoice'), 0, "sem a fatura")
        farm = '.entry[data-id="l-farm"]'
        self.assertIn("Banco Azul · Ana · cartão", self.text(farm), "a compra solta diz o cartão")
        self.assertEqual(self.account(farm + ' .watched'), 0, "a baixa é a da fatura")
        self.assertEqual(self.account('.entry.sub'), 0)
        accounts = self.js("T.catOf('c-contas').nome")
        g = self.js(f"[...document.querySelectorAll('.cash-group')].findIndex(s => s.querySelector('.cash-group-t b').textContent === {accounts!r})")
        self.assertEqual(self.texts('.cash-group')[g].split("\n")[1:3], ["3 lançamentos", "− R$ 310"], "quantos e a soma")
        self.assertIn("20/11", self.text('.entry[data-id="l-net"]'), "a data na linha, sem o dia em cima")
        # Conta
        self.click('[data-a="cx-agrupar"][data-v="conta"]')
        self.assertEqual(self.texts('.cash-group-t b'), ["Banco Azul · Ana", "Banco Verde · Ana", "Sem conta"])
        self.assertEqual(self.account('.entry.invoice'), 1, "a fatura inteira, na conta do cartão")
        # Situação
        self.click('[data-a="cx-agrupar"][data-v="situacao"]')
        self.assertEqual(self.texts('.cash-group-t b'), ["Atrasados", "A pagar e receber", "Pagos e recebidos"])
        self.assertEqual(self.account('.cash-group:first-of-type .entry'), 1, "o Gás de ontem")
        # um grupo fecha pelo título
        self.click('.cash-group-h[data-v="situacao:pago"]')
        self.assertEqual(self.account('.entry[data-id="l1"]'), 0)
        self.assertEqual(self.js("document.querySelector('.cash-group-h[data-v=\"situacao:pago\"]').getAttribute('aria-expanded')"), "false")
        # o bloco fecha pelo título, com o escolhido ao lado; o aparelho lembra
        self.click('[data-a="agrupar-dobra"][data-v="caixa"]')
        self.assertEqual(self.account('.grouping-seg'), 0)
        self.assertEqual(self.text('.grouping-val'), "· Situação")
        self.assertEqual(self.js("[JSON.parse(localStorage.getItem('gerencia.agrupar')).caixa, JSON.parse(localStorage.getItem('gerencia.agrupar-fechado')).caixa, JSON.parse(localStorage.getItem('gerencia.cx-grupos'))]"),
                         ["situacao", True, ["situacao:pago"]])
        self.click('[data-a="agrupar-dobra"][data-v="caixa"]')
        self.click('.cash-group-h[data-v="situacao:pago"]')
        self.assertEqual(self.account('.entry[data-id="l1"]'), 1)
        # selecionando, o bloco sai; nos grupos, o toque marca
        self.click('[data-a="lsel-comecar"]')
        self.assertEqual(self.account("#grouping-caixa"), 0, "o Agrupar por sai (o Filtros, 1.109.2, também é um .grouping e fica)")
        self.click('.entry[data-id="l1"]')
        self.assertEqual(self.text('.lsum .sel-n'), "1 selecionado")
        self.click('[data-a="lsel-fim"]')
        # A lista sem os dias em cima, a data em cada linha. Num grupo só, Lançamentos, que fecha, com o Abrir tudo ao lado do Procurar
        self.click('[data-a="cx-agrupar"][data-v="nenhum"]')
        self.assertEqual(self.texts('.cash-group-t b'), ["Lançamentos"])
        n = self.account('.cash-group .entry')
        self.assertRegex(self.text('.cash-group-t span'), r"^\d+ lançamentos$", "quantos, como nos outros grupos")
        self.assertIn("20/11", self.text('.entry[data-id="l-net"]'), "a data na linha")
        self.assertEqual(self.account('.entry.invoice'), 1, "a fatura, uma linha só")
        b = '#app .cash-search-line > .fold-all-button'
        self.pg.wait_for_selector(b + ':not([hidden])')
        self.assertEqual(self.pg.get_attribute(b, "title"), "Fechar tudo")
        self.click(b)
        self.pg.wait_for_function("document.querySelectorAll('.cash-group.is-closed').length === 1")
        self.assertEqual(self.account('.entry'), 0, "fechado, sem as linhas")
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('gerencia.cx-grupos'))"), ["nenhum:todos"], "o aparelho lembra")
        self.pg.wait_for_function("document.querySelector('#app .cash-search-line > .fold-all-button').title === 'Abrir tudo'")
        self.click('.cash-group-h[data-v="nenhum:todos"]')
        self.assertEqual(self.account('.cash-group .entry'), n, "o título abre de novo")
        # de volta à Data
        self.click('[data-a="cx-agrupar"][data-v="data"]')
        self.assertGreater(self.account('.cash-group.day'), 0)
        self.assertEqual(self.account('.cash-group:not(.day)'), 0)

    def test_ajuste_sem_categoria_e_categoria_apagada(self):
        """Por Categoria: o ajuste de saldo num grupo dele, o que não tem categoria (ou tem uma que foi apagada) em Sem
        categoria; por Conta, o ajuste sem conta em Sem conta."""
        setting = rec("l-aj", "Ajuste de saldo", 30, "2026-11-01", True, ajuste=True)
        fair = wake_alarm("l-sc", "Feira", 40, "2026-11-01", True, conta="k-verde")
        present = wake_alarm("l-vc", "Presente", 70, "2026-11-01", True, conta="k-verde", categoria="c-que-saiu")
        self.box(lancamentos=[setting, fair, present, BAKERY])
        self.click('[data-a="cx-agrupar"][data-v="categoria"]')
        groups = {t.split("\n")[0]: t for t in self.texts('.cash-group')}
        self.assertIn("Ajuste de saldo", groups)
        self.assertIn("Sem categoria", groups)
        self.assertIn("2 lançamentos", groups["Sem categoria"], "a Feira e o Presente")
        self.click('[data-a="cx-agrupar"][data-v="conta"]')
        self.assertEqual(self.texts('.cash-group-t b'), ["Banco Verde · Ana", "Sem conta"])

    def test_filtros_fecham_com_o_escolhido_ao_lado(self):
        self.box(lancamentos=[BAKERY, FREELANCE])
        self.click('[data-a="cx-filtro"][data-v="entradas"]')
        self.assertEqual(self.ids(), ["l-free"])
        self.click('[data-a="filtros-dobra"][data-v="caixa"]')
        self.assertEqual(self.account('[data-a="cx-filtro"]'), 0, "fechado, sem os botões")
        self.assertIn("Entradas", self.text('#filters-caixa'))
        self.assertEqual(self.ids(), ["l-free"], "o filtro continua valendo")
        self.assertEqual(self.js("JSON.parse(localStorage.getItem('gerencia.filtros-fechado')).caixa"), True, "o aparelho lembra")
        self.click('[data-a="filtros-dobra"][data-v="caixa"]')
        self.assertEqual(self.account('[data-a="cx-filtro"]'), 4)

    def test_por_categoria_a_selecao_vale_nas_compras_do_cartao(self):
        self.box(lancamentos=[FARM, MARKET])
        self.click('[data-a="cx-agrupar"][data-v="categoria"]')
        self.click('[data-a="lsel-comecar"]')
        self.click('[data-a="lsel-todos"]')
        self.assertEqual(self.text('.lsum .sel-n'), "2 selecionados", "a compra do cartão também")


class TestBoxTabsAndSearch(Box):
    """As abas da família (as mesmas das Configurações); o Procurar dos lançamentos com o Fechar tudo ao lado; no Fluxo e no Categorias, os gráficos
    em seções que fecham."""

    def test_abas_iguais_as_das_configuracoes(self):
        self.box(lancamentos=[BAKERY])
        self.assertEqual(self.texts('#app .cx-abas .more-tab-row [role="tab"]'), ["Lançamentos", "Fluxo", "Categorias"])
        self.assertEqual(self.account('#app > .seg [data-a="cx-modo"]'), 0, "sem a barra de escolhas de antes")
        self.assertEqual(self.js("document.querySelector('.cx-abas [aria-selected=\"true\"]').dataset.v"), "lista")
        self.click('[data-a="cx-modo"][data-v="fluxo"]')
        self.assertEqual(self.js("document.querySelector('.cx-abas [aria-selected=\"true\"]').dataset.v"), "fluxo")
        # o mesmo visual das abas das Configurações
        style = "(s => [s.backgroundColor, s.borderTopWidth, s.borderRadius])(getComputedStyle(document.querySelector('.more-tab-row')))"
        box = self.js(style)
        self.go_to_more("config")
        self.assertEqual(self.js(style), box)

    def test_procurar_nos_lancamentos(self):
        self.box(lancamentos=[BAKERY, MARKET, NET, FREELANCE, GAS])
        self.assertEqual(self.js("document.getElementById('cash-q').placeholder"), "Procurar")
        self.assertEqual(self.js("document.getElementById('cash-q').getAttribute('aria-label')"), "Procurar nos lançamentos")
        self.fill_in('#cash-q', 'padaria')
        self.assertEqual(self.ids(), ["l1"], "pela descrição, sem maiúscula")
        self.assertEqual(self.js("document.activeElement && document.activeElement.id"), "cash-q", "o campo continua com o foco")
        self.fill_in('#cash-q', 'gas')
        self.assertEqual(self.ids(), ["l-gas"], "sem acento")
        self.fill_in('#cash-q', '99,90')
        self.assertEqual(self.ids(), ["l-net"], "pelo valor")
        self.fill_in('#cash-q', 'bairro MERCADO')
        self.assertEqual(self.ids(), ["l-merc"], "1.193.1: as palavras em qualquer ordem")
        self.fill_in('#cash-q', self.js("T.catOf('c-mercado').nome").lower())
        self.assertEqual(sorted(self.ids()), ["l-merc", "l1"], "pela categoria")
        self.fill_in('#cash-q', 'zzz')
        self.assertEqual(self.ids(), [])
        self.assertIn("Nada com esse nome em novembro. Tente outra palavra.", self.screen())
        self.click('.cash-search [data-a="cx-busca-limpar"]')
        self.assertEqual(len(self.ids()), 5, "o X limpa")
        # agrupado, o Fechar tudo dos grupos fica ao lado do Procurar, fora da linha do Selecionar
        self.click('[data-a="cx-agrupar"][data-v="categoria"]')
        self.pg.wait_for_function("() => { const b = document.querySelector('#app .cash-search-line > .fold-all-button'); return b && !b.hidden; }")
        self.assertEqual(self.account('.lsum .fold-all-button'), 0)
        self.click('#app .cash-search-line > .fold-all-button')
        self.assertEqual(self.account('.cash-group:not(.is-closed)'), 0, "fecha todos os grupos")
        self.click('#app .cash-search-line > .fold-all-button')
        self.assertEqual(self.account('.cash-group.is-closed'), 0)
        # Os dias são grupos que fecham, com o Abrir tudo e o Fechar tudo ao lado do Procurar
        self.click('[data-a="cx-agrupar"][data-v="data"]')
        self.pg.wait_for_function("() => { const b = document.querySelector('#app .cash-search-line > .fold-all-button'); return b && !b.hidden; }")
        days = self.texts('.cash-group.day .cash-group-t b')
        self.assertEqual(days, sorted(days, key=lambda t: int(t.split(", ")[1].split(" ")[0])), "na ordem dos dias")
        self.click('#app .cash-search-line > .fold-all-button')
        self.assertEqual(self.account('.cash-group.day:not(.is-closed)'), 0, "o Fechar tudo fecha os dias")
        self.assertEqual(self.account('.entry'), 0, "fechados, sem as linhas")
        self.click('#app .cash-search-line > .fold-all-button')
        self.assertEqual(self.account('.cash-group.day.is-closed'), 0)
        # o Esc limpa
        self.fill_in('#cash-q', 'padaria')
        self.pg.locator('#cash-q').press("Escape")
        self.wait()
        self.assertEqual(len(self.ids()), 5)

    def test_1_147_o_procurar_e_os_filtros_no_alto(self):
        top = "(s => { const e = document.querySelector(s); return e ? e.getBoundingClientRect().top : null; })"
        box = "(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })"
        self.box(lancamentos=[BAKERY, MARKET, FREELANCE])
        # no celular, um embaixo do outro: o Procurar, o Filtros, o mês, o Entrou e Saiu, o saldo e a lista
        order = [self.js(f"{top}({s!r})") for s in ('#app .cash-search-line', '#app .card.upper-list', '#app .month-nav', '#app .cash-summary', '#app .cash-balance', '#app .cash-list .entry')]
        self.assertEqual(order, sorted(order), order)
        card, month = self.js(f"{box}('#app .card.upper-list')"), self.js(f"{box}('#app .month-nav')")
        self.assertAlmostEqual(month[1] - card[3], 8, delta=1, msg="o mês, linha sem cartão, 8 px depois do Filtros")
        # sem nada no mês, também
        self.box(ui={"cxMes": "2026-08"}, lancamentos=[BAKERY])
        order = [self.js(f"{top}({s!r})") for s in ('#app .cash-search-line', '#app .card.upper-list', '#app .month-nav', '#app .empty-text')]
        self.assertEqual(order, sorted(order), order)
        # no computador: Procurar, Filtros/Agrupar por, o bloco do mês (tudo numa linha só quando cabe) e a lista abaixo, na largura toda
        self.pg.set_viewport_size({"width": 1280, "height": 900})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.box(lancamentos=[BAKERY, MARKET, FREELANCE])
        search, card = self.js(f"{box}('#app .cash-search-line')"), self.js(f"{box}('#app .card.upper-list')")
        side, item_list = self.js(f"{box}('#app .cash-side')"), self.js(f"{box}('#app .cash-list')")
        month, summary, balance = (self.js(f"{box}({s!r})") for s in ('#app .month-nav', '#app .cash-summary', '#app .cash-balance'))
        self.assertLess(search[3], card[1])
        self.assertAlmostEqual(card[0], side[0], delta=1)
        self.assertAlmostEqual(card[2], side[2], delta=1, msg="o bloco do mês na largura toda, logo abaixo do Filtros")
        self.assertAlmostEqual(card[0], item_list[0], delta=1)
        self.assertAlmostEqual(card[2], item_list[2], delta=1, msg="a lista na largura toda abaixo do bloco do mês")
        self.assertGreaterEqual(side[1], card[3], "o mês logo abaixo do Filtros")
        self.assertGreaterEqual(item_list[1], side[3], "a lista abaixo do mês, resumo e saldo")
        self.assertLess(month[2], summary[0] + 1, "na tela grande, mês à esquerda do Entrou/Saiu/Sobrou")
        self.assertLess(summary[2], balance[0] + 1, "na tela grande, Entrou/Saiu/Sobrou à esquerda do saldo")
        self.assertLess(abs((month[1] + month[3]) / 2 - (balance[1] + balance[3]) / 2), 16, "mês, resumo e saldo alinhados na mesma linha")

    def test_fluxo_e_categorias_em_secoes_que_fecham(self):
        self.box(ui={"cxModo": "fluxo"}, lancamentos=[BAKERY, FREELANCE])
        self.assertEqual(self.texts('#app .cash-sec > .rot .rot-t'), ["Fluxo de caixa mensal", "Saldo em caixa", "Tabela por mês"])
        self.assertEqual(self.js("document.getElementById('cx-tabela-mes').classList.contains('folded')"), True, "a tabela começa fechada")
        dt = '#app .cash-fold-all > .fold-all-button'
        self.pg.wait_for_function(f"() => {{ const b = document.querySelector({dt!r}); return b && !b.hidden; }}")
        # A linha do Abrir tudo antes do Filtros (o padrão dos outros apps)
        self.assertTrue(self.js("document.querySelector('#app .cash-fold-all').compareDocumentPosition(document.querySelector('#app .per-card')) & Node.DOCUMENT_POSITION_FOLLOWING"),
                        "o Abrir tudo acima do Filtros")
        self.click(dt)
        self.assertEqual(self.account('#app .cash-sec:not(.folded)'), 0, "Fechar tudo")
        self.click(dt)
        self.assertEqual(self.account('#app .cash-sec.folded'), 0, "Abrir tudo, também a tabela")
        self.assertEqual(self.account('#ch-flow .pt-net'), 12, "o gráfico desenhado de novo")
        stored_list = "JSON.parse(localStorage.getItem('gerencia.fechadas') || '[]')"
        self.assertIn("+cx-tabela-mes", self.js(stored_list), "a tabela aberta fica guardada")
        self.click('#cx-tabela-mes > .rot')
        self.assertEqual(self.js("document.getElementById('cx-tabela-mes').classList.contains('folded')"), True)
        self.assertNotIn("+cx-tabela-mes", self.js(stored_list))
        self.click('[data-a="cx-modo"][data-v="categorias"]')
        self.assertEqual(self.texts('#app .cash-sec > .rot .rot-t'), ["Gastos por categoria", "Recebimentos por categoria"])
