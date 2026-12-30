// O que o app guarda de cada tarefa e o Home Assistant não tem, pelo nome dela, como os pontos: {todo.x: {task key: valor}}. tempos: quanto tempo
// leva; depois: o dia em que alguém deixou a tarefa parada para depois. A tela confere pelas mesmas funções.
import { cleanByTask, withTask } from "../data/by-task.js";
import { NAME } from "../shared/text-sizes.js";

export const TIME_MAX = 600; // minutos
export const STALE_DAYS = 30; // Parada depois de: de início; cada casa escolhe nas Opções
export const STALE_RANGE = [2, 3650];
export const staleOk = (n) => (Number.isInteger(n) && n >= STALE_RANGE[0] && n <= STALE_RANGE[1] ? n : null);
/** Depois de quantos dias na lista uma tarefa está parada, nesta casa (as opções do app). */
export const staleAfter = (app) => staleOk(app && app.paradas_dias) || STALE_DAYS;
export const AGAIN = 90; // dias até perguntar de novo pela que ficou para depois

/** "AAAA-MM-DD" que existe, ou null. */
export const dayOk = (v) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(typeof v === "string" ? v : "");
  const d = m && new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return d && d.getMonth() === Number(m[2]) - 1 ? v : null;
};
/** {m, ia} do que veio (o número, ou {m, ia}); null: sem tempo ou fora de 1 a 600. */
export function isTimeOk(v) {
  const m = Number(v && typeof v === "object" ? v.m : v);
  return Number.isInteger(m) && m >= 1 && m <= TIME_MAX ? { m, ...(v && v.ia === true ? { ia: true } : {}) } : null;
}
// Quem: a pessoa que ficou com a tarefa; nao_faz: quem não faz aquilo
const nameOk = (v) => (typeof v === "string" ? v.replace(/[\r\n|"]+/g, " ").replace(/\s+/g, " ").trim().slice(0, NAME).trim() : "") || null;
const namesOk = (v) => {
  const l = [...new Set((Array.isArray(v) ? v : []).map(nameOk).filter(Boolean))];
  return l.length ? l : null;
};
// Folhas: a folha do MemorIA que explica a tarefa, {id, titulo}
export function sheetOk(v) {
  const id = v && typeof v === "object" && typeof v.id === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(v.id) ? v.id : "";
  return id ? { id, titulo: String(v.titulo || "").replace(/\s+/g, " ").trim().slice(0, NAME).trim() || "Folha" } : null;
}
export const FIELDS = { tempos: isTimeOk, depois: dayOk, quem: nameOk, nao_faz: namesOk, folhas: sheetOk };

/** O mapa de um campo como veio do arquivo: só listas e valores que servem. */
export function cleanField(field, raw) {
  return cleanByTask(raw, FIELDS[field], { keyOf: (k) => (k.length <= 255 ? k : "") });
}

/** O mapa com um valor a mais, trocado ou tirado (null); era: a chave do nome de antes. */
export function withAmount(field, mapData, id, key, value, was = null) {
  return withTask(mapData, id, key, FIELDS[field](value), was || null);
}

const daysBetween = (a, b) => Math.round((Date.UTC(...b.split("-").map((n, i) => Number(n) - (i === 1))) - Date.UTC(...a.split("-").map((n, i) => Number(n) - (i === 1)))) / 86400000);
/** Já dá para perguntar por ela? Não, se alguém a deixou para depois há menos de 90 dias. */
export const alreadyAsks = (leftBehind, today) => !leftBehind || daysBetween(leftBehind, today) >= AGAIN;

/** O mapa do depois sem as que já dá para perguntar de novo: não cresce para sempre. */
export function withoutOverdue(mapData, today) {
  const out = {};
  for (const [id, m] of Object.entries(mapData)) {
    const map = Object.fromEntries(Object.entries(m).filter(([, d]) => !alreadyAsks(d, today)));
    if (Object.keys(map).length) out[id] = map;
  }
  return out;
}

// ------------------------------------------------------------ o palpite da IA

export const TIME_BATCH = 80;
export const DURATION_STRUCTURE = {
  items: { description: 'Um elemento por item, no formato "número | minutos".', required: true, selector: { text: { multiple: true } } },
};
const oneRow = (v, max) => String(v == null ? "" : v).replace(/[\r\n|"]+/g, " ").replace(/\s+/g, " ").trim().slice(0, max);

/** Os itens que a tela manda: [{key, lista, texto}], sem repetir, até 80. */
export function cleanItemTimes(raw) {
  const seenItems = new Set();
  const out = [];
  for (const i of Array.isArray(raw) ? raw : []) {
    const key = i && typeof i.key === "string" ? i.key.slice(0, 400) : "";
    const text = oneRow(i && i.texto, 200);
    if (!key || !text || seenItems.has(key) || out.length >= TIME_BATCH) continue;
    seenItems.add(key);
    out.push({ key, lista: oneRow(i.lista, 60), texto: text });
  }
  return out;
}

export const durationInstructions = (items) =>
  [
    "Você ajuda uma família a saber quanto tempo leva cada tarefa da casa.",
    "Abaixo estão as tarefas, uma por linha: número | lista | tarefa.",
    `Diga quantos minutos uma pessoa leva para fazer cada uma, com o preparo e a arrumação, de 5 a ${TIME_MAX}. Arredonde: 5, 10, 15, 20, 30, 45, 60, 90, 120 e assim por diante.`,
    "O que é comprar um item conta 5 minutos. O que é ligar, mandar mensagem ou marcar um horário conta 10.",
    'Responda um elemento por tarefa, no formato "número | minutos", só com números. Não pule nenhuma.',
    `\nTarefas:\n"""\n${items.map((i, n) => `${n + 1} | ${i.lista} | ${i.texto}`).join("\n")}\n"""`,
  ].join("\n");

/** «3 | 20» → Map {3 → 20}; o que não é número, ou passa de 600, fica de fora. */
export function readTimes(raw, howMany) {
  let l = raw && !Array.isArray(raw) && raw.items !== undefined ? raw.items : raw;
  if (typeof l === "string") l = l.split(/\r?\n/);
  const out = new Map();
  for (const x of Array.isArray(l) ? l : []) {
    const m = /^\W*(\d{1,3})\s*[|:.)-]\s*(\d{1,4})\b/.exec(String(x));
    const n = m && Number(m[1]);
    if (n >= 1 && n <= howMany && !out.has(n) && isTimeOk(Number(m[2]))) out.set(n, Number(m[2]));
  }
  return out;
}
