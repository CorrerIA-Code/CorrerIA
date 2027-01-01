// Vacinas em dia, pelo Calendário Nacional de Vacinação do Ministério da Saúde. Ficam de fora a gestante, quem tem doença crônica, o profissional de
// saúde e os povos indígenas, que têm regras próprias: quem decide a dose é o posto ou o médico. Os pets: a da raiva; as outras, a pessoa põe em Outra
// vacina. Usado pela tela (vaccines-ui.js), pelo servidor (vaccine-notices.js, store.js) e pela IA que lê a caderneta (ai.js).
import defaultValue from "../tables/vaccines.json" with { type: "json" };
import { foldText } from "./kinds.js";
import { NAME } from "../shared/text-sizes.js";

const YMD = /^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/;
const FAR = 144; // meses: a dose de daqui a mais de 12 anos não aparece (a dos 85 anos, para quem tem 40)
const pad = (n) => String(n).padStart(2, "0");

/** O dia mais n meses, no fim do mês quando o dia não existe (31/01 + 1 = 28/02). */
export function sumMonths(day, n) {
  const [a, m, d] = day.split("-").map(Number);
  const t = a * 12 + (m - 1) + n;
  const year = Math.floor(t / 12);
  const month = (t % 12) + 1;
  return `${year}-${pad(month)}-${pad(Math.min(d, new Date(Date.UTC(year, month, 0)).getUTCDate()))}`;
}
export const sumDays = (day, n) => new Date(Date.parse(`${day}T12:00:00Z`) + n * 86400000).toISOString().slice(0, 10);
export const daysUntil = (day, today) => Math.round((Date.parse(`${day}T12:00:00Z`) - Date.parse(`${today}T12:00:00Z`)) / 86400000);
const larger = (a, b) => (a > b ? a : b);

// O calendário que vale agora: o que veio com o módulo ou o mais novo que o servidor baixou (shared/tables/vaccines.json). Cada dose diz a idade em meses
// (de, até antes de ate), os dias desde a anterior (int) e o mínimo de dias quando o prazo aperta (min).
let calendarCal = defaultValue.data;
let REPEATS = new Set();
let A_SINGLE = new Map();

/** O calendário baixado confere? Lança um erro no que não dá para usar: uma dose errada aqui vira uma criança sem vacina. */
export function checkCalendar(data) {
  const text = (v) => typeof v === "string" && v.length <= 80;
  const months = (v) => Number.isInteger(v) && v >= 0 && v <= 1800;
  const days = (v) => v === undefined || (Number.isInteger(v) && v >= 0 && v <= 3700);
  const need = (ok, what) => {
    if (!ok) throw new Error(`vacinas: ${what}`);
  };
  need(data && Number.isInteger(data.ano) && data.ano >= 2026 && text(data.versao), "o ano");
  need(Array.isArray(data.series) && data.series.length >= 12 && data.series.length <= 60, "as séries");
  const ids = new Set();
  const fresh = (id) => /^[a-z][a-z0-9]{1,14}(:\d)?$/.test(id) && !ids.has(id) && !!ids.add(id);
  for (const s of data.series) {
    need(text(s.nome) && s.nome && text(s.contra) && Array.isArray(s.doses) && s.doses.length, "uma série");
    for (const d of s.doses) need(fresh(d.id) && text(d.dose) && d.dose && months(d.de) && months(d.ate) && d.de < d.ate && days(d.int) && days(d.min) && (d.min || 0) <= (d.int || 0), `a dose ${d.id}`);
  }
  for (const s of data.series) for (const d of s.doses) need(d.depois === undefined || ids.has(d.depois), `a dose ${d.id}`);
  const again = [...(Array.isArray(data.periodicas) ? data.periodicas : []), data.pets];
  need(again.length >= 2, "as que se repetem");
  for (const v of again) need(v && fresh(v.id) && text(v.nome) && v.nome && text(v.dose) && Number.isInteger(v.cada) && v.cada > 0 && v.cada <= 240 && Array.isArray(v.faixas) && v.faixas.length && v.faixas.every(([a, b]) => months(a) && months(b) && a < b), "uma que se repete");
  for (const id of ["penta:3", "fa:1", "fa:2", "scr:1", "dtp:2", "dt", "gripe"]) need(ids.has(id), `falta ${id}`); // as contas daqui falam delas
}

