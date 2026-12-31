// A IA pela tela: a leitura de mensagens e fotos, a receita, a Conversa, o Falar, a gravação e os pedidos do WebSocket.
import * as aiMemory from "../shared/ai-memory.js";
import { readRaw, MAX_VOICE_BYTES } from "../shared/voice.js";
import { AI_CASES } from "../ai/look-at-photos.js";
import { renderedPage } from "../integrations/rendered-page.js";
import { Pages } from "../integrations/web-page.js";
import { readRecipe } from "../services/recipe.js";
import { MAX_CHUNK } from "../data/recordings.js";
import { log, sendJson } from "../shared/http.js";
import { DEV, store, ai, voice, aiOff, offError, usage, countAi, MEMORY_FILE, accountOf, say } from "../services/context.js";
import { correria, recordings } from "../services/wiring.js";
import { whoWrites } from "../services/people.js";
import { PHOTOS_A_REQUEST } from "../shared/reading-parts.js";

const MAX_UPLOAD = 120 * 1024 * 1024;
// Opções › Usar categorias (desligado, nem a Conversa nem o CorrerIA veem as categorias)
const catsOff = () => store.data.app.cats_off === true;
const writeOn = () => store.data.app.gravar_on === true && !aiOff();

/** A IA, o Falar e a gravação de conversa. */
export const aiRoutes = {
  // O Gravar conversa (data/recordings.js): só quem gravou mexe na gravação dele
  "memoria/gravar/comecar"(id, type, msg) {
    const uid = this.user.id;
    if (!writeOn()) throw Object.assign(new Error("Ligue Gravar conversa em Mais › Configurações › Integrações › Falar."), { code: "invalid_format" });
    const block = String(msg.block_id || "");
    if (!store.data.blocks.some((b) => b.id === block)) throw Object.assign(new Error("Esse bloco não existe mais."), { code: "invalid_format" });
    return this.result(id, recordings.comecar({ bloco: block, uid, quem: whoWrites(this.user) }));
  },

  ...Object.fromEntries(
    ["memoria/gravar/escrever", "memoria/gravar/apagar"].map((kind) => [
      kind,
      function (id, type, msg) {
        const g = this.gravacao(msg.gravacao);
        recordings[type.endsWith("apagar") ? "apagar" : "escrever"](g);
        return this.result(id);
      },
    ]),
  ),

  async "memoria/ai/status"(id) {
    return this.result(id, await ai.status());
  },

  async "memoria/voice/status"(id, type, msg) {
    return this.result(id, await voice.status({ fresh: !!msg.fresh }));
  },

  // Mais › Configurações › Integrações › Memória da IA: uma memória só, da casa, de todos os apps (shared/ai-memory.js)
  ...Object.fromEntries(
    ["memoria/memoria_ia/get", "memoria/memoria_ia/add", "memoria/memoria_ia/del"].map((kind) => [
      kind,
      function (id, type, msg) {
        return this.result(id, aiMemory.command(type.split("/")[2], msg, "MemorIA", (this.user && this.user.name) || "", MEMORY_FILE));
      },
    ]),
  ),

  // Mais › Configurações › Integrações › Uso da IA
  "memoria/usage"(id) {
    return this.result(id, usage.summary());
  },

  // Conversa (the chat beside the microphone): one turn -> {reply, actions, provider}
  async "memoria/ai/chat"(id, type, msg) {
    if (aiOff()) throw offError();
    const started = Date.now();
    const input = JSON.stringify([msg.messages, msg.context]).length;
    let out;
    try {
      out = await ai.chat({ messages: msg.messages, context: msg.context }, new Date(), [], { categorias: !catsOff() });
    } catch (err) {
      if (err.code !== "invalid_format" && err.code !== "no_ai") countAi("conversa", { input, started, err });
      throw err;
    }
    countAi("conversa", { entity: out.entity, input, output: (out.reply || "").length + JSON.stringify(out.actions || []).length, started, uso: out.uso });
    log.info(`Conversa via ${out.provider}: ${out.actions.length} ações em ${((Date.now() - started) / 1000).toFixed(1)}s`);
    return this.result(id, out);
  },
};

