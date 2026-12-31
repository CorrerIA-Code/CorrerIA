// Brings a backup back: the app data (list names, colors, repeating tasks) is replaced, and the pending items that are missing from the lists are
// added again, without duplicating what is already there. A backup taken on another Home Assistant finds its lists by name when the entity ids
// differ. The history of the charts comes back too (data/history.js), and an item that goes back to its list counts from the day it was first
// there, not as a new one.
import { FIELDS } from "../services/per-task.js";
import { emptyByMistake } from "../services/recurring.js";
import { LIST_IDS } from "./store.js";
import { fold } from "../shared/text.js";
import { taskKey } from "../helpers/task-key.js";

const RETURN_MS = 30 * 60000; // how long an item put back has to show up in its list
const F = { CREATE: 1, DUE_DATE: 16, DUE_DATETIME: 32, DESCRIPTION: 64 };
const has = (features, flag) => ((features || 0) & flag) === flag;
const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);
const pad = (n) => String(n).padStart(2, "0");

const NO_SIGNAL = ["unavailable", "unknown"];
const friendly = (st, id) => (st && st.attributes && st.attributes.friendly_name) || id;

/** Due fields for todo.add_item, as far as the list supports them. */
function dueFields(features, due) {
  if (typeof due !== "string" || !due) return {};
  if (/^\d{4}-\d{2}-\d{2}$/.test(due)) return has(features, F.DUE_DATE) ? { due_date: due } : {};
  const t = new Date(due);
  if (Number.isNaN(t.getTime())) return {};
  const day = `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`;
  if (has(features, F.DUE_DATETIME)) return { due_datetime: `${day} ${pad(t.getHours())}:${pad(t.getMinutes())}:00` };
  return has(features, F.DUE_DATE) ? { due_date: day } : {};
}

/** A deadline to compare: the day, or the moment when it has a time; "" without one. */
const dueDateOf = (due) => (typeof due !== "string" || !due ? "" : /^\d{4}-\d{2}-\d{2}$/.test(due) ? due : String(Date.parse(due)));

/**
 * The pending items of the file that are not here. Each item here answers for one of the file, so two tasks with the same name («Ligar para a mãe»
 * on the 2nd and on the 9th) are two: the same uid first (also the done ones), then the same name and deadline, then the same name (its deadline
 * changed since).
 */
export function isMissing(ofFile, fromHere) {
  const freeList = [...fromHere];
  const strip = (isEqual) => {
    const k = freeList.findIndex(isEqual);
    if (k >= 0) freeList.splice(k, 1);
    return k >= 0;
  };
  const items = ofFile.filter((i) => isObj(i) && typeof i.summary === "string" && i.summary.trim());
  return items
    .filter((i) => !(i.uid && strip((h) => h.uid === i.uid)))
    .filter((i) => i.status !== "completed")
    .filter((i) => !strip((h) => fold(h.summary) === fold(i.summary) && dueDateOf(h.due) === dueDateOf(i.due)))
    .filter((i) => !strip((h) => fold(h.summary) === fold(i.summary)));
}

export class Restore {
  constructor({ ha, store, recurring, states, log, historico: historyLog = null }) {
    this.historico = historyLog;
    this.voltam = []; // the items on their way back: {id, key, desde (ms, 0 when the copy doesn't say), at}
    this.ha = ha;
    this.store = store;
    this.recurring = recurring;
    this.states = states;
    this.log = log;
  }

  /** The items of a list, the last known when it is out; null: it does not answer, and nobody knows what it has. */
  async itemsOf(id) {
    const st = this.states.get(id);
    const live = this.recurring.items.get(id);
    if (live && live.length) return live;
    if (!st || NO_SIGNAL.includes(st.state)) return null;
    if (live && !emptyByMistake(live, st)) return live;
    try {
      const r = await this.ha.send({ type: "todo/item/list", entity_id: id });
      const items = (r && r.items) || [];
      return emptyByMistake(items, st) ? null : items;
    } catch {
      return null;
    }
  }

  /** An item that goes to a list now and is not a new one of the house. desde (ms): since when it is there. The function returned: it did not go. */
  expect(id, summary, since = 0) {
    const back = { id, key: taskKey(summary), desde: since, at: Date.now() };
    this.voltam.push(back);
    return () => void (this.voltam = this.voltam.filter((v) => v !== back));
  }

  /** Which of the items that have just come to a list (not in antes, its items until now) are the ones put back: Map uid → desde. */
  arrived(id, before, current, now = Date.now()) {
    const out = new Map();
    this.voltam = this.voltam.filter((v) => now - v.at < RETURN_MS);
    if (!this.voltam.length) return out;
    const had = new Set((before || []).map((i) => i.uid));
    for (const i of current) {
      if (!i.uid || had.has(i.uid)) continue;
      const k = this.voltam.findIndex((v) => v.id === id && v.key === taskKey(i.summary));
      if (k >= 0) out.set(i.uid, this.voltam.splice(k, 1)[0].desde);
    }
    return out;
  }

