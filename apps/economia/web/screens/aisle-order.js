/* A janela Ordem dos corredores, de uma loja ou de todas. */
import { closeDialog, dialogBody, openDialog } from "../components/window.js";
import { drawIcon } from "../components/icons.js";
import { $ } from "../core/boot.js";
import { save } from "../core/save.js";
import { G, state } from "../core/state.js";
import { aisleName, aisleOrder } from "../helpers/aisles.js";
import { moveAt, moveRow, onGrabHandle, siblingRows } from "../shared/drag-rows.js";
import * as icons from "../shared/icon-set.js";
import { draw, html } from "../shared/lit.js";

var AISLES_OF = null;  // {loja, volta}: a janela aberta
export function openAisles(store, back){
  AISLES_OF = {loja:store || '', volta:back};
  openDialog('Ordem dos corredores', '', aislesHtml(), function(e){
    if (e.target.closest('#aisles-back')){ keepsAisles(null); return; }
    if (e.target.closest('#aisles-ok')){ var f = AISLES_OF.volta; AISLES_OF = null; closeDialog(); if (f) f(); }
  });
  draw(drawIcon(icons.ARROW_UP_DOWN), $('window-ic'));
}
function aislesHtml(){
  var at = AISLES_OF.loja, own = !!(state.lojas.corredores || {})[at], ids = aisleOrder(at).filter(function(a){ return a !== 'outros'; });
  return html`<p class="hint ord-note">${at && G[at] ? 'A ordem de quem anda pelo ' + G[at].nome + '. Vale só nesta loja.' : 'A ordem de quem anda pelo mercado. Vale nas lojas que não têm a delas.'}</p><ol class="ord-list">${ids.map(function(id){
    return html`<li class="ord-line" data-aisle="${id}"><b class="ord-name">${aisleName(id)}</b><button type="button" class="grip" data-arrasta tabindex="-1" aria-label="Arrastar ${aisleName(id)}" title="Arrastar para mudar a ordem">${drawIcon(icons.GRIP_VERTICAL)}</button></li>`;
  })}</ol><div class="row-form window-actions"><button type="button" class="ghost big" id="aisles-back" ?disabled=${!own}>${drawIcon(icons.ROTATE_CCW)}Voltar à ordem de sempre</button><button type="button" class="btn" id="aisles-ok">${drawIcon(icons.CHECK)}Pronto</button></div>`;
}
// null: a loja volta a seguir a ordem de todas
function keepsAisles(ids){
  var all = Object.assign({}, state.lojas.corredores);
  if (ids) all[AISLES_OF.loja] = ids; else delete all[AISLES_OF.loja];
  state.lojas.corredores = all; save(ids ? 'Ordem salva' : 'Ordem de sempre'); dialogBody(aislesHtml());
}
onGrabHandle(function(ev, grip){
  var line = AISLES_OF && grip.closest('[data-aisle]'), rows = line && siblingRows(line, '[data-aisle]'), dlg = $('window-body'); if (!line) return;
  moveRow(ev, grip, rows, function(src, to){ keepsAisles(moveAt(rows.map(function(r){ return r.dataset.aisle; }), src, to)); }, {rola:dlg, pe:dlg.querySelector('.window-actions')});
});
