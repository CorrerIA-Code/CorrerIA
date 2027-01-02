/* As tabelas da época, do que estraga e da ração: as que vieram com o módulo valem até o servidor mandar as de agora, com os meses do estado da casa. */
import keeping from "../../app/tables/food-storage.json";
import dogs from "../../app/tables/dog-food.json";
import { MODE } from "../core/state.js";

var CARE = {epoca:null, validade:keeping.data, racao:dogs.data};
export function careTable(name){ return CARE[name]; }
export function setCare(tables){ Object.keys(CARE).forEach(function(k){ if (tables && tables[k] !== undefined) CARE[k] = tables[k]; }); RULES = {}; }
/* As palavras de uma tabela, no começo do nome do item; outro: as que, em qualquer lugar do nome, dizem que é outro produto */
var RULES = {};
function rule(said){ return RULES[said] = RULES[said] || new RegExp('^(?:' + said + ')\\b'); }
export function saysFirst(words, said){ return rule(words).test(said); }
export function careRow(said, rows, other){
  for (var m, at = /\b[a-z]/g; (m = at.exec(said));) if (rule(other).test(said.slice(m.index))) return null;
  return rows.filter(function(r){ return rule(r.palavras).test(said); })[0] || null;
}
export function loadsCare(then){
  if (MODE !== 'addon') return;
  fetch('api/cuidados', {cache:'no-store'}).then(function(r){ return r.ok ? r.json() : null; }).then(function(j){ if (j){ setCare(j); then(); } }).catch(function(){});
}
