/* A tela Início. */
import { nothingFound, whenToReturn } from "../api/server.js";
import { ic } from "../components/date-field.js";
import { header, scoreboard, whenDue } from "../components/header.js";
import { paintSide, renderNav } from "../components/nav.js";
import { foldTxt, moreLead, labelIc, hasAll } from "../components/search.js";
import { TOP_SHEET, openSheet, closeSheet } from "../components/sheet.js";
import { numberValue } from "../components/number-choice.js";
import { render } from "../core/render.js";
import { api, persist } from "../core/save.js";
import { S } from "../core/state.js";
import { LONG_MONTHS, addYm, monthlyContribution, everyTxt, compToday, compOn, compYm, cashDate, recurringDate, longDayText, monthDay, rangeComp, closesCfg, endComp, entriesBetween, recurringMonths, monthSummary, cashBalance, expectedBalance, hasBox, outputValue } from "../helpers/cash-math.js";
import { brl, daysBetween, fData, fDataC, today, iso, numf, pData, pct, plural, wasLeft } from "../helpers/format.js";
import { bankOf, owner, byScope, projectAhead, rateLabel, annualRate, kindOf, totalsList, todayValue } from "../helpers/investments-math.js";
import { cardsChart, chartsSortOrder } from "../shared/card-order.js";
import { manages } from "../shared/home-assistant.js";
import { attrs, asText, html, doMerge, keyed, chunks, valorVivo } from "../shared/lit.js";
import { bankNoticeAlerts } from "./bank-notices.js";
import { emailNotices } from "./bill-emails.js";
import { monthLimits } from "./cash-categories.js";
import { monthCash } from "./cash-flow.js";
import { energyTariffAlerts } from "./energy.js";
import { entryById, entryRow } from "./cash.js";
import { NOW_IDS, NOW_WATCHED, orderButton, brlG, chartsToShow, setNOWWATCHED } from "./charts.js";
import { round2 } from "./entry-form-parts.js";
import { benefitNotices } from "./goals.js";
import { noAssetsNotice, assetsOn } from "./house-goods.js";
import { varYear } from "./investment-form.js";
import { invCard } from "./investments.js";
import { billName, openBills } from "./overdue.js";
import { missingFin } from "./purchase-simulator.js";
import { refundNotices } from "./refunds.js";
import { hoursNotices, hoursCard } from "./salary-hours.js";
import { tipsCard } from "./saving-tips.js";