  /** Every list here with its items (for the exports). fora: a list shown that did not answer, and goes without its items. */
  async lists() {
    const out = [];
    for (const [id, st] of this.states) {
      const { name: custom, hidden } = this.store.prefs.lists[id] || {};
      const items = await this.itemsOf(id);
      if (!items) this.log.warn(`Backup: ${id} ficou de fora (não respondeu)`);
      out.push({ entity_id: id, name: custom || friendly(st, id), ha_name: friendly(st, id), items: items || [], ...(items || hidden ? {} : { fora: true }) });
    }
    return out.sort((a, b) => a.name.localeCompare(b.name, "pt-BR", { numeric: true }));
  }

  /** Which list here receives each list of the file: same entity id, else same name. */
  mapLists(fileLists, filePrefs) {
    const map = new Map();
    const missing = [];
    const used = new Set();
    const names = new Map(); // folded name -> [entity ids]
    const addName = (name, id) => {
      const k = fold(name);
      if (!k) return;
      if (!names.has(k)) names.set(k, []);
      if (!names.get(k).includes(id)) names.get(k).push(id);
    };
    for (const [id, st] of this.states) {
      addName(friendly(st, id), id);
      const custom = this.store.prefs.lists[id] && this.store.prefs.lists[id].name;
      if (custom) addName(custom, id);
    }
    for (const l of fileLists) {
      if (this.states.has(l.entity_id)) {
        map.set(l.entity_id, l.entity_id);
        used.add(l.entity_id);
      }
    }
    for (const l of fileLists) {
      if (map.has(l.entity_id)) continue;
      const custom = filePrefs.lists && filePrefs.lists[l.entity_id] && filePrefs.lists[l.entity_id].name;
      const candidates = [l.name, l.ha_name, custom].flatMap((n) => names.get(fold(n)) || []);
      const target = candidates.find((id) => !used.has(id)) || candidates[0];
      if (target) {
        map.set(l.entity_id, target);
        used.add(target);
      } else missing.push(l.name || l.ha_name || l.entity_id);
    }
    return { map, missing };
  }

