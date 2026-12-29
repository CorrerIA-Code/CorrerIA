// As ferramentas que o CorrerIA chama neste app.
import { NAO_DEU } from "../shared/failure-text.js";
import { readRaw } from "../shared/voice.js";
import { INSTRUCOES } from "../ai/tools.js";
import { VERSION } from "../helpers/version.js";
import { log, sendJson } from "../shared/http.js";
import { dizer } from "../services/context.js";
import { correria, ferramentas } from "../services/wiring.js";

/**
 * GET /api/integracao/ferramentas -> {versao, instrucoes, ferramentas}; POST {nome, argumentos, pessoa, cliente} ->
 * {texto} (400 {erro}: what is valid; 404: an unknown tool). The CorrerIA comes through the network of the apps (not
 * through ingress), with the key of share/cronologia/correria.json; off or a wrong key: 401.
 */
export async function handleTools(req, res) {
  if (!correria.authorized(req.headers)) return sendJson(res, 401, { erro: "Chave inválida ou CorrerIA desligado no CronologIA." });
  if (req.method === "GET") return sendJson(res, 200, { versao: VERSION, instrucoes: INSTRUCOES, ferramentas: ferramentas.listar() });
  if (req.method !== "POST") return sendJson(res, 405, { erro: "Use GET ou POST." });
  let body;
  try {
    body = JSON.parse((await readRaw(req, 22 * 1024 * 1024)).toString("utf8") || "{}"); // With the file of ler_arquivo (up to 15 MB, in base64)
    if (!body || typeof body !== "object" || Array.isArray(body)) throw new Error("JSON inválido");
  } catch (err) {
    return sendJson(res, err.code === "too_big" ? 413 : 400, { erro: err.code === "too_big" ? "Pedido grande demais." : "JSON inválido." });
  }
  const nome = String(body.nome || "");
  try {
    const out = await ferramentas.chamar(nome, body.argumentos, {
      pessoa: body.pessoa,
      cliente: body.cliente,
      anexo: body.anexo && typeof body.anexo === "object" ? body.anexo : null,
      anexos: Array.isArray(body.anexos) ? body.anexos : null, // All the photos of the message
    });
    if (nome !== "agora") correria.used(body.cliente, nome); // The Agora of the CorrerIA asks every minute: not a use
    return sendJson(res, 200, { texto: out.texto });
  } catch (err) {
    if (err.status === 400 || err.status === 404) return sendJson(res, err.status, { erro: err.message });
    log.warn(`CorrerIA: ${nome} falhou: ${err.message}`);
    const frase = dizer(err);
    return sendJson(res, 500, { erro: frase === NAO_DEU ? frase : `Não deu certo: ${frase}` });
  }
}
