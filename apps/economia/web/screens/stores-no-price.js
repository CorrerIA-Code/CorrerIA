/* As lojas sem preço, no alto de Lojas, com o botão que resolve ao lado. */
import { drawIcon } from "../components/icons.js";
import { $ } from "../core/boot.js";
import { G } from "../core/state.js";
import { km } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, nothing } from "../shared/lit.js";
import { siteForm } from "./stores.js";

// list: [{l: a loja, c: o tipo dela}]; open: a loja com o campo do site aberto
export function renderNoPriceStores(list, open){
  var el = $('no-price-sec'), n = list.length;
  el.hidden = !n;
  draw(!n ? nothing : html`<div class="sec-head"><h2 id="h-no-price"><span class="h-ic" aria-hidden="true">${drawIcon(icons.CIRCLE_ALERT)}</span>${n === 1 ? '1 loja sem preço' : n + ' lojas sem preço'}</h2></div><p class="sec-meta">O EconomIA não achou de onde tirar o preço ${n === 1 ? 'dela' : 'delas'}.</p><ul class="rows">${
    list.map(function(x){ var name = G[x.l.rede].nome; return html`<li class="row"><span class="r-name">${name}<small>${x.c.singular}${x.l.distancia_km == null ? '' : ' · ' + km(x.l.distancia_km)}</small></span>${
      open === x.l.rede ? '' : html`<button type="button" class="ghost big" data-site="${x.l.rede}" aria-label="Pôr o site de ${name}">${drawIcon(icons.GLOBE)}Pôr site</button>`}${open === x.l.rede ? siteForm(x.l, x.c.id) : ''}</li>`; })}</ul>`, el);
}
