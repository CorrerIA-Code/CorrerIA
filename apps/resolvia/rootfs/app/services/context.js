// As peças do servidor, uma vez só: onde ele roda, os dados, o Home Assistant, as opções que os assuntos perguntam e quem
// acompanha o quê.
import { default as path } from "node:path";
import { fileURLToPath } from "node:url";
import { HomeAssistant } from "../integrations/error-phrase.js";
import { Store } from "../data/store.js";
import { HolidaysApi } from "../shared/holidays-api.js";
import { checkHolidays, holidayRules, useHolidays } from "../shared/holidays.js";
import { checkConsumerLaw, useConsumerLaw } from "./consumer-law.js";
import { LiveTables } from "../shared/live-tables.js";
import { TABLE as API_VERSIONS, checkApiVersions, useApiVersions } from "../shared/api-versions.js";
import { addresses as domainsOf } from "../shared/key-domains.js";
import { checkAddresses } from "../shared/table-addresses.js";
import { TABLE as AI_ERRORS, checkTable as checkAiErrors, useTable as useAiErrors } from "../shared/ai-errors.js";
import { AI } from "../ai/ai.js";
import { AiUsage } from "../shared/usage.js";
import { Ages } from "../data/ages.js";
import { History } from "../data/history.js";
import { Stored } from "../data/deleted.js";
import { Sheets } from "../shared/how-to-pages.js";
import { Once } from "./only-once.js";
import { Scoreboard } from "../integrations/scoreboard.js";
import { Gerencia } from "../integrations/gerencia.js";
import { Voice } from "../shared/voice.js";
import { Backups } from "../data/data.js";
import { refusal } from "../shared/admin-only.js";
import { Access } from "../shared/access.js";
import { Notebook } from "../integrations/notebook.js";
import { Correria, storedScreen } from "../shared/correria.js";
import { VERSION } from "../helpers/version.js";
import { log } from "../shared/http.js";
import { TABLE as PHONES, checkPhoneCodes, houseDial, usePhoneCodes } from "../shared/phone-codes.js";
import { SENSOR_LIMITS, checkSensorLimits } from "../shared/sensor-lists.js";

export const DEV = process.env.RESOLVIA_DEV === "1";
export const PORT = Number(process.env.PORT || 8099);
const HA_URL = process.env.HA_WS_URL || "ws://supervisor/core/websocket";
export const TOKEN = process.env.SUPERVISOR_TOKEN || process.env.HA_TOKEN || "";
export const DATA_DIR = process.env.DATA_DIR || "/data";
const MEDIA_DIR = process.env.MEDIA_DIR || "/media";
export const SHARE_DIR = process.env.SHARE_DIR || "/share";

