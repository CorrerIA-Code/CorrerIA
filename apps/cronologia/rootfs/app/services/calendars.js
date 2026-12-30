// Os calendários do Home Assistant: os que há, os eventos de cada um, criar e mudar um evento, e o que muda de nome.
import { HA_DOWN, SCREEN_WAIT } from "../shared/ha.js";
import { normalizeApiEvent, cleanEvent } from "../helpers/events.js";
import { seriesOf, doApp } from "../data/series.js";
import { parseKind, isPossible } from "./kinds.js";
import { sumDays } from "../data/history.js";
import { log } from "../shared/http.js";
import { HA_REST, TOKEN, store, ha, NO_CONNECTION, calStates, calWatchers, coded } from "./context.js";
import { nights, allItems, home } from "./wiring.js";
import { bringOldAnswers } from "../data/calendar-prefs.js";
import { pushPrefs } from "./options.js";
import { toIsoDay } from "../shared/dates.js";

// The search of the Calendário (a year back and one ahead) with the 62 days each window holds before it (BACK_DAYS in events.js) and the week after:
// 801 days, and the 800 of before left it empty
const MAX_RANGE_DAYS = 900;
export const registryState = { cache: null };
// The last registry read (id -> {platform}), kept: the order of the calendars gives the color of a person
export let regKnown = {};

export const isCal = (id) => typeof id === "string" && /^calendar\.[a-z0-9_]+$/.test(id);
export const isTodo = (id) => typeof id === "string" && /^todo\.[a-z0-9_]+$/.test(id);

// ------------------------------------------------------------------ Home Assistant side

export function setCalState(entityId, state) {
  if (state) calStates.set(entityId, state);
  else calStates.delete(entityId);
  for (const w of calWatchers) w.session.event(w.id, { entity_id: entityId, new_state: state || null });
}

export async function loadStates() {
  const states = await ha.send({ type: "get_states" });
  const seen = new Set();
  const seenTodo = new Set();
  for (const st of states) {
    if (isTodo(st.entity_id)) {
      seenTodo.add(st.entity_id);
      allItems.setState(st.entity_id, st);
    }
    if (!isCal(st.entity_id)) continue;
    seen.add(st.entity_id);
    setCalState(st.entity_id, st);
  }
  for (const id of [...calStates.keys()]) if (!seen.has(id)) setCalState(id, null);
  for (const id of [...allItems.states.keys()]) if (!seenTodo.has(id)) allItems.setState(id, null);
}

/**
 * A lista de tarefas pode mudar de id no Home Assistant (Configurações › Entidades). O que o app guarda dela vai para o novo, como no ResolvIA:
 * antes, o Levar dizia que a lista não existia mais, e o que era concluído lá não contava.
 */
export function replaceLists(swap) {
  if (!Object.keys(swap).length || !store.renameLists(swap)) return;
  for (const [src, to] of Object.entries(swap)) log.info(`A lista ${src} agora é ${to} no Home Assistant: o que o CronologIA guarda dela foi junto`);
  home.changed();
  pushPrefs();
}
/** Qual id cada lista tem agora, pelo registro do Home Assistant: as que mudaram com o app fechado. */
export async function checkLists() {
  if (!allItems.states.size) return;
  try {
    const regs = (await ha.send({ type: "config/entity_registry/get_entries", entity_ids: [...allItems.states.keys()] })) || {};
    const now = Object.fromEntries(Object.entries(regs).filter(([, e]) => e && e.id).map(([id, e]) => [e.id, id]));
    replaceLists(Object.fromEntries(Object.entries(store.data.ids).filter(([k, id]) => now[k] && now[k] !== id).map(([k, id]) => [id, now[k]])));
    store.setIds(now);
  } catch (err) {
    log.warn(`Registro das listas indisponível: ${err.message}`);
  }
}
export const listsState = { search: undefined, look: undefined };

