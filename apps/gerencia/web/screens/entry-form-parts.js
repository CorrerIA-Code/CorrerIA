/* Os pedaços da janela de um lançamento: aporte, imposto, racha e reembolso. */
import { LONG_DAYS, dateField, ic } from "../components/date-field.js";
import { noAccent } from "../components/photos.js";
import { iaOn, keyRow, fieldLabel } from "../components/search.js";
import { TOP_SHEET, confirm, openSheet, renderSheet } from "../components/sheet.js";
import { readyVoice } from "../components/voice.js";
import { $ } from "../core/constants.js";
import { renderSheetLater } from "../core/events-input.js";
import { INV_GONE, persist, refuse } from "../core/save.js";
import { REFUND_DUE_DATE, S, clearRefund } from "../core/state.js";
import { FDS, LONG_MONTHS, OTHER_UNTIL, findEntry, addYm, adjustWeekend, catOf, descriptionKey, paidKey, accountOf, accounts, dateInMonth, longDayText, businessDay, isContribution, isReversal, holiday, capitalize, recurringMonths, otherNumber, recById, ymFrom, ymToday } from "../helpers/cash-math.js";
import { NF2, brl, clone, colorOk, fData, today, iso, pData, plural } from "../helpers/format.js";
import { numberValue } from "../components/number-choice.js";
import { bankOf, byScope, todayValue } from "../helpers/investments-math.js";
import { planRefundDays } from "../helpers/outside-rules.js";
import { camOk } from "../shared/camera.js";
import { attrs, classes, asText, html, doMerge, nothing, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { accountPeople } from "./bank-form.js";
import { splitOnMark, splitShare, splitOf, noSince } from "./cash-flow.js";
import { buildEntryForm, installmentOf } from "./entry-form.js";
import { freeEnds } from "./home.js";
import { F, setValue } from "./investment-form.js";
import { moveQuantity, quantityBack, quantityField, startQuantities } from "./investment-quantity.js";
import { OFFERS_URL } from "./opportunities.js";
import { PF } from "./pay.js";
import { finOn } from "./purchase-simulator.js";
import { refundDueDate, refundOn, refundOf } from "./refunds.js";
import { hoursState } from "./salary-hours.js";
import { joinAnd } from "./saving-tips.js";
import { optionsField } from "./settings.js";
import { NAME } from "../shared/text-sizes.js";

/* ------------------------------------------------------------------ Caixa: formulários */
export const round2 = v => Math.round((+v || 0) * 100) / 100;
export function lastAccount(kind) {
  const l = S.d.lancamentos.filter(x => x.tipo === kind && x.conta && !x.ajuste && !isReversal(x)).sort((a, b) => a.data < b.data ? 1 : -1)[0];
  if (l) return { conta: l.conta, cartao: !!l.cartao };
  const c = accounts().find(x => kind === 'despesa' && x.cartao) || accounts()[0];
  return { conta: c?.id || '', cartao: false };
}

// aberta de dentro de outra janela (Apagar fixo do formulário, por exemplo), fica por cima dela: Cancelar, X e Voltar voltam
// para a de baixo; escolher uma opção fecha todas e faz
export function choose({ titulo: title, texto: text, opcoes: options }) {
  openSheet(() => ({
    titulo: title,
    corpo: html`<p class="confirm-txt">${text}</p>`,
    pe: html`<div class="footer-col">${options.map((o, i) => html`<button class="btn${o.perigo ? ' risk' : o.pri ? ' pri' : ''}" data-a="escolha" data-v="${i}">${ic(o.icone || (o.perigo ? 'trash' : o.pri ? 'check' : 'chev'), 'ic-s')}${o.rotulo}</button>`)}
      <button class="btn" data-a="fechar">${ic('x')}Cancelar</button></div>`,
  }), null, !!TOP_SHEET);
  TOP_SHEET.opcoes = options;
}

// O Adicionar de Mais › Benefícios, no lugar do Novo benefício e do Nova oportunidade do fim dos cartões
export function openAssetChoice() {
  openSheet(() => ({
    titulo: 'Adicionar',
    corpo: html`<div class="choices">
      <button class="op" data-a="ben-novo"><span class="op-ic ok">${ic('gift')}</span><span class="op-t"><b>Benefício</b><span>Crédito, vantagem, seguro ou milhas de um plano, conta ou cartão</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="meta-nova"><span class="op-ic neutro">${ic('trend')}</span><span class="op-t"><b>Oportunidade</b><span>O que falta para ganhar mais: investindo, gastando ou mudando de plano</span></span>${ic('chev', 'chev')}</button>
    </div>`,
  }));
}
export function openNewChoice() {
  openSheet(() => ({
    titulo: 'Adicionar',
    corpo: html`<div class="choices">
      <button class="op" data-a="lanc-novo" data-v="despesa"><span class="op-ic warning">${ic('minus')}</span><span class="op-t"><b>Despesa</b><span>Conta, compra, gasto fixo ou parcelado</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="lanc-novo" data-v="receita"><span class="op-ic ok">${ic('plus')}</span><span class="op-t"><b>Recebimento</b><span>Salário, freelance, pix recebido</span></span>${ic('chev', 'chev')}</button>
      ${hoursState().pronto ? html`<button class="op" data-a="horas-nova"><span class="op-ic ok">${ic('clock')}</span><span class="op-t"><b>Horas trabalhadas</b><span>As horas de um dia, para o salário por hora</span></span>${ic('chev', 'chev')}</button>` : ''}
      <button class="op" data-a="aporte-novo"><span class="op-ic contribution">${ic('wallet')}</span><span class="op-t"><b>Aporte</b><span>Compromisso de aplicar nos seus investimentos</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="ia" data-v="caixa"><span class="op-ic">${ic('ia')}</span><span class="op-t"><b>Ler com IA</b><span>Fatura em PDF, print, foto de papel ou texto do WhatsApp</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="extrato"><span class="op-ic neutro">${ic('sheet')}</span><span class="op-t"><b>Trazer o extrato</b><span>O arquivo OFX ou CSV que o banco deixa baixar</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="novo-inv"><span class="op-ic neutro">${ic('wallet')}</span><span class="op-t"><b>Investimento</b><span>CDB, Tesouro, poupança, ações</span></span>${ic('chev', 'chev')}</button>
      ${S.d.investimentos.length ? html`<button class="op" data-a="ia-saldos" data-v=""><span class="op-ic">${ic('ia')}</span><span class="op-t"><b>Atualizar investimentos</b><span>Lista com o valor de agora de cada investimento; a IA calcula os aportes</span></span>${ic('chev', 'chev')}</button>` : ''}
      <button class="op" data-a="ben-novo"><span class="op-ic ok">${ic('gift')}</span><span class="op-t"><b>Benefício</b><span>Crédito, vantagem, seguro ou milhas de um plano, conta ou cartão</span></span>${ic('chev', 'chev')}</button>
      <button class="op" data-a="meta-nova"><span class="op-ic neutro">${ic('trend')}</span><span class="op-t"><b>Oportunidade</b><span>O que falta para ganhar mais: investindo, gastando ou mudando de plano</span></span>${ic('chev', 'chev')}</button>
      ${finOn() ? html`<button class="op" data-a="fin-novo"><span class="op-ic warning">${ic('hand-coins')}</span><span class="op-t"><b>Financiamento</b><span>A casa, o carro ou um empréstimo em parcelas</span></span>${ic('chev', 'chev')}</button>` : ''}
    </div>`,
  }));
}

/* --------- lançamento */
export let LF = null;
export function setLF(v) { return (LF = v); }
// sobre: por cima da janela aberta, e o Voltar volta para ela
export function openEntry(id, preset, about) {
  const l = id ? findEntry(id) : null;
  if (id && !l) { toast('Esse lançamento não existe mais.'); return; }
  startQuantities();
  if (l) {
    LF = { id: l.id, virtual: !!l.virtual, recorrencia: l.recorrencia || null, competencia: l.competencia || null, grupo: l.grupo || null,
      parcela: l.parcela || null, ajuste: !!l.ajuste, tipo: l.tipo, valor: +l.valor || 0, descricao: l.descricao || '', categoria: l.categoria || '',
      data: l.data, pago: !!l.pago, pagoMexido: true, conta: l.conta || '', cartao: !!l.cartao, obs: l.obs || '', obsAberta: !!l.obs, codigo: l.codigo || '', compra: l.compra || '',
      repete: 'nao', vezes: 12, cada: '3', cadaUn: 'meses', erros: {}, catsNovas: [],
      partes: clone(l.partes || []), descontos: clone(l.descontos || []), descAberto: String(id).startsWith('d:'), recibo: null, lendoRecibo: false,
      vinculo: l.vinculo || '', ligadosNovos: [], aporte: isContribution(l), pagoOrig: !!l.pago, valorOrig: +l.valor || 0,
      faturaPaga: l.pago && l.fatura ? [paidKey(l), l.fatura] : null,
      investimento: l.investimento || (l.recorrencia && recById().get(l.recorrencia)?.investimento) || '',
      fds: (l.recorrencia && recById().get(l.recorrencia)?.fds) || '' };
    const rb = refundOf(l);
    if (rb) Object.assign(LF, refundInForm(rb));
    const goTo = irOf(l);
    const rx = splitOf(l);
    if (rx) Object.assign(LF, { rxOn: true, rxCom: rx.com || '', rxQuanto: rx.quanto || 'metade', rxValor: +rx.valor || 0, rxPagou: rx.pagou || '', rxOk: rx.ok || '' });
    const teste = l.recorrencia && recById().get(l.recorrencia)?.gratis;
    if (teste) Object.assign(LF, { gratisOn: true, gratisLink: teste.link || '' });
    if (goTo) Object.assign(LF, { irOn: true, irQuem: goTo.quem || '', irDoc: writtenDoc(goTo.doc || ''), irVolta: +goTo.volta || 0 });
    if (lockedElectricity(LF) && LF.virtual && (LF.competencia || '') > ymToday()) { const m = monthElectricity(LF.recorrencia); if (m) LF.valor = LF.valorOrig = +m.valor || 0; }
  } else {
    const kind = preset?.tipo || 'despesa';
    LF = Object.assign({ id: null, tipo: kind, valor: 0, descricao: '', categoria: '', data: iso(today()), pago: true, pagoMexido: false,
      obs: '', obsAberta: false, repete: 'nao', vezes: 10, cada: '3', cadaUn: 'meses', erros: {}, catsNovas: [],
      partes: [], descontos: [], descAberto: false, recibo: null, lendoRecibo: false, vinculo: '', ligadosNovos: [], pagoOrig: false, investimento: '', fds: '' }, lastAccount(kind), preset || {});
  }
  openSheet(buildEntryForm, null, !!PF || !!about);  // a compra vista ao pagar a fatura: por cima, e o Voltar volta para ela
}

/* a conta do aporte é uma só, aqui e no shared_data.py (o aplicado e o somar_aporte). O lançamento guarda em qual investimento entrou
   (investimento) e quanto somou (aplicado): pagar de novo não soma outra vez, e voltar para a aplicar tira só isso. O que a tela pagou
   antes não tem o aplicado: vale o valor dele */
export const appliedOf = l => (l.aplicado != null ? Math.max(0, +l.aplicado || 0) : l.pago && l.investimento ? +l.valor || 0 : 0);
// x: o lançamento, já como ficou; tinha: o que ele já tinha somado (o appliedOf de antes de mudar); inv: em qual investimento
// qty: a quantidade que a pessoa pôs na janela, num papel da bolsa ou num fundo com cota (aplicado_qtd: quanto dela é deste aporte)
export function addContribution(d, x, had, inv, qty) {
  const howMuch = x.pago ? +x.valor || 0 : 0, diff = round2(howMuch - had);
  if (diff && inv) {
    setValue(inv, Math.max(0, round2(todayValue(inv, today(), d) + diff)), iso(today()));
    const moved = moveQuantity(inv, diff, x.pago ? qty : quantityBack(inv, x)), units = (+x.aplicado_qtd || 0) + moved;
    if (x.pago && units) x.aplicado_qtd = units;
  }
  if (x.pago) Object.assign(x, { investimento: inv.id, aplicado: howMuch }); else { delete x.aplicado; delete x.aplicado_qtd; }
  const r = x.pago && x.recorrencia && d.recorrencias.find(y => y.id === x.recorrencia);
  if (r) r.investimento = inv.id;
}
/** Onde o aporte já somou: { inv, valor }, ou null quando ele não está em nenhum investimento daqui. */
const appliedIn = l => { const valor = l ? appliedOf(l) : 0, inv = valor && S.d.investimentos.find(i => i.id === l.investimento); return inv ? { inv, valor } : null; };
/** Depois de salvar: o aporte aplicado mudou de valor (antes: o valor que ele tinha), e a pessoa diz se o investimento muda junto. */
export function askAdjustInvestment(id, before) {
  const l = S.d.lancamentos.find(x => x.id === id), at = l && l.pago ? appliedIn(l) : null, diff = at ? round2((+l.valor || 0) - at.valor) : 0;
  if (!diff || (+l.valor || 0) === before) return;
  confirm({
    titulo: 'Ajustar o investimento?', botao: `${diff > 0 ? 'Somar' : 'Tirar'} ${brl(Math.abs(diff))}`,
    texto: html`O aporte foi salvo com ${brl(l.valor)}, mas somou ${brl(at.valor)} em <b>${at.inv.nome}</b>.`,
    acao: () => persist(d => {
      const x = d.lancamentos.find(y => y.id === id), inv = d.investimentos.find(i => i.id === at.inv.id);
      if (!x || !inv) refuse(INV_GONE);
      addContribution(d, x, appliedOf(x), inv);
    }, `${at.inv.nome} ajustado`, true),
  });
}
/** Apagar um aporte que já somou num investimento: a pessoa diz se o valor sai de lá também. apagar(tirar): grava, com o tirar(d) junto. */
export function askTakeFromInvestment(ls, remove) {
  const from = new Map(), applied = ls.filter(appliedIn);
  for (const l of applied) { const at = appliedIn(l); from.set(at.inv, round2((from.get(at.inv) || 0) + at.valor)); }
  if (!from.size) return false;
  choose({
    titulo: 'Tirar do investimento?', texto: html`O que você vai apagar já somou ${asText(joinAnd([...from].map(([inv, v]) => `${brl(v)} em ${inv.nome}`)))}.`,
    opcoes: [
      { rotulo: 'Apagar e tirar do investimento', perigo: true, acao: () => remove(d => {
        for (const [{ id }, v] of from) { const inv = d.investimentos.find(i => i.id === id); if (inv) setValue(inv, Math.max(0, round2(todayValue(inv, today(), d) - v)), iso(today())); }
        for (const l of applied) { const inv = d.investimentos.find(i => i.id === l.investimento); if (inv) moveQuantity(inv, -appliedOf(l), quantityBack(inv, l)); }
      }) },
      { rotulo: 'Apagar só o lançamento', perigo: true, acao: () => remove(() => {}) },
    ],
  });
  return true;
}
// no formulário, o aplicado que volta para a aplicar: quanto sai do investimento
export function helpUndoContribution(f) {
  const x = f.aporte && f.pagoOrig && !f.pago ? S.d.lancamentos.find(l => l.id === f.id) : null, v = x ? appliedOf(x) : 0;
  const inv = v ? S.d.investimentos.find(i => i.id === x.investimento) : null;
  return inv ? html`<div class="help-text">${inv.nome}: ${brl(todayValue(inv))} → ${brl(Math.max(0, todayValue(inv) - v))}.</div>` : '';
}
// Aporte aplicado: para onde foi o dinheiro. No cadastro do compromisso (a aplicar) não precisa;
// para dar como aplicado, sim (se houver investimentos), e o valor soma a ele.
export function contributionInvs() { return byScope('meu'); }
// quanto entra no investimento agora: de uma compra em parcelas, a primeira
export const entersNow = o => o.repete === 'parcelado' && !o.id && +o.vezes > 1 ? installmentOf(o.valor, +o.vezes) : round2(o.valor);
export function contributionInvestField(o, key = 'lf-inv') {
  const itemList = contributionInvs();
  if (!itemList.length) return html`<div class="form-field"><div class="lbl">Em qual investimento</div><p class="help-text" style="margin:0">Cadastre o investimento em Invest primeiro.</p></div>`;
  if (!o.investimento && itemList.length === 1) o.investimento = itemList[0].id;
  const sel = itemList.find(i => i.id === o.investimento);
  return html`<div class="form-field"><div class="lbl">Em qual investimento</div><div class="chips" style="margin:0">
    ${itemList.map(i => html`<button class="chip${o.investimento === i.id ? ' on' : ''}" data-a="${key}" data-v="${i.id}" style="--c:${colorOk(bankOf(i.banco)?.cor) || 'var(--c0)'}"><span class="boleto"></span>${i.nome}</button>`)}</div>
    ${o.erroInv ? html`<div class="msg-error">${o.erroInv}</div>` : ''}
    ${sel ? html`<div class="help-text">${sel.nome}: ${brl(todayValue(sel))} → ${brl(todayValue(sel) + (+o.valor || 0))}.</div>` : ''}</div>${quantityField(sel, entersNow(o))}`;
}

// Adicionar › Nova despesa e Novo investimento: trazer de mensagem, arquivo ou fala, em quadrinhos tracejados logo depois do nome, como no ResolvIA
// e no CronologIA (Ler com IA mora aqui, não no cabeçalho). Também no Novo benefício (modo ben), nas milhas (milhas) e na Nova oportunidade (metas),
// sempre no mesmo lugar; a leitura dos benefícios (openReadBenefits) abre por cima da janela
export const BENEFIT_MODES = ['ben', 'milhas', 'metas'];
export function tilesAI(mode) {
  // O extrato por arquivo não usa a IA: aparece também com ela desligada
  const ext = mode === 'caixa' ? html`<button type="button" class="link imp-balances" data-a="extrato" data-sobre="1">${ic('sheet', 'ic-s')}Trazer o extrato</button>` : '';
  if (!iaOn()) return ext && html`<div class="form-field imp-field no-ai">${ext}</div>`;
  const ben = BENEFIT_MODES.includes(mode), pdf = mode === 'caixa' || ben, speechVoice = !ben && readyVoice();
  const t = (start, iconName, txt, note) => html`<button type="button" class="imp-tile" data-a="ia-de" data-v="${mode}" data-ini="${start}">${ic(iconName)}<span>${txt}${note ? html`<small>${note}</small>` : ''}</span></button>`;
  return html`<div class="form-field imp-field" data-modo="${mode}"><div class="lbl">Trazer de mensagem ou imagem</div>
    <div class="imp-tiles${speechVoice ? ' four-cols' : ''}">${t('texto', 'clipboard-paste', 'Colar mensagem')}${t('arquivo', mode === 'caixa' ? 'receipt' : 'image', pdf ? 'Escolher fotos ou PDF' : 'Escolher fotos')}${t('camera', 'scan', 'Digitalizar com\u00a0IA', camOk() ? '' : 'Precisa de endereço seguro')}${speechVoice ? t('voz', 'mic', 'Falar') : ''}</div>
    ${mode === 'invest' && S.d.investimentos.length && !(F && F.id) ? html`<button type="button" class="link imp-balances" data-a="ia-saldos" data-sobre="1" data-v="${F && F.titular === 'terceiros' ? F.terceiro || '' : ''}">${ic('ia', 'ic-s')}Atualizar vários investimentos</button>` : ''}${ext}</div>`;
}

// Com a Conta de luz ligada, o valor deste mês do fixo dela vem do consumo e muda sozinho até ser pago (atualizar_energia): todo mês ainda não pago
// do fixo, também os próximos (o toque no Fixos abre o mês que vem)
export function lockedElectricity(f) {
  return !!S.luzFixo && !!f.id && f.tipo !== 'receita' && f.recorrencia === S.luzFixo && !f.pago;
}
// o lançamento deste mês do fixo da luz, com a projeção que o atualizar_energia escreve
export const monthElectricity = rid => S.d.lancamentos.find(l => l.recorrencia === rid && l.competencia === ymToday() && !l.pulado && /(?:^| · )Energia: /.test(l.obs || ''));
// O Repetir da janela: o que se repete, de quantos em quantos meses, e os nomes de cada caso no pé e nos avisos
export const repeatsRecurring = f => ['mensal', 'anual', 'meses'].includes(f.repete);
export const formMonths = f => f.repete === 'anual' ? 12 : f.repete === 'meses' && eachForm(f) || 1;
export const recurringNames = n => n === 1 ? ['deste mês', 'Salvar só este mês', 'Salvar todos os meses', 'este mês'] : n === 12 ? ['deste ano', 'Salvar só este ano', 'Salvar todos os anos', 'este ano']
  : ['desta vez', 'Salvar só esta vez', 'Salvar todas as vezes', 'esta vez'];
// O Outro, com o lápis, no fim das opções; marcado, o número e, quando há mais de uma, a unidade em botões, logo abaixo. O data-diz é o escolhido em
// palavras: o título fechado nunca diz só «Outro»
export const btOther = (on, attributes, says) => html`<button type="button" class="${on ? 'on' : ''}" data-diz=${on && says != null ? says || 'Nenhum' : nothing} ${attrs(attributes)}>${ic('edit', 'ic-s')}Outro</button>`;
export function otherNum(value, attributes, { antes: before = 'A cada', depois: after = '', unidades: units = '', erro: error = '', ajuda: help = '' } = {}) {
  const field = html`<div class="prefix" ${classes({ error: error })}>${before ? html`<span>${before}</span>` : ''}<input inputmode="numeric" maxlength="4" autocomplete="off" .value=${valorVivo(String(value || ''))} ${attrs(attributes)}>${after ? html`<span>${after}</span>` : ''}</div>`;
  return html`<div class="other-n">${units ? html`<div class="duo">${field}<div><div class="seg mini" role="radiogroup" aria-label="Unidade">${units}</div></div></div>` : field}${error ? html`<div class="msg-error">${error}</div>` : ''}${help ? html`<div class="help-text">${help}</div>` : ''}</div>`;
}
// numa janela: f.cada é o que foi digitado e f.cadaUn a unidade (form: o data- do campo; acao: a dos botões). eachForm dá o
// número como fica guardado (em minutos, dias ou meses; 0: fora da faixa) e inUnit faz o caminho de volta (24 meses: 2 anos)
const UNIT_VALID = { horas: 60, anos: 12 };
export const eachForm = f => otherNumber(/^\d+$/.test(f.cada) ? +f.cada : 0, f.cadaUn) * (UNIT_VALID[f.cadaUn] || 1);
export const otherRange = unit => `De 1 a ${OTHER_UNTIL[unit]} ${unit}.`;
export function inUnit(n, ones) {
  const [unit, larger] = ones;
  return UNIT_VALID[larger] && n % UNIT_VALID[larger] === 0 ? { cada: String(n / UNIT_VALID[larger]), cadaUn: larger } : { cada: String(n), cadaUn: unit };
}
export function otherForm(f, form, action, ones, { antes: before = 'A cada', erro: error = false, ajuda: help = '' } = {}) {
  const unit = u => html`<button type="button" class="${f.cadaUn === u ? 'on' : ''}" role="radio" aria-checked="${f.cadaUn === u}" data-a="${action}" data-k="cadaUn" data-v="${u}">${ic(ones[0] === 'minutos' ? 'clock' : 'calendar', 'ic-s')}${capitalize(u)}</button>`;
  return otherNum(f.cada, { id: `${form}-every`, [`data-${form}`]: 'cada', 'aria-label': `${before ? 'A cada quantos' : f.cadaUn === 'horas' ? 'Quantas' : 'Quantos'} ${f.cadaUn}` },
    { antes: before, unidades: chunks(ones.map(unit)), erro: error ? otherRange(f.cadaUn) : '', ajuda: help });
}
export const typeEach = (f, el) => { f.cada = el.value = el.value.replace(/\D/g, '').slice(0, 4); renderSheetLater(); };
// nas Configurações, que gravam na hora: tocar no Outro começa em 10 dias, e o número grava ao sair dele (data-outro-dias)
export function daysChoice(k, action, ready, isValid, label, before = '', cls = '', end = '') {
  const other = !ready.some(([v]) => v === isValid);
  return html`<div class="seg mini${cls}" data-choice-grid role="radiogroup" aria-label="${label}">${ready.map(([v, t, iconName]) =>
    html`<button class="${v === isValid ? 'on' : ''}" role="radio" aria-checked="${v === isValid}" data-a="${action}" data-v="${v}">${ic(iconName || (v ? 'calendar' : 'x'), 'ic-s')}${t}</button>`)}${
    btOther(other, { role: 'radio', 'aria-checked': other, 'data-a': action, 'data-v': other ? isValid : 10 })}</div>${
    other ? otherNum(isValid, { 'data-outro-dias': k, 'aria-label': end ? `Quantos dias${end}` : 'A cada quantos dias' }, { antes: before, depois: (isValid === 1 ? 'dia' : 'dias') + end }) : ''}`;
}
// Se cair no fim de semana, no fixo novo (Todo mês, Todo ano, Outro) e no que já existe (vale no Salvar todos os meses). O exemplo é a próxima vez
// que o dia cai num sábado, domingo ou feriado, a partir do mês da data.
export function weekendField(f, r) {
  const v = FDS.includes(f.fds) ? f.fds : '', step = r ? recurringMonths(r) : formMonths(f);
  const day = r ? +r.dia || 1 : +String(f.data).slice(8, 10) || 1, ym0 = ymFrom(f.data);
  const b = (k, iconName, txt) => html`<button class="${v === k ? 'on' : ''}" data-a="lf-set" data-k="fds" data-v="${k}">${ic(iconName, 'ic-s')}${txt}</button>`;
  let ex = '';
  for (let k = 0; v && !ex && k < (step > 1 ? 8 : 12); k++) {
    const ym = addYm(ym0, k * step), d0 = dateInMonth(ym, day), w = pData(d0).getDay(), hol = holiday(d0);
    if (businessDay(d0)) continue;
    const d1 = adjustWeekend(d0, v), year = ym.slice(0, 4) !== iso(today()).slice(0, 4) ? ` de ${ym.slice(0, 4)}` : '';
    ex = `Em ${LONG_MONTHS[+ym.slice(5) - 1]}${year}, o dia ${+d0.slice(8)} ${hol && w !== 0 && w !== 6 ? `é feriado (${hol})` : `cai num ${LONG_DAYS[w]}`}: fica para ${LONG_DAYS[pData(d1).getDay()]}, ${+d1.slice(8)}${d1.slice(0, 7) !== d0.slice(0, 7) ? ` de ${LONG_MONTHS[+d1.slice(5, 7) - 1]}` : ''}.`;
  }
  const changed = r && v !== (FDS.includes(r.fds) ? r.fds : '');
  return html`<div class="form-field lf-fds"><div class="lbl">Se cair no fim de semana ou feriado</div><div class="seg mini" style="margin:0">
    ${b('', 'calendar', 'No mesmo dia')}${b('seg', 'chev', 'No dia útil seguinte')}${b('sex', 'back', 'No dia útil anterior')}</div>
    ${ex || changed ? html`<div class="help-text">${ex}${ex && changed ? ' ' : ''}${changed ? `Vale no ${recurringNames(step)[2]}.` : ''}</div>` : ''}</div>`;
}
/* O Abate no imposto, na despesa de Saúde ou de Educação. O lançamento (ou o fixo, para todos os meses dele) guarda ir {quem, doc: o CPF ou CNPJ de
   quem recebeu, volta: o que o plano devolveu}; num mês do fixo, ir null é não abater. As mesmas contas do income_tax.py, que faz o cartão do
   Relatório. O número nunca vai para a IA */
export function kindIR(category, newList = []) {
  const c = catOf(category) || newList.find(x => x.id === category);
  if (!c || c.tipo === 'receita') return '';
  if (c.id === 'c-saude' || c.id === 'c-educacao') return c.id.slice(2);
  const n = noAccent(c.nome);
  return /saude|\bmedic[oa]s?\b|dentista|psicolog|hospital/.test(n) ? 'saude' : /educa|escola|colegio|faculdade|creche/.test(n) ? 'educacao' : '';
}
export const irOf = l => ('ir' in l ? l.ir : (l.recorrencia && recById().get(l.recorrencia)?.ir)) || null;
export function readDoc(text) {
  const s = String(text || '').toUpperCase().replace(/[^0-9A-Z]/g, '');
  const dv = (t, weights) => { const r = [...t].reduce((a, c, i) => a + (c.charCodeAt(0) - 48) * weights[i], 0) % 11; return String(r < 2 ? 0 : 11 - r); };
  if (new Set(s).size < 2) return '';
  if (/^\d{11}$/.test(s)) { const p = [11, 10, 9, 8, 7, 6, 5, 4, 3, 2], a = dv(s.slice(0, 9), p.slice(1)); return s.slice(9) === a + dv(s.slice(0, 9) + a, p) ? s : ''; }
  if (/^[0-9A-Z]{12}\d{2}$/.test(s)) { const p = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], a = dv(s.slice(0, 12), p.slice(1)); return s.slice(12) === a + dv(s.slice(0, 12) + a, p) ? s : ''; }
  return '';
}
export const writtenDoc = s => s.length === 11 ? s.replace(/^(.{3})(.{3})(.{3})(..)$/, '$1.$2.$3-$4') : s.length === 14 ? s.replace(/^(..)(.{3})(.{3})(.{4})(..)$/, '$1.$2.$3/$4-$5') : s;
const peopleIR = () => [...new Map([...accountPeople(), ...[...S.d.lancamentos, ...S.d.recorrencias].map(x => x.ir && x.ir.quem)].filter(Boolean).map(p => [noAccent(p), p])).values()];
// ao ligar: de quem é e o CPF ou CNPJ do último gasto com o mesmo nome
export function enableIncomeTax(f) {
  f.irOn = !f.irOn;
  if (!f.irOn || f.irQuem || f.irDoc) return;
  const k = descriptionKey(f.descricao), u = k && [...S.d.lancamentos, ...S.d.recorrencias].filter(x => x.tipo !== 'receita' && descriptionKey(x.descricao) === k && irOf(x)).pop();
  if (u) { const i = irOf(u); f.irQuem = i.quem || ''; f.irDoc = writtenDoc(i.doc || ''); }
}
// as chaves da despesa, no campo Opções: o Dividir este gasto e o Abate no imposto. O Teste grátis na despesa nova (vira fixo) e no fixo
// que ainda não cobrou
export const canBeFree = f => f.tipo === 'despesa' && !f.aporte && !f.ajuste && !f.vinculo && (f.id ? !!f.recorrencia && (f.gratisOn || freeEnds(recById().get(f.recorrencia) || { inicio: '2000-01', dia: 1 }) >= iso(today())) : !f.duplicando);
function freeRows(f) {
  if (!canBeFree(f)) return '';
  const h = keyRow('lf-gratis', !!f.gratisOn, 'Teste grátis', `${S.d.ajustes.conta_aviso ? 'O Agora e o celular avisam' : 'O Agora avisa'} ${plural(numberValue('teste_dias'), 'dia', 'dias')} antes de a cobrança começar.`, 'lf-gratis');
  if (!f.gratisOn) return h;
  return html`${h}<div class="form-field go-l">${fieldLabel('external-link', 'Página para cancelar', 'lf-free-link')}<input id="lf-free-link" class="inp" ${classes({ error: f.erros.gratisLink })} data-lf="gratisLink" type="url" inputmode="url" .value=${valorVivo(f.gratisLink || '')} placeholder="https://…" maxlength="400" autocomplete="off" autocapitalize="off" spellcheck="false">${f.erros.gratisLink ? html`<div class="msg-error">${f.erros.gratisLink}</div>` : ''}</div>`;
}
export const freeLink = v => { const s = String(v || '').trim(), u = !s.includes('://') && s.split('/')[0].includes('.') ? 'https://' + s : s; return OFFERS_URL.test(u) && u.length <= 400 ? u : ''; };
export const entryOptions = f => { const h = chunks([freeRows(f), splitRows(f), refundRows(f), incomeTaxRows(f)]); return h ? optionsField(h) : ''; };
// uma pessoa: os nomes que a casa já usa e o Outra pessoa, que abre o campo. sem: quem não entra (não se divide consigo)
function personChoice(f, title, k, otherK, action, ps, current, error) {
  const another = !ps.length || f[otherK] || !!current && !ps.some(p => noAccent(p) === noAccent(current)), field = action;
  const bt = chunks(ps.map(p => { const on = !another && noAccent(p) === noAccent(current); return html`<button type="button" class="${on ? 'on' : ''}" data-a="${action}" data-v="${p}" aria-pressed="${on}">${ic('user', 'ic-s')}${p}</button>`; }));
  return html`<div class="form-field go-l">${fieldLabel('user', title, ps.length ? '' : field)}${ps.length ? html`<div class="seg mini">${bt}<button type="button" class="${another ? 'on' : ''}" data-a="${action}" data-v="" aria-pressed="${another}">${ic('edit', 'ic-s')}Outra pessoa</button></div>` : ''}
    ${another ? html`<input id="${field}" class="inp" ${classes({ error: error })} data-lf="${k}" .value=${valorVivo(current || '')} placeholder="Nome" aria-label="${title}" autocomplete="off">` : ''}${error ? html`<div class="msg-error">${error}</div>` : ''}</div>`;
}
export const peopleSplitting = () => [...new Map([...accountPeople(), ...[...S.d.lancamentos, ...S.d.recorrencias].flatMap(x => x.racha ? [x.racha.pagou, x.racha.com] : [])].filter(Boolean).map(p => [noAccent(p), p])).values()];
const canSplit = f => splitOnMark() && f.tipo !== 'receita' && !f.aporte && !f.ajuste && !f.vinculo;
const paidForm = f => (f.rxPagouOutra || f.rxPagou ? f.rxPagou : accountOf(f.conta)?.pessoa) || '';
export function enableSplit(f) {
  f.rxOn = !f.rxOn;
  if (!f.rxOn || f.rxCom) return;
  f.rxQuanto = f.rxQuanto || 'metade';
  const didPay = noAccent(paidForm(f)), otherItems = didPay ? peopleSplitting().filter(p => noAccent(p) !== didPay) : [];
  if (otherItems.length === 1) f.rxCom = otherItems[0];  // numa casa de duas pessoas, é sempre a outra
}
function splitRows(f) {
  if (!canSplit(f)) return '';
  let h = doMerge(keyRow('lf-racha', !!f.rxOn, 'Dividir este gasto', 'O Acerto, no Caixa, diz quem deve a quem.', 'lf-racha'));
  if (!f.rxOn) return h;
  if (f.rxOk) return doMerge(h, html`<div class="help-text">Dividido com ${f.rxCom}. Acertado em ${fData(pData(f.rxOk))}.</div><div class="form-field go-l"><button type="button" class="btn out is-wide" data-a="lf-racha-volta">${ic('rotate-ccw')}Voltar para o Acerto</button></div>`);
  const ps = peopleSplitting(), didPay = paidForm(f), otherItems = ps.filter(p => noAccent(p) !== noAccent(didPay)), with_ = f.rxCom || '';
  const part = f.valor > 0 && f.rxQuanto !== 'valor' ? brl(splitShare(f.valor, { quanto: f.rxQuanto })) : '';
  h = doMerge(h, personChoice(f, 'Quem pagou', 'rxPagou', 'rxPagouOutra', 'lf-racha-pagou', ps, didPay, f.erros.rxPagou),
    personChoice(f, 'Dividir com', 'rxCom', 'rxComOutra', 'lf-racha-com', otherItems, with_, f.erros.rxCom),
    html`<div class="form-field go-l">${fieldLabel('wallet', with_ ? 'Quanto é de ' + asText(with_) : 'Quanto é da outra pessoa')}<div class="seg mini">${[['metade', 'Metade', 'percent'], ['tudo', 'Tudo', 'wallet'], ['valor', 'Outro valor', 'edit']].map(([k, n, i]) =>
      html`<button type="button" class="${f.rxQuanto === k ? 'on' : ''}" data-a="lf-racha-quanto" data-v="${k}" aria-pressed="${f.rxQuanto === k}">${ic(i, 'ic-s')}${n}</button>`)}</div>
      ${f.rxQuanto === 'valor' ? html`<div class="prefix" ${classes({ error: f.erros.rxValor })}><span>R$</span><input id="lf-split-value" data-lf="rxValor" inputmode="numeric" .value=${valorVivo(f.rxValor ? NF2.format(f.rxValor) : '')} placeholder="0,00" aria-label="Quanto é da outra pessoa"></div>${f.erros.rxValor ? html`<div class="msg-error">${f.erros.rxValor}</div>` : ''}` : part ? html`<div class="help-text">${part}</div>` : ''}</div>`);
  return doMerge(h, f.recorrencia || repeatsRecurring(f) ? html`<div class="help-text">Num fixo, vale deste mês em diante.</div>` : '');
}
export function splitErrors(f) {
  if (!canSplit(f) || !f.rxOn || f.rxOk) return;
  const didPay = noAccent(paidForm(f).trim()), with_ = noAccent((f.rxCom || '').trim());
  if (!didPay) f.erros.rxPagou = 'Diga quem pagou.';
  if (!with_) f.erros.rxCom = 'Diga com quem dividir.'; else if (with_ === didPay) f.erros.rxCom = 'Escolha outra pessoa: essa é quem pagou.';
  if (f.rxQuanto === 'valor' && !(f.rxValor > 0 && f.rxValor <= f.valor)) f.erros.rxValor = f.rxValor > 0 ? 'É mais do que o valor do gasto.' : 'Diga o valor.';
}
export function formSplit(f) {
  if (!canSplit(f) || !f.rxOn) return null;
  const didPay = paidForm(f).trim(), ofAccount = accountOf(f.conta)?.pessoa || '';
  return Object.assign({ com: f.rxCom.trim(), quanto: f.rxQuanto }, f.rxQuanto === 'valor' ? { valor: round2(f.rxValor) } : {},
    noAccent(didPay) !== noAccent(ofAccount) ? { pagou: didPay } : {}, f.rxOk ? { ok: f.rxOk } : {});
}
// depois de salvar, como o storeIR; o que já teve o Acertado nas outras parcelas fica
export function storeExpenseSplit(d, x, rx, r) {
  if (!x) return;
  const isEqual = (a, b) => JSON.stringify(a || null) === JSON.stringify(b || null), ym = x.competencia || ymFrom(x.data);
  if (isEqual(rx, r && r.racha && ym >= (r.racha.desde || '') ? noSince(r.racha) : null)) delete x.racha; else x.racha = rx;
  if (x.grupo) for (const y of d.lancamentos) if (y.grupo === x.grupo && y !== x && !(y.racha && y.racha.ok)) { if (rx) { y.racha = Object.assign({}, rx); delete y.racha.ok; } else delete y.racha; }
}
/* A chave Vou pedir de volta. Num fixo, vale do mês em diante, como o racha; nas parcelas, é da compra inteira */
export const WHO_REFUND = [['plano', 'Plano de saúde', 'stethoscope'], ['empresa', 'Empresa', 'briefcase'], ['pessoa', 'Uma pessoa', 'user'], ['outro', 'Outro', 'edit']];
export const REFUND_NEW = { rbOn: true, rbA: '', rbQuanto: 'tudo', rbPrazo: REFUND_DUE_DATE };
const canRefund = f => refundOn() && f.tipo !== 'receita' && !f.aporte && !f.ajuste && !f.vinculo;
const whoForm = f => f.rbA || (kindIR(f.categoria, f.catsNovas) === 'saude' ? 'plano' : 'empresa');
const dueDateForm = f => f.rbPrazo === 'outro' ? +f.rbPrazoN || 0 : +f.rbPrazo;
const refundInForm = x => ({ rbOn: true, rbA: x.a, rbNome: x.nome || '', rbQuanto: x.espera ? 'valor' : 'tudo', rbEspera: x.espera || 0, rbPrazo: (x.a === 'plano' ? x.prazo == null : [0, 15, 30, 60].includes(refundDueDate(x))) ? x.prazo ?? REFUND_DUE_DATE : 'outro',
  rbPrazoN: String(refundDueDate(x)), rbPedido: x.pedido || '', rbFim: x.desistiu ? { desistiu: x.desistiu } : x.ok ? { entrada: x.entrada, ok: x.ok, voltou: x.voltou } : null });
