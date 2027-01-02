/* O ritmo de um item: quanto cada compra levou e quando ele deve acabar. A mesma conta do services/item_record.py. */
import { lived, pushed } from "./away.js";
import { brDate, total, daysUntil } from "./format.js";
import { arr } from "../core/boot.js";

// Quantas vezes o de sempre a compra deste dia levou (o `levou` do item: {n: quantos, x: quantas vezes o tamanho}); a de antes de isto ser guardado vale 1
export function takenOn(it, day){
  var p = it && it.levou && it.levou[day], ok = function(v){ return v > 0 && v <= 999 ? v : 1; };
  return p ? Math.min(999, ok(Number(p.n)) * ok(Number(p.x))) : 1;
}
// Guarda o que a compra do dia levou; 1 do de sempre não ocupa lugar
export function noteTaken(it, day, n, x){
  var p = {}, all = Object.assign({}, it.levou), r3 = function(v){ return Math.round(v * 1000) / 1000; };
  delete all[day];
  if (n > 0 && n !== 1) p.n = r3(n);
  if (x > 0 && x !== 1) p.x = r3(x);
  if (Object.keys(p).length) all[day] = p;
  it.levou = Object.keys(all).length ? all : undefined;
}
// quantas vezes o tamanho de sempre tem o que a pessoa escolheu para o item
export function chosenTimes(it){ var e = it.escolha; return e && !e.sim && e.q > 0 && e.q_base > 0 ? e.q / e.q_base : 1; }
// O ritmo de um item: cada compra dura pelo que levou, e a de 3 dura 3 vezes a de 1. A mesma conta do pace do servidor (item_record.py)
export function pace(it){
  var c = arr(it && it.compras).filter(function(d, i, a){ return a.indexOf(d) === i; }).toSorted();
  if (!c.length) return {txt:'', dias:null};  // a explicação aparece uma vez só, acima da lista
  if (c.length < 2) return {txt:'Última compra em ' + brDate(c[0]) + '.', dias:null};
  var last = c[c.length - 1], spent = Math.max(c.length - 1, lived(c[0], last)), media = Math.max(1, Math.round(spent / (c.length - 1)));
  var each = spent / c.slice(0, -1).reduce(function(s, d){ return s + takenOn(it, d); }, 0);
  var back = pushed(last, total(last, Math.max(1, Math.round(each * takenOn(it, last))))), days = daysUntil(back);
  var end = days < 0 ? 'já deve ter acabado' : days === 0 ? 'deve acabar hoje' : days === 1 ? 'deve acabar amanhã' : 'deve acabar em ' + days + ' dias';
  return {txt:'Você compra a cada ~' + media + (media === 1 ? ' dia · ' : ' dias · ') + end, dias:days, media:media, volta:back};
}
