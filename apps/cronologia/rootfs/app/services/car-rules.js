// O carro pelos quilômetros: a manutenção vence pelo tempo ou pelos quilômetros, o que vier primeiro. As contas do servidor (services/cars.js), da
// tela (car-ui.js) e das ferramentas: quanto o carro anda por mês, quantos quilômetros ele tem hoje e em que dia chega ao limite. Os carros ficam
// em store.data.carros: {id, nome, sensor, por_mes, leituras: [{em: "AAAA-MM-DD", km, de}]}.
import { addEvery, foldText, thousands, ymdOf } from "./kinds.js";
import { fromIsoDay } from "../shared/dates.js";
import { PLENTY } from "../helpers/plenty.js";
import { NAME } from "../shared/text-sizes.js";

export const MAX_CARS = PLENTY;
export const RETURN_DAYS = 30; // o carro que saiu da lista ainda volta, com as leituras
const MAX_GONE = PLENTY;
export const MAX_READINGS = 100_000;
export const KM_MAX = 99_999_999;
export const KM_EVERY = [5000, 10000, 15000]; // os botões do Quilômetros da manutenção; o resto, no Outro
export const EVERY_KM_MIN = 100;
export const EVERY_KM_MAX = 9_999_999;
export const PER_MONTH = [500, 1000, 1500]; // enquanto as leituras não dizem
export const MONTH_MAX = 999_999;
const DAY = 86400000;
const MONTH = 365.25 / 12;
const DIALOG = 365; // o ritmo é o do último ano
const SHORT = 14; // com menos dias entre a primeira e a última leitura, vale o que a pessoa disse
export const STALE_ITEM = 30; // depois de tantos dias, a leitura pede outra
const SLACK = 3; // a data só muda com três dias ou mais de diferença

const between = (a, b) => Math.round((fromIsoDay(b) - fromIsoDay(a)) / DAY);
const more = (s, n) => {
  const d = fromIsoDay(s);
  return ymdOf(new Date(d.getFullYear(), d.getMonth(), d.getDate() + n));
};
const isDay = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s || "") && ymdOf(fromIsoDay(s)) === s;

/** «45.230», "45230 km", 45230.4 -> 45230; o que não é um número de quilômetros, null. */
export function readKm(v, max = KM_MAX) {
  let s = String(v ?? "").toLowerCase().replace(/km|quil[oô]metros?/g, "").replace(/[\s\u00a0]/g, "");
  if (typeof v !== "number") s = s.replace(/\.(?=\d{3}(\D|$))/g, "").replace(",", ".");
  if (!/^\d+(\.\d+)?$/.test(s)) return null;
  const n = Math.round(Number(s));
  return n <= max ? n : null;
}
export const kmText = (n) => `${thousands(Math.round(n))}\u00a0km`;

// ------------------------------------------------------------------ o que se guarda

const cleanName = (s) => String(s || "").replace(/[\s;:]+/g, " ").trim().slice(0, NAME);

export function cleanCars(raw) {
  const out = [];
  for (const c of Array.isArray(raw) ? raw : []) {
    if (!c || typeof c !== "object" || !/^[a-z0-9]{1,16}$/.test(c.id || "") || !cleanName(c.nome) || out.some((x) => x.id === c.id)) continue;
    const readings = new Map();
    for (const l of Array.isArray(c.leituras) ? c.leituras : []) {
      const km = l ? readKm(l.km) : null;
      if (km !== null && isDay(l.em)) readings.set(l.em, { em: l.em, km, ...(l.de === "carro" ? { de: "carro" } : {}) });
    }
    const before = (Array.isArray(c.antes) ? c.antes : []).map(cleanName).filter(Boolean).slice(0, PLENTY);
    out.push({
      id: c.id,
      nome: cleanName(c.nome),
      ...(before.length ? { antes: before } : {}),
      sensor: /^[a-z_]+\.[a-z0-9_]+$/.test(c.sensor || "") ? c.sensor : "",
      por_mes: Math.min(MONTH_MAX, Math.max(1, readKm(c.por_mes) || 1000)),
      leituras: [...readings.values()].sort((a, b) => (a.em < b.em ? -1 : 1)).slice(-MAX_READINGS),
    });
  }
  return out.slice(0, MAX_CARS);
}

