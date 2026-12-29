/* Investimentos › Evolução e Divisão. */
import { ic } from "../components/date-field.js";
import { rotIc, tituloLinha } from "../components/search.js";
import { abrirFolha, fecharFolha } from "../components/sheet.js";
import { $, $$ } from "../core/constants.js";
import { render } from "../core/render.js";
import { S, salvarUI } from "../core/state.js";
import { addYm, aporteMensal, aportesFixos, compHoje, contaDe, ehAporte, ehRec, lancamentosEntre, maiuscula, mesesFixo, nomeConta, nomeMes, quandoFixo } from "../helpers/cash-math.js";
import { MESES, addMeses, brl, compacto, corOk, fData, fMesAno, hoje, iso, pData, pct, pct1, plural } from "../helpers/format.js";
import { bancoDe, corDaPessoa, dono, partesHoje, perdeMesInv, pessoas, porEscopo, projetar, rendeMes, taxaAnual, tipoDe, valorHoje } from "../helpers/investments-math.js";
import { attrs, desenhar, emTexto, html, juntar, keyed, nothing, svg, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { bancoDoInvest } from "./bank-form.js";
import { agruparHtml, filtrosHtml } from "./cash.js";
import { GF, barrasG, legG, marcasG, margemG, mesCurto, svgG, vazioG } from "./charts.js";
import { round2 } from "./entry-form-parts.js";
import { bensOn } from "./house-goods.js";
import { varAno } from "./investment-form.js";
import { escopoFiltro } from "./investments.js";

/* ------------------------------------------------------------------ Invest: gráficos */
// os bens da casa (InventarIA) entram na Divisão e na Evolução em Tudo e em Só o meu; perdem valor por categoria
export const comBensG = () => bensOn() && escopoFiltro() !== 'terc' && !S.ui.gSemBens && !S.ui.banco;
// a chave só aparece quando há bens (do InventarIA ou do tipo Bens) no que está na tela
const temBensG = () => (bensOn() && escopoFiltro() !== 'terc') || porEscopo(escopoFiltro()).some(i => i.tipo === 'bens');
export const chaveSemBens = () => temBensG() ? html`<div class="linha-sw sem-bens"><div>${tituloLinha('eye', 'Ocultar bens e imóveis')}<span>Mostra só os investimentos, sem os bens do InventarIA nem os do tipo Bens.</span></div>
      <button class="sw${S.ui.gSemBens ? ' on' : ''}" data-a="g" data-k="gSemBens" data-v="${S.ui.gSemBens ? '' : '1'}" role="switch" aria-checked="${!!S.ui.gSemBens}" aria-label="Ocultar bens e imóveis"></button></div>` : '';
export const chaveIR = () => html`<div class="linha-sw com-ir"><div>${tituloLinha('percent', 'Descontar imposto de renda')}<span>Pela tabela de Configurações › Dados › Tabelas ou pela alíquota que você pôs no investimento.</span></div>
      <button class="sw${S.ui.gIR ? ' on' : ''}" data-a="g" data-k="gIR" data-v="${S.ui.gIR ? '' : '1'}" role="switch" aria-checked="${!!S.ui.gIR}" aria-label="Descontar imposto de renda"></button></div>`;
export const bensEm = m => (S.bens.categorias || []).reduce((a, c) => a + c.hoje * Math.pow(1 - (c.taxa || 0) / 100, m / 12), 0);

export let CACHE = {};
export function grafEvolucao(lista) {
  const u = S.ui;
  const escopo = escopoFiltro();
  const ap = escopo === 'terc' ? 0 : aporteMensal();
  const pj = projetar(lista, u.gAnos, ap, u.gIR);
  CACHE.proj = pj;
  const fim = pj.pts[pj.pts.length - 1];
  const campo = escopo === 'meu' ? 'meu' : escopo === 'terc' ? 'terceiros' : 'total';
  CACHE.hist = S.d.historico.filter(h => h.d < iso(hoje())).map(h => ({ t: pData(h.d).getTime(), v: +h[campo] || 0 }));
  CACHE.bens = comBensG() ? pj.pts.map(p => ({ t: p.t, v: bensEm(p.m) })) : null;
  const b0 = CACHE.bens ? CACHE.bens[0].v : 0, bN = CACHE.bens ? CACHE.bens[CACHE.bens.length - 1].v : 0;
  const soBens = CACHE.soBens = !!CACHE.bens && !lista.length && !ap;
  const lb = lista.filter(i => i.tipo === 'bens'), bi0 = lb.reduce((a, i) => a + valorHoje(i), 0);
  const biN = lb.reduce((a, i) => a + (i.partes && i.partes.length ? partesHoje(i).reduce((x, p) => x + p.v * Math.pow(1 + p.r, u.gAnos), 0)
    : valorHoje(i) * Math.pow(1 + taxaAnual(i), u.gAnos)), 0);
  const rend = fim.valor - fim.aplicado + (bi0 - biN), perdaBens = bi0 - biN;
  // O número grande fala da linha do gráfico (o investido); os bens do InventarIA, que têm a linha deles, vão embaixo
  const dif = (v, antes, depois) => Math.abs(v) > 0.5 ? `${antes}${v > 0 ? '−' : '+'}${brl(Math.abs(v), 0)}${depois}` : '';
  if (soBens || u.banco || (u.filtro === 'terc' && u.pessoa)) CACHE.hist = [];
  const anosTxt = u.gAnos === 1 ? '1 ano' : `${u.gAnos} anos`;
  // O Horizonte no alto, no cartão do Filtros (fecha pelo título, como ele)
  const outroAnos = !HZ_FIXOS.includes(u.gAnos);
  const hz = html`<div class="chips c5">${HZ_FIXOS.map(a =>
    html`<button class="chip${u.gAnos === a ? ' on' : ''}" data-a="g" data-k="gAnos" data-v="${a}">${ic('calendar', 'ic-s')}${a === 1 ? '1 ano' : a + ' anos'}</button>`)}<button class="chip${outroAnos ? ' on' : ''}" data-a="g-anos-outro" aria-label="Outro horizonte">${ic('edit', 'ic-s')}${outroAnos ? u.gAnos + ' anos' : 'Outro'}</button></div>`;
  let page = juntar(html`<div class="card alto-lista hz-card">${filtrosHtml('horizonte', anosTxt, hz, 'Horizonte', 'calendar')}</div>
  <div class="graf-card">
    <div class="stat-duo"><div><span>${soBens ? 'Bens hoje' : 'Hoje'}</span><b>${brl(soBens ? b0 : pj.pts[0].valor, 0)}</b>${CACHE.bens && !soBens ? html`<small class="neutro">mais ${brl(b0, 0)} em bens</small>` : ''}</div>
      <div><span>Em ${anosTxt}${u.gIR && !soBens ? ', líquido' : ''}</span><b>${brl(soBens ? bN : fim.valor, 0)}</b><small class=${soBens ? 'neutro' : nothing}>${soBens ? `perdem ${brl(b0 - bN, 0)}` : `+${brl(rend, 0)} de rendimento${dif(perdaBens, '\u00a0· bens ', '')}`}${CACHE.bens && !soBens ? html`<span>mais ${brl(bN, 0)} em bens${dif(b0 - bN, ' (', ')')}</span>` : ''}</small></div></div>
    <div class="chart" id="ch-evo" role="img" aria-label="Evolução do dinheiro: registrado até hoje e projetado para ${anosTxt}"></div>
    <div class="leg">${soBens ? html`<span><i class="k" style="--kc:var(--c4)"></i>Bens</span>` : html`
      ${CACHE.hist.length ? html`<span><i class="k" style="--kc:var(--accent)"></i>Registrado</span>` : ''}
      <span><i class="k tr" style="--kc:var(--accent)"></i>Projetado</span>
      <span><i class="k" style="--kc:var(--c0)"></i>${ap ? 'Investido + aportes' : 'Valor investido'}</span>
      <span><i class="k" style="--kc:var(--c2)"></i>Em dinheiro de hoje</span>
      ${CACHE.bens ? html`<span><i class="k" style="--kc:var(--c4)"></i>Bens</span>` : ''}`}
    </div></div>`);
  page = juntar(page, html`<p class="nota">Com os índices de hoje (CDI ${pct(S.d.indices.cdi)}%, IPCA ${pct(S.d.indices.ipca)}%): rendimento médio de ${pct(pj.rMed * 100)}% a.a. "Em dinheiro de hoje" desconta a inflação.</p>
  <details class="card tab-ano"><summary>${ic('chev', 'ic-s')}${ic('table', 'ic-s')}Ver tabela por ano</summary>
  <div class="tabela-rola"><table class="tabela"><thead><tr><th>Quando</th>${soBens ? '' : html`<th class="n">Projetado</th><th class="n">Rendeu</th><th class="n">Em dinheiro de hoje</th>`}${CACHE.bens ? html`<th class="n">Bens</th>` : ''}</tr></thead><tbody>
  ${Array.from({ length: u.gAnos }, (_, k) => pj.pts[(k + 1) * 12]).map(p =>
    html`<tr><td>${fMesAno(new Date(p.t))}</td>${soBens ? '' : html`<td class="n">${brl(p.valor, 0)}</td><td class="n">${brl(p.valor - p.aplicado, 0)}</td><td class="n">${brl(p.real, 0)}</td>`}${CACHE.bens ? html`<td class="n">${brl(bensEm(p.m), 0)}</td>` : ''}</tr>`)}
  </tbody></table></div></details>`);
  return page;
}

const HZ_FIXOS = [1, 2, 5, 10], HZ_MAX = 50;
export function abrirHorizonte() {
  const pre = [3, 15, 20, 25, 30, 40];
  abrirFolha(() => ({
    titulo: 'Horizonte da projeção',
    corpo: html`<div class="campo"><div class="lbl">Atalhos</div><div class="chips c3" style="margin:0">${pre.map(a => html`<button class="chip${S.ui.gAnos === a ? ' on' : ''}" data-a="g-anos-pre" data-v="${a}">${ic('calendar', 'ic-s')}${a} anos</button>`)}</div></div>
      <div class="campo"><label class="lbl" for="hz-anos">Anos</label><input id="hz-anos" class="inp" inputmode="numeric" maxlength="3" autocomplete="off" .value=${valorVivo(HZ_FIXOS.includes(S.ui.gAnos) ? 20 : S.ui.gAnos)}><div class="ajuda">De 1 a ${HZ_MAX} anos.</div></div>`,
    pe: html`<button class="btn pri larga" data-a="g-anos-ok">${ic('trend')}Ver a projeção</button>`,
  }));
}
export function aplicarHorizonte(v) {
  const a = Math.round(+v);
  if (!Number.isFinite(a) || a < 1 || a > HZ_MAX) return toast(`Escolha de 1 a ${HZ_MAX} anos.`);
  S.ui.gAnos = a; salvarUI(); fecharFolha(); render();
}

// O aporte por mês não se digita aqui: vem das contas a pagar do tipo Aporte (o compromisso de aplicar). A seção Aporte por mês, logo embaixo da
// Evolução
export function aporteInfo(ap) {
  if (escopoFiltro() === 'terc') return html`<p class="ajuda aporte-terc">Aportes contam só nos seus investimentos.</p>`;
  const fx = aportesFixos(), ms = aportesMeses();
  if (!fx.length) {
    // sem aporte fixo, o gráfico só com os aportes já lançados (o Aplicar mais, um aporte avulso)
    return html`${ms.length > 1 ? grafAporte(ms, 0) : ''}<p class="ajuda ap-vazio">${ms.length > 1 ? 'Nenhum aporte fixo' : 'Nenhum'}. Cadastre uma conta a pagar do tipo <b>Aporte</b>, todo mês.</p>
      <div class="btns-2"><button class="btn out" data-a="aporte-novo">${ic('plus', 'ic-s')}Cadastrar aporte</button></div>`;
  }
  const r = fx[0], conta = r.conta ? contaDe(r.conta) : null;
  const quando = fx.length > 1 ? `${fx.length} aportes fixos nas contas a pagar` : `${mesesFixo(r) > 1 ? `${quandoFixo(r).replace(/, dia .*$/, '')}, dividido por ${mesesFixo(r)}` : `todo dia ${r.dia}`}${conta ? `, saindo de ${emTexto(nomeConta(conta))}` : ''}`;
  return html`<div class="aporte-info"><b>${brl(ap)}</b><span>${quando[0].toUpperCase() + quando.slice(1)}.</span></div>
    ${ms.length > 1 ? grafAporte(ms, ap) : vazioG('O gráfico aparece depois de 2 meses de aportes.')}
    <div class="btns-2 ap-acoes"><button class="btn" data-a="aporte-ajustar">${ic('edit', 'ic-s')}${fx.length > 1 ? 'Ver os aportes' : 'Mudar o aporte'}</button>
      <button class="btn" data-a="aporte-novo">${ic('plus', 'ic-s')}Outro aporte</button></div>`;
}
// O aporte de cada mês, dos últimos 12 (do primeiro com aporte em diante), no gráfico de barras dos Gráficos (o barrasG): cheio o que já foi
// aplicado, claro o que falta aplicar; a linha tracejada é o aporte por mês dos fixos (sem ela, o total do mês de agora em cima da barra)
function aportesMeses(ym = compHoje()) {
  const out = [];
  for (let k = GF.meses - 1; k >= 0; k--) {
    const y = addYm(ym, -k);
    let feito = 0, falta = 0;
    for (const l of lancamentosEntre(y, y)) {
      if (l.ajuste || l.desconto || ehRec(l) || !ehAporte(l)) continue;
      if (l.pago) feito += +l.valor || 0; else falta += +l.valor || 0;
    }
    out.push({ mes: y, feito: round2(feito), falta: round2(falta) });
  }
  const k = out.findIndex(x => x.feito || x.falta);
  return k < 0 ? [] : out.slice(k);
}
function grafAporte(ms, ap) {
  const ult = ms[ms.length - 1], tot = ult.feito + ult.falta;
  return html`<div class="graf-card g-novo ap-graf">${svgG(barrasG(ms.map(x => mesCurto(x.mes)), ms.map(x => [[x.feito, 'a'], [x.falta, 'a~']]),
    { partes: ['aplicado', 'a aplicar'], ref: ap > 0 ? [ap, brl(ap, 0), 'mut'] : null, topo: ms.map(x => !(ap > 0) && x === ult && tot ? compacto(tot) : ''), destaque: ms.length - 1 }), 'Aporte de cada mês')}${
    legG([['a', 'Aplicado'], ['a~', 'A aplicar']].concat(ap > 0 ? [['mut', 'Aporte fixo']] : []))}</div>`;
}

export function niceStep(x) {
  const p = Math.pow(10, Math.floor(Math.log10(x)));
  const f = x / p;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p;
}

// A largura do gráfico é a que o cartão tem, com 200 px no mínimo (antes, 280: a 320 px de tela, o cartão tem uns 262 e o desenho passava da borda)
export function desenharEvolucao() {
  const el = $('#ch-evo');
  if (!el || !CACHE.proj) return;
  const W = Math.max(200, el.clientWidth), H = 236, pr = 10, pt = 22, pb = 26;
  const proj = CACHE.proj.pts;
  const anos = S.ui.gAnos;
  const t0 = proj[0].t;
  let hist = CACHE.hist.filter(p => p.t >= t0 - anos * 365.25 * 86400000);
  if (hist.length > 140) { const passo = Math.ceil(hist.length / 140); hist = hist.filter((_, k) => k % passo === 0 || k === hist.length - 1); }
  const histC = hist.length ? [...hist, { t: t0, v: proj[0].valor }] : [];
  const xMin = histC.length ? histC[0].t : t0, xMax = proj[proj.length - 1].t;
  const soBens = !!CACHE.soBens;
  const vals = soBens ? CACHE.bens.map(p => p.v) : [...proj.flatMap(p => [p.valor, p.aplicado, p.real]), ...histC.map(p => p.v), ...(CACHE.bens || []).map(p => p.v)];
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (hi - lo < 1) { hi += 1; lo = Math.max(0, lo - 1); }
  const step = niceStep((hi - lo) / 4);
  const yMin = Math.max(0, Math.floor(lo / step) * step), yMax = Math.ceil(hi / step) * step, escala = marcasG(yMin, yMax, step), pl = margemG(escala);
  const X = t => pl + (t - xMin) / ((xMax - xMin) || 1) * (W - pl - pr);
  const Y = v => pt + (1 - (v - yMin) / ((yMax - yMin) || 1)) * (H - pt - pb);
  const linha = (pts, f) => pts.map((p, k) => `${k ? 'L' : 'M'}${X(p.t).toFixed(1)},${Y(f(p)).toFixed(1)}`).join('');

  let g = '';
  for (const [v, t] of escala) {
    const y = Y(v).toFixed(1);
    g = juntar(g, svg`<line class="grid" x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${(+y + 4).toFixed(1)}" text-anchor="end">${t}</text>`);
  }
  // eixo x
  const marcas = [];
  const span = (xMax - xMin) / (365.25 * 86400000);
  if (span <= 2.5) {
    const passoM = span <= 1.3 ? 3 : 6;
    let d = new Date(xMin); d.setDate(1); d.setMonth(Math.ceil(d.getMonth() / passoM) * passoM);
    while (d.getTime() <= xMax) { if (d.getTime() >= xMin) marcas.push({ t: d.getTime(), txt: fMesAno(d) }); d = addMeses(d, passoM); }
  } else {
    const passoA = span <= 7 ? 1 : Math.ceil(span / 6);
    for (let a = new Date(xMin).getFullYear() + 1; a <= new Date(xMax).getFullYear(); a += passoA) marcas.push({ t: new Date(a, 0, 1).getTime(), txt: String(a) });
  }
  for (const m of marcas) {
    const x = X(m.t);
    if (x < pl + 14 || x > W - 18) continue;
    g = juntar(g, svg`<text x="${x.toFixed(1)}" y="${H - 6}" text-anchor="middle">${m.txt}</text>`);
  }
  const xh = X(t0).toFixed(1);
  g = juntar(g, histC.length ? svg`<line class="hoje" x1="${xh}" x2="${xh}" y1="${pt - 8}" y2="${H - pb}"/><text x="${xh}" y="${pt - 11}" text-anchor="middle">hoje</text>` : '');
  // área do rendimento (entre aplicado e projetado)
  if (!soBens) {
    const area = linha(proj, p => p.valor) + proj.toReversed().map(p => `L${X(p.t).toFixed(1)},${Y(p.aplicado).toFixed(1)}`).join('') + 'Z';
    g = juntar(g, svg`<path class="a-proj" d="${area}"/>`);
    g = juntar(g, svg`<path class="l-apl" d="${linha(proj, p => p.aplicado)}"/>`);
    g = juntar(g, svg`<path class="l-real" d="${linha(proj, p => p.real)}"/>`);
    g = juntar(g, histC.length ? svg`<path class="l-hist" d="${linha(histC, p => p.v)}"/>` : '');
    g = juntar(g, svg`<path class="l-proj" d="${linha(proj, p => p.valor)}"/>`);
  }
  g = juntar(g, CACHE.bens ? svg`<path class="l-bens${soBens ? ' so' : ''}" d="${linha(CACHE.bens, p => p.v)}"/>` : '');
  const ult = proj[proj.length - 1], bU = CACHE.bens ? CACHE.bens[CACHE.bens.length - 1] : null;
  if (soBens) g = juntar(g, svg`<circle class="pt" cx="${X(bU.t).toFixed(1)}" cy="${Y(bU.v).toFixed(1)}" r="4.5" fill="var(--c4)"/><circle class="pt" cx="${X(CACHE.bens[0].t).toFixed(1)}" cy="${Y(CACHE.bens[0].v).toFixed(1)}" r="4.5" fill="var(--c4)"/>`);
  else {
    g = juntar(g, svg`<circle class="pt" cx="${X(ult.t).toFixed(1)}" cy="${Y(ult.valor).toFixed(1)}" r="4.5" fill="var(--accent)"/>`);
    g = juntar(g, svg`<circle class="pt" cx="${xh}" cy="${Y(proj[0].valor).toFixed(1)}" r="4.5" fill="var(--accent)"/>`);
  }
  // para o leitor de tela: o registrado no começo, o de hoje e a projeção de cada ano
  const anual = (soBens ? CACHE.bens.map(p => [p.t, p.v]) : proj.map(p => [p.t, p.valor])).filter((_, k, l) => k && (k % 12 === 0 || k === l.length - 1));
  const falas = [...(histC.length > 1 && !soBens ? [[histC[0].t, histC[0].v]] : []), [t0, soBens ? CACHE.bens[0].v : proj[0].valor], ...anual].map(([t, v]) => `${t === t0 ? 'hoje' : fMesAno(new Date(t))}, ${brl(v, 0)}`);
  el.setAttribute('aria-label', `${soBens ? 'O valor dos bens' : 'O dinheiro, registrado e projetado'}: ${falas.join('; ')}`);
  g = juntar(g, svg`<g id="cross" style="display:none"><line class="cross" y1="${pt}" y2="${H - pb}"/></g>`);

  desenhar(keyed({}, html`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg><div class="tip" style="display:none"></div>`), el);  // de novo a cada vez: a dica fecha

  // camada de toque: cruz + dica
  const quadros = [
    ...hist.map(p => ({ t: p.t, hist: p.v })),
    ...proj.map(p => ({ t: p.t, p })),
  ].sort((a, b) => a.t - b.t);
  const chart = $('svg', el), tip = $('.tip', el), cross = $('#cross', el);
  const mostrar = ev => {
    const r = chart.getBoundingClientRect();
    const x = (ev.clientX - r.left) * (W / (r.width || W));
    const t = xMin + (x - pl) / (W - pl - pr) * (xMax - xMin);
    let q = quadros[0];
    for (const c of quadros) if (Math.abs(c.t - t) < Math.abs(q.t - t)) q = c;
    const qx = X(q.t);
    cross.style.display = '';
    $('line', cross).setAttribute('x1', qx); $('line', cross).setAttribute('x2', qx);
    $$('circle.mk', cross).forEach(c => c.remove());
    const bq = q.p && CACHE.bens ? bensEm(q.p.m) : null;
    const pontos = q.p ? [...(soBens ? [] : [[q.p.valor, 'var(--accent)'], [q.p.aplicado, 'var(--c0)'], [q.p.real, 'var(--c2)']]), ...(bq != null ? [[bq, 'var(--c4)']] : [])] : [[q.hist, 'var(--accent)']];
    for (const [v, c] of pontos) {
      const ci = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      ci.setAttribute('class', 'pt mk'); ci.setAttribute('cx', qx); ci.setAttribute('cy', Y(v)); ci.setAttribute('r', 4.5); ci.setAttribute('fill', c);
      cross.appendChild(ci);
    }
    tip.textContent = '';
    const dt = new Date(q.t);
    const cab = document.createElement('div'); cab.className = 't-d';
    cab.textContent = q.p ? (q.p.m === 0 ? 'Hoje' : `${fMesAno(dt)} · projetado`) : `${fData(dt)} · registrado`;
    tip.appendChild(cab);
    const linhas = q.p
      ? [...(soBens ? [] : [[q.p.valor, 'Projetado', 'var(--accent)', true], [q.p.aplicado, 'Valor investido', 'var(--c0)'], [q.p.real, 'Em dinheiro de hoje', 'var(--c2)']]), ...(bq != null ? [[bq, 'Bens', 'var(--c4)']] : [])]
      : [[q.hist, 'Registrado', 'var(--accent)']];
    for (const [v, n, c, tr] of linhas) {
      const row = document.createElement('div'); row.className = 't-r';
      const k = document.createElement('i'); k.className = 'k' + (tr ? ' tr' : ''); k.style.setProperty('--kc', c);
      const b = document.createElement('b'); b.textContent = brl(v, 0);
      const s = document.createElement('span'); s.textContent = n;
      row.append(k, b, s); tip.appendChild(row);
    }
    tip.style.display = '';
    const tw = tip.offsetWidth;
    tip.style.left = Math.min(Math.max(0, qx > W / 2 ? qx - tw - 12 : qx + 12), W - tw) + 'px';
  };
  const esconder = () => { tip.style.display = 'none'; cross.style.display = 'none'; };
  el.onpointerdown = mostrar;
  el.onpointermove = mostrar;
  el.onpointerleave = esconder;
}

// A cor de cada tipo é a do lugar dele aqui (--c1, --c2…), para nenhum mudar de cor quando entra outro; fora daqui, a cinza (--c0)
const TYPE_COLORS = ['cdb', 'lci', 'tesouro', 'poupanca', 'caixinha', 'fundo', 'acoes', 'ouro', 'fii'];
function grupos(lista, agrup) {
  const ps = pessoas();
  const m = new Map();
  for (const i of lista) {
    let k, nome, cor;
    if (agrup === 'banco') { const b = bancoDe(i.banco); k = i.banco || '-'; nome = b?.nome || 'Sem banco'; cor = corOk(b?.cor) || 'var(--c0)'; }
    else if (agrup === 'dono') { k = dono(i); nome = k === 'Meu' ? 'Seu' : k; cor = k === 'Meu' ? 'var(--accent)' : corDaPessoa(k) || `var(--c${(ps.indexOf(k) % 7) + 2})`; }
    else if (agrup === 'tipo') { k = i.tipo || 'outro'; nome = tipoDe(i.tipo).nome; cor = `var(--c${TYPE_COLORS.indexOf(k) + 1})`; }
    else { k = i.liquidez === 'diaria' ? 'diaria' : 'venc'; nome = k === 'diaria' ? 'Liquidez diária' : 'Só no vencimento'; cor = k === 'diaria' ? 'var(--c1)' : 'var(--c2)'; }
    const g = m.get(k) || { k, nome, cor, v: 0, n: 0, mes: 0, perde: 0 };
    const v = valorHoje(i);
    g.v += v; g.n++; g.mes += rendeMes(v, taxaAnual(i)); g.perde += perdeMesInv(i, v);
    m.set(k, g);
  }
  return [...m.values()].sort((a, b) => b.v - a.v);
}

export function grafComposicao(lista) {
  const u = S.ui;
  const gs = grupos(lista, u.gAgrup);
  if (comBensG()) { gs.push({ k: '_bens', nome: 'Bens da casa', cor: 'var(--c4)', v: S.bens.hoje, n: S.bens.n, mes: 0, bens: true }); gs.sort((a, b) => b.v - a.v); }
  const total = gs.reduce((s, g) => s + g.v, 0) || 1;
  const sel = gs.find(g => g.k === u.gSel);
  const opts = [['banco', 'Banco'], ['dono', 'De quem'], ['tipo', 'Tipo'], ['liq', 'Liquidez']];
  // O Agrupar por da família. O Agrupar por no cartão do alto das listas, como o Horizonte da Evolução
  const agr = agruparHtml('divisao', opts.map(([k, n]) => [k, n, { banco: 'bank', dono: 'user', tipo: 'layers', liq: 'clock' }[k]]), u.gAgrup, k => ({ 'data-a': 'g', 'data-k': 'gAgrup', 'data-v': k }));
  let page = juntar(agr ? html`<div class="card alto-lista">${agr}</div>` : '');
  page = juntar(page, html`<div class="graf-card inv-graf">
    <div class="stat-duo no-graf"><div><span>Total</span><b>${brl(total, 0)}</b></div><div><span>Rende por mês</span><b>${brl(gs.reduce((s, g) => s + g.mes, 0), 0)}</b></div></div>
    <div class="pilha-cap">${sel ? html`<b>${sel.nome}</b> · ${brl(sel.v, 0)} · ${pct1(sel.v / total * 100)}%` : ''}</div>
    <div class="pilha" role="img" aria-label="Divisão do dinheiro por ${opts.find(o => o[0] === u.gAgrup)[1].toLowerCase()}">
      ${gs.map(g => html`<i data-a="g" data-k="gSel" data-v="${g.k}" style="--c:${g.cor};flex:${g.v / total} 1 0"></i>`)}</div>
    <div class="comp-lista">${gs.map(g => html`<div class="comp${u.gSel === g.k ? ' on' : ''}" data-a="g" data-k="gSel" data-v="${g.k}" style="--c:${g.cor}">
      <span class="sq"></span><div class="nm"><b>${g.nome}</b><span class="sub">${g.bens ? `${plural(g.n, 'item', 'itens')} · ${varAno(S.bens.perde_ano)}` : `${plural(g.n, 'investimento', 'investimentos')} · ${g.perde > g.mes ? `perde ≈ ${brl(g.perde - g.mes, 0)}/mês` : `≈ ${brl(g.mes, 0)}/mês`}`}</span></div>
      <div class="vl">${brl(g.v, 0)}<small>${pct1(g.v / total * 100)}%</small></div>
      <div class="barra"><i style="width:${(g.v / gs[0].v * 100).toFixed(1)}%"></i></div></div>`)}</div>
  </div>`);
  return juntar(page, u.gAgrup === 'liq' ? grafVencimentos(lista) : '');
}

// Divisão › Liquidez: quando o dinheiro libera. Por ano, a coluna Imediato (liquidez diária, sem vencimento ou já vencido) e
// cada ano com vencimento; por mês, os meses com vencimento de um ano (e o Imediato antes, no primeiro ano). O valor é o de hoje; embaixo, os investimentos (os imediatos e depois
// em ordem de data). Tocar numa coluna mostra o valor dela e só os investimentos dela; tocar de novo desmarca. Bens ficam de fora.
function grafVencimentos(lista) {
  const u = S.ui, esteAno = String(hoje().getFullYear()), h = iso(hoje());
  const todos = lista.filter(i => i.tipo !== 'bens').map(i => {
    const d = pData(i.vencimento), dia = d ? iso(d) : '';
    return { i, d, v: valorHoje(i), passou: !!d && dia < h, venceHoje: dia === h, imed: i.liquidez === 'diaria' || !d || dia <= h, ano: dia.slice(0, 4), ym: dia.slice(0, 7) };
  });
  const imed = todos.filter(x => x.imed).sort((a, b) => (b.passou - a.passou) || (a.passou ? a.d - b.d : b.v - a.v));
  const itens = todos.filter(x => !x.imed).sort((a, b) => a.d - b.d || b.v - a.v);
  if (!itens.length) return '';
  const anos = [...new Set(itens.map(x => x.ano))], proximo = anos[0];
  const ano = u.gVenc ? (anos.includes(u.gVenc) ? u.gVenc : proximo) : '';
  // por mês, só os meses com vencimento; o Imediato vem antes do primeiro ano (por ano e no Por mês dele), porque é agora
  const comImed = imed.length > 0 && (!ano || ano === proximo);
  const cols = (comImed ? [{ k: 'imediato', rot: 'Imediato', nome: 'Imediato', l: imed }] : [])
    .concat(ano ? [...new Set(itens.filter(x => x.ano === ano).map(x => x.ym))].map(ym => ({ k: ym, rot: MESES[+ym.slice(5) - 1], nome: maiuscula(nomeMes(ym)), l: itens.filter(x => x.ym === ym) }))
      : anos.map(a => ({ k: a, rot: a, nome: a, l: itens.filter(x => x.ano === a) })))
    .map(c => Object.assign(c, { v: c.l.reduce((s, x) => s + x.v, 0) }));
  const denso = cols.length > 8; // muitas colunas: sem o valor em cima, colunas mais juntas e, por ano, o ano com dois números (’27)
  if (denso && !ano) cols.forEach(c => { if (c.k !== 'imediato') c.rot = '’' + c.k.slice(2); });
  const sel = cols.find(c => c.k === u.gVencSel && c.l.length);
  const max = Math.max(1, ...cols.map(c => c.v));
  const mostra = sel ? sel.l : ano ? itens.filter(x => x.ano === ano) : imed.concat(itens);
  const k = anos.indexOf(ano), antes = anos[k - 1], depois = k >= 0 ? anos[k + 1] : undefined;
  const passo = (v, txt, n) => html`<button class="icbtn" data-a="g-venc" data-k="ano" data-v="${v || ''}" aria-label="${txt}" ?disabled=${!v}>${ic(n < 0 ? 'chevL' : 'chev')}</button>`;
  // a coluna Imediato com espaço para o nome; as outras dividem o resto (o gráfico e o eixo com as mesmas colunas)
  const tpl = comImed && cols.length > 1 ? { style: `--cols:${cols.length - 1}` } : null;
  const quando = x => x.passou ? `venceu ${fData(x.d)}` : x.venceHoje ? 'vence hoje' : !x.imed ? `vence ${fData(x.d)}` : x.i.liquidez === 'diaria' ? 'liquidez diária' : 'sem vencimento';
  return html`<div class="graf-card venc-card"><h3 class="g-tit">${rotIc('calendar')}<span>Vencimentos</span></h3>
    <div class="chips c2"><button class="chip${ano ? '' : ' on'}" data-a="g-venc" data-k="ano" data-v="">${ic('calendar', 'ic-s')}Por ano</button>
      <button class="chip${ano ? ' on' : ''}" data-a="g-venc" data-k="ano" data-v="${ano || (sel && sel.k !== 'imediato' ? sel.k : proximo)}">${ic('calendar-days', 'ic-s')}Por mês</button></div>
    ${ano ? html`<div class="mes-nav venc-nav">${passo(antes, 'Ano anterior com vencimento', -1)}<div class="mes-nome">${ano}</div>${passo(depois, 'Próximo ano com vencimento', 1)}</div>` : ''}
    <div class="venc-cap" aria-live="polite"><b>${sel ? sel.nome : ano || 'Todos'}</b> · ${brl(mostra.reduce((s, x) => s + x.v, 0), 0)} · ${plural(mostra.length, 'investimento', 'investimentos')}</div>
    <div class="venc-chart${denso ? ' denso' : ''}${sel ? ' sel' : ''}" role="group" aria-label="Vencimentos por ${ano ? 'mês de ' + ano : 'ano'}" ${attrs(tpl)}>${cols.map(c =>
      html`<button class="venc-bar" data-a="g-venc" data-k="sel" data-v="${c.k}" aria-pressed="${c === sel}" aria-label="${c.nome}: ${brl(c.v, 0)}, ${plural(c.l.length, 'investimento', 'investimentos')}">${denso ? '' : html`<small>${compacto(c.v)}</small>`}<i style="height:${Math.max(3, Math.round(c.v / max * (denso ? 96 : 80)))}%"></i></button>`)}</div>
    <div class="venc-eixo${denso ? ' denso' : ''}" aria-hidden="true" ${attrs(tpl)}>${cols.map(c => html`<span class=${c.k === (ano ? h.slice(0, 7) : esteAno) ? 'hoje' : nothing}>${c.rot}</span>`)}</div>
    <div class="venc-lista">${mostra.map(x => { const b = bancoDe(x.i.banco); return html`<button class="venc-it" data-a="inv" data-id="${x.i.id}" style="--c:${corOk(b?.cor) || 'var(--c0)'}">
      <span class="sq"></span><span class="nm"><b>${x.i.nome}</b><span class="sub">${bancoDoInvest(x.i) || 'Sem banco'} · ${tipoDe(x.i.tipo).nome}</span></span>
      <span class="vl">${brl(x.v, 0)}<small class=${x.passou ? 'alerta' : nothing}>${quando(x)}</small></span></button>`; })}</div>
  </div>`;
}
