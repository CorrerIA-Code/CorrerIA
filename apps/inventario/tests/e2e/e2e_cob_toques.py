"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): os toques que valem para o app todo: as fotos do cômodo, os
anexos no celular, o Agrupar por dos Bens, o porquê do gosto, os Todos e o Nenhum da seleção, o Quem abre este app, as chaves
das Configurações uma a uma, as setas nas abas, o arrastar para o lado e o link que chega de fora (também antes de os dados
chegarem). O que vem de outros apps é trocado por dentro (o window.F). Itens inventados."""
from e2e_lib import INV_FAKE, main

AJUDA = """window.ID = arg; window.IT = (id) => T.D.itemById.get(ID[id] || id); window.aviso = (t) => ate(() => ultimo().startsWith(t));
      window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
      window.vai = async (h) => { if (location.hash !== h) { location.hash = h; await dorme(90); } };
      window.tx = (s, de) => { const e = (de || document).querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; };
      window.toca = async (s, ms = 60) => { const e = document.querySelector('#view ' + s); if (e) e.click(); await dorme(ms); return !!e; };
      // escolhe arquivos no seletor do app, como a pessoa
      window.escolhe = async (nomes) => { const d = new DataTransfer(), c = document.createElement('canvas'); c.width = c.height = 40; c.getContext('2d').fillRect(0, 0, 20, 20);
        const png = await new Promise((ok) => c.toBlob(ok, 'image/png')); for (const n of nomes) d.items.add(new File([png], n, { type: 'image/png' }));
        const i = document.querySelector('#pick-files'); i.files = d.files; i.dispatchEvent(new Event('change', { bubbles: true })); };
      return true"""


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "garantia": True})
    bens = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    ids = {n: r.api("POST", "api/items", {"room": c, "name": f"{n} Exemplo", "value": 900})["item"]["id"]
           for n, c in (("Carro", bens), ("Moto", bens), ("Sabão", cons), ("Café", cons))}
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", sem_csp=True)
    await r.por_dentro(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js(AJUDA, ids)

    # -- as fotos do cômodo: uma, duas, e a que o servidor recusa
    r.eq(await js("""const res = []; await vai('#/c/varanda'); HTMLInputElement.prototype.click = ((o) => function () { if (this.type !== 'file') o.call(this); })(HTMLInputElement.prototype.click);
        const n = () => T.D.roomById.get('varanda').photos.length, n0 = n(); await toca('[data-act="room-photo-add"]'); await escolhe(['a.png']); await aviso('Foto adicionada'); res.push(ultimo(), n() - n0); limpaAviso();
        await toca('[data-act="room-photo-add"]'); await escolhe(['b.png', 'c.png']); await aviso('2 fotos'); res.push(ultimo(), n() - n0, document.querySelectorAll('#view [data-act="viewer-room"]').length - n0); limpaAviso();
        F('POST', '/photos$', { __erro: 'O cartão de memória está cheio.' }); await toca('[data-act="room-photo-add"]'); await escolhe(['d.png']); await aviso('O cartão'); res.push(ultimo(), n() - n0); Flimpa(); limpaAviso(); return res"""),
         ["Foto adicionada", 1, "2 fotos adicionadas", 3, 3, "O cartão de memória está cheio.", 3], "as fotos do cômodo: uma, duas e a que o servidor recusa")

    # -- Bens: o Agrupar por, e os Todos e o Nenhum da seleção (também no Buscar, no Vendas e nos Consumíveis)
    r.eq(await js("""const res = []; await vai('#/bens'); await toca('[data-act="bens-agrupar"][data-v="garantia"]'); res.push(T.LS.get('bens-agrupar', ''), tx('#view [data-act="bens-agrupar"][aria-pressed="true"]')); await toca('[data-act="bens-agrupar"][data-v="tipo"]');
        for (const h of ['#/bens', '#/consumiveis', '#/buscar', '#/c/varanda']) { await vai(h); await toca('[data-act="sel-start"]'); await toca('[data-act="sel-all"]'); const n = T.SEL.size; res.push([h, n > 0, tx('#view [data-act="sel-all"]')]); await toca('[data-act="sel-all"]'); res.push(T.SEL.size); await toca('[data-act="sel-end"]'); }
        return res"""),
         ["garantia", "Garantia", ["#/bens", True, "Nenhum"], 0, ["#/consumiveis", True, "Nenhum"], 0, ["#/buscar", True, "Nenhum"], 0, ["#/c/varanda", True, "Nenhum"], 0],
         "Bens agrupados pela garantia, e os Todos e o Nenhum de cada lista")

    # -- a ficha: o gosto que liga e desliga, o porquê, e o Baixar de um anexo na prévia
    r.eq(await js("""const res = []; await vai('#/i/' + ID.Café); await ate(() => T.sheet); const d = () => T.sheet.dlg, bt = (s) => { const e = d().querySelector(s); if (e) e.click(); return !!e; };
        limpaAviso(); bt('[data-act="item-gosto"][data-v="amei"]'); await ate(() => (T.gostoDe(IT('Café')) || {}).v === 'amei'); await dorme(150); if (topo() !== d()) await clica('[data-x]', 200); await ate(() => d().querySelector('[data-act="gosto-por"]'));
        res.push(bt('[data-act="gosto-por"]')); await dorme(120); res.push(tx('h2', topo())); await clica('[data-x]', 200); bt('[data-act="item-gosto"][data-v="amei"]'); await ate(() => !(T.gostoDe(IT('Café')) || {}).v); await dorme(100);
        res.push((T.gostoDe(IT('Café')) || {}).v || '', !!d().querySelector('[data-act="gosto-por"]')); limpaAviso();
        // na prévia, o Baixar só diz o que faria
        window.INV_EXPORT = (k) => 'Na prévia não baixa: ' + k; IT('Carro').anexos = [{ id: 'a1', file: 'a1.pdf', nome: 'Nota.pdf', kb: 10 }]; T.S.settings.anexos = true; await clica('[data-act="sheet-close"]', 250); location.hash = '#/i/' + ID.Carro; await ate(() => T.sheet && T.sheet.itemId === ID.Carro); await dorme(80); res.push(bt('[data-act="anexo-baixar"]')); await dorme(60); res.push(ultimo());
        delete window.INV_EXPORT; delete IT('Carro').anexos; T.S.settings.anexos = false; limpaAviso(); await clica('[data-act="sheet-close"]', 250); return res"""),
         [True, "Por que vocês amam?", "", False, True, "Na prévia não baixa: anexo"], "a ficha: o gosto liga e desliga, o porquê e o Baixar na prévia")

    # -- as chaves das Configurações, uma a uma: ligada, desligada, e a tela com o que ficou
    await js("""await vai('#/config'); window.BU = { modo: 'desligado', central: true, recall_every: 0, recall_hora: '10:00', recall_max: 10, recall_mes: 1, recall_para: [], recall_aviso: false };
        window.PUTS = []; F('GET', '^api/rev$', () => ({ rev: T.S.rev })); F('GET', '^api/luz$', { gastos: [], medidores: [] }); F('GET', '^api/pilhas$', {}); F('GET', '^api/busca$', () => ({ ...BU })); F('GET', '^api/news/people$', { people: [{ id: 'p1', name: 'Ana', eu: true, phone: 'Celular da Ana' }, { id: 'p2', name: 'Beto' }] });
        F('PUT', '^api/settings$', (b) => { PUTS.push(b); if ('busca' in b) BU.modo = b.busca; for (const k in b) if (k in BU) BU[k] = b[k]; return {}; });
        window.muda = async (k, v) => { limpaAviso(); const e = document.querySelector('#view [data-input="' + k + '"]'); if (!e) return 'sem ' + k; if (v == null) e.click(); else { e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); } await ate(() => ultimo()); await dorme(40); return ultimo(); };
        return true""")
    r.eq(await js("""const res = []; Object.assign(T.S, { memoria: true, separa: true, venda: true, nota: { tem: true, meu: '' }, cartoes: [{ id: 'c1', nome: 'Cartão Exemplo' }] }); T.S.settings.correria = true; T.CFG_TODAS = true; T.renderView(false);
        for (const k of ['memoria-on', 'anx-on', 'pecas-on', 'ap-on', 'luz-on', 'luz-on', 'ap-on', 'cartao-on', 'cartao-on', 'sep-on', 'sep-on', 'venda-on', 'nota-on', 'memoria-on', 'anx-on', 'pecas-on']) res.push(await muda(k));
        T.S.settings.venda_apps = T.S.settings.nota_email = false; return res"""),
         ["Anotações na ficha ligadas", "Anexos ligados", "Opção ligada. Na ficha de um item, toque em O que ele usa.", "Opção ligada. Toque em Escolher aparelhos.", "Gasto de luz ligado", "Gasto de luz desligado", "Opção desligada",
          "Opção ligada. No Editar de um item, escolha o cartão.", "Garantia do cartão desligada", "Opção ligada", "Opção desligada", "Opção ligada", "Opção ligada", "Anotações na ficha desligadas", "Anexos desligados", "Opção desligada"],
         "as chaves das Configurações, ligadas e desligadas")
    r.eq(await js("""const res = []; T.S.busca = { ...BU }; T.S.settings.ai = true; T.renderView(false); T.newsPeople = null; PUTS.length = 0;
        for (const k of ['busca-on', 'recall-on', 'recall-aviso', 'recall-aviso', 'recall-aviso']) res.push(await muda(k)); res.push(PUTS.filter((b) => 'recall_aviso' in b)); res.push(await muda('recall-hora', '08:30'));
        res.push(tx('#view [data-slot="recall-mes"]')); limpaAviso(); await toca('[data-act="recall-pessoa"][data-id="p2"]', 0); await ate(() => ultimo()); res.push(ultimo(), BU.recall_para); await dorme(40); limpaAviso(); await toca('[data-act="recall-pessoa"][data-id="p2"]', 0); await ate(() => ultimo()); res.push(ultimo());
        res.push(await muda('recall-on')); res.push(await muda('busca-on')); T.CFG_TODAS = false; T.renderView(false); return res"""),
         ["Busca com fonte ligada", "Conferir recalls sozinho: a cada 30 dias, às 10:00", "Aviso no celular ligado", "Aviso no celular desligado", "Aviso no celular ligado",
          [{"recall_aviso": True, "recall_para": ["p1"]}, {"recall_aviso": False}, {"recall_aviso": True}], "Conferir recalls às 08:30", "1 busca este mês.", "Beto recebe o aviso", ["p1", "p2"], "Beto não recebe o aviso",
          "Conferir recalls sozinho desligado", "Busca com fonte desligada"], "a busca com fonte e os recalls: as chaves e quem recebe")
    r.eq(await js("""const res = []; Object.assign(T.S.settings, { news: true, news_every: 0, news_para: [], news_hora: '' }); F('GET', '^api/news$', { items: [], apps: { lista: [], celulares: [] }, pc: { lista: [] } }); T.CFG_TODAS = true; T.renderView(false); await dorme(60); PUTS.length = 0;
        for (const k of ['news-auto', 'news-aviso', 'news-aviso', 'news-apps', 'news-apps', 'news-pc', 'news-pc', 'news-auto']) res.push(await muda(k)); res.push(PUTS.filter((b) => 'news_aviso' in b));
        T.S.settings.garantia_para = []; for (const k of ['gar-aviso', 'dev-aviso', 'dev-aviso', 'gar-aviso']) res.push(await muda(k)); res.push(PUTS.filter((b) => 'garantia_aviso' in b));
        // a Fala para texto: com o nome de quem transcreve, sem nome, e ainda sem ninguém
        const vz = (v) => { F('GET', '^api/voice/status', { engines: [{ id: 'stt.exemplo', name: 'Fala Exemplo' }], selected: '', ...v }); }; vz({ ready: true, name: 'Fala Exemplo' }); await T.loadVoice(true); T.renderView(false); await ate(() => document.querySelector('#view [data-input="voice-stt"]'));
        res.push(await muda('voice-stt', 'stt.exemplo')); vz({ ready: true, engine: 'stt.exemplo' }); res.push(await muda('voice-stt', 'stt.exemplo')); vz({ ready: false }); res.push(await muda('voice-stt', '')); T.CFG_TODAS = false; T.renderView(false); return res"""),
         ["Conferir sozinho: a cada 7 dias, às 10:00", "Aviso no celular ligado", "Aviso no celular desligado", "Apps do celular ligados", "Apps do celular desligados", "Apps do computador ligados", "Apps do computador desligados",
          "Conferir sozinho desligado", [{"news_aviso": True, "news_para": ["p1"]}, {"news_aviso": False}], "Aviso da garantia ligado", "Aviso do prazo de devolver ligado", "Aviso do prazo de devolver desligado", "Aviso da garantia desligado",
          [{"garantia_aviso": True, "garantia_para": ["p1"]}, {"garantia_aviso": False}], "Falar agora transcreve com Fala Exemplo", "Falar agora transcreve com stt.exemplo", "Fala para texto atualizada"], "as Novidades, os avisos da garantia e a Fala para texto")

    # -- Quem abre este app: todos, só alguns, quem entra e quem sai, e o Desfazer
    r.eq(await js("""const res = []; let A = { administra: true, todos: true, logins: [{ id: 'l1', nome: 'Ana', admin: true, pode: true }, { id: 'l2', nome: 'Beto', admin: false, pode: false }] }; F('GET', '^api/acesso$', () => A);
        F('POST', '^api/acesso$', (b) => { PUTS.push(b); A = { ...A, ...('todos' in b ? { todos: b.todos } : {}), logins: A.logins.map((u) => ({ ...u, pode: u.admin || (b.quem ? b.quem.includes(u.id) : u.pode) })) }; return A; }); PUTS.length = 0;
        T.ACESSO = null; await vai('#/'); await vai('#/config/opcoes'); await ate(() => document.querySelector('#view [data-act="acesso-todos"]')); const da = async (s) => { limpaAviso(); await toca(s, 0); await ate(() => ultimo()); res.push(ultimo()); await dorme(30); };
        await toca('[data-act="acesso-todos"][data-v="1"]'); res.push(PUTS.length); await da('[data-act="acesso-todos"][data-v=""]'); await da('[data-act="acesso-quem"][data-id="l2"]'); await da('[data-act="acesso-quem"][data-id="l2"]'); await acao(0); await aviso('Desfeito'); res.push(A.logins[1].pode);
        await toca('[data-act="acesso-quem"][data-id="l1"]'); await da('[data-act="acesso-todos"][data-v="1"]'); res.push(PUTS); F('POST', '^api/acesso$', { __erro: 'Só quem administra muda isto.' }); await da('[data-act="acesso-todos"][data-v=""]');
        // quem não administra não vê o cartão
        T.ACESSO = null; A = { administra: false }; await vai('#/'); await vai('#/config/opcoes'); await ate(() => !document.querySelector('#view #p-acesso')); res.push(!!document.querySelector('#view #p-acesso')); return res"""),
         [0, "Só quem você escolher abre o InventarIA", "Beto abre o InventarIA", "Beto não abre mais o InventarIA", True, "Todos da casa abrem o InventarIA",
          [{"todos": False}, {"quem": ["l2"]}, {"quem": []}, {"todos": False, "quem": ["l2"]}, {"todos": True}], "Só quem administra muda isto.", False], "Quem abre este app: todos, só alguns, o Desfazer e quem não administra")

    # -- o teclado e o dedo
    r.eq(await js("""const res = []; T.S.settings.ai = T.S.settings.news = true; await vai('#/pesquisas'); T.renderView(false); const seta = async (k) => { const t = document.querySelector('#view .more-tabs [aria-selected="true"]'); t.focus(); t.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true })); await dorme(60); res.push(tx('#view .more-tabs [aria-selected="true"]')); };
        await seta('ArrowRight'); await seta('End'); await seta('Home'); await vai('#/config'); await seta('ArrowRight'); await seta('ArrowLeft'); await vai('#/'); const f = document.querySelector('#view [data-form="homesearch"]'); if (f) { f.q.value = 'sofá '; f.requestSubmit(); await dorme(80); res.push(decodeURIComponent(location.hash)); await vai('#/'); document.querySelector('#view [data-form="homesearch"]').requestSubmit(); await dorme(80); res.push(location.hash); }
        await vai('#/buscar'); const g = document.querySelector('#view [data-form="search"]'); res.push(g.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))); return res"""),
         ["Recursos", "Pareceres", "Novidades", "Dados", "Integrações", "#/buscar?q=sofá", "#/buscar", False], "as setas nas abas e o Enter das buscas")
    await ctx.close()

    # -- no celular: o anexo com a câmera e o arrastar para o lado
    ctx, pg = await r.page(b, "cel", "dark", sem_csp=True)
    await r.por_dentro(pg, "#/", "#view")
    await pg.evaluate(INV_FAKE)
    await js(AJUDA, ids)
    r.eq(await js("""const res = []; const dedo = async (dx, { dy = 0, x = 200, el = document.querySelector('#view'), n = 1 } = {}) => { const f = (tipo, k) => { const t = new Touch({ identifier: 1, target: el, clientX: k, clientY: 300 + (tipo === 'touchend' ? dy : 0) });
            const l = tipo === 'touchstart' ? Array.from({ length: n }, () => t) : []; el.dispatchEvent(new TouchEvent(tipo, { bubbles: true, touches: l, changedTouches: [t] })); }; f('touchstart', x); f('touchend', x + dx); await dorme(90); res.push(location.hash); };
        await dedo(-90); await dedo(90); await dedo(90); await dedo(-40); await dedo(-90, { dy: 80 }); await dedo(-90, { x: 10 }); await dedo(-90, { n: 2 }); await vai('#/c/varanda'); await dedo(-90); await dedo(90); await vai('#/config'); await dedo(-90); await dedo(90); await dedo(-90);
        await vai('#/c/varanda'); const faixa = document.createElement('div'); faixa.style.cssText = 'overflow-x:auto;width:100px'; faixa.innerHTML = '<p style="width:900px">texto</p>'; document.querySelector('#view').append(faixa); await dedo(90, { el: faixa.firstChild });
        const d = document.querySelector('#view'), t = new Touch({ identifier: 1, target: d, clientX: 200, clientY: 300 }); d.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, touches: [t], changedTouches: [t] })); d.dispatchEvent(new TouchEvent('touchcancel', { bubbles: true, touches: [], changedTouches: [t] }));
        d.dispatchEvent(new TouchEvent('touchend', { bubbles: true, touches: [], changedTouches: [new Touch({ identifier: 1, target: d, clientX: 320, clientY: 300 })] })); await dorme(60); res.push(location.hash); return res"""),
         ["#/buscar", "#/", "#/", "#/", "#/", "#/", "#/", "#/c/varanda", "#/comodos", "#/config", "#/mais", "#/mais", "#/c/varanda", "#/c/varanda"],
         "arrastar para o lado: as abas, o cômodo, o Mais, e o que não é arrastar")

    # -- o link que chega de fora: espera os dados o tempo que for (com o app fora do ar, abre depois do Tentar de novo)
    r.eq(await js("""const res = []; await vai('#/'); const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 300 ? 2 : ms, ...a); T.S.loaded = false; T.haOpen('/c/varanda'); T.haOpen('/comodo/COZINHA'); await dorme(700); res.push(location.hash);
        T.S.loaded = true; await ate(() => location.hash !== '#/'); res.push(location.hash); window.setTimeout = st; await vai('#/'); limpaAviso();
        T.haOpen('/comodo/varanda/zona/%E0%A4'); await dorme(80); res.push(location.hash, ultimo()); T.haOpen('/i/' + ID.Moto); await ate(() => T.sheet); res.push(T.sheet && T.sheet.itemId === ID.Moto); await clica('[data-act="sheet-close"]', 250); return res"""),
         ["#/", "#/c/cozinha", "#/c/varanda", "A zona «%E0%A4» não tem itens. Este é o cômodo todo.", True], "o link que chega antes dos dados, a zona de nome quebrado e o item")
    # -- os anexos com a câmera do celular
    r.eq(await js("""const res = []; T.S.settings.anexos = true; location.hash = '#/i/' + ID.Carro; await ate(() => T.sheet && T.sheet.itemId === ID.Carro); let foi = ''; HTMLInputElement.prototype.click = function () { foi = this.id; };
        res.push(await clica('[data-act="anexo-cam"]'), foi); return res"""), [True, "pick-camera"], "o Tirar foto dos anexos abre a câmera")

    await ctx.close()
    await b.close()


main("e2e_cob_toques", body)
