/* Até quando olhar o que está acabando: 7 dias ou, na véspera e no dia da compra, até a compra seguinte. A mesma conta do services/next_trip.py (o tests/test_next_trip.py compara as duas). */
import { arr } from "../core/boot.js";
import { DAYS, state } from "../core/state.js";
import { todayISO, total, utc } from "./format.js";

var LOOK_AHEAD = 7, LOOK_MOST = 45, TRIP_EVE = 2, BIG_TRIP = 3, LAST_TRIPS = 8, FULL_DAY = /^\d{4}-\d{2}-\d{2}$/;
function daysFrom(a, b){ return Math.round((utc(b) - utc(a)) / 86400000); }
function byWeekDays(days, today){
  var out = [];
  for (var n = 0; out.length < 2; n++){ var d = total(today, n); if (days.indexOf(DAYS[new Date(utc(d)).getUTCDay()].id) >= 0) out.push(d); }
  return out;
}
function byTripPace(today){
  var count = {};
  state.lista.concat(state.historico).forEach(function(it){ new Set(arr(it.compras)).forEach(function(d){ if (FULL_DAY.test(d) && d <= today) count[d] = (count[d] || 0) + 1; }); });
  var trips = Object.keys(count).filter(function(d){ return count[d] >= BIG_TRIP; }).sort().slice(-LAST_TRIPS); if (trips.length < 3) return null;
  var gaps = trips.slice(1).map(function(d, i){ return daysFrom(trips[i], d); }).sort(function(a, b){ return a - b; }), each = gaps[Math.floor((gaps.length - 1) / 2)];
  var next = total(trips[trips.length - 1], each); if (next < today) next = today;
  return [next, total(next, each)];
}
/* [o dia da próxima compra, o da seguinte], ou null sem saber */
export function tripsAhead(){
  var today = todayISO(), days = arr(state.cotidiano.mercado).filter(function(d){ return DAYS.some(function(x){ return x.id === d; }); });
  return days.length ? byWeekDays(days, today) : byTripPace(today);
}
var LOOKED = {de:null, rev:null, dia:'', days:0};  // a conta passa por todas as compras: uma vez por mudança
export function lookAhead(){
  var today = todayISO(), c = state.cotidiano, rev = state.rev + '|' + state.lista.length + '|' + arr(c.mercado).join();
  if (LOOKED.de === state && LOOKED.rev === rev && LOOKED.dia === today) return LOOKED.days;
  var ahead = tripsAhead(), days = !ahead || daysFrom(today, ahead[0]) > TRIP_EVE ? LOOK_AHEAD : Math.min(LOOK_MOST, Math.max(LOOK_AHEAD, daysFrom(today, ahead[1])));
  LOOKED = {de:state, rev:rev, dia:today, days:days};
  return days;
}
/* «até a compra de 16/01», quando a conta vai além dos 7 dias */
export function lookAheadDay(){ return lookAhead() > LOOK_AHEAD ? tripsAhead()[1] : ''; }