/** Os que saíram da lista nos últimos 30 dias (store.data.carros_saidos): o carro inteiro, {saiu: quando, pos: o lugar dele}. */
export function cleanLeft(raw, now = Date.now()) {
  const out = new Map();
  for (const s of Array.isArray(raw) ? raw : []) {
    const at = Date.parse((s && s.saiu) || "");
    const [c] = at > now - RETURN_DAYS * 86400000 ? cleanCars([s]) : [];
    if (!c) continue;
    out.delete(c.id);
    out.set(c.id, { ...c, saiu: new Date(at).toISOString(), pos: Math.min(MAX_CARS, Math.max(0, Math.trunc(Number(s.pos)) || 0)) });
  }
  return [...out.values()].slice(-MAX_GONE);
}

/**
 * O dia em que o app pôs cada manutenção: {"cal|uid": "AAAA-MM-DD"}; com «mao|» na frente, quem escolheu o dia foi a pessoa; com
 * «@AAAA-MM-DD» no fim, a manutenção foi pulada ou nunca foi feita, e esse é o dia dela pelo tempo.
 */
export function cleanStations(raw) {
  const pairs = Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {});
  return Object.fromEntries(pairs.filter(([k, v]) => k.includes("|") && /^(mao\|)?\d{4}-\d{2}-\d{2}(@\d{4}-\d{2}-\d{2})?$/.test(v)).slice(-200));
}

/** O carro da manutenção, pelo nome de agora ou por um que ele já teve. */
export function findCar(cars, name) {
  const n = foldText(name);
  if (!n) return null;
  const l = cars || [];
  return l.find((c) => foldText(c.nome) === n) || l.find((c) => (c.antes || []).some((x) => foldText(x) === n)) || null;
}

// ------------------------------------------------------------------ as contas

export const lastReading = (c) => (c && c.leituras && c.leituras[c.leituras.length - 1]) || null;

/** Quilômetros por dia pelas leituras do último ano, com 14 dias ou mais entre a primeira e a última; sem isso, 0. */
function measuredPerDay(c) {
  const l = (c && c.leituras) || [];
  const end = l[l.length - 1];
  const ini = end && l.find((x) => between(x.em, end.em) <= DIALOG);
  if (ini && between(ini.em, end.em) >= SHORT && end.km > ini.km) return (end.km - ini.km) / between(ini.em, end.em);
  return 0;
}
/** Quanto o carro anda: {porMes, medido}; sem leituras que bastem, o que a pessoa disse. */
export function pace(c) {
  const d = measuredPerDay(c);
  return d ? { porMes: Math.max(1, Math.round(d * MONTH)), medido: true } : { porMes: (c && c.por_mes) || 1000, medido: false };
}
const byDay = (c) => measuredPerDay(c) || pace(c).porMes / MONTH;

/** Quantos quilômetros o carro tem (ou tinha) num dia: entre duas leituras, pela conta das duas; fora delas, pelo ritmo. */
export function kmOnDay(c, when) {
  const l = (c && c.leituras) || [];
  if (!l.length) return null;
  const after = l.findIndex((x) => x.em >= when);
  if (after > 0) {
    const [a, b] = [l[after - 1], l[after]];
    return Math.round(a.km + ((b.km - a.km) * between(a.em, when)) / between(a.em, b.em));
  }
  const base = after === 0 ? l[0] : l[l.length - 1];
  return Math.max(0, Math.round(base.km + byDay(c) * between(base.em, when)));
}

/** O dia em que o carro chega (ou chegou) a esses quilômetros. Sem leitura, null. */
export function kmDay(c, km) {
  const l = (c && c.leituras) || [];
  if (!l.length) return null;
  const passed = l.findIndex((x) => x.km >= km);
  if (passed > 0) {
    const [a, b] = [l[passed - 1], l[passed]];
    return more(a.em, Math.ceil((between(a.em, b.em) * (km - a.km)) / (b.km - a.km)));
  }
  if (passed === 0) return l[0].em;
  const end = l[l.length - 1];
  const days = Math.ceil((km - end.km) / byDay(c) - 1e-6);
  return more(end.em, Math.min(days, 3650));
}

/**
 * A próxima vez de uma manutenção: {dia, por: "tempo"|"km", tempo, km, limite, falta}. tempo e km: o dia de cada conta; limite: a
 * quantos quilômetros; falta: quantos quilômetros faltam hoje (negativo, passou). Sem quilômetros ou sem o carro, só o tempo.
 */
export function nextTime(k, cars, { tempo: duration, hoje: today }) {
  const c = k.km ? findCar(cars, k.carro) : null;
  if (!c || k.kmFeita == null) return { dia: duration, por: "tempo", tempo: duration, km: null };
  const limit = k.kmFeita + k.km;
  const d = kmDay(c, limit);
  if (!d) return { dia: duration, por: "tempo", tempo: duration, km: null, limite: limit };
  const now = kmOnDay(c, today);
  return { dia: d < duration ? d : duration, por: d < duration ? "km" : "tempo", tempo: duration, km: d, limite: limit, falta: limit - now };
}

