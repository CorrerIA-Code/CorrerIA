"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): vender um item com os outros apps em volta, e os aparelhos do Home
Assistant: o preço de mercado no Pôr à venda (procurar, usar, o erro, fechar no meio), o que parar nos outros módulos, o
recebimento no GerencIA, o Desfazer que volta pela metade, o Parar o resto, e o adicionar, o associar e o Desfazer dos
aparelhos. O que vem dos outros apps é trocado por dentro (o window.F). Itens, valores e aparelhos inventados."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", sem_csp=True)
    await r.por_dentro(pg, "#/vendas", ".mscreen")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.IT = (id) => T.D.itemById.get(id);
      window.aviso = (t) => ate(() => ultimo().startsWith(t));
      window.tx = (s) => { const e = topo() && topo().querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; };
      window.fecha = async () => { await clica('[data-x]', 120); if (topo() && topo().querySelector('[data-r="descartar"]')) await resp('descartar'); await ate(() => !topo(), 2000); };
      return true""")

    # -- Pôr à venda: o preço de mercado
    r.eq(await js("""const res = []; F('GET', '^api/mercado\\\\?item=', { preco_medio: 700, preco_min: 600, preco_max: 800 }); F('DELETE', '^api/mercado/', {});
        T.openVendaPor(IT('coz-001')); await ate(() => tx('[data-vp-merc] .help')); res.push(tx('[data-vp-merc] .help'));
        topo().querySelector('[name="vp-pct"][value="-10"]').click(); await dorme(20); res.push(topo().querySelector('[name="preco"]').value);
        await clica('[data-vp-usar]'); res.push(topo().querySelector('[name="preco"]').value, !!topo().querySelector('[name="vp-pct"]:checked'));
        // buscar de novo: o servidor recusa; depois procura, espera e acha só o médio
        F('POST', '^api/mercado$', { __erro: 'Sem IA agora.' }); await clica('[data-vp-buscar]'); res.push(tx('[data-vp-merc] .formerr'));
        F('POST', '^api/mercado$', { id: 'j1' }); Fseq('GET', '^api/mercado/j1', [{ stage: 'busy' }, { stage: 'done', mercado: { preco_medio: 650, preco_min: 650, preco_max: 650 } }]);
        await clica('[data-vp-buscar]', 30); res.push(tx('[data-vp-merc]')); await ate(() => (tx('[data-vp-merc] .help') || '').startsWith('Preço de')); res.push(tx('[data-vp-merc] .help'), Fviu('DELETE api/mercado/j1'));
        // não achou nada, deu erro, e a conexão que caiu
        F('GET', '^api/mercado/j1', { stage: 'done' }); await clica('[data-vp-buscar]'); res.push(tx('[data-vp-merc]'));
        F('GET', '^api/mercado/j1', { stage: 'error' }); await clica('[data-vp-buscar]'); res.push(tx('[data-vp-merc] .formerr'));
        F('GET', '^api/mercado/j1', { stage: 'error', msg: 'O limite do dia acabou.' }); await clica('[data-vp-buscar]'); res.push(tx('[data-vp-merc] .formerr'));
        F('GET', '^api/mercado/j1', { __erro: 'Sem rede.' }); await clica('[data-vp-buscar]'); res.push(tx('[data-vp-merc] .formerr'), tx('[data-vp-merc] [data-vp-buscar]'));
        return res"""),
         ["Preço de mercado: R$ 700 (entre R$ 600 e R$ 800).", "585", "700", False, "Sem IA agora.", "Pesquisando preço de mercado…", "Preço de mercado: R$ 650.", True,
          "Buscar preço de mercado", "Não consegui pesquisar.", "O limite do dia acabou.", "Sem rede.", "Buscar preço de mercado"], "o preço de mercado no Pôr à venda: achar, usar, não achar e o erro")
    r.eq(await js("""const res = []; await fecha(); Flimpa(); F('GET', '^api/mercado\\\\?item=', { __erro: 'Fora do ar.' }); F('DELETE', '^api/mercado/', { __erro: 'Já acabou.' });
        // fechar no meio da pesquisa para o trabalho no servidor
        F('POST', '^api/mercado$', { id: 'j2' }); F('GET', '^api/mercado/j2', { stage: 'busy' }); T.openVendaPor(IT('coz-001')); await dorme(60); res.push(tx('[data-vp-merc]'));
        await clica('[data-vp-buscar]', 60); await clica('[data-x]', 200); res.push(!!topo(), Fviu('DELETE api/mercado/j2')); const n = __H.length; await dorme(1100); res.push(__H.length - n);
        // o servidor que não pôs à venda: o erro fica na janela
        F('PUT', '^api/items/coz-001', { __erro: 'O disco está cheio.' }); T.openVendaPor(IT('coz-001')); await dorme(40); await clica('[data-ok]'); res.push(tx('[data-err]')); await fecha(); Flimpa(); return res"""),
         ["Buscar preço de mercado", False, True, 0, "O disco está cheio."], "fechar no meio da pesquisa para o trabalho; o Pôr à venda recusado diz por quê")

    # -- vários: o Alterar das vendas e o Tirar da venda em lote que não gravam
    r.eq(await js("""const res = []; const its = ['coz-001', 'coz-002'].map(IT); T.openVendaPor(its); await dorme(40); await clica('[data-ok]', 0); await aviso('2 itens à venda');
        F('POST', 'items/bulk$', { __erro: 'Sem rede.' }); await acao(); res.push(ultimo());
        T.selEditVenda(['coz-001', 'coz-002'].map(IT)); await dorme(40); topo().querySelector('[name="bv-pct"][value="10"]').click(); await dorme(20); res.push(tx('[data-vp-lista]')); await clica('[data-ok]'); res.push(ultimo(), !!topo());
        const n = __H.length; const bt = topo().querySelector('[data-ok]'); topo().querySelector('[name="bv-pct"]').click(); await dorme(20); res.push(bt.disabled); topo().querySelector('[data-bv]').requestSubmit(); await dorme(40); res.push(__H.length - n); await fecha();
        await T.tirarDaVendaLote([]); await T.tirarDaVendaLote(['coz-001', 'coz-002'].map(IT)); res.push(!!IT('coz-001').sale); Flimpa();
        await T.tirarDaVendaLote(['coz-001'].map(IT)); await aviso('Fora da venda'); res.push(!!IT('coz-001').sale); await acao(0); await ate(() => IT('coz-001').sale); res.push(!!IT('coz-001').sale);
        await T.tirarDaVendaLote(['coz-001', 'coz-002'].map(IT)); res.push(ultimo()); F('POST', 'items/bulk$', { __erro: 'Não voltou.' }); await acao(); res.push(ultimo()); Flimpa(); return res"""),
         ["Sem rede.", "Cafeteira espressoR$ 715Chaleira elétrica de inoxR$ 132", "Sem rede.", True, True, 0, True, False, True, "2 itens fora da venda", "Não voltou."],
         "vários de uma vez: sem rede nada muda, e o Tirar da venda com o Desfazer")

    # -- Vendido: o que parar nos outros módulos e o recebimento no GerencIA
    r.eq(await js("""const res = []; Object.assign(T.S.settings, { venda_apps: true, correria: true }); T.S.venda = true; T.S.gerenciaRecebe = true;
        F('GET', '/ficou$', { __erro: 'O CorrerIA não respondeu.' }); T.openVendido(IT('sal-009')); await dorme(80); res.push(T.vendaOn(), /CorrerIA não respondeu/.test(tx('[data-slot="ficou"]')));
        F('GET', '/ficou$', { itens: [{ id: 'a', nome: 'Limpar a soundbar', app: 'ResolvIA', diz: 'todo mês' }, { id: 'b', nome: 'Garantia da soundbar', app: '' }], mudos: ['CronologIA'] });
        await clica('[data-ficou-denovo]'); res.push(topo().querySelectorAll('[data-ficou]').length, /O CronologIA não respondeu/.test(tx('[data-slot="ficou"]')));
        await clica('[data-ficou="a"]'); await clica('[data-ficou="b"]'); await clica('[data-ficou="b"]'); res.push(topo().querySelector('[data-f="ficou"]').dataset.valFixo, topo().querySelector('[data-ficou="b"]').getAttribute('aria-pressed'));
        // procurar de novo: o marcado que não veio mais sai da escolha
        F('GET', '/ficou$', { itens: [{ id: 'b', nome: 'Garantia da soundbar', app: 'CronologIA' }], mudos: ['ResolvIA', 'EconomIA', 'MemorIA'] }); await clica('[data-ficou-denovo]');
        res.push(topo().querySelector('[data-f="ficou"]').dataset.valFixo, /ResolvIA, EconomIA e MemorIA não responderam/.test(tx('[data-slot="ficou"]')));
        F('GET', '/ficou$', { itens: [], mudos: [] }); await clica('[data-ficou-denovo]'); res.push(tx('[data-slot="ficou"]')); topo().querySelector('[data-slot="ficou"]').click();
        // o que falta: o valor, a data e a escolha do recebimento
        const f = topo().querySelector('[data-vd]'); f.valor.value = ''; __H.length = 0; await clica('[data-ok]'); res.push(tx('[data-err]')); f.valor.value = '500'; f.valor.dispatchEvent(new Event('input', { bubbles: true })); res.push(topo().querySelector('[data-err]').hidden);
        await clica('[name="vd-dia"][value="outra"]'); await clica('[data-ok]'); res.push(tx('[data-err]')); await clica('[data-day="' + T.diaMais(0) + '"]'); res.push(tx('[data-outra-l]') === T.dataCurta(T.diaMais(0)));
        await clica('[data-ok]'); res.push(tx('[data-err]'), __H.length); return res"""),
         [True, True, 2, True, "1 marcado", "false", "Nada", True, "Nada deste item nos outros módulos.", "Coloque o valor da venda.", True, "Escolha a data.", True, "Escolha se o recebimento vai para o GerencIA.", 0],
         "Vendido: o que parar, os apps que não responderam e o que falta preencher")
    vendido = "{ id: 'sal-009', name: 'Soundbar', soldValue: 500, soldAt: T.diaMais(0), soldParou: [{ id: 'a' }] }"
    r.eq(await js(f"""const res = []; const it = IT('sal-009'); let foi;
        F('GET', '/ficou$', {{ itens: [{{ id: 'a', nome: 'Limpar a soundbar', app: 'ResolvIA' }}], mudos: [] }}); await clica('[data-x]', 100); await resp('descartar'); await ate(() => !topo());
        const abre = async () => {{ T.openVendido(it); await dorme(80); await clica('[data-ficou="a"]'); topo().querySelector('[name="valor"]').value = '500'; await clica('[name="vd-rec"][value="sim"]'); }};
        await abre(); F('POST', '/sell$', {{ __erro: 'Sem rede.' }}); await clica('[data-ok]'); res.push(tx('[data-err]'), tx('[data-ok]'), topo().querySelector('[data-ok]').disabled);
        // vendeu, mas o GerencIA e um app não aceitaram: diz os dois
        F('POST', '/sell$', (b) => {{ foi = b; return {{ rev: T.S.rev, sold: {vendido}, erro_gerencia: 'está fora do ar', erro_parar: 'o ResolvIA não respondeu' }}; }}); await clica('[data-ok]', 200); res.push(foi.receber, foi.parar, ultimo(), !!IT('sal-009'));
        F('POST', '/restore$', {{ rev: T.S.rev, item: it, erro_voltar: 'o ResolvIA não respondeu' }}); await T.desfazerVenda('sal-009'); res.push(ultimo(), !!IT('sal-009'));
        // vendeu com tudo: o recebimento foi e a rotina parou; o Desfazer traz tudo
        F('POST', '/sell$', {{ rev: T.S.rev, sold: {{ ...{vendido}, soldReceived: 'gerencia' }}, recebido: true, parou: 2 }}); await abre(); await clica('[data-ok]', 200); res.push(ultimo());
        F('POST', '/restore$', {{ rev: T.S.rev, item: it, voltaram: 1 }}); await acao(200); res.push(ultimo());
        F('POST', '/sell$', {{ rev: T.S.rev, sold: {{ ...{vendido}, soldParou: undefined }}, parou: 1 }}); await abre(); await clica('[data-ok]', 200); res.push(ultimo());
        F('POST', '/restore$', {{ __erro: 'Sem rede.' }}); await T.desfazerVenda('sal-009'); res.push(ultimo()); return res"""),
         ["Sem rede.", "Vendido", False, True, ["a"], "Vendido. O recebimento não foi para o GerencIA: está fora do ar Não parou: o ResolvIA não respondeu", False,
          "De volta ao inventário. Nos outros módulos, não voltou: o ResolvIA não respondeu", True, "Vendido. O recebimento foi para o GerencIA. 2 coisas pararam nos outros módulos.",
          "De volta ao inventário. O que tinha parado nos outros módulos também voltou. O recebimento continua no GerencIA.", "Vendido. 1 coisa parou nos outros módulos.", "Sem rede."],
         "Vendido: o que deu certo e o que não deu, e o Desfazer")

    # -- os Vendidos: Parar o resto, Lançar no GerencIA e Apagar
    r.eq(await js(f"""const res = []; const v = {vendido}; T.S.sold = [{{ ...v, soldParou: [] }}, {{ id: 'outro', name: 'Outro', soldValue: 1, soldAt: '2026-01-02' }}]; T.openPararResto('nao-ha'); res.push(!!topo());
        const abre = async () => {{ T.openPararResto('sal-009'); await dorme(80); await clica('[data-ficou="a"]'); }};
        await abre(); res.push(tx('[data-ok]')); F('POST', '/parar$', {{ __erro: 'Sem rede.' }}); await clica('[data-ok]'); res.push(tx('[data-err]'), tx('[data-ok]')); topo().querySelector('.help').click(); await fecha();
        let foi; F('POST', '/parar$', (b) => {{ foi = b; return {{ rev: T.S.rev, sold: v, parou: 1, erro_parar: 'o EconomIA não respondeu' }}; }}); await abre(); await clica('[data-ok]', 200); res.push(foi, ultimo());
        T.S.sold[0].soldParou = []; F('POST', '/parar$', (b) => {{ foi = b; return {{ rev: T.S.rev, sold: v, parou: 1 }}; }}); await abre(); await clica('[data-ok]', 200); res.push(ultimo());
        F('POST', '/parar$', (b) => {{ foi = b; return {{ rev: T.S.rev, sold: v, erro_voltar: 'o ResolvIA não respondeu' }}; }}); const bt = [...document.querySelectorAll('#toasts .toast button')].pop(); bt.click(); await dorme(100); res.push(foi, ultimo());
        F('POST', '/parar$', {{ rev: T.S.rev, sold: v }}); await abre(); await clica('[data-ok]', 200); res.push(document.querySelectorAll('#toasts .toast:last-child button.tact, #toasts .toast:last-child [data-ta]').length);
        F('POST', '/receber$', {{ __erro: 'O GerencIA não respondeu.' }}); await T.receberVenda('sal-009'); res.push(ultimo()); F('POST', '/receber$', {{ rev: T.S.rev, sold: {{ ...v, soldReceived: 'gerencia' }} }}); await T.receberVenda('sal-009'); res.push(ultimo(), T.S.sold[0].soldReceived);
        await T.apagarVendido('nao-ha'); const q = T.apagarVendido('sal-009'); await dorme(60); await clica('.dlg-f .btn:not(.danger)'); await q; res.push(T.S.sold.length);
        F('DELETE', '^api/sold/', {{ __erro: 'Não apagou.' }}); const q2 = T.apagarVendido('sal-009'); await dorme(60); await clica('.dlg-f .btn.danger'); await q2; res.push(ultimo(), T.S.sold.length);
        F('DELETE', '^api/sold/', {{ rev: T.S.rev }}); const q3 = T.apagarVendido('sal-009'); await dorme(60); await clica('.dlg-f .btn.danger'); await q3; res.push(ultimo(), T.S.sold.length); return res"""),
         [False, "Parar 1", "Sem rede.", "Parar", {"ids": ["a"]}, "1 coisa parou nos outros módulos. Não parou: o EconomIA não respondeu", "1 coisa parou nos outros módulos",
          {"voltar": 1}, "Não voltou: o ResolvIA não respondeu", 0, "O GerencIA não respondeu.", "Recebimento lançado no GerencIA", "gerencia", 2, "Não apagou.", 2, "Apagado dos vendidos", 1],
         "os Vendidos: Parar o resto, o recebimento e o Apagar")

    # -- os aparelhos do Home Assistant
    ap = [{"ids": ["d1"], "nome": "Lâmpada Exemplo", "marca": "Marca A", "modelo": "M1", "area": "Garagem", "comodo": ""}, {"ids": ["d2"], "nome": "Sensor Exemplo", "area": "", "comodo": ""},
          {"ids": ["d3"], "nome": "Tomada Exemplo", "area": "Sala de estar", "comodo": "sala", "pilha": {"tipo": "AA", "n": 2}}]
    r.eq(await js("""const res = []; Flimpa(); F('GET', '^api/aparelhos$', { __erro: 'O Home Assistant não respondeu.' }); await T.openAparelhos(); res.push(/não respondeu/.test(tx('[data-slot="ap"]')));
        F('GET', '^api/aparelhos$', {}); await clica('[data-ap-denovo]'); res.push(tx('[data-slot="ap"]')); await fecha();
        F('GET', '^api/aparelhos$', { aparelhos: arg }); await T.openAparelhos(); res.push(topo().querySelectorAll('[data-ap]').length, tx('[data-ok]'));
        // o sem cômodo precisa de um; o da área que não existe cria o cômodo
        await clica('[data-ap="d2"]'); __H.length = 0; await clica('[data-ok]'); res.push(ultimo(), __H.length); await clica('[data-ap-sala="cozinha"][data-area=""]'); await clica('[data-ap="d1"]'); res.push(tx('[data-ok]'));
        // no meio, o servidor para: o cômodo criado some e nada fica pela metade
        F('POST', '^api/items/batch$', { __erro: 'O disco está cheio.' }); const n = T.S.rooms.length; await clica('[data-ok]', 0); await ate(() => ultimo() === 'O disco está cheio.'); await ate(() => !topo().querySelector('[data-ok]').disabled);
        res.push(T.S.rooms.length - n, tx('[data-ok]'), __H.map((h) => h.split('/').slice(0, 2).join('/')));
        // e se nem o Desfazer passar, a janela volta do mesmo jeito
        F('DELETE', '^api/rooms/', { __erro: 'Sem rede.' }); await clica('[data-ok]', 0); await dorme(60); await ate(() => !topo().querySelector('[data-ok]').disabled); res.push(ultimo()); return res""", ap),
         [True, "O Home Assistant não tem nenhum aparelho.", 3, "Adicionar", "Escolha o cômodo de Sensor Exemplo.", 0, "Adicionar 2 itens", 0, "Adicionar 2 itens", ["POST api/rooms", "POST api/items", "DELETE api/rooms"], "O disco está cheio."],
         "os aparelhos: o que não veio, o cômodo que falta e o adicionar que para no meio")
    r.eq(await js("""const res = []; Flimpa(); F('GET', '^api/aparelhos$', { aparelhos: arg }); await T.loadData(); T.derive(); await clica('[data-ap="d1"]'); await clica('[data-ap="d2"]'); await clica('[data-ap="d3"]');
        // sair com um marcado pergunta; Salvar adiciona
        await clica('[data-x]', 200); await resp('salvar'); await ate(() => /item adicionado|itens adicionados/.test(ultimo())); res.push(ultimo()); const novo = T.D.items.find((i) => i.name === 'Tomada Exemplo'); res.push(novo && [novo.room, novo.cat]);
        await acao(0); await ate(() => !T.D.items.some((i) => i.name === 'Tomada Exemplo')); res.push(T.D.items.some((i) => i.name === 'Tomada Exemplo')); return res""", ap),
         ["1 item adicionado", ["sala", "eletronicos"], False], "os aparelhos: o Salvar da pergunta adiciona, e o Desfazer tira")
    r.eq(await js("""const res = []; await T.openAparelhos(); await clica('[data-ap-liga="d3"]', 100); await clica('[data-vid="coz-005"]', 0); await aviso('Tomada Exemplo associado a'); res.push(ultimo(), IT('coz-005').ha, IT('coz-005').pilha);
        await clica('[data-ap-solta="d3"]', 0); await aviso('Tomada Exemplo desassociado'); res.push((IT('coz-005').ha || []).length); await acao(0); await ate(() => (IT('coz-005').ha || []).length); res.push(IT('coz-005').ha);
        F('PUT', '^api/items/', { __erro: 'Sem rede.' }); await clica('[data-ap-solta="d3"]'); res.push(ultimo(), IT('coz-005').ha); Flimpa(); await fecha(); return res"""),
         ["Tomada Exemplo associado a Micro-ondas 30 L", ["d3"], {"tipo": "AA", "n": 2}, 0, ["d3"], "Sem rede.", ["d3"]], "associar e desassociar um aparelho de um item")

    # -- os Anexos de um vendido
    r.eq(await js("""const res = []; T.openAnexosVendido('nao-ha'); res.push(!!topo()); T.S.settings.anexos = true; T.S.sold = [{ id: 'v9', name: 'Rádio Exemplo', soldValue: 10, soldAt: '2026-01-02' }];
        T.openAnexosVendido('v9'); await dorme(80); res.push(!!topo()); await clica('[data-x]', 200); res.push(!!topo()); return res"""), [False, True, False], "os Anexos de um vendido abrem e fecham")
    await ctx.close()
    await b.close()


main("e2e_cob_vender", body)
