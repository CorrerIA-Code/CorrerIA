// O que os outros apps da casa pedem com a chave: a folha de agora, as anotações, as folhas e as ferramentas do CorrerIA.
import { readRaw } from "../shared/voice.js";
import { VERSION } from "../helpers/version.js";
import { historyFor } from "../services/private.js";
import { excerpts, homeBlocks, itemAnnotations, homeSheets, clockOf } from "../integrations/shared-now.js";
import { readNow } from "../shared/retry.js";
import { listTools, callTool, knowsInv, readFile, putOnList, linkRecipe, ToolError, UnknownTool } from "../ai/tools.js";
import { expiringIn } from "../integrations/expiring.js";
import { sameName } from "../services/schedule.js";
import { programFailure } from "../shared/failure-text.js";
import { log, sendJson } from "../shared/http.js";
import { store, outside, historyLog, aiOff, nbOn, purchases, shoppingOn, equipsOn } from "../services/context.js";
import { correria, integration, inventaria, broadcast } from "../services/wiring.js";
import { featuresHere, sendToNotebook } from "../integrations/notebook-screen.js";
import { screenData, invCtx } from "../integrations/inventory-screen.js";
import { peopleSafe } from "../services/people.js";
import { applySettings, makeBackup } from "../services/settings.js";
import { readCounted, recipeOf } from "./ai.js";
import { recipePhoto } from "./photos.js";

/**
 * GET|POST /api/integracao/ferramentas: the CorrerIA (the WhatsApp, the Claude and the Gemini), with the key of
 * share/memoria/correria.json. GET lists the tools; POST {nome, argumentos, pessoa, cliente} runs one -> {texto}
 * (400 {erro}: a bad argument, saying what works; 404: no such tool). Every screen hears what changed.
 */
export async function handleTools(req, res) {
  if (!correria.authorized(req.headers)) return sendJson(res, 401, { erro: "Chave inválida ou CorrerIA desligado no MemorIA." });
  // Só as ferramentas do que está ligado (as categorias, os cômodos, os equipamentos e a IA)
  if (req.method === "GET") return sendJson(res, 200, listTools(featuresHere()));
  if (req.method !== "POST") return sendJson(res, 405, { erro: "Use GET ou POST." });
  let body;
  try {
    body = JSON.parse((await readRaw(req, 22 * 1024 * 1024)).toString("utf8") || "{}"); // With the file of ler_arquivo (up to 15 MB, in base64)
  } catch (err) {
    return sendJson(res, err.code === "too_big" ? 413 : 400, { erro: err.code === "too_big" ? "Pedido grande demais." : "JSON inválido." });
  }
  if (!body || typeof body !== "object") return sendJson(res, 400, { erro: "JSON inválido." });
  const client = String(body.cliente || "").replace(/\s+/g, " ").trim().slice(0, 40) || "CorrerIA";
  const person = body.pessoa && typeof body.pessoa === "object" ? String(body.pessoa.nome || body.pessoa.id || "").slice(0, 60) : "";
  // De quem é: the person who asks, as a person of the house (by the id, person.ana, or the name)
  const house = await peopleSafe();
  let who = "";
  let login = ""; // o do Home Assistant, para o Só eu vejo: só de quem não se confunde com outra pessoa
  if (body.pessoa && typeof body.pessoa === "object") {
    const byId = house && house.find((x) => x.id === body.pessoa.id);
    const same = house ? house.filter((x) => sameName(x.name, body.pessoa.nome)) : [];
    const p = byId || same[0];
    login = (byId || same.length === 1) && p.user_id ? p.user_id : "";
    who = p ? p.name : house && house.length ? "" : String(body.pessoa.nome || "").replace(/\s+/g, " ").trim().slice(0, 80);
  }
  try {
    // The reading of a photo or a PDF by the AI of this app (the one of the screen; Usar IA off: it says so)
    const read = async (x) => {
      if (aiOff()) throw new Error("a IA está desligada no MemorIA (Mais › Configurações › Integrações › Usar IA).");
      return readCounted(x);
    };
    if (!knowsInv(invCtx(), body.argumentos)) await readNow(inventaria); // Antes de dizer que não existe
    const expiring = body.nome === "cardapio" ? expiringIn(await inventaria.consumiveis(), new Date()) : [];
    const out =
      body.nome === "ler_arquivo"
        ? { texto: await readFile(body.argumentos, body.anexo, read, Array.isArray(body.anexos) ? body.anexos : null), events: [] }
        : body.nome === "por_na_lista"
        ? { texto: await putOnList(outside, body.argumentos, shoppingOn() ? purchases : null), events: [] }
        : body.nome === "receita_do_link"
        ? await linkRecipe(outside, body.argumentos, store.data.app.receita_on === true ? { ler: recipeOf, foto: recipePhoto, autor: (fn) => store.withAuthor(who || person, fn) } : null)
        : await store.withAuthor(who || person, () => callTool(body.nome, body.argumentos, { store: outside, pessoa: who, login, people: house && house.map((p) => ({ id: p.id, name: p.name })), aplicar: applySettings, backup: makeBackup, vencendo: expiring, inv: invCtx(), hist: () => historyFor(historyLog.estado(), store.data), notebook: nbOn() ? sendToNotebook : null }));
    for (const ev of out.events) broadcast(ev);
    sendJson(res, 200, { texto: out.texto });
    if (body.nome === "agora") return; // The Agora of the CorrerIA asks every minute: not a use
    log.info(`CorrerIA: ${client}${person ? ` (${person})` : ""} usou ${body.nome}`);
  } catch (err) {
    if (err instanceof UnknownTool) sendJson(res, 404, { erro: err.message });
    else if (err instanceof ToolError) sendJson(res, 400, { erro: err.message });
    else {
      log.warn(`CorrerIA: ${body.nome} falhou: ${err.stack || err.message}`);
      sendJson(res, 500, { erro: programFailure(err) || `Não deu certo: ${err.message}` });
    }
  }
  broadcast({ kind: "correria", ultimo: correria.used(client, body.nome) });
}