const refundPeople = () => [...new Map([...accountPeople(), ...[...S.d.lancamentos, ...S.d.recorrencias].map(x => x.reembolso && x.reembolso.a === 'pessoa' && x.reembolso.nome)].filter(Boolean).map(p => [noAccent(p), p])).values()];
const numPrazo = f => otherNum(f.rbPrazoN, { id: 'lf-refund-deadline-n', 'data-lf': 'rbPrazoN', 'aria-label': 'Avisar se demorar mais de quantos dias' }, { antes: '', depois: 'dias', erro: f.erros.rbPrazo });
function refundRows(f) {
  if (!canRefund(f)) return '';
  let h = doMerge(keyRow('lf-reemb', !!f.rbOn, 'Vou pedir de volta', 'Mais › Reembolsos acompanha até o dinheiro cair.', 'lf-reemb'));
  if (!f.rbOn) return h;
  if (f.rbFim) return doMerge(h, html`<div class="help-text">${f.rbFim.desistiu ? `Fechado em ${longDayText(f.rbFim.desistiu)}: não vai voltar.` : `Voltou ${brl(f.rbFim.voltou || S.d.lancamentos.find(l => l.id === f.rbFim.entrada)?.valor)}. Fechado em ${longDayText(f.rbFim.ok)}.`}</div>
    <div class="form-field go-l"><button type="button" class="btn out is-wide" data-a="lf-reemb-abrir">${ic('rotate-ccw')}Reabrir o reembolso</button></div>`);
  const who = whoForm(f), sec = (action, ops, isValid, end = '') => html`<div class="seg mini">${ops.map(([k, n, i]) => html`<button type="button" class="${isValid === k ? 'on' : ''}" data-a="${action}" data-v="${k}" aria-pressed="${isValid === k}">${ic(i, 'ic-s')}${n}</button>`)}${end}</div>`;
  const error = k => f.erros[k] ? html`<div class="msg-error">${f.erros[k]}</div>` : '';
  h = doMerge(h, html`<div class="form-field go-l">${fieldLabel('banknote-down', 'Quem devolve')}${sec('lf-reemb-a', WHO_REFUND, who)}</div>`);
  h = doMerge(h, (who === 'pessoa') ? personChoice(f, 'Nome', 'rbNome', 'rbNomeOutra', 'lf-reemb-nome', refundPeople(), f.rbNome, f.erros.rbNome) : '');
  h = doMerge(h, (who === 'outro') ? html`<div class="form-field go-l">${fieldLabel('user', 'Nome', 'lf-reemb-nome')}<input id="lf-reemb-nome" class="inp" ${classes({ error: f.erros.rbNome })} data-lf="rbNome" .value=${valorVivo(f.rbNome || '')} placeholder="Ex.: Condomínio" maxlength="${NAME}" autocomplete="off">${error('rbNome')}</div>` : '');
  h = doMerge(h, html`<div class="form-field go-l">${fieldLabel('wallet', 'Quanto deve voltar')}${sec('lf-reemb-quanto', [['tudo', 'Tudo', 'wallet'], ['valor', 'Outro valor', 'edit']], f.rbQuanto)}
    ${f.rbQuanto === 'valor' ? html`<div class="prefix" ${classes({ error: f.erros.rbEspera })}><span>R$</span><input id="lf-refund-waiting" data-lf="rbEspera" inputmode="numeric" .value=${valorVivo(f.rbEspera ? NF2.format(f.rbEspera) : '')} placeholder="0,00" aria-label="Quanto deve voltar"></div>${error('rbEspera')}` : ''}</div>`);
  h = doMerge(h, f.rbPedido ? dateField('lf-reemb-pedido', 'Dia do pedido', f.rbPedido, { 'data-lf': 'rbPedido' }, { tipo: 'passado', max: iso(today()), opcional: true }) : '');
  if (who === 'plano') h = doMerge(h, html`<div class="form-field go-l">${fieldLabel('hourglass', 'Avisar se demorar mais de')}${sec('lf-reemb-prazo', [['ans', plural(planRefundDays(), 'dia', 'dias'), 'calendar']], f.rbPrazo === 'outro' ? '' : 'ans',
      btOther(f.rbPrazo === 'outro', { 'data-a': 'lf-reemb-prazo', 'data-v': 'outro', 'aria-pressed': f.rbPrazo === 'outro' }, dueDateForm(f) ? plural(dueDateForm(f), 'dia', 'dias') : ''))}
      ${f.rbPrazo === 'outro' ? numPrazo(f) : ''}
      <div class="help-text">Contados do dia do pedido. O prazo é o da lei dos planos de saúde. Se o seu contrato diz outro, toque em Outro.</div></div>`);
  else h = doMerge(h, html`<div class="form-field go-l">${fieldLabel('hourglass', 'Avisar se demorar mais de')}${sec('lf-reemb-prazo', [[15, '15 dias', 'calendar'], [30, '30 dias', 'calendar'], [60, '60 dias', 'calendar'], [0, 'Não avisar', 'x']], f.rbPrazo,
      btOther(f.rbPrazo === 'outro', { 'data-a': 'lf-reemb-prazo', 'data-v': 'outro', 'aria-pressed': f.rbPrazo === 'outro' }, dueDateForm(f) ? plural(dueDateForm(f), 'dia', 'dias') : ''))}
      ${f.rbPrazo === 'outro' ? numPrazo(f) : ''}
      ${dueDateForm(f) ? html`<div class="help-text">Contados do dia do pedido.</div>` : ''}</div>`);
  return doMerge(h, f.recorrencia || repeatsRecurring(f) ? html`<div class="help-text">Num fixo, vale deste mês em diante.</div>` : f.grupo || f.repete === 'parcelado' ? html`<div class="help-text">Vale para a compra inteira.</div>` : '');
}
export function refundErrors(f) {
  if (!canRefund(f) || !f.rbOn || f.rbFim) return;
  const who = whoForm(f);
  if ((who === 'pessoa' || who === 'outro') && !(f.rbNome || '').trim()) f.erros.rbNome = 'Diga quem devolve.';
  if (f.rbQuanto === 'valor' && !(f.rbEspera > 0)) f.erros.rbEspera = 'Diga o valor.';
  if (f.rbPrazo === 'outro' && !(dueDateForm(f) >= 1 && dueDateForm(f) <= OTHER_UNTIL.dias)) f.erros.rbPrazo = otherRange('dias');
}
export const formRefund = f => !canRefund(f) || !f.rbOn ? null
  : clearRefund(Object.assign({ a: whoForm(f), nome: f.rbNome, espera: f.rbQuanto === 'valor' ? +f.rbEspera : 0, prazo: whoForm(f) === 'plano' && f.rbPrazo !== 'outro' ? null : dueDateForm(f), pedido: f.rbPedido }, f.rbFim));
