"""A tela: o número em vermelho ao lado do Agora, os dias sem horas, o Não trabalhei e o aviso já visto. O número sai da mesma lista dos Avisos: o
numero confere os dois em toda leitura.

O relógio fica em 23/12/2026, uma quarta-feira. Dados inventados (Ana, Beto, Banco Azul...)."""
import json
import unittest
from datetime import date, datetime, timedelta

from tests.screen_base import BANKS, WIDTH, base, sync_playwright
from tests.test_screen_colors_and_layout import CONTRAST, _Screens
from services import hourly_salary  # noqa: E402  (a pasta do app entra no caminho pelo tests.base)

SALT = {"id": "r-sal", "tipo": "receita", "descricao": "Salário da Ana", "valor": 8000, "dia": 5, "inicio": "2026-01", "categoria": "c-salario"}
RECEIVED = {"id": "l-sal", "tipo": "receita", "descricao": "Salário da Ana", "valor": 8000, "data": "2026-12-05", "pago": True, "recorrencia": "r-sal", "competencia": "2026-12"}
HOURS = {"corrigir": True, "hora_on": True, "hora_fixo": "r-sal", "hora_valor": 50, "hora_mes": 160}
CDB = {"id": "i1", "nome": "CDB Azul", "tipo": "cdb", "banco": "b-azul", "valor": 10000, "indexador": "cdi_pct", "taxa": 110, "liquidez": "vencimento",
       "data_valor": "2026-12-20", "titular": "meu"}


def throw_entry(day, h=8):
    return {"id": "h-" + day, "data": day, "horas": h}


def wake_alarm(id, description, data, **more):
    return dict({"id": id, "tipo": "despesa", "descricao": description, "valor": 100, "data": data, "pago": False, "conta": "k-verde"}, **more)


def with_hours(*days, aj=None, **more):
    """A Ana recebeu o salário de dezembro: só os dias de dezembro contam."""
    d = dict(bancos=BANKS, recorrencias=[dict(SALT)], lancamentos=[dict(RECEIVED)], horas=[throw_entry(x) if isinstance(x, str) else x for x in days], ajustes=dict(HOURS, **(aj or {})))
    d.update(more)
    return base(**d)


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class _Number(_Screens):
    def setUp(self):
        super().setUp()
        self.clock("2026-12-23T10:00")
        self.js("(T.SEEING.clear(), T.S.emails = undefined, true)")
        self.addCleanup(lambda: self.js("(T.S.emails = undefined, true)"))

    def clock(self, when):
        self.pg.clock.set_fixed_time(when + ":00-03:00")
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))

    def rows(self):
        """{o título de cada aviso: quanto ele soma no número}."""
        return dict(self.js("T.noticesNow().map(x => [/<b>(.*?)<\\/b>/.exec(x.html)[1], x.n])"))

    def number(self):
        """O número que aparece: o mesmo no menu do lado, na barra de baixo e na soma das linhas dos Avisos (0: não aparece)."""
        low, side, speeches, how_many, total = self.js("""(() => { const b = s => document.querySelector(s + ' :is(.in, .side-nav) > [data-v="inicio"]'), n = s => { const e = b(s).querySelector('.side-badge'); return e ? e.textContent : ''; };
          return [n('#nav'), n('#sidebar'), [b('#nav').getAttribute('aria-label'), b('#sidebar').getAttribute('aria-label')], document.querySelectorAll('.side-badge').length, T.noticesNow().reduce((a, x) => a + x.n, 0)]; })()""")
        speech = None if not total else "Agora: 1 item precisa de atenção" if total == 1 else f"Agora: {total} itens precisam de atenção"
        self.assertEqual((low, side, speeches, how_many), ("99+" if total > 99 else str(total or ""),) * 2 + ([speech, speech], 2 if total else 0))
        return total

    def kept(self, k):
        return self.data()["ajustes"][k]

    def dialog(self, *days, **more):
        self.open_(with_hours(*days, **more))
        self.click('#app .notices [data-a="horas-dias"]')
        self.assertEqual(self.sheet(), "Dias sem horas")

    def days(self):
        return self.texts("#sheets .hours-day > b")


