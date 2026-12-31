/* Os Gráficos. */
import { numberValue } from "../components/number-choice.js";
import { MISSING, whenToReturn } from "../api/server.js";
import { aiUsageCardG } from "../components/ai-usage.js";
import { ic } from "../components/date-field.js";
import { header } from "../components/header.js";
import { addAttrs } from "../components/nav.js";
import { noAccent } from "../components/photos.js";
import { MORE_SCREENS, moreSection, labelIc } from "../components/search.js";
import { openSheet } from "../components/sheet.js";
import { $ } from "../core/constants.js";
import { render } from "../core/render.js";
import { api, persist } from "../core/save.js";
import { S } from "../core/state.js";
import { LONG_MONTHS, addYm, activeIn, catOf, withDiscounts, compToday, compYm, accounts, cashDate, isContribution, isReversal, isRec, done, entriesBetween, capitalize, memo, accountName, monthName, instance, monthSummary, cashBalance, expectedBalance, noNegative, hasBox } from "../helpers/cash-math.js";
import { outsideBrl, MONTHS, NF0, brl, compact, colorOk, today, iso, pct, plural, wasLeft } from "../helpers/format.js";
import { todayValue } from "../helpers/investments-math.js";
import { cardsChart, moveChart, chartsSortOrder } from "../shared/card-order.js";
import { attrs, html, intercalar, doMerge, keyed, nothing, chunks, svg } from "../shared/lit.js";
import { isSubscription } from "./benefits-reader.js";
import { monthCash, flowBody, balanceBody, cashSec, variationSentence, pastCashFlow, cashFlowDateRanges, flowSeries } from "./cash-flow.js";
import { filtersHtml } from "./cash.js";
import { round2 } from "./entry-form-parts.js";
import { negativeCashLine } from "./home.js";
import { noAssetsNotice, assetsOn } from "./house-goods.js";
import { CACHE, withAssetsG, trendGraph, niceStep } from "./investments-charts.js";
import { chartList } from "./investments.js";
import { missingFin } from "./purchase-simulator.js";
import { loadQuotes, brapiQuotaHtml } from "./quotes-and-passwords.js";
import { REL, REL_GR, REL_OB, relCards, relTab } from "./report.js";
import { hoursState, fmtH, monthHours } from "./salary-hours.js";

/* ---------: a tela Gráficos do Mais (no computador, na barra lateral, acima do Relatório). O Filtros (o período do fluxo e o De quem do patrimônio,
   os mesmos do Caixa › Fluxo e do Investimentos), o Resumo com os números e os gráficos do Caixa e do Investimentos, cada um num cartão que fecha;
   no computador, em linhas de dois. Trocar o filtro desenha a tela de uma vez, sem esperar nada do servidor: nada pisca. */
export const WHO_G = [['todos', 'Todos', 'layers'], ['meus', 'Meus', 'user'], ['terc', 'De terceiros', 'users']];
// As escolhas do De quem, iguais nos Investimentos (com quantos há de cada um) e nos Gráficos, e as do Mostrar do Relatório
export function secWho(current, action, account, options = WHO_G) {
  const sel = (options.find(o => o[0] === current) || options[0])[0];
  return html`<div class="seg report-who">${options.map(([k, n, i]) => html`<button class="${sel === k ? 'on' : ''}" data-a="${action}" data-v="${k}" aria-pressed="${sel === k}">${ic(i, 'ic-s')}<span>${n}</span>${account ? html` <small>${account[k]}</small>` : ''}</button>`)}</div>`;
}
// Cada grupo do Filtros com o nome de um campo (o ícone e o nome, como o Vários de uma vez) e o vão de baixo igual ao dos lados; Também nos
// Investimentos e no Relatório
export const groupFil = (iconName, name, body) => html`<div class="g-filter-g" role="group" aria-label="${name}"><div class="lbl">${ic(iconName, 'ic-s')}${name}</div>${body}</div>`;
// o banco e a pessoa do Filtros do Investimentos não valem aqui (esta tela não os mostra)
function noBankOrPerson(fn) {
  const { banco: bank, pessoa: person } = S.ui;
  S.ui.banco = null; S.ui.pessoa = null;
  try { return fn(); } finally { S.ui.banco = bank; S.ui.pessoa = person; }
}
/* ---------: os gráficos que levam a uma ação, cada um com o seu sinal (ruim, bom ou neutro): a Renda comprometida, O que mais subiu, Quanto sobrou,
   as Horas × previsão e os Cartões. As contas e os desenhos são os do graficos.py (o Relatório › Gráficos e a ferramenta indicadores do CorrerIA): o
   chartsData devolve o mesmo que o dados de lá (os testes conferem). */
export const GF = { subidas: 3, seguidos: 3, meses: 12, mesesHoras: 6, mesesFatura: 6, ranking: 8,
  // as linhas do vermelho e do verde, que a casa escolhe em Opções › Gráficos (o lines do charts_gerencia.py)
  get renda() { return numberValue('renda_max'); }, get cartao() { return numberValue('cartao_max'); }, get subiu() { return [numberValue('subiu_reais'), numberValue('subiu_pct')]; },
  get meta() { return [numberValue('sobra_de'), numberValue('sobra_ate')].sort((a, b) => a - b); } };
export const one1 = v => Math.round(v * 10) / 10;
const MOVE_FIELDS = ['renda', 'descontos', 'aportes', 'gastos', 'fixos', 'parcelas', 'assinaturas'];
// os lançamentos de um mês pela data da compra, com os fixos que faltam lançar (o ocorrencias_mes do calc.py)
function monthInstances(ym) {
  return memo('om:' + ym, () => {
    const f = done(), out = S.d.lancamentos.filter(l => String(l.data || '').slice(0, 7) === ym);
    for (const r of S.d.recorrencias) if (activeIn(r, ym) && !f.has(r.id + '|' + ym)) out.push(instance(r, ym));
    return withDiscounts(out.filter(l => !l.pulado));
  });
}
// Os com a data dentro do mês, também o fixo que o dia útil trouxe do mês vizinho (o ocorrencias_da_data do calc.py)
const instancesOfDate = ym => [-1, 0, 1].flatMap(k => monthInstances(addYm(ym, k))).filter(l => String(l.data || '').slice(0, 7) === ym);
// o gasto que entra no mês contra mês (o conta_no_mes do calc.py): pela data da compra, até um dia
const countsInMonth = (l, ym, until = 31) => {
  const dt = String(l.data || '').slice(0, 10), day = dt.slice(8, 10);
  return dt.slice(0, 7) === ym && /^\d+$/.test(day) && +day <= until && !(l.tipo === 'receita' || l.ajuste || l.aporte || l.vinculo || l.pulado);
};
function expensesCategories(ym, until = 31) {
  const out = {};
  for (const l of instancesOfDate(ym)) if (countsInMonth(l, ym, until)) { const k = l.categoria || ''; out[k] = (out[k] || 0) + (+l.valor || 0); }
  return out;
}
/* o total dos gastos do mês até hoje contra o do mês passado até o mesmo dia, pela conta do O que mais subiu (o expensesCategories). dif
   em reais inteiros, como a frase mostra; sem gasto no mês passado até esse dia, null. O ate_mesmo_dia do calc.py */
