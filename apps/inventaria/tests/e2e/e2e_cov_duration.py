"""Cobertura da tela: um consumível no dia a dia, com o servidor de verdade: a janela da
duração nos três modos (Total, Ainda dura e Data final), o − e o + da linha, o Comprei hoje e o Alterar dos preços de venda.
Os dias são contados de hoje, seja que dia for. Consumíveis inventados."""
from e2e_lib import INV_FAKE, main


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True})
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    ids = {n: r.api("POST", "api/items", {"room": cons, "name": f"{n} Exemplo", "dur": d})["item"]["id"]
           for n, d in (("Sabão", 30), ("Café", 14), ("Filtro", 730), ("Esponja", 0))}
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", without_csp=True)
    await r.on_the_inside(pg, "#/consumiveis", ".mscreen")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    await js("""window.IT = (n) => T.D.itemById.get(arg[n]);
      // o consumível comprado há N dias (contados de hoje)
      window.ha = async (n, dias, dur) => { const x = await T.API.post('api/items/bulk', { items: [{ id: arg[n], dur, durAt: T.dayPlus(-dias) }] }); T.setRev(x.rev); x.items.forEach(T.upsertItem); T.derive(); T.refreshAll(); };
      window.aviso = (t) => ate(() => ultimo().startsWith(t));
      window.modo = (m) => clica('[data-dur-modo="' + m + '"]', 40);
      window.tx = (s) => { const e = topo().querySelector(s); return e ? e.textContent.trim() : null; };
      window.iso = (dias, de) => { const a = T.localDay(de), d = new Date(a.getFullYear(), a.getMonth(), a.getDate() + dias); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
      window.fecha = async () => { await clica('[data-x]', 120); if (topo()) { await resp('descartar'); await dorme(150); } };
      return true""", ids)

    # -- a janela da duração: Total e Ainda dura
    r.eq(await js("""await ha('Sabão', 10, 30); const res = []; T.openDurationRow(IT('Sabão').id); await dorme(60);
        res.push(tx('[data-dur-lbl]'), topo().querySelector('[data-slot="hoje-sub"]').hidden, topo().querySelector('#ld-quantity').value, topo().querySelector('#ld-unit').value);
        await modo('falta'); res.push(tx('[data-dur-lbl]'), tx('.qty'), tx('[data-slot="hoje-sub"]'), topo().querySelector('#ld-quantity').value);
        await clica('[data-dur="7"]'); res.push(tx('.qty'), tx('[data-slot="hoje-sub"]'));
        await clica('[data-dur="-30"]'); res.push(tx('.qty')); await clica('[data-dur-set="90"]'); res.push(tx('.qty'), tx('[data-dur-set="90"][aria-pressed="true"]'));
        await modo('falta'); res.push(tx('[data-slot="hoje-sub"]'));
        await modo('total'); res.push(topo().querySelector('#ld-quantity').value, topo().querySelector('#ld-unit').value, topo().querySelector('[data-slot="hoje-sub"]').hidden);
        return res"""),
         ["Duração estimada", True, "1", "30", "Ainda dura quanto tempo?", "ainda 20 dias", "Já passaram 10 dias · nova duração estimada: 1 mês", "20", "ainda 27 dias",
          "Já passaram 10 dias · nova duração estimada: 37 dias", "ainda 1 dia", "ainda 3 meses", "3 meses", "Já passaram 10 dias · nova duração estimada: 100 dias", "100", "1", True],
         "a janela da duração: o Total e o Ainda dura, que soma os dias que já passaram")
    # Data final: o dia escolhido no calendário vira a duração; salva e o Desfazer volta ao de antes
    r.eq(await js("""const res = []; await modo('data'); const it = IT('Sabão');
        res.push(tx('[data-dur-lbl]'), topo().querySelector('[data-dur-cal-f]').hidden, topo().querySelector('[data-dur-nums]').hidden, tx('[data-slot="hoje-sub"]') === 'Acaba em ' + T.durUntil({ ...it, dur: 100 }) + ' · duração estimada: 100 dias');
        // um dia a mais pelo + e outro dia tocado no calendário
        await clica('[data-dur="1"]'); res.push(tx('[data-slot="hoje-sub"]').endsWith('101 dias'));
        const alvo = iso(102, it.durAt), b = topo().querySelector('[data-day="' + alvo + '"]');
        if (!b) await clica('[data-cal="1"]'); await clica('[data-day="' + alvo + '"]'); res.push(tx('[data-slot="hoje-sub"]').endsWith('102 dias'), topo().querySelector('[data-dur-cal]').hidden);
        await clica('[data-dur-ok]', 0); res.push(await aviso('Sabão Exemplo: 102 dias, até '), IT('Sabão').dur);
        await acao(0); await ate(() => IT('Sabão').dur === 30); res.push(IT('Sabão').dur, IT('Sabão').durAt === it.durAt); return res"""),
         ["Escolha o dia em que acaba", False, True, True, True, True, False, True, 102, 30, True], "a Data final: o dia tocado no calendário, o Salvar e o Desfazer")
    # Outra duração: escrita à mão; sem número, recusa; igual à de antes, só fecha
    r.eq(await js("""const res = []; T.openDurationRow(IT('Sabão').id); await dorme(60); const f = topo().querySelector('[data-dur-form]');
        const poe = (q, u) => { f.qtd.value = q; f.qtd.dispatchEvent(new Event('input', { bubbles: true })); if (u) { f.un.value = u; f.un.dispatchEvent(new Event('change', { bubbles: true })); } };
        poe('2', '7'); res.push(tx('.qty')); poe('', null); __H.length = 0; await clica('[data-dur-ok]'); res.push(!!topo(), f.qtd.getAttribute('aria-invalid'), __H.length);
        poe('1', '30'); f.requestSubmit(); await dorme(250); res.push(!!topo(), __H.length);
        // sair sem salvar pergunta; Salvar na pergunta grava
        T.openDurationRow(IT('Sabão').id); await dorme(60); await clica('[data-dur-set="7"]'); await clica('[data-x]', 200); res.push(topo().textContent.includes('Salvar'));
        await resp('salvar'); await aviso('Sabão Exemplo: 1 semana'); await ate(() => !topo()); res.push(IT('Sabão').dur); return res"""),
         ["2 semanas", True, "true", 0, False, 0, True, 7], "a Outra duração: recusada sem número, igual à de antes só fecha, e o Salvar da pergunta grava")
    # o servidor que não grava: a janela fica aberta e dá para tentar de novo; o Desfazer que falha avisa
    r.eq(await js("""const res = []; T.openDurationRow(IT('Sabão').id); await dorme(60); await clica('[data-dur-set="15"]');
        F('POST', 'items/bulk$', { __erro: 'O disco está cheio.' }); await clica('[data-dur-ok]', 80); res.push(ultimo(), !!topo(), topo().querySelector('[data-dur-ok]').disabled); Flimpa();
        await clica('[data-dur-ok]', 0); await clica('[data-dur-ok]', 0); await aviso('Sabão Exemplo: 15'); res.push(IT('Sabão').dur, __H.filter((h) => h.includes('bulk')).length);
        F('POST', 'items/bulk$', { __erro: 'Sem rede.' }); await acao(80); res.push(ultimo(), IT('Sabão').dur); Flimpa(); return res"""),
         ["O disco está cheio.", True, False, 15, 1, "Sem rede.", 15], "a duração que não gravou: a janela fica; o Desfazer que falha avisa")
    # um consumível apagado em outro aparelho com a janela aberta; o que não existe; semanas, anos e sem duração
    r.eq(await js("""const res = []; T.openDurationRow('nao-ha'); res.push(!!topo());
        for (const n of ['Café', 'Filtro', 'Esponja']) { T.openDurationRow(IT(n).id); await dorme(50); res.push([topo().querySelector('#ld-quantity').value, topo().querySelector('#ld-unit').selectedOptions[0].textContent]); await fecha(); }
        await ha('Café', 0, 14); T.openDurationRow(IT('Café').id); await dorme(50); await modo('falta'); res.push(tx('[data-slot="hoje-sub"]'));
        await clica('[data-dur="-30"]'); const x = IT('Café'); T.D.itemById.delete(x.id); __H.length = 0; await clica('[data-dur-ok]', 250); res.push(!!topo(), __H.length); T.derive(); return res"""),
         [False, ["2", "semanas"], ["2", "anos"], ["", "meses"], "Nova duração estimada: 2 semanas", False, 0], "a duração em semanas e em anos, a sem duração e o consumível que não existe mais")

    # -- o − e o + da linha: os toques somam e gravam uma vez só
    r.eq(await js("""const res = []; await ha('Café', 3, 14); __H.length = 0; const it = () => IT('Café');
        T.durStep(it(), 1); T.durStep(it(), 1); T.durStep(it(), 1); res.push(it().dur); res.push(await aviso('Café Exemplo: 17 dias, até '), __H.length, it().dur);
        await acao(0); await ate(() => it().dur === 14); res.push(it().dur);
        // foi e voltou: não grava
        __H.length = 0; T.durStep(it(), 1); T.durStep(it(), -1); await dorme(1000); res.push(__H.filter((h) => h.includes('bulk')).length, it().dur);
        // no limite, nada muda
        await ha('Filtro', 0, 3650); T.durStep(IT('Filtro'), 1); res.push(IT('Filtro').dur, T.durTaps.size);
        // não gravou: a linha volta ao que está gravado, mesmo se a lista também não vier
        F('POST', 'items/bulk$', { __erro: 'Sem rede.' }); T.durStep(it(), 1); await ate(() => ultimo() === 'Sem rede.'); await ate(() => it().dur === 14); res.push(it().dur);
        F('GET', '^api/data', { __erro: 'Fora do ar.' }); __H.length = 0; T.durStep(it(), 1); await ate(() => __H.some((h) => h.startsWith('GET api/data'))); await dorme(60); res.push(ultimo()); Flimpa(); await T.loadData(); T.refreshAll(); return res"""),
         [17, True, 1, 17, 14, 0, 14, 3650, 0, 14, "Sem rede."], "o − e o + da linha: grava uma vez, desfaz e volta quando não grava")

    # -- Comprei hoje: conta de hoje, leva os toques de antes, e dois toques valem um
    r.eq(await js("""const res = []; const it = () => IT('Café'), de = it().durAt; await T.API.post('api/items/bulk', { items: [{ id: it().id, validade: T.dayPlus(-1), lote: 'LOTE-A' }] }); await T.loadData(); T.derive();
        T.durStep(it(), 1); __H.length = 0; await Promise.all([T.boughtToday(it()), T.boughtToday(it())]);
        res.push(__H.map((h) => h.split(' ')[0]), it().dur, it().durAt.slice(0, 10) === T.dayPlus(0), it().validade || '', ultimo().startsWith('Compra registrada: Café Exemplo, até '));
        await acao(0); await ate(() => it().durAt === de); res.push(it().dur, it().durAt === de, it().validade === T.dayPlus(-1), it().lote);
        F('PUT', 'items/', { __erro: 'Sem rede.' }); await T.boughtToday(it()); res.push(ultimo(), T.I_BOUGHT.size); Flimpa();
        await T.boughtToday(IT('Esponja')); res.push(ultimo());  F('POST', 'items/bulk$', { __erro: 'Não voltou.' }); await acao(80); res.push(ultimo()); Flimpa(); return res"""),
         [["POST", "PUT"], 15, True, "", True, 15, True, True, "LOTE-A", "Sem rede.", 0, "Compra registrada: Esponja Exemplo", "Não voltou."],
         "o Comprei hoje: conta de hoje, e o Desfazer volta a duração e a embalagem")
    await ctx.close()
    await b.close()


main("e2e_cov_duration", body)
