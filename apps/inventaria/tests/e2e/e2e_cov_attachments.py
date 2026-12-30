"""Cobertura da tela: os Anexos de um item da casa, de um bem e de um vendido: o
arquivo que passa do tamanho ou do número, o que não subiu, Apagar, Mandar ao Gemini Notebook (e como foi), Ler com a IA (o
que ela achou, o que a pessoa marca e o Desfazer) e a nota procurada no e-mail. A leitura da IA, o e-mail e o Gemini Notebook
são trocados por dentro (o window.F). Lojas, valores e e-mails inventados."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"anexos": True, "garantia": True})
    well = r.api("POST", "api/items", {"room": r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"], "name": "Carro Exemplo", "cat": "veiculos", "value": 50000})["item"]["id"]
    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel", "dark", without_csp=True)
    await r.on_the_inside(pg, "#/i/sal-009", "dialog[open] [data-anexos]")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.IT = (id) => T.D.itemById.get(id); window.BEM = arg;
      window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
      window.tx = (s) => { const e = topo() && topo().querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; };
      window.secao = (id) => document.querySelector('[data-anexos="' + id + '"]');
      window.linhas = (id) => [...secao(id).querySelectorAll('.attachment-row')].map((l) => [l.querySelector('b').textContent, l.querySelector('.attachment-n > span').textContent.split(' · ').slice(0, 2).join(' · '), (l.querySelector('.attachment-nb') || {}).textContent || '']);
      window.pdf = (nome, n = 9) => { const u = new Uint8Array(n); u.set(new TextEncoder().encode('%PDF-1.4\\n')); return new File([u], nome, { type: 'application/pdf' }); };
      window.ARQ = []; const cl = HTMLInputElement.prototype.click;
      HTMLInputElement.prototype.click = function () { if (this.type !== 'file') return cl.call(this); window.PEDIU = [this.multiple, this.id]; const dt = new DataTransfer(); ARQ.forEach((f) => dt.items.add(f)); this.files = dt.files; this.dispatchEvent(new Event(ARQ.length ? 'change' : 'cancel', { bubbles: true })); };
      return true""", well)

    # -- adicionar: um, vários, o grande demais, os que não cabem e o que não subiu
    r.eq(await js("""const res = [secao('sal-009').querySelector('.attachment-empty').textContent]; const S9 = 'sal-009';
        ARQ = []; T.attachmentChoose(S9); await dorme(30); res.push(ultimo()); T.attachmentChoose('nao-ha'); await T.attachmentSend('nao-ha', []);
        ARQ = [pdf('nota.pdf')]; T.attachmentChoose(S9); await aviso('Anexo guardado'); res.push(linhas(S9), document.querySelector('[data-anexos]').previousElementSibling.textContent); limpaAviso();
        // com um nome certo (o Bilhete do cartão), um arquivo só, guardado com ele
        ARQ = [pdf('qualquer.PDF'), pdf('outro.pdf')]; T.attachmentChoose(S9, false, 'Bilhete do cartão'); await aviso('Anexo guardado'); res.push(linhas(S9).at(-1)[0], PEDIU[0]); limpaAviso();
        await T.attachmentSend(S9, [pdf('grande.pdf', 15 * 1048576 + 1)]); res.push(ultimo()); limpaAviso();
        const raw = T.API.raw; T.API.raw = async () => { throw new Error('O disco está cheio.'); }; await T.attachmentSend(S9, [pdf('a.pdf')]); res.push(ultimo(), linhas(S9).length); T.API.raw = raw; limpaAviso();
        await T.attachmentSend(S9, [1, 2, 3, 4, 5].map((n) => pdf('doc' + n + '.pdf', 20 + n))); res.push(linhas(S9).length, ultimo(), [...document.querySelectorAll('#toasts .tmsg')].some((x) => x.textContent === 'Cabem mais 4 anexos: os outros ficaram de fora.'), secao(S9).querySelector('p.attachment-empty').textContent); limpaAviso();
        T.attachmentChoose(S9); res.push(ultimo()); limpaAviso(); await T.attachmentSend(S9, [pdf('mais.pdf')]); res.push(ultimo()); return res"""),
         ["A nota fiscal, a garantia, o manual: em PDF ou foto.", "", [["nota.pdf", "PDF · 1 KB", ""]], "Anexos (1)", "Bilhete do cartão.pdf", False, "grande.pdf passa de 15 MB.", "O disco está cheio.", 2, 6,
          "4 anexos guardados", True, "Já são 6 anexos, o máximo. Apague um para pôr outro.", "Já são 6 anexos, o máximo.", "Já são 6 anexos, o máximo."], "adicionar anexos: um, vários, o grande e os que não cabem")
    # -- a foto pela câmera, e a linha de cada tipo e tamanho
    r.eq(await js("""const res = []; T.attachmentChoose('sal-008', true); res.push(PEDIU[1]); ARQ = []; res.push([...['image/png', 'image/webp', 'x']].map(T.attKind), T.attSize(2.5 * 1048576), T.attSize(undefined));
        const li = document.createElement('ul'); T.draw(T.attachmentRow(IT('sal-009'), { file: 'f1', nome: 'Foto da nota', tipo: 'image/jpeg', tam: 2048, em: '2026-03-02T10:00:00' }, false), li); res.push(li.textContent.replace(/\\s+/g, ' ').includes('JPG · 2 KB · 02/03/2026'));
        // um bem, com a dica dele; o que não tem dono não abre nada
        const x = document.createElement('div'); T.draw(T.attachmentsHtml(IT(BEM)), x); res.push(x.querySelector('.attachment-empty').textContent);
        const solto = document.createElement('div'); solto.dataset.anexos = 'sumiu'; solto.textContent = 'antes'; document.body.append(solto); T.attRedraw('sumiu'); res.push(solto.textContent); solto.remove(); return res"""),
         ["pick-camera", ["PNG", "WebP", "Arquivo"], "2,5 MB", "1 KB", True, "A escritura, o IPVA, o seguro, o CRLV: em PDF ou foto.", ""], "a foto pela câmera, o tipo e o tamanho, e a dica de um bem")
    # -- Apagar: não, sem rede e sim
    r.eq(await js("""const res = []; const a = IT('sal-009').anexos.at(-1), fica = () => IT('sal-009').anexos.length; await T.attachmentDelete('sal-009', 'nao-ha'); let q = T.attachmentDelete('sal-009', a.file); await dorme(60); res.push(tx('h2')); await clica('.dlg-f .btn:not(.danger)'); await q; res.push(fica());
        F('DELETE', '/anexos/', { __erro: 'Sem rede.' }); q = T.attachmentDelete('sal-009', a.file); await dorme(60); await clica('.dlg-f .btn.danger'); await q; res.push(ultimo(), fica()); Flimpa(); q = T.attachmentDelete('sal-009', a.file); await dorme(60); await clica('.dlg-f .btn.danger'); await q; await aviso('Anexo apagado'); res.push(fica()); return res"""),
         ["Apagar o anexo?", 6, "Sem rede.", 6, 5], "Apagar um anexo: desistir, sem rede e apagar")
    # -- o Gemini Notebook: mandar, e como foi cada um
    r.eq(await js("""const res = []; const fs = IT('sal-009').anexos.map((a) => a.file); T.S.notebook = { conectado: true, envios: {} }; await T.attachmentNotebook('sal-009', 'nao-ha');
        let q = T.attachmentNotebook('sal-009', fs[0]); await dorme(60); await clica('.dlg-f .btn:not(.primary)'); await q; res.push(Fviu('/notebook'));
        F('POST', '/notebook$', { __erro: 'O CorrerIA não respondeu.' }); q = T.attachmentNotebook('sal-009', fs[0]); await dorme(60); await clica('.dlg-f .btn.primary'); await q; res.push(ultimo());
        F('POST', '/notebook$', () => ({ rev: T.S.rev, status: { estado: 'fila' } })); q = T.attachmentNotebook('sal-009', fs[0]); await dorme(60); await clica('.dlg-f .btn.primary'); await q; res.push(ultimo(), linhas('sal-009')[0][2]);
        F('GET', '^api/notebook$', { conectado: true, envios: { [fs[0]]: { estado: 'enviado', em: '2026-03-02T10:00:00' }, [fs[1]]: { estado: 'repetido' }, [fs[2]]: { estado: 'erro', motivo: 'o arquivo é grande' }, [fs[3]]: { estado: 'erro' }, [fs[4]]: { estado: 'enviado' } } });
        await T.loadNotebook('sal-009'); res.push(linhas('sal-009').map((l) => l[2]), secao('sal-009').querySelectorAll('.attachment-nb.at-end').length); F('GET', '^api/notebook$', { __erro: 'Sem rede.' }); await T.loadNotebook('sal-009'); res.push(linhas('sal-009')[1][2]);
        IT('sal-009').anexos[0].nb = '2026-03-02'; T.S.notebook = { conectado: false, envios: {} }; T.attRedraw('sal-009'); res.push(linhas('sal-009')[0][2], secao('sal-009').querySelectorAll('[data-act="anexo-nb"]').length); return res"""),
         [False, "O CorrerIA não respondeu.", "Na fila: o CorrerIA manda ao Gemini Notebook", "Na fila para o Gemini Notebook",
          ["Enviado ao Gemini Notebook em 02/03", "Já estava no Gemini Notebook", "Não foi ao Gemini Notebook: o arquivo é grande", "Não foi ao Gemini Notebook", "Enviado ao Gemini Notebook em ?"], 2, "Já estava no Gemini Notebook", "Na fila para o Gemini Notebook", 0],
         "Mandar ao Gemini Notebook, e como foi cada arquivo")
    # -- Ler com a IA: o que ela achou, marcar, usar e desfazer
    read_set = await js("""const res = []; const f = IT('sal-009').anexos[0].file; T.attachmentRead('sal-009', 'nao-ha'); const n0 = document.querySelectorAll('dialog[open]').length; const abre = async () => { T.attachmentRead('sal-009', f); await dorme(80); };
        const L = { comprado_em: '2026-02-10', valor: 799.9, loja: 'Loja Exemplo', garantia_ate: '2027-02-10' };
        F('POST', '/ler$', { __erro: 'A IA não respondeu.' }); await abre(); res.push(tx('.formerr'), topo().querySelector('[data-ok]').disabled); await clica('[data-x]', 150);
        F('POST', '/ler$', {}); await abre(); res.push(tx('[data-slot="anx-ler"]'), topo().querySelector('[data-ok]').disabled); await clica('[data-x]', 150);
        F('POST', '/ler$', { sugestoes: L }); await abre(); for (const c of topo().querySelectorAll('.attachment-sug input')) c.click(); __H.length = 0; await clica('[data-ok]', 200); res.push(document.querySelectorAll('dialog[open]').length === n0, __H.length);
        await abre(); F('PUT', '^api/items/', { __erro: 'Sem rede.' }); await clica('[data-ok]'); res.push(ultimo(), topo().querySelector('[data-ok]').disabled); Flimpa(); await clica('[data-ok]', 0); await aviso('Item atualizado com o anexo');
        const i = IT('sal-009'); res.push(i.value, i.valueAt.slice(0, 10), i.warranty, i.details); await acao(0); await aviso('Desfeito'); const v = IT('sal-009'); res.push(v.value, v.warranty || '', v.details || '');
        // o que a tela diz de um item sem valor e de um com garantia
        const t = (it, s) => { const d = document.createElement('div'); T.draw(T.sugList(it, s), d); return [...d.querySelectorAll('small')].map((x) => x.textContent); };
        res.push(t({ warranty: '2026-12-01' }, L), t({ value: 10, createdAt: '2026-01-05' }, L).slice(0, 2)); T.S.settings.garantia = false; res.push(t({}, L).length, T.sugList({}, { garantia_ate: '2027-01-01' })); T.S.settings.garantia = true;
        // só a loja marcada, num item já com detalhes, e o Desfazer que falha
        F('POST', '/ler$', { sugestoes: { loja: 'Loja Exemplo' } }); await T.API.put('api/items/sal-009', { details: 'Preta' }); await T.loadData(); limpaAviso(); await abre(); await clica('[data-ok]', 0); await aviso('Item atualizado com o anexo'); res.push(IT('sal-009').details); F('PUT', '^api/items/', { __erro: 'Não voltou.' }); await acao(); res.push(ultimo()); Flimpa();
        // fechar enquanto a IA lê
        let solta; F('POST', '/ler$', () => new Promise((ok) => { solta = ok; })); await abre(); await clica('[data-x]', 150); solta({}); await dorme(40); await abre(); await clica('[data-x]', 150); solta({ __erro: 'x' }); await dorme(40); res.push(document.querySelectorAll('dialog[open]').length === n0); Flimpa(); return res""")
    r.eq(read_set, ["A IA não respondeu.", True, "A IA não achou a data da compra, o valor, a loja nem a garantia neste arquivo.", True, True, 0, "Sem rede.", False, 799.9, "2026-02-10", "2027-02-10", "Barra de som preta com controle.\nLoja: Loja Exemplo", 650, "", "Barra de som preta com controle.",
                 ["", "agora sem valor", "vai para os Detalhes", "agora 01/12/2026"], ["o valor é de 05/01/2026", "agora R$\xa010"], 3, "", "Preta\nLoja: Loja Exemplo", "Não voltou.", True], "Ler com a IA: usar os marcados, o Desfazer e fechar no meio")

    # -- a nota procurada no e-mail
    r.eq(await js("""const res = []; const n0 = document.querySelectorAll('dialog[open]').length; Object.assign(T.S.settings, { nota_email: true, correria: true }); T.S.nota = { meu: true }; const it = IT('sal-007'); it.brand = 'Marca Exemplo';
        F('POST', '/nota$', { __erro: 'O CorrerIA não respondeu.' }); T.openEmailInvoice('nao-ha'); T.openEmailInvoice('sal-007'); await dorme(80);
        res.push(topo().querySelector('#nm-q').value, /não respondeu/.test(tx('[data-slot="nota"]')));
        F('POST', '/nota$', { emails: [] }); await clica('[data-nm-denovo]'); res.push(tx('[data-slot="nota"]')); topo().querySelector('#nm-q').value = ' '; __H.length = 0; await clica('[data-ok]'); res.push(__H.length);
        F('POST', '/nota$', { emails: [{ id: 'e1', assunto: 'Seu pedido', de: 'Loja Exemplo', dia: '2026-02-10', arquivos: ['nota.pdf'] }, { id: 'e2', assunto: '', de: '', arquivos: [] }] }); topo().querySelector('#nm-q').value = 'tv'; topo().querySelector('[data-nm]').requestSubmit(); await dorme(80);
        res.push([...topo().querySelectorAll('[data-email]')].map((x) => x.textContent.trim().replace(/\\s+/g, ' ')));
        F('POST', '/nota/pegar$', { __erro: 'O e-mail sumiu.' }); await clica('[data-email="e1"]'); res.push(ultimo(), topo().querySelectorAll('[data-email]').length);
        F('POST', '/nota/pegar$', { sugestoes: {} }); await clica('[data-email="e2"]'); res.push(tx('[data-slot="nota"]'), tx('[data-ok]'), topo().querySelector('[data-ok]').disabled); await clica('[data-volta]'); res.push(topo().querySelectorAll('[data-email]').length);
        // a nota em arquivo: vai para os anexos; a IA não leu, e o que o e-mail dizia serve
        const g = { ...it, anexos: [{ file: 'n1', nome: 'nota.pdf', tipo: 'application/pdf', tam: 2048 }] };
        F('POST', '/nota/pegar$', { rev: T.S.rev, item: g, guardado: 'n1', ler: 'n1', sugestoes: { loja: 'Loja Exemplo' } }); F('POST', '/anexos/n1/ler$', { __erro: 'A IA não respondeu.' }); await clica('[data-email="e1"]'); res.push(ultimo(), tx('.formerr'), topo().querySelectorAll('.attachment-sug li').length);
        F('DELETE', '/anexos/n1$', { __erro: 'Sem rede.' }); await acao(); res.push(ultimo(), IT('sal-007').anexos.length); await clica('[data-volta]'); limpaAviso(); F('POST', '/anexos/n1/ler$', { sugestoes: { valor: 2000 } }); await clica('[data-email="e1"]'); res.push(topo().querySelectorAll('.attachment-sug li').length); topo().querySelector('[data-nm]').requestSubmit();
        F('DELETE', '/anexos/n1$', { rev: T.S.rev, item: { ...it, anexos: [] } }); await acao(0); await aviso('Desfeito'); res.push(IT('sal-007').anexos.length);
        F('PUT', '^api/items/sal-007', (b) => ({ rev: T.S.rev, item: { ...it, value: b.value, details: b.details } })); await clica('[data-ok]', 0); await aviso('Item atualizado'); res.push(IT('sal-007').value, IT('sal-007').details);
        // fechar enquanto procura: a resposta não faz nada
        let solta; F('POST', '/nota$', () => new Promise((ok) => { solta = ok; })); T.openEmailInvoice('sal-007'); await dorme(50); await clica('[data-x]', 150);
        const abertas = () => document.querySelectorAll('dialog[open]').length; for (let k = 0; k < 50 && abertas() > n0; k++) await dorme(40);
        solta({ emails: [] }); await dorme(40); res.push(abertas() === n0); Flimpa(); return res"""),
         ["Smart TV 55 polegadas Marca Exemplo", True, "Nada achado no seu e-mail. Procure pela loja ou pela marca.", 0, ["Seu pedido Loja Exemplo · 10/02/2026nota.pdf", "Sem assunto"], "O e-mail sumiu.", 2,
          "O e-mail não traz a nota em arquivo.", "Usar os marcados", True, 2, "Nota guardada nos anexos", "A IA não respondeu.", 1, "Sem rede.", 1, 2, 0, 2000, "TV 4K com controle remoto.\nLoja: Loja Exemplo", True], "a nota procurada no e-mail: achar, guardar, ler e o Desfazer")
    # -- os vendidos: o recibo fica no vendido certo
    r.eq(await js("""T.S.sold = [{ id: 'v1', name: 'Rádio Exemplo', soldAt: '2026-01-02' }, { id: 'v2', name: 'Abajur Exemplo', soldAt: '2026-01-02' }]; T.attStore({ id: 'v1', name: 'Rádio Exemplo', soldAt: '2026-01-02', anexos: [{ file: 'r' }] }, T.S.rev); return T.S.sold.map((v) => (v.anexos || []).length)"""), [1, 0], "o recibo fica no vendido certo")
    await ctx.close()
    await b.close()


main("e2e_cov_attachments", body)