/** O dia pelo tempo: a última vez mais o A cada (numa pulada ou nunca feita, o que ficou no posto); sem ela, o dia em que o evento está. */
export function byTime(k, starts, gasStation = "") {
  const skipped = gasStation.split("@")[1] || "";
  const last = k.history && k.history[0];
  const d = last ? ymdOf(addEvery(fromIsoDay(last), k.every)) : String(starts).slice(0, 10);
  return skipped > d ? skipped : d;
}

/**
 * Para onde a manutenção vai: {dia, posto}. dia: null quando ela fica onde está; posto: o que guardar. O dia que a pessoa escolheu
 * (outro que não o que o app pôs) fica, até o Feito.
 */
export function whereToPut(k, cars, starts, gasStation, today) {
  const now = String(starts).slice(0, 10);
  const [was, spoken] = gasStation.split("@");
  // a pulada e a que nunca foi feita: o dia pelo tempo só está no evento, e sair dele por causa dos quilômetros o perderia
  const skipped = spoken || (k.history && k.history[0] ? "" : now);
  const end = skipped ? `@${skipped}` : "";
  if (was === `mao|${now}`) return { dia: null, posto: gasStation };
  const { dia: correct } = nextTime(k, cars, { tempo: byTime(k, now, gasStation), hoje: today });
  // o que já venceu fica no dia em que está; o que acabou de vencer vem para hoje, nunca para um dia que passou
  const goes = correct > today ? correct : now > today ? today : now;
  const far = Math.abs(between(now, goes)) >= SLACK || (goes === today && now > today);
  if (!far) return { dia: null, posto: now + end };
  if (was && was !== now) return { dia: null, posto: `mao|${now}${end}` };
  return { dia: goes, posto: goes + end };
}

/**
 * Mais uma leitura (ou a do mesmo dia, trocada): a lista nova. O número não pode ser menor que o de um dia antes nem maior que o de
 * um dia depois: o erro diz qual.
 */
export function withReading(c, { em: at, km, de: src }, today) {
  if (!isDay(at) || at > today) throw new Error("O dia da leitura não pode ser depois de hoje.");
  const n = readKm(km);
  if (n === null) throw new Error("Escreva só o número do painel, como 45.230.");
  const l = c.leituras.filter((x) => x.em !== at);
  const br = (s) => s.split("-").reverse().join("/");
  const before = l.filter((x) => x.em < at).pop();
  const after = l.find((x) => x.em > at);
  if (before && n < before.km) throw new Error(`Em ${br(before.em)} o painel marcava ${kmText(before.km)}. Confira o número.`);
  if (after && n > after.km) throw new Error(`Em ${br(after.em)} o painel marcava ${kmText(after.km)}. Confira o número.`);
  return [...l, { em: at, km: n, ...(src === "carro" ? { de: src } : {}) }].sort((a, b) => (a.em < b.em ? -1 : 1)).slice(-MAX_READINGS);
}

/** Faz quantos dias da última leitura; sem nenhuma, null. */
export const readingAge = (c, today) => (lastReading(c) ? between(lastReading(c).em, today) : null);

// ------------------------------------------------------------------ o carro ligado ao Home Assistant

const KM_OF = { km: 1, mi: 1.609344, m: 0.001 };
/** O número do hodômetro num estado do Home Assistant, em quilômetros; null quando não é um. */
export function kmFromState(st) {
  const f = st && KM_OF[(st.attributes || {}).unit_of_measurement];
  const n = f && /^\d/.test(st.state) ? Number(st.state) * f : NaN;
  return Number.isFinite(n) && n > 0 && n <= KM_MAX ? Math.round(n) : null;
}

const ODOMETER = /odometer|hodometr|odometr|mileage|quilometragem|kilometr|total_distance/;
/** Os sensores que marcam o total de quilômetros: [{id, nome, km}], pelo nome. */
export function odometers(states) {
  return (states || [])
    .filter((s) => /^(sensor|input_number|number)\./.test(s.entity_id) && ODOMETER.test(foldText(`${s.entity_id} ${(s.attributes || {}).friendly_name || ""}`)) && kmFromState(s) !== null)
    .map((s) => ({ id: s.entity_id, nome: String((s.attributes || {}).friendly_name || s.entity_id).slice(0, 80), km: kmFromState(s) }))
    .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"))
    .slice(0, 40);
}