/* ------------------------------------------------------------------ Início */
export function startScreen() {
  const d = S.d;
  if (!d.investimentos.length && !hasBox()) return welcomeScreen();
  const h = today();
  const t = totalsList();
  const eye = html`<button class="icbtn" data-a="olho" aria-label="${S.oculto ? 'Mostrar' : 'Esconder'} valores">${ic(S.oculto ? 'eyeOff' : 'eye')}</button>`;
  let page = doMerge(header('Agora', eye), noticeDataCard());
  page = doMerge(page, d.exemplo ? sampleNotice() : '');
  // O alto fixo, como no InventarIA (o hero e o hero-side): o placar e, ao lado dele no computador, o Procurar com o Abrir tudo e o Fechar tudo à
  // direita (saiu a linha fina solta do alto, a .now-fold-all) e o Resumo embaixo dele; depois, os cartões na Ordem dos cartões (o cardsNow) e,
  // no fim, o botão dela. Com algo escrito no Procurar, os achados no lugar do Resumo e dos cartões.
  const q = foldTxt(S.ui.agoraBusca);
  if (!d.investimentos.length) {
    const r = monthSummary(compToday());
    page = doMerge(page, html`<div class="home-g only-box">${scoreboard({ cab: 'Saldo em caixa', data: fData(h), valor: numf(cashBalance(), 0), rotulo: `Saldo em caixa de ${brl(cashBalance(), 0)}`,
      cols: [['Entrou', brl(r.entrou, 0), 'incoming'], ['Saiu', brl(r.saiu, 0), 'outgoing'], [...wasLeft(r.sobra), true]] })}<div class="home-side">${searchNow()}</div></div>`);
    if (q) return doMerge(page, findsNow(q));
    // sem investimentos, o placar é o caixa: sem o Caixa do mês
    return doMerge(page, cardsNow({ horas: hoursCard() || null, fim: monthEndCard(), caixa: null, dicas: tipsNow(), avisos: noticesCard(noticesNow(h)) }));
  }

  // o patrimônio é só o seu: investimentos seus e, com o InventarIA, os bens da casa (o dinheiro de terceiros fica de fora)
  const B = assetsOn() ? S.bens : null;
  // bens: os do InventarIA e os seus cadastrados aqui (tipo Bens, um carro…); perdem valor e não contam como investido
  const mineList = byScope('meu'), myInv = mineList.filter(i => i.tipo !== 'bens'), tm = totalsList(myInv);
  const assetsT = (B ? B.hoje : 0) + mineList.filter(i => i.tipo === 'bens').reduce((a, i) => a + todayValue(i), 0), should = missingFin(), pat = tm.total + assetsT - should;
  const upper = scoreboard({
    cab: 'Patrimônio', data: fData(h), valor: numf(pat, 0), rotulo: `Patrimônio de ${brl(pat, 0)}`, aviso: noAssetsNotice(),
    cols: should ? [  // O que falta dos financiamentos
      ['Investido', brl(tm.total, 0), 'mine'],
      ...(assetsT > 0 ? [['Bens', brl(assetsT, 0)]] : []),
      ['Falta pagar', brl(should, 0), 'outgoing'],
      ...(assetsT > 0 ? [] : [['Por mês', (S.oculto ? '' : '+') + brl(tm.mes, 0), true]]),
    ] : assetsT > 0 ? [
      ['Investido', brl(tm.total, 0), 'mine'],
      ['Bens', brl(assetsT, 0)],
      ['Por mês', (S.oculto ? '' : '+') + brl(tm.mes, 0), true],
    ] : [
      ['Investimentos', String(myInv.length)],
      ['Bancos', String(new Set(myInv.map(i => i.banco).filter(Boolean)).size)],
      ['Por mês', (S.oculto ? '' : '+') + brl(tm.mes, 0), true],
    ],
  });
  const top = beside => html`<div class="home-g">${upper}<div class="home-side">${searchNow()}${beside}</div></div>`;  // um template só: o campo da busca é o mesmo ao escrever
  if (q) return doMerge(page, top(''), findsNow(q));

  // destaques
  const rows = [];
  // Só o rendimento do que é seu (o de terceiros fica no Invest, filtro Terceiros); sem nada seu, sem a linha
  if (tm.total > 0) rows.push(html`<button class="hl-row" data-a="inv-modo" data-v="evolucao"><div><div class="hl-k">${ic('trend', 'ic-s')}Rende por mês</div>
    <div class="hl-v">Média de ${pct(tm.rMed * 100)}% a.a.</div></div><div class="hl-n">${brl(tm.mes, 0)}<small>antes do IR</small></div></button>`);
  const recurrings = d.investimentos.filter(i => i.indexador !== 'estimado' && i.indexador !== 'parado');
  if (recurrings.length) {
    const best = recurrings.reduce((a, b) => annualRate(b) > annualRate(a) ? b : a);
    rows.push(html`<button class="hl-row" data-a="inv" data-id="${best.id}"><div><div class="hl-k">${ic('percent', 'ic-s')}Melhor rendimento</div>
      <div class="hl-v">${best.nome}</div></div><div class="hl-n">${pct(annualRate(best) * 100)}%<small>${rateLabel(best)}</small></div></button>`);
  }
  const withDue = expiring(h);
  if (withDue.length) {
    const { i, dt } = withDue[0];
    const days = daysBetween(h, dt);
    rows.push(html`<button class="hl-row" data-a="inv" data-id="${i.id}"><div><div class="hl-k">${ic('calendar', 'ic-s')}Vence primeiro</div>
      <div class="hl-v">${i.nome}</div></div><div class="hl-n${days <= 30 ? ' warning' : ''}">${days <= 90 ? whenDue(days) : fData(dt)}<small>${brl(todayValue(i), 0)}</small></div></button>`);
  }
  if (B) rows.push(html`<button class="hl-row" data-a="bens"><div><div class="hl-k">${ic('car', 'ic-s')}Bens da casa</div>
      <div class="hl-v">${plural(B.n, 'item', 'itens')} no InventarIA</div></div><div class="hl-n">${brl(B.hoje, 0)}<small>${varYear(B.perde_ano)}</small></div></button>`);
  const pb = {};
  for (const i of d.investimentos) pb[i.banco || ''] = (pb[i.banco || ''] || 0) + todayValue(i);
  const [bId, bVal] = Object.entries(pb).sort((a, b) => b[1] - a[1])[0] || [];
  if (bVal) {
    rows.push(html`<button class="hl-row" data-a="graf-comp" data-v="banco"><div><div class="hl-k">${ic('bank', 'ic-s')}Maior banco</div>
      <div class="hl-v">${bankOf(bId)?.nome || 'Sem banco'}</div></div><div class="hl-n">${pct(Math.round(bVal / t.total * 100))}%<small>${brl(bVal, 0)}</small></div></button>`);
  }
  const target = mineList.length ? mineList : d.investimentos;
  const apM = monthlyContribution();
  const pr = projectAhead(target, 1, apM, false).pts;
  const gain = pr[12].valor - pr[0].valor;
  rows.push(html`<button class="hl-row" data-a="inv-modo" data-v="evolucao"><div><div class="hl-k">${ic('chart', 'ic-s')}${mineList.length ? 'Seu dinheiro em 1 ano' : 'Em 1 ano'}</div>
    <div class="hl-v">${apM ? `Com aporte de ${brl(apM, 0)} por mês` : 'Sem novos aportes'}</div></div><div class="hl-n">${brl(pr[12].valor, 0)}<small>+${brl(gain, 0)}</small></div></button>`);
  // O cartão Resumo, que fecha pelo título como os outros (o applyFolds, pelo id)
  const summary = html`<section class="card flush hl-card" id="ini-resumo"><div class="rot">${labelIc('table')}<span class="rot-t">Resumo</span></div><div class="hl">${rows}</div></section>`;
  page = doMerge(page, top(summary));

  // o dinheiro de terceiros fica no Invest (filtro Terceiros), fora do Início

  // as Horas, o Fim do mês, o Caixa do mês e as Dicas, os Avisos por último (a ordem de sempre)
  return doMerge(page, cardsNow({ horas: hoursCard() || null, fim: hasBox() ? monthEndCard() : null, caixa: hasBox() ? homeCashCard() : null,
    dicas: tipsNow(), avisos: noticesCard(noticesNow(h)) }));
}
// os investimentos que ainda vão vencer, o mais perto primeiro
const expiring = h => S.d.investimentos.map(i => ({ i, dt: pData(i.vencimento) })).filter(x => x.dt && x.dt >= h).sort((a, b) => a.dt - b.dt);
const noticesCard = av => av.length ? html`<div class="card flush notices"><div class="rot">${labelIc('alert', 'notice')}<span class="rot-t">Avisos</span></div>${av.map(x => x.html)}</div>` : '';
/* Os Avisos e o número em vermelho do Agora (no menu do lado e na barra de baixo) saem desta lista, e um nunca discorda do outro. Cada aviso é {n,
   html}: n é quanto ele soma no número, 0 no que só avisa (a conta dos próximos dias, a fatura que a IA está lendo). */
