"""O que a tela faz com um valor vazio, pela metade ou fora do comum (um dado antigo sem o campo, a resposta de um servidor mais velho, um número
escrito de outro jeito): as funções do app.js chamadas direto, cada uma com o que devolve. Nada quebra nem escreve «undefined» ou «NaN». Pessoas,
bancos e valores inventados."""
import unittest

from tests.screen_base import BANKS, Screen, base

RECURRING = {"id": "r-luz", "tipo": "despesa", "descricao": "Luz do quintal", "valor": 180, "dia": 10, "inicio": "2026-01", "categoria": "c-contas"}


class TestEmptyValues(Screen):
    def checks(self, *cases):
        for expr, awaited in cases:
            with self.subTest(expr=expr[:90]):
                self.assertEqual(self.js(expr), awaited)

    def test_datas_numeros_e_textos(self):
        self.open_(base(bancos=BANKS))
        self.checks(
            ("[T.fData(null), T.fDataC(null), T.shortDate('')]", ["", "", ""]),
            ("[Number.isNaN(T.parseNum()), T.parseNum(' 1.234,5 '), T.parseNum('7.5')]", [True, 1234.5, 7.5]),
            ("T.ic('nao-existe').endsWith('></svg>')", True),
            ("(T.S.oculto = true, [T.numf(10), T.shortBrl(10)])", ["•••••", "R$ •••••"]),
            ("(T.S.oculto = false, [T.numf(10), T.numf(10, 0), T.shortBrl(2500000), T.shortBrl(25000)])", ["10,00", "10", "R$ 2,5 mi", "R$ 25 mil"]),
            ("[T.joinAnd([]), T.joinAnd(['a']), T.joinAnd(['a', 'b', 'c'])]", ["", "a", "a, b e c"]),
            ("[T.fmtPrice(10, 'JPY').trim(), T.fmtPrice(10.5, 'USD')]", ["10", "US$ 10,50"]),
            ("[T.urlDomain(), T.urlDomain('https://www.exemplo.com/planos?x=1')]", ["", "exemplo.com"]),
            ("[T.thousandTokens(), T.thousandTokens(12), T.thousandTokens(1234), T.thousandTokens(2500000)]", ["0", "12", "1 mil", "2,5 mi"]),
            ("T.colorG('#123456')", "#123456"),
            ("[null, true, 7.456, '7:30', '8h', '7:75', 'oito', 0, 800].map(T.hoursOf)", [None, None, 7.46, 7.5, 8, None, None, None, None]),
        )

    def test_dinheiro_e_partes(self):
        self.open_(base(bancos=BANKS))
        self.checks(
            ("[T.sumParts(), T.sumParts([{}, { valor: 5 }]), T.installmentOf(undefined, 3), T.installmentOf(10, 3)]", [0, 5, 0, 3.33]),
            ("[T.rateParts([]), T.rateParts([{ valor: 100 }, { valor: 100, taxa: 10 }]), T.rateParts([{ taxa: 5 }, { valor: 10, taxa: 4 }])]", [0, 5, 4]),
            ("[{}, { parcela: '3/10' }, { parcela: 'três' }].map(T.installmentNum)", [0, 3, 0]),
            ("[T.baseDiscount({ valor: 10 }, {}), T.baseDiscount({}, {}), T.monthlyRec({}), T.monthlyRec({ valor: 120, freq: 'anual' })]", [10, 0, 0, 10]),
            ("[{ modo: 'valor' }, { modo: 'pct', valor: 10 }].map(regra => T.ruleDesc({ regra }))", ["valor fixo", "10% do bruto"]),
            ("T.ruleDesc({ regra: { modo: 'pct', valor: 7.5 }, baseNome: 'comissão' })", "7,5% de comissão"),
            ("[{ titular: 'terceiros' }, { titular: 'terceiros', terceiro: ' Carla ' }, {}].map(T.owner)", ["Terceiros", "Carla", "Meu"]),
            ("[T.cardNames(), T.cardNames(['debito', 'credito']), T.cardNames(['debito']), T.cardNames(['credito'])]", ["", "cartões de débito e crédito", "cartão de débito", "cartão de crédito"]),
            ("[T.onCards(), T.onCards([]), T.onCards(['debito']), T.onCards(['debito', 'credito'])]", ["no crédito", "na conta", "no débito", "no débito e no crédito"]),
            ("[{ id: 'd:1' }, { id: 'a', desconto: true }, { id: 'a', tipo: 'despesa', vinculo: 'x' }, { id: 'a', tipo: 'despesa', ajuste: true }, { id: 'a', tipo: 'despesa' }].map(l => !!T.canSelect(l))", [False, False, False, False, True]),
            ("T.statementOf({}, new Date(2026, 10, 5), {})", "2026-12-10"),
            ("[T.limitText({}), T.limitText({ id: 'k-ana', limite: 1000 })]", ["", "Disponível R$ 1.000."]),
            ("[T.goalLevel({}, 'b-azul'), T.goalLevel({ meta_nivel: 'Black' }, 'b-azul')]", [None, None]),
        )

    def test_taxas(self):
        self.open_(base(bancos=BANKS))
        self.checks(
            ("[T.yearlyGroup('pos', 100, {}), T.yearlyGroup('pre', 12, {}), Math.round(T.yearlyGroup('ipca', 6, {}) * 1000) / 1000]", [0, 0.12, 0.06]),
            ("[T.yieldOneYear('pre', 10), T.yieldOneYear('pre', 10, 1000, {})]", [0, 82.5]),
            ("[T.opValue('outro', 5), T.opValue('pos', 105), T.opValue('ipca', 6.5)]", ["", "105% do CDI", "IPCA + 6,50%"]),
            ("[T.equivalent({ indexador: 'estimado' }), T.equivalent({ indexador: 'cdi_pct', taxa: 100, produto: 'lci' }, {})]", [None, {"grupo": "pos", "valor": 0}]),
            ("T.equivalent({ indexador: 'cdi_pct', taxa: 94, produto: 'lci' }, { cdi: 10 })", {"grupo": "pos", "valor": 110.59}),
            ("(delete T.S.d.ajustes.bens_taxas, ['veiculos', 'nao-existe'].map(T.assetRate))", [15, 10]),
        )

    def test_nomes_e_escolhas(self):
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING]))
        self.checks(
            ("['', 'correria.claude', 'ai_task.simulada', 'ai_task.meu_modelo'].map(T.aiName)", ["Padrão do Home Assistant", "Claude pelo CorrerIA", "IA simulada (teste)", "meu modelo"]),
            ("[T.bankCodeText({}), T.bankCodeText({ codigo: '000' })]", ["", "Código 000"]),
            ("[T.seenBankName(), T.seenBankName('  Cooperativa   do Bairro ')]", ["", "Cooperativa do Bairro"]),
            ("[T.accountOfBank({ id: 'b-azul' }, true).id, T.accountOfBank({ id: 'nao-existe' })]", ["k-ana", None]),
            ("[T.sourceName(''), T.benCards({}), T.sourceForm('outro')]", ["", "", None]),
            ("['nada disto', 'Vale para o Banco Azul de Beto', 'cartão do Banco Azul', 'Luz do quintal, todo mês'].map(T.simulateSource)", ["", "conta:k-beto", "conta:k-ana", "fixo:r-luz"]),
            ("(T.S.ui.maisAba = 'nao-existe', T.moreTab())", "integracoes"),
            ("[[2026, 11, 25, 18, 0], [2026, 11, 25, 17, 59], [2026, 11, 26, 18, 0]].map(q => T.isTimeToNotify({ hora_aviso: true }, new Date(...q)))", [True, False, False]),
            ("T.cardText({ cartoes: [{ nome: 'Azul', pct: null }] })", ""),
        )

    def test_o_mes_fecha_com_o_ajuste_estranho(self):
        for aj, waits in (({"mes_fecha": "dia", "mes_dia": 99}, ["dia", 10]), ({"mes_fecha": "dia", "mes_dia": 20}, ["dia", 20]), ({"mes_fecha": "salario", "mes_fixo": "nao-existe"}, ["ultimo", 31])):
            with self.subTest(aj=aj):
                self.open_(base(bancos=BANKS))
                self.js("(Object.assign(T.S.d.ajustes, a), T.render(), true)", aj)
                self.assertEqual(self.js("[T.closesCfg().modo, T.closesCfg().dia]"), waits)

    def test_what_is_missing_changes_nothing(self):
        self.open_(base(bancos=BANKS))
        self.checks(
            ("[T.ic('nao-existe').endsWith('></svg>'), T.shortWhen('ontem'), T.emptyOf(), T.saveFromSheet(null)]", [True, "", "Nenhum", ""]),
            ("[T.lossLabel(-2.5), T.lossLabel(0), T.lossLabel(4)]", ["Valoriza 2,5% por ano", "Mantém o valor", "Perde 4% por ano"]),
            ("(T.noSkipUsage(() => {}), T.S.d.ajustes.ia = false, T.usageChartData({ month: {} }))", ""),
            ("(T.S.d.ajustes.ia = true, T.F = null, T.helpsForm(), T.TR = { de: 'nao-ha' }, T.transferHelp())", ""),
            ("(T.confirmTransfer(), T.TR = null, document.querySelector('#toast .toast-t').textContent)", "Esse investimento foi apagado em outro aparelho."),
            ("(T.openTransfer('nao-ha'), T.openInvest('nao-ha'), T.AIS = null, T.startSpeech(), !!T.TOP_SHEET)", False),
            ("[T.notifyOutside({}), T.hasNew('horas'), T.hasNew('nada')]", [False, False, False]),
            ("(T.setCAM({ h: 7 }), a => a)(T.level())", 7),
            ("(T.setCAM(null), T.level())", 0),
            ("(Object.assign(T.S.d.ajustes, { cor_dia: false, cor: '#123456' }), T.currentAppColor())", None),
            ("(localStorage.setItem('gerencia.perguntas-fechadas', '\"x\"'), T.editClosed().size)", 0),
            ("['light', 'dark'].map(t => { document.documentElement.dataset.theme = t; return [T.relQuery, T.relObQuery, T.relGrQuery].map(q => new URLSearchParams(q(true)).get('tema')); })",
             [["claro"] * 3, ["escuro"] * 3]),
            ("(localStorage.removeItem('gerencia.perguntas-fechadas'), T.S.bens = { ok: false }, [T.theAssetsCard({}).includes('O InventarIA não respondeu.'), window.__asText(T.buildAssets().corpo).includes('Procurando o InventarIA…')])", [True, True]),
        )

    def test_cota_e_custo(self):
        self.open_(base(bancos=BANKS))
        quota = "(h => [(/api-quota (error|notice)/.exec(h) || [])[1] || '', (/api-quota-v\">([^<]*)/.exec(h) || [])[1] || '', (/restam [^<]*/.exec(h) || [])[0] || ''])(T.brapiQuotaHtml(a))"
        for c, waits in ((None, ["", "", ""]), ({"limite": 100}, ["", "0 de 100 consultas", "restam 100"]), ({"limite": 100, "usadas": 75}, ["notice", "75 de 100 consultas", "restam 25"]),
                          ({"limite": 100, "usadas": 95}, ["error", "95 de 100 consultas", "restam 5"]), ({"limite": 100, "usadas": 10, "restam": 0}, ["error", "10 de 100 consultas", "restam 0"]),
                          ({"limite": "?", "usadas": "?", "restam": "?"}, ["", "", ""]), ({"limite": None, "usadas": 7}, ["", "7 consultas", ""]), ({"limite": None, "usadas": 1}, ["", "1 consulta", ""]),
                          ({"limite": 1000, "usadas": 940, "restam": 60, "renova": "2027-01-21T10:00:00"}, ["error", "940 de 1.000 consultas", "restam 60 até 21/01/2027"])):
            with self.subTest(cota=c):
                self.assertEqual(self.js(quota, c), waits)
        self.checks(
            ("T.monthCost({})", ""),
            ("(h => [h.includes('menos de 1 centavo'), h.includes('usage-cost'), h.includes('usage-grouping')])(T.monthCost({ today: { custo_usd: .005 }, month: { custo_usd: 2 } }))", [True, False, False]),
            ("[T.aiUsageCardG(null), T.aiUsageCardG({ month: { custo_usd: 2 } })]", ["", ""]),
        )
        kinds = [["caixa", {"usd": 2, "ias": {"claude": {}, "outra": {"usd": .5}}}], ["novo-tipo", {"tokens": 10}], ["vazio", {}]]
        for by, waits in (("linha", [["caixa", 1.5], ["caixa (outra)", 0.5], ["caixa (Claude)", 0], ["novo-tipo", 0]]), ("tipo", [["caixa", 2], ["novo-tipo", 0]]),
                            ("ia", [["IA não anotada", 2], ["Claude pelo CorrerIA", 0]])):
            with self.subTest(por=by):
                self.assertEqual(self.js("T.usageCostRows(a.tipos, k => k, a.por).map(x => [x.nome, x.usd])", {"tipos": kinds, "por": by}), waits)
        h = self.js("(T.S.d.ajustes.ia = true, T.aiUsageCardG({ month: { custo_usd: 3, entities: { 'correria.claude': 4, 'ai_task.outra': 9, 'correria.gemini': null }, custo_tipos: { caixa: {}, 'novo-tipo': { usd: 3 } } } }))")
        self.assertIn("IA não anotada · US$ 3,00 (100%)", h)
        self.assertIn("4 pedidos", h, "só os pedidos ao CorrerIA")
        self.assertIn("7 dias: US$ 0,00", h)
        self.assertNotRegex(h, "undefined|NaN")

    def test_o_procurar_de_todos(self):
        self.open_(base(bancos=BANKS, recorrencias=[RECURRING]))
        self.js("(T.S.d.ajustes.ia = true, T.S.ia = { pronta: true, entidades: [] }, T.batchArrived('caiu'), true)")
        self.assertEqual(self.js("T.S.loteBen"), {"lote": None, "achados": {}})
        for batch, notice in (({"achou": 1}, "Pronto: 1 para conferir"), ({"achou": 3}, "Pronto: 3 para conferir"), ({"achou": 0}, "A IA não achou benefícios."), ({"erro": "A IA parou."}, "A IA parou.")):
            with self.subTest(lote=batch):
                self.js("(T.S.loteBen = { lote: { andando: true } }, T.batchArrived({ lote: a, achados: {} }), true)", batch)
                self.assertEqual(self.text("#toast"), notice)
        block = "(T.S.loteBen = { lote: a }, (h => [(/turnover mini[^>]*><.span><span>([^<]*)/.exec(h) || [])[1] || '', (/style=\"width:([^\"]*)/.exec(h) || [])[1] || '', h.split(' disabled').length - 1])(T.batchBlock('cartoes')))"
        advances = {"andando": True, "grupo": "cartoes", "total": 0, "feitos": 0, "atual": ""}
        self.assertEqual(self.js(block, advances), ["Começando… 0 de 0", "0.0%", 2])
        self.assertEqual(self.js(block, dict(advances, grupo="todos", total=4, feitos=1, atual="Banco Azul · Ana")), ["Procurando Banco Azul · Ana… 1 de 4", "25.0%", 2])
        self.assertEqual(self.js(block, dict(advances, grupo="contas")), ["", "", 2], "o de outro grupo: só espera")
        self.assertEqual(self.js(block, None), ["", "", 0])
        finds = "(T.S.loteBen = { achados: a.achados }, (h => [...new DOMParser().parseFromString(h, 'text/html').querySelectorAll('.finding-row .benefit-t span')].map(e => e.textContent))(T.findsHtml(a.grupo)))"
        findings = {"conta:k-ana": {}, "conta:k-beto": {"beneficios": [{}], "oportunidades": [{}, {}], "proximo": {"nivel": "Black"}}, "conta:nao-existe": {"beneficios": [{}]}}
        self.assertEqual(self.js(finds, {"achados": findings, "grupo": "cartoes"}), ["Achou nada", "Achou 1 benefício e 2 oportunidades e o próximo nível"])
        self.assertEqual(self.js(finds, {"achados": findings, "grupo": "metas"}), ["Achou 1 benefício e 2 oportunidades e o próximo nível"], "no Para ganhar mais, só com oportunidade ou próximo nível")
        self.assertEqual(self.js(finds, {"achados": None, "grupo": "cartoes"}), [])

    def test_o_que_a_ia_leu_no_beneficio_aberto(self):
        self.open_(base(bancos=BANKS))
        read = "(f => [T.applyAsset(f, a.x), f])(a.f)"
        f = {"tipo": "contagem", "total": "2", "renova": "mes"}
        x = {"tipo": "saldo", "total": 50, "moeda": "USD", "renova": "nunca", "obs": "Só no app", "descricao": "Um crédito", "url": "https://exemplo.com/credito", "origem": "conta:k-ana"}
        new_item, stays = self.js(read, {"f": f, "x": x})
        self.assertEqual(new_item, ["tipo", "valor", "moeda", "renova", "desde hoje", "observação", "o que é", "site", "de onde vem"])
        self.assertEqual(stays, {"tipo": "saldo", "total": 50, "moeda": "USD", "renova": "nunca", "desde": "2026-11-02", "obs": "Só no app", "descricao": "Um crédito", "url": "https://exemplo.com/credito", "origem": "conta:k-ana"})
        full = {"tipo": "vantagem", "obs": "a", "descricao": "b", "url": "c", "origem": "d"}
        self.assertEqual(self.js(read, {"f": full, "x": dict(x, tipo="vantagem")}), [[], full], "o que a pessoa escreveu fica")
        self.assertEqual(self.js(read, {"f": {"tipo": "contagem", "total": 4, "renova": "ano"}, "x": {"tipo": "contagem", "total": 6, "url": "http://sem-cadeado.com"}})[0], ["quantos"])

    def test_a_previa_antes_de_ter_dados(self):
        self.open_(base())
        self.checks(
            ("(async () => { const e = await T.apiDemo().energia(); return [e.fixos, e.ia, e.ligado]; })()", [[], True, False]),
            ("(async () => { const c = await T.apiDemo().cotacoes(); return [c.tem, c.papeis]; })()", [False, 0]),
            ("(async () => (await T.apiDemo().state()).usuario)()", "Ana"),
            ("(async () => [await T.apiDemo().benefitsBatch(), await T.apiDemo().benefitsBatchStop(), await T.apiDemo().benefitsRemoveFind('conta:x')])()", [{"lote": None, "achados": {}}] * 3),
            ("(async () => { const x = T.apiDemo(), r = []; r.push(await x.senhas()); await x.passwordNew('', ' ').catch(e => r.push(e.message)); const s = await x.passwordNew('', 'abc'); r.push([s.senhas[0].nome, s.senhas[0].fim]); return r; })()",
             [{"senhas": []}, "Digite a senha.", ["Senha", "••••"]]),
            ("(async () => [(await T.apiDemo().readMiles({ texto: 'exemplo.com/milhas' })).url, (await T.apiDemo().readMiles({ texto: 'https://exemplo.com/milhas' })).url])()", ["https://exemplo.com/milhas"] * 2),
        )
        for body, refusal in (({"grupo": "cartoes"}, "Todos os cartões já têm benefícios."), ({"grupo": "metas"}, "Todos já têm oportunidades."), ({"grupo": "contas"}, "Todos já têm benefícios."),
                              ({"grupo": "cartoes", "origens": []}, "Escolha pelo menos um.")):
            with self.subTest(corpo=body):
                self.assertEqual(self.js("T.apiDemo().benefitsBatchStart(a).catch(e => e.message)", body), refusal)

    def test_fixos_e_dias(self):
        self.use(base(bancos=BANKS, recorrencias=[{"id": "r-x", "tipo": "receita", "descricao": "Bolsa", "valor": 900, "dia": 5, "inicio": "2026-01"},
                                                    {"id": "r-y", "tipo": "despesa", "descricao": "Curso", "dia": 5, "inicio": "2026-01", "vinculo": "r-x"}]))
        self.checks(
            ("['2026-12-25', '2026-12-24', '', null].map(T.holiday)", ["Natal", "", "", ""]),
            ("['seg', 'sex', ''].map(f => T.adjustWeekend('2026-12-25', f))", ["2026-12-28", "2026-12-24", "2026-12-25"]),
            ("[{ inicio: '2027-02' }, { inicio: '2026-01', fim: '2026-03' }, { inicio: '2026-01' }, {}].map(r => T.nextTime({ dia: 5, ...r }))", ["2027-02-05", "", "2026-11-05", ""]),
            ("[{ inicio: '2027-02' }, { inicio: '2026-01' }].map(r => T.nextYm({ dia: 5, ...r }))", ["2027-02", "2026-12"]),
            ("[T.recurringNet(T.S.d.recorrencias[0]), T.linkName({ vinculo: 'r-x' }), T.linkName({})]", [900, "Bolsa", "recebimento"]),
            ("[{ vinculo: 'r-x', competencia: '2026-11' }, { vinculo: 'r-x', competencia: '2025-11' }, {}].map(T.linkDate)", ["2026-11-05", None, None]),
            ("[-1, 0, 1, 5].map(T.whenDue)", ["venceu", "hoje", "amanhã", "em 5 dias"]),
        )
        # o dia do fixo mudou: vai junto só o mês que não foi pago nem mudado à mão, daquele mês em diante
        self.assertEqual(self.js("""(() => { const l = (id, o) => Object.assign({ id, recorrencia: 'r', competencia: '2026-12', data: '2026-12-10' }, o),
          d = { lancamentos: [l('a'), l('b', { data: '2026-12-15' }), l('c', { data: undefined }), l('d', { pago: true }), l('e', { pulado: true }), l('f', { competencia: undefined }), l('g', { recorrencia: 'outro' }),
            l('h', { competencia: '2026-09', data: '2026-09-10' })] };
          T.realignRecurring(d, { dia: 10 }, { id: 'r', dia: 20 }, '2026-10'); return d.lancamentos.map(x => (x.data || '').slice(8)); })()"""), ["20", "15", "", "10", "10", "10", "10", "10"])

    def test_o_que_o_app_aprende_e_soma(self):
        self.use(base(categorias=[{"id": "c-feira", "nome": "Feira"}], lancamentos=[
            {"id": "l1", "descricao": "Banca da esquina", "categoria": "c-feira", "data": "2026-10-01", "valor": 5}, {"id": "l2", "tipo": "despesa", "descricao": "Sem valor", "data": "2026-10-02"}, {"id": "l3", "descricao": "Sem data"}]))
        self.checks(
            ("[['a', 'b', 'b', 'a'], ['b', 'a', 'a'], ['a', 'a', 'b']].map(T.mostCommon)", [["a", 2]] * 3),
            ("[T.learnedCategory('despesa', 'Banca da esquina'), T.learnedCategory('despesa', '123')]", ["c-feira", ""]),
            ("T.expensesCategories('2026-10')", {"c-feira": 5, "": 0}),
            ("[...T.byCategory([{ tipo: 'despesa' }, { tipo: 'despesa', valor: 3 }, { tipo: 'receita', valor: 9 }, { tipo: 'despesa', valor: 9, ajuste: true }], 'despesa').values()]", [{"k": "-", "v": 3, "n": 2}]),
            ("[T.totalEmail({}), T.totalEmail({ resultado: { lancamentos: [{ descricao: 'Feira', valor: 100 }, { descricao: 'Troca', valor: 30, tipo: 'receita' }, { descricao: 'Sem valor' }] } })]", [0, 70]),
            ("[{ estado: 'lendo' }, { estado: 'senha' }, { estado: 'erro' }, {}, { resultado: { lancamentos: [{ descricao: 'Feira', valor: 1 }] } }].map(T.emailSummary)",
             ["lendo com IA…", "o PDF tem senha", "não consegui ler", "0 investimentos", "1 lançamento"]),
            ("T.usedLimit('k', { lancamentos: [{ valor: 100 }, { valor: 40, tipo: 'receita' }, {}, { valor: 50, pago: true }].map(l => ({ conta: 'k', cartao: true, ...l })) })", 60),
            ("T.leftoverText({ meses: [] })", ""),
        )

    def test_o_limite_por_mes_com_o_que_falta(self):
        expense = lambda c, v: {"id": "l-" + c, "tipo": "despesa", "descricao": "Compra", "categoria": c, "data": "2026-11-02", "valor": v, "pago": True}  # noqa: E731
        self.use(base(categorias=[{"id": "c-b", "nome": "Feira", "limite": 100}, {"id": "c-a", "nome": "Casa", "tipo": "despesa", "limite": 100}, {"id": "c-c", "nome": "Sem gasto", "limite": 50}, {"id": "c-d", "nome": "Passou", "limite": 10}],
                       lancamentos=[expense("c-b", 95), expense("c-a", 95), expense("c-d", 20)]))
        self.assertEqual(self.js("T.monthLimits().map(x => [x.c.nome, x.v, x.lim])"), [["Passou", 20, 10], ["Casa", 95, 100], ["Feira", 95, 100]], "a que passou mais, antes; no empate, pelo nome")
        self.assertEqual(self.js("[{ limite: 0 }, { limite: 'x' }, { limite: 80, tipo: 'receita' }, null].map(T.catLimit)"), [0, 0, 0, 0])

    def test_o_aviso_das_contas_com_o_ajuste_de_antes(self):
        self.open_(base())
        self.assertEqual(self.js("""(() => { const a = T.S.d.ajustes; a.conta_aviso = true; delete a.conta_aviso_hora; delete a.conta_aviso_dias;
          return [...new DOMParser().parseFromString(T.accountsNotice(), 'text/html').querySelectorAll('.seg .on')].map(b => b.textContent.trim()); })()"""), ["09:00", "1 dia"])

    def test_o_patrimonio_no_tempo(self):
        point = lambda d, t, **m: dict({"d": d, "total": t}, **m)  # noqa: E731
        for history_log, field, waits in (
                ([point("2025-11-01", 100), point("estragado", 5), {"total": 9}, point("2026-11-01", 300, meu=150)], "meu", "Subiu 50% em 12 meses"), ([point("2026-10-01", 100), point("2026-11-01", 50)], "total", "Caiu 50% em 1 mês"),
                ([point("2026-10-01", 100), point("2026-11-01", 100)], "total", "Ficou igual em 1 mês"), ([point("2026-10-01", 100), point("2026-11-01", 100)], "terceiros", None), ([point("2026-11-01", 100)], "total", None)):
            with self.subTest(campo=field, historico=history_log):
                self.use(base(historico=history_log))
                self.assertEqual(self.js("(T.netWorthChange(a) || {}).texto ?? null", field), waits)
        self.checks(
            ("T.variationSentence([])", {"html": "", "tom": ""}),
            ("(T.S.bens = { categorias: [{ hoje: 100 }, { hoje: 100, taxa: 10 }] }, [T.assetsIn(0), T.assetsIn(12)])", [200, 190]),
            ("(T.S.bens = {}, T.assetsIn(5))", 0),
            ("(T.S.bens = null, T.S.d.indices.cdi = 0, (r => [r.pts.length, r.pts[12].valor])(T.projectAhead([], 1, 100, true)))", [13, 1200]),
            ("(T.S.d = T.normalize(), [T.S.d.lancamentos, T.S.d.historico, T.S.d.categorias.length > 5])", [[], [], True]),
        )

    def test_a_reserva_e_as_ofertas(self):
        inv = lambda **m: dict({"id": "i-" + str(len(m)), "tipo": "cdb", "indexador": "cdi_pct", "taxa": 100, "valor": 100, "data_valor": "2026-11-01"}, **m)  # noqa: E731
        for invs, waits in (([], "100% do CDI"), ([inv(valor=0)], "seus investimentos"), ([inv(nome="Azul", liquidez="diaria"), inv(nome="Verde", liquidez="diaria", taxa=110)], "Verde"),
                             ([inv(nome="Verde", liquidez="diaria", taxa=110), inv(nome="Azul", liquidez="diaria")], "Verde")):
            with self.subTest(espera=waits):
                self.use(base(investimentos=invs))
                self.assertEqual(self.js("T.reserveIncome().curto"), waits)
        offer = "{ indexador: 'cdi_pct', taxa: 105 }"
        self.checks(
            (f"T.compareMine({offer}, null, {{ cdi: 10 }})", None),
            (f"T.compareMine({offer}, [{{ titular: 'terceiros', valor: 9 }}, {{ valor: 0 }}, {{ valor: 9, tipo: 'cdb', indexador: 'pre', taxa: 9 }}, {{ valor: 9, tipo: 'cdb', indexador: 'cdi_pct', taxa: 100 }}], {{ cdi: 10 }})",
             {"n": 1, "abaixo": 1, "melhor": {"nome": "", "valor": 100}}),
        )

    def test_os_beneficios_e_as_metas(self):
        self.use(base(bancos=[dict(BANKS[0], contas=[dict(BANKS[0]["contas"][0], cartao_nivel="Black", debito=True), {"id": "k-sem", "pessoa": "Beto", "cartao": False}])]))
        self.checks(
            ("(c => [c.inicio, c.fim, c.usado, c.restante, c.ate, c.vencido])(T.benefitCycle({ tipo: 'contagem', total: 4, renova: 'mes', desde: '2026-10-15', validade: '2026-11-10', usos: [null, { data: '2026-10-20', qtd: 1 }, { data: '2026-10-21' }, { data: '2026-09-01', qtd: 1 }] }))",
             ["2026-10-15", "2026-11-15", 1, 3, "2026-11-10", False]),
            ("(c => [c.restante, c.ate, c.vencido])(T.benefitCycle({ tipo: 'saldo' }))", [0, None, False]),
            ("(m => [m.saldo, m.vence, m.proximo, m.da, m.falta])(T.milesOf({ usos: [null, { data: '2026-10-01' }], vencem: [null, { qtd: 5 }], resgates: [null, { nome: 'Passagem', milhas: 10 }], proximo: { nivel: 'Ouro' } }))",
             [0, None, None, [], {"nome": "Passagem", "milhas": 10, "trecho": ""}]),
            ("(m => [m.saldo, m.proximo.falta, m.proximo.unidade])(T.milesOf({ saldo: 100, saldo_em: '2026-10-01', usos: [{ data: '2026-09-01', qtd: 5 }, { data: '2026-10-02', qtd: 30 }], proximo: { nivel: 'Ouro', pede: 10, tem: 4, unidade: 'trechos' } }))", [70, 6, "trechos"]),
            ("[{}, { origem: 'conta:k-ana' }, { origem: 'conta:k-ana', cartoes: ['credito'] }, { origem: 'conta:k-ana', cartoes: ['debito', 'credito'] }].map(T.benCards)", ["", "", "Crédito Black", "Débito e Crédito Black"]),
            ("[{ tipo: 'saldo' }, { tipo: 'saldo', moeda: 'USD' }, { tipo: 'contagem' }].map(b => T.qtyBen(b, 5))", ["R$ 5", "US$ 5", "5"]),
            ("[{ tipo: 'investido' }, { tipo: 'milhas' }, { tipo: 'plano' }, { tipo: 'outro' }].map(m => T.goalProgress(m).sem)", ["origem"] * 4),
            ("[T.milesGoals({}), T.newPromo({})]", [[], False]),
        )


