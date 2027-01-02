/* A linha «Vocês costumam levar e não está aqui», no Comprar agora e antes de Mandar a lista, com um + em cada. */
import { $ } from "../core/boot.js";
import { byBlocked } from "../helpers/lists.js";
import { toast } from "../api/server.js";
import { bIc } from "../components/title-icons.js";
import { closeDialog, dialogBody, openDialog } from "../components/window.js";
import { save } from "../core/save.js";
import { usualAndMissing } from "../helpers/forgotten.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, draw, html, nothing } from "../shared/lit.js";
import { goesOnList } from "./history.js";
import { renderList } from "./list.js";

var FIRST = 4, ALL = false;
export function forgottenHtml(){
  var names = usualAndMissing(); if (!names.length) return nothing;
  var shown = ALL ? names : names.slice(0, FIRST), left = names.length - shown.length;
  return html`<div class="forgot"><p class="hint">Vocês costumam levar e não está aqui:</p><div class="picks">${shown.map(function(n){
    return html`<button type="button" class="pick" data-forgot="${n}" aria-label="Pôr ${n} na lista">${bIc('plus')}<span>${n}</span></button>`; })}${left ? html`<button type="button" class="pick" data-forgot-all>${'Mais ' + left}</button>` : nothing}</div></div>`;
}
/* o toque num + põe na lista e chama o after(nome); devolve se era daqui */
export function forgottenClick(e, after){
  if (e.target.closest('[data-forgot-all]')){ ALL = true; after(''); return true; }
  var b = e.target.closest('[data-forgot]'); if (!b) return false;
  if (goesOnList(b.dataset.forgot, null, 0, true) === null){ toast(byBlocked()); return true; }
  save('"' + b.dataset.forgot + '" na lista'); renderList(); after(b.dataset.forgot);
  return true;
}
/* Antes de mandar: com algo esquecido, a pergunta; sem nada, vai direto. sends(): dentro do toque, para o compartilhar do celular abrir */
export function asksForgotten(sends){
  ALL = false;
  if (!usualAndMissing().length) return sends();
  var body = function(){ return html`${forgottenHtml()}<div class="row-form window-actions"><button type="button" class="btn" data-forgot-send>${bIc('check')}Mandar a lista</button></div>`; };
  openDialog('Esqueceu alguma coisa?', '', body(), function(e){
    if (forgottenClick(e, function(){ dialogBody(body()); })) return;
    if (!e.target.closest('[data-forgot-send]')) return;
    closeDialog(); sends();
  });
  draw(html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SHOPPING_BASKET)}</svg>`, $('window-ic'));
}
