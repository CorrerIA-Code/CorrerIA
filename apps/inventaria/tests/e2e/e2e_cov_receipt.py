"""Cobertura da tela: a Nota fiscal com o que quase nunca acontece: o Chrome virtual (que
liga, que não liga, a janela fechada no meio), a câmera (a nota, um produto, sem permissão), o arquivo que não abre, os
nomes completos, o Ignorar e o Nunca controlar, o Quando repor, o gasto no GerencIA (as contas, as parcelas, as categorias
separadas, o que não entrou e o Desfazer) e a lista de compras. O servidor é trocado por dentro (o window.F). Loja, produtos,
códigos e valores inventados (a chave da nota é só o número 1)."""
from e2e_lib import INV_FAKE, main

KEY = "1" * 44
EAN = "7890000000017"


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True})
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    r.api("POST", "api/items", {"room": cons, "name": "Café Exemplo", "dur": 30, "details": f"EAN {EAN}"})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", without_csp=True)
    await r.on_the_inside(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.K = arg[0]; window.EAN = arg[1]; window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
      window.tx = (s) => { const e = topo() && topo().querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; };
      window.nf = (a, v, d) => clica('[data-nfce="' + a + '"]' + (v == null ? '' : '[data-v="' + v + '"]') + (d == null ? '' : '[data-d="' + d + '"]'));
      window.erro = () => tx('.nfce-alert.error span'); window.oks = () => [...topo().querySelectorAll('.nfce-alert.ok span')].map((x) => x.textContent.trim().replace(/\\s+/g, ' '));
      window.poe = async (s, v, ev = 'input') => { const e = topo().querySelector(s); if (e.type === 'checkbox') { e.checked = v; ev = 'change'; } else e.value = v; e.dispatchEvent(new Event(ev, { bubbles: true })); await dorme(40); };
      window.fecha = async () => { if (!topo()) return; await clica('[data-nfce="fechar"], [data-x]', 150); if (topo() && topo().querySelector('[data-r="1"]')) await resp('1'); if (topo()) T.finalize(T.stack[T.stack.length - 1]); await dorme(60); };
      window.ESTADO = { chrome: { disponivel: true, ligado: true, pronto: false, tela: '/tela-inventada' }, gerencia: { ligado: false }, pendentes: [], ia_on: true, lista_on: false };
      window.NOTA = (o = {}) => ({ chave: K, modelo: '65', emitente: 'Mercado Exemplo', data: '2026-03-02', total: 30, itens: [
        { nome: 'Café Exemplo', nome_original: 'CAFE EX 500G', qtd: 1, un: 'UN', preco_total: 20, ean: EAN, ean_achado: true, ncm: '09012100' }, { nome: 'Pano Exemplo', nome_original: 'PANO EX', qtd: 2, un: 'UN', preco_total: 6, ncm: '63071000' },
        { nome: 'Vaso Exemplo', nome_original: 'VASO EX', qtd: 1, un: 'UN', preco_total: 4, destino: 'item' }], ...o });
      window.zera = () => { Flimpa(); F('GET', '^api/nfce/estado$', () => ESTADO); F('POST', 'nfce/restaurar$', {}); F('POST', 'nfce/tela$', {}); F('POST', 'nfce/dispensar$', { pendentes: [] }); };
      // abre a janela já na nota
      window.abre = async (nota, est = {}) => { await fecha(); zera(); window.ESTADO_AGORA = { ...ESTADO, ...est }; F('GET', '^api/nfce/estado$', () => ESTADO_AGORA); F('POST', 'nfce/abrir$', { em_cache: true, nota, chave: K }); T.openFiscalReceipt(); await dorme(60); await poe('#nfce-url', K); await nf('ir-chrome'); await dorme(60); };
      return true""", [KEY, EAN])

    # -- o começo: sem o link, um código de produto, o Enter e a nota guardada
    r.eq(await js("""const res = []; zera(); T.openFiscalReceipt(); await dorme(80); await nf('ir-chrome'); res.push(erro());
        F('POST', 'nfce/abrir$', { __erro: 'Esta nota não existe.' }); await poe('#nfce-url', K); topo().querySelector('#nfce-url').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); await dorme(60); res.push(erro());
        F('POST', 'nfce/abrir$', { em_cache: true, nota: NOTA({ ean_achados: 1 }) }); await nf('ir-chrome'); res.push(oks()); await nf('voltar'); res.push(!!topo().querySelector('#nfce-url'));
        // o código de um produto da casa abre o consumível dele; sem os consumíveis, diz o que é
        T.S.settings.consumiveis = false; await poe('#nfce-url', EAN); await nf('ir-chrome'); res.push(erro()); T.S.settings.consumiveis = true; await nf('ir-chrome'); await dorme(250); res.push(/Café Exemplo/.test(document.body.textContent), !!(topo() && topo().querySelector('#nfce-url'))); await fecha(); await fecha(); return res"""),
         ["Cole o link do QR Code ou a chave de 44 caracteres da nota.", "Esta nota não existe.", ["Esta nota já estava guardada."], True, "Este código é de um produto, e não de uma nota fiscal.", True, False], "o começo: sem o link, o código de um produto e a nota guardada")

    # -- o Chrome virtual: liga, abre, lê
    r.eq(await js("""const res = []; zera(); let ligou = 0; ESTADO.chrome.pronto = false; const abriu = []; F('POST', 'nfce/ligar$', () => { ligou++; return { pronto: false }; }); F('POST', 'nfce/abrir$', (b) => { abriu.push(b.url); return abriu.length === 1 ? { aguardando: true, chave: K, modelo: '65', url: K, tela: '/tela-inventada' } : {}; });
        T.openFiscalReceipt({ url: K }); await dorme(80); res.push(tx('.nfce-loading b'), topo().querySelector('[data-nfce="ler-chrome"]').disabled); F('GET', '^api/nfce/estado$', { __erro: 'Sem rede.' }); await dorme(1300); F('GET', '^api/nfce/estado$', () => ({ ...ESTADO, chrome: { ...ESTADO.chrome, pronto: true } })); await ate(() => topo().querySelector('.nfce-chrome-wrap iframe'));
        res.push(ligou, abriu.length, topo().querySelector('.nfce-chrome-wrap iframe').title); await ate(() => Fviu('nfce/tela')); res.push(Fviu('POST api/nfce/tela'));
        // copiar a chave, com e sem permissão
        Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async (t) => { window.COPIOU = t; } } }); await nf('copiar-chave'); res.push(ultimo(), COPIOU === K); navigator.clipboard.writeText = async () => { throw new Error('não'); }; await nf('copiar-chave'); res.push(ultimo());
        F('POST', 'nfce/ler$', { __erro: 'A nota ainda não abriu.' }); await nf('ler-chrome'); res.push(tx('.nfce-msg .nfce-alert')); F('POST', 'nfce/ler$', { pendentes: [], nota: NOTA() }); await nf('ler-chrome'); res.push(topo().querySelectorAll('.nfce-li').length, Fviu('nfce/restaurar')); await fecha(); return res"""),
         ["Ligando o Chrome virtual…", True, 1, 2, "Chrome virtual: nota fiscal", True, "Chave copiada", True, "Não consegui copiar", "A nota ainda não abriu.", 3, True], "o Chrome virtual: liga, abre a nota e lê")
    r.eq(await js("""const res = []; zera(); F('POST', 'nfce/abrir$', { aguardando: true, chave: K, modelo: '55' }); F('POST', 'nfce/ligar$', { __erro: 'O CorrerIA não respondeu.' }); T.openFiscalReceipt({ url: K }); await dorme(120); res.push(erro(), !!topo().querySelector('#nfce-url')); await fecha();
        // já ligado: abre a que esperava; o portal da NF-e diz o que fazer; voltar
        zera(); let n = 0; F('POST', 'nfce/abrir$', () => (n++ ? { __erro: 'O portal não abriu.' } : { aguardando: true, chave: K, modelo: '55', chrome: { tela: '/tela-inventada' } })); F('POST', 'nfce/ligar$', { pronto: true }); T.openFiscalReceipt({ url: K }); await dorme(120); res.push(/Cole a chave no portal/.test(tx('.nfce-help')), tx('.nfce-msg .nfce-alert')); await nf('voltar-passo'); res.push(!!topo().querySelector('#nfce-url')); await fecha();
        // fechou a janela enquanto o Chrome virtual abria a nota: ele volta ao que era, e ninguém fica perguntando por ele
        zera(); let solta; F('POST', 'nfce/abrir$', () => new Promise((ok) => { solta = ok; })); T.openFiscalReceipt({ url: K }); await ate(() => solta); await fecha(); __H.length = 0; solta({ aguardando: true, chave: K }); await dorme(60); res.push([...__H]);
        zera(); F('POST', 'nfce/abrir$', { aguardando: true, chave: K }); solta = null; F('POST', 'nfce/ligar$', () => new Promise((ok) => { solta = ok; })); T.openFiscalReceipt({ url: K }); await ate(() => solta); await fecha(); __H.length = 0; solta({ pronto: false }); await dorme(1400); res.push([...__H]); return res"""),
         ["O CorrerIA não respondeu.", True, True, "O portal não abriu.", True, ["POST api/nfce/restaurar"], []], "o Chrome virtual que não liga, e a janela fechada no meio")

    # -- a câmera e o arquivo
    r.eq(await js("""const res = []; const BD = window.BarcodeDetector; const cam = () => { const c = document.createElement('canvas'); c.width = 64; c.height = 48; const x = c.getContext('2d'); window.PINTA = setInterval(() => { x.fillRect(0, 0, Math.random() * 60, 40); }, 50); return c.captureStream(10); };
        const gum = navigator.mediaDevices ? navigator.mediaDevices.getUserMedia : null; if (!navigator.mediaDevices) return ['sem mediaDevices']; window.BarcodeDetector = undefined; zera(); T.openFiscalReceipt(); await dorme(60); await nf('qr'); res.push(erro());
        window.LEU = []; window.BarcodeDetector = class { static async getSupportedFormats() { return ['qr_code', 'ean_13', 'itf']; } async detect() { return LEU.map((rawValue) => ({ rawValue })); } };
        navigator.mediaDevices.getUserMedia = async () => { throw new Error('negado'); }; await nf('qr'); await dorme(60); res.push(/Não consegui abrir a câmera/.test(erro())); navigator.mediaDevices.getUserMedia = async () => cam();
        await nf('qr'); await ate(() => topo().querySelector('#nfce-qr-vid')); await nf('qr-parar'); res.push(!!topo().querySelector('#nfce-qr-vid'));
        // a nota lida abre sozinha; sem o Chrome virtual, o link fica no campo
        F('POST', 'nfce/abrir$', { em_cache: true, nota: NOTA() }); await nf('qr'); await dorme(900); LEU = [EAN, K]; await ate(() => topo().querySelector('.nfce-li')); res.push(topo().querySelectorAll('.nfce-li').length); await fecha();
        const c0 = ESTADO.chrome; ESTADO.chrome = { disponivel: false }; zera(); T.openFiscalReceipt(); await dorme(60); res.push(!!topo().querySelector('[data-nfce="ir-chrome"]')); await nf('qr'); await ate(() => topo().querySelector('#nfce-url').value); res.push(topo().querySelector('#nfce-url').value === K); ESTADO.chrome = c0;
        // só o código de um produto
        T.S.settings.consumiveis = false; LEU = [EAN]; await nf('qr'); await ate(() => erro()); res.push(erro()); T.S.settings.consumiveis = true;
        // fechou a janela enquanto a câmera abria
        let solta; navigator.mediaDevices.getUserMedia = () => new Promise((ok) => { solta = ok; }); await nf('qr'); await ate(() => solta); await fecha(); const s = cam(); solta(s); await dorme(60); res.push(s.getTracks().every((t) => t.readyState === 'ended')); clearInterval(PINTA); window.BarcodeDetector = BD; navigator.mediaDevices.getUserMedia = gum; return res"""),
         ["Este navegador não lê QR Code. Leia com a câmera do celular e cole o link aqui.", True, False, 3, False, True, "Este código é de um produto, e não de uma nota fiscal.", True], "a câmera: a nota, só um produto, sem permissão e a janela fechada no meio")
    r.eq(await js("""const res = []; zera(); T.openFiscalReceipt(); await dorme(60); const arq = async (f) => { const i = topo().querySelector('#nfce-file'), dt = new DataTransfer(); if (f) dt.items.add(f); i.files = dt.files; i.dispatchEvent(new Event('change', { bubbles: true })); await dorme(80); };
        await arq(null); F('POST', 'nfce/ler$', { __erro: 'Este arquivo não é uma nota.' }); await arq(new File(['x'], 'a.xml')); res.push(erro()); F('POST', 'nfce/ler$', { nota: NOTA({ ean_achados: 2 }) }); await arq(new File(['x'], 'a.xml')); res.push(oks()); await fecha(); return res"""),
         ["Este arquivo não é uma nota.", ["2 produtos identificados pelo código de barras."]], "o arquivo que não é uma nota, e o que é")

    # -- a revisão: marcar, o destino, completar os nomes, o Quando repor
    r.eq(await js("""const res = []; await abre(NOTA()); const li = (k) => topo().querySelector('[data-nfce-li="' + k + '"]'); res.push(tx('[data-nfce="salvar"] span')); await poe('[data-nfce-chk="1"]', false); await poe('[data-nfce-chk="2"]', false); res.push(tx('[data-nfce="salvar"] span'));
        await poe('[data-nfce-renovar="0"]', false); res.push(tx('[data-nfce="salvar"] span')); await nf('marcar', 0); res.push(tx('[data-nfce="salvar"]'), topo().querySelector('[data-nfce="salvar"]').disabled); await nf('marcar', 1); await nf('dest-todos', 'item'); res.push(tx('[data-nfce="salvar"] span')); await nf('dest-todos', 'consumivel'); await nf('dest', 1, 'item'); await nf('dest', 1, 'consumivel');
        // o Quando repor: um pronto, o Outro com a unidade, fora da faixa
        await nf('dur', 1); await nf('dur-pronta', 1, 30); res.push(li(1).querySelector('.nfce-dur').textContent.trim()); await nf('dur', 1); await nf('dur-pronta', 1, 'outro'); await poe('[data-nfce-durn="1"]', '4x5'); res.push(topo().querySelector('[data-nfce-durn="1"]').value); await nf('dur-un', 1, 7); res.push(li(1).querySelector('.nfce-dur').textContent.trim());
        await poe('[data-nfce-durn="1"]', '9999'); await poe('[data-nfce-durn="1"]', '9999', 'change'); res.push(li(1).querySelector('.err').hidden); __H.length = 0; await nf('dur', 1); await nf('salvar'); res.push(__H.length, li(1).querySelector('.err').hidden); await nf('dur-pronta', 1, ''); res.push(li(1).querySelector('.nfce-dur').textContent.trim());
        // o nome mudou para o de um que a casa tem
        await nf('dur', 1); await poe('[data-nfce-nome="1"]', 'Café Exemplo'); res.push(li(1).querySelector('.nfce-has').hidden, !!li(1).querySelector('.nfce-dur-ops')); return res"""),
         ["Adicionar 2 e renovar 1", "Renovar 1 consumível", "Adicionar 1 consumível", "Marque os itens", True, "Adicionar 3 itens", "Em 1 mês", "45", "Em 45 semanas", False, 0, False, "Quando repor", False, False], "a revisão: o que marcar, o destino, o Quando repor e o que a casa já tem")
    r.eq(await js("""const res = []; await abre(NOTA({ itens: [{ nome: 'PANO EX', qtd: 1, preco_total: 6 }, { nome: 'Café', ean: EAN, ean_achado: true }] })); F('POST', 'nfce/identificar$', { __erro: 'A IA não respondeu.' }); await nf('identificar'); res.push(erro()); await poe('[data-nfce-chk="0"]', false); await nf('identificar'); res.push(erro()); await poe('[data-nfce-chk="0"]', true);
        F('POST', 'nfce/identificar$', { ean_faltam: 3 }); await nf('identificar'); res.push(oks()); let foi; F('POST', 'nfce/identificar$', (b) => { foi = b; return { ean_achados: 1, ia_achados: 1, itens: [{ nome: 'Pano de chão Exemplo', ia_achado: true, destino: 'item', ncm: '63071000' }] }; }); await nf('identificar'); res.push(foi.indices, oks(), topo().querySelector('[data-nfce-nome="0"]').value);
        res.push(!!topo().querySelector('[data-nfce="identificar"]')); return res"""),
         ["A IA não respondeu.", "Marque pelo menos um item pendente para completar.", ["Nenhum nome novo encontrado para completar. Faltam 3 códigos de barras: tente de novo em um minuto."], [0], ["Nomes completos identificados: 1 pelo código de barras e 1 pela IA."], "Pano de chão Exemplo", False], "completar os nomes: o que a IA achou, nada novo e o erro")

    # -- o Ignorar e o Nunca controlar
    r.eq(await js("""const res = []; await abre(NOTA()); F('PUT', '^api/settings$', { __erro: 'Sem rede.' }); await nf('ignorar', 2); res.push(ultimo()); let foi; F('PUT', '^api/settings$', (b) => { foi = b.nfce_ignorar; return b; }); await nf('ignorar', 2); res.push(foi, ultimo());
        await nf('ignorar', 1); await nf('ignorar', 1); await nf('ignorar', 1); await nf('ign-ncm', 1); res.push(foi.at(-1), ultimo()); await nf('ignorar', 0); await nf('ign-so', 0); res.push(foi.at(-1) === EAN); topo().querySelector('.nfce-ign-group .lbl').click(); await dorme(40);
        F('PUT', '^api/settings$', { __erro: 'Sem rede.' }); await nf('dest', 1, 'consumivel'); res.push(ultimo()); F('PUT', '^api/settings$', {}); await nf('dest', 1, 'consumivel'); res.push(ultimo(), T.S.settings.nfce_ignorar.length); T.S.settings.nfce_ignorar = []; return res"""),
         ["Sem rede.", ["Vaso Exemplo"], "Nunca controlar: Vaso Exemplo", "63071000", "Nunca controlar: NCM 6307.10.00 · 1 item", True, "Sem rede.", "Voltou a controlar: NCM 6307.10.00 · 1 item", 2], "o Ignorar: um produto, todo o NCM, voltar e sem rede")

    # -- salvar só no InventarIA
    r.eq(await js("""const res = []; await abre(NOTA({ data: undefined }), { lista_on: true }); await nf('room', 'cozinha'); F('POST', 'nfce/salvar$', { __erro: 'O disco está cheio.' }); await nf('salvar'); res.push(erro()); let foi; const it = { id: 'nf-1', room: 'cozinha', name: 'Vaso Exemplo', cat: 'outros', qty: '1', photos: [], updatedAt: 'x', seq: 90 };
        F('POST', 'nfce/lista$', { __erro: 'O EconomIA não respondeu.' }); F('POST', 'nfce/salvar$', (b) => { foi = b; return { rev: T.S.rev, itens: 1, consumiveis: 2, renovados: 1, items: [it], mudados: [], rooms: T.S.rooms, pendentes: [] }; }); await nf('salvar'); await dorme(80); res.push(foi.room, foi.itens.map((i) => [i.nome, i.destino, !!i.renovar]), oks(), ultimo(), erro());
        // a lista de compras: tentar de novo, marcar, o que pode ser e o Desfazer
        F('POST', 'nfce/lista$', { certos: [{ produto: 'Café', linhas: [0] }], duvidas: [{ linha: 1, opcoes: ['Pano', 'Flanela'] }] }); await nf('lista-ver'); res.push([...topo().querySelectorAll('.nfce-body .lbl')].map((x) => x.textContent.trim())); await poe('[data-nfce-lista="0"]', false); res.push(topo().querySelector('[data-nfce="lista-comprei"]').disabled); await nf('lista-qual', 0, 'Pano'); await nf('lista-qual', 0, 'Pano'); await nf('lista-qual', 0, 'Flanela'); await poe('[data-nfce-lista="0"]', true);
        F('POST', 'nfce/lista$', { __erro: 'Sem rede.' }); await nf('lista-comprei'); res.push(erro()); let l; F('POST', 'nfce/lista$', (b) => { l = b; return { id: 'c1', marcados: 2 }; }); await nf('lista-comprei'); res.push(l.itens.map((x) => x.produto), oks().at(-1)); F('POST', 'nfce/lista$', { __erro: 'Já não está lá.' }); await nf('lista-desfazer'); res.push(erro()); F('POST', 'nfce/lista$', {}); await nf('lista-desfazer'); res.push(!!topo().querySelector('[data-nfce="lista-comprei"]'));
        await nf('voltar'); res.push(!!topo().querySelector('#nfce-url')); await fecha(); await T.loadData(); return res"""),
         ["O disco está cheio.", "cozinha", [["Café Exemplo", "consumivel", True], ["Pano Exemplo", "consumivel", False], ["Vaso Exemplo", "item", False]], ["Adicionados no InventarIA: 2 consumíveis e 1 item em Cozinha. Renovados: 1 consumível."],
          "Adicionados: 2 consumíveis e 1 item. Renovados: 1", "Não consegui ver a lista de compras. O EconomIA não respondeu.", ["1 item da lista está na nota", "Qual item da lista é este?"], True, "Sem rede.", ["Café", "Flanela"], "Comprado na lista do EconomIA: 2 itens.", "Já não está lá.", True, True],
         "o Adicionar e a lista de compras do EconomIA")

    # -- o gasto no GerencIA
    ger = {"ligado": True, "contas": [{"id": "b1", "nome": "Banco Exemplo", "cor": "#336699"}, {"id": "c1", "nome": "Cartão Exemplo", "cartao": True, "debito": False}], "categorias": [{"id": "k1", "nome": "Mercado", "cor": "#0a0"}, {"id": "k2", "nome": "Casa"}]}
    r.eq(await js("""const res = []; const G = arg; await abre(NOTA({ pagamento: { meio: 'pix', rotulo: 'PIX' } }), { gerencia: G }); await dorme(60); await nf('ir-fin'); res.push(tx('.nfce-gerencia-sub'), tx('[data-nfce="salvar"]')); await nf('ger-forma', 'credito'); res.push([...topo().querySelectorAll('[data-nfce="ger-conta"]')].map((x) => x.textContent.trim()), topo().querySelectorAll('[data-nfce="ger-parc"]').length); await nf('ger-parc', 3); res.push(tx('[data-nfce="ger-parc"][aria-pressed="true"]'));
        await nf('ger-parc', 'outro'); await poe('#nfce-gerencia-installment-n', '1a8'); res.push(tx('#nfce-gerencia-installment-v')); await poe('#nfce-gerencia-installment-n', ''); await poe('#nfce-gerencia-val', ''); await poe('#nfce-gerencia-installment-n', '20'); res.push(tx('#nfce-gerencia-installment-v')); await nf('ger-forma', 'vista'); await nf('ger-conta', 'b1'); await nf('ger-cat', 'k2'); res.push(tx('[data-nfce="ger-cat"][aria-pressed="true"]'));
        __H.length = 0; await nf('salvar'); res.push(erro(), __H.length); await nf('ger-forma', 'credito'); await nf('ger-parc', 2); await poe('#nfce-gerencia-val', '1.234'); await nf('ger-parc', 2); res.push(tx('[data-nfce="ger-parc"][aria-pressed="true"]')); await nf('ger-parc', 1); await nf('ger-forma', 'vista'); await nf('ger-cat', 'k2'); await poe('#nfce-gerencia-val', '1.234,50'); await poe('#nfce-gerencia-desc', ''); let foi; F('POST', 'nfce/salvar$', (b) => { foi = b; return { rev: T.S.rev, consumiveis: 2, gerencia_ok: true, gerencia_compra: 'g1', pendentes: [] }; }); await nf('salvar'); await dorme(60); res.push(foi.gerencia, ultimo(), oks());
        // o Desfazer o gasto: sem rede e com
        F('POST', 'gasto/desfazer$', { __erro: 'O GerencIA não respondeu.' }); await nf('gasto-desfazer'); res.push(erro()); F('POST', 'gasto/desfazer$', { falta: true, pendentes: [] }); await nf('gasto-desfazer'); res.push(ultimo(), tx('[data-nfce="salvar"]'), tx('.nfce-alert'));
        // só o gasto, de novo: sem valor, o que não entrou, a dúvida, sem rede e o que entrou
        await poe('#nfce-gerencia-val', '0'); await nf('salvar'); res.push(erro()); await poe('#nfce-gerencia-val', '30.5'); F('POST', 'nfce/gasto$', { gerencia_erro: 'A conta não existe.' }); await nf('salvar'); res.push(erro()); F('POST', 'nfce/gasto$', { gerencia_duvida: true, gerencia_erro: 'Confira no GerencIA.' }); await nf('salvar'); res.push(erro()); F('POST', 'nfce/gasto$', { __erro: 'Sem rede.' }); await nf('salvar'); res.push(erro());
        F('POST', 'nfce/gasto$', { gerencia_ok: true, gerencia_resumo: 'R$ 30,50 no Banco Exemplo' }); await nf('salvar'); res.push(ultimo(), oks()); await fecha(); return res""", ger),
         ["PIX", "Adicionar e lançar no GerencIA", ["Cartão Exemplo"], 13, "3x de R$ 10", "18x de R$ 1,67", "", "Casa", "Informe o valor da compra para lançar no GerencIA (ou desligue o lançamento).", 0, "2x de R$ 617",
          {"ativo": True, "descricao": "Mercado Exemplo", "valor": 1234.5, "conta": "b1", "categoria": "k2", "cartao": False, "parcelas": 1}, "Adicionados: 2 consumíveis. Gasto no GerencIA", ["Adicionados no InventarIA: 2 consumíveis.", "Gasto lançado no GerencIA: Lançado."],
          "O GerencIA não respondeu.", "Gasto desfeito no GerencIA", "Lançar no GerencIA", "Os itens desta nota já entraram no InventarIA. Falta o gasto no GerencIA.", "Informe o valor da compra para lançar no GerencIA.", "O gasto não entrou. A conta não existe.", "Confira no GerencIA.", "Sem rede.",
          "Gasto lançado no GerencIA", ["Gasto lançado no GerencIA: R$ 30,50 no Banco Exemplo."]], "o gasto no GerencIA: a forma, as parcelas, o Desfazer e só o gasto")
    r.eq(await js("""const res = []; const G = arg; const N = NOTA({ falta_gasto: true, gasto_duvida: true }); await abre(N, { gerencia: { ligado: false } }); res.push(tx('.nfce-help'), topo().querySelector('[data-nfce="salvar"]').disabled); await nf('disp-gasto'); await dorme(150); res.push(!!topo(), Fviu('nfce/dispensar'));
        // já lançada: diz, e só lança de novo se a pessoa ligar
        await abre(NOTA({ lancado_gerencia: { resumo: 'R$ 30 no Banco Exemplo' } }), { gerencia: G }); await dorme(60); await nf('ir-fin'); res.push(tx('.nfce-help'), tx('.nfce-tag.ean')); await poe('#nfce-gerencia-on', true); res.push(!!topo().querySelector('.nfce-gerencia-body')); await poe('#nfce-gerencia-on', false); await nf('voltar-passo'); res.push(topo().querySelectorAll('.nfce-li').length);
        // o que a pessoa mudou não some sem perguntar
        await clica('[data-x], [data-nfce="fechar"]', 150); res.push(/Descartar as mudanças/.test(topo().textContent)); await fecha(); await fecha();
        // sem conta nem categoria no GerencIA
        await abre(NOTA({ total: 10, pagamento: { meio: 'credito' } }), { gerencia: { ligado: true, contas: [], categorias: [] } }); await dorme(60); await nf('ir-fin'); res.push([...topo().querySelectorAll('.nfce-gerencia-body .muted')].map((x) => x.textContent)); await nf('ger-forma', 'vista'); res.push(tx('.nfce-gerencia-body .muted')); await fecha(); await fecha(); return res""", ger),
         ["O GerencIA não respondeu. Veja se ele e o CorrerIA estão ligados e abra a nota de novo.", True, False, True, "Esta nota já foi lançada no GerencIA (R$ 30 no Banco Exemplo). Ligue acima só se quiser lançar de novo.", "Já lançado", True, 3, True,
          ["Nenhum cartão de crédito no GerencIA.", "Sem categoria no GerencIA"], "Nenhuma conta para à vista, PIX ou débito no GerencIA."], "o GerencIA que não respondeu, a nota já lançada e sem contas")
    # o gasto separado por categoria
    r.eq(await js("""const res = []; const G = arg; const linhas = () => [...topo().querySelectorAll('[data-nfce="sep-grupo"]')].map((x) => x.textContent.trim().replace(/\\s+/g, ' ')); await abre(NOTA({ total: 27 }), { gerencia: G, separa: true }); F('POST', 'nfce/separar$', { __erro: 'Sem rede.' }); await dorme(40); await nf('ir-fin'); await ate(() => linhas().length); res.push(linhas()); await nf('voltar-passo'); F('POST', 'nfce/separar$', { cats: ['k1', 'k2', 'k2'] }); await nf('ir-fin'); await ate(() => linhas().length === 2); res.push(linhas());
        await nf('sep-grupo', 'k2'); await nf('sep-todos'); res.push(topo().querySelectorAll('[data-nfce="sep-cat"]').length); await nf('sep-todos'); await nf('sep-item', 1); await nf('sep-item', 1); await nf('sep-item', 1); await nf('sep-cat', 'k1'); res.push(linhas()); await nf('sep-todos'); res.push(!!topo().querySelector('[data-nfce="sep-todos"]')); await poe('#nfce-gerencia-val', '40'); res.push(linhas()); await poe('#nfce-gerencia-val', '2'); res.push(linhas()); 
        await nf('sep-item', 2); let foi; F('POST', 'nfce/salvar$', (b) => { foi = b.gerencia; return { rev: T.S.rev, itens: 1, gerencia_ok: true, gerencia_partes: [{ categoria: 'k1', valor: 1.8 }, { categoria: 'sumiu', valor: 0.2 }], gerencia_erro: '', pendentes: [] }; }); await nf('salvar'); await dorme(60); res.push(foi.partes.map((x) => [x.categoria, x.escolha]), oks().at(-1)); await fecha();
        // o gasto que não entrou: a nota fica nas Pendentes
        await abre(NOTA(), { gerencia: G }); await dorme(40); await nf('ir-fin'); F('POST', 'nfce/salvar$', { rev: T.S.rev, renovados: 1, gerencia_erro: 'A conta não existe.', pendentes: [{ chave: K, emitente: 'Mercado Exemplo', falta_gasto: true, total: 30 }] }); await nf('salvar'); await dorme(60); res.push(oks(), erro(), ultimo()); await fecha(); return res""", ger),
         [["Mercado3 produtos, desconto de R$ 3R$ 27"], ["Mercado1 produto, desconto de R$ 3R$ 17", "Casa2 produtosR$ 10"], 2, ["Mercado2 produtos, desconto de R$ 3R$ 23", "Casa1 produtoR$ 4"], False, ["Mercado2 produtos, mais R$ 10R$ 36", "Casa1 produtoR$ 4"],
          ["Mercado2 produtosR$ 1,74", "Casa1 produtoR$ 0,26"], [["k1", False], ["k1", True], ["k2", False]], "Sem categoria R$ 0,20", ["Renovados: 1 consumível."], "Os itens entraram, mas o gasto não. A conta não existe. A nota continua em Pendentes de lançamento.", "Renovados: 1 consumível"],
         "o gasto separado nas categorias, e o que não entrou no GerencIA")
    await ctx.close()
    await b.close()


main("e2e_cov_receipt", body)
