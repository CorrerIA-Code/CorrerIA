/* A Reposição no ritmo da casa: depois de três compras, o A cada vira o tempo que o item dura de verdade. A mesma conta do services/restock_rhythm.py. */
import { consOf, repFromName } from "../helpers/restock-days.js";
import { takenOn } from "../helpers/pace.js";
import { RESTOCK_UNIT } from "../components/custom-field.js";
import { arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { byName } from "../helpers/find-item.js";
import { norm, utc } from "../helpers/format.js";

var MIN_PURCHASES = 3, LAST_PURCHASES = 6;
/* De quantos em quantos dias o item acaba de verdade: o valor do meio dos últimos intervalos, cada um dividido pelo que a compra levou. 0 com poucas compras */
export function measuredDays(it){
  var days = arr(it && it.compras).filter(function(d, i, a){ return a.indexOf(d) === i; }).toSorted().slice(-LAST_PURCHASES);
  if (days.length < MIN_PURCHASES) return 0;
  var each = days.slice(1).map(function(d, i){ return (utc(d) - utc(days[i])) / 86400000 / takenOn(it, days[i]); }).sort(function(a, b){ return a - b; });
  var m = Math.floor(each.length / 2), v = each.length % 2 ? each[m] : (each[m - 1] + each[m]) / 2;
  return Math.min(365, Math.max(1, Math.round(v)));
}
// o item da lista ou do Histórico que é esta reposição: o ligado a ela, o de nome igual ou o parecido com mais compras
export function itemOfRestock(r){
  var known = state.lista.concat(state.historico), by = function(name){ return norm(name) && (byName(state.lista, name) || byName(state.historico, name)); };
  return by(r.item || '') || by(r.nome)
    || known.filter(function(x){ return repFromName(x.produto, consOf(x.produto)) === r; }).sort(function(a, b){ return arr(b.compras).length - arr(a.compras).length; })[0] || null;
}
export function houseRhythm(r){
  var d = r.ritmo ? measuredDays(itemOfRestock(r)) : 0;
  if (!d) return false;
  r.cada = d; r.unidade = 'dia'; r.medido = true;
  return true;
}
export function everyOf(r){ return r.cada + ' ' + RESTOCK_UNIT[r.unidade][r.cada > 1 ? 1 : 0]; }
/* O que a casa compra sempre e ainda não está na Reposição: {nome, dias, desde}, do mais comprado para o menos */
export function suggestions(){
  return state.lista.concat(state.historico).filter(function(x, i, a){ return a.findIndex(function(y){ return norm(y.produto) === norm(x.produto); }) === i; })
    .map(function(x){ return {nome:x.produto, dias:measuredDays(x), n:arr(x.compras).length, desde:arr(x.compras).toSorted().pop()}; })
    .filter(function(x){ return x.dias && !repFromName(x.nome, consOf(x.nome)); }).sort(function(a, b){ return b.n - a.n || a.nome.localeCompare(b.nome, 'pt-BR'); });
}
