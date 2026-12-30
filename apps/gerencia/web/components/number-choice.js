/* Um número das Opções, em botões, com o Outro. Grava na hora em ajustes[key], e 0 é o Sem limite. A faixa é a do number_options.py. */
import { persist } from "../core/save.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { btOther, otherNum } from "../screens/entry-form-parts.js";
import { ic } from "./date-field.js";
import { fieldLabel } from "./search.js";

/** key: {start, ready, low, high, unit: [um, vários], title, icon, unlimited, before, after, hint}. */
export const NUMBERS = {
  email_guardar: { start: 30, ready: [30, 100, 0], low: 5, high: 1000, unit: ['fatura', 'faturas'], title: 'Quantas resolvidas guardar', icon: 'layers', unlimited: 'Sem limite', hint: 'As que esperam você ficam sempre.' },
  banco_dias: { start: 7, ready: [7, 15, 30, 60], low: 1, high: 60, unit: ['dia', 'dias'], title: 'Guardar o aviso sem resposta por', icon: 'calendar' },
};
export const numberValue = key => S.d.ajustes[key] ?? NUMBERS[key].start;
const withUnit = (n, [one, many]) => `${n}${one === '%' ? '' : ' '}${n === 1 ? one : many}`;
export const numberText = (key, n = numberValue(key)) => n === 0 && NUMBERS[key].unlimited ? NUMBERS[key].unlimited : withUnit(n, NUMBERS[key].unit);

export function numberChoice(key) {
  const o = NUMBERS[key], value = numberValue(key), other = S.ui.otherNumber === key || !o.ready.includes(value);
  return html`<div class="form-field number-choice">${fieldLabel(o.icon, o.title)}<div class="seg mini" data-choice-grid role="radiogroup" aria-label="${o.title}">${o.ready.map(n =>
    html`<button type="button" class="${!other && n === value ? 'on' : ''}" role="radio" aria-checked="${!other && n === value}" data-a="number-set" data-k="${key}" data-v="${n}">${ic(o.icon, 'ic-s')}${numberText(key, n)}</button>`)}${
    btOther(other, { role: 'radio', 'aria-checked': other, 'data-a': 'number-other', 'data-k': key })}</div>${
    other ? otherNum(value, { 'data-number': key, maxlength: String(o.high).length, 'aria-label': `${o.title}: outro número` }, { antes: o.before || '', depois: o.after || o.unit[1] }) : ''}${
    o.hint ? html`<div class="help-text">${o.hint}</div>` : ''}</div>`;
}
function saveNumber(key, n) {
  if (n === numberValue(key)) render();
  else persist(d => { d.ajustes[key] = n; }, `${NUMBERS[key].title}: ${numberText(key, n)}`);
}
export function numberAction(action, key, value) {
  S.ui.otherNumber = action === 'number-other' ? key : '';
  if (action === 'number-other') render(); else saveNumber(key, +value);
}
/** O que se escreveu no Outro, ao sair do campo. */
export function numberTyped(el) {
  const key = el.dataset.number, o = NUMBERS[key], n = /^\d+$/.test(el.value.trim()) ? +el.value : -1;
  if (n < o.low || n > o.high) { toast(`Use de ${o.low} a ${withUnit(o.high, o.unit)}.`); el.value = numberValue(key) || ''; return; }
  saveNumber(key, n);
}
