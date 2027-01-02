/* A conta da compra, uma só: para cada item, o que levar, quantos, em qual loja e quanto dá; para a lista, as lojas e o total. A mesma do
   app/services/shopping_account.py, que responde à Conversa, ao CorrerIA e ao sensor: mudou uma, mude a outra (o tests/test_same_bill.py compara as duas). */
import { arr } from "../core/boot.js";
import { priceTimes, amountTxt } from "./how-much.js";
import { G, state } from "../core/state.js";
import { orderCoupon } from "./own-discount.js";
import { timesOf } from "../screens/compare.js";
import { choiceOf, costOf, orderLines, pricesOf, rightOnes, storeMeasure, sumOf } from "./price-math.js";

var FIRST_ONES = 16;  // as lojas que mais aparecem com bom preço; a mais barata de cada item entra sempre, também fora delas
var MAX_SETS = 8000;  // até quantas combinações de lojas a conta olha uma a uma; acima, ela melhora a de uma parada a menos

/* O que levar de um item: n unidades, e p, onde, do mais barato ao mais caro; com uma escolha da pessoa (o es), só ela. y é onde a conta põe o item, e v,
   quanto dá. Vale a quantidade pedida: o pacote que compensa mais é uma sugestão (o pack-offer.js), e não entra na conta. */
export function takeOf(it, prices){
  var all = prices || pricesOf(it.produto, priceTimes(it)), es = choiceOf(it, all), n = timesOf(it, es), p = es ? [es.y] : rightOnes(all), y = p[0] || null;
  return {it:it, n:n, p:p, es:es, y:y, v:y ? costOf(y, n) : 0};
}
/* Onde sai o item e por quanto, na linha da lista resumida */
export function takeTxt(t){
  return [!t.es && storeMeasure(t.it.produto), amountTxt(t.it, t.n), G[t.y.id].nome, t.es && t.es.emb].filter(Boolean).join(' · ');
}

/* A compra nestas lojas: cada item na mais barata delas */
function planIn(items, stops, online, distance){
  var pl = {lojas:{}, online:[], fora:[]}, lines = [];
  items.forEach(function(x){
    var y = x.p.filter(function(o){ return o.online ? online : stops.indexOf(o.id) >= 0; })[0], z = {x:x, y:y};
    if (!y){ pl.fora.push(x); return; }
    lines.push(z);
    if (y.online) pl.online.push(z); else (pl.lojas[y.id] = pl.lojas[y.id] || []).push(z);
  });
  orderLines(lines);
  pl.cupons = orderCoupons(lines);  // {loja: o cupom da compra toda}, já tirados do total
  pl.desconto = Object.keys(pl.cupons).reduce(function(s, id){ return s + pl.cupons[id].vale; }, 0);
  pl.total = Math.round((sumOf(lines) - pl.desconto) * 100) / 100; pl.cobre = lines.length;
  pl.ids = Object.keys(pl.lojas).sort(function(a, b){ return distance(a) - distance(b); });
  pl.dist = pl.ids.reduce(function(s, id){ return s + distance(id); }, 0);
  return pl;
}
function orderCoupons(lines){
  var by = {}, out = {};
  if (!arr(state.cupons_meus).length) return out;
  lines.forEach(function(z){ (by[z.y.id] = by[z.y.id] || []).push(z); });
  Object.keys(by).forEach(function(id){ var c = orderCoupon(id, by[id]); if (c) out[id] = c; });
  return out;
}
/* Primeiro a compra com mais itens; depois, a mais barata, a de menos paradas e a mais perto */
function isBetter(a, b){
  if (!b) return true;
  if (a.cobre !== b.cobre) return a.cobre > b.cobre;
  if (Math.abs(a.total - b.total) > 0.004) return a.total < b.total;
  return a.ids.length !== b.ids.length ? a.ids.length < b.ids.length : a.dist < b.dist;
}
/* As lojas que entram na conta: com muitos mercados por perto, o pet shop que só vende a ração também */
function candidates(items){
  var score = {}, cheapestOnes = {};
  items.forEach(function(x){
    var street = x.p.filter(function(y){ return !y.online; });
    if (street.length) cheapestOnes[street[0].id] = 1;
    street.forEach(function(y){ score[y.id] = (score[y.id] || 0) + street[0].v / y.v; });
  });
  return Object.keys(score).sort(function(a, b){ return score[b] - score[a]; }).filter(function(id, i){ return i < FIRST_ONES || cheapestOnes[id]; });
}
function howManySets(n, k){ var t = 1; for (var i = 0; i < k; i++) t = t * (n - i) / (i + 1); return t; }
/* As combinações de k lojas; quando são demais, a melhor de uma parada a menos com cada outra loja */
function eachSet(ids, k, best, fn){
  if (!k){ fn([]); return; }
  if (k > 1 && howManySets(ids.length, k) > MAX_SETS){
    ids.forEach(function(id){ if (best.ids.indexOf(id) < 0) fn(best.ids.concat([id])); });
    return;
  }
  var c = [];
  (function goes(ini){
    if (c.length === k){ fn(c); return; }
    for (var i = ini; i < ids.length; i++){ c.push(ids[i]); goes(i + 1); c.pop(); }
  })(0);
}
/* [{k: até quantas paradas, pl: a melhor compra com elas}], com os itens que têm preço. via: as lojas em que a pessoa já vai passar entram sempre, e
   primeiro só elas */
export function plansOf(items, stops, online, distance, via){
  var sure = arr(via).filter(function(id){ return items.some(function(x){ return x.p.some(function(y){ return y.id === id; }); }); });
  var ids = candidates(items).filter(function(id){ return sure.indexOf(id) < 0; }), byK = [], best = null;
  for (var k = Math.max(1, sure.length); k <= Math.max(sure.length, Math.min(stops, ids.length + sure.length)); k++){
    eachSet(ids, k - sure.length, best, function(c){ var pl = planIn(items, sure.concat(c), online, distance); if (isBetter(pl, best)) best = pl; });
    if (best && sure.length) best.ids.sort(function(a, b){ return (sure.indexOf(b) >= 0) - (sure.indexOf(a) >= 0) || distance(a) - distance(b); });
    byK.push({k:k, pl:best});
  }
  return byK.length ? byK : [{k:0, pl:planIn(items, [], online, distance)}];
}
/* A recomendada: menos paradas quando a parada a mais economiza pouco */
export function recommended(byK){
  var cover = byK[byK.length - 1].pl.cobre, full = byK.filter(function(r){ return r.pl.cobre === cover; });
  var least = Math.min.apply(null, full.map(function(r){ return r.pl.total; }));
  return full.filter(function(r){ return r.pl.total - least < Math.max(5, Math.min(15, least * 0.03)); })[0];
}
