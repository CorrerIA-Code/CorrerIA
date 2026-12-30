/* Os Investimentos: a carteira, os filtros e a reserva. */
import { nothingFound } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { header, tagOwner } from "../components/header.js";
import { noAccent } from "../components/photos.js";
import { iaOn, labelIc, hasAll } from "../components/search.js";
import { openSheet } from "../components/sheet.js";
import { toggleFold } from "../components/tabs-and-folds.js";
import { assetCatName } from "../core/constants.js";
import { S } from "../core/state.js";
import { addYm, monthlyContribution, compToday, isContribution, isInflow, periodEntries, recurringMonths, recById, outputValue, ymToday } from "../helpers/cash-math.js";
import { brl, colorOk, daysBetween, fData, fDataC, today, iso, merge, pData, plural, store } from "../helpers/format.js";
import { bankOf, personChip, owner, invLosesMonth, peopleList, byScope, yieldsMonth, rateLabel, annualRate, kindOf, todayValue } from "../helpers/investments-math.js";
import { asText, html, doMerge, nothing, chunks, valorVivo } from "../shared/lit.js";
import { investBank } from "./bank-form.js";
import { everyNowAndThen, variationSentence } from "./cash-flow.js";
import { groupByHtml, filtersHtml } from "./cash.js";
import { WHO_G, groupFil, secWho } from "./charts.js";
import { btOther, otherNum, round2 } from "./entry-form-parts.js";
import { noAssetsNotice, assetsOn } from "./house-goods.js";
import { contributionInfo, incomeTaxKey, noAssetsKey, withAssetsG, compositionGraph, trendGraph } from "./investments-charts.js";

/* ------------------------------------------------------------------ Investimentos */
function filteredList() {
  const u = S.ui;
  let l = byScope(u.filtro === 'meus' ? 'meu' : u.filtro === 'terc' ? 'terc' : 'tudo');
  if (u.filtro === 'terc' && u.pessoa) l = l.filter(i => owner(i) === u.pessoa);
  if (u.banco) l = l.filter(i => (i.banco || '-') === u.banco); // "-": Sem banco
  if (u.gSemBens) l = l.filter(i => i.tipo !== 'bens');
  const q = noAccent(u.busca);
  if (q) l = l.filter(i => hasAll(noAccent([i.nome, bankOf(i.banco)?.nome, kindOf(i.tipo).nome, owner(i), i.obs].join(' ')), q));
  return l.map(i => ({ i, v: todayValue(i) })).sort((a, b) => b.v - a.v);
}

// O Agrupar por da Carteira, no cartão do Filtros; cada grupo fecha (gerencia.inv-grupos)
const INV_GROUP_BY = [['banco', 'Banco', 'bank'], ['quem', 'De quem', 'user'], ['vencimento', 'Vencimento', 'calendar'], ['nenhum', 'Nenhum', 'x']];
const invGroupBy = () => { const v = store.get('agrupar', {}).invest; return INV_GROUP_BY.some(o => o[0] === v) ? v : 'banco'; };
const DUE_GROUPS = [['venceu', 'Venceu', 'alert', 'var(--danger)'], ['mes', 'Este mês', 'calendar', 'var(--third)'], ['prox', 'Mês que vem', 'calendar', 'var(--accent)'],
  ['ano', 'Nos próximos 12 meses', 'calendar', 'var(--accent)'], ['depois', 'Mais tarde', 'calendar', '#B5B9C2'], ['sem', 'Sem vencimento', 'clock', '#B5B9C2']];