export function untilSameDay(h = today()) {
  const month = iso(h).slice(0, 7), before = addYm(month, -1), day = h.getDate();
  const total = ym => round2(Object.values(expensesCategories(ym, day)).reduce((s, v) => s + v, 0));
  const previous = total(before);
  if (previous <= 0) return null;
  const current = total(month), d = current - previous;
  return { dia: day, mes: month, antes: before, atual: current, anterior: previous, dif: Math.sign(d) * Math.floor(Math.abs(d) + 0.5) || 0 };
}
// o que entrou e saiu num mês do caixa: a renda, os descontos na fonte, os aportes e os gastos (fixos, parcelas e assinaturas)
function monthMovement(ym) {
  return memo('mov:' + ym, () => {
    const m = {};
    for (const k of MOVE_FIELDS) m[k] = 0;
    for (const l of entriesBetween(ym, ym)) {
      if (l.ajuste) continue;
      const v = +l.valor || 0;
      if (isReversal(l)) m.gastos -= v;
      else if (isRec(l)) m.renda += v;
      else if (l.desconto) m.descontos += v;
      else if (isContribution(l)) m.aportes += v;
      else { m.gastos += v; if (l.recorrencia) m[isSubscription(l.categoria) ? 'assinaturas' : 'fixos'] += v; else if (l.grupo) m.parcelas += v; }
    }
    [m.renda, m.gastos] = noNegative(m.renda, m.gastos);
    for (const k of MOVE_FIELDS) m[k] = round2(m[k]);
    return m;
  });
}
// do primeiro mês com algum movimento em diante (os meses antes do app não contam)
const withMovement = (itemList, movs) => { const k = itemList.findIndex(x => MOVE_FIELDS.some(c => movs[x.mes][c])); return k < 0 ? [] : itemList.slice(k); };
function incomeG(movs, months) {
  const out = withMovement(months.map(y => {
    const m = movs[y], base = round2(m.renda - m.descontos), comp = round2(m.fixos + m.parcelas + m.assinaturas);
    return { mes: y, renda: base, fixos: m.fixos, parcelas: m.parcelas, assinaturas: m.assinaturas, comprometido: comp, pct: base > 0 ? one1(comp / base * 100) : null };
  }), movs);
  const pcts = out.slice(-(GF.subidas + 1)).map(x => x.pct), current = out.length ? out[out.length - 1].pct : null;
  const goesUp = pcts.length === GF.subidas + 1 && !pcts.includes(null) && pcts.every((p, i) => !i || pcts[i - 1] < p);
  const reason = current !== null && current > GF.renda ? 'passou' : goesUp ? 'subiu' : '';
  return { meses: out, pct: current, sinal: reason ? 'ruim' : 'neutro', motivo: reason, linha: GF.renda };
}
function leftoverG(movs, months) {
  const out = withMovement(months.map(y => {
    const m = movs[y], base = round2(m.renda - m.descontos), wasLeft = round2(base - m.gastos);
    return { mes: y, renda: base, gastos: m.gastos, aportes: m.aportes, sobrou: wasLeft, pct: base > 0 ? one1(wasLeft / base * 100) : null };
  }), movs);
  let followed = 0;
  for (let i = out.length - 1; i >= 0 && out[i].sobrou > 0; i--) followed++;
  const last = out[out.length - 1];
  return { meses: out, pct: last ? last.pct : null, seguidos: followed, sinal: last && last.sobrou < 0 ? 'ruim' : followed >= GF.seguidos ? 'bom' : 'neutro', meta: GF.meta };
}
// a categoria subiu de verdade: pelo menos tantos reais e tantos % a mais que no mês anterior (ou, campo media, que a média de 3 meses)
const roseFrom = (x, field = 'anterior') => { const base = x[field], diff = x.atual - base; return diff >= GF.subiu[0] && (base <= 0 || diff / base * 100 >= GF.subiu[1]); };
const leastRise = () => `${outsideBrl(GF.subiu[0], 0)} e ${pctG(GF.subiu[1])}`;
function roseG(h) {
  const ym = iso(h).slice(0, 7), day = h.getDate(), g = [0, 1, 2, 3].map(k => expensesCategories(addYm(ym, -k), day)), ids = new Set();
  g.forEach(o => Object.keys(o).forEach(k => ids.add(k)));
  const items = [...ids].map(c => {
    const cat = catOf(c) || {};
    return { cat: c, nome: String(cat.nome || '') || 'Sem categoria', cor: colorOk(cat.cor) || '', atual: round2(g[0][c] || 0), anterior: round2(g[1][c] || 0),
      media: round2(((g[1][c] || 0) + (g[2][c] || 0) + (g[3][c] || 0)) / 3) };
  });
  items.sort((a, b) => { const x = noAccent(a.nome), y = noAccent(b.nome); return x < y ? -1 : x > y ? 1 : a.cat < b.cat ? -1 : a.cat > b.cat ? 1 : 0; });
  const isUploading = items.filter(x => roseFrom(x)).length;
  return { mes: ym, dia: day, linha: GF.subiu, itens: items, subindo: isUploading, sinal: isUploading ? 'ruim' : items.length ? 'bom' : 'neutro' };
}
function hoursG(h) {
  const e = hoursState(S.d, h);
  if (!e.pronto) return null;
  const months = [];
  for (let k = GF.mesesHoras - 1; k >= 0; k--) { const y = addYm(e.mes, -k); months.push({ mes: y, horas: y === e.mes ? e.horas : monthHours(y) }); }
  while (months.length > 1 && !months[0].horas) months.shift();
  months[months.length - 1].previsao = e.previsao;
  let diff = e.fonte === 'media' ? round2(e.previsao - e.estimativa) : 0;
  if (Math.abs(diff) < 0.5) diff = 0;
  return { meses: months, estimativa: e.estimativa, valor: e.valor, previsao: e.previsao, fonte: e.fonte, para: e.para, dif_h: diff, dif_valor: round2(diff * e.valor),
    sinal: diff < 0 ? 'ruim' : diff > 0 ? 'bom' : 'neutro' };
}
// o limite usado: as compras do cartão ainda não pagas (as parcelas que vêm também), a conta do sensor da fatura
function cardUsage(cid) {
  let s = 0;
  for (const l of S.d.lancamentos) if (l.conta === cid && l.cartao && !l.pago && !l.pulado && !l.ajuste) s += (isRec(l) ? -1 : 1) * (+l.valor || 0);
  return Math.max(0, round2(s));
}
function cardsG(h) {
  const ym = iso(h).slice(0, 7), months = [], cs = accounts().filter(c => c.cartao), tot = {};
  for (let k = 2 - GF.mesesFatura; k < 2; k++) months.push(addYm(ym, k));
  for (const c of cs) { tot[c.id] = {}; for (const m of months) tot[c.id][m] = 0; }
  for (let y = addYm(months[0], -2); y <= months[months.length - 1]; y = addYm(y, 1)) {
    for (const l of monthInstances(y)) {
      if (!Object.prototype.hasOwnProperty.call(tot, l.conta) || !l.cartao || l.ajuste) continue;
      const k = String(cashDate(l) || '').slice(0, 7);
      if (k in tot[l.conta]) tot[l.conta][k] += (isRec(l) ? -1 : 1) * (+l.valor || 0);
    }
  }
  const out = [];
  for (const c of cs) {
    const lim = round2(+c.limite || 0), used = cardUsage(c.id), fat = months.map(m => ({ mes: m, total: round2(tot[c.id][m]) }));
    if (lim <= 0 && !fat.some(f => f.total)) continue;
    out.push({ id: c.id, nome: accountName(c), limite: Math.max(0, lim), usado: used, pct: lim > 0 ? one1(used / lim * 100) : null, faturas: fat });
  }
  const pcts = out.map(x => x.pct).filter(p => p !== null), worst = pcts.length ? Math.max(...pcts) : null;
  return { cartoes: out, pior: worst, sinal: worst !== null && worst > GF.cartao ? 'ruim' : 'neutro', linha: GF.cartao };
}
function chartsData(h = today()) {
  return memo('graf:' + iso(h), () => {
    const ym = compYm(iso(h)), months = [], movs = {};
    for (let k = GF.meses; k >= 0; k--) months.push(addYm(ym, -k));
    for (const y of months) movs[y] = monthMovement(y);
    return { mes: ym, renda: incomeG(movs, months.slice(1)), sobra: leftoverG(movs, months.slice(0, -1)), subiu: roseG(h), horas: hoursG(h), cartoes: cardsG(h) };
  });
}
// os textos (os texto_* do graficos.py)
export const brlG = (v, c = 0) => brl(v, c);
export const pctG = v => pct(v) + '%';
export const longMonth = ym => LONG_MONTHS[+ym.slice(5, 7) - 1];
export const shortMonth = ym => MONTHS[+ym.slice(5, 7) - 1];
function incomeText(r) {
  const m = r.meses[r.meses.length - 1];
  if (!m || m.pct === null) return '';
  const base = `${brlG(m.comprometido)} de ${brlG(m.renda)} em fixos, parcelas e assinaturas`;
  return r.motivo === 'passou' ? `${base}: passou de ${pctG(GF.renda)} da renda` : r.motivo === 'subiu' ? `${base}: subiu ${GF.subidas} meses seguidos` : base;
}
function leftoverText(s) {
  const m = s.meses[s.meses.length - 1];
  if (!m) return '';
  if (m.sobrou < 0) return `${capitalize(longMonth(m.mes))} fechou no vermelho: faltaram ${brlG(-m.sobrou)}`;
  return `Em ${longMonth(m.mes)}, sobrou ${brlG(m.sobrou)}${m.pct !== null ? ` (${pctG(m.pct)} da renda)` : ''}${s.seguidos >= GF.seguidos ? `; ${s.seguidos} meses seguidos sobrando` : ''}`;
}
function hoursTextG(h) {
  const to = longMonth(h.para);
  if (h.dif_h < 0) return `Previsão de ${fmtH(h.previsao)} h, ${fmtH(-h.dif_h)} h abaixo da estimativa: o salário de ${to} vem ${brlG(-h.dif_valor)} menor`;
  if (h.dif_h > 0) return `Previsão de ${fmtH(h.previsao)} h, ${fmtH(h.dif_h)} h acima da estimativa: o salário de ${to} vem ${brlG(h.dif_valor)} maior`;
  return `Previsão de ${fmtH(h.previsao)} h; você estimou ${fmtH(h.estimativa)} h`;
}
function cardText(c) {
  const x = c.cartoes.filter(y => y.pct !== null).reduce((a, y) => (!a || y.pct > a.pct ? y : a), null);
  return x ? `${x.nome}: ${brlG(x.usado)} de ${brlG(x.limite)}${x.pct > GF.cartao ? `, passou de ${pctG(GF.cartao)}` : ''}` : '';
}
const roseText = (s, field = 'anterior') => s.itens.filter(x => roseFrom(x, field)).sort((a, b) => (b.atual - b[field]) - (a.atual - a[field])).slice(0, 3).map(x => `${x.nome} +${brlG(x.atual - x[field])}`).join(', ');

