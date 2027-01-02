/* O preço que muda com a quantidade: as faixas que a loja publica («a partir de 12 unidades») e as que a casa anotou na loja. A mesma conta do
   app/services/price_tiers.py: mudou uma, mude a outra (o tests/test_price_tiers.py compara as duas). */
import { arr, brl } from "../core/boot.js";
import { daysUntil } from "./format.js";
import { unitWith } from "./own-discount.js";

export var TIER_DAYS = 30;  // a faixa anotada na prateleira é um preço: depois disso, já pode ser outro
/* as faixas que fazem sentido, da menor quantidade à maior */
export function cleanTiers(ts){
  return arr(ts).filter(function(t){ return t && Number.isInteger(t.n) && t.n > 1 && t.n <= 99 && Number(t.preco) > 0; }).map(function(t){ return {n:t.n, preco:Number(t.preco)}; }).sort(function(a, b){ return a.n - b.n; });
}
/* as que a casa anotou para o item nesta loja, enquanto valem */
export function notedTiers(it, id){ return cleanTiers(arr(it && it.faixas).filter(function(t){ return t && t.rede === id && daysUntil(t.em) >= -TIER_DAYS; })); }
export function tiersOf(value, it, id){
  var mine = notedTiers(it, id), found = cleanTiers(value && value.faixas);
  return found.filter(function(t){ return !mine.some(function(m){ return m.n === t.n; }); }).concat(mine).sort(function(a, b){ return a.n - b.n; });
}
/* O que sai da conta de n unidades de um preço (o y do pricesOf, com net, faixas e ofertas): {unit: cada uma sem o frete, cost: todas, deal: o que baixou} */
export function lowestFor(y, n){
  var tier = Math.min.apply(null, [y.net].concat(arr(y.faixas).filter(function(t){ return t.n <= n; }).map(function(t){ return t.preco; }))), fr = y.online ? y.frete || 0 : 0, best = null;
  (arr(y.ofertas).length ? y.ofertas : [{}]).forEach(function(d){
    var unit = unitWith(tier, d), cost = Math.round((Math.round((unit + fr) * 100) / 100 * n - fr * (n - 1)) * 100) / 100;
    cost = Math.max(0.01, Math.round((cost - (d.uma || 0)) * 100) / 100);
    if (!best || cost < best.cost) best = {unit:unit, cost:cost, deal:d};
  });
  return best;
}
/* {mais, cada}: com mais quantas cada uma sai mais barata, só quando as unidades a mais se pagam (a compra não fica mais cara); null sem isso */
export function nextTier(y, n){
  if (!y || y.net == null || !Number.isInteger(n)) return null;
  var now = lowestFor(y, n), t = arr(y.faixas).filter(function(x){ if (x.n <= n) return false; var then = lowestFor(y, x.n); return then.unit < now.unit && then.cost <= now.cost; })[0];
  return t ? {mais:t.n - n, cada:lowestFor(y, t.n).unit} : null;
}
export function nextTierTxt(y, n){ var t = nextTier(y, n); return t ? 'com mais ' + t.mais + ', cada um sai ' + brl.format(t.cada) : ''; }
