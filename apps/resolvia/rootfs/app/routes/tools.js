// As ferramentas que o CorrerIA chama neste app.
import { toScreen } from "../integrations/error-phrase.js";
import { readRaw } from "../shared/voice.js";
import { INSTRUCTIONS } from "../ai/definitions.js";
import { VERSION } from "../helpers/version.js";
import { log, sendJson } from "../shared/http.js";
import { ha, notifyData, correria } from "../services/context.js";
import { tools } from "../services/wiring.js";

/**
 * The CorrerIA (the WhatsApp, the Claude and the Gemini), from the internal network of the apps, with the key of
 * share/resolvia/correria.json: GET lists the tools, POST {nome, argumentos, pessoa, cliente} runs one -> {texto}
 * (400 {erro}: a wrong argument, saying what is accepted; 404: no such tool). Off or a wrong key: 401.
 */
export async function handleTools(req, res) {
  if (!correria.authorized(req.headers)) return sendJson(res, 401, { erro: "Chave inválida ou CorrerIA desligado no ResolvIA." });
  if (req.method === "GET") return sendJson(res, 200, { versao: VERSION, instrucoes: INSTRUCTIONS, ferramentas: tools.lista() });
  if (req.method !== "POST") return sendJson(res, 405, { erro: "Use GET ou POST." });
  let body;
  try {
    const raw = await readRaw(req, 22 * 1024 * 1024); // Com a foto de anexar_foto; Com o arquivo de ler_arquivo (até 15 MB, em base64)
    body = JSON.parse(raw.toString("utf8"));
    if (!body || typeof body !== "object") throw new Error("not an object");
  } catch (err) {
    return sendJson(res, err.code === "too_big" ? 413 : 400, { erro: err.code === "too_big" ? "Pedido grande demais." : "JSON inválido." });
  }
  const name = String(body.nome || "");
  const person = body.pessoa && typeof body.pessoa === "object" ? body.pessoa : null;
  const client = String(body.cliente || "CorrerIA").slice(0, 40);
  try {
    await ha.whenReady();
    // Anexos, todas as fotos da mensagem (até 6), para criar ou mudar uma tarefa com elas
    const text = await tools.callFn(name, body.argumentos, {
      pessoa: person,
      anexo: body.anexo && typeof body.anexo === "object" ? body.anexo : null,
      anexos: Array.isArray(body.anexos) ? body.anexos.filter((x) => x && typeof x === "object").slice(0, 6) : null,
    });
    // The Agora of the CorrerIA asks every minute: not a use; Nor the indicadores of its charts
    if (name !== "agora" && name !== "indicadores") correria.used(client, name);
    if (tools.lista().some((t) => t.nome === name && t.grava)) {
      log.info(`CorrerIA: ${client}${person && person.nome ? ` (${String(person.nome).slice(0, 40)})` : ""} ${name} → ${text.split("\n")[0].slice(0, 160)}`);
      notifyData({ ferramenta: name }); // The open screens read again
    }
    return sendJson(res, 200, { texto: text });
  } catch (err) {
    if (err.status === 400 || err.status === 404) return sendJson(res, err.status, { erro: err.message });
    log.warn(`CorrerIA: ${name}: ${err.message}`);
    return sendJson(res, 502, { erro: toScreen(err).message });
  }
}
