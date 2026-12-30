// Os calendários do Home Assistant: os que há, os eventos de cada um, criar e mudar um evento, e o que muda de nome.
import { HA_FORA, ESPERA_DA_TELA } from "../shared/ha.js";
import { normalizeApiEvent, cleanEvent } from "../helpers/events.js";
import { seriesDe, doApp } from "../data/series.js";
import { parseKind, temComo } from "./kinds.js";
import { somaDias, ymdDe } from "../data/history.js";
import { log } from "../shared/http.js";
import { HA_REST, TOKEN, store, ha, SEM_CONEXAO, calStates, calWatchers, coded } from "./context.js";
import { noites, todos, home } from "./wiring.js";
import { bringOldAnswers } from "../data/calendar-prefs.js";
import { pushPrefs } from "./options.js";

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
      todos.setState(st.entity_id, st);
    }
    if (!isCal(st.entity_id)) continue;
    seen.add(st.entity_id);
    setCalState(st.entity_id, st);
  }
  for (const id of [...calStates.keys()]) if (!seen.has(id)) setCalState(id, null);
  for (const id of [...todos.states.keys()]) if (!seenTodo.has(id)) todos.setState(id, null);
}

/**
 * A lista de tarefas pode mudar de id no Home Assistant (Configurações › Entidades). O que o app guarda dela vai para o novo, como no ResolvIA:
 * antes, o Levar dizia que a lista não existia mais, e o que era concluído lá não contava.
 */