export const store = new Store(DATA_DIR, log);
// The photos of the tasks (taken or chosen in the item sheet), one JPEG each: also a PNG or a PDF, up to 15 MB each, in the same folder and on the
// same map (data.photos); the name the file had and when it came, in data.anexos
export const PHOTO_DIR = path.join(DATA_DIR, "fotos");
export const ATTACHMENT_KIND = { jpg: "image/jpeg", png: "image/png", pdf: "application/pdf" };
// Mandar ao Gemini Notebook (integrations/notebook.js): a cópia do anexo na pasta de entrada do share, para o CorrerIA
export const notebook = new Notebook({ shareRoot: SHARE_DIR, appDir: path.join(SHARE_DIR, "resolvia"), dataDir: DATA_DIR, log });
export const stored = new Stored(store.banco, log, { options: () => store.prefs.app }); // Dados › Apagados
export const requests = new Once(); // Um item mandado de novo pela fila de quem estava sem conexão
export const ha = new HomeAssistant(HA_URL, TOKEN, log);
export const todoStates = new Map();
export const appDueIds = new Set();
export const appDescIds = new Set();
export const deletedRows = new Map(); // entity_id -> Map(uid -> task key): the tasks the app deleted, until clearDeleted sees them gone
export const rawStates = new Map(); // entity_id -> the state of Home Assistant
export const rawItems = new Map(); // entity_id -> the items of Home Assistant (without the deadlines of the app)
export const itemWatchers = new Set(); // {session, id, entity}: the screens following the items of a list
/** The open screens read again what the app keeps (the settings, points, rooms, who does it, photos). */
export function notifyData(ev) {
  for (const w of dataWatchers) w.session.event(w.id, ev);
}
/** Mais > Configurações > Opções > Repetição: the automatic repetition is on (unset: on when there are rules, so nothing stops after an update). */
export const repeatOn = () => {
  const v = store.prefs.app.repeat_on;
  return v === undefined ? Object.keys(store.rules || {}).length > 0 : v === true;
};
// Os feriados nacionais da BrasilAPI, um pedido por ano, em /data/feriados.json; sem ela, a conta do shared/holidays.js
export const holidaysApi = new HolidaysApi({ dir: DATA_DIR, log, app: "ResolvIA", address: () => process.env.BRASILAPI_URL || tables.data(ADDRESSES).brasilapi });
// A BrasilAPI só com o Controlar prazos, a repetição ligada e alguma repetição em Somente dias úteis; sem isso, nenhum pedido (a tela e o prazo usam
// a conta do shared/holidays.js)
const needsHolidays = () => store.prefs.app.due_off !== true && repeatOn() && Object.values(store.rules || {}).some((r) => r && r.uteis === true);
export const fetchHolidays = () => (needsHolidays() ? holidaysApi.atualizar().catch((err) => log.warn(`Feriados: ${err.message}`)) : Promise.resolve());
// As datas de quando a BrasilAPI não responde e o prazo da lei para reclamar de um serviço (shared/live-tables.js): a que veio com o módulo ou a mais nova do GitHub, uma vez por dia
const ADDRESSES = "service-addresses";
export const tables = new LiveTables({
  valid: { holidays: checkHolidays, "consumer-law": checkConsumerLaw, [PHONES]: checkPhoneCodes, [AI_ERRORS]: checkAiErrors, [SENSOR_LIMITS]: checkSensorLimits, [API_VERSIONS]: checkApiVersions(["brasilapi_holidays"]), [ADDRESSES]: (data) => checkAddresses(data, domainsOf("brasilapi")) },
  bundled: fileURLToPath(new URL("../tables/", import.meta.url)),
  saved: path.join(DATA_DIR, "tabelas"),
  log,
  changed: () => useTables(),
});
function useTables() {
  useHolidays(tables.data("holidays"));
  useConsumerLaw(tables.data("consumer-law"));
  useAiErrors(tables.data(AI_ERRORS));
  useApiVersions(tables.data(API_VERSIONS));
  usePhoneCodes(tables.data(PHONES));
}
useTables();
export const TABLE_TITLES = { holidays: "Feriados nacionais", "consumer-law": "Prazos do Código do Consumidor" };
const IN_USE = { holidays: () => needsHolidays(), "consumer-law": () => repairsAreOn() };
const tablesInUse = () => Object.fromEntries(Object.entries(TABLE_TITLES).filter(([name]) => IN_USE[name]()));
/** Uma vez por dia, com alguma em uso, com Usar IA ligado (as palavras dos erros da IA) ou com os sensores (o tamanho das listas): essas não têm linha no cartão. */
export const refreshTables = () => (Object.keys(tablesInUse()).length || store.prefs.app.ai_off !== true || store.prefs.app.sensors_on === true ? tables.refresh() : Promise.resolve());
/** O que a tela recebe: o cartão Tabelas, só com o que usa alguma ligado, e as datas e o prazo com que ela faz a mesma conta. */
export const tablesForScreen = () => ({ tables: tables.list(tablesInUse()), holidayRules: holidayRules(), consumerLaw: tables.data("consumer-law"), dial: houseDial() });
// O retrato de cada dia e cada conclusão (quando, quem, no prazo), no banco (data/history.js), para os gráficos de tendência
export const historyLog = new History({ banco: store.banco, log, options: () => store.prefs.app });
const FREE = DEV && process.env.RESOLVIA_LIVRE; // nos testes: os bytes livres na pasta share
export const backups = new Backups({ dir: path.join(SHARE_DIR, "resolvia"), options: () => store.prefs.app, ...(FREE ? { livre: () => Number(FREE) } : {}) });
export const scoreboard = new Scoreboard({ shareDir: SHARE_DIR });
// Cômodos do InventarIA (Mais › Configurações › Integrações; off by default): a room for each task
export const roomsOn = () => store.prefs.app.rooms_on === true;
// … and the equipment (Mais › Configurações › Integrações › InventarIA › Usar equipamentos; off by default): an item for each task
export const equipsOn = () => store.prefs.app.equips_on === true;
// InventarIA › Usar bens (on unless turned off): the area Bens of the InventarIA, when it has one 2.80.0: desligado de início; quem liga é a chave
// Usar bens
export const assetsOn = () => store.prefs.app.bens_on === true;
// O Usar bens vale sozinho, sem o Usar equipamentos: um bem é um item da área Bens, ligado à tarefa como um equipamento (itemsOn: os itens de uma
// tarefa valem; só com o Usar bens, os itens são só os bens)
export const itemsOn = () => equipsOn() || assetsOn();
// Opções › Exibição › De quem é (off unless turned on): off, every list is everyone's (what was chosen is kept)
export const ownersOn = () => store.prefs.app.owners_on === true;
export const ownerOf = (prefs) => (ownersOn() && prefs && prefs.owner) || "";
// Quem consertou. O gasto vai para o GerencIA só quando a pessoa pede na janela
export const gerencia = new Gerencia({ shareDir: SHARE_DIR, log });
export const isTimeOn = () => store.prefs.app.tempo_on === true;
export const splitOnMark = () => store.prefs.app.dividir_on === true;
export const sheetsOn = () => store.prefs.app.folhas_on === true; // Integrações › MemorIA › Como se faz
export const sheets = new Sheets({ shareRoot: SHARE_DIR, app: "ResolvIA", log });
// Quem abre o ResolvIA, conferido em cada pedido da tela e na ligação /ws. Nasce para a casa toda
export const access = new Access({ nome: "ResolvIA", dados: DATA_DIR, share: SHARE_DIR, app: "resolvia", dev: DEV, ws: (msg) => ha.sendNow(msg, 8000), maquina: process.env.RESOLVIA_HOST || undefined });
export const repairsAreOn = () => store.prefs.app.consertos_on === true && store.prefs.app.ext_off !== true;
export const repairsScreen = () => ({ consertos: store.consertos, gerencia: !!gerencia.info() });
export const HA_REST = process.env.HA_REST_URL || "http://supervisor/core/api";
// Falar: the speech-to-text of Home Assistant (Assist)
export const voice = new Voice({ ha, rest: HA_REST, token: TOKEN, log, pick: () => store.prefs.app.voice_engine || "" });
export const usage = new AiUsage({ dir: DATA_DIR, options: () => store.prefs.app, sensor: "sensor.resolvia_ia_hoje", label: "ResolvIA", rest: HA_REST, token: TOKEN, log, enabled: () => store.prefs.app.sensors_on === true && !store.prefs.app.ai_off, banco: store.banco });
export const ai = new AI({ ha, log, mediaDir: MEDIA_DIR, selected: () => store.prefs.app.ai_entity || "", selectedPhotos: () => store.prefs.app.ai_photos || "", usage, external: () => store.prefs.app.ext_off !== true });

