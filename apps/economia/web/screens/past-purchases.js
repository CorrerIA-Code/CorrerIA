/* As compras já feitas: as de um item (ver, corrigir, apagar) e as de cada dia e loja (pôr tudo na lista de novo). */
import { byBlocked } from "../helpers/lists.js";
import { choicesHtml } from "../components/choices.js";
import { asksOnce, offlineQueue } from "../core/offline-queue.js";
import { errorMsg, toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { changeList } from "../components/selection.js";
import { DLG, afterWindow, closeDialog, dialogBody, openDialog, photoJn } from "../components/window.js";
import { arr, brl, $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { mergeWith } from "../core/save.js";
import { MODE, state } from "../core/state.js";
import { brDate, cuts, norm, todayISO, total, yearDate } from "../helpers/format.js";
import { forNow } from "../helpers/item-wait.js";
import { dayInWords, setLastPaid, lastPaidTxt, noteRenamed } from "../helpers/last-paid.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, draw, html, live, nothing } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { NAME } from "../shared/text-sizes.js";
import { IC_PICK } from "../components/icons.js";
import { goesOnList, joinsList } from "./history.js";
import { CHECK, readBrl, toastDoes } from "./list.js";
import { canPut } from "./lists.js";
import { readDate } from "./restock-form.js";

var pastIcon = function(k, c){ return html`<svg class="${c || ''}" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(k)}</svg>`; };
var MANY = 8;
// o que a janela mostra: o item, a compra aberta e o dia escolhido; ou as compras da casa, quantas aparecem e a aberta, com os itens marcados
var W = null;

// ---------- o dia, na correção e no Foi outro dia
function pastDayField(heading){
  var near = [['hoje', 'Hoje', todayISO()], ['ontem', 'Ontem', total(todayISO(), -1)]].filter(function(d){ return !W.past || d[0] !== 'hoje'; });
  var chosen = W.other ? 'outro' : (near.filter(function(d){ return d[2] === W.day; })[0] || ['outro'])[0];
  return html`<div class="window-field"><div class="window-heading">${pastIcon(icons.CALENDAR)}${heading}</div><div class="seg choices" id="past-day" role="group" aria-label="${heading}" data-sujo="${W.day}">${
    choicesHtml(near.map(function(d){ return [d[0], d[1], IC_PICK.cal]; }).concat([['outro', 'Outra data', IC_PICK.cal]]), chosen)}</div>${chosen === 'outro'
    ? html`<input class="field num" id="past-date" type="text" inputmode="numeric" maxlength="10" placeholder="dd/mm/aaaa" aria-label="Data da compra" autocomplete="off" value="${W.day ? yearDate(W.day) : ''}">` : nothing}</div>`;
}
function picksDay(e, render){
  var b = e.target.closest('#past-day button[data-v]'); if (!b) return false;
  W.other = b.dataset.v === 'outro';
  W.day = b.dataset.v === 'hoje' ? todayISO() : b.dataset.v === 'ontem' ? total(todayISO(), -1) : W.old ? W.old.dia : '';
  render();
  if (W.other) $('past-date').focus({preventScroll:true});
  return true;
}
function dayWritten(){
  var day = $('past-date') ? readDate($('past-date').value) : W.day;
  if (!day || day > todayISO()){ $('past-error').textContent = 'Escreva o dia da compra, até hoje, como ' + yearDate(total(todayISO(), -3)) + '.'; $('past-error').hidden = false; if ($('past-date')) refuse($('past-date')); return ''; }
  return day;
}
var actions = function(erase){ return html`<p class="hint err" id="past-error" role="alert" hidden></p><div class="row-form window-actions">${erase
  ? html`<button type="button" class="ghost big risk only-ic" id="past-delete" aria-label="Apagar" title="Apagar" @click=${erase}>${pastIcon(icons.TRASH)}</button>` : nothing}<button type="submit" class="btn" id="past-save">${bIc('check')}Salvar</button></div>`; };
function opens(title, w, body, click){
  W = w;
  openDialog(title, '', body(), click);
  draw(pastIcon(icons.SHOPPING_BAG_CHECK), $('window-ic'));
  DLG.aoFechar = function(){ if (W === w) W = null; };
}
function pastError(t){ $('past-error').textContent = t; $('past-error').hidden = !t; }

/* O Foi outro dia: o que o Comprei hoje faz, no dia escolhido */
export function openOtherDay(what, does){
  var submit = function(e){ e.preventDefault(); var day = dayWritten(); if (!day) return; closeDialog(); afterWindow(function(){ does(day); }); };
  var body = function(){ return html`<form class="window-form" novalidate @submit=${submit}><p class="hint">${what}</p>${pastDayField('Dia da compra')}${actions()}</form>`; };
  opens('Foi outro dia', {day:total(todayISO(), -1), past:true}, body, function(e){ picksDay(e, function(){ dialogBody(body()); }); });
}

// ---------- as compras de um item
var RENAMES = offlineQueue('ofertas-bairro:nomes-por-mandar', function(){ return 'api/compras'; }, function(){});
// o item mudou de nome: o que se pagou continua com ele
export function paidFollows(stale, name){ if (MODE === 'addon') RENAMES.put({corpo:{produto:stale, novo_nome:name}}); noteRenamed(stale, name); }
export function lastPurchase(it){ return arr(it.compras).toSorted().pop() || ''; }
export function lastPaidRow(x){ var t = lastPaidTxt(x.it.produto); return t ? html`<p class="i-sub num">${t}</p>` : ''; }
export function purchasesRow(x){
  var n = new Set(arr(x.it.compras)).size;
  if (!n) return '';
  return html`<button type="button" class="i-back" data-purchases-of="${x.it.produto}">${pastIcon(icons.SHOPPING_BAG_CHECK, 'detail-ic')}<span>Compras <span class="i-back-val">· ${n === 1 ? '' : n + ', '}a última em ${brDate(lastPurchase(x.it))}</span></span>${pastIcon(icons.CHEVRON_RIGHT, 'i-back-arrow')}</button>`;
}
function takenTxt(r){ return r.quantos > 0 && r.quantos !== 1 ? String(r.quantos).replace('.', ',') + (r.preco ? ' × ' : ' unidades') : ''; }
function onePurchase(r, i){
  return html`<li><button type="button" data-past="${i}"><span class="fuel-p"><b>${dayInWords(r.dia)}</b><span>${r.loja || 'Sem a loja'}</span></span><span class="fuel-v num">${r.preco ? html`${takenTxt(r)}<b>${brl.format(r.preco)}</b>` : takenTxt(r) || 'Sem preço'}</span></button></li>`;
}
function itemBody(){
  if (!W.rows) return html`<p class="hint" role="status">${W.error || 'Lendo as compras…'}</p>`;
  return html`<p class="hint">${W.name}</p>${W.rows.length ? html`<ul class="refuels">${W.rows.map(onePurchase)}</ul>` : html`<p class="hint">Nenhuma compra guardada.</p>`}`;
}
function reads(w, route, body){
  return fetch(route).then(function(r){ if (!r.ok) throw new TypeError('sem o app'); return r.json(); }).then(function(j){ w.rows = arr(j.compras); }, function(e){ w.error = errorMsg(e); })
    .then(function(){ if (W === w) dialogBody(body()); });
}
export function openItemPurchases(name){
  var w = {name:name};
  opens('Compras', w, itemBody, function(e){ var b = e.target.closest('[data-past]'); if (b) openFix(name, w.rows[Number(b.dataset.past)]); });
  if (MODE === 'addon') return reads(w, 'api/compras?produto=' + encodeURIComponent(name), itemBody);
  // no exemplo, sem o servidor: só os dias
  var it = state.lista.concat(state.historico).filter(function(i){ return norm(i.produto) === norm(name); })[0];
  w.rows = arr(it && it.compras).toSorted().reverse().map(function(d){ return {dia:d, quantos:1}; }); dialogBody(itemBody());
}

// ---------- corrigir ou apagar uma
function numTxt(v){ return v ? String(v).replace('.', ',') : ''; }
function openFix(name, old){
  var submit = function(e){ e.preventDefault(); sendFix(name, old); };
  var body = function(){ return html`<form class="window-form" novalidate @submit=${submit}><p class="hint">${name}</p>${pastDayField('Dia')}<div class="refuel-pair"><div class="window-field"><label class="window-heading" for="past-price">${pastIcon(icons.TAG)}Preço de cada um</label><div
    class="brl"><input class="field num" id="past-price" type="text" inputmode="decimal" maxlength="12" autocomplete="off" placeholder="0,00" value="${old.preco ? old.preco.toFixed(2).replace('.', ',') : ''}"></div></div><div class="window-field"><label class="window-heading" for="past-count">${pastIcon(icons.PACKAGE)}Quantos vieram</label><input
    class="field num" id="past-count" type="text" inputmode="decimal" maxlength="7" autocomplete="off" value="${numTxt(old.quantos || 1)}"></div></div><div class="window-field"><label class="window-heading" for="past-store">${pastIcon(icons.STORE)}Loja</label><input
    class="field" id="past-store" data-sug="pagoLojas" maxlength="${NAME}" autocomplete="off" placeholder="Ex.: Mercado Sol" value="${old.loja || ''}"></div>${actions(function(){ sendDelete(name, old); })}</form>`; };
  opens('Corrigir a compra', {old:old, day:old.dia}, body, function(e){ picksDay(e, function(){ dialogBody(body()); }); });
  DLG.foto = photoJn(); DLG.salvar = function(){ $('past-save').click(); };
}
function sendFix(name, old){
  var day = dayWritten(), price = $('past-price').value.trim(), count = Number($('past-count').value.replace(',', '.')), store = cuts($('past-store').value.replace(/\s+/g, ' ').trim(), NAME), to = {};
  if (!day) return;
  if (price && !readBrl(price)){ pastError('Escreva quanto pagou, em reais.'); refuse($('past-price')); return; }
  if (!(count > 0 && count <= 999)){ pastError('Escreva quantos vieram, até 999.'); refuse($('past-count')); return; }
  if (day !== old.dia) to.dia = day;
  if (store !== (old.loja || '')) to.loja = store;
  if (price && readBrl(price) !== old.preco) to.preco = readBrl(price);
  if (count !== (old.quantos || 1)) to.quantos = count;
  if (!Object.keys(to).length){ closeDialog(); return; }
  sendsPurchase(name, {produto:name, dia:old.dia, loja:old.preco ? old.loja || '' : undefined, para:to}, 'Compra corrigida');
}
function sendDelete(name, old){ sendsPurchase(name, {produto:name, dia:old.dia, loja:old.preco ? old.loja || '' : undefined, apagar:true}, 'Compra apagada'); }
function tookHold(j){ mergeWith(j.config); setLastPaid(j.pago_antes); everything(); }
function sendsPurchase(name, body, said){
  var w = W, b = $('past-save'); if (b.disabled) return;
  b.disabled = true;
  asksOnce('api/compras', body).then(function(r){
    if (!r.ok) throw new Error(r.j.erro);
    tookHold(r.j);
    if (W === w){ DLG.foto = null; closeDialog(); }
    toastDoes(said, 'Desfazer', function(){
      asksOnce('api/compras', {desfazer:r.j.id}).then(function(x){ if (!x.ok) throw new Error(x.j.erro); tookHold(x.j); toast('Desfeito'); }).catch(function(e){ toast(errorMsg(e)); });
    });
  }).catch(function(e){ if (W === w){ b.disabled = false; pastError(errorMsg(e)); } else toast(errorMsg(e)); });
}

// ---------- as compras da casa, por dia e loja
function onList(name){ var it = state.lista.filter(function(i){ return norm(i.produto) === norm(name); })[0]; return !!it && forNow(it); }
function tripTxt(t){ return [t.loja, t.itens.length === 1 ? '1 item' : t.itens.length + ' itens', t.total ? brl.format(t.total) : ''].filter(Boolean).join(' · '); }
function oneTrip(t, i){
  return html`<li><button type="button" data-trip="${i}"><span class="fuel-p"><b>${dayInWords(t.dia)}</b><span>${[t.loja, t.itens.length === 1 ? '1 item' : t.itens.length + ' itens'].filter(Boolean).join(' · ')}</span></span>${t.total ? html`<b class="fuel-v num">${brl.format(t.total)}</b>` : nothing}</button></li>`;
}
function tripsBody(){
  if (!W.rows) return html`<p class="hint" role="status">${W.error || 'Lendo as compras…'}</p>`;
  if (!W.rows.length) return html`<p class="hint">Nenhuma compra guardada.</p>`;
  var left = W.rows.length - W.show;
  return html`<ul class="refuels">${W.rows.slice(0, W.show).map(oneTrip)}</ul>${left > 0 ? html`<button type="button" class="ghost big" data-trips-more>${bIc('plus')}Mais ${Math.min(left, MANY)}</button>` : nothing}`;
}
export function openTrips(){
  var w = {show:MANY};
  opens('Compras por dia', w, tripsBody, function(e){
    if (e.target.closest('[data-trips-more]')){ w.show += MANY; dialogBody(tripsBody()); return; }
    var b = e.target.closest('[data-trip]'); if (b) openTrip(w.rows[Number(b.dataset.trip)]);
  });
  reads(w, 'api/compras', function(){ w.rows = w.rows && w.rows.filter(function(t){ return t.itens.length; }); return tripsBody(); });
}
function putBackAgain(n){ if (state.lista.some(function(i){ return norm(i.produto) === norm(n); })) joinsList(n); else goesOnList(n, null, 0, true); }
// a de um dia: o que já está na lista vem desmarcado
export function openTrip(t){
  var w = {picked:{}};
  t.itens.forEach(function(x){ w.picked[x.produto] = !onList(x.produto); });
  var body = function(){
    var n = t.itens.filter(function(x){ return w.picked[x.produto]; }).length;
    return html`<p class="hint num">${tripTxt(t)}</p><div class="purchase-list to-pick" role="group" aria-label="Itens da compra">${t.itens.map(function(x){
      return html`<div class="purchase-line"><button type="button" class="purchase-l" role="checkbox" aria-checked="${live(String(w.picked[x.produto]))}" data-again="${x.produto}"><span class="sel-brand" aria-hidden="true">${CHECK}</span><span
        class="purchase-t"><b>${x.produto}</b>${onList(x.produto) ? html`<small>Já está na lista</small>` : nothing}</span>${x.preco ? html`<span class="purchase-v num">${brl.format(x.preco)}</span>` : nothing}</button></div>`; })}</div><div
      class="row-form window-actions"><button type="button" class="btn" data-again-go ?disabled=${!n}>${bIc('plus')}${n && n === t.itens.length ? 'Pôr tudo na lista' : n ? 'Pôr ' + n + ' na lista' : 'Pôr na lista'}</button></div>`;
  };
  opens('Compra de ' + dayInWords(t.dia), w, body, function(e){
    var b = e.target.closest('[data-again]');
    if (b){ w.picked[b.dataset.again] = !w.picked[b.dataset.again]; dialogBody(body()); return; }
    if (!e.target.closest('[data-again-go]')) return;
    if (!canPut()){ toast(byBlocked()); return; }
    var names = t.itens.map(function(x){ return x.produto; }).filter(function(n){ return w.picked[n]; });
    closeDialog();
    afterWindow(function(){ changeList(function(){ names.forEach(function(n){ if (!onList(n)) putBackAgain(n); }); return names.length === 1 ? '"' + names[0] + '" na lista' : names.length + ' itens na lista'; }); });
  });
}
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('[data-purchases-of]'); if (b) openItemPurchases(b.dataset.purchasesOf);
});
$('trips-btn').addEventListener('click', openTrips);
