/* O Caixa: o mês, os filtros, o Selecionar e as linhas. */
import { nothingFound } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { header } from "../components/header.js";
import { numberValue } from "../components/number-choice.js";
import { codeRow } from "../components/payment-code.js";
import { foldTxt, hasAll } from "../components/search.js";
import { openSheet, confirm, closeSheet } from "../components/sheet.js";
import { render } from "../core/render.js";
import { persist } from "../core/save.js";
import { S } from "../core/state.js";
import { WEEKDAYS, findEntry, firstOpenMonth, addYm, writeOffLinked, catOf, compOf, compToday, compOn, accountOf, catColor, monthDay, isContribution, isInflow, isReversal, isRec, rangeComp, statementsOf, endComp, matchPurchase, mergePurchase, entriesBetween, capitalize, materialize, accountName, monthName, linkName, monthSummary, cashBalance, expectedBalance, signal, hasBox, hasDiscounts, partText, totalDiscounts, ymToday } from "../helpers/cash-math.js";
import { MONTHS, brl, colorOk, daysBetween, fData, fDataC, today, iso, merge, pData, plural, wasLeft, store } from "../helpers/format.js";
import { bankOf } from "../helpers/investments-math.js";
import { attrs, html, doMerge, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { cashCategories } from "./cash-categories.js";
import { cashFlow, piggyBanksCard } from "./cash-flow.js";
import { untilSameDay, longMonth } from "./charts.js";
import { discountsBlock } from "./income-deductions.js";
import { lateBills } from "./overdue.js";
import { tabsHtml } from "./report.js";

/* ------------------------------------------------------------------ Caixa (telas) */
export function cashMonth() { return S.ui.cxMes || compToday(); }
function navMonth(ym) {
  // Com O mês fecha, embaixo do nome, de que dia a que dia ele vai
  const sub = [compOn() ? rangeComp(ym) : '', ym === compToday() ? '' : 'voltar para hoje'].filter(Boolean).join(' · ');
  return html`<div class="month-nav"><button class="icbtn" data-a="cx-mes" data-v="-1" aria-label="Mês anterior">${ic('chevL')}</button>
    <button class="month-name" data-a="cx-mes" data-v="0">${ic('calendar', 'ic-s')}${capitalize(monthName(ym))}${sub ? html`<small>${sub}</small>` : ''}</button>
    <button class="icbtn" data-a="cx-mes" data-v="1" aria-label="Próximo mês">${ic('chev')}</button></div>`;
}

const CF_TABS = [['lista', 'Lançamentos', 'list-checks'], ['fluxo', 'Fluxo', 'fluxo'], ['categorias', 'Categorias', 'tag']];
export function cashScreen() {
  const u = S.ui;
  let page = doMerge(header('Caixa', html`<button class="icbtn" data-a="olho" aria-label="${S.oculto ? 'Mostrar' : 'Esconder'} valores">${ic(S.oculto ? 'eyeOff' : 'eye')}</button>`));
  page = doMerge(page, tabsHtml(CF_TABS, CF_TABS.some(([k]) => k === u.cxModo) ? u.cxModo : 'lista', 'cx-modo', 'Partes do Caixa', 'cx-abas'));
  if (!hasBox()) {
    return doMerge(page, html`<div class="empty-text"><b>Comece pelo que entra e sai todo mês.</b><br><br>
      <div class="btns"><button class="btn new-button" data-a="lanc-novo" data-v="despesa">${ic('minus')}Despesa</button>
      <button class="btn out" data-a="lanc-novo" data-v="receita">${ic('plus')}Recebimento</button>
      <button class="btn out" data-a="ia" data-v="caixa">${ic('ia')}Ler com IA</button></div></div>`, u.cxModo === 'fluxo' ? piggyBanksCard() : '');
  }
  if (u.cxModo === 'fluxo') return doMerge(page, cashFlow());
  if (u.cxModo === 'categorias') return doMerge(page, cashCategories());
  return doMerge(page, cashList());
}

function cashSummaryHTML(ym) {
  const r = monthSummary(ym), [name, value] = wasLeft(r.sobra);
  return html`<div class="cash-summary">
    <div><span>Entrou</span><b class="incoming">${brl(r.entrou, 0)}</b>${r.aEntrar ? html`<small>+ ${brl(r.aEntrar, 0)} a receber</small>` : ''}</div>
    <div><span>Saiu</span><b class="outgoing">${brl(r.saiu, 0)}</b>${r.aSair ? html`<small>+ ${brl(r.aSair, 0)} a pagar</small>` : ''}</div>
    <div><span>${name}</span><b>${value}</b><small>previsto ${brl(r.previsto, 0)}</small></div>${sameDayRow(ym)}</div>`;
}
// No mês de hoje, os gastos contra os do mês passado até o mesmo dia (o untilSameDay), no pé do Entrou, Saiu e Sobrou. Com O mês fecha noutro dia, só
// enquanto o mês do Caixa é o do calendário: a conta é a dos dias 1 até hoje
function sameDayRow(ym) {
  const c = ym === compToday() && ym === ymToday() ? untilSameDay() : null;
  if (!c) return '';
  const how = c.dif ? html`<b class="${c.dif > 0 ? 'outgoing' : 'incoming'}">${brl(Math.abs(c.dif), 0)} a ${c.dif > 0 ? 'mais' : 'menos'}</b> que` : 'o mesmo que';
  return html`<p class="cash-same">Até o dia ${c.dia}: ${how} em ${longMonth(c.antes)}</p>`;
}

const LATE_SHOWN = 30;  // quantas atrasadas de outros meses aparecem antes do Ver mais
function cashList() {
  const u = S.ui, ym = cashMonth(), current = ym === compToday(), hj = iso(today());
  // o Procurar e o cartão do Filtros e Agrupar por no alto, na largura toda; logo abaixo, o mês, o Entrou/Saiu/Sobrou e o saldo (no
  // computador, em uma linha só quando há espaço) e embaixo a lista na largura toda
  const balanceTxt = current ? 'Saldo em caixa hoje' : ym < compToday() ? 'Saldo no fim do mês' : 'Saldo previsto no fim do mês';
  const balanceV = current ? cashBalance() : ym < compToday() ? cashBalance(endComp(ym)) : expectedBalance(ym);
  const twoColumns = list => html`<div class="cash-two"><div class="cash-side">${navMonth(ym)}${cashSummaryHTML(ym)}<div class="cash-balance"><div><span>${balanceTxt}</span><b>${brl(balanceV)}</b>${current ? html`<small>${compOn() ? 'Em ' + monthDay(endComp(ym)) : 'No fim do mês'}: ${brl(expectedBalance(ym), 0)}</small>` : ''}</div>
    ${current ? html`<button class="btn small" data-a="cx-ajuste">${ic('sliders', 'ic-s')}Ajustar saldo</button>` : ''}</div></div><div class="cash-list" data-results>${list}</div></div>`;
  const CF_F = [['tudo', 'Tudo'], ['entradas', 'Entradas'], ['saidas', 'Saídas'], ['pendentes', 'A pagar e receber']];
  // O Filtros e o Agrupar por num cartão só (.card.upper-list)
  const filHtml = filtersHtml('caixa', (CF_F.find(([k]) => k === u.cxFiltro) || CF_F[0])[1], html`<div class="chips c4">${CF_F.map(([k, n]) =>
    html`<button class="chip${u.cxFiltro === k ? ' on' : ''}" data-a="cx-filtro" data-v="${k}">${ic({ tudo: 'layers', entradas: 'plus', saidas: 'minus', pendentes: 'clock' }[k], 'ic-s')}${n}</button>`)}</div>`);
  let itemList = entriesBetween(ym, ym), late = [], hiddenLate = 0;
  const q = foldTxt(u.cxBusca);
  if (u.cxFiltro === 'entradas') itemList = itemList.filter(isInflow);
  if (u.cxFiltro === 'saidas') itemList = itemList.filter(l => !isInflow(l));
  if (u.cxFiltro === 'pendentes') {
    itemList = itemList.filter(l => !l.pago);
    // no mês de hoje, tudo o que ficou para trás sem pagar ou receber aparece primeiro; e, no fim dele, o que vence nos próximos dias, como nos Avisos
    if (current) {
      const open = l => !l.pago && !l.ajuste && !l.vinculo && !l.desconto, nextYm = addYm(ym, 1);
      late = entriesBetween(firstOpenMonth(), addYm(ym, -1)).filter(l => open(l) && l.dc < hj);
      itemList = [...itemList, ...entriesBetween(nextYm, nextYm).filter(l => open(l) && daysBetween(today(), pData(l.dc)) <= numberValue('agora_dias'))];
    }
  }
  // O que se escreve no Procurar, na descrição, na categoria, na conta, no valor ou na obs
  if (q) { itemList = itemList.filter(l => entryById(l, q)); late = late.filter(l => entryById(l, q)); }
  if (late.length > LATE_SHOWN && !q && !u.cxAtrasadas) {  // as mais novas; as outras, no Ver mais. A fatura fica inteira
    const cut = late[late.length - LATE_SHOWN].dc;
    hiddenLate = late.length;
    late = late.filter(l => l.dc >= cut);
    hiddenLate -= late.length;
  }
  itemList = [...late, ...itemList];
  const statements = statementsOf(itemList);
  const inStatement = new Set(statements.flatMap(f => f.itens.map(l => l.id)));
  // impostos na fonte e despesas ligadas (plano de saúde) ficam dentro do recebimento; no filtro Saídas aparecem soltos
  const nests = u.cxFiltro !== 'saidas';
  const linkedOf = new Map();
  if (nests) {
    const recs = new Map(itemList.filter(l => isRec(l) && l.recorrencia).map(l => [l.recorrencia + '|' + compOf(l), l.id]));
    for (const x of itemList) if (!isRec(x) && x.vinculo) { const pid = recs.get(x.vinculo + '|' + compOf(x)); if (pid) { if (!linkedOf.has(pid)) linkedOf.set(pid, []); linkedOf.get(pid).push(x); } }
  }
  const inside = new Set([...linkedOf.values()].flat().map(x => x.id));
  const country = new Set(itemList.filter(l => hasDiscounts(l)).map(l => l.id));
  const loose = itemList.filter(l => !inStatement.has(l.id) && !inside.has(l.id) && !(nests && l.desconto && country.has(l.pai)));
  const how = cashGroupBy(), byCat = how === 'categoria', op = { data: how !== 'data', semCat: byCat, ano: true };
  const sel = selEntry(itemList, [...loose, ...statements.filter(f => byCat || S.ui.faturaAberta === f.k).flatMap(f => f.itens)]);
  const inputs = [
    ...loose.map(l => {
      const lig = linkedOf.get(l.id) || [], ds = nests && (country.has(l.id) || lig.length);
      const less = ds ? totalDiscounts(l) + lig.reduce((s2, x) => s2 + (+x.valor || 0), 0) : 0;
      return { dc: l.dc, html: chunks([entryRow(l, false, op), ds ? discountsBlock(l, lig) : '']), net: signal(l) * (+l.valor || 0) - less, ord: isRec(l) ? 0 : 1, l };
    }),
    // por Categoria, cada compra do cartão vai para a categoria dela; nos outros, a fatura é uma linha só
    ...(byCat ? statements.flatMap(f => f.itens.map(l => ({ dc: l.data || l.dc, html: entryRow(l, 'cartao', op), net: signal(l) * (+l.valor || 0), ord: 1, l })))
      : statements.map(f => ({ dc: f.dc, html: statementRow(f), net: -f.total, ord: 2, f }))),
  ].sort((a, b) => a.dc < b.dc ? -1 : a.dc > b.dc ? 1 : a.ord - b.ord);
  // o Procurar no alto da lista, com o Abrir tudo e o Fechar tudo ao lado; também no Nenhum
  const fold = html`<button type="button" class="fold-all-button" data-cabecas=".cash-group > .cash-group-h" data-escopo="#app" data-min="1" hidden></button>`;
  const search = html`<div class="search-line cash-search-line"><div class="search cash-search">${ic('search', 'ic-s')}<input id="cash-q" type="search" data-ui="cx-busca" .value=${valorVivo(u.cxBusca || '')} placeholder="Procurar" autocomplete="off" enterkeyhint="search" aria-label="Procurar nos lançamentos"><kbd aria-hidden="true">/</kbd>
    ${u.cxBusca ? html`<button class="icbtn mini" data-a="cx-busca-limpar" aria-label="Limpar a busca">${ic('x', 'ic-s')}</button>` : ''}</div>${fold}</div>`;
  const month = monthName(ym).split(' ')[0];
  const lateHead = u.cxFiltro !== 'pendentes' || !current || S.lsel || q ? '' : html`${lateBills().length > 1 || lateBills()[0]?.times > 1 ? html`<button class="btn late-several" data-a="late-open">${ic('list-checks')}Resolver várias atrasadas</button>` : ''}
    ${hiddenLate ? html`<button class="link op-all" data-a="late-more">${ic('chev', 'ic-s')}Ver mais ${plural(hiddenLate, 'atrasada', 'atrasadas')}</button>` : ''}`;
  const list = inputs.length ? chunks([lateHead, sel.cab, cashGroups(inputs, how, hj), sel.pe])
    : html`<div class="empty-text">${q ? nothingFound({ 'data-a': 'cx-busca-limpar' }, ` em ${month}`) : html`Nada ${u.cxFiltro === 'tudo' ? 'lançado' : 'com esse filtro'} em ${month}.<br><br>
      <button class="btn new-button" data-a="lanc-novo" data-v="despesa">${ic('plus')}Lançar</button>`}</div>`;
  return html`${search}<div class="card upper-list">${filHtml}${inputs.length ? cashGroupByHtml() : ''}</div>${twoColumns(list)}`;
}

/* --------- Agrupar por: o título pequeno que fecha o bloco (fechado, o escolhido ao lado), as escolhas numa barra só, do mesmo tamanho; cada grupo
   com o ícone, o nome, quantos e a soma, que fecha pelo título. O aparelho lembra (gerencia.agrupar, gerencia.agrupar-fechado e gerencia.cx-grupos). */
// O Nenhum por último, a lista sem os dias em cima, cada linha com a data. A lista toda num grupo só, Lançamentos, que fecha como os outros (com o
// Abrir tudo ao lado do Procurar)
const CF_GROUP_BY = [['data', 'Data', 'calendar'], ['categoria', 'Categoria', 'tag'], ['conta', 'Conta', 'bank'], ['situacao', 'Situação', 'clock'], ['nenhum', 'Nenhum', 'x']];
const cashGroupBy = () => { const v = store.get('agrupar', {}).caixa; return CF_GROUP_BY.some(o => o[0] === v) ? v : 'data'; };
// na primeira vez, sem a barra lateral, o Filtros e o Agrupar por do alto de uma lista começam fechados, com o escolhido ao lado do nome;
// no computador, abertos. Depois do primeiro toque, vale o que o aparelho guardou. O Horizonte, o Agrupar por da Divisão e o do Uso da IA
// ficam dentro do cartão deles, sem lista atrás: abertos
const withSide = () => matchMedia('(min-width: 1000px)').matches;
const ON_CARD = ['horizonte', 'divisao', 'uso'];
const closedTop = (where, key) => { const v = store.get(where, {})[key]; return v == null ? !withSide() && !ON_CARD.includes(key) : v === true; };
export const toggleTop = (where, key) => { const f = store.get(where, {}); f[key] = !closedTop(where, key); store.set(where, f); };
export function groupByHtml(key, options, current, attributes) {
  if (options.length < 2) return '';  // só com duas escolhas ou mais (com uma só, os grupos dela ficam)
  const shut = closedTop('agrupar-fechado', key);
  const name = (options.find(o => o[0] === current) || options[0])[1];
  return html`<div class="grouping${shut ? ' is-closed' : ''}"><button class="grouping-l" id="grouping-${key}" tabindex="-1" data-a="agrupar-dobra" data-v="${key}" aria-expanded="${!shut}">${ic('layers', 'ic-s')}<span>Agrupar por</span>${shut ? html`<span class="grouping-val">· ${name}</span>` : ''}</button>
    ${shut ? '' : html`<div class="seg grouping-seg" role="radiogroup" aria-labelledby="grouping-${key}" style="--n:${options.length}">${options.map(([k, n, i]) =>
      html`<button class="${k === current ? 'on' : ''}" role="radio" aria-checked="${k === current}" ${attrs(attributes(k))}>${ic(i, 'ic-s')}<span>${n}</span></button>`)}</div>`}</div>`;
}
// o bloco dos filtros, com o escolhido ao lado do nome quando fechado (o aparelho lembra) (o mesmo bloco, com outro nome e ícone, para o
// Horizonte da Evolução)
export function filtersHtml(key, val, body, title = 'Filtros', iconName = 'sliders-horizontal') {
  const shut = closedTop('filtros-fechado', key);
  return html`<div class="grouping filters${shut ? ' is-closed' : ''}"><button class="grouping-l" id="filters-${key}" tabindex="-1" data-a="filtros-dobra" data-v="${key}" aria-expanded="${!shut}">${ic(iconName, 'ic-s')}<span>${title}</span>${shut ? html`<span class="grouping-val">· ${val}</span>` : ''}</button>
    ${shut ? '' : html`<div class="filters-body">${body}</div>`}</div>`;
}
const cashGroupByHtml = () => S.lsel ? '' : groupByHtml('caixa', CF_GROUP_BY, cashGroupBy(), k => ({ 'data-a': 'cx-agrupar', 'data-v': k }));
// As linhas de cada grupo numa .cash-items, cada uma (com os descontos ou as compras da fatura aberta) numa .cash-it; no computador, em duas colunas; no
// celular, como antes
function cashGroups(inputs, how, hj) {
  const closed = new Set(store.get('cx-grupos', []));
  const key = {
    categoria: e => e.l.ajuste ? '_ajuste' : catOf(e.l.categoria) ? e.l.categoria : '',
    conta: e => ((e.f ? e.f.conta : e.l.conta) && accountOf(e.f ? e.f.conta : e.l.conta) ? (e.f ? e.f.conta : e.l.conta) : ''),
    situacao: e => (e.f ? e.f.pago : e.l.pago) ? 'pago' : e.dc < hj ? 'atras' : 'pend',
    data: e => e.dc,
    nenhum: () => 'todos',
  }[how];
  const info = k => {
    // Cada dia é um grupo que fecha, como os outros, na ordem dos dias
    if (how === 'data') { const d = pData(k); return [`${k === hj ? 'Hoje' : WEEKDAYS[d.getDay()]}, ${d.getDate()} de ${MONTHS[d.getMonth()]}${k.slice(0, 4) !== cashMonth().slice(0, 4) ? ' de ' + k.slice(0, 4) : ''}`, 'calendar', k === hj ? 'var(--accent)' : '#B5B9C2']; }
    if (how === 'categoria') return k === '_ajuste' ? ['Ajuste de saldo', 'sliders', '#B5B9C2'] : k ? [catOf(k).nome, 'tag', catColor({ categoria: k })] : ['Sem categoria', 'tag', '#B5B9C2'];
    if (how === 'conta') { const c = accountOf(k); return c ? [accountName(c), c.cartao ? 'card' : 'bank', colorOk(bankOf(c.banco)?.cor) || '#B5B9C2'] : ['Sem conta', 'wallet', '#B5B9C2']; }
    if (how === 'nenhum') return ['Lançamentos', 'list-checks', 'var(--accent)'];
    return { atras: ['Atrasados', 'alert', 'var(--danger)'], pend: ['A pagar e receber', 'clock', 'var(--third)'], pago: ['Pagos e recebidos', 'check', 'var(--good)'] }[k];
  };
  const m = new Map();
  for (const e of inputs) { const k = key(e); if (!m.has(k)) m.set(k, []); m.get(k).push(e); }
  const total = es => es.reduce((s2, e) => s2 + e.net, 0);
  const order = how === 'data' ? [...m.keys()] : how === 'situacao' ? ['atras', 'pend', 'pago'].filter(k => m.has(k))
    : [...m.keys()].sort((a, b) => (a === '') - (b === '') || (how === 'categoria' ? Math.abs(total(m.get(b))) - Math.abs(total(m.get(a))) : info(a)[0].localeCompare(info(b)[0], 'pt-BR')));
  return chunks(order.map(k => {
    const es = m.get(k), [name, iconName, color] = info(k), net = total(es), id = how + ':' + (k || '-'), off = closed.has(id);
    return html`<section class="cash-group${how === 'data' ? ' day' : ''}${off ? ' is-closed' : ''}"><button class="cash-group-h" tabindex="-1" data-a="cx-grupo" data-v="${id}" aria-expanded="${!off}">
      <span class="home" style="--c:${color}">${ic(iconName)}</span><span class="cash-group-t"><b>${name}</b><span>${plural(es.length, 'lançamento', 'lançamentos')}</span></span>
      <span class="cash-group-v ${net >= 0 ? 'incoming' : 'outgoing'}">${net >= 0 ? '+' : '−'} ${brl(Math.abs(net), 0)}</span></button>${off ? '' : html`<div class="cash-items">${es.map(e => html`<div class="cash-it">${e.html}</div>`)}</div>`}</section>`;
  }));
}

/* --------- Selecionar (como no InventarIA, no ResolvIA e no MemorIA): marcar vários lançamentos e mudar de uma vez a categoria e a situação, ou
   apagar, com o Desfazer. Uma seleção é de um tipo só (despesas ou recebimentos); os descontos, as despesas que dão baixa com um recebimento, os
   ajustes e os aportes ficam de fora (têm regras próprias). Um fixo do mês ainda não lançado é lançado com a mudança; apagar um fixo tira só o deste
   mês, e uma parcela, só ela. Vale só para o que está na lista (mudou o mês ou o filtro, sai o que sumiu); o Voltar do celular sai. */
// O lançamento casa com o Procurar (sem acento nem maiúscula): a descrição, a categoria, a conta, a obs ou o valor
export function entryById(l, q) {
  const cat = l.ajuste ? 'Ajuste de saldo' : (catOf(l.categoria)?.nome || 'Sem categoria');
  const c = accountOf(l.conta), v = +l.valor || 0;
  const txt = [l.descricao, cat, c ? accountName(c) : '', l.obs, partText(l).replace(/\u00a0/g, ' '), brl(v), brl(v, 0), String(v).replace('.', ',')].join(' ');
  return hasAll(foldTxt(txt), q);
}
const canSelect = l => !String(l.id).startsWith('d:') && !l.desconto && !(l.vinculo && !isRec(l)) && !l.ajuste && !isContribution(l);
let LSEL_KIND = '';
const NO_BRAND = html`<span class="brand-logo-slot" aria-hidden="true"></span>`;  // A coluna da marca, na linha que não se marca
function selEntry(itemList, visible) {
  const LS = S.lsel;
  if (!LS) {
    LSEL_KIND = '';
    const n = itemList.filter(l => !l.desconto).length;
    // O Abrir tudo e o Fechar tudo dos grupos foram para o lado do Procurar
    const selBt = itemList.some(canSelect) ? html`<button class="btn small" data-a="lsel-comecar">${ic('list-checks', 'ic-s')}Selecionar</button>` : '';
    return { cab: selBt ? html`<div class="lsum"><span>${plural(n, 'lançamento', 'lançamentos')}</span>${selBt}</div>` : '', pe: '' };
  }
  const ofList = new Map(itemList.filter(canSelect).map(l => [l.id, l]));
  for (const id of [...LS]) if (!ofList.has(id)) LS.delete(id);
  const markedItems = [...LS].map(id => ofList.get(id));
  const vis = visible.filter(canSelect);
  // nada marcado: qualquer um pode ser o primeiro (e o Todos marca os do tipo do primeiro da lista)
  LSEL_KIND = markedItems.length ? markedItems[0].tipo : '';
  const theyCan = vis.filter(l => l.tipo === (LSEL_KIND || (vis[0] || {}).tipo));
  S.lselPodem = theyCan.map(l => l.id);
  const n = LS.size, allItems = n > 0 && theyCan.every(l => LS.has(l.id)), total = markedItems.reduce((s, l) => s + (+l.valor || 0), 0);
  const name = plural(n, 'lançamento', 'lançamentos');
  return {
    cab: html`<div class="lsum sel"><button class="icbtn" data-a="lsel-fim" aria-label="Cancelar seleção">${ic('x')}</button><span class="sel-n">${n ? plural(n, 'selecionado', 'selecionados') : 'Selecionar'}</span>${n ? html`<b>${brl(total)}</b>` : ''}
      <button class="btn small" data-a="lsel-todos" ?disabled=${!theyCan.length}>${ic('list-checks', 'ic-s')}${allItems ? 'Nenhum' : 'Todos'}</button></div>`,
    pe: html`<div class="selbar"><button class="btn risk" data-a="lsel-apagar" ?disabled=${!n}>${ic('trash', 'ic-s')}Apagar</button><button class="btn pri" data-a="lsel-alterar" ?disabled=${!n}>${ic('edit', 'ic-s')}${n ? 'Alterar ' + name : 'Alterar'}</button></div>`,
  };
}
const lselMarked = () => {
  if (!S.lsel) return [];
  return [...S.lsel].map(id => findEntry(id)).filter(Boolean);
};
export function lselStart(id) {
  S.lsel = new Set(id ? [id] : []);
  try { history.pushState({ lsel: 1 }, ''); } catch { /* sem histórico */ }
  render();
}
export function lselEnd() {
  if (history.state && history.state.lsel) { try { history.back(); return; } catch { /* ok */ } }
  S.lsel = null;
  render();
}
export let LT = null;
const LT_KEEP = '__manter__';
export function lselEdit() {
  const ls = lselMarked();
  if (!ls.length) return;
  LT = { ids: ls.map(l => l.id), tipo: ls[0].tipo, cat: LT_KEEP, sit: LT_KEEP, cartao: ls.some(l => l.cartao) };
  openSheet(() => {
    const rec = LT.tipo === 'receita', n = plural(LT.ids.length, 'lançamento', 'lançamentos');
    const chip = (k, val, labelText, extra = null) => html`<button class="chip${LT[k] === val ? ' on' : ''}" data-a="lt-set" data-k="${k}" data-v="${val}" ${attrs(extra)}>${labelText}</button>`;
    const cats = S.d.categorias.filter(c => c.tipo === LT.tipo && c.id !== 'c-investimentos');
    let c = doMerge(html`<div class="form-field"><div class="lbl">Categoria</div><div class="chips" style="margin:0">${chip('cat', LT_KEEP, html`${ic('check', 'ic-s')}Manter`)}${cats.map(k =>
      chip('cat', k.id, html`<span class="boleto"></span>${k.nome}`, { style: `--c:${colorOk(k.cor) || '#B5B9C2'}` }))}</div></div>`);
    // no cartão, quem paga é a fatura
    c = doMerge(c, (!LT.cartao) ? html`<div class="form-field"><div class="lbl">Situação</div><div class="chips c3" style="margin:0">${chip('sit', LT_KEEP, html`${ic('check', 'ic-s')}Manter`)}${chip('sit', 'pago', chunks([ic('wallet', 'ic-s'), rec ? 'Recebido' : 'Pago']))}${chip('sit', 'aberto', chunks([ic('clock', 'ic-s'), rec ? 'A receber' : 'A pagar']))}</div></div>` : '');
    return { titulo: `Alterar ${n}`, icone: 'edit', corpo: c,
      pe: html`<button class="btn pri" data-a="lt-ok">${ic('check')}Salvar</button>` };
  });
}
export function lselSave() {
  const f = LT;
  if (!f) return;
  if (f.cat === LT_KEEP && f.sit === LT_KEEP) { closeSheet(); return; }
  const ls = f.ids.map(id => findEntry(id)).filter(Boolean);
  // Como no confirmPay (entravam pagos com R$ 0,00)
  const without = f.sit === 'pago' && !f.cartao ? ls.filter(l => !l.pago && !(+l.valor > 0)) : [];
  if (without.length) { toast(without.length > 1 ? `${without.length} lançamentos estão sem valor. Coloque o valor de cada um antes.` : `${without[0].descricao} está sem valor. Coloque o valor antes.`); return; }
  persist(d => mutBatch(d, ls, { categoria: f.cat === LT_KEEP ? null : f.cat, pago: f.sit === LT_KEEP || f.cartao ? null : f.sit === 'pago' }),
    `${plural(ls.length, 'lançamento alterado', 'lançamentos alterados')}`, true).then(ok => { if (!ok) return; closeSheet(); S.lsel = null; render(); });
}
// a mudança de vários de uma vez: a categoria e a situação; um fixo do mês ainda não lançado é lançado com ela
function mutBatch(d, ls, { categoria: category = null, pago: paid = null }) {
  for (const l of ls) {
    const change = {};
    if (category !== null && (l.categoria || '') !== category) change.categoria = category;
    if (paid !== null && !l.cartao && !!l.pago !== paid) change.pago = paid;
    if (!Object.keys(change).length) continue;
    let x;
    if (l.virtual) d.lancamentos.push(x = materialize(l, change));
    else { x = d.lancamentos.find(y => y.id === l.id); if (x) Object.assign(x, change); }
    if (x && 'pago' in change) { writeOffLinked(d, x); matchPurchase(d, x); }
  }
}
export function lselDelete() {
  const ls = lselMarked();
  if (!ls.length) return;
  const recurrings = ls.filter(l => l.recorrencia).length, installments = ls.filter(l => l.grupo).length, total = ls.reduce((s, l) => s + (+l.valor || 0), 0);
  const note = [recurrings ? (recurrings === 1 ? 'O fixo sai só deste mês' : 'Os fixos saem só deste mês') : '', installments ? (installments === 1 ? 'a parcela, só ela' : 'as parcelas, só elas') : ''].filter(Boolean).join('; ');
  confirm({ titulo: `Apagar ${plural(ls.length, 'lançamento', 'lançamentos')}?`, botao: 'Apagar', perigo: true,
    texto: html`<b>${plural(ls.length, 'lançamento', 'lançamentos')}</b>, ${brl(total)}.${note ? ' ' + note.charAt(0).toUpperCase() + note.slice(1) + '.' : ''} Uma cópia fica em Versões anteriores.`,
    acao: () => persist(d => deleteBatch(d, ls), `${plural(ls.length, 'lançamento apagado', 'lançamentos apagados')}`, true).then(ok => { if (ok) { S.lsel = null; render(); } }) });
}
export function deleteBatch(d, ls) {
  for (const l of ls) {
    if (l.recorrencia) {
      if (l.virtual) d.lancamentos.push(materialize(l, { pulado: true }));
      else { const x = d.lancamentos.find(y => y.id === l.id); if (x) x.pulado = true; }
    } else d.lancamentos = d.lancamentos.filter(x => x.id !== l.id);
  }
}
// segurar o dedo num lançamento (no celular, o contextmenu) começa o Selecionar com ele marcado, como nos outros apps
document.addEventListener('contextmenu', ev => {
  const row = ev.target.closest && ev.target.closest('.cash-list .entry[data-id]');
  if (!row || S.lsel) return;
  const l = findEntry(row.dataset.id);
  if (!l || !canSelect(l)) return;
  ev.preventDefault();
  try { navigator.vibrate && navigator.vibrate(12); } catch { /* sem vibração */ }
  lselStart(l.id);
});

// dentroFatura: true (a linha dentro da fatura aberta) ou 'cartao' (a compra do cartão solta, no Agrupar por Categoria: com a conta e a data da
// compra, sem a baixa, que é a da fatura); op.data põe a data na frente (nos outros agrupamentos) e op.semCat tira a categoria (no Agrupar por
// Categoria, o grupo já diz)
export function entryRow(l, insideStatement, op = {}) {
  const cat = catOf(l.categoria);
  const catName = l.ajuste ? 'Ajuste de saldo' : (cat?.nome || 'Sem categoria');
  const behind = !l.pago && (l.dc || l.data) < iso(today());
  const rec = isRec(l);
  const account = insideStatement !== true && l.conta ? accountName(accountOf(l.conta)) + (l.cartao ? ' · cartão' : '') : '';
  // No Procurar do Agora e no Caixa (op.ano), a data de outro ano com o ano
  const when = op.data && !insideStatement && l.dc ? (op.ano && l.dc.slice(0, 4) !== String(today().getFullYear()) ? fData(pData(l.dc)) : fDataC(pData(l.dc)))
    : insideStatement === 'cartao' ? fDataC(pData(l.data)) : '';
  const extras = [l.parcela ? 'parcela\u00a0' + l.parcela : '', l.recorrencia ? 'fixo' : '', insideStatement === true ? fDataC(pData(l.data)) : '',
    l.desconto ? 'descontado de ' + (l.paiDesc || 'recebimento') : '', l.vinculo && !isRec(l) ? 'baixa com ' + linkName(l) : ''].filter(Boolean);
  const apo = isContribution(l);
  const state = op.tag ? html`<span class="tag warning">${op.tag}</span>` : l.pago || insideStatement || l.desconto || l.vinculo ? '' : html`<span class="tag ${behind ? 'warning' : 'pending'}">${behind ? (rec || apo ? 'Atrasado' : 'Atrasada') : (isReversal(l) ? 'A descontar' : rec ? 'A receber' : apo ? 'A aplicar' : 'A pagar')}</span>`;
  // como no CronologIA: o que já foi pago fica verde, com o visto; o que falta tem o círculo do lado para dar baixa
  const lowers = !insideStatement && !l.desconto && !l.vinculo && !l.ajuste;
  const verbWord = rec ? 'Recebi' : apo ? 'Apliquei' : 'Paguei', done = rec ? 'Recebido' : apo ? 'Aplicado' : 'Pago';
  const LS = S.lsel, can = LS && canSelect(l) && (!LSEL_KIND || l.tipo === LSEL_KIND), on = can && LS.has(l.id);
  // A marca do Selecionar é o primeiro da linha, antes da inicial; fora da seleção, o visto da baixa continua no fim
  const selBrand = !LS ? '' : can ? html`<span class="brand-logo${on ? ' on' : ''}" aria-hidden="true">${ic('check')}</span>` : NO_BRAND;
  const brand = LS ? ''
    : !lowers ? '' : l.pago ? html`<span class="watched on" role="img" aria-label="${done}" title="${done}">${ic('check')}</span>`
    : html`<button class="watched${behind ? ' behind' : ''}" data-a="lanc-pagar" data-id="${l.id}" aria-label="${verbWord}: ${l.descricao}" title="${verbWord}">${ic('check')}</button>`;
  const action = !LS ? { 'data-a': 'lanc' } : can ? { 'data-a': 'lsel-marcar', 'aria-pressed': on } : { 'aria-disabled': 'true' };
  return html`<div class="entry${insideStatement === true ? ' sub' : ''}${lowers && l.pago ? ' completed' : ''}${LS && !can ? ' outside' : ''}${on ? ' checked' : ''}" data-resultado ${attrs(action)} data-id="${l.id}" role="button" tabindex="0">${selBrand}
    <span class="home${apo ? ' contribution' : ''}" style="--c:${catColor(l)}">${apo ? ic('wallet') : (l.descricao || '?').slice(0, 1).toUpperCase()}</span>
    <span class="entry-m"><span class="entry-t"><b>${l.descricao}</b><span>${merge([when, op.semCat ? '' : catName, partText(l), account, ...extras])}</span></span>
    <span class="entry-d"><b class="${rec ? 'incoming' : 'outgoing'}">${rec ? '+' : '−'} ${brl(+l.valor || 0)}</b>${state}</span></span>${brand}
  </div>${LS || insideStatement ? '' : codeRow(l)}`;
}

// «Fatura Banco Lua» e embaixo, com a seta de tudo o que abre, «Ana · vence 02/12 · 3 compras» (a 390 px, o nome e a data ficavam atrás do «…» e o
// que sobrava era «toque para ver»); as compras com os estornos, «3 compras e 1 estorno»
export function statementItems(f) {
  const e = f.itens.filter(isReversal).length, n = mergePurchase(f.itens).length - e;
  return [n ? plural(n, 'compra', 'compras') : '', e ? plural(e, 'estorno', 'estornos') : ''].filter(Boolean).join(' e ');
}
function statementRow(f) {
  const c = accountOf(f.conta);
  const opened = S.ui.faturaAberta === f.k;
  const behind = !f.pago && f.dc < iso(today());
  const items = f.itens.toSorted((a, b) => a.data < b.data ? -1 : 1);
  return html`<div class="entry invoice${opened ? ' is-open' : ''}${f.pago ? ' completed' : ''}" data-resultado data-a="fatura-abrir" data-v="${f.k}" role="button" tabindex="0" aria-expanded="${opened}">${S.lsel ? NO_BRAND : ''}
    <span class="home" style="--c:${colorOk(bankOf(c?.banco)?.cor) || '#B5B9C2'}">${ic('card', 'ic-s')}</span>
    <span class="entry-m"><span class="entry-t"><b>Fatura ${c ? c.bancoNome : accountName(c)}</b><span class="invoice-opener">${ic('chev', 'ic-s')}${merge([c?.pessoa, 'vence\u00a0' + fDataC(pData(f.dc)), statementItems(f).replace(/(\d) /g, '$1\u00a0')])}</span></span>
    <span class="entry-d"><b class="${f.total < 0 ? 'incoming' : 'outgoing'}">${f.total < 0 ? '+' : '−'} ${brl(Math.abs(f.total))}</b>${f.pago ? '' : html`<span class="tag ${behind ? 'warning' : 'pending'}">${behind ? 'Atrasada' : 'Aberta'}</span>`}</span></span>
    ${S.lsel ? '' : f.pago ? html`<span class="watched on" role="img" aria-label="Paga" title="Paga">${ic('check')}</span>` : html`<button class="watched${behind ? ' behind' : ''}" data-a="fatura-pagar" data-v="${f.k}" aria-label="Paguei a fatura ${accountName(c)}" title="Paguei">${ic('check')}</button>`}
  </div>${opened ? html`<div class="invoice-items">${items.map(l => entryRow(l, true))}</div>` : ''}`;
}