/** Names, integration and device of each calendar, for grouping. */
export async function registry() {
  if (registryState.cache && Date.now() - registryState.cache.at < 15000) return registryState.cache;
  const entities = {};
  const devices = {};
  try {
    const [ents, devs] = await Promise.all([ha.send({ type: "config/entity_registry/list_for_display" }), ha.send({ type: "config/device_registry/list" })]);
    const need = new Set();
    for (const e of (ents && ents.entities) || []) {
      if (!isCal(e.ei)) continue;
      entities[e.ei] = { entity_id: e.ei, platform: e.pl || null, device_id: e.di || null, name: e.en || null };
      if (e.di) need.add(e.di);
    }
    for (const d of devs || []) if (need.has(d.id)) devices[d.id] = { id: d.id, name: d.name, name_by_user: d.name_by_user || null };
    // A new group of a calendar may change the color of a person (the one of their calendar)
    const before = JSON.stringify(regKnown);
    regKnown = entities;
    nights.registro(ents, devs);
    if (bringOldAnswers(store, entities) && home.onPrefs) home.onPrefs();
    if (JSON.stringify(entities) !== before) home.changed();
  } catch (err) {
    log.warn(`Registro de entidades indisponível: ${err.message}`);
  }
  registryState.cache = { at: Date.now(), entities, devices };
  return registryState.cache;
}

/** Events through the REST API (older Home Assistant, and the .ics export). */
export async function fetchEvents(entityId, start, end) {
  const url = `${HA_REST}/calendars/${entityId}?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`;
  // away (it restarts, no answer in 30 s): the person reads it in plain words, and what happened goes to the log
  const outside = (reason) => {
    log.warn(`Home Assistant: os compromissos de ${entityId} não vieram (${reason})`);
    return coded("ha_error", HA_DOWN);
  };
  let res;
  let list;
  try {
    res = await fetch(url, { headers: { authorization: `Bearer ${TOKEN}` }, signal: AbortSignal.timeout(30000) });
    if (res.ok) list = await res.json();
  } catch (err) {
    throw outside(err.message);
  }
  if (res.status >= 500) throw outside(`respondeu ${res.status}`);
  if (!res.ok) throw coded("ha_error", `O Home Assistant respondeu ${res.status} para ${entityId}`);
  return (Array.isArray(list) ? list : []).map(normalizeApiEvent);
}

export function checkRange(start, end) {
  const a = Date.parse(start);
  const b = Date.parse(end);
  if (!Number.isFinite(a) || !Number.isFinite(b) || b <= a) throw coded("invalid_format", "Período inválido");
  if (b - a > MAX_RANGE_DAYS * 86400000) throw coded("invalid_format", "Período grande demais");
}

/** Novo › Evento (and the tools of the CorrerIA): a new event; a model one makes the app follow that calendar. */
/**
 * avisar: com quantos minutos o celular avisa antes do compromisso (services/calendar-notices.js); sair: quanto antes a pessoa quer chegar, para o aviso
 * da hora de sair (services/leave-notice.js).
 */
export async function createEvent(entityId, ev, { pedido: request, de_novo: onceMore, avisar: notify, sair: leave, etiqueta: tag, aparelho: device, folha: sheet } = {}) {
  if (!isCal(entityId)) throw coded("invalid_format", "Não é um calendário");
  const event = cleanEvent(ev);
  if (parseKind(event.description)) home.startedHere();
  const out = await home.trocas.criar(entityId, ev, typeof request === "string" ? request.slice(0, 80) : "", onceMore === true);
  if (parseKind(event.description)) home.noteCalendar(entityId);
  home.refreshCalendar(entityId);
  home.agenda.storeNew(entityId, event, notify); // sem esperar: o evento leva um instante para aparecer no calendário
  home.sair.storeNew(entityId, event, leave);
  if (typeof tag === "string" && tag) home.etiquetas.guarda(event, tag);
  if (device) home.aparelhos.guarda(event, device);
  if (sheet) home.como.storeNew(entityId, event, sheet); // A folha do Como se faz
  home.agenda.mudou({ cal: entityId, depois: event });
  return out;
}

