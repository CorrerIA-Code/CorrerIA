/* Uma parada do Roteiro: o total, quantos itens e o Comprar agora à vista; os itens abrem no toque. No computador, cada loja é uma coluna, já aberta. */
import { joinWithAnd } from "../helpers/format.js";
import { couponRows } from "./new-coupon.js";
import { arr, brl, $ } from "../core/boot.js";
import { G, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { amountBefore } from "../helpers/how-much.js";
import { pctTxt, signHtml, watchedHtml } from "../helpers/price-math.js";
import { weightTxt } from "../helpers/travel.js";
import * as icons from "../shared/icon-set.js";
import { html, nothing } from "../shared/lit.js";
import { trip, wayNow } from "./route-prep.js";
import { recipeRow } from "./settings-extras.js";
import { cartButton, packRow, purchaseButton, renderItinerary, stoppedHint, stopSum } from "./route.js";
import { orderText, sendButton } from "./send-list.js";
import { callButtons } from "../components/store-calls.js";
import { drawIcon } from "../components/icons.js";
import { cardAt } from "../helpers/store-have.js";
import { openTxt } from "../helpers/store-contact.js";

function isOpen(id){ return !!(ui.paradas && ui.paradas[id]); }
function shipping(y, noFrete){ return y.carrinho ? ' + frete' : noFrete ? ' no mesmo frete' : y.frete ? ' c/ frete' : ''; }
function stopItem(z, id){
  var hint = z.x.es && z.x.es.sim ? stoppedHint(z, id) : '';
  return html`<li><span>${amountBefore(z.x.it, z.x.n)}${z.x.it.produto}${hint ? html`<small class="r-tip">${hint}</small>` : ''}${signHtml(z.y)}${watchedHtml(z.x.it.produto, id)}</span><span
    class="num">${brl.format(z.v)}${z.y.online ? shipping(z.y, z.noFrete) : ''}${z.y.desc ? html` <small>−${pctTxt(z.y.desc)}%</small>` : ''}</span></li>${packRow(z)}`;
}
// o item sem preço agora, posto aqui pelo costume
function usualItem(z){ return html`<li><span>${amountBefore(z.x.it, z.x.n)}${z.x.it.produto}<small class="r-tip num">costuma sair mais barato aqui: em ${z.u.vezes} de ${z.u.de} vezes</small></span><span>sem preço</span></li>`; }
// at: o número da parada (0 no pedido online); said: o que se diz ao lado de quantos itens (a distância, quando chega)
export function stopCard(pl, id, at, its, said){
  var open = isOpen(id), usual = arr(pl.costuma && pl.costuma[id]), count = its.length + usual.length;
  return html`<li class="stop${open ? '' : ' is-shut'}"><div class="stop-h">${at ? html`<span class="stop-n">${at}</span>` : nothing}<b>${G[id].nome}</b><span class="chip">${at ? G[id].singular : 'Online'}</span><b
    class="stop-sum num">${its.length ? brl.format(stopSum(pl, id, its)) : 'Sem preço'}</b></div><button type="button" class="stop-fold num" data-stop="${id}" aria-expanded="${open}"><span>${
    [count === 1 ? '1 item' : count + ' itens'].concat(arr(said), at ? openTxt(id) : '').filter(Boolean).join(' · ')}</span>${drawIcon(icons.CHEVRON_RIGHT)}</button>${
    at ? html`<div class="row-form stop-buy">${purchaseButton(id)}${cardAt(id) ? html`<button type="button" class="ghost big" data-card="${id}" aria-label="${'Mostrar a carteirinha em ' + G[id].nome}">${drawIcon(icons.ID_CARD)}<span>Carteirinha</span></button>` : ''}</div>` : nothing}<div class="stop-in">${at ? recipeRow(its.map(function(z){ return z.x.it.produto; })) : ''}<ul>${its.map(function(z){ return stopItem(z, id); })}${usual.map(usualItem)}</ul>${couponRows(id, its, pl.cupons[id])}<div class="row-form cart-row">${its.length ? cartButton(id, its) : ''}${sendButton(id)}${at ? callButtons(id, orderText(id)) : ''}</div></div></li>`;
}
/* «Só no Mercado Sol, R$ 212,00. Com mais 1 parada, R$ 189,00.»: quem já vai passar numa loja vê se outra compensa */
export function viaHtml(c, view){
  var passing = trip().passo.filter(function(id){ return G[id]; }); if (!passing.length || !c.porK[0].pl.ids.length) return '';
  var only = c.porK[0].pl, more = (view.pl.ids.length > only.ids.length ? view : c.porK[c.porK.length - 1]).pl, missing = more.cobre - only.cobre;
  var t = 'Só no ' + joinWithAnd(passing.map(function(id){ return G[id].nome; })) + ', ' + brl.format(only.total) + (missing ? ', sem ' + missing + (missing > 1 ? ' itens' : ' item') : '') + '.';
  var extra = more.ids.filter(function(id){ return only.ids.indexOf(id) < 0; });
  return html`<p class="i-note num">${t}${extra.length ? ' Com o ' + joinWithAnd(extra.map(function(id){ return G[id].nome; })) + ', ' + brl.format(more.total) + '.' : ' Outra parada não compensa.'}</p>`;
}
export function weightHtml(c){ var t = weightTxt(c.comPreco, wayNow()); return t ? html`<p class="i-note num">${t}</p>` : ''; }

$('route-result').addEventListener('click', function(e){
  var b = e.target.closest('[data-stop]'); if (!b) return;
  ui.paradas = Object.assign({}, ui.paradas); if (ui.paradas[b.dataset.stop]) delete ui.paradas[b.dataset.stop]; else ui.paradas[b.dataset.stop] = 1;
  saveUI(); renderItinerary();
});