class TestWhatCounts(_Number):
    """Cada parcela da conta."""

    def test_sem_nada_a_fazer_sem_numero(self):
        self.open_(base())
        self.assertEqual(self.number(), 0, "o app vazio")
        self.open_(base(bancos=BANKS, investimentos=[CDB], lancamentos=[wake_alarm("a", "Água", "2026-12-20", pago=True), wake_alarm("b", "Internet", "2026-12-28")]))
        self.assertEqual((self.number(), self.rows()), (0, {"Vence nos próximos 5 dias": 0}), "a dos próximos dias está nos Avisos, sem contar")
        self.assertEqual(self.js("(() => { const d = T.S.d; T.S.d = null; try { return [T.numberNow(), T.noticesNow()]; } finally { T.S.d = d; } })()"), [0, []], "antes de os dados chegarem")

    def test_as_contas_e_as_faturas(self):
        card = dict(conta="k-ana", cartao=True)  # fecha no dia 5 e vence no dia 12
        self.open_(base(bancos=BANKS, recorrencias=[{"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": 200, "dia": 23, "inicio": "2026-12"}], lancamentos=[
            wake_alarm("a", "Gás", "2026-12-20"), wake_alarm("b", "Gás", "2026-12-10"), wake_alarm("c", "Tênis", "2026-12-01", **card), wake_alarm("d", "Livro", "2026-12-02", **card),
            wake_alarm("e", "Água", "2026-12-23"), wake_alarm("f", "Internet", "2026-12-28"), wake_alarm("g", "Dentista", "2026-12-29"), wake_alarm("h", "Mercado", "2026-12-15", pago=True),
            dict(wake_alarm("i", "Freela", "2026-12-15"), tipo="receita")]))
        self.assertEqual(self.rows(), {"2 contas atrasadas": 2, "2 contas vencem hoje": 2, "Vence nos próximos 5 dias": 0}, "uma por nome: o Gás dos dois meses e a fatura das duas compras")
        self.assertEqual(self.number(), 4)
        self.assertEqual(self.texts("#app .notices .op-t span")[1:], ["Água, Luz", "Internet"], "hoje, e até 28/12")
        self.assertEqual(self.texts("#app .notices .op-n"), ["R$ 400", "R$ 300", "R$ 100"])
        self.js("T.persist(d => { for (const x of d.lancamentos) if (['a', 'b', 'e'].includes(x.id)) x.pago = true; }, 'Pago')")
        self.wait()
        self.assertEqual((self.rows(), self.number()), ({"Uma conta atrasada": 1, "Uma conta vence hoje": 1, "Vence nos próximos 5 dias": 0}, 2), "pagou: o número desce na hora")

    def test_as_faturas_que_chegam_para_conferir(self):
        self.open_(base(bancos=BANKS, lancamentos=[wake_alarm("a", "Água", "2026-12-20", pago=True)], ajustes={"email": True, "correria": True}))
        item = lambda n, state, **m: dict({"id": f"e{n}", "estado": state, "de": f"Banco {n}", "endereco": "f@banco.test", "origem": "email", "resultado": {"lancamentos": [{"tipo": "despesa", "valor": 10}]}}, **m)
        self.js("(T.S.emails = { itens: a }, T.render(), true)", [item(1, "conferir"), item(2, "senha"), item(3, "erro"), item(4, "lendo"), item(5, "feito"), item(6, "conferir", origem="whatsapp", de="Beto")])
        self.assertEqual(self.rows(), {"Fatura Banco 1": 1, "Fatura Banco 2": 1, "Fatura Banco 3": 1, "Fatura Banco 4": 0, "Enviado por Beto": 1}, "a que a IA ainda lê aparece, sem contar")
        self.assertEqual(self.number(), 4)
        self.js("(T.S.d.ajustes.email = false, T.render(), true)")
        self.assertEqual((self.rows(), self.number()), ({"Enviado por Beto": 1}, 1), "as Faturas por e-mail desligadas")
        self.js("(T.S.d.ajustes.email = true, T.S.emails = { itens: a }, T.render(), true)", [item(n, "conferir") for n in range(1, 121)])
        self.assertEqual(self.number(), 120)
        self.assertEqual(self.text("#nav .side-badge"), "99+")

    def test_os_investimentos_e_os_indices(self):
        inv = lambda n, **m: dict(CDB, id=f"i{n}", nome=f"CDB {n}", **m)
        self.open_(base(bancos=BANKS, investimentos=[inv(1, vencimento="2026-12-10"), inv(2, vencimento="2026-12-23"), inv(3, vencimento="2026-12-23"), inv(4, vencimento="2026-12-24"),
                                                      inv(5, vencimento="2026-12-25"), inv(6, data_valor="2026-09-01"), inv(7, data_valor="2026-09-01"), inv(8, data_valor="2026-01-01", indexador="parado")]))
        self.assertEqual(self.rows(), {"Um investimento venceu": 1, "Vencem hoje": 2, "Vence amanhã": 0, "Atualize os valores": 2}, "o de amanhã avisa, sem contar; o de daqui a dois dias nem aparece")
        self.assertEqual(self.number(), 5)
        self.assertEqual(self.texts("#app .notices .op-t span"), ["CDB 1", "CDB 2, CDB 3 · decida para onde vai o dinheiro", "CDB 4 · decida para onde vai o dinheiro", "2 investimentos estão sem atualizar há mais de 2 meses"],
                         "todos os do dia (aparecia só o primeiro)")
        self.js("(Object.assign(T.S.d.indices, { fonte: 'bcb', auto: true, atualizado_em: '2026-12-15T08:00:00-03:00' }), T.render(), true)")
        self.assertEqual((self.rows()["Índices sem atualizar"], self.number()), (1, 6))

    def test_o_cartao_escondido_e_o_recurso_desligado(self):
        d = with_hours("2026-12-18", lancamentos=[dict(RECEIVED), wake_alarm("a", "Gás", "2026-12-20")])
        self.open_(d)
        self.assertEqual(self.rows(), {"Uma conta atrasada": 1, "2 dias sem horas": 2})
        self.assertEqual(self.number(), 3)
        self.js("(T.S.d.ajustes.agora_ocultos = ['horas'], T.render(), true)")
        self.assertEqual(self.number(), 3, "o cartão das horas escondido não tira a linha, que é dos Avisos")
        self.js("(T.S.d.ajustes.agora_ocultos = ['avisos'], T.render(), true)")
        self.assertEqual((self.js("T.numberNow()"), self.account(".side-badge"), self.account("#app .notices"), self.pg.get_attribute('#nav [data-v="inicio"]', "aria-label")), (0, 0, 0, None), "os Avisos escondidos: nenhum número")
        self.js("(T.S.d.ajustes.agora_ocultos = [], T.S.d.ajustes.hora_on = false, T.render(), true)")
        self.assertEqual((self.rows(), self.number()), ({"Uma conta atrasada": 1}, 1), "sem o Salário por hora")

    def test_so_o_agora_tem_o_numero(self):
        """O Caixa continua sem o dele."""
        self.open_(base(bancos=BANKS, lancamentos=[wake_alarm("a", "Gás", "2026-12-20")]))
        for tab in ("inicio", "caixa", "investimentos", "mais"):
            self.go_to(tab)
            self.assertEqual(self.number(), 1, tab)
            self.assertEqual(self.js("[...document.querySelectorAll('.side-badge')].map(e => e.closest('[data-v]').dataset.v)"), ["inicio"] * 2, "em qualquer tela, só no Agora")

    def test_muda_sozinho(self):
        """Passou o horário do aviso das horas, virou o dia: o número acompanha, sem recarregar."""
        self.clock("2026-12-22T17:59")
        self.open_(with_hours("2026-12-21", aj={"hora_aviso": True, "hora_aviso_hora": "18:00"}))
        self.assertEqual(self.number(), 0)
        self.clock("2026-12-22T18:00")
        self.js("(T.checkNumber(), true)")
        self.assertEqual((self.number(), self.text("#app .notices .op-t")), (1, "1 dia sem horas\nter., 22/12"), "no Agora, a linha chega junto")
        self.clock("2026-12-23T18:00")
        self.js("(T.openEntry(null, { tipo: 'despesa' }), true)")
        self.fill_in("#lf-desc", "Padaria")
        self.pg.evaluate("window.dispatchEvent(new Event('focus'))")
        self.assertEqual((self.number(), self.pg.input_value("#lf-desc")), (2, "Padaria"), "com uma janela aberta, só o número muda")


