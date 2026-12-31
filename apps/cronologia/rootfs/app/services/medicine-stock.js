// «Quanto resta do remédio»: o que há em casa de cada remédio de cada pessoa. O número é opcional; com ele, cada Tomei tira a dose, o Desfazer
// devolve, o Pular não mexe, e com 5 dias ou menos o Agora diz «Acaba em 5 dias». A chave é a das Informações médicas (o nome e quem toma,
// ai/medicine-info.js): os horários do mesmo remédio dividem a mesma caixa. A tela usa este arquivo também: nada do Node aqui.
import { thousands } from "./kinds.js";
import { fold } from "../shared/text.js";
import { NAME } from "../shared/text-sizes.js";

export const RUNNING_OUT = 5; // dias
export const HAS_MAX = 9_999_999;
export const LEAVE_MAX = 99_999;
const DAYS_AHEAD = 400;
const DAY = 86400000;
const EPS = 0.01; // 1/3 de comprimido: três doses acabam com um

const thousand = (n) => Math.round(n * 1000) / 1000;
const noAccent = (s) => fold(String(s || "").replace(/½/g, " 1/2").replace(/¼/g, " 1/4").replace(/¾/g, " 3/4"));

/** O número que a pessoa escreve («30», «7,5»), de min a max, com até 3 casas; null se não é um número. */
export function numberOf(v, max = HAS_MAX, min = 0) {
  const written = String(v == null ? "" : v).trim();
  // o ponto de «1.200» separa os milhares; o de «0.125», depois do zero, são as casas
  const t = (typeof v === "number" || /^0+\./.test(written) ? written : written.replace(/\.(?=\d{3}(\D|$))/g, "")).replace(",", ".");
  if (!/^\d+(\.\d+)?$/.test(t)) return null;
  const n = thousand(Number(t));
  return Number.isFinite(n) && n >= min && n <= max ? n : null;
}

// o que se conta: como a pessoa escreve (sem acento), o singular e o plural da tela
const UNITS = [
  ["comprimidos?|comps?|cps?|cprs?", "comprimido", "comprimidos"],
  ["capsulas?|caps?", "cápsula", "cápsulas"],
  ["gotas?|gts?", "gota", "gotas"],
  ["mls?|mililitros?", "ml", "ml"],
  ["canetas?", "caneta", "canetas"],
  ["ampolas?", "ampola", "ampolas"],
  ["saches?", "sachê", "sachês"],
  ["envelopes?", "envelope", "envelopes"],
  ["drageas?", "drágea", "drágeas"],
  ["pastilhas?", "pastilha", "pastilhas"],
  ["tabletes?", "tablete", "tabletes"],
  ["gomas?", "goma", "gomas"],
  ["adesivos?", "adesivo", "adesivos"],
  ["supositorios?", "supositório", "supositórios"],
  ["injec(?:ao|oes)", "injeção", "injeções"],
  ["seringas?", "seringa", "seringas"],
  ["aplicac(?:ao|oes)", "aplicação", "aplicações"],
  ["inalac(?:ao|oes)", "inalação", "inalações"],
  ["jatos?", "jato", "jatos"],
  ["borrifadas?", "borrifada", "borrifadas"],
  ["puffs?", "puff", "puffs"],
  ["colher(?:es)?", "colher", "colheres"],
  ["medidas?", "medida", "medidas"],
  ["scoops?", "scoop", "scoops"],
  ["flaconetes?", "flaconete", "flaconetes"],
  ["pipetas?", "pipeta", "pipetas"],
  ["petiscos?", "petisco", "petiscos"],
  ["unidades?|unids?|un", "unidade", "unidades"],
  ["doses?", "dose", "doses"],
];
const NAMES = { um: 1, uma: 1, dois: 2, duas: 2, tres: 3, quatro: 4, cinco: 5, seis: 6, sete: 7, oito: 8, nove: 9, dez: 10, meio: 0.5, meia: 0.5 };
const PART = "\\d+ ?/ ?\\d+|mei[oa]";
const HOW_MUCH = `(${PART}|\\d+(?:[.,]\\d+)?|${Object.keys(NAMES).join("|")})(?: ?(?:e |\\+ ?)?(${PART}))?`;
const WITH_UNIT = new RegExp(`(?:^|[^\\w/.,])${HOW_MUCH} ?(?:de )?(${UNITS.map(([r]) => r).join("|")})(?![\\w/])(?: e (${PART})(?![\\w/]))?`);
const JUST_THE_NUMBER = new RegExp(`^${HOW_MUCH}$`);

const value = (t) => {
  if (!t) return 0;
  if (t in NAMES) return NAMES[t];
  const [a, b] = t.split("/").map((x) => Number(x.trim().replace(",", ".")));
  return b === undefined ? a : b ? a / b : 0;
};

/**
 * Quanto sai em cada dose, lido do que está escrito nela: «1 comprimido», «3/4 de comprimido», «um comprimido e meio», «5 ml»,
 * «10 gotas» → {n, un, uns} (a unidade, no singular e no plural; "" quando a dose é só um número). «50 mg», «2.000 UI» e o que
 * não tem número não dizem quantos saem da caixa: null, e a tela pergunta.
 */
