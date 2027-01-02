/* O que eu tenho aqui: numa janela só, o clube, a carteirinha, o desconto, o vale, os cupons e os benefícios de uma loja. Cada parte é a janela que já existe; ao fechar, volta para cá. */
import { fieldIcon } from "../components/item-fields.js";
import { bIc } from "../components/title-icons.js";
import { afterWindow, dialogBody, DLG, openDialog } from "../components/window.js";
import { D, G, iaOn, state, STORE } from "../core/state.js";
import { asText, html } from "../shared/lit.js";
import * as icons from "../shared/icon-set.js";
import { couponsAt } from "../helpers/own-discount.js";
import { pctTxt } from "../helpers/price-math.js";
import { cardAt, discountAt, storeTitle } from "../helpers/store-have.js";
import { vouchersAt } from "../helpers/vouchers.js";
import { yearDate, joinWithAnd } from "../helpers/format.js";
import { benefitsHtml, CLUB_OPEN, clubHtml, searchBenefits, subscriptionHtml } from "./benefits.js";
import { usesCoupon } from "./coupons.js";
import { openNewCoupon } from "./new-coupon.js";
import { cardDrawing, openCardForm } from "./store-card.js";
import { openVoucher } from "./store-voucher.js";
import { discountKeyOf, openDiscount, switchClub, switchSubscription } from "./stores.js";

var HAVE_OPEN = null;  // a loja da janela aberta
function part(ic, name, content){ return html`<div class="window-field"><span class="window-heading">${fieldIcon(ic)}${name}</span>${content}</div>`; }
function opener(what, icon, label){ return html`<button type="button" class="ghost big ic-btn" data-have-part="${what}">${icon}${label}</button>`; }
function couponRow(c){
  var i = state.cupons_meus.indexOf(c);
  return html`<li class="row coupon-row"><span class="r-name">${c.beneficio}<small>${[c.produto ? 'para ' + c.produto : '', c.codigo ? 'código ' + c.codigo : '', c.valido_ate ? 'até ' + yearDate(c.valido_ate) : ''].filter(Boolean).map(asText).join(' · ')}</small>${
    c.uma_vez === false ? '' : html`<button type="button" class="link" data-have-used="${i}" aria-label="${'Já usei o cupom ' + c.beneficio}">Já usei</button>`}</span></li>`;
}
function haveHtml(id){
  var street = G[id] && G[id].cat !== 'online', c = D.categorias.filter(function(x){ return x.id === (G[id] || {}).cat; })[0] || null, l = STORE[id] || {rede:id};
  var club = street ? clubHtml(c, l) : subscriptionHtml(storeTitle(id)), card = cardAt(id), d = discountAt(id), v = vouchersAt(id), mine = couponsAt(id);
  CLUB_OPEN[id] = true;  // aqui, os benefícios já aparecem abertos
  return html`<div class="window-form have-form">${club ? part(icons.TICKET, 'Clube', club) : ''}${
    street ? part(icons.ID_CARD, 'Carteirinha', html`${card ? cardDrawing(card) : ''}${opener('card', bIc(card ? 'edit' : 'plus'), card ? 'Trocar a carteirinha' : 'Pôr a carteirinha')}`) : ''}${
    part(icons.PERCENT, 'Desconto', html`${d ? html`<p class="have-now num">${pctTxt(d.pct)}%${d.como ? ', ' + asText(d.como) : ''}</p>` : ''}${opener('discount', bIc(d ? 'edit' : 'plus'), d ? 'Mudar o desconto' : 'Pôr um desconto fixo')}`)}${
    G[id] ? part(icons.WALLET, 'Aceita o meu vale', html`${v.length ? html`<p class="have-now">${joinWithAnd(v)}</p>` : ''}${opener('voucher', bIc(v.length ? 'edit' : 'plus'), v.length ? 'Mudar os vales' : 'Marcar um vale')}`) : ''}${
    G[id] ? part(icons.TAG, 'Cupons', html`${mine.length ? html`<ul class="rows">${mine.map(couponRow)}</ul>` : ''}${opener('coupon', bIc('plus'), 'Novo cupom')}`) : ''}${
    iaOn() && (!c || /^(farmacias|mercados|petshops|online)$/.test(c.id)) ? part(icons.SPARKLES, 'Benefícios do clube', html`${benefitsHtml(c, l)}${opener('benefits', bIc('search'), 'Procurar os benefícios')}`) : benefitsHtml(c, l)}</div>`;
}
function openHave(id){
  openDialog(storeTitle(id), 'h-lojas', haveHtml(id), haveClick); HAVE_OPEN = id; DLG.have = true;
}
function redrawHave(){ if (DLG && DLG.have) dialogBody(haveHtml(HAVE_OPEN)); }
// a janela de uma parte no lugar desta; fechada, salvando ou não, volta para cá
function inPlace(open){
  var id = HAVE_OPEN; open(id);
  if (DLG) DLG.aoFechar = function(){ afterWindow(function(){ if (!DLG) openHave(id); }); };
}
function haveClick(e){
  var id = HAVE_OPEN, p = e.target.closest('[data-have-part]'), used = e.target.closest('[data-have-used]'), club = e.target.closest('[data-clube]'), sub = e.target.closest('[data-assin]');
  if (club){ switchClub(club.dataset.clube); redrawHave(); return; }
  if (sub){ switchSubscription(sub.dataset.assin); redrawHave(); return; }
  if (used){ usesCoupon(Number(used.dataset.haveUsed)); redrawHave(); return; }
  if (!p) return;
  var what = p.dataset.havePart;
  if (what === 'benefits'){ searchBenefits(id).then(redrawHave); redrawHave(); return; }
  inPlace({card:openCardForm, voucher:openVoucher, discount:function(x){ openDiscount(discountKeyOf(x)); }, coupon:function(x){ openNewCoupon({rede:x}); }}[what]);
}
document.addEventListener('click', function(e){ var b = e.target.closest('[data-have]'); if (b) openHave(b.dataset.have); });