/** Passa a usar este calendário. */
export function useCalendar(data) {
  calendarCal = data;
  REPEATS = new Set([...data.periodicas.map((v) => v.id), data.pets.id]);
  A_SINGLE = new Map(data.series.flatMap((s) => s.doses.map((d) => [d.id, { ...d, nome: s.nome }])));
}
useCalendar(defaultValue.data);

/** «outubro de 2026»: a versão do calendário que está valendo. */
export const calendarVersion = () => calendarCal.versao;

/** Para a IA que lê a caderneta: [id, «Penta, 1ª dose»]. */
export const toRead = () => [...A_SINGLE.keys(), ...REPEATS].map((id) => [id, nameOf(id)]);
export const known = (id) => A_SINGLE.has(id) || REPEATS.has(id);
export const repeats = (id) => REPEATS.has(id) || /^x\d+$/.test(id);
/** «Penta, 1ª dose»; das que se repetem, só o nome. */
export const nameOf = (id) => (A_SINGLE.has(id) ? `${A_SINGLE.get(id).nome}, ${A_SINGLE.get(id).dose}` : ([...calendarCal.periodicas, calendarCal.pets].find((v) => v.id === id) || { nome: "" }).nome);

// ---- o que se guarda: people[nome].nasc, .vac {id: "AAAA-MM-DD" | "sim" (sem o dia) | "nao" (não precisa) | [as que se repetem]} e .vacx
const mark1 = (v) => (v === "sim" || v === "nao" || (typeof v === "string" && YMD.test(v)) ? v : "");
const dates = (l) => [...new Set((Array.isArray(l) ? l : []).filter((v) => v === "sim" || (typeof v === "string" && YMD.test(v))))].sort((a, b) => (a === "sim" ? -1 : b === "sim" ? 1 : a < b ? -1 : 1)).slice(-30);
const UNITS = { dias: 0, semanas: 0, meses: 1, anos: 12 };

/** {nasc, vac, vacx} do que veio da tela ou do arquivo; só o que vale. */
export function cleanVaccines(v = {}) {
  const out = {};
  if (typeof v.nasc === "string" && YMD.test(v.nasc)) out.nasc = v.nasc;
  const vac = {};
  for (const [id, m] of Object.entries(v.vac && typeof v.vac === "object" ? v.vac : {})) {
    if (REPEATS.has(id)) {
      const l = m === "nao" ? "nao" : dates(m);
      if (l.length) vac[id] = l;
    } else if (A_SINGLE.has(id) && mark1(m)) vac[id] = m;
  }
  if (Object.keys(vac).length) out.vac = vac;
  const vacx = [];
  for (const x of (Array.isArray(v.vacx) ? v.vacx : []).slice(0, 30)) {
    const name = String((x && x.nome) || "").replace(/\s+/g, " ").trim().slice(0, NAME);
    if (!name || !/^x\d{1,4}$/.test(x.id) || vacx.some((y) => y.id === x.id)) continue;
    const n = Math.round(Number(x.cada && x.cada.n));
    vacx.push({
      id: x.id,
      nome: name,
      datas: dates(x.datas),
      ...(typeof x.para === "string" && YMD.test(x.para) ? { para: x.para } : {}),
      ...(n >= 1 && n <= 999 && x.cada.unit in UNITS ? { cada: { n, unit: x.cada.unit } } : {}),
    });
  }
  if (vacx.length) out.vacx = vacx;
  return out;
}

