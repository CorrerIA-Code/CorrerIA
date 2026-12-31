// As listas do Home Assistant e o que o app põe por cima: os prazos e as notas que a lista não guarda, a tarefa que mudou de nome
// ou foi apagada, e as listas que entram e saem.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { datesInfo } from "../data/store.js";
import { listLooks } from "../reports/report.js";
import { Recurring, emptyByMistake } from "./recurring.js";
import { interval } from "./repeat-types.js";
import { DueAlert } from "./due-alert.js";
import { log } from "../shared/http.js";
import {
  DEV, TOKEN, store, PHOTO_DIR, stored, ha, todoStates, appDueIds, appDescIds, deletedRows, rawStates, rawItems, itemWatchers, notifyData,
  repeatOn, historyLog, ownersOn, ownerOf, splitOnMark, HA_REST, ages, listWatchers,
} from "./context.js";
import { restore, taskSensors } from "./wiring.js";
import { arrive, where, readItems, messagesLeft } from "./alerts.js";
import { dueDateIn, ruleOf, comesBackAlone, rememberPerson, snapshotAfter } from "./snapshots.js";
import { suggestion, saveSuggest } from "./suggest-run.js";
import { doneInAgenda } from "./points.js";
import { addDone } from "./moved-done.js";
import { lastLists, publishedLists, publishPresence } from "../integrations/presence.js";
import { taskKey } from "../helpers/task-key.js";
import { toIsoDay } from "../shared/dates.js";

const DAY_MS = DEV ? Number(process.env.RESOLVIA_DAY_MS || 0) : 0;

// ---- Prazo no ResolvIA: the lists whose integration takes no date (the Alexa, the Shopping list) get a deadline kept by the app, by the name of
// the task, like the points. Their state goes to the screen and to the parts of the app with the date features on (resolvia_prazo marks them); the
// date the screen, the repetition, the tools or a restore send with add_item/update_item stays here (appSend), and the items come with it
// (itemsWithDue). A task done or deleted loses it. Nothing changes in Home Assistant. Notas no ResolvIA: do mesmo jeito, a lista cuja integração não
// aceita notas ganha as notas guardadas pelo app (resolvia_notas), com as concluídas; a tarefa apagada perde a dela.
const F_DUE = 16 | 32; // SET_DUE_DATE | SET_DUE_DATETIME
const F_DESC = 64; // SET_DESCRIPTION_ON_ITEM
const keysLeave = new Map(); // entity_id -> Map(task key -> the uids the app deleted): their notes and deadlines go when the list shows them gone
// the lists whose integration writes dates of its own without taking one (Alertas dos Aparelhos: "unavailable
// since…"): those dates are information, so no deadlines of the app there
const infoDates = new Set();
function withAppDue(id, st) {
  const f = Number(st && st.attributes && st.attributes.supported_features) || 0;
  const edits = !!st && !!(f & (1 | 4));
  const due = edits && !(f & F_DUE) && !infoDates.has(id);
  const desc = edits && !(f & F_DESC);
  if (due) appDueIds.add(id);
  else appDueIds.delete(id);
  if (desc) appDescIds.add(id);
  else appDescIds.delete(id);
  if (!due && !desc) return st;
  const attributes = { ...st.attributes, supported_features: f | (due ? F_DUE : 0) | (desc ? F_DESC : 0) };
  if (due) attributes.resolvia_prazo = true;
  if (desc) attributes.resolvia_notas = true;
  return { ...st, attributes };
}
/** The items of a list with the deadlines the app keeps (only the open ones without a date of their own) and its notes. */
export function itemsWithDue(id, items) {
  const map = appDueIds.has(id) && store.dues[id];
  const notesList = appDescIds.has(id) && store.notas[id];
  if ((!map && !notesList) || !Array.isArray(items)) return items;
  return items.map((i) => {
    if (!i) return i;
    const k = taskKey(i.summary);
    const due = map && i.status === "needs_action" && !i.due && map[k];
    const note = notesList && !i.description && notesList[k];
    return due || note ? { ...i, ...(due ? { due } : {}), ...(note ? { description: note } : {}) } : i;
  });
}
/** A deadline of the app changed: the screens following the list and the alert see it now. */
export function pushDues(id) {
  const raw = rawItems.get(id);
  if (!raw) return;
  const items = itemsWithDue(id, raw);
  recurring.items.set(id, items);
  for (const w of itemWatchers) if (w.entity === id) w.session.event(w.id, { items });
  publishPresence();
  taskSensors.schedule();
}
/**
 * What the app keeps by the name of a task (points, room, equipment, who does it, photos) goes with the task the app deletes: a new one with the
 * same name was born with them. Marked before Home Assistant is asked (it sends the list before it answers); the function returned takes the marks
 * back when it refuses. Clearing the done ones marks nothing: a task written again every week keeps what it is worth.
 */
