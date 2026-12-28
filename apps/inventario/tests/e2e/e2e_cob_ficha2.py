"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): o que a ficha mostra de outros apps e da IA: o Consertar ou trocar?
(o palpite, a pesquisa que falha, a janela fechada no meio), o carro do CronologIA, as Anotações do MemorIA, as tarefas e a
janela de outro app dentro desta (a que não abre, a que salva), a lista de compras do EconomIA e o Identificar com IA. O que
vem de fora é trocado por dentro (o window.F) e a janela do outro app é uma página inventada. Os dias são contados de hoje."""
from e2e_lib import INV_FAKE, main

JANELA = """<!doctype html><meta charset="utf-8"><body><div class="sheet" style="height:120px;overflow:hidden;padding-bottom:10px"><p style="margin:0;height:60px">Janela inventada</p></div>
<script>window.diz = (o) => parent.postMessage(o, location.origin); window.VEIO = []; addEventListener('message', (e) => VEIO.push(e.data));</script>"""


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "garantia": True, "cons_comodo": True})
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    ids = {"cafe": r.api("POST", "api/items", {"room": cons, "name": "Café Exemplo", "dur": 30, "usedIn": ["cozinha"]})["item"]["id"]}
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", sem_csp=True)

    async def janela(route):
        await route.fulfill(content_type="text/html; charset=utf-8", body=JANELA)
    await ctx.route("**/janela-inventada/**", janela)
    await r.por_dentro(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.ID = arg; window.IT = (id) => T.D.itemById.get(ID[id] || id); window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { document.querySelectorAll('#toasts').forEach((t) => { t.textContent = ''; }); };
      window.lim = (e) => (e ? e.textContent.trim().replace(/\\s+/g, ' ') : null); window.tx = (s, de) => lim((de || document).querySelector(s)); window.txs = (s, de) => [...(de || document).querySelectorAll(s)].map(lim);
      window.sai = async () => { while (topo()) { T.finalize(T.stack[T.stack.length - 1]); await dorme(40); } };
      window.ficha = async (id) => { if (!T.sheet && location.hash !== '#/') { location.hash = '#/'; await dorme(60); } location.hash = '#/i/' + (ID[id] || id); await ate(() => T.sheet && T.sheet.itemId === (ID[id] || id)); await dorme(60); };
      window.parte = (s) => document.querySelector('dialog.sheet [data-slot="' + s + '"]'); window.toca = async (s, ms = 60) => { const e = document.querySelector('dialog.sheet ' + s); if (e) e.click(); await dorme(ms); return !!e; };
      window.dia = (n) => T.diaMais(n); window.br = (n) => T.garBr(T.diaMais(n)); F('GET', '^api/resolvia/tarefas', { tarefas: [] }); return true""", ids)

    # -- Consertar ou trocar?: o que o servidor sabe, o palpite, sem resposta e a pesquisa do preço de um novo
    r.eq(await js("""const res = []; const C = (o) => F('GET', '^api/conserto', o); const kp = () => txs('[data-slot="cst-dados"] .kpi', topo()); const palp = () => (topo().querySelector('[data-slot="cst-palp"]').hidden ? null : tx('[data-slot="cst-palp"]', topo()));
        const poe = async (v, ms = 450) => { const i = topo().querySelector('#cst-preco'); i.value = v; i.dispatchEvent(new Event('input', { bubbles: true })); await dorme(ms); };
        C({ __erro: 'Sem resposta do servidor.' }); T.openConserto(IT('sal-007')); await dorme(60); res.push(tx('[data-slot="cst-dados"]', topo())); C({ pesquisar: true, usado: { valor: 900, em: dia(0) }, idade: { meses: 0, certa: false }, garantia: { ate: dia(-3), dias: -3 }, servico: { ate: dia(20), quem: 'Oficina Exemplo' } }); await poe('200'); res.push(kp().length, /Novo/.test(kp().join()), /acabou/.test(kp().join()), /Oficina Exemplo/.test(kp().join()), palp());
        C({ __erro: 'Caiu.' }); await poe('300'); res.push(palp()); C({ pesquisar: true, garantia: { ate: dia(0), dias: 0 } }); topo().querySelector('[data-cst]').requestSubmit(); await dorme(60); res.push(/acaba hoje/.test(kp().join())); C({ pesquisar: true, garantia: { ate: dia(1), dias: 1 }, idade: { meses: 1 } }); await poe('310'); res.push(/falta 1 dia/.test(kp().join()), /1 mês/.test(kp().join())); await poe(''); res.push(palp());
        // a pesquisa: não começou, não respondeu, deu erro, não achou
        const novo = () => tx('[data-slot="cst-novo"]', topo()); F('DELETE', '^api/mercado', {}); F('POST', '^api/mercado$', { __erro: 'A IA está desligada.' }); await clica('[data-cst-novo]', 100); res.push(novo()); F('POST', '^api/mercado$', { id: 'm1' }); F('GET', '^api/mercado/m1$', { __erro: 'Sem rede.' }); await clica('[data-cst-novo]', 100); res.push(novo());
        F('GET', '^api/mercado/m1$', { stage: 'error' }); await clica('[data-cst-novo]', 100); res.push(novo()); F('GET', '^api/mercado/m1$', { stage: 'done', mercado: {} }); await clica('[data-cst-novo]', 100); res.push(novo());
        // fechou a janela no meio: a pesquisa para no servidor
        F('GET', '^api/mercado/m1$', { stage: 'busy' }); __H.length = 0; await clica('[data-cst-novo]', 80); await clica('[data-cst-novo]', 20); await sai(); await dorme(60); res.push(Fviu('DELETE api/mercado/m1')); return res"""),
         ["Sem resposta do servidor.", 4, True, True, True, "Sem o preço de um novo nem o valor do item, não há com o que comparar.", "Caiu.", True, True, True, None, "A IA está desligada.Pesquisar de novo", "Sem rede.Pesquisar de novo",
          "Não consegui pesquisar.Pesquisar de novo", "Não achei o preço de um novo.Pesquisar de novo", True], "o Consertar ou trocar?: os dados, o palpite e a pesquisa que falha")

    # -- o carro do CronologIA
    r.eq(await js("""const res = []; T.S.carros = new Set(['sal-009']); const G = (o) => F('GET', '^api/cronologia/carro', o), p = () => lim(parte('item-carro')); G({ __erro: 'O CronologIA não respondeu.' }); await ficha('sal-009'); res.push(p()); G({ carro: null }); await toca('[data-act="de-novo"][data-de="carro"]'); res.push(p());
        G({ carro: { km: 50000, manutencoes: [{ nome: 'Óleo', limite_km: 48000 }, { nome: 'Pneus', por: 'km', limite_km: 60000 }, { nome: 'Freio', por: 'km', limite_km: 70000, data: dia(40) }, { nome: 'Filtro', data: dia(20), limite_km: 55000 }, { nome: 'Correia', data: dia(-2) }] }, painel: '/painel-inventado' }); T.loadCarro(IT('sal-009')); await dorme(40);
        res.push(txs('.consertos .ttx span', parte('item-carro')).map((x) => x.replaceAll(br(40), 'D40').replaceAll(br(20), 'D20').replaceAll(br(-2), 'D-2'))); const abriu = []; const o = window.open; window.open = (u) => { abriu.push(u); }; await toca('[data-act="carro-abrir"]'); window.open = o; res.push(abriu);
        G({ carro: { km: 0, manutencoes: [] } }); T.loadCarro(IT('sal-009')); await dorme(40); res.push(p()); T.S.carros = new Set(); return res"""),
         ["Carro no CronologIAO CronologIA não respondeu.Tentar de novo", "", ["Passou dos 48.000 km", "Aos 60.000 km", "Aos 70.000 km, por volta de D40", "Até D20 ou 55.000 km", "Venceu em D-2"], ["/painel-inventado/mais/rotinas"], "Carro no CronologIA"],
         "o carro do CronologIA: o que vence, por quilômetro e por data")

    # -- as Anotações do MemorIA
    r.eq(await js("""const res = []; T.S.memoria = true; T.S.settings.memoria = true; T.S.memoriaPainel = ''; T.S.memoriaTela = ''; const G = (o) => F('GET', '^api/memoria/anotacoes', o); G({ __erro: 'O MemorIA não respondeu.' }); await ficha('sal-007'); res.push(lim(parte('anotacoes-lista'))); G({ anotacoes: [] }); await toca('[data-act="de-novo"][data-de="anotacoes"]'); res.push(lim(parte('anotacoes-lista')));
        G({ anotacoes: [{ bloco_id: 'b/1', bloco: 'Sala', papel: 'estranho', folhas: 0, arquivado: true }, { bloco_id: 'b2', bloco: 'Manual', cor: 'azul', papel: 'liso', letra: 'normal', folhas: 2, atualizada: '2026-03-02', titulo: 'Controle', texto: Array(12).fill('linha').join('\\n') }, { bloco_id: 'b3', bloco: 'Um', folhas: 1, trecho: 'Só o trecho' }] });
        T.loadAnotacoes(IT('sal-007')); await dorme(40); res.push(txs('.atx', parte('anotacoes-lista')), !!parte('anotacoes-lista').querySelector('.papel-liso.normal.longa'), !!parte('anotacoes-lista').querySelector('.papel-pautado'));
        await toca('[data-act="folha-toda"]'); res.push(tx('.folha-toda span', parte('anotacoes-lista'))); await toca('[data-act="folha-toda"]'); res.push(tx('.folha-toda span', parte('anotacoes-lista')));
        const abriu = []; const o = window.open; window.open = (u) => { abriu.push(u); }; await toca('[data-act="anotacao-abrir"]'); T.S.memoriaPainel = '/painel-memoria'; await toca('[data-act="anotacao-abrir"]'); window.open = o; res.push(abriu); return res"""),
         ["O MemorIA não respondeu.Tentar de novo", "Nenhum bloco ligado a este item. No MemorIA, escolha o equipamento no Ajustes do bloco.", ["Sala · arquivado Sem folhas", "Manual 2 folhas · 02/03/2026", "Um 1 folha"], True, True, "Ler menos", "Ler tudo", ["/painel-memoria/bloco/b%2F1"]],
         "as Anotações do MemorIA: o papel do bloco, a folha longa e o abrir no MemorIA")

    # -- a janela de outro app: a que não abre, a que salva, a que fecha
    r.eq(await js("""const res = []; const st0 = window.setTimeout; window.RAPIDO = true; window.setTimeout = (f, ms, ...a) => st0(f, RAPIDO && ms === 10000 ? 200 : ms, ...a); T.S.memoriaTela = '/janela-inventada/memoria'; T.S.resolvia = true; T.S.resolviaTela = '/janela-inventada/resolvia'; T.S.cronologiaTela = ''; const it = IT('sal-007');
        const quadro = async () => { await ate(() => { const q = topo() && topo().querySelector('iframe'); return q && q.contentWindow && q.contentWindow.diz; }); return topo().querySelector('iframe').contentWindow; }; const acaba = () => ate(() => !document.querySelector('dialog[open].rv-quadro'));
        // não respondeu: diz qual, ou abre a janela daqui
        await sai(); limpaAviso(); T.openNovaFolha(it); await aviso('O MemorIA'); res.push(ultimo()); const t = { tarefa: 'Limpar o filtro', lista: 'todo.casa', uid: '' }; limpaAviso(); T.openNovoResolvia(it, t); await aviso('O ResolvIA'); res.push(ultimo()); T.openNovoResolvia(it); await ate(() => document.querySelector('[data-tn]')); res.push(!!document.querySelector('[data-tn]')); await sai();
        T.S.cronologiaTela = '/janela-inventada/cronologia'; const c = { ...t, cal: 'calendar.casa', ev: 'e1' }; T.S.resolviaTela = ''; limpaAviso(); T.abrirTarefa(it, c); await aviso('O CronologIA'); res.push(ultimo()); T.S.resolviaTela = '/janela-inventada/resolvia'; RAPIDO = false;
        // salvou, sem dizer o nome
        const salva = async (abre, o = { novo: 'salvo' }) => { limpaAviso(); abre(); const w = await quadro(); w.diz({ novo: 'pronto' }); await ate(() => topo().classList.contains('pronto')); const h = topo().style.height; w.diz(o); await acaba(); await dorme(80); return [ultimo(), h]; };
        res.push((await salva(() => T.openNovaFolha(it)))[0], await salva(() => T.openNovoResolvia(it)), (await salva(() => T.openNovoResolvia(it, t)))[0], (await salva(() => T.abrirTarefa(it, c)))[0], (await salva(() => T.openNovoResolvia(it), { novo: 'salvo', nome: 'Trocar a pilha' }))[0], (await salva(() => T.openNovoResolvia(it), { novo: 'fechou' }))[0]);
        // o CronologIA não achou o evento: a tarefa abre no ResolvIA
        limpaAviso(); T.abrirTarefa(it, c); let w = await quadro(); w.diz({ novo: 'fechou', erro: 'nao-achei' }); await ate(() => { const q = topo() && topo().querySelector('iframe'); return q && /editar=/.test(q.src) && /resolvia/.test(q.src); }); res.push(tx('.rv-espera', topo())); w = await quadro();
        // antes do pronto, fecha direto; depois, quem fecha é a janela de lá; uma mensagem que não é dela não conta
        w.diz('outra coisa'); window.postMessage({ novo: 'salvo' }, location.origin); w.diz({ novo: 'pronto' }); await ate(() => topo().classList.contains('pronto')); T.requestClose(T.stack[T.stack.length - 1]); await ate(() => w.VEIO.length); res.push(w.VEIO, !!topo()); w.diz({ novo: 'fechou' }); await acaba();
        T.openNovoResolvia(it); await dorme(40); T.requestClose(T.stack[T.stack.length - 1]); await acaba(); res.push(!!document.querySelector('.rv-quadro[open]'));
        // sem nada para medir, a janela fica como está
        res.push(T.alturaDentro({ get contentDocument() { throw new Error('outra origem'); } }), T.alturaDentro({ contentDocument: null })); window.setTimeout = st0; await sai(); return res"""),
         ["O MemorIA não abriu. Tente de novo.", "O ResolvIA não abriu. Tente de novo.", True, "O CronologIA não abriu. Tente de novo.", "Folha criada no MemorIA", ["Tarefa criada no ResolvIA", "70px"], "Tarefa salva no ResolvIA: Limpar o filtro", "Salvo no CronologIA: Limpar o filtro",
          "Tarefa criada no ResolvIA: Trocar a pilha", "", "Abrindo o ResolvIA…", [{"novo": "fechar"}], True, False, 0, 0], "a janela de outro app: a que não abre, a que salva e a que fecha")

    # -- as tarefas da ficha e a Nova tarefa daqui
    r.eq(await js("""const res = []; T.S.resolviaTela = ''; T.S.cronologiaTela = ''; const G = (o) => F('GET', '^api/resolvia/tarefas', o); G({ __erro: 'O ResolvIA não respondeu.' }); T.TAREFAS.st = null; await ficha('sal-009'); await ficha('sal-007'); T.loadTarefas(IT('sal-007'), true); await dorme(40); res.push(lim(parte('tarefas-lista')));
        const L = [{ tarefa: 'Limpar', lista: 'todo.casa', uid: 'u1', prazo: dia(1) }, { tarefa: 'Trocar o cabo', lista: 'todo.casa', prazo: dia(-3) }, { tarefa: 'Medir', lista: 'todo.casa', prazo: dia(0) }]; G({ tarefas: L, consertos: [{ nome: 'Oficina Exemplo', fone: '5500000000000', data: '2026-03-02', valor: 80, garantia: dia(-1) }] }); await toca('[data-act="de-novo"][data-de="tarefas"]'); res.push(/amanhã/.test(lim(parte('tarefas-lista'))), /atrasada desde/.test(lim(parte('tarefas-lista'))), /hoje/.test(lim(parte('tarefas-lista'))));
        res.push(parte('item-consertos').querySelector('.con-zap').getAttribute('href'), /A garantia acabou em/.test(lim(parte('item-consertos')))); let foi; F('POST', 'resolvia/concluir$', (b) => { foi = b; return {}; }); G({ tarefas: L.slice(1) }); await toca('[data-act="tarefa-concluir"]', 100); res.push(foi, ultimo(), parte('tarefas-lista').querySelectorAll('.trow').length);
        F('POST', 'resolvia/concluir$', { __erro: 'O Home Assistant não respondeu.' }); await toca('[data-act="tarefa-concluir"]', 100); res.push(ultimo(), parte('tarefas-lista').querySelectorAll('.trow').length);
        // a Nova tarefa: sem lista, sem nome, sem a data, a ligação que fica para depois e o erro
        F('GET', 'resolvia/listas$', { listas: [] }); await toca('[data-act="tarefa-nova"]', 100); const er = () => { const e = topo().querySelector('[data-err]'); return e.hidden ? '' : e.textContent; }; res.push(er()); await sai(); await ficha('sal-007');
        F('GET', 'resolvia/listas$', { listas: [{ id: 'todo.casa', nome: 'Casa', prazo: true, cor: '#336699' }, { id: 'todo.lar', nome: 'Lar' }] }); await toca('[data-act="tarefa-nova"]', 100); await clica('[data-ok]'); res.push(er()); const nome = (v) => { const i = topo().querySelector('#tn-nome'); i.value = v; i.dispatchEvent(new Event('input', { bubbles: true })); }; nome('Trocar a pilha'); res.push(er());
        await clica('input[name="prazo"][value="outra"]'); await clica('[data-ok]'); res.push(er()); await clica('[data-day]'); const d = topo().querySelector('[data-outra-l]').textContent; await clica('input[name="prazo"][value="outra"]'); res.push(/^\\d\\d\\/\\d\\d\\/\\d{4}$/.test(d), !!topo().querySelector('.tcal')); 
        F('POST', 'resolvia/tarefa$', { __erro: 'Sem rede.' }); await clica('[data-ok]', 100); res.push(er()); F('POST', 'resolvia/tarefa$', { nome_lista: 'Casa', ligada: false, prazo_depois: true }); await clica('[data-outro]', 100); res.push(ultimo(), topo().querySelector('#tn-nome').value); nome('Outra'); F('POST', 'resolvia/tarefa$', { nome_lista: 'Casa', ja_existia: true, tarefa: 'Outra' }); await clica('[data-ok]', 200); res.push(ultimo()); await sai(); return res"""),
         ["O ResolvIA não respondeu.Tentar de novo", True, True, True, "https://wa.me/5500000000000", True, {"item": "sal-007", "lista": "todo.casa", "uid": "u1", "tarefa": "Limpar"}, "Tarefa concluída: Limpar", 2, "O Home Assistant não respondeu.", 2,
          "Nenhuma lista do ResolvIA aceita tarefa nova.", "Dê um nome à tarefa.", "", "Escolha a data.", True, True, "Sem rede.", "Tarefa criada em Casa. O ResolvIA não respondeu: a ligação com o item e o prazo vão depois.", "", "Outra já estava em Casa: agora ligada a este item também"],
         "as tarefas da ficha: concluir, a Nova tarefa, sem lista e sem resposta")

    # -- a lista de compras do EconomIA
    r.eq(await js("""const res = []; T.S.economia = true; const P = (o) => F('POST', '^api/economia/compras$', o), G = (o) => F('GET', '^api/economia/compras', o), p = () => lim(parte('compras-lista')); G({ __erro: 'O EconomIA não respondeu.' }); await ficha('cafe'); res.push(p()); G({ compras: { na_lista: false, vezes: 3, ultima: '2026-03-02', item: 'Café Exemplo 500 g', reposicao: { texto: 'A cada 30 dias', proxima: '2026-04-02' }, listas: ['Mercado', 'Feira'], lista_padrao: 'Mercado' } }); await toca('[data-act="de-novo"][data-de="compras"]'); res.push(txs('.clist li', parte('compras-lista')));
        const feitos = []; const volta = (o) => P((b) => { feitos.push([b.acao, b.lista || '', !!b.desfazer]); return { compras: { na_lista: true, listas: ['Mercado', 'Feira'], lista_padrao: 'Mercado', ...o } }; }); P({ __erro: 'Sem rede.' }); await toca('[data-act="compra-fazer"][data-acao="lista"]'); res.push(ultimo()); volta({}); await toca('[data-act="compra-fazer"][data-acao="lista"]'); res.push(ultimo(), txs('.clistas-b .btn.on', parte('compras-lista')));
        await toca('[data-act="compra-fazer"][data-lista="Mercado"]'); await toca('[data-act="compra-fazer"][data-lista="Feira"]'); res.push(txs('.clistas-b .btn.on', parte('compras-lista')).length, feitos.length); volta({ na_lista: false }); await toca('[data-act="compra-fazer"][data-acao="tirar_lista"]'); res.push(ultimo()); volta({}); await acao(); res.push(ultimo(), feitos.at(-1));
        volta({ na_lista: false }); await toca('[data-act="compra-fazer"][data-acao="tirar_lista"]'); P({ __erro: 'Sem rede.' }); await acao(); res.push(ultimo()); G({ compras: { na_lista: false } }); T.COMPRAS.st = null; T.loadCompras(IT('cafe')); await dorme(40); volta({ reposicao: { texto: 'A cada 30 dias', na_hora: true } }); await toca('[data-act="compra-fazer"][data-acao="repor"]'); res.push(ultimo(), /na hora de repor/.test(p())); await toca('[data-act="compra-fazer"][data-acao="tirar_repor"]'); res.push(ultimo()); return res"""),
         ["O EconomIA não respondeu.Tentar de novo", ["Lista de comprasFora da lista · Café Exemplo 500 g", "Última compra02/03/2026 · 3 compras", "ReposiçãoA cada 30 dias · volta em 02/04/2026"], "Sem rede.", "Na lista de compras do EconomIA.", ["Mercado"], 2, 2, "Tirado da lista de compras.",
          "Na lista de compras do EconomIA.", ["lista", "", True], "Sem rede.", "Na Reposição do EconomIA.", True, "Tirado da Reposição."], "a lista de compras na ficha: em qual lista, tirar, desfazer e repor")
    r.eq(await js("""const res = []; await sai(); location.hash = '#/consumiveis'; await dorme(100); const it = IT('cafe'), P = (o) => F('POST', '^api/economia/compras$', o), G = (o) => F('GET', '^api/economia/compras', o); T.NA_LISTA.clear(); const feitos = []; const volta = (o = {}) => P((b) => { feitos.push([b.acao, b.lista || '']); return { compras: { na_lista: b.acao === 'lista', ...o } }; }); volta();
        // o botão da linha: põe, desfaz, tira, desfaz
        limpaAviso(); G({ compras: { na_lista: false } }); await T.linhaCompra(it); res.push(ultimo()); await acao(); res.push(ultimo()); await T.linhaCompra(it); P({ __erro: 'Sem rede.' }); await acao(); res.push(ultimo()); volta(); G({ compras: { na_lista: true } }); await T.linhaCompra(it); res.push(ultimo()); await acao(); res.push(ultimo()); await T.linhaCompra(it); P({ __erro: 'Sem rede.' }); await acao(); res.push(ultimo()); volta();
        // alguém já tinha posto, ou já tinha tirado
        T.NA_LISTA.clear(); await T.linhaCompra(it); res.push(ultimo(), T.NA_LISTA.has(it.id)); G({ compras: { na_lista: false } }); await T.linhaCompra(it); res.push(ultimo()); G({ __erro: 'O EconomIA não respondeu.' }); const b = document.createElement('button'); document.querySelector('#view').append(b); b.focus(); await T.linhaCompra(it, b); res.push(ultimo(), b.disabled, document.activeElement === b); b.disabled = true; __H.length = 0; await T.linhaCompra(it, b); res.push(__H.length); b.remove();
        // com mais de uma lista: já entra na de sempre, e a janela põe em outra
        T.NA_LISTA.clear(); feitos.length = 0; G({ compras: { na_lista: false, listas: ['Mercado', 'Feira', 'Farmácia'], lista_padrao: 'Mercado' } }); await T.linhaCompra(it); await dorme(60); res.push(txs('[data-lc-lista][aria-pressed="true"]', topo())); await clica('[data-lc-lista="Mercado"]'); await clica('[data-lc-lista="Feira"]'); res.push(txs('[data-lc-lista][aria-pressed="true"]', topo()), [...feitos]); P({ __erro: 'Sem rede.' }); await clica('[data-lc-lista="Farmácia"]'); res.push(ultimo(), topo().querySelectorAll('[aria-pressed="true"]').length); await clica('[data-x]', 200);
        volta(); T.NA_LISTA.clear(); G({ compras: { na_lista: false, listas: ['A', 'B'], lista_padrao: 'Sumiu' } }); await T.linhaCompra(it); await dorme(60); res.push(topo().querySelectorAll('[aria-pressed="true"]').length); await sai(); return res"""),
         ["Na lista de compras do EconomIA.", "Tirado da lista de compras.", "Sem rede.", "Café Exemplo saiu da lista de compras.", "Na lista de compras do EconomIA.", "Sem rede.", "Na lista de compras do EconomIA.", True, "Café Exemplo já não estava na lista de compras.", "O EconomIA não respondeu.", False, True, 0,
          ["Mercado"], ["Mercado", "Feira"], [["lista", "Mercado"], ["lista", "Feira"]], "Sem rede.", 2, 0], "o carrinho da linha: põe, tira, desfaz e em qual lista")

    # -- o Identificar com IA
    r.eq(await js("""const res = []; const foto = await new Promise((ok) => { const c = document.createElement('canvas'); c.width = c.height = 8; c.getContext('2d').fillRect(0, 0, 8, 8); c.toBlob(ok, 'image/jpeg'); }); const f = await T.uploadPhoto(new File([foto], 'a.jpg', { type: 'image/jpeg' })); const poe = async (id, o) => { const r = await T.API.put('api/items/' + (ID[id] || id), o); T.upsertItem(r.item); T.derive(); }; await poe('sal-009', { photos: [f], value: 650 }); await poe('cafe', { photos: [f] });
        const er = () => { const e = topo().querySelector('[data-id-err]'); return e.hidden ? '' : e.textContent; }; T.openIdentificar({ ...IT('sal-009'), photos: [] }); res.push(!!topo()); await ficha('sal-009'); F('POST', '^api/ai/item$', { __erro: 'A IA não respondeu.' }); T.openIdentificar(IT('sal-009')); await dorme(80); if (!er()) await clica('[data-id-again]', 80); res.push(er(), tx('[data-id-again]', topo()));
        F('POST', '^api/ai/item$', { example: true, item: { name: 'Soundbar Exemplo 300', brand: 'Marca Exemplo', value: 1200, resumo: 'Uma barra de som.\\n\\nPara a TV.' } }); await clica('[data-id-again]', 80); res.push(topo().querySelectorAll('.id-resumo p').length, tx('.id-opt small', topo()), topo().querySelector('[name="useVal"]').checked);
        topo().querySelector('#id-name').value = ' '; await clica('[data-id-save]'); res.push(er()); topo().querySelector('#id-name').value = 'Soundbar Exemplo 300'; topo().querySelector('[name="useVal"]').checked = true; F('PUT', '^api/items/', { __erro: 'Sem rede.' }); await clica('[data-id-save]', 80); res.push(er()); __F.shift(); limpaAviso(); await clica('[data-id-save]', 0); await aviso('Item atualizado'); await dorme(60); res.push(IT('sal-009').name, IT('sal-009').value, tx('dialog.sheet h1')); await acao(0); await ate(() => IT('sal-009').value === 650); await dorme(60); res.push(IT('sal-009').value, tx('dialog.sheet h1') === IT('sal-009').name);
        // o consumível: a duração, e os cômodos em que é usado continuam
        await ficha('cafe'); F('POST', '^api/ai/item$', { item: { dur: 60 } }); T.openIdentificar(IT('cafe')); await dorme(100); if (!topo().querySelector('[data-id-form]')) await clica('[data-id-again]', 80); res.push(tx('.id-opt small', topo()), topo().querySelector('#id-name').value); topo().querySelector('[name="useDur"]').checked = true; limpaAviso(); await clica('[data-id-save]', 0); await aviso('Item atualizado'); res.push(IT('cafe').dur, IT('cafe').usedIn); await acao(0); await ate(() => IT('cafe').dur === 30); res.push(IT('cafe').dur, IT('cafe').usedIn);
        // fechou enquanto a IA olhava
        let solta; F('POST', '^api/ai/item$', () => new Promise((ok) => { solta = ok; })); await sai(); T.openIdentificar(IT('cafe')); await dorme(60); if (!solta) await clica('[data-id-again]', 40); await ate(() => solta); await sai(); solta({ item: { name: 'X' } }); await dorme(60); res.push(!!topo(), IT('cafe').name); return res"""),
         [False, "A IA não respondeu.", "Identificar de novo", 2, "Sugerido: R$ 1.200 · atual: R$ 650", False, "Dê um nome ao item.", "Sem rede.", "Soundbar Exemplo 300", 1200, "Soundbar Exemplo 300", 650, True, "Sugerida: 2 meses · atual: 1 mês", "Café Exemplo", 60, ["cozinha"], 30, ["cozinha"], False, "Café Exemplo"],
         "o Identificar com IA: sem resposta, sem nome, salvar, desfazer e o consumível")
    await ctx.close()
    await b.close()


main("e2e_cob_ficha2", body)
