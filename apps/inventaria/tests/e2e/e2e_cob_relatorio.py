"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): os Gráficos e o Relatório em casas inventadas, cada uma com um caso:
o que acaba, as garantias, os valiosos sem foto, o valor dos bens (que perde, ganha ou fica), a casa de um cômodo só, a luz sem
o preço, a linha do patrimônio com o mouse, o Relatório sem itens, com tudo escondido, com fotos e zonas, e o Para o seguro com
as notas que não abrem. Os dias são contados de hoje: nada depende da data em que o teste roda."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", sem_csp=True)
    await r.por_dentro(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        v = await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

        def limpa(x):
            return x.replace("\u00a0", " ") if isinstance(x, str) else [limpa(y) for y in x] if isinstance(x, list) else x
        return limpa(v)

    await js("""window.lim = (e) => (e ? e.textContent.trim().replace(/\\s+/g, ' ') : null); window.tx = (s, de) => lim((de || document.querySelector('#view')).querySelector(s)); window.txs = (s, de) => [...(de || document.querySelector('#view')).querySelectorAll(s)].map(lim);
      window.dia = (n) => T.diaMais(n); window.dm = (n) => dia(n).split('-').reverse().slice(0, 2).join('/');
      const R = [{ id: 'r1', code: 'SAL', name: 'Sala', order: 1 }, { id: 'r2', code: 'QUA', name: 'Quarto', order: 2 }, { id: 'bb', code: 'BEM', name: 'Bens', kind: 'bens', order: 3 }, { id: 'cc', code: 'CON', name: 'Consumíveis', kind: 'consumiveis', order: 4 }];
      let n = 0; window.it = (room, name, o = {}) => ({ id: 'x' + ++n, seq: n, room, name, cat: 'eletronicos', qty: '1', value: 0, details: '', photos: [], createdAt: '2026-03-02T10:00:00', updatedAt: '2026-03-02T10:00:00', ...o });
      const S0 = { ...T.S.settings }; T.loadData = async () => {};
      window.casa = (items, set = {}, rooms = R) => { T.S.rooms = rooms.map((x) => ({ ...x })); T.S.items = items; T.S.settings = { ...S0, consumiveis: true, bens: true, garantia: true, ...set }; T.derive(); };
      window.vai = async (h) => { if (location.hash !== h) { location.hash = h; await dorme(80); } T.renderView(false); await dorme(40); }; return true""")

    # -- as contas dos gráficos que levam a uma ação
    r.eq(await js("""const res = []; const f = (items) => { casa(items); const a = T.acabaData(); return a && a.frase; }; res.push(f([it('cc', 'Sal')]));
        res.push(f([it('cc', 'Sal', { validade: dia(-2) }), it('cc', 'Alho', { validade: dia(-2) })]), f([it('cc', 'Sal', { dur: 5, durAt: '2020-01-01' })]), f([it('cc', 'Sal', { validade: dia(0) })]), f([it('cc', 'Sal', { validade: dia(0) }), it('cc', 'Café', { dur: 1, durAt: dia(-1) })]), f([it('cc', 'Café', { dur: 1, durAt: dia(-1) })]));
        res.push(f([it('cc', 'Sal', { validade: dia(40) })]) === `Nada acaba esta semana: o próximo, Sal, vence em ${dm(40)}.`, f([it('cc', 'Pilha', { dur: 41, durAt: dia(-1) }), it('cc', 'Sem prazo')]) === `Nada acaba esta semana: o próximo, Pilha, dura até ${dm(40)}.`); T.S.settings.consumiveis = false; T.derive(); res.push(T.acabaData()); return res"""),
         [None, "2 consumíveis já acabaram ou venceram: hora de comprar de novo.", "1 consumível já acabou: hora de comprar de novo.", "1 consumível acaba ou vence esta semana.", "2 consumíveis acabam ou vencem esta semana.", "1 consumível acaba esta semana.", True, True, None],
         "O que acaba e quando: a frase de cada caso")
    r.eq(await js("""const res = []; const g = (...d) => { casa(d.map((n, k) => it('r1', 'Item ' + (k + 1), { warranty: dia(n) }))); return T.garantiasData(); }; res.push(g(0).frase, g(200).frase, g(30, 10).frase.replaceAll(dm(10), 'D10')); const muitas = g(...Array(12).fill(0).map((_, k) => k)); res.push(muitas.linhas.length); await vai('#/graficos'); res.push(tx('#g-garantias .bands-cap'), txs('#g-garantias .hb-v span').slice(0, 3)); casa([it('r1', 'Sem')]); res.push(T.garantiasData()); T.S.settings.garantia = false; res.push(T.garantiasData());
        const v = (l) => { casa(l.map(([valor, foto], k) => it('r1', 'Item ' + (k + 1), { value: valor, photos: foto ? ['a.jpg'] : [] }))); const d = T.valiososData(); return d && d.frase; }; res.push(v([[900]]), v([[2000]]), v([[2000, 1]]), v([[2000, 1], [3000, 1]]), v([[2000], [2000]])); v(Array(12).fill([1500])); await vai('#/graficos'); T.renderView(false); res.push(tx('#g-valiosos .bands-cap')); return res"""),
         ["1 garantia acaba nos próximos 90 dias: Item 1, hoje.", "Nenhuma garantia acaba nos próximos 90 dias.", "2 garantias acabam nos próximos 90 dias; a primeira, Item 2, em D10.", 12, "E mais 2 garantias.", ["hoje", "1 dia", "2 dias"], None, None,
          None, "Item 1, de R$ 2.000, está sem foto.", "O item de R$ 1 mil ou mais tem foto.", "Os 2 itens de R$ 1 mil ou mais têm foto.", "2 itens de R$ 1 mil ou mais estão sem foto, R$ 4.000 ao todo; o mais caro, Item 1."] + ["E mais 2 itens."], "as Garantias vencendo e os Valiosos sem foto")
    r.eq(await js("""const res = []; const d = (taxa, o = {}) => { T.S.gerencia = { taxas: { veiculos: taxa } }; casa([it('bb', 'Carro', { cat: 'veiculos', value: 10000, valueAt: dia(0), ...o })], { deprec: true }); const x = T.deprecData(); return x && [x.sinal, x.frase.split(' nos')[0].replace(/ R\\$\\s[\\d.]+/, ''), x.serie.length, x.serie[0].v]; }; res.push(d(10), d(-10), d(0), d(10, { valueAt: '' })[3] >= 0, d(10, { value: 0 }));
        // o valor mês a mês, com o mouse em cima e fora
        d(10); await vai('#/graficos'); await ate(() => document.querySelector('#view [data-serie="deprec"] svg')); const box = document.querySelector('#view [data-serie="deprec"]'), svg = box.querySelector('svg'), q = svg.getBoundingClientRect(); const ev = (t, x, tipo = 'mouse') => svg.dispatchEvent(new PointerEvent(t, { clientX: x, pointerType: tipo, bubbles: true }));
        ev('pointermove', q.right - 10); res.push(/previsão$/.test(lim(box.querySelector('.ctip'))), box.querySelector('.ctip').hidden); ev('pointerdown', q.left + 63); res.push(/previsão$/.test(lim(box.querySelector('.ctip')))); ev('pointerleave', 0, 'touch'); res.push(box.querySelector('.ctip').hidden); ev('pointerleave', 0); res.push(box.querySelector('.ctip').hidden); T.S.gerencia = null; T.desenhaArea(box, []); return res"""),
         [["ruim", "Os bens perdem (10%)", 24, 0], ["bom", "Os bens ganham (10%)", 24, 0], ["neutro", "Os bens não perdem valor", 24, 0], True, None, True, False, False, False, True], "o valor dos bens daqui a um ano, e a linha com o mouse")

    # -- a tela Gráficos: a casa vazia, só com consumíveis, um cômodo só, uma categoria que não existe, a luz
    r.eq(await js("""const res = []; casa([]); await vai('#/graficos'); res.push(/Nada para mostrar ainda/.test(tx('.empty'))); casa([it('cc', 'Sal', { validade: dia(0) })]); T.renderView(false); res.push(!!document.querySelector('#g-acaba'), !!document.querySelector('#g-valor'));
        casa([it('r1', 'TV', { value: 900, cat: 'nao-existe', createdAt: '' }), it('r1', 'Som', { value: 900 }), it('bb', 'Barco', { cat: 'outros', value: 5, createdAt: '2025-11-02T10:00:00' })]); T.renderView(false); res.push(txs('#g-valor .valor-parte h3'), tx('#g-cats .hb-n'), txs('#g-bens .hb-s'));
        casa([it('r1', 'TV', { value: 100, createdAt: '2026-01-02T10:00:00' }), it('r1', 'Som', { value: 100 }), it('r2', 'Cama', { value: 200, cat: 'moveis' }), it('r2', 'Abajur', { cat: 'moveis' }), it('r2', 'Quadro', { cat: 'moveis' })]); T.renderView(false); await dorme(60); res.push(txs('#g-rooms .hb-n'), tx('#g-rooms .lead')); const s = document.querySelector('#g-time .area svg'); s.dispatchEvent(new PointerEvent('pointermove', { clientX: s.getBoundingClientRect().left + 63, pointerType: 'mouse' })); res.push(tx('#g-time .ctip'));
        // a luz sem o preço do quilowatt
        const l = [it('r1', 'Geladeira'), it('r1', 'TV')]; casa(l, { aparelhos: true, luz: true }); T.S.luz = { gastos: [{ id: l[0].id, kwh: 40 }, { id: l[1].id, kwh: 5.5 }, { id: 'sumiu', kwh: 1 }] }; T.renderView(false); res.push(tx('#g-luz .lead'), tx('#g-luz .hb-v')); T.S.luz.gastos = [{ id: l[0].id, kwh: 12, reais: 9.5 }]; T.renderView(false); res.push(tx('#g-luz .lead'), tx('#g-luz .hb-v')); T.S.luz = null; return res"""),
         [True, True, False, ["Cômodos", "Categorias", "Itens mais valiosos", "Bens"], "Outros", ["Outros"], ["QUAQuarto", "SALSala"], "Quarto tem 50% do patrimônio.", "R$ 100jan/26 · +R$ 100", "Juntos, 2 itens gastam 46 kWh por mês.", "40 kWh", "Por mês, pela média dos últimos 30 dias.", "R$ 9,5012 kWh"],
         "a tela Gráficos: vazia, só com consumíveis, um cômodo, o empate e a luz sem o preço")
    # a Ordem dos cartões da tela: o X, a ordem que volta à de sempre e o que o servidor recusou
    r.eq(await js("""const res = []; F('PUT', '^api/settings$', (b) => b); casa([it('r1', 'TV', { value: 2000, warranty: dia(5) }), it('cc', 'Sal', { validade: dia(0) })]); await vai('#/graficos'); T.abrirOrdemGraficos('graficos'); await dorme(60); const linhas = () => txs('.ord-nome', topo()); const l0 = linhas(); res.push(l0.length > 2); const ids = [...topo().querySelectorAll('[data-id]')].map((x) => x.dataset.id);
        T.soltarGrafico(ids[1], ids[0]); await dorme(40); res.push(linhas()[0] === l0[1], topo().querySelector('[data-ord-voltar]').disabled); T.soltarGrafico(ids[0], ids[1]); await dorme(40); res.push(T.S.settings.graficos_ordem.length); T.mostrarGrafico(ids[0], false); await dorme(40); F('PUT', '^api/settings$', { __erro: 'Sem rede.' }); T.mostrarGrafico(ids[1], false); await ate(() => ultimo() === 'Sem rede.'); res.push(T.S.settings.graficos_ocultos); await clica('[data-x]', 200); res.push(!!topo()); Flimpa(); return res"""),
         [True, True, False, 0, ["kpis"], False], "a Ordem dos cartões: soltar, voltar à de sempre e o que o servidor recusou")

    # -- o Relatório completo
    r.eq(await js("""const res = []; for (const k of ['reportItems', 'reportCons', 'reportPhotos']) T.LS.set(k, true); const f = 'a.jpg'; casa([it('r1', 'TV', { value: 2000, photos: [f], photoSrc: { [f]: 'https://loja.example/tv' }, zone: 'Estante' }), it('r1', 'Som', { zone: '' }), it('bb', 'Carro', { cat: 'veiculos', value: 100 }), it('cc', 'Sal', { cat: 'nao-existe', photos: [f], validade: dia(-1) }), it('cc', 'Pilha', { dur: 41, durAt: dia(-1) })], { zones: true }); await vai('#/relatorio');
        res.push(txs('.rep-room h2'), tx('.rep-room .d'), txs('.rep-cons-sec td.z'), txs('.rep-cons-sec td .d').map((x) => x.replace(dm(-1), 'D').replace(dm(40), 'D').replace(/\\/\\d{4}$/, '')), document.querySelectorAll('#view .rep-cons-sec tfoot td').length);
        // só os números e os gráficos; sem item nenhum; tudo escondido
        T.LS.set('reportItems', false); T.LS.set('reportCons', false); T.renderView(false); res.push((document.querySelector('#view .rep-fotos') || {}).title); casa([it('bb', 'Carro', { value: 100 })]); T.LS.set('rep-filtros-fechado', true); T.renderView(false); res.push((document.querySelector('#view .rep-fotos') || {}).title, tx('.filtros-val')); T.LS.set('rep-filtros-fechado', false); casa([it('cc', 'Sal')]); T.renderView(false); res.push(!!document.querySelector('#view #rg-valor'), !!tx('.rep-pdf'));
        T.S.settings.relatorio_ocultos = [...T.REL_IDS]; T.renderView(false); res.push(tx('.ordem-vazio'), !!document.querySelector('#view a.rep-pdf')); casa([]); T.renderView(false); res.push(txs('.report > .muted')); casa([], { relatorio_ocultos: [...T.REL_IDS] }); T.renderView(false); res.push(txs('.report > .muted'), !!document.querySelector('#view a.rep-pdf')); for (const k of ['reportItems', 'reportPhotos']) T.LS.set(k, true); return res"""),
         [["SALSala", "BEMBens", "CONConsumíveis"], "Foto ilustrativa, de loja.example", ["Outros", "Outros"], ["venceu em D", "até D"], 3, "Ligue o Mostrar itens ou o Mostrar consumíveis para escolher.", "Ligue o Mostrar itens para escolher.", "· Só os números e os gráficos", False, True,
          "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", False, ["Nenhum item cadastrado."], ["Nenhum item cadastrado."], True], "o Relatório: as fotos, as zonas, só os números, tudo escondido e a casa vazia")

    # -- o Relatório para o seguro
    r.eq(await js("""const res = []; T.LS.set('reportTipo', 'seguro'); T.LS.set('reportMin', -5); res.push(T.segMin()); T.LS.set('reportMin', 500); const pdf = (k) => ({ file: k + '.pdf', nome: 'Nota ' + k + '.pdf', tipo: 'application/pdf' }), im = (k) => ({ file: k + '.jpg', nome: 'Nota ' + k + '.jpg', tipo: 'image/jpeg' }), f = 'a.jpg';
        casa([it('r1', 'TV', { value: 2000, anexos: [pdf(1)], photos: [f], photoSrc: { [f]: 'https://loja.example/tv' } }), it('r2', 'Cama', { value: 2000, anexos: [pdf(2)] }), it('r1', 'Som', { value: 900 }), it('r1', 'Rádio', { value: 900 })], { anexos: true }); await vai('#/relatorio'); T.renderView(false); res.push(txs('.rsg-h b'), tx('.rsg-il'), tx('.rsg-pdfs'), tx('.rsg-falta span'));
        casa([it('r1', 'TV', { value: 2000, anexos: [pdf(1)], photos: [f] }), it('r1', 'Som', { value: 900, photos: [f] })], { anexos: true }); T.renderView(false); res.push(tx('.rsg-pdfs'), tx('.rsg-falta span')); T.S.settings.anexos = false; T.renderView(false); res.push(tx('.rsg-avisos .muted')); casa([it('r1', 'TV', { value: 10 })]); T.renderView(false); res.push(tx('.rsg-vazio'), document.querySelector('#view .rep-pdf').disabled); casa([it('r1', 'TV')]); T.renderView(false); res.push(tx('.rsg-vazio'));
        // baixar: a nota que não existe mais vai só com o nome; sem rede ou com o app fora do ar, nada de um PDF sem ela
        casa([it('r1', 'TV', { value: 2000, anexos: [im(1), im(2)] })], { anexos: true }); T.renderView(false); const baixou = []; T.baixarNoTopo = (h) => { baixou.push('topo'); return true; }; F('GET', 'relatorio/notas$', { prontas: ['2.jpg'] }); const o = window.fetch; let st = 404; window.fetch = async (u, x) => (/anexos/.test(String(u)) ? (st ? new Response('', { status: st }) : Promise.reject(new TypeError('rede'))) : o(u, x));
        await T.segBaixar('a.pdf'); res.push(ultimo(), baixou.length); st = 503; await T.segBaixar('a.pdf'); res.push(baixou.length, ultimo() !== res.at(-2)); st = 0; await T.segBaixar('a.pdf'); res.push(baixou.length); st = 404; const um = T.segBaixar('a.pdf'), dois = T.segBaixar('a.pdf'); res.push(tx('.rep-pdf')); await um; await dois; res.push(baixou.length);
        F('GET', 'relatorio/notas$', { prontas: ['1.jpg', '2.jpg'] }); T.baixarNoTopo = () => false; T.baixarAqui = () => { baixou.push('aqui'); }; await T.segBaixar('a.pdf'); res.push(baixou.at(-1), ultimo()); window.fetch = o; T.LS.set('reportTipo', 'completo'); return res"""),
         [500, ["Cama", "TV", "Som", "Rádio"], "Foto ilustrativa, de loja.example", "2 notas em PDF não entram no relatório: baixe nos itens e mande junto.", "3 itens sem foto, 2 sem nota", "1 nota em PDF não entra no relatório: baixe no item e mande junto.", "1 item sem nota",
          "Para guardar as notas, ligue Anexos em Mais › Configurações › Opções.", "Nenhum item a partir de R$ 500. Escolha um valor menor em Filtros.", True, "Nenhum item a partir de R$ 500. Ponha o valor na ficha de cada item.",
          "Baixando o PDF… 1 nota não abriu e vai só com o nome.", 1, 1, True, 1, "Preparando as notas", 2, "aqui", "Baixando o PDF…"], "o Para o seguro: o que falta, as notas em PDF e as que não abrem")
    await ctx.close()
    await b.close()


main("e2e_cob_relatorio", body)
