// As repetições de um compromisso (RRULE, da RFC 5545), na hora da parede da casa: «toda sexta às 19:00» é às 19:00 o ano inteiro. As datas aqui
// são Date em UTC que valem como hora da casa; quem usa converte (calendar.js). Um dia que não existe no mês (31, 29/02) é pulado, não empurrado.
const DIAS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"], DIA = 86400000;
const FREQS = ["DAILY", "WEEKLY", "MONTHLY", "YEARLY"];
const SEM_FIM = 20000; // períodos vistos sem achar nada nem chegar ao fim pedido: a regra não dá em dia nenhum

const numeros = (t, max) => String(t).split(",").map(Number).filter((n) => Number.isInteger(n) && n && Math.abs(n) <= max);

/** O texto da regra em partes; null quando não é uma regra que se possa seguir. */
export function lerRegra(texto) {
  const p = Object.fromEntries(String(texto || "").replace(/^RRULE:/i, "").split(";").filter(Boolean).map((x) => x.toUpperCase().split("=")));
  if (!FREQS.includes(p.FREQ)) return null;
  const r = { freq: p.FREQ, cada: Math.max(1, Number(p.INTERVAL) || 1), vezes: Number(p.COUNT) || 0, ate: null, dias: [], doMes: [], meses: [], pos: [], semana: Math.max(0, DIAS.indexOf(p.WKST || "MO")) };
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
    r.dias.push({ n: Number(m[1] || 0), d: DIAS.indexOf(m[2]) });
  }
  if (p.BYMONTHDAY) r.doMes = numeros(p.BYMONTHDAY, 31);
  if (p.BYMONTH) r.meses = numeros(p.BYMONTH, 12);
  if (p.BYSETPOS) r.pos = numeros(p.BYSETPOS, 366);
  return r;
}

const doisLados = (dia, noMes, lista) => lista.includes(dia) || lista.includes(dia - noMes - 1);
const diasNoMes = (a, m) => new Date(Date.UTC(a, m + 1, 0)).getUTCDate();

/** Os dias (ms da meia-noite) de um mês ou de um ano inteiro que a regra pega. */
function doPeriodo(r, ano, meses, diaDoInicio) {
  const todos = [];
  for (const m of meses) for (let d = 1, n = diasNoMes(ano, m); d <= n; d++) todos.push({ t: Date.UTC(ano, m, d), d, n });
  let l = todos;
  if (r.doMes.length) l = l.filter((x) => doisLados(x.d, x.n, r.doMes));
  if (r.dias.length) {
    const quais = new Set();
    for (const { n, d } of r.dias) {
      const desses = todos.filter((x) => new Date(x.t).getUTCDay() === d);
      for (const x of n ? [desses.at(n > 0 ? n - 1 : n)].filter((y) => y && Math.abs(n) <= desses.length) : desses) quais.add(x.t);
    }
    l = l.filter((x) => quais.has(x.t));
  }
  if (!r.doMes.length && !r.dias.length) l = l.filter((x) => x.d === diaDoInicio);
  return l.map((x) => x.t);
}

/** Cada vez do compromisso, em ordem, a partir do início (Date na hora da casa) e até `fim` (ms). */
export function* vezes(inicio, regra, fim = Infinity) {
  const r = typeof regra === "string" ? lerRegra(regra) : regra;
  if (!r) return;
  const t0 = inicio.getTime(), dia0 = Math.floor(t0 / DIA) * DIA, hora = t0 - dia0, a0 = inicio.getUTCFullYear(), m0 = inicio.getUTCMonth(), d0 = inicio.getUTCDate();
  const semana0 = dia0 - ((inicio.getUTCDay() - r.semana + 7) % 7) * DIA, ate = Math.min(fim, r.ate ?? Infinity);
  const cabe = (t) => !r.meses.length || r.meses.includes(new Date(t).getUTCMonth() + 1);
  let contou = 0;
  for (let i = 0, vazios = 0; vazios < SEM_FIM; i += r.cada) {
    let l, primeiro;
    if (r.freq === "DAILY") {
      primeiro = dia0 + i * DIA;
      const x = new Date(primeiro);
      l = cabe(primeiro) && (!r.doMes.length || doisLados(x.getUTCDate(), diasNoMes(x.getUTCFullYear(), x.getUTCMonth()), r.doMes)) && (!r.dias.length || r.dias.some((y) => y.d === x.getUTCDay())) ? [primeiro] : [];
    } else if (r.freq === "WEEKLY") {
      primeiro = semana0 + i * 7 * DIA;
      const quais = r.dias.length ? r.dias.map((y) => y.d) : [inicio.getUTCDay()];
      l = [0, 1, 2, 3, 4, 5, 6].map((k) => primeiro + k * DIA).filter((t) => quais.includes(new Date(t).getUTCDay()) && cabe(t));
    } else if (r.freq === "MONTHLY") {
      const m = m0 + i, ano = a0 + Math.floor(m / 12);
      primeiro = Date.UTC(ano, m % 12, 1);
      l = cabe(primeiro) ? doPeriodo(r, ano, [m % 12], d0) : [];
    } else {
      const ano = a0 + i;
      primeiro = Date.UTC(ano, 0, 1);
      // com o mês dito, o «segundo domingo» é do mês; sem ele e com o dia da semana, é do ano
      if (r.meses.length) l = [...new Set(r.meses)].sort((x, y) => x - y).flatMap((m) => doPeriodo(r, ano, [m - 1], d0));
      else l = doPeriodo(r, ano, r.dias.length || r.doMes.length ? [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11] : [m0], d0);
    }
    if (primeiro > ate) return;
    if (r.pos.length) l = [...new Set(r.pos.map((n) => l.at(n > 0 ? n - 1 : n)).filter((t, k) => t !== undefined && Math.abs(r.pos[k]) <= l.length))].sort((x, y) => x - y);
    vazios = l.length ? 0 : vazios + 1;
    for (const dia of l) {
      const t = dia + hora;
      if (t < t0) continue;
      if (t > ate || (r.vezes && contou >= r.vezes)) return;
      contou++;
      yield new Date(t);
    }
    if (r.vezes && contou >= r.vezes) return;
  }
}
