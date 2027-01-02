/* «Não é este»: o produto que a busca trouxe para um item e a casa disse que não é. A mesma regra do app/services/not_this.py: mudou uma, mude a outra (o
   tests/test_not_this.py compara as duas). */
import { arr } from "../core/boot.js";
import { norm } from "./format.js";
import { wordsOf } from "./same-item.js";

/* {nome, link} do produto de um preço, de um outro tamanho ou de um similar */
export function productOf(v, link){
  var o = v && typeof v === 'object' ? v : {};
  return {nome:String(o.nome || o.obs || o.embalagem || ''), link:String(o.fonte || link || '')};
}
function namesOf(v){
  var o = v && typeof v === 'object' ? v : {}, ns = [o.nome, o.obs, o.embalagem].filter(Boolean).map(norm);
  return ns.length ? ns : [''];
}
function isRefused(refused, id, v, link){
  var names = namesOf(v), url = productOf(v, link).link;
  return refused.some(function(r){
    var rl = String(r.link || ''), same = names.indexOf(norm(r.nome || '')) >= 0, told = wordsOf(r.nome || '').length;
    return r.rede === id && (rl && rl === url || same && (told || !(rl && url))) || same && told > 1;
  });
}
/* O item da busca sem os preços, os outros tamanhos e os similares dos produtos tirados */
export function withoutRefused(item, it){
  var refused = arr(it && it.recusados), links = (item && item.links) || {}; if (!item || !refused.length) return item;
  var stays = function(t){ return !isRefused(refused, t.rede, t); }, out = Object.assign({}, item, {precos:{}});
  Object.keys(item.precos || {}).forEach(function(id){ if (!isRefused(refused, id, item.precos[id], links[id])) out.precos[id] = item.precos[id]; });
  ['tamanhos', 'similares'].forEach(function(k){ if (Array.isArray(item[k])) out[k] = item[k].filter(stays); });
  return out;
}