/**
 * Editar and Apagar (one day, this and the next ones, or the whole series of a repeating event). Also para, another calendar, and outro, a series
 * that turns into another event («depois de feita»); antes: the event as the screen knows it (data/swap-event.js, mudar). The uid may be the one of
 * before. avisar: the minutes of the Avisar antes; null: none; not sent: as it was. sair: the same, for the Hora de sair. folha: the one of the Como
 * se faz, of the whole routine.
 */
export async function changeEvent(type, entityId, uid, ev, { recurrence_id: recurrenceId, recurrence_range: recurrenceRange, para: to, outro: other, antes: before, avisar: notify, sair: leave, folha: sheet } = {}) {
  if (!isCal(entityId) || (to && !isCal(to))) throw coded("invalid_format", "Não é um calendário");
  if (typeof uid !== "string" || !uid) throw coded("invalid_format", "Compromisso sem identificador");
  const event = type === "calendar/event/update" ? cleanEvent(ev) : null;
  const raw = before && !Number.isNaN(Date.parse(before.start)) ? before : null;
  if (event && parseKind(event.description)) home.startedHere();
  const so = !!recurrenceId && recurrenceRange !== "THISANDFUTURE";
  const was = event && !so ? raw || home.findRaw(entityId, uid) : null;
  const fromEarlier = raw || home.insteadOf(entityId, uid, recurrenceId); // para o aviso de quem é dono
  const now = home.trocas.atual(entityId, uid, typeof recurrenceId === "string" ? recurrenceId : "");
  const wasNotifying = [home.agenda, home.sair].map((o) => o.ofEvent(entityId, { uid, recurrence_id: recurrenceId }));
  const res = await home.trocas.mudar({ cal: entityId, uid, rid: typeof recurrenceId === "string" ? recurrenceId : "", proximos: recurrenceRange === "THISANDFUTURE", para: to, outro: other === true, event, raw });
  if (event && parseKind(event.description)) home.noteCalendar(res.entity_id);
  if (!event) home.preparos.apagou(now.cal, now.uid, { recurrence_id: now.rid, recurrence_range: recurrenceRange }); // A tela pergunta das tarefas
  if (!event) home.contagem.apagou(now.cal, now.uid, { recurrence_id: now.rid, recurrence_range: recurrenceRange });
  if (was) home.medicineChanged(was, event, uid); // O que há em casa vai com o nome novo
  if (was) home.etiquetas.mudou(was, event, uid); // E a etiqueta também
  if (was) home.aparelhos.mudou(was, event, uid);
  if (event) {
    for (const [i, [where, asked]] of [[home.agenda, notify], [home.sair, leave]].entries()) {
      const min = asked === undefined && recurrenceRange === "THISANDFUTURE" ? (wasNotifying[i] ? wasNotifying[i].min : undefined) : asked;
      // este e os próximos: a parte nova da série pode ser outro evento
      if (recurrenceRange === "THISANDFUTURE" && min != null) where.storeNew(res.entity_id, event, min);
      else if (min !== undefined && !parseKind(event.description)) where.guarda(res.entity_id, res.uid, min, so ? recurrenceId : "");
    }
    if (sheet !== undefined && isPossible((parseKind(event.description) || {}).kind)) {
      if (recurrenceRange === "THISANDFUTURE" || !res.uid) home.como.storeNew(res.entity_id, event, sheet);
      else home.como.guarda(res.entity_id, res.uid, sheet);
    }
  }
  if (fromEarlier) home.agenda.mudou({ cal: entityId, para: res.entity_id, antes: fromEarlier, depois: event });
  return res;
}

// ------------------------------------------------------------------ os eventos do app nos dados

/** Com o Home Assistant fora, nada é trocado nem apagado pela metade: a pessoa lê o porquê e tenta de novo. */
export const isConnected = () => ha.whenReady(SCREEN_WAIT).catch(() => Promise.reject(coded("ha_fora", NO_CONNECTION)));

