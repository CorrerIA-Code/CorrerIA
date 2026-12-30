// A repetição da agenda (a RRULE da RFC 5545) em dias, contada como o Home Assistant conta. O servidor, a tela, o .ics, o backup e a casa de mentira
// dos testes leem a regra por aqui. Puro (nada do Node): a tela também importa.

const DAYS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];
const FREQS = ["DAILY", "WEEKLY", "MONTHLY", "YEARLY"];
const PARTS = new Set(["FREQ", "INTERVAL", "COUNT", "UNTIL", "BYDAY", "BYMONTHDAY", "BYMONTH", "BYSETPOS", "WKST"]);
export const MAX_TIMES = 5000;

const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export const dayOnly = (s) => /^\d{4}-\d{2}-\d{2}$/.test(String(s || ""));
const dateOf = (s) => (dayOnly(s) ? new Date(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) : new Date(s));

/** "RRULE:FREQ=WEEKLY;BYDAY=MO" -> {FREQ: "WEEKLY", BYDAY: "MO"}. */
export const ruleParts = (rrule) => Object.fromEntries(String(rrule || "").trim().replace(/^RRULE:/i, "").split(";").filter(Boolean).map((x) => x.split("=")));

/** O fim da regra (o UNTIL): {dia, ms}, o último dia e o último instante que ainda valem; sem ele, null. */
export function ruleEnd(until) {
  const m = /^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})(Z)?)?$/.exec(until || "");
  if (!m) return null;
  const [a, me, d, h, mi, s] = m.slice(1, 7).map((x) => (x == null ? null : Number(x)));
  const ms = m[7] ? Date.UTC(a, me - 1, d, h, mi, s) : new Date(a, me - 1, d, h ?? 23, mi ?? 59, s ?? 59).getTime();
  return { dia: `${m[1]}-${m[2]}-${m[3]}`, ms };
}

/** A regra em números, ou null quando ela tem algo que o app não sabe contar (de hora em hora, a semana do ano…). */
export function readRule(rrule) {
  const p = ruleParts(rrule);
  if (!FREQS.includes(p.FREQ) || Object.keys(p).some((k) => !PARTS.has(k))) return null;
  const nums = (v) => (v ? v.split(",").map(Number) : []);
  const days = (p.BYDAY ? p.BYDAY.split(",") : []).map((x) => /^([+-]?\d+)?(SU|MO|TU|WE|TH|FR|SA)$/.exec(x));
  const r = {
    freq: p.FREQ,
    cada: Math.max(1, Math.floor(Number(p.INTERVAL)) || 1),
    vezes: p.COUNT ? Number(p.COUNT) : null,
    fim: ruleEnd(p.UNTIL),
    dias: days.map((m) => m && { n: Number(m[1] || 0), dia: DAYS.indexOf(m[2]) }),
    diasDoMes: nums(p.BYMONTHDAY),
    meses: nums(p.BYMONTH),
    posicoes: nums(p.BYSETPOS),
    semana: Math.max(0, DAYS.indexOf(p.WKST || "MO")),
  };
  if (r.dias.includes(null) || [...r.diasDoMes, ...r.meses, ...r.posicoes, r.vezes || 1].some((n) => !Number.isInteger(n) || !n) || (p.UNTIL && !r.fim)) return null;
  // «a segunda terça» só dentro de um mês
  if (r.dias.some((x) => x.n) && !(r.freq === "MONTHLY" || (r.freq === "YEARLY" && r.meses.length))) return null;
  return r;
}

/** Os dias de um mês que a regra escolhe (padrao: o dia do começo da série; o mês sem ele fica de fora). */
function inMonth(year, month, r, defaultValue) {
  const last = new Date(year, month + 1, 0).getDate();
  const week = (n) => new Date(year, month, n).getDay();
  const allItems = Array.from({ length: last }, (_, i) => i + 1);
  let ns = r.diasDoMes.length ? r.diasDoMes.map((n) => (n < 0 ? last + 1 + n : n)) : r.dias.length ? allItems : [defaultValue];
  if (r.dias.length) {
    const correct = new Set(r.dias.flatMap(({ n, dia: day }) => {
      const ofThat = allItems.filter((x) => week(x) === day);
      return n ? [ofThat.at(n > 0 ? n - 1 : n)] : ofThat;
    }));
    ns = ns.filter((n) => correct.has(n));
  }
  return [...new Set(ns)].filter((n) => n >= 1 && n <= last).sort((a, b) => a - b).map((n) => new Date(year, month, n));
}

