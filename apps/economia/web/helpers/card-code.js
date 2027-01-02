/* O número de um cartão desenhado como código: o EAN-13, o Code 128 e o QR Code. Tudo aqui dentro, para funcionar sem internet. */
import { validEan } from "../shared/ean-reader.js";
import { qrMatrix } from "./qr-code.js";

var EAN_LEFT = ['0001101', '0011001', '0010011', '0111101', '0100011', '0110001', '0101111', '0111011', '0110111', '0001011'];
var EAN_FIRST = ['LLLLLL', 'LLGLGG', 'LLGGLG', 'LLGGGL', 'LGLLGG', 'LGGLLG', 'LGGGLL', 'LGLGLG', 'LGLGGL', 'LGGLGL'];
function flipped(bits){ return bits.replace(/./g, function(b){ return b === '0' ? '1' : '0'; }); }
function backwards(t){ return t.split('').reverse().join(''); }
/* as barras do EAN-13: «1» é escura */
export function eanBars(n){
  var sides = EAN_FIRST[Number(n[0])], left = '', right = '';
  for (var i = 1; i < 7; i++){ var l = EAN_LEFT[Number(n[i])]; left += sides[i - 1] === 'L' ? l : backwards(flipped(l)); }
  for (i = 7; i < 13; i++) right += flipped(EAN_LEFT[Number(n[i])]);
  return '101' + left + '01010' + right + '101';
}
// a largura das barras e dos vãos de cada valor do Code 128 (ISO/IEC 15417), do 0 ao fim
var WIDTHS = ('212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211'
  + ' 212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 314111'
  + ' 221411 431111 111224 111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 412121'
  + ' 111143 111341 131141 114113 114311 411113 411311 113141 114131 311141 411131 211412 211214 211232 2331112').split(' ');
var TO_DIGITS = 99, START_TEXT = 104, START_DIGITS = 105, STOP = 106;
/* as barras do Code 128: dois algarismos em cada barra quando é só número, letra por letra no resto */
export function code128Bars(t){
  var digits = /^\d{4,}$/.test(t), odd = digits && t.length % 2, values = digits && !odd ? [START_DIGITS] : [START_TEXT], i = 0;
  if (odd){ values.push(t.charCodeAt(0) - 32, TO_DIGITS); i = 1; }
  for (; i < t.length; i += digits ? 2 : 1) values.push(digits ? Number(t.slice(i, i + 2)) : t.charCodeAt(i) - 32);
  values.push(values.reduce(function(s, v, at){ return s + v * (at || 1); }, 0) % 103, STOP);
  return values.map(function(v){ return WIDTHS[v].split('').map(function(w, at){ return (at % 2 ? '0' : '1').repeat(Number(w)); }).join(''); }).join('');
}
export var MAX_CARD = 80;
/* {barras: '101…'} ou {qr: [[true…]]} do número do cartão; null sem número. qr: o cartão que o caixa lê como quadradinho */
export function cardCode(number, qr){
  var t = String(number || '').trim().slice(0, MAX_CARD), tight = t.replace(/[\s-]/g, ''); if (!t) return null;
  if (qr || !/^[\x20-\x7e]+$/.test(t)) return {qr:qrMatrix(t)};
  if (/^\d{13}$/.test(tight) && validEan(tight)) return {barras:eanBars(tight)};
  return {barras:code128Bars(/^[\d\s-]+$/.test(t) ? tight : t)};
}
/* os traços escuros numa linha: [[onde começa, a largura]] */
export function darkRuns(bits){
  var out = [], m, re = /1+/g;
  while ((m = re.exec(bits))) out.push([m.index, m[0].length]);
  return out;
}
