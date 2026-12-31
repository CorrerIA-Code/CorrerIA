/* À vista ou parcelado, e o financiamento. */
import { dateField, ic } from "../components/date-field.js";
import { moreHeader, moreLead, fieldLabel } from "../components/search.js";
import { TOP_SHEET, openSheet, confirm, closeSheet, renderSheet } from "../components/sheet.js";
import { persist, refuse } from "../core/save.js";
import { S } from "../core/state.js";
import { LONG_MONTHS, compToday, longDayText, memo } from "../helpers/cash-math.js";
import { NF2, addMonths, brl, outsideBrl, daysBetween, today, iso, pData, pct, plural, uid } from "../helpers/format.js";
import { taxBands, taxRate } from "../helpers/investment-tax.js";
import { byScope, rateLabel, annualRate, todayValue } from "../helpers/investments-math.js";
import { classes, asText, html, chunks, renderInto, valorVivo } from "../shared/lit.js";
import { trashFooter } from "./benefit-form.js";
import { btOther, round2 } from "./entry-form-parts.js";
import { installmentOf } from "./entry-form.js";
import { monthEnd } from "./home.js";
import { monthNameH } from "./salary-hours.js";
import { NAME } from "../shared/text-sizes.js";

// Economia real do plano anual: o desconto menos o que o dinheiro das mensalidades renderia nos seus investimentos.
// O dinheiro sai mês a mês, então vale o investimento seu com liquidez diária que rende mais (líquido de IR);
// sem nenhum com liquidez diária, a média dos seus investimentos; sem investimentos, 100% do CDI.
function reserveIncome() {
  return memo('reserva', () => {
    const mineList = byScope('meu').filter(i => !['estimado', 'parado'].includes(i.indexador) && annualRate(i) > 0);
    const settles = i => annualRate(i) * (1 - taxRate(taxBands(i), 200));
    const liq = mineList.filter(i => i.liquidez === 'diaria');
    if (liq.length) {
      const i = liq.reduce((a, b) => settles(b) > settles(a) ? b : a);
      return { r: annualRate(i), tax: taxBands(i), onde: `em ${i.nome} (${rateLabel(i)})`, curto: i.nome };
    }
    if (mineList.length) {
      const V = mineList.reduce((s, i) => s + todayValue(i), 0);
      const r = V > 0 ? mineList.reduce((s, i) => s + todayValue(i) * annualRate(i), 0) / V : 0;
      return { r, tax: taxBands({}), onde: `na média dos seus investimentos (${pct(r * 100)}% a.a.)`, curto: 'seus investimentos' };
    }
    return { r: (+S.d.indices.cdi || 0) / 100, tax: taxBands({}), onde: `a 100% do CDI (${pct(+S.d.indices.cdi || 0)}% a.a.)`, curto: '100% do CDI' };
  });
}
export function actualEconomia(monthly, yearly) {
  const rs = reserveIncome(), rm = Math.pow(1 + rs.r, 1 / 12) - 1;
  let pv = 0; // quanto precisa estar investido hoje para pagar as 12 mensalidades
  for (let k = 0; k < 12; k++) pv += monthly / (1 + (Math.pow(1 + rm, k) - 1) * (1 - taxRate(rs.tax, k * 30.44)));
  return { real: pv - yearly, rende: 12 * monthly - pv, desconto: 12 * monthly - yearly, rs };
}
export const actualOf = x => memo('real:' + x.id + ':' + x.valor + ':' + x.preco_anual, () => actualEconomia(x.valor, x.preco_anual));

/* À vista ou parcelado? Quanto precisa estar rendendo hoje para pagar as parcelas (a primeira em 30 dias), contra o preço à vista; e se, à vista, o
   mês fecha no vermelho. O cash_or_installments.py */