function dueDateGroup(i) {
  const v = pData(i.vencimento);
  if (!v) return 'sem';
  const h = today();
  if (v < h) return 'venceu';
  const ym = iso(v).slice(0, 7), y0 = ymToday();
  return ym === y0 ? 'mes' : ym === addYm(y0, 1) ? 'prox' : ym <= addYm(y0, 12) ? 'ano' : 'depois';
}
function walletGroups(l, how, assets) {
  const closed = new Set(store.get('inv-grupos', []));
  const group = (id, name, iconName, color, n, total, body) => {
    const off = closed.has(id);
    return html`<section class="cash-group invest-group${off ? ' is-closed' : ''}"><button class="cash-group-h" tabindex="-1" data-a="inv-grupo" data-v="${id}" aria-expanded="${!off}">
      <span class="home" style="--c:${color}">${ic(iconName)}</span><span class="cash-group-t"><b>${name}</b><span>${plural(n, 'investimento', 'investimentos')}</span></span>
      <span class="cash-group-v">${brl(total, 0)}</span></button>${off ? '' : html`<div class="invest-list">${body}</div>`}</section>`;
  };
  // No Nenhum, a Carteira toda num grupo só, Investimentos (os bens da casa dentro dele, no fim)
  if (how === 'nenhum') {
    return html`<div class="invest-groups one">${group('nenhum:todos', 'Investimentos', 'trend', 'var(--accent)', l.length + (assets ? 1 : 0), l.reduce((s, x) => s + x.v, 0) + (assets ? S.bens.hoje || 0 : 0),
      chunks([l.map(x => invCard(x.i, x.v)), assets ? inventariaAssetsCard() : '']))}</div>`;
  }
  const key = x => how === 'banco' ? x.i.banco || '' : how === 'quem' ? owner(x.i) : dueDateGroup(x.i);
  const info = k => {
    if (how === 'banco') { const b = bankOf(k); return b ? [b.nome, 'bank', colorOk(b.cor) || '#B5B9C2'] : ['Sem banco', 'wallet', '#B5B9C2']; }
    if (how === 'quem') return k === 'Meu' ? ['Meus', 'user', 'var(--accent)'] : [k, 'users', 'var(--third)'];
    const g = DUE_GROUPS.find(x => x[0] === k); return [g[1], g[2], g[3]];
  };
  const m = new Map();
  for (const x of l) { const k = key(x); if (!m.has(k)) m.set(k, []); m.get(k).push(x); }
  const order = how === 'vencimento' ? DUE_GROUPS.map(g => g[0]).filter(k => m.has(k))
    : [...m.keys()].sort((a, b) => (how === 'quem' ? (b === 'Meu') - (a === 'Meu') : (a === '') - (b === '')) || info(a)[0].localeCompare(info(b)[0], 'pt-BR'));
  // Os grupos numa .invest-groups, lado a lado no computador; com um grupo só (.one), ele usa a largura toda
  const n = order.length + (assets ? 1 : 0);
  return html`<div class="invest-groups${n < 2 ? ' one' : ''}" data-results>${order.map(k => { const xs = m.get(k), [name, iconName, color] = info(k);
    return group(how + ':' + (k || '-'), name, iconName, color, xs.length, xs.reduce((s, x) => s + x.v, 0), chunks(xs.map(x => invCard(x.i, x.v)))); })}${
    assets ? group(how + ':_bens', 'Bens da casa', 'car', '#B5B9C2', 1, S.bens.hoje || 0, inventariaAssetsCard()) : ''}</div>`;
}

