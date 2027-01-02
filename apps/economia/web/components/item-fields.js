/* O que um item leva além do nome: a quantidade (ou quanto, como «1,5 kg»), o recado, quando entra na lista e a surpresa. No Novo item e nos detalhes de um item da lista. */
import { user } from "../core/state.js";
import { fmtDayISO, todayISO, yearDate } from "../helpers/format.js";
import { readMuch } from "../helpers/how-much.js";
import { everyYear, MONTH_NAMES } from "../helpers/item-wait.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, html, live, nothing } from "../shared/lit.js";

var WHEN = [['', 'Já', icons.ZAP], ['calma', 'Sem pressa', icons.CLOCK], ['dia', 'Num certo dia', icons.CALENDAR], ['ano', 'Todo ano', icons.ROTATE_CW]];
export var fieldIcon = function(k){ return html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(k)}</svg>`; };

// o que os campos mostram: {much, note, when, day, month, secret}, de um item ou em branco
export function fieldsOf(it){
  it = it || {};
  return {much:it.quanto || String(it.qtd > 1 ? it.qtd : 1), note:it.recado || '', when:it.calma ? 'calma' : everyYear(it) ? 'ano' : it.a_partir && it.a_partir > todayISO() ? 'dia' : '',
    day:it.a_partir && !everyYear(it) ? yearDate(it.a_partir) : '', month:everyYear(it) ? it.a_partir : '12', secret:it.surpresa ? yearDate(it.surpresa.ate) : ''};
}
// «2», «1,5 kg»: a quantidade inteira ou o quanto; null sem entender
export function readAmount(t){
  t = String(t || '').trim();
  if (/^\d{1,2}$/.test(t) && Number(t) >= 1) return {qtd:Number(t) > 1 ? Number(t) : undefined, quanto:undefined};
  var m = readMuch(t);
  return m ? {qtd:undefined, quanto:m.txt} : t ? null : {qtd:undefined, quanto:undefined};
}
// uma data daqui para a frente: «25/12», «25/12/2027» → 2027-12-25; '' sem uma
export function readNextDay(t){
  var m = String(t || '').trim().match(/^(\d{1,2})\/(\d{1,2})(?:\/(\d{2}|\d{4}))?$/); if (!m) return '';
  var y = m[3] ? Number(m[3].length === 2 ? '20' + m[3] : m[3]) : new Date().getFullYear(), at = new Date(y, Number(m[2]) - 1, Number(m[1]), 12);
  if (!m[3] && fmtDayISO.format(at) <= todayISO()) at.setFullYear(++y);
  return at.getDate() === Number(m[1]) && at.getMonth() === Number(m[2]) - 1 && fmtDayISO.format(at) > todayISO() ? fmtDayISO.format(at) : '';
}
// põe no item o que está nos campos; devolve o que não deu para entender, ou ''
export function applyFields(it, v){
  var n = readAmount(v.much), day = v.when === 'dia' ? readNextDay(v.day) : '', secret = v.secret ? readNextDay(v.secret) : '';
  if (!n) return 'A quantidade é um número ou uma medida, como 1,5 kg.';
  if (v.when === 'dia' && !day) return 'O dia em que entra na lista é uma data de amanhã em diante, como 25/12.';
  if (v.secret && !secret) return 'A surpresa vai até uma data de amanhã em diante, como 25/12.';
  Object.assign(it, n, {recado:String(v.note || '').trim() || undefined, calma:v.when === 'calma' || undefined, a_partir:day || (v.when === 'ano' ? v.month : undefined),
    surpresa:secret ? Object.assign({}, it.surpresa, {ate:secret}) : undefined});
  return '';
}

export function amountField(v, name){
  var n = /^\d+$/.test(v.much) ? Number(v.much) : 0;
  return html`<span class="quantity amount" role="group" aria-label="Quantidade de ${name || 'item'}"><button type="button" class="ghost quantity-b" data-much="-1" aria-label="Menos" ?disabled=${n === 1}>−</button><input class="num" data-much-in type="text" maxlength="12" autocomplete="off"
    aria-label="Quantidade, ou quanto, como 1,5 kg" title="Um número ou uma medida, como 1,5 kg" .value=${live(v.much)}><button type="button" class="ghost quantity-b" data-much="1" aria-label="Mais">+</button></span>`;
}
function fold(k, icon, title, value, open, inside){
  return html`<div class="window-field foldable${open ? '' : ' is-closed'}" data-item-field="${k}"><div class="window-heading" role="button" tabindex="-1" aria-expanded="${String(open)}" data-item-fold="${k}">${fieldIcon(icon)}${title}<span class="fl-val">${'· ' + value}</span><svg
    class="arrow" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_DOWN)}</svg></div>${inside}</div>`;
}
function dayInput(k, v, label){ return html`<input class="field num" data-item-in="${k}" type="text" inputmode="numeric" maxlength="10" placeholder="dd/mm" autocomplete="off" aria-label="${label}" .value=${live(v)}>`; }
function whenTxt(v){ return v.when === 'dia' ? v.day || 'escolha o dia' : v.when === 'ano' ? 'todo ano em ' + MONTH_NAMES[Number(v.month) - 1] : v.when === 'calma' ? 'Sem pressa' : 'Já'; }
export function moreFields(v, open){
  return html`${fold('note', icons.MESSAGE_SQUARE_TEXT, 'Recado', v.note || 'Nenhum', open.note, html`<input class="field" data-item-in="note" type="text" maxlength="200" autocomplete="off" placeholder="Ex.: o da tampa azul, bem maduro" aria-label="Recado para quem vai comprar" .value=${live(v.note)}>`)}${
    fold('when', icons.CALENDAR, 'Quando comprar', whenTxt(v), open.when, html`<div class="seg choices" role="group" aria-label="Quando comprar">${WHEN.map(function(w){ return html`<button type="button" data-item-when="${w[0]}" aria-pressed="${String(v.when === w[0])}"><svg class="t-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(w[2])}</svg><span>${w[1]}</span></button>`; })}</div>${
      v.when === 'dia' ? dayInput('day', v.day, 'Dia em que entra na lista') : v.when === 'ano' ? html`<select class="field" data-item-in="month" aria-label="Mês">${MONTH_NAMES.map(function(m, k){ var c = String(k + 1).padStart(2, '0'); return html`<option value="${c}" ?selected=${v.month === c}>${m}</option>`; })}</select>` : nothing}`)}${
    user ? fold('secret', icons.GIFT, 'É surpresa até', v.secret || 'Não', open.secret, html`${dayInput('secret', v.secret, 'É surpresa até')}<p class="hint">Até esse dia, os outros veem só «Surpresa de ${user}». Em branco, não é surpresa.</p>`) : nothing}`;
}
/* Liga os campos desenhados em el ao v; redraw desenha de novo */
export function bindFields(el, get, open, redraw){
  el.addEventListener('click', function(e){
    var v = get(), b = e.target.closest('[data-much],[data-item-fold],[data-item-when]'); if (!b || !v) return;
    if (b.dataset.much){ v.much = String(Math.max(1, Math.min(99, (/^\d+$/.test(v.much) ? Number(v.much) : 1) + Number(b.dataset.much)))); }
    else if (b.dataset.itemFold) open[b.dataset.itemFold] = !open[b.dataset.itemFold];
    else v.when = b.dataset.itemWhen;
    redraw();
  });
  el.addEventListener('input', function(e){
    var v = get(), k = e.target.dataset.itemIn || (e.target.hasAttribute('data-much-in') ? 'much' : ''); if (v && k) v[k] = e.target.value;
  });
}
