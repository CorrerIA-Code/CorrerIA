/* Quanto se pagou por um item da última vez, e onde; e o último preço pago em cada loja, que vale como o dela quando a busca não a trouxe (a mesma conta do
   services/paid_here.py). */
import { arr, brl } from "../core/boot.js";
import { daysUntil, norm, todayISO } from "./format.js";
import { MONTH_NAMES } from "./item-wait.js";

var LAST_PAID = {};
export function setLastPaid(prices){ LAST_PAID = {}; Object.keys(prices || {}).forEach(function(n){ LAST_PAID[norm(n)] = prices[n]; }); }
// o preço dito agora, antes de a tela pedir tudo de novo
export function noteLastPaid(name, day, price, store){
  var k = norm(name), before = LAST_PAID[k]; if (!price) return;
  var others = arr(before && before.lojas), same = others.filter(function(p){ return norm(p.loja) === norm(store); })[0];
  var stores = !store || (same && same.dia > day) ? others : [{dia:day, preco:price, loja:store}].concat(others.filter(function(p){ return p !== same; }));
  LAST_PAID[k] = Object.assign(before && before.dia > day ? before : {dia:day, preco:price, loja:store || ''}, {lojas:stores});
}
var COUNTS_DAYS = 30, SHOWN_DAYS = 365;
/* [{dia, preco, loja, velho}] do item; fora a compra em que a embalagem foi outra, que o preço não é o do tamanho de sempre */
export function paidByStore(it){
  var taken = it.levou || {};
  return arr((LAST_PAID[norm(it.produto)] || {}).lojas).filter(function(p){ return daysUntil(p.dia) >= -SHOWN_DAYS && !(taken[p.dia] && taken[p.dia].x); })
    .map(function(p){ return Object.assign({velho:daysUntil(p.dia) < -COUNTS_DAYS}, p); });
}
export function noteRenamed(stale, name){ if (LAST_PAID[norm(stale)] && !LAST_PAID[norm(name)]) LAST_PAID[norm(name)] = LAST_PAID[norm(stale)]; }
export function paidOnTxt(iso){ return 'você pagou, em ' + dayInWords(iso); }
// «3 de janeiro»; de outro ano, com ele
export function dayInWords(iso){
  var p = iso.split('-');
  return Number(p[2]) + ' de ' + MONTH_NAMES[Number(p[1]) - 1].toLowerCase() + (p[0] === todayISO().slice(0, 4) ? '' : ' de ' + p[0]);
}
export function lastPaidTxt(name){
  var x = LAST_PAID[norm(name)];
  return x ? 'Da última vez, ' + brl.format(x.preco) + (x.loja ? ' no ' + x.loja : '') + ', em ' + dayInWords(x.dia) : '';
}
