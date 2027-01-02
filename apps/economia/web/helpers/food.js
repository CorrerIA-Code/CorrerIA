/* O que cada pessoa da casa não pode comer, como fica gravado. */
import { arr } from "../core/boot.js";
import { cuts } from "./format.js";
// Os ids são os do food_rules.py e da tabela de alergias, que o CronologIA também lê
export var FOODS = [['leite', 'Leite'], ['lactose', 'Lactose'], ['gluten', 'Glúten'], ['ovo', 'Ovo'], ['amendoim', 'Amendoim'], ['castanhas', 'Castanhas'], ['soja', 'Soja'], ['peixe', 'Peixe'], ['mar', 'Frutos do mar'],
  ['gergelim', 'Gergelim'], ['vegetariano', 'Carne'], ['acucar', 'Açúcar'], ['sal', 'Sal'], ['gordura', 'Gordura']];
export function readPeople(c){
  var ids = FOODS.map(function(f){ return f[0]; }), only = function(l){ return ids.filter(function(k){ return arr(l).indexOf(k) >= 0; }); };
  if (!Array.isArray(c.comida)){
    var old = only(arr((c.perfil || {}).restricoes).filter(function(k){ return ['lactose', 'gluten', 'vegetariano', 'acucar'].indexOf(k) >= 0; }));
    return old.length ? [{nome:'', nao_pode:old, evita:[], outras:[]}] : [];
  }
  return c.comida.filter(function(p){ return p && typeof p === 'object'; }).map(function(p){
    var cannot = only(p.nao_pode);
    return {nome:cuts(String(p.nome || '').trim(), 40), nao_pode:cannot, evita:only(p.evita).filter(function(k){ return cannot.indexOf(k) < 0; }),
      outras:arr(p.outras).filter(function(o){ return typeof o === 'string' && o.trim().length > 2; }).map(function(o){ return o.trim(); })};
  }).filter(function(p){ return p.nao_pode.length || p.evita.length || p.outras.length; });
}
