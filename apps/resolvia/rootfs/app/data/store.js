// Persistent state in the banco (/data/resolvia.db; shared/database.js, 2.201.0): list customization + recurring rules.
// A copy of the data goes to /data/versoes at most every 10 minutes of use
// (Mais > Configurações > Dados > Versões anteriores), and before every import or restore.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { appDatabase } from "./tables.js";
import { pinned } from "../services/repeat-types.js";
import { repairOk, repairsOk } from "../services/repairs.js";
import { FIELDS, withAmount, dayOk, cleanField, withoutOverdue } from "../services/per-task.js";
import { StoreBase, stamp } from "../shared/store-base.js";

/** The order of the safety copies: by when they were made ("resolvia-YYYYMMDD-HHMMSS[mmm]-motivo.json"), not by the name. */
export const versionKey = (name) => {
  const m = /^resolvia-(\d{8})-(\d{6})(\d{3})?/.exec(name || "");
  return m ? `${m[1]}${m[2]}${m[3] || "000"}` : "";
};
const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);
const str = (v, max) => (typeof v === "string" && v.trim() ? v.slice(0, max) : null);
const num = (v) => (Number.isFinite(v) ? v : null);
// the AI of each use: an AI task of Home Assistant or the Claude, the Gemini or the ChatGPT of the CorrerIA
const AI_RE = /^(ai_task\.[a-z0-9_]+|correria\.(claude|gemini|chatgpt))$/;

// A deadline is only what the user sets. A list that doesn't let you set a due
// date gets its dates from the integration (e.g. "unavailable since"): they are
// always information, never deadlines. dates_info: true also turns off the
// deadlines of a list that does accept them.
// owner: whose the list is (the name of a person of the house; none: everyone's). The alert of Prazos goes only
// to that person's phone, and the CronologIA shows the list only to them.
const LIST_FIELDS = { name: ["string", 80], color: ["string", 24], icon: ["string", 40], hidden: ["boolean"], dates_info: ["boolean"], owner: ["string", 80] };

const F_DUE = 16 | 32; // TodoListEntityFeature.SET_DUE_DATE | SET_DUE_DATETIME

/** Whether the dates of a list are only information (see dates_info). */
export function datesInfo(prefs, features) {
  return ((features || 0) & F_DUE) === 0 || !!(prefs && prefs.dates_info === true);
}
const APP_FIELDS = {
  accent: ["string", 24],
  // Mais › Configurações › Aparência › Cor do dia: on unless false
  accent_daily: ["boolean"],
  group_by_device: ["boolean"],
  show_done: ["boolean"],
  list_order: ["list", 200],
  // A ordem dos cartões dos Gráficos e os escondidos (Gráficos › Ordem dos cartões) (ids de charts.js, CHART_CARDS)
  charts_order: ["list", 40],
  charts_hidden: ["list", 40],
  // Relatório › Ordem dos cartões: the same ids and, after them, the entity_id of each list (with Mostrar itens on)
  relatorio_ordem: ["list", 300],
  relatorio_ocultos: ["list", 300],
  // "" / null = the AI Home Assistant prefers (Mais > Configurações > Integrações > Leitura por IA).
  ai_entity: ["string", 80],
  // The AI for photos and PDFs; "" / null = the same as ai_entity
  ai_photos: ["string", 80],
  // Mais > Configurações > Integrações > Falar: the speech-to-text (stt.* or an engine of a voice assistant); null = the voice assistant's
  voice_engine: ["string", 80],
  // Mais > Configurações > Integrações > Recompensas: tasks can be worth points in the CronologIA scoreboard.
  points_on: ["boolean"],
  // Mais > Configurações > Opções > Repetição: "Repetir tarefas" on (true) or off (false); unset = on when there are rules
  repeat_on: ["boolean"],
  // Mais > Configurações > Integrações > Usar IA: true = off (no import from messages and photos)
  ai_off: ["boolean"],
  // Mais > Configurações > Opções > Controlar prazos: true = off (no Prazos tab, no deadline field; Sugestões instead)
  due_off: ["boolean"],
  // … › Avisar o que vence hoje: true = on (off unless turned on), at due_alert_time ("HH:MM"); to whom: the owners of the
  // lists (due_alert_to, the phones picked by hand in 2.41 and 2.42, is no longer used)
  due_alert: ["boolean"],
  due_alert_time: ["string", 5],
  due_alert_to: ["list", 20],
  // … › Quem recebe: the persons of Home Assistant who get it (person.*); unset = every person of the house
  due_alert_people: ["list", 30],
  // … › Quando avisar: also this many days before (1 to 30); unset = only on the day
  due_alert_days: ["integer"],
  // Mais > Configurações > Dados › Criar backup sozinho: one a week in the share folder; On unless turned off (only false is kept)
  backup_auto: ["boolean"],
  // Mais > Configurações > Integrações > Sensores no Home Assistant: true = on (off unless turned on)
  sensors_on: ["boolean"],
  // Mais > Configurações > Integrações > Cômodos do InventarIA: true = each task can have a room (off unless turned on)
  rooms_on: ["boolean"],
  // Mais > Configurações > Integrações > InventarIA › Usar equipamentos: each task can point to an item of the InventarIA
  equips_on: ["boolean"],
  // InventarIA › Usar bens: false = the area Bens of the InventarIA (house, car) stays out (on unless turned off)
  bens_on: ["boolean"],
  // Opções › Exibição › De quem é: true = each list can be of a person (off unless turned on; a house that already had a list with a person starts
  // on: server.js turns it on once)
  owners_on: ["boolean"],
  // Mais > Configurações > Opções > Quem faz › Serviços externos: true = off (no Quem faz, no tag, not in Buscar,
  // Gráficos nor the AI); what is kept (ext) stays, and comes back when turned on
  ext_off: ["boolean"],
  // … › Quem consertou: true = concluding a Serviço externo asks who did it, the phone, the price and the warranty (off unless turned on)
  consertos_on: ["boolean"],
  // Mais > Configurações > Opções > No Agora, the two off unless turned on: Tenho um tempinho (each task has how long it takes, and the Agora says
  // what fits) and Rever as paradas (once a month the Agora offers to go through what has been there over 30 days)
  tempo_on: ["boolean"],
  rever_on: ["boolean"],
  dividir_on: ["boolean"], // Dividir as tarefas, e a divisão sem o aviso no celular
  dividir_calado: ["boolean"],
  folhas_on: ["boolean"], // Integrações › MemorIA › Como se faz: a folha que explica uma tarefa (off unless turned on)
  // Rever as paradas: {user (or ""): "AAAA-MM-DD"}, the last time each person went through them or said not now
  rever_em: ["days", 50],
  // Mais > Configurações > Opções > Exibição › Notas: true = off (no Notas field, unless the item already has notes)
  notes_off: ["boolean"],
  // Mais > Configurações > Integrações > CorrerIA: true = the WhatsApp, the Claude and the Gemini read and change the
  // lists through the app CorrerIA (off unless turned on; it does not need Usar IA)
  correria_on: ["boolean"],
  // Agora › Ordem dos cartões: {user of Home Assistant (or "" without one): [card ids]}, each person their own
  now_order: ["order", 50],
  // Agora › Ordem dos cartões › Mostrar desligado: {user (or ""): [card ids]}, the cards each person hid
  now_hidden: ["order", 50],
};
/** The settings with entity_ids of lists in them: they go along with a list that changes its id (renameLists, restore.js). */
export const LIST_IDS = ["list_order", "relatorio_ordem", "relatorio_ocultos"];

