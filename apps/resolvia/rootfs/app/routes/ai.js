// A IA pela tela: a leitura de mensagens e fotos, a Conversa, o Falar e os pedidos do WebSocket.
import { paraTela, NAO_DEU } from "../integrations/error-phrase.js";
import * as memoriaIa from "../shared/ai-memory.js";
import { readRaw, MAX_VOICE_BYTES } from "../shared/voice.js";
import { log, sendJson } from "../shared/http.js";
import { store, roomsOn, itemsOn, voice, usage, ai, correriaOn, MEMORIA_ARQ, correria, ages } from "../services/context.js";
import { inventaria } from "../services/wiring.js";
import { runSuggest, suggestion, saveSuggest, suggestRun } from "../services/suggest-run.js";
import { retratoAgora, tendenciasDe } from "../services/snapshots.js";
import { listasQueAparecem, isTodo } from "../services/lists.js";

const MAX_UPLOAD = 30 * 1024 * 1024; // what goes to the AI (extract, chat)

/** A IA: o que há, o uso, a Conversa, a Memória da IA e o Comece por aqui. */
export const aiRoutes = {
  async "resolvia/voice/status"(id, type, msg) {
    return this.result(id, await voice.status({ fresh: !!msg.fresh }));
  },

  async "resolvia/ai/status"(id) {
    return this.result(id, await ai.status());
  },

  // Mais › Configurações › Integrações › Uso da IA
  "resolvia/ai/usage"(id) {
    return this.result(id, usage.summary());
  },

  // Mais › Gráficos, os de tendência (do histórico): {ids?: as listas da tela} -> tendencias
  "resolvia/historico/get"(id, type, msg) {
    retratoAgora();
    const ids = Array.isArray(msg.ids) ? msg.ids.filter(isTodo).slice(0, 200) : listasQueAparecem();
    return this.result(id, tendenciasDe(ids));
  },

  // Sugestões (when Mais › Configurações › Opções › Controlar prazos is off)
  "resolvia/suggest/get"(id) {
    return this.result(id, { ages: ages.all(), ai: suggestion.last, busy: !!suggestRun });
  },

  async "resolvia/ai/suggest"(id, type, msg) {
    if (store.prefs.app.ai_off) return this.error(id, "ai_off", "A IA está desligada. Ligue em Mais › Configurações › Integrações › Usar IA.");
    return this.result(id, await runSuggest(msg.items));
  },

  // Conversa (the chat beside the microphone): one turn -> {reply, actions, provider}
  async "resolvia/ai/chat"(id, type, msg) {
    if (store.prefs.app.ai_off) return this.error(id, "ai_off", "A IA está desligada. Ligue em Mais › Configurações › Integrações › Usar IA.");
    return this.result(id, await ai.chat({ messages: msg.messages, context: msg.context }));
  },

  // Comece por aqui › Voltar ao automático
  "resolvia/ai/suggest/clear"(id) {
    suggestion.last = null;
    saveSuggest();
    return this.result(id, null);
  },

  // Mais › Configurações › Integrações › Memória da IA: uma memória só, da casa, de todos os apps (shared/ai-memory.js)
  ...Object.fromEntries(
    ["resolvia/memoria_ia/get", "resolvia/memoria_ia/add", "resolvia/memoria_ia/del"].map((tipo) => [
      tipo,
      function (id, type, msg) {
        return this.result(id, memoriaIa.comando(type.split("/")[2], msg, "ResolvIA", (this.user && this.user.name) || "", MEMORIA_ARQ));
      },
    ]),
  ),

  // Mais › Configurações › Integrações › CorrerIA: on, and who used it last ({cliente, em, nome})
  "resolvia/correria/get"(id) {
    return this.result(id, { on: correriaOn(), ultimo: correria.last });
  },
};

