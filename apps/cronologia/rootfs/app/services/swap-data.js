// Trocar os dados da casa: importar, restaurar uma versão ou um backup, trazer de volta o que saiu e começar do zero.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { seriesOf, doApp, timesOf } from "../data/series.js";
import { fileEvents, restoreEvents, NO_ANSWER } from "../data/bring-back.js";
import { cleanAway } from "./kinds.js";
import { zipEntries } from "../data/data.js";
import { removeCopies } from "../data/old-copies.js";
import { log } from "../shared/http.js";
import { store, ha, say, calStates, files, historyLog, coded } from "./context.js";
import { home, mirror, deleted } from "./wiring.js";
import { messagesLeft, remember } from "./alerts.js";
import { publishCorreria } from "../integrations/correria-file.js";
import { isConnected, inTime, nameOfCal, readCalendar, fromAfar } from "./calendars.js";
import { followSensors, pushPrefs } from "./options.js";
import { toIsoDay } from "../shared/dates.js";

/** Os calendários daqui, para o data/bring-back.js criar o que falta. */
export const house = () => ({
  calendarios: () => [...calStates].map(([id, st]) => ({ id, responde: !!st && st.state !== "unavailable", nomes: [nameOfCal(id), String(((st && st.attributes) || {}).friendly_name || "")] })),
  pode: (id) => home.features(id),
  ler: (id, since) => readCalendar(id, since),
  mandar: (msg) => ha.send(msg),
  agora: (id, uid) => {
    const wasDone = home.trocas.atual(id, uid);
    const times = timesOf(home.eventosDe(wasDone.cal), wasDone.uid);
    return (wasDone.cal !== id || wasDone.uid !== uid) && times.size ? { cal: wasDone.cal, uid: wasDone.uid, vezes: times } : null;
  },
  ate: toIsoDay(inTime(399)),
  log,
});

/** Uma troca dos dados de cada vez (um segundo toque criaria os eventos em dobro), sem mandar aviso das doses no meio. */
export let isSwapping = false;
async function replaceData(fn) {
  if (isSwapping) throw coded("busy", "Os dados já estão sendo trocados. Espere terminar.");
  isSwapping = home.quieto = true;
  try {
    return await fn();
  } finally {
    isSwapping = home.quieto = false;
    files.release();
  }
}

/** Os anexos de um .zip (o Importar e o backup), ou da pasta ao lado de uma versão anterior, um a um. */
export const zipAttachments = (buf) => {
  const byName = new Map(zipEntries(buf).map((e) => [e.name, e.data]));
  return (name) => byName.get(`anexos/${name}`);
};
export const versionAttachments = (name) => (itemName) => {
  const file = path.join(store.versionsDir, name.replace(/json$/, "anexos"), itemName);
  return fs.existsSync(file) ? fs.readFileSync(file) : null;
};

/** Os eventos que voltaram: os anexos vão com eles, e as telas leem de novo os calendários que mudaram. */
function cameBackList(v) {
  for (const [src, t] of v.trocas) files.mover(src, t.para);
  deleted.voltou(v.trocas);
  for (const id of v.calendarios) {
    home.noteCalendar(id);
    home.refreshCalendar(id);
  }
}

/**
 * Importar, Restaurar e Versões anteriores: primeiro voltam aos calendários os eventos do app que faltam, depois entram os dados do arquivo, com as
 * marcações, os pontos e os anexos nas chaves deles. Os parecidos com um do calendário, em outro dia ou horário, ficam de fora: a resposta diz
 * quais, e o botão deles chama o putAlso. Antes de tudo, os anexos do arquivo (lerAnexo: data/attached-files.js, preparar) e a cópia de antes já no
 * disco; sem espaço para um dos dois, nada muda.
 */
export const bringData = (raw, reason, what, readAttachment) =>
  replaceData(async () => {
    const cals = fileEvents(raw);
    if (cals.length) await isConnected();
    files.preparar(readAttachment);
    const backup = store.previousBackup(reason);
    const v = await restoreEvents(cals, house());
    replaced(store.replaceAll(raw, reason, null, v.trocas, backup), what);
    if (raw.historico && historyLog.restaurar(raw.historico)) log.info("Histórico dos gráficos: voltou do backup");
    const n = files.entrar();
    if (n) log.info(`Anexos: ${n} ${n === 1 ? "arquivo voltou" : "arquivos voltaram"} do backup`);
    cameBackList(v);
    if (cals.length) log.info(`Dados do CronologIA trocados: ${v.voltaram} compromissos de volta aos calendários, ${v.haviam} já estavam lá, ${v.parecidos.length} em outro dia ou horário`);
    return { ...counts(), events: v.voltaram, haviam: v.haviam, faltou: v.faltou, parecidos: v.parecidos, traz_eventos: Array.isArray(raw.events) };
  });