function noticesNow(h = today()) {
  if (!S.d || (!S.d.investimentos.length && !hasBox())) return [];
  return [...emailNotices(), ...bankNoticeAlerts(), ...freeNotices(h), ...refundNotices(), ...cashNotices(h), ...hoursNotices(), ...energyTariffAlerts(), ...invNotices(h), ...benefitNotices(h), ...limitNotices()];
}
/* O teste grátis que acaba. Ele é um fixo que ainda não cobrou nada: a primeira vez é o dia em que acaba, e o fixo guarda o gratis {link}. De alguns dias
   antes (os das Opções) até uma semana depois, o Agora pergunta. O free_trials.py */
export const freeEnds = r => recurringDate(r, r.inicio);
const freeOpen = (h = today()) => S.d.recorrencias.filter(r => r.gratis && r.tipo !== 'receita' && !r.fim && pData(freeEnds(r)))
  .map(r => ({ r, dia: freeEnds(r), dias: daysBetween(h, pData(freeEnds(r))) })).filter(x => x.dias <= numberValue('teste_dias') && x.dias >= -7)
  .sort((a, b) => a.dia.localeCompare(b.dia) || a.r.descricao.localeCompare(b.r.descricao));
const whenFree = n => n < 0 ? 'acabou' : n === 0 ? 'acaba hoje' : n === 1 ? 'acaba amanhã' : `acaba em ${n} dias`;
const freeNotices = h => freeOpen(h).map(({ r, dias: days }) => notice(1, { 'data-a': 'gratis', 'data-id': r.id }, days < 1 ? 'warning' : 'third', 'hourglass',
  `O teste grátis ${whenFree(days)}`, r.descricao, html`<div class="op-n${days < 1 ? ' warning' : ''}">${brl(r.valor)}</div>`));
export function openFreebie(id) {
  openSheet(() => {
    const r = S.d.recorrencias.find(x => x.id === id), g = r && r.gratis, day = g && freeEnds(r), n = g ? daysBetween(today(), pData(day)) : 0;
    if (!g) return { titulo: 'Teste grátis', icone: 'hourglass', corpo: html`<p class="hit-says">Esse teste já foi resolvido.</p>` };
    return { titulo: 'Teste grátis', icone: 'hourglass', corpo: html`<div class="form-field"><p class="hit-says"><b>${r.descricao}</b> ${whenFree(n)}${n < 0 || n > 1 ? `, em ${longDayText(day)}` : ''}.</p>
        <div class="help-text">${n < 0 ? 'Agora custa' : 'Depois, custa'} ${brl(r.valor)} ${everyTxt(recurringMonths(r))}.</div></div>
        ${g.link ? html`<div class="form-field"><a class="btn out is-wide" href="${g.link}" target="_blank" rel="noopener noreferrer">${ic('external-link')}Abrir a página para cancelar</a></div>` : ''}`,
    pe: html`<button class="btn" data-a="gratis-cancelei" data-id="${id}">${ic('x')}Cancelei</button><button class="btn pri" data-a="gratis-fico" data-id="${id}">${ic('check')}Vou ficar</button>` };
  });
}
// Cancelei: o fixo sai com o que não foi pago; o que já foi cobrado continua no Caixa
export function resolveFree(id, stays) {
  const r0 = S.d.recorrencias.find(x => x.id === id);
  closeSheet();
  if (!r0 || !r0.gratis) return;  // Já respondido: o segundo toque trocaria o aviso com o Desfazer
  persist(d => {
    const r = d.recorrencias.find(x => x.id === id);
    if (!r) return;
    if (stays) { delete r.gratis; return; }
    d.lancamentos = d.lancamentos.filter(x => x.recorrencia !== id || x.pago);
    if (d.lancamentos.some(x => x.recorrencia === id)) { delete r.gratis; r.fim = d.lancamentos.filter(x => x.recorrencia === id).map(x => x.competencia).sort().at(-1); }
    else d.recorrencias = d.recorrencias.filter(x => x.id !== id);
  }, stays ? `${r0.descricao} fica nos seus fixos` : `${r0.descricao} saiu dos seus fixos`, true);
}
// A categoria que chegou a 90% do Limite por mês; só informa (0 no número), e o toque abre a categoria no Caixa
const limitNotices = () => monthLimits().map(({ c, v, lim }) => notice(0, { 'data-a': 'cat-limite', 'data-v': c.id }, v > lim ? 'warning' : 'third', 'gauge',
  `${asText(c.nome)} ${v > lim ? 'passou do' : v === lim ? 'chegou ao' : 'perto do'} limite`, `${brl(v, 0)} de ${brl(lim, 0)} neste mês`));
