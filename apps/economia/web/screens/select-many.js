/* Selecionar, no computador: um clique no primeiro e, com o Shift, outro no último marcam todos entre os dois; o Esc sai. */
import { leaveSel } from "../components/selection.js";
import { DLG } from "../components/window.js";
import { CHAT } from "./speak.js";
import { SELL } from "./list.js";

// um toque marca ou desmarca; com o Shift, tudo entre o último clicado e este fica como aquele ficou
export function markSel(keys, k, range){
  var from = range && SELL.last != null ? keys.indexOf(SELL.last) : -1, to = keys.indexOf(k), on = from >= 0 ? !!SELL.sel[SELL.last] : !SELL.sel[k];
  (from < 0 ? [k] : keys.slice(Math.min(from, to), Math.max(from, to) + 1)).forEach(function(x){ if (on) SELL.sel[x] = true; else delete SELL.sel[x]; });
  SELL.last = k;
}
// as linhas na ordem em que estão na tela; field: selit (a lista) ou selrep (a Reposição)
export function clickSel(e, b, field){
  var keys = [].map.call(b.closest('#wish, #restock-items').querySelectorAll('[data-' + field + ']'), function(x){ return x.dataset[field]; });
  markSel(keys, b.dataset[field], e.shiftKey);
}
document.addEventListener('mousedown', function(e){ if (SELL && e.shiftKey && e.target.closest('[data-selit], [data-selrep]')) e.preventDefault(); });  // o Shift não seleciona o texto
document.addEventListener('keydown', function(e){
  if (e.key !== 'Escape' || e.defaultPrevented || !SELL || DLG || CHAT.aberto) return;
  e.preventDefault(); leaveSel();
});
