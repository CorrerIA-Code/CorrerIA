/* As Oportunidades abrem a lista só com os itens de que falam, já abertos no que interessa, e o Ver todos volta. */
import { DET_OPEN } from "../helpers/price-math.js";
import { drawIcon } from "../components/icons.js";
import { $ } from "../core/boot.js";
import { norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, nothing } from "../shared/lit.js";
import { RES_OPEN, renderList } from "./list.js";

var ONLY = null;  // {what, keys}
var ONLY_SAYS = {tamanho:['Melhor tamanho', icons.BOX], acabando:['Itens acabando', icons.CLOCK]};

export function showOnly(what, names){
  ONLY = {what:what, keys:names.map(norm)};
  ONLY.keys.forEach(function(k){ RES_OPEN[k] = true; if (what === 'tamanho') DET_OPEN[k] = true; });
  renderList();
  $('wish-only').scrollIntoView({behavior:'smooth', block:'start'});
}
export function showAllItems(){ ONLY = null; renderList(); }
// os itens à vista; sem nenhum dos pedidos (comprados, tirados), a lista volta inteira
export function keepOnly(items){
  var left = ONLY ? items.filter(function(x){ return ONLY.keys.indexOf(norm(x.it.produto)) >= 0; }) : items, one = left.length === 1;
  if (!left.length){ ONLY = null; left = items; }
  draw(!ONLY ? nothing : html`<div class="only-these">${drawIcon(ONLY_SAYS[ONLY.what][1])}<b>${ONLY_SAYS[ONLY.what][0]}: ${one ? '1 item' : left.length + ' itens'}</b><button type="button" class="ghost big" id="only-all">${drawIcon(icons.X)}Ver todos</button></div>`, $('wish-only'));
  return left;
}
$('wish-only').addEventListener('click', function(e){ if (e.target.closest('#only-all')) showAllItems(); });
