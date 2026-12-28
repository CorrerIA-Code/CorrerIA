"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): a Nota fiscal na casa que só usa os consumíveis, na que só tem os
itens da casa e na que não tem cômodo; as Pendentes de lançamento dentro da janela; o Voltar do celular; o link sem a chave; a
foto do produto que vai junto; o Quando repor com o número e a unidade; e a janela que o Adicionar do CorrerIA abre. O servidor é
trocado por dentro (o window.F). Loja, produtos, códigos e valores inventados (a chave da nota é só o número 1)."""
from e2e_lib import INV_FAKE, main

CHAVE = "1" * 44
EAN = "7890000000017"
FOTO = '<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9"><path d="M0 0h9v9z"/></svg>'


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True})
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    r.api("POST", "api/items", {"room": cons, "name": "Café Exemplo", "dur": 45})
    b = await r.browser(p)

    async def abre_pagina(onde="#/"):
        ctx, pg = await r.page(b, "pc", "dark", sem_csp=True)
        await ctx.route("**/api/nfce/foto*", lambda rota: rota.fulfill(body=FOTO, content_type="image/svg+xml"))
        await r.por_dentro(pg, onde, "#view" if onde == "#/" else "dialog[open]")
        await pg.evaluate(INV_FAKE)

        async def js(expr, arg=None):
            return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)
        await prepara(js)
        return ctx, js

    async def prepara(js):
        await js("""window.K = arg[0]; window.EAN = arg[1]; window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
          window.tx = (s) => { const e = topo() && topo().querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; };
          window.txs2 = (s) => [...topo().querySelectorAll(s)].map((x) => (x.value || x.textContent).trim().replace(/\\s+/g, ' '));
          window.nf = (a, v, d) => clica('[data-nfce="' + a + '"]' + (v == null ? '' : '[data-v="' + v + '"]') + (d == null ? '' : '[data-d="' + d + '"]'));
          window.erro = () => tx('.nfce-alert.erro span'); window.oks = () => [...topo().querySelectorAll('.nfce-alert.ok span')].map((x) => x.textContent.trim().replace(/\\s+/g, ' '));
          window.poe = async (s, v, ev = 'input') => { const e = topo().querySelector(s); if (e.type === 'checkbox') { e.checked = v; ev = 'change'; } else e.value = v; e.dispatchEvent(new Event(ev, { bubbles: true })); await dorme(40); };
          window.fecha = async () => { if (!topo()) return; await clica('[data-nfce="fechar"], [data-x]', 150); if (topo() && topo().querySelector('[data-r="1"]')) await resp('1'); if (topo()) T.finalize(T.stack[T.stack.length - 1]); await dorme(60); };
          window.ESTADO = { chrome: { disponivel: true, ligado: true, pronto: false, tela: '/tela-inventada' }, gerencia: { ligado: false }, pendentes: [], ia_on: true, lista_on: false };
          window.NOTA = (o = {}) => ({ chave: K, modelo: '65', emitente: 'Mercado Exemplo', data: '2026-03-02', total: 30, itens: [
            { nome: 'Café Exemplo', nome_original: 'CAFE EX 500G', qtd: 1, un: 'UN', preco_total: 20, ean: EAN, ean_achado: true, ncm: '09012100' }, { nome: 'Pano Exemplo', nome_original: 'PANO EX', qtd: 2, un: 'UN', preco_total: 6, ncm: '63071000' },
            { nome: 'Vaso Exemplo', nome_original: 'VASO EX', qtd: 1, un: 'UN', preco_total: 4, destino: 'item' }], ...o });
          window.zera = () => { Flimpa(); F('GET', '^api/nfce/estado$', () => ESTADO); F('POST', 'nfce/restaurar$', {}); F('POST', 'nfce/tela$', {}); F('POST', 'nfce/dispensar$', { pendentes: [] }); };
          // abre a janela já na nota
          window.abre = async (nota, est = {}) => { await fecha(); zera(); window.ESTADO_AGORA = { ...ESTADO, ...est }; F('GET', '^api/nfce/estado$', () => ESTADO_AGORA); F('POST', 'nfce/abrir$', { em_cache: true, nota, chave: K }); T.openCupomFiscal(); await dorme(60); await poe('#nfce-url', K); await nf('ir-chrome'); await dorme(60); };
          return true""", [CHAVE, EAN])

    ctx, js = await abre_pagina()
    # -- só os consumíveis, só os itens da casa, e sem cômodo
    r.eq(await js("""const res = [], so = async (o, f) => { const s = { ...T.S.settings }; Object.assign(T.S.settings, o); T.derive(); await f(); await fecha(); T.S.settings = s; T.derive(); }; const barra = () => [...topo().querySelectorAll('.nfce-barra .btn')].map((x) => x.textContent.trim()), dest = () => [...topo().querySelectorAll('[data-nfce-li="2"] .nfce-dest')].map((x) => x.textContent.trim() + (x.getAttribute('aria-pressed') === 'true' ? ' *' : ''));
        const nota = () => NOTA({ ean_achados: 1 }), nomes = { itens: [{ ean_achado: true }, { ia_achado: true, destino: 'item' }] };
        await so({ itens: false }, async () => { await abre(nota()); res.push(barra(), dest()); F('POST', 'nfce/identificar$', nomes); await nf('identificar'); res.push(tx('[data-nfce-li="2"] .on')); });
        await so({ consumiveis: false }, async () => { await abre(nota()); res.push(barra(), dest(), !!topo().querySelector('[data-nfce="room"]')); F('POST', 'nfce/identificar$', nomes); await nf('identificar'); res.push(tx('[data-nfce-li="2"] .on')); });
        const cs = T.D.rooms; T.D.rooms = []; await abre(NOTA()); res.push(tx('.nfce-comodo .muted')); await nf('salvar'); res.push(erro()); await abre(NOTA(), { gerencia: { ligado: true, contas: [], categorias: [] } }); await nf('ir-fin'); res.push(erro()); await fecha(); T.D.rooms = cs; return res"""),
         [["Marcar todos", "Desmarcar todos", "Todos consumíveis", "Completar nomes"], ["Consumível *", "Ignorar"], "Consumível",
          ["Marcar todos", "Desmarcar todos", "Todos itens", "Completar nomes"], ["Item *", "Ignorar"], True, "Item", "Nenhum cômodo", "Escolha o cômodo para os itens da casa.",
          "Escolha o cômodo para os itens da casa."],
         "só os consumíveis, só os itens da casa, e sem cômodo")
    # -- as Pendentes de lançamento dentro da janela, o Voltar e o link sem a chave
    r.eq(await js("""const res = [], P = [{ chave: K, emitente: 'Mercado Exemplo', data: '2026-03-02', total: 30, itens: 3 }]; let viu = []; await fecha(); zera(); F('GET', '^api/nfce/estado$', () => ({ ...ESTADO, pendentes: P })); T.openCupomFiscal(); await dorme(80); F('POST', 'nfce/abrir$', (b) => { viu.push(b.url === K); return { em_cache: true, nota: NOTA(), chave: K }; }); await nf('abrir-pend'); res.push(viu, tx('.nfce-resumo b'), oks());
        history.back(); await dorme(200); res.push(!!topo().querySelector('#nfce-url')); F('POST', 'nfce/dispensar$', (b) => { viu = b; return { pendentes: [] }; }); await nf('disp-pend'); await aviso('Nota dispensada'); res.push(viu.dispensada, viu.chave === K, !!topo().querySelector('.nfce-pend')); limpaAviso();
        // o link que não traz a chave: o Chrome virtual abre, sem o Copiar chave; a página que fecha antes não quebra nada
        let tela = 0; F('POST', 'nfce/abrir$', { chrome: { pronto: true }, tela: '/tela-inventada' }); F('POST', 'nfce/tela$', () => { tela++; return { __erro: 'Sem rede.' }; }); await poe('#nfce-url', 'https://nota.exemplo/qr'); await nf('ir-chrome'); res.push(!!topo().querySelector('[data-nfce="ler-chrome"]'), !!topo().querySelector('[data-nfce="copiar-chave"]')); F('POST', 'nfce/ler$', { nota: NOTA({ chave: '', emitente: '' }) }); await nf('ler-chrome'); res.push(txs2('.nfce-nome')); await fecha(); return res"""),
         [[True], "Mercado Exemplo", [], True, True, True, False, True, False, ["Café Exemplo", "Pano Exemplo", "Vaso Exemplo"]],
         "as Pendentes de lançamento, o Voltar e o link sem a chave")
    # -- o Adicionar leva a foto de quem tem; o Quando repor de 45 dias; o Nunca controlar que já estava na lista
    r.eq(await js("""const res = []; let corpo; await abre(NOTA({ itens: [{ nome: 'Café Exemplo', nome_original: 'CAFE', qtd: 1, un: 'UN', preco_total: 20, ean: EAN, foto: true }, { nome: 'Pano Exemplo', nome_original: 'PANO', qtd: 2, un: 'UN', preco_total: 0, ean: '7890000000024', foto: true },
          { nome: 'Vaso Exemplo', nome_original: 'VASO', qtd: 1, un: 'UN', preco_total: 4, ean: '7890000000031', foto: true, destino: 'item' }, { nome: 'Copo Exemplo', nome_original: 'COPO', qtd: 1, un: 'UN', preco_total: 4, ean: '7890000000048', foto: true, destino: 'item' }] }), { lista_on: true });
        // o Renovar desligado mostra o Quando repor: o número e a unidade mudam o que já veio
        await poe('[data-nfce-renovar="0"]', false); await nf('dur', 0); res.push(tx('[data-nfce-li="0"] .nfce-dur')); await poe('[data-nfce-durn="0"]', '6'); res.push(tx('[data-nfce-li="0"] .nfce-dur')); await nf('dur-un', 0, '7'); res.push(tx('[data-nfce-li="0"] .nfce-dur')); await poe('[data-nfce-durn="0"]', '9999'); await nf('salvar'); res.push(topo().querySelector('.nfce-li .err').hidden, tx('.nfce-li .err')); await poe('[data-nfce-durn="0"]', ''); await poe('[data-nfce-renovar="0"]', true);
        const f0 = window.fetch; window.fetch = async (u, o) => { if (!String(u).includes('nfce/foto')) return f0(u, o); if (String(u).includes('24')) return new Response(new Blob(['x'], { type: 'image/png' })); if (String(u).includes('31')) return new Response('', { status: 404 }); throw new Error('sem rede'); }; const up = T.uploadPhoto; T.uploadPhoto = async () => 'pano.jpg';
        F('POST', 'nfce/salvar$', (b) => { corpo = b; return { rev: T.S.rev, consumiveis: 1, itens: 2, renovados: 1, items: [], mudados: [] }; }); F('POST', 'nfce/lista$', { certos: [{ produto: 'Pano', linhas: [1] }], duvidas: [] }); await nf('salvar'); await dorme(80); window.fetch = f0; T.uploadPhoto = up; res.push(corpo.itens.map((i) => [i.nome, i.foto || '', !!i.renovar]), txs2('.nfce-na-lista small'), !!topo().querySelector('.nfce-quais'));
        // só dúvidas na lista; e a resposta que chega quando já é outra nota não conta
        F('POST', 'nfce/lista$', { certos: [], duvidas: [{ linha: 1, opcoes: ['Pano'] }] }); await fecha(); await fecha(); limpaAviso(); const antes = T.S.settings.nfce_ignorar; T.S.settings.nfce_ignorar = [EAN]; let put; await abre(NOTA({ itens: [{ nome: 'Café Exemplo', nome_original: 'CAFE', qtd: 1, un: 'UN', preco_total: 20, ean: EAN }] })); F('PUT', '^api/settings$', (b) => { put = b.nfce_ignorar; return b; }); await nf('ignorar', 0); await aviso('Nunca controlar'); res.push(put.length === 1 && put[0] === EAN, tx('.nfce-ign-grupo .lbl')); T.S.settings.nfce_ignorar = antes; await fecha(); return res"""),
         ["Em 45 dias", "Em 6 dias", "Em 6 semanas", False, "De 1 dia a 10 anos.",
          [["Café Exemplo", "", True], ["Pano Exemplo", "pano.jpg", False], ["Vaso Exemplo", "", False], ["Copo Exemplo", "", False]], ["Pano Exemplo · 2 UN"], False, True,
          "Ignorados"],
         "a foto que vai junto, o Quando repor com o número e a unidade, e o que já era do Nunca controlar")
    await ctx.close()

    # -- a janela que o Adicionar do CorrerIA abre: conta o que entrou
    FORA = """const q = document.createElement('iframe'); q.hidden = true; document.body.append(q); const w = q.contentWindow; window.MSGS = []; w.postMessage = (m) => { MSGS.push(m); }; window.parent = w; window.fecha = async (o = location.origin, d = { novo: 'fechar' }) => { window.dispatchEvent(new MessageEvent('message', { source: w, origin: o, data: d })); await dorme(300); };"""
    ctx, js = await abre_pagina("?novo=cupom&janela=1")
    r.eq(await js(FORA + """const res = []; await fecha(); zera(); await T.abrirJanelaNovo(); await dorme(80); F('POST', 'nfce/abrir$', { em_cache: true, nota: NOTA(), chave: K }); await poe('#nfce-url', K); await nf('ir-chrome'); await dorme(60); const base = T.S.items.find((x) => x.name === 'Café Exemplo'); F('POST', 'nfce/salvar$', { rev: T.S.rev, consumiveis: 1, itens: 0, renovados: 1, items: [{ ...base, id: 'novo1', name: 'Pano Exemplo' }], mudados: [{ ...base }] }); MSGS.length = 0; await nf('salvar'); await dorme(80); res.push(MSGS.filter((m) => m.novo === 'adicionado').map((m) => [m.tipo, m.nome])); return res"""),
         [[["cupom", "Pano Exemplo"], ["cupom", "Café Exemplo"]]],
         "a janela do CorrerIA conta o que entrou")
    await ctx.close()
    await b.close()


main("e2e_cob_nota2", body)