class TestHalfHome(Screen):
    """Os dados sem os campos que vieram depois (o valor, a conta, a cor, a data do valor…) abrem em todas as telas: nenhum erro e nada de
    «undefined» ou «NaN» escrito."""
    HOME = {
        "bancos": [{"id": "b-x", "nome": "Banco Azul"}, {"id": "b-y", "nome": "Banco Verde", "cor": "verde", "contas": [{"id": "k-y", "cartao": True, "fechamento": 5, "vencimento": 12}]}],
        "categorias": [{"id": "c-x", "nome": "Feira", "limite": 10}, {"id": "c-y", "nome": "Bolsa", "tipo": "receita"}],
        "lancamentos": [
            {"id": "l1", "tipo": "despesa", "descricao": "Sem valor", "data": "2026-11-02"}, {"id": "l2", "tipo": "despesa", "descricao": "Feira", "valor": 20, "categoria": "c-x", "data": "2026-11-01", "pago": True},
            {"id": "l3", "tipo": "despesa", "descricao": "No cartão", "cartao": True, "conta": "k-y", "data": "2026-10-20"}, {"id": "l4", "tipo": "receita", "descricao": "Troca", "valor": 5, "cartao": True, "conta": "k-y", "data": "2026-10-21"},
            {"id": "l5", "tipo": "despesa", "descricao": "De uma conta apagada", "valor": 10, "conta": "nada", "categoria": "nada", "data": "2026-10-30", "pago": True},
            {"id": "l6", "tipo": "receita", "ajuste": True, "descricao": "Ajuste", "data": "2026-10-01", "pago": True}, {"id": "l7", "tipo": "receita", "descricao": "Bolsa", "valor": 900, "categoria": "c-y", "data": "2026-11-05"}],
        "recorrencias": [{"id": "r1", "tipo": "despesa", "descricao": "Fixo sem valor", "dia": 5, "inicio": "2026-01"}, {"id": "r2", "tipo": "receita", "descricao": "Aluguel da vaga", "valor": 100, "dia": 8, "inicio": "2026-01", "fim": "2026-12"}],
        "investimentos": [{"id": "i1", "nome": "Sem nada"}, {"id": "i2", "nome": "Bens", "tipo": "bens", "indexador": "deprecia", "valor": 50, "partes": [{"categoria": "veiculos"}, {"categoria": "outros", "valor": 50}]},
                          {"id": "i3", "nome": "De alguém", "titular": "terceiros", "valor": 10, "vencimento": "2026-11-20"}, {"id": "i4", "nome": "CDB", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 100, "valor": 1000, "banco": "b-y"}],
        "beneficios": [{"id": "x1", "nome": "Sala", "tipo": "vantagem"}, {"id": "x2", "tipo": "milhas"}, {"id": "x3", "nome": "Acessos", "tipo": "contagem"}, {"id": "x4", "nome": "Crédito", "tipo": "saldo", "origem": "conta:nada"}],
        "metas": [{"id": "m1", "tipo": "gasto", "ganha": "Anuidade grátis"}, {"id": "m2", "tipo": "plano", "ganha": "Um mês"}, {"id": "m3", "tipo": "investido", "origem": "conta:k-y", "valor": 100, "ganha": "Cartão Black"}],
        "historico": [{"d": "2026-09-01"}, {"d": "2026-10-01", "total": 900}],
    }
    MORE = ("bancos", "caixa", "categorias", "invest", "beneficios", "graficos", "relatorio", "sobre")
    SCREEN_LIST = ([{"tab": "inicio"}, {"tab": "caixa", "cxModo": "fluxo"}, {"tab": "caixa", "cxModo": "categorias"}, {"tab": "mais"}] + [{"tab": "mais", "maisTela": t} for t in MORE]
             + [{"tab": "mais", "maisTela": "config", "maisAba": a} for a in ("integracoes", "opcoes", "aparencia", "dados")])
    GROUP = [({"tab": "caixa", "cxModo": "lista"}, "caixa", g) for g in ("data", "categoria", "conta", "situacao", "nenhum")] + [({"tab": "investimentos"}, "invest", g) for g in ("banco", "quem", "vencimento", "nenhum")]

    def test_todas_as_telas_abrem(self):
        self.open_(base())
        self.js("(T.S.d = T.normalize(Object.assign({}, T.S.d, a)), true)", self.HOME)
        for ui, where, how in [(u, "", "") for u in self.SCREEN_LIST] + self.GROUP:
            with self.subTest(como=how, **ui):
                self.js("(T.closeSheet(true), T.store.set('agrupar', a.onde ? { [a.onde]: a.como } : {}), Object.assign(T.S.ui, { maisTela: '' }, a.ui), T.render(), true)", {"ui": ui, "onde": where, "como": how})
                self.wait()
                text = self.pg.inner_text("#app")
                self.assertGreater(len(text), 40)
                self.assertNotRegex(text, r"undefined|NaN|\bnull\b|\[object|Infinity")
                errors, self.errors[:] = list(self.errors), []
                self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
