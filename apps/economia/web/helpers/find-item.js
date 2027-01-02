/* Achar um item pelo nome, na lista, no Histórico ou nos preços, sem percorrer tudo a cada pergunta. */
import { arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { norm } from "./format.js";

// A lista → onde está cada nome. Ela muda no próprio lugar (um item entra, sai ou troca de nome): o que se achou é conferido, e o que não se achou só
// vale se os nomes ainda são os mesmos
var KNOWN = new WeakMap();
function areNames(list, names){ return names.length === list.length && list.every(function(x, i){ return x.produto === names[i]; }); }
function places(list){
  var names = list.map(function(x){ return x.produto; }), at = new Map();
  names.forEach(function(n, i){ var k = norm(n); if (!at.has(k)) at.set(k, i); });  // com dois iguais, o primeiro
  return {names:names, at:at};
}
export function positionOf(list, name){
  var k = norm(name), known = KNOWN.get(list), i = known && known.at.get(k);
  if (i >= 0 && known.names.length === list.length && list[i].produto === known.names[i]) return i;
  if (!known || !areNames(list, known.names)){ known = places(list); KNOWN.set(list, known); i = known.at.get(k); }
  return i >= 0 ? i : -1;
}
export function byName(list, name){ list = arr(list); return list[positionOf(list, name)]; }
export function itemFromList(name){ return positionOf(state.lista, name); }
