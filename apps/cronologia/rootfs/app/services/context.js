// As peças do servidor, uma vez só: onde ele roda, os dados, o Home Assistant, a IA, os outros apps e quem acompanha o quê.
import { refusal } from "../shared/admin-only.js";
import { programFailure } from "../shared/failure-text.js";
import { default as path } from "node:path";
import { fileURLToPath } from "node:url";
import { AsyncLocalStorage } from "node:async_hooks";
import { HAClient, HA_DOWN, screenRequest } from "../shared/ha.js";
import { Store } from "../data/store.js";
import { AI } from "../ai/ai.js";
import { AiUsage } from "../shared/usage.js";
import { History } from "../data/history.js";
import { HolidaysApi } from "../shared/holidays-api.js";
import { checkHolidays, useHolidays } from "../shared/holidays.js";
import { homeAllergies, checkAllergens, useAllergens } from "./allergies.js";
import { LiveTables } from "../shared/live-tables.js";
import { TABLE as API_VERSIONS, checkApiVersions, useApiVersions } from "../shared/api-versions.js";
import { addresses as domainsOf } from "../shared/key-domains.js";
import { checkAddresses } from "../shared/table-addresses.js";
import { checkNames, useNames } from "../integrations/civil-defense.js";
import { DOMAINS, useAddresses } from "../integrations/weather.js";
import { TABLE as AI_ERRORS, checkTable as checkAiErrors, useTable as useAiErrors, isQuota, phrase } from "../shared/ai-errors.js";
import { checkGuide, useGuide } from "./cleaner-rules.js";
import { checkStates, useStates } from "./device-rules.js";
import { TABLE as ADDRESSES, checkPages, usePages } from "./outside-pages.js";
import { checkCalendar, useCalendar } from "./vaccine-rules.js";
import { MemoriaLink } from "../integrations/memoria.js";
import { Sheets } from "../shared/how-to-pages.js";
import { Backups } from "../data/data.js";
import { Files } from "../data/attached-files.js";
import { Voice } from "../shared/voice.js";
import { Access } from "../shared/access.js";
import { doesNotOpen, forWho } from "./per-person.js";
import { log } from "../shared/http.js";
import { checkRegions, useRegions } from "../integrations/inmet.js";
import { checkServices, useServices } from "../helpers/calendar-services.js";
import { TABLE as PHONES, checkPhoneCodes, usePhoneCodes } from "../shared/phone-codes.js";

export const DEV = process.env.CRONOLOGIA_DEV === "1";
export const PORT = Number(process.env.PORT || 8099);
const HA_URL = process.env.HA_WS_URL || "ws://supervisor/core/websocket";
export const HA_REST = process.env.HA_REST_URL || "http://supervisor/core/api";
export const TOKEN = process.env.SUPERVISOR_TOKEN || process.env.HA_TOKEN || "";
export const DATA_DIR = process.env.DATA_DIR || "/data";
const MEDIA_DIR = process.env.MEDIA_DIR || "/media";
export const SHARE_DIR = process.env.SHARE_DIR || "/share";
export const MAX_UPLOAD = 30 * 1024 * 1024;

