"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): o Falar e o Catalogar interrompidos no meio (a janela fechada
enquanto a IA lê, o microfone que chega ao fim dos 2 minutos, nada achado), a Conversa (o máximo de arquivos, o F3, o microfone
sem rede), o visor das fotos e os cômodos (as fotos que não sobem, a capa, o apagar com um item só). O microfone e a IA são
trocados por dentro (o window.F). Itens e falas inventados."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "ai": True})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", sem_csp=True)
    await r.por_dentro(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
      window.tx = (s, de) => { const e = (de || document).querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; }; window.txs = (s, de) => [...(de || document).querySelectorAll(s)].map((e) => e.textContent.trim().replace(/\\s+/g, ' '));
      window.sai = async () => { for (let i = 0; i < 5 && topo(); i++) { const d = topo(), x = d.querySelector('[data-r="descartar"], [data-r="1"], [data-ed="cancel"], [data-ct="cancel"], [data-re="cancel"], [data-v="close"], [data-x]'); if (x) x.click(); await dorme(200); } };
      window.ct = (a, ms) => clica('[data-ct="' + a + '"]', ms); T.aiCache = { at: Date.now() + 1e9, data: { ready: true, entities: [] } };
      // o microfone inventado: a pessoa fala, e o tempo é o que o teste disser
      window.MIC = { s: 1, n: 16000 * 2, abre: null, cancelou: 0 }; window.INV_RECORDER = class { constructor(cb) { this.cb = cb; } async start() { if (MIC.abre) await MIC.abre; this.cb(0.5); } stop() { return new Int16Array(MIC.n); } cancel() { MIC.cancelou++; } segundos() { return MIC.s; } };
      window.voz = null; T.API.raw = async () => { const v = window.voz ? await window.voz : { text: '' }; if (v.erro) throw new Error(v.erro); return v; }; return true""")

    # -- o Falar: o fim dos 2 minutos, nada achado, falar de novo, o Adicionar e abrir outro e a janela fechada no meio
    r.eq(await js("""const res = []; const fala = async () => { T.openCatalog({ voice: true, room: 'sala' }); await ate(() => tx('.voice-state b', topo())); }; F('POST', '^api/ai/text$', { items: [] }); await fala(); res.push(tx('.voice-state b', topo())); MIC.s = 120; await ate(() => topo().querySelector('[data-ct="back"]')); res.push(tx('.dlg-b p.muted', topo()), txs('.dlg-f .btn', topo()), !!topo().querySelector('.heard'));
        MIC.s = 1; await ct('back', 0); await ate(() => tx('.voice-state b', topo())); res.push(tx('.voice-state b', topo())); window.voz = Promise.resolve({ text: 'Vaso azul, trinta reais' }); F('POST', '^api/ai/text$', { items: [{ name: 'Vaso azul', value: 30, qty: ' ', room: 'sala', cat: 'decoracao' }] }); await ct('done', 0); await ate(() => topo().querySelector('[data-ct="add"]'));
        res.push(tx('[data-ct="add"]', topo())); const ck = topo().querySelector('[data-rf="on"]'); ck.click(); await dorme(40); res.push(tx('[data-ct="add"]', topo()), topo().querySelector('[data-ct="add"]').disabled, topo().querySelector('[data-ct="outro"]').disabled); topo().querySelector('[data-rf="on"]').click(); await dorme(40); let foi; F('POST', '^api/items/batch$', (b) => { foi = b.items[0].qty; return { rev: T.S.rev, items: b.items.map((x) => ({ ...x, id: 'vaso-1', photos: [] })) }; });
        limpaAviso(); await ct('outro', 0); await aviso('Adicionado'); res.push(foi, tx('.voice-state', topo()).startsWith('Toque no microfone')); await sai();
        // fechada enquanto transcreve, enquanto a IA lê (com resposta e com erro), e antes de o microfone abrir
        limpaAviso(); let ok; for (const v of [{ text: 'x' }, { erro: 'Sem rede.' }]) { window.voz = new Promise((o) => { ok = () => o(v); }); await fala(); await ct('done', 60); res.push(tx('.voice-wait b', topo())); await sai(); ok(); await dorme(40); }
        window.voz = Promise.resolve({ text: 'Mesa' }); for (const v of [{ items: [] }, { __erro: 'Sem rede.' }]) { F('POST', '^api/ai/text$', () => new Promise((o) => { ok = () => o(v); })); await fala(); await ct('done', 80); await sai(); ok(); await dorme(40); }
        let abriu; const c0 = MIC.cancelou; MIC.abre = new Promise((o) => { abriu = o; }); T.openCatalog({ voice: true, room: 'sala' }); await dorme(80); res.push(tx('.voice-state', topo())); await sai(); abriu(); await dorme(60); MIC.abre = null; res.push(MIC.cancelou > c0, !!topo(), ultimo()); return res"""),
         ["Ouvindo…", "Não achei itens no que você falou.", ["Falar de novo"], False, "Ouvindo…", "Adicionar 1 item", "Adicionar", True, True, "1", True, "Transcrevendo…",
          "Transcrevendo…", "Abrindo o microfone…", True, False, ""],
         "o Falar: os 2 minutos, nada achado, o Adicionar e abrir outro e a janela fechada no meio")

    # -- o Catalogar: a foto que não sobe, a janela fechada enquanto lê, a volta e a casa sem cômodos
    r.eq(await js("""const res = []; const png = await new Promise((ok) => { const c = document.createElement('canvas'); c.width = c.height = 30; c.toBlob(ok, 'image/png'); }); window.foto = (n) => new File([png], n, { type: 'image/png' }); window.quebrada = new File(['nada'], 'x.png', { type: 'image/png' }); const solta = (f, s) => { const d = new DataTransfer(); d.items.add(f); topo().querySelector(s).dispatchEvent(new DragEvent('drop', { dataTransfer: d, bubbles: true, cancelable: true })); }; window.solta = solta;
        Flimpa(); T.openCatalog({ room: 'sala' }); await dorme(100); limpaAviso(); solta(quebrada, '[data-slot="body"]'); await ate(() => ultimo()); res.push(ultimo(), !!topo().querySelector('[data-ct="upload"]')); await sai(); limpaAviso();
        let ok; for (const v of [{ items: [] }, { __erro: 'Sem rede.' }]) { F('POST', '^api/ai/identify$', () => new Promise((o) => { ok = () => o(v); })); T.openCatalog({ room: 'sala', file: 'a.jpg' }); await dorme(100); await ct('read', 60); res.push(tx('.ai-wait b', topo())); if (!v.items) { await ct('stop', 60); res.push(!!topo().querySelector('[data-ct="read"]')); } await sai(); ok(); await dorme(40); } res.push(!!topo(), ultimo());
        const rs = T.S.rooms, its = T.S.items; T.S.rooms = []; T.S.items = []; T.derive(); T.openCatalog({}); await dorme(150); res.push(ultimo(), tx('h2', topo())); await sai(); T.S.rooms = rs; T.S.items = its; T.derive(); T.renderView(false); return res"""),
         ["Não consegui abrir esta imagem. Use JPG ou PNG.", True, "Lendo a foto…", "Lendo a foto…", True, False, "", "Crie um cômodo antes.", "Novo cômodo"],
         "o Catalogar: a foto que não sobe, a leitura parada, a janela fechada e a casa sem cômodos")
    # -- a Conversa: a busca com o nome dela, o máximo de arquivos, o F3, o microfone sem rede e as perguntas iguais às da tela
    r.eq(await js("""const res = []; Flimpa(); F('POST', '^api/ai/chat', { text: 'Certo.' }); F('GET', '^api/chat', { msgs: [] }); location.hash = '#/buscar?q=tv'; await dorme(120); T.openChat(); await dorme(120); const d = () => topo(); res.push(/a busca “tv”/.test(d().textContent), T.chatAbout({ item: 'nao-ha' }), T.chatAbout({ room: 'nao-ha' }));
        const pr = T.stack[T.stack.length - 1]; limpaAviso(); pr.onFiles([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((n) => foto(n + '.png'))); await aviso('Até'); res.push(ultimo(), d().querySelectorAll('.chat-prev').length === T.CHAT_MAX_ARQ, !d().querySelector('[data-mais]')); limpaAviso(); while (d().querySelector('[data-file-rm]')) await clica('[data-file-rm]', 10);
        pr.onFiles([new File([new Blob(['%PDF'])], '', { type: 'application/pdf' }), new File([await foto('a').arrayBuffer()], '', { type: 'image/png' })]); await ate(() => d().querySelectorAll('.chat-prev').length === 2); res.push(d().querySelectorAll('.chat-pdf').length); while (d().querySelector('[data-file-rm]')) await clica('[data-file-rm]', 10);
        window.voz = Promise.resolve({ erro: 'Sem rede.' }); await clica('[data-mic]', 80); await clica('[data-mic]', 0); await aviso('Sem rede'); res.push(ultimo(), d().querySelector('[data-mic]').disabled); limpaAviso();
        await clica('[data-ed-open]'); await clica('[data-ed-def]'); await clica('[data-ed-ok]'); res.push(T.LS.get('chatQuestions', null)); const f3 = () => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'F3', bubbles: true, cancelable: true })); f3(); await dorme(250); res.push(!!topo()); return res"""),
         [True, "este item", "este cômodo", "Até 6 arquivos por mensagem.", True, True, 1, "Sem rede.", False, None, False],
         "a Conversa: o máximo de arquivos, os sem nome, o microfone sem rede, o Padrão das perguntas e o F3")

    # -- o visor das fotos
    r.eq(await js("""const res = []; Flimpa(); const fs = [{ file: 'a.jpg', label: 'Estante' }, { file: 'b.jpg', label: '' }, { file: 'c.jpg' }]; T.openViewer({ photos: fs, index: 9 }); await dorme(80); const pos = () => tx('.pos', topo()); const dedo = (de, ate) => { const i = topo().querySelector('.vimg'); i.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, clientX: de })); i.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, clientX: ate })); return pos(); };
        res.push(pos(), dedo(300, 200), dedo(200, 300), dedo(200, 220)); topo().querySelector('.vtop').click(); res.push(pos()); await sai();
        // a única foto do cômodo sai em outro aparelho: a janela fecha e diz por quê; sem a IA, sem o Catalogar
        const sala = T.D.roomById.get('sala'), p0 = sala.photos; sala.photos = [{ file: 'a.jpg' }]; T.S.settings.ai = false; T.openViewer({ photos: sala.photos, roomId: 'sala' }); await dorme(80); res.push(!!topo().querySelector('[data-v="catalog"]')); T.S.settings.ai = true; const r0 = T.API.req; T.API.req = async (m, p, b) => { if (m === 'PUT') throw Object.assign(new Error('Mudou.'), { status: 409, data: { room: { ...sala, photos: [] } } }); return r0(m, p, b); };
        limpaAviso(); await clica('[data-v="cover"]', 0); if (!ultimo()) { const e = topo().querySelector('[data-v-label]'); e.value = 'Nova'; e.dispatchEvent(new Event('change', { bubbles: true })); } await aviso('Este cômodo'); res.push(ultimo()); await dorme(250); res.push(!!topo()); T.API.req = r0; await T.loadData(); return res"""),
         ["3 de 3", "1 de 3", "3 de 3", "3 de 3", "3 de 3", False, "Este cômodo foi alterado em outro aparelho. Confira as fotos e tente de novo.", False],
         "o visor: o dedo, a foto que saiu em outro aparelho e sem a IA")

    # -- os cômodos: as fotos que não sobem, a capa, o Salvar antes da hora e o apagar com um item só
    r.eq(await js("""const res = []; Flimpa(); limpaAviso(); T.openRoomEdit('sala'); await dorme(100); const re = (a, i = 0) => clica('[data-re="' + a + '"][data-i="' + i + '"]'), capas = () => txs('[data-re="cover"]', topo()); await clica('[data-re="delete"]'); res.push(/^Mova ou apague os \\d+ itens de Sala/.test(ultimo())); limpaAviso();
        let ok; const up = window.UP = T.uploadPhoto; T.uploadPhoto = () => new Promise((o, n) => { ok = { o, n }; }); solta(foto('a.png'), '[data-re-form]'); await ate(() => ok); res.push(tx('.rph-env', topo())); await clica('[data-re="save"]'); res.push(ultimo()); limpaAviso(); ok.n(new Error('O cartão de memória está cheio.')); await aviso('O cartão'); res.push(ultimo(), !!topo().querySelector('.rph-env')); limpaAviso();
        for (const n of ['x.jpg', 'y.jpg', 'z.jpg']) { ok = null; solta(foto(n), '[data-re-form]'); await ate(() => ok); ok.o(n); await ate(() => !topo().querySelector('.rph-env')); } T.uploadPhoto = up; const n = capas().length; await re('cover', n - 1); res.push(capas().indexOf('Capa') === n - 1); await re('rm', 0); res.push(capas().indexOf('Capa') === n - 2); await re('rm', n - 2); res.push(capas().indexOf('Capa')); await sai();
        const its = T.S.items; T.S.items = its.filter((i) => i.room !== 'sala' || i.id === 'sal-009'); T.derive(); T.openRoomEdit('sala'); await dorme(100); limpaAviso(); await clica('[data-re="delete"]'); res.push(ultimo(), topo().querySelector('[data-re="delete"]').title); await sai(); T.S.items = its; T.derive(); limpaAviso(); return res"""),
         [True, "Enviando 1 foto…", "Espere as fotos terminarem de enviar.", "O cartão de memória está cheio.", False, True, True, 0,
          "Mova ou apague o item de Sala de estar antes de apagar o cômodo.", "Mova ou apague o item antes"],
         "Editar cômodo: enviar, a foto que não sobe, a capa e o apagar com um item só")

    # -- o Adicionar: em Categorias só com os consumíveis, e dois toques seguidos
    r.eq(await js("""const res = [], s = { ...T.S.settings }; location.hash = '#/categorias'; await dorme(120); T.S.settings.itens = false; T.S.settings.bens = false; T.derive(); T.openAddMenu(); await dorme(100); res.push(tx('h2', topo()), topo().querySelector('[name=name]').placeholder); await sai(); T.S.settings = s; T.derive();
        location.hash = '#/'; await dorme(120); T.S.voice = { ready: true, engine: 'x' }; const c0 = T.aiCache; T.aiCache = { at: 0, data: null }; let ok; F('GET', '^api/ai/status', () => new Promise((o) => { ok = () => o({ ready: true, entities: [] }); })); T.openAddMenu(); T.openAddMenu(); await ate(() => ok); ok(); await ate(() => topo()); await dorme(60); res.push(document.querySelectorAll('dialog[open]').length); await sai(); T.aiCache = c0; return res"""),
         ["Nova categoria", "Ex.: Piscina", 1],
         "o Adicionar: a categoria dos consumíveis e dois toques seguidos")
    await ctx.close()
    await b.close()


main("e2e_cob_falar", body)
