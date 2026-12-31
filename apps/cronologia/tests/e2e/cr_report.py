# CronologIA: o Relatório com o servidor de verdade, no celular e no computador, no claro e no escuro.
import os as _os
from database_lib import if_any
CRONOLOGIA = _os.environ.get("E2E_CRONOLOGIA", "")
import asyncio, datetime, os, subprocess, time, shutil
from playwright.async_api import async_playwright
from pick_lib import pick_date
SP = _os.environ["E2E_TMP"]; REPO = CRONOLOGIA
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/crrel-data"; shutil.rmtree(data, ignore_errors=True); os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share"); os.makedirs(f"{SP}/shots", exist_ok=True)
procs = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media"), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)]
time.sleep(0.6)
env = dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_HISTORICO_MS="300", CRONOLOGIA_DEV="1", CRONOLOGIA_DEV_INTEGRATIONS="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share")
with open(f"{data}/app.log", "w") as exit_:
    procs.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=env, stdout=exit_, stderr=subprocess.STDOUT)); time.sleep(1.3)
# O histórico dos gráficos fecha os 90 dias de antes logo depois de começar (o env: só nos testes)
for _ in range(60):
    if if_any(data, "historico").get("fechado"): break
    time.sleep(0.25)

# Os gráficos que dizem se vai bem ou mal, cada um com a frase, iguais nos Gráficos (cg-) e no Relatório (cr-); sem Por calendário, Por dia da semana
# e Por período
GRAPH = """(pre) => { const r = document.querySelector('cronologia-app').shadowRoot;
  const ids = [...r.querySelectorAll('.panel[id^="' + pre + '-"]')].map((p) => p.id);
  const frases = Object.fromEntries(['quem', 'doses', 'mensal'].map((k) => [k, ((r.querySelector('#' + pre + '-' + k + ' .g-phrase') || {}).className || '') + ' ' + ((r.querySelector('#' + pre + '-' + k + ' .g-phrase') || {}).textContent || '').trim()]));
  const cal = r.querySelector('#' + pre + '-doses .g-dosecal'), painel = r.querySelector('#' + pre + '-doses');
  const sobra = cal && painel ? Math.round(cal.getBoundingClientRect().right - painel.getBoundingClientRect().right) : 0;
  return {ids, frases, quadrados: cal ? cal.querySelectorAll('i:not(.outside)').length : 0, sobra,
          contas: /Por calendário|Por dia da semana|Por período|Por tipo|Por cômodo/.test(r.querySelector('.page').textContent)}; }"""

# Rotinas atrasadas por cômodo, no lugar do Por tipo e do Por cômodo (só contavam): a frase ruim que diz por onde começar e as barras (sem o Ver no
# Agora)
LATE_ONES = """(pre) => { const r = document.querySelector('cronologia-app').shadowRoot, c = r.querySelector('#' + pre + '-atrasadas');
  if (!c) return null;
  const f = c.querySelector('.g-phrase'), b = c.querySelector('.g-acao'), row = c.querySelector('.g-row');
  return {frase: f ? f.className + ' ' + f.textContent.trim() : '', linhas: [...c.querySelectorAll('.g-row .g-name b')].map((e) => e.textContent),
          botao: b ? b.textContent.trim() : '', alt: b ? Math.round(b.getBoundingClientRect().height) : 0,
          larg: b && row ? Math.round(Math.abs(b.getBoundingClientRect().width - row.getBoundingClientRect().width)) : -1}; }"""