/** Marca (ou, com valor "", desmarca) uma dose: {vac, vacx} novos, sem mexer no que veio. A que se repete ganha (ou perde) a última. */
export function brand(p, id, value) {
  const swap = (was) => (value === "nao" ? "nao" : value ? dates([...(Array.isArray(was) ? was : []), value]) : (Array.isArray(was) ? was : []).slice(0, -1));
  const vac = { ...(p.vac || {}) };
  let vacx = p.vacx || [];
  if (/^x\d+$/.test(id)) {
    vacx = vacx.map((x) => {
      if (x.id !== id) return x;
      const { para: to, ...rest } = x;
      return { ...rest, datas: value === "nao" ? x.datas : swap(x.datas) };
    });
  } else if (REPEATS.has(id)) vac[id] = swap(vac[id]);
  else vac[id] = value;
  if (!vac[id] || !vac[id].length) delete vac[id];
  return { vac, vacx };
}

// ---- a conta
const last = (v) => (Array.isArray(v) ? [...v].reverse().find((x) => x !== "sim") || "" : "");
const took = (v) => !!v && v !== "nao" && v.length > 0;
const eachText = ({ n, unit }) => (n === 1 ? { dias: "Todo dia", semanas: "Toda semana", meses: "Todo mês", anos: "Todo ano" }[unit] : `A cada ${n} ${unit}`);
const sumEach = (day, { n, unit }) => (UNITS[unit] ? sumMonths(day, n * UNITS[unit]) : sumDays(day, n * (unit === "semanas" ? 7 : 1)));

/** A dose vale para esta pessoa? (o limite de idade é conferido à parte) */
function fits(id, i, vac, birth, today) {
  if (id === "fa:2") {
    // só para quem tomou a 1ª antes dos 5 anos
    const five = sumMonths(birth, 60);
    const v = vac["fa:1"];
    return YMD.test(v || "") ? v < five : v !== "nao" && today < five;
  }
  if (id.startsWith("hb:")) return today >= sumMonths(birth, 84) && i >= ["penta:1", "penta:2", "penta:3"].filter((k) => took(vac[k])).length;
  return true;
}

function ofSeriesList(p, today, out) {
  const vac = p.vac || {};
  for (const s of calendarCal.series) {
    let before = "";
    let first = true;
    let lost = false;
    s.doses.forEach((d, i) => {
      const row = { id: d.id, nome: s.nome, contra: s.contra, dose: d.dose, idade: d.de };
      const v = vac[d.id];
      if (v) {
        out.push({ ...row, feita: v, grupo: "feitas" });
        before = v;
        return;
      }
      if (lost || !fits(d.id, i, vac, p.nasc, today)) return;
      const until = sumMonths(p.nasc, d.ate);
      const age = sumMonths(p.nasc, d.de);
      const since = d.depois ? vac[d.depois] : before;
      let when = age;
      if (YMD.test(since || "")) {
        when = larger(age, sumDays(since, d.int || 0));
        if (when >= until) when = larger(age, sumDays(since, d.min || 0));
      }
      if (when > sumMonths(today, FAR)) return;
      if (today >= until || when >= until) {
        lost = lost || !!s.emOrdem;
        return;
      }
      // dos 30 aos 59 anos, a tríplice viral é uma dose só
      if (d.id === "scr:1" && today >= sumMonths(p.nasc, 360)) row.dose = "Dose única";
      out.push({ ...row, quando: when, ate: until, grupo: when <= today ? "conferir" : "proximas", vez: first });
      first = false;
    });
  }
}

