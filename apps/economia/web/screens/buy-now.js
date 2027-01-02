/* Comprar agora fora do Roteiro: em qualquer loja, ou em nenhuma. */
import { openDialog } from "../components/window.js";
import { drawIcon, IC_PICK } from "../components/icons.js";
import { $ } from "../core/boot.js";
import { G, state } from "../core/state.js";
import { priceTimes } from "../helpers/how-much.js";
import { forNow } from "../helpers/item-wait.js";
import { currentList } from "../helpers/lists.js";
import { inLists, listsOfKey } from "./route-prep.js";
import { pricesOf } from "../helpers/price-math.js";
import { activeCategory, isTracking } from "../helpers/stores.js";
import * as icons from "../shared/icon-set.js";
import { draw, html } from "../shared/lit.js";
import { IC_BASKET } from "./route.js";
import { openPurchase } from "./shopping.js";

// as de rua que a casa acompanha, primeiro as que têm o preço de mais itens
function storesToBuy(key){
  var items = state.lista.filter(function(it){ return inLists(it, listsOfKey(key)) && forNow(it); }), count = {};
  items.forEach(function(it){ pricesOf(it.produto, priceTimes(it)).forEach(function(p){ count[p.id] = (count[p.id] || 0) + 1; }); });
  return Object.keys(G).filter(function(id){ return G[id].cat !== 'online' && activeCategory(id) && isTracking(id); }).map(function(id){ return {id:id, n:count[id] || 0}; })
    .toSorted(function(a, b){ return b.n - a.n || G[a.id].nome.localeCompare(G[b.id].nome, 'pt-BR'); });
}
function buyFromList(){
  var key = currentList(), stores = storesToBuy(key), row = function(id, name, tell, ic){ return html`<li><button type="button" class="menu-row" data-buy-at="${id}"><span class="h-ic" aria-hidden="true">${ic}</span><span class="mb"><b>${name}</b><span>${tell}</span></span>${drawIcon(icons.CHEVRON_RIGHT, 'chev')}</button></li>`; };
  if (!stores.length){ openPurchase('', key); return; }
  openDialog('Comprar agora', '', html`<p class="hint">Em que loja você está?</p><ul class="menu-list buy-stores">${
    row('', 'Sem dizer a loja', 'A lista toda, para riscar', drawIcon(icons.LIST_CHECKS))}${
    stores.map(function(s){ return row(s.id, G[s.id].nome, s.n ? s.n + (s.n === 1 ? ' item com preço' : ' itens com preço') : 'Nenhum preço guardado', drawIcon(IC_PICK[G[s.id].cat] || icons.STORE)); })}</ul>`, function(e){
    var b = e.target.closest('[data-buy-at]'); if (b) openPurchase(b.dataset.buyAt, key);
  });
  draw(drawIcon(IC_BASKET), $('window-ic'));
}
// os dois botões: no fim da lista e no cartão das Listas
document.addEventListener('click', function(e){ if (e.target.closest && e.target.closest('[data-buy-list]')) buyFromList(); });
