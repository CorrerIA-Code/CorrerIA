// ResolvIA app server.
// - Serves the UI through Home Assistant ingress.
// - Relays ONLY to-do commands from the UI to Home Assistant (Supervisor token).
// - Keeps list customization and recurring rules in /data.
// - Reopens recurring tasks N days after they are completed.
// - Dados: exports (JSON, CSV, ZIP), backups in share/resolvia, imports, versions.
import "./receive.js";
import http from "node:http";
import { withMemories } from "./ai/ai.js";
import * as aiMemory from "./shared/ai-memory.js";
import { ROUTE as ROTA_CORRERIA } from "./shared/correria.js";
import { MANUAL } from "./ai/manual.js";
import { VERSION } from "./helpers/version.js"; // from config.yaml, by the build
import { allowed, endsWithIt, log, parseUrl, SEC_HEADERS, noAddress } from "./shared/http.js";
import { listenScreens } from "./shared/session.js";
import { again } from "./shared/retry.js";
import { setCountry } from "./shared/phone-codes.js";
import {
  DEV, PORT, TOKEN, store, stored, ha, todoStates, deletedRows, notifyData, holidaysApi, fetchHolidays, refreshTables, historyLog, backups, access, voice,
  usage, ai, MEMORY_FILE, correria, accountOf, ages, ruleWatchers,
} from "./services/context.js";
import { inventaria, taskSensors, tools } from "./services/wiring.js";
import { sweepPhotos, clearImport, autoBackup } from "./services/copies.js";
import {
  clearDeleted, recurring, dueAlert, registryState, isTodo, setTodoState, syncItemSubs, loadStates, replaceIds, checkIds, idsState,
  removeRepeats, repeatMap, returnMap,
} from "./services/lists.js";
import { arrive, remember, where, readItems, messagesLeft } from "./services/alerts.js";
import { adoptOwners } from "./services/house.js";
import { rememberPerson, userPerson, snapshotNow } from "./services/snapshots.js";
import { lastRepeat, publishPresence } from "./integrations/presence.js";
import { Session } from "./routes/session.js";
import { handleTools } from "./routes/tools.js";
import { didNotGo, fromScreen } from "./routes/http.js";

if (!TOKEN) {
  log.error("No SUPERVISOR_TOKEN. Is homeassistant_api enabled for this app?");
}
sweepPhotos();
clearImport();
store.trimVersions(); // Versões anteriores: the 3 newest of each kind (older installs kept up to 60)
holidaysApi.carregar();
// A tarefa que se repete volta com eles por fazer
recurring.on("voltou", (id, summary) => {
  if (store.cleanSteps(id, summary)) notifyData({ passos: true });
  if (store.ofTask("quem", id, summary)) { // A divisão vale até a tarefa ser feita
    store.putInTasks("quem", [{ entity_id: id, summary, valor: null }]);
    notifyData({ tarefa: true });
  }
});
backups.limpar();
if (store.prefs.app.owners_on === undefined && Object.keys(store.owners).length) store.setAppPrefs({ owners_on: true }); // a house that already used it
const checkAccess = (each) => access.conferir(each).catch((err) => log.warn(`Quem abre: ${err.message}`));
withMemories(() => aiMemory.memoriaText(MEMORY_FILE));
// The Claude and the Gemini of the CorrerIA in the AI selects, with this option on (shared/correria.js)
ai.correria = correria;
ai.manual = MANUAL; // «Como faço para…?», com o DOCS.md e as opções de agora
ai.ligado = () => tools.opcoes(tools.c.on());
// The Gemini and the ChatGPT of the CorrerIA in the Falar too, for who chooses it (shared/voice.js)
voice.central = correria.toSpeak(usage);
ha.subscribe({ type: "subscribe_events", event_type: "mobile_app_notification_action" }, (ev) => remember.chegou(ev && ev.data).catch((err) => log.warn(`Lembrete: ${err.message}`)));
ha.subscribe({ type: "subscribe_events", event_type: "entity_registry_updated" }, (ev) => {
  const d = (ev && ev.data) || {};
  if (!isTodo(d.entity_id)) return;
  // Home Assistant says it before the state of the new one comes
  if (d.action === "update" && isTodo(d.old_entity_id) && d.old_entity_id !== d.entity_id) replaceIds({ [d.old_entity_id]: d.entity_id });
  clearTimeout(idsState.timer);
  idsState.timer = setTimeout(checkIds, 1000);
  if (idsState.timer.unref) idsState.timer.unref();
});