/** O período `k` da série (o dia, a semana, o mês ou o ano): {de: o primeiro dia dele, dias: os que a regra escolhe}. */
function dateRange(t, r, k) {
  const [a, m, d] = [t.getFullYear(), t.getMonth(), t.getDate()];
  const monthCounts = (x) => !r.meses.length || r.meses.includes(x.getMonth() + 1);
  let src;
  let days;
  if (r.freq === "DAILY") {
    src = new Date(a, m, d + k * r.cada);
    days = monthCounts(src) && (r.diasDoMes.length || r.dias.length ? inMonth(src.getFullYear(), src.getMonth(), r, 0).some((x) => ymd(x) === ymd(src)) : true) ? [src] : [];
  } else if (r.freq === "WEEKLY") {
    src = new Date(a, m, d - ((t.getDay() - r.semana + 7) % 7) + 7 * k * r.cada);
    const correct = r.dias.length ? r.dias.map((x) => x.dia) : [t.getDay()];
    days = [0, 1, 2, 3, 4, 5, 6].map((i) => new Date(src.getFullYear(), src.getMonth(), src.getDate() + i)).filter((x) => correct.includes(x.getDay()) && monthCounts(x));
  } else if (r.freq === "MONTHLY") {
    src = new Date(a, m + k * r.cada, 1);
    days = monthCounts(src) ? inMonth(src.getFullYear(), src.getMonth(), r, d) : [];
  } else {
    src = new Date(a + k * r.cada, 0, 1);
    const months = r.meses.length ? [...r.meses].sort((x, y) => x - y).map((n) => n - 1) : r.diasDoMes.length || r.dias.length ? [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11] : [m];
    days = months.flatMap((x) => inMonth(src.getFullYear(), x, r, d));
  }
  if (!r.posicoes.length) return { de: src, dias: days };
  const correct = new Set(r.posicoes.map((n) => days.at(n > 0 ? n - 1 : n)));
  return { de: src, dias: days.filter((x) => correct.has(x)) };
}

/**
 * Os dias (AAAA-MM-DD) das vezes de uma série, do começo dela (inicio: o dia, ou a data com a hora) até `ate`, incluído, e
 * no máximo `max`; de: só a partir dele (os de antes contam para o COUNT). Num mês sem o dia do começo não há vez (a RFC):
 * quem é do fim do mês usa a monthRule. null: a regra tem algo que o app não sabe contar.
 */
export function seriesDays(start, rrule, { de: src = "", ate: until = "9999-12-31", max = MAX_TIMES } = {}) {
  const r = readRule(rrule);
  if (!r) return null;
  const t = dateOf(start);
  const first = ymd(t);
  const onTheSpot = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate(), t.getHours(), t.getMinutes(), t.getSeconds()).getTime();
  const ranOut = (d, s) => !!r.fim && (dayOnly(start) ? s > r.fim.dia : onTheSpot(d) > r.fim.ms);
  const out = [];
  let counted = 0;
  for (let k = 0, empties = 0; empties < 1500; k++) {
    const p = dateRange(t, r, k);
    if (ymd(p.de) > until) break;
    empties = p.dias.length ? 0 : empties + 1; // uma regra que nunca acontece (31 de fevereiro)
    for (const d of p.dias) {
      const s = ymd(d);
      if (s < first) continue;
      if (s > until || ranOut(d, s) || out.length >= max || (r.vezes && counted >= r.vezes)) return out;
      counted++;
      if (s >= src) out.push(s);
    }
  }
  return out;
}

/**
 * O fim da regra de todo mês para um dia do mês: do dia 29 em diante, nos meses curtos vale o último dia (o BYSETPOS=-1
 * escolhe o maior dos que existem). Sem isso, a conta do dia 31 não aparecia em fevereiro, abril, junho, setembro e novembro.
 */
export const monthRule = (day) => (day > 28 ? `;BYMONTHDAY=${Array.from({ length: day - 27 }, (_, i) => 28 + i).join(",")};BYSETPOS=-1` : "");

