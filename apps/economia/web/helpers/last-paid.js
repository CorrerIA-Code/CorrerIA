/* Quanto se pagou por um item da última vez, e onde. */
import { brl } from "../core/boot.js";
import { norm, todayISO } from "./format.js";
import { MONTH_NAMES } from "./item-wait.js";

var LAST_PAID = {};
export function setLastPaid(prices){ LAST_PAID = {}; Object.keys(prices || {}).forEach(function(n){ LAST_PAID[norm(n)] = prices[n]; }); }
// o preço dito agora, antes de a tela pedir tudo de novo
export function noteLastPaid(name, day, price, store){
  var k = norm(name), before = LAST_PAID[k];
  if (price && !(before && before.dia > day)) LAST_PAID[k] = {dia:day, preco:price, loja:store || ''};
}
export function noteRenamed(stale, name){ if (LAST_PAID[norm(stale)] && !LAST_PAID[norm(name)]) LAST_PAID[norm(name)] = LAST_PAID[norm(stale)]; }
// «3 de janeiro»; de outro ano, com ele
export function dayInWords(iso){
  var p = iso.split('-');
  return Number(p[2]) + ' de ' + MONTH_NAMES[Number(p[1]) - 1].toLowerCase() + (p[0] === todayISO().slice(0, 4) ? '' : ' de ' + p[0]);
}
export function lastPaidTxt(name){
  var x = LAST_PAID[norm(name)];
  return x ? 'Da última vez, ' + brl.format(x.preco) + (x.loja ? ' no ' + x.loja : '') + ', em ' + dayInWords(x.dia) : '';
}
