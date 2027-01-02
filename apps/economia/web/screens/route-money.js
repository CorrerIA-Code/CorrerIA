/* O Quanto tenho hoje do Roteiro: primeiro o que acabou ou acaba antes, a embalagem comum no lugar da grande, e o que ainda dura fica para depois, até
   caber. Vale só para a ida de hoje. A mesma conta do app/services/fits_money.py (o tests/test_route_trip.py compara as duas). */
import { bIc } from "../components/title-icons.js";
import { DLG, closeDialog, dialogBody, openDialog } from "../components/window.js";
import { $, brl } from "../core/boot.js";
import { norm } from "../helpers/format.js";
import { daysLeft } from "../helpers/running-out.js";
import { takeOf } from "../helpers/shopping-account.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, draw, html } from "../shared/lit.js";
import { CHECK } from "./list.js";
import { setTrip, trip } from "./route-prep.js";
import { computeRoute, renderItinerary } from "./route.js";

var cents = function(v){ return Math.round(v * 100) / 100; };
// [{k, n, v, d}], o que mais pode esperar primeiro: o que dura mais, depois o que não se sabe (o mais caro antes) e, no fim, o que já acabou
export function canWait(lines){
  var weight = function(x){ return x.d == null ? 1 : x.d > 0 ? 2 : 0; };
  return lines.map(function(z){ return {k:norm(z.x.it.produto), n:z.x.it.produto, v:cents(z.v), d:daysLeft(z.x.it, z.x.r)}; })
    .sort(function(a, b){ return weight(b) - weight(a) || (weight(a) === 2 ? b.d - a.d : 0) || b.v - a.v || (a.k < b.k ? -1 : 1); });
}
function linesOf(pl){ return pl.online.concat.apply(pl.online, pl.ids.map(function(id){ return pl.lojas[id]; })); }
function planNow(out, common){
  setTrip({fora:out, comum:common});
  var c = computeRoute(); return c.rec ? c.rec.pl : null;
}
/* O que fica para depois e o que vai na embalagem comum, guardados na ida de hoje */
export function fitMoney(){
  var has = trip().tenho, pl = planNow([], []), out = [], common = []; if (!has || !pl || pl.total <= has) return;
  linesOf(pl).forEach(function(z){
    var e = z.x.it.escolha; if (!e || e.sim || !(e.q > e.q_base)) return;
    if (takeOf(Object.assign({}, z.x.it, {escolha:undefined})).v < z.v - 0.004) common.push(norm(z.x.it.produto));
  });
  if (common.length) pl = planNow([], common);
  var line = canWait(linesOf(pl));
  while (line.length && pl && pl.total > has){ out.push(line.shift().k); pl = planNow(out.slice(), common); }
  // o que saiu antes e ainda cabe no que sobrou volta
  out.slice().reverse().forEach(function(k){
    var without = out.filter(function(x){ return x !== k; }), p = planNow(without, common);
    if (p && p.total <= has) out = without;
  });
  planNow(out, common);
}
export function moneyHtml(c, pl){
  var t = trip(); if (!t.tenho) return '';
  var later = t.fora.length, over = cents(pl.total - t.tenho), n = c.semPreco.length;
  var said = (over > 0 ? 'Passa ' + brl.format(over) + ' de ' + brl.format(t.tenho) + '.' : 'Cabe em ' + brl.format(t.tenho) + ': sobram ' + brl.format(-over) + '.')
    + (later ? later === 1 ? ' 1 item ficou para depois.' : ' ' + later + ' itens ficaram para depois.' : '')
    + (t.comum.length ? t.comum.length === 1 ? ' 1 vai na embalagem comum.' : ' ' + t.comum.length + ' vão na embalagem comum.' : '')
    + (n ? n === 1 ? ' O item sem preço pode passar da conta.' : ' Os ' + n + ' itens sem preço podem passar da conta.' : '');
  return html`<div class="hint num" id="route-fits"><p>${said}</p><button type="button" class="link" id="route-wait">${bIc('edit')}Mudar o que fica para depois</button></div>`;
}
/* a janela: marcado, fica para depois */
function openWait(){
  var t = trip(), out = t.fora.slice(), whole = planNow([], t.comum); planNow(t.fora, t.comum); if (!whole) return;
  var rows = canWait(linesOf(whole));
  var body = function(){
    var pl = planNow(out.slice(), t.comum), total = pl ? pl.total : 0, over = cents(total - t.tenho);
    return html`<div class="purchase-list to-pick" role="group" aria-label="O que fica para depois">${rows.map(function(x){
      return html`<button type="button" class="purchase-l" role="checkbox" aria-checked="${String(out.indexOf(x.k) >= 0)}" data-wait="${x.k}"><span class="sel-brand" aria-hidden="true">${CHECK}</span><span class="purchase-t"><b>${x.n}</b>${
        x.d == null ? '' : html`<small class="r-tip">${x.d > 0 ? 'Dura mais ' + x.d + (x.d === 1 ? ' dia' : ' dias') : 'Já acabou'}</small>`}</span><span class="purchase-v num">${brl.format(x.v)}</span></button>`; })}</div><div
      class="row-form window-actions purchase-footer"><p class="purchase-tot num" aria-live="polite"><b>${brl.format(total)}</b><span>${over > 0 ? 'passa ' + brl.format(over) : 'cabe em ' + brl.format(t.tenho)}</span></p><button type="button" class="btn" id="wait-end">${bIc('check')}Pronto</button></div>`;
  };
  openDialog('Fica para depois', '', body(), function(e){
    var b = e.target.closest('[data-wait]');
    if (b){ var i = out.indexOf(b.dataset.wait); if (i < 0) out.push(b.dataset.wait); else out.splice(i, 1); dialogBody(body()); return; }
    if (e.target.closest('#wait-end')) closeDialog();
  });
  document.querySelector('#window .window').classList.add('purchase');
  draw(html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CLOCK)}</svg>`, $('window-ic'));
  DLG.aoFechar = function(){ renderItinerary(); };
}
$('route-result').addEventListener('click', function(e){ if (e.target.closest('#route-wait')) openWait(); });