class TestAlreadyWatched(_Number):
    """A promoção, as milhas e o benefício para usar não têm o que resolver no app: contam até a pessoa abrir os Benefícios."""
    ASSETS = [{"id": "bn-vip", "nome": "Sala VIP", "tipo": "contagem", "total": 2, "renova": "mes", "desde": "2026-01-01", "usos": []},
            {"id": "bn-mi", "nome": "Voa Mais", "tipo": "milhas", "pessoa": "Ana", "saldo": 9000, "atualizado": "2026-12-01", "vencem": [{"qtd": 1000, "data": "2027-01-15"}], "usos": []},
            {"id": "bn-seg", "nome": "Seguro", "tipo": "vantagem", "origem": "conta:apagada"}]

    def promo(self, n, name="Som Azul", price=19.9):
        return {"id": f"promo:som:{n}", "nome": name, "plano": "Família", "preco": price, "visto": "2026-12-21", "url": "https://som.test"}

    def home_asset(self, promotions=None, **aj):
        self.open_(base(bancos=BANKS, lancamentos=[wake_alarm("a", "Água", "2026-12-20", pago=True)], beneficios=json.loads(json.dumps(self.ASSETS)), ajustes=dict({"oportunidades": True}, **aj)),
                   promos={"ligado": True, "promocoes": promotions if promotions is not None else [self.promo(1), dict(self.promo(2), plano="Anual")], "servicos": []})

    def test_contam_ate_abrir_os_beneficios(self):
        self.home_asset()
        every_one = {"Assinatura em promoção": 1, "Milhas que vencem": 1, "Benefício para usar": 1, "Benefício que vai parar": 1}
        self.assertEqual((self.rows(), self.number()), (every_one, 4), "os dois planos da mesma assinatura são uma só")
        self.assertEqual(self.kept("avisos_vistos"), [], "ver o Agora não é abrir")
        self.js("(document.getElementById('toast').classList.remove('on'), true)")
        self.click('#app .notices .op:has-text("Assinatura em promoção")')
        self.assertEqual(self.js("T.moreSection()"), "beneficios")
        self.assertEqual(sorted(self.kept("avisos_vistos")), ["milhas:bn-mi:2027-01-15", "promo:som:1", "promo:som:2", "usar:bn-vip:2026-12-31"], "guardado no servidor: vale em todos os aparelhos")
        self.assertIsNone(self.notice(), "sem aviso na tela: ninguém pediu para salvar")
        self.assertEqual(self.number(), 1, "o que vai parar conta até ser resolvido")
        self.go_to("inicio")
        self.assertEqual(self.rows(), {**{k: 0 for k in every_one}, "Benefício que vai parar": 1}, "continuam na lista")
        rev = self.data()["rev"]
        self.go_to_more("beneficios")
        self.assertEqual(self.data()["rev"], rev, "visto não grava de novo")

    def test_voltam_a_contar_quando_mudam(self):
        self.home_asset()
        self.go_to_more("beneficios")
        self.go_to("inicio")
        self.assertEqual(self.number(), 1)
        self.js("(T.S.promos.promocoes[0] = a, T.render(), true)", dict(self.promo(9), preco=17.9))
        self.assertEqual((self.rows()["Assinatura em promoção"], self.number()), (1, 2), "o preço mudou: é outra promoção")
        self.js("(T.S.d.beneficios.find(b => b.id === 'bn-mi').vencem = [{ qtd: 500, data: '2027-01-20' }], T.render(), true)")
        self.assertEqual((self.rows()["Milhas que vencem"], self.number()), (1, 3), "outra data")
        self.clock("2027-01-02T10:00")
        self.js("(T.S.promos.promocoes = [], T.render(), true)")
        self.assertEqual((self.rows()["Benefício para usar"], self.number()), (1, 3), "o de janeiro é outro para usar")
        self.go_to_more("beneficios")
        self.assertEqual(self.number(), 1)

    def test_dois_iguais_cada_um_conta_um(self):
        self.home_asset(promotions=[self.promo(1), self.promo(5, "Tela Verde", 29.9)])
        self.js("(T.S.d.beneficios.push(Object.assign(T.clone(T.S.d.beneficios[0]), { id: 'bn-2', nome: 'Lavagem' })), T.render(), true)")
        self.assertEqual(self.rows(), {"2 assinaturas em promoção": 2, "Milhas que vencem": 1, "2 benefícios para usar": 2, "Benefício que vai parar": 1})
        self.assertEqual(self.number(), 6)

    def test_as_oportunidades_desligadas(self):
        self.home_asset(oportunidades=False)
        self.assertNotIn("Assinatura em promoção", self.rows())
        self.assertEqual(self.number(), 3)

    def test_sem_conexao_nao_avisa_e_tenta_de_novo(self):
        self.home_asset()
        self.js("(document.getElementById('toast').classList.remove('on'), window.__save = T.api.save, window.__n = 0, T.api.save = () => { window.__n++; return Promise.reject(new Error('sem conexão')); }, true)")
        self.addCleanup(lambda: self.js("(window.__save && (T.api.save = window.__save), true)"))
        self.go_to_more("beneficios")
        self.assertIsNone(self.notice(), "a pessoa não pediu para salvar nada")
        self.js("(T.render(), T.render(), true)")
        self.wait()
        self.assertEqual((self.js("window.__n"), self.number()), (1, 4), "não insiste a cada desenho")
        self.js("(T.api.save = window.__save, true)")
        self.clock("2026-12-23T10:02")
        self.js("(T.render(), true)")
        self.wait()
        self.assertEqual((len(self.kept("avisos_vistos")), self.number()), (4, 1), "depois de um minuto, sim")

    def test_a_gravacao_calada_nao_mexe_na_tela(self):
        """Só o número muda: a lista não é trocada embaixo do dedo, e as dicas não são pedidas de novo."""
        self.home_asset()
        r = self.js("""(async () => { const save = T.api.save; let solta; T.api.save = c => new Promise(ok => { solta = () => ok(save(c)); });
          T.S.ui.tab = 'mais'; T.S.ui.maisTela = 'beneficios'; T.render(); await new Promise(r => setTimeout(r, 20));
          const no = document.querySelector('#app').firstElementChild, dicas = T.tipsSchedule; T.api.save = save; solta(); await T.queue;
          return [no.isConnected, T.tipsSchedule === dicas, T.S.d.ajustes.avisos_vistos.length]; })()""")
        self.assertEqual(r, [True, True, 4])
        self.assertEqual(self.number(), 1)

    def test_o_outro_aparelho_gravou_antes(self):
        self.home_asset()
        self._raw("(async () => { const d = await T.api.state(); d.ajustes.avisos_vistos = ['promo:som:1', 'usar:outro:2026-12-31']; d.ajustes.hora_mes = 170; await T.api.save(d); return true; })()")
        self.go_to_more("beneficios")
        self.assertEqual(sorted(self.kept("avisos_vistos")), ["milhas:bn-mi:2027-01-15", "promo:som:1", "promo:som:2", "usar:bn-vip:2026-12-31", "usar:outro:2026-12-31"])
        self.assertEqual(self.kept("hora_mes"), 170, "e o que ele mudou fica")
        self.assertEqual(self.number(), 1)


