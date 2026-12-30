"""Cobertura da tela: as Integrações das Configurações (Google Cloud Vision, SerpApi e
SI5 Global) e o cartão Limites das integrações dos Gráficos: a chave salva, testada e apagada, a chave guardada que não aparece,
o teste que falha, a cota perto do limite e a conta que veio pela metade. O servidor é trocado por dentro (o window.F):
nenhuma chave de verdade e nada sai para a internet."""
from e2e_lib import INV_FAKE, main

KEY = "chave-inventada"
HIDDEN_ONE = "••••••••••••••••"
# (o serviço no servidor, o começo dos ids, o nome na tela, o que falta)
SERV = [("vision", "vis", "Google Cloud Vision", "Cole a chave do Google Cloud Vision."),
        ("serpapi", "serp", "SerpApi", "Cole a chave do SerpApi."),
        ("si5", "si5", "SI5 Global", "Cole a chave da SI5 Global.")]


async def body(r, p):
    r.start(search=False)
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "dark", without_csp=True)
    await r.on_the_inside(pg, "#/", "#view")
    r.check(await pg.evaluate(INV_FAKE), "a API trocada por dentro")

    async def js(expr, arg=None):
        return await pg.evaluate(f"async (arg) => {{ const T = window.INV_T; {expr} }}", arg)

    # -- Configurações › Integrações: sem chave nenhuma
    await js("""
      window.vazio = { vision: { tem_chave: false }, serpapi: { tem_chave: false, fotos: true, mercado: true }, si5: { tem_chave: false } };
      window.st = (p) => { const e = document.querySelector('#' + p + '-st'); return [e.className.replace('api-st', '').trim(), e.textContent.trim()]; };
      window.act = async (a) => { document.querySelector('#view [data-api-act="' + a + '"]').click(); await dorme(60); };
      F('GET', '^api/integracoes$', vazio);
      return true""")
    await pg.evaluate("location.hash = '#/config/integracoes'")
    await pg.wait_for_selector("#si5-st")
    r.eq(await js("return ['vis', 'serp', 'si5'].map(st)"), [["", "Desligado."]] * 3, "sem chave: as três desligadas")
    r.eq(await js("return document.querySelectorAll('#view [data-api-act$=\"-del\"], #view .api-quota').length"), 0, "sem chave não há o Apagar nem a cota")

    for serv, ini, name, missing in SERV:
        # Salvar sem digitar: diz o que falta e não chama o servidor
        r.eq(await js("Flimpa(); await act(arg + '-save'); return [st(arg), __H.length]", ini), [["bad", missing], 0], f"{name}: Salvar sem a chave diz o que falta")
        # Salvar e testar: a chave vai sem os espaços; a cota que o teste trouxe aparece
        r.eq(await js("""const [serv, ini, chave] = arg; const res = []; let foi = null, testou = null;
            const cota = serv === 'serpapi' ? { mes: 250, usadas: 180, restam: 70 } : { limite: 200, usadas: 190, restam: 10 };
            F('PUT', '^api/integracoes$', (b) => { foi = b; return { ...vazio, [serv]: { tem_chave: true } }; });
            F('POST', '^api/integracoes/testar$', (b) => { testou = b; return { ok: true, msg: 'Funcionou.', cota }; });
            document.querySelector('#' + ini + '-key').value = ' ' + chave.replace('-', ' - ') + ' ';
            await act(ini + '-save');
            res.push(foi[serv].key, testou.servico, st(ini));
            const c = document.querySelector('#' + ini + '-st').parentElement.querySelector('.api-quota');
            res.push(c.className, c.querySelector('.api-quota-v').textContent, c.querySelector('.api-quota-r').textContent);
            return res""", [serv, ini, KEY]),
             [KEY, serv, ["ok", "Funcionou."], *(["api-quota notice", "180 de 250 buscas", "restam 70"] if serv == "serpapi"
              else ["api-quota error", f"190 de 200 {'fotos' if serv == 'vision' else 'consultas'}", "restam 10"])], f"{name}: salva, testa e mostra a cota")
        # a chave guardada não aparece: some ao focar, volta ao sair sem digitar; Salvar com ela só testa
        r.eq(await js("""const [ini, oculta] = arg; const k = document.querySelector('#' + ini + '-key'), res = [k.value === oculta];
            k.focus(); res.push(k.value); k.blur(); res.push(k.value === oculta);
            k.focus(); k.value = 'x'; k.blur(); res.push(k.value); k.focus(); res.push(k.value); k.value = oculta;
            __H.length = 0; F('POST', '^api/integracoes/testar$', {}); await act(ini + '-save'); res.push([...__H], st(ini));
            __H.length = 0; await act(ini + '-test'); res.push([...__H], st(ini));
            F('POST', '^api/integracoes/testar$', { __erro: 'Sem internet.' }); await act(ini + '-test'); res.push(st(ini)); await act(ini + '-save'); res.push(st(ini));
            const cota = serv => serv === 'serp' ? { mes: 250, usadas: 10 } : { limite: 100, usadas: 5 };
            F('POST', '^api/integracoes/testar$', { ok: true, msg: 'Certo.', cota: cota(ini) }); await act(ini + '-test');
            res.push(st(ini), document.querySelector('#' + ini + '-st').parentElement.querySelector('.api-quota-r').textContent);
            return res""", [ini, HIDDEN_ONE]),
             [True, "", True, "x", "x", ["POST api/integracoes/testar"], ["bad", "Sem resposta."], ["POST api/integracoes/testar"], ["bad", "Sem resposta."],
              ["bad", "Sem internet."], ["bad", "Sem internet."], ["ok", "Certo."], "restam 240" if ini == "serp" else "restam 95"],
             f"{name}: a chave guardada fica escondida, e o Testar diz o que veio")
        # Apagar: o servidor que recusa não apaga; depois apaga e a tela volta ao desligado
        r.eq(await js("""const [serv, ini] = arg; const res = [];
            F('PUT', '^api/integracoes$', { __erro: 'O disco está cheio.' }); await act(ini + '-del'); res.push(ultimo(), !!document.querySelector('[data-api-act="' + ini + '-del"]'));
            let foi = null; F('PUT', '^api/integracoes$', (b) => { foi = b; return vazio; }); await act(ini + '-del');
            res.push(foi[serv], ultimo(), !!document.querySelector('[data-api-act="' + ini + '-del"]'), st(ini)); return res""", [serv, ini]),
             ["O disco está cheio.", True, None, f"Chave d{'a' if serv == 'si5' else 'o'} {name} apagada.", False, ["", "Desligado."]], f"{name}: apagar a chave")

    # -- o SerpApi: onde ele é usado, uma chave de cada vez
    r.eq(await js("""const res = []; let foi;
        const com = (o) => ({ ...vazio, serpapi: { tem_chave: true, ...o } });
        T.renderExtApis(com({})); res.push(st('serp'));
        const vira = async (k, v, resp) => { F('PUT', '^api/integracoes$', (b) => { foi = b; return resp; }); const c = document.querySelector('[data-input="' + k + '"]'); c.checked = v; c.dispatchEvent(new Event('change', { bubbles: true })); await dorme(60); res.push(foi, st('serp')); };
        await vira('serp-fotos', false, com({ fotos: false })); res.push(T.S.apis.serpapi_fotos, T.S.apis.serpapi_mercado);
        await vira('serp-mercado', false, com({ fotos: false, mercado: false }));
        await vira('serp-fotos', true, com({ mercado: false }));
        F('PUT', '^api/integracoes$', { __erro: 'Não gravou.' }); const c = document.querySelector('[data-input="serp-mercado"]'); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true })); await dorme(60);
        res.push(ultimo()); return res"""),
         [["ok", "Ligado (Preço de mercado e Fotos)."], {"serpapi": {"fotos": False}}, ["ok", "Ligado (Preço de mercado)."], False, True,
          {"serpapi": {"mercado": False}}, ["", "Ligado (nenhuma opção ligada)."], {"serpapi": {"fotos": True}}, ["ok", "Ligado (Fotos)."], "Não gravou."],
         "o SerpApi em cada lugar: Preço de mercado e Fotos")

    # -- as integrações que não carregaram
    r.eq(await js("""F('GET', '^api/integracoes$', { __erro: 'Fora do ar.' }); await T.loadExtApis();
        const v = document.querySelector('[data-slot="vision-panel"]'); return [v.textContent.includes('Fora do ar.') || /não/i.test(v.textContent), /Carregando/.test(v.textContent)]"""),
         [True, False], "as integrações que não carregaram não ficam no Carregando…")

    # -- Gráficos › Limites das integrações
    rows = """const linhas = () => [...document.querySelectorAll('#g-cotas .vis-bar li')].map((l) => [l.className, l.querySelector('.vis-b-l span').textContent, l.querySelector('b').textContent, l.querySelector('small').textContent]);
        const lead = () => { const s = document.querySelector('#g-cotas .lead'); return s && s.textContent.trim(); };"""
    r.eq(await js(rows + """window.INTEG = vazio; F('GET', '^api/integracoes$', () => INTEG); window.mostra = (j) => { INTEG = j; T.renderExtApis(j); }; mostra(vazio); location.hash = '#/graficos'; await ate(() => T.base.name === 'charts'); await dorme(150); const res = [!!document.querySelector('#g-cotas')];
        // a primeira chave: o cartão aparece; as cotas padrão de cada serviço
        mostra({ vision: { tem_chave: true }, serpapi: { tem_chave: true }, si5: { tem_chave: true } }); res.push(lead(), linhas());
        return res"""),
         [False, "3 integrações configuradas.", [["", "Google Cloud Vision", "0/1.000", "restam 1.000 fotos no mês"],
          ["", "SerpApi (Google Shopping e Imagens)", "Ligado", "Toque em Testar em Configurações › Integrações para ver o limite."], ["", "SI5 Global (códigos de barras)", "Ligado", "Toque em Testar em Configurações › Integrações para ver o limite."]]],
         "Gráficos: as cotas aparecem com a primeira chave, no limite de cada serviço")
    r.eq(await js(rows + """const res = []; const sec = document.querySelector('#g-cotas'); sec.classList.add('folded');
        // a conta que veio pela metade (sem o que resta) sai da conta; a perto do limite vem primeiro; o cartão fechado continua fechado
        mostra({ vision: { tem_chave: true, cota: { usadas: 100, limite: 1000 } }, serpapi: { tem_chave: true, cota: { mes: 250, usadas: 225 } }, si5: { tem_chave: true, cota: { usadas: 3, limite: 30 } } });
        res.push(lead(), linhas(), document.querySelector('#g-cotas').classList.contains('folded'));
        mostra({ vision: { tem_chave: true, cota: { usadas: 0, limite: 1000, restam: 0 } }, serpapi: { tem_chave: false }, si5: { tem_chave: true, cota: { limite: 30, restam: 30 } } }); res.push(lead(), linhas().map((x) => [x[0], x[3]]));
        mostra({ vision: { tem_chave: true, cota: {} }, serpapi: { tem_chave: true, cota: { mes: 100, restam: 0 } } }); res.push(lead(), linhas().map((x) => x[3]));
        mostra({ si5: { tem_chave: true } }); res.push(lead());
        mostra(null); res.push(!!document.querySelector('#g-cotas'));
        // a resposta sem um dos serviços e a conta sem os números: o limite de cada um, nada quebrado
        mostra({}); mostra({ vision: { tem_chave: true, cota: { usadas: 1 } }, serpapi: { tem_chave: true, cota: { mes: 'x' } }, si5: { tem_chave: true, cota: {} } }); res.push(linhas().map((x) => x[2]));
        return res"""),
         ["1 perto do limite.", [["atrasado", "SerpApi (Google Shopping e Imagens)", "225/250", "restam 25 buscas no mês"], ["", "Google Cloud Vision", "100/1.000", "restam 900 fotos no mês"],
          ["", "SI5 Global (códigos de barras)", "3/30", "restam 27 consultas hoje"]], True,
          "1 perto do limite.", [["atrasado", "restam 0 fotos no mês"], ["", "restam 30 consultas hoje"]],
          "1 perto do limite.", ["restam 1.000 fotos no mês", "restam 0 buscas no mês"], "1 integração configurada.", False, ["1/1.000", "0/250", "Ligado"]],
         "Gráficos: perto do limite, a conta pela metade e a última chave apagada")
    await ctx.close()

    # -- a prévia da tela (sem Home Assistant): nada é salvo
    ctx, pg = await r.page(b, "pc", "dark", without_csp=True, init="""window.INV_PREVIEW = true; window.INV_BACKEND = async (m, p, b) => {
        const x = await fetch(p, { method: m, headers: b ? { 'Content-Type': 'application/json' } : {}, body: b ? JSON.stringify(b) : undefined }); return x.json(); };""")
    await r.on_the_inside(pg, "#/config/integracoes", "#si5-st")
    r.check(await pg.evaluate(INV_FAKE), "a prévia, com a API trocada por dentro")
    r.eq(await js("""const st = (x) => document.querySelector('#' + x + '-st').textContent; const res = [['vis', 'serp', 'si5'].map(st)];
        __H.length = 0; document.querySelector('#view [data-api-act="vis-save"]').click(); await dorme(60); res.push(ultimo());
        const c = document.createElement('input'); c.type = 'checkbox'; c.dataset.input = 'serp-fotos'; document.body.append(c); c.dispatchEvent(new Event('change', { bubbles: true })); await dorme(40); c.remove();
        res.push(__H.length); return res"""),
         [["No Home Assistant, cole aqui a chave do Google Cloud Vision.", "No Home Assistant, cole aqui a chave do SerpApi.", "No Home Assistant, cole aqui a chave da SI5 Global."],
          "Só no Home Assistant.", 0], "na prévia da tela a chave não é salva")
    await ctx.close()
    await b.close()


main("e2e_cov_integrated", body)