// uma linha dos Avisos: o ícone (com a cor), o título, a frase e, no fim, o valor
export const notice = (n, action, hue, iconName, title, text, value = '') => ({ n, html: html`<button class="op" ${attrs(action)}><div class="op-ic ${hue}">${ic(iconName)}</div>
  <div class="op-t"><b>${title}</b><span>${text}</span></div>${value}${ic('chev', 'chev')}</button>` });
// o número: com os Avisos escondidos na Ordem dos cartões, nenhum
export const numberNow = () => !S.d || cardsChart(S.d.ajustes.agora_ocultos, NOW_IDS).includes('avisos') ? 0 : noticesNow().reduce((a, x) => a + x.n, 0);
export let NUMBER = 0;
export function setNUMBER(v) { return (NUMBER = v); }  // o que está à vista (o renderNav)
export const badgeNow = () => NUMBER ? html`<span class="side-badge" aria-hidden="true">${NUMBER > 99 ? '99+' : NUMBER}</span>` : '';
export const speechNow = () => NUMBER ? { 'aria-label': `Agora: ${NUMBER === 1 ? '1 item precisa' : `${NUMBER} itens precisam`} de atenção` } : null;
// de minuto em minuto e ao voltar para o app (everyMinute): o número mudou?
export function checkNumber() {
  if (!S.d || numberNow() === NUMBER) return;
  if (S.ui.tab === 'inicio' && !TOP_SHEET) render(); else { renderNav(); paintSide(); }
}
// os dos investimentos: os que venceram, os que vencem hoje (os de amanhã avisam, sem contar), os que estão sem atualizar e os índices parados. O
// que vai vencer só avisa na véspera e no dia; Todos os do dia, e não só o primeiro
function invNotices(h) {
  const l = S.d.investimentos, names = xs => xs.map(i => i.nome).join(', '), do1 = xs => ({ 'data-a': 'inv', 'data-id': xs[0].id });
  if (!l.length) return [];
  const av = [], expiredItems = l.filter(i => { const v = pData(i.vencimento); return v && v < h; });
  if (expiredItems.length) av.push(notice(expiredItems.length, do1(expiredItems), 'warning', 'alert', expiredItems.length === 1 ? 'Um investimento venceu' : `${expiredItems.length} investimentos venceram`, names(expiredItems)));
  for (const days of [0, 1]) {
    const xs = expiring(h).filter(x => daysBetween(h, x.dt) === days).map(x => x.i);
    if (xs.length) av.push(notice(days ? 0 : xs.length, do1(xs), 'third', 'calendar', `${xs.length === 1 ? 'Vence' : 'Vencem'} ${whenDue(days)}`,
      `${names(xs)} · decida para onde vai o dinheiro`, html`<div class="op-n">${brl(xs.reduce((a, i) => a + todayValue(i), 0), 0)}</div>`));
  }
  const staleList = l.filter(i => i.indexador !== 'parado' && daysBetween(pData(i.data_valor) || h, h) > 60);
  if (staleList.length) av.push(notice(staleList.length, do1(staleList), 'neutro', 'clock', 'Atualize os valores', `${staleList.length === 1 ? staleList[0].nome + ' está' : staleList.length + ' investimentos estão'} sem atualizar há mais de 2 meses`,
    html`<div class="op-n">${staleList.length}</div>`));
  // Avisos são só o que pede uma ação: os índices ficam em Mais › Invest e só entram aqui parados há mais de 3 dias (o Banco Central sem responder),
  // para conferir ou digitar à mão; sem nada a fazer, nenhum cartão
  const ind = indicesNotice(S.d.indices, h);
  return ind ? av.concat({ n: 1, html: ind }) : av;
}
// as Dicas existem com o caixa e a opção ligada; sem dica hoje, o cartão fica de fora, mas a Ordem dos cartões o mostra
const tipsNow = () => hasBox() && S.d.ajustes.dicas !== false ? tipsCard() : null;
// O Procurar do Agora, igual aos outros do app (o do Caixa: a lupa, «Procurar» e o X no fim, com algo escrito), com o Abrir tudo e o Fechar tudo dos
// cartões que fecham à direita
function searchNow() {
  const v = S.ui.agoraBusca || '';
  return html`<div class="search-line home-search-line"><div class="search home-search">${ic('search', 'ic-s')}<input id="home-q" type="search" data-ui="ini-busca" .value=${valorVivo(v)} placeholder="Procurar" autocomplete="off" enterkeyhint="search" aria-label="Procurar nos lançamentos${S.d.investimentos.length ? ' e nos investimentos' : ''}"><kbd aria-hidden="true">/</kbd>
    ${v ? html`<button class="icbtn mini" data-a="ini-busca-limpar" aria-label="Limpar a busca">${ic('x', 'ic-s')}</button>` : ''}</div><button type="button" class="fold-all-button" data-cabecas=".card > .rot" data-escopo="#app" data-min="1" hidden></button></div>`;
}
// O que o Procurar acha: os lançamentos (o entryById do Caixa) do primeiro mês até o que vem, os mais novos primeiro, e os
// investimentos (o que o Procurar da Carteira olha), cada grupo no seu cartão; um toque abre o lançamento ou o investimento
const NOW_FINDS = 30;
function findsNow(q) {
  const d = S.d, end = addYm(compToday(), 1);
  const ini = d.lancamentos.filter(l => !l.pulado).map(l => compYm(cashDate(l))).reduce((a, b) => b < a ? b : a, compToday());
  const ls = hasBox() ? entriesBetween(ini, end).filter(l => entryById(l, q)).sort((a, b) => a.dc < b.dc ? 1 : a.dc > b.dc ? -1 : 0) : [];
  const invs = d.investimentos.filter(i => hasAll(foldTxt([i.nome, bankOf(i.banco)?.nome, kindOf(i.tipo).nome, owner(i), i.obs].join(' ')), q))
    .map(i => ({ i, v: todayValue(i) })).sort((a, b) => b.v - a.v);
  if (!ls.length && !invs.length) return html`<div class="empty-text home-nothing">${nothingFound({ 'data-a': 'ini-busca-limpar' })}</div>`;
  const C = {};
  if (ls.length) C.lanc = html`<section class="card home-findings" id="ini-achados-lanc"><div class="rot">${labelIc('receipt')}<span class="rot-t">Lançamentos</span><b>${ls.length}</b></div>
    <div class="home-findings-l">${ls.slice(0, NOW_FINDS).map(l => entryRow(l, false, { data: true, ano: true }))}</div>
    ${ls.length > NOW_FINDS ? html`<p class="note-text home-more">Os ${NOW_FINDS} mais recentes de ${ls.length}.</p>` : ''}</section>`;
  if (invs.length) C.inv = html`<section class="card home-findings" id="ini-achados-inv"><div class="rot">${labelIc('wallet')}<span class="rot-t">Investimentos</span><b>${invs.length}</b></div>
    <div class="home-findings-l">${invs.map(x => invCard(x.i, x.v))}</div></section>`;
  return html`<div data-results>${gridNow(Object.keys(C), C)}</div>`;
}
// A grade dos cartões de baixo: no computador, em linhas de dois, os dois com a altura do maior (o mesmo vão das colunas do
// placar e do Resumo); os Avisos na largura toda, com duas colunas por dentro, e o que fica sozinho numa linha também
function gridNow(ids, C) {
  let h = '', col = 0;
  ids.forEach((id, k) => {
    const wide = id === 'avisos', so = !wide && col === 0 && (k + 1 >= ids.length || ids[k + 1] === 'avisos');
    h = doMerge(h, html`<div class="home-c${wide || so ? ' home-wide' : ''}" data-agora="${id}">${keyed(id, C[id])}</div>`);
    col = wide || so ? 0 : 1 - col;
  });
  return h ? html`<div class="home-cards">${h}</div>` : '';
}
// Os cartões na Ordem dos cartões, sem os escondidos; null é o cartão que esta casa não tem (fora da janela) e '' o que não
// tem nada hoje (na janela, fora da tela). No fim, o botão da Ordem dos cartões (o dos Gráficos)
function cardsNow(C) {
  const aj = S.d.ajustes, oc = new Set(cardsChart(aj.agora_ocultos, NOW_IDS));
  setNOWWATCHED(chartsSortOrder(aj.agora_ordem, NOW_IDS).filter(id => C[id] != null));
  const ids = chartsToShow({ graficos_ordem: aj.agora_ordem, graficos_ocultos: aj.agora_ocultos }, NOW_IDS).filter(id => C[id]);
  const empty = !ids.length && NOW_WATCHED.some(id => oc.has(id) && C[id]) ? html`<div class="empty-text">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</div>` : '';
  return chunks([gridNow(ids, C), empty, orderButton('agora-ordem')]);
}

