/* O desconto que é desta casa: o de um produto só (o do laboratório, o de quem assina a ração) e o cupom guardado. Diz como cada um muda o preço. A mesma leitura
   do app/services/own_discount.py: mudou uma, mude a outra (o tests/test_own_discount.py compara as duas). */
import { arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { daysUntil } from "./format.js";
import { compareNames, SAME, wordsOf } from "./same-item.js";

var MAX_PCT = 95, MAX_OFF = 9999, NUM = '(\\d[\\d.]*(?:,\\d{1,2})?)';
// a compra mínima: «acima de R$ 150», «em compras de R$ 100»
var LEAST = '(?:(?:(?:em|nas?|nos?) )?(?:compras?|pedidos?) (?:acima |a partir |minim[oa]s? )?de|acima de|a partir de|minim[oa](?: de)?:?) ?(?:r\\$ ?' + NUM + '|' + NUM + ' reais)';
// o que não dá para calcular: o cupom só é lembrado
var UNCLEAR = /(?:^|[^a-z0-9_])(?:(?:ate|cashback|leve|pague|frete|brinde|pontos|gratis|gratuit[oa]|metade|selecionad[oa]s?|participantes?|segund[oa]|2[aª]|pix|boleto|cartao|credito|debito|r\$ ?[\d.,]+ cada|por r\$))(?![a-z0-9_])/;
var UNCLEAR_RULE = /(?:^|[^a-z0-9_])(?:leve|pague|segund[oa] unidade|a partir de \d+ ?(?:un|unid|unidades?|itens|produtos)|selecionad[oa]s?|participantes?)(?![a-z0-9_])/;
var BEFORE = /^(?:cupom|desconto|vale|ganhe|de|com|um|seu|meu|off)(?= |$) ?/, AFTER = /^(?:de )?(?:desconto|desc\.?|off)?(?: |$)/, ON = /^(?:em|no|na|nos|nas|para|sobre) (.+)$/;
var WHOLE = new RegExp('^(?:(?:tod[oa]s?|qualquer|[oa]s?|su[oa]s?|primeir[oa]|proxim[oa]|cada) )*(?:compras?|pedidos?|loja|site|app|aplicativo|produtos?|itens|item|carrinho|tudo)'
  + '(?: (?:no|do|da|na|pelo|pela) (?:app|aplicativo|site|loja))?$');
var WHERE = / (?:no|na|pelo|pela|do|da) (?:app|aplicativo|site|loja|primeira compra|primeiro pedido|proxima compra)$/;

// sem acento e em minúsculas, com um espaço só: o que a pessoa escreveu num cupom ou na condição de uma oferta
export function plainText(t){ return String(t || '').normalize('NFD').replace(/\p{Mn}/gu, '').toLowerCase().trim().replace(/\s+/g, ' '); }
export function moneyOf(t){
  t = String(t == null ? '' : t).replace(/[^\d.,]/g, '').replace(/[.,]+$/, '');
  if (t.indexOf(',') >= 0 || /^[1-9]\d{0,2}(?:\.\d{3})+$/.test(t)) t = t.replace(/\./g, '').replace(',', '.');
  var n = Math.round(Number(t) * 100) / 100;
  return n > 0 ? n : 0;
}
function amountOf(m){ return moneyOf(m.slice(1).filter(Boolean)[0]); }
function trimmed(t, marks){ while (t && marks.indexOf(t[0]) >= 0) t = t.slice(1); while (t && marks.indexOf(t[t.length - 1]) >= 0) t = t.slice(0, -1); return t; }
function productsOf(said){
  return said.split(/[,;/]| ou /).map(function(p){ return trimmed(p, ' .:-').replace(WHERE, ''); }).filter(function(p){ return p && !WHOLE.test(p); });
}
var COUPONS_READ = new Map();
/* {pct ou valor, minimo, produtos} do que o cupom diz; produtos vazio: a compra toda. null quando não dá para calcular */
export function readCoupon(c){
  var k = [c.beneficio, c.condicao, c.produto].join('\n'), kept = COUPONS_READ.get(k);
  if (kept === undefined){ if (COUPONS_READ.size > 500) COUPONS_READ.clear(); COUPONS_READ.set(k, kept = readsCoupon(c)); }
  return kept;
}
function readsCoupon(c){
  var said = plainText(c.beneficio), rule = plainText(c.condicao), least = said.match(new RegExp(LEAST)) || rule.match(new RegExp(LEAST));
  said = said.replace(new RegExp(LEAST, 'g'), ' ').trim().replace(/\s+/g, ' ');
  if (UNCLEAR.test(said) || UNCLEAR_RULE.test(rule)) return null;
  var pcts = Array.from(said.matchAll(/(\d{1,2}(?:[.,]\d+)?) ?%/g)), offs = Array.from(said.matchAll(new RegExp('r\\$ ?' + NUM + '|' + NUM + ' reais', 'g')));
  if (pcts.length + offs.length !== 1) return null;
  var off = (pcts.length ? pcts : offs)[0], amount = amountOf(Array.from(off));
  if (!amount || pcts.length && amount > MAX_PCT) return null;
  var before = said.slice(0, off.index).trim(), after = said.slice(off.index + off[0].length).trim();
  while (BEFORE.test(before)) before = before.replace(BEFORE, '');
  before = before.replace(/(?:^| )(?:com|de|desconto)$|[:-]$/g, '').trim();
  after = trimmed(after.replace(AFTER, ''), ' .,:-');
  var on = after.match(ON);
  if (after && !on) return null;
  var out = {minimo:least ? amountOf(Array.from(least)) : 0, produtos:productsOf(plainText(c.produto) || (on ? on[1] : before))};
  out[pcts.length ? 'pct' : 'valor'] = amount;
  return out;
}
/* Vale hoje: não venceu, e ninguém disse que já usou */
export function couponValid(c){ return !!(c && c.rede && c.beneficio) && !c.usado && (!c.valido_ate || daysUntil(c.valido_ate) >= 0); }
/* O cupom destes produtos vale para o item? Só com certeza, e quando o que ele diz está no nome do item ou no do produto da loja */
function isCouponFor(products, name, there){
  var said = wordsOf(name).concat(wordsOf(there || ''));
  return products.some(function(p){ return compareNames(p, name) === SAME && wordsOf(p).every(function(w){ return said.indexOf(w) >= 0; }); });
}
/* O desconto da casa neste item e nesta loja: {pct ou valor}, ou null */
function itemDiscount(it, id){
  var d = it && it.desconto; if (!d || d.rede && d.rede !== id) return null;
  return d.pct > 0 && d.pct <= MAX_PCT ? {pct:d.pct} : d.valor > 0 && d.valor <= MAX_OFF ? {valor:d.valor} : null;
}
export function pctOff(v, pct){ return Math.round(Math.round(v * 100) * (10000 - Math.round(pct * 100)) / 10000) / 100; }
/* O preço de uma unidade com o desconto: a porcentagem, ou os reais a menos em cada uma */
export function unitWith(v, deal){ return deal.pct ? pctOff(v, deal.pct) : deal.valor ? Math.max(0.01, Math.round((v - deal.valor) * 100) / 100) : v; }
export function couponsAt(id){ return arr(state.cupons_meus).filter(function(c){ return c.rede === id && couponValid(c); }); }
/* O que pode baixar o preço do item nesta loja: o desconto dele e os cupons. Nunca se somam: a conta fica com o que dá menos */
export function dealsFor(it, name, id, there){
  var mine = itemDiscount(it, id), out = mine ? [Object.assign({de:'desconto'}, mine)] : [];
  couponsAt(id).forEach(function(c){
    var r = readCoupon(c);
    if (r && !r.minimo && (r.produtos.length ? isCouponFor(r.produtos, name, there) : r.pct)) out.push(r.pct ? {de:'cupom', pct:r.pct} : {de:'cupom', uma:r.valor});
  });
  return out;
}
/* Uma linha do Roteiro ({x, y, v}) como a conta do cupom a lê; o frete não conta para o valor mínimo */
function goodsOf(z){ return {name:z.x.it.produto, there:z.y.la || z.y.obs || '', v:Math.round((z.v - (z.noFrete || !z.y.online ? 0 : z.y.frete || 0)) * 100) / 100, taken:z.y.meu === 'cupom'}; }
/* O cupom que vale na compra toda desta loja: {cupom, vale, falta}: quanto tira, ou quanto falta para a compra alcançar; null sem nenhum */
export function orderCoupon(id, lines){
  var own = couponsAt(id); if (!own.length) return null;
  var ls = lines.map(goodsOf), cent = function(v){ return Math.round(v * 100) / 100; }, goods = cent(ls.reduce(function(s, l){ return s + l.v; }, 0)), best = null;
  own.forEach(function(c){
    var r = readCoupon(c); if (!r || !r.minimo && (r.produtos.length || r.pct)) return;
    var reach = cent(ls.reduce(function(s, l){ return s + (!l.taken && (!r.produtos.length || isCouponFor(r.produtos, l.name, l.there)) ? l.v : 0); }, 0)); if (!reach) return;
    var missing = Math.max(0, cent(r.minimo - goods)), off = missing ? 0 : Math.min(reach, r.pct ? cent(reach - pctOff(reach, r.pct)) : r.valor);
    if (!best || off > best.vale || off === best.vale && missing < best.falta) best = {cupom:c, vale:off, falta:missing};
  });
  return best;
}
/* Os cupons desta loja que não dá para calcular e servem para esta compra */
export function couponsToRemember(id, lines){
  return couponsAt(id).filter(function(c){ return !readCoupon(c) && (!c.produto || lines.some(function(z){ var l = goodsOf(z); return isCouponFor([c.produto], l.name, l.there); })); });
}