function markDeleted(id, items) {
  const raw = rawItems.get(id) || [];
  const m = deletedRows.get(id) || new Map();
  const newList = [];
  for (const x of items) {
    const it = raw.find((i) => i.uid === x) || raw.find((i) => i.summary === x);
    if (!it || !it.uid || m.has(it.uid)) continue;
    m.set(it.uid, taskKey(it.summary));
    newList.push(it.uid);
  }
  if (m.size) deletedRows.set(id, m);
  return () => {
    for (const uid of newList) m.delete(uid);
    if (!m.size) deletedRows.delete(id);
  };
}
/** 2.183.0 (Apagados): the tasks about to be deleted, with all the app keeps of each: what the Trazer de volta needs. */
function whatTheyHad(id, items) {
  const itemList = itemsWithDue(id, rawItems.get(id) || []);
  const leaving = items.map((x) => itemList.find((i) => i.uid === x) || itemList.find((i) => i.summary === x)).filter(Boolean);
  return leaving.map((i) => {
    const others = itemList.filter((o) => !leaving.includes(o) && taskKey(o.summary) === taskKey(i.summary)).length;
    const r = ruleOf(id, i);
    const ruleDef = r && Object.fromEntries(["days", "tipo", "dias", "dia", "mes", "cada", "desde", "uteis"].filter((k) => r[k] != null).map((k) => [k, r[k]]));
    return {
      ...(others ? { outras: others } : {}),
      item: { summary: i.summary, description: i.description || "", due: i.due || null, status: i.status },
      tinha: { points: store.pointsFor(id, i.summary) || 0, rooms: store.roomsFor(id, i.summary), equips: store.equipsFor(id, i.summary), ext: store.externalFor(id, i.summary) || null, passos: store.stepsFor(id, i.summary), tempo: store.ofTask("tempos", id, i.summary), dono: store.ofTask("quem", id, i.summary), nao: store.ofTask("nao_faz", id, i.summary), folha: store.ofTask("folhas", id, i.summary), chegar: store.arriveFor(id, i.summary), photos: store.photosFor(id, i.summary), anexos: Object.fromEntries(store.photosFor(id, i.summary).map((f) => [f, store.attachmentMeta(f)])), regra: ruleDef || null },
    };
  });
}
/** A task with this name is in the list again: it leaves the Apagados, and its files have the name and the day they had (only the files in use keep
 *  them when the app opens). data: the add_item; deletedId: which one of the Apagados (the Trazer de volta says it). */
