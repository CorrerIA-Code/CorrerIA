/* Quanto dura a ração: quanto come cada cachorro da casa, pelo porte ou pelos gramas. Vale até a casa ter o ritmo das compras. A mesma conta do
   services/dog_food.py. */
import { arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { careTable } from "./care-tables.js";
import { norm } from "./format.js";

export var DOG_GRAMS = [10, 3000];
var DOG_FOOD = /^rac(?:ao|oes)\b/, NOT_DRY_DOG = /\b(?:gatos?|felin\w*|umidas?|saches?|lata|passaros?|peixes?|aves|coelhos?|hamster|cavalos?|galinhas?|filhotes?)\b/, BAG = /(\d+(?:[.,]\d+)?) ?(kg|quilos?|g|gramas?)\b/i;
export function sizeGrams(size){ var t = careTable('racao'), r = t.portes.filter(function(p){ return p.id === size; })[0]; return r ? Math.floor(t.kcal * Math.pow((r.de + r.ate) / 2, 0.75) / t.densidade + 0.5) : 0; }
/* Quantos gramas comem por dia todos juntos; 0 enquanto falta saber de um */
export function gramsADay(){
  var count = state.perfil.pets.cachorro, each = arr(state.perfil.caes).slice(0, count).map(function(d){ return d.gramas || sizeGrams(d.porte); });
  return count && each.length === count && each.every(Boolean) ? each.reduce(function(a, b){ return a + b; }, 0) : 0;
}
export function isDogFood(name){ var said = norm(name); return DOG_FOOD.test(said) && !NOT_DRY_DOG.test(said); }
/* Quantos dias dura o saco que o nome do item diz; 0 sem saber o tamanho ou quanto comem */
export function bagDays(name, times){
  var m = isDogFood(name) && BAG.exec(String(name)), grams = gramsADay(); if (!m || !grams) return 0;
  return Math.max(1, Math.floor(Number(m[1].replace(',', '.')) * (/^[kq]/i.test(m[2]) ? 1 : 0.001) * 1000 * (times || 1) / grams + 0.5));
}