export const inTime = (days, years = 0) => {
  const t = new Date();
  return new Date(t.getFullYear() + years, t.getMonth(), t.getDate() + days);
};
export const nameOfCal = (id) => (store.data.calendars[id] || {}).name || ((calStates.get(id) || {}).attributes || {}).friendly_name || id;

const occasion = (e) => `${e.uid || e.summary}|${e.recurrence_id || ""}|${e.start}`;
/**
 * As vezes de um calendário, de um ano atrás a 400 dias à frente, e o que o app vê fora disso (a manutenção de 2 em 2 anos).
 * desde (ms): o primeiro dia de um backup mais velho; até ele, em pedaços de 800 dias, no máximo 12 (como a tela no .ics):
 * o que passou de um ano atrás voltava em dobro.
 */
export async function readCalendar(id, since = Infinity, noFar = null) {
  let src = inTime(0, -1);
  const end = inTime(400);
  const events = await fetchEvents(id, src.toISOString(), end.toISOString());
  const sights = new Set(events.map(occasion));
  for (let n = 0; n < 12 && +src > since; n++) {
    const until = src;
    src = new Date(until.getFullYear(), until.getMonth(), until.getDate() - 800);
    // o que cruza os dois pedaços vem nos dois
    events.push(...(await fetchEvents(id, src.toISOString(), until.toISOString())).filter((e) => !sights.has(occasion(e)) && sights.add(occasion(e))));
  }
  const has = new Set(events.map((e) => e.uid));
  const far = await home.farthest(id, src, end, () => {
    if (!noFar) throw coded("ha_error", HA_DOWN); // o Restaurar criaria de novo a que já está lá
    noFar();
  });
  return [...events, ...far.filter((e) => !has.has(e.uid))];
}
/** O que o backup, ou o Começar do zero, diz que ficou de fora quando só as de longe não responderam. */
export const fromAfar = (name) => `as manutenções de ${name} para daqui a mais de um ano`;

/** As vezes em volta dos dias ditos e, com serie, também as de um ano atrás a 400 dias à frente (data/swap-event.js). */
export async function readNearby(id, days, series) {
  const dialogs = days.map((d) => [-1, 2].map((n) => new Date(`${sumDays(d, n)}T00:00:00`)));
  if (series) dialogs.push([inTime(0, -1), inTime(400)]);
  const readItems = await Promise.all(dialogs.map(([src, until]) => fetchEvents(id, src.toISOString(), until.toISOString())));
  return [...new Map(readItems.flat().map((e) => [occasion(e), e])).values()];
}

/**
 * Os eventos de cada calendário (o .zip, o .csv e os do app nos dados): {cals: [{entity_id, name, events: as vezes, series}],
 * fora: os nomes dos que não responderam, range}. Um escondido e sem resposta só conta quando tem eventos do app.
 */
export async function allEvents() {
  const until = toIsoDay(inTime(399));
  const cals = [];
  const outside = [];
  for (const [id, st] of calStates) {
    const name = nameOfCal(id);
    try {
      if (!st || st.state === "unavailable") throw new Error("indisponível");
      const events = await readCalendar(id, Infinity, () => outside.push(fromAfar(name)));
      cals.push({ entity_id: id, name, events, series: seriesOf(events, { ate: until }) });
    } catch (err) {
      log.warn(`Backup: ${id} ficou de fora (${err.message})`);
      if (!(store.data.calendars[id] || {}).hidden || store.data.kind_cals.includes(id)) outside.push(name);
    }
  }
  return { cals, fora: outside, range: "do último ano aos próximos 13 meses" };
}

/** Os remédios, as rotinas, as contas e as manutenções de cada calendário, como vão nos dados: [{entity_id, name, events: as séries}]. */
export const appEvents = (cals) => cals.map((c) => ({ entity_id: c.entity_id, name: c.name, events: doApp(c.series) })).filter((c) => c.events.length);