class TestDaysWithoutHours(_Number):
    def test_a_mesma_conta_do_servidor(self):
        """O days_without_time do app.js e o days_without_time do hourly_salary.py, nas viradas, nos feriados e com o salário recebido ou não."""
        is_open = dict(lancamentos=[])
        homes = [with_hours("2026-12-01", "2026-12-03"), with_hours("2026-10-29", **is_open), with_hours("2026-11-25", throw_entry("2026-11-30", 160), "2026-12-02", **is_open),
                 with_hours("2027-02-01", "2027-02-10", **is_open), with_hours("2028-02-22", **is_open), with_hours("2036-02-20", **is_open), with_hours(),
                 with_hours("2026-12-01", aj={"hora_folgas": ["2026-12-02", "2026-12-24", "2027-01-04", "torto", 7]}), with_hours("2026-12-01", aj={"hora_valor": 0}),
                 with_hours("2026-12-01", aj={"hora_fixo": "r-nada"}), with_hours("2026-12-01", aj={"hora_on": False}),
                 with_hours("2026-11-10", lancamentos=[dict(RECEIVED, pago=False, pulado=True)]), with_hours("2026-11-10", recorrencias=[dict(SALT, fim="2026-11")], **is_open)]
        point_list = [date(2026, 11, 2), date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 23), date(2026, 12, 26), date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 5),
                  date(2027, 2, 28), date(2027, 3, 1), date(2028, 2, 29), date(2028, 3, 1), date(2036, 2, 29), date(2036, 3, 1)]
        did_find = 0
        for n, d in enumerate(homes):
            self.use(d)
            screen = self.js("a.map(([y, m, x]) => T.daysWithoutTime(new Date(y, m - 1, x, 10, 0)))", [[p.year, p.month, p.day] for p in point_list])
            serv = [hourly_salary.days_without_time(d, p) for p in point_list]
            did_find += sum(map(len, serv))
            self.assertEqual(screen, serv, f"casa {n}")
        self.assertGreater(did_find, 100, "a comparação tem o que comparar")

    def test_o_fim_de_semana_e_o_feriado_ficam_de_fora(self):
        self.clock("2026-12-29T10:00")
        self.open_(with_hours("2026-12-23"))
        self.assertEqual((self.js("T.daysWithoutTime()"), self.number()), (["2026-12-24", "2026-12-28"], 2), "25/12 é o Natal; 26 e 27, o fim de semana")

    def test_hoje_so_depois_do_horario_do_aviso(self):
        self.use(with_hours("2026-12-21", "2026-12-22", aj={"hora_aviso": True, "hora_aviso_hora": "18:30"}))
        at = lambda day, h, m: self.js("T.daysWithoutTime(new Date(2026, 11, a[0], a[1], a[2]))", [day, h, m])
        self.assertEqual((at(23, 18, 29), at(23, 18, 30), at(23, 23, 59)), ([], ["2026-12-23"], ["2026-12-23"]))
        self.assertEqual(at(25, 19, 0), ["2026-12-23", "2026-12-24"], "o feriado de hoje não entra")
        self.js("(T.S.d.horas.push({ id: 'x', data: '2026-12-23', horas: 4 }), true)")
        self.assertEqual(at(23, 19, 0), [], "já lançou hoje")
        self.js("(T.S.d.horas.pop(), T.S.d.ajustes.hora_aviso_dias = [1, 2], true)")
        self.assertEqual(at(23, 19, 0), [], "quarta não é dia do aviso")
        self.js("(T.S.d.ajustes.hora_aviso_dias = [1, 2, 3], T.S.d.ajustes.hora_aviso = false, true)")
        self.assertEqual(at(23, 19, 0), [], "o aviso desligado")
        self.js("(Object.assign(T.S.d.ajustes, { hora_aviso: true, hora_folgas: ['2026-12-23'] }), true)")
        self.assertEqual(at(23, 19, 0), [], "hoje não trabalhou")

    def test_a_linha_dos_avisos(self):
        self.open_(with_hours("2026-12-21"))
        self.assertEqual(self.text('#app .notices [data-a="horas-dias"] .op-t'), "1 dia sem horas\nter., 22/12")
        self.open_(with_hours("2026-12-10"))
        self.assertEqual(self.text('#app .notices [data-a="horas-dias"] .op-t'), "8 dias sem horas\nsex., 11/12 · seg., 14/12 · ter., 15/12 · qua., 16/12 · qui., 17/12 · mais 3")
        self.assertEqual(self.number(), 8, "cada dia conta um")

    def test_lancar_naquele_dia(self):
        self.dialog("2026-12-18")
        self.assertEqual(self.days(), ["Seg, 21 de dez", "Ter, 22 de dez"])
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .hours-day .btn')].map(b => b.getAttribute('aria-label'))"),
                         ["Lançar: seg., 21/12", "Não trabalhei: seg., 21/12", "Lançar: ter., 22/12", "Não trabalhei: ter., 22/12"], "o leitor de tela ouve o dia")
        self.click('#sheets .hours-day [data-a="horas-nova"]')
        self.assertEqual((self.sheet(), self.js("T.HF.data"), self.levels_list()), ("Lançar horas", "2026-12-21", 2), "já no dia tocado")
        self.go_back()
        self.assertEqual((self.sheet(), self.levels_list()), ("Dias sem horas", 1), "o Voltar volta para os dias")
        self.click('#sheets .hours-day [data-a="horas-nova"]')
        self.type_in("#hf-hours", "8")
        self.click('[data-a="horas-salvar"]:not([data-mais])')
        self.assertEqual((self.sheet(), self.days(), self.number()), ("Dias sem horas", ["Ter, 22 de dez"], 1), "salvo, falta o outro")
        self.click('#sheets .hours-day [data-a="horas-nova"]')
        self.type_in("#hf-hours", "7,5")
        self.click('[data-a="horas-salvar"]:not([data-mais])')
        self.assertEqual((self.sheet(), self.levels_list(), self.number(), self.account("#app .notices")), (None, 0, 0, 0), "lançou o último: as duas janelas fecham e o número some")
        self.assertEqual([(x["data"], x["horas"]) for x in self.data()["horas"]], [("2026-12-18", 8), ("2026-12-21", 8), ("2026-12-22", 7.5)])

    def test_nao_trabalhei_e_o_desfazer(self):
        self.dialog("2026-12-17")
        before = self.js("[T.hoursState().previsao, T.hoursState().projetado, T.S.d.recorrencias[0].valor]")
        self.click('#sheets .hours-day [data-a="horas-folga"]')
        self.assertEqual((self.notice(), self.days(), self.number(), self.kept("hora_folgas")), ("Não trabalhei em 18/12", ["Seg, 21 de dez", "Ter, 22 de dez"], 2, ["2026-12-18"]))
        self.assertEqual(self.js("[T.hoursState().previsao, T.hoursState().projetado, T.S.d.recorrencias[0].valor]"), before, "a folga não muda a previsão nem o salário")
        self.click("#toast .toast-a")
        self.assertEqual((self.notice(), self.days(), self.number(), self.kept("hora_folgas")), ("Desfeito", ["Sex, 18 de dez", "Seg, 21 de dez", "Ter, 22 de dez"], 3, []))
        self.assertEqual(self.text("#sheets .dialog-footer .btn"), "Não trabalhei nos 3 dias")
        self.click('#sheets .dialog-footer [data-a="horas-folga"]')
        self.assertEqual((self.sheet(), self.notice(), self.number(), len(self.kept("hora_folgas"))), (None, "Não trabalhei em 3 dias", 0, 3), "não sobrou nenhum: a janela fecha")
        self.click("#toast .toast-a")
        self.assertEqual((self.number(), self.kept("hora_folgas")), (3, []), "o Desfazer volta os três")

    def test_com_um_dia_so_sem_o_botao_de_todos(self):
        self.dialog("2026-12-21")
        self.assertEqual((self.days(), self.account("#sheets .dialog-footer .btn")), (["Ter, 22 de dez"], 0))
        self.js("(T.S.d.horas.push({ id: 'x', data: '2026-12-22', horas: 8 }), T.renderSheet(), true)")
        self.assertEqual(self.text("#sheets .dialog-body"), "Nenhum dia sem horas.", "lançado em outro aparelho com a janela aberta")

    def test_o_desfazer_so_tira_o_que_marcou(self):
        """A folga de antes e a que o outro aparelho marcou no meio continuam."""
        self.dialog("2026-12-17", aj={"hora_folgas": ["2026-12-10"]})
        self.click('#sheets .hours-day [data-a="horas-folga"]')
        self._raw("(async () => { const d = await T.api.state(); d.ajustes.hora_folgas.push('2026-12-22'); await T.api.save(d); return true; })()")
        self.click("#toast .toast-a")
        self.assertEqual((self.kept("hora_folgas"), self.days()), (["2026-12-10", "2026-12-22"], ["Sex, 18 de dez", "Seg, 21 de dez"]))

    def test_a_folga_no_ver_horas(self):
        self.open_(with_hours("2026-12-17", "2026-12-21", aj={"hora_folgas": ["2026-12-18", "2026-12-21", "2026-11-27"]}))
        self.assertEqual(self.number(), 1)
        self.click('#horas [data-a="horas-ver"]')
        self.assertEqual([x.replace("\n", " ") for x in self.texts("#sheets .hours-view-list > .op")], ["Seg, 21 de dez 8 h", "Sex, 18 de dez Não trabalhei Desfazer", "Qui, 17 de dez 8 h"],
                         "no meio das horas, pela data; o dia com horas mostra as horas")
        self.assertEqual(self.pg.get_attribute('#sheets [data-a="horas-folga-tirar"]', "aria-label"), "Desfazer: sex., 18/12")
        self.click('#sheets [data-a="horas-folga-tirar"]')
        self.assertEqual((self.notice(), self.account('#sheets [data-a="horas-folga-tirar"]'), self.kept("hora_folgas"), self.number()), ("Desfeito", 0, ["2026-11-27", "2026-12-21"], 2))
        self.click('#sheets [data-a="hv-mes"][data-v="-1"]')
        self.assertEqual(self.text("#sheets .dialog-body > .note-text"), "Nenhuma hora lançada em novembro.")
        self.assertEqual(self.texts("#sheets .hours-view-list .op-t"), ["Sex, 27 de nov\nNão trabalhei"], "o mês sem horas mostra a folga")

    def test_as_listas_limpas(self):
        """O normalizar da tela limpa como o do servidor (tests/test_hours.py)."""
        r = self.js("(() => { const d = T.normalize({ ajustes: a }); return [d.ajustes.hora_folgas, d.ajustes.avisos_vistos]; })()",
                    {"hora_folgas": ["2026-12-22", "2026-12-21", "2026-12-22", "2026-02-30", "x", 7, None], "avisos_vistos": ["b", "a", "b", "", 5, "x" * 161]})
        self.assertEqual(r, [["2026-12-21", "2026-12-22"], ["b", "a"]])
        self.assertEqual(self.js("(() => { const d = T.normalize({ ajustes: { hora_folgas: 'x', avisos_vistos: null } }); return [d.ajustes.hora_folgas, d.ajustes.avisos_vistos]; })()"), [[], []])
        day = datetime(2024, 1, 1)
        many_list = [(day + timedelta(days=n)).strftime("%Y-%m-%d") for n in range(450)]
        self.assertEqual(self.js("T.clearDaysOff(a)", many_list), hourly_salary.clear_days_off(many_list))
        self.assertEqual(self.js("(l => [l.length, l[0]])(T.clearSeen(a))", [f"k{n}" for n in range(130)]), [100, "k30"])