// As tabelas que mudam por fora (shared/live-tables.js): o calendário de vacinas, antes do Store, que confere por ele as doses guardadas, as datas
// dos feriados, os alimentos das alergias, a regra da guia do eSocial e as palavras dos aparelhos
export const tables = new LiveTables({
  valid: { vaccines: checkCalendar, holidays: checkHolidays, allergens: checkAllergens, "domestic-worker": checkGuide, "appliance-states": checkStates, "disaster-names": checkNames, "weather-regions": checkRegions, [PHONES]: checkPhoneCodes, "calendar-services": checkServices, [ADDRESSES]: (data) => (checkAddresses(data, { ...DOMAINS, ...domainsOf("brasilapi") }), checkPages(data)), [AI_ERRORS]: checkAiErrors, [API_VERSIONS]: checkApiVersions(["airlabs", "football_data", "ibge_places", "ibge_maps", "brasilapi_holidays"]) },
  bundled: fileURLToPath(new URL("../tables/", import.meta.url)),
  saved: path.join(DATA_DIR, "tabelas"),
  log,
  changed: useTables,
});
function useTables() {
  useCalendar(tables.data("vaccines"));
  useHolidays(tables.data("holidays"));
  useAllergens(tables.data("allergens").alergias);
  useGuide(tables.data("domestic-worker"));
  useStates(tables.data("appliance-states"));
  useNames(tables.data("disaster-names"));
  useRegions(tables.data("weather-regions"));
  usePhoneCodes(tables.data(PHONES));
  useServices(tables.data("calendar-services"));
  useAddresses(tables.data("service-addresses"));
  useAiErrors(tables.data(AI_ERRORS));
  useApiVersions(tables.data(API_VERSIONS));
  usePages(tables.data(ADDRESSES));
}
useTables();
const cleanerOn = () => !!(store.data.app.diarista && store.data.app.diarista.on);
/** Dados › Tabelas: o nome de cada uma para a pessoa, só das que servem ao que está ligado. */
export const tableTitles = () => ({ "calendar-services": "Nomes dos calendários e das chamadas de vídeo", ...(cleanerOn() ? { [PHONES]: "Código de telefone de cada país" } : {}), ...(store.data.app.inmet ? { "weather-regions": "Regiões dos avisos do INMET" } : {}), ...(store.data.app.defesa ? { "disaster-names": "Nomes dos alertas da Defesa Civil" } : {}), ...(Object.keys(store.data.aparelhos).length ? { "appliance-states": "Estados dos aparelhos" } : {}), ...(vaccinesOn() ? { vaccines: "Calendário de vacinas do SUS" } : {}), ...(holidaysOn() ? { holidays: "Feriados nacionais" } : {}), ...(homeAllergies(store.data.app.people).length ? { allergens: "Alimentos das alergias" } : {}), ...(cleanerOn() ? { "domestic-worker": "Guia do eSocial" } : {}) });

export const store = new Store(DATA_DIR, log);
/** Opções › Família › Vacinas: desligada, nenhum pedido sai. */
export const vaccinesOn = () => !!(store.data.app.vacinas && store.data.app.vacinas.on);
// Mais › Configurações › Integrações: the ResolvIA and the GerencIA are off until turned on there
export const resolviaOn = () => store.data.app.resolvia_on === true;
export const gerenciaOn = () => store.data.app.gerencia_on === true;
// Mais › Configurações › Integrações › CorrerIA: the WhatsApp, the Claude and the Gemini read and change the agenda (off by default)
export const correriaOn = () => store.data.app.correria_on === true;
// as lembranças da casa (do CorrerIA) vão para a IA daqui, só com a opção CorrerIA ligada
// 1 memória só, da casa, de todos os apps da família: na pasta share do Home Assistant, fora da pasta de cada app
export const MEMORY_FILE = process.env.MEMORIA_IA_ARQ || path.join(SHARE_DIR, "familia", "memoria_ia.json");
// Mais › Configurações › Integrações › MemorIA: the trechos of now in Agora (off by default)
export const memoriaOn = () => store.data.app.memoria_on === true;
// Mais › Configurações › Integrações › OdisseIA: the episodes, the films and the games coming out, in the agenda (off by default)
export const odisseiaOn = () => store.data.app.odisseia_on === true;
export const ha = new HAClient(HA_URL, TOKEN, log);
// Quem abre o CronologIA, conferido em cada pedido da tela e na ligação /ws. Nasce para a casa toda
export const access = new Access({ nome: "CronologIA", dados: DATA_DIR, share: SHARE_DIR, app: "cronologia", dev: DEV, ws: (msg) => ha.sendNow(msg, 8000), maquina: process.env.CRONOLOGIA_HOST || undefined });
export const accountOf = (headers) => headers["x-remote-user-id"] || (DEV && process.env.CRONOLOGIA_DEV_USER_ID) || "";
/**
 * O pedido que chega com o Home Assistant fora não grava quando ele volta: falha na hora. Antes esperava: a pessoa lia «Salvando…», fechava a
 * janela, tentava de novo, e ele voltava e criava os dois. A leitura espera um pouco (screenRequest), e o que o app faz sozinho espera o quanto for
 * preciso.
 */
