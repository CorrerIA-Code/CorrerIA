// O que o app sabe da casa além das listas: os cômodos e os equipamentos do InventarIA, os consertos do GerencIA, quem faz e quem
// divide, e o que muda quando uma opção muda.
import { cleanItemTimes } from "./per-task.js";
import { appTitle } from "../shared/phones.js";
import { snapshot } from "../data/data.js";
import { ingressUrl } from "./due-alert.js";
import { VERSION } from "../helpers/version.js";
import { log } from "../shared/http.js";
import {
  store, ha, todoStates, appDueIds, rawItems, notifyData, fetchHolidays, historyLog, scoreboard, roomsOn, equipsOn, assetsOn, itemsOn, gerencia,
  repairsScreen, usage, ai, correria, ages,
} from "./context.js";
import { restore, inventaria, taskSensors } from "./wiring.js";
import { putPhotos, autoBackup } from "./copies.js";
import { pushDues, holdPhoto, recurring, dueAlert, isTodo } from "./lists.js";
import { remember } from "./alerts.js";
import { publishPresence } from "../integrations/presence.js";
import { foldTrim } from "../shared/text.js";
import { taskKey } from "../helpers/task-key.js";

/** O palpite da IA, uma vez por tarefa: o que a pessoa escreveu enquanto ela pensava fica. */
export async function guessTimes(raw) {
  const items = cleanItemTimes(raw).filter((i) => {
    const at = i.key.indexOf("|");
    return at > 0 && !store.ofTask("tempos", i.key.slice(0, at), i.key.slice(at + 1));
  });
  if (!items.length) return 0;
  const didFind = await ai.tempos(items);
  const newOnes = didFind
    .map(({ key, m }) => ({ entity_id: key.slice(0, key.indexOf("|")), summary: key.slice(key.indexOf("|") + 1), valor: { m, ia: true } }))
    .filter((x) => !store.ofTask("tempos", x.entity_id, x.summary));
  if (newOnes.length) {
    store.putInTasks("tempos", newOnes);
    notifyData({ tarefa: true });
  }
  return newOnes.length;
}
let turn = Promise.resolve();

/** Um conserto de cada vez: o Salvar de novo, já com outra coisa escrita, espera o primeiro dizer se lançou o gasto. */
export function storeRepair(...one) {
  const mine = turn.then(() => storesRepair(...one));
  turn = mine.catch(() => {});
  return mine;
}

/**
 * Guarda um conserto; gasto: lança também no GerencIA, uma vez. O que não deu certo lá volta em `falhou`, com o conserto guardado; valor_mudou: o
 * gasto já tinha ido, com outro valor.
 */
async function storesRepair(raw, expense, back = false) {
  const was = store.consertos.find((c) => c.id === (raw || {}).id);
  let c = store.setRepair({ ...raw, gasto: was ? was.gasto : back ? raw.gasto : "", em: was ? was.em : Date.now() });
  let failed = "";
  if (expense && c.valor && !c.gasto) {
    try {
      const items = c.itens.map((id) => (inventaria.state.itens.find((i) => i.id === id) || {}).nome).filter(Boolean);
      c = store.setRepair({ ...c, gasto: await gerencia.postEntry(c, items.join(", ")) });
    } catch (err) {
      failed = err.message;
    }
  }
  notifyData({ consertos: true });
  publishPresence();
  return { ...repairsScreen(), id: c.id, ...(failed ? { falhou: failed } : {}), ...(expense && was && was.gasto && was.valor !== c.valor ? { valor_mudou: true } : {}) };
}

/** What the screens need: what is on, the rooms and items of the InventarIA, and the room and item of each task. */
export function roomsState() {
  return { on: roomsOn(), equips_on: equipsOn(), bens_on: assetsOn(), ...inventaria.state, map: roomsOn() ? store.rooms : {}, emap: itemsOn() ? store.equips : {} };
}

/**
 * With equipment, the room of a task is the room of its items (one or several; the screens lock it);
 * without equipment, it stays as chosen.
 */