function indicesNotice(I, h) {
  const at = I && I.fonte === 'bcb' && I.auto !== false && I.atualizado_em ? new Date(I.atualizado_em) : null;
  if (!at || isNaN(at) || daysBetween(at, h) <= 3) return '';
  return html`<button class="op" data-a="tab" data-v="mais" data-ancora="indices"><div class="op-ic warning">${ic('trend')}</div>
    <div class="op-t"><b>Índices sem atualizar</b><span>${I.erro ? 'O Banco Central não responde' : 'Sem os do Banco Central'} desde ${fDataC(at)}</span></div>${ic('chev', 'chev')}</button>`;
}
// A previsão de gastos do mês (a conta é do servidor, calc.previsao_mes; pedida de novo quando os dados mudam ou o dia vira)
function requestForecast() {
  const day = iso(today());
  if (S.previsaoRev === S.d.rev && S.forecastDay === day) return;
  S.previsaoRev = S.d.rev;
  S.forecastDay = day;
  api.previsao().then(p => { S.previsao = p && p.mes === compToday() ? p : null; if (S.ui.tab === 'inicio' && !TOP_SHEET) render(); })
    .catch(e => { S.previsao = null; if (e.semRede) whenToReturn('previsao', () => { S.previsaoRev = null; requestForecast(); }); });
}
function forecastRow() {
  const p = S.previsao;
  if (!p || p.mes !== compToday() || !(p.previsto > 0)) return '';
  const diff = p.media > 0 ? Math.round((p.previsto - p.media) / p.media * 100) : null;
  return html`<div class="cash-card-footer cash-prev" id="cash-forecast"><span>Gasto previsto no mês <b>${brl(p.previsto, 0)}</b>${diff == null ? '' : ` · ${Math.abs(diff)}% ${diff >= 0 ? 'acima' : 'abaixo'} da média`}</span></div>`;
}
// O que entra no mês menos o que sai, pela data do caixa, e menos o dia a dia que ainda deve vir (o dia_a_dia do calc.previsao_mes, pedido ao
// servidor); a conta do calc.fim_do_mes
export function monthEnd(ym = compToday()) {
  const r = monthSummary(ym), p = S.previsao && S.previsao.mes === ym ? S.previsao : null;
  const day = p ? Math.max(0, +p.dia_a_dia || 0) : 0, ent = r.entrou + r.aEntrar, leaves = r.saiu + r.aSair;
  return Object.assign({}, r, { ent, sai: leaves, dia: day, res: round2(ent - leaves - day) });
}
// As Horas antes do Fim do mês (a ordem de sempre do NOW_CARDS; no computador, os dois lado a lado)
function monthEndCard() {
  if (!hasBox()) return '';
  requestForecast();
  const ym = compToday(), f = monthEnd(ym), h = today();
  if (!f.ent && !f.sai && !f.dia) return '';
  const r0 = Math.round(f.res), cls = r0 < 0 ? 'missing' : 'leftover';
  const says = r0 > 0 ? 'Vai sobrar' : r0 < 0 ? 'Vai faltar' : 'Fecha no zero', value = brl(Math.abs(f.res), 0);
  // Com O mês fecha, o mês acaba no dia escolhido (ou no salário)
  const days = Math.max(0, daysBetween(h, pData(endComp(ym))));
  const when = (days > 1 ? `Faltam ${days} dias` : days === 1 ? 'Falta 1 dia' : 'Último dia do mês')
    + (compOn() ? ` · fecha em ${monthDay(endComp(ym))}${closesCfg().modo === 'salario' ? ', com o salário' : ''}` : '');
  const scale = Math.max(f.ent, f.sai + f.dia, 1), w = v => `${(Math.max(0, v) / scale * 100).toFixed(2)}%`;
  const parts = l => l.filter(x => x[0] > 0.004).map(x => `${brl(x[0], 0)} ${x[1]}`).join(' · ');
  // O caixa que fica negativo em algum dia do mês (o monthCash, o sinal do Saldo em caixa), numa linha, em vermelho
  const cm = monthCash(h);
  const row = (k, name, total, bars, txt) => html`<div class="end-b ${k}"><div class="end-bk"><span>${name}</span><b>${brl(total, 0)}</b></div>
    <div class="end-rail" aria-hidden="true">${bars}</div>${txt ? html`<small>${txt}</small>` : ''}</div>`;
  return html`<div class="card end-month ${cls}" id="fim-mes"><div class="rot">${labelIc(r0 < 0 ? 'trendDown' : 'trend', cls)}<span class="rot-t">Fim de ${LONG_MONTHS[+ym.slice(5) - 1]}</span>
      <b class="end-rv">${r0 ? (r0 > 0 ? '+' : '−') + value : value}</b></div>
    <div class="end-hero"><span class="end-says">${says}</span><b class="end-v">${value}</b><span class="end-q">${when}</span></div>
    ${negativeCashLine(cm, 'end-neg')}
    ${row('incoming', 'Entra', f.ent, html`<i class="already" style="width:${w(f.entrou)}"></i><i class="next" style="width:${w(f.aEntrar)}"></i>`,
      parts([[f.entrou, 'já entrou'], [f.aEntrar, 'a receber']]))}
    ${row('outgoing', 'Sai', f.sai + f.dia, html`<i class="already" style="width:${w(f.saiu)}"></i><i class="next" style="width:${w(f.aSair)}"></i><i class="day" style="width:${w(f.dia)}"></i>`,
      parts([[f.saiu, 'já saiu'], [f.aSair, 'a pagar'], [f.dia, 'do dia a dia']]))}</div>`;
}
// A frase do caixa negativo (a do Saldo em caixa), só quando ele fica negativo: no Agora (o Fim do mês) e no Resumo dos Gráficos, com o sinal de
// ruim
export const negativeCashLine = (cm, cls) => cm && cm.sinal === 'ruim' ? html`<span class="${cls} ruim">${ic('alert', 'ic-s')}${cm.texto}</span>` : '';
function homeCashCard() {
  const ym = compToday(), r = monthSummary(ym), missing = r.sobra < -0.004;
  requestForecast();
  const band = compOn() ? html`<small class="composition-strip">${rangeComp(ym)}</small>` : '';
  const inTotal = Math.max(0, (+r.entrou || 0) + (+r.aEntrar || 0));
  const goneTot = Math.max(0, (+r.saiu || 0) + (+r.aSair || 0));
  const ceiling = Math.max(inTotal, goneTot, 1);
  const wPct = v => Math.max(0, Math.min(100, Math.round((Math.max(0, +v || 0) / ceiling) * 1000) / 10));
  const enteredAlready = wPct(r.entrou), inComing = Math.min(100 - enteredAlready, wPct(r.aEntrar));
  const goneAlready = wPct(r.saiu), goesComes = Math.min(100 - goneAlready, wPct(r.aSair));
  // anel visual de saúde do mês (sobre o total previsto de entradas; se não há entradas, mostra 0%)
  const pctFree = inTotal > 0 ? Math.max(0, Math.min(100, Math.round(((inTotal - goneTot) / inTotal) * 100))) : (goneTot > 0 ? 0 : 100);
  const pctSpent = inTotal > 0 ? Math.min(100, Math.round((goneTot / inTotal) * 100)) : (goneTot > 0 ? 100 : 0);
  const circ = 157.08;
  const dash = Math.round(((pctFree / 100) * circ) * 10) / 10;
  const ringColor = missing || r.previsto < -0.004 ? 'var(--danger)' : pctFree < 20 ? 'var(--third)' : 'var(--good)';
  const ringHtml = (inTotal > 0 || goneTot > 0)
    ? html`<div class="cash-view-ring" aria-hidden="true"><svg viewBox="0 0 64 64"><circle class="cash-view-rt" cx="32" cy="32" r="25"/><circle class="cash-view-rf" cx="32" cy="32" r="25" style="stroke:${ringColor};stroke-dasharray:${dash} ${circ}"/></svg><div class="cash-view-rn"><b>${pctFree}%</b><span>livre</span></div></div>`
    : '';
  const bar = (already, comes) => html`<div class="cash-view-bar" aria-hidden="true"><i class="already" style="width:${already}%"></i><i class="next" style="width:${comes}%"></i></div>`;
  const row = (k, iconName, name, v, sub, extra = '') => html`<div class="cash-view-l ${k}"><span class="cash-view-ic" aria-hidden="true">${ic(iconName)}</span>
      <span class="cash-view-k">${name}</span><b class="cash-view-v">${v}</b>${sub ? html`<small class="cash-view-s">${sub}</small>` : ''}${extra}</div>`;
  const balHtml = (inTotal > 0 || goneTot > 0)
    ? html`<div class="cash-view-balance"><div class="cash-view-balance-top"><span>Comprometido <b>${pctSpent}%</b></span><span>Livre <b>${pctFree}%</b></span></div>
        <div class="cash-view-balance-track" aria-hidden="true"><i class="outgoing" style="width:${pctSpent}%"></i><i class="under" style="width:${Math.max(0, 100 - pctSpent)}%"></i></div></div>`
    : '';
  return html`<div class="card cash-card cash-values${missing ? ' missing' : ''}"><div class="rot">${labelIc('fluxo', missing ? 'missing' : 'leftover')}<span class="rot-t">Caixa de ${LONG_MONTHS[+ym.slice(5) - 1]}${band}</span>
      <b class="cash-rv">${brlG(r.sobra)}</b></div>
    <div class="cash-view">${row('incoming', 'plus', 'Entrou', brl(r.entrou, 0), r.aEntrar ? `+ ${brl(r.aEntrar, 0)} a receber` : '', bar(enteredAlready, inComing))}
      ${row('outgoing', 'minus', 'Saiu', brl(r.saiu, 0), r.aSair ? `+ ${brl(r.aSair, 0)} a pagar` : '', bar(goneAlready, goesComes))}
      ${row('under', 'wallet', ...wasLeft(r.sobra), `previsto ${brlG(r.previsto)}`, ringHtml)}${balHtml}</div>
    <div class="cash-card-footers">${forecastRow()}<button class="cash-card-footer cash-balance-footer" data-a="tab" data-v="caixa"><span>Saldo hoje <b>${brl(cashBalance(), 0)}</b> · ${compOn() ? 'em ' + monthDay(endComp(ym)) : 'fim do mês'} <b>${brl(expectedBalance(ym), 0)}</b></span>${ic('chev', 'chev')}</button></div></div>`;
}
// as contas e as faturas sem pagar, uma por nome. As de hoje numa linha própria, para o número do Agora (as atrasadas e as de hoje) ser o que se lê;
// as dos próximos 5 dias só avisam
const NAMES_SHOWN = 6;
const someNames = names => names.slice(0, NAMES_SHOWN).join(', ') + (names.length > NAMES_SHOWN ? ` e mais ${names.length - NAMES_SHOWN}` : '');
function cashNotices(h) {
  if (!hasBox()) return [];
  const hj = iso(h), testes = new Set(freeOpen(h).map(x => x.r.id));  // O teste grátis tem a linha dele
  const pend = openBills(1).filter(l => !(testes.has(l.recorrencia) && l.dc >= hj));
  const group = itemList => { const m = new Map(); for (const l of itemList) { const k = billName(l); m.set(k, (m.get(k) || 0) + outputValue(l)); }
    return new Map([...m].filter(x => x[1] > 0.004)); };  // a fatura só com estorno não é conta a pagar
  const row = (m, n, hue, iconName, title) => m.size ? [notice(n, { 'data-a': 'cx-ir', 'data-v': 'pendentes' }, hue, iconName, title, someNames([...m.keys()]),
    html`<div class="op-n${hue === 'warning' ? ' warning' : ''}">${brl([...m.values()].reduce((a, b) => a + b, 0), 0)}</div>`)] : [];
  const soon = numberValue('agora_dias');
  const behind = group(pend.filter(l => l.dc < hj)), todays = group(pend.filter(l => l.dc === hj)), brief = group(pend.filter(l => l.dc > hj && daysBetween(h, pData(l.dc)) <= soon));
  return [...row(behind, behind.size, 'warning', 'alert', behind.size === 1 ? 'Uma conta atrasada' : `${behind.size} contas atrasadas`),
    ...row(todays, todays.size, 'third', 'calendar', todays.size === 1 ? 'Uma conta vence hoje' : `${todays.size} contas vencem hoje`),
    ...row(brief, 0, 'third', 'calendar', soon === 1 ? 'Vence amanhã' : `Vence nos próximos ${soon} dias`)];
}

