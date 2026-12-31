/* Investimentos › Evolução e Divisão. */
import { ic } from "../components/date-field.js";
import { labelIc, rowTitle } from "../components/search.js";
import { openSheet, closeSheet } from "../components/sheet.js";
import { $, $$ } from "../core/constants.js";
import { render } from "../core/render.js";
import { S, saveUI } from "../core/state.js";
import { addYm, monthlyContribution, recurringContributions, compToday, accountOf, isContribution, isRec, entriesBetween, capitalize, recurringMonths, accountName, monthName, whenRecurring } from "../helpers/cash-math.js";
import { MONTHS, addMonths, brl, compact, colorOk, fData, fMonthYear, today, iso, pData, pct, pct1, plural } from "../helpers/format.js";
import { bankOf, colorOfPerson, owner, partsToday, invLosesMonth, peopleList, byScope, projectAhead, yieldsMonth, annualRate, kindOf, todayValue } from "../helpers/investments-math.js";
import { attrs, draw, asText, html, doMerge, keyed, nothing, svg, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { investBank } from "./bank-form.js";
import { groupByHtml, filtersHtml } from "./cash.js";
import { GF, barsG, legendG, brandsG, marginG, shortMonth, svgG, emptyG } from "./charts.js";
import { round2 } from "./entry-form-parts.js";
import { assetsOn } from "./house-goods.js";
import { varYear } from "./investment-form.js";
import { filterScope } from "./investments.js";

/* ------------------------------------------------------------------ Invest: gráficos */
// os bens da casa (InventarIA) entram na Divisão e na Evolução em Tudo e em Só o meu; perdem valor por categoria
export const withAssetsG = () => assetsOn() && filterScope() !== 'terc' && !S.ui.gSemBens && !S.ui.banco;
// a chave só aparece quando há bens (do InventarIA ou do tipo Bens) no que está na tela
const hasAssetsG = () => (assetsOn() && filterScope() !== 'terc') || byScope(filterScope()).some(i => i.tipo === 'bens');
export const noAssetsKey = () => hasAssetsG() ? html`<div class="line-sw no-assets"><div>${rowTitle('eye', 'Ocultar bens e imóveis')}<span>Mostra só os investimentos, sem os bens do InventarIA nem os do tipo Bens.</span></div>
      <button class="sw${S.ui.gSemBens ? ' on' : ''}" data-a="g" data-k="gSemBens" data-v="${S.ui.gSemBens ? '' : '1'}" role="switch" aria-checked="${!!S.ui.gSemBens}" aria-label="Ocultar bens e imóveis"></button></div>` : '';
export const incomeTaxKey = () => html`<div class="line-sw with-go"><div>${rowTitle('percent', 'Descontar imposto de renda')}<span>Pela tabela de Configurações › Dados › Tabelas ou pela alíquota que você pôs no investimento.</span></div>
      <button class="sw${S.ui.gIR ? ' on' : ''}" data-a="g" data-k="gIR" data-v="${S.ui.gIR ? '' : '1'}" role="switch" aria-checked="${!!S.ui.gIR}" aria-label="Descontar imposto de renda"></button></div>`;
export const assetsIn = m => (S.bens.categorias || []).reduce((a, c) => a + c.hoje * Math.pow(1 - (c.taxa || 0) / 100, m / 12), 0);

export let CACHE = {};
export function trendGraph(itemList) {
  const u = S.ui;
  const scope = filterScope();
  const ap = scope === 'terc' ? 0 : monthlyContribution();
  const pj = projectAhead(itemList, u.gAnos, ap, u.gIR);
  CACHE.proj = pj;
  const end = pj.pts[pj.pts.length - 1];
  const field = scope === 'meu' ? 'meu' : scope === 'terc' ? 'terceiros' : 'total';
  CACHE.hist = S.d.historico.filter(h => h.d < iso(today())).map(h => ({ t: pData(h.d).getTime(), v: +h[field] || 0 }));
  CACHE.bens = withAssetsG() ? pj.pts.map(p => ({ t: p.t, v: assetsIn(p.m) })) : null;
  const b0 = CACHE.bens ? CACHE.bens[0].v : 0, bN = CACHE.bens ? CACHE.bens[CACHE.bens.length - 1].v : 0;
  const assetsOnly = CACHE.soBens = !!CACHE.bens && !itemList.length && !ap;
  const lb = itemList.filter(i => i.tipo === 'bens'), bi0 = lb.reduce((a, i) => a + todayValue(i), 0);
  const biN = lb.reduce((a, i) => a + (i.partes && i.partes.length ? partsToday(i).reduce((x, p) => x + p.v * Math.pow(1 + p.r, u.gAnos), 0)
    : todayValue(i) * Math.pow(1 + annualRate(i), u.gAnos)), 0);
  const rend = end.valor - end.aplicado + (bi0 - biN), assetsLoss = bi0 - biN;
  // O número grande fala da linha do gráfico (o investido); os bens do InventarIA, que têm a linha deles, vão embaixo
  const diff = (v, before, after) => Math.abs(v) > 0.5 ? `${before}${v > 0 ? '−' : '+'}${brl(Math.abs(v), 0)}${after}` : '';
  if (assetsOnly || u.banco || (u.filtro === 'terc' && u.pessoa)) CACHE.hist = [];
  const yearsTxt = u.gAnos === 1 ? '1 ano' : `${u.gAnos} anos`;
  // O Horizonte no alto, no cartão do Filtros (fecha pelo título, como ele)
  const otherYears = !FIXED_HZ.includes(u.gAnos);
  const hz = html`<div class="chips c5">${FIXED_HZ.map(a =>
    html`<button class="chip${u.gAnos === a ? ' on' : ''}" data-a="g" data-k="gAnos" data-v="${a}">${ic('calendar', 'ic-s')}${a === 1 ? '1 ano' : a + ' anos'}</button>`)}<button class="chip${otherYears ? ' on' : ''}" data-a="g-anos-outro" aria-label="Outro horizonte">${ic('edit', 'ic-s')}${otherYears ? u.gAnos + ' anos' : 'Outro'}</button></div>`;
  let page = doMerge(html`<div class="card upper-list horizon-card">${filtersHtml('horizonte', yearsTxt, hz, 'Horizonte', 'calendar')}</div>
  <div class="chart-card">
    <div class="stat-duo"><div><span>${assetsOnly ? 'Bens hoje' : 'Hoje'}</span><b>${brl(assetsOnly ? b0 : pj.pts[0].valor, 0)}</b>${CACHE.bens && !assetsOnly ? html`<small class="neutro">mais ${brl(b0, 0)} em bens</small>` : ''}</div>
      <div><span>Em ${yearsTxt}${u.gIR && !assetsOnly ? ', líquido' : ''}</span><b>${brl(assetsOnly ? bN : end.valor, 0)}</b><small class=${assetsOnly ? 'neutro' : nothing}>${assetsOnly ? `${bN > b0 ? 'valorizam' : 'perdem'} ${brl(Math.abs(b0 - bN), 0)}` : `+${brl(rend, 0)} de rendimento${diff(assetsLoss, '\u00a0· bens ', '')}`}${CACHE.bens && !assetsOnly ? html`<span>mais ${brl(bN, 0)} em bens${diff(b0 - bN, ' (', ')')}</span>` : ''}</small></div></div>
    <div class="chart" id="ch-evo" role="img" aria-label="Evolução do dinheiro: registrado até hoje e projetado para ${yearsTxt}"></div>
    <div class="leg">${assetsOnly ? html`<span><i class="k" style="--kc:var(--c4)"></i>Bens</span>` : html`
      ${CACHE.hist.length ? html`<span><i class="k" style="--kc:var(--accent)"></i>Registrado</span>` : ''}
      <span><i class="k transfer" style="--kc:var(--accent)"></i>Projetado</span>
      <span><i class="k" style="--kc:var(--c0)"></i>${ap ? 'Investido + aportes' : 'Valor investido'}</span>
      <span><i class="k" style="--kc:var(--c2)"></i>Em dinheiro de hoje</span>
      ${CACHE.bens ? html`<span><i class="k" style="--kc:var(--c4)"></i>Bens</span>` : ''}`}
    </div></div>`);
  page = doMerge(page, html`<p class="note-text">Com os índices de hoje (CDI ${pct(S.d.indices.cdi)}%, IPCA ${pct(S.d.indices.ipca)}%): rendimento médio de ${pct(pj.rMed * 100)}% a.a. "Em dinheiro de hoje" desconta a inflação.</p>
  <details class="card tab-year"><summary>${ic('chev', 'ic-s')}${ic('table', 'ic-s')}Ver tabela por ano</summary>
  <div class="table-scroll"><table class="table"><thead><tr><th>Quando</th>${assetsOnly ? '' : html`<th class="n">Projetado</th><th class="n">Rendeu</th><th class="n">Em dinheiro de hoje</th>`}${CACHE.bens ? html`<th class="n">Bens</th>` : ''}</tr></thead><tbody>
  ${Array.from({ length: u.gAnos }, (_, k) => pj.pts[(k + 1) * 12]).map(p =>
    html`<tr><td>${fMonthYear(new Date(p.t))}</td>${assetsOnly ? '' : html`<td class="n">${brl(p.valor, 0)}</td><td class="n">${brl(p.valor - p.aplicado, 0)}</td><td class="n">${brl(p.real, 0)}</td>`}${CACHE.bens ? html`<td class="n">${brl(assetsIn(p.m), 0)}</td>` : ''}</tr>`)}
  </tbody></table></div></details>`);
  return page;
}

const FIXED_HZ = [1, 2, 5, 10], MAX_HZ = 100;
export function openHorizon() {
  const pre = [3, 15, 20, 25, 30, 40];
  openSheet(() => ({
    titulo: 'Horizonte da projeção',
    corpo: html`<div class="form-field"><div class="lbl">Atalhos</div><div class="chips c3" style="margin:0">${pre.map(a => html`<button class="chip${S.ui.gAnos === a ? ' on' : ''}" data-a="g-anos-pre" data-v="${a}">${ic('calendar', 'ic-s')}${a} anos</button>`)}</div></div>
      <div class="form-field"><label class="lbl" for="horizon-years">Anos</label><input id="horizon-years" class="inp" inputmode="numeric" maxlength="3" autocomplete="off" .value=${valorVivo(FIXED_HZ.includes(S.ui.gAnos) ? 20 : S.ui.gAnos)}><div class="help-text">De 1 a ${MAX_HZ} anos.</div></div>`,
    pe: html`<button class="btn pri is-wide" data-a="g-anos-ok">${ic('trend')}Ver a projeção</button>`,
  }));
}
export function applyHorizon(v) {
  const a = Math.round(+v);
  if (!Number.isFinite(a) || a < 1 || a > MAX_HZ) return toast(`Escolha de 1 a ${MAX_HZ} anos.`);
  S.ui.gAnos = a; saveUI(); closeSheet(); render();
}

// O aporte por mês não se digita aqui: vem das contas a pagar do tipo Aporte (o compromisso de aplicar). A seção Aporte por mês, logo embaixo da
// Evolução
export function contributionInfo(ap) {
  if (filterScope() === 'terc') return html`<p class="help-text contribution-third">Aportes contam só nos seus investimentos.</p>`;
  const fx = recurringContributions(), ms = contributionMonths();
  if (!fx.length) {
    // sem aporte fixo, o gráfico só com os aportes já lançados (o Aplicar mais, um aporte avulso)
    return html`${ms.length > 1 ? contributionGraph(ms, 0) : ''}<p class="help-text apply-empty">${ms.length > 1 ? 'Nenhum aporte fixo' : 'Nenhum'}. Cadastre uma conta a pagar do tipo <b>Aporte</b>, todo mês.</p>
      <div class="btns-2"><button class="btn out" data-a="aporte-novo">${ic('plus', 'ic-s')}Cadastrar aporte</button></div>`;
  }
  const r = fx[0], account = r.conta ? accountOf(r.conta) : null;
  const when = fx.length > 1 ? `${fx.length} aportes fixos nas contas a pagar` : `${recurringMonths(r) > 1 ? `${whenRecurring(r).replace(/, dia .*$/, '')}, dividido por ${recurringMonths(r)}` : `todo dia ${r.dia}`}${account ? `, saindo de ${asText(accountName(account))}` : ''}`;
  return html`<div class="contribution-info"><b>${brl(ap)}</b><span>${when[0].toUpperCase() + when.slice(1)}.</span></div>
    ${ms.length > 1 ? contributionGraph(ms, ap) : emptyG('O gráfico aparece depois de 2 meses de aportes.')}
    <div class="btns-2 apply-actions"><button class="btn" data-a="aporte-ajustar">${ic('edit', 'ic-s')}${fx.length > 1 ? 'Ver os aportes' : 'Mudar o aporte'}</button>
      <button class="btn" data-a="aporte-novo">${ic('plus', 'ic-s')}Outro aporte</button></div>`;
}
// O aporte de cada mês, dos últimos 12 (do primeiro com aporte em diante), no gráfico de barras dos Gráficos (o barsG): cheio o que já foi
// aplicado, claro o que falta aplicar; a linha tracejada é o aporte por mês dos fixos (sem ela, o total do mês de agora em cima da barra)
function contributionMonths(ym = compToday()) {
  const out = [];
  for (let k = GF.meses - 1; k >= 0; k--) {
    const y = addYm(ym, -k);
    let done = 0, missing = 0;
    for (const l of entriesBetween(y, y)) {
      if (l.ajuste || l.desconto || isRec(l) || !isContribution(l)) continue;
      if (l.pago) done += +l.valor || 0; else missing += +l.valor || 0;
    }
    out.push({ mes: y, feito: round2(done), falta: round2(missing) });
  }
  const k = out.findIndex(x => x.feito || x.falta);
  return k < 0 ? [] : out.slice(k);
}
function contributionGraph(ms, ap) {
  const last = ms[ms.length - 1], tot = last.feito + last.falta;
  return html`<div class="chart-card g-new apply-chart">${svgG(barsG(ms.map(x => shortMonth(x.mes)), ms.map(x => [[x.feito, 'a'], [x.falta, 'a~']]),
    { partes: ['aplicado', 'a aplicar'], ref: ap > 0 ? [ap, brl(ap, 0), 'mut'] : null, topo: ms.map(x => !(ap > 0) && x === last && tot ? compact(tot) : ''), destaque: ms.length - 1 }), 'Aporte de cada mês')}${
    legendG([['a', 'Aplicado'], ['a~', 'A aplicar']].concat(ap > 0 ? [['mut', 'Aporte fixo']] : []))}</div>`;
}

export function niceStep(x) {
  const p = Math.pow(10, Math.floor(Math.log10(x)));
  const f = x / p;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p;
}

// A largura do gráfico é a que o cartão tem, com 200 px no mínimo (antes, 280: a 320 px de tela, o cartão tem uns 262 e o desenho passava da borda)
export function drawTrend() {
  const el = $('#ch-evo');
  if (!el || !CACHE.proj) return;
  const W = Math.max(200, el.clientWidth), H = 236, pr = 10, pt = 22, pb = 26;
  const proj = CACHE.proj.pts;
  const years = S.ui.gAnos;
  const t0 = proj[0].t;
  let hist = CACHE.hist.filter(p => p.t >= t0 - years * 365.25 * 86400000);
  if (hist.length > 140) { const step = Math.ceil(hist.length / 140); hist = hist.filter((_, k) => k % step === 0 || k === hist.length - 1); }
  const histC = hist.length ? [...hist, { t: t0, v: proj[0].valor }] : [];
  const xMin = histC.length ? histC[0].t : t0, xMax = proj[proj.length - 1].t;
  const assetsOnly = !!CACHE.soBens;
  const vals = assetsOnly ? CACHE.bens.map(p => p.v) : [...proj.flatMap(p => [p.valor, p.aplicado, p.real]), ...histC.map(p => p.v), ...(CACHE.bens || []).map(p => p.v)];
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (hi - lo < 1) { hi += 1; lo = Math.max(0, lo - 1); }
  const step = niceStep((hi - lo) / 4);
  const yMin = Math.max(0, Math.floor(lo / step) * step), yMax = Math.ceil(hi / step) * step, scale = brandsG(yMin, yMax, step), pl = marginG(scale);
  const X = t => pl + (t - xMin) / ((xMax - xMin) || 1) * (W - pl - pr);
  const Y = v => pt + (1 - (v - yMin) / ((yMax - yMin) || 1)) * (H - pt - pb);
  const row = (pts, f) => pts.map((p, k) => `${k ? 'L' : 'M'}${X(p.t).toFixed(1)},${Y(f(p)).toFixed(1)}`).join('');

  let g = '';
  for (const [v, t] of scale) {
    const y = Y(v).toFixed(1);
    g = doMerge(g, svg`<line class="grid" x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${(+y + 4).toFixed(1)}" text-anchor="end">${t}</text>`);
  }
  // eixo x
  const brands = [];
  const span = (xMax - xMin) / (365.25 * 86400000);
  if (span <= 2.5) {
    const stepM = span <= 1.3 ? 3 : 6;
    let d = new Date(xMin); d.setDate(1); d.setMonth(Math.ceil(d.getMonth() / stepM) * stepM);
    while (d.getTime() <= xMax) { if (d.getTime() >= xMin) brands.push({ t: d.getTime(), txt: fMonthYear(d) }); d = addMonths(d, stepM); }
  } else {
    const stepA = span <= 7 ? 1 : Math.ceil(span / 6);
    for (let a = new Date(xMin).getFullYear() + 1; a <= new Date(xMax).getFullYear(); a += stepA) brands.push({ t: new Date(a, 0, 1).getTime(), txt: String(a) });
  }
  for (const m of brands) {
    const x = X(m.t);
    if (x < pl + 14 || x > W - 18) continue;
    g = doMerge(g, svg`<text x="${x.toFixed(1)}" y="${H - 6}" text-anchor="middle">${m.txt}</text>`);
  }
  const xh = X(t0).toFixed(1);
  g = doMerge(g, histC.length ? svg`<line class="hoje" x1="${xh}" x2="${xh}" y1="${pt - 8}" y2="${H - pb}"/><text x="${xh}" y="${pt - 11}" text-anchor="middle">hoje</text>` : '');
  // área do rendimento (entre aplicado e projetado)
  if (!assetsOnly) {
    const area = row(proj, p => p.valor) + proj.toReversed().map(p => `L${X(p.t).toFixed(1)},${Y(p.aplicado).toFixed(1)}`).join('') + 'Z';
    g = doMerge(g, svg`<path class="a-proj" d="${area}"/>`);
    g = doMerge(g, svg`<path class="l-apl" d="${row(proj, p => p.aplicado)}"/>`);
    g = doMerge(g, svg`<path class="l-real" d="${row(proj, p => p.real)}"/>`);
    g = doMerge(g, histC.length ? svg`<path class="l-hist" d="${row(histC, p => p.v)}"/>` : '');
    g = doMerge(g, svg`<path class="l-proj" d="${row(proj, p => p.valor)}"/>`);
  }
  g = doMerge(g, CACHE.bens ? svg`<path class="l-assets${assetsOnly ? ' only' : ''}" d="${row(CACHE.bens, p => p.v)}"/>` : '');
  const last = proj[proj.length - 1], bU = CACHE.bens ? CACHE.bens[CACHE.bens.length - 1] : null;
  if (assetsOnly) g = doMerge(g, svg`<circle class="pt" cx="${X(bU.t).toFixed(1)}" cy="${Y(bU.v).toFixed(1)}" r="4.5" fill="var(--c4)"/><circle class="pt" cx="${X(CACHE.bens[0].t).toFixed(1)}" cy="${Y(CACHE.bens[0].v).toFixed(1)}" r="4.5" fill="var(--c4)"/>`);
  else {
    g = doMerge(g, svg`<circle class="pt" cx="${X(last.t).toFixed(1)}" cy="${Y(last.valor).toFixed(1)}" r="4.5" fill="var(--accent)"/>`);
    g = doMerge(g, svg`<circle class="pt" cx="${xh}" cy="${Y(proj[0].valor).toFixed(1)}" r="4.5" fill="var(--accent)"/>`);
  }
  // para o leitor de tela: o registrado no começo, o de hoje e a projeção de cada ano
  const yearly = (assetsOnly ? CACHE.bens.map(p => [p.t, p.v]) : proj.map(p => [p.t, p.valor])).filter((_, k, l) => k && (k % 12 === 0 || k === l.length - 1));
  const speeches = [...(histC.length > 1 && !assetsOnly ? [[histC[0].t, histC[0].v]] : []), [t0, assetsOnly ? CACHE.bens[0].v : proj[0].valor], ...yearly].map(([t, v]) => `${t === t0 ? 'hoje' : fMonthYear(new Date(t))}, ${brl(v, 0)}`);
  el.setAttribute('aria-label', `${assetsOnly ? 'O valor dos bens' : 'O dinheiro, registrado e projetado'}: ${speeches.join('; ')}`);
  g = doMerge(g, svg`<g id="cross" style="display:none"><line class="cross" y1="${pt}" y2="${H - pb}"/></g>`);

  draw(keyed({}, html`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg><div class="tip" style="display:none"></div>`), el);  // de novo a cada vez: a dica fecha

  // camada de toque: cruz + dica
  const boards = [
    ...hist.map(p => ({ t: p.t, hist: p.v })),
    ...proj.map(p => ({ t: p.t, p })),
  ].sort((a, b) => a.t - b.t);
  const chart = $('svg', el), tip = $('.tip', el), cross = $('#cross', el);
  const show = ev => {
    const r = chart.getBoundingClientRect();
    const x = (ev.clientX - r.left) * (W / (r.width || W));
    const t = xMin + (x - pl) / (W - pl - pr) * (xMax - xMin);
    let q = boards[0];
    for (const c of boards) if (Math.abs(c.t - t) < Math.abs(q.t - t)) q = c;
    const qx = X(q.t);
    cross.style.display = '';
    $('line', cross).setAttribute('x1', qx); $('line', cross).setAttribute('x2', qx);
    $$('circle.mk', cross).forEach(c => c.remove());
    const bq = q.p && CACHE.bens ? assetsIn(q.p.m) : null;
    const pointList = q.p ? [...(assetsOnly ? [] : [[q.p.valor, 'var(--accent)'], [q.p.aplicado, 'var(--c0)'], [q.p.real, 'var(--c2)']]), ...(bq != null ? [[bq, 'var(--c4)']] : [])] : [[q.hist, 'var(--accent)']];
    for (const [v, c] of pointList) {
      const ci = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      ci.setAttribute('class', 'pt mk'); ci.setAttribute('cx', qx); ci.setAttribute('cy', Y(v)); ci.setAttribute('r', 4.5); ci.setAttribute('fill', c);
      cross.appendChild(ci);
    }
    tip.textContent = '';
    const dt = new Date(q.t);
    const hdr = document.createElement('div'); hdr.className = 't-d';
    hdr.textContent = q.p ? (q.p.m === 0 ? 'Hoje' : `${fMonthYear(dt)} · projetado`) : `${fData(dt)} · registrado`;
    tip.appendChild(hdr);
    const rows = q.p
      ? [...(assetsOnly ? [] : [[q.p.valor, 'Projetado', 'var(--accent)', true], [q.p.aplicado, 'Valor investido', 'var(--c0)'], [q.p.real, 'Em dinheiro de hoje', 'var(--c2)']]), ...(bq != null ? [[bq, 'Bens', 'var(--c4)']] : [])]
      : [[q.hist, 'Registrado', 'var(--accent)']];
    for (const [v, n, c, tr] of rows) {
      const row = document.createElement('div'); row.className = 't-r';
      const k = document.createElement('i'); k.className = 'k' + (tr ? ' transfer' : ''); k.style.setProperty('--kc', c);
      const b = document.createElement('b'); b.textContent = brl(v, 0);
      const s = document.createElement('span'); s.textContent = n;
      row.append(k, b, s); tip.appendChild(row);
    }
    tip.style.display = '';
    const tw = tip.offsetWidth;
    tip.style.left = Math.min(Math.max(0, qx > W / 2 ? qx - tw - 12 : qx + 12), W - tw) + 'px';
  };
  const hide = () => { tip.style.display = 'none'; cross.style.display = 'none'; };
  el.onpointerdown = show;
  el.onpointermove = show;
  el.onpointerleave = hide;
}

// A cor de cada tipo é a do lugar dele aqui (--c1, --c2…), para nenhum mudar de cor quando entra outro; fora daqui, a cinza (--c0)
const TYPE_COLORS = ['cdb', 'lci', 'tesouro', 'poupanca', 'caixinha', 'fundo', 'acoes', 'ouro', 'fii'];
function groups(itemList, grouping) {
  const ps = peopleList();
  const m = new Map();
  for (const i of itemList) {
    let k, name, color;
    if (grouping === 'banco') { const b = bankOf(i.banco); k = i.banco || '-'; name = b?.nome || 'Sem banco'; color = colorOk(b?.cor) || 'var(--c0)'; }
    else if (grouping === 'dono') { k = owner(i); name = k === 'Meu' ? 'Seu' : k; color = k === 'Meu' ? 'var(--accent)' : colorOfPerson(k) || `var(--c${(ps.indexOf(k) % 7) + 2})`; }
    else if (grouping === 'tipo') { k = i.tipo || 'outro'; name = kindOf(i.tipo).nome; color = `var(--c${TYPE_COLORS.indexOf(k) + 1})`; }
    else { k = i.liquidez === 'diaria' ? 'diaria' : 'venc'; name = k === 'diaria' ? 'Liquidez diária' : 'Só no vencimento'; color = k === 'diaria' ? 'var(--c1)' : 'var(--c2)'; }
    const g = m.get(k) || { k, nome: name, cor: color, v: 0, n: 0, mes: 0, perde: 0 };
    const v = todayValue(i);
    g.v += v; g.n++; g.mes += yieldsMonth(v, annualRate(i)); g.perde += invLosesMonth(i, v);
    m.set(k, g);
  }
  return [...m.values()].sort((a, b) => b.v - a.v);
}

export function compositionGraph(itemList) {
  const u = S.ui;
  const gs = groups(itemList, u.gAgrup);
  if (withAssetsG()) { gs.push({ k: '_bens', nome: 'Bens da casa', cor: 'var(--c4)', v: S.bens.hoje, n: S.bens.n, mes: 0, bens: true }); gs.sort((a, b) => b.v - a.v); }
  const total = gs.reduce((s, g) => s + g.v, 0), part = v => total ? v / total : 0;  // Só com ações ainda sem cotação, tudo vale R$ 0
  const sel = gs.find(g => g.k === u.gSel);
  const opts = [['banco', 'Banco'], ['dono', 'De quem'], ['tipo', 'Tipo'], ['liq', 'Liquidez']];
  // O Agrupar por da família. O Agrupar por no cartão do alto das listas, como o Horizonte da Evolução
  const grp = groupByHtml('divisao', opts.map(([k, n]) => [k, n, { banco: 'bank', dono: 'user', tipo: 'layers', liq: 'clock' }[k]]), u.gAgrup, k => ({ 'data-a': 'g', 'data-k': 'gAgrup', 'data-v': k }));
  let page = doMerge(grp ? html`<div class="card upper-list">${grp}</div>` : '');
  page = doMerge(page, html`<div class="chart-card invest-chart">
    <div class="stat-duo in-chart"><div><span>Total</span><b>${brl(total, 0)}</b></div><div><span>Rende por mês</span><b>${brl(gs.reduce((s, g) => s + g.mes, 0), 0)}</b></div></div>
    <div class="stack-cap">${sel ? html`<b>${sel.nome}</b> · ${brl(sel.v, 0)} · ${pct1(part(sel.v) * 100)}%` : ''}</div>
    <div class="stack" role="img" aria-label="Divisão do dinheiro por ${opts.find(o => o[0] === u.gAgrup)[1].toLowerCase()}">
      ${gs.map(g => html`<i data-a="g" data-k="gSel" data-v="${g.k}" style="--c:${g.cor};flex:${part(g.v)} 1 0"></i>`)}</div>
    <div class="composition-list">${gs.map(g => html`<div class="composition${u.gSel === g.k ? ' on' : ''}" data-a="g" data-k="gSel" data-v="${g.k}" style="--c:${g.cor}">
      <span class="sq"></span><div class="nm"><b>${g.nome}</b><span class="sub">${g.bens ? `${plural(g.n, 'item', 'itens')} · ${varYear(S.bens.perde_ano)}` : `${plural(g.n, 'investimento', 'investimentos')} · ${g.perde > g.mes ? `perde ≈ ${brl(g.perde - g.mes, 0)}/mês` : `≈ ${brl(g.mes, 0)}/mês`}`}</span></div>
      <div class="vl">${brl(g.v, 0)}<small>${pct1(part(g.v) * 100)}%</small></div>
      <div class="meter-bar"><i style="width:${(gs[0].v ? g.v / gs[0].v * 100 : 0).toFixed(1)}%"></i></div></div>`)}</div>
  </div>`);
  return doMerge(page, u.gAgrup === 'liq' ? dueDatesGraph(itemList) : '');
}

// Divisão › Liquidez: quando o dinheiro libera. Por ano, a coluna Imediato (liquidez diária, sem vencimento ou já vencido) e
// cada ano com vencimento; por mês, os meses com vencimento de um ano (e o Imediato antes, no primeiro ano). O valor é o de hoje; embaixo, os investimentos (os imediatos e depois
// em ordem de data). Tocar numa coluna mostra o valor dela e só os investimentos dela; tocar de novo desmarca. Bens ficam de fora.
function dueDatesGraph(itemList) {
  const u = S.ui, thisYear = String(today().getFullYear()), h = iso(today());
  const allItems = itemList.filter(i => i.tipo !== 'bens').map(i => {
    const d = pData(i.vencimento), day = d ? iso(d) : '';
    return { i, d, v: todayValue(i), passou: !!d && day < h, venceHoje: day === h, imed: i.liquidez === 'diaria' || !d || day <= h, ano: day.slice(0, 4), ym: day.slice(0, 7) };
  });
  const imm = allItems.filter(x => x.imed).sort((a, b) => (b.passou - a.passou) || (a.passou ? a.d - b.d : b.v - a.v));
  const items = allItems.filter(x => !x.imed).sort((a, b) => a.d - b.d || b.v - a.v);
  if (!items.length) return '';
  const years = [...new Set(items.map(x => x.ano))], nextItem = years[0];
  const year = u.gVenc ? (years.includes(u.gVenc) ? u.gVenc : nextItem) : '';
  // por mês, só os meses com vencimento; o Imediato vem antes do primeiro ano (por ano e no Por mês dele), porque é agora
  const withImed = imm.length > 0 && (!year || year === nextItem);
  const cols = (withImed ? [{ k: 'imediato', rot: 'Imediato', nome: 'Imediato', l: imm }] : [])
    .concat(year ? [...new Set(items.filter(x => x.ano === year).map(x => x.ym))].map(ym => ({ k: ym, rot: MONTHS[+ym.slice(5) - 1], nome: capitalize(monthName(ym)), l: items.filter(x => x.ym === ym) }))
      : years.map(a => ({ k: a, rot: a, nome: a, l: items.filter(x => x.ano === a) })))
    .map(c => Object.assign(c, { v: c.l.reduce((s, x) => s + x.v, 0) }));
  const dense = cols.length > 8; // muitas colunas: sem o valor em cima, colunas mais juntas e, por ano, o ano com dois números (’27)
  if (dense && !year) cols.forEach(c => { if (c.k !== 'imediato') c.rot = '’' + c.k.slice(2); });
  const sel = cols.find(c => c.k === u.gVencSel && c.l.length);
  const max = Math.max(1, ...cols.map(c => c.v));
  const shows = sel ? sel.l : year ? items.filter(x => x.ano === year) : imm.concat(items);
  const k = years.indexOf(year), before = years[k - 1], after = k >= 0 ? years[k + 1] : undefined;
  const step = (v, txt, n) => html`<button class="icbtn" data-a="g-venc" data-k="ano" data-v="${v || ''}" aria-label="${txt}" ?disabled=${!v}>${ic(n < 0 ? 'chevL' : 'chev')}</button>`;
  // a coluna Imediato com espaço para o nome; as outras dividem o resto (o gráfico e o eixo com as mesmas colunas)
  const tpl = withImed && cols.length > 1 ? { style: `--cols:${cols.length - 1}` } : null;
  const when = x => x.passou ? `venceu ${fData(x.d)}` : x.venceHoje ? 'vence hoje' : !x.imed ? `vence ${fData(x.d)}` : x.i.liquidez === 'diaria' ? 'liquidez diária' : 'sem vencimento';
  return html`<div class="chart-card due-card"><h3 class="g-heading">${labelIc('calendar')}<span>Vencimentos</span></h3>
    <div class="chips c2"><button class="chip${year ? '' : ' on'}" data-a="g-venc" data-k="ano" data-v="">${ic('calendar', 'ic-s')}Por ano</button>
      <button class="chip${year ? ' on' : ''}" data-a="g-venc" data-k="ano" data-v="${year || (sel && sel.k !== 'imediato' ? sel.k : nextItem)}">${ic('calendar-days', 'ic-s')}Por mês</button></div>
    ${year ? html`<div class="month-nav due-nav">${step(before, 'Ano anterior com vencimento', -1)}<div class="month-name">${year}</div>${step(after, 'Próximo ano com vencimento', 1)}</div>` : ''}
    <div class="due-cap" aria-live="polite"><b>${sel ? sel.nome : year || 'Todos'}</b> · ${brl(shows.reduce((s, x) => s + x.v, 0), 0)} · ${plural(shows.length, 'investimento', 'investimentos')}</div>
    <div class="due-chart${dense ? ' dense' : ''}${sel ? ' sel' : ''}" role="group" aria-label="Vencimentos por ${year ? 'mês de ' + year : 'ano'}" ${attrs(tpl)}>${cols.map(c =>
      html`<button class="due-bar" data-a="g-venc" data-k="sel" data-v="${c.k}" aria-pressed="${c === sel}" aria-label="${c.nome}: ${brl(c.v, 0)}, ${plural(c.l.length, 'investimento', 'investimentos')}">${dense ? '' : html`<small>${compact(c.v)}</small>`}<i style="height:${Math.max(3, Math.round(c.v / max * (dense ? 96 : 80)))}%"></i></button>`)}</div>
    <div class="due-axis${dense ? ' dense' : ''}" aria-hidden="true" ${attrs(tpl)}>${cols.map(c => html`<span class=${c.k === (year ? h.slice(0, 7) : thisYear) ? 'hoje' : nothing}>${c.rot}</span>`)}</div>
    <div class="due-list">${shows.map(x => { const b = bankOf(x.i.banco); return html`<button class="due-it" data-a="inv" data-id="${x.i.id}" style="--c:${colorOk(b?.cor) || 'var(--c0)'}">
      <span class="sq"></span><span class="nm"><b>${x.i.nome}</b><span class="sub">${investBank(x.i) || 'Sem banco'} · ${kindOf(x.i.tipo).nome}</span></span>
      <span class="vl">${brl(x.v, 0)}<small class=${x.passou ? 'warning' : nothing}>${when(x)}</small></span></button>`; })}</div>
  </div>`;
}
