/* Os reembolsos. */
import { dateField, ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { moreHeader, moreLead, fieldLabel } from "../components/search.js";
import { openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { numberValue } from "../components/number-choice.js";
import { persist, refuse } from "../core/save.js";
import { REFUND_DUE_DATE, S, clearRefund } from "../core/state.js";
import { addYm, activeIn, accountOf, accounts, catColor, longDayText, done, materialize, memo, accountName, instance, recById } from "../helpers/cash-math.js";
import { NF2, brl, colorOk, daysBetween, fDataC, today, iso, merge, pData, plural, uid } from "../helpers/format.js";
import { planRefundDays } from "../helpers/outside-rules.js";
import { classes, html, chunks, valorVivo } from "../shared/lit.js";
import { OPEN_ITEMS, collapsed } from "./bank-form.js";
import { noSince } from "./cash-flow.js";
import { WHO_REFUND, round2, lastAccount } from "./entry-form-parts.js";
import { notice } from "./home.js";

/* O reembolso que falta cair. A despesa guarda de quem (reembolso {a, nome, espera, prazo, pedido, entrada, voltou, ok, desistiu}); as parcelas de
   uma compra são um só. As contas do refund.py: itens, entradas e avisos */
export const refundOn = () => S.d.ajustes.reembolsos === true;
export const refundDueDate = x => x.prazo ?? (x.a === 'plano' ? planRefundDays() : REFUND_DUE_DATE);
const whoRefunds = x => x.nome || WHO_REFUND.find(q => q[0] === x.a)[1];
const daysAgo = n => n <= 0 ? 'hoje' : n === 1 ? 'ontem' : `há ${n} dias`;
export function refundOf(l) {
  if ('reembolso' in l && !l.virtual) return l.reembolso || null;
  const x = l.recorrencia && recById().get(l.recorrencia)?.reembolso;
  return x && String(l.competencia || l.data || '').slice(0, 7) >= (x.desde || '') ? noSince(x) : null;
}
// um por gasto. estado: pagar (o gasto ainda vai ser pago), pedir, pedido, caiu ou desistiu
const refunds = () => memo('reemb:' + iso(today()), () => {
  const h = today(), hj = iso(h), ls = S.d.lancamentos.filter(l => !l.pulado), f = done(), enterAll = new Map(S.d.lancamentos.filter(l => l.tipo === 'receita').map(l => [l.id, l])), togetherList = new Map(), out = [];
  for (const r of S.d.recorrencias) {  // o fixo no cartão não é lançado mês a mês
    let ym = r.cartao && r.reembolso && r.reembolso.desde || '9999-99';
    for (; ym <= addYm(hj.slice(0, 7), 1); ym = addYm(ym, 1)) if (activeIn(r, ym) && !f.has(r.id + '|' + ym)) { const o = instance(r, ym); if (o.data <= hj) ls.push(o); }
  }
  for (const l of ls) {
    const x = l.tipo === 'receita' || l.aporte || l.ajuste ? null : refundOf(l), data = String(l.data || '').slice(0, 10), done = !!(l.pago || l.cartao && data <= hj), k = l.grupo || l.id;
    if (!x || !pData(data) || !(done || l.reembolso && !l.virtual)) continue;
    if (!togetherList.has(k)) togetherList.set(k, []);
    togetherList.get(k).push({ data, feito: done, l, x });
  }
  const cmp = (a, b) => a < b ? -1 : a > b ? 1 : 0;
  for (const g of togetherList.values()) {
    g.sort((a, b) => cmp(a.data, b.data) || cmp(a.l.id, b.l.id));
    const { data, l, x } = g[0], value = round2(g.reduce((s, t) => s + (+t.l.valor || 0), 0));
    const i = { id: l.id, ids: g.map(t => t.l.id), l, x, data, nome: (l.descricao || '').trim(), valor: value, espera: x.espera || value, quem: whoRefunds(x), prazo: refundDueDate(x), dias: 0, passou: false, voltou: 0, dia: data };
    if (x.desistiu) Object.assign(i, { estado: 'desistiu', dia: x.desistiu });
    else if (x.ok && enterAll.has(x.entrada)) { const e = +enterAll.get(x.entrada).valor || 0; Object.assign(i, { estado: 'caiu', dia: x.ok, voltou: round2(Math.min(x.voltou || e, e)) }); }
    else if (x.pedido) { i.estado = 'pedido'; i.dia = x.pedido; i.dias = Math.max(0, daysBetween(pData(x.pedido), h)); i.passou = i.prazo > 0 && i.dias > i.prazo; }
    else if (g.some(t => t.feito)) { i.estado = 'pedir'; i.dias = Math.max(0, daysBetween(pData(data), h)); }
    else i.estado = 'pagar';
    i.fechado = i.estado === 'caiu' || i.estado === 'desistiu';
    out.push(i);
  }
  const order = { pedir: 1, pedido: 2, pagar: 3 }, occasion = i => i.passou ? 0 : order[i.estado];
  out.sort((a, b) => cmp(a.dia, b.dia) || cmp(a.id, b.id));
  return [...out.filter(i => !i.fechado).sort((a, b) => occasion(a) - occasion(b)), ...out.filter(i => i.fechado).reverse()];
});
export const openRefunds = () => refundOn() ? refunds().filter(i => !i.fechado) : [];
const refundState = i => ({ pagar: 'Falta pagar o gasto', pedir: 'Falta pedir', pedido: `Pedido ${daysAgo(i.dias)}`, desistiu: 'Não vai voltar', caiu: `Voltou ${brl(i.voltou)}` })[i.estado];
// os recebimentos que podem ser o reembolso, do mais parecido ao menos: nada fecha sozinho, a pessoa confirma
function refundInflows(i) {
  const hj = iso(today()), already = new Map(), words = t => noAccent(t).split(/[^a-z0-9]+/).filter(p => p.length > 3), names = new Set(words(i.quem)), cmp = (a, b) => a < b ? -1 : a > b ? 1 : 0;
  for (const o of refunds()) if (o.estado === 'caiu' && o.id !== i.id) already.set(o.x.entrada, round2((already.get(o.x.entrada) || 0) + o.voltou));
  return S.d.lancamentos.map(l => {
    const data = String(l.data || '').slice(0, 10), value = round2(l.valor), free = round2(value - (already.get(l.id) || 0));
    if (l.tipo !== 'receita' || l.pulado || l.ajuste || l.dif_fatura || !(l.pago || l.cartao) || data < i.data || data > hj || free <= 0) return null;
    let p = Math.abs(free - i.espera) / Math.max(free, i.espera);
    if (l.categoria === 'c-reembolso') p -= 0.5;
    if (words(l.descricao).some(t => t.startsWith('reembols') || names.has(t))) p -= 0.3;
    return { id: l.id, l, data, valor: value, livre: free, sugere: Math.min(free, i.valor), pontos: Math.floor(p * 10000 + 0.5) };
  }).filter(Boolean).sort((a, b) => a.pontos - b.pontos || cmp(b.data, a.data) || cmp(a.id, b.id));
}
// no Agora, uma linha para cada coisa que pede ação; o número vermelho conta os reembolsos
export function refundNotices() {
  const ls = openRefunds(), passed = ls.filter(i => i.passou), missing = ls.filter(i => i.estado === 'pedir' && i.dias >= numberValue('reembolso_dias')), goTo = { 'data-a': 'mais-tela', 'data-v': 'reembolsos' };
  const one = (x, hue, iconName, single, several, done) => !x.length ? [] : [notice(x.length, goTo, hue, iconName, x.length === 1 ? single : several,
    x.length === 1 ? merge([x[0].nome, x[0].quem, `${done} ${daysAgo(x[0].dias)}`]) : x.map(i => i.nome).join(', '), html`<div class="op-n${hue === 'warning' ? ' warning' : ''}">${brl(x.reduce((s, i) => s + i.espera, 0))}</div>`)];
  return [...one(passed, 'warning', 'hourglass', 'Um reembolso passou do prazo', `${passed.length} reembolsos passaram do prazo`, 'pedido'),
    ...one(missing, 'third', 'banknote-down', 'Falta pedir um reembolso', `Falta pedir ${missing.length} reembolsos`, 'gasto')];
}
export function refundsCard() {
  const ls = refunds(), aliveItems = ls.filter(i => !i.fechado), end = ls.filter(i => i.fechado);
  const row = i => html`<button class="bank-row" data-a="lanc" data-id="${i.id}"><span class="home" style="--c:${catColor(i.l)}">${(i.nome || '?').slice(0, 1).toUpperCase()}</span>
      <div class="op-t"><b>${i.nome}</b><span>${merge([i.quem, i.fechado ? '' : fDataC(pData(i.data)), i.ids.length > 1 ? `${i.ids.length} parcelas` : ''])}</span>
        <span class="refund-st${i.passou || i.estado === 'pedir' && i.dias >= numberValue('reembolso_dias') ? ' warning' : i.estado === 'caiu' ? ' ok' : ''}">${i.fechado ? merge([i.estado === 'caiu' ? 'Voltou' : 'Não vai voltar', longDayText(i.dia)]) : refundState(i) + (i.passou ? ', passou do prazo' : '')}</span></div>
      <span class="op-n${i.estado === 'caiu' ? ' incoming' : ''}">${brl(i.fechado ? i.voltou : i.espera)}</span></button>`;
  const bt = (a, iconName, t, i) => html`<button class="btn out" data-a="${a}" data-id="${i.id}" aria-label="${t}: ${i.nome}">${ic(iconName)}${t}</button>`;
  return html`<section class="card" id="reembolsos">${moreHeader('banknote-down', 'Reembolsos', aliveItems.length ? brl(aliveItems.reduce((s, i) => s + i.espera, 0)) : '')}
    ${moreLead(aliveItems.length ? 'Quanto falta cair do que você vai pedir de volta.' : 'Nada falta cair. Para pedir um gasto de volta, ligue Vou pedir de volta nas Opções da despesa.')}
    ${aliveItems.length ? html`<div class="refund-list">${aliveItems.map(i => html`<div class="refund">${row(i)}${i.estado === 'pagar' ? '' : html`<div class="btns-2 refund-btns">${i.estado === 'pedir' ? bt('reemb-pedi', 'send', 'Já pedi', i) : ''}${
      bt('reemb-caiu', 'check', 'O dinheiro caiu', i)}${bt('reemb-nao', 'x', 'Não vai voltar', i)}</div>`}</div>`)}</div>` : html`<button class="btn new-button is-wide footer-bank" data-a="reemb-novo">${ic('plus')}Nova despesa</button>`}
    ${collapsed('reemb-fim', 'Fechados', end.length, () => chunks(end.map(row)), 'archive')}</section>`;
}
export let RB = null;
const findRefund = id => refunds().find(i => i.id === id);
// muda: o reembolso novo a partir do de agora. O mês de um fixo no cartão, que não estava lançado, passa a estar
function changeRefund(id, change, ok) {
  return persist(d => {
    const i = findRefund(id);
    if (!i || i.fechado) refuse('Esse reembolso mudou em outro aparelho.', true);
    const { entrada: inputData, voltou: cameBack, ok: end, desistiu: gaveUp, ...x } = i.x, newItem = clearRefund(Object.assign(x, change(d)));
    for (const k of i.ids) { const l = d.lancamentos.find(y => y.id === k); if (l) l.reembolso = Object.assign({}, newItem); else d.lancamentos.push(materialize(i.l, { reembolso: newItem })); }
  }, ok, true);
}
function openAsked(id) {
  const i = findRefund(id);
  if (!i) return;
  RB = { id, data: iso(today()) };
  openSheet(() => ({ titulo: 'Já pedi', icone: 'send', corpo: html`<p class="hit-says">${merge([html`<b>${i.nome}</b>`, brl(i.espera), i.quem])}</p>
      ${dateField('reemb-data', 'Dia do pedido', RB.data, { 'data-reemb': 'data' }, { tipo: 'passado', min: i.data, max: iso(today()) })}
      ${i.prazo ? html`<div class="help-text">Se o dinheiro não cair em ${plural(i.prazo, 'dia', 'dias')}, o Agora avisa.</div>` : ''}`,
    pe: html`<button class="btn pri" data-a="reemb-pedi-ok">${ic('check')}Salvar</button>` }));
}
const REFUND_INFLOWS = 5;
function openDropped(id) {
  const i = findRefund(id);
  if (!i) return;
  RB = { id, i, es: refundInflows(i), entrada: '', valor: i.espera, data: iso(today()), conta: lastAccount('receita').conta, erros: {} };
  if (!RB.es.length) RB.entrada = 'nova';
  openSheet(() => {
    const e = RB.entrada, error = k => RB.erros[k] ? html`<div class="msg-error">${RB.erros[k]}</div>` : '';
    const row = (v, name, underneath, value) => html`<button type="button" class="bank-row refund-e" role="radio" aria-checked="${e === v}" data-a="reemb-entrada" data-v="${v}"><span class="brand-logo${e === v ? ' on' : ''}" aria-hidden="true">${ic('check')}</span>
      <div class="op-t"><b>${name}</b><span>${underneath}</span></div>${value}</button>`;
    const single = x => row(x.id, x.l.descricao, merge([longDayText(x.data), accountName(accountOf(x.l.conta))]), html`<span class="op-n incoming">${brl(x.valor)}${x.livre < x.valor ? html`<small>sobram ${brl(x.livre)}</small>` : ''}</span>`);
    const otherOnes = RB.es.slice(REFUND_INFLOWS), opened = otherOnes.some(x => x.id === e);
    if (opened) OPEN_ITEMS.add('reemb-outras');
    return { titulo: 'O dinheiro caiu', icone: 'banknote-down', corpo: html`<p class="hit-says">${merge([html`<b>${i.nome}</b>`, brl(i.espera), i.quem])}</p>
        ${RB.es.length ? html`<div class="form-field">${fieldLabel('list-checks', 'Qual entrada é o reembolso?')}<div role="radiogroup" aria-label="Qual entrada é o reembolso?">${RB.es.slice(0, REFUND_INFLOWS).map(single)}${
          collapsed('reemb-outras', 'Outras entradas', otherOnes.length, () => chunks(otherOnes.map(single)), 'receipt')}${row('nova', 'Lançar a entrada agora', 'Quando ela não está no Caixa', '')}</div>${error('entrada')}</div>` : ''}
        ${e ? html`<div class="form-field">${fieldLabel('banknote-down', 'Quanto voltou', 'refund-value')}<div class="prefix" ${classes({ error: RB.erros.valor })}><span>R$</span><input id="refund-value" data-reemb="valor" inputmode="numeric" autocomplete="off" .value=${valorVivo(RB.valor ? NF2.format(RB.valor) : '')} placeholder="0,00"></div>${error('valor')}</div>` : ''}
        ${e === 'nova' ? html`${dateField('reemb-data', 'Dia em que caiu', RB.data, { 'data-reemb': 'data' }, { tipo: 'passado', min: i.data, max: iso(today()) })}<div class="form-field">${fieldLabel('wallet', 'Onde entrou')}<div class="chips">
          <button type="button" class="chip${!RB.conta ? ' on' : ''}" data-a="reemb-conta" data-v="" aria-pressed="${!RB.conta}">${ic('x', 'ic-s')}Sem conta</button>${accounts().map(k => html`<button type="button" class="chip${RB.conta === k.id ? ' on' : ''}" data-a="reemb-conta" data-v="${k.id}" aria-pressed="${RB.conta === k.id}" style="--c:${colorOk(k.cor) || '#B5B9C2'}"><span class="boleto"></span>${accountName(k)}</button>`)}</div></div>` : ''}`,
      pe: html`<button class="btn pri" data-a="reemb-caiu-ok">${ic('check')}Confirmar</button>` };
  });
}
function saveDropped() {
  const { id, i, entrada: inputData, data, conta: account } = RB, value = round2(RB.valor), e = RB.es.find(x => x.id === inputData), nid = uid();
  RB.erros = !inputData ? { entrada: 'Escolha uma entrada.' } : !(value > 0) ? { valor: 'Diga quanto voltou.' } : e && value > e.livre ? { valor: `Dessa entrada só sobram ${brl(e.livre)}.` } : {};
  if (Object.keys(RB.erros).length) { renderSheet(); return; }
  changeRefund(id, d => {
    const cat = d.categorias.some(c => c.id === 'c-reembolso') ? 'c-reembolso' : '', l = e && d.lancamentos.find(x => x.id === inputData && x.tipo === 'receita' && !x.pulado);
    if (e && !l) refuse('Essa entrada mudou em outro aparelho.');
    if (!e) d.lancamentos.push({ id: nid, tipo: 'receita', descricao: `Reembolso: ${i.nome}`.slice(0, 120), valor: value, categoria: cat, conta: account, cartao: false, data, pago: true, obs: '' });
    else if (cat && ['', 'c-outros-receb'].includes(l.categoria || '')) l.categoria = cat;
    return Object.assign({ entrada: e ? inputData : nid, ok: iso(today()) }, e && value !== round2(l.valor) ? { voltou: value } : {});
  }, 'Reembolso fechado').then(ok => { if (ok) closeSheet(); });
}
export function refundAction(a, id, v) {
  switch (a) {
    case 'reemb-pedi': openAsked(id); break;
    case 'reemb-pedi-ok': { const { data } = RB; changeRefund(RB.id, () => ({ pedido: data }), 'Pedido anotado').then(ok => { if (ok) closeSheet(); }); break; }
    case 'reemb-nao': changeRefund(id, () => ({ desistiu: iso(today()) }), 'Fechado: não vai voltar'); break;
    case 'reemb-caiu': openDropped(id); break;
    case 'reemb-entrada': { const e = RB.es.find(x => x.id === v); Object.assign(RB, { entrada: v, valor: e ? e.sugere : RB.i.espera, erros: {} }); renderSheet(); break; }
    case 'reemb-conta': RB.conta = v; renderSheet(); break;
    case 'reemb-caiu-ok': saveDropped(); break;
  }
}