function sampleNotice() {
  return html`<div class="example"><b>Exemplo.</b> Para usar os seus valores, apague o exemplo.
    <div><button class="btn risk small" data-a="apagar-exemplo">${ic('trash', 'ic-s')}Apagar exemplo</button></div></div>`;
}

/* O arquivo dos dados estragou. O app voltou sozinho à última versão que abre (o cartão fica até alguém da casa tocar em Entendi) ou, sem nenhuma,
   não grava nada por cima até restaurar, importar ou começar do zero. */
export const didNotOpen = () => `Não consegui abrir os dados guardados. Nada foi apagado. ${manages() ? 'Restaure um backup ou importe um arquivo.' : 'Quem administra pode restaurar uma versão.'}`;
function noticeDataCard() {
  const a = S.d.dados, q = a.voltou ? new Date(a.voltou) : null, owner = manages();
  if (!a.nao_abriu && (!q || isNaN(q))) return '';
  return html`<section class="card data-notice" id="dados-aviso"><div class="rot">${labelIc('alert', 'notice')}<span class="rot-t">Os dados não abriram</span></div>
    ${moreLead(a.nao_abriu ? didNotOpen() : `O arquivo dos dados estragou. Voltei à versão de ${fData(q)}, ${q.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}. O que mudou depois dela se perdeu.`)}
    ${a.nao_abriu ? (owner ? html`<button class="btn out" data-a="ver-backups">${ic('archive-restore')}Ver backups</button>` : '')
    : owner ? html`<div class="btns-2"><button class="btn out" data-a="dados-entendi">${ic('check')}Entendi</button><button class="btn out" data-a="versoes">${ic('archive-restore')}Ver versões</button></div>`
      : html`<button class="btn out" data-a="dados-entendi">${ic('check')}Entendi</button>`}</section>`;
}