function fromPeriodic(v, p, today, out) {
  const vac = p.vac || {};
  const was = vac[v.id];
  const row = { id: v.id, nome: v.nome, contra: v.contra, dose: v.dose, repete: true };
  const latest = last(was);
  if (took(was) || was === "nao") out.push({ ...row, feita: was === "nao" ? "nao" : latest || "sim", grupo: "feitas", semData: was !== "nao" && !latest });
  if (was === "nao" || (took(was) && !latest)) return; // sem o dia da última, não dá para saber a próxima
  let when = latest ? sumMonths(latest, v.cada) : "";
  if (v.id === "dt" && !latest && YMD.test(vac["dtp:2"] || "")) when = sumMonths(vac["dtp:2"], v.cada);
  // a criança que toma a da gripe pela primeira vez toma a 2ª dose 30 dias depois
  if (v.id === "gripe" && latest && was.length === 1 && today < sumMonths(p.nasc, 72) && daysUntil(latest, today) > -180) {
    when = sumDays(latest, 30);
    row.dose = "2ª dose";
  }
  if (!p.nasc) when = when || today; // o pet sem a data de nascimento
  else {
    // dentro de uma das idades; a que começa daqui a mais de um ano espera
    const f = v.faixas.map(([a, b]) => [sumMonths(p.nasc, a), sumMonths(p.nasc, b)]).find(([, b]) => (when || today) < b);
    if (!f) return;
    if (!when || when < f[0]) when = f[0];
    if (!latest && v.id !== "dt" && when > sumMonths(today, 12)) return;
    if (!latest && v.id === "dt" && !vac["dtp:2"] && when > sumMonths(today, 12)) return;
  }
  out.push({ ...row, quando: when, grupo: when <= today ? "conferir" : "proximas", vez: true });
}

/**
 * As doses de uma pessoa ou de um pet: [{id, nome, contra, dose, idade, grupo, feita, quando, ate, vez}]. grupo: "conferir" (já passou da
 * idade e não está marcada), "proximas" ou "feitas"; vez: a primeira que falta da série, a única que vira aviso.
 */
export function dosesOf(p, today) {
  const out = [];
  if (p.pet) {
    if (p.perfil !== "outro") fromPeriodic(calendarCal.pets, p, today, out);
  } else if (p.nasc) {
    ofSeriesList(p, today, out);
    for (const v of calendarCal.periodicas) fromPeriodic(v, p, today, out);
  }
  for (const x of p.vacx || []) {
    const row = { id: x.id, nome: x.nome, contra: "", dose: x.cada ? eachText(x.cada) : "", repete: true, minha: true };
    const latest = last(x.datas);
    if (x.datas.length) out.push({ ...row, feita: latest || "sim", grupo: "feitas", semData: !latest && !!x.cada });
    const when = x.para || (x.cada && latest ? sumEach(latest, x.cada) : "");
    if (when) out.push({ ...row, quando: when, grupo: when <= today ? "conferir" : "proximas", vez: true });
    else if (!x.datas.length) out.push({ ...row, quando: today, grupo: "conferir", vez: true });
  }
  const order = (a, b) => (a.quando || "").localeCompare(b.quando || "") || a.nome.localeCompare(b.nome, "pt-BR");
  const recent = (a, b) => (YMD.test(b.feita) ? b.feita : "").localeCompare(YMD.test(a.feita) ? a.feita : "") || a.nome.localeCompare(b.nome, "pt-BR");
  return [...out.filter((d) => d.grupo === "conferir").sort(order), ...out.filter((d) => d.grupo === "proximas").sort(order), ...out.filter((d) => d.grupo === "feitas").sort(recent)];
}

/** Já começou a marcar (ou é bebê de até 3 meses, ou pet): só então o que passou da idade vira pendência no Agora e no aviso. */
export const started = (p, today) => !!p.pet || !!(p.vac && Object.keys(p.vac).length) || !!(p.vacx && p.vacx.length) || (!!p.nasc && today < sumMonths(p.nasc, 3));

