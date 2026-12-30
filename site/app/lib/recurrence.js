// As repetições de um compromisso (RRULE, da RFC 5545), na hora da parede da casa: «toda sexta às 19:00» é às 19:00 o ano inteiro. As datas aqui
// são Date em UTC que valem como hora da casa; quem usa converte (calendar.js). Um dia que não existe no mês (31, 29/02) é pulado, não empurrado.
const DAYS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"], DAY = 86400000;
const FREQS = ["DAILY", "WEEKLY", "MONTHLY", "YEARLY"];
const NO_END = 20000; // períodos vistos sem achar nada nem chegar ao fim pedido: a regra não dá em dia nenhum

const numbers = (t, max) => String(t).split(",").map(Number).filter((n) => Number.isInteger(n) && n && Math.abs(n) <= max);

/** O texto da regra em partes; null quando não é uma regra que se possa seguir. */
export function readRule(text) {
  const p = Object.fromEntries(String(text || "").replace(/^RRULE:/i, "").split(";").filter(Boolean).map((x) => x.toUpperCase().split("=")));
  if (!FREQS.includes(p.FREQ)) return null;
  const r = { freq: p.FREQ, cada: Math.max(1, Number(p.INTERVAL) || 1), vezes: Number(p.COUNT) || 0, ate: null, dias: [], doMes: [], meses: [], pos: [], semana: Math.max(0, DAYS.indexOf(p.WKST || "MO")) };
  if (p.UNTIL) {
    const m = /^(\d{4})(\d\d)(\d\d)(?:T(\d\d)(\d\d)(\d\d)(Z?))?$/.exec(p.UNTIL);
    if (!m) return null;
    const n = m.slice(1, 7).map((x) => Number(x || 0));
    if (m[7]) { // em UTC: vira a hora da casa
      const l = new Date(Date.UTC(n[0], n[1] - 1, n[2], n[3], n[4], n[5]));
      r.ate = Date.UTC(l.getFullYear(), l.getMonth(), l.getDate(), l.getHours(), l.getMinutes(), l.getSeconds());
    } else r.ate = m[4] ? Date.UTC(n[0], n[1] - 1, n[2], n[3], n[4], n[5]) : Date.UTC(n[0], n[1] - 1, n[2], 23, 59, 59);
  }
  for (const x of p.BYDAY ? p.BYDAY.split(",") : []) {
    const m = /^([+-]?\d{1,2})?(SU|MO|TU|WE|TH|FR|SA)$/.exec(x);
    if (!m) return null;
    r.dias.push({ n: Number(m[1] || 0), d: DAYS.indexOf(m[2]) });
  }
  if (p.BYMONTHDAY) r.doMes = numbers(p.BYMONTHDAY, 31);
  if (p.BYMONTH) r.meses = numbers(p.BYMONTH, 12);
  if (p.BYSETPOS) r.pos = numbers(p.BYSETPOS, 366);
  return r;
}

const bothSides = (day, inMonth, itemList) => itemList.includes(day) || itemList.includes(day - inMonth - 1);
const daysInMonth = (a, m) => new Date(Date.UTC(a, m + 1, 0)).getUTCDate();

/** Os dias (ms da meia-noite) de um mês ou de um ano inteiro que a regra pega. */
function ofPeriod(r, year, months, startDay) {
  const allItems = [];
  for (const m of months) for (let d = 1, n = daysInMonth(year, m); d <= n; d++) allItems.push({ t: Date.UTC(year, m, d), d, n });
  let l = allItems;
  if (r.doMes.length) l = l.filter((x) => bothSides(x.d, x.n, r.doMes));
  if (r.dias.length) {
    const whichOnes = new Set();
    for (const { n, d } of r.dias) {
      const ofThose = allItems.filter((x) => new Date(x.t).getUTCDay() === d);
      for (const x of n ? [ofThose.at(n > 0 ? n - 1 : n)].filter((y) => y && Math.abs(n) <= ofThose.length) : ofThose) whichOnes.add(x.t);
    }
    l = l.filter((x) => whichOnes.has(x.t));
  }
  if (!r.doMes.length && !r.dias.length) l = l.filter((x) => x.d === startDay);
  return l.map((x) => x.t);
}

/** Cada vez do compromisso, em ordem, a partir do início (Date na hora da casa) e até `fim` (ms). */
export function* times(start, ruleDef, end = Infinity) {
  const r = typeof ruleDef === "string" ? readRule(ruleDef) : ruleDef;
  if (!r) return;
  const t0 = start.getTime(), day0 = Math.floor(t0 / DAY) * DAY, time = t0 - day0, a0 = start.getUTCFullYear(), m0 = start.getUTCMonth(), d0 = start.getUTCDate();
  const week0 = day0 - ((start.getUTCDay() - r.semana + 7) % 7) * DAY, until = Math.min(end, r.ate ?? Infinity);
  const fits = (t) => !r.meses.length || r.meses.includes(new Date(t).getUTCMonth() + 1);
  let counted = 0;
  for (let i = 0, empties = 0; empties < NO_END; i += r.cada) {
    let l, first;
    if (r.freq === "DAILY") {
      first = day0 + i * DAY;
      const x = new Date(first);
      l = fits(first) && (!r.doMes.length || bothSides(x.getUTCDate(), daysInMonth(x.getUTCFullYear(), x.getUTCMonth()), r.doMes)) && (!r.dias.length || r.dias.some((y) => y.d === x.getUTCDay())) ? [first] : [];
    } else if (r.freq === "WEEKLY") {
      first = week0 + i * 7 * DAY;
      const whichOnes = r.dias.length ? r.dias.map((y) => y.d) : [start.getUTCDay()];
      l = [0, 1, 2, 3, 4, 5, 6].map((k) => first + k * DAY).filter((t) => whichOnes.includes(new Date(t).getUTCDay()) && fits(t));
    } else if (r.freq === "MONTHLY") {
      const m = m0 + i, year = a0 + Math.floor(m / 12);
      first = Date.UTC(year, m % 12, 1);
      l = fits(first) ? ofPeriod(r, year, [m % 12], d0) : [];
    } else {
      const year = a0 + i;
      first = Date.UTC(year, 0, 1);
      // com o mês dito, o «segundo domingo» é do mês; sem ele e com o dia da semana, é do ano
      if (r.meses.length) l = [...new Set(r.meses)].sort((x, y) => x - y).flatMap((m) => ofPeriod(r, year, [m - 1], d0));
      else l = ofPeriod(r, year, r.dias.length || r.doMes.length ? [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11] : [m0], d0);
    }
    if (first > until) return;
    if (r.pos.length) l = [...new Set(r.pos.map((n) => l.at(n > 0 ? n - 1 : n)).filter((t, k) => t !== undefined && Math.abs(r.pos[k]) <= l.length))].sort((x, y) => x - y);
    empties = l.length ? 0 : empties + 1;
    for (const day of l) {
      const t = day + time;
      if (t < t0) continue;
      if (t > until || (r.vezes && counted >= r.vezes)) return;
      counted++;
      yield new Date(t);
    }
    if (r.vezes && counted >= r.vezes) return;
  }
}
