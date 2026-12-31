// CronologIA app server.
// - Serves the agenda UI through Home Assistant ingress.
// - Relays ONLY calendar commands (calendar.* entities) from the UI to Home
//   Assistant, with the Supervisor token.
// - Keeps how each calendar looks (name, color, hidden) in /data.
// - Finds events in pasted messages and photos with the AI configured in
//   Home Assistant, and exports calendars as .ics.
// - Models (remédio, conta, rotina, manutenção): doses taken, chores done,
//   phone alerts for doses, sensors, and the bills of the GerencIA app.
import "./receive.js";
import http from "node:http";
import { withMemories } from "./ai/ai.js";
import * as aiMemory from "./shared/ai-memory.js";
import { RouteList } from "./services/leave-notice.js";
import { CleaningList } from "./services/cleaner.js";
import { ROUTE as FERRAMENTAS_ROTA } from "./shared/correria.js";
import { MANUAL } from "./ai/manual.js";
import { guideNumbers } from "./services/cleaner-rules.js";
// the version is written only in config.yaml (copied into the image next to this file)
import { VERSION } from "./helpers/version.js";
import { doesNotOpen } from "./services/per-person.js";
import { allowed, endsWithIt, log, parseUrl, SEC_HEADERS, noAddress } from "./shared/http.js";
import { holidayRules } from "./shared/holidays.js";
import { allergensForScreen } from "./services/allergies.js";
import { listenScreens } from "./shared/session.js";
import {
  DEV, PORT, TOKEN, SHARE_DIR, store, resolviaOn, MEMORY_FILE, ha, access, accountOf, noHA, request, voice, usage, ai, calStates,
  homeWatchers, sendHome, files, holidaysApi, holidaysOn, tables, tableTitles, vaccinesOn,
} from "./services/context.js";
import {
  gerencia, odisseia, nights, purchases, allItems, home, mirror, fetchHolidays, refreshTables, correria, awayCal, deleted, tools, flights, football,
} from "./services/wiring.js";
import { screenPath, publishPresence } from "./integrations/presence.js";
import {
  registryState, isCal, isTodo, setCalState, loadStates, replaceLists, checkLists, listsState, registry, readNearby,
} from "./services/calendars.js";
import { messagesLeft, remember, nextSensor } from "./services/alerts.js";
import { featuresNow, newNow, correriaFile, publishCorreria } from "./integrations/correria-file.js";
import { house } from "./services/swap-data.js";
import { autoBackup } from "./services/copies.js";
import { pushPrefs } from "./services/options.js";
import { Session } from "./routes/session.js";
import { outsidePages } from "./services/outside-pages.js";
import { findKey } from "./services/attachments.js";
import { closeHistory } from "./services/month-history.js";
import { handleTools } from "./routes/tools.js";
import { didNotGo, fromScreen } from "./routes/http.js";
import { HouseChoices } from "./integrations/house-choices.js";
import { setCountry } from "./shared/phone-codes.js";
if (!TOKEN) log.error("Sem SUPERVISOR_TOKEN. O homeassistant_api está ligado no CronologIA?");
// Numa instalação nova, o aviso no celular começa desligado; uma casa que já usava (com o arquivo) fica como estava (e a que não abriu: sem saber o
// que já foi tomado, o aviso tocaria à toa até alguém restaurar) (de_antes: a casa nova olha se os calendários já tinham eventos do app: calendar-index.js,
// fromEarlier)
if (store.nova || store.arquivo.naoAbriu) store.setApp({ alerts: { meds: false, late: 30, caregivers: [] }, ...(store.nova ? { de_antes: "ver", cal_perguntado: true } : {}) });
store.trimVersions(); // Versões anteriores: the 3 newest automatic and the 3 newest of before (older installs kept up to 60)
withMemories(() => aiMemory.memoriaText(MEMORY_FILE));
// dev only (tests written before 1.16.0): start with both on
if (DEV && process.env.CRONOLOGIA_DEV_INTEGRATIONS === "1" && store.data.app.resolvia_on == null && store.data.app.gerencia_on == null) store.setApp({ resolvia_on: true, gerencia_on: true });
const checkAccess = (each) => access.conferir(each).catch((err) => log.warn(`Quem abre: ${err.message}`));
ha.on("ready", () => checkAccess(0));
// Marca o erro que veio do Home Assistant (em inglês), para o dizer trocar; o ha.js é igual nos apps
const uncooked = ha._raw.bind(ha);
ha._raw = (msg, timeout) => {
  const r = uncooked(msg, timeout);
  return { ...r, promise: r.promise.catch((err) => { err.doHA = true; throw err; }) };
};
const writes = (m) => /^calendar\/event\/(create|update|delete)$/.test(m.type) || (m.type === "call_service" && !m.return_response);
const doSend = ha.send.bind(ha);
ha.send = async (msg, limit) => {
  const out = await (!ha.ready && (noHA.getStore() || {}).aberto && writes(msg) ? ha.sendNow(msg, limit) : doSend(msg, limit));
  home.longe.mandou(msg); // a manutenção que foi para daqui a 3 anos segue na lista (data/far-events.js)
  return out;
};
/** De minuto em minuto: quem abre outro app mudou lá, e a tela aberta aqui acompanha. */
const whoSees = () => {
  for (const w of homeWatchers) if (home.index && String(w.nao) !== String(doesNotOpen(SHARE_DIR, w.session.user.id))) sendHome(w, home.index);
};
store.anexos = files;
home.mirror = mirror;
home.recados = messagesLeft;
setInterval(() => messagesLeft.conferir(), 60 * 1000);
home.noites = nights;
home.compras = purchases;
home.sair.rotas = new RouteList({ shareDir: SHARE_DIR, log, prazo: 15000 });
home.escolhas = new HouseChoices(SHARE_DIR);
home.diarista.limpeza = new CleaningList({ shareDir: SHARE_DIR, log });
home.preparos.ligado = () => resolviaOn() && store.data.app.preparar_on === true;
holidaysApi.carregar();
home.feriados = () => (holidaysOn() ? holidaysApi.toScreen() : {});
home.namesTables = () => ({ regions: tables.data("weather-regions"), services: tables.data("calendar-services") }); // a tela usa os mesmos nomes
home.vaccineCalendar = () => (vaccinesOn() ? tables.data("vaccines") : null);
home.tables = () => tables.list(tableTitles());
home.pages = outsidePages;
home.allergens = allergensForScreen;
home.holidayRules = () => (holidaysOn() ? holidayRules() : null);
// The Claude and the Gemini of the CorrerIA in the AI selects, with this option on (shared/correria.js)
ai.correria = correria;
// The Gemini and the ChatGPT of the CorrerIA in the Falar too, for who chooses it (shared/voice.js)
voice.central = correria.toSpeak(usage);
home.correria = () => correria.state();
// Avisos: the phones picked before 1.54.0 became people (the screens get the new prefs)
home.onPrefs = () => pushPrefs();
ha.subscribe({ type: "subscribe_events", event_type: "entity_registry_updated" }, (ev) => {
  const { action, entity_id: id, old_entity_id: before } = (ev && ev.data) || {};
  if (action === "update" && before && before !== id) for (const x of [home.aparelhos, home.medidas, nights]) x.trocou(before, id);
  if (!isTodo(id)) return;
  // (o Home Assistant avisa antes de o estado da nova chegar)
  if (action === "update" && isTodo(before) && before !== id) replaceLists({ [before]: id });
  clearTimeout(listsState.look);
  listsState.look = setTimeout(checkLists, 1000);
});

