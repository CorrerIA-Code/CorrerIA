// ResolvIA app server.
// - Serves the UI through Home Assistant ingress.
// - Relays ONLY to-do commands from the UI to Home Assistant (Supervisor token).
// - Keeps list customization and recurring rules in /data.
// - Reopens recurring tasks N days after they are completed.
// - Dados: exports (JSON, CSV, ZIP), backups in share/resolvia, imports, versions.
import "./receive.js";
import http from "node:http";
import { comLembrancas } from "./ai/ai.js";
import * as memoriaIa from "./shared/ai-memory.js";
import { ROTA as ROTA_CORRERIA } from "./shared/correria.js";
import { MANUAL } from "./ai/tools.js";
import { VERSION } from "./helpers/version.js"; // from config.yaml, by the build
import { allowed, encerraCom, log, parseUrl, SEC_HEADERS, semEndereco } from "./shared/http.js";
import { ouveTelas } from "./shared/session.js";
import {
  DEV, PORT, TOKEN, store, guardados, ha, todoStates, apagadas, avisarDados, feriadosApi, buscarFeriados, refreshTables, historico, backups, acesso, voice,
  usage, ai, MEMORIA_ARQ, correria, usuarioDe, ages, ruleWatchers,
} from "./services/context.js";
import { inventaria, taskSensors, ferramentas } from "./services/wiring.js";
import { sweepPhotos, limparImportar, backupSozinho } from "./services/copies.js";
import {
  limparApagadas, recurring, dueAlert, registryState, isTodo, setTodoState, syncItemSubs, loadStates, trocarIds, conferirIds, idsState,
  tirarRepeticoes, repeatMap, voltaMap,
} from "./services/lists.js";
import { lembrar, onde, lidas, recados } from "./services/alerts.js";
import { adoptOwners } from "./services/house.js";
import { lembrarPessoa, pessoaDoUsuario, retratoAgora } from "./services/snapshots.js";
import { lastRepeat, publishPresence } from "./integrations/presence.js";
import { Session } from "./routes/session.js";
import { handleTools } from "./routes/tools.js";
import { naoFoi, daTela } from "./routes/http.js";

if (!TOKEN) {
  log.error("No SUPERVISOR_TOKEN. Is homeassistant_api enabled for this app?");
}
sweepPhotos();
limparImportar();
store.trimVersions(); // Versões anteriores: the 3 newest of each kind (older installs kept up to 60)
feriadosApi.carregar();
// A tarefa que se repete volta com eles por fazer
recurring.on("voltou", (id, summary) => {
  if (store.limpaPassos(id, summary)) avisarDados({ passos: true });
  if (store.daTarefa("quem", id, summary)) { // A divisão vale até a tarefa ser feita
    store.poeNasTarefas("quem", [{ entity_id: id, summary, valor: null }]);
    avisarDados({ tarefa: true });
  }
});
backups.limpar();
if (store.prefs.app.owners_on === undefined && Object.keys(store.owners).length) store.setAppPrefs({ owners_on: true }); // a house that already used it
const acessoConferir = (cada) => acesso.conferir(cada).catch((err) => log.warn(`Quem abre: ${err.message}`));
comLembrancas(() => memoriaIa.memoriaTexto(MEMORIA_ARQ));
// The Claude and the Gemini of the CorrerIA in the AI selects, with this option on (shared/correria.js)
ai.correria = correria;
ai.manual = MANUAL; // «Como faço para…?», com o DOCS.md e as opções de agora
ai.ligado = () => ferramentas.opcoes(ferramentas.c.on());
// The Gemini and the ChatGPT of the CorrerIA in the Falar too, for who chooses it (shared/voice.js)
voice.central = correria.paraFalar(usage);
ha.subscribe({ type: "subscribe_events", event_type: "mobile_app_notification_action" }, (ev) => lembrar.chegou(ev && ev.data).catch((err) => log.warn(`Lembrete: ${err.message}`)));
ha.subscribe({ type: "subscribe_events", event_type: "entity_registry_updated" }, (ev) => {
  const d = (ev && ev.data) || {};
  if (!isTodo(d.entity_id)) return;
  // Home Assistant says it before the state of the new one comes
  if (d.action === "update" && isTodo(d.old_entity_id) && d.old_entity_id !== d.entity_id) trocarIds({ [d.old_entity_id]: d.entity_id });
  clearTimeout(idsState.timer);
  idsState.timer = setTimeout(conferirIds, 1000);
  if (idsState.timer.unref) idsState.timer.unref();
});

ha.subscribe({ type: "subscribe_events", event_type: "state_changed" }, (ev) => {
  const id = ev && ev.data && ev.data.entity_id;
  if (/^person\./.test(id || "")) return lembrarPessoa(ev.data.new_state), onde(id, ev.data.new_state);
  if (/^zone\./.test(id || "")) return onde(id, ev.data.new_state);
  if (!isTodo(id)) return;
  setTodoState(id, ev.data.new_state);
  syncItemSubs();
  // Quem mexeu na lista (o usuário do Home Assistant da mudança): a conclusão de agora é dessa pessoa
  const ctx = ev.data.new_state && ev.data.new_state.context;
  const quem = ctx && ctx.user_id ? pessoaDoUsuario(ctx.user_id) : "";
  if (quem) historico.mexeuNa(id, quem);
});
setInterval(() => recados.conferir(), 60 * 1000);
for (const evento of ["resolvia_comodo", "resolvia_esquecer"]) ha.subscribe({ type: "subscribe_events", event_type: evento }, (ev) => recados.chegou(evento, ev && ev.data));