  /**
   * raw: the parsed file. items=false for the automatic versions, which only
   * hold the app data. Returns what changed, for the message on screen.
   */
  async run(raw, reason, { items = true } = {}) {
    const fileLists = Array.isArray(raw.lists) ? raw.lists.filter((l) => isObj(l) && typeof l.entity_id === "string") : [];
    const prefs = isObj(raw.prefs) ? raw.prefs : {};
    const { map, missing } = this.mapLists(fileLists, prefs);
    // A previous version of this house, from before a list changed its entity_id: the registry says which one it is now
    const log = this.store.data.ids || {};
    for (const [k, id] of Object.entries(isObj(raw.ids) ? raw.ids : {})) if (log[k] && log[k] !== id && !map.has(id)) map.set(id, log[k]);
    const to = (id) => map.get(id) || id;

    // The app data, moved to the lists found here.
    const lists = {};
    for (const [id, p] of Object.entries(isObj(prefs.lists) ? prefs.lists : {})) {
      const t = to(id);
      if (!lists[t] || id === t) lists[t] = p;
    }
    const app = isObj(prefs.app) ? { ...prefs.app } : {};
    for (const k of LIST_IDS) if (Array.isArray(app[k])) app[k] = [...new Set(app[k].map((id) => (typeof id === "string" ? to(id) : id)))];
    const rulesIn = Array.isArray(raw.rules) ? raw.rules : isObj(raw.rules) ? Object.values(raw.rules) : [];
    const rules = rulesIn.filter(isObj).map((r) => ({ ...r, entity_id: to(r.entity_id) }));
    const points = {};
    for (const [id, map] of Object.entries(isObj(raw.points) ? raw.points : {})) {
      const t = to(id);
      if (!points[t] || id === t) points[t] = map;
    }
    const rooms = {};
    for (const [id, m] of Object.entries(isObj(raw.rooms) ? raw.rooms : {})) {
      const t = to(id);
      if (!rooms[t] || id === t) rooms[t] = m;
    }
    const equips = {};
    for (const [id, m] of Object.entries(isObj(raw.equips) ? raw.equips : {})) {
      const t = to(id);
      if (!equips[t] || id === t) equips[t] = m;
    }
    const ext = {};
    for (const [id, m] of Object.entries(isObj(raw.ext) ? raw.ext : {})) {
      const t = to(id);
      if (!ext[t] || id === t) ext[t] = m;
    }
    const dues = {};
    for (const [id, m] of Object.entries(isObj(raw.dues) ? raw.dues : {})) {
      const t = to(id);
      if (!dues[t] || id === t) dues[t] = m;
    }
    const notesList = {}; // The notes the app keeps for the lists without notes
    for (const [id, m] of Object.entries(isObj(raw.notas) ? raw.notas : {})) {
      const t = to(id);
      if (!notesList[t] || id === t) notesList[t] = m;
    }
    const steps = {};
    for (const [id, m] of Object.entries(isObj(raw.passos) ? raw.passos : {})) {
      const t = to(id);
      if (!steps[t] || id === t) steps[t] = m;
    }
    const arrive = {};
    for (const [id, m] of Object.entries(isObj(raw.chegar) ? raw.chegar : {})) {
      const t = to(id);
      if (!arrive[t] || id === t) arrive[t] = m;
    }
    const byTask = {}; // Quanto tempo leva e o que ficou para depois (per-task.js)
    for (const field of Object.keys(FIELDS)) {
      byTask[field] = {};
      for (const [id, m] of Object.entries(isObj(raw[field]) ? raw[field] : {})) {
        const t = to(id);
        if (!byTask[field][t] || id === t) byTask[field][t] = m;
      }
    }
    const photos = {}; // Which photos are of which task (the files are not in the backup: they stay in /data/fotos)
    for (const [id, m] of Object.entries(isObj(raw.photos) ? raw.photos : {})) {
      const t = to(id);
      if (!photos[t] || id === t) photos[t] = m;
    }
    // The name of each attachment (by file, the same in any house) 2.176.0: a file with the history of the charts changes the one here, so the copy
    // of before has it too
    const withHistory = !!this.historico && isObj(raw.historico);
    this.store.replaceAll({ prefs: { lists, app }, rules, points, rooms, equips, ext, dues, notas: notesList, passos: steps, chegar: arrive, ...byTask, consertos: raw.consertos, photos, anexos: isObj(raw.anexos) ? raw.anexos : {} }, reason, withHistory ? { historico: this.historico.copia() } : null);
    if (withHistory) this.historico.restaurar(raw.historico, to);

    // Repeating tasks whose item isn't here (yet) bind again by name.
    for (const r of Object.values(this.store.rules)) {
      if (r.completed_at || !r.uid) continue;
      const here = await this.itemsOf(r.entity_id);
      if (!(here || []).some((i) => i.uid === r.uid)) {
        r.uid = null;
        r.match = r.summary;
      }
    }

    // Pending items that are missing.
    let added = 0;
    let unsupported = 0;
    const failed = [];
    const noAnswer = []; // the lists that do not answer now: adding everything would double what they have
    if (items) {
      for (const l of fileLists) {
        const id = map.get(l.entity_id);
        if (!id) continue;
        const st = this.states.get(id);
        const features = Number((st && st.attributes && st.attributes.supported_features) || 0);
        const here = await this.itemsOf(id);
        const wanted = isMissing(Array.isArray(l.items) ? l.items : [], here || []);
        if (wanted.length && (!here || NO_SIGNAL.includes(st.state))) {
          noAnswer.push({ nome: (this.store.prefs.lists[id] || {}).name || friendly(st, id), tarefas: wanted.length, motivo: "sem_resposta" });
          this.log.warn(`Restaurar: ${id} ficou de fora (não respondeu)`);
          continue;
        }
        for (const i of wanted) {
          if (!has(features, F.CREATE)) {
            unsupported++;
            continue;
          }
          const data = { item: i.summary.trim().slice(0, 255), ...dueFields(features, i.due) };
          if (typeof i.description === "string" && i.description.trim() && has(features, F.DESCRIPTION)) data.description = i.description.slice(0, 4000);
          const didNotGo = this.expect(id, data.item, Math.min(Date.parse(i.desde) || 0, Date.now())); // before asking: Home Assistant sends the list before it answers
          try {
            await this.ha.send({ type: "call_service", domain: "todo", service: "add_item", service_data: data, target: { entity_id: id } });
            added++;
          } catch (err) {
            didNotGo();
            failed.push(i.summary);
            this.log.warn(`Não consegui repor "${i.summary}" em ${id}: ${err.message}`);
          }
        }
      }
    }

    this.store.save();
    this.recurring.emit("change");
    for (const [id, list] of this.recurring.items) this.recurring.process(id, list);
    const out = {
      lists: Object.keys(this.store.prefs.lists).length,
      rules: Object.keys(this.store.rules).length,
      added,
      unsupported,
      failed: failed.length,
      missing,
      faltou: noAnswer,
      fora: Array.isArray(raw.listas_fora) ? raw.listas_fora.filter((n) => typeof n === "string").map((n) => n.slice(0, 100)) : [],
      moved: [...map].filter(([a, b]) => a !== b).length,
    };
    this.log.info(`Dados restaurados (${reason}): ${out.rules} repetições, ${added} de volta às listas${missing.length ? `, listas não encontradas: ${missing.join(", ")}` : ""}`);
    return out;
  }
}
