/* Qual dos dois sai mais em conta: o preço e o tamanho do que está na prateleira, sem busca, sem internet e sem IA. A mesma conta do services/shelf_price.py. */
import { brl } from "../core/boot.js";

export var SHELF_MOST = 3, SHELF_UNITS = [['g', 'g', 'kg', 0.001], ['kg', 'kg', 'kg', 1], ['ml', 'ml', 'L', 0.001], ['L', 'L', 'L', 1], ['un', 'un.', 'un', 1], ['m', 'm', 'm', 1]];
var WHICH = ['O primeiro', 'O segundo', 'O terceiro'], PER = {kg:'o quilo', L:'o litro', m:'o metro', un:'cada um'};
/* [o nome, quantos levar, quantos se pagam] */
export var SHELF_DEALS = [['Sem promoção', 1, 1], ['Leve 2, pague 1', 2, 1], ['Leve 3, pague 2', 3, 2], ['Leve 4, pague 3', 4, 3], ['Leve 5, pague 4', 5, 4], ['Leve 6, pague 5', 6, 5], ['A 2ª pela metade', 2, 1.5], ['A 2ª com 30% de desconto', 2, 1.7], ['A 2ª com 70% de desconto', 2, 1.3]];
function toCents(v){ return Math.floor(v * 100 + 1e-7 + 0.5) / 100; }  // 17,90 por 0,8 kg dá 22,374999…
export function shelfSize(q, unit){ var u = SHELF_UNITS.filter(function(x){ return x[0] === unit; })[0]; return q > 0 && u ? [Math.round(q * u[3] * 10000) / 10000, u[2]] : null; }
/* options: [{preco, tamanho: [quantidade, unidade], leve, pague}] → {linhas, melhor, menos}; null quando falta um número ou as medidas não se comparam */
export function compareShelf(options){
  if (options.length < 2 || options.some(function(o){ return !(o.preco > 0) || !o.tamanho; })) return null;
  var rows = options.map(function(o){ var has = o.tamanho[0] * o.leve, total = o.preco * o.pague; return {cada:total / has, un:o.tamanho[1], levar:o.leve, total:toCents(total), tem:has}; });
  if (rows.some(function(r){ return r.un !== rows[0].un; })) return null;
  var best = 0; rows.forEach(function(r, i){ if (r.cada < rows[best].cada) best = i; });
  var tie = rows.filter(function(r){ return Math.abs(r.cada - rows[best].cada) <= rows[best].cada * 0.001; }).length > 1;
  return {linhas:rows, melhor:tie ? null : best, menos:rows.map(function(r){ return toCents((r.cada - rows[best].cada) * rows[best].tem); })};
}
export function shelfTxt(found){
  var rows = found.linhas, best = found.melhor, each = function(r){ return brl.format(toCents(r.cada)); };
  if (best == null) return ['Dá no mesmo: ' + each(rows.toSorted(function(a, b){ return a.cada - b.cada; })[0]) + ' ' + PER[rows[0].un] + '.', ''];
  return [WHICH[best] + ' sai mais barato' + (rows[best].levar > 1 ? ', levando ' + rows[best].levar + ' por ' + brl.format(rows[best].total) : '') + ': ' + each(rows[best]) + ' ' + PER[rows[best].un] + '.',
    rows.map(function(r, i){ return i === best ? '' : WHICH[i] + ' sai ' + each(r) + ': pela mesma quantidade, ' + brl.format(found.menos[i]) + ' a mais.'; }).filter(Boolean).join(' ')];
}
