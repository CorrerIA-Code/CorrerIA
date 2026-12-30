/* O aviso do banco que o GerencIA não entendeu: a linha do Agora, a janela em que a pessoa diz se é compra e o que a casa aprendeu com as respostas. */
import { shortWhen } from "../components/ai-usage.js";
import { ic } from "../components/date-field.js";
import { bankByName } from "../components/photos.js";
import { TOP_SHEET, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { api } from "../core/save.js";
import { S } from "../core/state.js";
import { learnedCategory } from "../helpers/cash-math.js";
import { OC, RS, brl, merge } from "../helpers/format.js";
import { numberText } from "../components/number-choice.js";
import { html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { accountOfBank } from "./ai-reader.js";
import { collapsed } from "./bank-form.js";
import { applyEmails, shoppingOn } from "./bill-emails.js";
import { openEntry } from "./entry-form-parts.js";
import { notice } from "./home.js";

const MONEY = /R\$?S?\s*([\d.]+,\d{2})/gi;
/** O texto de um aviso, sem os valores com o olho fechado. */
export const noticeText = text => text.replace(MONEY, (_, value) => RS + (S.oculto ? OC : value));
const fromServer = key => (shoppingOn() && S.emails && S.emails.compras && S.emails.compras[key]) || [];
const unread = () => fromServer('nao_entendidos');
const bankName = x => x.banco || 'Aviso do celular';

export function bankNoticeAlerts() {
  const n = unread().length;
  return n ? [notice(n, { 'data-a': 'bank-notices' }, 'third', 'smartphone', `${n === 1 ? '1 aviso' : `${n} avisos`} do banco que não entendi`, 'Diga se é compra')] : [];
}

function row(x) {
  const label = `${bankName(x)}, ${brl(x.total)}`, text = noticeText(x.texto);
  return html`<div class="refund"><div class="bank-row"><div class="op-t"><b>${bankName(x)}</b><span>${merge([shortWhen(x.quando), x.pessoa])}</span><span>${text}</span></div><span class="op-n">${brl(x.total)}</span></div>
    <div class="btns-2 refund-btns"><button class="btn out" data-a="bank-notice-no" data-id="${x.id}" aria-label="Não é uma compra: ${label}">${ic('x')}Não é</button><button class="btn out" data-a="bank-notice-yes" data-id="${x.id}" aria-label="É uma compra: ${label}">${ic('card')}É uma compra</button></div></div>`;
}

function buildSheet() {
  const list = unread(), base = { titulo: 'Avisos do banco', icone: 'smartphone' };
  if (!list.length) return { ...base, corpo: html`<p class="hit-says">Nenhum aviso espera a sua resposta.</p>` };
  return { ...base, corpo: html`<p class="hit-says">A sua resposta vale também para os próximos avisos iguais.</p><div class="refund-list">${list.map(row)}</div>
      <p class="note-text">A frase fica só aqui e sai quando você responder, ou em ${numberText('banco_dias')}.</p>`,
    pe: html`<button class="btn" data-a="bank-notices-dismiss">${ic('x')}Dispensar todos</button>` };
}

export function openBankNotices() {
  openSheet(buildSheet);
}

// A janela se redesenha com o que sobrou; sem nenhum, fecha
function send(body, done) {
  return api.bankNotice(body).then(r => {
    applyEmails(r);
    if (done) toast(done);
    if (TOP_SHEET && TOP_SHEET.montar === buildSheet) { if (unread().length) renderSheet(); else closeSheet(); }
  }).catch(e => toast(e.message));
}

// É uma compra: o lançamento abre preenchido, por cima da lista, e só depois de salvo a resposta vai
function openNoticeEntry(id) {
  const x = unread().find(n => n.id === id);
  if (!x) return;
  const bank = bankByName(x.banco), account = bank && accountOfBank(bank, x.cartao, x.pessoa);
  openEntry(null, { tipo: 'despesa', bankNotice: id, valor: x.total, descricao: x.loja, data: x.quando.slice(0, 10), categoria: learnedCategory('despesa', x.loja),
    conta: account ? account.id : '', cartao: !!(x.cartao && account && account.cartao), ...(x.vezes ? { repete: 'parcelado', vezes: x.vezes } : {}) }, true);
}

// O lançamento foi salvo: devolve se ainda há aviso na lista de baixo
export function noticeBecameEntry(id, store, onCard) {
  const others = unread().some(x => x.id !== id);
  send({ id, resposta: 'compra', loja: store, cartao: onCard });
  return others;
}

export function bankNoticeAction(a, id) {
  if (a === 'bank-notices') openBankNotices();
  else if (a === 'bank-notice-yes') openNoticeEntry(id);
  else if (a === 'bank-notice-no') send({ id, resposta: 'nao' }, 'Anotado');
  else if (a === 'bank-notices-dismiss') send({ dispensar: 'todos' }, 'Avisos dispensados');
  else if (a === 'bank-notice-forget') send({ esquecer: id }, 'Esquecido');
}

export function learnedNotices() {
  const list = fromServer('aprendidos');
  return collapsed('compras-aprendidas', 'O que aprendi com os avisos', list.length, () => html`<div class="emails">${list.map(x => html`<div class="email-l"><span><b>${bankName(x)}</b>
      <small>${x.compra ? 'É compra: vai para Conferir lançamentos' : 'Não é compra: não aparece'}</small><small>${x.forma}</small></span>
      <button class="icbtn" data-a="bank-notice-forget" data-id="${x.id}" tabindex="-1" aria-label="Esquecer: ${x.forma}">${ic('trash', 'ic-s')}</button></div>`)}</div>`, 'list-checks');
}