# A régua da skill padroes-tela (a mesma do cr_models): o elemento contra a referência do mesmo papel; [] quando iguais
RULER = """((novo, ref) => {
  const acha = (s, r = document) => { const e = r.querySelector(s); if (e) return e;
    for (const h of r.querySelectorAll('*')) if (h.shadowRoot) { const x = acha(s, h.shadowRoot); if (x) return x; }
    return null; };
  const P = ['font-size', 'font-weight', 'line-height', 'font-family', 'text-transform', 'letter-spacing', 'padding-top',
    'padding-bottom', 'border-top-width', 'border-top-left-radius', 'column-gap', 'flex-direction'];
  const med = (e) => { const c = getComputedStyle(e), o = {}; for (const p of P) o[p] = c.getPropertyValue(p);
    o.altura = Math.round(e.getBoundingClientRect().height); const i = e.querySelector('svg');
    o.icone = i ? Math.round(i.getBoundingClientRect().width) : 0; return o; };
  const a = acha(novo), b = acha(ref);
  if (!a || !b) return ['não achei ' + (a ? ref : novo)];
  const A = med(a), B = med(b);
  return Object.keys(A).filter(k => A[k] !== B[k]).map(k => `${k}: ${A[k]} ≠ ${B[k]} (referência)`);
})"""
# O De quem é (os botões, o texto, se está marcado, a cor) e a cor do calendário de cada um
WHO = """(onde) => { const el = document.querySelector('cronologia-app'), r = el.shadowRoot, f = r.querySelector(onde + ' .who-field');
  if (!f) return null;
  const fl = f.querySelector('.flabel'), row = f.querySelector('.chip-row');
  const caixa = f.closest('.panel, .rep-tools'), c = caixa.getBoundingClientRect(), kids = [...f.parentElement.children].map((e) => e.getBoundingClientRect());
  const per = f.parentElement.querySelector('.select, .grouping-seg, .per-field'), pdf = f.parentElement.querySelector('.rep-pdf'), fb = f.getBoundingClientRect();
  return {respiro: [Math.round(Math.min(...kids.map((k) => k.top)) - c.top), Math.round(c.bottom - Math.max(...kids.map((k) => k.bottom)))],
    vaos: [per ? Math.round(fb.top - per.getBoundingClientRect().bottom) : 0, pdf && pdf.getBoundingClientRect().top > fb.bottom ? Math.round(pdf.getBoundingClientRect().top - fb.bottom) : 18], titulo: fl.textContent.trim(), icone: !!fl.querySelector('svg'), vao: Math.round(row.getBoundingClientRect().top - fl.getBoundingClientRect().bottom),
    caixa: !!r.querySelector(onde + ' select[aria-label="Calendário"]'),
    botoes: [...row.querySelectorAll('button')].map((b) => [b.textContent.trim(), b.classList.contains('on'), getComputedStyle(b).getPropertyValue('--c').trim().toUpperCase()]),
    corDavi: (el._cal('calendar.pessoal') || {color: {}}).color.fill.toUpperCase()}; }"""

DATE_RANGES = ["Esta semana", "Últimos 7 dias", "Este mês", "Mês passado", "Últimos 30 dias", "Últimos 3 meses", "Último ano", "Outro"]

MEASURE_IT = """() => { const r = document.querySelector('cronologia-app').shadowRoot, q = (s) => r.querySelector(s);
  const box = (e) => { const b = e.getBoundingClientRect(); return {x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height)}; };
  const tools = [...r.querySelectorAll('.rep-tools > :not(.who-field)')].map(box);
  const cards = [...r.querySelectorAll('.rep-grid > .panel')].map(box);
  return {cab: !!q('.rep-header'), titulo: (q('.rep-heading') || {}).textContent, app: (q('.rep-app') || {}).textContent,
          faixa: q('.rep-header') ? getComputedStyle(q('.rep-header')).borderLeftWidth : null,
          alturas: [...r.querySelectorAll('.rep-tools .per-field .pick, .rep-tools .rep-pdf')].map((e) => Math.round(e.getBoundingClientRect().height)),
          periodo: !!q('.rep-tools select'), pers: [...r.querySelectorAll('.rep-tools .per-field .pick')].map((e) => [e.textContent.trim(), e.classList.contains('on')]),
          resumo: !!q('#cr-resumo .g-kpis'), sw: r.querySelectorAll('.rep-tools .rep-sw').length, tools, cards, cartao: box(q('.rep-tools')),
          colunas: new Set(cards.map((c) => c.x)).size, mosaico: !!q('.rep-grid.mosaic'),
          dobrar: r.querySelectorAll('.fold-all-button').length, opcoes: !!q('#cr-opcoes'), marca: !!q('.rep-brand'),
          largura: document.documentElement.scrollWidth - innerWidth,
          comp: [...r.querySelectorAll('#cr-eventos .rep-right')].map((e) => e.textContent.trim())}; }"""