export let AV = null;
function comparesPurchase(atSight, times, installment) {
  const rs = reserveIncome(), rm = Math.pow(1 + rs.r, 1 / 12) - 1;
  let pv = 0;
  for (let k = 1; k <= times; k++) pv += installment / (1 + (Math.pow(1 + rm, k) - 1) * (1 - taxRate(rs.tax, k * 30.44)));
  const diff = pv - atSight, f = monthEnd();
  return { melhor: Math.abs(diff) < Math.max(1, atSight * 0.005) ? 'tanto_faz' : diff > 0 ? 'avista' : 'parcelado', dif: round2(Math.abs(diff)), total: round2(installment * times),
    falta: f.ent > 0 && f.res >= 0 ? Math.max(0, round2(atSight - f.res)) : 0, rs };
}
export function purchaseResponse() {
  const f = AV, n = +f.vezes || 0;
  if (!(f.avista > 0 && f.parcela > 0 && n >= 2 && n <= 600)) return '';
  const r = comparesPurchase(f.avista, n, f.parcela);
  return html`<p class="hit-says">${r.melhor === 'avista' ? html`<b>À vista.</b> Parcelar custa ${brl(r.dif, 0)} a mais, mesmo com o dinheiro rendendo.`
    : r.melhor === 'parcelado' ? html`<b>Parcelado.</b> Sobram ${brl(r.dif, 0)}, se o dinheiro ficar rendendo até pagar as parcelas.` : html`<b>Dá quase na mesma.</b>`}</p>
    ${r.falta && r.melhor !== 'parcelado' ? html`<div class="notice-fixed">${ic('info', 'ic-s')}<span>À vista, faltam ${brl(r.falta, 0)} para fechar ${monthNameH(compToday())}.</span></div>` : ''}
    <div class="help-text">Parcelado, o total é ${brl(r.total)}. O rendimento usado é o ${r.rs.curto === '100% do CDI' ? 'do CDI' : `de ${asText(r.rs.curto)}`}.</div>`;
}
// da Nova despesa vêm as parcelas (o valor dela é o total parcelado); falta só o preço à vista
export function openCashPrice(total, times) {
  AV = { avista: 0, vezes: times || '', parcela: total && times >= 2 ? installmentOf(total, times) : 0 };
  const din = k => html`<div class="prefix"><span>R$</span><input id="purchase-${k}" data-av="${k}" inputmode="numeric" autocomplete="off" .value=${valorVivo(AV[k] ? NF2.format(AV[k]) : '')} placeholder="0,00"></div>`;
  openSheet(() => ({ titulo: 'À vista ou parcelado?', icone: 'percent', corpo: html`<div class="form-field"><label for="purchase-avista">Preço à vista</label>${din('avista')}</div>
    <div class="duo"><div class="form-field"><label for="purchase-vezes">Parcelas</label><div class="prefix"><input id="purchase-vezes" data-av="vezes" inputmode="numeric" autocomplete="off" .value=${valorVivo(AV.vezes)} placeholder="10"><span>vezes</span></div></div>
      <div class="form-field"><label for="purchase-parcela">Cada parcela</label>${din('parcela')}</div></div>
    <div class="form-field" id="purchase-answer" aria-live="polite" ${renderInto(purchaseResponse())}></div>` }), null, true);
}
export const cashPriceCard = () => html`<section class="card" id="avista">${moreHeader('percent', 'À vista ou parcelado?')}${moreLead('Compara os dois preços, com o que o seu dinheiro renderia até pagar as parcelas.')}
  <button class="btn out footer-status" data-a="avista">${ic('percent')}Fazer a conta</button></section>`;

/* O financiamento da casa, do carro ou o empréstimo. Quanto falta, e se vale antecipar contra deixar o dinheiro rendendo. As contas são as do
   financing.py, centavo a centavo: parcelas, resumo, simular */
