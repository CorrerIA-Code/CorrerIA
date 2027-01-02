/* Este nome é aquele item? A regra do app/matching/same_item.py, com as mesmas três respostas: SAME (é), MAYBE (pode ser) e OTHER (não é). Mudou uma, mude a
   outra: o tests/test_same_item.py compara as duas. */
import { norm } from "./format.js";

export var SAME = 'same', MAYBE = 'maybe', OTHER = 'other';

function setOf(t){ return new Set(t.split(' ')); }
// O que liga uma palavra à seguinte, e de que jeito
var LINKS = {de:'de', da:'de', do:'de', das:'de', dos:'de', para:'para', pra:'para', pro:'para', p:'para', com:'com', c:'com', sem:'sem', zero:'sem', em:'em', no:'em', na:'em', e:'e', ou:'e'};
var BLANKS = setOf('a o as os um uma ao por tipo sabor');
// A letra sozinha que diz qual é: a da Vitamina C e a da Fralda P, e não o «c» de «com» nem o «e» que junta
var LETTERED = setOf('vitamina vitaminas vit complexo tipo tamanho tam pilha pilhas'), DIAPERS = setOf('fralda fraldas');
var SLASH = /(^|[^\p{L}\p{N}_])([cps])\/\s*(?=[\p{L}\p{N}_]{2}|[0-9])/giu, SLASH_LINK = {c:' com ', p:' para ', s:' sem '};
var DOSE = /\b(\d+)(?: (\d+))? ?(mg|mcg|ui)\b/g, IN_ONE = /\b\d+ em \d+\b/g;
var MEASURE = /\b(?:x )?\d+(?: \d+)? ?(?:kg|quilos?|kilos?|g|gr|gramas?|ml|l|lts?|litros?|cm|mm|m|metros?|un|und|unid|unidades?|folhas?|pacotes?|pct|caixas?|cx|pares|par|rolos?|saches?|comprimidos?|capsulas?|x)\b/g;
var NUMBER = /\b(?:x )?(\d+[vw]?)\b/g;
// A palavra a mais que faz outro produto: o Leite condensado não é o Leite. A que vem sem «de» e só diz qual deles é (integral, a marca) não está aqui
var CHANGES = setOf('condensado fermentado evaporado vegetal lactea sanitaria oxigenada micelar tonica termica hidratante higienico toalha geriatrica aluminio dental '
  + 'isolante corrida poro doce palha flor solar mascavo motor');
var CHANGING_PAIRS = new Set(['leite po', 'alcool gel']);
// O nome que, sozinho, não diz o que é: Vitamina pode ser a C ou a D; Papel, o higiênico ou o toalha
var VAGUE = setOf('vitamina papel creme pasta massa fita protetor');
// O jeito comum de vender, que é o próprio item: quem escreve Óleo compra o de soja
var USUAL_PAIRS = new Set(['oleo soja', 'farinha trigo', 'sal cozinha', 'acucar cana', 'manteiga sal', 'agua gas']);
var SHAPES = setOf('po grao gel capsula barra tablete pastilha spray creme');
var PLURALS = [['oes', 4, 'ao'], ['aes', 4, 'ao'], ['eis', 5, 'el'], ['ais', 5, 'al'], ['ois', 5, 'ol'], ['uis', 5, 'ul'], ['ns', 4, 'm'], ['eses', 6, 'e'], ['res', 5, 'r'],
  ['zes', 5, 'z'], ['re', 4, 'r'], ['ze', 4, 'z']];

