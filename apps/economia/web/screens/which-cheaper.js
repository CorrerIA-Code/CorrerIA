/* A janela Qual sai mais em conta?, do Mais e do Comprar agora: o preço, o tamanho e a promoção de dois ou três, e a resposta a cada número. */
import { fieldIcon } from "../components/item-fields.js";
import { bIc } from "../components/title-icons.js";
import { afterWindow, DLG, openDialog } from "../components/window.js";
import { $ } from "../core/boot.js";
import { moneyOf } from "../helpers/own-discount.js";
import { compareShelf, shelfSize, shelfTxt, SHELF_DEALS, SHELF_MOST, SHELF_UNITS } from "../helpers/shelf-price.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, live } from "../shared/lit.js";

var SHELF = null;
function emptyShelf(unit){ return {preco:'', tam:'', un:unit || 'g', deal:0}; }
function shelfRow(o, i){
  var id = 'which-' + i;
  return html`<fieldset class="window-field shelf-row"><legend class="window-heading">${fieldIcon(icons.PACKAGE)}${['O primeiro', 'O segundo', 'O terceiro'][i]}</legend><div class="shelf-fields"><input class="field num" id="${id + '-price'}" data-shelf="${i}" data-f="preco" type="text"
    inputmode="decimal" maxlength="10" autocomplete="off" placeholder="R$ 0,00" aria-label="Preço" .value=${live(o.preco)}><input class="field num" data-shelf="${i}" data-f="tam" type="text" inputmode="decimal" maxlength="8" autocomplete="off" placeholder="Tamanho" aria-label="Tamanho" .value=${live(o.tam)}><select
    class="field" data-shelf="${i}" data-f="un" aria-label="Medida">${SHELF_UNITS.map(function(u){ return html`<option value="${u[0]}" ?selected=${o.un === u[0]}>${u[1]}</option>`; })}</select></div><select class="field" data-shelf="${i}" data-f="deal" aria-label="Promoção">${
    SHELF_DEALS.map(function(d, k){ return html`<option value="${k}" ?selected=${o.deal === k}>${d[0]}</option>`; })}</select></fieldset>`;
}
function readShelf(o){ var d = SHELF_DEALS[o.deal]; return {preco:moneyOf(o.preco), tamanho:shelfSize(Number(o.tam.replace(/\.(?=\d{3}\b)/g, '').replace(',', '.')), o.un), leve:d[1], pague:d[2]}; }
function answerShelf(){
  var filled = SHELF.filter(function(o){ return o.preco || o.tam; }).map(readShelf), ready = filled.length > 1 && filled.every(function(o){ return o.preco && o.tamanho; }), found = ready && compareShelf(filled), said = found && shelfTxt(found);
  draw(said ? html`<p class="shelf-best num"><b>${said[0]}</b></p>${said[1] ? html`<p class="hint num">${said[1]}</p>` : ''}` : ready ? html`<p class="hint">Peso, volume e unidades não se comparam entre si: use a mesma medida.</p>`
    : html`<p class="hint">Escreva o preço e o tamanho de dois.</p>`, $('which-answer'));
}
function drawShelf(){
  draw(html`${SHELF.map(shelfRow)}${SHELF.length < SHELF_MOST ? html`<button type="button" class="ghost big ic-btn" id="which-more">${bIc('plus')}Mais um</button>` : ''}`, $('which-rows'));
  answerShelf();
}
/* back: o que abrir quando ela fecha (a compra de onde a pessoa veio) */
export function openWhich(back){
  SHELF = [emptyShelf(), emptyShelf()];
  openDialog('Qual sai mais em conta?', '', html`<div class="window-form"><div id="which-rows" class="window-form"></div><div id="which-answer" role="status" aria-live="polite"></div></div>`, function(e){
    if (e.target.closest('#which-more')){ SHELF.push(emptyShelf(SHELF[0].un)); drawShelf(); $('which-2-price').focus(); }
  });
  draw(fieldIcon(icons.SCALE), $('window-ic'));
  drawShelf();
  if (back) DLG.aoFechar = function(){ afterWindow(back); };
}
function readsShelf(e){
  var el = e.target.closest('#which-rows [data-shelf]'); if (!el) return;
  var o = SHELF[Number(el.dataset.shelf)], f = el.dataset.f; if (!o) return;
  o[f] = f === 'deal' ? Number(el.value) : el.value;
  if (f === 'un'){ SHELF.forEach(function(x){ if (!x.tam) x.un = o.un; }); drawShelf(); } else answerShelf();  // o outro quase sempre é na mesma medida
}
$('window').addEventListener('input', readsShelf);
$('menu-which').addEventListener('click', function(){ openWhich(); });
export function whichButton(){ return html`<button type="button" class="ghost big ic-btn" id="purchase-which">${fieldIcon(icons.SCALE)}Qual sai mais em conta?</button>`; }