/** O mesmo para a data do começo: todo mês, ou todo ano em 29 de fevereiro (nos anos sem ele, o dia 28). */
const dateEnd = (freq, month, day) => (freq === "MONTHLY" ? monthRule(day) : freq === "YEARLY" && month === 2 && day === 29 ? `;BYMONTH=2${monthRule(day)}` : "");

/** O dia (29, 30 ou 31) de uma regra com o fim da dateEnd; 0 nas outras. */
export function endDay(rrule) {
  const p = ruleParts(rrule);
  const days = String(p.BYMONTHDAY || "").split(",").map(Number).sort((a, b) => a - b);
  const day = days[days.length - 1];
  const right = p.FREQ === "MONTHLY" ? !p.BYMONTH : p.FREQ === "YEARLY" && p.BYMONTH === "2" && day === 29;
  return right && p.BYSETPOS === "-1" && !p.BYDAY && day > 28 && days.every((n, i) => n === 28 + i) ? day : 0;
}

/**
 * A regra de todo mês (ou de todo ano) no dia da data (AAAA-MM-DD), com o último dia nos meses que não o têm. dia: o da série,
 * quando a data é a de uma vez dela (a conta do dia 31 aberta em 28 de fevereiro continua do dia 31). Uma regra com outros dias
 * (a segunda terça, os dias 5 e 20) fica como está.
 */
export function onRightDay(rrule, data, day = 0) {
  const p = ruleParts(rrule);
  if (!["MONTHLY", "YEARLY"].includes(p.FREQ) || p.BYDAY || (!endDay(rrule) && (p.BYMONTHDAY || p.BYMONTH || p.BYSETPOS))) return rrule;
  const without = String(rrule).split(";").filter((x) => !/^(BYMONTHDAY|BYMONTH|BYSETPOS)=/.test(x)).join(";");
  return without + dateEnd(p.FREQ, Number(data.slice(5, 7)), day || Number(data.slice(8, 10)));
}

// A repetição de todo mês no fim do mês, que a pessoa escolhe: o último dia («ultimo») ou o último dia útil («util», de segunda a sexta; o feriado
// não muda)
const AT_END = { ultimo: ";BYMONTHDAY=-1", util: ";BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1" };
const END_TEXT = { ultimo: "no último dia", util: "no último dia útil" };

/** "ultimo", "util" ou "" (as outras regras). Em qualquer ordem, e o último dia também como o iPhone escreve (os sete da semana). */
export function monthEnd(rrule) {
  const p = ruleParts(rrule);
  if (p.FREQ !== "MONTHLY" || p.BYMONTH) return "";
  if (p.BYMONTHDAY) return p.BYMONTHDAY === "-1" && !p.BYDAY && (!p.BYSETPOS || p.BYSETPOS === "-1") ? "ultimo" : "";
  if (p.BYSETPOS !== "-1") return "";
  const days = String(p.BYDAY || "").split(",").sort().join();
  return days === "FR,MO,TH,TU,WE" ? "util" : days === "FR,MO,SA,SU,TH,TU,WE" ? "ultimo" : "";
}

/** A regra de todo mês com o fim escolhido; com outra escolha («dia»), sem ele. */
export const withMonthEnd = (rrule, which) =>
  String(rrule).replace(/^RRULE:/i, "").split(";").filter((x) => x && !/^(BYMONTHDAY|BYDAY|BYSETPOS)=/.test(x)).join(";") + (AT_END[which] || "");

/** Como a regra se chama depois do «Todo mês»: "no último dia útil"; as outras, "". */
export const monthEndText = (rrule) => END_TEXT[monthEnd(rrule)] || "";

/** O dia certo no mês de uma data. hoje: na série que começa agora, o que já passou neste mês fica para o que vem. */
export function atMonthEnd(data, which, today = "") {
  if (!AT_END[which] || !dayOnly(data)) return data;
  const end = (month) => {
    const d = new Date(+data.slice(0, 4), month, 0);
    if (which === "util") while (d.getDay() % 6 === 0) d.setDate(d.getDate() - 1);
    return ymd(d);
  };
  const ofThis = end(+data.slice(5, 7));
  return ofThis < today && data >= today ? end(+data.slice(5, 7) + 1) : ofThis;
}