/* os desenhos (os do graficos.py): uma lista de formas, depois o SVG. Cada gráfico é desenhado depois de ir para a tela, na largura do
   cartão e com a letra sempre de 12 px. A margem da escala é a do número mais largo, e o mês e o número que não cabem são pulados */
const STACK_COLOR = { fixos: '#62B5FF', parcelas: '#FFA23E', assinaturas: '#B99BFF' };
const COLOR_G = { a: 'var(--accent)', ruim: 'var(--danger)', bom: 'var(--good)', mut: 'var(--muted)', linha: 'var(--line)', txt: 'var(--text)' };
const colorG = c => COLOR_G[c] || STACK_COLOR[c] || c;
const FONT_G = 12;
let TEXT_RULER = null;
function measureG(text, strong = false) {
  if (!TEXT_RULER) TEXT_RULER = document.createElement('canvas').getContext('2d');
  TEXT_RULER.font = `${strong ? 700 : 500} ${FONT_G}px ${getComputedStyle(document.body).fontFamily}`;
  return TEXT_RULER.measureText(text).width;
}
const cutG = (t, wid) => { t = String(t); if (measureG(t) <= wid) return t; while (t && measureG(t + '…') > wid) t = t.slice(0, -1); return t.trimEnd() + '…'; };
// de quantos em quantos os textos cabem lado a lado, cada um num vão (1: todos)
export const jumpG = (texts, gap) => Math.max(1, Math.ceil((Math.max(0, ...texts.filter(Boolean).map(t => measureG(t, true))) + 4) / gap));
// a margem da escala: a do número mais largo ([valor, texto]; o da referência também), com o espaço até o gráfico
export const marginG = (brands, ref = '') => Math.ceil(Math.max(measureG(ref, true), ...brands.map(m => measureG(m[1])))) + 8;
export const brandsG = (src, until, st, fmt = axis) => Array.from({ length: Math.round((until - src) / st) + 1 }, (_, k) => [src + k * st, fmt(src + k * st, st)]);
// o número da escala, com as casas que o passo pede (de 2,5 em 2,5: «2,5», e não «2»), para ser o valor da linha
const UNITS = [[1e9, ' bi'], [1e6, ' mi'], [1e3, ' mil'], [1, '']];
const NFE = [0, 1, 2, 3].map(c => new Intl.NumberFormat('pt-BR', { maximumFractionDigits: c }));
function axisG(v, st) {
  const a = Math.abs(v), [u, name] = UNITS.find(x => a >= x[0] - 1e-6) || UNITS[3], x = st / u;
  const homes = [0, 1, 2].findIndex(c => Math.abs(x * 10 ** c - Math.round(x * 10 ** c)) < 1e-6);
  return (v < -1e-9 ? '−' : '') + NFE[homes < 0 ? 3 : homes].format(a / u) + name;
}
const axis = (v, st) => S.oculto ? '•••' : axisG(v, st);
const axisPct = (v, st) => axisG(v, st) + '%';
const axisH = (v, st) => axisG(v, st) + ' h';
// o que o leitor de tela lê de um desenho: cada mês com o número dele («nov, R$ 1.200; dez, R$ 900»); partes: o nome de cada pedaço da barra
const sayG = (v, axis) => axis === axisPct ? pct(one1(v)) + '%' : axis === axisH ? axisG(v, 0.1) + ' h' : brl(v, 0);
const numbersG = (labels, values, axis) => labels.map((r, i) => values[i] === null ? '' : `${r}, ${sayG(values[i], axis)}`).filter(Boolean).join('; ');
const stacksG = (labels, batteries, axis, parts) => labels.map((r, i) => `${r}, ${sayG(batteries[i].reduce((s, x) => s + x[0], 0), axis)}`
  + (parts ? ` (${batteries[i].map((x, k) => x[0] > 0 ? `${parts[k]} ${sayG(x[0], axis)}` : '').filter(Boolean).join(', ')})` : '')).join('; ').replaceAll(' ()', '');