ha.subscribe({ type: "subscribe_events", event_type: "state_changed" }, (ev) => {
  const id = ev && ev.data && ev.data.entity_id;
  if (isTodo(id)) return allItems.setState(id, ev.data.new_state);
  home.aparelhos.estado(id, ev.data.new_state);
  nights.estado(id, ev.data.new_state);
  home.medidas.estado(id, ev.data.new_state);
  if (!isCal(id)) return;
  // A new calendar (or one removed) changes the groups too.
  const newItem = !calStates.has(id);
  if (newItem || !ev.data.new_state) registryState.cache = null;
  setCalState(id, ev.data.new_state);
  // O que acabou de chegar já tem os remédios e as rotinas procurados (antes, só na volta de 6 em 6 horas)
  if (newItem && ev.data.new_state) {
    clearTimeout(listsState.search);
    listsState.search = setTimeout(() => home.discover().catch(() => {}), 3000);
  }
});

let sensorsCleaned = false;
ha.on("ready", async () => {
  registryState.cache = null;
  // Sensores no Home Assistant off (the default): the ones left by an older version go away, once
  if (!sensorsCleaned && store.data.app.sensors_on !== true) {
    sensorsCleaned = true;
    home.removeSensors().catch(() => {});
    usage.remove().catch(() => {});
  } else if (!sensorsCleaned && !usage.enabled()) {
    sensorsCleaned = true;
    usage.remove().catch(() => {});
    nextSensor.remove().catch(() => {});
  }
  try {
    const config = await ha.send({ type: "get_config" });
    home.posicao = config && Number.isFinite(config.latitude) && Number.isFinite(config.longitude) ? { lat: config.latitude, lon: config.longitude } : null;
    if (config && config.time_zone && process.env.TZ !== config.time_zone) {
      process.env.TZ = config.time_zone;
      log.info(`Fuso horário: ${config.time_zone}`);
    }
    setCountry(config && config.country); // o código do telefone da diarista
  } catch (err) {
    log.warn(`get_config falhou: ${err.message}`);
  }
  try {
    await loadStates();
    log.info(`${calStates.size} calendários encontrados`);
    checkLists();
    home.trocas.finish(true); // A mudança que ele deixou no meio
    // The groups of the calendars, for the colors of the people (share/cronologia/integracao.json, pessoas)
    registry()
      .then(() => nights.ler())
      .catch(() => {});
    nextSensor.schedule();
    home.discover().catch((err) => log.warn(`Procurando modelos: ${err.message}`));
  } catch (err) {
    log.error(`Não consegui ler os calendários: ${err.message}`);
  }
});
// A troca e o Adicionar esperam a resposta por mais tempo que a pessoa: um calendário lento não cria em dobro
Object.assign(home.trocas, {
  casa: () => ({ ...house(), perto: readNearby, mandar: (msg) => ha.send(msg, 5 * 60000) }),
  anexos: files,
  espera: Number(process.env.CRONOLOGIA_ESPERA_MS) || 30000, // o env: só nos testes
});
ai.manual = MANUAL; // «Como faço para…?», com o DOCS.md e as opções de agora
ai.numbers = guideNumbers;
ai.ligado = () => tools._opcoes();
ha.subscribe({ type: "subscribe_events", event_type: "mobile_app_notification_action" }, (ev) => remember.chegou(ev && ev.data).catch((err) => log.warn(`Lembrete: ${err.message}`)));
setInterval(() => remember.tick().catch((err) => log.warn(`Lembretes: ${err.message}`)), 60 * 1000);
setInterval(() => nextSensor.publish().catch(() => {}), 5 * 60000);
// O Home Assistant que reiniciou esquece os sensores; a cada 5
// minutos, o de remédios sumido manda todos de novo, também o próximo compromisso e o do Uso da IA
setInterval(() => {
  home
    .checkSensors()
    .then((cameBack) => {
      if (!cameBack) return;
      nextSensor.last = "";
      nextSensor.publish().catch(() => {});
      if (usage.enabled()) usage.publish().catch(() => {});
    })
    .catch(() => {});
}, (DEV && Number(process.env.CRONOLOGIA_SENSORES_MS)) || 5 * 60000);
// com a pilha: só a mensagem não diz de onde veio
process.on("unhandledRejection", (err) => log.warn(`Rejeição não tratada: ${err && err.stack ? err.stack : err}`));