export function trocarListas(troca) {
  if (!Object.keys(troca).length || !store.renameLists(troca)) return;
  for (const [de, para] of Object.entries(troca)) log.info(`A lista ${de} agora é ${para} no Home Assistant: o que o CronologIA guarda dela foi junto`);
  home.changed();
  pushPrefs();
}
/** Qual id cada lista tem agora, pelo registro do Home Assistant: as que mudaram com o app fechado. */
export async function conferirListas() {
  if (!todos.states.size) return;
  try {
    const regs = (await ha.send({ type: "config/entity_registry/get_entries", entity_ids: [...todos.states.keys()] })) || {};
    const agora = Object.fromEntries(Object.entries(regs).filter(([, e]) => e && e.id).map(([id, e]) => [e.id, id]));
    trocarListas(Object.fromEntries(Object.entries(store.data.ids).filter(([k, id]) => agora[k] && agora[k] !== id).map(([k, id]) => [id, agora[k]])));
    store.setIds(agora);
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
    const antes = JSON.stringify(regKnown);
    regKnown = entities;
    noites.registro(ents, devs);
    if (bringOldAnswers(store, entities) && home.onPrefs) home.onPrefs();
    if (JSON.stringify(entities) !== antes) home.changed();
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
  const fora = (motivo) => {
    log.warn(`Home Assistant: os eventos de ${entityId} não vieram (${motivo})`);
    return coded("ha_error", HA_FORA);
  };
  let res;
  let list;
  try {
    res = await fetch(url, { headers: { authorization: `Bearer ${TOKEN}` }, signal: AbortSignal.timeout(30000) });
    if (res.ok) list = await res.json();
  } catch (err) {
    throw fora(err.message);
  }
  if (res.status >= 500) throw fora(`respondeu ${res.status}`);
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
export async function createEvent(entityId, ev, { pedido, de_novo, avisar, sair, etiqueta, aparelho, folha } = {}) {
  if (!isCal(entityId)) throw coded("invalid_format", "Não é um calendário");
  const event = cleanEvent(ev);
  if (parseKind(event.description)) home.comecouAqui();
  const out = await home.trocas.criar(entityId, ev, typeof pedido === "string" ? pedido.slice(0, 80) : "", de_novo === true);
  if (parseKind(event.description)) home.noteCalendar(entityId);
  home.refreshCalendar(entityId);
  home.agenda.guardaNovo(entityId, event, avisar); // sem esperar: o evento leva um instante para aparecer no calendário
  home.sair.guardaNovo(entityId, event, sair);
  if (typeof etiqueta === "string" && etiqueta) home.etiquetas.guarda(event, etiqueta);
  if (aparelho) home.aparelhos.guarda(event, aparelho);
  if (folha) home.como.guardaNovo(entityId, event, folha); // A folha do Como se faz
  home.agenda.mudou({ cal: entityId, depois: event });
  return out;
}

/**
 * Editar and Apagar (one day, this and the next ones, or the whole series of a repeating event). Also para, another calendar, and outro, a series
 * that turns into another event («depois de feita»); antes: the event as the screen knows it (data/swap-event.js, mudar). The uid may be the one of
 * before. avisar: the minutes of the Avisar antes; null: none; not sent: as it was. sair: the same, for the Hora de sair. folha: the one of the Como
 * se faz, of the whole routine.
 */
export async function changeEvent(type, entityId, uid, ev, { recurrence_id, recurrence_range, para, outro, antes, avisar, sair, folha } = {}) {
  if (!isCal(entityId) || (para && !isCal(para))) throw coded("invalid_format", "Não é um calendário");
  if (typeof uid !== "string" || !uid) throw coded("invalid_format", "Evento sem identificador");
  const event = type === "calendar/event/update" ? cleanEvent(ev) : null;
  const raw = antes && !Number.isNaN(Date.parse(antes.start)) ? antes : null;
  if (event && parseKind(event.description)) home.comecouAqui();
  const so = !!recurrence_id && recurrence_range !== "THISANDFUTURE";
  const era = event && !so ? raw || home.findRaw(entityId, uid) : null;
  const deAntes = raw || home.vezDe(entityId, uid, recurrence_id); // para o aviso de quem é dono
  const agora = home.trocas.atual(entityId, uid, typeof recurrence_id === "string" ? recurrence_id : "");
  const avisava = [home.agenda, home.sair].map((o) => o.doEvento(entityId, { uid, recurrence_id }));
  const res = await home.trocas.mudar({ cal: entityId, uid, rid: typeof recurrence_id === "string" ? recurrence_id : "", proximos: recurrence_range === "THISANDFUTURE", para, outro: outro === true, event, raw });
  if (event && parseKind(event.description)) home.noteCalendar(res.entity_id);
  if (!event) home.preparos.apagou(agora.cal, agora.uid, { recurrence_id: agora.rid, recurrence_range }); // A tela pergunta das tarefas
  if (!event) home.contagem.apagou(agora.cal, agora.uid, { recurrence_id: agora.rid, recurrence_range });
  if (era) home.remedioMudou(era, event, uid); // O que há em casa vai com o nome novo
  if (era) home.etiquetas.mudou(era, event, uid); // E a etiqueta também
  if (era) home.aparelhos.mudou(era, event, uid);
  if (event) {
    for (const [i, [onde, pediu]] of [[home.agenda, avisar], [home.sair, sair]].entries()) {
      const min = pediu === undefined && recurrence_range === "THISANDFUTURE" ? (avisava[i] ? avisava[i].min : undefined) : pediu;
      // este e os próximos: a parte nova da série pode ser outro evento
      if (recurrence_range === "THISANDFUTURE" && min != null) onde.guardaNovo(res.entity_id, event, min);
      else if (min !== undefined && !parseKind(event.description)) onde.guarda(res.entity_id, res.uid, min, so ? recurrence_id : "");
    }
    if (folha !== undefined && temComo((parseKind(event.description) || {}).kind)) {
      if (recurrence_range === "THISANDFUTURE" || !res.uid) home.como.guardaNovo(res.entity_id, event, folha);
      else home.como.guarda(res.entity_id, res.uid, folha);
    }
  }
  if (deAntes) home.agenda.mudou({ cal: entityId, para: res.entity_id, antes: deAntes, depois: event });
  return res;
}

// ------------------------------------------------------------------ os eventos do app nos dados

/** Com o Home Assistant fora, nada é trocado nem apagado pela metade: a pessoa lê o porquê e tenta de novo. */
export const conectado = () => ha.whenReady(ESPERA_DA_TELA).catch(() => Promise.reject(coded("ha_fora", SEM_CONEXAO)));

export const daquiA = (dias, anos = 0) => {
  const t = new Date();
  return new Date(t.getFullYear() + anos, t.getMonth(), t.getDate() + dias);
};
export const nomeDoCal = (id) => (store.data.calendars[id] || {}).name || ((calStates.get(id) || {}).attributes || {}).friendly_name || id;

const vez = (e) => `${e.uid || e.summary}|${e.recurrence_id || ""}|${e.start}`;
/**
 * As vezes de um calendário, de um ano atrás a 400 dias à frente, e o que o app vê fora disso (a manutenção de 2 em 2 anos).
 * desde (ms): o primeiro dia de um backup mais velho; até ele, em pedaços de 800 dias, no máximo 12 (como a tela no .ics):
 * o que passou de um ano atrás voltava em dobro.
 */
export async function lerCalendario(id, desde = Infinity, semLonge = null) {
  let de = daquiA(0, -1);
  const fim = daquiA(400);
  const events = await fetchEvents(id, de.toISOString(), fim.toISOString());
  const vistas = new Set(events.map(vez));
  for (let n = 0; n < 12 && +de > desde; n++) {
    const ate = de;
    de = new Date(ate.getFullYear(), ate.getMonth(), ate.getDate() - 800);
    // o que cruza os dois pedaços vem nos dois
    events.push(...(await fetchEvents(id, de.toISOString(), ate.toISOString())).filter((e) => !vistas.has(vez(e)) && vistas.add(vez(e))));
  }
  const tem = new Set(events.map((e) => e.uid));
  const longe = await home.maisLonge(id, de, fim, () => {
    if (!semLonge) throw coded("ha_error", HA_FORA); // o Restaurar criaria de novo a que já está lá
    semLonge();
  });
  return [...events, ...longe.filter((e) => !tem.has(e.uid))];
}
/** O que o backup, ou o Começar do zero, diz que ficou de fora quando só as de longe não responderam. */
export const deLonge = (name) => `as manutenções de ${name} para daqui a mais de um ano`;

/** As vezes em volta dos dias ditos e, com serie, também as de um ano atrás a 400 dias à frente (data/swap-event.js). */
export async function lerPerto(id, dias, serie) {
  const janelas = dias.map((d) => [-1, 2].map((n) => new Date(`${somaDias(d, n)}T00:00:00`)));
  if (serie) janelas.push([daquiA(0, -1), daquiA(400)]);
  const lidas = await Promise.all(janelas.map(([de, ate]) => fetchEvents(id, de.toISOString(), ate.toISOString())));
  return [...new Map(lidas.flat().map((e) => [vez(e), e])).values()];
}

/**
 * Os eventos de cada calendário (o .zip, o .csv e os do app nos dados): {cals: [{entity_id, name, events: as vezes, series}],
 * fora: os nomes dos que não responderam, range}. Um escondido e sem resposta só conta quando tem eventos do app.
 */
export async function allEvents() {
  const ate = ymdDe(daquiA(399));
  const cals = [];
  const fora = [];
  for (const [id, st] of calStates) {
    const name = nomeDoCal(id);
    try {
      if (!st || st.state === "unavailable") throw new Error("indisponível");
      const events = await lerCalendario(id, Infinity, () => fora.push(deLonge(name)));
      cals.push({ entity_id: id, name, events, series: seriesDe(events, { ate }) });
    } catch (err) {
      log.warn(`Backup: ${id} ficou de fora (${err.message})`);
      if (!(store.data.calendars[id] || {}).hidden || store.data.kind_cals.includes(id)) fora.push(name);
    }
  }
  return { cals, fora, range: "do último ano aos próximos 13 meses" };
}

/** Os remédios, as rotinas, as contas e as manutenções de cada calendário, como vão nos dados: [{entity_id, name, events: as séries}]. */
export const eventosDoApp = (cals) => cals.map((c) => ({ entity_id: c.entity_id, name: c.name, events: doApp(c.series) })).filter((c) => c.events.length);
