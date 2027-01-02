/* Opções › Lista de compras › Quem só pede: o que essas pessoas põem na lista espera o sim de outra, em Pedidos. */
import { $, arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { draw, html, nothing } from "../shared/lit.js";
import { AV_PEOPLE, IC_PERSON } from "./fuel.js";
import { save } from "../core/save.js";

export function renderOnlyAsks(){
  var people = (AV_PEOPLE && AV_PEOPLE.pessoas) || [], asks = state.so_pedem.map(norm);
  $('only-asks-row').hidden = people.length < 2 && !asks.length;
  var names = people.map(function(p){ return p.nome; }).concat(state.so_pedem.filter(function(n){ return !people.some(function(p){ return norm(p.nome) === norm(n); }); }));
  draw(!names.length ? nothing : html`<div class="picks who" role="group" aria-label="Quem só pede">${names.map(function(n){
    return html`<button type="button" class="pick" data-v="${n}" aria-pressed="${asks.indexOf(norm(n)) >= 0}">${IC_PERSON}${n}</button>`; })}</div>`, $('only-asks'));
}
$('only-asks').addEventListener('click', function(e){
  var b = e.target.closest('.pick'); if (!b) return;
  var n = b.dataset.v, on = state.so_pedem.some(function(x){ return norm(x) === norm(n); });
  state.so_pedem = on ? arr(state.so_pedem).filter(function(x){ return norm(x) !== norm(n); }) : arr(state.so_pedem).concat([n]);
  save(on ? n + ' põe direto na lista' : n + ' só pede: o que puser espera um sim'); renderOnlyAsks();
});
