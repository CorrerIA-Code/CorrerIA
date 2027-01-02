/* A fruta e a verdura da época, pelo estado da casa e pelo mês. A mesma conta do services/season.py. */
import { careTable, careRow } from "./care-tables.js";
import { norm, todayISO } from "./format.js";

var RARE_MONTHS = 6, SHOWN = 10;
function monthKey(m){ return String(m).padStart(2, '0'); }
/* 'dentro', 'fora' ou '': fora só o que é de poucos meses e não está neste, no de antes nem no de depois */
export function seasonOf(name, today){
  var t = careTable('epoca'); if (!t) return '';
  var row = careRow(norm(name), t.produtos, t.outro), m = Number((today || todayISO()).slice(5, 7)), has = function(k){ return t.meses[monthKey(k)].indexOf(row.id) >= 0; };
  if (!row) return '';
  if (has(m)) return 'dentro';
  var count = Object.keys(t.meses).filter(function(k){ return t.meses[k].indexOf(row.id) >= 0; }).length;
  return count && count <= RARE_MONTHS && !has((m + 10) % 12 + 1) && !has(m % 12 + 1) ? 'fora' : '';
}
export function seasonTxt(name){ var s = seasonOf(name); return s === 'fora' ? 'Fora da época: costuma custar mais' : s ? 'Na época' : ''; }
/* «Na época: manga, abacaxi e quiabo», os mais comuns primeiro; '' no estado que a tabela não tem */
export function seasonNames(today){
  var t = careTable('epoca'); if (!t) return [];
  return t.meses[(today || todayISO()).slice(5, 7)].slice(0, SHOWN).map(function(id){ return t.produtos.filter(function(r){ return r.id === id; })[0].nome; });
}