/** O que pede uma ação: [{quem, pet, doses}], do que passou ou vence em até `dias`. */
export function pendingItems(people, today, days = 14) {
  const until = sumDays(today, days);
  return Object.entries(people || {})
    .filter(([, p]) => started(p, today) && (!p.pet || p.vac || p.vacx))
    .map(([who, p]) => ({ quem: who, pet: !!p.pet, doses: dosesOf(p, today).filter((d) => d.vez && d.quando <= until) }))
    .filter((x) => x.doses.length)
    .sort((a, b) => a.doses[0].quando.localeCompare(b.doses[0].quando) || a.quem.localeCompare(b.quem, "pt-BR"));
}

// ---- os textos
export const brDate = (d) => `${d.slice(8)}/${d.slice(5, 7)}/${d.slice(0, 4)}`;
/** «4 meses», «72 anos»: abaixo de 2 anos, em meses. */
export const ageWords = (m) => (m < 1 ? "menos de 1 mês" : m === 1 ? "1 mês" : m < 24 ? `${m} meses` : `${Math.floor(m / 12)} anos`);
/** «aos 15 meses», «aos 4 anos», «ao nascer». */
export const ageText = (m) => (!m ? "ao nascer" : `aos ${ageWords(m)}`);
/** A idade de hoje em meses completos; null sem a data ou com uma data depois de hoje. */
export function ageMonths(birth, today) {
  if (typeof birth !== "string" || !YMD.test(birth) || birth > today) return null;
  const [[y, m], [ty, tm]] = [birth, today].map((d) => d.split("-").map(Number));
  const n = (ty - y) * 12 + tm - m;
  return sumMonths(birth, n) > today ? n - 1 : n;
}
/** De quem é o nascimento novo que passa de hoje, ou "". O que já estava guardado não impede de salvar o resto. */
export function birthAhead(people, kept, today) {
  const late = Object.entries(people || {}).find(([name, p]) => p && typeof p.nasc === "string" && p.nasc > today && p.nasc !== ((kept || {})[name] || {}).nasc);
  return late ? late[0] : "";
}
/** «hoje», «amanhã», «em 5 dias»; o que passou, "". */
export function whenText(day, today) {
  const n = daysUntil(day, today);
  return n < 0 ? "" : n === 0 ? "hoje" : n === 1 ? "amanhã" : n <= 14 ? `em ${n}\u00a0dias` : `em ${brDate(day)}`;
}
/** «Penta, Rotavírus e mais 2», sem repetir. */
export function listNamesOf(doses, max = 3) {
  const l = [...new Set(doses.map((d) => d.nome))];
  return l.length > max ? `${l.slice(0, max - 1).join(", ")} e mais ${l.length - max + 1}` : l.length > 1 ? `${l.slice(0, -1).join(", ")} e ${l[l.length - 1]}` : l[0] || "";
}
/** Embaixo do nome, em Mais › Família: o que falta marcar ou a próxima. */
export function summaryOf(p, today) {
  const l = dosesOf(p, today);
  const check = l.filter((d) => d.grupo === "conferir");
  const nxt = l.filter((d) => d.grupo === "proximas");
  if (!p.pet && !p.nasc && !l.length) return "Falta a data de nascimento";
  if (check.length) return `${check.length} para marcar`;
  if (nxt.length) return `Em dia · ${listNamesOf(nxt.filter((d) => d.quando === nxt[0].quando), 2)} ${whenText(nxt[0].quando, today)}`;
  return l.length ? "Em dia" : "Nenhuma vacina";
}
/** O nome (ou o id) dito pela pessoa ou por outra IA vira a dose que falta; sem achar, null. */
export function finds(doses, spoken) {
  const d = foldText(String(spoken || "")).trim();
  if (!d) return null;
  const isEqual = doses.find((x) => x.id === String(spoken).trim());
  if (isEqual) return isEqual;
  const has = (x) => foldText(`${x.nome} ${x.contra} ${x.dose}`);
  return doses.find((x) => foldText(x.nome) === d) || doses.find((x) => foldText(`${x.nome} ${x.dose}`) === d) || doses.find((x) => d.split(/[\s,]+/).filter(Boolean).every((w) => has(x).includes(w))) || null;
}
