// Qual sensor da casa diz o peso, a pressão, a temperatura e o sono de cada pessoa. Quem escolhe é a pessoa, na tela; daqui saem a lista do que
// serve em cada campo e a sugestão, pelo que o sensor é: a unidade, o device_class, os atributos e de quem é o aparelho. Puro: servidor e tela.
import { KINDS, UNITS } from "./measure-rules.js";
import { foldKeepSpaces } from "../shared/text.js";
import { NAME } from "../shared/text-sizes.js";
import { PLENTY } from "../helpers/plenty.js";

export const IN_MINUTES = { ms: 1 / 60000, s: 1 / 60, min: 1, h: 60, d: 1440 };

/** Os campos de cada grupo, na ordem da tela: {campo: [nome, ícone]}. */
export const GROUPS = {
  medidas: { peso: ["Peso", "weight"], maxima: ["Pressão máxima", "activity"], minima: ["Pressão mínima", "activity"], temperatura: ["Temperatura", "thermometer"] },
  sono: {
    dormiu: ["Quanto dormiu", "moon"],
    inicio: ["Hora em que dormiu", "clock"],
    fim: ["Hora em que acordou", "clock"],
    profundo: ["Sono profundo", "layers"],
    leve: ["Sono leve", "layers"],
    rem: ["Sono REM", "layers"],
    acordado: ["Sem dormir", "eye"],
    cama: ["Na cama", "clock"],
    batimentos: ["Batimentos em repouso", "heart"],
    variacao: ["Variação dos batimentos", "activity"],
    oxigenio: ["Oxigênio no sangue", "droplet"],
    respiracao: ["Respiração", "wind"],
  },
};
/** O campo → o tipo da medida e a parte dela (a pressão tem duas). */
export const PART = { peso: ["peso", "v"], maxima: ["pressao", "v"], minima: ["pressao", "w"], temperatura: ["temperatura", "v"] };

const SEM_VALOR = new Set(["", "unknown", "unavailable"]);
const DURACAO = new Set(["dormiu", "profundo", "leve", "rem", "acordado", "cama"]);
const ENTIDADE = /^[a-z_]+\.[a-z0-9_]{1,200}$/;
// As palavras do sono só sugerem: as fases têm todas a mesma unidade, e o sensor não diz qual é a dele de outro jeito
const SLEEP = /\b(sleep|sleeping|asleep|sono|dormiu|dormindo|dormir|noite|bedtime)\b/;
const FASE = {
  profundo: /\b(deep|profundo)\b/,
  leve: /\b(light|leve|core)\b/,
  rem: /\brem\b/,
  acordado: /\b(awake|acordad[oa]|wakefulness)\b/,
  cama: /\b(in bed|na cama|cama|bed)\b/,
};
const SIGNAL = { batimentos: /\b(rest|resting|repouso)\b/, variacao: /\b(variability|variabilidade|variacao|hrv)\b/, oxigenio: /\b(oxygen|oxigenio|spo2|saturation|saturacao)\b/, respiracao: /\b(respiratory|respiration|respiracao|respiratoria|breathing)\b/ };
const MEASURE_UNIT = { batimentos: /^(bpm|beats?(\/| per )min(ute)?|batimentos.*)$/i, variacao: /^ms$/, oxigenio: /^%$/, respiracao: /^(rpm|brpm|bpm|br\/min|breaths?.*|resp.*)$/i };

const planData = (t) => foldKeepSpaces(t).replace(/[^a-z0-9]+/g, " ").trim();
const attributes = (st) => (st && st.attributes) || {};
const temValor = (st) => !!st && !SEM_VALOR.has(String(st.state ?? ""));
const number = (st) => (temValor(st) && Number.isFinite(Number(st.state)) ? Number(st.state) : null);
const time = (st) => (temValor(st) ? Date.parse(st.state) : NaN);