/**
 *
 * POST /api/chat {messages, context, files: [{data (base64), mime, nome}]} -> {reply, actions, provider}: the Conversa with
 * the clip (Tirar foto, Escolher fotos, Escolher arquivo). Without files, the screen uses memoria/ai/chat.
 *
 */
export function handleChat(req, res) {
  const chunks = [];
  let size = 0;
  let aborted = false;
  req.on("error", () => {});
  req.on("data", (c) => {
    size += c.length;
    if (aborted) { if (size > 4 * MAX_UPLOAD) req.destroy(); return; }
    if (size > MAX_UPLOAD) {
      aborted = true;
      sendJson(res, 413, { error: "Arquivo grande demais" });
      return;
    }
    chunks.push(c);
  });
  req.on("end", async () => {
    if (aborted) return;
    let body;
    try {
      body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
      if (!body || typeof body !== "object") throw new Error("inválido");
    } catch {
      return sendJson(res, 400, { error: "JSON inválido" });
    }
    const started = Date.now();
    const images = Array.isArray(body.files) ? body.files.length : 0;
    const input = JSON.stringify([body.messages, body.context]).length;
    try {
      if (aiOff()) throw offError();
      let out;
      try {
        out = await ai.chat({ messages: body.messages, context: body.context }, new Date(), body.files, { categorias: !catsOff() });
      } catch (err) {
        if (!["invalid_format", "no_ai", "no_vision", "gone", "unavailable", "no_media", "ai_off"].includes(err.code)) countAi("conversa", { input, images, started, err });
        throw err;
      }
      countAi("conversa", { entity: out.entity, input, output: (out.reply || "").length + JSON.stringify(out.actions || []).length, images, started, uso: out.uso });
      sendJson(res, 200, out);
    } catch (err) {
      log.warn(`Conversa com arquivo falhou: ${err.message}`);
      const code = err.code || "failed";
      sendJson(res, code === "invalid_format" ? 400 : ["no_ai", "no_vision", "gone", "unavailable", "no_media", "ai_off"].includes(code) ? 409 : 502, { error: say(err), code });
    }
  });
}

/** A IA lê uma mensagem ou fotos, e o Uso da IA conta: a tela (POST /api/extract) e o ler_arquivo do CorrerIA. */
export async function readCounted({ text, images }) {
  const started = Date.now();
  const photos = Array.isArray(images) ? images.length : 0;
  const kind = photos ? "fotos" : "mensagem";
  const input = typeof text === "string" ? text.length : 0;
  let out;
  try {
    out = await ai.extract({ text, images });
  } catch (err) {
    if (!AI_CASES.includes(err.code)) countAi(kind, { input, images: Math.min(PHOTOS_A_REQUEST, photos), started, err });
    throw err;
  }
  // cada parte lida é um pedido à IA
  const { partes: parts = out.provider ? [{ letras: out.text.length, uso: out.uso }] : [], ...answer } = out;
  parts.forEach((p, n) => countAi(kind, { entity: out.entity, input: n ? 0 : input, output: p.letras, images: Math.max(0, Math.min(PHOTOS_A_REQUEST, photos - n * PHOTOS_A_REQUEST)), started, uso: p.uso }));
  log.info(`Leitura por IA via ${out.provider}: ${out.text.length} caracteres em ${((Date.now() - started) / 1000).toFixed(1)}s`);
  return answer;
}

/** POST /api/extract {text?, images?: [{data(base64), mime}]} -> {text, provider} */
export function handleExtract(req, res) {
  const chunks = [];
  let size = 0;
  let aborted = false;
  req.on("error", () => {});
  req.on("data", (c) => {
    size += c.length;
    if (aborted) { if (size > 4 * MAX_UPLOAD) req.destroy(); return; }
    if (size > MAX_UPLOAD) {
      aborted = true;
      sendJson(res, 413, { error: "Arquivo grande demais" });
      return;
    }
    chunks.push(c);
  });
  req.on("end", async () => {
    if (aborted) return;
    let body;
    try {
      body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
      if (!body || typeof body !== "object") throw new Error("inválido");
    } catch {
      return sendJson(res, 400, { error: "JSON inválido" });
    }
    try {
      if (aiOff()) throw offError();
      const answer = await readCounted({ text: body.text, images: body.images });
      sendJson(res, 200, answer);
    } catch (err) {
      log.warn(`Leitura por IA falhou: ${err.message}`);
      const setup = ["no_ai", "no_vision", "gone", "unavailable", "no_media", "ai_off"].includes(err.code);
      // um arquivo que não é foto nem PDF (o cleanFiles): 400, como na Conversa
      sendJson(res, err.code === "invalid_format" ? 400 : err.code === "grande" ? 413 : setup ? 409 : 502, { error: say(err), code: err.code || "failed" });
    }
  });
}

