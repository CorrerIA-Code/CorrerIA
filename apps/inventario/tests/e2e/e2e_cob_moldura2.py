"""Cobertura da tela (PADROES.md, «Toda mudança», item 3): a moldura do app: a janela num navegador que não fecha sozinho com o
toque fora, a que o Voltar não devolve, o foco que volta, a tela que deu errado, a tela que entra pelo lado do dedo, os endereços
do que está desligado, o Agora com os cartões que mudam de lugar, e a cor do cômodo que não existe mais. Itens inventados; os
dias são contados de hoje."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "garantia": True, "anexos": True})
    bens = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    ids = {n: r.api("POST", "api/items", {"room": bens, "name": f"{n} Exemplo", "cat": "veiculos", "value": 900})["item"]["id"] for n in ("Moto", "Carro")}
    b = await r.browser(p)
    ctx, pg = await r.page(b, "cel", "dark", sem_csp=True, motion="no-preference", init="delete HTMLDialogElement.prototype.closedBy;")
    await r.por_dentro(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.ID = arg; window.IT = (id) => T.D.itemById.get(ID[id] || id); window.aviso = (t) => ate(() => ultimo().startsWith(t)); window.limpaAviso = () => { const t = document.querySelector('#toasts'); if (t) t.textContent = ''; };
      window.tx = (s, de) => { const e = (de || document).querySelector(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; }; window.txs = (s, de) => [...(de || document).querySelectorAll(s)].map((e) => e.textContent.trim().replace(/\\s+/g, ' '));
      window.vai = async (h) => { location.hash = h; await dorme(120); }; window.fim = (ms = 3000) => ate(() => !topo(), ms); return true""", ids)

    # -- as janelas
    r.eq(await js("""const res = []; const abre = async (x = {}) => { T.openDialog({ label: 'Teste', html: fromMarkup('<div class="dlg"><div class="dlg-b"><input name="a"></div></div>'), ...x }); await dorme(60); return topo(); }; const ev = (el, t) => el.dispatchEvent(new (t === 'click' ? MouseEvent : PointerEvent)(t, { bubbles: true, cancelable: true }));
        // o toque fora fecha; o que começou dentro e soltou fora, não; o cancelar de um campo de dentro também não
        let d = await abre(); ev(d.querySelector('input'), 'pointerdown'); ev(d, 'click'); await dorme(60); res.push(!!topo()); d.querySelector('input').dispatchEvent(new Event('cancel', { bubbles: true })); await dorme(60); res.push(!!topo()); ev(d, 'pointerdown'); ev(d, 'click'); res.push(await fim());
        // o navegador não devolveu o Voltar: fecha mesmo assim
        await dorme(200); await abre(); const h = T.stack[0], volta = history.back.bind(history); history.back = () => {}; T.requestClose(h, { force: true }); await dorme(80); res.push(!!topo()); res.push(await fim()); delete history.back; volta(); await dorme(250);
        // duas janelas, e o navegador fechou a de cima: o aviso que estava nela passa para a de baixo
        await abre(); await abre(); T.toast('Aviso de exemplo'); await dorme(60); const cima = topo(); res.push(cima.contains(document.querySelector('#toasts'))); cima.close(); await dorme(300); res.push(topo() !== cima && topo().contains(document.querySelector('#toasts'))); T.requestClose(T.stack[0], { force: true }); res.push(await fim()); limpaAviso(); await dorme(250);
        // o foco volta ao botão, mesmo desenhado de novo
        await vai('#/c/sala'); const b = document.querySelector('#view [data-act="room-photo-add"]') || document.querySelector('#view [data-act]'), act = b.dataset.act; b.focus(); await abre(); T.renderView(false); T.requestClose(T.stack[0], { force: true }); await fim(); await dorme(120); res.push((document.activeElement.dataset || {}).act === act); return res"""),
         [True, True, True, True, True, True, True, True, True],
         "as janelas: o toque fora, o Voltar que não vem, a que o navegador fechou e o foco")

    # -- a tela
    r.eq(await js("""const res = []; const v = T.viewVendas; T.viewVendas = () => { throw new Error('exemplo'); }; await vai('#/vendas'); res.push(tx('#view .empty h2'), tx('#view .empty .btn')); T.viewVendas = v; await vai('#/');
        // a tela entra pelo lado do dedo
        const an = []; const a0 = Element.prototype.animate; Element.prototype.animate = function (k, o) { if (this.id === 'view') an.push(k[0].transform); return a0.call(this, k, o); }; const toque = (de, ate) => { const el = document.querySelector('#view'), t = (x) => new Touch({ identifier: 1, target: el, clientX: x, clientY: 300 }); el.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, touches: [t(de)], changedTouches: [t(de)] })); el.dispatchEvent(new TouchEvent('touchend', { bubbles: true, touches: [], changedTouches: [t(ate)] })); };
        toque(300, 100); await dorme(120); toque(100, 300); await dorme(120); res.push(an, location.hash); Element.prototype.animate = a0;
        // os endereços do que está desligado
        const nome = (h) => { location.hash = h; return T.parseHash().name; }, s = { ...T.S.settings }; Object.assign(T.S.settings, { consumiveis: false, itens: false }); T.derive(); res.push(nome('#/amados'), nome('#/itens'), nome('#/comodos')); T.S.settings = s; T.derive(); await vai('#/');
        F('POST', '^api/dados/entendi$', { __erro: 'Sem rede.' }); await T.dadosEntendi(); res.push(ultimo()); Flimpa(); limpaAviso(); return res"""),
         ["Algo deu errado nesta tela", "Voltar ao início", ["translateX(40px)", "translateX(-40px)"], "#/", "menu", "bens", "bens", "Sem rede."],
         "a tela que deu errado, a que entra pelo lado do dedo e os endereços do que está desligado")

    # -- o Agora e as ordens: empates pelo nome, os prazos no singular e os cartões que voltam ao lugar
    r.eq(await js("""const res = []; T.S.settings.garantia_cartao = true; for (const k of ['Moto', 'Carro']) { IT(k).warranty = T.diaMais(9); IT(k).card = { id: 'c1', nome: 'Cartão Exemplo', meses: 12, ate: T.diaMais(370) }; } res.push(T.bilhetesFaltam().map((i) => i.name)); T.S.settings.garantia_cartao = false;
        T.LS.set('bens-agrupar', 'garantia'); await vai('#/bens'); res.push(txs('#view .bens .irow .nm')); T.LS.set('bens-agrupar', 'tipo'); for (const k of ['Moto', 'Carro']) { delete IT(k).card; delete IT(k).warranty; IT(k).arrived = T.diaMais(-6); }
        await vai('#/'); res.push(txs('#home-devolver .nm'), T.prazoTxt({ ate: T.diaMais(1), n: 1 }).split(' · ')[1]); for (const k of ['Moto', 'Carro']) delete IT(k).arrived; T.pintaAgora(); res.push(!!document.querySelector('#home-devolver'));
        // o cartão que chega depois entra no lugar dele, mesmo com os de baixo escondidos; e a tela toda muda quando os escondidos mudam
        IT('Moto').arrived = T.diaMais(-2); IT('Carro').warranty = T.diaMais(5); T.pintaAgora(); const ord = [...document.querySelectorAll('#view > section[id^="home-"]')].map((x) => x.id); res.push(ord.indexOf('home-devolver') < ord.indexOf('home-garantias') && ord.indexOf('home-devolver') >= 0); const oc = T.S.settings.agora_ocultos; T.S.settings.agora_ocultos = [...T.AGORA_IDS]; T.pintaAgora(); res.push(document.querySelectorAll('#view > section[id^="home-"]').length); T.S.settings.agora_ocultos = oc; T.renderView(false); delete IT('Moto').arrived; delete IT('Carro').warranty; return res"""),
         [["Carro Exemplo", "Moto Exemplo"], ["Moto Exemplo", "Carro Exemplo"], ["Carro Exemplo", "Moto Exemplo"], "falta 1 dia", False, True, 0],
         "o Agora e os Bens: os empates, o prazo de 1 dia e os cartões que entram no lugar")

    # -- as peças da tela
    r.eq(await js("""const res = []; const sala = T.D.roomById.get('sala'), c0 = sala.cor; sala.cor = 'verde'; res.push(T.roomPk('sala').cls, toMarkup(T.chipRoom(T.chipLote, 'x', sala)).includes('pk-acc')); sala.cor = 'cor-que-saiu'; res.push(T.roomPk('sala').cls, toMarkup(T.chipRoom(T.chipLote, 'x', sala)).includes('rooms')); sala.cor = c0;
        res.push(toMarkup(T.agruparHtml('x', [['a', 'A', 'tag']], 'a', 'x')), /· Bê/.test((T.LS.set('alto-fechados', ['x']), toMarkup(T.agruparHtml('x', [['a', 'Bê', 'tag'], ['b', 'Cê', 'tag']], 'nao-ha', 'x')))) || /Bê/.test(toMarkup(T.agruparHtml('x', [['a', 'Bê', 'tag'], ['b', 'Cê', 'tag']], 'nao-ha', 'x'))));
        res.push(/anel ruim longo/.test(toMarkup(T.anel(100, 200, 'ruim'))), /kpi bom/.test(toMarkup(T.kpiCard('tag', 'Nome', '1', '', 'bom')))); T.LS.set('cons-filtro', 'nao-ha'); res.push(T.consFiltro()); T.LS.set('cons-filtro', '');
        T.LS.set('conferir-fechados', ['sala:tv', 'cozinha:pia']); T.confNova('sala'); res.push(T.LS.get('conferir-fechados', [])); T.confSai();
        const ul = document.createElement('ul'); ul.style.cssText = 'width:600px;display:block'; ul.innerHTML = '<li class="anx-b" style="display:block;width:100px"><button class="btn" style="width:60px;overflow:hidden;white-space:nowrap">Um nome de botão bem comprido</button></li>'; document.querySelector('#view').append(ul); T.anxAperta(ul); res.push(ul.className); ul.style.width = '300px'; T.anxAperta(ul); res.push(ul.className); ul.remove(); T.anxAperta(ul); return res"""),
         [" pk-acc", True, "", True, "", True, True, True, "", ["cozinha:pia"], "anx-aperta", ""],
         "a cor do cômodo que saiu, o Agrupar por de uma opção, o anel e os botões do anexo")
    await ctx.close()
    await b.close()


main("e2e_cob_moldura2", body)
