// Peso, pressão e temperatura de cada pessoa e pet. Puro: a tela, o servidor e a folha do médico usam as mesmas contas. O app guarda e mostra o
// número; nunca diz se está bom ou ruim.
import { foldText } from "./kinds.js";
import { PLENTY } from "../helpers/plenty.js";
import { NAME } from "../shared/text-sizes.js";

const DAY = 86400000;
const MAX = 100_000; // por pessoa: décadas de três medidas por dia
/** v (e w, a mínima da pressão): o menor e o maior que valem; casas: quantas depois da vírgula. */
export const KINDS = {
  peso: { nome: "Peso", icone: "weight", un: "kg", de: 0.05, ate: 500, casas: 3 },
  pressao: { nome: "Pressão", icone: "activity", un: "mmHg", de: 40, ate: 300, casas: 0 },
  temperatura: { nome: "Temperatura", icone: "thermometer", un: "°C", de: 25, ate: 45, casas: 1 },
};
export const WHICH_ONES = Object.keys(KINDS);

const pad = (n) => String(n).padStart(2, "0");
const arr = (n, homes) => Math.round(n * 10 ** homes) / 10 ** homes;
const onTheMinute = (ms) => new Date(Math.floor(ms / 60000) * 60000).toISOString();
/** 62.4 → «62,4»; sem zeros à toa. */
export const number = (n) => String(n).replace(".", ",");
/** «62,4 kg», «120/80», «37,8 °C»; o espaço não quebra a linha. */
export const text = (m) => (m.t === "pressao" ? `${m.v}/${m.w}` : `${number(m.v)}\u00a0${KINDS[m.t].un}`);

/** O que a pessoa escreveu: «62,4» → 62.4; o que não é número, NaN. */
export const readNumber = (s) => {
  const t = String(s ?? "").trim().replace(",", ".");
  return /^\d+(\.\d+)?$/.test(t) ? Number(t) : NaN;
};

/** {t, v, w} conferido e arredondado, ou {erro}. A pressão dita «12 por 8» vira 120/80. */
export function checks({ t, v, w }) {
  const k = KINDS[t];
  if (!k) return { erro: "Escolha peso, pressão ou temperatura." };
  if (t !== "pressao") {
    const n = arr(Number(v), k.casas);
    return n >= k.de && n <= k.ate ? { t, v: n } : { erro: `${k.nome}: de ${number(k.de)} a ${k.ate} ${k.un}.` };
  }
  const cm = Number(v) > 0 && Number(v) <= 30 && Number(w) > 0 && Number(w) <= 20 ? 10 : 1;
  const [a, b] = [Math.round(Number(v) * cm), Math.round(Number(w) * cm)];
  return a >= k.de && a <= k.ate && b >= 20 && b < a ? { t, v: a, w: b } : { erro: "Pressão: a máxima e a mínima, como 120 e 80." };
}

/** O arquivo conferido: {nome: [{id, t, v, w, em, de}]}, da mais antiga para a mais nova; de "cel": veio do celular. */
export function cleanMeasures(raw) {
  const out = {};
  for (const [name, l] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(0, PLENTY)) {
    const n = name.trim().slice(0, NAME);
    const ids = new Set();
    const good = (Array.isArray(l) ? l : []).flatMap((m) => {
      const at = Date.parse(m && m.em);
      const c = m && Number.isFinite(at) && /^[a-z0-9]{1,16}$/.test(m.id || "") && !ids.has(m.id) ? checks(m) : { erro: "x" };
      if (c.erro) return [];
      ids.add(m.id);
      return [{ id: m.id, ...c, em: new Date(at).toISOString(), ...(m.de === "cel" ? { de: "cel" } : {}) }];
    });
    if (n && good.length) out[n] = good.sort(byDay).slice(-MAX);
  }
  return out;
}
const byDay = (a, b) => a.em.localeCompare(b.em);

/** A última medida que cada sensor mandou: {"pessoa|sensor": o dia ou os números}. */
export const cleanMarks = (raw) => Object.fromEntries(Object.entries(raw && typeof raw === "object" ? raw : {}).filter(([k, v]) => k.length <= 260 && typeof v === "string" && v.length <= 40).slice(-200));

/** Junta uma medida à lista de alguém: {lista, medida}; a mesma no mesmo minuto não entra duas vezes. */
export function merge(itemList, { t, v, w, em: at, de: src }, id) {
  const c = checks({ t, v, w });
  if (c.erro) throw new Error(c.erro);
  const when = onTheMinute(at);
  const isEqual = itemList.find((m) => m.t === t && m.em === when && m.v === c.v && m.w === c.w);
  if (isEqual) return { lista: itemList, medida: isEqual, igual: true };
  const measurement = { id, ...c, em: when, ...(src === "cel" ? { de: src } : {}) };
  return { lista: [...itemList, measurement].sort(byDay).slice(-MAX), medida: measurement };
}

/** A última de cada tipo: [{t, v, w, em}], da mais nova para a mais antiga. */
export const latest = (itemList) => WHICH_ONES.flatMap((t) => itemList.filter((m) => m.t === t).slice(-1)).sort((a, b) => byDay(b, a));