function cameBack(id, data, deletedId = "") {
  const { tinha: had = {} } = stored.voltou(id, String(data.item), { id: deletedId, due: data.due_datetime || data.due_date || "" }) || {};
  for (const [f, meta] of Object.entries(had.anexos || {})) if (meta.em && !store.attachmentMeta(f).em) store.setAttachmentMeta(f, meta);
}
/** The name of a list as the screens show it. */
const nameOfList = (id) => ((dueLists().get(id) || {}).name || id);
export const tasksIn = (id) => rawItems.get(id) || [];
/** A file that a task may be leaving stays 30 days more (the Desfazer, a previous version), counted from now: see sweepPhotos. */
export function holdPhoto(f) {
  try {
    const full = path.join(PHOTO_DIR, f);
    const meta = store.attachmentMeta(f);
    if (!meta.em) store.setAttachmentMeta(f, { nome: meta.nome, em: Math.round(fs.statSync(full).mtimeMs) }); // the day the screen shows
    fs.utimesSync(full, new Date(), new Date());
  } catch {
    /* the file is gone */
  }
}
/** What the app keeps of a task goes, but its files (holdPhoto). */
function forgetTask(id, key) {
  const photos = store.photosFor(id, key);
  const n = store.forgetTask(id, key);
  const used = store.photosInUse();
  for (const f of photos) if (!used.has(f)) holdPhoto(f);
  return n;
}
/** The marked ones that are out of the list: what was theirs goes, unless another with the name is there or a repetition brings it back. */
export function clearDeleted(id) {
  const m = deletedRows.get(id);
  if (!m) return;
  const raw = rawItems.get(id) || [];
  const uids = new Set(raw.map((i) => i.uid));
  const names = new Set(raw.map((i) => taskKey(i.summary)));
  const comeBack = new Set(recurring.rulesFor(id).map((r) => taskKey(r.match || r.summary)));
  let n = 0;
  for (const [uid, key] of [...m]) {
    if (uids.has(uid) || (comeBack.has(key) && !names.has(key))) continue;
    m.delete(uid);
    if (!names.has(key)) n += forgetTask(id, key);
  }
  if (!m.size) deletedRows.delete(id);
  if (!n) return;
  notifyData({ apagadas: true });
  publishPresence();
}
/**
 * A rename takes the deadline and the notes the app keeps along before Home Assistant tells the old name is gone (it sends the list before it
 * answers). Refused, or with Home Assistant away, the function returned puts them back (the task, with the name it had, lost them); without an
 * answer the new name keeps them too, and the next list says which one is right. it: the task renamed; another with the name of before keeps them too.
 */
