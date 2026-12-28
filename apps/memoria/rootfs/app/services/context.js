// As peças do servidor, uma vez só: onde ele roda, os dados, o Home Assistant, a IA, os outros apps e quem acompanha o quê.
import { default as path } from "node:path";
import { HAClient } from "../shared/ha.js";
import { Store } from "../data/store.js";
import { Historico } from "../data/historico.js";
import { AI } from "../ai/ai.js";
import { Voice } from "../shared/voice.js";
import { Sensor, SensoresMais } from "../integrations/sensor.js";
import { AiUsage, resultOf } from "../shared/usage.js";
import { Backups } from "../data/data.js";
import { deFora, historicoPara } from "./privado.js";
import { Fotos } from "../data/fotos.js";
import { Emojis } from "../reports/emojis.js";
import { Compras } from "../integrations/compras.js";
import { Notebook } from "../integrations/notebook.js";
import { recusa } from "../shared/administra.js";
import { Acesso } from "../shared/acesso.js";
import { falhaDoPrograma } from "../shared/falha.js";
import { log } from "../shared/http.js";

export const DEV = process.env.MEMORIA_DEV === "1";
export const PORT = Number(process.env.PORT || 8099);
const HA_URL = process.env.HA_WS_URL || "ws://supervisor/core/websocket";
const HA_REST = process.env.HA_REST_URL || "http://supervisor/core/api";
export const TOKEN = process.env.SUPERVISOR_TOKEN || process.env.HA_TOKEN || "";
export const DATA_DIR = process.env.DATA_DIR || "/data";
const MEDIA_DIR = process.env.MEDIA_DIR || "/media";
export const SHARE_DIR = process.env.SHARE_DIR || "/share/memoria";

export const store = new Store(DATA_DIR, log);
/** O armazém para tudo o que não é a tela de alguém: sem os blocos Só eu vejo. */
export const fora = deFora(store);
// O histórico dos Gráficos (as folhas escritas por dia e pessoa, os blocos usados no Agora e desde quando cada item das caixas de marcar está
// aberto), também no banco
export const historico = new Historico(store.banco, log);
export const emojis = new Emojis(DATA_DIR, log); // The pictures of the emojis, for the Relatório in PDF
export const ha = new HAClient(HA_URL, TOKEN, log);
export const ai = new AI({ ha, log, mediaDir: MEDIA_DIR, selected: () => store.data.app.ai_entity || "", selectedPhotos: () => store.data.app.ai_photos || "" });
export const voice = new Voice({ ha, rest: HA_REST, token: TOKEN, log, pick: () => store.data.app.voice_engine || "" });
// Mais › Configurações › Integrações › Usar IA: off, nothing goes to the AI
export const aiOff = () => store.data.app.ai_off === true;
export const offError = () => Object.assign(new Error("A IA está desligada em Mais › Configurações › Integrações."), { code: "ai_off" });
// Criar sensores (like the ResolvIA): one switch for all of them (MemorIA agora and Chamadas de IA hoje)
export const sensorsOn = () => store.data.app.sensor !== false;
// 1.109.0 (sensores.md): o próximo e os dias sem escrever vão e saem com ele (SensoresMais)
export const sensor = new Sensor({ store: fora, log, restUrl: HA_REST, token: TOKEN, enabled: () => store.data.app.sensor !== false, outros: new SensoresMais({ store: fora, log, restUrl: HA_REST, token: TOKEN, enabled: () => store.data.app.sensor !== false, hist: () => historicoPara(historico.estado(), store.data) }) });
// Uso da IA (like the other apps): the calls to ai_task counted here; sensor.memoria_ia_hoje only when turned on
export const usage = new AiUsage({ dir: DATA_DIR, sensor: "sensor.memoria_ia_hoje", label: "MemorIA", rest: HA_REST, token: TOKEN, log, enabled: () => sensorsOn() && !aiOff(), banco: store.banco });
/** One call to the AI, for Uso da IA: kind (mensagem, fotos, conversa), characters in and out, images, since when. */
export function countAi(kind, { entity = "", input = 0, output = 0, images = 0, started, err = null, uso = null }) {
  usage.record({ kind, entity: entity || store.data.app.ai_entity || "", input, output, images, seconds: (Date.now() - started) / 1000, result: resultOf(err), uso });
}
export const backups = new Backups({ dir: SHARE_DIR, ...(DEV && process.env.MEMORIA_LIVRE ? { livre: () => Number(process.env.MEMORIA_LIVRE) } : {}) });
export const fotos = new Fotos(path.join(DATA_DIR, "fotos"), log);
export const correriaOn = () => store.data.app.correria === true;
// «Mandar ao Gemini Notebook», pela pasta de entrada do share (integrations/notebook.js); só com o CorrerIA ligado aqui e conectado ao Gemini
// Notebook lá (o estado.json dele)
export const notebook = new Notebook({ shareRoot: path.dirname(SHARE_DIR), appDir: SHARE_DIR, dataDir: DATA_DIR, log });
export const nbOn = () => correriaOn() && notebook.conectado();
// Os ingredientes de uma folha na lista de compras do EconomIA, quando ele aceita (integrations/compras.js)
export const compras = new Compras({ shareDir: path.dirname(SHARE_DIR) });
export const comprasOn = () => compras.info() !== null;
// as lembranças da casa (do CorrerIA) vão para a IA daqui, só com a opção CorrerIA ligada
// 1 memória só, da casa, de todos os apps da família: na pasta share do Home Assistant, fora da pasta de cada app
export const MEMORIA_ARQ = process.env.MEMORIA_IA_ARQ || path.join(path.dirname(SHARE_DIR), "familia", "memoria_ia.json");
// Integrações › InventarIA › Usar cômodos e Usar equipamentos (desligados de início), lidos do InventarIA como no ResolvIA
export const roomsOn = () => store.data.app.rooms_on === true;
export const equipsOn = () => store.data.app.equips_on === true;
export const bensOn = () => store.data.app.bens_on === true; // A área Bens do InventarIA
export const watchers = new Set(); // {session, id}

// ------------------------------------------------------------------ browser side

/** The user of Home Assistant of a request: the header the ingress puts (MEMORIA_DEV_USER_ID: test hook, dev mode only). */
export const usuarioDe = (headers) => headers["x-remote-user-id"] || (DEV && process.env.MEMORIA_DEV_USER_ID) || "";
/**
 * null when they may; else what to answer: {code, status, message}. With Home Assistant away it says so at once. It waited up to 8 s for it, and two
 * taps on Restaurar did it twice when it came back, over what had been written meanwhile.
 */
export const soQuemAdministra = (userId, acao) => recusa({ send: (msg) => ha.sendNow(msg) }, userId, acao, DEV);

/** Quem abre o MemorIA, conferido em cada pedido da tela e na ligação /ws. Nasce para a casa toda. */
export const acesso = new Acesso({
  nome: "MemorIA", dados: DATA_DIR, share: path.dirname(SHARE_DIR), app: path.basename(SHARE_DIR), dev: DEV,
  ws: (msg) => ha.sendNow(msg, 8000), maquina: process.env.MEMORIA_HOST || undefined,
});

/** O que a tela lê do que falhou. A mensagem do programa, em inglês, fica no registro. */
export function dizer(err) {
  const frase = falhaDoPrograma(err);
  if (frase) log.warn(`Falhou: ${(err && err.stack) || err}`);
  return frase || err.message || String(err);
}