/** O Adicionar de um que ficou de fora: a pessoa quer os dois. events: [{entity_id, name, events: [a série]}], como a resposta trouxe. */
export const putAlso = (events) =>
  replaceData(async () => {
    const cals = fileEvents({ events });
    if (!cals.length) throw coded("invalid_format", "Compromisso inválido");
    await isConnected();
    const v = await restoreEvents(cals, house(), { todos: true });
    store.seguir(v.trocas);
    cameBackList(v);
    home.changed();
    return { events: v.voltaram, haviam: v.haviam, faltou: v.faltou };
  });

/** O Trazer de volta dos Apagados, e o Desfazer de quem apagou. para: outro calendário, quando o de antes não existe mais. */
export const bringBack = (ids, to = "") =>
  replaceData(async () => {
    await isConnected();
    return deleted.goBack(ids, to);
  });
/** As cópias antigas de rotinas saem do Google (data/old-copies.js). -> {sairam, faltam, erro: a frase} */
export const noCopies = (keys) =>
  replaceData(async () => {
    await isConnected();
    const r = await removeCopies(home, keys, log);
    return { ...r, erro: r.erro ? say(r.erro) : "" };
  });

/**
 * Começar do zero: the calendars that are on here (not hidden, that let the app delete), with their events from a year back to 400 days ahead, one
 * per series. Only what the app put there (the revisão completa de 9/12): the events with its mark (#remédio, #rotina, #conta, #manutenção:
 * `parseKind`); what the person made outside the app stays, and so the copy of before (and restoring it) has only what was erased. Sem conexão, nada
 * sai; o que não saiu é dito ({nome, eventos, motivo}).
 */
export const startFromScratch = () =>
  replaceData(async () => {
    await isConnected();
    const until = toIsoDay(inTime(399));
    const cals = [];
    const stayed = [];
    for (const [id, st] of calStates) {
      if ((store.data.calendars[id] || {}).hidden) continue;
      const name = nameOfCal(id);
      try {
        if (!st || st.state === "unavailable") throw new Error("indisponível");
        if (!(home.features(id) & 2)) continue;
        const readSet = await readCalendar(id, Infinity, () => stayed.push({ nome: fromAfar(name), eventos: 0, motivo: "sem_resposta", quais: [] }));
        const events = doApp(seriesOf(readSet, { ate: until })).filter((e) => e.uid);
        if (events.length) cals.push({ entity_id: id, name, events });
      } catch (err) {
        log.warn(`Começar do zero: ${id} ficou de fora (${err.message})`);
        if (store.data.kind_cals.includes(id)) stayed.push({ nome: name, eventos: 0, motivo: "sem_resposta", quais: [] });
      }
    }
    replaced(store.resetAll({ events: cals }), "começar do zero");
    messagesLeft.zerar();
    remember.zerar();
    let deleted = 0;
    for (const c of cals) {
      const uids = [...new Map(c.events.map((e) => [e.uid, e.summary]))];
      const remains = ha.ready ? [] : uids.map(([, s]) => s); // a conexão caiu no meio: não espera por ela em cada um
      for (const [i, [uid, summary]] of ha.ready ? uids.entries() : []) {
        try {
          await ha.send({ type: "calendar/event/delete", entity_id: c.entity_id, uid });
          deleted++;
        } catch (err) {
          log.warn(`Começar do zero: não consegui apagar «${summary}» de ${c.entity_id}: ${err.message}`);
          remains.push(summary);
          if (!NO_ANSWER.has(err.code)) continue;
          remains.push(...uids.slice(i + 1).map(([, s]) => s)); // a conexão caiu: os outros também não sairiam
          break;
        }
      }
      if (remains.length) stayed.push({ nome: c.name, eventos: remains.length, motivo: "ficou", quais: remains.slice(0, 3) });
      home.refreshCalendar(c.entity_id);
    }
    historyLog.zerar(); // Os Gráficos também começam do zero
    home.trocas.apagados.zerar();
    log.info(`Começar do zero: ${deleted} compromissos apagados de ${cals.length} calendários`);
    mirror.schedule(0);
    return { ...counts(), events: deleted, ficou: stayed };
  });

// ------------------------------------------------------------------ Dados

const counts = () => ({ calendars: Object.keys(store.data.calendars).length, points: store.data.score.entries.length, checks: Object.keys(store.data.checks).length });

/** Everything changed at once (import, restore): every screen gets the new settings. */
function replaced(data, what) {
  log.info(`Dados do CronologIA trocados (${what})`);
  pushPrefs();
  publishCorreria(); // a opção CorrerIA pode ter vindo no arquivo
  followSensors(); // e a dos sensores
  // A semana que passou no arquivo fecha antes de abrir a de agora (sem aviso no celular)
  home.rollover(true).catch((err) => log.warn(`Placar: ${err.message}`));
  home.resetPeriod();
  home.changed();
}

/** Como as doses e as rotinas contam (o Agora, os gráficos e o Relatório): a tolerância da dose e os dias que não contam. */
export const howCounts = () => ({ late: home.settings().atraso, ferias: cleanAway(store.data.app.away), feriados: store.data.app.feriados !== false, espera: (ev) => home.aparelhos.dias(ev) });
