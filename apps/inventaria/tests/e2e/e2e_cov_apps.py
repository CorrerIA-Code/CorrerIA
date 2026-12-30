"""Cobertura da tela: Mais › Configurações por dentro: os cartões do GerencIA, do
MemorIA e do CorrerIA de cada jeito, o Uso da IA (o custo, os limites), os apps do celular e do computador (Novo app, Adicionar
e abrir outro, Encontrar com IA pelos prints), o A cada de um número qualquer, o Nunca controlar e a janela da categoria. O
que vem de outros apps é trocado por dentro (o window.F). Apps, pessoas e categorias inventados."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "garantia": True, "news": True, "news_apps": True})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", without_csp=True)
    await r.on_the_inside(pg, "#/config", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
      window.tx = (s, de) => { const e = (de || document).querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; };
      window.txs = (s, de) => [...(de || document).querySelectorAll(s)].map((e) => e.textContent.trim().replace(/\\s+/g, ' '));
      window.toca = async (s, ms = 60) => { const e = document.querySelector('#view ' + s); if (e) e.click(); await dorme(ms); return !!e; };
      window.tudo = (f) => { T.CFG_ALL = true; T.renderView(false); const v = f(); T.CFG_ALL = false; return v; }; return true""")

    # -- os cartões dos outros apps: o que aparece depende do que eles mandam
    r.eq(await js("""const res = [], s0 = { ...T.S.settings }, g0 = T.S.gerencia, m0 = T.S.motivos; const ve = (x, st = {}) => { Object.assign(T.S, { gerencia: null, motivos: {}, cartoes: null, separa: null, memoria: null, venda: null, nota: {} }, x); T.S.settings = { ...s0, ...st }; return tudo(() => [txs('#p-gerencia .ot b'), txs('#p-memoria-app .ot > span')]); };
        res.push(ve({}), ve({ cartoes: [] }), ve({}, { garantia_cartao: true }), ve({ separa: true }), ve({}, { nota_separada: true }), ve({ gerencia: { taxas: { outros: 10 } } }), ve({ memoria: true }), ve({ motivos: { memoria: 'Abra o MemorIA uma vez.' } }));
        ve({ nota: { tem: true, meu: 'ana@exemplo.com' }, venda: true }, { correria: true, anexos: true }); res.push(tudo(() => txs('#p-correria .ot > span').map((t) => /Quem receb/.test(t)))); T.S.nota.meu = ''; res.push(tudo(() => txs('#p-correria .ot > span').map((t) => /Quem receb/.test(t))));
        T.S.settings = s0; T.S.gerencia = g0; T.S.motivos = m0; return res"""),
         [[[], []], [["Garantia do cartão"], []], [["Garantia do cartão"], []], [["Separar por categoria"], []], [["Separar por categoria"], []], [["Valor de hoje"], []],
          [[], ["A ficha de um item mostra os blocos do MemorIA ligados a ele."]], [[], ["Abra o MemorIA uma vez."]], [False, False, False], [False, False, True]],
         "os cartões do GerencIA, do MemorIA e do CorrerIA")
    r.eq(await js("""const res = [], ia = { ready: false, reason: 'no_entity', entities: [{ id: 'ai_task.a', name: 'IA Exemplo' }] }; const pai = window.parent; window.parent = { correriaSite: { base: 'site', aparelhos: false, apps: [], pessoa: 'Ana' } }; // no site do CorrerIA, sem o Home Assistant
        res.push(tudo(() => [!!document.querySelector('#p-aparelhos'), tx('#p-ai .lead'), !!document.querySelector('#p-sensors')])); T.newsPeople = [{ id: 'p1', name: 'Ana', eu: true }]; res.push(T.newsTestWhy()); T.newsPeople = []; res.push(/Nenhuma pessoa cadastrada no site/.test(toMarkup(T.whoGets('news')))); T.newsPeople = null;
        const sl = document.createElement('div'); T.renderAiPanel(sl, ia); res.push(T.aiReasonText(ia), txs('.ai-how-to li', sl).length, tx('#ai-chat option', sl), /Home Assistant/.test(sl.textContent)); T.S.voice = { ready: false, engines: [] }; T.renderVoicePanel(sl); res.push(/Veja abaixo como ligar/.test(sl.textContent), txs('.steps li', sl).length);
        window.parent = pai; res.push(tudo(() => !!document.querySelector('#p-aparelhos')), T.aiReasonText(ia)); return res"""),
         [[False, "A IA vem do CorrerIA. Ligue o Usar com o CorrerIA, aqui em Integrações.", False], "Nenhum aparelho seu recebe avisos. Na lista de módulos, toque em A sua conta e ligue.", True,
          "Nenhuma IA escolhida.", 3, "Escolha uma", False, True, 3, True, "Nenhuma integração de IA encontrada no Home Assistant."],
         "no site, sem o Home Assistant: a IA e a fala dizem os passos de lá, e os aparelhos não aparecem")

    # -- o Uso da IA
    r.eq(await js("""const res = [], sl = document.createElement('div'); const u = T.usageExample(); u.days[6].quota = 1; u.today.custo_usd = 0.004; u.week.custo_usd = 1.5; u.month.custo_usd = 3.25;
        u.month.custo_tipos = { foto: { usd: 1, tokens: 900, chamadas: 1, ias: { claude: { usd: 0.6, tokens: 500, chamadas: 1 }, outra: { usd: 0.2, tokens: 100 } } }, novo: { usd: 2.05, tokens: 100, chamadas: 2 } }; T.usageData = u; T.usageSel = ''; T.LS.set('inv-uso-por', 'nao-ha'); T.usageWhereOpen = true; T.renderUsage(sl);
        res.push(tx('.usage-tile.money-tile .s', sl), txs('.usage-cost b', sl), tx('.usage-cap', sl), !!sl.querySelector('.usage-where[open]')); u.days[6].quota = 3; u.month.custo_tipos = {}; T.renderUsage(sl); res.push(tx('.usage-cap', sl), !!sl.querySelector('.usage-grouping'), !!sl.querySelector('.usage-cost'));
        document.querySelector('#view').append(sl); const d = sl.querySelector('.usage-where'); d.open = false; await ate(() => T.usageWhereOpen === false); res.push(T.usageWhereOpen); sl.remove(); T.LS.set('inv-uso-por', 'linha'); return res"""),
         ["menos de 1 centavo", ["InventarIA: novo", "InventarIA: Digitalizar com IA (Claude)", "InventarIA: Digitalizar com IA (outra)", "InventarIA: Digitalizar com IA"],
          "Hoje: 4 pedidos, 1 recusado pelo limite.", True, "Hoje: 4 pedidos, 3 recusados pelo limite.", False, False, False],
         "o Uso da IA: o custo de cada tipo, os recusados e a dobra que fica")

    # -- os apps do computador e do celular
    r.eq(await js("""const res = []; const ov = (x = {}) => ({ items: [], apps: { celulares: ['Celular da Ana'], sensores: 1, lista: [{ pacote: 'br.exemplo.radio', nome: 'Rádio da Cidade', conferir: false, manual: true }], ...x.apps }, pc: { lista: [{ pacote: 'pc:1', nome: 'Editor Fácil', ia: true }], ...x.pc } }); window.ov = ov;
        T.S.settings.news_pc = true; F('GET', '^api/news$', () => ov()); T.putNews(ov()); T.CFG_ALL = true; T.renderView(false); res.push(document.querySelectorAll('#view [data-slot="apps-det"] > details > .app-detail-l').length, tx('#view .apps-inactive summary'));
        const dd = document.querySelector('#view .part-detail'); dd.open = false; await ate(() => T.pcDetOpen === false); T.paintAppsDet(); res.push(document.querySelector('#view .part-detail').open);
        // Novo app: sem o nome, o Enter, o Adicionar e abrir outro, o que já está, e o erro do servidor
        let fica = null; F('POST', '^api/news/pc$', (b) => new Promise((ok) => { fica = () => ok({ ...ov(), id: 'x', nome: b.nome }); })); await toca('[data-act="pc-novo"]', 120); await clica('[data-ok]'); res.push(tx('[data-err]', topo()));
        topo().querySelector('[name=nome]').value = 'Planilha Lua'; await clica('[data-outro]'); await clica('[data-outro]'); res.push(__H.filter((h) => h === 'POST api/news/pc').length); fica(); await aviso('Adicionado. Pode'); res.push(topo().querySelector('[name=nome]').value, T.pcDetOpen);
        topo().querySelector('[name=nome]').value = 'Agenda Sol'; topo().querySelector('form').requestSubmit(); await dorme(40); fica(); await aviso('Agenda Sol adicionado'); res.push(!!topo()); await dorme(150);
        F('POST', '^api/news/apps/adicionar$', { adicionados: 0 }); T.openNewPc(true); await dorme(100); topo().querySelector('[name=nome]').value = 'Rádio da Cidade'; await clica('[data-ok]', 100); res.push(tx('[data-err]', topo())); await clica('[data-x]', 80); await resp('descartar', 80); await dorme(200); res.push(!!topo()); return res"""),
         [0, "Inativos (1)", False, "Escreva o nome do app.", 1, "", True, False, "Rádio da Cidade já está nos apps do celular.", False],
         "os apps do computador: a dobra, o Novo app e o Adicionar e abrir outro")
    r.eq(await js("""const res = []; const png = await new Promise((ok) => { const c = document.createElement('canvas'); c.width = c.height = 30; c.toBlob(ok, 'image/png'); }); const manda = async (l) => { const d = new DataTransfer(); l.forEach((f) => d.items.add(f)); const i = document.querySelector('#pick-files'); i.files = d.files; i.dispatchEvent(new Event('change', { bubbles: true })); };
        HTMLInputElement.prototype.click = ((o) => function () { if (this.type !== 'file') o.call(this); })(HTMLInputElement.prototype.click); const print = (n) => new File([png], n, { type: 'image/png' });
        await toca('[data-act="pc-ia"]', 120); await clica('[data-af-act="fotos"]'); await manda([1, 2, 3, 4, 5].map((n) => print(n + '.png'))); await ate(() => topo().querySelectorAll('.af-photo').length === 5); limpaAviso(); await clica('[data-af-act="fotos"]'); await manda([new File(['nada'], 'x.png', { type: 'image/png' })]); await ate(() => ultimo()); res.push(ultimo(), topo().querySelectorAll('.af-photo').length);
        await clica('[data-af-act="fotos"]'); await manda([print('6.png'), print('7.png')]); await ate(() => topo().querySelectorAll('.af-photo').length === 6); res.push(topo().querySelector('[data-af-act="fotos"]').disabled); await clica('[data-af-rm="0"]'); res.push(topo().querySelectorAll('.af-photo').length, topo().querySelector('[data-af-act="fotos"]').disabled);
        F('POST', '^api/news/pc/ler$', { apps: [{ id: 'a', nome: 'Planilha Lua' }, { id: 'b', nome: 'Editor Fácil', ja: true }, { id: 'c', nome: 'Calculadora', sistema: true }] }); await clica('[data-af-act="ler"]', 0); await ate(() => topo().querySelector('.apps-findings')); res.push(txs('.apps-findings li', topo()), tx('[data-af-act="add"]', topo()));
        const c = topo().querySelector('[data-af="0"]'); c.click(); await dorme(40); res.push(topo().querySelector('[data-af-act="add"]').disabled); topo().querySelector('[data-af="0"]').click(); await dorme(40); F('POST', '^api/news/pc/adicionar$', { __erro: 'Sem rede.' }); await clica('[data-af-act="add"]', 80); res.push(ultimo(), !!topo());
        F('POST', '^api/news/pc/adicionar$', () => ({ ...ov(), adicionados: 1 })); await clica('[data-af-act="add"]', 0); await aviso('1 app'); res.push(ultimo()); await dorme(200); return res"""),
         ["Não consegui abrir esta imagem. Use JPG ou PNG.", 5, True, 5, False, ["Planilha Lua", "Editor Fáciljá está na lista", "Calculadorado sistema"], "Adicionar 1 app", True,
          "Sem rede.", True, "1 app adicionado"],
         "Encontrar com IA: os prints, o que não abre, o limite e os lidos")
    # -- o A cada de um número qualquer, e a busca com fonte que o servidor não grava
    r.eq(await js("""const res = []; const BU = { modo: 'correria', central: true, recall_every: 15, recall_max: 10, recall_mes: 0, recall_para: [], recall_aviso: true }; T.S.busca = BU; const had = T.S.settings.correria; T.S.settings.correria = true; F('GET', '^api/busca$', () => BU); T.CFG_ALL = true; T.renderView(false); const puts = []; F('PUT', '^api/settings$', (b) => { puts.push(b); Object.assign(BU, b); return {}; });
        res.push(document.querySelector('#recall-hora').value); await toca('[data-act="cada"][data-k="recall-every"][data-v="outro"]'); const n = (v) => { const e = document.querySelector('#recall-every'); e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); }; n('15'); await dorme(60); res.push(puts.length, !!document.querySelector('#recall-every'));
        await toca('[data-act="cada"][data-k="recall-every"][data-v="outro"]'); limpaAviso(); n('1'); await aviso('Conferir'); res.push(ultimo(), puts, document.querySelector('#recall-every').value); limpaAviso();
        F('PUT', '^api/settings$', { __erro: 'O cartão de memória está cheio.' }); T.newsPeople = null; await toca('[data-act="cada"][data-k="recall-every"][data-v="7"]', 0); await aviso('O cartão'); res.push(ultimo(), document.querySelector('#recall-every').value); limpaAviso(); T.CFG_ALL = false; T.S.settings.correria = had; return res"""),
         ["10:00", 0, False, "Conferir recalls todo dia", [{"recall_every": 1}], "1", "O cartão de memória está cheio.", "1"],
         "o A cada: o mesmo número não grava, o 1 diz todo dia, e o que o servidor recusa volta")

    # -- a nota fiscal, o Nunca controlar: vazio, repetido e o erro
    r.eq(await js("""const res = []; const puts = []; F('PUT', '^api/settings$', (b) => { puts.push(b.nfce_ignorar); return {}; }); T.CFG_ALL = true; T.renderView(false); const add = async (v) => { limpaAviso(); document.querySelector('#nfce-ign-in').value = v; await toca('[data-act="nfce-ign-add"]', 80); return ultimo(); };
        res.push(await add('  '), document.activeElement.id, await add('alface'), txs('#p-nfce .nfce-ign-t'), document.activeElement.id, await add('Alface'), await add('0705.19.00'), puts); F('PUT', '^api/settings$', { __erro: 'Sem rede.' }); res.push(await add('pão'), T.S.settings.nfce_ignorar); T.S.settings.nfce_ignorar = []; T.CFG_ALL = false; return res"""),
         ["", "nfce-ign-in", "Adicionado: alface", ["alface"], "nfce-ign-in", "Já está na lista.", "Adicionado: 0705.19.00", [["alface"], ["alface", "0705.19.00"]], "Sem rede.",
          ["alface", "0705.19.00"]],
         "o Nunca controlar: vazio, novo, repetido, o NCM e o erro")

    # -- as categorias: a nova que troca de lista, e o apagar que diz para onde vai
    r.eq(await js("""const res = []; Flimpa(); T.S.settings.itens = false; T.S.settings.bens = true; T.derive(); T.openCatName(); await dorme(80); const ex = () => topo().querySelector('[name=name]').placeholder; res.push(ex()); await clica('[data-cn-tipo="consumiveis"]'); res.push(ex()); await clica('[data-cn-tipo=""]'); res.push(ex()); await clica('[data-x]', 200); if (topo()) { await resp('descartar', 0); await dorme(200); }
        T.S.settings.itens = true; T.derive(); T.CATS.length && res.push(T.CATS.length > 0); return res"""),
         ["Ex.: Ferramentas", "Ex.: Piscina", "Ex.: Ferramentas", True],
         "a categoria nova, só com os bens: o Tipo muda o exemplo")
    await ctx.close()
    await b.close()


main("e2e_cov_apps", body)