export const barsG = (labels, batteries, o = {}) => W => {
  const H = o.H || 170, pr = 6, pt = 16, pb = 20, n = Math.max(1, labels.length), f = [], ref = o.ref;
  const mx = Math.max(...batteries.map(p => p.reduce((s, x) => s + x[0], 0)), ref ? ref[0] : 0, 1), st = niceStep(mx / 3), topEdge = Math.ceil(mx / st) * st;
  const y = v => pt + (1 - v / topEdge) * (H - pt - pb), brands = brandsG(0, topEdge, st, o.eixo), pl = marginG(brands, ref ? ref[1] : '');
  for (const [v, t] of brands) {
    f.push(['lin', pl, y(v), W - pr, y(v), 'linha', 1, false]);
    if (!ref || Math.abs(y(v) - y(ref[0])) >= FONT_G) f.push(['txt', pl - 6, y(v) + 4, t, FONT_G, 'mut', 'direita', false]);  // o número que encostaria no da referência sai
  }
  const strip = (W - pl - pr) / n, bw = Math.min(22, strip * 0.62), sums = [];
  batteries.forEach((p, i) => {
    const x = pl + i * strip + (strip - bw) / 2;
    let acc = 0;
    for (const [val, color] of p) {
      if (val <= 0) continue;
      const y0 = y(acc + val), y1 = y(acc), prev = color.endsWith('~');  // a cor com ~ no fim: a parte prevista, mais clara
      f.push(['ret', x, y0, bw, Math.max(0.5, y1 - y0), prev ? color.slice(0, -1) : color, 0, (o.tracejar || []).includes(i) || prev ? 0.45 : 1]);
      acc += val;
    }
    sums.push(acc);
  });
  if (ref) { f.push(['lin', pl, y(ref[0]), W - pr, y(ref[0]), ref[2], 1.4, true]); f.push(['txt', pl - 6, y(ref[0]) + 4, ref[1], FONT_G, ref[2], 'direita', true]); }
  const top = o.topo || [], end = o.destaque === undefined ? n - 1 : o.destaque, sm = jumpG(labels, strip), stp = jumpG(top, strip);
  labels.forEach((r, i) => {
    const xc = pl + (i + 0.5) * strip;
    if (top[i] && (i - end) % stp === 0) f.push(['txt', xc, y(sums[i]) - 4, top[i], FONT_G, 'txt', 'centro', true, true]);  // com o fundo do cartão atrás, para a linha não cortar o número
    if ((i - end) % sm === 0) f.push(['txt', xc, H - 6, r, FONT_G, i === o.destaque ? 'txt' : 'mut', 'centro', i === o.destaque]);
  });
  return { w: W, h: H, formas: f, numbers: stacksG(labels, batteries, o.eixo, o.partes) };
};
// a barra para a direita quando subiu (vermelha, a que conta no sinal; cinza, a que subiu pouco) e para a esquerda (verde) quando caiu
const divergingG = (items, field) => W => {
  const lh = 24, pt = 4, H = pt + lh * Math.max(1, items.length) + 4, diffs = items.map(i => i.atual - i[field]);
  const soMuch = diffs.map(v => (v > 0 ? '+' : v < 0 ? '−' : '') + brl(Math.abs(v), 0));
  const x0 = Math.min(Math.max(...items.map(i => measureG(i.nome))), W * 0.4) + 12, x1 = W - Math.max(...soMuch.map(t => measureG(t, true))) - 12;
  const middle = (x0 + x1) / 2, mx = Math.max(...diffs.map(Math.abs), 1), f = [['lin', middle, pt, middle, H - 4, 'linha', 1, false]];
  items.forEach((i, k) => {
    const diff = diffs[k], yc = pt + k * lh + lh / 2, w = (x1 - x0) / 2 * Math.abs(diff) / mx, color = diff < 0 ? 'bom' : roseFrom(i, field) ? 'ruim' : 'mut';
    f.push(['txt', 0, yc + 4, cutG(i.nome, x0 - 8), FONT_G, 'txt', 'esquerda', false]);
    if (w >= 0.5) f.push(['ret', diff > 0 ? middle : middle - w, yc - 6, w, 12, color, 3, 1]);
    f.push(['txt', W, yc + 4, soMuch[k], FONT_G, color, 'direita', true]);
  });
  return { w: W, h: H, formas: f, numbers: items.map((i, k) => `${i.nome}, ${soMuch[k]}`).join('; ') };
};
const rowG = (labels, values, o = {}) => W => {
  const H = o.H || 170, band = o.faixa, pr = 8, pt = 12, pb = 20, n = Math.max(1, labels.length), f = [];
  const vs = values.filter(v => v !== null);
  let lo = Math.min(...vs, 0, band ? band[0] : 0), hi = Math.max(...vs, band ? band[1] : 1, 1);
  const st = niceStep((hi - lo) / 3 || 1);
  lo = Math.floor(lo / st) * st; hi = Math.ceil(hi / st) * st;
  const brands = brandsG(lo, hi, st, o.eixo || axisPct), pl = marginG(brands);
  const y = v => pt + (1 - (v - lo) / ((hi - lo) || 1)) * (H - pt - pb), x = i => pl + (i + 0.5) * (W - pl - pr) / n;
  if (band) f.push(['ret', pl, y(band[1]), W - pl - pr, y(band[0]) - y(band[1]), 'bom', 0, 0.14]);
  for (const [v, t] of brands) {
    const zero = Math.abs(v) < 1e-9;
    f.push(['lin', pl, y(v), W - pr, y(v), zero ? 'mut' : 'linha', zero ? 1.2 : 1, false]);
    f.push(['txt', pl - 6, y(v) + 4, t, FONT_G, 'mut', 'direita', false]);
  }
  let excerpt = [];
  values.concat([null]).forEach((val, i) => {
    if (val === null) { if (excerpt.length > 1) f.push(['cam', excerpt, 'a', 2]); excerpt = []; } else excerpt.push([x(i), y(val)]);
  });
  values.forEach((val, i) => { if (val !== null) f.push(['cir', x(i), y(val), 3.6, (o.cores || {})[i] || 'a']); });
  const sm = jumpG(labels, (W - pl - pr) / n);
  labels.forEach((r, i) => { if ((i - n + 1) % sm === 0) f.push(['txt', x(i), H - 6, r, FONT_G, 'mut', 'centro', false]); });
  return { w: W, h: H, formas: f, numbers: numbersG(labels, values, o.eixo || axisPct) };
};
function ringG(p, color) {
  const radius = 26, esp = 7, c = radius + esp, f = [['anel', c, c, radius, esp, 100, 'linha']];
  if (p) f.push(['anel', c, c, radius, esp, Math.min(100, p), color]);
  f.push(['txt', c, c + 5, pct(one1(p || 0)) + '%', 13, 'txt', 'centro', true]);
  return { w: 2 * c, h: 2 * c, formas: f };
}
const n1 = v => Math.round(v * 10) / 10;
// o lugar de um gráfico na página; o drawCharts o desenha na largura do cartão (o anel tem o tamanho dele)
export const DRAWINGS = new Map();
export function svgG(drawing, label, cls = '') {
  if (typeof drawing !== 'function') return svgOf(drawing, label, cls);
  const k = 'g' + DRAWINGS.size;
  DRAWINGS.set(k, () => svgOf(drawing(Math.max(200, $(`[data-des="${k}"]`).clientWidth)), label, cls));
  return html`<div class="g-des" data-des="${k}"></div>`;
}
function svgOf(g, label, cls = '') {
  const p = [];
  for (const s of g.formas) {
    const k = s[0];
    if (k === 'lin') p.push(svg`<line x1="${n1(s[1])}" y1="${n1(s[2])}" x2="${n1(s[3])}" y2="${n1(s[4])}" stroke="${colorG(s[5])}" stroke-width="${s[6]}" stroke-dasharray=${s[7] ? '5 4' : nothing}/>`);
    else if (k === 'txt') p.push(svg`<text x="${n1(s[1])}" y="${n1(s[2])}" font-size="${s[4]}" fill="${colorG(s[5])}" text-anchor="${{ esquerda: 'start', centro: 'middle', direita: 'end' }[s[6]]}" font-weight=${s[7] ? '700' : nothing} stroke=${s[8] ? 'var(--card)' : nothing} stroke-width=${s[8] ? '4' : nothing} stroke-linejoin=${s[8] ? 'round' : nothing} paint-order=${s[8] ? 'stroke' : nothing}>${String(s[3])}</text>`);
    else if (k === 'ret') p.push(svg`<rect x="${n1(s[1])}" y="${n1(s[2])}" width="${n1(s[3])}" height="${n1(s[4])}" rx="${s[6]}" fill="${colorG(s[5])}" opacity=${s[7] !== 1 ? s[7] : nothing}/>`);
    else if (k === 'cam') p.push(svg`<polyline points="${s[1].map(([a, b]) => `${n1(a)},${n1(b)}`).join(' ')}" fill="none" stroke="${colorG(s[2])}" stroke-width="${s[3]}" stroke-linejoin="round" stroke-linecap="round"/>`);
    else if (k === 'cir') p.push(svg`<circle cx="${n1(s[1])}" cy="${n1(s[2])}" r="${s[3]}" fill="${colorG(s[4])}"/>`);
    else if (k === 'anel') {
      const [, cx, cy, r, e, pc, color] = s, comp = 2 * Math.PI * r;
      p.push(svg`<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${colorG(color)}" stroke-width="${e}" stroke-dasharray=${pc < 100 ? `${(comp * pc / 100).toFixed(2)} ${comp.toFixed(2)}` : nothing} stroke-linecap=${pc < 100 ? 'round' : nothing} transform=${pc < 100 ? `rotate(-90 ${cx} ${cy})` : nothing}/>`);
    }
  }
  return html`<svg class="g-svg${cls ? ' ' + cls : ''}" viewBox="0 0 ${g.w} ${Math.round(g.h)}" role="img" aria-label="${g.numbers ? `${label}: ${g.numbers}` : label}">${p}</svg>`;
}
export const legendG = items => html`<div class="leg">${items.map(([c, t]) => html`<span><i class="sw-q" style="--kc:${c.endsWith('~') ? `color-mix(in srgb, ${colorG(c.slice(0, -1))} 45%, transparent)` : colorG(c)}"></i>${t}</span>`)}</div>`;
export const signalTone = s => s === 'ruim' ? 'missing' : s === 'bom' ? 'bom' : '';
const bodyG = (signal, text, inner, note) => html`<div class="chart-card g-new">${text ? html`<p class="g-txt${signal === 'ruim' || signal === 'bom' ? ' ' + signal : ''}">${text}</p>` : ''}${inner}</div>${note ? html`<p class="note-text">${note}</p>` : ''}`;
export const emptyG = t => html`<div class="empty-text g-no-data">${t}</div>`;
// as seções novas dos Gráficos (a ordem do Relatório › Gráficos)
function chartSections() {
  const g = chartsData();
  const h = {};  // Um cartão por id (a Ordem dos cartões)
  const r = g.renda, ms = r.meses;
  h.renda = cashSec('renda', 'percent', 'Renda comprometida', bodyG(r.sinal, incomeText(r), ms.filter(x => x.pct !== null).length < 2 ? emptyG('O gráfico aparece depois de 2 meses de renda.')
    : chunks([svgG(barsG(ms.map(x => shortMonth(x.mes)), ms.map(x => x.renda > 0 ? [[x.fixos / x.renda * 100, 'fixos'], [x.parcelas / x.renda * 100, 'parcelas'], [x.assinaturas / x.renda * 100, 'assinaturas']] : []),
      { eixo: axisPct, partes: ['fixos', 'parcelas', 'assinaturas'], ref: [GF.renda, pctG(GF.renda), 'ruim'], topo: ms.map(x => x.pct !== null ? NF0.format(x.pct) + '%' : ''), destaque: ms.length - 1 }), 'Renda comprometida por mês'), legendG([['fixos', 'Fixos'], ['parcelas', 'Parcelas'], ['assinaturas', 'Assinaturas']])]),
  `Da renda de cada mês (menos os descontos na fonte). Vermelho: passou de ${pctG(GF.renda)} ou subiu ${GF.subidas} meses seguidos.`), signalTone(r.sinal), false, 'g-');
  h.subiu = sectionMovedUp(g.subiu, 'anterior');
  h.subiu3 = sectionMovedUp(g.subiu, 'media');
  const s = g.sobra, ss = s.meses, sec = s.seguidos >= GF.seguidos ? ss.length - s.seguidos : ss.length, colors = {};
  ss.forEach((x, i) => { colors[i] = x.sobrou < 0 ? 'ruim' : i >= sec ? 'bom' : 'a'; });
  h.sobra = cashSec('sobra', 'wallet', 'Quanto sobrou', bodyG(s.sinal, leftoverText(s), ss.filter(x => x.pct !== null).length < 2 ? emptyG('O gráfico aparece depois de 2 meses fechados.')
    : chunks([svgG(rowG(ss.map(x => shortMonth(x.mes)), ss.map(x => x.pct), { faixa: GF.meta, cores: colors }), 'Quanto sobrou da renda por mês'), legendG([['a', 'Da renda'], ['bom', `Meta: ${pctG(GF.meta[0])} a ${pctG(GF.meta[1])}`]])]),
  'Os meses fechados: a renda menos os gastos (os aportes contam como sobra).'), signalTone(s.sinal), false, 'g-');
  const hr = g.horas;
  if (hr) {
    const mh = hr.meses;
    h.horas = cashSec('horas', 'clock', 'Horas × previsão', bodyG(hr.sinal, hoursTextG(hr), chunks([svgG(barsG(mh.map(x => shortMonth(x.mes)),
      mh.map(x => [[x.horas, 'a']].concat('previsao' in x ? [[Math.max(0, x.previsao - x.horas), 'a~']] : [])),
      { eixo: axisH, partes: ['feitas', 'previstas'], ref: [hr.estimativa, fmtH(hr.estimativa) + ' h', 'mut'], topo: mh.map(x => fmtH('previsao' in x ? x.previsao : x.horas)), destaque: mh.length - 1 }), 'Horas por mês'), legendG([['a', 'Horas'], ['a~', 'Previsão'], ['mut', 'Estimativa']])]),
    `No mês de agora, a previsão pela média dos dias úteis. A hora vale ${brlG(hr.valor, 2)}.`), signalTone(hr.sinal), false, 'g-');
  }
  const c = g.cartoes;
  if (c.cartoes.length) {
    const usage = (S.usoCartoes && S.usoCartoes.meses) || {};
    const inner = intercalar(c.cartoes.map(x => {
      const pts = Object.keys(usage).sort().filter(m => usage[m] && typeof usage[m][x.id] === 'number').slice(-GF.meses).map(m => [m, usage[m][x.id]]);
      const ring = x.pct !== null ? svgG(ringG(x.pct, x.pct > GF.cartao ? 'ruim' : 'a'), `${x.nome}: ${pct(x.pct)}% do limite`, 'g-ring') : '';
      return html`<div class="g-card">${ring}<div class="g-card-t"><b>${x.nome}</b><span>${x.limite ? `${brlG(x.usado)} de ${brlG(x.limite)}` : 'Sem limite cadastrado'}</span></div></div>
        ${svgG(barsG(x.faturas.map(f => shortMonth(f.mes)), x.faturas.map(f => [[Math.max(0, f.total), 'a']]), { H: 120, topo: x.faturas.map(f => f.total ? compact(f.total) : ''), destaque: GF.mesesFatura - 2, tracejar: [GF.mesesFatura - 1] }), `Faturas de ${x.nome}`)}
        ${pts.length < 2 ? '' : svgG(rowG(pts.map(([m]) => shortMonth(m)), pts.map(([, p]) => p), { H: 110, cores: Object.fromEntries(pts.map(([, p], i) => [i, p > GF.cartao ? 'ruim' : 'a'])) }), `Uso do limite de ${x.nome}`)}`;
    }), html`<div class="sep g-sep"></div>`);
    h.cartoes = cashSec('cartoes', 'card', 'Cartões', bodyG(c.sinal, cardText(c) || 'Cadastre o limite em Bancos para ver o uso', inner,
      `O limite usado: as compras ainda não pagas, as parcelas que vêm também. Vermelho: passou de ${pctG(GF.cartao)}.`), signalTone(c.sinal), false, 'g-');
  }
  return h;
}
// O que mais subiu: contra o mês anterior ou contra a média de 3 meses (cada um até o mesmo dia). Um cartão para cada comparação, cada um com o seu
// sinal (o subiu, contra o mês anterior; o subiu3, a média)
function sectionMovedUp(s, field) {
  const media = field === 'media', diff = x => x.atual - x[field];
  let rank = s.itens.filter(x => Math.abs(diff(x)) >= 0.5).sort((a, b) => diff(b) - diff(a) || (a.nome < b.nome ? -1 : a.nome > b.nome ? 1 : 0));
  if (rank.length > GF.ranking) { const keep = new Set(rank.slice().sort((a, b) => Math.abs(diff(b)) - Math.abs(diff(a))).slice(0, GF.ranking)); rank = rank.filter(x => keep.has(x)); }
  const month = longMonth(s.mes), n = s.itens.filter(x => roseFrom(x, field)).length, signal = n ? 'ruim' : s.itens.length ? 'bom' : 'neutro';
  const text = n ? `${plural(n, 'categoria subiu', 'categorias subiram')}${n > 3 ? '. As 3 maiores' : ''}: ${roseText(s, field)}` : `Nenhuma categoria subiu mais de ${leastRise()}`;
  return cashSec(media ? 'subiu3' : 'subiu', 'trend', media ? 'O que mais subiu em 3 meses' : 'O que mais subiu no mês', bodyG(signal, text,
    rank.length ? chunks([svgG(divergingG(rank, field), 'Gastos por categoria contra ' + (media ? 'a média de 3 meses' : 'o mês anterior')), legendG([['ruim', 'Subiu'], ...(rank.some(x => diff(x) > 0 && !roseFrom(x, field)) ? [['mut', 'Subiu pouco']] : []), ['bom', 'Caiu']])])
      : emptyG(`Nenhuma mudança nos gastos de ${month} até o dia ${s.dia}.`),
  `${capitalize(month)} até o dia ${s.dia}, contra ${media ? 'a média dos 3 meses antes' : 'o mês anterior'} até o mesmo dia. Pela data da compra. Vermelho: subiu pelo menos ${leastRise()}.`), signalTone(signal), false, 'g-');
}
// o uso do limite mês a mês (o /data/cartoes_uso.json que o servidor guarda)
export function loadCardUsage() {
  api.usoCartoes().then(r => { S.usoCartoes = r; if (moreSection() === 'graficos') render(); })
    .catch(e => { S.usoCartoes = { meses: {} }; if (e.semRede) whenToReturn('usoCartoes', loadCardUsage); });
}
// Em que gasto a categoria conta nos indicadores do CorrerIA (o indicador_de do graficos.py, pelo nome)
const IND_RE = {
  mercado: /\b(?:supermercados?|mercados?|hortifruti|sacolao|atacadao|atacadista|padaria|acougue|quitanda)\b/,
  farmacia: /\b(?:farmacias?|drogarias?|remedios?)\b/,
  combustivel: /\b(?:combustivel|combustiveis|gasolina|etanol|diesel|posto|abastecimento)\b/,
};
export const IND_NAMES = [['', 'Automático'], ['mercado', 'Mercado'], ['farmacia', 'Farmácia'], ['combustivel', 'Combustível'], ['nenhum', 'Nenhum']];
export const indicatorByName = name => { const t = noAccent(name); return Object.keys(IND_RE).find(k => t && IND_RE[k].test(t)) || ''; };
const numG = (iconName, name, value, sub = '', hue = '') => html`<div class="g-num${hue ? ' ' + hue : ''}"><span class="g-num-ic" aria-hidden="true">${ic(iconName)}</span><span class="g-num-n">${name}</span><b>${value}</b>${sub ? html`<small>${sub}</small>` : ''}</div>`;
export function chartsScreen() {
  if (S.cotacoes === undefined && !S.cotacoesPedido && !MISSING.has('cotacoes')) loadQuotes();
  const u = S.ui, d = S.d, hasInv = d.investimentos.length > 0 || assetsOn();
  const eye = html`<button class="icbtn" data-a="olho" aria-label="${S.oculto ? 'Mostrar' : 'Esconder'} valores">${ic(S.oculto ? 'eyeOff' : 'eye')}</button>`;
  let page = doMerge(header(MORE_SCREENS.graficos, eye, false, 'lateral'));
  if (!hasBox() && !d.investimentos.length) return doMerge(page, html`<div class="empty-text">Os gráficos aparecem com o primeiro lançamento no Caixa ou o primeiro investimento.<div class="btns"><button class="btn new-button" data-a="novo" ${attrs(addAttrs())}>${ic('plus')}Adicionar</button></div></div>`);
  const series = flowSeries();
  CACHE.fluxo = series;
  const [perName, chipsPer] = cashFlowDateRanges(true);
  const who = WHO_G.find(q => q[0] === u.filtro) || WHO_G[0];
  const fil = chunks([hasBox() ? groupFil('calendar', 'Período do caixa', chipsPer) : '', hasInv ? groupFil('user', 'De quem', secWho(u.filtro, 'filtro')) : '']);
  // A linha fina do Abrir tudo antes do cartão do Filtros
  page = doMerge(page, html`<div class="fold-all-line g-fold-all"><button type="button" class="fold-all-button" data-cabecas="#app .card.g-sec > .rot" data-escopo="#app" hidden></button></div>`);
  page = doMerge(page, html`<div class="card upper-list g-filters">${filtersHtml('graficos', [hasBox() ? perName : '', hasInv ? who[1] : ''].filter(Boolean).join(' · '), fil)}</div>`);
  return noBankOrPerson(() => {
    const g = hasInv ? chartList() : [], assets = hasInv && withAssetsG() ? S.bens.hoje || 0 : 0;
    const should = hasInv && who[0] !== 'terc' && !S.ui.gSemBens && !S.ui.banco ? missingFin() : 0;
    const pat = g.reduce((s, i) => s + todayValue(i), 0) + assets - should;
    const ym = compToday(), r = monthSummary(ym), past = pastCashFlow(series);
    // o Resumo: um cartão por número, com o ícone e o nome em cima e o número embaixo
    let nums = '';
    const cm = hasBox() ? monthCash() : null;  // O sinal e a frase do Saldo em caixa; No Resumo também
    if (hasBox()) {
      nums = doMerge(nums, numG('wallet', 'Saldo em caixa', brl(cashBalance(), 0), html`No fim de ${LONG_MONTHS[+ym.slice(5) - 1]}: ${brl(expectedBalance(ym), 0)}${negativeCashLine(cm, 'g-num-neg')}`));
      nums = doMerge(nums, numG('minus', `Saiu em ${LONG_MONTHS[+ym.slice(5) - 1]}`, brl(r.saiu, 0), r.aSair ? `+ ${brl(r.aSair, 0)} a pagar` : ''));
      const [name, value] = wasLeft(past.length ? past.reduce((s, m) => s + m.net, 0) / past.length : 0);
      nums = doMerge(nums, past.length ? numG('fluxo', `${name} por mês`, value, `Média de ${monthName(past[0].ym, true)} a ${monthName(past[past.length - 1].ym, true)}`) : '');
    }
    nums = doMerge(nums, hasInv ? numG('trend', who[0] === 'terc' ? 'De terceiros' : 'Patrimônio', brl(pat, 0), `${plural(g.length, 'investimento', 'investimentos')}${assets ? ' e os bens da casa' : ''}${should ? ', menos o que falta dos financiamentos' : ''}`) : '');
    const noAssets = hasInv && who[0] !== 'terc' && !S.ui.gSemBens && !S.ui.banco ? noAssetsNotice() : '';
    const C = { resumo: cashSec('resumo', 'layers', 'Resumo', html`<div class="g-nums">${nums}</div>${noAssets}`, '', false, 'g-') };  // Um por id
    if (hasBox()) {
      // Primeiro os que levam a uma ação (com o sinal); O que mais subiu no lugar dos Gastos por categoria de um mês só
      Object.assign(C, chartSections());
      C.fluxo = cashSec('fluxo', 'chart', 'Fluxo de caixa mensal', flowBody(series, false), '', false, 'g-');
      C.saldo = cashSec('saldo', 'wallet', 'Saldo em caixa', balanceBody(series, cm), signalTone(cm.sinal), false, 'g-');
    }
    if (hasInv) {
      const sec = (id, iconName, title, body, hue = '') => html`<section class="card invest-sec g-sec" id="g-${id}"><div class="rot">${labelIc(iconName, hue)}<span class="rot-t">${title}</span></div>${body}</section>`;
      if (!g.length && !withAssetsG()) C.evolucao = sec('evolucao', 'trend', 'Evolução do patrimônio', html`<div class="empty-text">Nada nesse filtro.</div>`);
      else {
        // «subiu ou caiu N% em 12 meses», do De quem escolhido, com o sinal (o Relatório: os seus)
        const v = variationSentence(g);
        C.evolucao = sec('evolucao', 'trend', 'Evolução do patrimônio', chunks([v.html, trendGraph(g)]), v.tom);  // Sem a Divisão (fica no Investimentos)
      }
    }
    if (S.cotacoes && S.cotacoes.tem && S.cotacoes.cota && S.cotacoes.cota.limite) {
      const b3Html = html`<div class="g-quota-item"><div class="g-quota-name"><b>Cotações da B3 (brapi.dev)</b><small>${S.cotacoes.papeis ? plural(S.cotacoes.papeis, 'investimento com código', 'investimentos com código') : 'Chave ativa'}</small></div>${brapiQuotaHtml(S.cotacoes.cota)}</div>`;
      C.cotas = html`<section class="card invest-sec g-sec" id="g-cotas"><div class="rot">${labelIc('gauge')}<span class="rot-t">Limites das integrações</span></div>${b3Html}</section>`;
    }
    const usageH = aiUsageCardG(S.uso);  // O Uso da IA, só com custo neste mês
    if (usageH) C.uso_ia = usageH;
    return doMerge(page, chartCards(C));
  });
}
/* A Ordem dos cartões do ResolvIA (o _renderOrderSheet). Os cartões na ordem de sempre, com o ícone e o nome da linha da janela; a ordem
   e os escondidos ficam nos ajustes (graficos_ordem, graficos_ocultos), os mesmos em todo aparelho. As contas são as do calc.py
   (cartoes_graficos, ordem_graficos, graficos_a_mostrar). */
