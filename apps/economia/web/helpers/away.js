/* A casa viajou: os dias fora não contam na Reposição nem no ritmo das compras, e o Para repor espera a volta. A mesma conta do services/away.py (o tests/test_away.py compara as duas). */
import { state } from "../core/state.js";
import { todayISO, total, utc } from "./format.js";

export function awayNow(){ var t = todayISO(); return state.repor.fora.filter(function(p){ return p.de <= t && t < p.ate; })[0] || null; }
// o que vem por aí, para dizer na Reposição
export function awayNext(){ var t = todayISO(); return state.repor.fora.filter(function(p){ return p.ate > t; })[0] || null; }
/* Quantos dias a casa viveu entre duas datas, sem os dias fora */
export function lived(since, until){
  return state.repor.fora.reduce(function(n, p){ var a = p.de > since ? p.de : since, b = p.ate < until ? p.ate : until; return a < b ? n - Math.round((utc(b) - utc(a)) / 86400000) : n; }, Math.round((utc(until) - utc(since)) / 86400000));
}
/* O dia em que acaba o que conta desde since e acabaria em until: um dia a mais por dia fora */
export function pushed(since, until){
  return state.repor.fora.reduce(function(end, p){
    var start = p.de > since ? p.de : since;
    return start < p.ate && start < end ? total(end, Math.round((utc(p.ate) - utc(start)) / 86400000)) : end;
  }, until);
}
/* Anota um período no lugar dos que ainda não acabaram; sem ele, a casa já voltou */
export function putAway(start, end){
  var t = todayISO(), kept = state.repor.fora.map(function(p){ return p.origem || p.ate <= t ? p : p.de < t ? Object.assign({}, p, {ate:t}) : null; }).filter(Boolean);
  if (start && end) kept = kept.filter(function(p){ return p.origem || p.de !== start; }).concat([{de:start, ate:end}]);
  state.repor.fora = kept.sort(function(a, b){ return a.de.localeCompare(b.de); }).slice(-12);
}
