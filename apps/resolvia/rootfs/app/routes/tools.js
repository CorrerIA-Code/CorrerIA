// As ferramentas que o CorrerIA chama neste app.
import { paraTela } from "../integrations/error-phrase.js";
import { readRaw } from "../shared/voice.js";
import { INSTRUCOES } from "../ai/tools.js";
import { VERSION } from "../helpers/version.js";
import { log, sendJson } from "../shared/http.js";
import { ha, avisarDados, correria } from "../services/context.js";
import { ferramentas } from "../services/wiring.js";

/**
 * The CorrerIA (the WhatsApp, the Claude and the Gemini), from the internal network of the apps, with the key of
 * share/resolvia/correria.json: GET lists the tools, POST {nome, argumentos, pessoa, cliente} runs one -> {texto}
 * (400 {erro}: a wrong argument, saying what is accepted; 404: no such tool). Off or a wrong key: 401.
 */
export async function handleTools(req, res) {
  if (!correria.authorized(req.headers)) return sendJson(res, 401, { erro: "Chave inválida ou CorrerIA desligado no ResolvIA." });
  if (req.method === "GET") return sendJson(res, 200, { versao: VERSION, instrucoes: INSTRUCOES, ferramentas: ferramentas.lista() });
  if (req.method !== "POST") return sendJson(res, 405, { erro: "Use GET ou POST." });
  let body;
  try {
    const raw = await readRaw(req, 22 * 1024 * 1024); // Com a foto de anexar_foto; Com o arquivo de ler_arquivo (até 15 MB, em base64)
    body = JSON.parse(raw.toString("utf8"));
    if (!body || typeof body !== "object") throw new Error("not an object");
  } catch (err) {
    return sendJson(res, err.code === "too_big" ? 413 : 400, { erro: err.code === "too_big" ? "Pedido grande demais." : "JSON inválido." });
  }
  const nome = String(body.nome || "");
  const pessoa = body.pessoa && typeof body.pessoa === "object" ? body.pessoa : null;
  const cliente = String(body.cliente || "CorrerIA").slice(0, 40);
  try {
    await ha.whenReady();
    // Anexos, todas as fotos da mensagem (até 6), para criar ou mudar uma tarefa com elas
    const texto = await ferramentas.chamar(nome, body.argumentos, {
      pessoa,
      anexo: body.anexo && typeof body.anexo === "object" ? body.anexo : null,
      anexos: Array.isArray(body.anexos) ? body.anexos.filter((x) => x && typeof x === "object").slice(0, 6) : null,
    });
    // The Agora of the CorrerIA asks every minute: not a use; Nor the indicadores of its charts
    if (nome !== "agora" && nome !== "indicadores") correria.used(cliente, nome);
    if (ferramentas.lista().some((t) => t.nome === nome && t.grava)) {
      log.info(`CorrerIA: ${cliente}${pessoa && pessoa.nome ? ` (${String(pessoa.nome).slice(0, 40)})` : ""} ${nome} → ${texto.split("\n")[0].slice(0, 160)}`);
      avisarDados({ ferramenta: nome }); // The open screens read again
    }
    return sendJson(res, 200, { texto });
  } catch (err) {
    if (err.status === 400 || err.status === 404) return sendJson(res, err.status, { erro: err.message });
    log.warn(`CorrerIA: ${nome}: ${err.message}`);
    return sendJson(res, 502, { erro: paraTela(err).message });
  }
}