home.agenda.achar = home.sair.achar = findKey;
home.como.achar = findKey;
const server = http.createServer((req, res) => {
  // the CorrerIA reaches this app through the network of the apps, with its key (not through ingress)
  if (req.url && req.url.split("?")[0] === FERRAMENTAS_ROTA) return request(() => handleTools(req, res)).catch(didNotGo(res));
  if (!allowed(req, DEV)) {
    res.writeHead(403).end("Forbidden");
    return;
  }
  const url = parseUrl(req.url);
  if (!url) return noAddress(res);
  access.entrar(req, res, accountOf(req.headers), SEC_HEADERS, () => fromScreen(req, res, url)).catch(didNotGo(res));
});

listenScreens(server, { permitido: (req) => allowed(req, DEV), acesso: access, usuarioDe: accountOf, log, nova: (ws, req) => new Session(ws, req.headers) });
publishPresence();
setInterval(publishPresence, 30 * 1000);
// Quem abre, para os outros apps e o menu do Home Assistant; quem deixou de administrar, e quem abre os outros
access.publish();
setInterval(() => (checkAccess(), whoSees()), (DEV && Number(process.env.CRONOLOGIA_ACESSO_MS)) || 60 * 1000); // o env: só nos testes
// CorrerIA: the file of this start (the address may change after a restart); removed while off
publishCorreria();
correriaFile.last = JSON.stringify([screenPath, newNow(), featuresNow()]);
setInterval(() => correria.ensure(), 60 * 1000);
// Modo férias: a routine made during the days away, a restart, the end of the vacation (every 30 min; first once
// the events have been read)
setTimeout(() => awayCal.sync(), 90 * 1000);
setInterval(() => awayCal.sync(), 30 * 60 * 1000);
home.football = tools.football = football;
setTimeout(() => football.tick(), 10 * 1000);
setInterval(() => football.tick(), 60 * 1000);
tools.voos = flights;
home.sair.voos = () => flights.listItems();
setTimeout(() => flights.refreshAll({ soAtivos: true }).catch(() => {}), 120 * 1000);
setInterval(() => flights.refreshAll({ soAtivos: true }).catch(() => {}), 15 * 60 * 1000);
setTimeout(fetchHolidays, Number(process.env.CRONOLOGIA_FERIADOS_MS) || 20 * 1000); // o env: só nos testes
setInterval(fetchHolidays, 6 * 3600 * 1000);
setTimeout(refreshTables, Number(process.env.CRONOLOGIA_TABELAS_MS) || 60 * 1000); // o env: só nos testes
setInterval(refreshTables, 3600 * 1000);
setTimeout(closeHistory, Number(process.env.CRONOLOGIA_HISTORICO_MS) || 30 * 1000); // o env: só nos testes
setInterval(closeHistory, 3600 * 1000);
// Criar backup sozinho, um minuto depois de abrir e de hora em hora (o env: só nos testes, a primeira vez e as outras)
const BACKUP_MS = DEV ? Number(process.env.CRONOLOGIA_BACKUP_MS) || 0 : 0;
setTimeout(autoBackup, BACKUP_MS || 60 * 1000);
setInterval(autoBackup, BACKUP_MS || 3600 * 1000);

// Os Apagados que fizeram 30 dias saem
deleted.limpa();
setInterval(() => deleted.limpa(), 3600 * 1000);

// A cópia do dia do banco (cronologia-copia.db), ao abrir e a cada hora (ela sai quando a de antes fez um dia)
store.dailyBackup();
setInterval(() => store.dailyBackup(), 3600 * 1000);

server.listen(PORT, () => log.info(`CronologIA ${VERSION} ouvindo na porta ${PORT}${DEV ? " (modo dev)" : ""}`));
home.start();
mirror.start();
gerencia.start(() => homeWatchers.size > 0);
odisseia.start();
ha.start();
endsWithIt(server, () => store.flush(), () => ha.stop());
