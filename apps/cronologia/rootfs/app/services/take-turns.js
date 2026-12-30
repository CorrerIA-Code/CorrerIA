// Revezar. Quem se reveza numa rotina fica escrito no evento, na ordem («Reveza: Davi; Aurora»); de quem é a vez fica no app (store.data.vez, por
// "cal|uid"). A vez passa quando a rotina fica feita, faça quem fizer; o Pular, o Amanhã e o dia que ninguém fez não passam, e o Desfazer devolve.
// Puro (nada do Node): o servidor, a prévia e a tela contam por aqui.
import { foldText, awayOn, ymdOf, waitDevice } from "./kinds.js";
import { dayOf } from "../data/series.js";
import { holiday } from "../shared/holidays.js";

const [TIMES, FAR] = [100, 400]; // quantas vezes adiante, e até quantos dias, a agenda diz de quem são
const same = (a) => (b) => foldText(a) === foldText(b);
const hasEnd = (o) => /UNTIL=/.test(o.raw.rrule || "");

/** Onde a vez de uma rotina fica guardada: o calendário e o evento. */
export const currentId = (cal, raw) => `${cal}|${raw.uid || raw.summary || ""}`;

/** Se a rotina é de revezar: duas pessoas ou mais. */
export const theyTakeTurns = (k) => !!k && k.kind === "rotina" && Array.isArray(k.reveza) && k.reveza.length > 1;

/** A ordem sem quem saiu da casa (fora); se todos saíram, a ordem inteira. */
export function homeOrder(order, outside = []) {
  const here = order.filter((n) => !outside.some(same(n)));
  return here.length ? here : order;
}

/**
 * De quem é a vez: de quem está guardado ({nome, i}); sem ninguém guardado, do primeiro. Quem saiu da ordem, ou da casa, dá a vez
 * a quem vinha depois (i: o lugar que essa pessoa tinha).
 */
export function turnNow(order, stored, outside = []) {
  const here = homeOrder(order, outside);
  const { nome: name = "", i = 0 } = stored || {};
  if (!name) return here[0];
  const la = here.find(same(name));
  if (la) return la;
  const place = order.findIndex(same(name));
  const src = place < 0 ? i : place + 1;
  return order.map((_, n) => order[(src + n) % order.length]).find((n) => here.includes(n));
}

/** Quem vem depois na ordem. */
export const afterOf = (order, name) => order[(order.findIndex(same(name)) + 1) % order.length];

/** O que se guarda da vez: quem, e o lugar na ordem. */
export const inTurn = (order, name) => ({ nome: name, i: Math.max(0, order.findIndex(same(name))) });

/**
 * A vez de cada rotina que reveza: Map("cal|uid" → {ordem, vez, de, ate, dias}). A vez é da que falta fazer: de `de` (a mais antiga
 * na tela) até `ate` (a de hoje, ou a próxima); `dias`: os das seguintes, em que a ordem continua. A que volta depois de feita só tem
 * a próxima na agenda: sem `dias`. ocorrencias: as do calendar-index.js (cal, raw, k, key, start); markOf(o): a marca dela; fora: quem saiu da casa.
 */
export function shiftsOf({ ocorrencias: instances, vezes: times = {}, fora: outside = [], marcaDe: markOf = () => null, now = Date.now(), away = null, feriados: holidays = true }) {
  const groups = new Map();
  for (const o of instances) {
    if (!theyTakeTurns(o.k)) continue;
    const id = currentId(o.cal, o.raw);
    if (!groups.has(id)) groups.set(id, []);
    groups.get(id).push(o);
  }
  const out = new Map();
  const d = new Date(now);
  const [today, yesterday, week, far] = [0, -1, -7, FAR].map((n) => ymdOf(new Date(d.getFullYear(), d.getMonth(), d.getDate() + n)));
  for (const [id, os] of groups) {
    os.sort((a, b) => a.start - b.start);
    const { cal, raw, k } = os[os.length - 1];
    const stored = times[id] || fromOtherPart(id, cal, raw, times, groups);
    const t = { ordem: homeOrder(k.reveza, outside), vez: turnNow(k.reveza, stored, outside) };
    out.set(id, t);
    if (k.after && !raw.rrule) continue;
    // o que falta fazer: sem a marca, ou com o resto do Feito em parte (que fica na tela por uma semana)
    const missing = os.map((o) => [dayOf(o.raw.start), markOf(o)]).filter(([day, c]) => (c ? !!c.part && day >= week : day >= yesterday && !(day <= today && waitDevice(k, day))));
    const [until, aheadOf] = [missing.filter(([day]) => day <= today), missing.filter(([day]) => day > today).map(([day]) => day)];
    const following = aheadOf.filter((day) => !awayOn(away, day) && !(k.skipHolidays && holidays && holiday(day)));
    if (!until.length) until.push([following.shift() || today]);
    Object.assign(t, { de: until[0][0], ate: until[until.length - 1][0], dias: [...new Set(following)].filter((day) => day <= far).slice(0, TIMES) });
  }
  return out;
}

/**
 * As Férias e o «Este e os próximos» dividem uma série em duas, e a parte nova tem outro uid: a vez dela é a da outra parte (a que
 * acaba, ou que já acabou). Duas rotinas do mesmo nome, cada uma com a sua vez, não se misturam.
 */
function fromOtherPart(id, cal, raw, times, groups) {
  const name = foldText(raw.summary);
  const parts = Object.entries(times).filter(([other, v]) => other !== id && other.startsWith(`${cal}|`) && v.rotina === name && (!groups.has(other) || groups.get(other).some(hasEnd)));
  return parts.length ? parts.sort((a, b) => String(b[1].em || "").localeCompare(String(a[1].em || "")))[0][1] : null;
}

/** De quem é a vez num dia da agenda; "" num dia que já passou sem ninguém fazer, ou longe demais para dizer. */
export function timeOfDay(t, day) {
  if (!t) return "";
  if (!t.dias || (day >= t.de && day <= t.ate)) return t.vez;
  const n = t.dias.indexOf(day);
  return n < 0 ? "" : t.ordem[(t.ordem.findIndex(same(t.vez)) + n + 1) % t.ordem.length];
}

/** Quem faz, como a tela diz: a pessoa ou, na linha de uma rotina que reveza (who: quem está na vez), «vez de Davi». */
export const saysWho = (x) => (x.reveza && x.who ? `vez de ${x.who}` : x.who || "");

/** O mesmo de uma rotina da agenda (o evento e o que ele diz, k), pela vez de agora: vezes, as do índice (buildIndex). */
export function saysWhoDoes(times, cal, raw, k) {
  const t = k.reveza && (times || {})[currentId(cal, raw)];
  return t ? saysWho({ who: t.vez, reveza: t.ordem }) : k.who || "";
}

/** Uma vez guardada, conferida campo a campo; null: não serve. */
export function cleanTurn(v) {
  if (!v || typeof v !== "object" || typeof v.nome !== "string" || !v.nome.trim()) return null;
  const at = Number.isFinite(Date.parse(v.em)) ? v.em : "";
  return { nome: v.nome.trim().slice(0, 60), i: Math.min(20, Math.max(0, Math.floor(Number(v.i)) || 0)), rotina: String(v.rotina || "").slice(0, 200), ...(at ? { em: at } : {}) };
}