export function investScreen() {
  const u = S.ui, d = S.d;
  if (!d.investimentos.length) {
    return html`${header('Investimentos')}<div class="empty-text">Nenhum investimento.<br><br>
      <div class="btns"><button class="btn new-button" data-a="novo-inv">${ic('plus')}Cadastrar investimento</button>
      <button class="btn out" data-a="ia" data-v="invest">${ic('ia')}Ler print com IA</button></div></div>`;
  }
  const nMine = byScope('meu').length, nThird = byScope('terc').length;
  // A Carteira, a Evolução e a Divisão são seções (cartões que fecham), e o Filtros vale para as três (o «De quem» dos gráficos é o Todos, Meus e
  // Terceiros dele)
  let page = doMerge(header('Investimentos', html`<button class="icbtn" data-a="olho" aria-label="${S.oculto ? 'Mostrar' : 'Esconder'} valores">${ic(S.oculto ? 'eyeOff' : 'eye')}</button>`));
  // Buscar no alto, sempre à mostra, como no ResolvIA; no computador, a tecla / põe o cursor nele; à direita, o Abrir tudo
  page = doMerge(page, html`<div class="search-line invest-search-line"><div class="search invest-search">${ic('search', 'ic-s')}<input id="q" type="search" data-ui="busca" .value=${valorVivo(u.busca)} placeholder="Procurar" autocomplete="off" enterkeyhint="search" aria-label="Procurar por nome, banco ou pessoa"><kbd aria-hidden="true">/</kbd>
    ${u.busca ? html`<button class="icbtn mini" data-a="busca-limpar" aria-label="Limpar busca">${ic('x', 'ic-s')}</button>` : ''}</div>
    <button type="button" class="fold-all-button" data-cabecas=".card.invest-sec > .rot" data-escopo="#app" data-min="1" hidden></button></div>`);
  // Cada grupo com o nome dele, como nos Gráficos
  let who = doMerge(secWho(u.filtro, 'filtro', { todos: d.investimentos.length, meus: nMine, terc: nThird }));
  const ps = peopleList();
  if (u.filtro === 'terc' && ps.length > 1) {
    who = doMerge(who, html`<div class="chips filter-chips"><button class="chip${!u.pessoa ? ' on' : ''}" data-a="pessoa-f" data-v="">${ic('users', 'ic-s')}Todas as pessoas</button>
      ${ps.map(p => personChip(p, u.pessoa === p, { 'data-a': 'pessoa-f', 'data-v': p }))}</div>`);
  }
  let fil = doMerge(groupFil('user', 'De quem', who));
  const usedItems = [...new Set(d.investimentos.map(i => i.banco || ''))];
  if (usedItems.length > 1) {
    fil = doMerge(fil, groupFil('bank', 'Banco', html`<div class="chips filter-chips"><button class="chip${!u.banco ? ' on' : ''}" data-a="banco-f" data-v="">${ic('bank', 'ic-s')}Todos os bancos</button>
      ${usedItems.map(id => { const b = bankOf(id); return html`<button class="chip${u.banco === (id || '-') ? ' on' : ''}" data-a="banco-f" data-v="${id || '-'}" style="--c:${colorOk(b?.cor) || 'var(--c0)'}"><span class="boleto"></span>${b?.nome || 'Sem banco'}</button>`; })}</div>`));
  }
  // O Ocultar bens e imóveis, dentro do Filtros: as chaves num grupo só
  fil = doMerge(fil, html`<div class="filters-sw">${noAssetsKey()}${incomeTaxKey()}</div>`);
  const filVal = [(WHO_G.find(x => x[0] === u.filtro) || WHO_G[0])[1], u.filtro === 'terc' && u.pessoa ? u.pessoa : '',
    u.banco ? (u.banco === '-' ? 'Sem banco' : (bankOf(u.banco) || {}).nome || '') : 'Todos os bancos', u.gSemBens ? 'Sem bens' : '', u.gIR ? 'Sem o IR' : ''].filter(Boolean).join(' · ');
  // O Filtros num cartão (.card.upper-list), como no Caixa
  page = doMerge(page, html`<div class="card upper-list">${filtersHtml('invest', filVal, fil)}${groupByHtml('invest', INV_GROUP_BY, invGroupBy(), k => ({ 'data-a': 'inv-agrupar', 'data-v': k }))}</div>`);
  page = doMerge(page, (u.filtro === 'terc' && nThird && iaOn()) ? html`<button class="btn out is-wide ai-balances-btn" data-a="ia-saldos" data-v="${u.pessoa || ''}">${ic('ia', 'ic-s')}Atualizar investimentos${u.pessoa ? ' de ' + asText(u.pessoa) : ''} com IA</button>` : '');
  const l = filteredList();
  const total = l.reduce((s, x) => s + x.v, 0);
  const month = l.reduce((s, x) => s + yieldsMonth(x.v, annualRate(x.i)), 0);
  // os bens do InventarIA aparecem como um cartão só de leitura (o valor muda lá), nos seus e em Todos
  const q = noAccent(u.busca || '');
  const withAssets = !u.gSemBens && u.filtro !== 'terc' && !u.banco && !u.pessoa, assetsCard = assetsOn() && withAssets && (!q || ['bens da casa', 'inventaria'].some(t => hasAll(t, q)));
  // No Nenhum, um grupo só
  const how = invGroupBy(), groupsBy = !!(l.length || assetsCard);
  // o Abrir tudo dos grupos, no título da Carteira, à direita
  page = doMerge(page, html`<section class="card invest-sec" id="inv-carteira"><div class="rot">${labelIc('wallet')}<span class="rot-t">Carteira</span><b>${brl(total + (assetsCard ? S.bens.hoje || 0 : 0), 0)}</b>${groupsBy ? html`<button type="button" class="fold-all-button dt-rot" data-cabecas="#inv-carteira .invest-group > .cash-group-h" data-escopo="#inv-carteira" hidden></button>` : ''}</div>
    <div class="summary-list"><span>${merge([plural(l.length, 'investimento', 'investimentos'), `rende ≈ ${brl(month, 0)}/mês`, assetsCard && `mais ${brl(S.bens.hoje || 0, 0)} em bens`])}</span>${assetsCard && S.bens.hoje ? html`<b>${brl(total, 0)}</b>` : ''}</div>${withAssets && !q ? noAssetsNotice() : ''}
    ${groupsBy ? walletGroups(l, how, assetsCard) : html`<div class="empty-text">${q ? nothingFound({ 'data-a': 'busca-limpar' }) : 'Nenhum investimento com esse filtro. Escolha outro em Filtros.'}</div>`}</section>`);
  const g = chartList();
  const sec = (id, iconName, title, body, hue = '') => html`<section class="card invest-sec" id="inv-${id}"><div class="rot">${labelIc(iconName, hue)}<span class="rot-t">${title}</span></div>${body}</section>`;
  page = doMerge(page, reserveCard(sec));
  const contribution = sec('aporte', 'repeat', 'Aporte por mês', contributionInfo(filterScope() === 'terc' ? 0 : monthlyContribution()));
  if (!g.length && !withAssetsG()) return doMerge(page, sec('evolucao', 'trend', 'Evolução', html`<div class="empty-text">Nada nesse filtro.</div>`), contribution);
  const v = variationSentence(g);  // A frase e o sinal da Evolução do patrimônio dos Gráficos
  return doMerge(page, sec('evolucao', 'trend', 'Evolução', chunks([v.html, trendGraph(g)]), v.tom), contribution, sec('divisao', 'chart-column', 'Divisão', compositionGraph(g)));
}
/* Quantos meses a casa vive com o que dá para sacar na hora. Contam os seus com liquidez diária, sem ações, ouro e bens; o gasto é o do meio dos
   últimos 6 meses fechados, mais a parte por mês do que vence de vez em quando. O emergency_fund.py */