export const orderButton = action => html`<button type="button" class="order-end" data-a="${action}">${ic('sliders-horizontal')}Ordem dos cartões</button>`;
const CARD_GRAPHS = [['resumo', 'layers', 'Resumo'], ['renda', 'percent', 'Renda comprometida'], ['subiu', 'trend', 'O que mais subiu no mês'],
  ['subiu3', 'trend', 'O que mais subiu em 3 meses'],
  ['sobra', 'wallet', 'Quanto sobrou'], ['horas', 'clock', 'Horas × previsão'], ['cartoes', 'card', 'Cartões'],
  ['fluxo', 'chart', 'Fluxo de caixa mensal'], ['saldo', 'wallet', 'Saldo em caixa'], ['evolucao', 'trend', 'Evolução do patrimônio'],
  ['cotas', 'gauge', 'Limites das integrações'], ['uso_ia', 'ia', 'Uso da IA']];
export const GRAPH_IDS = CARD_GRAPHS.map(c => c[0]);
// Os cartões do Agora que mudam de ordem, o calc.NOW_CARDS (o placar, o Procurar e o Resumo ficam fixos no alto); a ordem e os
// escondidos em agora_ordem e agora_ocultos, com as mesmas funções e a mesma janela (o sortCfg do InventarIA)
const NOW_CARDS = [['horas', 'clock', 'Horas do mês'], ['fim', 'trend', 'Fim do mês'], ['caixa', 'fluxo', 'Caixa do mês'],
  ['dicas', 'percent', 'Dicas de economia'], ['avisos', 'alert', 'Avisos']];
