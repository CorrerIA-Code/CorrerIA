/* Como se vai às compras: até onde dá para ir e quanto pesa. A mesma conta do app/services/travel.py: mudou uma, mude a outra (o tests/test_travel.py
   compara as duas). */
import { chosenTimes } from "./pace.js";
import { itemOf } from "./price-math.js";

// [a chave, o nome, até quantos km, a partir de quantos quilos a entrega ajuda, o travelmode do Maps]
export var WAYS = [['pe', 'A pé', 1.5, 8, 'walking'], ['bici', 'De bicicleta', 4, 8, 'bicycling'], ['onibus', 'De ônibus', 6, 10, 'transit'], ['carro', 'De carro', 0, 0, 'driving']];
export function wayOf(k){ return WAYS.filter(function(w){ return w[0] === k; })[0] || WAYS[3]; }
var HEAVY = 3, TO_KILOS = {kg:1, g:0.001, l:1, ml:0.001};
// as lojas que ficam: as que dá para ir e, sem nenhuma, a mais perto. distances: {loja: km}
export function within(distances, way){
  var ids = Object.keys(distances), reach = wayOf(way)[2]; if (!reach || !ids.length) return ids;
  var near = ids.filter(function(id){ return distances[id] <= reach; });
  return near.length ? near : [ids.toSorted(function(a, b){ return distances[a] - distances[b]; })[0]];
}
export function reaches(km, way){ var reach = wayOf(way)[2]; return !reach || km <= reach; }
// os quilos do que se leva deste item (o litro conta como um quilo); 0 no que não diz o tamanho
export function kilosOf(x){
  var b = (itemOf(x.it.produto) || {}).base || {}, each = TO_KILOS[String(b.unidade || '').toLowerCase()] * Number(b.quantidade);
  return each > 0 ? each * chosenTimes(x.it) * x.n : 0;
}
// «São uns 14 quilos. Arroz Vale 5 kg e Água 5 L vão melhor na entrega.»; '' de carro ou com pouco peso
export function weightTxt(items, way){
  var w = wayOf(way), all = items.map(function(x){ return [x.it.produto, kilosOf(x)]; }), sum = all.reduce(function(s, x){ return s + x[1]; }, 0);
  if (!w[3] || sum < 1) return '';
  var big = sum < w[3] ? [] : all.filter(function(x){ return x[1] >= HEAVY; }).sort(function(a, b){ return b[1] - a[1]; }).slice(0, 3).map(function(x){ return x[0]; });
  return 'São uns ' + Math.round(sum) + (Math.round(sum) === 1 ? ' quilo.' : ' quilos.') + (big.length ? ' ' + (big.length > 1 ? big.slice(0, -1).join(', ') + ' e ' : '') + big[big.length - 1] + (big.length > 1 ? ' vão' : ' vai') + ' melhor na entrega.' : '');
}