export function howMuchGoes(dose) {
  const t = noAccent(dose);
  const m = WITH_UNIT.exec(t);
  const so = m ? null : JUST_THE_NUMBER.exec(t);
  if (!m && !so) return null;
  const [, a, b, unit, c] = m || so;
  const n = thousand(value(a) + value(b) + value(c));
  if (!(n > 0) || n > LEAVE_MAX) return null;
  const u = unit ? UNITS.find(([r]) => new RegExp(`^(?:${r})$`).test(unit)) : null;
  return { n, un: u ? u[1] : "", uns: u ? u[2] : "" };
}

/** O que sai de verdade numa dose: o que ela diz ou, sem quantidade, o que a pessoa escreveu (sem nada, 1). */
export const leavesDose = (dose, leaves) => (howMuchGoes(dose) || { n: leaves > 0 ? leaves : 1 }).n;

const txt = (v, max) => (typeof v === "string" ? v.replace(/\s+/g, " ").trim().slice(0, max) : "");
const when = (v) => (typeof v === "string" && Number.isFinite(Date.parse(v)) ? v : null);

/** Como fica gravado (no banco, estoque): null se não confere. */
export function cleanStock(v) {
  if (!v || typeof v !== "object") return null;
  const name = txt(v.nome, 120);
  const has = numberOf(v.tem);
  if (!name || has == null) return null;
  const leaves = numberOf(v.sai, LEAVE_MAX);
  return { nome: name, quem: txt(v.quem, NAME), tem: has, ...(leaves ? { sai: leaves } : {}), em: when(v.em) || new Date(0).toISOString() };
}

/** O que a dose tira, sem passar do que há: {tem, saiu}. */
export function strip(has, n) {
  const hasLeft = thousand(Math.min(has, n));
  const remains = thousand(has - hasLeft);
  return { tem: remains < EPS ? 0 : remains, saiu: hasLeft };
}
export const total = (has, n) => Math.min(HAS_MAX, thousand(has + n));

const ymd = (ms) => {
  const d = new Date(ms);
  return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
};

/**
 * Em quantos dias acaba: até o dia da primeira dose que não dá mais. doses: [{start (ms), n}], as que faltam tomar, na ordem.
 * null: dá para todas (o tratamento acaba antes da caixa) ou não há nenhuma marcada.
 */
export function runsOutIn(has, doses, now) {
  let remains = has;
  for (const d of doses) {
    remains -= d.n;
    if (remains < -EPS) return Math.max(0, Math.round((ymd(d.start) - ymd(now)) / DAY));
  }
  return null;
}

/**
 * O que a tela mostra: uma linha por remédio com o número preenchido e que está na agenda. dias: em quantos dias acaba (null: dá
 * para todas as doses); acaba: 5 dias ou menos. chaveDe(nome, quem): a do ai/medicine-info.js. As doses de hoje já marcadas, também as
 * puladas, não contam.
 */
export function homeStock({ estoque: stock = {}, occurrences, checks = {}, chaveDe: keyOf, now = Date.now() }) {
  if (!Object.keys(stock).length) return [];
  const today = new Date(now);
  const t0 = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  const end = t0 + DAYS_AHEAD * DAY;
  const src = new Map();
  for (const o of occurrences) {
    if (o.k.kind !== "remedio") continue;
    const key = keyOf(o.raw.summary, o.k.who);
    const e = stock[key];
    if (!e) continue;
    let x = src.get(key);
    if (!x) src.set(key, (x = { doses: [], un: null }));
    const leaves = howMuchGoes(o.k.dose);
    if (leaves && leaves.un && !x.un) x.un = leaves;
    if (o.start >= t0 && o.start < end && !checks[o.key]) x.doses.push({ start: o.start, n: leaves ? leaves.n : e.sai || 1 });
  }
  return [...src]
    .map(([key, x]) => {
      const e = stock[key];
      const days = runsOutIn(e.tem, x.doses.sort((a, b) => a.start - b.start), now);
      return { chave: key, nome: e.nome, quem: e.quem, tem: e.tem, ...(e.sai ? { sai: e.sai } : {}), un: x.un ? x.un.un : "", uns: x.un ? x.un.uns : "", dias: days, acaba: days != null && days <= RUNNING_OUT };
    })
    .sort((a, b) => (a.dias ?? 1e9) - (b.dias ?? 1e9) || a.nome.localeCompare(b.nome, "pt-BR") || a.quem.localeCompare(b.quem, "pt-BR"));
}

/** «Acabou», «Acaba hoje», «Acaba amanhã», «Acaba em 5 dias»; "" quando dá para todas as doses. */
export const runsOutText = ({ tem: has, dias: days }) => (days == null ? "" : has === 0 ? "Acabou" : days === 0 ? "Acaba hoje" : days === 1 ? "Acaba amanhã" : `Acaba em ${days} dias`);

/** «12 comprimidos», «1 cápsula», «7,5 ml»; sem a unidade, só o número. */
export function howMuchText(n, { un: unit = "", uns: ones = "" } = {}) {
  const [i, c] = String(Math.round(Number(n || 0) * 100) / 100).split(".");
  const t = `${thousands(i)}${c ? `,${c}` : ""}`;
  return unit ? `${t} ${n > 0 && n <= 1 ? unit : ones}` : t;
}
