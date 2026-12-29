"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): o Amei e o Odiei (na ficha, na tela Amados e odiados, a janela do
Adicionar e do Editar, o porquê) e o Substituir um consumível: por um arquivado, por um nome, por uma mensagem, uma foto ou
um PDF que a IA lê, com a duração escolhida. Com o servidor de verdade; os erros e a leitura da IA são trocados por dentro (o
window.F). Marcas e produtos inventados."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True})
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    ids = {n: r.api("POST", "api/items", {"room": cons, "name": f"{n} Exemplo", "dur": 30, "cat": "c-limpeza"})["item"]["id"] for n in ("Sabão", "Café", "Vela", "Pilha", "Esponja")}
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", sem_csp=True)
    await r.por_dentro(pg, "#/amados", ".mscreen")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.ID = arg; window.IT = (n) => T.D.itemById.get(ID[n]);
      window.aviso = (t) => ate(() => ultimo().startsWith(t));
      window.tx = (s) => { const e = topo() && topo().querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; };
      window.fecha = async () => { await clica('[data-x]', 120); if (topo() && topo().querySelector('[data-r="descartar"]')) await resp('descartar'); await ate(() => !topo(), 2000); };
      window.tela = () => document.querySelector('#view .mscreen').textContent.replace(/\\s+/g, ' ');
      window.g = (n) => { const x = IT(n).gosto; return x ? [x.v, x.por || ''] : null; };
      // o que a pessoa escolheria na janela de arquivos do aparelho
      window.ARQ = []; const cl = HTMLInputElement.prototype.click;
      HTMLInputElement.prototype.click = function () { if (this.type !== 'file') return cl.call(this); const dt = new DataTransfer(); ARQ.forEach((f) => dt.items.add(f)); this.files = dt.files; this.dispatchEvent(new Event(ARQ.length ? 'change' : 'cancel', { bubbles: true })); };
      window.foto = async (nome) => { const c = document.createElement('canvas'); c.width = 60; c.height = 40; c.getContext('2d').fillRect(5, 5, 20, 20); return new File([await new Promise((ok) => c.toBlob(ok, 'image/png'))], nome, { type: 'image/png' }); };
      return true""", ids)

    # -- o Amei e o Odiei de um consumível, com o porquê
    r.eq(await js("""const res = [/Nada amado nem odiado ainda/.test(tela())];
        await T.mudarGosto(IT('Sabão'), 'amei', { perguntar: true }); await dorme(60); res.push(tx('h2'), g('Sabão')); topo().querySelector('#gp-por').value = 'rende bem'; topo().querySelector('[data-gp]').requestSubmit(); await aviso('Amado'); res.push(g('Sabão'));
        await acao(0); await ate(() => !IT('Sabão').gosto); res.push(g('Sabão'));
        // sem o porquê: o aviso vem quando a janela fecha
        await T.mudarGosto(IT('Sabão'), 'odiei', { perguntar: true }); await dorme(60); res.push(tx('h2')); await fecha(); await aviso('Odiado'); res.push(ultimo(), g('Sabão'));
        await T.mudarGosto(IT('Sabão'), 'amei'); await aviso('Amado'); await acao(0); await ate(() => IT('Sabão').gosto.v === 'odiei'); res.push(g('Sabão'));
        await T.mudarGosto(IT('Sabão'), ''); res.push(ultimo()); await T.mudarGosto(IT('Sabão'), 'amei'); await T.mudarGosto(IT('Sabão'), ''); res.push(ultimo()); return res"""),
         [True, "Por que vocês amam?", ["amei", ""], ["amei", "rende bem"], None, "Por que vocês odeiam?", "Odiado: o EconomIA não sugere mais", ["odiei", ""], ["odiei", ""], "Sem o Odiei", "Sem o Amei"],
         "o Amei e o Odiei: o porquê, o Desfazer e tirar")
    r.eq(await js("""const res = []; T.abrirPorque(IT('Café')); res.push(!!topo()); await T.mudarGosto(IT('Café'), 'amei'); T.abrirPorque(IT('Café')); await dorme(40); topo().querySelector('#gp-por').value = 'suave';
        F('POST', '/gosto$', { __erro: 'Sem rede.' }); await clica('[data-ok]'); res.push(tx('[data-err]')); await T.mudarGosto(IT('Café'), 'odiei'); res.push(ultimo(), g('Café')); Flimpa(); await clica('[data-ok]', 0); await aviso('Porquê guardado'); res.push(g('Café'));
        F('POST', '/gosto$', { __erro: 'Não voltou.' }); await acao(); res.push(ultimo()); Flimpa(); T.refreshAll(); await T.mudarGosto(IT('Vela'), 'odiei'); await T.mudarGosto(IT('Pilha'), 'amei');
        // na ficha: quem marcou e quando
        res.push(/Por quê: suave/.test(toMarkup(T.gostoHtml(IT('Café'))).replace(/<[^>]+>/g, '')), /Sem o porquê/.test(toMarkup(T.gostoHtml({ ...IT('Pilha'), gosto: { v: 'amei' } })))); return res"""),
         [False, "Sem rede.", "Sem rede.", ["amei", ""], ["amei", "suave"], "Não voltou.", True, True], "o porquê que não gravou fica na janela")

    # -- Amados e odiados: as marcas e os produtos de fora do inventário
    r.eq(await js("""const res = []; const abre = async (l, ed) => { T.openOdiar(l, ed); await dorme(50); }; const poe = (n, v) => { const e = topo().querySelector('[data-od]')[n]; e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); };
        await abre('odiados'); await clica('[data-ok]'); res.push(tx('[data-err]')); poe('nome', 'Marca Zeta'); poe('por', 'acaba rápido'); await clica('[data-outro]', 0); await aviso('Adicionado. Pode'); res.push(topo().querySelector('#od-nome').value, T.S.odiados.map((o) => [o.tipo, o.nome, o.por]));
        await clica('[data-od-tipo="produto"]'); res.push(topo().querySelector('#od-nome').placeholder); poe('nome', 'Sabão Zeta 1 kg'); topo().querySelector('#od-nome').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); await aviso('Sabão Zeta 1 kg: odiado');
        await acao(0); await aviso('Sabão Zeta 1 kg saiu dos odiados'); res.push(T.S.odiados.length); await acao(0); await ate(() => T.S.odiados.length === 2); res.push(T.S.odiados.length, T.amadosVer());
        // o gosto trocado na janela: a tela vai para a aba dele
        await abre('odiados'); await clica('[data-od-gosto="amados"]'); res.push(tx('h2'), topo().getAttribute('aria-label')); await clica('[data-od-gosto="odiados"]'); await clica('[data-od-gosto="amados"]'); poe('nome', 'Marca Ípsilon'); topo().querySelector('[data-od]').requestSubmit(); await aviso('Marca Ípsilon: amado'); res.push(T.amadosVer(), T.S.amados.length);
        // o mesmo nome de novo só troca o porquê, e o Desfazer volta o de antes
        await abre('odiados'); poe('nome', 'marca zeta'); poe('por', 'cheiro forte'); await clica('[data-ok]', 0); await ate(() => T.S.odiados.some((o) => o.por === 'cheiro forte')); await ate(() => !topo()); await dorme(60); res.push(T.S.odiados.length); await acao(0); await ate(() => T.S.odiados.some((o) => o.por === 'acaba rápido')); res.push(T.S.odiados.length); return res"""),
         ["Escreva o nome da marca ou do produto.", "", [["marca", "Marca Zeta", "acaba rápido"]], "Ex.: Sabão Rex 1 kg", 1, 2, "odiei", "Amar marca ou produto", "Amar marca ou produto", "amei", 1, 2, 2],
         "o Adicionar dos amados e dos odiados: o outro, o Enter, a troca do gosto e o Desfazer")
    r.eq(await js("""const res = []; const abre = async (l, ed) => { T.openOdiar(l, ed); await dorme(50); }; const poe = (n, v) => { topo().querySelector('[data-od]')[n].value = v; }; const od = (n) => T.S.odiados.find((o) => o.nome.startsWith(n));
        await abre('odiados', od('Marca Zeta')); __H.length = 0; await clica('[data-ok]', 200); res.push(!!topo(), __H.length); await abre('odiados', od('Marca Zeta')); poe('nome', 'Marca Zeta Nova'); await clica('[data-ok]', 0); await aviso('Marca salva'); res.push(od('Marca').nome); await acao(0); await ate(() => od('Marca').nome === 'Marca Zeta'); res.push(od('Marca').nome);
        await abre('odiados', od('Sabão')); poe('por', 'mancha'); await clica('[data-ok]', 0); await aviso('Produto salvo'); F('PUT', '^api/amados|^api/odiados', { __erro: 'Não voltou.' }); await acao(); res.push(ultimo());
        await abre('odiados', od('Sabão')); poe('por', 'mancha muito'); await clica('[data-ok]'); res.push(tx('[data-err]')); await fecha(); Flimpa();
        await abre('odiados', od('Sabão')); await clica('[data-od-gosto="amados"]'); res.push(tx('h2')); await clica('[data-ok]', 0); await aviso('Sabão Zeta 1 kg: amado'); res.push(T.S.odiados.length, T.S.amados.length, T.amadosVer());
        await T.tirarOdiado('nao-ha'); F('DELETE', '^api/odiados', { __erro: 'Sem rede.' }); await T.tirarOdiado(od('Marca').id); res.push(ultimo(), T.S.odiados.length); F('POST', '^api/odiados', { __erro: 'Sem rede mesmo.' }); await T.voltaOdiado({ id: 'x', tipo: 'marca', nome: 'X' }); res.push(ultimo()); Flimpa(); return res"""),
         [False, 0, "Marca Zeta Nova", "Marca Zeta", "Não voltou.", "Não voltou.", "Editar gosto", 1, 2, "amei", "Sem rede.", 1, "Sem rede mesmo."], "o Editar gosto: igual só fecha, muda de aba, e o que não gravou avisa")
    r.eq(await js("""const res = []; const cartoes = () => [...document.querySelectorAll('#view .zone h2, #view .zone .zone-t, #view .zone summary')].length; const conta = () => (document.querySelector('#view .ssum-n') || {}).textContent;
        T.LS.set('amados-ver', 'amei'); T.renderView(false); res.push(conta(), /pelo EconomIA/.test(tela())); T.S.amados.push({ id: 'e1', tipo: 'outro', nome: 'Marca do EconomIA', by: 'EconomIA' }); T.renderView(false); res.push(conta(), /pelo EconomIA/.test(tela()));
        T.LS.set('amados-ver', 'odiei'); T.renderView(false); res.push(conta()); const o = T.S.odiados; T.S.odiados = []; T.D.itemById.get(ID['Vela']).gosto = null; T.renderView(false); res.push(conta()); T.S.odiados = o; T.S.amados.pop();
        // o cartão fechado de antes (um só, Marcas e produtos) fecha os dois de agora
        T.LS.set('amados-fechados', ['marcas', 'marcas-amadas']); T.LS.set('amados-fechados-2', false); T.renderView(false); res.push(T.LS.get('amados-fechados', []).sort()); T.LS.set('amados-fechados', []);
        const c = IT('Café').cat; IT('Café').cat = 'nao-existe'; T.LS.set('amados-ver', 'amei'); T.renderView(false); res.push(/Café Exemplo/.test(tela())); IT('Café').cat = c; return res"""),
         ["4 amados", False, "5 amados", True, "2 odiados", "Nenhum item odiado.", ["marcas", "marcas-amadas", "produtos", "produtos-amados"], True], "a tela Amados e odiados: a conta, o que veio do EconomIA e o fechado de antes")

    # -- Substituir: por um nome, com a duração escrita
    r.eq(await js("""const res = []; await T.loadData(); T.derive(); T.openSubstituir(IT('Café')); await dorme(60); res.push(/suave/.test(tx('.sb-gosto')), !!topo().querySelector('.sb-qual'));
        await clica('[data-ok]'); res.push(tx('[data-err]')); const f = topo().querySelector('[data-sb]'); f.nome.value = 'Café Novo'; await clica('[name="sb-dur"][value="outra"]'); f.sbDurN.value = ''; await clica('[data-ok]'); res.push(tx('[data-err]'));
        f.sbDurN.value = '99'; f.sbDurU.value = '365'; await clica('[data-ok]'); res.push(tx('[data-err]')); f.sbDurN.value = '6'; f.sbDurU.value = '7';
        F('POST', '/substitute$', { __erro: 'Sem rede.' }); f.requestSubmit(); await dorme(60); res.push(tx('[data-err]')); Flimpa(); f.nome.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); await aviso('Café Novo no lugar de Café Exemplo');
        const n = T.D.consItems.find((i) => i.name === 'Café Novo'); res.push(n.dur, !!IT('Café').archived); F('POST', '/archive$', { __erro: 'Não voltou.' }); await acao(); res.push(ultimo()); Flimpa(); return res"""),
         [True, False, "Escreva o nome do novo.", "Diga quanto dura, até 10 anos.", "Diga quanto dura, até 10 anos.", "Sem rede.", 42, True, "Não voltou."], "Substituir por um novo, com a duração escrita")
    # por um arquivado: volta como estava, e o Desfazer também
    r.eq(await js("""const res = []; await T.arquivarItem(IT('Vela'), true); res.push(ultimo()); await T.arquivarItem(IT('Vela'), false); res.push(ultimo()); await acao(0); await ate(() => IT('Vela').archived); F('POST', '/archive$', { __erro: 'Sem rede.' }); await T.arquivarItem(IT('Pilha'), true); res.push(ultimo()); Flimpa();
        await T.arquivarItem(IT('Esponja'), true); F('POST', '/archive$', { __erro: 'Não voltou.' }); await acao(); res.push(ultimo()); Flimpa();
        T.openSubstituir(IT('Sabão')); await dorme(60); res.push([...topo().querySelectorAll('.sb-qual .chip')].map((c) => c.textContent.trim())); await clica('[name="sb-qual"][value="' + ID['Vela'] + '"]'); res.push(topo().querySelector('[data-sb-novo]').hidden, topo().querySelector('[data-sb-ler]').hidden);
        await clica('[name="sb-dur"][value="90"]'); await clica('[data-ok]', 0); await aviso('Vela Exemplo de volta, no lugar de Sabão Exemplo'); res.push(!!IT('Vela').archived, IT('Vela').dur, !!IT('Sabão').archived);
        await acao(0); await ate(() => IT('Vela').archived && IT('Vela').dur === 30); res.push(!!IT('Vela').archived, IT('Vela').dur, !!IT('Sabão').archived); return res"""),
         ["Arquivado", "De volta aos consumíveis", "Sem rede.", "Não voltou.", ["Um novo", "Amado: Café Exemplo", "Esponja Exemplo", "Vela Exemplo"], True, True, False, 90, True, True, 30, False],
         "Substituir por um arquivado, que volta como estava")

    # -- Substituir pela IA: a mensagem, a foto e o PDF
    r.eq(await js("""const res = []; let foi; T.openSubstituir(IT('Sabão')); await dorme(60); F('POST', '^api/ai/consumivel$', (b) => { foi = b; return { item: { name: 'Sabão Beta', details: 'neutro', cat: 'c-limpeza', dur: 90 } }; });
        await clica('[data-sb-imp="texto"]', 80); await clica('[data-ok]'); res.push(topo().querySelector('#paste-text').getAttribute('aria-invalid')); topo().querySelector('#paste-text').value = 'troquei pelo Beta'; topo().querySelector('[data-paste-form]').requestSubmit(); await aviso('Preenchido pela IA');
        const f = () => topo().querySelector('[data-sb]'); res.push(foi.texto, foi.anexos, f().nome.value, topo().querySelector('[name="sb-dur"]:checked').value);
        await clica('[data-sb-imp="texto"]', 80); await clica('[data-x]', 150); res.push(tx('h2'));
        // sem escolher nada; um arquivo que não é foto; a foto e o PDF juntos; a duração que não está na lista
        window.ARQ = []; await clica('[data-sb-imp="arquivos"]'); window.ARQ = [new File(['x'], 'lista.txt', { type: 'text/plain' })]; await clica('[data-sb-imp="arquivos"]', 80); res.push(ultimo());
        F('POST', '^api/ai/consumivel$', (b) => { foi = b; return { item: { name: 'Sabão Gama', dur: 45 } }; }); window.ARQ = [await foto('frente.png'), new File(['%PDF-1.4'], 'nota.PDF', { type: '' })]; document.querySelector('#toasts').textContent = '';
        await clica('[data-sb-imp="arquivos"]', 0); await aviso('Preenchido pela IA'); res.push(foi.anexos.map((a) => [a.nome, a.b64.slice(0, 20)]), f().nome.value, f().sbDurN.value, f().sbDurU.value, topo().querySelectorAll('.sb-foto').length);
        // a câmera: outra foto no lugar da de antes; tirar a foto; a foto que não abre
        F('POST', '^api/ai/consumivel$', { item: { name: 'Sabão Delta' } }); window.ARQ = [await foto('outra.png')]; document.querySelector('#toasts').textContent = ''; await clica('[data-sb-imp="camera"]', 0); await aviso('Preenchido pela IA'); res.push(topo().querySelectorAll('.sb-foto').length); await clica('[data-sb-rm="0"]'); res.push(topo().querySelectorAll('.sb-foto').length, topo().querySelector('[data-sb-fotos]').hidden);
        document.querySelector('#toasts').textContent = ''; window.ARQ = [new File(['não é foto'], 'x.png', { type: 'image/png' })]; await clica('[data-sb-imp="arquivos"]', 0); await ate(() => ultimo()); res.push(!!ultimo()); return res"""),
         ["true", "troquei pelo Beta", [], "Sabão Beta", "90", "Sabão Exemplo", "Escolha uma foto ou um PDF.", [["frente.png", "data:image/jpeg;base"], ["nota.PDF", "data:application/pdf"]], "Sabão Gama", "45", "1", 1, 1, 0, True, True],
         "Substituir pela mensagem, pela foto e pelo PDF que a IA leu")
    r.eq(await js("""const res = []; const f = () => topo().querySelector('[data-sb]'); document.querySelector('#toasts').textContent = '';
        // o arquivo grande demais e mais de seis
        const grande = new File([new Uint8Array(15 * 1024 * 1024 + 1)], 'manual.pdf', { type: 'application/pdf' }); window.ARQ = [grande]; await clica('[data-sb-imp="arquivos"]', 0); await ate(() => ultimo()); res.push(ultimo());
        document.querySelector('#toasts').textContent = ''; let foi; F('POST', '^api/ai/consumivel$', (b) => { foi = b; return {}; }); const um = await foto('f.png'); window.ARQ = Array(8).fill(um).map((x, i) => new File([x], 'f' + i + '.png', { type: 'image/png' })); await clica('[data-sb-imp="arquivos"]', 0); await aviso('Preenchido'); res.push(foi.anexos.length, f().nome.value, topo().querySelectorAll('.sb-foto').length);
        // a IA que não leu: o erro na janela, e dá para tentar de novo; lendo, os botões param
        let solta; F('POST', '^api/ai/consumivel$', () => new Promise((ok) => { solta = ok; })); await clica('[data-sb-imp="arquivos"]', 0); await ate(() => solta); __H.length = 0; res.push(topo().querySelector('[data-ok]').disabled, topo().querySelector('[data-sb-imp="texto"]').disabled); f().requestSubmit(); topo().querySelector('[data-sb-lendo]').click(); await dorme(40); res.push(__H.length);
        solta({ __erro: 'A IA não respondeu.' }); await ate(() => !topo().querySelector('[data-ok]').disabled); res.push(tx('[data-err]'));
        // grava com as fotos e o que a IA leu
        f().nome.value = 'Sabão Final'; await clica('[data-ok]', 0); await aviso('Sabão Final no lugar de'); const n = T.D.consItems.find((i) => i.name === 'Sabão Final'); res.push(n.photos.length, n.source || ''); await acao(0); await ate(() => !IT('Sabão').archived && !T.D.consItems.some((i) => i.name === 'Sabão Final')); res.push(T.D.consItems.some((i) => i.name === 'Sabão Final'));
        // fechar enquanto a IA lê: a resposta não abre nada
        T.openSubstituir(IT('Sabão')); await dorme(50); window.ARQ = [um]; solta = null; await clica('[data-sb-imp="arquivos"]', 0); await ate(() => solta); await clica('[data-x]', 200); if (topo()) await resp('descartar'); solta({ item: { name: 'Tarde demais' } }); await dorme(80); res.push(!!topo()); Flimpa(); return res"""),
         ["O arquivo passa de 15 MB, o máximo para anexar.", 6, "", 6, True, True, 0, "A IA não respondeu.", 6, "ia", False, False], "Substituir: o arquivo grande, mais de seis, a IA que não leu e fechar no meio")
    await ctx.close()
    await b.close()


main("e2e_cob_gosto", body)