/** Avisar o que vence hoje: a time "HH:MM" and phones notify.mobile_app_*; anything else is dropped. */
function checkAlert(p) {
  if (p.due_alert_days != null && !(p.due_alert_days >= 1 && p.due_alert_days <= 30)) p.due_alert_days = null;
  if (typeof p.due_alert_time === "string" && !/^([01]\d|2[0-3]):[0-5]\d$/.test(p.due_alert_time)) p.due_alert_time = null;
  if (Array.isArray(p.due_alert_to)) p.due_alert_to = [...new Set(p.due_alert_to.filter((t) => /^mobile_app_[a-z0-9_]+$/.test(t)))];
  if (Array.isArray(p.due_alert_people)) p.due_alert_people = [...new Set(p.due_alert_people.filter((t) => /^person\.[a-z0-9_]+$/.test(t)))];
}

/** A repeating task from a file (import, restore): only the known fields, sane values. */
function cleanRule(r, id) {
  if (!isObj(r) || typeof r.entity_id !== "string" || !/^todo\.[a-z0-9_]+$/.test(r.entity_id)) return null;
  // Or a fixed one on the calendar (tipo semana with dias, tipo mes with dia; services/repeat-types.js)
  let fx = null;
  try {
    fx = pinned(r.tipo, r.dias, r.dia, r);
  } catch {
    return null;
  }
  const days = fx ? null : Number(r.days);
  if (!fx && (!Number.isInteger(days) || days < 1 || days > 365)) return null;
  const summary = str(r.summary, 255) || str(r.match, 255);
  if (!summary) return null;
  return {
    id: typeof id === "string" && /^[\w-]{1,40}$/.test(id) ? id : crypto.randomBytes(6).toString("hex"),
    entity_id: r.entity_id,
    uid: str(r.uid, 255),
    match: str(r.uid, 255) ? null : str(r.match, 255) || summary,
    summary,
    description: str(r.description, 4000),
    days,
    ...(fx || {}),
    ...(r.uteis === true ? { uteis: true } : {}), // Somente dias úteis (o Importar o desligava, sem avisar)
    ...(fx && num(r.completed_at) && /^\d{4}-\d{2}-\d{2}$/.test(String(r.next_due || "")) ? { next_due: r.next_due } : {}),
    ...(num(r.completed_at) && str(r.feita_prazo, 40) ? { feita_prazo: str(r.feita_prazo, 40) } : {}),
    completed_at: num(r.completed_at),
    reopen_at: num(r.completed_at) ? num(r.reopen_at) : null,
    due_time: str(r.due_time, 40),
    created_at: num(r.created_at) || Date.now(),
  };
}

/** How a task is known for its points: the name, folded (same as the CronologIA). */
export const taskKey = (s) =>
  String(s || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 255);

/** {todo.x: {task key: points}}, checked. */
function cleanPoints(raw) {
  const out = {};
  if (!isObj(raw)) return out;
  for (const [id, map] of Object.entries(raw)) {
    if (!/^todo\.[a-z0-9_]+$/.test(id) || !isObj(map)) continue;
    for (const [k, v] of Object.entries(map)) {
      const n = Math.round(Number(v));
      const key = taskKey(k);
      if (!key || !(n >= 1 && n <= 1000)) continue;
      (out[id] || (out[id] = {}))[key] = n;
    }
  }
  return out;
}

/** {todo.x: {task key: room id of the InventarIA}}, checked. */
const LINK_ID = /^[A-Za-z0-9_-]{1,64}$/;
const MAX_LINKS = 10;

/** The rooms or items of a task: an id (one) or a list of ids (several), checked; [] when none. */
export function linkIds(v) {
  const all = Array.isArray(v) ? v : v == null || v === "" ? [] : [v];
  return [...new Set(all.filter((x) => typeof x === "string" && LINK_ID.test(x)))].slice(0, MAX_LINKS);
}
export const equipIds = linkIds;

/** How the links of a task are kept: one id as a plain string (as before 2.31), several as a list. */
const linkValue = (ids) => (ids.length === 1 ? ids[0] : ids);

/**
 * {todo.x: {task key: id | [ids]}}: the room(s) and the item(s) of the InventarIA of each task
 * (several items can be in several rooms).
 */
function cleanLinks(raw) {
  const out = {};
  if (!isObj(raw)) return out;
  for (const [id, map] of Object.entries(raw)) {
    if (!/^todo\.[a-z0-9_]+$/.test(id) || !isObj(map)) continue;
    for (const [k, v] of Object.entries(map)) {
      const key = taskKey(k);
      const ids = linkIds(v);
      if (!key || !ids.length) continue;
      (out[id] || (out[id] = {}))[key] = linkValue(ids);
    }
  }
  return out;
}

/** Serviço externo: who will do a task that is not for the house ("Eletricista"), true when not said; null when it is not one. */
export function externalValue(v) {
  if (v === true) return true;
  if (typeof v !== "string") return null;
  const s = v.replace(/\s+/g, " ").trim().slice(0, 60);
  return s || null;
}

/** "2026-11-20" or "2026-11-20T15:00:00" (a deadline kept by the app), or null. */
export function cleanDue(v) {
  const s = String(v || "").trim();
  const m = s.match(/^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}):(\d{2})(?::\d{2})?)?$/);
  if (!m || Number.isNaN(Date.parse(m[1]))) return null;
  return m[2] ? `${m[1]}T${m[2]}:${m[3]}:00` : m[1];
}

/** {todo.x: {task key: deadline}}: the deadlines the app keeps for the lists that take no date (Alexa, Shopping list); chave: how each key is written. */
function cleanDues(raw, key = taskKey) {
  const out = {};
  if (!isObj(raw)) return out;
  for (const [id, map] of Object.entries(raw)) {
    if (!/^todo\.[a-z0-9_]+$/.test(id) || !isObj(map)) continue;
    const m = {};
    for (const [k, v] of Object.entries(map).slice(0, 2000)) {
      const d = cleanDue(v);
      if (k && d) m[key(k)] = d;
    }
    if (Object.keys(m).length) out[id] = m;
  }
  return out;
}