const MUITO_GRANDE = "Os arquivos são grandes demais. Mande menos de cada vez.";
/** POST /api/extract {text?, images?: [{data(base64), mime}], list_name?} -> {items, provider} */
export function handleExtract(req, res) {
  const chunks = [];
  let size = 0;
  let aborted = false;
  req.on("data", (c) => {
    size += c.length;
    // too big: stop keeping it, but read to the end so the answer (413) reaches the browser
    // (closing mid-upload made it see a broken connection); far too big: close
    if (aborted) {
      if (size > MAX_UPLOAD * 4) req.destroy();
      return;
    }
    if (size > MAX_UPLOAD) {
      aborted = true;
      chunks.length = 0;
      return;
    }
    chunks.push(c);
  });
  req.on("end", async () => {
    if (aborted) return sendJson(res, 413, { error: MUITO_GRANDE, code: "too_big" });
    let body;
    try {
      body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    } catch {
      return sendJson(res, 400, { error: NAO_DEU, code: "invalid_format" });
    }
    if (store.prefs.app.ai_off) return sendJson(res, 409, { error: "A IA está desligada. Ligue em Mais › Configurações › Integrações › Usar IA.", code: "ai_off" });
    const started = Date.now();
    try {
      const rooms = roomsOn() ? inventaria.state.comodos.map((c) => ({ id: c.id, name: c.nome })) : [];
      const equips = itemsOn() ? inventaria.state.itens.map((i) => ({ id: i.id, name: inventaria.itemLabel(i) })) : [];
      const out = await ai.extract({ text: body.text, images: body.images, listName: body.list_name, lists: body.lists, rooms, equips });
      log.info(`Importação: ${out.items.length} itens via ${out.provider} em ${((Date.now() - started) / 1000).toFixed(1)}s`);
      sendJson(res, 200, out);
    } catch (err) {
      log.warn(`Importação falhou: ${err.message}`);
      const { code, message } = paraTela(err);
      const setup = ["no_ai", "no_vision", "gone", "unavailable", "no_media"].includes(code);
      sendJson(res, setup ? 409 : 502, { error: message, code });
    }
  });
}

/**
 *
 * POST /api/chat {messages, context, files: [{data (base64), mime, nome}]} -> {reply, actions, provider}: the Conversa with
 * the clip (Tirar foto, Escolher fotos, Escolher arquivo). Without files, the screen uses resolvia/ai/chat.
 *
 */
export function handleChat(req, res) {
  const chunks = [];
  let size = 0;
  let aborted = false;
  req.on("data", (c) => {
    size += c.length;
    if (aborted) {
      if (size > MAX_UPLOAD * 4) req.destroy();
      return;
    }
    if (size > MAX_UPLOAD) {
      aborted = true;
      chunks.length = 0;
      return;
    }
    chunks.push(c);
  });
  req.on("end", async () => {
    if (aborted) return sendJson(res, 413, { error: MUITO_GRANDE, code: "too_big" });
    let body;
    try {
      body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    } catch {
      return sendJson(res, 400, { error: NAO_DEU, code: "invalid_format" });
    }
    if (store.prefs.app.ai_off) return sendJson(res, 409, { error: "A IA está desligada. Ligue em Mais › Configurações › Integrações › Usar IA.", code: "ai_off" });
    try {
      sendJson(res, 200, await ai.chat({ messages: body.messages, context: body.context }, new Date(), body.files));
    } catch (err) {
      log.warn(`Conversa com arquivo falhou: ${err.message}`);
      const { code, message } = paraTela(err);
      sendJson(res, code === "invalid_format" ? 400 : ["no_ai", "no_vision", "gone", "unavailable", "no_media"].includes(code) ? 409 : 502, { error: message, code });
    }
  });
}

export async function handleVoice(req, res) {
  // Com o Usar IA desligado, o áudio não vai a lugar nenhum (o mesmo 409 do MemorIA)
  if (store.prefs.app.ai_off) {
    req.resume();
    return sendJson(res, 409, { error: "A IA está desligada. Ligue em Mais › Configurações › Integrações › Usar IA.", code: "ai_off" });
  }
  const started = Date.now();
  try {
    const pcm = await readRaw(req, MAX_VOICE_BYTES + 1024);
    const out = await voice.text(pcm);
    log.info(`Falar: ${(pcm.length / 32000).toFixed(1)}s de áudio, texto em ${((Date.now() - started) / 1000).toFixed(1)}s (${out.engine})`);
    sendJson(res, 200, out);
  } catch (err) {
    log.warn(`Falar: ${err.message}`);
    const { code, message } = paraTela(err);
    sendJson(res, code === "too_big" ? 413 : code === "no_stt" ? 409 : code === "invalid_format" || code === "not_understood" ? 422 : 502, { error: message, code });
  }
}
