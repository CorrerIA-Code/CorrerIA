/* A casa nova: antes da primeira busca, Ofertas e Lojas dizem o que vai aparecer e pedem o CEP; nada inventado no lugar do que é de verdade. */
import { mask, locateStores } from "./settings-house.js";
import { bIc } from "../components/title-icons.js";
import { drawIcon } from "../components/icons.js";
import { arr, $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { D, example, MODE, state } from "../core/state.js";
import * as icons from "../shared/icon-set.js";
import { draw, html, nothing } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";

// nenhuma busca trouxe nada: nem uma loja
export function isNewHouse(){ return MODE === 'addon' && example && !D.categorias.some(function(c){ return arr(c.redes).length; }); }
export function askCep(){
  return html`<form class="ask-cep" data-ask-cep novalidate><input class="field" type="text" inputmode="numeric" autocomplete="postal-code" maxlength="9" placeholder="CEP" aria-label="CEP de casa"><button type="submit" class="btn">${drawIcon(icons.STORE, 'b-ic')}Achar lojas</button></form>`;
}
function waitingCard(icon, title, what){
  return html`<section class="panel new-house"><div class="sec-head"><h2><span class="h-ic" aria-hidden="true">${drawIcon(icon)}</span>${title}</h2></div><p class="sec-meta">${what}${state.cep ? ' Falta procurar.' : ' Para achar, falta o CEP.'}</p>${
    state.cep ? html`<div class="row-form"><button type="button" class="btn" data-first-search>${bIc('search')}Buscar ofertas</button></div>` : askCep()}<p class="hint new-msg" aria-live="polite"></p></section>`;
}
export function renderNewHouse(){
  var on = isNewHouse();
  ['v-ofertas', 'mp-lojas'].forEach(function(id){ $(id).classList.toggle('is-new-house', on); });
  draw(on ? waitingCard(icons.TAG, 'As ofertas do seu bairro', 'Farmácias, mercados e pet shops perto de casa, e as lojas da internet.') : nothing, $('offers-new'));
  draw(on ? waitingCard(icons.STORE, 'As lojas perto de casa', 'As farmácias, os mercados e os pet shops do bairro, com a distância e de onde vem o preço de cada uma.') : nothing, $('stores-new'));
}
document.addEventListener('input', function(e){ if (e.target.closest('[data-ask-cep]')) e.target.value = mask(e.target.value); });
document.addEventListener('submit', function(e){
  var form = e.target.closest('[data-ask-cep]'); if (!form) return;
  e.preventDefault();
  var panel = form.closest('.panel'), field = form.querySelector('input'), cep = mask(field.value);
  if (cep.length !== 9){ refuse(field); return; }
  state.cep = cep; $('cep').value = cep; save('CEP salvo'); everything();
  locateStores(form.querySelector('.btn'), panel.querySelector('.new-msg'), true);  // as lojas do bairro aparecem; os preços vêm no Buscar ofertas
});
document.addEventListener('click', function(e){ if (e.target.closest('[data-first-search], .new-msg [data-buscar-ja]')) $('fetch').click(); });
