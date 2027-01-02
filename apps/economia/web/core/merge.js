/* Juntar o que mudou aqui com o que mudou em outro aparelho. */
import { byName, positionOf } from "../helpers/find-item.js";
import { norm, todayISO } from "../helpers/format.js";
import { arr } from "./boot.js";
// O item que um tirou da lista e o outro só comprou continua fora: a compra vai para o Histórico dele, e o item não volta sozinho
export var PURCHASE_FIELDS = ['compras', 'levou'];
export function backup(o){ return JSON.parse(JSON.stringify(o)); }
export function has(o, k){ return Object.prototype.hasOwnProperty.call(o, k); }
export function isEqual(a, b){
  if (a === b) return true;
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Array.isArray(a) !== Array.isArray(b)) return false;
  var ka = Object.keys(a);
  return ka.length === Object.keys(b).length && ka.every(function(k){ return has(b, k) && isEqual(a[k], b[k]); });
}
// o que não se junta por partes: a loja escolhida do item, a lista do Roteiro (uma só), o desconto, a carteirinha e o telefone de cada loja
var MERGE_WHOLE = /(^|\.)escolha$|^roteiro\.(listas|carro)$|^descontos\.[^.]+$|^lojas\.(cartoes|contato)\.[^.]+$/;
export function mergeThree(base, myOne, theirs, where){
  where = where || '';
  if (isEqual(myOne, base)) return theirs;
  if (isEqual(theirs, base) || isEqual(myOne, theirs) || MERGE_WHOLE.test(where)) return myOne;
  if (Array.isArray(myOne) && Array.isArray(theirs)) return mergeList(arr(base), myOne, theirs, where);
  if (!myOne || !theirs || typeof myOne !== 'object' || typeof theirs !== 'object' || Array.isArray(myOne) || Array.isArray(theirs)) return myOne;
  return mergeKeys(base && typeof base === 'object' && !Array.isArray(base) ? base : {}, myOne, theirs, where);
}
// cada chave: mudada só por um, fica a dele; tirada por um e intacta no outro, sai; mudada pelos dois, junta (e, no valor, fica o meu)
export function mergeKey(b, m, d, k, where){
  if (has(m, k) && has(d, k)) return mergeThree(b[k], m[k], d[k], where);
  var o = has(m, k) ? m : d;
  return has(b, k) && isEqual(o[k], b[k]) ? undefined : o[k];
}
export function mergeKeys(b, m, d, where){
  var o = {};
  Object.keys(d).concat(Object.keys(m)).forEach(function(k){
    if (has(o, k)) return;
    var v = mergeKey(b, m, d, k, where ? where + '.' + k : k);
    if (v !== undefined) o[k] = v;
  });
  return where === 'reposicao' ? latestCount(o, m, d) : o;
}
// A Reposição recomeçada nos dois lados conta da compra mais nova, e não da que chegou por último: a marcada sem sinal é mais antiga
export function latestCount(o, m, d){
  if (!m.desde || !d.desde || m.desde === d.desde || o.desde !== m.desde || m.desde > d.desde) return o;
  o.desde = d.desde;
  if (d.vezes) o.vezes = d.vezes; else delete o.vezes;
  return o;
}
export function listKeys(l){  // cada coisa da lista pela chave dela: o id, o produto, o nome (com a categoria) ou o próprio valor
  var o = {}, ks = [];
  l.forEach(function(x){
    var ob = x && typeof x === 'object', n = ob ? x.produto || x.nome : '', k = !ob ? 'v:' + JSON.stringify(x)
      : x.id ? 'i:' + x.id : n ? 'n:' + (norm(n) || String(n).toLowerCase()) + '|' + (x.categoria || '') : 'o:' + JSON.stringify(x), i = 1, k0 = k;
    while (has(o, k)) k = k0 + '#' + (++i);
    o[k] = x; ks.push(k);
  });
  return {o:o, ks:ks};
}
export function mergeList(base, myOne, theirs, where){
  var B = listKeys(base), M = listKeys(myOne), D3 = listKeys(theirs), v = {}, exit = [];
  M.ks.concat(D3.ks).forEach(function(k){ if (!has(v, k)) v[k] = mergeKey(B.o, M.o, D3.o, k, where); });
  var inThree = function(l){ return l.filter(function(k){ return has(B.o, k) && has(M.o, k) && has(D3.o, k); }).join('\n'); };
  var guide = inThree(M.ks) !== inThree(B.ks) ? M : D3, other = guide === M ? D3 : M;  // a ordem é a minha se fui eu que a mudei
  guide.ks.forEach(function(k){ if (v[k] !== undefined) exit.push(k); });
  other.ks.forEach(function(k, i){  // o que só o outro tem entra logo depois de quem vinha antes dele
    if (has(guide.o, k) || v[k] === undefined) return;
    var j = i - 1; while (j >= 0 && exit.indexOf(other.ks[j]) < 0) j--;
    exit.splice(j < 0 ? 0 : exit.indexOf(other.ks[j]) + 1, 0, k);
  });
  return exit.map(function(k){ return v[k]; });
}
export function settleRemoved(base, sides, merged){
  arr(base && base.lista).forEach(function(stale){
    var k = stale.produto, kept = sides.filter(function(s){ return byName(s.lista, k); });
    if (kept.length !== 1) return;
    var item = byName(kept[0].lista, k), rest = function(x){ var o = Object.assign({}, x); PURCHASE_FIELDS.forEach(function(f){ delete o[f]; }); return o; };
    if (!isEqual(rest(item), rest(stale))) return;
    var i = positionOf(merged.lista, k); if (i < 0) return;
    merged.lista.splice(i, 1);
    var h = byName(merged.historico, k);
    if (!h){ h = Object.assign({}, item, {saiu:todayISO()}); delete h.listas; delete h.desde; merged.historico.push(h); return; }
    h.compras = arr(h.compras).concat(arr(item.compras).filter(function(d){ return arr(h.compras).indexOf(d) < 0; })).sort();
    if (item.levou) h.levou = Object.assign({}, item.levou, h.levou);
  });
  return merged;
}
