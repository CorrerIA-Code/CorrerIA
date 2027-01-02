/* Quanto comprar com a medida: «1,5 kg», «2 dúzias». A mesma leitura do app/services/item_fields.py: mudou uma, mude a outra (o tests/test_item_wait.py compara as duas). */
import { qtyOf } from "./quantity.js";
import { itemOf } from "./price-math.js";

var MUCH = /^(\d+(?:[.,]\d+)?|mei[oa])\s*(kg|quilos?|kilos?|g|gr|gramas?|l|lts?|litros?|ml|m|metros?|duzias?|pacotes?|caixas?|latas?|garrafas?|macos?|pes|pe|cabecas?|bandejas?|potes?|sacos?)(?:\s+e\s+(mei[oa]))?$/;
var UNIT_NAME = {quilo:'kg', quilos:'kg', kilo:'kg', kilos:'kg', gr:'g', grama:'g', gramas:'g', l:'L', lt:'L', lts:'L', litro:'L', litros:'L', metro:'m', metros:'m',
  duzia:'dúzia', duzias:'dúzias', maco:'maço', macos:'maços', pe:'pé', pes:'pés', cabeca:'cabeça', cabecas:'cabeças'};
var TO_BASE = {kg:['kg', 1], g:['kg', 0.001], L:['L', 1], ml:['L', 0.001], m:['m', 1]};

// {txt, q, u}, do jeito que a pessoa escreveu: «meio quilo», «600g»; null sem entender
export function readMuch(said){
  var t = String(said || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim().replace(/\s+/g, ' '), m = t.match(MUCH); if (!m) return null;
  var q = (m[1].indexOf('mei') === 0 ? 0.5 : Number(m[1].replace(',', '.'))) + (m[3] ? 0.5 : 0), u = UNIT_NAME[m[2]] || m[2];
  return q > 0 && q <= 999 ? {txt:String(q).replace('.', ',') + ' ' + u, q:q, u:u} : null;
}
// quantas vezes o preço da loja o item leva: no que é vendido por quilo, o peso; no que vem embalado, quantas embalagens dão para ele
export function priceTimes(it){
  var w = it && it.quanto ? readMuch(it.quanto) : null, to = w && TO_BASE[w.u], b = to && (itemOf(it.produto) || {}).base;
  if (!b || String(b.unidade).toLowerCase() !== to[0].toLowerCase() || !(Number(b.quantidade) > 0)) return qtyOf(it);
  var times = w.q * to[1] / Number(b.quantidade);
  return to[0] === 'kg' && Number(b.quantidade) === 1 ? Math.round(times * 1000) / 1000 : Math.max(1, Math.ceil(times - 0.001));
}
// «1,5 kg» ou «3 ×», na frente do nome; '' com um só
export function amountTxt(it, n){ return it.quanto || (n > 1 ? n + ' ×' : ''); }
export function amountBefore(it, n){ var t = amountTxt(it, n); return t && t + (it.quanto ? ' de ' : ' '); }
export function timesOf(it, es){ return es && (es.q || es.sim) ? 1 : priceTimes(it); }