function takeToName(id, src, to, it) {
  if (taskKey(src) === taskKey(to)) return () => {};
  const was = [src, to].map((n) => [n, store.dueFor(id, n), store.noteFor(id, n)]);
  const online = ha.ready;
  const stays = !!it && (rawItems.get(id) || []).some((i) => i !== it && taskKey(i.summary) === taskKey(src));
  if (appDueIds.has(id)) store.renameDue(id, src, to, stays);
  if (appDescIds.has(id)) store.renameNote(id, src, to, stays);
  return (err) => {
    for (const [n, due, note] of online && !err.doHA ? was.slice(0, 1) : was) {
      if (appDueIds.has(id)) store.setDue(id, n, due);
      if (appDescIds.has(id)) store.setNote(id, n, note);
    }
  };
}
/** The tasks (or the names, of the ones not in the list now) the app is deleting. Returns how to forget it, for when Home Assistant refuses. */
function willLeave(id, gone, names) {
  const leaves = keysLeave.get(id) || new Map();
  const add = (key, uid) => leaves.set(key, new Set([...(leaves.get(key) || []), ...(uid ? [uid] : [])]));
  for (const i of gone) add(taskKey(i.summary), i.uid);
  for (const n of names) add(taskKey(n));
  if (leaves.size) keysLeave.set(id, leaves);
  return () => {
    for (const k of [...gone.map((i) => i.summary), ...names]) leaves.delete(taskKey(k));
  };
}
/** ha.send for the parts that change tasks: the date of a list without dates and the notes of a list without notes stay in the app. */
export async function appSend(msg, timeout, deletedId = "") {
  if (msg && msg.type === "todo/item/list") {
    const r = await ha.send(msg, timeout);
    return r && (appDueIds.has(msg.entity_id) || appDescIds.has(msg.entity_id)) ? { ...r, items: itemsWithDue(msg.entity_id, r.items) } : r;
  }
  if (msg && msg.feita) return addDone(msg);
  if (msg && msg.volta) {
    const { volta: deletedId, ...request } = msg; // which one of the Apagados is coming back
    return appSend(request, timeout, deletedId);
  }
  const todo = msg && msg.type === "call_service" && msg.domain === "todo";
  const ids = todo ? [].concat((msg.target && msg.target.entity_id) || []) : [];
  // The tasks the app deletes from a list without notes or without dates: what the app keeps goes when the list shows them gone (not before: the
  // repetition adds the next one, with the same name, before deleting the done one)
  let theyStay = () => {};
  if (todo && (msg.service === "remove_item" || msg.service === "remove_completed_items") && ids.length === 1 && (appDescIds.has(ids[0]) || appDueIds.has(ids[0]))) {
    const raw = rawItems.get(ids[0]) || [];
    const leaves = msg.service === "remove_item" ? [].concat((msg.service_data && msg.service_data.item) || []).map(String) : null;
    const gone = raw.filter((i) => (leaves ? leaves.includes(i.uid) || leaves.includes(i.summary) : i.status === "completed"));
    theyStay = willLeave(ids[0], gone, (leaves || []).filter((k) => !raw.some((i) => i.uid === k || i.summary === k)));
  }
  if (todo && msg.service === "remove_item" && ids.length === 1) {
    const { fica: stays, ...request } = msg; // Fica: it goes to another list, or comes back by its repetition
    const items = [].concat((msg.service_data && msg.service_data.item) || []).map(String);
    const were = stays ? [] : whatTheyHad(ids[0], items);
    const unmark = markDeleted(ids[0], items);
    try {
      const out = await ha.send(request, timeout);
      stored.didDelete(ids[0], nameOfList(ids[0]), were);
      return out;
    } catch (err) {
      unmark();
      theyStay();
      throw err;
    }
  }
  const change = todo && (msg.service === "add_item" || msg.service === "update_item");
  const id = change && ids.length === 1 && (appDueIds.has(ids[0]) || appDescIds.has(ids[0])) ? ids[0] : null;
  const newOne = todo && msg.service === "add_item" && ids.length === 1 && (msg.service_data || {}).item ? msg.service_data : null;
  if (!id) {
    const out = await ha.send(msg, timeout).catch((err) => {
      theyStay();
      throw err;
    });
    if (newOne) cameBack(ids[0], newOne, deletedId);
    return out;
  }
  const data = { ...(msg.service_data || {}) };
  const appDue = appDueIds.has(id);
  const appDesc = appDescIds.has(id);
  const hasDue = appDue && ("due_date" in data || "due_datetime" in data);
  const due = data.due_datetime || data.due_date || null;
  const hasDesc = appDesc && "description" in data;
  const note = data.description;
  if (appDue) {
    delete data.due_date;
    delete data.due_datetime;
  }
  if (appDesc) delete data.description;
  let summary = msg.service === "add_item" ? String(data.item || "") : null;
  let back = () => {};
  if (msg.service === "update_item") {
    const it = (rawItems.get(id) || []).find((i) => i.uid === data.item || i.summary === data.item);
    const before = it ? it.summary : String(data.item || "");
    summary = data.rename ? String(data.rename) : before;
    if (data.rename && before) back = takeToName(id, before, data.rename, it);
  }
  // in an empty list (what the app keeps of the gone ones stays: it may be a glitch), a new task without a deadline or without notes doesn't take the
  // ones of a gone one with the same name; before asking: Home Assistant sends the list, with the new one in it, before it answers
  if (msg.service === "add_item" && rawItems.has(id) && !rawItems.get(id).length) {
    if (appDue && !hasDue && store.dueFor(id, summary)) store.setDue(id, summary, null);
    if (appDesc && !hasDesc && store.noteFor(id, summary)) store.setNote(id, summary, null);
  }
  // only the date or the notes changed: nothing for Home Assistant
  const onlyHere = msg.service === "update_item" && Object.keys(data).length <= 1;
  const out = onlyHere
    ? {}
    : await ha.send({ ...msg, service_data: data }, timeout).catch((err) => {
        back(err);
        throw err;
      });
  if (hasDue && summary) store.setDue(id, summary, due);
  if (hasDesc && summary) store.setNote(id, summary, note);
  if (summary && (hasDue || hasDesc)) pushDues(id);
  if (newOne) cameBack(id, newOne, deletedId);
  return out;
}
export const haApp = new Proxy(ha, {
  get(t, k) {
    if (k === "send") return appSend;
    const v = t[k];
    return typeof v === "function" ? v.bind(t) : v;
  },
});
// A list with deadlines on (a fixed repetition comes back the next day, already with its next day as the deadline)
const dueDatesOf = (id) => {
  const st = todoStates.get(id);
  const f = Number(st && st.attributes && st.attributes.supported_features) || 0;
  return store.prefs.app.due_off !== true && !!(f & F_DUE) && !datesInfo(store.prefs.lists[id], f);
};
export const recurring = new Recurring({ ha: haApp, store, log, states: todoStates, dayMs: DAY_MS, enabled: repeatOn, prazos: dueDatesOf });
const itemSubs = new Map(); // entity_id -> subscription (for the recurring engine and the ages)
// Mais › Configurações › Opções › Prazos › Avisar o que vence hoje: the lists as the screens show them (name, deadlines on or not)
const dueList = (id, st) => {
  const all = (store.prefs.lists || {})[id] || {};
  const prefs = ownersOn() || !all.owner ? all : { ...all, owner: "" }; // De quem é off: the alert goes to everyone
  return { name: prefs.name || (st.attributes && st.attributes.friendly_name) || id, features: Number((st.attributes && st.attributes.supported_features) || 0), prefs, quem: splitOnMark() ? (store.data.quem || {})[id] : null };
};
const isOut = (st) => !st || st.state === "unavailable" || st.state === "unknown";
export const dueLists = () => new Map([...todoStates].filter(([, st]) => !isOut(st)).map(([id, st]) => [id, dueList(id, st)]));
/** As listas que aparecem, com prazo, e ainda não responderam: o Home Assistant (ou a integração delas) está subindo. */
const listsWithoutAnswer = () =>
  [...todoStates]
    .filter(([id, st]) => isOut(st) || !recurring.items.has(id) || emptyByMistake(recurring.items.get(id), st))
    .map(([id, st]) => dueList(id, st))
    .filter((l) => !l.prefs.hidden && !datesInfo(l.prefs, l.features || F_DUE)); // sem resposta, ela pode não dizer o que aceita