const RESERVE_OUTSIDE = ['acoes', 'fii', 'ouro', 'bens'];
const entryExpense = l => l.ajuste || isContribution(l) || l.vinculo || l.desconto || isInflow(l) ? 0 : outputValue(l);
function usualExpense() {
  const recs = recById(), tot = [];
  for (let k = 1; k <= 6; k++) {
    const t = periodEntries(addYm(compToday(), -k)).reduce((s, l) => s + (l.recorrencia && recurringMonths(recs.get(l.recorrencia) || {}) > 1 ? 0 : entryExpense(l)), 0);
    if (t > 0) tot.push(t);
  }
  tot.sort((a, b) => a - b);
  const n = tot.length;
  return n ? round2((tot[(n - 1) >> 1] + tot[n >> 1]) / 2 + everyNowAndThen(false).reduce((s, x) => s + x.valor / x.n, 0)) : 0;
}
function homeReserve() {
  const expense = usualExpense();
  if (!expense || !byScope('meu').length) return null;
  const items = byScope('meu').filter(i => i.liquidez === 'diaria' && !RESERVE_OUTSIDE.includes(i.tipo) && i.indexador !== 'deprecia')
    .map(i => ({ i, v: round2(todayValue(i)) })).sort((a, b) => b.v - a.v || a.i.nome.localeCompare(b.i.nome));
  const has = round2(items.reduce((s, x) => s + x.v, 0)), meta = S.d.ajustes.reserva_meta || 6;
  return { tem: has, gasto: expense, meses: Math.floor(Math.round(has / expense * 1e4) / 1e4), meta, falta: Math.max(0, Math.ceil(round2(meta * expense - has))), itens: items };
}
const coversMonths = n => n < 1 ? 'menos de 1 mês' : plural(n, 'mês', 'meses');
// é da casa toda: some com o filtro de um banco, de uma pessoa ou na busca
function reserveCard(sec) {
  const u = S.ui, r = u.filtro === 'terc' || u.banco || u.pessoa || u.busca ? null : homeReserve();
  if (!r) return '';
  const pct = Math.min(100, Math.round(r.tem / (r.meta * r.gasto) * 100));
  return sec('reserva', 'umbrella', 'Reserva', html`<p class="g-txt${r.falta ? '' : ' bom'}">A reserva cobre ${coversMonths(r.meses)} de gastos.${r.falta ? ` Faltam ${brl(r.falta, 0)} para ${coversMonths(r.meta)}.` : ''}</p>
    <span class="benefit-bar result-bar" role="progressbar" aria-label="Meta de ${coversMonths(r.meta)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></span>
    <div class="stat-duo"><div><span>Dá para sacar</span><b>${brl(r.tem, 0)}</b><small>a meta é de ${coversMonths(r.meta)}</small></div>
      <div><span>Gasto por mês</span><b>${brl(r.gasto, 0)}</b><small>num mês comum</small></div></div>
    <div class="btns year-btns"><button class="btn out" data-a="reserva-ajustar">${ic('sliders')}Mudar a meta</button></div>`, r.falta ? '' : 'bom');
}
export function openReserve() {
  openSheet(() => {
    const r = homeReserve(), v = S.d.ajustes.reserva_meta || 6, ready = [3, 6, 12], other = !ready.includes(v) || S.resOutro;
    const bt = n => html`<button class="${!other && v === n ? 'on' : ''}" role="radio" aria-checked="${!other && v === n}" data-a="reserva-meta" data-v="${n}">${ic('calendar', 'ic-s')}${n} meses</button>`;
    return { titulo: 'Reserva', icone: 'umbrella', corpo: html`<div class="form-field"><div class="lbl">${ic('target', 'ic-s')}Meta</div>
        <div class="seg mini" data-choice-grid role="radiogroup" aria-label="Meta">${ready.map(bt)}${btOther(other, { role: 'radio', 'aria-checked': !!other, 'data-a': 'reserva-outro' })}</div>
        ${other ? otherNum(v, { 'data-reserva-meta': '', 'aria-label': 'Quantos meses' }, { antes: '', depois: v === 1 ? 'mês' : 'meses' }) : ''}</div>
      <div class="form-field"><div class="lbl">${ic('wallet', 'ic-s')}O que conta</div>
        ${r && r.itens.length ? r.itens.map(x => html`<button class="bank-row" data-a="inv" data-id="${x.i.id}"><span class="home" style="--c:${colorOk(bankOf(x.i.banco)?.cor) || 'var(--c0)'}">${(x.i.nome || '?').slice(0, 1).toUpperCase()}</span>
          <div class="op-t"><b>${x.i.nome}</b></div><span class="op-n">${brl(x.v, 0)}</span></button>`) : html`<p class="help-text" style="margin:0">Nenhum investimento seu com liquidez diária.</p>`}
        <div class="help-text">Ações, ouro e bens ficam de fora: podem valer menos no dia de vender.</div></div>` };
  }, () => { S.resOutro = false; });
}
// o «De quem» dos gráficos sai do Filtros; com um banco ou uma pessoa, só os dele
export const filterScope = () => S.ui.filtro === 'meus' ? 'meu' : S.ui.filtro === 'terc' ? 'terc' : 'tudo';
export function chartList() {
  const u = S.ui;
  let l = byScope(filterScope()).filter(i => !(u.gSemBens && i.tipo === 'bens'));
  if (u.filtro === 'terc' && u.pessoa) l = l.filter(i => owner(i) === u.pessoa);
  if (u.banco) l = l.filter(i => (i.banco || '-') === u.banco);
  return l;
}
// O Abrir tudo e um toque num atalho (o Rende por mês do Agora, o Maior banco) levam à seção, aberta
export function investFocus() {
  const k = S.invFoco;
  S.invFoco = null;
  if (!k || S.ui.tab !== 'investimentos') return;
  const card = document.getElementById('inv-' + k);
  if (!card) return;
  if (card.classList.contains('folded')) toggleFold(card.querySelector(':scope > .rot'));
  card.scrollIntoView({ block: 'start' });
}
function inventariaAssetsCard() {
  const b = S.bens;
  return html`<button class="invest invest-ro" data-resultado data-a="bens" style="--c:var(--c4)" aria-label="Bens da casa, do InventarIA, só leitura">
    <div class="invest-top"><div class="invest-name">Bens da casa</div><div class="invest-value">${brl(b.hoje)}</div></div>
    <div class="invest-meta"><i></i>InventarIA · ${plural(b.n, 'item', 'itens')}</div>
    <div class="tags"><span class="tag">${ic('lock')}Só leitura</span><span class="tag mine">${ic('user')}Meu</span></div>
    <div class="invest-footer"><span>${b.perde_ano > 0 ? `perde ≈ ${brl(b.perde_ano / 12)} por mês` : b.perde_ano < 0 ? `valoriza ≈ ${brl(-b.perde_ano / 12)} por mês` : 'mantém o valor'}</span><span>o valor muda no InventarIA</span></div>
  </button>`;
}

