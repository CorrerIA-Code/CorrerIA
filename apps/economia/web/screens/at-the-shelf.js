/* No Comprar agora, o que só se descobre na prateleira: o preço é outro, ou não tem. E o que lembrar antes do caixa: o clube e o cupom. */
import { drawIcon } from "../components/icons.js";
import { brl, $ } from "../core/boot.js";
import { save } from "../core/save.js";
import { G, state } from "../core/state.js";
import { norm, todayISO, joinWithAnd } from "../helpers/format.js";
import { couponValid, orderCoupon } from "../helpers/own-discount.js";
import { pricesOf } from "../helpers/price-math.js";
import { takeOf } from "../helpers/shopping-account.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, nothing } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { clubNameAt } from "./benefits.js";
import { keepForUndo, readBrl, toastUndo, undoCopy } from "./list.js";
import { couponRows } from "./new-coupon.js";
import { brlTxt } from "./paid-price.js";
import { PURCHASE, storePurchase } from "./route.js";

var SHELF_OPEN = '';  // o item com a faixa aberta
export function closesShelf(){ SHELF_OPEN = ''; }
function itemOfRow(k){ return state.lista.filter(function(it){ return norm(it.produto) === k; })[0]; }
export function shelfButton(x){
  return html`<button type="button" class="ghost purchase-more" data-shelf="${x.k}" aria-expanded="${SHELF_OPEN === x.k}" aria-label="${'O preço é outro, ou não tem: ' + x.n}" title="O preço é outro, ou não tem">${drawIcon(icons.ELLIPSIS)}</button>`;
}
export function shelfStrip(x){
  if (SHELF_OPEN !== x.k) return nothing;
  return html`<div class="shelf-strip"><label for="shelf-price">Preço na prateleira${x.q !== 1 ? ', cada' : ''}<input class="field num" id="shelf-price" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="R$ 0,00" .value=${x.v ? brlTxt(x.v) : ''}></label><div class="row-form"><button type="button" class="ghost big" data-shelf-save="${x.k}">${drawIcon(icons.CHECK, 'b-ic')}Salvar</button>${
    PURCHASE.loja ? html`<button type="button" class="ghost big" data-shelf-none="${x.k}">${drawIcon(icons.BAN, 'b-ic')}Não tinha</button>` : ''}</div></div>`;
}
// o preço vale como o da loja por 30 dias; com outra mais barata, a linha diz
function savesPrice(k){
  var v = readBrl($('shelf-price').value), it = itemOfRow(k), x = PURCHASE.itens.filter(function(i){ return i.k === k; })[0];
  if (!(v > 0)){ refuse($('shelf-price')); return; }
  x.v = v; x.g = null; x.s = ''; x.d = ''; SHELF_OPEN = '';
  if (PURCHASE.loja && it){
    it.prateleira = Object.assign({}, it.prateleira, {[PURCHASE.loja]:{preco:v, em:todayISO()}});
    save('Preço corrigido');
    var best = takeOf(it, pricesOf(it.produto, x.q)).y;
    if (best && best.id !== PURCHASE.loja && best.v < v) x.d = 'Mais barato no ' + G[best.id].nome + ': ' + brl.format(best.v);
  }
  storePurchase(PURCHASE);
}
// não tinha aqui: o Roteiro põe o item na próxima loja, só por hoje
function wasNotThere(k){
  var it = itemOfRow(k), store = PURCHASE.loja, next; if (!it) return;
  keepForUndo(undoCopy(['lista']));
  it.faltou = Object.assign({}, it.faltou, {[store]:todayISO()});
  PURCHASE.itens = PURCHASE.itens.filter(function(x){ return x.k !== k; }); PURCHASE.ok = PURCHASE.ok.filter(function(o){ return o !== k; }); SHELF_OPEN = '';
  save(false); next = takeOf(it).y; storePurchase(PURCHASE);
  toastUndo(it.produto + (next ? ' passa para o ' + G[next.id].nome : ' continua na lista: nenhuma outra loja tem o preço'));
}
/* Devolve true quando o toque era daqui; draws desenha a compra de novo */
export function shelfClick(e, draws){
  var b = e.target.closest('[data-shelf], [data-shelf-save], [data-shelf-none]'); if (!b) return !!e.target.closest('.shelf-strip');
  if (b.dataset.shelf) SHELF_OPEN = SHELF_OPEN === b.dataset.shelf ? '' : b.dataset.shelf;
  else if (b.dataset.shelfSave) savesPrice(b.dataset.shelfSave);
  else wasNotThere(b.dataset.shelfNone);
  draws();
  return true;
}
$('window-body').addEventListener('keydown', function(e){ if (e.key === 'Enter' && e.target.id === 'shelf-price'){ e.preventDefault(); document.querySelector('[data-shelf-save]').click(); } });

// ----- antes do caixa -----
function linesHere(){
  return PURCHASE.itens.map(function(x){ var it = itemOfRow(x.k), y = it && pricesOf(it.produto, x.q).filter(function(p){ return p.id === PURCHASE.loja; })[0]; return {x:{it:it}, y:y || {id:PURCHASE.loja}, v:x.v * x.q, k:x.k}; }).filter(function(z){ return z.x.it; });
}
export function beforePaying(lines){
  var id = PURCHASE.loja, member = lines.filter(function(z){ return z.y.clube; }).length, used = lines.filter(function(z){ return z.y.meu === 'cupom'; }).map(function(z){ return z.x.it.produto; });
  return [state.clubes.indexOf(id) < 0 ? '' : 'Diga que você é do ' + clubNameAt(id) + (member ? ': ' + member + (member === 1 ? ' item tem' : ' itens têm') + ' preço de sócio' : ''), used.length ? 'Mostre o cupom de ' + joinWithAnd(used) : ''].filter(Boolean);
}
export function renderBeforePaying(){
  var el = $('purchase-before'); if (!el || !PURCHASE) return;
  var id = PURCHASE.loja, lines = id ? linesHere() : [], rows = id ? beforePaying(lines) : [], inCart = lines.filter(function(z){ return PURCHASE.ok.indexOf(z.k) >= 0; });
  var hasCoupon = state.cupons_meus.some(function(c){ return c.rede === id && couponValid(c); });
  draw(!rows.length && !hasCoupon ? nothing : html`<div class="before-paying"><b>${drawIcon(icons.TICKET)}Antes do caixa</b>${rows.map(function(t){ return html`<p class="pack-offer stop-coupon">${t}</p>`; })}${id && hasCoupon ? couponRows(id, lines, orderCoupon(id, inCart.length ? inCart : lines)) : ''}</div>`, el);
}
