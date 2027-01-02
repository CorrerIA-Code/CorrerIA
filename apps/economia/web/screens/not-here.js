/* «Aqui eu não compro»: o que a casa não compra numa loja. Esses itens passam para a próxima, e a linha deles diz por quê. */
import { fieldIcon } from "../components/item-fields.js";
import { bIc } from "../components/title-icons.js";
import { closeDialog, DLG, openDialog, photoJn } from "../components/window.js";
import { arr, $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { nameOfStoreId, state } from "../core/state.js";
import { cuts, norm } from "../helpers/format.js";
import { PART_NAMES } from "../helpers/store-parts.js";
import * as icons from "../shared/icon-set.js";
import { html } from "../shared/lit.js";
import { NAME } from "../shared/text-sizes.js";
import { setRouteView } from "./route.js";

var PART_ICONS = {carne:icons.BEEF, hortifruti:icons.LEAF, padaria:icons.WHEAT, remedio:icons.PILL};
function keptAt(id){ return arr((state.lojas.nao_compro || {})[id]); }
export function hasNotHere(id){ return keptAt(id).length > 0; }
export function notHereButton(id){
  var l = keptAt(id).map(function(p){ return PART_NAMES[p] || p; });
  return html`<button type="button" class="ghost big ic-btn store-btn" data-not-here="${id}" aria-pressed="${!!l.length}" aria-label="${'O que não compro em ' + nameOfStoreId(id)}">${fieldIcon(icons.BAN)}${l.length ? 'Não compro: ' + l.join(', ') : 'Aqui eu não compro'}</button>`;
}
export function openNotHere(id){
  var kept = keptAt(id), own = kept.filter(function(p){ return !PART_NAMES[p]; });
  openDialog('Aqui eu não compro', 'h-lojas', html`<form class="window-form" id="not-here-form" novalidate><p class="hint">${nameOfStoreId(id)}: o que você marcar passa para a próxima loja mais barata.</p><div class="seg choices" id="not-here-parts" role="group" aria-label="O que não compro aqui">${
    Object.keys(PART_NAMES).map(function(p){ var n = PART_NAMES[p]; return html`<button type="button" data-part="${p}" aria-pressed="${String(kept.indexOf(p) >= 0)}" data-sujo="${String(kept.indexOf(p) >= 0)}">${fieldIcon(PART_ICONS[p])}<span>${n.charAt(0).toUpperCase() + n.slice(1)}</span></button>`; })}</div><div
    class="window-field"><label class="window-heading" for="not-here-other">${bIc('edit')}Outros</label><input class="field" id="not-here-other" maxlength="200" autocomplete="off" placeholder="Ex.: queijo, ovo" .value=${own.join(', ')}><p
    class="hint">Separe com vírgula.</p></div><div class="row-form window-actions"><button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`, function(e){
    var b = e.target.closest('[data-part]'); if (!b) return;
    var on = b.getAttribute('aria-pressed') !== 'true'; b.setAttribute('aria-pressed', String(on)); b.dataset.sujo = String(on);
  });
  DLG.foto = photoJn(); DLG.salvar = function(){ $('not-here-form').requestSubmit(); };
  $('not-here-form').addEventListener('submit', function(e){
    e.preventDefault();
    var l = [].map.call(document.querySelectorAll('#not-here-parts [aria-pressed="true"]'), function(b){ return b.dataset.part; });
    $('not-here-other').value.split(',').forEach(function(t){
      var said = cuts(t.trim(), NAME), part = Object.keys(PART_NAMES).filter(function(p){ return norm(PART_NAMES[p]) === norm(said); })[0] || said;
      if (norm(said) && l.indexOf(part) < 0) l.push(part);
    });
    var all = Object.assign({}, state.lojas.nao_compro); delete all[id]; if (l.length) all[id] = l;
    state.lojas.nao_compro = all;
    DLG.foto = null; closeDialog(); setRouteView(null);
    save(l.length ? 'No ' + nameOfStoreId(id) + ', você não compra ' + l.map(function(p){ return PART_NAMES[p] || p; }).join(', ') : 'Tudo vale no ' + nameOfStoreId(id));
    everything();
  });
}