// Mais › Configurações › Integrações › CorrerIA (off by default; it does not need Usar IA): the WhatsApp, the Claude and
// the Gemini read and change the lists through the tools (ai/tools.js), with the key of share/resolvia/correria.json
export const correriaOn = () => store.prefs.app.correria_on === true;
/** O recursos do correria.json: cada recurso do app e se está ligado. */
// Anexos (sem opção para desligar: sempre)
const enabledFeatures = () => ({ prazos: store.prefs.app.due_off !== true, pontos: store.prefs.app.points_on === true, responsaveis: store.prefs.app.owners_on === true, externos: store.prefs.app.ext_off !== true, ia: store.prefs.app.ai_off !== true, anexos: true });
// as lembranças da casa (do CorrerIA) vão para a IA daqui, só com a opção CorrerIA ligada
// 1 memória só, da casa, de todos os apps da família: na pasta share do Home Assistant, fora da pasta de cada app
export const MEMORY_FILE = process.env.MEMORIA_IA_ARQ || path.join(SHARE_DIR, "familia", "memoria_ia.json");
// O Adicionar do CorrerIA: o correria.json diz a tela do app no navegador (tela: o X-Ingress-Path, guardado em /data/tela.txt; sem ela ainda, o app
// nunca foi aberto, fica de fora) e o que o + daqui cria pela janela de cadastro (novos, na ordem do +): o Item, que não depende de opção nenhuma. O
// CorrerIA abre <tela>/?novo=item&janela=1 (window-only.js).
export const SCREEN_PATH = path.join(DATA_DIR, "tela.txt");
// A Lista (a janela Nova lista), só com o acesso ao Home Assistant que a cria.
const NEW_ONES = [{ tipo: "item", nome: "Tarefa", ic: "list-checks" }, ...(TOKEN ? [{ tipo: "lista", nome: "Lista", ic: "list-plus" }] : [])];
export const correria = new Correria({
  about: { app: "resolvia", nome: "ResolvIA", assunto: "listas de tarefas da casa: o que fazer, prazos, compras, repetição e pontos" },
  dir: path.join(SHARE_DIR, "resolvia"), dataDir: DATA_DIR, port: PORT, version: VERSION, log, enabled: correriaOn,
  url: process.env.RESOLVIA_URL_INTERNA || "",
  // O que está ligado (config/recursos.md, o contrato da família): prazos = Controlar prazos, pontos = Usar recompensas, responsaveis = De quem é,
  // externos = Serviços externos, ia = Usar IA
  extra: () => ({ tela: storedScreen(SCREEN_PATH) || undefined, novos: NEW_ONES, recursos: enabledFeatures() }),
});
/** The user of Home Assistant of a request: the header the ingress puts (RESOLVIA_DEV_USER_ID: test hook, dev mode only). */
export const accountOf = (headers) => headers["x-remote-user-id"] || (DEV && process.env.RESOLVIA_DEV_USER_ID) || null;
/** null when they may; else what to answer: {code, status, message}. */
export const adminsOnly = (userId, action) => refusal(ha, userId, action, DEV);
/** The user of Home Assistant of a person ({id: "person.ana"}), for who is who in the scoreboard. */
export async function userOf(person) {
  const id = String((person && person.id) || "");
  if (!/^person\.[a-z0-9_]+$/.test(id)) return null;
  const st = (await ha.send({ type: "get_states" })).find((s) => s.entity_id === id);
  return (st && st.attributes.user_id) || null;
}
// Sugestões: since when each pending item is on its list, and the last suggestion of the AI
export const ages = new Ages({ banco: store.banco, log });
export const listWatchers = new Set(); // {session, id}
export const ruleWatchers = new Set(); // {session, id}
// The screens told when a tool of the CorrerIA writes (prefs, points, rooms, photos)
export const dataWatchers = new Set(); // {session, id}