export const noHA = new AsyncLocalStorage();
export const request = (fn) => {
  const p = { aberto: !ha.ready };
  return noHA.run(p, () => screenRequest(fn)).finally(() => (p.aberto = false));
};
export const NO_CONNECTION = "Sem conexão com o Home Assistant. Tente de novo.";
/** O que a pessoa lê do que falhou: sem a conexão, a frase da família (a demora tem a dela: HA_DOWN). */
/** O que o Home Assistant diz em inglês; o que não está aqui vai para o Registro, com uma frase geral. */
const OF_HA = [
  [/event not found|no existing (event|item)|event.*does not exist/i, "Esse compromisso já não está no calendário. Feche e tente de novo."],
  [/(calendar|entity).*not found/i, "O calendário não foi encontrado no Home Assistant. Recarregue e tente de novo."],
  [/minimum event duration|end.*(before|after).*start|must be after/i, "O fim precisa ser depois do começo. Acerte e tente de novo."],
];
export function say(err) {
  if (["ha_fora", "disconnected"].includes(err.code) || (err.message === HA_DOWN && !ha.ready)) return NO_CONNECTION;
  const text = err.message || String(err);
  if (!err.doHA) {
    const sentence = programFailure(err); // A mensagem do programa, em inglês, fica no registro
    if (sentence) log.warn(`Falhou: ${err.stack || text}`);
    return sentence || text;
  }
  log.warn(`Home Assistant: ${text}`);
  if (isQuota(text)) return phrase(text);
  return (OF_HA.find(([re]) => re.test(text)) || [0, "O Home Assistant recusou o pedido. Tente de novo."])[1];
}
// Falar: the speech-to-text of Home Assistant (Assist)
export const voice = new Voice({ ha, rest: HA_REST, token: TOKEN, log, pick: () => store.data.app.voice_engine || "" });
export const usage = new AiUsage({ dir: DATA_DIR, options: () => store.data.app, sensor: "sensor.cronologia_ia_hoje", label: "CronologIA", rest: HA_REST, token: TOKEN, log, enabled: () => store.data.app.sensors_on === true && !store.data.app.ai_off, banco: store.banco });
export const ai = new AI({ ha, log, mediaDir: MEDIA_DIR, selected: () => store.data.app.ai_entity || "", selectedPhotos: () => store.data.app.ai_photos || "", selectedSearch: () => store.data.app.ai_search || "", usage });
export const calStates = new Map();
export const calWatchers = new Set(); // {session, id}
export const prefWatchers = new Set();
export const homeWatchers = new Set();

/** O índice para a tela de uma pessoa, sem o que é de um app que ela não abre (services/per-person.js). */
export const sendHome = (w, index) => {
  w.nao = doesNotOpen(SHARE_DIR, w.session.user.id);
  w.session.event(w.id, forWho(index, w.nao));
};
export const memoria = new MemoriaLink({ shareDir: SHARE_DIR, log, enabled: memoriaOn });
export const sheets = new Sheets({ shareRoot: SHARE_DIR, app: "CronologIA", log }); // Como se faz
export const backups = new Backups({ dir: path.join(SHARE_DIR, "cronologia"), options: () => store.data.app, ...(DEV && process.env.CRONOLOGIA_LIVRE ? { livre: () => Number(process.env.CRONOLOGIA_LIVRE) } : {}) });
// Os Anexos das contas, das manutenções e dos remédios
export const files = new Files({ dir: path.join(DATA_DIR, "anexos"), log });
// O histórico dos gráficos que importam
export const historyLog = (store.graficos = new History({ banco: store.banco, log, options: () => store.data.app }));
// Os feriados nacionais da BrasilAPI (/data/feriados.json, um pedido por ano); sem ela, a conta do shared/holidays.js
export const holidaysApi = new HolidaysApi({ dir: DATA_DIR, log, address: () => process.env.BRASILAPI_URL || tables.data(ADDRESSES).brasilapi });
// Opções › Feriados (ligado de início); desligado, nenhum pedido à BrasilAPI, nem feriado na tela, na ferramenta ou no Pular feriados das rotinas
export const holidaysOn = () => store.data.app.feriados !== false;
export const coded = (code, message) => Object.assign(new Error(message), { code });
const KEYS_ONLY = "Só quem administra muda as chaves e as contas da casa."; // a mesma frase do admin_only.py: dos três em Node, só este guarda uma chave
/** null quando a pessoa pode; senão, o que responder: {code, status, message}. */
// sem o Home Assistant não há como conferir (e a pergunta ficaria esperando a conexão): o aviso de sem conexão
export const adminsOnly = async (userId, action) => {
  if (!ha.ready) return { code: "ha_fora", status: 400, message: NO_CONNECTION };
  const no = await refusal(ha, userId, action, DEV);
  return no && no.status === 403 && action === "chaves" ? { ...no, message: KEYS_ONLY } : no;
};