export function invCard(i, v) {
  const h = today();
  const b = bankOf(i.banco);
  const dueD = pData(i.vencimento);
  const dv = pData(i.data_valor);
  let liq;
  if (i.tipo === 'bens' || i.tipo === 'dinheiro') liq = '';
  else if (dueD && dueD < h) liq = html`<span class="tag warning">${ic('alert')}Venceu ${fData(dueD)}</span>`;
  else if (i.liquidez === 'diaria') liq = html`<span class="tag">Liquidez diária</span>`;
  else liq = html`<span class="tag">${ic('calendar')}${dueD ? 'Vence ' + fData(dueD) : 'No vencimento'}</span>`;
  const r = annualRate(i);
  const stale = dv && daysBetween(dv, h) > 60 && i.indexador !== 'parado';
  // Os dois embaixo do cartão, os mesmos do Editar investimento (o Transferir só com outro investimento)
  const actions = html`<div class="invest-actions invest-actions-c"><button class="btn out" data-a="inv-aplicar" data-v="${i.id}">${ic('plus', 'ic-s')}Aplicar mais</button>
    ${S.d.investimentos.length > 1 ? html`<button class="btn out" data-a="inv-transferir" data-v="${i.id}">${ic('swap', 'ic-s')}Transferir</button>` : ''}</div>`;
  return html`<div class="invest-c" data-resultado style="--c:${colorOk(b?.cor) || 'var(--line-2)'}"><button class="invest" data-a="inv" data-id="${i.id}">
    <div class="invest-top"><div class="invest-name">${i.nome}</div><div class="invest-value">${brl(v)}</div></div>
    <div class="invest-meta"><i></i>${i.tipo === 'dinheiro' && !b ? 'Em espécie' : i.tipo === 'bens' ? `Bens · ${i.partes && i.partes.length > 1 ? plural(i.partes.length, 'categoria', 'categorias') : assetCatName(i.partes && i.partes.length ? i.partes[0].categoria : i.categoria_bem)}` : `${asText(investBank(i) || 'Sem banco')} · ${asText(kindOf(i.tipo).nome)}`}</div>
    <div class="tags"><span class="tag rate">${rateLabel(i)}</span>${tagOwner(i)}${liq}</div>
    <div class="invest-footer"><span>${r > 0 ? `≈ ${brl(yieldsMonth(v, r))} por mês` : r < 0 ? `perde ≈ ${brl(invLosesMonth(i, v))} por mês` : 'Não rende'}</span>
      <span style=${stale ? 'color:var(--danger)' : nothing}>${dv ? 'valor de ' + fDataC(dv) + (dv.getFullYear() !== h.getFullYear() ? '/' + String(dv.getFullYear()).slice(2) : '') : ''}</span></div>
  </button>${actions}</div>`;
}