ha.subscribe({ type: "subscribe_events", event_type: "state_changed" }, (ev) => {
  const id = ev && ev.data && ev.data.entity_id;
  if (/^person\./.test(id || "")) return rememberPerson(ev.data.new_state), where(id, ev.data.new_state);
  if (/^zone\./.test(id || "")) return where(id, ev.data.new_state);
  if (!isTodo(id)) return;
  setTodoState(id, ev.data.new_state);
  syncItemSubs();
  // Quem mexeu na lista (o usuário do Home Assistant da mudança): a conclusão de agora é dessa pessoa
  const ctx = ev.data.new_state && ev.data.new_state.context;
  const who = ctx && ctx.user_id ? userPerson(ctx.user_id) : "";
  if (who) historyLog.touchedIn(id, who);
});
setInterval(() => messagesLeft.conferir(), 60 * 1000);
for (const event of ["resolvia_comodo", "resolvia_esquecer"]) ha.subscribe({ type: "subscribe_events", event_type: event }, (ev) => messagesLeft.chegou(event, ev && ev.data));

// O Home Assistant que acabou de ligar pode recusar a primeira leitura: sem outra, as listas só vinham quando alguém abria a tela
const listsAgain = again(() => ha.ready && readLists());
async function readLists() {
  try {
    await loadStates();
    log.info(`${todoStates.size} listas de tarefas encontradas`);
    publishPresence();
    inventaria.start();
    listsAgain(false);
  } catch (err) {
    log.error(`Não consegui ler as listas: ${err.message}`);
    listsAgain(true);
  }
}

let sensorsCleaned = false;
ha.on("ready", async () => {
  checkAccess(0);
  registryState.cache = null;
  readItems.clear();
  // A repetição de uma tarefa que o CronologIA levou com este app fechado sai já: a lista chega sem a tarefa, e ela era criada de novo
  for (const { evento: event, dados: data } of messagesLeft.esperando()) if (event === "resolvia_esquecer") removeRepeats(data);
  // Sensores no Home Assistant off (the default): the one left by an older version goes away, once
  if (!sensorsCleaned && !usage.enabled()) {
    sensorsCleaned = true;
    usage.remove().catch(() => {});
  }
  try {
    const config = await ha.send({ type: "get_config" });
    if (config && config.time_zone && process.env.TZ !== config.time_zone) {
      process.env.TZ = config.time_zone;
      log.info(`Fuso horário: ${config.time_zone}`);
    }
    setCountry(config && config.country); // o código do telefone de quem consertou
  } catch (err) {
    log.warn(`get_config falhou: ${err.message}`);
  }
  await readLists();
});

recurring.on("change", () => {
  const rules = recurring.publicRules();
  for (const w of ruleWatchers) w.session.event(w.id, { rules });
  for (const id of [...deletedRows.keys()]) clearDeleted(id); // the repetition of a deleted one went: nothing brings it back
  if (JSON.stringify([repeatMap(), returnMap()]) !== lastRepeat) publishPresence();
});
// com a pilha: só a mensagem não diz de onde veio
process.on("unhandledRejection", (err) => log.warn(`Rejeição não tratada: ${err && err.stack ? err.stack : err}`));
const server = http.createServer((req, res) => {
  const url = parseUrl(req.url);
  if (!url) return noAddress(res);
  // the CorrerIA comes from another app (not the ingress): its key says who it is
  if (url.pathname === ROTA_CORRERIA) return ha.pedido(() => handleTools(req, res)).catch(didNotGo(res));
  if (!allowed(req, DEV)) {
    res.writeHead(403).end("Forbidden");
    return;
  }
  access.entrar(req, res, accountOf(req.headers), SEC_HEADERS, () => fromScreen(req, res, url)).catch(didNotGo(res));
});