let sensorsCleaned = false;
ha.on("ready", async () => {
  acessoConferir(0);
  registryState.cache = null;
  lidas.clear();
  // A repetição de uma tarefa que o CronologIA levou com este app fechado sai já: a lista chega sem a tarefa, e ela era criada de novo
  for (const { evento, dados } of recados.esperando()) if (evento === "resolvia_esquecer") tirarRepeticoes(dados);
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
  } catch (err) {
    log.warn(`get_config falhou: ${err.message}`);
  }
  try {
    await loadStates();
    log.info(`${todoStates.size} listas de tarefas encontradas`);
    publishPresence();
    inventaria.start();
  } catch (err) {
    log.error(`Não consegui ler as listas: ${err.message}`);
  }
});

recurring.on("change", () => {
  const rules = recurring.publicRules();
  for (const w of ruleWatchers) w.session.event(w.id, { rules });
  for (const id of [...apagadas.keys()]) limparApagadas(id); // the repetition of a deleted one went: nothing brings it back
  if (JSON.stringify([repeatMap(), voltaMap()]) !== lastRepeat) publishPresence();
});
// com a pilha: só a mensagem não diz de onde veio
process.on("unhandledRejection", (err) => log.warn(`Rejeição não tratada: ${err && err.stack ? err.stack : err}`));
const server = http.createServer((req, res) => {
  const url = parseUrl(req.url);
  if (!url) return semEndereco(res);
  // the CorrerIA comes from another app (not the ingress): its key says who it is
  if (url.pathname === ROTA_CORRERIA) return ha.pedido(() => handleTools(req, res)).catch(naoFoi(res));
  if (!allowed(req, DEV)) {
    res.writeHead(403).end("Forbidden");
    return;
  }
  acesso.entrar(req, res, usuarioDe(req.headers), SEC_HEADERS, () => daTela(req, res, url)).catch(naoFoi(res));
});

ouveTelas(server, { permitido: (req) => allowed(req, DEV), acesso, usuarioDe, log, nova: (ws, req) => new Session(ws, req.headers) });
publishPresence();
setInterval(publishPresence, 15 * 60 * 1000);
// Quem abre, para os outros apps e o menu do Home Assistant; e quem deixou de administrar
acesso.publicar();
setInterval(acessoConferir, 60 * 1000);
setTimeout(buscarFeriados, (DEV && Number(process.env.RESOLVIA_FERIADOS_MS)) || 20 * 1000);
setInterval(buscarFeriados, 6 * 3600 * 1000);
setTimeout(refreshTables, 60 * 1000);
setInterval(refreshTables, 3600 * 1000); // de hora em hora, o LiveTables vê se passou uma semana
setInterval(() => taskSensors.publish().catch(() => {}), 15 * 60 * 1000); // the day turns: today's tasks become late
// O Home Assistant que reiniciou esquece os sensores; a cada 5 minutos, um sumido manda todos de novo,
// também o do Uso da IA
setInterval(() => taskSensors.check().then((voltou) => voltou && usage.enabled() && usage.publish()).catch(() => {}), (DEV && Number(process.env.RESOLVIA_SENSORES_MS)) || 5 * 60 * 1000);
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
setInterval(() => lembrar.tick().catch((err) => log.warn(`Lembretes: ${err.message}`)), ALERT_EVERY);
// O retrato do dia também sem mudança nas listas (à meia-noite as de ontem passam a atrasadas), de 15 em 15 min
setInterval(() => {
  try {
    retratoAgora();
  } catch (err) {
    log.warn(`Histórico: ${err.message}`);
  }
}, 15 * 60 * 1000).unref();

// Um minuto depois de abrir e a cada hora, o backup da semana e os apagados que fizeram 30 dias
const deHoraEmHora = () => {
  backupSozinho();
  guardados.limpa();
};
const BACKUP_MS = DEV ? Number(process.env.RESOLVIA_BACKUP_MS || 0) : 0; // nos testes: a primeira vez e cada uma das outras
setTimeout(deHoraEmHora, BACKUP_MS || 60 * 1000).unref();
setInterval(deHoraEmHora, BACKUP_MS || 60 * 60 * 1000).unref();
// A cópia do dia do banco (resolvia-copia.db), ao abrir e a cada hora (ela sai quando a de antes fez um dia)
store.copiaDoDia();
setInterval(() => store.copiaDoDia(), 3600000).unref();

// A .zip of hundreds of MB over a slow connection takes more than the 5 minutes of Node
server.requestTimeout = 60 * 60 * 1000;
server.listen(PORT, () => log.info(`ResolvIA ${VERSION} ouvindo na porta ${PORT}${DEV ? " (modo dev)" : ""}`));
ha.start();
recurring.start();
encerraCom(server, () => store.flush(), () => ages.flush(), () => historico.flush(), () => recurring.stop(), () => ha.stop());
