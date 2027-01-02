/* O item que está na lista e não é para comprar agora: o pedido que espera um sim, o que só entra num certo dia, o sem pressa e o que já está em casa. A mesma
   regra do app/services/item_wait.py, que responde ao Roteiro da IA e aos sensores: mudou uma, mude a outra (o tests/test_item_wait.py compara as duas). */
import { arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { listsOn } from "../screens/lists.js";
import { pace } from "./price-math.js";
import { brDate, fmtDayISO, norm, todayISO } from "./format.js";
import { isEnding, itemEnd } from "./running-out.js";

export var WAITS = [['pedido', 'Pedidos'], ['casa', 'Em casa'], ['depois', 'Para mais tarde'], ['calma', 'Sem pressa']];
export var MONTH_NAMES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
var ISO_DAY = /^\d{4}-\d{2}-\d{2}$/, MONTH = /^(0[1-9]|1[0-2])$/;
export function everyYear(it){ return MONTH.test(String(it.a_partir || '')); }

// o dia em que o item entra na lista: o escolhido ou, para o de todo ano, o primeiro do mês dele
export function startsOn(it, today){
  var w = String(it.a_partir || ''), year = Number(today.slice(0, 4)), month = today.slice(5, 7);
  if (MONTH.test(w)) return w === month ? today.slice(0, 7) + '-01' : (year + (w < month ? 1 : 0)) + '-' + w + '-01';
  return ISO_DAY.test(w) ? w : '';
}
export function startsTxt(it){
  var w = String(it.a_partir || '');
  return MONTH.test(w) ? 'Entra em ' + MONTH_NAMES[Number(w) - 1] + ', todo ano' : ISO_DAY.test(w) ? 'Entra em ' + brDate(w) : '';
}
// a última compra que ainda vale: nada depois dela disse que falta
function lastBought(it){
  var last = arr(it.compras).filter(function(d){ return ISO_DAY.test(d); }).sort().pop() || '';
  var put = it.desde ? fmtDayISO.format(new Date(it.desde)) : '';
  return !last || String(it.falta || '') >= last || put > last ? '' : last;
}
function isHome(it, today, r){
  var last = lastBought(it);
  if (!last) return marked(it);
  if (everyYear(it)) return last.slice(0, 7) === today.slice(0, 7);
  return last >= today || !isEnding(itemEnd(it, r || pace(it)));
}
// marcado como comprado em todas as listas prontas dele por uma versão antiga, sem o dia da compra
function marked(it){
  var ls = listsOn() ? arr(it.listas) : [], k = norm(it.produto);
  return !!ls.length && !arr(it.compras).length && !it.falta && ls.every(function(id){ return state.listas.some(function(l){ return l.id === id && arr(l.comprados).indexOf(k) >= 0; }); });
}
// por que o item espera: pedido, depois, calma ou casa; '' quando é para comprar
export function whyWaits(it, r){
  var today = todayISO();
  return it.pedido ? 'pedido' : startsOn(it, today) > today ? 'depois' : it.calma ? 'calma' : isHome(it, today, r) ? 'casa' : '';
}
export function forNow(it){ return !whyWaits(it); }
// a compra resolve a espera; o de todo ano continua sendo de todo ano
export function clearsWait(it){ delete it.pedido; delete it.calma; delete it.falta; if (!everyYear(it)) delete it.a_partir; }
// alguém disse Acabou, Pôr ou Quero agora
export function wantsNow(it){
  var was = it.pedido || it.a_partir || it.calma;
  delete it.pedido; delete it.a_partir; delete it.calma;
  if (!was || arr(it.compras).length) it.falta = todayISO();
}
