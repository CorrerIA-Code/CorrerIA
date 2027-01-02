/* Onde costuma sair mais barato: a loja que mais vezes teve o menor preço do dia, nos últimos três meses. A mesma conta do services/usual_store.py. */
import { arr } from "../core/boot.js";
import { G, state } from "../core/state.js";
import { isTracking } from "../core/save.js";
import { DAY_PRICES } from "../screens/list-item.js";
import { activeCategory } from "./offers.js";
import { daysUntil, norm } from "./format.js";
import { notBoughtAt } from "./store-parts.js";

var USUAL_DAYS = 90, USUAL_MINIMUM = 4, USUAL_LIST_MINIMUM = 10;
function winners(product){ return arr(DAY_PRICES[norm(product)]).filter(function(y){ return y && y[2] && daysUntil(y[0]) >= -USUAL_DAYS; }).map(function(y){ return y[2]; }); }
function mostWins(won){
  var by = {}; won.forEach(function(s){ by[s] = (by[s] || 0) + 1; });
  return Object.keys(by).map(function(s){ return {loja:s, vezes:by[s], de:won.length}; }).sort(function(a, b){ return b.vezes - a.vezes; });
}
/* {loja, vezes, de}: a loja com mais da metade dos dias; null sem uma assim ou com poucos dias guardados */
export function usualOf(product){ var won = winners(product), top = mostWins(won)[0]; return won.length >= USUAL_MINIMUM && top.vezes * 2 > won.length ? top : null; }
/* A mesma conta na lista inteira: a loja que mais ganhou, sem empate */
export function usualOfList(){
  var won = [].concat.apply([], state.lista.map(function(it){ return winners(it.produto); })), top = mostWins(won);
  return won.length < USUAL_LIST_MINIMUM || (top[1] && top[1].vezes === top[0].vezes) ? null : top[0];
}
export function usualTxt(u){ return 'Nos últimos três meses, costuma sair mais barato no ' + u.loja + ': em ' + u.vezes + ' de ' + u.de + ' vezes.'; }
/* A loja da rua, entre as acompanhadas, com este nome */
export function streetStore(name){ var k = norm(name); return Object.keys(G).filter(function(id){ return G[id].cat !== 'online' && norm(G[id].nome) === k && activeCategory(id) && isTracking(id); })[0] || ''; }
/* {loja: [{x: o item, u: o costume}]}: o item sem preço nenhum vai para a loja em que costuma sair mais barato, se ela já é uma parada ou se cabe mais uma.
   A mesma do _usual_stops do servidor */
export function usualStops(unpriced, ids, stops, canGo){
  var there = {}, at = ids.slice();
  unpriced.forEach(function(x){
    var u = usualOf(x.it.produto), id = u && streetStore(u.loja);
    if (!id || notBoughtAt(id, x.it.produto)) return;
    if (at.indexOf(id) < 0 && at.length < stops && canGo(id)) at.push(id);
    if (at.indexOf(id) >= 0) (there[id] = there[id] || []).push({x:x, u:u});
  });
  return there;
}
