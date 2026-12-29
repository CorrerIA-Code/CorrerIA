"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): a janela do item no computador: os anexos de um item novo (vão
depois de salvar, o grande e o que passa do máximo ficam de fora), Comprei no cartão, a Validade, a Pilha de outro tipo, o
Buscar manual sem a marca, o código de barras sem nome e com a foto que não vem, a leitura da IA de um consumível e a casa só
com os bens. O que vem de outros apps é trocado por dentro (o window.F). Itens inventados; os dias são contados de hoje."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "garantia": True, "anexos": True, "aparelhos": True})
    bens = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    ids = {n: r.api("POST", "api/items", {"room": c, "name": f"{n} Exemplo", **x})["item"]["id"]
           for n, c, x in (("Carro", bens, {"cat": "veiculos"}), ("Sabão", cons, {}))}
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", sem_csp=True)
    await r.por_dentro(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.ID = arg; window.IT = (id) => T.D.itemById.get(ID[id] || id); window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
      window.tx = (s, de) => { const e = (de || document).querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; }; window.txs = (s, de) => [...(de || document).querySelectorAll(s)].map((e) => e.textContent.trim().replace(/\\s+/g, ' '));
      window.dia = (n) => T.diaMais(n); window.br = (n) => T.garBr(dia(n)); window.ed = (a, ms) => clica('[data-ed="' + a + '"]', ms);
      window.escreve = (n, v) => { const e = topo().querySelector('[name="' + n + '"]'); e.value = v; for (const k of ['input', 'change']) e.dispatchEvent(new Event(k, { bubbles: true })); };
      window.marca = async (n, v) => { const e = topo().querySelector('input[name="' + n + '"][value="' + v + '"]'); e.click(); await dorme(30); };
      window.sai = async () => { for (let i = 0; i < 4 && topo(); i++) { const d = topo(), x = d.querySelector('[data-ed="cancel"], [data-x]'); if (x) x.click(); await dorme(120); const n = topo() && topo().querySelector('[data-r="descartar"]'); if (n) { n.click(); await dorme(250); } } };
      // o seletor de arquivos que a janela cria: entrega os arquivos na hora
      window.DAR = null; HTMLInputElement.prototype.click = ((o) => function () { if (this.type !== 'file') { o.call(this); return; } if (!window.DAR) { this.dispatchEvent(new Event('cancel')); return; } const d = new DataTransfer(); DAR.forEach((f) => d.items.add(f)); this.files = d.files; this.dispatchEvent(new Event('change', { bubbles: true })); })(HTMLInputElement.prototype.click);
      window.pdf = (n, tam) => { const f = new File(['%PDF-1.4 exemplo'], n, { type: 'application/pdf' }); if (tam) Object.defineProperty(f, 'size', { value: tam }); return f; }; return true""", ids)

    # -- os anexos de um item novo: guardados na janela, vão depois de ele existir
    r.eq(await js("""const res = []; T.openEditor({ room: 'sala' }); await dorme(120); const nomes = () => txs('[data-slot="anx-novos"] .anx-n b', topo()); res.push(tx('[data-slot="anx-novos"] .anx-vazio', topo()));
        DAR = null; await ed('anx-add'); res.push(document.querySelectorAll('body > input[type=file][accept^="application/pdf"]').length); const foi = []; T.API.raw = async (m, p, f) => { foi.push([decodeURIComponent(p.split('nome=')[1]), f.name]); return { rev: T.S.rev, item: { ...T.D.itemById.get(p.split('/')[2]), anexos: foi.map((x, i) => ({ id: 'a' + i, file: i + '.pdf', nome: x[0], kb: 1 })) } }; };
        DAR = [pdf('nota.pdf'), new File(['x'], 'foto.png', { type: 'image/png' })]; await ed('anx-add'); res.push(nomes()); await ed('anx-tirar'); res.push(nomes()); limpaAviso();
        DAR = [1, 2, 3, 4, 5, 6].map((n) => pdf('p' + n + '.pdf')); await ed('anx-add'); res.push(ultimo(), nomes().length, !!topo().querySelector('[data-ed="anx-add"]')); await ed('anx-tirar'); limpaAviso(); DAR = [new File([new Uint8Array(15 * 1048576 + 1)], 'grande.pdf', { type: 'application/pdf' })]; await ed('anx-add'); res.push(ultimo(), nomes().length); limpaAviso();
        escreve('name', 'Luminária Exemplo'); await ed('save', 0); await aviso('5 anexos'); res.push(ultimo(), foi.map((x) => x[0]), T.D.items.find((i) => i.name === 'Luminária Exemplo').anexos.length); await ate(() => !topo()); T.openEditor({ room: T.bensId() }); await dorme(100); res.push(tx('[data-slot="anx-novos"] .anx-vazio', topo())); await sai(); return res"""),
         ["A nota fiscal, a garantia, o manual: em PDF ou foto.", 0, ["nota.pdf", "foto.png"], ["foto.png"], "Até 6 anexos por item.", 6, False, "grande.pdf passa de 15 MB.", 5,
          "5 anexos guardados", ["p1.pdf", "p2.pdf", "p3.pdf", "p4.pdf", "p5.pdf"], 5, "A escritura, o IPVA, o seguro, o CRLV: em PDF ou foto."],
         "os anexos do item novo: o vazio, tirar, o máximo, o grande e o envio depois de salvar")

    # -- Comprei no cartão: o dia, o Não sei e o que vai para o servidor
    r.eq(await js("""const res = []; T.S.settings.garantia_cartao = true; T.S.cartoes = [{ id: 'c1', nome: 'Cartão Exemplo', meses: 12 }, { id: 'c2', nome: 'Outro Cartão', meses: 24 }]; const vai = []; F('PUT', '^api/items/', (b) => { vai.push(b.card); return { rev: T.S.rev, item: { ...IT('sal-009'), ...b, card: b.card ? { ...b.card, nome: 'Cartão Exemplo', meses: 12 } : null } }; });
        const abre = async () => { T.openEditor({ item: IT('sal-009') }); await dorme(120); }; const dica = () => tx('[data-car-dica]', topo()), dt = () => [topo().querySelector('input[name="carDia"]:checked').value, tx('[data-car-l]', topo()) === 'Outro dia'];
        await abre(); res.push(topo().querySelector('[data-car-dia]').hidden); escreve('card', 'c1'); res.push(topo().querySelector('[data-car-dia]').hidden, dica(), dt()); await marca('garEsc', '12'); res.push(dica()); await marca('carDia', 'hoje'); res.push(dt()); await marca('carDia', 'ontem'); await marca('carDia', ''); res.push(dt());
        await marca('carDia', 'outra'); res.push(!topo().querySelector('[data-car-cal]').hidden); await clica('[data-car-cal] [data-cal="-1"]'); await clica('[data-car-cal] [data-day]:not([disabled])'); res.push(topo().querySelector('[data-car-cal]').hidden, dt()); await ed('save', 0); await aviso('Alterações'); res.push(vai[0].id, vai[0].em < dia(0)); await ate(() => !topo());
        for (const n of [0, -1]) { IT('sal-009').card = { id: 'c1', nome: 'Cartão Exemplo', meses: 12, em: dia(n) }; await abre(); res.push(dt()[0]); await sai(); } await abre(); escreve('card', ''); await ed('save', 0); await ate(() => vai.length > 1); res.push(vai[1]); await ate(() => !topo()); Flimpa(); T.S.settings.garantia_cartao = false; return res"""),
         [True, False, "O cartão dobra a garantia do fabricante, até 1 ano a mais. Diga também a Garantia até.", ["", True],
          "O cartão dobra a garantia do fabricante, até 1 ano a mais.", ["hoje", True], ["", True], True, True, ["outra", False], "c1", True, "hoje", "ontem", ""],
         "Comprei no cartão: o dia da compra, a dica e o que vai para o servidor")
    # -- a Validade, a Pilha de outro tipo, e o Buscar manual sem a marca ou com o servidor fora
    r.eq(await js("""const res = []; T.openEditor({ item: IT('Sabão') }); await dorme(120); const val = () => [topo().querySelector('input[name="valEsc"]:checked').value, tx('[data-val-l]', topo())]; const at = [...topo().querySelectorAll('input[name="valEsc"]')].map((e) => e.value).find((v) => +v > 0);
        await marca('valEsc', at); res.push(val()[0] === at); T.valoresCampos(topo()); await marca('valEsc', 'outra'); res.push(!topo().querySelector('[data-val-cal]').hidden); await clica('[data-val-cal] [data-cal="1"]'); await clica('[data-val-cal] [data-day]:not([disabled])'); res.push(val()[0], /^\\d\\d\\/\\d\\d\\/\\d{4}$/.test(val()[1])); await marca('valEsc', ''); res.push(val()); await sai();
        T.openEditor({ item: IT('sal-009') }); await dorme(120); T.alternarCampo(topo().querySelector('#f-pil-f > .lbl')); await dorme(60); await marca('pilEsc', 'outro'); res.push(document.activeElement.name); escreve('pilTipo', 'Bateria 9 V'); escreve('pilN', '2a'); res.push(topo().querySelector('#f-pil-f').dataset.valFixo); await sai();
        T.S.busca = { modo: 'correria', central: true, recall_para: [] }; IT('sal-009').brand = ''; IT('sal-009').model = ''; T.openEditor({ item: IT('sal-009'), foco: 'marca' }); await ate(() => document.activeElement.name === 'brand'); res.push(document.activeElement.name); const erro = () => { const e = topo().querySelector('[data-err="brand"]'); return e.hidden ? '' : e.textContent; };
        await ed('manual'); res.push(erro(), document.activeElement.name); escreve('brand', 'Marca X'); await ed('manual'); res.push(document.activeElement.name); escreve('model', 'AB123'); F('PUT', '^api/items/', { __erro: 'Sem rede.' }); await ed('manual', 100); res.push(erro(), topo().querySelector('[data-ed="manual"]').disabled);
        Flimpa(); F('GET', 'manual', {}); F('POST', 'manual', { __erro: 'Sem rede.' }); await ed('manual', 0); await ate(() => IT('sal-009').model === 'AB123'); await dorme(150); res.push(tx('h2', topo())); await sai(); Flimpa(); IT('sal-009').card = null; T.openEditor({ item: IT('sal-009'), foco: 'marca' }); await ate(() => document.activeElement.name === 'model'); res.push(document.activeElement.name); await sai(); return res"""),
         [True, True, "outra", True, ["", "Outra data"], "pilTipo", "2 Bateria 9 V", "brand", "Escreva a marca e o modelo para buscar o manual e os recalls.", "brand", "model",
          "Sem rede.", False, "Manual e recall", "model"],
         "a Validade, a Pilha de outro tipo e o Buscar manual pelo Editar")

    # -- o código de barras: sem nome, com a foto que não vem e a janela que fechou antes
    r.eq(await js("""const res = []; const f0 = window.fetch; window.fetch = (u, o) => (/nfce\\/foto/.test(u) ? Promise.reject(new Error('sem rede')) : f0(u, o)); const c = { ean: '7890000000017', validade: '', lote: '' };
        F('GET', '^api/ean/', {}); T.openEditor({ room: T.consId(), lido: c }); await aviso('Não achei'); res.push(ultimo(), document.activeElement.name, topo().querySelector('[name=details]').value); limpaAviso(); await sai();
        F('GET', '^api/ean/', { nome: 'Amaciante Exemplo', foto: true, categoria: T.CCATS[0][0] }); T.openEditor({ room: T.consId(), lido: { ...c, validade: dia(40), lote: 'L1' } }); await aviso('Produto'); res.push(ultimo().split('.')[0], topo().querySelectorAll('[data-slot="photos"] img').length, topo().querySelector('[name=name]').value); limpaAviso(); await sai();
        let solta; window.fetch = (u, o) => (/nfce\\/foto/.test(u) ? new Promise((ok) => { solta = () => ok(new Response('', { status: 404 })); }) : f0(u, o)); T.openEditor({ room: T.consId(), lido: c }); await ate(() => solta); await sai(); solta(); await dorme(80); res.push(ultimo(), !!topo()); window.fetch = f0;
        // o código fora do Editar: o que a casa já tem abre o dele
        IT('Sabão').details = 'EAN 7890000000017'; T.abrirPeloCodigo(c); await dorme(120); res.push(tx('h2', topo())); await sai(); IT('Sabão').details = ''; T.abrirPeloCodigo(c); await dorme(120); res.push(tx('h2', topo())); await sai(); Flimpa(); return res"""),
         ["Não achei o nome deste produto. Escreva o nome.", "name", "EAN 7890000000017", "Produto, validade e lote pelo código", 0, "Amaciante Exemplo", "", False,
          "Editar consumível", "Novo consumível"],
         "o código de barras: sem nome, a foto que não vem, a janela que fechou e o que a casa já tem")

    # -- a leitura da IA e a casa sem os itens
    r.eq(await js("""const res = []; T.S.settings.ai = true; T.aiCache = { at: Date.now() + 1e9, data: { ready: true, entities: [] } }; T.openEditor({ room: T.consId(), photos: ['a.jpg'] }); await dorme(100); F('POST', '^api/ai/identify$', { items: [{ details: 'Para a roupa.', dur: 0, cat: 'nao-ha' }] }); await ed('ai', 0); await aviso('Campos'); res.push(topo().querySelector('[name=name]').value, topo().querySelector('[name=details]').value, topo().querySelector('input[name=dur]:checked').value); await sai();
        T.openEditor({ room: 'sala', photos: ['a.jpg'] }); await dorme(100); escreve('qty', '3'); F('POST', '^api/ai/identify$', { items: [{ name: 'Vaso Exemplo', qty: '9' }] }); limpaAviso(); await ed('ai', 0); await aviso('Campos'); res.push(topo().querySelector('[name=name]').value, topo().querySelector('[name=qty]').value); await sai(); Flimpa();
        const s = { ...T.S.settings }; T.S.settings.itens = false; T.derive(); T.openEditor({}); await dorme(100); res.push(tx('h2', topo())); await sai(); T.S.settings.bens = false; T.derive(); T.openEditor({}); await dorme(100); res.push(tx('h2', topo())); await sai(); T.S.settings = s; T.derive(); return res"""),
         ["", "Para a roupa.", "", "Vaso Exemplo", "3", "Novo bem", "Novo consumível"],
         "a leitura da IA sem nome, a quantidade que fica, e a casa só com os bens ou só com os consumíveis")
    await ctx.close()
    await b.close()


main("e2e_cob_editar", body)