// A Receita da internet. O app abre a página, e a IA só lê a que não entrega a receita arrumada
export const pages = new Pages(DEV && process.env.MEMORIA_SITE_TESTE ? { publico: () => true, porta: true } : {});
export async function recipeOf(address) {
  const started = Date.now();
  const ia = async (page) => {
    const [since, input] = [Date.now(), page.texto.length];
    try {
      const out = await ai.receita(page);
      countAi("receita", { entity: out.entity, input, output: JSON.stringify(out.dados || "").length, started: since, uso: out.uso });
      return out;
    } catch (err) {
      if (!AI_CASES.includes(err.code)) countAi("receita", { input, started: since, err });
      throw err;
    }
  };
  const r = await readRecipe(address, { paginas: pages, ia: aiOff() ? null : ia, navegador: (url) => renderedPage(correria, url) });
  log.info(`Receita da internet: ${r.site}${r.provider ? `, com ${r.provider}` : ""} em ${((Date.now() - started) / 1000).toFixed(1)}s`);
  return r;
}

/** POST /api/receita {url} -> {texto, site, foto: {mime, data (base64)} ou null, provider?}: a tela reduz a foto e guarda. */
export async function handleRecipe(req, res) {
  try {
    if (store.data.app.receita_on !== true) throw Object.assign(new Error("A Receita da internet está desligada em Mais › Configurações › Opções."), { code: "receita_off" });
    const body = JSON.parse((await readRaw(req, 10000)).toString("utf8"));
    const { foto: photo, ...r } = await recipeOf(body && body.url);
    sendJson(res, 200, { ...r, foto: photo ? await pages.imagem(photo) : null });
  } catch (err) {
    log.warn(`Receita da internet: ${err.message}`);
    const status = err instanceof SyntaxError || err.code === "endereco" ? 400 : err.code === "too_big" ? 413 : ["receita_off", "video", "casa", "sem_receita", "navegador", ...AI_CASES].includes(err.code) ? 409 : 502;
    sendJson(res, status, { error: say(err), code: err.code || "failed" });
  }
}

/** POST /api/voice (raw PCM, 16 kHz, 16-bit, mono) -> {text, engine}: Falar, through the speech-to-text of Home Assistant */
export async function handleVoice(req, res) {
  try {
    if (aiOff()) throw offError();
    const pcm = await readRaw(req, MAX_VOICE_BYTES);
    const started = Date.now();
    const out = await voice.text(pcm);
    log.info(`Falar via ${out.engine}: ${out.text.length} caracteres em ${((Date.now() - started) / 1000).toFixed(1)}s`);
    sendJson(res, 200, out);
  } catch (err) {
    log.warn(`Falar: ${err.message}`);
    const status = err.code === "too_big" ? 413 : ["invalid_format", "not_understood", "no_stt", "ai_off"].includes(err.code) ? 409 : 502;
    sendJson(res, status, { error: say(err), code: err.code || "failed" });
  }
}

/** POST /api/gravar?id=&pos= (o som, PCM de 16 kHz, 16 bits, mono) -> {tem}: um pedaço da conversa (data/recordings.js). */
export async function handleWrite(url, req, res) {
  try {
    const id = url.searchParams.get("id");
    if (!recordings.lista().some((g) => g.id === id && g.uid === accountOf(req.headers))) throw Object.assign(new Error("Esta gravação não existe mais."), { code: "gone" });
    sendJson(res, 200, recordings.som(id, Number(url.searchParams.get("pos")), await readRaw(req, MAX_CHUNK)));
  } catch (err) {
    const status = { gone: 410, falta: 409, too_big: 413, invalid_format: 400 }[err.code] || 500;
    if (status === 500) log.warn(`Gravar conversa: ${err.stack || err}`);
    sendJson(res, status, { error: say(err), code: err.code || "failed", ...("tem" in err ? { tem: err.tem } : {}) });
  }
}