/** Este estado serve para este campo? Sem valor agora, basta a unidade ou o device_class. */
export function serve(field, st) {
  if (!/^sensor\./.test((st && st.entity_id) || "")) return false;
  const a = attributes(st);
  const unit = a.unit_of_measurement;
  if (field === "inicio" || field === "fim") return a.device_class === "timestamp";
  if (DURACAO.has(field)) return unit !== "ms" && !!IN_MINUTES[unit] && (a.device_class === "duration" || !a.device_class) && !(number(st) * IN_MINUTES[unit] > 1440);
  if (MEASURE_UNIT[field]) return MEASURE_UNIT[field].test(String(unit || "")) && !["battery", "humidity", "moisture"].includes(a.device_class);
  const t = PART[field][0];
  const account = UNITS[t][unit];
  if (!account || a.device_class === "duration") return false;
  const n = number(st);
  return !temValor(st) || (n !== null && account(n) >= KINDS[t].de && account(n) <= KINDS[t].ate);
}

/** «82,4 kg», «23:10»; sem valor, "". */
export function amountOf(st) {
  if (!temValor(st)) return "";
  const a = attributes(st);
  if (a.device_class === "timestamp") {
    const d = new Date(st.state);
    const two = (n) => String(n).padStart(2, "0");
    return Number.isNaN(d.getTime()) ? "" : `${two(d.getDate())}/${two(d.getMonth() + 1)} às ${two(d.getHours())}:${two(d.getMinutes())}`;
  }
  const n = number(st);
  const text = n === null ? String(st.state).slice(0, 40) : String(Math.round(n * 100) / 100).replace(".", ",");
  return a.unit_of_measurement ? `${text} ${a.unit_of_measurement}` : text;
}

const larger = (l, f) => l.reduce((m, x) => (m && f(m) >= f(x) ? m : x), null);

/**
 * A sugestão para cada campo, só com os sensores dos aparelhos da pessoa: {campo: entity_id}. meus: [{st, nome}], o nome é o texto que o
 * registro e o estado dão ao sensor.
 */
export function sugere(group, mineList) {
  const out = {};
  const ofThem = (field) => mineList.filter((m) => serve(field, m.st));
  const put = (field, m) => {
    if (m) out[field] = m.st.entity_id;
  };
  if (group === "medidas") {
    // o corpo inteiro pesa mais que os ossos, a água e a massa magra, que o celular também manda em quilos
    const weights = ofThem("peso");
    const kg = (m) => UNITS.peso[attributes(m.st).unit_of_measurement](number(m.st));
    put("peso", weights.length === 1 ? weights[0] : larger(weights.filter((m) => number(m.st) !== null), kg));
    // a máxima é a maior das duas
    const pressao = ofThem("maxima").filter((m) => number(m.st) !== null);
    if (pressao.length === 2) {
      const [x, y] = pressao.sort((m, n) => number(n.st) - number(m.st));
      if (number(x.st) > number(y.st)) put("maxima", x), put("minima", y);
    }
    // a bateria do celular também tem temperatura: a do corpo diz o dia em que foi medida
    const withDay = ofThem("temperatura").filter((m) => Number.isFinite(Date.parse(attributes(m.st).date)));
    put("temperatura", larger(withDay, (m) => Date.parse(attributes(m.st).date)));
    return out;
  }
  const text = (m) => planData(`${m.nome} ${m.st.entity_id.split(".")[1]} ${attributes(m.st).friendly_name || ""}`);
  const duracoes = ofThem("dormiu").filter((m) => SLEEP.test(text(m)) || Object.values(FASE).some((r) => r.test(text(m))));
  for (const [field, word] of Object.entries(FASE)) put(field, duracoes.find((m) => word.test(text(m))));
  put("dormiu", duracoes.find((m) => SLEEP.test(text(m)) && !Object.values(FASE).some((r) => r.test(text(m)))));
  if (!Object.keys(out).length) return {};
  // dormir vem antes de acordar
  const hourList = ofThem("inicio").filter((m) => SLEEP.test(text(m)));
  if (hourList.length === 2 && hourList.every((m) => Number.isFinite(time(m.st)))) {
    const [a, b] = hourList.sort((m, n) => time(m.st) - time(n.st));
    put("inicio", a);
    put("fim", b);
  } else {
    put("inicio", hourList.find((m) => /\b(start|inicio|comeco|bedtime)\b/.test(text(m))));
    put("fim", hourList.find((m) => /\b(end|fim|wake|wakeup|acordou|acordar)\b/.test(text(m))));
  }
  for (const [field, word] of Object.entries(SIGNAL)) put(field, ofThem(field).find((m) => word.test(text(m))));
  return out;
}

