/* A lista por loja, no computador: cada loja numa coluna, o mais barato de cada item marcado e, no alto, quanto sai tudo em cada uma. */
import { G } from "../core/state.js";
import { priceTimes } from "../helpers/how-much.js";
import { norm } from "../helpers/format.js";
import { costOf, ownSign, pricesOf, priceSign, rightOnes, sumOf } from "../helpers/price-math.js";
import { html } from "../shared/lit.js";
import { onComputer } from "./chat.js";

var NET_COL = 'online', REAIS = new Intl.NumberFormat('pt-BR', {minimumFractionDigits:2, maximumFractionDigits:2});

export function seesByStore(how, n){ return how === 'lojas' && n >= 2 && onComputer(); }
function storeRow(x){
  var n = priceTimes(x.it), at = {}, best = '';
  rightOnes(pricesOf(x.it.produto, n)).forEach(function(y){
    var id = y.online ? NET_COL : y.id, v = costOf(y, n);
    if (!at[id] || v < at[id].v) at[id] = {y:y, v:v};
  });
  Object.keys(at).forEach(function(id){ if (!best || at[id].v < at[best].v || at[id].v === at[best].v && best === NET_COL) best = id; });
  return {x:x, at:at, best:best};
}
// {cols:[{id, name, n, total}], rows:[{x, best, at:{id: {y, v}}}]}: a da internet é uma coluna só, com a loja mais barata de cada item
export function storeTable(items){
  var cols = {}, rows = items.map(storeRow);
  rows.forEach(function(r){ Object.keys(r.at).forEach(function(id){ (cols[id] = cols[id] || []).push(r.at[id]); }); });
  return {rows:rows, cols:Object.keys(cols).map(function(id){ return {id:id, name:id === NET_COL ? 'Online' : G[id].nome, n:cols[id].length, total:sumOf(cols[id])}; })
    .sort(function(a, b){ return (a.id === NET_COL) - (b.id === NET_COL) || b.n - a.n || a.total - b.total || a.name.localeCompare(b.name, 'pt-BR'); })};
}
function cellNote(c, id){
  var s = priceSign(c.y);
  return [id === NET_COL ? (G[c.y.id] || {}).nome : '', s ? s.t.toLowerCase() : '', ownSign(c.y)].filter(Boolean)[0] || '';
}
function storeCell(r, id){
  var c = r.at[id]; if (!c) return html`<td class="none" aria-label="Sem preço">–</td>`;
  var note = cellNote(c, id);
  return html`<td class="${id === r.best ? 'best' : ''}"><b>${REAIS.format(c.v)}</b>${note ? html`<small>${note}</small>` : ''}</td>`;
}
// opened(k): o item está aberto; card(x): o cartão inteiro dele, que ocupa a linha
export function storeTableHtml(items, opened, card){
  var t = storeTable(items), wide = t.cols.length + 1;
  return html`<div class="by-store-scroll" tabindex="0" role="region" aria-label="Preços por loja"><table class="by-store num"><thead><tr><th scope="col">Item</th>${t.cols.map(function(c){ return html`<th scope="col">${c.name}</th>`; })}</tr>
    <tr class="all"><th scope="row">Tudo nesta loja, em reais</th>${t.cols.map(function(c){ return html`<td><b>${REAIS.format(c.total)}</b><small>${c.n} de ${items.length}</small></td>`; })}</tr></thead><tbody>${
    t.rows.map(function(r){ var k = norm(r.x.it.produto); return opened(k) ? html`<tr class="is-open"><td colspan="${wide}"><ul class="grp-items">${card(r.x)}</ul></td></tr>`
      : html`<tr><th scope="row"><button type="button" class="by-store-item" data-abrir="${k}" aria-expanded="false">${r.x.it.produto}</button></th>${t.cols.map(function(c){ return storeCell(r, c.id); })}</tr>`; })}</tbody></table></div>`;
}
