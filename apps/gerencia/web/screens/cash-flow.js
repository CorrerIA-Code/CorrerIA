/* Caixa › Fluxo: o período, os acertos, o cofre e as contas do ano. */
import { failedMsg } from "../api/server.js";
import { addDays, dateField, ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { key, labelIc, rowTitle } from "../components/search.js";
import { TOP_SHEET, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { $, BANK_COLORS } from "../core/constants.js";
import { render } from "../core/render.js";
import { api, persist, refuse } from "../core/save.js";
import { S, saveUI } from "../core/state.js";
import { addYm, firstOpenMonth, recurringContributions, activeIn, everyTxt, compToday, compYm, accountOf, catColor, recurringDate, longDayText, paidDay, isContribution, isInflow, isRec, done, endComp, entriesBetween, netOf, materialize, memo, recurringMonths, monthName, instance, recMat, recById, cashBalance, expectedBalance, noNegative, signal, totalDiscounts, outputValue, ymToday } from "../helpers/cash-math.js";
import { MONTHS, NF2, brl, colorOk, today, iso, merge, pData, wasLeft, uid } from "../helpers/format.js";
import { bankOf, todayValue } from "../helpers/investments-math.js";
import { classes, draw, asText, html, doMerge, keyed, nothing, chunks, svg, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { collapsed } from "./bank-form.js";
import { trashFooter } from "./benefit-form.js";
import { monthlyRec } from "./benefits.js";
import { filtersHtml } from "./cash.js";
import { brandsG, marginG, pctG, jumpG, signalTone, one1 } from "./charts.js";
import { contributionInvs, round2 } from "./entry-form-parts.js";
import { CACHE, niceStep } from "./investments-charts.js";
import { NAME } from "../shared/text-sizes.js";

/* --------- fluxo de caixa */
// Período escolhido: "atrás" conta o mês atual (12 atrás = os últimos 12 meses, com este); "à frente" vem depois dele.
// Sem nenhum mês atrás, o mês atual é o primeiro dos "à frente" (12 à frente = este e os 11 seguintes), como antes.
const PER_MAX = 600;  // só contra um número digitado errado
function flowMonths() {
  const p = S.ui.cxPeriodo;
  if (p === 'passado') return [12, 0];
  if (p === 'futuro') return [0, 12];
  if (p === 'outro') {
    const a = Math.max(0, Math.min(PER_MAX, Math.round(+S.ui.cxAtras || 0))), f = Math.max(0, Math.min(PER_MAX, Math.round(+S.ui.cxFrente || 0)));
    if (a + f >= 2) return [a, f];
  }
  return [6, 6];
}
function cashFlowDateRange() {
  const [at, fr] = flowMonths(), a = compToday();
  return at ? [addYm(a, -(at - 1)), addYm(a, fr)] : [a, addYm(a, fr - 1)];
}
const dateRangeLabel = (a, f) => a && f ? `${a} + ${f} meses` : a ? `${a} meses atrás` : `${f} meses à frente`;
export function openPeriod() {
  const [a0, f0] = S.ui.cxPeriodo === 'outro' ? flowMonths() : [24, 0];
  const pre = [[24, 0], [0, 24], [36, 0], [0, 36], [12, 12], [24, 12]];
  openSheet(() => ({
    titulo: 'Período do fluxo',
    // Um campo Meses só, com os dois e a ajuda
    corpo: html`<div class="form-field"><div class="lbl">Atalhos</div><div class="chips c2" style="margin:0">${pre.map(([a, f]) => html`<button class="chip${S.ui.cxPeriodo === 'outro' && a === a0 && f === f0 ? ' on' : ''}" data-a="cx-per-pre" data-v="${a},${f}">${ic('calendar', 'ic-s')}${dateRangeLabel(a, f)}</button>`)}</div></div>
      <div class="form-field per-months" data-junta><div class="lbl">Meses</div><div class="duo">
        <div class="prefix"><input id="per-behind" class="inp" inputmode="numeric" maxlength="3" autocomplete="off" .value=${valorVivo(a0)} aria-label="Meses para trás"><span>para trás</span></div>
        <div class="prefix"><input id="per-front" class="inp" inputmode="numeric" maxlength="3" autocomplete="off" .value=${valorVivo(f0)} aria-label="Meses à frente"><span>à frente</span></div></div>
        <div class="help-text">Os meses para trás contam o mês atual.</div></div>`,
    pe: html`<button class="btn pri is-wide" data-a="cx-per-ok">${ic('fluxo')}Ver no fluxo</button>`,
  }));
}
export function applyPeriod(a, f) {
  a = Math.round(+a); f = Math.round(+f);
  if (!Number.isFinite(a) || !Number.isFinite(f) || a < 0 || f < 0) return toast('Use números de 0 a ' + PER_MAX + '.');
  if (a > PER_MAX || f > PER_MAX) return toast(`Até ${PER_MAX} meses de cada lado.`);
  if (a + f < 2) return toast('Escolha pelo menos 2 meses.');
  Object.assign(S.ui, { cxPeriodo: 'outro', cxAtras: a, cxFrente: f });
  saveUI(); closeSheet(); render();
}
// Gastos do dia a dia: o que não é fixo nem parcela (mercado, restaurante, combustível...)
const isVariable = l => !isInflow(l) && !l.ajuste && !l.recorrencia && !l.grupo && !l.desconto;
function monthVariables(ym) { return Math.max(0, entriesBetween(ym, ym).filter(isVariable).reduce((s, l) => s + outputValue(l), 0)); }
export function variablesAverage() { const a = compToday(); return memo('mv', () => [1, 2, 3].reduce((s, k) => s + monthVariables(addYm(a, -k)), 0) / 3); }
export function flowSeries() {
  const [ini, end] = cashFlowDateRange();
  const months = [];
  for (let ym = ini; ym <= end; ym = addYm(ym, 1)) months.push(ym);
  const current = compToday(), estimate = S.d.ajustes.prever_dia !== false, media = variablesAverage();
  let accum = 0;
  return months.map(ym => {
    let ent = 0, leaves = 0, apo = 0;
    for (const l of entriesBetween(ym, ym)) { if (l.ajuste) continue; if (isInflow(l)) ent += +l.valor || 0; else if (isContribution(l)) apo += +l.valor || 0; else leaves += outputValue(l); }
    [ent, leaves] = noNegative(ent, leaves);
    const est = estimate && ym >= current ? Math.max(0, media - monthVariables(ym)) : 0;
    accum += est;
    const balance = ym < current ? cashBalance(endComp(ym)) : expectedBalance(ym) - accum;
    return { ym, ent, sai: leaves, apo, est, net: ent - leaves - apo - est, prev: ym > current, atual: ym === current, saldo: balance };
  });
}
// os períodos do fluxo (o Caixa › Fluxo e os Gráficos): [o nome do escolhido, os botões] seg (os Gráficos): os botões do De quem (o .seg, o ícone ao
// lado do nome), dois por linha no celular
export function cashFlowDateRanges(sec = false) {
  const u = S.ui, otherOn = u.cxPeriodo === 'outro';
  const per = [['passado', 'Último ano'], ['meio', 'Meio a meio'], ['futuro', 'Próximo ano'], ['outro', otherOn ? dateRangeLabel(...flowMonths()) : 'Outro']];
  const bt = ([k, n]) => html`<button class="${sec ? '' : 'chip'}${u.cxPeriodo === k ? (sec ? 'on' : ' on') : ''}" data-a="cx-periodo" data-v="${k}" aria-label=${k === 'outro' ? 'Outro período' : nothing}>${ic(k === 'outro' ? 'edit' : 'calendar', 'ic-s')}${n}</button>`;
  return [(per.find(p => p[0] === u.cxPeriodo) || per[1])[1], sec ? html`<div class="seg g-per">${per.map(bt)}</div>` : html`<div class="chips c4">${per.map(bt)}</div>`];
}
export function cashFlow() {
  const series = flowSeries();
  CACHE.fluxo = series;
  const [perName, chipsPer] = cashFlowDateRanges();
  // Os períodos no Filtros (o filtersHtml, no cartão do alto, como o do Lançamentos); fechado, o período escolhido: cada gráfico numa seção que
  // fecha (como no Investimentos); A linha do Abrir tudo antes do Filtros, como nos Gráficos
  let page = doMerge(html`<div class="fold-all-line cash-fold-all"><button type="button" class="fold-all-button" data-cabecas=".card.cash-sec > .rot" data-escopo="#app" hidden></button></div>`);
  page = doMerge(page, html`<div class="card upper-list per-card">${filtersHtml('fluxo', perName, chipsPer)}</div>`);
  page = doMerge(page, cashSec('fluxo-mensal', 'chart', 'Fluxo de caixa mensal', flowBody(series, true)));
  const cm = monthCash();
  page = doMerge(page, cashSec('saldo-caixa', 'wallet', 'Saldo em caixa', balanceBody(series, cm), signalTone(cm.sinal)));
  page = doMerge(page, adjustCard(), piggyBanksCard());
  const year = yearBills();
  page = doMerge(page, year ? cashSec('contas-ano', 'calendar-days', 'Contas do ano', yearBillsBody(year), year.inv && year.guarda >= year.mes ? 'bom' : '') : '');
  page = doMerge(page, cashSec('tabela-mes', 'table', 'Tabela por mês', html`<div class="table-scroll"><table class="table"><thead><tr><th>Mês</th><th class="n">Entrou</th><th class="n">Saiu</th><th class="n">Sobrou</th><th class="n">Saldo</th></tr></thead><tbody>
  ${series.map(m => html`<tr><td>${monthName(m.ym, true)}${m.prev ? ' *' : ''}</td><td class="n">${brl(m.ent, 0)}</td><td class="n">${brl(m.sai, 0)}</td><td class="n">${brl(m.net, 0)}</td><td class="n">${brl(m.saldo, 0)}</td></tr>`)}
  </tbody></table></div><p class="note-text">* previsto</p>`, '', true));
  return page;
}
/* Com o Dividir gastos ligado, a despesa guarda com quem se divide (racha) e o Acerto diz quem deve a quem. As contas são as do who_owes.py: racha_de,
   parte, abertos, acertos */
export const splitOnMark = () => S.d.ajustes.dividir === true;
export const noSince = x => { const { desde: since, ...r } = x; return r; };
export function splitOf(l) {
  if ('racha' in l && !l.virtual) return l.racha || null;
  const x = l.recorrencia && recById().get(l.recorrencia)?.racha;
  return x && String(l.competencia || l.data || '').slice(0, 7) >= (x.desde || '') ? x : null;
}
// em centavos inteiros: o centavo que sobra na metade fica com quem pagou
export function splitShare(value, x) {
  const total = Math.floor((+value || 0) * 100 + 0.5);
  if (x.quanto === 'tudo') return total / 100;
  if (x.quanto === 'valor') return Math.min(total, Math.floor(Math.max(0, +x.valor || 0) * 100 + 0.5)) / 100;
  return Math.floor(total / 2) / 100;
}
const whoPaid = (l, x) => String(x.pagou || accountOf(l.conta)?.pessoa || '').trim();
function adjustments() {
  const hj = iso(today()), ls = S.d.lancamentos.filter(l => !l.pulado), f = done(), pairs = new Map();
  for (const r of S.d.recorrencias) {  // o fixo no cartão não é lançado mês a mês
    let ym = r.cartao && r.racha && /^\d{4}-\d{2}$/.test(r.racha.desde || '') ? r.racha.desde : '9999-99';
    for (; ym <= addYm(hj.slice(0, 7), 1); ym = addYm(ym, 1)) if (activeIn(r, ym) && !f.has(r.id + '|' + ym)) ls.push(instance(r, ym));
  }
  for (const l of ls.sort((a, b) => String(a.data).localeCompare(String(b.data)))) {
    const x = splitOf(l), data = String(l.data || '').slice(0, 10);
    if (!x || x.ok || l.tipo === 'receita' || l.aporte || l.ajuste || !(l.pago || l.cartao) || !pData(data) || data > hj) continue;
    const didPay = whoPaid(l, x), with_ = String(x.com || '').trim(), a = noAccent(didPay), b = noAccent(with_), v = splitShare(l.valor, x);
    if (!a || !b || a === b || v <= 0) continue;
    const k = [a, b].sort().join('|'), p = pairs.get(k) || { k, nomes: {}, saldo: 0, itens: [] };
    pairs.set(k, p);
    p.nomes[a] = didPay; p.nomes[b] = with_;
    const s = k === a + '|' + b ? v : -v;  // positivo: a segunda pessoa do par deve à primeira
    p.saldo = round2(p.saldo + s);
    p.itens.push({ id: l.id, data, nome: l.descricao || '', pagou: didPay, total: round2(l.valor), parte: s, l, x });
  }
  return [...pairs.values()].map(p => {
    const signal = p.saldo < 0 ? -1 : 1, [a, b] = p.k.split('|'), [receives, should] = signal > 0 ? [a, b] : [b, a];
    return { k: p.k, deve: p.nomes[should], recebe: p.nomes[receives], valor: Math.abs(p.saldo), itens: p.itens.map(i => Object.assign(i, { parte: round2(i.parte * signal) })).reverse() };
  }).sort((a, b) => b.valor - a.valor || noAccent(a.deve).localeCompare(noAccent(b.deve)) || noAccent(a.recebe).localeCompare(noAccent(b.recebe)));
}
function adjustCard() {
  const ps = splitOnMark() ? adjustments() : [];
  if (!ps.length) return '';
  const row = i => html`<button class="bank-row" data-a="lanc" data-id="${i.id}"><span class="home" style="--c:${catColor(i.l)}">${(i.nome || '?').slice(0, 1).toUpperCase()}</span>
    <div class="op-t"><b>${i.nome}</b><span>${merge([longDayText(i.data), `${asText(i.pagou)} pagou ${brl(i.total)}`])}</span></div>
    <span class="op-n">${i.parte < 0 ? '− ' : ''}${brl(Math.abs(i.parte))}</span></button>`;
  return cashSec('acerto', 'users', 'Acerto', chunks(ps.map((p, n) => html`<div class="hit-pair"><p class="hit-says">${p.valor ? html`${p.deve} deve <b>${brl(p.valor)}</b> a ${p.recebe}` : `${asText(p.deve)} e ${asText(p.recebe)} estão quites`}</p>
      ${p.itens.slice(0, 6).map(row)}${collapsed('acerto-outros-' + n, 'Outros gastos', Math.max(0, p.itens.length - 6), () => chunks(p.itens.slice(6).map(row)), 'receipt')}
      <div class="btns year-btns">${p.valor ? html`<button class="btn out" data-a="acerto-pix" data-v="${p.k}">${ic('scan')}Cobrar pelo Pix</button>` : ''}
        <button class="btn out" data-a="acerto-ok" data-v="${p.k}">${ic('check')}Acertado</button></div></div>`)));
}
// Acertado: os gastos desse par saem da conta; o mês de um fixo no cartão, que não estava lançado, passa a estar
export function fixUp(k) {
  const p = adjustments().find(x => x.k === k), hj = iso(today());
  if (!p) return;
  persist(d => {
    for (const i of p.itens) {
      const splitBill = Object.assign(noSince(i.x), { ok: hj }), l = d.lancamentos.find(x => x.id === i.id);
      if (l) l.racha = splitBill;
      else if (i.l.virtual && !d.lancamentos.some(x => x.recorrencia === i.l.recorrencia && x.competencia === i.l.competencia)) d.lancamentos.push(materialize(i.l, { racha: splitBill }));
    }
  }, 'Acertado', true);
}
/* Cobrar pelo Pix: a chave de quem recebe (guardada nos ajustes, nunca vai para a IA) e o QR Code com o valor, feito pelo servidor */
export let PIX = null;
export function openPix(k) {
  const p = adjustments().find(x => x.k === k);
  if (!p || !p.valor) return;
  PIX = { deve: p.deve, recebe: p.recebe, valor: p.valor, chave: S.d.ajustes.pix?.[p.recebe] || '', cod: null, erro: '', lendo: false };
  openSheet(() => ({ titulo: 'Cobrar pelo Pix', icone: 'scan', corpo: html`<p class="hit-says">${PIX.deve} deve <b>${brl(PIX.valor)}</b> a ${PIX.recebe}</p>
      <div class="form-field"><label for="pix-key">${ic('lock', 'ic-s')}Chave Pix de ${PIX.recebe}</label><input class="inp" ${classes({ error: PIX.erro })} id="pix-key" data-pix="chave" .value=${valorVivo(PIX.chave)} placeholder="CPF, celular, e-mail ou chave aleatória" autocomplete="off" autocapitalize="none" spellcheck="false">
        ${PIX.erro ? html`<div class="msg-error">${PIX.erro}</div>` : PIX.cod ? html`<div class="help-text">Chave do tipo ${PIX.cod.tipo}. No app do banco, confira o nome de quem recebe antes de pagar.</div>` : ''}</div>
      ${PIX.cod ? html`<svg class="pix-qr" width="${Math.floor(300 / PIX.cod.lado) * PIX.cod.lado}" viewBox="0 0 ${+PIX.cod.lado} ${+PIX.cod.lado}" role="img" aria-label="QR Code do Pix" shape-rendering="crispEdges"><path d="${PIX.cod.desenho}"/></svg>
        <div class="help-text pix-says">Quando o dinheiro cair, toque em Acertado.</div>` : ''}`,
    pe: PIX.cod ? html`<button class="btn pri is-wide" data-a="cod-copiar" data-v="${PIX.cod.codigo}">${ic('copy')}Copiar código</button>`
      : html`<button class="btn pri is-wide" data-a="pix-gerar" ?disabled=${PIX.lendo}>${ic('scan')}${PIX.lendo ? 'Gerando…' : 'Mostrar o QR Code'}</button>` }));
  if (PIX.chave) generatePix();
}
export function generatePix() {
  const x = PIX;
  if (!x || x.lendo) return;
  if (!x.chave.trim()) { x.erro = 'Escreva a chave Pix de quem recebe.'; renderSheet(); return; }
  Object.assign(x, { lendo: true, erro: '' });
  renderSheet();
  api.pix({ chave: x.chave, nome: x.recebe, valor: x.valor }).then(r => {
    Object.assign(x, { cod: r, chave: r.chave });
    if (S.d.ajustes.pix?.[x.recebe] !== r.chave) persist(d => { d.ajustes.pix = Object.assign({}, d.ajustes.pix, { [x.recebe]: r.chave }); }, null, false, true);
  }).catch(e => { x.erro = failedMsg('Não consegui gerar o código.', e); }).then(() => { x.lendo = false; if (TOP_SHEET && PIX === x) renderSheet(); });
}
/* O cofrinho de cada criança. A mesada dos pontos do CronologIA cai aqui quando o placar fecha; o que ela gasta sai. Não entra no Caixa nem no
   patrimônio: o dinheiro de verdade continua com a casa. As contas do piggy_bank.py: saldo, resumo */
const vaultBalance = c => c.mov.reduce((s, m) => s + Math.round((+m.valor || 0) * 100), 0) / 100;
const missingVault = c => c.quer ? Math.max(0, round2(c.quer.valor - vaultBalance(c))) : 0;
const wantsVault = c => !c.quer ? '' : missingVault(c) ? `Faltam ${brl(missingVault(c))} para ${c.quer.nome}` : `Já dá para ${c.quer.nome}`;
const safeBar = c => c.quer ? html`<span class="benefit-bar" aria-hidden="true"><i style="width:${Math.max(0, Math.min(100, Math.round(vaultBalance(c) / c.quer.valor * 100)))}%"></i></span>` : '';
export function piggyBanksCard() {
  return !S.d.cofrinhos.length ? '' : cashSec('cofrinhos', 'gift', 'Cofrinhos', chunks(S.d.cofrinhos.map(c => html`<button class="bank-row vault-row" data-a="cofre" data-id="${c.id}"><span class="home" style="--c:${vaultPersonColor(c)}">${c.nome.slice(0, 1).toUpperCase()}</span>
      <div class="op-t"><b>${c.nome}</b>${c.quer ? html`<span>${wantsVault(c)}</span>${safeBar(c)}` : ''}</div><span class="op-n">${brl(vaultBalance(c))}</span></button>`)));
}
const vaultPersonColor = c => BANK_COLORS[S.d.cofrinhos.indexOf(c) % BANK_COLORS.length];
export let SAFE_BOX = null;
export const findSafe = () => S.d.cofrinhos.find(x => x.id === (SAFE_BOX && SAFE_BOX.id));
export function openSafe(id) {
  SAFE_BOX = { id, todos: false };
  if (!findSafe()) return;
  openSheet(() => {
    const c = findSafe();
    if (!c) return { titulo: 'Cofrinho', icone: 'gift', corpo: html`<p class="confirm-txt">Esse cofrinho foi apagado em outro aparelho.</p>`, pe: '' };
    const row = m => html`<button class="bank-row" data-a="cofre-mov" data-id="${m.id}"><span class="home" style="--c:${m.valor < 0 ? '#FF8A65' : '#8BD45F'}">${ic(m.valor < 0 ? 'minus' : 'plus', 'ic-s')}</span>
      <div class="op-t"><b>${m.nome}</b><span>${longDayText(m.data)}</span></div><span class="op-n">${m.valor < 0 ? '− ' : ''}${brl(Math.abs(m.valor))}</span></button>`;
    const ms = c.mov.map((m, k) => [m, k]).sort((a, b) => b[0].data.localeCompare(a[0].data) || b[1] - a[1]).map(x => x[0]);
    return {
      titulo: `Cofrinho de ${asText(c.nome)}`, icone: 'gift',
      corpo: html`<p class="hit-says vault-has"><b>${brl(vaultBalance(c))}</b></p>${c.quer ? html`<p class="hit-says">${wantsVault(c)}</p>${safeBar(c)}` : ''}
        <div class="vault-btns"><button class="btn out" data-a="cofre-novo" data-v="mais">${ic('plus')}Pôr dinheiro</button><button class="btn out" data-a="cofre-quer">${ic('target')}O que quer comprar</button></div>
        ${ms.length ? html`<div class="vault-movs">${ms.slice(0, 8).map(row)}${collapsed('cofre-antes', 'Mais antigos', Math.max(0, ms.length - 8), () => chunks(ms.slice(8).map(row)), 'clock')}</div>` : ''}`,
      pe: html`${trashFooter('cofre-apagar')}<button class="btn pri" data-a="cofre-novo" data-v="menos">${ic('minus')}Gastou</button>`,
    };
  });
}
// o que entra ou sai (id: o que já está lá)
export let FCOF = null;
export function openSafeMove(signal, id) {
  const c = findSafe(), m = id && c && c.mov.find(x => x.id === id);
  if (!c || id && !m) return;
  FCOF = { id: id || '', sinal: m ? (m.valor < 0 ? -1 : 1) : signal, valor: m ? Math.abs(m.valor) : 0, nome: m ? m.nome : '', data: m ? m.data : iso(today()), erros: {} };
  openSheet(() => {
    const f = FCOF, leaves = f.sinal < 0;
    return {
      titulo: leaves ? 'Gastou' : 'Pôr dinheiro', icone: leaves ? 'minus' : 'plus',
      corpo: html`<div class="form-field"><label for="savings-value">Quanto</label><div class="prefix large" ${classes({ error: f.erros.valor })}><span>R$</span><input id="savings-value" data-cof="valor" inputmode="numeric" .value=${valorVivo(f.valor ? NF2.format(f.valor) : '')} placeholder="0,00"></div>${f.erros.valor ? html`<div class="msg-error">${f.erros.valor}</div>` : ''}</div>
        <div class="form-field"><label for="savings-name">${leaves ? 'Com o quê' : 'De onde veio'}</label><input id="savings-name" class="inp" data-cof="nome" maxlength="${NAME}" .value=${valorVivo(f.nome)} placeholder="${leaves ? 'Ex.: figurinhas' : 'Ex.: presente da avó'}" autocomplete="off"></div>
        ${dateField('cof-data', 'Data', f.data, { 'data-cof': 'data' }, { tipo: 'passado', max: iso(today()) })}`,
      pe: html`${f.id ? trashFooter('cofre-mov-apagar') : ''}<button class="btn pri" data-a="cofre-mov-ok">${ic('check')}Salvar</button>`,
    };
  }, null, true);
}
export function saveVaultMove() {
  const f = FCOF, id = SAFE_BOX.id;
  if (!(f.valor > 0)) { f.erros.valor = 'Diga o valor.'; renderSheet(); return; }
  persist(d => {
    const c = d.cofrinhos.find(x => x.id === id);
    if (!c) refuse('Esse cofrinho foi apagado em outro aparelho.');
    const v = { data: f.data, nome: f.nome.trim() || (f.sinal < 0 ? 'Gastou' : 'Entrou'), valor: round2(f.valor * f.sinal) }, m = f.id && c.mov.find(x => x.id === f.id);
    if (m) Object.assign(m, v); else c.mov.push(Object.assign({ id: 'cm-' + uid() }, v));
  }, f.sinal < 0 ? 'Saiu do cofrinho' : 'Entrou no cofrinho', true).then(ok => { if (ok) closeSheet(false, true); });
}
export function openWantSafe() {
  const c = findSafe();
  if (!c) return;
  FCOF = { nome: c.quer?.nome || '', valor: c.quer?.valor || 0, tinha: !!c.quer, erros: {} };
  openSheet(() => ({
    titulo: 'O que quer comprar', icone: 'target',
    corpo: html`<div class="form-field"><label for="savings-name">Nome</label><input id="savings-name" class="inp" ${classes({ error: FCOF.erros.nome })} data-cof="nome" maxlength="${NAME}" .value=${valorVivo(FCOF.nome)} placeholder="Ex.: patins" autocomplete="off">${FCOF.erros.nome ? html`<div class="msg-error">${FCOF.erros.nome}</div>` : ''}</div>
      <div class="form-field"><label for="savings-value">Quanto custa</label><div class="prefix" ${classes({ error: FCOF.erros.valor })}><span>R$</span><input id="savings-value" data-cof="valor" inputmode="numeric" .value=${valorVivo(FCOF.valor ? NF2.format(FCOF.valor) : '')} placeholder="0,00"></div>${FCOF.erros.valor ? html`<div class="msg-error">${FCOF.erros.valor}</div>` : ''}</div>`,
    pe: html`${FCOF.tinha ? trashFooter('cofre-quer-tirar') : ''}<button class="btn pri" data-a="cofre-quer-ok">${ic('check')}Salvar</button>`,
  }), null, true);
}
export function saveWantsVault(remove) {
  const f = FCOF, id = SAFE_BOX.id, name = f.nome.trim();
  if (!remove) {
    if (!name) f.erros.nome = 'Diga o que é.';
    if (!(f.valor > 0)) f.erros.valor = 'Diga quanto custa.';
    if (Object.keys(f.erros).length) { renderSheet(); return; }
  }
  persist(d => { const c = d.cofrinhos.find(x => x.id === id); if (c) { if (remove) delete c.quer; else c.quer = { nome: name, valor: round2(f.valor) }; } }, remove ? 'Tirado do cofrinho' : 'Salvo', remove)
    .then(ok => { if (ok) closeSheet(false, true); });
}
/* Quanto separar por mês para o que não vence todo mês. As contas são as do yearly_bills.py: proxima, entradas, resumo */
function nextBill(r) {
  let ym = ymToday() < (r.inicio || '') ? r.inicio : ymToday();
  for (let k = 0; k <= Math.max(12, recurringMonths(r)); k++, ym = addYm(ym, 1)) {
    if (!activeIn(r, ym)) continue;
    const l = recMat().get(r.id + '|' + ym);
    if (l && (l.pago || l.pulado)) continue;
    return { r, id: l ? l.id : `v:${r.id}:${ym}`, data: l ? String(l.data).slice(0, 10) : recurringDate(r, ym), valor: netOf(l || r), n: recurringMonths(r), entra: isRec(r) };
  }
  return null;
}
export const everyNowAndThen = rec => S.d.recorrencias.filter(r => isRec(r) === rec && recurringMonths(r) > 1 && !r.aporte && !r.vinculo).map(nextBill).filter(x => x && x.valor > 0);
const byBillDate = (a, b) => a.data.localeCompare(b.data) || b.entra - a.entra || a.r.descricao.localeCompare(b.r.descricao);
const yearInflows = () => everyNowAndThen(true).sort(byBillDate);  // o 13º e o que mais entra uma vez por ano
const invOfYear = () => contributionInvs().find(i => i.id === S.d.ajustes.ano_inv) || null;
export function yearBills() {
  const accounts = everyNowAndThen(false);
  if (!accounts.length) return null;
  const markedList = S.d.ajustes.ano_conta || [], ents = yearInflows().filter(x => markedList.includes(x.r.id));
  const items = accounts.concat(ents).sort(byBillDate), byMonth = l => l.reduce((s, x) => s + x.valor / x.n, 0);
  const month = round2(Math.max(0, byMonth(accounts) - byMonth(ents))), inv = invOfYear(), kept = inv ? round2(todayValue(inv)) : 0;
  const stashes = inv ? round2(recurringContributions().filter(r => r.investimento === inv.id).reduce((s, r) => s + monthlyRec(r), 0)) : 0;
  if (inv) {
    let has = kept;
    for (const x of items) {
      if (x.entra) { has += x.valor; continue; }
      x.falta = round2(Math.max(0, x.valor - has));
      has = Math.max(0, has - x.valor);
    }
  }
  return { mes: month, ano: round2(byMonth(accounts) * 12), entra: round2(byMonth(ents) * 12), inv, guardado: kept, guarda: stashes, faltaMes: Math.ceil(round2(Math.max(0, month - stashes))), itens: items };
}
function yearBillsBody(c) {
  const row = x => html`<button class="bank-row" data-a="lanc" data-id="${x.id}"><span class="home" style="--c:${catColor(x.r)}">${(x.r.descricao || '?').slice(0, 1).toUpperCase()}</span>
    <div class="op-t"><b>${x.r.descricao}</b><span>${merge([longDayText(x.data), x.n !== 12 && everyTxt(x.n), c.inv && !x.entra && (x.falta ? `faltam ${brl(x.falta, 0)}` : 'já guardado')])}</span></div>
    <span class="op-n ${x.entra ? 'incoming' : 'outgoing'}">${x.entra ? '+ ' : ''}${brl(x.valor, 0)}</span></button>`;
  const says = !c.mes ? ['bom', 'O que entra uma vez por ano já cobre essas contas.']
    : c.inv && !c.faltaMes ? ['bom', `Os seus aportes já guardam ${brl(c.guarda, 0)} por mês.`]
    : c.guarda ? ['', `Os seus aportes guardam ${brl(c.guarda, 0)} por mês. Faltam ${brl(c.faltaMes, 0)}.`] : null;
  return html`${says ? html`<p class="g-txt ${says[0]}">${says[1]}</p>` : ''}
    <div class="stat-duo"><div><span>Guarde por mês</span><b>${brl(c.mes, 0)}</b><small>${brl(c.ano, 0)} por ano${c.entra ? `, menos ${brl(c.entra, 0)} que entram` : ''}</small></div>
      ${c.inv ? html`<div><span>Já guardado</span><b>${brl(c.guardado, 0)}</b><small>${c.inv.nome}</small></div>` : ''}</div>
    ${c.itens.slice(0, 6).map(row)}${collapsed('ano-outras', 'Outras', c.itens.length - 6 > 0 ? c.itens.length - 6 : 0, () => chunks(c.itens.slice(6).map(row)), 'calendar-days')}
    <div class="btns year-btns">${c.inv && c.faltaMes ? html`<button class="btn out" data-a="ano-guardar">${ic('wallet')}Guardar ${brl(c.faltaMes, 0)} todo mês</button>` : ''}
      <button class="btn out" data-a="ano-ajustar">${ic('sliders')}${c.inv ? 'Ajustar' : 'Escolher onde guardar'}</button></div>`;
}
// Ajustar: em qual investimento o dinheiro fica e o que entra uma vez por ano (o 13º) que ajuda; vale na hora, como a Ordem dos cartões
export function openYearAccounts() {
  openSheet(() => {
    const itemList = contributionInvs(), inv = invOfYear(), ents = yearInflows(), markedList = S.d.ajustes.ano_conta || [];
    const bt = (id, color, name) => html`<button class="chip${(inv ? inv.id : '') === id ? ' on' : ''}" data-a="ano-inv" data-v="${id}" style=${color ? `--c:${color}` : nothing}>${color ? html`<span class="boleto"></span>` : ic('x', 'ic-s')}${name}</button>`;
    return { titulo: 'Contas do ano', icone: 'calendar-days', corpo: html`<div class="form-field"><div class="lbl">${ic('wallet', 'ic-s')}Onde o dinheiro fica guardado</div>
        ${itemList.length ? html`<div class="chips" style="margin:0">${bt('', '', 'Em nenhum')}${itemList.map(i => bt(i.id, colorOk(bankOf(i.banco)?.cor) || 'var(--c0)', i.nome))}</div>`
          : html`<p class="help-text" style="margin:0">Cadastre em Invest onde o dinheiro vai ficar, como a poupança.</p>`}</div>
      <div class="form-field"><div class="lbl">${ic('trend', 'ic-s')}O que ajuda a pagar</div>
        ${ents.length ? ents.map(x => html`<div class="line-sw year-incoming"><div>${rowTitle('calendar', x.r.descricao)}<span>${brl(x.valor, 0)} em ${longDayText(x.data)}</span></div>${key(x.r.id, markedList.includes(x.r.id), 'Contar com ' + x.r.descricao, 'ano-conta')}</div>`)
          : html`<p class="help-text" style="margin:0">Para contar com o 13º, cadastre um recebimento com o Repetir em Todo ano.</p>`}</div>` };
  });
}
// a média do que sobrou começa no primeiro mês com algum lançamento (num período longo, os meses antes do app não puxam a média para baixo)
export function pastCashFlow(series) {
  const ini = series.findIndex(m => !m.prev && (m.ent || m.sai || m.apo));
  return ini < 0 ? [] : series.filter((m, k) => !m.prev && k >= ini);
}
// O Fluxo de caixa mensal e o Saldo em caixa, os mesmos no Caixa › Fluxo e nos Gráficos (lá, sem a chave do dia a dia)
export function flowBody(series, withKey) {
  const past = pastCashFlow(series), future = series.filter(m => m.prev);
  const total = (l, k) => l.reduce((s, m) => s + m[k], 0), [name, value] = wasLeft(past.length ? total(past, 'net') / past.length : 0), front = total(future, 'net');
  return html`<div class="chart-card">
    <div class="stat-duo">${past.length ? html`<div><span>${name} por mês, em média</span><b>${value}</b><small>${monthName(past[0].ym, true)} a ${monthName(past[past.length - 1].ym, true)}</small></div>` : ''}
      ${future.length ? html`<div><span>Deve ${wasLeft(front)[0] === 'Faltou' ? 'faltar' : 'sobrar'} à frente</span><b>${wasLeft(front)[1]}</b><small>${S.d.ajustes.prever_dia !== false ? 'fixos, parcelas, faturas e dia a dia' : 'fixos, parcelas e faturas já lançados'}</small></div>` : ''}</div>
    <div class="chart" id="ch-flow" role="img" aria-label="Entradas e saídas por mês"></div>
    <div class="leg"><span><i class="sw-q" style="--kc:var(--enter)"></i>Entradas</span><span><i class="sw-q" style="--kc:var(--out)"></i>Saídas</span>
      ${series.some(m => m.apo > 0) ? html`<span><i class="sw-q" style="--kc:var(--contribution)"></i>Aportes</span>` : ''}
      ${S.d.ajustes.prever_dia !== false ? html`<span><i class="sw-q estimate"></i>Dia a dia (média)</span>` : ''}<span><i class="pt-q"></i>Sobrou</span><span><i class="sw-q prev"></i>Previsto</span></div>
    ${withKey ? html`<div class="sep sep-flow"></div>
    <div class="line-sw sw-flow"><div>${rowTitle('fluxo', 'Prever o dia a dia')}<span>Média dos gastos que não são fixos nem parcelas: ${brl(variablesAverage(), 0)} por mês.</span></div>
      ${key('prever_dia', S.d.ajustes.prever_dia !== false, 'Prever o dia a dia')}</div>` : ''}</div>
    <p class="note-text">Compras no cartão entram no mês em que a fatura vence.</p>`;
}
// Com a frase do sinal (o monthCash) no alto
export function balanceBody(series, cm) {
  return html`<div class="chart-card"><p class="g-txt ${cm.sinal}">${cm.texto}</p>
    <div class="stat-duo"><div><span>Hoje</span><b>${brl(cashBalance(), 0)}</b></div>
      <div><span>Em ${monthName(series[series.length - 1].ym, true)}</span><b>${brl(series[series.length - 1].saldo, 0)}</b></div></div>
    <div class="chart" id="ch-balance" role="img" aria-label="Saldo em caixa no fim de cada mês"></div>
    <div class="leg"><span><i class="k" style="--kc:var(--accent)"></i>Fechado</span><span><i class="k transfer" style="--kc:var(--accent)"></i>Previsto</span></div></div>`;
}
// Uma seção do Caixa (um cartão que fecha pelo título; o aparelho lembra), com o gráfico dentro; Nos Gráficos, o id começa por g- (o aparelho lembra
// as fechadas de cada tela) e a classe g-sec
export const cashSec = (id, iconName, title, body, hue = '', closed = false, pre = 'cx-') => html`<section class="card cash-sec${pre === 'g-' ? ' g-sec' : ''}" id="${pre}${id}" ?data-fechado=${closed}><div class="rot">${labelIc(iconName, hue)}<span class="rot-t">${title}</span></div>${body}</section>`;

const SPOKEN_MONTHS = 24;  // quantos meses o leitor de tela lê de um gráfico
export function drawFlow() {
  const el = $('#ch-flow');
  const series = CACHE.fluxo;
  if (!el || !series) return;
  const W = Math.max(200, el.clientWidth), H = 230, pr = 6, pt = 10, pb = 24;
  const max = Math.max(1, ...series.map(m => Math.max(m.ent, m.sai + m.apo + m.est)));
  const step = niceStep(max / 2), top = Math.ceil(max / step) * step, brands = brandsG(-top, top, step), pl = marginG(brands);
  const zero = pt + (H - pt - pb) / 2;
  const Y = v => zero - v / top * ((H - pt - pb) / 2);
  const strip = (W - pl - pr) / series.length, bw = Math.min(22, strip * 0.62);
  // muitos meses: menos nomes embaixo (o ano no lugar de janeiro) e pontos menores (e de um em um número que cabe no ano, para o ano cair sempre no
  // mesmo mês)
  const longText = series.length > 12, theyFit = series.length / Math.max(1, Math.floor((W - pl - pr) / 30)), rp = Math.max(1.6, Math.min(4, strip * 0.3));
  const stepN = series.length <= 7 ? 1 : longText ? [2, 3, 4, 6, 12, 24].find(n => n >= theyFit) || 60 : Math.max(2, Math.ceil(theyFit));
  let g = '';
  for (const [v, t] of brands) {
    const y = Y(v).toFixed(1);
    g = doMerge(g, svg`<line class="grid${v === 0 ? ' zero' : ''}" x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${(+y + 4).toFixed(1)}" text-anchor="end">${t}</text>`);
  }
  const r = Math.min(4, bw / 2);
  series.forEach((m, i) => {
    const x = pl + i * strip + (strip - bw) / 2, cls = m.prev ? ' prev' : '';
    if (m.ent > 0) { const h = zero - Y(m.ent); g = doMerge(g, svg`<path class="b-incoming${cls}" d="M${x},${zero - 1}v${-(h - r - 1)}q0,-${r} ${r},-${r}h${bw - 2 * r}q${r},0 ${r},${r}v${h - r - 1}z"/>`); }
    // barra de baixo empilhada: saídas, aportes e dia a dia (o último segmento tem a ponta arredondada)
    const secsList = [[m.sai, 'b-out' + cls], [m.apo, 'b-contribution' + cls], [m.est, 'b-estimate']].filter(sg => sg[0] > 0);
    let acc = 0;
    secsList.forEach(([v, c], k) => {
      const y0 = Y(-acc) + (k ? 2 : 1), h = Y(-(acc + v)) - y0;
      acc += v;
      if (h <= 0.5) return;
      if (k === secsList.length - 1 && h > r + 1) g = doMerge(g, svg`<path class="${c}" d="M${x},${y0}v${h - r}q0,${r} ${r},${r}h${bw - 2 * r}q${r},0 ${r},-${r}v${-(h - r)}z"/>`);
      else g = doMerge(g, svg`<rect class="${c}" x="${x}" y="${y0}" width="${bw}" height="${h}"/>`);
    });
    const cx = pl + i * strip + strip / 2;
    g = doMerge(g, svg`<circle class="pt-net" cx="${cx.toFixed(1)}" cy="${Y(m.net).toFixed(1)}" r="${rp.toFixed(1)}"/>`);
    const di = i - series.findIndex(x => x.atual);
    const namesIt = series.findIndex(x => x.atual) >= 0 ? di % stepN === 0 : i % stepN === 0;
    g = doMerge(g, namesIt ? svg`<text x="${cx.toFixed(1)}" y="${H - 6}" text-anchor="middle" class=${m.atual ? 'today-t' : nothing}>${longText && m.ym.slice(5) === '01' && !m.atual ? m.ym.slice(0, 4) : MONTHS[+m.ym.slice(5) - 1]}</text>` : '');
  });
  const readSet = series.slice(-SPOKEN_MONTHS);  // num período longo, os últimos: os outros estão na Tabela por mês
  el.setAttribute('aria-label', `Entradas e saídas por mês: ${readSet.map(m => `${monthName(m.ym, true)}${m.prev ? ' (previsto)' : ''}, entrou ${brl(m.ent, 0)}, saiu ${brl(m.sai + m.est, 0)}, sobrou ${brl(m.net, 0)}`).join('; ')}`);
  g = doMerge(g, svg`<rect id="fx-hl" class="hl-band" x="0" y="${pt}" width="${strip.toFixed(1)}" height="${H - pt - pb}" style="display:none"/>`);
  draw(keyed({}, html`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg><div class="tip" style="display:none"></div>`), el);  // de novo a cada vez: a dica fecha
  const chart = $('svg', el), tip = $('.tip', el), hl = $('#fx-hl', el);
  const show = ev => {
    const rc = chart.getBoundingClientRect();
    const i = Math.max(0, Math.min(series.length - 1, Math.floor(((ev.clientX - rc.left) * (W / (rc.width || W)) - pl) / strip)));
    const m = series[i];
    hl.setAttribute('x', (pl + i * strip).toFixed(1)); hl.style.display = '';
    tip.textContent = '';
    const hdr = document.createElement('div'); hdr.className = 't-d'; hdr.textContent = monthName(m.ym) + (m.prev ? ' · previsto' : m.atual ? ' · até agora e previsto' : '');
    tip.appendChild(hdr);
    const rows = [[m.ent, 'Entradas', 'var(--enter)'], [m.sai, m.est ? 'Saídas lançadas' : 'Saídas', 'var(--out)']];
    if (m.apo) rows.push([m.apo, 'Aportes', 'var(--contribution)']);
    if (m.est) rows.push([m.est, 'Dia a dia (média)', 'var(--muted)']);
    rows.push([m.net, 'Sobrou', 'var(--text)']);
    for (const [v, n, c] of rows) {
      const row = document.createElement('div'); row.className = 't-r';
      const k = document.createElement('i'); k.className = 'k'; k.style.setProperty('--kc', c);
      const b = document.createElement('b'); b.textContent = brl(v, 0);
      const sp = document.createElement('span'); sp.textContent = n;
      row.append(k, b, sp); tip.appendChild(row);
    }
    tip.style.display = '';
    const cx = pl + i * strip + strip / 2, tw = tip.offsetWidth;
    tip.style.left = Math.min(Math.max(0, cx > W / 2 ? cx - tw - 10 : cx + 10), W - tw) + 'px';
  };
  el.onpointerdown = show; el.onpointermove = show;
  el.onpointerleave = () => { tip.style.display = 'none'; hl.style.display = 'none'; };
}

// O sinal do Saldo em caixa, o caixa_do_mes do graficos.py. O saldo de cada dia, de hoje ao fim do mês do caixa, pelo que está lançado e pelos fixos
// (o que venceu e não foi pago conta hoje): o primeiro dia negativo é ruim; senão, o mês fecha positivo. fim: o saldo no último dia, o mesmo do
// expectedBalance
export function monthCash(h = today()) {
  const hj = iso(h), ym = compYm(hj), end = endComp(ym), mov = new Map(), sum = (day, v) => mov.set(day, (mov.get(day) || 0) + v);
  for (const l of S.d.lancamentos) {
    if (l.pulado || !l.pago) continue;
    const dc = paidDay(l);
    if (dc > hj && dc <= end) sum(dc, signal(l) * (+l.valor || 0) - totalDiscounts(l));
  }
  for (const l of entriesBetween(firstOpenMonth(), ym)) if (!l.pago) sum(l.dc < hj ? hj : l.dc, signal(l) * (+l.valor || 0));
  let s = cashBalance(hj), neg = null;
  for (let d = h; iso(d) <= end; d = addDays(d, 1)) {
    s += mov.get(iso(d)) || 0;
    if (!neg && round2(s) < -0.004) neg = iso(d);
  }
  return { mes: ym, fim: round2(s), negativo_em: neg, sinal: neg ? 'ruim' : 'bom',
    texto: neg ? `O caixa fica negativo em ${neg.slice(8, 10)}/${neg.slice(5, 7)}` : 'O caixa fecha o mês positivo' };
}
// Quanto o patrimônio subiu ou caiu em 12 meses, pelo histórico (o variacao_patrimonio do graficos.py): o último ponto contra o último de
// um ano antes; com menos de um ano, contra o primeiro (de outro mês). Subiu é bom, caiu é ruim. A frase da Evolução do patrimônio, a mesma
// nos Gráficos e na Evolução do Investimentos: a do netWorthChange, pelo De quem (Todos, Meus ou Terceiros); com um banco ou uma pessoa
// no Filtros, nenhuma (o histórico é só do De quem)
export function variationSentence(g) {
  const u = S.ui, v = g.length && !u.banco && !(u.filtro === 'terc' && u.pessoa)
    ? netWorthChange(u.filtro === 'meus' ? 'meu' : u.filtro === 'terc' ? 'terceiros' : 'total') : null;
  return v ? { html: html`<p class="g-txt${v.sinal === 'neutro' ? '' : ' ' + v.sinal}">${v.texto}</p>`, tom: signalTone(v.sinal) } : { html: '', tom: '' };
}
function netWorthChange(field = 'meu') {
  const pts = (S.d.historico || []).filter(p => p && typeof p.d === 'string' && /^\d{4}-\d{2}-\d{2}/.test(p.d))
    .map(p => [p.d.slice(0, 10), +(field in p ? p[field] : field === 'meu' ? p.total : 0) || 0]).sort((a, b) => a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0);
  if (pts.length < 2) return null;
  const [endD, endV] = pts[pts.length - 1], target = (+endD.slice(0, 4) - 1) + endD.slice(4);
  const [baseD, baseV] = pts.slice().reverse().find(p => p[0] <= target) || pts[0];
  const months = (+endD.slice(0, 4) - +baseD.slice(0, 4)) * 12 + +endD.slice(5, 7) - +baseD.slice(5, 7);
  if (months < 1 || baseV <= 0) return null;
  const p = one1((endV - baseV) / baseV * 100), when = `em ${months} ${months === 1 ? 'mês' : 'meses'}`;
  return { pct: p, meses: months, sinal: p > 0 ? 'bom' : p < 0 ? 'ruim' : 'neutro', texto: p > 0 ? `Subiu ${pctG(p)} ${when}` : p < 0 ? `Caiu ${pctG(-p)} ${when}` : `Ficou igual ${when}` };
}

export function drawBalance() {
  const el = $('#ch-balance');
  const series = CACHE.fluxo;
  if (!el || !series) return;
  const W = Math.max(200, el.clientWidth), H = 190, pr = 10, pt = 12, pb = 24;
  const vals = series.map(m => m.saldo);
  let lo = Math.min(0, ...vals), hi = Math.max(...vals, 1);
  const step = niceStep((hi - lo) / 4 || 1);
  lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
  const brands = brandsG(lo, hi, step), pl = marginG(brands);
  const X = i => pl + (i + 0.5) * (W - pl - pr) / series.length;
  const Y = v => pt + (1 - (v - lo) / ((hi - lo) || 1)) * (H - pt - pb);
  let g = '';
  for (const [v, t] of brands) {
    const y = Y(v).toFixed(1);
    g = doMerge(g, svg`<line class="grid${Math.abs(v) < 1e-9 ? ' zero' : ''}" x1="${pl}" x2="${W - pr}" y1="${y}" y2="${y}"/><text x="${pl - 6}" y="${(+y + 4).toFixed(1)}" text-anchor="end">${t}</text>`);
  }
  const ia = series.findIndex(m => m.atual);
  const cutoff = ia >= 0 ? ia : series.filter(m => !m.prev).length - 1;
  const path = (a, b) => series.slice(a, b + 1).map((m, k) => `${k ? 'L' : 'M'}${X(a + k).toFixed(1)},${Y(m.saldo).toFixed(1)}`).join('');
  g = doMerge(g, (cutoff >= 0) ? svg`<path class="l-hist" d="${path(0, cutoff)}"/>` : '');
  g = doMerge(g, (cutoff < series.length - 1) ? svg`<path class="l-proj" d="${path(Math.max(0, cutoff), series.length - 1)}"/>` : '');
  const sm = jumpG(MONTHS, (W - pl - pr) / series.length), end = ia >= 0 ? ia : series.length - 1;  // os meses que cabem, a partir do de agora
  series.forEach((m, i) => {
    g = doMerge(g, ((i - end) % sm === 0) ? svg`<text x="${X(i).toFixed(1)}" y="${H - 6}" text-anchor="middle" class=${m.atual ? 'today-t' : nothing}>${MONTHS[+m.ym.slice(5) - 1]}</text>` : '');
  });
  g = doMerge(g, (cutoff >= 0) ? svg`<circle class="pt" cx="${X(cutoff).toFixed(1)}" cy="${Y(series[cutoff].saldo).toFixed(1)}" r="4.5" fill="var(--accent)"/>` : '');
  g = doMerge(g, svg`<circle class="pt" cx="${X(series.length - 1).toFixed(1)}" cy="${Y(series[series.length - 1].saldo).toFixed(1)}" r="4.5" fill="var(--accent)"/>`);
  el.setAttribute('aria-label', `Saldo em caixa no fim de cada mês: ${series.slice(-SPOKEN_MONTHS).map(m => `${monthName(m.ym, true)}${m.prev ? ' (previsto)' : ''}, ${brl(m.saldo, 0)}`).join('; ')}`);
  g = doMerge(g, svg`<g id="sd-x" style="display:none"><line class="cross" y1="${pt}" y2="${H - pb}"/><circle class="pt" r="4.5" fill="var(--accent)"/></g>`);
  draw(keyed({}, html`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg><div class="tip" style="display:none"></div>`), el);  // de novo a cada vez: a dica fecha
  const chart = $('svg', el), tip = $('.tip', el), cr = $('#sd-x', el);
  const show = ev => {
    const rc = chart.getBoundingClientRect();
    const i = Math.max(0, Math.min(series.length - 1, Math.round(((ev.clientX - rc.left) * (W / (rc.width || W)) - pl) / ((W - pl - pr) / series.length) - 0.5)));
    const m = series[i], x = X(i);
    cr.style.display = ''; $('line', cr).setAttribute('x1', x); $('line', cr).setAttribute('x2', x);
    $('circle', cr).setAttribute('cx', x); $('circle', cr).setAttribute('cy', Y(m.saldo));
    tip.textContent = '';
    const hdr = document.createElement('div'); hdr.className = 't-d'; hdr.textContent = `Fim de ${monthName(m.ym)}${m.prev || m.atual ? ' · previsto' : ''}`;
    const row = document.createElement('div'); row.className = 't-r';
    const b = document.createElement('b'); b.textContent = brl(m.saldo, 0);
    const sp = document.createElement('span'); sp.textContent = 'em caixa';
    row.append(b, sp); tip.append(hdr, row);
    tip.style.display = '';
    const tw = tip.offsetWidth;
    tip.style.left = Math.min(Math.max(0, x > W / 2 ? x - tw - 10 : x + 10), W - tw) + 'px';
  };
  el.onpointerdown = show; el.onpointermove = show;
  el.onpointerleave = () => { tip.style.display = 'none'; cr.style.display = 'none'; };
}
