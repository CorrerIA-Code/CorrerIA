/* O campo no alto da lista, no computador: um item atrás do outro, só com o Enter. «detergente, 2 esponjas» são dois. */
import { save } from "../core/save.js";
import { sugClosing } from "../components/suggestions.js";
import { byBlocked } from "../helpers/lists.js";
import { toast } from "../api/server.js";
import { byName } from "../helpers/find-item.js";
import { readAmount, applyFields, fieldsOf } from "../components/item-fields.js";
import { $ } from "../core/boot.js";
import { state } from "../core/state.js";
import { cuts } from "../helpers/format.js";
import { splitMessage } from "../helpers/split-message.js";
import { NAME } from "../shared/text-sizes.js";
import { goesOnList, joinsList } from "./history.js";
import { renderList, SELL } from "./list.js";
import { canPut } from "./lists.js";
import { renderScreenOffers } from "./offers.js";

// [{name, much}]: só a vírgula separa, para «arroz e feijão» não virar dois sem a pessoa querer; a de 1,5 kg não separa
function capital(t){ return cuts(t.charAt(0).toUpperCase() + t.slice(1), NAME); }
export function readQuick(said){
  return String(said || '').split(/[,;](?!\d)/).map(function(t){ return t.trim(); }).filter(function(t){ return t.length > 1; }).map(function(t){
    var got = splitMessage(t), one = got.length === 1 ? got[0] : null, much = one && one.quantidade ? one.quantidade.replace(/\s*(x|un\.?|unid\.?|unidades?)$/i, '') : '';
    return much && /^(\d|mei|uma?\b)/i.test(t) && readAmount(much) ? {name:capital(one.produto), much:much} : {name:capital(t), much:''};
  });
}
// o que aconteceu com cada um: os que entraram e os que já estavam
export function putQuick(said){
  var entered = [], there = [];
  readQuick(said).forEach(function(q){
    var has = byName(state.lista, q.name);
    if (has && !joinsList(q.name)){ there.push(has.produto); return; }
    if (!has) goesOnList(q.name);
    if (q.much){ var it = byName(state.lista, q.name); applyFields(it, Object.assign(fieldsOf(it), {much:q.much})); }
    entered.push(q.name);
  });
  return {entered:entered, there:there};
}
export function renderQuickAdd(){ $('quick-add').hidden = !canPut() || !!SELL; }
function alreadyTxt(l){
  return !l.length ? '' : '"' + l[0] + '"' + (l.length > 1 ? ' e mais ' + (l.length - 1) + ' já estavam' : ' já estava') + ' na lista';
}
$('quick-add').addEventListener('submit', function(e){
  e.preventDefault();
  var field = $('quick-item'), said = field.value.trim(); if (said.length < 2) return;
  if (!canPut()){ toast(byBlocked()); return; }
  var done = putQuick(said), n = done.entered.length, already = alreadyTxt(done.there);
  field.value = ''; sugClosing();
  if (!n){ toast(already); return; }
  save((n > 1 ? n + ' itens entraram' : '"' + done.entered[0] + '" entrou') + ' na lista' + (already ? '. ' + already : ''));
  renderList(); renderScreenOffers(); field.focus();
});