class TestMeasures(_Number):
    def test_o_numero(self):
        """22 px de largura mínima, 20 de altura, cantos 11, 600 13 px: o do ResolvIA. A letra dá para ler nos dois temas."""
        self.open_(with_hours("2026-12-18"))
        for theme_name in ("claro", "escuro"):
            self.theme_name(theme_name)
            for w, where in ((390, "#nav"), (320, "#nav"), (1280, "#sidebar"), (1000, "#sidebar")):
                with self.subTest(tema=theme_name, largura=w):
                    self.width(w)
                    r = self.js("""(() => { const e = document.querySelector(a + ' .side-badge'), b = e.closest('button'), c = getComputedStyle(e), x = e.getBoundingClientRect(), y = b.getBoundingClientRect(), i = b.querySelector('svg').getBoundingClientRect();
                      const s = document.createRange(), t = [...b.childNodes].find(n => n.nodeType === 3 && n.textContent.trim()) || b.querySelector('span:not(.side-badge)'); s.selectNodeContents(t); const z = s.getBoundingClientRect();
                      return { alto: x.height, largo: x.width, canto: c.borderTopLeftRadius, letra: [c.fontSize, c.fontWeight, c.fontVariantNumeric], dentro: x.left >= y.left && x.right <= y.right && x.top >= y.top, livre: x.bottom <= z.top || x.left >= z.right,
                               meio: Math.abs((x.top + x.bottom) / 2 - (y.top + y.bottom) / 2), icone: x.left - i.left }; })()""", where)
                    self.assertEqual((r["alto"], r["largo"], r["canto"], r["letra"], r["dentro"], r["livre"]), (20, 22, "11px", ["13px", "600", "tabular-nums"], True, True), "não cobre o nome")
                    if where == "#sidebar":
                        self.assertLessEqual(r["meio"], 1, "no meio da linha")
                    else:
                        self.assertGreater(r["icone"], 8, "o relógio continua aparecendo")
                    self.assertEqual(self.pg.evaluate(CONTRAST, where + " .side-badge"), [])

    def test_99_mais_cabe(self):
        self.open_(base(bancos=BANKS, lancamentos=[wake_alarm(f"a{n}", f"Conta {n}", "2026-12-20") for n in range(101)]))
        self.assertEqual(self.number(), 101)
        for w, where, limit in ((320, "#nav", '#nav [data-v="caixa"] svg'), (1000, "#sidebar", "#sidebar")):
            self.width(w)
            r = self.js("(() => { const e = document.querySelector(a[0] + ' .side-badge'), x = e.getBoundingClientRect(), y = document.querySelector(a[1]).getBoundingClientRect(); return [(a[0] === '#nav' ? y.left : y.right) - x.right > 6, x.height, e.scrollWidth <= e.clientWidth + 1]; })()", [where, limit])
            self.assertEqual(r, [True, 20, True], f"{w}: longe do ícone do Caixa, e inteiro")

    def test_a_janela_dos_dias(self):
        self.dialog("2026-12-17")
        for theme_name in ("claro", "escuro"):
            self.theme_name(theme_name)
            for w in (320, 390, 1000, 1280):
                with self.subTest(tema=theme_name, largura=w):
                    self.width(w)
                    self.assertEqual(self.pg.evaluate(WIDTH), {"passa": False, "fora": [], "cortados": []})
                    self.assertEqual(self.pg.evaluate(CONTRAST, "#sheets .page-sheet *"), [])
                    r = self.js("""(() => { const q = s => [...document.querySelectorAll(s)], R = e => e.getBoundingClientRect(), d = q('#sheets .hours-day'), t = R(d[0].querySelector('b')), b = R(d[0].querySelector('.btn')), j = R(document.querySelector('#sheets .dialog-body')), p = R(document.querySelector('#sheets .dialog-footer .btn'));
                      return { altos: [...new Set(q('#sheets .hours-day .btn, #sheets .dialog-footer .btn').map(e => Math.round(R(e).height)))], larguras: [...new Set(q('#sheets .hours-day .btn').map(e => Math.round(R(e).width)))].length, vao: Math.round(b.top - t.bottom), lado: b.top < t.bottom,
                               linhas: d.map(e => parseFloat(getComputedStyle(e).borderBottomWidth) > 0), letra: q('#sheets .hours-day .btn, #sheets .dialog-footer .btn').map(e => { const c = getComputedStyle(e); return [c.fontSize, c.fontWeight, c.borderTopWidth].join(' '); }).filter((x, i, l) => l.indexOf(x) === i),
                               pe: Math.round(j.width - p.width) }; })()""")
                    self.assertEqual((r["altos"], r["larguras"], r["linhas"], r["letra"]), ([50], 1, [True, True, False], ["15px 500 1px"]), "os botões do Ver backups; a linha entre os dias, sem a do fim")
                    self.assertEqual(r["lado"], w >= 600, "no celular, os botões embaixo do dia")
                    if w < 600:
                        self.assertEqual(r["vao"], 8)
                    self.assertEqual(r["pe"], 40, "o do pé na largura da janela")

    def test_o_ver_horas_com_a_folga(self):
        self.open_(with_hours("2026-12-17", "2026-12-21", aj={"hora_folgas": ["2026-12-18"]}))
        self.click('#horas [data-a="horas-ver"]')
        for theme_name in ("claro", "escuro"):
            self.theme_name(theme_name)
            for w in (320, 390, 1280):
                with self.subTest(tema=theme_name, largura=w):
                    self.width(w)
                    self.assertEqual(self.pg.evaluate(WIDTH), {"passa": False, "fora": [], "cortados": []})
                    self.assertEqual(self.pg.evaluate(CONTRAST, "#sheets .hours-view-list *"), [])

    def test_nenhuma_palavra_dos_avisos_quebra_no_meio(self):
        """A 320 px, «2 investimentos vencem hoje» ao lado do valor virava «investimen-tos»: o título ficou «Vencem hoje»."""
        self.open_(with_hours("2026-12-10", lancamentos=[dict(RECEIVED), wake_alarm("a", "Gás", "2026-12-20"), wake_alarm("b", "Água", "2026-12-23"), wake_alarm("c", "Luz", "2026-12-23"), wake_alarm("d", "Internet", "2026-12-26")],
                             investimentos=[dict(CDB, vencimento="2026-12-23"), dict(CDB, id="i2", nome="LCI Verde", vencimento="2026-12-23"), dict(CDB, id="i3", nome="LCA Rosa", vencimento="2026-12-10")]))
        for w in (320, 1000):
            self.width(w)
            matches = self.js("""[...document.querySelectorAll('#app .notices .op-t b')].flatMap(b => { const t = [...b.childNodes].find(n => n.nodeType === 3 && n.data.trim()), s = t.textContent, r = document.createRange();
              return [...s.matchAll(/\\S+/g)].filter(m => { r.setStart(t, m.index); r.setEnd(t, m.index + m[0].length); return r.getClientRects().length > 1; }).map(m => m[0]); })""")
            self.assertEqual(matches, [], w)


if __name__ == "__main__":
    unittest.main()
