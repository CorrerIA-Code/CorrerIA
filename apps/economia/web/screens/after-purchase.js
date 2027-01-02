/* O fim da compra: o Também levei (o que não estava na lista) e a compra que ainda espera o Quanto pagou?, no alto do Roteiro. */
import { toast } from "../api/server.js";
import { screenOf, openInApp, IC_AGENDA } from "../components/other-app.js";
import { bIc } from "../components/title-icons.js";
import { $, arr, brl } from "../core/boot.js";
import { G, MODE, STORE, state, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { cuts, norm, todayISO } from "../helpers/format.js";
import { dayInWords } from "../helpers/last-paid.js";
import { noteTaken } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, draw, html, nothing } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { NAME } from "../shared/text-sizes.js";
import { goesToHistory } from "./history.js";
import { joinWithAnd } from "./lists.js";
import { readBrl } from "./list.js";
import { openPaid } from "./paid-price.js";
import { ITINERARY, PURCHASE, ROUTE_LIST, renderItinerary, storePurchase } from "./route.js";
import { renderPurchaseFoot } from "./shopping.js";

var EXTRA_OPEN = false, LOOKING = false;
var times = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg>`;
export function extrasOf(c){ return arr(c && c.extras); }
export function extrasSum(c){ return extrasOf(c).reduce(function(s, x){ return s + x.v; }, 0); }
// no fim da lista da compra, pequeno: o nome ou o código de barras e o preço
export function renderExtras(){
  var el = $('purchase-extra'); if (!el || !PURCHASE) return;
  draw(html`${extrasOf(PURCHASE).length ? html`<p class="purchase-sub">Fora da lista</p>` : nothing}${extrasOf(PURCHASE).map(function(x, i){
    return html`<div class="purchase-line extra-line"><span class="purchase-t"><b>${x.n}</b></span><span class="purchase-v num">${x.v ? brl.format(x.v) : 'sem preço'}</span><button type="button" class="ghost only-ic" data-extra-off="${i}" aria-label="Tirar ${x.n}" title="Tirar">${times}</button></div>`; })}${EXTRA_OPEN
    ? html`<form class="extra-form" id="extra-form" novalidate><div class="refuel-pair"><input class="field" id="extra-name" maxlength="${NAME}" autocomplete="off" placeholder="Nome ou código" aria-label="O que você também levou"><div class="brl"><input
      class="field num" id="extra-price" type="text" inputmode="decimal" maxlength="12" autocomplete="off" placeholder="0,00" aria-label="Preço"></div></div><p class="hint" id="extra-msg" role="status">${LOOKING ? 'Procurando o produto…' : ''}</p><button type="submit" class="ghost big">${bIc('plus')}Pôr na compra</button></form>`
    : html`<button type="button" class="link extra-open" id="extra-open">${bIc('plus')}Também levei outra coisa</button>`}`, el);
}
function keeps(){ storePurchase(PURCHASE); renderExtras(); renderPurchaseFoot(); }
function putExtra(name, price){
  PURCHASE.extras = extrasOf(PURCHASE).concat([{n:name, v:price}]); EXTRA_OPEN = false; keeps();
}
function submitExtra(){
  var name = cuts($('extra-name').value.replace(/\s+/g, ' ').trim(), NAME), price = readBrl($('extra-price').value), code = name.replace(/\s/g, '');
  if (!name){ refuse($('extra-name')); return; }
  if (!/^\d{8,14}$/.test(code) || MODE !== 'addon'){ putExtra(name, price); return; }
  LOOKING = true; renderExtras();
  fetch('api/produto-por-codigo?ean=' + code, {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    LOOKING = false; renderExtras();
    if (!PURCHASE) return;
    if (j.ok && j.nome) putExtra(cuts(j.nome, NAME), price); else { $('extra-name').value = ''; $('extra-msg').textContent = 'Não achei esse código. Escreva o nome.'; }
  }, function(){ LOOKING = false; renderExtras(); $('extra-msg').textContent = 'Sem conexão. Escreva o nome.'; });
}
export function purchaseExtraClick(e){
  if (e.target.closest('#extra-open')){ EXTRA_OPEN = true; renderExtras(); $('extra-name').focus(); return true; }
  var b = e.target.closest('[data-extra-off]'); if (!b) return false;
  PURCHASE.extras = extrasOf(PURCHASE).filter(function(_, i){ return i !== Number(b.dataset.extraOff); }); keeps(); return true;
}
$('window-body').addEventListener('submit', function(e){ if (e.target.id === 'extra-form'){ e.preventDefault(); submitExtra(); } });
export function closesExtra(){ EXTRA_OPEN = false; }
/* comprado sem passar pela lista: fica no Histórico, com a compra do dia */
export function extrasBought(c, day){
  extrasOf(c).forEach(function(x){
    var k = norm(x.n), it = state.lista.filter(function(i){ return norm(i.produto) === k; })[0] || state.historico.filter(function(i){ return norm(i.produto) === k; })[0];
    if (!it){ goesToHistory([{produto:x.n, compras:[day]}]); return; }
    if (arr(it.compras).indexOf(day) < 0){ it.compras = arr(it.compras).concat([day]).toSorted(); noteTaken(it, day, 1, 1); }
  });
}

// ---------- a compra que espera o preço, no aparelho de quem comprou, até responder ou tirar
export function waitsPrice(c){ if (MODE !== 'addon') return; c.pid = Date.now().toString(36); ui.porPagar = arr(ui.porPagar).concat([c]).slice(-5); saveUI(); }
export function paidAnswered(c){ if (!c.pid) return; ui.porPagar = arr(ui.porPagar).filter(function(x){ return x.pid !== c.pid; }); saveUI(); renderItinerary(); }
export function waitingHtml(){
  return arr(ui.porPagar).map(function(c){
    var n = arr(c.itens).length, store = c.loja && G[c.loja] ? G[c.loja].nome : '';
    return html`<div class="stop to-pay"><div class="stop-h"><b>${c.data === todayISO() ? 'Compra de hoje' : 'Compra de ' + dayInWords(c.data)}</b><button type="button" class="ghost only-ic to-pay-off" data-pay-off="${c.pid}" aria-label="Tirar" title="Tirar">${times}</button></div><p class="hint num">${
      [store, n === 1 ? '1 item' : n + ' itens'].filter(Boolean).join(' · ')}</p><div class="row-form stop-buy"><button type="button" class="ghost big" data-pay="${c.pid}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.BANKNOTE)}</svg>Quanto pagou?</button></div></div>`;
  });
}
function paidOf(pid){ return arr(ui.porPagar).filter(function(x){ return x.pid === pid; })[0]; }

// ---------- a ida ao mercado na agenda do CronologIA
export function agendaButton(ids){ return screenOf('cronologia') && ids.length ? html`<button type="button" class="ghost big" data-to-agenda>${IC_AGENDA}<span>Pôr na agenda</span></button>` : ''; }
function toAgenda(){
  var ids = ITINERARY.pl.ids, first = STORE[ids[0]] || {}, way = ROUTE_LIST[ids[0]];
  openInApp('cronologia', 'CronologIA', Object.assign({novo:'compromisso', nome:'Compras: ' + joinWithAnd(ids.map(function(id){ return G[id].nome; })), de:'economia', abrir:'comprar'},
    first.endereco ? {local:first.endereco} : {}, way ? {caminho:String(way.min)} : {}), function(name){ toast(name ? name + ' na agenda' : 'Compras na agenda'); });
}
$('route-result').addEventListener('click', function(e){
  var off = e.target.closest('[data-pay-off]'), pay = e.target.closest('[data-pay]');
  if (off) paidAnswered({pid:off.dataset.payOff});
  else if (pay){ var c = paidOf(pay.dataset.pay); if (c) openPaid(c); }
  else if (e.target.closest('[data-to-agenda]')) toAgenda();
});
