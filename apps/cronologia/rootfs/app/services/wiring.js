// As peças que se falam: a casa (o que há para fazer hoje), os outros apps, as férias, os voos, as ferramentas do CorrerIA.
// (Fora do context.js, que abre primeiro e não conhece nenhuma delas.)
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { Home } from "./home.js";
import { Flights } from "../integrations/flights.js";
import { AwayCal } from "../integrations/away-calendar.js";
import { Gerencia } from "../integrations/gerencia.js";
import { Odisseia } from "../integrations/odisseia.js";
import { Football } from "../integrations/football.js";
import { SleepNights } from "../integrations/sleep.js";
import { Shopping } from "../integrations/shopping-list.js";
import { TodoLists } from "../integrations/todos.js";
import { Mirror } from "../integrations/mirror.js";
import { Deleted } from "../data/deleted.js";
import { oldBackups } from "../data/old-copies.js";
import { Correria } from "../shared/correria.js";
import { Tools } from "../ai/tools.js";
import { VERSION } from "../helpers/version.js";
import { log } from "../shared/http.js";
import { screenPath, publishPresence } from "../integrations/presence.js";
import { regKnown, registry, fetchEvents, readNearby, createEvent, changeEvent, nameOfCal } from "./calendars.js";
import { sweep, scanAttachments } from "./attachments.js";
import { featuresNow, newNow, correriaSync } from "../integrations/correria-file.js";
import { bringBack, noCopies } from "./swap-data.js";
import { makeBackup } from "./copies.js";
import { applyApp, pushPrefs } from "./options.js";
import { rememberFor, nextSensor } from "./alerts.js";
import { indicatorsNow } from "./month-history.js";
import {
  PORT, HA_REST, TOKEN, DATA_DIR, SHARE_DIR, store, resolviaOn, gerenciaOn, correriaOn, odisseiaOn, ha, say, ai, calStates, homeWatchers,
  sendHome, sheets, files, holidaysApi, holidaysOn, tables,
} from "./context.js";

const pushHome = (index) => {
  for (const w of homeWatchers) sendHome(w, index);
  publishPresence(); // people or scoreboard may have changed (writes only on a change)
  correriaSync(); // The lists of tasks (the Tarefa of the novos) may have changed
  mirror.schedule();
  nextSensor.schedule(); // a calendar or a Feito changed: the next appointment may be another
  clearTimeout(sweep.timer); // Os anexos de um item apagado fora daqui (ou recriado pelo Google)
  sweep.timer = setTimeout(scanAttachments, 3000);
};
export const gerencia = new Gerencia({ shareDir: SHARE_DIR, log, onChange: () => home.changed(), enabled: gerenciaOn });
export const odisseia = new Odisseia({ shareDir: SHARE_DIR, log, onChange: () => home.changed(), enabled: odisseiaOn });
// Integrações › Futebol: os jogos do time na agenda (desligado de início)
export const football = new Football({ dir: DATA_DIR, log, onChange: () => home.changed(), settings: () => ({ on: store.data.app.football_on === true, team: store.data.app.football_team || null }) });
// Integrações › Sono: a noite de cada pessoa no Agora (desligado de início), dos sensores escolhidos
export const nights = new SleepNights({
  ha,
  log,
  onChange: () => home.changed(),
  enabled: () => store.data.app.sono_on === true,
  escolhas: () => store.data.app.sono_sensores,
  antes: () => store.data.app.sono_de,
  guardar: (sono_sensores) => (store.setApp({ sono_sensores }), home.onPrefs && home.onPrefs()),
});
// A lista de compras do EconomIA, para o Pôr na lista do remédio que está acabando
export const purchases = new Shopping({ shareDir: SHARE_DIR, log, onChange: () => home.changed() });
export const allItems = new TodoLists({ ha, log, onChange: () => (home.changed(), mirror.schedule()), readApp: () => JSON.parse(fs.readFileSync(path.join(SHARE_DIR, "resolvia", "integracao.json"), "utf8")) });
export const home = new Home({ ha, store, log, rest: HA_REST, token: TOKEN, calState: () => calStates, calReg: () => regKnown, gerencia, odisseia, todos: allItems, onChange: pushHome, pausaLonge: Number(process.env.CRONOLOGIA_LONGE_MS) || undefined }); // o env: só nos testes
// Levar para o ResolvIA: maintenance and routines as tasks in a to-do list
export const mirror = new Mirror({ ha, store, todos: allItems, home, log, onChange: () => home.changed(), enabled: resolviaOn, scored: () => home.scoreboardInfo().ativo });
export const fetchHolidays = () =>
  !holidaysOn() ? Promise.resolve() : holidaysApi
    .atualizar()
    .then((newOnes) => newOnes.length && home.changed())
    .catch((err) => log.warn(`Feriados: ${err.message}`));