// it goes to each person of Home Assistant, on the phones tied to them there
export const dueAlert = new DueAlert({ ha, store, lists: dueLists, items: recurring.items, log, missing: listsWithoutAnswer });
/** The lists for the tools, in the order of the app, with the names and what each one takes. */
/** A list of shopping, as the screen sees it (the icon chosen, or the one the name gives: guessIcon of util.js). */
function isShoppingList(id, look, prefs) {
  if (prefs.icon) return prefs.icon === "shopping-cart";
  return /shopping|compra|mercado|supermerc|feira/.test(`${(look && look.name) || ""} ${(look && look.group) || ""} ${id}`.toLowerCase());
}

export async function toolLists() {
  const looks = await lookOfLists();
  const dueOn = store.prefs.app.due_off !== true;
  const rows = [...todoStates].map(([id, st]) => {
    const prefs = store.prefs.lists[id] || {};
    const features = Number(st.attributes.supported_features) || 0;
    return { id, name: looks.get(id).name, features, hidden: !!prefs.hidden, owner: ownerOf(prefs), unavailable: st.state === "unavailable" || st.state === "unknown", compras: isShoppingList(id, looks.get(id), prefs), due: dueOn && !datesInfo(prefs, features) };
  });
  const order = [...looks.keys()];
  return rows.sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
}
/**
 * A new list in Home Assistant, as the person does on the screen (Adicionar integração › Lista de tarefas local): the config flow of local_todo, by
 * the REST API. Returns the id of the new to-do entity (or "" when it is not there yet).
 */
