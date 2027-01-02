/* O horário de uma loja e se ela está aberta agora: a regra do app/stores/opening_hours.py, com os mesmos dias e as mesmas frases. */
import { foldTxt } from "./format.js";

export var HOLIDAYS = {};  // {AAAA-MM-DD: nome} dos feriados nacionais (o servidor diz)
export function useHolidays(days){ HOLIDAYS = days || {}; }
export var HOUR_DAYS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sab'], WEEK_DAYS = ['seg', 'ter', 'qua', 'qui', 'sex'], HOLIDAY = 'fer';
export var DAY_TITLES = {dom:'Domingo', seg:'Segunda', ter:'Terça', qua:'Quarta', qui:'Quinta', sex:'Sexta', sab:'Sábado', fer:'Feriado'};
export var ALL_DAY = '00:00-24:00', CLOSING_SOON = 90;
var DAY_MINUTES = 1440, SPAN = /^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-4]):[0-5]\d$/;
var SAID = /(\d{1,2})(?:\s*(?:h(?:oras?)?|:)\s*(\d{2})?)?\s*(?:-|–|ate as|ate|as|a)\s*(\d{1,2})(?:\s*(?:h(?:oras?)?|:)\s*(\d{2})?)?/g;
function minutesOf(t){ var p = t.split(':'); return Number(p[0]) * 60 + Number(p[1]); }
function two(n){ return String(n).padStart(2, '0'); }
function clockOf(m){ return two(Math.floor(m / 60)) + ':' + two(m % 60); }
function spanOf(opens, closes){
  if (opens >= DAY_MINUTES || closes > DAY_MINUTES) return null;
  return opens === closes || opens === 0 && closes === DAY_MINUTES ? ALL_DAY : clockOf(opens) + '-' + clockOf(closes);
}
// só os dias e os horários que fazem sentido
export function checkedHours(h){
  var out = {};
  if (h && typeof h === 'object') HOUR_DAYS.concat(HOLIDAY).forEach(function(d){ var v = h[d]; if (typeof v === 'string' && v.length <= 60 && (!v || v.split(',').every(function(s){ return SPAN.test(s); }))) out[d] = v; });
  return out;
}
/* O que a pessoa escreve num dia: «8h às 20h», «8:30-12h e 13h30-18h», «fechada», «24 horas»; null quando não se entende */
export function readHours(said){
  var t = foldTxt(said), spans = [], rest = t, wrong = false;
  if (/^(fechad[ao]|nao abre|fecha)$/.test(t)) return '';
  if (/^(aberta )?(24 ?h(oras)?|o dia todo|dia todo|sempre)$/.test(t)) return ALL_DAY;
  t.replace(SAID, function(all, h1, m1, h2, m2){
    var s = Number(m1 || 0) < 60 && Number(m2 || 0) < 60 ? spanOf(Number(h1) * 60 + Number(m1 || 0), Number(h2) * 60 + Number(m2 || 0)) : null;
    if (!s) wrong = true; else spans.push(s);
    rest = rest.replace(all, ' '); return all;
  });
  return !wrong && spans.length && /^(\s|,|;|\/|\be\b|\bdas?\b|\bde\b)*$/.test(rest) ? spans.join(',') : null;
}
export function hourTxt(c){ var p = c.split(':'); return Number(p[0]) + 'h' + (p[1] === '00' ? '' : p[1]); }
// «8h às 12h e 13h30 às 18h», para o campo e para a linha da loja
export function hoursTxt(v){
  return v == null ? '' : v === '' ? 'Fechada' : v === ALL_DAY ? '24 horas' : v.split(',').map(function(s){ var p = s.split('-'); return hourTxt(p[0]) + ' às ' + hourTxt(p[1]); }).join(' e ');
}
function dayAfter(now, n){ return new Date(now.getFullYear(), now.getMonth(), now.getDate() + n); }
function isoOf(d){ return d.getFullYear() + '-' + two(d.getMonth() + 1) + '-' + two(d.getDate()); }
export function holidayOn(now, ahead){ return HOLIDAYS[isoOf(dayAfter(now, ahead || 0))] || ''; }
/* {aberta: true, false ou null (não se sabe), faltam: os minutos até mudar, hora: quando muda, dias: daqui a quantos dias, feriado: o nome do de hoje} */
export function stateAt(hours, now){
  hours = checkedHours(hours);
  var minute = now.getHours() * 60 + now.getMinutes(), out = {aberta:null, faltam:null, hora:'', dias:0, feriado:holidayOn(now)}, spans = [];
  var key = function(n){ return holidayOn(now, n) ? HOLIDAY : HOUR_DAYS[dayAfter(now, n).getDay()]; };
  if (hours[key(0)] == null) return out;
  for (var n = -1; n < 8; n++) (hours[key(n)] || '').split(',').filter(Boolean).forEach(function(s){
    var p = s.split('-').map(minutesOf), opens = n * DAY_MINUTES + p[0], closes = n * DAY_MINUTES + (p[1] > p[0] ? p[1] : p[1] + DAY_MINUTES), last = spans[spans.length - 1];
    if (last && opens <= last[1]) last[1] = Math.max(last[1], closes); else spans.push([opens, closes]);
  });
  var inside = spans.filter(function(s){ return s[0] <= minute && minute < s[1]; })[0], next = inside ? inside[1] : (spans.filter(function(s){ return s[0] > minute; })[0] || [null])[0];
  out.aberta = !!inside;
  var known = true;
  if (!inside && next !== null) for (var d = 0; d <= Math.floor(next / DAY_MINUTES); d++) known = known && hours[key(d)] != null;
  if (next !== null && known && !(inside && next - minute > DAY_MINUTES)){
    out.faltam = next - minute; out.hora = clockOf(next % DAY_MINUTES); out.dias = Math.floor(next / DAY_MINUTES);
  }
  return out;
}
/* «Aberta, fecha às 20h»; '' quando não se sabe */
export function stateTxt(st, now){
  if (st.aberta === null) return st.feriado ? 'Hoje é feriado: confira o horário' : '';
  var at = (st.hora.slice(0, 2) === '01' ? 'à ' : 'às ') + (st.hora && hourTxt(st.hora));
  if (st.aberta) return st.hora ? 'Aberta, fecha ' + at : 'Aberta 24 horas';
  if (!st.hora) return 'Fechada';
  return 'Fechada, abre ' + (st.dias === 0 ? '' : st.dias === 1 ? 'amanhã ' : DAY_TITLES[HOUR_DAYS[dayAfter(now, st.dias).getDay()]].toLowerCase() + ' ') + at;
}