# os Filtros dos Gráficos começam fechados na primeira vez no celular: aqui, abertos
OPEN_ITEMS = "try{for(const k of ['cronologia-rotinas-agrupar-fechado','cronologia-graficos-filtros-fechado'])if(localStorage.getItem(k)===null)localStorage.setItem(k,'false')}catch(e){}"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--lang=pt-BR"])
        for w, h, theme_name in ((390, 900, "light"), (1280, 900, "dark")):
            pg = await b.new_page(viewport={"width": w, "height": h}, locale="pt-BR", color_scheme=theme_name)
            pg.set_default_timeout(8000)
            errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.add_init_script(OPEN_ITEMS)
            await pg.goto("http://127.0.0.1:8099/"); await pg.wait_for_timeout(2200)
            a = pg.locator("cronologia-app")
            if w == 390:
                # Uma manutenção vencida com cômodo (as do HA simulado não têm cômodo), para as Rotinas atrasadas por cômodo
                await a.evaluate("""(el) => { const d = (n) => { const x = new Date(); x.setDate(x.getDate() + n); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`; };
                  return el.api.createEvent('calendar.casa', { summary: "Lavar a caixa d'água", start: d(-3), end: d(-2), description: '#manutenção\\nA cada: 6 meses\\nCômodo: Lavanderia' }); }""")
                await pg.wait_for_function("() => (document.querySelector('cronologia-app')._ix().maint || []).some((m) => m.summary === \"Lavar a caixa d'água\")", timeout=15000)
                # O Davi vinculado ao Pessoal (Mais › Avisos › Pessoas e pets › Calendário)
                await a.evaluate("(el) => { const m = el._app('people', null) || {}; return el._saveAppPrefs({ people: { ...m, Davi: { ...(m.Davi || {}), cal: 'calendar.pessoal' } } }); }")
                await pg.wait_for_function("() => document.querySelector('cronologia-app')._calLabel('calendar.pessoal') === 'Davi'", timeout=8000)
            await a.evaluate("(el) => el._go('/relatorio')")
            await pg.wait_for_function("() => !!document.querySelector('cronologia-app').shadowRoot.querySelector('.rep-header')", timeout=15000)
            await pg.wait_for_timeout(600)
            m = await pg.evaluate(MEASURE_IT)
            check(m["cab"] and m["titulo"] == "Relatório" and (m["app"] or "").startswith("CronologIA · agenda da família") and m["faixa"] == "6px",
                  f"{w} px: o cabeçalho dos apps ({m['titulo']}, {m['app']}, {m['faixa']})")
            check(m["resumo"], f"{w} px: os números no cartão Resumo")
            # do último número à borda de baixo, o respiro dos lados (18 px)
            gap = await pg.evaluate("""() => { const r = document.querySelector('cronologia-app').shadowRoot, c = r.querySelector('#cr-resumo'),
              k = c.querySelector('.g-kpis'), cb = c.getBoundingClientRect(), kb = k.getBoundingClientRect();
              return {baixo: Math.round(cb.bottom - kb.bottom), lado: Math.round(kb.left - cb.left)}; }""")
            check(abs(gap["baixo"] - gap["lado"]) <= 2, f"{w} px: o Resumo com o mesmo respiro embaixo e dos lados ({gap})")
            # Nenhum cartão fecha, sem a seta
            nf = await a.evaluate("""(el) => {
              const r = el.shadowRoot.querySelector('.report-screen');
              const h = r.querySelector('#cr-resumo > .more-head, #cr-resumo > .sec-head, #cr-resumo > :first-child');
              h.click();
              return { dobra: r.querySelectorAll('.panel.fold, .fold-head, [aria-expanded]:not(.filters-l)').length,
                       seta: h ? getComputedStyle(h, '::after').content : '', paineis: r.querySelectorAll('.panel').length };
            }""")
            await pg.wait_for_timeout(400)
            did_close = await a.evaluate("(el) => el.shadowRoot.querySelector('#cr-resumo').classList.contains('folded')")
            check(nf["paineis"] >= 2 and nf["dobra"] == 0 and nf["seta"] in ("none", "normal", "") and not did_close,
                  f"{w} px: os cartões do Relatório não fecham, sem a seta ({nf}, fechou={did_close})")
            # Sem as chaves Compromissos, Rotinas, Remédios e Pontos
            check(m["sw"] == 0 and not m["opcoes"] and m["dobrar"] == 0, f"{w} px: sem as chaves, sem o cartão de opções e sem o Abrir tudo ({m['sw']}, {m['opcoes']}, {m['dobrar']})")
            alt = set(m["alturas"])
            check(max(alt) - min(alt) <= 2, f"{w} px: os botões do Período e o Baixar PDF da mesma altura ({alt})")
            # O Período em botões, sem a caixa de seleção; Este mês marcado
            check(not m["periodo"] and [p[0] for p in m["pers"]] == DATE_RANGES
                  and [p[0] for p in m["pers"] if p[1]] == ["Este mês"], f"{w} px: o Período em botões, um marcado ({m['periodo']}, {m['pers']})")
            if w >= 1000:
                # O Período em botões numa linha só, na largura toda do cartão; o Baixar PDF no fim, à direita
                pl = await pg.evaluate("""() => { const r = document.querySelector('cronologia-app').shadowRoot, c = r.querySelector('.rep-tools > .panel').getBoundingClientRect();
                  const ks = [...r.querySelectorAll('.rep-tools .per-field .pick')].map((k) => k.getBoundingClientRect()), p = r.querySelector('.rep-pdf').getBoundingClientRect();
                  return {linhas: new Set(ks.map((k) => Math.round(k.top))).size, dir: Math.round(c.right - ks[ks.length - 1].right), pdf: Math.round(c.right - p.right), esq: Math.round(ks[0].left - c.left)}; }""")
                check(pl["linhas"] == 1 and pl["dir"] == pl["esq"] and pl["pdf"] == 0, f"{w} px: o Período numa linha, na largura do cartão; o Baixar PDF embaixo dele, à direita ({pl})")
                check(m["colunas"] == 2 and m["mosaico"], f"{w} px: os cartões em duas colunas, em mosaico ({m['colunas']}, {m['mosaico']})")
            else:
                check(m["colunas"] <= 1, f"{w} px: uma coluna no celular ({m['colunas']})")
            # A conta é até agora; o que ainda não aconteceu no período diz só «por vir» (antes, contava como não realizado)
            # (no dia 1º, o mês ainda pode não ter nenhum acontecido)
            check((datetime.date.today().day == 1 or any(" de " in c and c.endswith("%)") for c in m["comp"])) and m["comp"] and all((" de " in c and c.endswith("%)")) or c.endswith("por vir") for c in m["comp"]),
                  f"{w} px: os compromissos com «N de M realizados (pct%)», e por vir o que não chegou ({m['comp']})")
            check(m["marca"], f"{w} px: a marca CorrerIA Code no fim")
            check(m["largura"] <= 0, f"{w} px: nada passa da largura ({m['largura']})")
            # o PDF leva tudo: só o período, o calendário e a cor
            href = await a.evaluate("(el) => el.shadowRoot.querySelector('.rep-pdf').getAttribute('href')")
            check("periodo=" in href and not any(f"{k}=" in href for k in ("eventos", "rotinas", "remedios", "pontos")), f"{w} px: o Baixar PDF sem as chaves ({href})")
            await pg.screenshot(path=f"{SP}/shots/crrel-{w}-{theme_name}.png")
            # O relatório é da casa toda, na tela e no PDF
            check(await a.locator(".rep-tools .who-field").count() == 0 and "cal=" not in href and "who=" not in href, f"{w} px › Relatório: sem o De quem é ({href})")
            # O Período no Filtros, que fecha pelo título, com o escolhido ao lado; o Baixar PDF fora, sempre à vista
            rt = await pg.evaluate("""() => { const r = document.querySelector('cronologia-app').shadowRoot, c = r.querySelector('.rep-tools > .panel').getBoundingClientRect(),
              pdf = r.querySelector('.rep-tools > .rep-pdf').getBoundingClientRect();
              return {vao: Math.round(pdf.top - c.bottom), larg: Math.round(pdf.width), cartao: Math.round(c.width)}; }""")
            check(rt["vao"] == 18 and rt["larg"] == (280 if w >= 1000 else rt["cartao"]), f"{w} px › Relatório: o Baixar PDF a 18 px do cartão do Filtros ({rt})")
            fl = a.locator(".rep-tools .filters-l")
            await fl.click(); await pg.wait_for_timeout(300)
            check(await fl.get_attribute("aria-expanded") == "false" and " ".join((await fl.inner_text()).split()) == "Filtros · Este mês" and await a.locator(".rep-tools .per-field").count() == 0
                  and await a.locator(".rep-tools > .rep-pdf").is_visible(), f"{w} px › Relatório: o Filtros fechado, com o Baixar PDF à vista ({await fl.inner_text()!r})")
            await pg.screenshot(path=f"{SP}/shots/crrel-{w}-{theme_name}-fechado.png")
            await fl.click(); await pg.wait_for_timeout(300)
            # O Outro abre o De e o Até, com os últimos 30 dias; o alto do relatório e o PDF seguem as datas
            await a.locator(".rep-tools .per-field button", has_text="Outro").click(); await pg.wait_for_timeout(500)
            check(await a.locator(".rep-tools .per-dates date-pick").count() == 2, f"{w} px › Relatório: o Outro abre o De e o Até")
            today = datetime.date.today(); d1, d2 = today - datetime.timedelta(days=20), today - datetime.timedelta(days=6)
            await pick_date(a.locator(".rep-tools #per-from"), d1.isoformat()); await pick_date(a.locator(".rep-tools #per-until"), d2.isoformat())
            # o Baixar PDF fica apagado enquanto o relatório das datas novas não chega
            await pg.wait_for_function("(d) => { const p = document.querySelector('cronologia-app').shadowRoot.querySelector('a.rep-pdf'); return !!p && p.href.includes(d); }", arg=f"fim={d2}", timeout=8000)
            await pg.wait_for_timeout(300)
            href = await a.evaluate("(el) => el.shadowRoot.querySelector('.rep-pdf').getAttribute('href')")
            hdr = " ".join((await a.locator(".rep-header").inner_text()).split())
            check(f"inicio={d1}" in href and f"fim={d2}" in href and d1.strftime("%d/%m/%Y") in hdr and d2.strftime("%d/%m/%Y") in hdr, f"{w} px › Relatório: o De e o Até escolhidos, na tela e no PDF ({hdr}, {href})")
            check(await a.locator(".rep-tools .per-field > .chip-row .pick.on").inner_text() == "Outro", f"{w} px › Relatório: o Outro marcado")
            await pg.screenshot(path=f"{SP}/shots/crrel-{w}-{theme_name}-outro.png")
            # os gráficos no Relatório, nos últimos 30 dias (o Este mês, no dia 1, ainda não tem dia fechado): 29 dias fechados
            await a.locator(".rep-tools .per-field button", has_text="Últimos 30 dias").click()
            await pg.wait_for_function("() => document.querySelector('cronologia-app').shadowRoot.querySelectorAll('#cr-doses .g-dosecal i:not(.outside)').length === 29", timeout=15000)
            gr = await pg.evaluate(GRAPH, "cr")
            check(gr["ids"][:5] == ["cr-resumo", "cr-quem", "cr-doses", "cr-mensal", "cr-atrasadas"] and not gr["contas"], f"{w} px › Relatório: quem faz o quê, as doses, o mês e as atrasadas por cômodo, sem os que só contavam ({gr['ids']})")
            ra = await pg.evaluate(LATE_ONES, "cr")
            check(ra and ra["frase"].startswith("g-phrase ruim Lavanderia: 1 de ") and ra["linhas"][0] == "Lavanderia" and not ra["botao"], f"{w} px › Relatório: as Rotinas atrasadas por cômodo, sem o botão ({ra})")
            check(all(v.startswith("g-phrase ") and len(v) > 20 for v in gr["frases"].values()), f"{w} px › Relatório: cada gráfico com a frase ({gr['frases']})")
            check(gr["quadrados"] == 29 and gr["sobra"] <= 0, f"{w} px › Relatório: o calendário das doses, um quadrado por dia fechado, cabe no cartão ({gr['quadrados']}, {gr['sobra']})")
            await pg.locator("cronologia-app").locator("#cr-doses").screenshot(path=f"{SP}/shots/crrel-{w}-{theme_name}-doses.png")
            # os Gráficos
            await a.evaluate("(el) => el._go('/graficos')")
            await pg.wait_for_function("() => !!document.querySelector('cronologia-app').shadowRoot.querySelector('#cg-resumo .g-kpis')", timeout=15000)
            await pg.wait_for_timeout(600)
            # o Filtros no padrão do alto das listas: a linha de 40 px, o fim do que abre a 12 px da borda (8 + 4), o título do campo a 7 px da caixa
            f = await pg.evaluate("""() => { const r = document.querySelector('cronologia-app').shadowRoot, c = r.querySelector('#cg-filtros'),
              cb = c.getBoundingClientRect(), l = c.querySelector('.grouping-l'), last = c.querySelector('.grouping').lastElementChild.getBoundingClientRect(),
              fl = c.querySelector('.field .flabel'), sel = c.querySelector('.field .chip-row');
              return {alto: c.classList.contains('upper-list'), linha: Math.round(l.getBoundingClientRect().height), baixo: Math.round(cb.bottom - last.bottom),
                titulo: fl && sel ? Math.round(sel.getBoundingClientRect().top - fl.getBoundingClientRect().bottom) : 7}; }""")
            check(f["alto"] and f["linha"] == 40 and abs(f["baixo"] - 12) <= 2 and abs(f["titulo"] - 7) <= 1, f"{w} px › Gráficos: o Filtros no cartão do alto das listas ({f})")
            # O De quem é dos Gráficos, igual ao do Relatório; a régua contra o De quem da janela de compromisso (o mesmo papel: .chip-row >
            # .pick.list; o Período é o Agrupar por, outro papel)
            qg = await pg.evaluate(WHO, "#cg-filtros")
            names = [b[0] for b in (qg or {}).get("botoes", [])]
            # O mesmo Período, com os mesmos nomes e o mesmo desenho
            pers = [" ".join(t.split()) for t in await a.locator("#cg-filtros .per-field .pick").all_inner_texts()]
            check(pers == DATE_RANGES and await a.locator("#cg-filtros .per-field .pick.on").inner_text() == "Últimos 30 dias", f"{w} px › Gráficos: o mesmo Período do Relatório ({pers})")
            check(qg and qg["titulo"] == "De quem é" and not qg["caixa"] and names[:2] == ["Todos", "Davi"] and "Pessoal" not in names and qg["botoes"][1][2] == qg["corDavi"],
                  f"{w} px › Gráficos: o De quem é em botões, com o Davi na cor do calendário dele ({names}, {qg and qg['botoes'][1:2]})")
            await a.evaluate("(el) => el._openForm()"); await pg.wait_for_timeout(600)
            rg = await pg.evaluate(RULER + "(%r, %r)" % ("#cg-filtros .who-field .pick.list:not(.on)", ".sheet .whose-field .pick.list:not(.on)"))
            check(rg == [], f"{w} px › Gráficos: o botão do De quem é com a medida do De quem da janela de compromisso ({rg})")
            await pg.keyboard.press("Escape"); await pg.wait_for_timeout(500)
            await a.locator("#cg-filtros .who-field button", has_text="Davi").click()
            await pg.wait_for_function("() => document.querySelector('cronologia-app')._grafCal === 'calendar.pessoal'", timeout=8000)
            await pg.wait_for_timeout(600)
            await a.evaluate("(el) => el.shadowRoot.querySelector('#cg-filters-l').click()")
            await pg.wait_for_timeout(300)
            davi = await a.evaluate("(el) => (el.shadowRoot.querySelector('#cg-filtros .grouping-val') || {}).textContent || ''")
            check(davi.endswith("Davi"), f"{w} px › Gráficos: fechado, o Filtros diz o nome do Davi ({davi})")
            await a.evaluate("(el) => el.shadowRoot.querySelector('#cg-filters-l').click()")
            await pg.wait_for_timeout(300)
            await a.locator("#cg-filtros .who-field button", has_text="Todos").click()
            await pg.wait_for_function("() => document.querySelector('cronologia-app')._grafCal === ''", timeout=8000)
            await pg.wait_for_timeout(600)
            await a.evaluate("(el) => el.shadowRoot.querySelector('#cg-filters-l').click()")
            await pg.wait_for_timeout(300)
            close_day = await pg.evaluate("""() => { const c = document.querySelector('cronologia-app').shadowRoot.querySelector('#cg-filtros');
              return {val: (c.querySelector('.grouping-val') || {}).textContent || '', seg: !!c.querySelector('.per-field'), alt: Math.round(c.getBoundingClientRect().height)}; }""")
            check(close_day["val"].startswith("· Últimos 30 dias") and not close_day["seg"] and close_day["alt"] <= 50, f"{w} px › Gráficos: o Filtros fechado diz o escolhido ({close_day})")
            await pg.screenshot(path=f"{SP}/shots/crgraf-{w}-{theme_name}-fechado.png")
            await a.evaluate("(el) => el.shadowRoot.querySelector('#cg-filters-l').click()")
            await pg.wait_for_timeout(200)
            await pg.screenshot(path=f"{SP}/shots/crgraf-{w}-{theme_name}.png")
            gg = await pg.evaluate(GRAPH, "cg")
            check(gg["ids"][:5] == ["cg-filtros", "cg-resumo", "cg-quem", "cg-doses", "cg-mensal"] and not gg["contas"], f"{w} px › Gráficos: os mesmos do Relatório, logo depois do Resumo ({gg['ids']})")
            check("esquecida" in gg["frases"]["doses"] and "ruim" in gg["frases"]["doses"], f"{w} px › Gráficos: as doses sem marcação são notícia ruim ({gg['frases']['doses'][:90]})")
            # Nada para clicar dentro de um gráfico
            loose = await pg.evaluate("() => { const r = document.querySelector('cronologia-app').shadowRoot; return [...r.querySelectorAll('.panel[id^=cg-]:not(#cg-filtros)')].flatMap((p) => [...p.querySelectorAll('a, button, [role=button]')].filter((e) => !e.closest('.fold-head')).map((e) => p.id + ': ' + e.outerHTML.slice(0, 80))); }")
            check(loose == [], f"{w} px › Gráficos: nada para clicar dentro deles ({loose})")
            for k in ("quem", "doses", "mensal", "atrasadas"):
                await pg.locator("cronologia-app").locator(f"#cg-{k}").screenshot(path=f"{SP}/shots/crgraf-{w}-{theme_name}-{k}.png")
            ga = await pg.evaluate(LATE_ONES, "cg")
            check(ga and ga["frase"].startswith("g-phrase ruim Lavanderia: 1 de ") and ga["frase"].endswith("Comece por lá, no Agora.") and ga["linhas"][0] == "Lavanderia" and ga["linhas"][-1] == "Sem cômodo",
                  f"{w} px › Gráficos: as Rotinas atrasadas por cômodo dizem por onde começar ({ga})")
            check(ga["botao"] == "" and "Ver no Agora" not in await a.locator("#cg-atrasadas").inner_text(), f"{w} px › Gráficos: 1.199.4, sem o Ver no Agora ({ga})")
            if w == 390:
                # ----: o botão Ordem dos cartões no
                # fim dos Gráficos abre a janela da Agora, cada cartão com a alça e a chave Mostrar; arrastar as Rotinas
                # atrasadas por cômodo para o alto e desligar o Quem faz o quê; recarregada a página, os Gráficos seguem
                await a.evaluate("(el) => el._go('/config/opcoes')"); await pg.wait_for_timeout(900)
                check(await a.locator("#graficos-ordem").count() == 0 and "Ordem dos cartões" not in await a.locator(".page").first.inner_text(), "390 px › Configurações › Opções: sem o cartão Gráficos")
                await a.evaluate("(el) => el._go('/')"); await pg.wait_for_timeout(1200)
                now = await a.evaluate("(el) => { const b = el.shadowRoot.querySelector('.page button.now-order'); if (!b) return ''; const s = getComputedStyle(b); return [s.minHeight, s.fontWeight, s.fontSize, s.color, b.className].join('|'); }")
                await a.evaluate("(el) => el._go('/graficos')")
                await pg.wait_for_function("() => !!document.querySelector('cronologia-app').shadowRoot.querySelector('#cg-resumo .g-kpis')", timeout=15000)
                await pg.wait_for_timeout(600)
                end = await a.evaluate("(el) => { const p = el.shadowRoot.querySelector('.page'); const b = p.querySelector('button.now-order'); if (!b) return ['', '']; const s = getComputedStyle(b); return [p.lastElementChild.className, [s.minHeight, s.fontWeight, s.fontSize, s.color, b.className].join('|')]; }")
                check("now-order" in end[0] and end[1] == now and now, f"390 px › Gráficos: o Ordem dos cartões no fim da aba, igual ao da Agora ({end}, {now})")
                await a.locator(".page button.now-order").scroll_into_view_if_needed(); await pg.screenshot(path=f"{SP}/shots/crgraf-ordem-botao-390.png")
                await a.locator(".page button.now-order").click(); await pg.wait_for_timeout(700)
                box = a.locator(".sheet")
                check((await box.locator("h3").first.inner_text()).strip() == "Ordem dos cartões" and "A ordem dos Gráficos e quais cartões aparecem, para todos da casa." in await box.inner_text(), "390 px › a janela da Agora: Ordem dos cartões e a frase")
                names = [" ".join(t.split()) for t in await box.locator(".nc-row .label").all_inner_texts()]
                check(names == ["Resumo", "Quem faz o quê", "Doses de remédio", "Feito × esperado por mês", "Rotinas atrasadas por cômodo", "Remédios", "Limites das integrações"]
                      and await box.locator(".nc-row .grip").count() == 7 and await box.locator("input[aria-label='Mostrar Quem faz o quê']").count() == 1,
                      f"390 px › Ordem dos cartões: cada cartão com a alça e a chave ({names})")
                await box.locator(".nc-row").first.evaluate("(r) => r.scrollIntoView({ block: 'center' })"); await pg.wait_for_timeout(300)
                handle = await box.locator(".nc-row[data-card=atrasadas] .grip").bounding_box()
                top = await box.locator(".nc-row").first.bounding_box()
                await pg.mouse.move(handle["x"] + handle["width"] / 2, handle["y"] + handle["height"] / 2); await pg.mouse.down()
                await pg.mouse.move(handle["x"] + handle["width"] / 2, top["y"] + 4, steps=14); await pg.mouse.up(); await pg.wait_for_timeout(900)
                names = [" ".join(t.split()) for t in await box.locator(".nc-row .label").all_inner_texts()]
                check(names[:2] == ["Rotinas atrasadas por cômodo", "Resumo"], f"390 px › arrastado pela alça: as Rotinas atrasadas no alto ({names[:3]})")
                await box.locator("input[aria-label='Mostrar Quem faz o quê']").uncheck(); await pg.wait_for_timeout(900)
                check(await box.locator(".nc-row.off[data-card=quem]").count() == 1, "390 px › o escondido fica apagado")
                check(await box.locator(".sheet-actions .btn:enabled", has_text="Voltar à ordem de sempre").count() == 1, "390 px › com uma ordem própria: Voltar à ordem de sempre, que se pode tocar")
                await pg.screenshot(path=f"{SP}/shots/crgraf-ordem-390.png")
                await pg.reload(); await pg.wait_for_timeout(2200)
                await a.evaluate("(el) => el._go('/graficos')")
                await pg.wait_for_function("() => !!document.querySelector('cronologia-app').shadowRoot.querySelector('#cg-resumo .g-kpis')", timeout=15000)
                await pg.wait_for_timeout(600)
                gg = await pg.evaluate(GRAPH, "cg")
                check(gg["ids"][:3] == ["cg-filtros", "cg-atrasadas", "cg-resumo"] and "cg-quem" not in gg["ids"], f"390 px › recarregada: os Gráficos na ordem nova, sem o Quem faz o quê ({gg['ids']})")
                await a.evaluate("(el) => el._saveAppPrefs({ charts_order: null, charts_hidden: null })"); await pg.wait_for_timeout(700)
                gg = await pg.evaluate(GRAPH, "cg")
                check(gg["ids"][:5] == ["cg-filtros", "cg-resumo", "cg-quem", "cg-doses", "cg-mensal"], f"390 px › de volta à ordem de sempre ({gg['ids'][:5]})")
                # A do Relatório, à parte da dos Gráficos
                IN_REPORT = "() => [...document.querySelector('cronologia-app').shadowRoot.querySelectorAll('.rep-grid > .panel')].map((e) => e.id.replace('cr-', ''))"
                async def report():
                    await a.evaluate("(el) => el._go('/relatorio')")
                    await pg.wait_for_function("() => !!document.querySelector('cronologia-app').shadowRoot.querySelector('.rep-brand')", timeout=15000)
                    await a.locator(".rep-tools .per-field button", has_text="Últimos 30 dias").click()  # no dia 1, o Este mês ainda não tem doses
                    await pg.wait_for_timeout(900)
                    return await pg.evaluate(IN_REPORT)
                always = await report()
                end = await a.evaluate("(el) => el.shadowRoot.querySelector('.page').lastElementChild.className")
                check(always[:3] == ["resumo", "quem", "doses"] and always[-1] == "remedios" and "now-order" in end, f"390 px › Relatório: os cartões na ordem de sempre e o botão no fim ({always})")
                await a.locator(".page button.now-order").click(); await pg.wait_for_timeout(700)
                check("A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa." in await box.inner_text() and await box.locator(".nc-row").count() == 8, "390 px › Relatório › Ordem dos cartões: a frase e os oito, sem os Pontos com as Recompensas desligadas")
                check(await box.locator(".sheet-actions .btn:disabled", has_text="Voltar à ordem de sempre").count() == 1, "390 px › Relatório: na ordem de sempre, o Voltar apagado")
                await box.locator(".nc-row").last.scroll_into_view_if_needed(); await pg.wait_for_timeout(300)
                handle = await box.locator(".nc-row[data-card=remedios] .grip").bounding_box()
                target = await box.locator(".nc-row[data-card=quem]").bounding_box()
                await pg.mouse.move(handle["x"] + handle["width"] / 2, handle["y"] + handle["height"] / 2); await pg.mouse.down()
                await pg.mouse.move(handle["x"] + handle["width"] / 2, target["y"] + 4, steps=14); await pg.mouse.up(); await pg.wait_for_timeout(900)
                await box.locator("input[aria-label='Mostrar Quem faz o quê']").uncheck(); await pg.wait_for_timeout(900)
                await pg.screenshot(path=f"{SP}/shots/crrel-ordem-390.png")
                await pg.reload(); await pg.wait_for_timeout(2200)
                new_one = await report()
                check(new_one == ["resumo", "remedios"] + [x for x in always if x not in ("resumo", "quem", "remedios")], f"390 px › Relatório recarregado: os Remédios depois do Resumo, sem o Quem faz o quê ({new_one})")
                gg = await a.evaluate("(el) => [el._app('charts_order', null), el._app('charts_hidden', null)]")
                check(gg == [None, None], f"390 px › a ordem dos Gráficos continua a dela ({gg})")
                await a.evaluate("(el) => el._saveAppPrefs({ relatorio_ordem: null, relatorio_ocultos: null })"); await pg.wait_for_timeout(700)
                check(await pg.evaluate(IN_REPORT) == always, "390 px › Relatório de volta à ordem de sempre")
                # Com todos os cartões escondidos, a frase e o Baixar PDF desligado
                await a.locator(".page button.now-order").click(); await pg.wait_for_timeout(700)
                for key in await box.locator(".nc-row input[aria-label^='Mostrar']").all(): await key.uncheck(); await pg.wait_for_timeout(120)
                await pg.wait_for_timeout(900)
                without = await a.evaluate("(el) => { const r = el.shadowRoot, p = r.querySelector('.rep-pdf'); return [p.tagName, p.disabled, r.querySelectorAll('.rep-grid > .panel').length]; }")
                check(without == ["BUTTON", True, 0], f"390 px › Relatório sem nenhum cartão: o Baixar PDF desligado ({without})")
                await a.evaluate("(el) => el._saveAppPrefs({ relatorio_ocultos: null })"); await pg.wait_for_timeout(700)
                without = await a.evaluate("(el) => { const p = el.shadowRoot.querySelector('.rep-pdf'); return [p.tagName, !!p.href]; }")
                check(without == ["A", True], f"390 px › com os cartões, o Baixar PDF de volta ({without})")
            check(not errs, f"{w} px: no page errors {errs}")
            await pg.close()
        await b.close()
try: asyncio.run(main())
finally:
    for pr in procs: pr.kill()
print(f"{n_ok} checks passed" + (f", FAILED: {failed}" if failed else ""))
