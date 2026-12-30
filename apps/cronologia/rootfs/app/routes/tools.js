// As ferramentas que o CorrerIA chama neste app.
import { FAILED_MSG } from "../shared/failure-text.js";
import { readRaw } from "../shared/voice.js";
import { INSTRUCTIONS } from "../ai/definitions.js";
import { VERSION } from "../helpers/version.js";
import { log, sendJson } from "../shared/http.js";
import { say } from "../services/context.js";
import { correria, tools } from "../services/wiring.js";

/**
 * GET /api/integracao/ferramentas -> {versao, instrucoes, ferramentas}; POST {nome, argumentos, pessoa, cliente} ->
 * {texto} (400 {erro}: what is valid; 404: an unknown tool). The CorrerIA comes through the network of the apps (not
 * through ingress), with the key of share/cronologia/correria.json; off or a wrong key: 401.
 */
export async function handleTools(req, res) {
  if (!correria.authorized(req.headers)) return sendJson(res, 401, { erro: "Chave inválida ou CorrerIA desligado no CronologIA." });
  if (req.method === "GET") return sendJson(res, 200, { versao: VERSION, instrucoes: INSTRUCTIONS, ferramentas: tools.listItems() });
  if (req.method !== "POST") return sendJson(res, 405, { erro: "Use GET ou POST." });
  let body;
  try {
    body = JSON.parse((await readRaw(req, 22 * 1024 * 1024)).toString("utf8") || "{}"); // With the file of ler_arquivo (up to 15 MB, in base64)
    if (!body || typeof body !== "object" || Array.isArray(body)) throw new Error("JSON inválido");
  } catch (err) {
    return sendJson(res, err.code === "too_big" ? 413 : 400, { erro: err.code === "too_big" ? "Pedido grande demais." : "JSON inválido." });
  }
  const name = String(body.nome || "");
  try {
    const out = await tools.callFn(name, body.argumentos, {
      pessoa: body.pessoa,
      cliente: body.cliente,
      anexo: body.anexo && typeof body.anexo === "object" ? body.anexo : null,
      anexos: Array.isArray(body.anexos) ? body.anexos : null, // All the photos of the message
    });
    if (name !== "agora") correria.used(body.cliente, name); // The Agora of the CorrerIA asks every minute: not a use
    return sendJson(res, 200, { texto: out.texto });
  } catch (err) {
    if (err.status === 400 || err.status === 404) return sendJson(res, err.status, { erro: err.message });
    log.warn(`CorrerIA: ${name} falhou: ${err.message}`);
    const sentence = say(err);
    return sendJson(res, 500, { erro: sentence === FAILED_MSG ? sentence : `Não deu certo: ${sentence}` });
  }
}
