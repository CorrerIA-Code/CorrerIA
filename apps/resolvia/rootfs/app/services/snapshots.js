// O retrato das listas de hora em hora, para os gráficos: o que foi feito, por quem, o que está parado e os sinais do dia.
import { datesInfo } from "../data/store.js";
import { dueText, charts } from "../reports/report.js";
import { homeYear } from "./year.js";
import { staleAfter } from "./per-task.js";
import { trends, monthly, signals, indicators, stopsOf } from "./trends.js";
import { log } from "../shared/http.js";
import { NAME } from "../shared/text-sizes.js";
import { store, historyLog, scoreboard, roomsOn, itemsOn, ownerOf, ages } from "./context.js";
import { inventaria } from "./wiring.js";
import { recurring, dueLists, visibleLists } from "./lists.js";
import { buildReport } from "../routes/report.js";

/** As datas da lista são prazo (o Controlar prazos ligado e a lista não marcada como informação). */
export const dueDateIn = (id) => {
  const l = dueLists().get(id);
  return !!l && store.prefs.app.due_off !== true && !datesInfo(l.prefs, l.features);
};
/** A repetição de um item ({id, summary}) ou null. */
export const ruleOf = (id, i) => Object.values(store.rules || {}).find((r) => r.entity_id === id && (r.uid ? r.uid === i.uid : r.match === i.summary)) || null;
/** Quem reabre esta tarefa agora é o app: a repetição na hora dela, ou o CronologIA com a vez seguinte da rotina que ele leva. */
export function comesBackAlone(id, i) {
  const r = ruleOf(id, i);
  if (r) return !r.completed_at || (r.reopen_at || 0) <= Date.now();
  return /\[cr:[0-9a-f]{8}\]/.test(i.description || "") || !!scoreboard.mirrored(id, i.uid);
}
// as pessoas do Home Assistant pelo usuário delas (person.* com user_id), para quem concluiu pela tela do Home Assistant
const peopleByUser = new Map();
export function rememberPerson(st) {
  const u = st && st.attributes && st.attributes.user_id;
  if (u) peopleByUser.set(u, String(st.attributes.friendly_name || st.entity_id.slice(7)).slice(0, NAME));
}
/** O nome de quem é um usuário do Home Assistant: o do placar (o do Extrato) ou o da pessoa. */
export function userPerson(u) {
  const p = scoreboard.read();
  return (p && p.usuarios && p.usuarios[u]) || peopleByUser.get(u) || "";
}
let peopleSnapshot = {};
/**
 * O retrato de agora no histórico: cada lista {p, a, h} e, com os cômodos ou os equipamentos (ou bens) ligados e o InventarIA já lido, rc e ec (as
 * pendentes de cada cômodo e de cada equipamento ou bem, pelos ids, como o Relatório as conta); cada pessoa (o De quem é das listas que aparecem)
 * {p, a}.
 */
export function snapshotNow() {
  if (store.arquivo.naoAbriu) return; // Sem os prazos e as listas que o app guarda, o dia ficaria com números que não são verdade
  const now = Date.now();
  const allLists = {};
  const peopleList = {};
  const livingRooms = roomsOn() && inventaria.state.comodos.length ? new Set(inventaria.state.comodos.map((c) => c.id)) : null;
  const things = itemsOn() && inventaria.state.itens.length ? new Set(inventaria.state.itens.map((c) => c.id)) : null;
  const account = (m, xs, areValid) => {
    for (const k of new Set(xs)) if (areValid.has(k)) m[k] = (m[k] || 0) + 1;
  };
  for (const [id, l] of dueLists()) {
    const items = recurring.items.get(id);
    if (!items) continue;
    const due = store.prefs.app.due_off !== true && !datesInfo(l.prefs, l.features);
    const x = { p: 0, a: 0, h: 0, ...(livingRooms ? { rc: {} } : {}), ...(things ? { ec: {} } : {}) };
    for (const i of items) {
      if (!i || i.status === "completed" || !String(i.summary || "").trim()) continue;
      x.p++;
      if (livingRooms) account(x.rc, store.roomsFor(id, i.summary), livingRooms);
      if (things) account(x.ec, store.equipsFor(id, i.summary), things);
      const d = due && i.due ? dueText(i.due, now) : null;
      if (d && d.late) x.a++;
      else if (d && d.days === 0) x.h++;
    }
    allLists[id] = x;
    const owner = !l.prefs.hidden && ownerOf(l.prefs);
    if (!owner) continue;
    const g = (peopleList[owner] = peopleList[owner] || { p: 0, a: 0 });
    g.p += x.p;
    g.a += x.a;
  }
  peopleSnapshot = peopleList;
  historyLog.retrato(allLists, peopleList);
}
let snapshotTimer = null;
/** Uma lista mudou: o retrato 20 s depois (várias mudanças juntas, um retrato só). */
export function snapshotAfter() {
  clearTimeout(snapshotTimer);
  snapshotTimer = setTimeout(() => {
    try {
      snapshotNow();
    } catch (err) {
      log.warn(`Histórico: ${err.message}`);
    }
  }, 20000);
  if (snapshotTimer.unref) snapshotTimer.unref();
}
/** Os gráficos de tendência de umas listas (as que aparecem, sem dizer). */
export function trendsOf(ids = visibleLists()) {
  const app = store.prefs.app;
  const ruleList = Object.values(store.rules || {});
  return trends({ hist: historyLog.ler(), idades: ages.all(), idadesInicio: ages.inicio, ids, now: Date.now(), repete: app.repeat_on === undefined ? ruleList.length > 0 : app.repeat_on === true, pessoas: (scoreboard.read() || {}).pessoas, parada: staleAfter(app) });
}
/** Os sinais ruins de agora (Atrasadas crescendo, Paradas): o agora do CorrerIA e as rondas. */
export function signalsNow() {
  snapshotNow();
  const ids = visibleLists();
  // Os nomes das pendentes, para o detalhe das Paradas
  const names = {};
  for (const id of ids) {
    names[id] = {};
    for (const i of recurring.items.get(id) || []) if (i && i.uid && i.status !== "completed" && String(i.summary || "").trim()) names[id][i.uid] = String(i.summary).trim();
  }
  return signals(trendsOf(ids), { due: store.prefs.app.due_off !== true, paradas: stopsOf({ idades: ages.all(), ids, nomes: names, now: Date.now(), parada: staleAfter(store.prefs.app) }) });
}
/** A ferramenta indicadores do CorrerIA: os números de agora, os meses e, com graficos, as séries de cada gráfico. */
export async function indicatorsNow(a = {}) {
  snapshotNow();
  const ids = visibleLists();
  // O ano da casa do CorrerIA
  if (a.ano) return homeYear({ hist: historyLog.ler(), ids, nomes: Object.fromEntries([...dueLists()].map(([id, l]) => [id, l.name])), ano: a.ano });
  const t = trendsOf(ids);
  const withCharts = a.graficos === true || a.graficos === "true";
  const photos = withCharts ? charts(await buildReport("")) : null;
  return indicators({ t, agora: t.hojeTem || { p: 0, a: 0, h: 0 }, due: store.prefs.app.due_off !== true, meses: monthly(historyLog.ler(), ids), retratoPessoas: peopleSnapshot, fotos: photos, comGraficos: withCharts });
}
