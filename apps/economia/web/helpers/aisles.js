/* Em que corredor do mercado fica um item, e a ordem deles em cada loja. A mesma conta do app/matching/aisles.py, com a mesma tabela (o tests/test_aisles.py compara as duas). */
import table from "../../app/matching/aisles.json";
import { arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { norm } from "./format.js";
import { singular, wordsOf } from "./same-item.js";
import { partOfMarket } from "./store-parts.js";

export var AISLES = table.corredores.map(function(a){ return [a.id, a.nome]; }).concat([['outros', 'Outros']]);
var AISLE_WORDS = {};
table.corredores.forEach(function(a){ a.palavras.split(' ').forEach(function(w){ AISLE_WORDS[singular(w)] = a.id; }); });
var AISLE_PHRASES = {};
function singulars(t){ return t.split(/\s+/).map(singular).join(' '); }
Object.keys(table.frases).forEach(function(p){ AISLE_PHRASES[singulars(p)] = table.frases[p]; });
export function aisleOf(name){
  var part = partOfMarket(name); if (part) return table.partes[part];
  var padded = ' ' + singulars(norm(name)) + ' ', said = Object.keys(AISLE_PHRASES).filter(function(p){ return padded.indexOf(' ' + p + ' ') >= 0; })[0];
  return said ? AISLE_PHRASES[said] : AISLE_WORDS[wordsOf(name || '').filter(function(w){ return AISLE_WORDS[w]; })[0]] || 'outros';
}
export function aisleName(id){ return AISLES.filter(function(a){ return a[0] === id; })[0][1]; }
/* A ordem nesta loja: a dela, a que a casa pôs para todas ou a de sempre */
export function aisleOrder(store){
  var kept = state.lojas.corredores || {}, ids = AISLES.map(function(a){ return a[0]; });
  return arr(kept[store || ''] || kept['']).concat(ids.slice(0, -1)).filter(function(a, i, all){ return a !== 'outros' && ids.indexOf(a) >= 0 && all.indexOf(a) === i; }).concat(['outros']);
}
/* Os itens na ordem de quem anda pela loja; no mesmo corredor, a ordem em que vieram */
export function inAisles(items, nameOf, store){
  var places = aisleOrder(store);
  return items.toSorted(function(a, b){ return places.indexOf(aisleOf(nameOf(a))) - places.indexOf(aisleOf(nameOf(b))); });
}
