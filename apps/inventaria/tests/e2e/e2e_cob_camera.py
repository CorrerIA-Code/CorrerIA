"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): o app do Home Assistant no Android (a câmera dentro do app, a
lanterna, o toque que se perde, o arquivo de uma vez), a foto da internet (o tempo, os dados sem a foto, a busca trocada no meio)
e a janela que o Adicionar do CorrerIA abre (?novo=…&janela=1): o salvo, o adicionado, o fechar que vem de fora e o tipo que não há.
A câmera e a página em volta são trocadas por dentro. Itens inventados."""
from e2e_lib import ANDROID_APP_UA, INV_FAKE, main

AJUDA = """window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
      window.tx = (s, de) => { const e = (de || document).querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; }; window.txs = (s, de) => [...(de || document).querySelectorAll(s)].map((e) => e.textContent.trim().replace(/\\s+/g, ' '));
      window.sai = async () => { for (let i = 0; i < 5 && topo(); i++) { const d = topo(), x = d.querySelector('[data-r="descartar"], [data-ed="cancel"], [data-re="cancel"], [data-cam="close"], [data-x]'); if (x) x.click(); await dorme(200); } }; return true"""


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "ai": True, "anexos": True})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})
    b = await r.browser(p)

    async def abre(size, onde="#/", **kw):
        ctx, pg = await r.page(b, size, "dark", sem_csp=True, **kw)
        await r.por_dentro(pg, onde, "#view" if onde == "#/" else "dialog[open]")
        await pg.evaluate(INV_FAKE)

        async def js(expr, arg=None):
            return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)
        await js(AJUDA)
        return ctx, js

    # -- no app do Android: a câmera dentro do app
    ctx, js = await abre("cel", ua=ANDROID_APP_UA)
    r.eq(await js("""const res = []; const c = document.createElement('canvas'); c.width = 64; c.height = 48; const g = c.getContext('2d'); const anda = setInterval(() => { g.fillStyle = '#' + Math.floor(Math.random() * 4095 + 4096).toString(16).slice(1, 4); g.fillRect(0, 0, 64, 48); }, 40); const luz = [];
        const midia = (torch, caps = true) => Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => { const s = c.captureStream(20), t = s.getVideoTracks()[0]; t.getCapabilities = caps ? () => ({ torch }) : undefined; t.applyConstraints = async (x) => { luz.push(x.advanced[0].torch); if (luz.length > 2) throw new Error('sem luz'); }; return s; } } }); const cam = (a) => topo().querySelector('[data-cam="' + a + '"]');
        midia(true); let fotos = T.takePhotos({ max: 2 }); await ate(() => cam('shoot') && !cam('shoot').disabled); res.push(cam('torch').hidden); await clica('[data-cam="torch"]'); res.push(cam('torch').getAttribute('aria-pressed')); await clica('[data-cam="torch"]'); res.push(cam('torch').getAttribute('aria-pressed')); await clica('[data-cam="torch"]'); res.push(luz, cam('torch').hidden);
        cam('shoot').click(); cam('shoot').click(); await ate(() => !cam('done').disabled); res.push(tx('[data-cam="done"]', topo())); await clica('[data-cam="done"]', 200); res.push((await fotos).length);
        // fechada antes de a foto ficar pronta, e um aparelho que não diz o que a câmera tem
        midia(false, false); const tb = HTMLCanvasElement.prototype.toBlob; let solta; HTMLCanvasElement.prototype.toBlob = function (f) { solta = () => f(new Blob(['x'])); }; fotos = T.takePhotos({}); await ate(() => cam('shoot') && !cam('shoot').disabled); res.push(cam('torch').hidden); await clica('[data-cam="shoot"]'); await clica('[data-cam="close"]', 200); solta(); HTMLCanvasElement.prototype.toBlob = tb; res.push((await fotos).length, !!topo());
        clearInterval(anda); return res"""),
         [False, "true", "false", [True, False, True], True, "Pronto (1)", 1, True, 0, False],
         "a câmera do app: a lanterna, dois toques seguidos e a janela que fechou antes da foto")
    r.eq(await js("""const res = []; T.CFG_TODAS = true; location.hash = '#/config'; await dorme(120); T.renderView(false); res.push(/uma de cada vez/.test(tx('#p-import .lead'))); T.CFG_TODAS = false; let titulo = []; T.camera = (cb, o) => { titulo.push([o.title, o.max]); }; T.openEditor({ room: 'sala' }); await dorme(120); await clica('[data-ed="anx-cam"]'); await sai(); T.openRoomEdit('sala'); await dorme(120); await clica('[data-re="camera"]'); await sai(); res.push(titulo); return res"""),
         [True, [["Foto do documento", 1], ["Fotos do cômodo", 12]]],
         "no app do Android: o importar em partes e o Tirar foto dos anexos e do cômodo")
    r.eq(await js("""const res = [], tb = HTMLCanvasElement.prototype.toBlob; HTMLCanvasElement.prototype.toBlob = function (f) { f(null); }; const c = document.createElement('canvas'); c.width = c.height = 4; await T.toJpeg(c, 100, 0.8).catch((e) => res.push(e.message)); HTMLCanvasElement.prototype.toBlob = tb; return res"""),
         ["Não consegui processar a foto."],
         "a foto que o navegador não processa")
    await ctx.close()

    # -- a foto da internet
    ctx, js = await abre("pc")
    r.eq(await js("""const res = []; const png = document.createElement('canvas'); png.width = png.height = 20; png.getContext('2d').fillRect(0, 0, 9, 9); window.INV_WEB_IMG = () => png.toDataURL(); T.uploadPhoto = async () => 'web.jpg'; F('POST', '^api/web-photos$', { id: 'j1' }); F('DELETE', '^api/web-photos/', {});
        let st = { stage: 'done', results: [{ n: 0, site: 'loja.exemplo', image: 'https://loja.exemplo/a.png', w: 10, h: 10 }], product: { name: 'Vaso Azul Exemplo' } }; F('GET', '^api/web-photos/', () => st); let got = T.webPhotoSearch({ name: 'vaso' }); await ate(() => topo() && topo().querySelector('.wimg')); res.push(tx('.wsum', topo())); topo().querySelector('.wimg').click(); topo().querySelector('.wimg').dispatchEvent(new MouseEvent('dblclick', { bubbles: true })); got = await got; res.push(got.file, got.src, got.product.name); await dorme(200);
        // a busca trocada enquanto as fotos carregam: vale só a última
        let ok; window.INV_WEB_IMG = (j, n) => png.toDataURL() + (n === 7 ? '#lenta' : ''); const fb = T.fotoBits; T.fotoBits = (u) => (u.includes('lenta') ? new Promise((o) => { ok = () => o(null); }) : fb(u)); st = { stage: 'done', results: [{ n: 7, site: 'velha.exemplo' }] }; got = T.webPhotoSearch({ name: 'mesa' }); await ate(() => ok); st = { stage: 'done', results: [{ n: 1, site: 'nova.exemplo' }] }; topo().querySelector('[data-wq]').requestSubmit(); await ate(() => topo().querySelector('.wimg')); ok(); await dorme(60); res.push(txs('.wimg span', topo())); await sai(); res.push(await got); T.fotoBits = fb;
        // a foto que não chega em 6 s não segura a busca
        const st0 = window.setTimeout; window.setTimeout = (f, ms, ...a) => st0(f, ms === 6000 ? 5 : ms, ...a); const I0 = window.Image; window.Image = class { set src(v) { } }; res.push(await T.fotoBits('nada')); window.Image = I0; window.setTimeout = st0; return res"""),
         ["1 foto encontrada.", "web.jpg", "https://loja.exemplo/a.png", "Vaso Azul Exemplo", ["nova.exemplo"], None, None],
         "a foto da internet: usar com dois toques, a busca trocada no meio e a foto que não chega")
    await ctx.close()

    # -- a janela que o Adicionar do CorrerIA abre: o que ela conta para a página em volta
    FORA = """const q = document.createElement('iframe'); q.hidden = true; document.body.append(q); const w = q.contentWindow; window.MSGS = []; w.postMessage = (m) => { MSGS.push(m); }; window.parent = w; window.fecha = async (o = location.origin, d = { novo: 'fechar' }) => { window.dispatchEvent(new MessageEvent('message', { source: w, origin: o, data: d })); await dorme(300); };"""
    ctx, js = await abre("pc", "?novo=comodo&janela=1")
    r.eq(await js(FORA + """const res = []; res.push(tx('h2', topo())); await fecha('https://outra.exemplo'); await fecha(location.origin, { novo: 'outra' }); res.push(!!topo()); const f = () => topo().querySelector('form'); f().name.value = 'Despensa'; f().name.dispatchEvent(new Event('input', { bubbles: true })); await clica('[data-outro]', 0); await ate(() => MSGS.length); res.push(MSGS.splice(0)[0]);
        // com o que foi escrito, pergunta; de novo o fechar de fora, sai sem salvar, e o que já foi avisado não vira o salvo
        f().name.value = 'Porão'; f().name.dispatchEvent(new Event('input', { bubbles: true })); await fecha(); res.push(document.querySelectorAll('dialog[open]').length); await fecha(); await ate(() => MSGS.length); res.push(!!topo(), MSGS.splice(0)); await fecha(); res.push(MSGS.length);
        await T.abrirJanelaNovo(); await dorme(120); f().name.value = 'Porão'; await clica('[data-ok]', 0); await ate(() => MSGS.some((m) => m.novo === 'salvo')); res.push(MSGS.splice(0)); T.JAN.tipo = 'foguete'; await T.abrirJanelaNovo(); res.push(MSGS.splice(0)); return res"""),
         ["Novo cômodo", True, {"novo": "adicionado", "tipo": "comodo", "nome": "Despensa"}, 2, False, [{"novo": "fechou", "tipo": "comodo"}], 0,
          [{"novo": "pronto", "tipo": "comodo"}, {"novo": "salvo", "tipo": "comodo", "nome": "Porão"}], [{"novo": "fechou", "tipo": "foguete", "erro": "tipo"}]],
         "a janela do CorrerIA: o Novo cômodo, o adicionado, o fechar de fora e o tipo que não há")
    r.eq(await js("""const res = []; const abre = async (t) => { T.JAN.tipo = t; await T.abrirJanelaNovo(); await dorme(120); const h = topo() ? tx('h2', topo()) : null; await fecha(); await dorme(60); return [h, MSGS.splice(0).map((m) => m.novo).pop()]; };
        res.push(await abre('categoria'), await abre('cupom'), await abre('gosto')); const s = { ...T.S.settings }; Object.assign(T.S.settings, { itens: false, bens: false }); T.derive(); res.push(await abre('categoria'), await abre('venda'), await abre('catalog')); T.S.settings.consumiveis = false; T.derive(); res.push(await abre('categoria'), await abre('cupom')); T.S.settings = s; T.derive();
        // sem a casa ter um cômodo, o Catalogar abre o Novo cômodo; a IA que não responde fecha a janela
        T.aiCache = { at: Date.now() + 1e9, data: { ready: false, reason: 'error', message: 'Sem rede.', entities: [] } }; res.push(await abre('catalog')); return res"""),
         [["Nova categoria", "fechou"], ["Nota fiscal", "fechou"], ["Amar marca ou produto", "fechou"], ["Nova categoria", "fechou"], [None, "fechou"], [None, "fechou"],
          [None, "fechou"], [None, "fechou"], ["Leitura por IA", "fechou"]],
         "a janela do CorrerIA: os outros tipos, e os desligados")
    await ctx.close()
    await b.close()


main("e2e_cob_camera", body)
