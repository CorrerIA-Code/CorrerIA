/* As contas atrasadas: todas, por mais velhas que sejam, até pagar ou apagar. A janela junta as de mesmo nome e resolve várias de uma vez. */
import { ic } from "../components/date-field.js";
import { keyRow, moreLead } from "../components/search.js";
import { closeSheet, confirm, openSheet, renderSheet } from "../components/sheet.js";
import { persist, refuse } from "../core/save.js";
import { accountName, accountOf, addYm, compToday, entriesBetween, firstOpenMonth, isContribution, isInflow, matchPurchase, materialize, memo, outputValue } from "../helpers/cash-math.js";
import { brl, fData, fDataC, iso, merge, pData, plural, today } from "../helpers/format.js";
import { html } from "../shared/lit.js";
import { trashFooter } from "./benefit-form.js";
import { deleteBatch } from "./cash.js";
import { fixBalance } from "./pay.js";

/** O que falta pagar, da conta mais velha até daqui a `ahead` meses do caixa. Sem o que sai junto com um recebimento. */
export const openBills = (ahead = 0) => entriesBetween(firstOpenMonth(), addYm(compToday(), ahead))
  .filter(l => !l.pago && !l.ajuste && !isInflow(l) && !l.vinculo && !l.desconto);
export const billName = l => l.cartao && accountOf(l.conta)?.cartao ? 'Fatura ' + accountName(accountOf(l.conta)) : l.descricao;
/** Por nome: [{name, value, since, times, entries}], a de atraso mais velho primeiro. A fatura só com estorno não é conta a pagar. */
export function billsByName(entries) {
  const groups = new Map();
  for (const l of entries) {
    const name = billName(l), g = groups.get(name) || { name, value: 0, since: l.dc, days: new Set(), entries: [] };
    g.value += outputValue(l);
    g.days.add(l.dc + (l.cartao ? '' : '|' + l.id));
    if (l.dc < g.since) g.since = l.dc;
    g.entries.push(l);
    groups.set(name, g);
  }
  return [...groups.values()].filter(g => g.value > 0.004).map(g => ({ ...g, times: g.days.size })).sort((a, b) => a.since < b.since ? -1 : a.since > b.since ? 1 : 0);
}
export const lateBills = () => memo('lateBills', () => billsByName(openBills().filter(l => l.dc < iso(today()))));

const sinceText = day => day.slice(0, 4) === String(today().getFullYear()) ? fDataC(pData(day)) : fData(pData(day));
let LATE = null;
const billsNamed = names => lateBills().filter(g => names.has(g.name));
export function openLate() {
  LATE = { names: new Set(), keepBalance: false };
  openSheet(() => {
    const all = lateBills(), chosen = billsNamed(LATE.names), sum = chosen.reduce((s, g) => s + g.value, 0);
    return { titulo: 'Contas atrasadas', icone: 'alert',
      corpo: html`${moreLead('Marque as que você já pagou ou as que não existem mais.')}
        <div class="lsum sel"><span class="sel-n">${chosen.length ? plural(chosen.length, 'marcada', 'marcadas') : 'Nenhuma marcada'}</span>${chosen.length ? html`<b>${brl(sum)}</b>` : ''}
          <button class="btn small" data-a="late-all">${ic('list-checks', 'ic-s')}${chosen.length === all.length ? 'Nenhuma' : 'Todas'}</button></div>
        <div class="form-field" role="group" aria-label="Contas atrasadas">${all.map(g => { const on = LATE.names.has(g.name); return html`<button type="button" class="bank-row refund-e" role="checkbox" aria-checked="${on}" data-a="late-mark" data-v="${g.name}"><span class="brand-logo${on ? ' on' : ''}" aria-hidden="true">${ic('check')}</span>
          <div class="op-t"><b>${g.name}</b><span>${merge([g.times > 1 ? `${g.times} vezes` : '', `desde ${sinceText(g.since)}`])}</span></div><span class="op-n">${brl(g.value)}</span></button>`; })}</div>
        ${keyRow('late-keep', LATE.keepBalance, 'Manter o saldo de hoje', 'Para as que você pagou antes de acertar o saldo em caixa.', 'late-keep')}
        ${chosen.some(g => g.entries.some(isContribution)) ? html`<div class="help-text with-ic">${ic('info', 'ic-s')}<span>O valor dos investimentos fica como está.</span></div>` : ''}`,
      pe: html`${chosen.length ? trashFooter('late-delete') : ''}<button class="btn pri" data-a="late-paid" ?disabled=${!chosen.length}>${ic('check')}Já paguei</button>` };
  }, () => { LATE = null; });
}
// Pelo nome, e não pelo que a janela tinha: o mut pode rodar de novo sobre o que outro aparelho gravou (S.d já é o de lá)
function entriesNamed(names) {
  const ls = billsNamed(names).flatMap(g => g.entries);
  if (!ls.length) refuse('Essas contas não estão mais em aberto.', true);
  return ls;
}
function mutPaid(d, names, keepBalance) {
  let sum = 0;
  for (const l of entriesNamed(names)) {
    if (!l.cartao && !(+l.valor > 0)) continue;  // sem valor, nada entra pago com R$ 0,00
    let x;
    if (l.virtual) d.lancamentos.push(x = materialize(l, { pago: true }));
    else { x = d.lancamentos.find(y => y.id === l.id); if (x) x.pago = true; }
    if (!x) continue;
    matchPurchase(d, x);
    sum += outputValue(l);
  }
  if (keepBalance) fixBalance(d, sum);
}
export function lateAction(action, value) {
  if (action === 'late-open') { openLate(); return; }
  if (!LATE) return;
  const { names, keepBalance } = LATE, chosen = billsNamed(names), what = () => plural(chosen.length, 'conta', 'contas');
  switch (action) {
    case 'late-mark': if (names.has(value)) names.delete(value); else names.add(value); renderSheet(); break;
    case 'late-all': { const all = lateBills(); LATE.names = new Set(chosen.length === all.length ? [] : all.map(g => g.name)); renderSheet(); break; }
    case 'late-keep': LATE.keepBalance = !keepBalance; renderSheet(); break;
    case 'late-paid': if (chosen.length) persist(d => mutPaid(d, names, keepBalance), chosen.length === 1 ? 'Conta paga' : `${what()} pagas`, true)
      .then(ok => { if (!ok || !LATE) return; if (lateBills().length) { LATE.names = new Set(); renderSheet(); } else closeSheet(); }); break;
    case 'late-delete': confirm({ titulo: `Apagar ${what()}?`, botao: 'Apagar', perigo: true,
      texto: html`<b>${chosen.map(g => g.name).join(', ')}</b>: ${brl(chosen.reduce((s, g) => s + g.value, 0))}. Os fixos saem só dos meses atrasados. Uma cópia fica em Versões anteriores.`,
      acao: () => persist(d => deleteBatch(d, entriesNamed(names)), chosen.length === 1 ? 'Conta apagada' : `${chosen.length} contas apagadas`, true)
        .then(ok => { if (ok && lateBills().length) openLate(); }) }); break;
  }
}
