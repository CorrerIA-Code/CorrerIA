/* O que está acabando: uma conta só para todas as telas. A Reposição, o InventarIA e, sem nada escrito neles, o ritmo das compras. A mesma do services/running_out.py. */
import { pace, takenOn } from "./pace.js";
import { consOf, postponedTo, repFromName, restockSince, restockUpcoming } from "./restock-days.js";
import { awayNow } from "./away.js";
import { lookAhead } from "./next-trip.js";
import { arr } from "../core/boot.js";
import { bagDays } from "./dog-food.js";
import { daysUntil, total, utc } from "./format.js";

var DAY = /^\d{4}-\d{2}-\d{2}$/;
function daysBetween(a, b){ return (utc(b) - utc(a)) / 86400000; }
/* Quando acaba um item da lista: {quando, desde, de} ou null. desde: de quando conta (null no InventarIA, que só diz até quando dura) */
export function itemEnd(it, r){
  var con = consOf(it.produto), rep = repFromName(it.produto, con);
  var written = [rep && restockEnd(rep), con && DAY.test(String(con.dura_ate || '')) && !(rep && postponedTo(rep)) && {quando:con.dura_ate, desde:null, de:'inventario'}].filter(Boolean);
  if (written.length) return written.sort(function(a, b){ return a.quando.localeCompare(b.quando); })[0];
  r = r || pace(it);
  return r.volta ? {quando:r.volta, desde:arr(it.compras).toSorted().pop(), de:'ritmo'} : firstBag(it);
}
// o primeiro saco de ração, antes de haver um ritmo: dura pelo que comem os cachorros da casa
function firstBag(it){
  var bought = arr(it.compras).filter(function(d, i, a){ return DAY.test(d) && a.indexOf(d) === i; }), days = bought.length === 1 ? bagDays(it.produto, takenOn(it, bought[0])) : 0;
  return days ? {quando:total(bought[0], days), desde:bought[0], de:'ritmo'} : null;
}
// o adiado pelo Já tenho fica quieto até o dia: sem o prazo de antes
export function restockEnd(rep){ return {quando:restockUpcoming(rep), desde:restockSince(rep), de:'reposicao', rep:rep.id, adiado:!!postponedTo(rep)}; }
export function isEnding(end, days){
  var window = end && end.adiado ? 0 : days == null ? lookAhead() : days;
  if (end && end.desde && !end.adiado) window = Math.min(window, daysBetween(end.desde, end.quando) - 1);
  return !!end && daysUntil(end.quando) <= window;
}
// quantos dias faltam (negativo: já acabou); null sem saber
export function daysLeft(it, r){ var end = itemEnd(it, r); return end ? daysUntil(end.quando) : null; }
export function isRunningOut(it, r){ return !awayNow() && isEnding(itemEnd(it, r)); }