/** As tabelas que mudam por fora, uma vez por dia. Em toda casa: o passo a passo do Outlook e os erros da IA usam uma, e não têm linha no cartão. */
export const refreshTables = () =>
  tables
    .refresh()
    .then(({ changed }) => changed.length && home.changed())
    .catch((err) => log.warn(`Tabelas: ${err.message}`));
// CorrerIA: share/cronologia/correria.json and the key of /api/integracao/ferramentas; the screen shows the last use
export const correria = new Correria({
  about: { app: "cronologia", nome: "CronologIA", assunto: "agenda da família: compromissos, rotinas da casa, remédios, contas, manutenção e recompensas" },
  dir: path.join(SHARE_DIR, "cronologia"), dataDir: DATA_DIR, port: PORT, version: VERSION, log, enabled: correriaOn,
  url: process.env.CRONOLOGIA_URL_INTERNA || "", onUse: () => home.changed(),
  // The address of the screen (none before it was first opened) and what the + of
  // this app creates (tipo, nome, ic), which the CorrerIA opens in its own window: <tela>/?novo=<tipo>&janela=1
  extra: () => ({ tela: screenPath || undefined, novos: newNow(), recursos: featuresNow() }),
});
// Modo férias nos calendários que avisam no celular (Google…): the routines out of the days away, back on the day back
export const awayCal = new AwayCal({
  ha,
  store,
  log,
  tracked: () => home.tracked,
  features: (cal) => home.features(cal),
  platform: async (cal) => ((await registry()).entities[cal] || {}).platform || null,
  refresh: (cal) => home.refreshCalendar(cal),
  refeito: (cal, uid, ev) => home.como.refeito(cal, uid, ev),
  ler: (cal, days) => readNearby(cal, days),
});
home.sobras = (now) => awayCal.sobras(new Date(now)); // no índice: o que ficou em dois dias
// Dados › Apagados: o que a tela, o Selecionar e o CorrerIA apagam (pelo changeEvent)
export const deleted = (home.trocas.apagados = new Deleted({ dir: DATA_DIR, banco: store.banco, log, home, arquivos: files, nome: nameOfCal, dizer: say, options: () => store.data.app }));

// The tools of the CorrerIA (ai/tools.js): the same functions as the screen's commands
export const tools = new Tools({
  indicadores: indicatorsNow,
  arquivos: files,
  voos: null,
  store,
  home,
  gerencia,
  gerenciaOn,
  calStates: () => calStates,
  fetchEvents,
  createEvent,
  updateEvent: (cal, uid, ev, opts) => changeEvent("calendar/event/update", cal, uid, ev, opts),
  // Cronologia_ferias: o Agora, os sensores e os calendários que avisam no celular mudam na hora, como pela tela
  awaySync: () => {
    home.rebuild();
    awayCal.sync();
  },
  // As opções pela IA, com tudo o que a tela põe para andar; e o Backup na pasta share
  setApp: (p) => applyApp(p),
  backup: () => makeBackup(),
  prefsChanged: () => pushPrefs(), // Cronologia_mudar_calendario: as telas abertas veem na hora
  deleteEvent: (cal, uid, opts) => changeEvent("calendar/event/delete", cal, uid, null, opts),
  apagados: () => deleted.lista(),
  lembrar: (key, person, src) => rememberFor(key, person, src),
  trazerDeVolta: bringBack,
  copias: () => oldBackups(home),
  tirarCopias: noCopies,
  acharFolha: (v) => sheets.acha(v), // A folha do MemorIA, pelo título ou pelo id
  log,
  // The reading of a photo or a PDF by the AI of this app (the Leitura por IA of the screen), for cronologia_ler_arquivo
  ler: async ({ text, images }) => {
    if (store.data.app.ai_off) throw new Error("a IA está desligada no CronologIA (Mais › Configurações › Integrações › Usar IA).");
    return ai.extract({ text, images, kind: "arquivo" }); // Uso da IA: Ler arquivo pelo CorrerIA
  },
});
export const flights = new Flights({ dir: DATA_DIR, banco: store.banco, log, notify: (t, m, tag) => home.notifyFlight(t, m, tag) });
