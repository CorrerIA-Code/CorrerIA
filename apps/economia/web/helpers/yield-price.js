/* O preço por lavagem, dose, xícara ou metro, segundo a embalagem: o concentrado contra o comum. Quem lê o nome do produto é o servidor (o rende de cada
   preço, do matching/yields.py); a conta é a do services/yield_price.py. */
import { brl } from "../core/boot.js";

var YIELD_PLURALS = {lavagem:'lavagens', dose:'doses', 'xícara':'xícaras', metro:'metros'};
export function eachByYield(price, y){ return Math.floor(price / y[0] * 100 + 0.5) / 100; }
export function yieldUnit(kind){ return {unidade:'un', rotulo:kind, varios:YIELD_PLURALS[kind]}; }
/* «R$ 0,64 por lavagem, segundo a embalagem» */
export function yieldTxt(price, y){ return y ? brl.format(eachByYield(price, y)) + ' por ' + y[1] + ', segundo a embalagem' : ''; }
/* ops: as opções do sizeOptions. {un, linhas: [a opção]} do que diz quanto rende, do mais barato ao mais caro por lavagem; null com menos de duas */
export function byYield(ops){
  var said = ops.filter(function(o){ return o.rende && !o.parecido && !o.pago; }), count = {};
  said.forEach(function(o){ count[o.rende[1]] = (count[o.rende[1]] || 0) + 1; });
  var unit = Object.keys(count).sort().sort(function(a, b){ return count[b] - count[a]; })[0], rows = said.filter(function(o){ return o.rende[1] === unit; });
  return rows.length < 2 ? null : {un:unit, linhas:rows.toSorted(function(a, b){ return a.total / a.rende[0] - b.total / b.rende[0]; })};
}
/* Quando todas as opções dizem quanto rendem, na mesma medida, a comparação dos tamanhos é por ela: cada opção leva o que rende no lugar do tamanho (o real
   fica no qr). null quando não dá */
export function inYields(ops){
  var found = byYield(ops);
  return found && found.linhas.length === ops.length ? {un:yieldUnit(found.un), ops:ops.map(function(o){ return Object.assign({}, o, {q:o.rende[0], qr:o.q}); })} : null;
}