// depois de salvar, como o storeExpenseSplit; numa compra em parcelas, o mesmo em todas
export function storeRefund(d, x, rb, r) {
  if (!x) return;
  const isEqual = (a, b) => JSON.stringify(a || null) === JSON.stringify(b || null), ym = x.competencia || ymFrom(x.data), ofRecurring = r && r.reembolso && ym >= (r.reembolso.desde || '') ? noSince(r.reembolso) : null;
  for (const y of x.grupo ? d.lancamentos.filter(y => y.grupo === x.grupo) : [x]) if (isEqual(rb, ofRecurring)) delete y.reembolso; else y.reembolso = rb && Object.assign({}, rb);
}
export function refundFormAction(a, v) {
  const f = LF;
  for (const k of ['rbNome', 'rbEspera', 'rbPrazo']) delete f.erros[k];
  if (a === 'lf-reemb') Object.assign(f, f.rbOn ? { rbOn: false } : Object.assign({}, REFUND_NEW, f.rbQuanto ? { rbA: f.rbA, rbQuanto: f.rbQuanto, rbPrazo: f.rbPrazo } : {}));
  else if (a === 'lf-reemb-a') { if (whoForm(f) !== v) Object.assign(f, { rbNome: '', rbNomeOutra: false }); f.rbA = v; }
  else if (a === 'lf-reemb-nome') Object.assign(f, { rbNome: v, rbNomeOutra: !v });
  else if (a === 'lf-reemb-quanto') f.rbQuanto = v;
  else if (a === 'lf-reemb-prazo') { if (v === 'outro') f.rbPrazoN = String((whoForm(f) !== 'plano' && dueDateForm(f)) || refundDueDate({ a: whoForm(f) })); f.rbPrazo = v === 'outro' ? v : v === 'ans' ? REFUND_DUE_DATE : +v; }
  else f.rbFim = null;  // Reabrir o reembolso: vale ao salvar
  renderSheet();
  const focus = a === 'lf-reemb-nome' && !v || a === 'lf-reemb-a' && v === 'outro' ? '#lf-reemb-nome' : a === 'lf-reemb-quanto' && v === 'valor' ? '#lf-refund-waiting' : a === 'lf-reemb-prazo' && v === 'outro' ? '#lf-refund-deadline-n' : '';
  if (focus) $(focus)?.focus();
}
function incomeTaxRows(f) {
  const t = kindIR(f.categoria, f.catsNovas);
  if (!t) return '';
  let h = doMerge(keyRow('lf-ir', !!f.irOn, 'Abate no imposto', 'Entra no Imposto de renda do Relatório.', 'lf-ir'));
  if (f.irOn) {
    h = doMerge(h, personChoice(f, 'De quem é o gasto', 'irQuem', 'irOutra', 'lf-ir-quem', peopleIR(), f.irQuem), html`
      <div class="form-field go-l">${fieldLabel('receipt', 'CPF ou CNPJ de quem recebeu', 'lf-go-doc')}<input id="lf-go-doc" class="inp" ${classes({ error: f.erros.irDoc })} data-lf="irDoc" .value=${valorVivo(f.irDoc || '')} placeholder="O do recibo ou da nota" maxlength="24" autocomplete="off" spellcheck="false">${f.erros.irDoc ? html`<div class="msg-error">${f.erros.irDoc}</div>` : ''}</div>`);
    if (t === 'saude' && f.rbOn && f.rbFim && f.rbFim.ok) h = doMerge(h, html`<div class="help-text">O reembolso que caiu já sai da conta.</div>`);
    else h = doMerge(h, (t === 'saude') ? html`<div class="form-field go-l">${fieldLabel('rotate-ccw', 'O plano devolveu', 'lf-go-back')}<div class="prefix"><span>R$</span><input id="lf-go-back" data-lf="irVolta" inputmode="numeric" .value=${valorVivo(f.irVolta ? NF2.format(f.irVolta) : '')} placeholder="0,00"></div></div>` : '');
    h = doMerge(h, html`<div class="help-text">${t === 'saude' ? 'Remédio e vacina de farmácia não abatem.' : 'Idiomas, material, uniforme e transporte não abatem.'}</div>`);
  }
  return h;
}
// o ir que se guarda; null: não abate
export const formIncomeTax = f => f.tipo !== 'receita' && !f.aporte && !f.ajuste && f.irOn && kindIR(f.categoria, f.catsNovas)
  ? Object.assign({ quem: (f.irQuem || '').trim(), doc: readDoc(f.irDoc) }, f.irVolta > 0 && kindIR(f.categoria, f.catsNovas) === 'saude' ? { volta: round2(f.irVolta) } : {}) : null;
// depois de salvar: x, o lançamento; ir, o do formulário. Num fixo, o que é igual ao dele não se repete no mês. Na compra parcelada,
// vale em todas as parcelas (o que o plano devolveu, só nesta)
export function storeIR(d, x, goTo, r) {
  const without = o => { const { volta: back, ...rest } = o || {}; return o ? rest : null; }, isEqual = (a, b) => JSON.stringify(a || null) === JSON.stringify(b || null);
  if (!x) return;
  if (r ? isEqual(goTo, r.ir) : !goTo) delete x.ir; else x.ir = goTo;
  if (x.grupo) for (const y of d.lancamentos) if (y.grupo === x.grupo && y !== x) { if (goTo) y.ir = Object.assign(without(goTo), y.ir && y.ir.volta ? { volta: y.ir.volta } : {}); else delete y.ir; }
}
