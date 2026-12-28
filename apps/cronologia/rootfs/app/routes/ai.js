// A IA pela tela: a leitura de mensagens e fotos, a Conversa, o Falar e os pedidos do WebSocket.
import * as memoriaIa from "../shared/memoria-ia.js";
import { readRaw, MAX_VOICE_BYTES } from "../shared/voice.js";
import { log, sendJson } from "../shared/http.js";
import { MAX_UPLOAD, store, MEMORIA_ARQ, dizer, voice, usage, ai } from "../services/context.js";

/** A IA: o que há, o uso, a Conversa e a Memória da IA. */
export const aiRoutes = {
  async "cronologia/ai/status"(id) {
    return this.result(id, await ai.status());
  },

  // Conversa (the chat beside the microphone): one turn -> {reply, actions, provider}
  async "cronologia/ai/chat"(id, type, msg) {
    if (store.data.app.ai_off) return this.error(id, "ai_off", "A IA está desligada em Mais › Configurações › Integrações");
    return this.result(id, await ai.chat({ messages: msg.messages, context: msg.context }));
  },

  async "cronologia/voice/status"(id, type, msg) {
    return this.result(id, await voice.status({ fresh: !!msg.fresh }));
  },

  // Mais › Configurações › Integrações › Uso da IA
  // Mais › Configurações › Integrações › Memória da IA: uma memória só, da casa, de todos os apps (shared/memoria-ia.js)
  ...Object.fromEntries(
    ["cronologia/memoria_ia/get", "cronologia/memoria_ia/add", "cronologia/memoria_ia/del"].map((tipo) => [
      tipo,
      function (id, type, msg) {
        return this.result(id, memoriaIa.comando(type.split("/")[2], msg, "CronologIA", (this.user && this.user.name) || "", MEMORIA_ARQ));
      },
    ]),
  ),

  "cronologia/ai/usage"(id) {
    return this.result(id, usage.summary());
  },
};

/**
 *
 * POST /api/chat {messages, context, files: [{data (base64), mime, nome}]} -> {reply, actions, provider}: the Conversa with
 * the clip (Tirar foto, Escolher fotos, Escolher arquivo). Without files, the screen uses cronologia/ai/chat.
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
    if (aborted) return sendJson(res, 413, { error: "Arquivo grande demais" });
    let body;
    try {
      body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    } catch {
      return sendJson(res, 400, { error: "JSON inválido" });
    }
    if (store.data.app.ai_off) return sendJson(res, 409, { error: "A IA está desligada em Mais › Configurações › Integrações", code: "ai_off" });
    try {
      sendJson(res, 200, await ai.chat({ messages: body.messages, context: body.context }, new Date(), body.files));
    } catch (err) {
      log.warn(`Conversa com arquivo falhou: ${err.message}`);
      const code = err.code || "failed";
      sendJson(res, code === "invalid_format" ? 400 : ["no_ai", "no_vision", "gone", "unavailable", "no_media"].includes(code) ? 409 : 502, { error: dizer(err), code });
    }
  });
}

/** POST /api/extract {text?, images?: [{data(base64), mime}]} -> {events, provider} */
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
    if (aborted) return sendJson(res, 413, { error: "Arquivo grande demais" });
    let body;
    try {
      body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    } catch {
      return sendJson(res, 400, { error: "JSON inválido" });
    }
    if (store.data.app.ai_off) return sendJson(res, 409, { error: "A IA está desligada em Mais › Configurações › Integrações", code: "ai_off" });
    const started = Date.now();
    try {
      const out = await ai.extract({ text: body.text, images: body.images, tipo: body.tipo || undefined });
      const achou = out.events ? `${out.events.length} eventos` : `${out.item ? 1 : 0} ${body.tipo}`;
      log.info(`Leitura por IA via ${out.provider}: ${achou} em ${((Date.now() - started) / 1000).toFixed(1)}s`);
      sendJson(res, 200, out);
    } catch (err) {
      log.warn(`Leitura por IA falhou: ${err.message}`);
      const setup = ["no_ai", "no_vision", "gone", "unavailable", "no_media"].includes(err.code);
      sendJson(res, err.code === "bad_kind" ? 400 : setup ? 409 : 502, { error: dizer(err), code: err.code || "failed" });
    }
  });
}

/** POST /api/voice (raw PCM, 16 kHz, 16-bit, mono) -> {text, engine}: Falar, through the speech-to-text of Home Assistant */
export async function handleVoice(req, res) {
  // Com o Usar IA desligado, nada vai para a fala para texto (como no MemorIA)
  if (store.data.app.ai_off) return sendJson(res, 409, { error: "A IA está desligada em Mais › Configurações › Integrações", code: "ai_off" });
  const started = Date.now();
  try {
    const pcm = await readRaw(req, MAX_VOICE_BYTES + 1024);
    const out = await voice.text(pcm);
    log.info(`Falar: ${(pcm.length / 32000).toFixed(1)}s de áudio, texto em ${((Date.now() - started) / 1000).toFixed(1)}s (${out.engine})`);
    sendJson(res, 200, out);
  } catch (err) {
    log.warn(`Falar: ${err.message}`);
    sendJson(res, err.code === "too_big" ? 413 : err.code === "no_stt" ? 409 : err.code === "invalid_format" || err.code === "not_understood" ? 422 : 502, { error: dizer(err), code: err.code || "failed" });
  }
}
