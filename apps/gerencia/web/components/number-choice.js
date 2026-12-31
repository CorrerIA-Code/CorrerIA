/* Um número das Opções, em botões, com o Outro. Grava na hora em ajustes[key], e 0 é o Sem limite. A faixa é a do number_options.py. */
import { persist } from "../core/save.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { outsideBrl } from "../helpers/format.js";
import { html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { btOther, otherNum } from "../screens/entry-form-parts.js";
import { COPY_NUMBERS, moreOptions, PHOTO_NUMBERS, VOICE_NUMBERS } from "../shared/number-field.js";
import { ic } from "./date-field.js";
import { fieldLabel } from "./search.js";

/** key: {start, ready, low, high, unit: [um, vários], title, icon, unlimited, before, after, hint}. */
export const NUMBERS = {
  ...COPY_NUMBERS,
  ...VOICE_NUMBERS,
  ...PHOTO_NUMBERS,
  email_guardar: { start: 30, ready: [30, 100, 0], low: 5, high: 1000, unit: ['fatura', 'faturas'], title: 'Quantas resolvidas guardar', icon: 'layers', unlimited: 'Sem limite', hint: 'As que esperam você ficam sempre.' },
  renda_max: { start: 70, ready: [50, 60, 70, 80], low: 10, high: 100, unit: ['%', '%'], title: 'Renda comprometida acima de', icon: 'percent' },
  cartao_max: { start: 70, ready: [50, 70, 80, 90], low: 10, high: 100, unit: ['%', '%'], title: 'Limite do cartão usado acima de', icon: 'card' },
  subiu_reais: { start: 20, ready: [20, 50, 100, 200], low: 1, high: 100000, unit: ['R$', 'R$'], title: 'Categoria que subiu pelo menos', icon: 'trend' },
  subiu_pct: { start: 10, ready: [5, 10, 20, 30], low: 1, high: 100, unit: ['%', '%'], title: 'E pelo menos', icon: 'trend' },
  sobra_de: { start: 10, ready: [5, 10, 15, 20], low: 1, high: 100, unit: ['%', '%'], title: 'Uma boa sobra começa em', icon: 'wallet' },
  sobra_ate: { start: 20, ready: [15, 20, 30, 50], low: 1, high: 100, unit: ['%', '%'], title: 'E vai até', icon: 'wallet' },
  agora_dias: { start: 5, ready: [3, 5, 7, 15], low: 1, high: 60, unit: ['dia', 'dias'], title: 'A conta que vence, quantos dias antes', icon: 'calendar' },
  teste_dias: { start: 3, ready: [1, 3, 7, 15], low: 1, high: 30, unit: ['dia', 'dias'], title: 'O teste grátis que acaba, quantos dias antes', icon: 'hourglass' },
  reembolso_dias: { start: 7, ready: [3, 7, 15, 30], low: 1, high: 90, unit: ['dia', 'dias'], title: 'O reembolso que você não pediu, depois de', icon: 'banknote-down' },
  inv_aviso_dias: { start: 7, ready: [3, 7, 15, 30], low: 1, high: 90, unit: ['dia', 'dias'], title: 'Quantos dias antes', icon: 'calendar' },
  banco_dias: { start: 7, ready: [7, 15, 30, 60], low: 1, high: 60, unit: ['dia', 'dias'], title: 'Guardar o aviso sem resposta por', icon: 'calendar' },
};
export const numberValue = key => S.d.ajustes[key] ?? NUMBERS[key].start;
const withUnit = (n, [one, many]) => one === 'R$' ? outsideBrl(n, 0) : `${n}${one === '%' ? '' : ' '}${n === 1 ? one : many}`;
export const choiceText = (key, n = numberValue(key)) => n === 0 && NUMBERS[key].unlimited ? NUMBERS[key].unlimited : NUMBERS[key].text ? NUMBERS[key].text(n) : withUnit(n, NUMBERS[key].unit);

export function numberChoice(key) {
  const o = NUMBERS[key], value = numberValue(key), other = S.ui.otherNumber === key || !o.ready.includes(value);
  return html`<div class="form-field number-choice">${fieldLabel(o.icon, o.title)}<div class="seg mini" data-choice-grid role="radiogroup" aria-label="${o.title}">${o.ready.map(n =>
    html`<button type="button" class="${!other && n === value ? 'on' : ''}" role="radio" aria-checked="${!other && n === value}" data-a="number-set" data-k="${key}" data-v="${n}">${ic(o.icon, 'ic-s')}${choiceText(key, n)}</button>`)}${
    btOther(other, { role: 'radio', 'aria-checked': other, 'data-a': 'number-other', 'data-k': key })}</div>${
    other ? otherNum(value, { 'data-number': key, maxlength: String(o.high).length, 'aria-label': `${o.title}: outro número` }, { antes: o.before || (o.unit[0] === 'R$' ? 'R$' : ''), depois: o.after || (o.unit[0] === 'R$' ? '' : o.unit[1]) }) : ''}${
    o.hint ? html`<div class="help-text">${o.hint}</div>` : ''}</div>`;
}
/** O Mais opções de um assunto: more(chave, () => os campos). */
export const more = moreOptions({ html, look: { ic: name => ic(name, 'ic-s'), box: fields => html`<div class="sub-box">${fields}</div>`, redraw: () => render() } });
function saveNumber(key, n) {
  if (n === numberValue(key)) render();
  else persist(d => { d.ajustes[key] = n; }, `${NUMBERS[key].title}: ${choiceText(key, n)}`);
}
export function numberAction(action, key, value) {
  S.ui.otherNumber = action === 'number-other' ? key : '';
  if (action === 'number-other') render(); else saveNumber(key, +value);
}
/** O que se escreveu no Outro, ao sair do campo. */
export function numberTyped(el) {
  const key = el.dataset.number, o = NUMBERS[key], n = /^\d+$/.test(el.value.trim()) ? +el.value : -1;
  if (n < o.low || n > o.high) { toast(`Use de ${o.unit[0] === 'R$' ? 'R$ ' : ''}${o.low} a ${withUnit(o.high, o.unit)}.`); el.value = numberValue(key) || ''; return; }
  saveNumber(key, n);
}
