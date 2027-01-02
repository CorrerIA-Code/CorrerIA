/* As escolhas em botões. */
import { $ } from "../core/boot.js";
import { chunks, draw, html } from "../shared/lit.js";
import { icPick } from "./icons.js";
export function choicesHtml(ops, v){
  return chunks(ops.map(function(o){ return html`<button type="button" data-v="${o[0]}" aria-pressed="${o[0] === v}">${icPick(o[2])}<span>${o[1]}</span></button>`; }));
}
export function picks(el, items, sel){
  $(el).setAttribute('data-choice-grid', '');  // As colunas são as do CSS da .picks
  draw(chunks(items.map(function(x){ return html`<button type="button" class="pick" data-v="${x.id}" aria-pressed="${sel.indexOf(x.id) >= 0}">${
    icPick(x.ic)}<span>${x.nome}</span></button>`; })), $(el));
}