export function roomsFromEquips(entityId, summary) {
  if (!roomsOn() || !itemsOn()) return;
  const ids = store.equipsFor(entityId, summary);
  if (!ids.length) return;
  const rooms = [...new Set(ids.map((id) => (inventaria.state.itens.find((i) => i.id === id) || {}).comodo).filter((c) => inventaria.nameOf(c)))]; // só um cômodo de lá: outro não se grava
  if (rooms.length && String(rooms) !== String(store.roomsFor(entityId, summary))) store.setRoom(entityId, summary, rooms);
}
/** Import or restore, then tell the other apps about the lists again. */
export async function restoreAll(raw, reason, opts) {
  for (const f of store.photosInUse()) holdPhoto(f); // The copy of before (Versões anteriores) still has them
  await putPhotos(raw); // The photos of the .zip, before the tasks that have them
  const out = await restore.run(raw, reason, opts);
  // the switches that came with the backup: the CorrerIA, the sensors, the rooms and the items, the repetition (it tells the other apps too)
  followApp({ correria_on: true, sensors_on: true, rooms_on: true, repeat_on: true });
  return out;
}
/** Mais › Configurações (and the tools of the CorrerIA, 2.101.0): the settings saved, with what each one sets going. */
export function applyApp(raw) {
  const prefs = store.setAppPrefs(raw);
  followApp(raw || {});
  return prefs;
}
/** What the settings of p (by their names) set going, as they are saved now. */
function followApp(p) {
  if ("points_on" in p || "due_off" in p) publishPresence();
  if ("rooms_on" in p || "equips_on" in p || "bens_on" in p) inventaria.refresh().then(() => publishPresence()).catch(() => {});
  if ("owners_on" in p || "consertos_on" in p || "ext_off" in p) publishPresence();
  if ("backup_auto" in p && p.backup_auto !== false) autoBackup(); // ligou: já olha se falta um
  // Sensores no Home Assistant: on creates the sensor now, off removes it: o sensor de IA só com o Usar IA ligado
  if ("sensors_on" in p || "ai_off" in p) (usage.enabled() ? usage.publish() : usage.remove()).catch(() => {});
  if ("sensors_on" in p) {
    (store.prefs.app.sensors_on === true ? taskSensors.publish() : taskSensors.remove()).catch(() => {});
  }
  // Controlar prazos or a list hidden/shown: the sensors follow
  if ("due_off" in p || "owners_on" in p) taskSensors.schedule();
  if ("repeat_on" in p) {
    // back on: completed items with a rule start counting now; off: nothing comes back
    for (const [eid, items] of recurring.items) recurring.process(eid, items);
    publishPresence();
  }
  // CorrerIA: on writes share/resolvia/correria.json, off removes it (and the key stops working)
  if (["correria_on", "due_off", "points_on", "owners_on", "ext_off", "ai_off"].some((k) => k in p)) correria.publish();
  // os feriados: ligou o Controlar prazos ou a repetição (com alguma em dia útil), eles vêm
  if ("due_off" in p || "repeat_on" in p) fetchHolidays();
}

/**
 * Começar do zero: the lists that are on here (not left out, not unavailable), with their items. Only the ones that take new items too: restoring
 * the copy could not put the others back (the screen says which ones stay).
 */
export async function eraseLists() {
  return (await restore.lists()).filter((l) => {
    const st = todoStates.get(l.entity_id);
    const f = Number((st && st.attributes && st.attributes.supported_features) || 0);
    const deleteAndReturn = !!(f & 1) && !!(f & 2); // CREATE_TODO_ITEM, DELETE_TODO_ITEM
    return !(store.prefs.lists[l.entity_id] || {}).hidden && st && st.state !== "unavailable" && st.state !== "unknown" && deleteAndReturn;
  });
}

/** Everything in the house, for Exportar, the backups and the copy of before Começar do zero (data/data.js). */
export const homeSnapshot = (lists) => snapshot(store, lists, VERSION, { idades: ages.all(), historico: historyLog.copia() });

/** Takes the items out of those lists (the ones the CronologIA put there stay: they are its routines). Returns how many. */
export async function eraseItems(lists) {
  let n = 0;
  for (const l of lists) {
    const uids = l.items.filter((i) => i.uid && !scoreboard.mirrored(l.entity_id, i.uid)).map((i) => i.uid);
    if (!uids.length) continue;
    try {
      await ha.send({ type: "call_service", domain: "todo", service: "remove_item", service_data: { item: uids }, target: { entity_id: l.entity_id } });
      n += uids.length;
    } catch (err) {
      log.warn(`Começar do zero: não consegui apagar o que está em ${l.entity_id}: ${err.message}`);
    }
  }
  return n;
}

/** The people who can own a list: the persons of Home Assistant and the participants of the scoreboard. */
export async function peopleNames() {
  const states = await ha.send({ type: "get_states" });
  const names = (states || []).filter((st) => /^person\.[a-z0-9_]+$/.test(st.entity_id || "")).map((st) => (st.attributes && st.attributes.friendly_name) || st.entity_id.slice(7));
  const p = scoreboard.read();
  const out = [];
  for (const n of [...names, ...((p && p.participantes) || [])]) if (n && !out.some((x) => foldTrim(x) === foldTrim(n))) out.push(n);
  return out.sort((a, b) => a.localeCompare(b, "pt-BR"));
}

