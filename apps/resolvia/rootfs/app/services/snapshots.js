// O retrato das listas de hora em hora, para os gráficos: o que foi feito, por quem, o que está parado e os sinais do dia.
import { datesInfo } from "../data/store.js";
import { dueText, graficos } from "../reports/report.js";
import { anoDaCasa } from "./ano.js";
import { tendencias, mensal, sinais, indicadores, paradasDe } from "./tendencias.js";
import { log } from "../shared/http.js";
import { store, historico, placar, roomsOn, itemsOn, ownerOf, ages } from "./context.js";
import { inventaria } from "./wiring.js";
import { recurring, dueLists, listasQueAparecem } from "./lists.js";
import { montarRelatorio } from "../routes/report.js";

/** As datas da lista são prazo (o Controlar prazos ligado e a lista não marcada como informação). */
export const prazoNa = (id) => {
  const l = dueLists().get(id);
  return !!l && store.prefs.app.due_off !== true && !datesInfo(l.prefs, l.features);
};
/** A repetição de um item ({id, summary}) ou null. */
export const regraDe = (id, i) => Object.values(store.rules || {}).find((r) => r.entity_id === id && (r.uid ? r.uid === i.uid : r.match === i.summary)) || null;
/** Quem reabre esta tarefa agora é o app: a repetição na hora dela, ou o CronologIA com a vez seguinte da rotina que ele leva. */
export function voltaSozinha(id, i) {
  const r = regraDe(id, i);
  if (r) return !r.completed_at || (r.reopen_at || 0) <= Date.now();
  return /\[cr:[0-9a-f]{8}\]/.test(i.description || "") || !!placar.mirrored(id, i.uid);
}
// as pessoas do Home Assistant pelo usuário delas (person.* com user_id), para quem concluiu pela tela do Home Assistant
const pessoasPorUsuario = new Map();
export function lembrarPessoa(st) {
  const u = st && st.attributes && st.attributes.user_id;
  if (u) pessoasPorUsuario.set(u, String(st.attributes.friendly_name || st.entity_id.slice(7)).slice(0, 40));
}
/** O nome de quem é um usuário do Home Assistant: o do placar (o do Extrato) ou o da pessoa. */
export function pessoaDoUsuario(u) {
  const p = placar.read();
  return (p && p.usuarios && p.usuarios[u]) || pessoasPorUsuario.get(u) || "";
}
let retratoPessoas = {};
/**
 * O retrato de agora no histórico: cada lista {p, a, h} e, com os cômodos ou os equipamentos (ou bens) ligados e o InventarIA já lido, rc e ec (as
 * pendentes de cada cômodo e de cada equipamento ou bem, pelos ids, como o Relatório as conta); cada pessoa (o De quem é das listas que aparecem)
 * {p, a}.
 */
export function retratoAgora() {
  if (store.arquivo.naoAbriu) return; // Sem os prazos e as listas que o app guarda, o dia ficaria com números que não são verdade
  const now = Date.now();
  const listas = {};
  const pessoas = {};
  const salas = roomsOn() && inventaria.state.comodos.length ? new Set(inventaria.state.comodos.map((c) => c.id)) : null;
  const coisas = itemsOn() && inventaria.state.itens.length ? new Set(inventaria.state.itens.map((c) => c.id)) : null;
  const conta = (m, xs, valem) => {
    for (const k of new Set(xs)) if (valem.has(k)) m[k] = (m[k] || 0) + 1;
  };
  for (const [id, l] of dueLists()) {
    const items = recurring.items.get(id);
    if (!items) continue;
    const due = store.prefs.app.due_off !== true && !datesInfo(l.prefs, l.features);
    const x = { p: 0, a: 0, h: 0, ...(salas ? { rc: {} } : {}), ...(coisas ? { ec: {} } : {}) };
    for (const i of items) {
      if (!i || i.status === "completed" || !String(i.summary || "").trim()) continue;
      x.p++;
      if (salas) conta(x.rc, store.roomsFor(id, i.summary), salas);
      if (coisas) conta(x.ec, store.equipsFor(id, i.summary), coisas);
      const d = due && i.due ? dueText(i.due, now) : null;
      if (d && d.late) x.a++;
      else if (d && d.days === 0) x.h++;
    }
    listas[id] = x;
    const dono = !l.prefs.hidden && ownerOf(l.prefs);
    if (!dono) continue;
    const g = (pessoas[dono] = pessoas[dono] || { p: 0, a: 0 });
    g.p += x.p;
    g.a += x.a;
  }
  retratoPessoas = pessoas;
  historico.retrato(listas, pessoas);
}
let retratoTimer = null;
/** Uma lista mudou: o retrato 20 s depois (várias mudanças juntas, um retrato só). */
export function retratoDepois() {
  clearTimeout(retratoTimer);
  retratoTimer = setTimeout(() => {
    try {
      retratoAgora();
    } catch (err) {
      log.warn(`Histórico: ${err.message}`);
    }
  }, 20000);
  if (retratoTimer.unref) retratoTimer.unref();
}
/** Os gráficos de tendência de umas listas (as que aparecem, sem dizer). */
export function tendenciasDe(ids = listasQueAparecem()) {
  const app = store.prefs.app;
  const regras = Object.values(store.rules || {});
  return tendencias({ hist: historico.ler(), idades: ages.all(), idadesInicio: ages.inicio, ids, now: Date.now(), repete: app.repeat_on === undefined ? regras.length > 0 : app.repeat_on === true, pessoas: (placar.read() || {}).pessoas });
}
/** Os sinais ruins de agora (Atrasadas crescendo, Paradas há mais de 30 dias): o agora do CorrerIA e as rondas. */
export function sinaisAgora() {
  retratoAgora();
  const ids = listasQueAparecem();
  // Os nomes das pendentes, para o detalhe das Paradas
  const nomes = {};
  for (const id of ids) {
    nomes[id] = {};
    for (const i of recurring.items.get(id) || []) if (i && i.uid && i.status !== "completed" && String(i.summary || "").trim()) nomes[id][i.uid] = String(i.summary).trim();
  }
  return sinais(tendenciasDe(ids), { due: store.prefs.app.due_off !== true, paradas: paradasDe({ idades: ages.all(), ids, nomes, now: Date.now() }) });
}
/** A ferramenta indicadores do CorrerIA: os números de agora, os meses e, com graficos, as séries de cada gráfico. */
export async function indicadoresAgora(a = {}) {
  retratoAgora();
  const ids = listasQueAparecem();
  // O ano da casa do CorrerIA
  if (a.ano) return anoDaCasa({ hist: historico.ler(), ids, nomes: Object.fromEntries([...dueLists()].map(([id, l]) => [id, l.name])), ano: a.ano });
  const t = tendenciasDe(ids);
  const comGraficos = a.graficos === true || a.graficos === "true";
  const fotos = comGraficos ? graficos(await montarRelatorio("")) : null;
  return indicadores({ t, agora: t.hojeTem || { p: 0, a: 0, h: 0 }, due: store.prefs.app.due_off !== true, meses: mensal(historico.ler(), ids), retratoPessoas, fotos, comGraficos });
}