export const NOW_IDS = NOW_CARDS.map(c => c[0]);
export let NOW_WATCHED = [];
export function setNOWWATCHED(v) { return (NOW_WATCHED = v); }
/* Os cartões de cada aba do Relatório, o calc.REL_CARDS: os números (o Resumo), cada gráfico e cada lista. As três abas numa lista só
   (relatorio_ordem, relatorio_ocultos); a janela mostra e muda os da aba aberta, e a página e o PDF, feitos no servidor, seguem a mesma ordem */
const REL_CARDS = {
  patrimonio: [['p_resumo', 'layers', 'Resumo'], ['dinheiro', 'trend', 'Seu dinheiro'], ['bens', 'car', 'Bens'], ['terceiros', 'user', 'De terceiros'], ['bancos', 'bank', 'Por banco']],
  graficos: [['g_resumo', 'layers', 'Resumo'], ...CARD_GRAPHS.filter(([id]) => !['resumo', 'cotas', 'uso_ia'].includes(id)), ['imposto', 'receipt', 'Imposto de renda'], ['apontamento', 'clock', 'Apontamento de horas']],
  ob: [['o_resumo', 'layers', 'Resumo'], ['beneficios', 'gift', 'Benefícios'], ['milhas', 'plane', 'Milhas'], ['metas', 'trend', 'Para ganhar mais'], ['pos', 'percent', 'Pós-fixado'],
    ['pre', 'calendar', 'Prefixado'], ['ipca', 'trend', 'IPCA+'], ['promos', 'percent', 'Assinaturas em promoção'], ['dicas', 'wallet', 'Dicas de economia']],
};
export const REL_IDS = Object.values(REL_CARDS).flat().map(c => c[0]);
function sortReport() {
  const R = { patrimonio: REL, graficos: REL_GR, ob: REL_OB }[relTab()], mineList = REL_CARDS[relTab()];
  // o cartão dos bens com o nome que ele tem no relatório
  const cardList = R.escolhas && R.escolhas.imoveis ? mineList.map(c => (c[0] === 'bens' ? ['bens', 'car', 'Bens e imóveis'] : c)) : mineList;
  return { cartoes: cardList, ids: REL_IDS, meus: mineList.map(c => c[0]), vistos: relCards(R), ordem: 'relatorio_ordem', ocultos: 'relatorio_ocultos',
    nota: 'A ordem desta aba e quais cartões aparecem, na tela e no PDF, para todos da casa.' };
}
// meus: os que o Voltar à ordem de sempre põe no lugar (os da aba aberta do Relatório; no Agora e nos Gráficos, todos)
const sortCfg = q => q === 'relatorio' ? sortReport() : q === 'agora'
  ? { cartoes: NOW_CARDS, ids: NOW_IDS, meus: NOW_IDS, vistos: NOW_WATCHED, ordem: 'agora_ordem', ocultos: 'agora_ocultos', nota: 'A ordem do Agora e quais cartões aparecem, para todos da casa.' }
  : { cartoes: CARD_GRAPHS, ids: GRAPH_IDS, meus: GRAPH_IDS, vistos: SEEN_GRAPHS, ordem: 'graficos_ordem', ocultos: 'graficos_ocultos', nota: 'A ordem dos Gráficos e quais cartões aparecem, para todos da casa.' };