export async function createList(name) {
  try {
    return await makeList(name);
  } catch (err) {
    log.warn(`Nova lista: ${err.message}`); // the screen and the CorrerIA say how to make it in Home Assistant
    throw err;
  }
}
async function makeList(name) {
  const post = async (url, body) => {
    const res = await fetch(`${HA_REST}${url}`, { method: "POST", headers: { Authorization: `Bearer ${TOKEN}`, "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(15000) });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  };
  const flow = await post("/config/config_entries/flow", { handler: "local_todo", show_advanced_options: false });
  const done = await post(`/config/config_entries/flow/${encodeURIComponent(flow.flow_id)}`, { todo_list_name: name });
  if (!done || done.type !== "create_entry") throw new Error((done && (done.reason || JSON.stringify(done.errors || {}))) || "sem resposta");
  const entry = done.result && done.result.entry_id;
  for (let i = 0; i < 10 && entry; i++) {
    const reg = await ha.send({ type: "config/entity_registry/list" }).catch(() => []);
    const e = (reg || []).find((x) => x.config_entry_id === entry && String(x.entity_id).startsWith("todo."));
    if (e) return e.entity_id;
    await new Promise((r) => setTimeout(r, 300));
  }
  return "";
}
/** As listas que aparecem (as marcadas), na ordem do app. */
export const visibleLists = () => [...dueLists()].filter(([, l]) => !l.prefs.hidden).map(([id]) => id);
export const registryState = { cache: null };

export const isTodo = (id) => typeof id === "string" && /^todo\.[a-z0-9_]+$/.test(id);

// ------------------------------------------------------------------ Home Assistant side

export function setTodoState(entityId, raw) {
  const state = withAppDue(entityId, raw);
  if (raw) rawStates.set(entityId, raw);
  else rawStates.delete(entityId);
  if (state) todoStates.set(entityId, state);
  else todoStates.delete(entityId);
  if (lastLists && JSON.stringify(publishedLists()) !== lastLists) publishPresence();
  for (const w of listWatchers) w.session.event(w.id, { entity_id: entityId, new_state: state || null });
}

export function syncItemSubs() {
  for (const id of todoStates.keys()) {
    if (itemSubs.has(id)) continue;
    const sub = ha.subscribe(
      { type: "todo/item/subscribe", entity_id: id },
      (ev) => {
        const raw = (ev && ev.items) || [];
        const before = rawItems.get(id) || null;
        rawItems.set(id, raw);
        const own = raw.some((i) => i && i.due);
        const st0 = rawStates.get(id);
        const f0 = Number(st0 && st0.attributes && st0.attributes.supported_features) || 0;
        if (!(f0 & F_DUE) && own !== infoDates.has(id)) {
          if (own) infoDates.add(id);
          else infoDates.delete(id);
          setTodoState(id, st0);
        }
        const st = todoStates.get(id);
        const up = st && st.state !== "unavailable" && st.state !== "unknown";
        if (up) readItems.add(id);
        messagesLeft.conferir(); // Antes de olhar os prazos e as repetições, o que o CronologIA mandou com este app fechado
        // The deadlines until now: the task just done loses its own here, and its fixed repetition counts from it
        const dueDates = (appDueIds.has(id) && store.dues[id]) || null;
        // the deadlines of the app whose task is done or deleted go, and the one of a task opened again (the Desfazer) comes
        // back (not when the list comes back empty: a glitch)
        const dues = up && appDueIds.has(id) && raw.length ? store.followDues(id, raw, before) : { sairam: 0, voltaram: 0 };
        if (dues.sairam) publishPresence();
        // The notes of the app whose task is gone (the done ones keep theirs); the empty list only drops what is of the ones the app deleted itself
        // (an empty list may be a glitch)
        if (up && (appDescIds.has(id) || appDueIds.has(id))) {
          const has = new Set(raw.map((i) => taskKey(i.summary)));
          if (raw.length) store.dropNotes(id, has);
          const leaves = keysLeave.get(id);
          if (leaves) {
            store.dropNotes(id, has, leaves);
            const here = new Set(raw.map((i) => i.uid));
            for (const [k, uids] of [...leaves]) {
              const gone = !has.has(k);
              if (gone && store.dueFor(id, k)) store.setDue(id, k, null);
              // another one with the same name stayed: what the app keeps is of that one now, also when the list comes empty by mistake
              if (gone || (uids.size && ![...uids].some((u) => here.has(u)))) leaves.delete(k);
            }
            if (!leaves.size) keysLeave.delete(id);
          }
        }
        const items = itemsWithDue(id, raw);
        const cameBackList = restore.arrived(id, before, raw);
        if (up && !emptyByMistake(raw, st)) ages.track(id, items, Date.now(), cameBackList);
        if (up) doneInAgenda(id, before, raw);
        if (up) historyLog.observar(id, items, { prazos: dueDateIn(id), regra: (i) => ruleOf(id, i), voltaram: cameBackList, sozinha: (i) => comesBackAlone(id, i) });
        snapshotAfter();
        recurring.process(id, items, dueDates);
        if (dues.voltaram) pushDues(id); // a screen may have had the list before the deadline came back
        if (up) clearDeleted(id);
        taskSensors.schedule();
      },
      (err) => {
        log.warn(`Não consegui acompanhar ${id}: ${err.message}`);
        itemSubs.delete(id);
      },
    );
    itemSubs.set(id, sub);
  }
  for (const [id, sub] of itemSubs) {
    if (!todoStates.has(id)) {
      sub.unsubscribe();
      itemSubs.delete(id);
      recurring.items.delete(id);
    }
  }
}

export async function loadStates() {
  const states = await ha.send({ type: "get_states" });
  const seen = new Set();
  for (const id of [...arrive.zonas.keys()]) if (!states.some((st) => st.entity_id === id)) where(id, null);
  for (const st of states) if (/^zone\./.test(st.entity_id || "")) where(st.entity_id, st); // antes das pessoas
  for (const st of states) {
    if (/^person\./.test(st.entity_id || "")) rememberPerson(st), where(st.entity_id, st);
    if (!isTodo(st.entity_id)) continue;
    seen.add(st.entity_id);
    if (rawStates.get(st.entity_id) !== st) setTodoState(st.entity_id, st);
  }
  for (const id of [...todoStates.keys()]) if (!seen.has(id)) setTodoState(id, null);
  await checkIds();
  syncItemSubs();
}

/**
 * The entity_id of a list may change in Home Assistant (Configurações › Entidades): the name, the color, whose it is, the points, the repetitions
 * and the rest go to the new one. Before, the list opened with nothing of it and its repetitions never came back.
 */
export function replaceIds(swap) {
  const ids = Object.keys(swap);
  if (!ids.length) return;
  const changed = store.renameLists(swap);
  stored.replaceIds(swap);
  ages.renameLists(swap);
  historyLog.renameLists(swap);
  if (suggestion.last && suggestion.last.picks.some((p) => swap[p.key.split("|")[0]])) {
    suggestion.last = { ...suggestion.last, picks: suggestion.last.picks.map((p) => ({ ...p, key: p.key.replace(/^[^|]+/, (id) => swap[id] || id) })) };
    saveSuggest();
  }
  registryState.cache = null;
  for (const id of ids) log.info(`A lista ${id} agora é ${swap[id]} no Home Assistant: o que o ResolvIA guarda dela foi junto`);
  if (!changed) return;
  recurring.emit("change");
  notifyData({ listas: true });
  publishPresence();
}
/** Which entity_id each list of Home Assistant has now, by its id in the registry: the ones that changed while the app was closed. */
export async function checkIds() {
  try {
    const regs = (await ha.send({ type: "config/entity_registry/get_entries", entity_ids: [...todoStates.keys()] }, 10000)) || {};
    const now = Object.fromEntries(Object.entries(regs).filter(([id, e]) => isTodo(id) && e && e.id).map(([id, e]) => [e.id, id]));
    replaceIds(Object.fromEntries(Object.entries(store.data.ids || {}).filter(([k, id]) => now[k] && now[k] !== id).map(([k, id]) => [id, now[k]])));
    store.setIds(now);
  } catch (err) {
    log.warn(`Registro das listas indisponível: ${err.message}`);
  }
}
export const idsState = { timer: null };

/** The repetitions of the tasks the CronologIA brought over: by the uid and, before the item has one, by the name. How many went. */
export function removeRepeats(d, names = []) {
  const uids = new Set((Array.isArray(d.uids) ? d.uids : []).map(String));
  let rules = 0;
  for (const r of Object.values(store.rules || {})) {
    if (r.entity_id !== d.entity_id) continue;
    if (!((r.uid && uids.has(r.uid)) || (!r.uid && names.includes(r.match || r.summary)))) continue;
    try {
      recurring.setRule({ entity_id: r.entity_id, uid: r.uid || undefined, summary: r.match || r.summary, days: 0 });
      rules++;
    } catch (err) {
      log.warn(`Não consegui tirar a repetição de "${r.summary}": ${err.message}`);
    }
  }
  return rules;
}

// The CronologIA brought these tasks over as routines (Trazer do ResolvIA) and deleted them from
// the list: forget their repetition (or a done one would be created again) and their points.
export function forgetTaken(d) {
  if (!isTodo(d.entity_id)) return;
  // Outra tarefa com o nome de uma delas na lista (as duas de antes, ou uma criada depois) fica com o que o app guarda do nome
  const uids = new Set((Array.isArray(d.uids) ? d.uids : []).map(String));
  const otherOnes = new Set((rawItems.get(d.entity_id) || []).filter((i) => uids.size && i.uid && !uids.has(i.uid)).map((i) => taskKey(i.summary)));
  const names = (Array.isArray(d.tarefas) ? d.tarefas : []).map((x) => String(x || "")).filter((x) => x && !otherOnes.has(taskKey(x)));
  const rules = removeRepeats(d, names);
  // what this app kept about them goes too: points, room, equipment, who does it and photos
  let n = 0;
  for (const name of names) n += forgetTask(d.entity_id, taskKey(name));
  if (n) notifyData({ apagadas: true });
  publishPresence();
  log.info(`Levadas para o ${d.origem || "CronologIA"}: ${names.length} tarefas de ${d.entity_id}${rules ? ` (${rules} repetições tiradas)` : ""}`);
}

export async function registry() {
  if (registryState.cache && Date.now() - registryState.cache.at < 15000) return registryState.cache;
  const entities = {};
  const devices = {};
  try {
    const [ents, devs] = await Promise.all([
      ha.send({ type: "config/entity_registry/list_for_display" }),
      ha.send({ type: "config/device_registry/list" }),
    ]);
    const need = new Set();
    for (const e of (ents && ents.entities) || []) {
      if (!isTodo(e.ei)) continue;
      entities[e.ei] = { entity_id: e.ei, device_id: e.di || null, name: e.en || null };
      if (e.di) need.add(e.di);
    }
    for (const d of devs || []) {
      if (need.has(d.id)) devices[d.id] = { id: d.id, name: d.name, name_by_user: d.name_by_user || null };
    }
  } catch (err) {
    log.warn(`Registro de entidades indisponível: ${err.message}`);
  }
  registryState.cache = { at: Date.now(), entities, devices };
  return registryState.cache;
}

/** repete: how often each task comes back ({list: {uid: days}}), so the CronologIA can put the daily ones first. */
export function repeatMap() {
  const out = {};
  if (!repeatOn()) return out; // paused: nothing repeats
  for (const r of Object.values(store.rules || {})) {
    // a fixed one goes with about how many days between two returns (toda segunda: 7; todo dia 5: 30)
    const n = interval(r);
    if (!r || !r.uid || !(n > 0) || !isTodo(r.entity_id)) continue;
    (out[r.entity_id] ||= {})[r.uid] = n;
  }
  return out;
}
/** volta: the day each done one comes back ({list: {uid: "AAAA-MM-DD"}}), where the CronologIA starts the routine that takes its place. */
export function returnMap() {
  const out = {};
  if (repeatOn()) for (const r of Object.values(store.rules || {})) if (r.uid && r.reopen_at) (out[r.entity_id] ||= {})[r.uid] = r.next_due || toIsoDay(r.reopen_at);
  return out;
}

// the devices of the lists (for their names and colors as in the app), read again every 5 minutes
export let registries = { at: 0, entities: [], devices: [] };
export async function lookOfLists() {
  if (Date.now() - registries.at > 5 * 60000) {
    try {
      const [ents, devs] = await Promise.all([ha.send({ type: "config/entity_registry/list_for_display" }), ha.send({ type: "config/device_registry/list" })]);
      registries = { at: Date.now(), entities: (ents && ents.entities) || [], devices: Array.isArray(devs) ? devs : [] };
    } catch {
      registries = { at: Date.now(), entities: [], devices: [] };
    }
  }
  return listLooks({ states: todoStates, entities: registries.entities, devices: registries.devices, prefs: store.prefs.lists || {} });
}