/**
 * As notas que o app guarda para as listas cuja integração não aceita notas (a Lista de compras), como os prazos (dues): até MAX_NOTE letras cada
 * uma e MAX_NOTE_COUNT por lista. cleanNote -> o texto, sem \r e sem os espaços das pontas, ou null.
 */
export const MAX_NOTE = 4000;
export const MAX_NOTE_COUNT = 2000;
export function cleanNote(v) {
  if (v == null || typeof v === "object") return null;
  const s = String(v).replace(/\r/g, "").trim().slice(0, MAX_NOTE);
  return s || null;
}
/** {todo.x: {task key: text}}: the notes the app keeps for the lists that take no description. */
function cleanNotes(raw) {
  const out = {};
  if (!isObj(raw)) return out;
  for (const [id, map] of Object.entries(raw)) {
    if (!/^todo\.[a-z0-9_]+$/.test(id) || !isObj(map)) continue;
    const m = {};
    for (const [k, v] of Object.entries(map).slice(0, MAX_NOTE_COUNT)) {
      const t = cleanNote(v);
      if (k && taskKey(k) && t) m[taskKey(k)] = t;
    }
    if (Object.keys(m).length) out[id] = m;
  }
  return out;
}

/**
 * Os passos de uma tarefa, na ordem: [{t: o texto, f: feito}], até MAX_STEPS. Aceita só o texto de cada um; os vazios e os repetidos saem. Ficam no
 * app, pelo nome da tarefa: o Home Assistant e a Alexa mostram só a tarefa.
 */
export const MAX_STEPS = 60;
export const MAX_STEP = 200;
export function stepsList(v) {
  const out = [];
  const seenItems = new Set();
  for (const x of Array.isArray(v) ? v : []) {
    const t = String((isObj(x) ? x.t : x) ?? "").replace(/\s+/g, " ").trim().slice(0, MAX_STEP);
    const k = taskKey(t);
    if (!k || seenItems.has(k)) continue;
    seenItems.add(k);
    out.push({ t, f: isObj(x) && x.f === true });
    if (out.length >= MAX_STEPS) break;
  }
  return out;
}
/** {todo.x: {task key: [{t, f}]}}: os passos de cada tarefa. */
function cleanSteps(raw) {
  const out = {};
  if (!isObj(raw)) return out;
  for (const [id, map] of Object.entries(raw)) {
    if (!/^todo\.[a-z0-9_]+$/.test(id) || !isObj(map)) continue;
    for (const [k, v] of Object.entries(map)) {
      const key = taskKey(k);
      const val = stepsList(v);
      if (key && val.length) (out[id] || (out[id] = {}))[key] = val;
    }
  }
  return out;
}

/** Os lugares do mapa do Home Assistant (zone.*) em que a tarefa é lembrada a quem chega. */
export const MAX_PLACE_COUNT = 10;
export function placesList(v) {
  return [...new Set((Array.isArray(v) ? v : []).filter((x) => typeof x === "string" && /^zone\.[a-z0-9_]+$/.test(x)))].slice(0, MAX_PLACE_COUNT);
}
/** {todo.x: {task key: ["zone.mercado"]}}: os lugares de cada tarefa. */
function cleanArrive(raw) {
  const out = {};
  if (!isObj(raw)) return out;
  for (const [id, map] of Object.entries(raw)) {
    if (!/^todo\.[a-z0-9_]+$/.test(id) || !isObj(map)) continue;
    for (const [k, v] of Object.entries(map)) {
      const key = taskKey(k);
      const val = placesList(v);
      if (key && val.length) (out[id] || (out[id] = {}))[key] = val;
    }
  }
  return out;
}

// The photos of a task: the files kept in /data/fotos ("3f9c…a1.jpg"), up to MAX_PHOTOS for each task 2.161.0 (Anexos): also a PNG or a PDF, on the
// same map ("3f9c…a1.pdf")
export const PHOTO_RE = /^[a-f0-9]{16}\.(?:jpg|png|pdf)$/;
export const MAX_PHOTOS = 6;
export function photoList(v) {
  const out = [];
  for (const f of Array.isArray(v) ? v : []) if (typeof f === "string" && PHOTO_RE.test(f) && !out.includes(f)) out.push(f);
  return out.slice(0, MAX_PHOTOS);
}

/** {todo.x: {task key: ["file.jpg"]}}: the photos of each task. */
function cleanPhotos(raw) {
  const out = {};
  if (!isObj(raw)) return out;
  for (const [id, map] of Object.entries(raw)) {
    if (!/^todo\.[a-z0-9_]+$/.test(id) || !isObj(map)) continue;
    for (const [k, v] of Object.entries(map)) {
      const key = taskKey(k);
      const val = photoList(v);
      if (!key || !val.length) continue;
      (out[id] || (out[id] = {}))[key] = val;
    }
  }
  return out;
}