export const finOn = () => S.d.ajustes.financia === true;
const FIN_KINDS = [['casa', 'Casa', 'home'], ['carro', 'Carro', 'car'], ['emprestimo', 'Empréstimo', 'hand-coins'], ['outro', 'Outro', 'dots']];
const icFin = f => (FIN_KINDS.find(t => t[0] === f.tipo) || FIN_KINDS[3])[2];
const financeMonthRate = f => f.juros_em === 'mes' ? f.juros / 100 : Math.pow(1 + f.juros / 100, 1 / 12) - 1;
const finLoanPayment = (balance, i, n) => round2(i > 0 ? balance * i / (1 - Math.pow(1 + i, -n)) : balance / n);
function finInstallments(f, extra) {
  const i = financeMonthRate(f), b = f.banco, start = pData(f.primeira), due = k => iso(addMonths(start, k)), sac = f.sac;
  let k = 0, balance = f.valor, n = f.vezes;
  if (b) { balance = b.valor; n = b.faltam; while (k < 600 && due(k) <= b.data) k++; }
  const before = k, queue = [...f.extras.filter(e => !b || e.data > b.data), ...(extra ? [extra] : [])].sort((x, y) => x.data < y.data ? -1 : x.data > y.data ? 1 : 0), out = [];
  let recurring = sac ? balance / n : finLoanPayment(balance, i, n);
  while (balance > 0 && n > 0) {
    const day = due(k++);
    while (queue.length && queue[0].data < day) {
      const e = queue.shift();
      balance = Math.max(0, round2(balance - e.valor));
      if (balance && e.corta === 'valor') recurring = sac ? balance / n : finLoanPayment(balance, i, n);
      else if (balance) n = Math.min(n, Math.max(1, Math.ceil((sac || i <= 0 ? balance / recurring : -Math.log(Math.max(1e-12, 1 - balance * i / recurring)) / Math.log(1 + i)) - 1e-3)));
    }
    if (balance <= 0) break;
    const interestCharges = round2(balance * i);
    let v = sac ? round2(recurring) + interestCharges : recurring;
    if (n === 1 || v >= balance + interestCharges) v = balance + interestCharges;
    v = round2(v);
    out.push({ data: day, valor: v, juros: interestCharges, saldo: balance });
    balance = round2(balance + interestCharges - v);
    n--;
  }
  return { antes: before, ps: out };
}
function finSummary(f, extra) {
  const h = iso(today()), { antes: before, ps } = finInstallments(f, extra), remains = ps.filter(p => p.data >= h), total = k => round2(remains.reduce((s, p) => s + p[k], 0));
  return { falta: remains.length ? remains[0].saldo : 0, faltam: remains.length, pagas: before + ps.length - remains.length, soma: total('valor'), juros: total('juros'),
    proxima: remains[0] || null, fim: remains.length ? remains[remains.length - 1].data : '', resta: remains };
}
function simulateFinance(f, value, cuts) {
  const without = finSummary(f), h = today(), rs = reserveIncome();
  value = Math.min(round2(value), without.falta);
  if (!(value > 0)) return null;
  const with_ = finSummary(f, { id: '', data: iso(h), valor: value, corta: cuts });
  let savesMoney = 0, pv = 0;
  without.resta.forEach((p, k) => {
    const diff = p.valor - (with_.resta[k] ? with_.resta[k].valor : 0), days = daysBetween(h, pData(p.data));
    savesMoney += diff;
    pv += diff / (1 + (Math.pow(1 + rs.r, days / 365) - 1) * (1 - taxRate(rs.tax, days)));
  });
  const economia = Math.max(0, round2(savesMoney - value)), wouldRender = pv > 0 ? Math.max(0, round2(value * savesMoney / pv - value)) : 0, diff = economia - wouldRender;
  return { valor: value, menos: without.faltam - with_.faltam, economia, renderia: wouldRender, quita: !with_.faltam, rs,
    melhor: Math.abs(diff) < Math.max(1, Math.max(economia, wouldRender) * 0.03) ? 'tanto_faz' : diff > 0 ? 'antecipar' : 'investir', de: without.proxima.valor, para: with_.proxima ? with_.proxima.valor : 0 };
}
export const missingFin = () => finOn() ? memo('faltaFin', () => round2(S.d.financiamentos.reduce((s, f) => s + finSummary(f).falta, 0))) : 0;
const finBar = r => html`<span class="benefit-bar" aria-hidden="true"><i style="width:${Math.round(r.pagas / Math.max(1, r.pagas + r.faltam) * 100)}%"></i></span>`;
const outOfHowMany = r => r.faltam ? `${r.faltam === 1 ? 'Falta' : 'Faltam'} ${r.faltam} de ${plural(r.pagas + r.faltam, 'parcela', 'parcelas')}` : 'Tudo pago';
export function finCard() {
  const fs = S.d.financiamentos;
  return html`<section class="card" id="financiamentos">${moreHeader('hand-coins', 'Financiamentos', fs.length > 1 ? brl(missingFin(), 0) : '')}${moreLead('Quanto falta para quitar hoje. Toque para ver se vale antecipar.')}
    ${chunks(fs.map(f => { const r = finSummary(f); return html`<button class="bank-row vault-row" data-a="fin" data-id="${f.id}"><span class="home" style="--c:var(--accent)">${ic(icFin(f), 'ic-s')}</span>
      <div class="op-t"><b>${f.nome}</b><span>${outOfHowMany(r)}</span>${finBar(r)}</div><span class="op-n">${brl(r.falta, 0)}</span></button>`; }))
      || html`<button class="btn new-button is-wide footer-bank" data-a="fin-novo">${ic('plus')}Novo financiamento</button>`}</section>`;
}
const FIN_VALUES = [1000, 5000, 10000];
export let FIN = null, FFIN = null;
const findFin = () => S.d.financiamentos.find(x => x.id === (FIN && FIN.id));
const monthYearFin = s => `${LONG_MONTHS[+s.slice(5, 7) - 1]} de ${s.slice(0, 4)}`;
const moneyFin = (k, id = k) => html`<div class="prefix" ${classes({ error: FFIN.erros[k] })}><span>R$</span><input id="loan-${id}" data-fin="${k}" inputmode="numeric" autocomplete="off" .value=${valorVivo(FFIN[k] ? NF2.format(FFIN[k]) : '')} placeholder="0,00"></div>${finError(k)}`;
const finError = k => FFIN.erros[k] ? html`<div class="msg-error">${FFIN.erros[k]}</div>` : '';
const secFinance = (action, label, ops, isValid) => html`<div class="seg mini" data-choice-grid role="radiogroup" aria-label="${label}">${ops.map(([v, t, i]) =>
  html`<button type="button" class="${v === isValid ? 'on' : ''}" role="radio" aria-checked="${v === isValid}" data-a="${action}" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`)}</div>`;
