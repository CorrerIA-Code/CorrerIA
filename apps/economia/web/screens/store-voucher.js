/* Aceita o meu vale: os vales da casa que passam numa loja, cada um com o nome dele. */
import { fieldIcon } from "../components/item-fields.js";
import { bIc } from "../components/title-icons.js";
import { closeDialog, DLG, openDialog, photoJn } from "../components/window.js";
import { $ } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { state } from "../core/state.js";
import { cuts, joinWithAnd, norm } from "../helpers/format.js";
import { storeTitle } from "../helpers/store-have.js";
import { voucherNames, voucherPasses, voucherSaid } from "../helpers/vouchers.js";
import * as icons from "../shared/icon-set.js";
import { html } from "../shared/lit.js";
import { NAME } from "../shared/text-sizes.js";
import { setRouteView } from "./route.js";

var COMMON_ONES = ['Alimentação', 'Refeição'];  // os nomes de sempre, para quem põe o primeiro
export function openVoucher(id){
  var known = voucherNames(), names = known.concat(COMMON_ONES.filter(function(n){ return !known.some(function(k){ return norm(k) === norm(n); }); })), name = storeTitle(id);
  openDialog('Aceita o meu vale', 'h-lojas', html`<form class="window-form" id="voucher-form" novalidate><p class="hint">${name}: marque os vales da casa que passam ali. No Roteiro, dá para ficar só nessas lojas.</p><div
    class="seg choices" id="voucher-names" role="group" aria-label="Os vales que passam aqui">${names.map(function(n){ var on = String(voucherPasses(id, n)); return html`<button type="button" data-name="${n}" aria-pressed="${on}" data-sujo="${on}">${fieldIcon(icons.WALLET)}<span>${n}</span></button>`; })}</div><div
    class="window-field"><label class="window-heading" for="voucher-other">${bIc('edit')}Outro vale</label><input class="field" id="voucher-other" maxlength="${NAME}" autocomplete="off" placeholder="Ex.: o vale do trabalho da Ana"></div><div
    class="row-form window-actions"><button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`, function(e){
    var b = e.target.closest('[data-name]'); if (!b) return;
    var on = b.getAttribute('aria-pressed') !== 'true'; b.setAttribute('aria-pressed', String(on)); b.dataset.sujo = String(on);
  });
  DLG.foto = photoJn(); DLG.salvar = function(){ $('voucher-form').requestSubmit(); };
  $('voucher-form').addEventListener('submit', function(e){
    e.preventDefault();
    var l = [].map.call(document.querySelectorAll('#voucher-names [aria-pressed="true"]'), function(b){ return b.dataset.name; }), other = cuts($('voucher-other').value.replace(/\s+/g, ' ').trim(), NAME);
    var same = names.filter(function(n){ return norm(n) === norm(other); })[0] || other;
    if (norm(other) && l.indexOf(same) < 0) l.push(same);
    var all = Object.assign({}, state.lojas.vales); delete all[id]; if (l.length) all[id] = l;
    state.lojas.vales = all; DLG.foto = null; closeDialog(); setRouteView(null);
    save(l.length ? name + ' aceita ' + joinWithAnd(l.map(voucherSaid)) : 'Nenhum vale da casa passa no ' + name); everything();
  });
}