/** As de um tipo nos últimos dias (0: todas). */
export const ofPeriod = (itemList, t, days, now = Date.now()) => itemList.filter((m) => m.t === t && (!days || Date.parse(m.em) > now - days * DAY));

/** «hoje às 14:20», «ontem às 08:00», «20/12», «20/12/2025»; com hora, sempre com ela. */
export function when(at, now = Date.now(), time = false) {
  const d = new Date(at);
  const h = new Date(now);
  const days = Math.round((new Date(h.getFullYear(), h.getMonth(), h.getDate()) - new Date(d.getFullYear(), d.getMonth(), d.getDate())) / DAY);
  const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  if (days === 0 || days === 1) return `${days ? "ontem" : "hoje"} às ${hm}`;
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}${d.getFullYear() === h.getFullYear() ? "" : `/${d.getFullYear()}`}${time ? ` às ${hm}` : ""}`;
}

/** Um passo redondo para a escala: 0,1, 0,2, 0,5, 1, 2, 5, 10… */
function step(gap) {
  const p = 10 ** Math.floor(Math.log10(gap));
  return [1, 2, 5, 10].map((x) => x * p).find((x) => x >= gap * 0.999);
}

/**
 * O desenho do gráfico: {linhas: [[{x, y}]], marcas: [{x, nome, dia}], escala: [{y, n}], de, ate}; x e y de 0 a 1, com o y para baixo. A
 * pressão tem duas linhas, a máxima e a mínima. remedios: [{nome, desde: "AAAA-MM-DD"}]; só os que começaram dentro do período.
 * null com menos de duas medidas.
 */
export function chart(itemList, medicines = []) {
  if (itemList.length < 2) return null;
  const x0 = Date.parse(itemList[0].em);
  const x1 = Date.parse(itemList[itemList.length - 1].em);
  const allItems = itemList.flatMap((m) => (m.w ? [m.v, m.w] : [m.v]));
  const [min, max] = [Math.min(...allItems), Math.max(...allItems)];
  const p = step(Math.max(max - min, itemList[0].t === "pressao" ? 20 : itemList[0].t === "temperatura" ? 1 : max / 50) / 3);
  const [a, b] = [Math.floor(min / p + 1e-9) * p, Math.ceil(max / p - 1e-9) * p];
  const top = b > a ? b : a + p;
  const x = (ms) => (x1 > x0 ? (ms - x0) / (x1 - x0) : 0.5);
  const y = (n) => 1 - (n - a) / (top - a);
  const scale = [];
  for (let i = 0; a + i * p <= top + p / 100; i++) scale.push({ y: y(a + i * p), n: number(arr(a + i * p, 3)) });
  const row = (k) => itemList.map((m) => ({ x: x(Date.parse(m.em)), y: y(m[k]) }));
  const brands = medicines
    .map((r) => ({ nome: r.nome, dia: r.desde, ms: Date.parse(`${r.desde}T12:00:00`) }))
    .filter((r) => r.ms >= x0 - DAY && r.ms <= x1 + DAY)
    .sort((m, n) => m.ms - n.ms || m.nome.localeCompare(n.nome, "pt-BR"))
    .map(({ nome: name, dia: day, ms }) => ({ nome: name, dia: day, x: Math.min(1, Math.max(0, x(ms))) }));
  return { linhas: itemList[0].t === "pressao" ? [row("v"), row("w")] : [row("v")], marcas: brands, escala: scale, de: itemList[0].em, ate: itemList[itemList.length - 1].em };
}

// ---------------------------------------------------------------- o sensor que a pessoa escolheu (o celular, a balança)

export const UNITS = {
  peso: { kg: (n) => n, g: (n) => n / 1000, lb: (n) => n * 0.45359237, oz: (n) => n * 0.028349523125, st: (n) => n * 6.35029318 },
  pressao: { mmHg: (n) => n, kPa: (n) => n * 7.50062, cbar: (n) => n * 7.50062, bar: (n) => n * 750.062, psi: (n) => n * 51.7149 },
  temperatura: { "°C": (n) => n, "°F": (n) => ((n - 32) * 5) / 9, K: (n) => n - 273.15 },
};

/** O número de um estado, na unidade do app, e quando foi medido (o Android diz; o iPhone não): {n, em} ou null. */
export function readState(t, st) {
  const n = st && !["", "unknown", "unavailable"].includes(String(st.state ?? "")) ? Number(st.state) : NaN;
  const a = (st && st.attributes) || {};
  const account = UNITS[t][a.unit_of_measurement || KINDS[t].un];
  if (!Number.isFinite(n) || !account) return null;
  const at = Date.parse(a.date);
  return { n: account(n), em: Number.isFinite(at) ? at : null };
}

/** O nome como está guardado, sem ligar para maiúscula e acento (até outra versão, o comprido ficava com 40 letras). */
export function keyOf(measurements, name) {
  const said = String(name).trim().slice(0, NAME);
  const kept = (as) => Object.keys(measurements).find((n) => foldText(n) === foldText(as));
  return kept(said) || kept(said.slice(0, 40).trim()) || said;
}