listenScreens(server, { permitido: (req) => allowed(req, DEV), acesso: access, usuarioDe: accountOf, log, nova: (ws, req) => new Session(ws, req.headers) });
publishPresence();
setInterval(publishPresence, 15 * 60 * 1000);
// Quem abre, para os outros apps e o menu do Home Assistant; e quem deixou de administrar
access.publish();
setInterval(checkAccess, 60 * 1000);
setTimeout(fetchHolidays, (DEV && Number(process.env.RESOLVIA_FERIADOS_MS)) || 20 * 1000);
setInterval(fetchHolidays, 6 * 3600 * 1000);
setTimeout(refreshTables, (DEV && Number(process.env.RESOLVIA_TABELAS_MS)) || 60 * 1000);
setInterval(refreshTables, 3600 * 1000); // de hora em hora, o LiveTables vê se passou um dia
setInterval(() => taskSensors.publish().catch(() => {}), 15 * 60 * 1000); // the day turns: today's tasks become late
// O Home Assistant que reiniciou esquece os sensores; a cada 5 minutos, um sumido manda todos de novo,
// também o do Uso da IA
setInterval(() => taskSensors.check().then((cameBack) => cameBack && usage.enabled() && usage.publish()).catch(() => {}), (DEV && Number(process.env.RESOLVIA_SENSORES_MS)) || 5 * 60 * 1000);
// CorrerIA: the file is written again at the start and every 15 minutes while on (the address may change); off, a file
// left from before goes away
correria.publish();
setInterval(() => correria.publish(), 15 * 60 * 1000);
// the owners of the lists of the CronologIA (before 1.53.0), taken once it publishes them
// (every minute until then; afterwards it returns at once)
setTimeout(adoptOwners, 3000);
setInterval(adoptOwners, 60 * 1000);
// Avisar o que vence hoje: checked every minute (it goes once a day, at the chosen time)
// (RESOLVIA_ALERT_MS, in development only: the tests check sooner)
const ALERT_EVERY = (DEV && Number(process.env.RESOLVIA_ALERT_MS)) || 60 * 1000;
setInterval(() => dueAlert.tick().catch((err) => log.warn(`Aviso de prazos: ${err.message}`)), ALERT_EVERY);
setInterval(() => remember.tick().catch((err) => log.warn(`Lembretes: ${err.message}`)), ALERT_EVERY);
setInterval(() => arrive.tick().catch((err) => log.warn(`Lembrar ao chegar: ${err.message}`)), ALERT_EVERY);
// O retrato do dia também sem mudança nas listas (à meia-noite as de ontem passam a atrasadas), de 15 em 15 min
setInterval(() => {
  try {
    snapshotNow();
  } catch (err) {
    log.warn(`Histórico: ${err.message}`);
  }
}, 15 * 60 * 1000).unref();

// Um minuto depois de abrir e a cada hora, o backup da semana e os apagados que fizeram 30 dias
const hourly = () => {
  autoBackup();
  stored.limpa();
};
const BACKUP_MS = DEV ? Number(process.env.RESOLVIA_BACKUP_MS || 0) : 0; // nos testes: a primeira vez e cada uma das outras
setTimeout(hourly, BACKUP_MS || 60 * 1000).unref();
setInterval(hourly, BACKUP_MS || 60 * 60 * 1000).unref();
// A cópia do dia do banco (resolvia-copia.db), ao abrir e a cada hora (ela sai quando a de antes fez um dia)
store.dailyBackup();
setInterval(() => store.dailyBackup(), 3600000).unref();

// A .zip of hundreds of MB over a slow connection takes more than the 5 minutes of Node
server.requestTimeout = 60 * 60 * 1000;
server.listen(PORT, () => log.info(`ResolvIA ${VERSION} ouvindo na porta ${PORT}${DEV ? " (modo dev)" : ""}`));
ha.start();
recurring.start();
endsWithIt(server, () => store.flush(), () => ages.flush(), () => historyLog.flush(), () => recurring.stop(), () => ha.stop());