const CUT_FIN = [['parcelas', 'Cortar parcelas', 'calendar'], ['valor', 'Baixar a parcela', 'trendDown']];
export function finResponse() {
  const f = findFin(), r = f && simulateFinance(f, FIN.valor, FIN.corta);
  if (!r) return '';
  const c = r.rs.curto, where = c === '100% do CDI' ? 'a 100% do CDI' : c === 'seus investimentos' ? 'como os seus investimentos' : `em ${asText(c)}`;
  return html`<p class="hit-says">${r.quita ? html`Quitar hoje custa ${brl(r.valor)} e economiza <b>${brl(r.economia, 0)}</b> de juros.`
    : FIN.corta === 'valor' ? html`A parcela cai de ${brl(r.de)} para <b>${brl(r.para)}</b>, e você economiza <b>${brl(r.economia, 0)}</b> de juros.`
      : html`Corta <b>${plural(r.menos, 'parcela', 'parcelas')}</b> e economiza <b>${brl(r.economia, 0)}</b> de juros.`}</p>
    <p class="hit-says">${r.melhor === 'antecipar' ? html`<b>Antecipar vale mais.</b>` : r.melhor === 'investir' ? html`<b>Investir vale mais.</b>` : html`<b>Dá quase na mesma.</b>`} Investido ${where}, esse dinheiro renderia ${brl(r.renderia, 0)}, já sem o imposto.</p>`;
}
function openFin(id) {
  FIN = { id, corta: 'parcelas', outro: false, valor: 0 };
  const ini = findFin();
  if (!ini) return;
  const fits = FIN_VALUES.filter(v => v < finSummary(ini).falta);
  FIN.valor = fits.includes(5000) ? 5000 : fits[fits.length - 1] || finSummary(ini).falta;
  openSheet(() => {
    const f = findFin();
    if (!f) return { titulo: 'Financiamento', icone: 'hand-coins', corpo: html`<p class="confirm-txt">Esse financiamento foi apagado em outro aparelho.</p>`, pe: '' };
    const r = finSummary(f), vs = FIN_VALUES.filter(v => v < r.falta), paysOff = !FIN.outro && !vs.includes(FIN.valor);
    const bt = (v, t, on, i) => html`<button type="button" class="${on ? 'on' : ''}" role="radio" aria-checked="${on}" data-a="fin-valor" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`;
    const extras = f.extras.slice().sort((x, y) => y.data.localeCompare(x.data)).map(e => html`<button class="bank-row" data-a="fin-extra" data-id="${e.id}"><span class="home" style="--c:#8BD45F">${ic('check', 'ic-s')}</span>
      <div class="op-t"><b>${longDayText(e.data)}</b><span>${e.corta === 'valor' ? 'Baixou a parcela' : 'Cortou parcelas'}</span></div><span class="op-n">${brl(e.valor)}</span></button>`);
    return {
      titulo: f.nome, icone: icFin(f),
      corpo: html`<p class="hit-says vault-has"><b>${r.faltam ? brl(r.falta) : 'Tudo pago'}</b></p>
        ${r.faltam ? html`<p class="hit-says">É o que falta para quitar hoje. ${outOfHowMany(r)}.</p>${finBar(r)}
        <div class="stat-duo loan-duo"><div><span>Próxima parcela</span><b>${brl(r.proxima.valor)}</b><small class="neutro">${longDayText(r.proxima.data)}</small></div>
          <div><span>Juros até o fim</span><b>${brl(r.juros, 0)}</b><small class="neutro">acaba em ${monthYearFin(r.fim)}</small></div></div>
        <div class="form-field">${fieldLabel('percent', 'Antecipar quanto?')}<div class="seg mini" data-choice-grid role="radiogroup" aria-label="Antecipar quanto?">${vs.map(v => bt(v, outsideBrl(v, 0), !FIN.outro && FIN.valor === v, 'wallet'))}${bt('quitar', 'Quitar', paysOff, 'check')}${
          btOther(FIN.outro, { role: 'radio', 'aria-checked': FIN.outro, 'data-a': 'fin-outro' })}</div>
          ${FIN.outro ? html`<div class="other-n"><div class="prefix"><span>R$</span><input id="loan-how-much" data-fin-quanto inputmode="numeric" autocomplete="off" aria-label="Antecipar quanto?" .value=${valorVivo(FIN.valor ? NF2.format(FIN.valor) : '')} placeholder="0,00"></div></div>` : ''}</div>
        ${paysOff ? '' : html`<div class="form-field">${fieldLabel('sliders', 'Para')}${secFinance('fin-corta', 'Para', CUT_FIN, FIN.corta)}</div>`}
        <div class="form-field" id="loan-answer" aria-live="polite" ${renderInto(finResponse())}></div>
        <div class="help-text">O número oficial é o do banco: seguros, taxas e correção ficam fora desta conta.${f.banco ? ` Acertado pelo banco em ${longDayText(f.banco.data)}.` : ''}</div>
        <div class="vault-btns"><button class="btn out" data-a="fin-antecipei">${ic('check')}Já antecipei</button><button class="btn out" data-a="fin-banco">${ic('bank')}Acertar pelo banco</button></div>` : ''}
        ${extras.length ? html`<div class="vault-movs">${extras}</div>` : ''}`,
      pe: html`${trashFooter('fin-apagar')}<button class="btn pri" data-a="fin-editar">${ic('edit')}Editar</button>`,
    };
  });
}
// o contrato: Novo e Editar financiamento
export function openFinForm(id) {
  const f = id && S.d.financiamentos.find(x => x.id === id);
  FFIN = f ? { id, nome: f.nome, tipo: f.tipo, valor: f.valor, juros: String(f.juros).replace('.', ','), juros_em: f.juros_em, vezes: String(f.vezes), primeira: f.primeira, sac: f.sac, erros: {} }
    : { id: '', nome: '', tipo: 'casa', valor: 0, juros: '', juros_em: 'ano', vezes: '', primeira: '', sac: true, erros: {} };
  openSheet(() => {
    const f = FFIN;
    return {
      titulo: f.id ? 'Editar financiamento' : 'Novo financiamento', icone: 'hand-coins',
      corpo: html`<div class="form-field"><label for="loan-nome">Nome</label><input id="loan-nome" class="inp" ${classes({ error: f.erros.nome })} data-fin="nome" maxlength="${NAME}" .value=${valorVivo(f.nome)} placeholder="Ex.: Casa" autocomplete="off">${finError('nome')}</div>
        <div class="form-field">${fieldLabel('tag', 'O que é')}${secFinance('fin-tipo', 'O que é', FIN_KINDS, f.tipo)}</div>
        <div class="form-field"><label for="loan-valor">Valor financiado</label>${moneyFin('valor')}</div>
        <div class="form-field"><label for="loan-juros">Juros</label><div class="duo"><div><div class="prefix" ${classes({ error: f.erros.juros })}><input id="loan-juros" data-fin="juros" inputmode="decimal" autocomplete="off" .value=${valorVivo(f.juros)} placeholder="0"><span>%</span></div></div>
          <div>${secFinance('fin-juros-em', 'Juros', [['mes', 'Ao mês', 'calendar'], ['ano', 'Ao ano', 'calendar-days']], f.juros_em)}</div></div>${finError('juros')}<div class="help-text">No contrato, é a taxa efetiva.</div></div>
        <div class="form-field"><label for="loan-vezes">Parcelas</label><div class="prefix" ${classes({ error: f.erros.vezes })}><input id="loan-vezes" data-fin="vezes" inputmode="numeric" maxlength="4" autocomplete="off" .value=${valorVivo(f.vezes)} placeholder="Ex.: 360"><span>vezes</span></div>${finError('vezes')}</div>
        <div class="form-field">${fieldLabel('trendDown', 'O valor delas')}${secFinance('fin-sac', 'O valor delas', [['iguais', 'Todas iguais', 'minus'], ['menos', 'Vão diminuindo', 'trendDown']], f.sac ? 'menos' : 'iguais')}
          <div class="help-text">${f.sac ? 'É a tabela SAC, comum na casa.' : 'É a tabela Price, comum no carro e no empréstimo.'}</div></div>
        ${dateField('loan-primeira', 'Primeira parcela', f.primeira, { 'data-fin': 'primeira' }, { tipo: 'livre' })}${finError('primeira')}`,
      pe: html`<button class="btn pri" data-a="fin-ok">${ic('check')}${f.id ? 'Salvar' : 'Adicionar'}</button>`,
    };
  }, null, !!TOP_SHEET);
}
function saveFinanceForm() {
  const f = FFIN, e = f.erros = {}, interestCharges = +String(f.juros).replace(',', '.'), times = +f.vezes;
  if (!f.nome.trim()) e.nome = 'Diga um nome.';
  if (!(f.valor > 0)) e.valor = 'Diga o valor financiado.';
  if (!String(f.juros).trim() || !(interestCharges >= 0 && interestCharges <= 100)) e.juros = 'Diga a taxa, de 0 a 100%.';
  if (!(times >= 1 && times <= 600)) e.vezes = 'De 1 a 600 parcelas.';
  if (!f.primeira) e.primeira = 'Diga quando venceu ou vence a primeira.';
  if (Object.keys(e).length) { renderSheet(); return; }
  const v = { nome: f.nome.trim(), tipo: f.tipo, valor: f.valor, juros: interestCharges, juros_em: f.juros_em, vezes: times, primeira: f.primeira, sac: f.sac }, newItem = f.id || 'fi-' + uid();
  persist(d => {
    if (!f.id) { d.financiamentos.push(Object.assign({ id: newItem, extras: [] }, v)); return; }
    const x = d.financiamentos.find(y => y.id === f.id);
    if (!x) refuse('Esse financiamento foi apagado em outro aparelho.');
    Object.assign(x, v);
  }, f.id ? 'Salvo' : 'Financiamento adicionado', true).then(ok => { if (!ok) return; if (f.id) closeSheet(false, true); else openFin(newItem); });
}
// Já antecipei (id: a que já está lá) e Acertar pelo banco: o valor e o dia
function openFinExtra(id) {
  const f = findFin(), e = id && f && f.extras.find(x => x.id === id);
  if (!f || id && !e) return;
  FFIN = { id: id || '', valor: e ? e.valor : FIN.valor, corta: e ? e.corta : FIN.corta, data: e ? e.data : iso(today()), erros: {} };
  openSheet(() => ({
    titulo: 'Já antecipei', icone: 'check',
    corpo: html`<div class="form-field"><label for="loan-pago">Quanto</label>${moneyFin('valor', 'pago')}</div>
      <div class="form-field">${fieldLabel('sliders', 'O que mudou')}${secFinance('fin-extra-corta', 'O que mudou', [['parcelas', 'Cortou parcelas', 'calendar'], ['valor', 'Baixou a parcela', 'trendDown']], FFIN.corta)}</div>
      ${dateField('loan-data', 'Data', FFIN.data, { 'data-fin': 'data' }, { tipo: 'passado', max: iso(today()) })}`,
    pe: html`${FFIN.id ? trashFooter('fin-extra-apagar') : ''}<button class="btn pri" data-a="fin-extra-ok">${ic('check')}Salvar</button>`,
  }), null, true);
}
function openFinBank() {
  const f = findFin(), r = f && finSummary(f);
  if (!f) return;
  FFIN = { valor: 0, faltam: String(r.faltam), data: iso(today()), tinha: !!f.banco, erros: {} };
  openSheet(() => ({
    titulo: 'Acertar pelo banco', icone: 'bank',
    corpo: html`<p class="panel-intro">Copie do aplicativo do banco. A conta segue daí para a frente.</p>
      <div class="form-field"><label for="loan-saldo">Quanto falta para quitar</label>${moneyFin('valor', 'saldo')}</div>
      <div class="form-field"><label for="loan-remaining">Parcelas que faltam</label><input id="loan-remaining" class="inp" ${classes({ error: FFIN.erros.faltam })} data-fin="faltam" inputmode="numeric" maxlength="4" autocomplete="off" .value=${valorVivo(FFIN.faltam)}>${finError('faltam')}</div>
      ${dateField('loan-data', 'Data', FFIN.data, { 'data-fin': 'data' }, { tipo: 'passado', max: iso(today()) })}`,
    pe: html`${FFIN.tinha ? trashFooter('fin-banco-tirar') : ''}<button class="btn pri" data-a="fin-banco-ok">${ic('check')}Salvar</button>`,
  }), null, true);
}
function changeFin(change, ok) {
  const id = FIN.id;
  return persist(d => {
    const x = d.financiamentos.find(y => y.id === id);
    if (!x) refuse('Esse financiamento foi apagado em outro aparelho.');
    change(x);
  }, ok, true).then(wasDone => { if (wasDone) closeSheet(false, true); });
}
function saveFinanceExtra() {
  const f = FFIN, fin = findFin(), without = fin && Object.assign({}, fin, { extras: fin.extras.filter(e => e.id !== f.id) });
  // o que faltava no dia dela, sem ela
  const missing = without ? (finInstallments(without).ps.find(p => p.data > f.data) || { saldo: 0 }).saldo : 0;
  f.erros = !(f.valor > 0) ? { valor: 'Diga o valor.' } : f.valor > missing ? { valor: `É mais do que falta: ${brl(missing)}.` } : {};
  if (f.erros.valor) { renderSheet(); return; }
  changeFin(x => {
    const v = { data: f.data, valor: f.valor, corta: f.corta }, e = f.id && x.extras.find(y => y.id === f.id);
    if (e) Object.assign(e, v); else x.extras.push(Object.assign({ id: 'fx-' + uid() }, v));
  }, f.id ? 'Salvo' : 'Antecipação anotada');
}
function saveFinanceBank() {
  const f = FFIN, n = +f.faltam;
  f.erros = {};
  if (!(f.valor > 0)) f.erros.valor = 'Diga quanto falta.';
  if (!(n >= 1 && n <= 600)) f.erros.faltam = 'De 1 a 600 parcelas.';
  if (Object.keys(f.erros).length) { renderSheet(); return; }
  changeFin(x => { x.banco = { valor: f.valor, faltam: n, data: f.data }; }, 'Acertado pelo banco');
}
export function finAction(a, id, v) {
  switch (a) {
    case 'fin': openFin(id); break;
    case 'fin-novo': openFinForm(); break;
    case 'fin-editar': openFinForm(FIN.id); break;
    case 'fin-ok': saveFinanceForm(); break;
    // a tabela segue o que é: a casa costuma ser a que diminui; o carro e o empréstimo, a de parcelas iguais
    case 'fin-tipo': if (!FFIN.id && !FFIN.sacMexido) FFIN.sac = v === 'casa'; FFIN.tipo = v; renderSheet(); break;
    case 'fin-juros-em': FFIN.juros_em = v; renderSheet(); break;
    case 'fin-sac': FFIN.sac = v === 'menos'; FFIN.sacMexido = true; renderSheet(); break;
    case 'fin-valor': Object.assign(FIN, { outro: false, valor: v === 'quitar' ? finSummary(findFin()).falta : +v }); renderSheet(); break;
    case 'fin-outro': Object.assign(FIN, { outro: true, valor: 0 }); renderSheet(); break;
    case 'fin-corta': FIN.corta = v; renderSheet(); break;
    case 'fin-antecipei': openFinExtra(); break;
    case 'fin-extra': openFinExtra(id); break;
    case 'fin-extra-corta': FFIN.corta = v; renderSheet(); break;
    case 'fin-extra-ok': saveFinanceExtra(); break;
    case 'fin-extra-apagar': { const e = FFIN.id; changeFin(x => { x.extras = x.extras.filter(y => y.id !== e); }, 'Antecipação apagada'); break; }
    case 'fin-banco': openFinBank(); break;
    case 'fin-banco-ok': saveFinanceBank(); break;
    case 'fin-banco-tirar': changeFin(x => { delete x.banco; }, 'A conta voltou a ser a do contrato'); break;
    case 'fin-apagar': { const f = findFin(); if (f) confirm({ titulo: 'Apagar financiamento?', texto: `Sai ${asText(f.nome)}, com as antecipações.`, botao: 'Apagar', perigo: true,
      acao: () => persist(d => { d.financiamentos = d.financiamentos.filter(x => x.id !== f.id); }, 'Financiamento apagado', true) }); break; }
  }
}