// ---- Dividir as tarefas
/** Quem pode entrar na divisão: [{name, phone, home}]; home: true, false ou null (o Home Assistant não sabe). */
export async function splitPeople() {
  const [names, rec, states] = await Promise.all([peopleNames(), dueAlert.recipients(), ha.send({ type: "get_states" })]);
  return names.map((name) => {
    const r = rec.find((x) => foldTrim(x.name) === foldTrim(name));
    const s = r && (states || []).find((x) => x.entity_id === r.id);
    return { name, phone: !!(r && r.phones.length), home: s && !["unknown", "unavailable"].includes(s.state) ? s.state === "home" : null };
  });
}

/** Grava a divisão ([{entity_id, summary, quem}]) e manda a parte de cada um; devolve a quem o aviso não chegou. */
export async function writeSplit(items, notify) {
  const correct = (Array.isArray(items) ? items : []).map((i) => ({ entity_id: String(i.entity_id || ""), summary: String(i.summary || ""), valor: i.quem }));
  if (!correct.length) throw new Error("Nenhuma tarefa para dividir.");
  store.putInTasks("quem", correct);
  notifyData({ tarefa: true });
  if (!notify) return [];
  const parts = new Map();
  for (const i of correct) {
    const name = store.ofTask("quem", i.entity_id, i.summary);
    if (name) parts.set(name, [...(parts.get(name) || []), i.summary]);
  }
  const rec = await dueAlert.recipients().catch(() => []);
  const base = ingressUrl();
  const failed = [];
  for (const [name, tasks] of parts) {
    const r = rec.find((x) => foldTrim(x.name) === foldTrim(name));
    if (!r || !r.phones.length) continue; // a tela já disse quem não tem celular
    const url = base ? `${base}?aba=buscar` : null;
    const wasDone = await remember.envia(r.phones, {
      title: appTitle("ResolvIA", `🧹 A sua parte: ${tasks.length} ${tasks.length === 1 ? "tarefa" : "tarefas"}`),
      message: [...tasks.slice(0, 10).map((t) => `• ${t}`), ...(tasks.length > 10 ? [`e mais ${tasks.length - 10}`] : [])].join("\n"),
      data: { tag: "resolvia-divisao", group: "resolvia-divisao", channel: "Tarefas divididas", ...(url ? { url, clickAction: url } : {}) },
    });
    if (!wasDone) failed.push(name);
  }
  return failed;
}

/** The owners the CronologIA had before 1.53.0 (its De quem é), taken once. */
export function adoptOwners() {
  if (store.data.owners_adopted) return;
  const p = scoreboard.read();
  if (!p || !p.donos) return;
  const n = store.adoptOwners(p.donos);
  if (n) {
    if (store.prefs.app.owners_on === undefined) store.setAppPrefs({ owners_on: true });
    log.info(`De quem é: ${n} lista(s) com dono vieram da CronologIA`);
    publishPresence();
  }
}

// The CronologIA created a task with a room and/or an equipment (Novo › Tarefa): {entity_id, tarefa, comodo?, equipamento?}
// em: when it was sent
export function externalRoom(d, at) {
  if (!isTodo(d.entity_id) || !d.tarefa) return;
  // O que esperou vale para a tarefa que está na lista (a que saiu deixaria o cômodo para outra com o nome dela), e o prazo, para a pendente
  const tasks = Date.now() - at < 60000 ? null : (rawItems.get(d.entity_id) || []).filter((i) => taskKey(i.summary) === taskKey(String(d.tarefa)));
  if (tasks && !tasks.length) return;
  try {
    // comodo: an id or, with several rooms, a list (CronologIA 1.49)
    if (roomsOn() && "comodo" in d) store.setRoom(d.entity_id, String(d.tarefa), Array.isArray(d.comodo) ? d.comodo.map(String) : d.comodo ? String(d.comodo) : null);
    // one item ("pia_1") or several (["pia_1", "fogao_1"]); "" or [] removes
    if (itemsOn() && "equipamento" in d) {
      store.setEquip(d.entity_id, String(d.tarefa), Array.isArray(d.equipamento) ? d.equipamento.map(String) : d.equipamento ? String(d.equipamento) : null);
      roomsFromEquips(d.entity_id, String(d.tarefa));
    }
    // prazo: the deadline of a new task in a list without dates (the CronologIA, the InventarIA), kept here
    if ("prazo" in d && appDueIds.has(d.entity_id) && store.prefs.app.due_off !== true && (!tasks || tasks.some((i) => i.status === "needs_action"))) {
      store.setDue(d.entity_id, String(d.tarefa), d.prazo || null);
      pushDues(d.entity_id);
    }
    publishPresence();
  } catch (err) {
    log.warn(`Cômodo vindo do ${d.origem || "CronologIA"}: ${err.message}`);
  }
}
