// Feriados nacionais. A lista vem da BrasilAPI (shared/holidays-api.js guarda por ano em /data e passa por definir); o ano que não veio é calculado
// aqui, com as datas da tabela shared/tables/holidays.json: as fixas e as contadas da Páscoa. O app nunca depende da internet para isso. A mesma conta
// do holidays.py do GerencIA. Puro (sem módulos do Node): o servidor e a tela usam. O mesmo arquivo no CronologIA e no ResolvIA.
import bundled from "../tables/holidays.json" with { type: "json" };

const pad = (n) => String(n).padStart(2, "0");
const ymdOf = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const dateOf = (s) => {
  const [y, m, d] = String(s).slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
};
const RE_DAY = /^\d{4}-\d{2}-\d{2}/;

let rules = bundled.data;

/** A tabela baixada confere? Lança um erro no que não dá para usar. */
export function checkHolidays(data) {
  const isName = (v) => typeof v === "string" && v.trim() && v.length <= 60;
  const isYear = (v) => v === undefined || (Number.isInteger(v) && v >= 1900 && v <= 2200);
  const { fixos: recurrings, da_pascoa: moving } = data && typeof data === "object" ? data : {};
  if (!Array.isArray(recurrings) || recurrings.length < 5 || recurrings.length > 30 || !recurrings.every((f) => f && /^(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/.test(f.dia) && isName(f.nome) && isYear(f.desde))) throw new Error("feriados: as datas fixas");
  if (!Array.isArray(moving) || moving.length > 15 || !moving.every((f) => f && Number.isInteger(f.dias) && Math.abs(f.dias) <= 100 && isName(f.nome))) throw new Error("feriados: os que dependem da Páscoa");
}

/** Passa a calcular com esta tabela; sem ela, com a que veio com o módulo. */
export function useHolidays(data) {
  rules = data || bundled.data;
  calc.clear();
}
/** A tabela que vale agora, para o servidor mandar à tela. */
export const holidayRules = () => rules;

/** O domingo de Páscoa do ano (AAAA-MM-DD; o cálculo de Meeus, o gregoriano). */
export function easter(a) {
  const g = a % 19;
  const b = Math.floor(a / 100);
  const c = a % 100;
  const h = (19 * g + b - Math.floor(b / 4) - Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3) + 15) % 30;
  const l = (32 + 2 * (b % 4) + 2 * Math.floor(c / 4) - h - (c % 4)) % 7;
  const m = Math.floor((g + 11 * h + 22 * l) / 451);
  const n = h + l - 7 * m + 114;
  return ymdOf(new Date(a, Math.floor(n / 31) - 1, (n % 31) + 1));
}

const calc = new Map();
/** {AAAA-MM-DD: nome} dos feriados nacionais do ano, sem internet. */
export function computed(a) {
  if (!calc.has(a)) {
    const p = dateOf(easter(a));
    const out = {};
    for (const { dias: days, nome: name } of rules.da_pascoa) out[ymdOf(new Date(p.getFullYear(), p.getMonth(), p.getDate() + days))] = name;
    for (const { dia: day, nome: name, desde: since = 0 } of rules.fixos) if (a >= since) out[`${a}-${day}`] = name; // Tiradentes na Páscoa
    calc.set(a, Object.fromEntries(Object.entries(out).sort(([x], [y]) => x.localeCompare(y))));
  }
  return calc.get(a);
}

let fromApi = {};
/** Os da BrasilAPI, {ano: {AAAA-MM-DD: nome}}; o ano que não é uma lista de datas fica de fora. Devolve os anos aceitos. */
export function assign(mapData) {
  fromApi = {};
  for (const [a, l] of Object.entries(mapData && typeof mapData === "object" ? mapData : {})) {
    if (!/^\d{4}$/.test(a) || !l || typeof l !== "object" || Array.isArray(l)) continue;
    const ok = Object.entries(l).filter(([d, n]) => d.startsWith(`${a}-`) && RE_DAY.test(d) && typeof n === "string" && n.trim());
    if (ok.length) fromApi[Number(a)] = Object.fromEntries(ok.map(([d, n]) => [d.slice(0, 10), n.trim().slice(0, 60)]));
  }
  return Object.keys(fromApi).map(Number);
}

/** Os anos que vieram da BrasilAPI, como assign() recebe. */
export const fromApiNow = () => ({ ...fromApi });

export const ofYear = (a) => fromApi[a] || computed(a);

/** O nome do feriado nacional no dia (Date ou AAAA-MM-DD); "" se não é feriado. */
export function holiday(d) {
  const s = d instanceof Date ? ymdOf(d) : String(d || "");
  return RE_DAY.test(s) ? ofYear(Number(s.slice(0, 4)))[s.slice(0, 10)] || "" : "";
}

/** De segunda a sexta e sem feriado. */
export function businessDay(d) {
  const x = d instanceof Date ? d : dateOf(d);
  return x.getDay() !== 0 && x.getDay() !== 6 && !holiday(x);
}

/** [{data, nome}] dos feriados de `de` a `ate` (AAAA-MM-DD, os dois inclusive). */
export function between(src, until) {
  const out = [];
  if (!RE_DAY.test(src || "") || !RE_DAY.test(until || "") || until < src) return out;
  for (let a = Number(src.slice(0, 4)); a <= Number(until.slice(0, 4)); a++) {
    for (const [data, name] of Object.entries(ofYear(a))) if (data >= src.slice(0, 10) && data <= until.slice(0, 10)) out.push({ data, nome: name });
  }
  return out;
}

/** Os próximos n feriados a partir de `desde` (Date ou AAAA-MM-DD, inclusive). */
export function upcoming(since = new Date(), n = 5) {
  const d = since instanceof Date ? ymdOf(since) : String(since).slice(0, 10);
  const a = Number(d.slice(0, 4));
  return between(d, `${a + 1}-12-31`).slice(0, Math.max(0, n));
}