function welcomeScreen() {
  if (S.d.dados.nao_abriu) return chunks([header('Agora'), noticeDataCard()]);
  return html`${header('Agora')}${noticeDataCard()}
    ${scoreboard({ cab: 'Bem-vindo', data: fData(today()), valor: 'GERENCIA', palavra: true, rotulo: 'GerencIA', texto: 'Seu dinheiro, seus investimentos e quanto eles vão render.' })}
    <section class="card intro" id="comeco"><div>
      <div class="rot">${labelIc('flag')}<h2 class="rot-t">Vamos começar</h2></div>
      ${moreLead('Comece pelo que entra e sai todo mês e pelos seus investimentos.')}
      <div class="intro-acts">
        <button class="btn new-button" data-a="lanc-novo" data-v="receita">${ic('plus')}Cadastrar salário e gastos fixos</button>
        <button class="btn out" data-a="novo-inv">${ic('wallet')}Cadastrar investimento</button>
        <button class="btn out" data-a="ia" data-v="caixa">${ic('ia')}Ler fatura ou print com IA</button>
        ${manages() ? html`<button class="btn out" data-a="importar">${ic('upload')}Importar backup</button>` : ''}
      </div>
      <button class="link" data-a="carregar-exemplo">${ic('eye', 'ic-s')}Ver com dados de exemplo</button>
    </div></section>`;
}
