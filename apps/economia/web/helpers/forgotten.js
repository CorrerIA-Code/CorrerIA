/* O Esqueceu alguma coisa?: o que a casa costuma levar, não está na lista e já deve ter acabado. A mesma conta do app/services/forgotten.py (o
   tests/test_forgotten.py compara as duas). */
import { arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { norm, todayISO, total } from "./format.js";
import { pace } from "./price-math.js";

var ENOUGH = 3, AHEAD = 3, STALE = 4;
function isUsualDue(h){
  var bought = Array.from(new Set(arr(h.compras))).toSorted(), today = todayISO(); if (bought.length < ENOUGH) return false;
  var r = pace(h);
  return !!r.volta && r.volta <= total(today, AHEAD) && today <= total(bought[bought.length - 1], r.media * STALE);
}
export function usualAndMissing(){
  var here = state.lista.map(function(i){ return norm(i.produto); }), times = function(h){ return new Set(h.compras).size; };
  return state.historico.filter(function(h){ return here.indexOf(norm(h.produto)) < 0 && isUsualDue(h); })
    .sort(function(a, b){ return times(b) - times(a) || (norm(a.produto) < norm(b.produto) ? -1 : 1); }).map(function(h){ return h.produto; });
}