/* A palavra sem o plural, só para comparar: os dois lados passam por aqui */
export function singular(w){
  var p = PLURALS.filter(function(x){ return w.length >= x[1] && w.endsWith(x[0]); })[0];
  if (p) return w.slice(0, -p[0].length) + p[2];
  return w.length > 2 && /s$/.test(w) && (/(?:xis|wis|quis)$/.test(w) || !/[sui]s$/.test(w)) ? w.slice(0, -1) : w;
}
function isCodeLetter(tokens, i){
  return i > 0 && (i === tokens.length - 1 || LETTERED.has(tokens[i - 1]) || tokens[i] === 'p' && DIAPERS.has(tokens[0]));
}
/* {words: a palavra → o que a liga, na ordem; numbers: os números soltos} de um nome, sem a medida */
var PARSED = new Map();
function readName(name){
  name = String(name);
  var kept = PARSED.get(name);
  if (kept) return kept;
  var t = norm(name.replace(SLASH, function(_, before, letter){ return before + SLASH_LINK[letter.toLowerCase()]; })).replace(/(\d)x(?=\d)/g, '$1 x ')
    .replace(DOSE, function(_, whole, rest, unit){ return whole + (!rest || rest.length === 3 ? '' : '_') + (rest || '') + unit; }).replace(IN_ONE, ' ').replace(MEASURE, ' ');
  var numbers = new Set(), words = new Map(), link = '';
  var tokens = t.replace(NUMBER, function(_, n){ numbers.add(n); return ' '; }).split(/\s+/).filter(Boolean);
  tokens.forEach(function(w, i){
    var last = i === tokens.length - 1;
    if ((LINKS[w] || BLANKS.has(w)) && !(w.length === 1 && isCodeLetter(tokens, i)) && (w !== 'zero' || !last)){ link = LINKS[w] || link; return; }
    if (w === 'n' && !last) return;
    var k = (link === 'sem' ? '!' : '') + singular(w);
    if (!words.has(k)) words.set(k, link);
    link = '';
  });
  if (PARSED.size >= 8192) PARSED.clear();
  kept = {words:words, numbers:numbers};
  PARSED.set(name, kept);
  return kept;
}
export function wordsOf(name){ return Array.from(readName(name).words.keys()); }
function isInside(a, b){ return Array.from(a.keys()).every(function(w){ return b.has(w); }); }
function isChangedBy(short, longOne){
  var head = short.keys().next().value;
  return Array.from(longOne).some(function(x){
    var w = x[0], link = x[1], pair = head + ' ' + w;
    if (short.has(w) || link === 'sem') return false;
    if (USUAL_PAIRS.has(pair) || link === 'em' && SHAPES.has(w) && !CHANGING_PAIRS.has(pair)) return false;
    return !!link || CHANGES.has(w) || CHANGING_PAIRS.has(pair) || VAGUE.has(head) && short.size === 1;
  });
}
// «1L» e «1 L» são iguais; «7,5» e «75», não
function joined(name){ return norm(name).replace(/(\d) (?=\d)/g, '$1_').replace(/ /g, ''); }
/* SAME, MAYBE ou OTHER. O nome mais curto que só diz menos é o mesmo item (Leite e Leite integral 1 L); quando o que o outro diz a mais muda o produto (Leite
   de coco), pode ser; quando os dois dizem coisas diferentes (Vitamina C e Vitamina D), não é. O tamanho não conta. */
export function compareNames(a, b){
  if (joined(a) && joined(a) === joined(b)) return SAME;
  var ra = readName(a), rb = readName(b), wa = ra.words, wb = rb.words;
  if (!wa.size || !wb.size) return OTHER;
  var inA = isInside(wb, wa), inB = isInside(wa, wb);
  if (wa.keys().next().value !== wb.keys().next().value) return inA && inB ? MAYBE : OTHER;
  if (!inA && !inB) return OTHER;
  var isShort = wa.size <= wb.size, na = ra.numbers, nb = rb.numbers;
  var otherNumber = na.size && nb.size && !(na.size === nb.size && isInside(na, nb));
  return isChangedBy(isShort ? wa : wb, isShort ? wb : wa) || otherNumber ? MAYBE : SAME;
}
/* Qual dos nomes é este item, só com certeza; null sem nenhum. Entre vários: o igual, o que tem todas as palavras dele e o que diz menos coisas a mais */
export function closestName(name, names){
  var mine = wordsOf(name), best = null;
  names.forEach(function(n){
    if (compareNames(name, n) !== SAME) return;
    var theirs = wordsOf(n), has = mine.every(function(w){ return theirs.indexOf(w) >= 0; });
    var distance = (joined(name) === joined(n) ? 0 : 1e6) + (has ? 0 : 1000) + Math.abs(theirs.length - mine.length);
    if (!best || distance < best[0]) best = [distance, n];
  });
  return best ? best[1] : null;
}
/* O nome que pode já ser este, para perguntar: o que é ou, sem ele, o primeiro que pode ser */
export function resemblingName(name, names){
  return closestName(name, names) || names.filter(function(n){ return compareNames(name, n) === MAYBE; })[0] || null;
}
