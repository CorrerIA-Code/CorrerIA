"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): a casa por dentro: Conferir um cômodo (sem conexão, a marca que
espera, a conferência terminada noutro aparelho), o cômodo e as zonas, Mais › Bens agrupados pela garantia, os cartões do
Agora (devolver, garantias, tudo escondido), a garantia do cartão com o bilhete e o Gasto de luz. O que vem de outros apps é
trocado por dentro (o window.F). Itens inventados; os dias são contados de hoje."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "garantia": True})
    bens = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    ids = {n: r.api("POST", "api/items", {"room": bens, "name": f"{n} Exemplo", "cat": c, "value": v})["item"]["id"]
           for n, c, v in (("Carro", "veiculos", 50000), ("Moto", "veiculos", 9000), ("Terreno", "imoveis", 80000), ("Barco", "outros", 100))}
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", sem_csp=True)
    await r.por_dentro(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.ID = arg; window.IT = (id) => T.D.itemById.get(ID[id] || id); window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
      window.vai = async (h) => { location.hash = h; await dorme(90); }; window.tela = () => document.querySelector('#view').textContent.replace(/\\s+/g, ' ');
      window.tx = (s, de) => { const e = (de || document).querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; };
      window.toca = async (s, ms = 60) => { const e = document.querySelector('#view ' + s); if (e) e.click(); await dorme(ms); return !!e; };
      return true""", ids)

    # -- Conferir um cômodo: a marca pinta na hora; sem conexão, espera e vai depois
    r.eq(await js("""const res = []; await vai('#/c/lavanderia/conferir'); const marca = (id, v) => toca('[data-act="conf-marca"][data-id="' + id + '"][data-v="' + v + '"]', 80); const conta = () => tx('[data-slot="conf-n"]');
        res.push(conta()); await marca('lav-001', 'aqui'); await marca('lav-002', 'nao'); await marca('lav-003', 'aqui'); await marca('lav-003', 'aqui'); res.push(conta(), tx('#view [data-slot="conf-g"]'));
        // o servidor fora do ar: a marca fica na tela e no aparelho, e o aviso vem uma vez só
        F('POST', '/conferir$', { __erro: 'Fora do ar.' }); await marca('lav-003', 'aqui'); res.push(ultimo(), conta()); limpaAviso(); await marca('lav-004', 'aqui'); res.push(ultimo(), Object.keys(T.LS.get('conferir-fila', {}).lavanderia.marcas).sort()); Flimpa();
        await marca('lav-005', 'aqui'); await ate(() => !T.LS.get('conferir-fila', {}).lavanderia); res.push(conta(), T.D.roomById.get('lavanderia').conf.aqui.length); clearTimeout(T.CONF.lavanderia.espera);
        // o servidor recusou de vez: a tela volta ao que está gravado, mesmo sem a lista vir
        T.API.req = ((o) => async (m, p, b) => { if (window.RECUSA && p.endsWith('/conferir')) throw Object.assign(new Error('Este cômodo não existe mais.'), { status: 404 }); return o(m, p, b); })(T.API.req);
        window.RECUSA = true; F('GET', '^api/data', { __erro: 'Fora do ar.' }); await marca('lav-005', 'nao'); await dorme(60); res.push(ultimo()); window.RECUSA = false; Flimpa(); await T.loadData(); T.refreshAll(); return res"""),
         ["0 de 5", "2 de 5", "2 de 5", "Fora do ar. As marcas vão sozinhas quando voltar.", "3 de 5", "", ["lav-003", "lav-004"], "5 de 5", 4, "Este cômodo não existe mais."], "Conferir: as marcas, sem conexão e o que o servidor recusou")
    r.eq(await js("""const res = []; await vai('#/c/lavanderia'); res.push(/Conferindo: 5 de 5/.test(tela())); await vai('#/c/lavanderia/conferir'); await toca('[data-act="conf-terminar"]', 0); await ate(() => document.querySelector('#conf-fim')); res.push(tx('#conf-fim .lead'), document.querySelectorAll('#view [data-act="conf-achei"]').length);
        F('POST', '/conferir$', { __erro: 'Sem rede.' }); await toca('[data-act="conf-achei"]', 80); res.push(ultimo()); Flimpa(); await toca('[data-act="conf-achei"]', 0); await aviso('Cesto de roupas de vime: está aqui'); res.push(tx('#conf-fim .lead'));
        await acao(0); await ate(() => document.querySelector('#view [data-act="conf-achei"]')); res.push(document.querySelectorAll('#view [data-act="conf-achei"]').length);
        // Conferir de novo: só começa na primeira marca; quem sai sem marcar fica com a de antes
        await toca('[data-act="conf-nova"]'); res.push(tx('[data-slot="conf-n"]')); await vai('#/c/lavanderia'); res.push(/Conferido em/.test(tela())); await vai('#/c/lavanderia/conferir'); res.push(!!document.querySelector('#conf-fim'));
        // o cômodo de um item só, e o que só tem emprestados
        await vai('#/c/varanda/conferir'); await toca('[data-act="conf-marca"][data-id="var-001"][data-v="aqui"]', 80); await toca('[data-act="conf-marca"][data-id="var-002"][data-v="aqui"]', 80); await toca('[data-act="conf-terminar"]', 100); res.push(tx('.dlg-intro', topo())); await clica('[data-x]', 200); res.push(!!document.querySelector('#conf-fim'));
        await toca('[data-act="conf-terminar"]', 100); await clica('[data-r="nao"]', 0); await ate(() => document.querySelector('#conf-fim')); res.push(tx('#conf-fim .lead')); return res"""),
         [True, "4 itens estavam aqui.", 1, "Sem rede.", "Os 5 itens estavam aqui.", 1, "0 de 5", True, True, "1 item ficou sem marca. Está aqui?", False, "2 itens estavam aqui."], "Conferir: terminar, achar depois, conferir de novo e o que ficou sem marca")
    r.eq(await js("""const res = []; const its = T.D.byRoom.get('varanda'); its.forEach((i) => { i.lentTo = 'Beto'; }); T.D.roomById.get('varanda').conf = null; await vai('#/c/varanda/conferir'); T.renderView(false); res.push(/Nenhum item para conferir/.test(tela()), /Os emprestados ficam de fora/.test(tela())); its.forEach((i) => { delete i.lentTo; });
        its[0].lentTo = 'Beto'; T.renderView(false); res.push(/Emprestados/.test(tela())); delete its[0].lentTo; await vai('#/c/nao-ha/conferir'); res.push(/Cômodo não encontrado/.test(tela()));
        // as marcas guardadas no aparelho: as de mais de um dia não entram; o cômodo que não existe é esquecido
        T.LS.set('conferir-fila', { cozinha: { em: Date.now() - 2 * 864e5, marcas: { 'coz-001': 'aqui' } }, sumiu: { em: Date.now(), marcas: { a: 'aqui' } }, quarto: { em: Date.now(), nova: false, marcas: { 'qua-001': 'aqui' } }, lavanderia: { em: Date.now(), marcas: {} } });
        limpaAviso(); T.confVolta(); res.push(ultimo()); await ate(() => (T.D.roomById.get('quarto').conf || {}).aqui); res.push(T.D.roomById.get('quarto').conf.aqui, T.LS.get('conferir-fila', {}).cozinha || null);
        // terminada noutro aparelho: a tela mostra o fim
        await vai('#/c/quarto/conferir'); F('POST', '/conferir$', () => ({ rev: T.S.rev + 5, room: { conf: { fim: '2026-03-02', n: 1, nao: [] } } })); const rev = T.S.rev; await toca('[data-act="conf-marca"][data-id="qua-002"][data-v="aqui"]', 100); res.push(tx('#conf-fim .lead'), T.S.rev === rev); Flimpa();
        T.D.roomById.get('quarto').conf = { fim: '2026-03-02', n: 0, nao: [] }; T.renderView(false); res.push(tx('#conf-fim .lead')); await T.loadData(); return res"""),
         [True, True, True, True, "As marcas feitas sem conexão em Cozinha têm mais de um dia e não entraram. Confira de novo.", ["qua-001"], None, "1 item estava aqui.", True, "Nenhum item estava aqui."],
         "Conferir: só emprestados, as marcas de ontem e a terminada noutro aparelho")

    # -- o cômodo e as zonas
    r.eq(await js("""const res = []; T.S.settings.zones = true; await vai('#/c/lavanderia'); res.push(/3 zonas/.test(tela())); const its = T.D.byRoom.get('lavanderia'), z = its.map((i) => i.zone); its.forEach((i) => { i.zone = 'Canto'; }); T.renderView(false); res.push(/1 zona(?!s)/.test(tela())); its.forEach((i, k) => { i.zone = z[k]; });
        const c = its[0].cat; its[0].cat = 'nao-existe'; T.LS.set('comodo-agrupar', 'cat'); T.renderView(false); res.push([...document.querySelectorAll('#zones .zone')].some((x) => /Outros/.test(x.textContent))); its[0].cat = c;
        T.SEL = new Set(['lav-001', 'sumiu']); T.SEL_TELA = 'room'; T.SEL_ROOM = 'lavanderia'; T.renderView(false); res.push([...T.SEL]); T.SEL = null; T.S.settings.zones = false; const casa = T.D.houseTotal; await vai('#/c/lavanderia?zona=' + encodeURIComponent('Máquina')); res.push(tx('#view h1')); return res"""),
         [True, True, True, ["lav-001"], "Máquina"], "o cômodo: uma zona, a categoria que não existe e o selecionado que sumiu")

    # -- Mais › Bens
    r.eq(await js("""const res = []; const g = { Carro: T.diaMais(200), Moto: T.diaMais(-3), Terreno: '', Barco: T.diaMais(20) }; Object.entries(g).forEach(([n, d]) => { IT(n).warranty = d; }); T.LS.set('bens-agrupar', 'garantia'); await vai('#/bens'); const gr = () => [...document.querySelectorAll('#view .bens .zone')].map((z) => z.textContent.replace(/\\s+/g, ' ').trim().slice(0, 30));
        res.push(document.querySelectorAll('#view .bens .zone').length, !!document.querySelector('#view .bens .zone.acabou')); IT('Moto').warranty = T.diaMais(300); T.renderView(false); res.push([...document.querySelectorAll('#view .bens .irow .nm')].map((x) => x.textContent));
        T.LS.set('bens-agrupar', ''); T.renderView(false); res.push(document.querySelectorAll('#view .bens .zone').length); T.LS.set('bens-agrupar', 'nao-ha'); T.renderView(false); res.push(document.querySelectorAll('#view .bens .zone').length);
        T.SEL = new Set([ID.Carro, 'sumiu']); T.SEL_TELA = 'bens'; T.renderView(false); res.push([...T.SEL].length); T.SEL = null; T.renderView(false); T.LS.set('bens-agrupar', 'tipo'); return res"""),
         [4, True, ["Barco Exemplo", "Carro Exemplo", "Moto Exemplo", "Terreno Exemplo"], 1, 3, 1], "Bens: pela garantia, sem grupo e o selecionado que sumiu")

    # -- a garantia do cartão, na ficha
    r.eq(await js("""const res = []; T.S.settings.garantia_cartao = true; T.S.settings.anexos = true; const it = { ...IT('sal-009'), warranty: T.diaMais(30), card: { id: 'c1', nome: 'Cartão Exemplo', ate: T.diaMais(395) } }; const html = (x) => { const d = document.createElement('div'); T.desenhar(T.cartaoHtml(x), d); return d; };
        res.push(html(it).querySelectorAll('[data-act="cartao-doc"]').length, /Emita o bilhete/.test(html(it).textContent), html({ ...it, anexos: [{ file: 'a', nome: 'Fatura do cartão.pdf' }, { file: 'b' }] }).querySelectorAll('[data-act="anexo-baixar"]').length);
        T.S.settings.anexos = false; res.push(html(it).querySelectorAll('.car-docs').length); res.push(html({ ...it, card: { ...it.card, ate: T.diaMais(-1) } }).children.length, /acabou em/.test(html({ ...it, warranty: T.diaMais(-5) }).textContent));
        // Já emiti o bilhete: sem rede, e com o Desfazer
        const x = IT('sal-009'); x.card = { id: 'c1' }; F('PUT', '^api/items/', { __erro: 'Sem rede.' }); await T.marcarBilhete(x); res.push(ultimo()); let foi = []; F('PUT', '^api/items/', (b) => { foi.push(b.card.bilhete); return { rev: T.S.rev, item: { ...x, card: b.card } }; }); await T.marcarBilhete(IT('sal-009')); await aviso('Bilhete emitido'); await acao(); await T.marcarBilhete({ ...x, card: { id: 'c1', bilhete: true } }); res.push(foi, ultimo()); Flimpa();
        res.push(T.cartoesDe({ card: { id: 'velho' } }).length, T.mesesTxt(12), T.mesesTxt(18), T.mesesTxt(1)); T.S.settings.garantia_cartao = false; await T.loadData(); return res"""),
         [3, True, 1, 0, 0, True, "Sem rede.", [True, "", False], "Bilhete desmarcado", 1, "1 ano", "18 meses", "1 mês"], "a garantia do cartão: o bilhete, os documentos e o cartão que saiu do GerencIA")

    # -- o Agora: os cartões que chegam depois, no lugar deles
    r.eq(await js("""const res = []; const soCasa = () => [...document.querySelectorAll('#view section[id^="home-"]')].map((s) => s.id.slice(5)); for (const i of T.D.pat) delete i.warranty; await vai('#/'); res.push(soCasa().includes('garantias'));
        IT('sal-009').warranty = T.diaMais(1); T.pintaAgora(); res.push(soCasa().includes('garantias')); IT('sal-007').warranty = T.diaMais(1); T.pintaAgora(); res.push([...document.querySelectorAll('#home-garantias .nm')].map((x) => x.textContent));
        delete IT('sal-009').warranty; delete IT('sal-007').warranty; T.pintaAgora(); res.push(soCasa().includes('garantias'));
        // a novidade de um item: a linha sai quando alguém abre
        T.S.novas = [{ id: 'sal-009', nome: 'Soundbar', tipo: 'item', itens: ['sal-009'], n: 1 }, { id: 'app.exemplo', tipo: 'app', nome: 'App Exemplo' }]; T.novaLida({ item: 'nao-ha' }); res.push(T.S.novas.length); T.S.settings.news_apps = true; T.abrirNova('app.exemplo'); await dorme(80); res.push(tx('h2', topo())); await clica('[data-x]', 200); T.novaLida({ item: 'sal-009' }); T.novaLida({ pacote: 'app.exemplo' }); res.push(T.S.novas.length);
        // as notas por lançar: dispensar, desfazer e o erro
        F('POST', 'nfce/dispensar$', { __erro: 'Sem rede.' }); await T.dispensarNota('n1'); res.push(ultimo()); F('POST', 'nfce/dispensar$', { pendentes: [] }); T.S.notas = [{ chave: 'n1', emitente: 'Mercado Exemplo' }]; await T.dispensarNota('n1'); res.push(ultimo()); await acao(); await T.dispensarNota('n2'); res.push(ultimo()); Flimpa();
        // todos os cartões escondidos
        res.push(/Todos os cartões estão escondidos/.test(toMarkup(T.cartoesAgora({}))), T.cartoesAgora({ total: '' }) !== null); const oc = T.S.settings.agora_ocultos; T.S.settings.agora_ocultos = [...T.AGORA_IDS]; T.renderView(false); res.push(/Todos os cartões estão escondidos/.test(tela())); T.S.settings.agora_ocultos = oc; T.renderView(false); return res"""),
         [False, True, ["Smart TV 55 polegadas", "Soundbar"], False, 2, "Novidades", 0, "Sem rede.", "Nota dispensada: Mercado Exemplo", "Nota dispensada", False, True, True], "o Agora: os cartões que chegam depois, as notas dispensadas e tudo escondido")
    r.eq(await js("""const res = []; const s = { ...T.S.settings }, r0 = T.D.rooms; const c = () => { const x = T.primeiroItem(); return [x.nome, /catalog/.test(toMarkup(x.acts))]; };
        res.push(c()); T.S.settings.ai = false; res.push(c()); T.D.rooms = []; res.push(toMarkup(T.primeiroItem().acts).includes('room-new')); T.D.rooms = r0; T.S.settings.itens = false; res.push(c()); T.S.settings.bens = false; res.push(c()); T.S.settings = s; return res"""),
         [["item", True], ["item", False], True, ["bem", False], ["consumível", False]], "o convite para o primeiro: o item, o bem e o consumível")

    # -- o Gasto de luz e a lista de compras: o que não veio fica como estava
    r.eq(await js("""const res = []; Object.assign(T.S.settings, { aparelhos: true, luz: true }); const frase = (x) => { T.S.luz = x; return T.luzEstado()[0]; };
        res.push(frase(null), frase({ gastos: [], medidores: [], erro: 'Não consegui ler.' }), frase({ gastos: [], medidores: [] }), frase({ gastos: [], medidores: [{ id: 'm' }] }), frase({ gastos: [{}], medidores: [{ id: 'm' }] }), frase({ gastos: [{}], medidores: [{ id: 'm' }], preco: 0.9 }));
        T.S.luz = { gastos: [], medidores: [{ id: 'm1', nome: 'Tomada' }] }; res.push(T.medidoresDe({ id: 'x', medidor: 'm9' }).map((m) => m.nome)); IT('sal-009').medidor = 'm1'; res.push(T.medidoresDe({ id: 'x' }).length);
        T.luzPedida = ''; F('GET', '^api/luz$', { __erro: 'Sem rede.' }); T.conferirLuz(); await dorme(40); res.push(T.S.luz.medidores.length); T.luzPedida = ''; F('GET', '^api/luz$', { gastos: [], medidores: [], erro: 'x' }); T.conferirLuz(); await dorme(40); res.push(T.S.luz.medidores.length); T.luzPedida = ''; F('GET', '^api/luz$', {}); T.conferirLuz(); await dorme(40); res.push(T.S.luz.medidores.length);
        IT('sal-009').ha = ['d1']; T.pilhasDe = ''; F('GET', '^api/pilhas$', {}); T.conferirPilhas(); await dorme(40); T.pilhasDe = ''; F('GET', '^api/pilhas$', { __erro: 'x' }); T.conferirPilhas(); await dorme(40); res.push((T.S.pilhas || []).length); T.S.economia = true; T.listaDe = 'outra'; T.S.items.push({ id: 'c1', room: 'cons', name: 'Sabão' }); T.D.consItems = [{ id: 'c1', name: 'Sabão' }]; F('GET', 'na-lista$', { __erro: 'x' }); T.conferirLista(); await dorme(60); res.push(T.listaPedida, Fviu('na-lista')); T.S.items.pop(); Flimpa(); await T.loadData(); return res"""),
         ["Lendo os medidores…", "Não consegui ler.", "O Home Assistant não tem nenhum medidor de energia.", "Nenhum item tem medidor. Escolha o Medidor de luz no Editar do item.",
          "Falta o preço do kWh. Escreva no GerencIA, em Integrações › Conta de luz.", "1 item com medidor, com o kWh a R$\xa00,90.", ["Tomada", "m9"], 0, 1, 1, 1, 0, False, True], "o Gasto de luz, as pilhas e a lista de compras sem resposta ficam como estavam")
    await ctx.close()
    await b.close()


main("e2e_cob_casa", body)