/** The name the person's file had ("boleto.pdf"), only for the screen: never in a path. No control characters. */
export function attachmentName(v) {
  return typeof v === "string"
    ? v
        .replace(/[\u0000-\u001f\u007f<>"\\/|?*:]/g, " ")
        .replace(/\s+/g, " ")
        .trim()
        .slice(0, 120)
    : "";
}

/** {file: {nome, em}} of the attachments in use (the file names of photos, the ms it came in). */
function cleanAttachments(raw, photos) {
  const out = {};
  if (!isObj(raw)) return out;
  const used = new Set();
  for (const map of Object.values(photos)) for (const list of Object.values(map)) for (const f of list) used.add(f);
  for (const [f, v] of Object.entries(raw)) {
    if (!PHOTO_RE.test(f) || !used.has(f) || !isObj(v)) continue;
    const name = attachmentName(v.nome);
    const at = Number.isFinite(v.em) && v.em > 0 ? Math.round(v.em) : null;
    if (name || at) out[f] = { ...(name ? { nome: name } : {}), ...(at ? { em: at } : {}) };
  }
  return out;
}

/** {todo.x: {task key: true | "who"}}: the tasks done by someone from outside (a professional, a store). */
function cleanExternal(raw) {
  const out = {};
  if (!isObj(raw)) return out;
  for (const [id, map] of Object.entries(raw)) {
    if (!/^todo\.[a-z0-9_]+$/.test(id) || !isObj(map)) continue;
    for (const [k, v] of Object.entries(map)) {
      const key = taskKey(k);
      const val = externalValue(v);
      if (!key || val == null) continue;
      (out[id] || (out[id] = {}))[key] = val;
    }
  }
  return out;
}

/** The file contents, checked. Strict (imports) also validates every preference. */
export function normalize(raw, strict = false) {
  const data = { version: 1, prefs: { lists: {}, app: {} }, rules: {}, points: {}, rooms: {}, equips: {}, ext: {}, photos: {}, anexos: {}, dues: {}, notas: {}, passos: {}, chegar: {}, consertos: [], tempos: {}, depois: {}, quem: {}, nao_faz: {}, folhas: {} };
  if (!isObj(raw)) return data;
  if (isObj(raw.prefs)) {
    if (isObj(raw.prefs.lists)) {
      for (const [id, p] of Object.entries(raw.prefs.lists)) {
        if (!/^todo\.[a-z0-9_]+$/.test(id) || !isObj(p)) continue;
        if (!strict) data.prefs.lists[id] = p;
        else {
          try {
            const clean = Store.merge({}, Store.clean(p, LIST_FIELDS));
            if (Object.keys(clean).length) data.prefs.lists[id] = clean;
          } catch {
            /* skip a broken list */
          }
        }
      }
    }
    if (isObj(raw.prefs.app)) {
      if (!strict) data.prefs.app = raw.prefs.app;
      else {
        const app = {};
        for (const [k, v] of Object.entries(raw.prefs.app)) {
          try {
            Object.assign(app, Store.clean({ [k]: v }, APP_FIELDS));
          } catch {
            /* skip a broken field */
          }
        }
        if (app.ai_entity && !AI_RE.test(app.ai_entity)) delete app.ai_entity;
        if (app.ai_photos && !AI_RE.test(app.ai_photos)) delete app.ai_photos;
        if (app.voice_engine && !/^[a-z0-9_.]+$/.test(app.voice_engine)) delete app.voice_engine;
        checkAlert(app);
        data.prefs.app = Store.merge({}, app);
      }
    }
  }
  const rules = Array.isArray(raw.rules) ? raw.rules.map((r) => [r && r.id, r]) : isObj(raw.rules) ? Object.entries(raw.rules) : [];
  for (const [id, r] of rules) {
    if (!strict) {
      if (isObj(r)) data.rules[id] = r;
      continue;
    }
    const clean = cleanRule(r, id);
    if (clean && !data.rules[clean.id]) data.rules[clean.id] = clean;
  }
  data.points = cleanPoints(raw.points);
  data.rooms = cleanLinks(raw.rooms); // {todo.x: {task key: room id | [room ids]}}
  data.ext = cleanExternal(raw.ext); // {todo.x: {task key: true | "who"}}: Serviço externo
  data.photos = cleanPhotos(raw.photos); // {todo.x: {task key: ["file.jpg"]}}
  data.anexos = cleanAttachments(raw.anexos, data.photos); // {file: {nome, em}}
  data.equips = cleanLinks(raw.equips); // {todo.x: {task key: item id | [item ids] of the InventarIA}}
  data.dues = cleanDues(raw.dues); // {todo.x: {task key: deadline}}: the lists without dates
  data.notas = cleanNotes(raw.notas); // {todo.x: {task key: text}}: the lists without notes
  data.passos = cleanSteps(raw.passos); // {todo.x: {task key: [{t, f}]}}: os passos
  data.chegar = cleanArrive(raw.chegar); // {todo.x: {task key: ["zone.mercado"]}}: Quando chegar em
  data.consertos = repairsOk(raw.consertos); // [{id, nome, fone, valor, data, garantia, oque, itens, gasto}]
  for (const field of Object.keys(FIELDS)) data[field] = cleanField(field, raw[field]); // Por-tarefa.js
  const doneList = cleanDues(raw.dues_feitas, String); // {todo.x: {uid: deadline}}: the ones of the done tasks
  if (Object.keys(doneList).length) data.dues_feitas = doneList;
  // the day each daily alert went out ({prazos: "YYYY-MM-DD"}), so it goes once a day even after a restart
  if (isObj(raw.alerts) && typeof raw.alerts.prazos === "string" && /^\d{4}-\d{2}-\d{2}$/.test(raw.alerts.prazos)) data.alerts = { prazos: raw.alerts.prazos };
  // the owners of the lists came from the CronologIA once: never again, so a list made everyone's stays so
  if (raw.owners_adopted === true) data.owners_adopted = true;
  // {id of the entity registry of Home Assistant: todo.x}: a list whose entity_id changed is found by it
  const ids = isObj(raw.ids) ? Object.entries(raw.ids).filter(([k, id]) => /^\w{1,64}$/.test(k) && typeof id === "string" && /^todo\.[a-z0-9_]+$/.test(id)) : [];
  if (ids.length) data.ids = Object.fromEntries(ids);
  return data;
}

export class Store extends StoreBase {
  constructor(dir, log) {
    super();
    this.data = normalize(null);
    const { raw, porque: why, ocupado: busy } = this._opens(dir, log, "resolvia", appDatabase);
    // Só a casa sem os dados começa vazia. Os que não abrem (cortados, sem permissão) ficam guardados ao lado, e a casa abre com
    // o que há de mais novo que abre; sem nada, vazia e sem gravar nada por cima. Antes, a primeira gravação punha a casa vazia
    // por cima deles e, em meia hora, as 3 versões também.
    if (why) {
      const v = busy ? null : this._lastGoodVersion();
      if (v) this.data = normalize(v.data);
      if (this.arquivo.broke(why, v)) this.flush({ version: false });
    } else if (raw) {
      this.data = normalize(raw);
      this._checkDatabase();
    }
  }

  _serve(d) {
    return isObj(d) && isObj(d.prefs);
  }

  /** Com os milésimos: duas no mesmo segundo ficam as duas. */
  _versionName(reason) {
    let at = new Date();
    let name = "";
    do {
      name = `resolvia-${stamp(at, true)}-${reason}.json`;
      at = new Date(at.getTime() + 1);
    } while (fs.existsSync(path.join(this.versionsDir, name)));
    return name;
  }

  /** Swaps everything for `raw` (import, restore), keeping a copy of what was there (with `extra`: see version). */
  replaceAll(raw, reason, extra = null) {
    const next = normalize(raw, true);
    if (this.timer) this.flush({ version: false });
    this.version(reason, true, extra);
    this.arquivo.swappedItems();
    // the ids of the registry are of this house: a file of Exportar has none; a version has the ones of its day
    if (!next.ids && this.data.ids) next.ids = this.data.ids;
    if (this.data.dues_feitas) next.dues_feitas = this.data.dues_feitas; // The same: by the uids of the lists of now
    this.data = next;
    this.flush({ version: false });
    return this.data;
  }

  /**
   * Mais › Configurações › Dados › Começar do zero: what the app keeps of the tasks goes (repetitions, points, rooms, equipment and who does it);
   * the settings stay (lists and app). A copy first, in /data/versoes; `extra` goes into that copy too (the lists with their items, which the server
   * then takes out of Home Assistant), so restoring it brings them back. Returns how many of each went. Without that copy (no room on the disk,
   * versoes/ not writable, the file that doesn't open), nothing goes: it throws (code no_copy) before anything changes, and the server doesn't touch
   * the lists either.
   */
  erase(extra = null) {
    const count = (o) => Object.values(o || {}).reduce((n, m) => n + (m && typeof m === "object" ? Object.keys(m).length : 0), 0);
    const out = { rules: Object.keys(this.data.rules).length, points: count(this.data.points), rooms: count(this.data.rooms), equips: count(this.data.equips), ext: count(this.data.ext), dues: count(this.data.dues), notas: count(this.data.notas), passos: count(this.data.passos), chegar: count(this.data.chegar) };
    // a casa que nunca gravou (ou que não abriu, e agora recomeça) grava agora: a cópia sai do banco
    if (this.arquivo.naoAbriu) this.arquivo.swappedItems();
    this.flush({ version: false });
    if (!this.version("antes-de-apagar", true, extra)) {
      const err = new Error("Não consegui guardar a cópia em Versões anteriores. Nada foi apagado.");
      err.code = "no_copy";
      throw err;
    }
    out.consertos = this.consertos.length;
    this.data = { ...this.data, tempos: {}, depois: {}, quem: {}, nao_faz: {}, folhas: {}, consertos: [], rules: {}, points: {}, rooms: {}, equips: {}, ext: {}, dues: {}, dues_feitas: {}, notas: {}, passos: {}, chegar: {}, photos: {}, anexos: {} };
    this.arquivo.swappedItems();
    this.flush({ version: false });
    return out;
  }

  get prefs() {
    return this.data.prefs;
  }

  get rules() {
    return this.data.rules;
  }

  get points() {
    return this.data.points;
  }

  get external() {
    return this.data.ext || {};
  }

  /** Serviço externo of a task: true, the name of who does it, or null. */
  externalFor(entityId, summary) {
    const map = this.external[entityId];
    return (map && map[taskKey(summary)]) || null;
  }

  /** Sets (true or "who") or clears (null/false) the Serviço externo of a task; `previous` is the old name after a rename. */
  setExternal(entityId, summary, value, previous = null) {
    if (typeof entityId !== "string" || !/^todo\.[a-z0-9_]+$/.test(entityId)) throw new Error("Not a to-do entity");
    const key = taskKey(summary);
    if (!key) throw new Error("Task name required");
    const val = value === false ? null : externalValue(value);
    const cur = this.data.ext || {};
    const map = { ...(cur[entityId] || {}) };
    if (previous != null && taskKey(previous) !== key) delete map[taskKey(previous)];
    if (val != null) map[key] = val;
    else delete map[key];
    const all = { ...cur };
    if (Object.keys(map).length) all[entityId] = map;
    else delete all[entityId];
    this.data.ext = all;
    this.save();
    return all;
  }

  // ---- Quem consertou (consertos.js)
  get consertos() {
    return this.data.consertos || [];
  }

  /** Guarda um conserto, novo ou mudado (o mesmo id); devolve como ficou. */
  setRepair(raw) {
    const c = repairOk(raw);
    if (!c) throw new Error("Diga quem fez e em que dia.");
    this.data.consertos = repairsOk([c, ...this.consertos.filter((x) => x.id !== c.id)]);
    this.save();
    return c;
  }

  delRepair(id) {
    const stays = this.consertos.filter((x) => x.id !== id);
    const hasLeft = stays.length < this.consertos.length;
    if (hasLeft) {
      this.data.consertos = stays;
      this.save();
    }
    return hasLeft;
  }

  // ---- O que se guarda por tarefa (per-task.js): campo é tempos ou depois
  ofTask(field, entityId, summary) {
    const map = (this.data[field] || {})[entityId];
    return (map && map[taskKey(summary)]) || null;
  }

  /** Põe em várias de uma vez ([{entity_id, summary, valor, previous_summary?}]; valor null tira), numa gravação só. */
  putInTasks(field, items) {
    if (!Object.hasOwn(FIELDS, field)) throw new Error("Unknown field");
    let mapData = this.data[field] || {};
    for (const i of items) mapData = withAmount(field, mapData, i.entity_id, taskKey(i.summary), i.valor, i.previous_summary == null ? null : taskKey(i.previous_summary));
    if (field === "depois") {
      const d = new Date();
      mapData = withoutOverdue(mapData, `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`);
    }
    this.data[field] = mapData;
    this.save();
    return mapData;
  }

  // ---- Os passos de uma tarefa
  get passos() {
    return this.data.passos || {};
  }

  stepsFor(entityId, summary) {
    const map = this.passos[entityId];
    return stepsList(map && map[taskKey(summary)]);
  }

  /** Põe os passos de uma tarefa ([] tira); `previous`: o nome de antes. */
  setSteps(entityId, summary, itemList, previous = null) {
    if (typeof entityId !== "string" || !/^todo\.[a-z0-9_]+$/.test(entityId)) throw new Error("Not a to-do entity");
    const key = taskKey(summary);
    if (!key) throw new Error("Task name required");
    const val = stepsList(itemList);
    const all = { ...this.passos };
    const map = { ...(all[entityId] || {}) };
    if (previous != null && taskKey(previous) !== key) delete map[taskKey(previous)];
    if (val.length) map[key] = val;
    else delete map[key];
    if (Object.keys(map).length) all[entityId] = map;
    else delete all[entityId];
    this.data.passos = all;
    this.save();
    return val;
  }

  /** Um passo feito ou por fazer, pelo texto dele. Devolve os passos da tarefa, ou null: ele não está mais lá. */
  markStep(entityId, summary, text, done) {
    const itemList = this.stepsFor(entityId, summary);
    const p = itemList.find((x) => taskKey(x.t) === taskKey(text));
    if (!p) return null;
    if (p.f === !!done) return itemList;
    p.f = !!done;
    return this.setSteps(entityId, summary, itemList);
  }

  /** A tarefa que se repete voltou: os passos dela, por fazer. True quando algum estava feito. */
  cleanSteps(entityId, summary) {
    const itemList = this.stepsFor(entityId, summary);
    if (!itemList.some((x) => x.f)) return false;
    this.setSteps(entityId, summary, itemList.map((x) => x.t));
    return true;
  }

  // ---- Quando chegar em (os lugares do mapa em que a tarefa é lembrada)
  get chegar() {
    return this.data.chegar || {};
  }

  arriveFor(entityId, summary) {
    const map = this.chegar[entityId];
    return placesList(map && map[taskKey(summary)]);
  }

  /** Põe os lugares de uma tarefa ([] tira); `previous`: o nome de antes. */
  setArrive(entityId, summary, itemList, previous = null) {
    if (typeof entityId !== "string" || !/^todo\.[a-z0-9_]+$/.test(entityId)) throw new Error("Not a to-do entity");
    const key = taskKey(summary);
    if (!key) throw new Error("Task name required");
    const val = placesList(itemList);
    const all = { ...this.chegar };
    const map = { ...(all[entityId] || {}) };
    if (previous != null && taskKey(previous) !== key) delete map[taskKey(previous)];
    if (val.length) map[key] = val;
    else delete map[key];
    if (Object.keys(map).length) all[entityId] = map;
    else delete all[entityId];
    this.data.chegar = all;
    this.save();
    return val;
  }

  // ---- The photos of a task (the files are in /data/fotos; here, which ones are of which task)
  get photos() {
    return this.data.photos || {};
  }

  photosFor(entityId, summary) {
    const map = this.photos[entityId];
    return photoList(map && map[taskKey(summary)]);
  }

  /** Every file in use, of all the tasks. */
  photosInUse() {
    const out = new Set();
    for (const map of Object.values(this.photos)) for (const list of Object.values(map)) for (const f of list) out.add(f);
    return out;
  }

  /** Sets the photos of a task ([] clears); `previous` is the old name after a rename. Returns the files that left. */
  setPhotos(entityId, summary, files, previous = null) {
    if (typeof entityId !== "string" || !/^todo\.[a-z0-9_]+$/.test(entityId)) throw new Error("Not a to-do entity");
    const key = taskKey(summary);
    if (!key) throw new Error("Task name required");
    const val = photoList(files);
    const cur = this.photos;
    const map = { ...(cur[entityId] || {}) };
    const before = [...(map[key] || []), ...(previous != null && taskKey(previous) !== key ? map[taskKey(previous)] || [] : [])];
    if (previous != null && taskKey(previous) !== key) delete map[taskKey(previous)];
    if (val.length) map[key] = val;
    else delete map[key];
    const all = { ...cur };
    if (Object.keys(map).length) all[entityId] = map;
    else delete all[entityId];
    this.data.photos = all;
    const used = this.photosInUse();
    const left = before.filter((f) => !used.has(f));
    // The name of an attachment that left goes with it
    if (left.some((f) => this.anexos[f])) this.data.anexos = Object.fromEntries(Object.entries(this.anexos).filter(([f]) => !left.includes(f)));
    this.save();
    return left;
  }

  /**
   * A task the app deleted, with no other of the same name: its points, rooms, equipment, who does it and photos go (key: its taskKey). The files
   * and their names stay: the Desfazer gives them back, and what nobody uses leaves later.
   */
  forgetTask(entityId, key) {
    let n = 0;
    for (const field of ["points", "rooms", "equips", "ext", "photos", "passos", "chegar", ...Object.keys(FIELDS)]) {
      const cur = this.data[field] || {};
      if (!cur[entityId] || !Object.hasOwn(cur[entityId], key)) continue;
      const { [key]: was, ...map } = cur[entityId];
      const all = { ...cur, [entityId]: map };
      if (!Object.keys(map).length) delete all[entityId];
      this.data[field] = all;
      n++;
    }
    if (n) this.save();
    return n;
  }

  /**
   * Lists whose entity_id changed in Home Assistant ({old: new}, all at once: two may have swapped names). What the app keeps of each goes to the
   * new one; what is already there for the new one stays. True when something moved.
   */
  renameLists(swap) {
    const newItem = (id) => (Object.hasOwn(swap, id) ? swap[id] : id);
    let changed = false;
    const mapData = (m) => {
      if (!Object.keys(m || {}).some((id) => newItem(id) !== id)) return m;
      changed = true;
      const out = {};
      for (const [id, v] of Object.entries(m)) out[newItem(id)] = newItem(id) === id ? { ...(out[id] || {}), ...v } : { ...v, ...(out[newItem(id)] || {}) };
      return out;
    };
    const d = this.data;
    d.prefs.lists = mapData(d.prefs.lists);
    for (const field of ["points", "rooms", "equips", "ext", "photos", "dues", "dues_feitas", "notas", "passos", "chegar", ...Object.keys(FIELDS)]) if (d[field]) d[field] = mapData(d[field]);
    for (const k of LIST_IDS) {
      const ids = d.prefs.app[k];
      if (!Array.isArray(ids) || !ids.some((id) => newItem(id) !== id)) continue;
      d.prefs.app = { ...d.prefs.app, [k]: [...new Set(ids.map(newItem))] };
      changed = true;
    }
    for (const r of Object.values(d.rules)) {
      if (newItem(r.entity_id) === r.entity_id) continue;
      r.entity_id = newItem(r.entity_id);
      changed = true;
    }
    if (changed) this.save();
    return changed;
  }

  // ---- Anexos: the name the file had and when it came (the file itself is in /data/fotos)
  get anexos() {
    return this.data.anexos || {};
  }

  /** {nome, em} of an attachment ({} when the app has nothing of it: a photo of before 2.161.0). */
  attachmentMeta(file) {
    return this.anexos[file] || {};
  }

  /** Keeps the name and the time of a file that has just come (it may not be in a task yet: the form saves later). */
  setAttachmentMeta(file, { nome: name = "", em: at = Date.now() } = {}) {
    if (!PHOTO_RE.test(String(file))) return;
    const n = attachmentName(name);
    this.data.anexos = { ...this.anexos, [file]: { ...(n ? { nome: n } : {}), em: at } };
    this.save();
  }

  get rooms() {
    return this.data.rooms || {};
  }

  /**
   * The deadlines the app keeps, for the lists whose integration takes no date (the Alexa, the Shopping list): by the name of the task, like the
   * points. dueFor -> "2026-11-20" | "2026-11-20T15:00:00" | null.
   */
  get dues() {
    return this.data.dues || {};
  }

  dueFor(entityId, summary) {
    const map = this.dues[entityId];
    return (map && map[taskKey(summary)]) || null;
  }

  /** Sets (a date or a date and time) or clears (null) the deadline of a task; `previous`: the old name after a rename. */
  setDue(entityId, summary, due, previous = null) {
    if (typeof entityId !== "string" || !/^todo\.[a-z0-9_]+$/.test(entityId)) throw new Error("Not a to-do entity");
    const key = taskKey(summary);
    if (!key) throw new Error("Task name required");
    const all = { ...this.dues };
    const map = { ...(all[entityId] || {}) };
    if (previous != null && taskKey(previous) !== key) delete map[taskKey(previous)];
    const d = cleanDue(due);
    if (d) map[key] = d;
    else delete map[key];
    if (Object.keys(map).length) all[entityId] = map;
    else delete all[entityId];
    this.data.dues = all;
    this.save();
    return d;
  }

  /** Moves the deadline of a task to its new name (a rename). */
  renameDue(entityId, from, to) {
    const d = this.dueFor(entityId, from);
    if (d && taskKey(from) !== taskKey(to)) this.setDue(entityId, to, d, from);
  }

  /**
   * The deadlines of a list follow its tasks (itens: the list now; antes: the one until now, null the first time the app
   * sees it): the one of a task done or deleted goes. 2.176.0 (concluir e Desfazer perdia o prazo): the one of a task done
   * waits by its uid (dues_feitas), and the task opened again has it back, unless another open one has the same name.
   * Returns {sairam, voltaram}: how many went and came back.
   */
  followDues(entityId, items, before = null) {
    const map = this.dues[entityId] || {};
    const storedList = (this.data.dues_feitas || {})[entityId] || {};
    const openOnes = new Map(); // task key → how many open ones
    for (const i of items) if (i.status === "needs_action") openOnes.set(taskKey(i.summary), (openOnes.get(taskKey(i.summary)) || 0) + 1);
    const wasOpen = before && before.length && new Set(before.filter((i) => i.status === "needs_action").map((i) => i.uid));
    const dues = Object.fromEntries(Object.entries(map).filter(([k]) => openOnes.has(k)));
    const doneList = {};
    let cameBackList = 0;
    for (const i of items) {
      const k = taskKey(i.summary);
      const was = storedList[i.uid];
      if (i.status === "completed") {
        const due = was || ((wasOpen ? wasOpen.has(i.uid) : !openOnes.has(k)) && map[k]);
        if (due) doneList[i.uid] = due;
      } else if (was && !dues[k] && openOnes.get(k) === 1) {
        dues[k] = was;
        cameBackList++;
      }
    }
    const theyLeft = Object.keys(map).filter((k) => !openOnes.has(k)).length;
    const swap = (field, newItem, stale) => {
      if (JSON.stringify(newItem) === JSON.stringify(stale)) return false;
      const { [entityId]: _, ...otherOnes } = this.data[field] || {};
      this.data[field] = Object.keys(newItem).length ? { ...otherOnes, [entityId]: newItem } : otherOnes;
      return true;
    };
    if ([swap("dues", dues, map), swap("dues_feitas", doneList, storedList)].some(Boolean)) this.save();
    return { sairam: theyLeft, voltaram: cameBackList };
  }

  /**
   * The notes the app keeps, for the lists whose integration takes no description (the Shopping list): by the name of the task, like the deadlines.
   * noteFor -> "text" | null.
   */
  get notas() {
    return this.data.notas || {};
  }

  noteFor(entityId, summary) {
    const map = this.notas[entityId];
    return (map && map[taskKey(summary)]) || null;
  }

  /** Sets (a text) or clears (null or empty) the notes of a task; `previous`: the old name after a rename. */
  setNote(entityId, summary, text, previous = null) {
    if (typeof entityId !== "string" || !/^todo\.[a-z0-9_]+$/.test(entityId)) throw new Error("Not a to-do entity");
    const key = taskKey(summary);
    if (!key) throw new Error("Task name required");
    const all = { ...this.notas };
    const map = { ...(all[entityId] || {}) };
    if (previous != null && taskKey(previous) !== key) delete map[taskKey(previous)];
    let t = cleanNote(text);
    if (t && !(key in map) && Object.keys(map).length >= MAX_NOTE_COUNT) t = null; // a lista cheia: a nota nova não entra
    if (t) map[key] = t;
    else delete map[key];
    if (Object.keys(map).length) all[entityId] = map;
    else delete all[entityId];
    this.data.notas = all;
    this.save();
    return t;
  }

  /** Moves the notes of a task to its new name (a rename). */
  renameNote(entityId, from, to) {
    const t = this.noteFor(entityId, from);
    if (t && taskKey(from) !== taskKey(to)) this.setNote(entityId, to, t, from);
  }

  /**
   * The notes of a list whose task is gone go (done ones keep theirs: the Concluídos shows them); keep: the task keys
   * still in the list; only: just these keys (the ones the app deleted), or all of the list.
   */
  dropNotes(entityId, keep, only = null) {
    const map = this.notas[entityId];
    if (!map) return 0;
    const gone = Object.keys(map).filter((k) => !keep.has(k) && (!only || only.has(k)));
    if (!gone.length) return 0;
    const all = { ...this.notas };
    const next = { ...map };
    for (const k of gone) delete next[k];
    if (Object.keys(next).length) all[entityId] = next;
    else delete all[entityId];
    this.data.notas = all;
    this.save();
    return gone.length;
  }

  get equips() {
    return this.data.equips || {};
  }

  /** Sets the items of a task (an InventarIA item id or a list of them; null or [] removes). */
  setEquip(entityId, summary, equip, previous = null) {
    return this._setLink("equips", entityId, summary, equip, previous);
  }

  /** The items of a task (InventarIA ids), [] when none. */
  equipsFor(entityId, summary) {
    const map = this.equips[entityId];
    return linkIds(map && map[taskKey(summary)]);
  }

  /** The rooms of a task (InventarIA ids), [] when none (several when its items are in several rooms). */
  roomsFor(entityId, summary) {
    const map = this.rooms[entityId];
    return linkIds(map && map[taskKey(summary)]);
  }

  /** The room of a task (an InventarIA room id; the first one when several), or null. */
  roomFor(entityId, summary) {
    return this.roomsFor(entityId, summary)[0] || null;
  }

  /** Sets the room(s) of a task (an id or a list; null or [] removes); `previous` is the old name after a rename. */
  setRoom(entityId, summary, room, previous = null) {
    return this._setLink("rooms", entityId, summary, room, previous);
  }

  /**
   * A task with a new name or in another list takes along the rooms and the items kept for it, as they are (also one the InventarIA did not list
   * yet). False when there was nothing to take.
   */
  movePlace(fromEntity, from, toEntity, to) {
    if (fromEntity === toEntity && taskKey(from) === taskKey(to)) return false;
    let moved = false;
    for (const [field, ids] of [["rooms", this.roomsFor(fromEntity, from)], ["equips", this.equipsFor(fromEntity, from)]]) {
      if (!ids.length) continue;
      this._setLink(field, toEntity, to, ids);
      this._setLink(field, fromEntity, from, null);
      moved = true;
    }
    return moved;
  }

  /** rooms / equips: {todo.x: {task key: id}}, by the name of the task (like the points). */
  _setLink(field, entityId, summary, value, previous = null) {
    if (typeof entityId !== "string" || !/^todo\.[a-z0-9_]+$/.test(entityId)) throw new Error("Not a to-do entity");
    const key = taskKey(summary);
    if (!key) throw new Error("Task name required");
    const bad = field === "rooms" ? "Cômodo inválido" : "Equipamento inválido";
    if (Array.isArray(value)) {
      if (value.some((x) => !LINK_ID.test(String(x)))) throw new Error(bad);
      const ids = linkIds(value);
      value = ids.length ? linkValue(ids) : null;
    } else if (value != null && value !== "" && !LINK_ID.test(String(value))) throw new Error(bad);
    const cur = this.data[field] || {};
    const map = { ...(cur[entityId] || {}) };
    if (previous != null && taskKey(previous) !== key) delete map[taskKey(previous)];
    if (Array.isArray(value) ? value.length : value) map[key] = Array.isArray(value) ? value : String(value);
    else delete map[key];
    const all = { ...cur };
    if (Object.keys(map).length) all[entityId] = map;
    else delete all[entityId];
    this.data[field] = all;
    this.save();
    return all;
  }

  /** Points a task is worth (0: none). */
  pointsFor(entityId, summary) {
    const map = this.data.points[entityId];
    return (map && map[taskKey(summary)]) || 0;
  }

  /** Sets the points of a task (0 removes); `previous` is the old name after a rename. */
  setPoints(entityId, summary, points, previous = null) {
    if (typeof entityId !== "string" || !/^todo\.[a-z0-9_]+$/.test(entityId)) throw new Error("Not a to-do entity");
    const key = taskKey(summary);
    if (!key) throw new Error("Task name required");
    const n = Math.round(Number(points) || 0);
    if (n < 0 || n > 1000) throw Object.assign(new Error("Os pontos vão de 0 a 1000."), { code: "invalid_format" });
    const map = { ...(this.data.points[entityId] || {}) };
    if (previous != null && taskKey(previous) !== key) delete map[taskKey(previous)];
    if (n) map[key] = n;
    else delete map[key];
    const all = { ...this.data.points };
    if (Object.keys(map).length) all[entityId] = map;
    else delete all[entityId];
    this.data.points = all;
    this.save();
    return all;
  }

  static clean(raw, fields) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new Error("prefs must be an object");
    const out = {};
    for (const [key, value] of Object.entries(raw)) {
      const spec = fields[key];
      if (!spec) continue;
      if (value === null) {
        out[key] = null;
        continue;
      }
      const [type, limit] = spec;
      if (type === "boolean") out[key] = Boolean(value);
      else if (type === "integer") {
        if (!Number.isInteger(value)) throw new Error(`${key} must be an integer`);
        out[key] = value;
      }
      else if (type === "string") {
        if (typeof value !== "string") throw new Error(`${key} must be text`);
        out[key] = value.trim().slice(0, limit);
      } else if (type === "list") {
        if (!Array.isArray(value) || !value.every((v) => typeof v === "string")) throw new Error(`${key} must be a list of text`);
        out[key] = value.slice(0, limit).map((v) => v.slice(0, 255));
      } else if (type === "order") {
        // {who: [ids]}: up to `limit` people, each a list of short ids without repeats; empty = unset
        if (!isObj(value)) throw new Error(`${key} must be an object`);
        const by = {};
        for (const [who, ids] of Object.entries(value).slice(0, limit)) {
          if (!Array.isArray(ids) || !ids.length || !ids.every((v) => typeof v === "string" && /^[a-z]{1,20}$/.test(v))) continue;
          by[String(who).slice(0, 80)] = [...new Set(ids)].slice(0, 30);
        }
        out[key] = Object.keys(by).length ? by : null;
      } else if (type === "days") {
        // {who: "AAAA-MM-DD"}, up to `limit` people; empty = unset
        if (!isObj(value)) throw new Error(`${key} must be an object`);
        const by = Object.entries(value).slice(0, limit).filter(([, d]) => dayOk(d)).map(([who, d]) => [String(who).slice(0, 80), d]);
        out[key] = by.length ? Object.fromEntries(by) : null;
      }
    }
    return out;
  }

  static merge(target, changes) {
    const merged = { ...target };
    for (const [k, v] of Object.entries(changes)) {
      if (v === null || v === "") delete merged[k];
      else merged[k] = v;
    }
    return merged;
  }

  setListPrefs(entityId, changes) {
    if (typeof entityId !== "string" || !entityId.startsWith("todo.") || entityId.length > 255) {
      throw new Error("Not a to-do entity");
    }
    const clean = Store.clean(changes, LIST_FIELDS);
    const lists = { ...this.data.prefs.lists };
    const merged = Store.merge(lists[entityId] || {}, clean);
    if (Object.keys(merged).length) {
      if (!lists[entityId] && Object.keys(lists).length >= 500) throw new Error("Too many lists");
      lists[entityId] = merged;
    } else delete lists[entityId];
    this.data.prefs.lists = lists;
    this.save();
    return this.data.prefs;
  }

  /** De quem é: whose each list is ({todo.x: "Ana"}). */
  get owners() {
    const out = {};
    for (const [id, p] of Object.entries(this.data.prefs.lists || {})) if (p && typeof p.owner === "string" && p.owner.trim()) out[id] = p.owner.trim();
    return out;
  }

  /**
   * The owners the CronologIA had (Tarefas do ResolvIA › De quem é, before 1.53.0), taken once: only for
   * lists without an owner here. Returns how many were taken.
   */
  adoptOwners(fromCronologia) {
    if (this.data.owners_adopted || !isObj(fromCronologia)) return 0;
    let n = 0;
    for (const [id, name] of Object.entries(fromCronologia).slice(0, 100)) {
      const who = typeof name === "string" ? name.trim().slice(0, 80) : "";
      if (!/^todo\.[a-z0-9_]+$/.test(id) || !who || this.owners[id]) continue;
      this.data.prefs.lists = { ...this.data.prefs.lists, [id]: { ...(this.data.prefs.lists[id] || {}), owner: who } };
      n++;
    }
    this.data.owners_adopted = true;
    this.save();
    return n;
  }

  /** The day a daily alert last went out ("YYYY-MM-DD" or null). */
  alertSent(key) {
    return (this.data.alerts && this.data.alerts[key]) || null;
  }

  markAlert(key, day) {
    this.data.alerts = { ...(this.data.alerts || {}), [key]: day };
    this.save();
  }

  setAppPrefs(changes) {
    const clean = Store.clean(changes, APP_FIELDS);
    if ("ai_entity" in clean && clean.ai_entity !== null && !AI_RE.test(clean.ai_entity)) clean.ai_entity = null;
    if ("ai_photos" in clean && clean.ai_photos !== null && !AI_RE.test(clean.ai_photos)) clean.ai_photos = null;
    if ("voice_engine" in clean && clean.voice_engine !== null && !/^[a-z0-9_.]+$/.test(clean.voice_engine)) clean.voice_engine = null;
    checkAlert(clean);
    this.data.prefs.app = Store.merge(this.data.prefs.app, clean);
    this.save();
    return this.data.prefs;
  }
}