/** O aparelho é desta pessoa: o celular que a rastreia, ou o único que tem o primeiro nome dela. */
export function aparelhosDe(person, devs, trackers = []) {
  const mineList = new Set(trackers);
  const name = planData(person).split(" ")[0];
  const withName = name ? devs.filter((d) => planData(d.name_by_user || d.name).split(" ").includes(name)) : [];
  for (const d of withName) mineList.add(d.id);
  return mineList;
}

/**
 * Para a tela: {opcoes: {campo: [{id, nome, onde, agora}]}, sugestoes: {pessoa: {campo: id}}}. ents: config/entity_registry/list_for_display;
 * devs: os aparelhos; pessoas: [{nome, rastreadores: [o id do aparelho]}].
 */
export function sensoresParaEscolher(group, { states = [], ents = null, devs = [], pessoas: peopleList = [] }) {
  const reg = new Map(((ents && ents.entities) || []).map((e) => [e.ei, e]));
  const byId = new Map(devs.map((d) => [d.id, d]));
  const options = {};
  for (const field of Object.keys(GROUPS[group])) {
    options[field] = states
      .filter((st) => serve(field, st))
      .map((st) => {
        const d = byId.get((reg.get(st.entity_id) || {}).di);
        return { id: st.entity_id, nome: String(attributes(st).friendly_name || st.entity_id).slice(0, 120), onde: String((d && (d.name_by_user || d.name)) || "").slice(0, 80), agora: amountOf(st) };
      })
      .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR", { numeric: true }));
  }
  const suggestions = {};
  for (const p of peopleList) {
    const mineList = aparelhosDe(p.nome, devs, p.rastreadores);
    const its = states.flatMap((st) => {
      const e = reg.get(st.entity_id);
      return e && mineList.has(e.di) ? [{ st, nome: `${e.en || ""} ${e.tk || ""}` }] : [];
    });
    const s = sugere(group, its);
    if (Object.keys(s).length) suggestions[p.nome] = s;
  }
  return { opcoes: options, sugestoes: suggestions };
}

/** O que a pessoa escolheu, conferido: {pessoa: {campo: entity_id}}; quem não escolheu nada fica com {}. */
export function limpaSensores(raw, group) {
  const out = {};
  for (const [name, v] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(0, PLENTY)) {
    const n = String(name).trim().slice(0, NAME);
    if (n && v && typeof v === "object") out[n] = Object.fromEntries(Object.keys(GROUPS[group]).flatMap((c) => (ENTIDADE.test(v[c] || "") ? [[c, v[c]]] : [])));
  }
  return out;
}

/** As opções das medidas: {on, celular, sensores?}, ou null sem nada; sensores: {pessoa: {campo: entity_id}}, e sem ele ninguém escolheu ainda. */
export function cleanOptions(v) {
  if (!v || typeof v !== "object") return null;
  const sensorList = v.sensores && typeof v.sensores === "object" ? { sensores: limpaSensores(v.sensores, "medidas") } : {};
  return v.on === true || v.celular === true || Object.keys(sensorList.sensores || {}).length ? { on: v.on === true, celular: v.celular === true, ...sensorList } : null;
}

/** Um sensor mudou de id no Home Assistant: a escolha com o id novo, ou null quando ninguém o usa. */
export function trocaSensor(choices, src, to) {
  if (!Object.values(choices || {}).some((v) => Object.values(v).includes(src))) return null;
  return Object.fromEntries(Object.entries(choices).map(([p, v]) => [p, Object.fromEntries(Object.entries(v).map(([c, id]) => [c, id === src ? to : id]))]));
}