// na ordem da casa, sem os escondidos (um novo entra ligado)
export function chartsToShow(aj, allItems = GRAPH_IDS) {
  const oc = new Set(cardsChart(aj && aj.graficos_ocultos, allItems));
  return chartsSortOrder(aj && aj.graficos_ordem, allItems).filter(id => !oc.has(id));
}
// A aba: os cartões na Ordem dos cartões, sem os escondidos; um cartão sem nada para mostrar segue a regra dele (C não o tem). O Resumo vai na
// largura toda e os outros em linhas de dois: um grupo antes e outro depois do Resumo, quando ele não vem primeiro. Sem o mosaico; na .g-pairs, como
// o .g-grid do ResolvIA, os dois de uma linha com a altura do maior No fim da aba, o botão da Ordem dos cartões (o .now-order do ResolvIA).
// SEEN_GRAPHS: os que a aba tem, para a janela.
let SEEN_GRAPHS = [];
function chartCards(C) {
  SEEN_GRAPHS = chartsSortOrder(S.d.ajustes.graficos_ordem).filter(id => C[id]);
  let h = '', mos = '';
  const closes = () => { h = doMerge(h, mos ? html`<div class="g-pairs g-cards">${mos}</div>` : ''); mos = ''; };
  for (const id of chartsToShow(S.d.ajustes).filter(x => C[x])) {
    const card = keyed(id, C[id]);
    if (id === 'resumo' || id === 'uso_ia') { closes(); h = doMerge(h, card); } else mos = doMerge(mos, card);  // O Uso da IA também na largura toda
  }
  closes();
  return chunks([h || html`<div class="empty-text">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</div>`, orderButton('graf-ordem')]);
}
// A janela: a frase do ResolvIA, uma linha por cartão (o ícone, o nome, a alça e a chave Mostrar; o desligado fica apagado) e, sempre no
// fim, o Voltar à ordem de sempre (na ordem de sempre, desativado); ele volta só a ordem. Q = 'agora', a do Agora (o sortCfg); a lista leva
// o q (data-q), para a chave, a alça e o Voltar à ordem de sempre. Q = 'relatorio', a da aba aberta do Relatório; o Voltar à ordem de
// sempre no pé da janela, sempre à vista
export function openChartOrder(q = 'graficos') {
  openSheet(() => {
    const cfg = sortCfg(q), aj = S.d.ajustes, order = chartsSortOrder(aj[cfg.ordem], cfg.ids), oc = new Set(cardsChart(aj[cfg.ocultos], cfg.ids));
    const seenItems = order.filter(id => cfg.vistos.includes(id));
    const rows = chunks(seenItems.map(id => {
      const [, iconName, name] = cfg.cartoes.find(c => c[0] === id), off = oc.has(id);
      return html`<li class="ord-line${off ? ' off' : ''}" data-cartao="${id}"><span class="more-ic" aria-hidden="true">${ic(iconName)}</span><b class="ord-name">${name}</b>${
        seenItems.length > 1 ? html`<button type="button" class="icbtn grip" data-arrasta="graf" tabindex="-1" aria-label="Arrastar ${name}" title="Arrastar para mudar a ordem">${ic('grip-vertical')}</button>` : ''}<button
        type="button" class="sw${off ? '' : ' on'}" data-a="graf-mostrar" data-v="${id}" data-q="${q}" role="switch" aria-checked="${!off}" aria-label="Mostrar ${name}"></button></li>`;
    }));
    return { titulo: 'Ordem dos cartões', icone: 'sliders-horizontal',
      corpo: html`<p class="da-intro ord-note">${cfg.nota}</p><ol class="ord-list" data-q="${q}">${rows}</ol>`,
      pe: html`<button type="button" class="btn out ord-back" data-a="graf-ordem-voltar" data-q="${q}" ?disabled=${order.filter(id => cfg.meus.includes(id)).join() === cfg.meus.join()}>${ic('rotate-ccw')}Voltar à ordem de sempre</button>` };
  });
}
export function showChart(id, q = 'graficos') {
  const cfg = sortCfg(q);
  if (!cfg.ids.includes(id)) return;
  persist(d => {
    const oc = cardsChart(d.ajustes[cfg.ocultos], cfg.ids);
    d.ajustes[cfg.ocultos] = oc.includes(id) ? oc.filter(x => x !== id) : oc.concat(id);
  });
}
export function dropChart(id, to, q = 'graficos') {
  const cfg = sortCfg(q);
  persist(d => {
    const newOne = moveChart(chartsSortOrder(d.ajustes[cfg.ordem], cfg.ids), id, to);
    d.ajustes[cfg.ordem] = newOne.join() === cfg.ids.join() ? [] : newOne;
  });
}
// só a ordem (o escondido continua escondido) e só a da janela: no Relatório, as outras duas abas ficam como estão
export function restoreOrder(q) {
  const cfg = sortCfg(q);
  persist(d => {
    let k = 0;
    const newOne = chartsSortOrder(d.ajustes[cfg.ordem], cfg.ids).map(id => (cfg.meus.includes(id) ? cfg.meus[k++] : id));
    d.ajustes[cfg.ordem] = newOne.join() === cfg.ids.join() ? [] : newOne;
  });
}