/**
 * GET /api/integracao/agora?usuario=<user id of Home Assistant>&pessoa=<person.x or name>&hora=HH:MM&dia=YYYY-MM-DD: the
 * CronologIA, with the key of share/memoria/integracao.json -> {versao, pessoa, trechos} (integrations/shared-now.js): the sheet of
 * now and of the next two times for that person, like their Agora here (theirs and everyone's; nobody of the house: every
 * block), at the clock of their phone (hora and dia, 1.15.1; without them, the server's).
 */
export async function handleNow(req, res) {
  if (!integration.authorized(req.headers)) return sendJson(res, 401, { erro: "Chave inválida." });
  if (req.method !== "GET") return sendJson(res, 405, { erro: "Use GET." });
  const q = new URL(req.url, "http://x").searchParams;
  const user = String(q.get("usuario") || "").slice(0, 80);
  const person = String(q.get("pessoa") || "").replace(/\s+/g, " ").trim().slice(0, 80);
  let who = "";
  if (store.data.app.owners_off !== true && (user || person)) {
    const house = await peopleSafe();
    const p = house && ((user && house.find((x) => x.user_id === user)) || (person && house.find((x) => x.id === person || sameName(x.name, person))));
    // not a person of the house: every block, like the Agora of a shared tablet (no Home Assistant now: the name as it came)
    who = p ? p.name : house && house.length ? "" : /^person\./.test(person) ? "" : person;
  }
  const out = { versao: VERSION, pessoa: who, trechos: excerpts(outside.data, { person: who, now: clockOf(q.get("hora"), q.get("dia")), next: q.has("proximos") ? q.get("proximos") : 2 }) };
  if (q.get("blocos") === "1") out.blocos = homeBlocks(outside.data, { person: who });
  sendJson(res, 200, out);
}

/**
 * GET /api/integracao/anotacoes?item=<id do item no InventarIA>, com a chave do share/memoria/integracao.json -> {versao, ligado, anotacoes}: os
 * blocos ligados ao equipamento (integrations/shared-now.js). Com Usar equipamentos desligado, ligado: false e nenhuma.
 */
export function handleNotes(req, res) {
  if (!integration.authorized(req.headers)) return sendJson(res, 401, { erro: "Chave inválida." });
  if (req.method !== "GET") return sendJson(res, 405, { erro: "Use GET." });
  const item = String(new URL(req.url, "http://x").searchParams.get("item") || "");
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(item)) return sendJson(res, 400, { erro: "item: o id do item no InventarIA." });
  sendJson(res, 200, { versao: VERSION, ligado: equipsOn(), anotacoes: equipsOn() ? itemAnnotations(screenData(outside.data), item) : [] });
}

/**
 * GET /api/integracao/folhas[?id=<folha>], com a chave do share/memoria/integracao.json -> {versao, folhas}: para o ResolvIA e o CronologIA ligarem
 * uma folha a uma tarefa ou rotina. Nunca as dos blocos Só eu vejo.
 */
export function handleSheets(req, res) {
  if (!integration.authorized(req.headers)) return sendJson(res, 401, { erro: "Chave inválida." });
  if (req.method !== "GET") return sendJson(res, 405, { erro: "Use GET." });
  const id = String(new URL(req.url, "http://x").searchParams.get("id") || "");
  if (id && !/^[A-Za-z0-9_-]{1,64}$/.test(id)) return sendJson(res, 400, { erro: "id: o id da folha." });
  sendJson(res, 200, { versao: VERSION, folhas: homeSheets(outside.data, id) });
}
