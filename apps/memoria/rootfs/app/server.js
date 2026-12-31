// MemorIA app server.
// - Serves the notebook UI through Home Assistant ingress.
// - Keeps notebooks ("blocos") and pages in /data/memoria.db (shared/database.js) and pushes every
//   change live to all open screens.
// - Reads pasted messages and photos with the AI configured in Home Assistant.
// - Falar (speech-to-text of Home Assistant) and the Conversa with the AI.
// - Publishes sensor.memoria_agora with what is "on" right now.
// - Exports, backups in share/memoria, imports and automatic versions.
// - Mais › Relatório: the blocks and their sheets as a page and as a PDF.
// - Integrações › CorrerIA: the tools (read and write the blocks) for the WhatsApp, the Claude and the Gemini.
// - De quem é: the people of the house (person.* of Home Assistant) and the person using each screen, whose Agora
//   shows only their blocks and everyone's.
import "./receive.js";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { withMemories } from "./ai/ai.js";
import * as aiMemory from "./shared/ai-memory.js";
import { VERSION } from "./helpers/version.js";
import { ROUTE as TOOLS_ROUTE } from "./shared/correria.js";
import { ROUTE as NOW_ROUTE, NOTES_ROUTE, SHEETS_ROUTE } from "./integrations/shared-now.js";
import { MANUAL, options } from "./ai/tools.js";
import { appsDialogs } from "./integrations/app-windows.js";
import { allowed, endsWithIt, log, SEC_HEADERS, sendJson } from "./shared/http.js";
import { listenScreens } from "./shared/session.js";
import {
  DEV, PORT, TOKEN, DATA_DIR, SHARE_DIR, store, outside, historyLog, ha, ai, voice, sensor, usage, backups, photos, correriaOn, notebook, nbOn,
  shoppingOn, MEMORY_FILE, accountOf, access, refreshTables,
} from "./services/context.js";
import { lookAt, correria, voices, recordings, recordScreen, integration, inventaria, broadcast } from "./services/wiring.js";
import { featuresHere, notebookScreen, noteScreen } from "./integrations/notebook-screen.js";
import { Session } from "./routes/session.js";
import { autoBackup } from "./services/settings.js";
import { handleTools, handleNow, handleNotes, handleSheets } from "./routes/other-apps.js";
import { internalError, fromScreen } from "./routes/http.js";
import { setCountry } from "./shared/phone-codes.js";
if (!TOKEN) log.error("Sem SUPERVISOR_TOKEN. O homeassistant_api está ligado no MemorIA?");
if (!store.arquivo.naoAbriu) historyLog.seed(store.data); // a casa que não abriu não tira do histórico as folhas dela
store.onText = (page, before, who) => {
  historyLog.wroteOut(page, before, who);
  if (store.data.app.fotos_ia) lookAt.logo(LOOK_MS);
};
store.onMark = (block) => historyLog.didMark(block);
store.onLeft = (block) => historyLog.didLeave(block);
for (const x of store.guardados.itens) if (x.tipo === "bloco") historyLog.didLeave(x.bloco); // os apagados antes desta versão
backups.limpar();
// Opções › Procurar nas fotos
const LOOK_MS = (DEV && Number(process.env.MEMORIA_OLHAR_MS)) || undefined;
// The Claude and the Gemini of the CorrerIA in the AI selects, with this option on (shared/correria.js)
ai.manual = MANUAL; // «Como faço para…?», com o DOCS.md e as opções de agora
ai.ligado = async () => options(store);
ai.correria = correria;
// The Gemini and the ChatGPT of the CorrerIA in the Falar too, for who chooses it (shared/voice.js)
voice.central = correria.toSpeak(usage);
withMemories(() => aiMemory.memoriaText(MEMORY_FILE));

ha.on("ready", async () => {
  try {
    const config = await ha.send({ type: "get_config" });
    if (config && config.time_zone && process.env.TZ !== config.time_zone) {
      process.env.TZ = config.time_zone;
      log.info(`Fuso horário: ${config.time_zone}`);
    }
    setCountry(config && config.country); // o código do telefone dos botões de ligar
  } catch (err) {
    log.warn(`get_config falhou: ${err.message}`);
  }
  sensor.publish(true);
  access.conferir(0).catch((err) => log.warn(`Quem abre: ${err.message}`));
  recordings.resume(); // A conversa que estava sendo escrita quando o app fechou
});
// com a pilha: só a mensagem não diz de onde veio
process.on("unhandledRejection", (err) => log.warn(`Rejeição não tratada: ${err && err.stack ? err.stack : err}`));

const server = http.createServer((req, res) => {
  // the other apps of Home Assistant (the CorrerIA) come through the internal network, with the key
  if (req.url.split("?")[0] === NOW_ROUTE) {
    handleNow(req, res).catch((err) => {
      log.warn(`Integração: ${err.message}`);
      if (!res.headersSent) sendJson(res, 500, { erro: "Não deu certo." });
    });
    return;
  }
  if ([NOTES_ROUTE, SHEETS_ROUTE].includes(req.url.split("?")[0])) {
    try {
      (req.url.split("?")[0] === NOTES_ROUTE ? handleNotes : handleSheets)(req, res);
    } catch (err) {
      log.warn(`Integração: ${err.message}`);
      if (!res.headersSent) sendJson(res, 500, { erro: "Não deu certo." });
    }
    return;
  }
  if (req.url.split("?")[0] === TOOLS_ROUTE) {
    handleTools(req, res).catch((err) => {
      log.warn(`CorrerIA: ${err.message}`);
      if (!res.headersSent) sendJson(res, 500, { erro: "Não deu certo." });
    });
    return;
  }
  if (!allowed(req, DEV)) {
    res.writeHead(403).end("Forbidden");
    return;
  }
  access.entrar(req, res, accountOf(req.headers), SEC_HEADERS, () => fromScreen(req, res)).catch((err) => internalError(res, err));
});

listenScreens(server, { permitido: (req) => allowed(req, DEV), acesso: access, usuarioDe: accountOf, log, nova: (ws, req) => (noteScreen(req), new Session(ws, req.headers)) });

server.listen(PORT, () => log.info(`MemorIA ${VERSION} ouvindo na porta ${PORT}${DEV ? " (modo dev)" : ""}`));
// the file of the CorrerIA with this version and address (or none, when off)
correria.publish();
// the file of the other apps (the CronologIA), always
integration.publish();
ha.start();
sensor.start();
inventaria.start(); // Os cômodos e os equipamentos do InventarIA, com as opções ligadas
// O Gemini Notebook: o estado.json do CorrerIA olhado a cada 15 s (mudou, as telas ouvem e o correria.json diz se está conectado) e, a cada hora, o
// «Mandar de novo quando mudar» (uma vez por semana no máximo, só se o texto mudou)
let nbSeen = JSON.stringify(notebookScreen());
let seenFeatures = JSON.stringify(featuresHere());
let purchasesSeen = shoppingOn();
const whatIsWritten = () => JSON.stringify([voices.segundos() > 0, appsDialogs(path.dirname(SHARE_DIR))]);
let writeWatched = whatIsWritten();
const nbLook = () => {
  try {
    const now = JSON.stringify(notebookScreen());
    if (now !== nbSeen) broadcast({ kind: "notebook", notebook: JSON.parse(now) });
    nbSeen = now;
    const hasShopping = shoppingOn();
    if (hasShopping !== purchasesSeen) broadcast({ kind: "compras", on: hasShopping });
    // e o CorrerIA sabe o que está ligado aqui (o Gemini Notebook, o EconomIA e, 1.131.0, um bloco com o Cardápio da semana)
    const features = JSON.stringify(featuresHere());
    if (features !== seenFeatures && correriaOn()) correria.publish();
    seenFeatures = features;
    purchasesSeen = hasShopping;
    // A chave do Gemini posta ou tirada no CorrerIA, e a CronologIA e o ResolvIA que chegaram; e a gravação que parou
    const writes = whatIsWritten();
    if (writes !== writeWatched) broadcast(recordScreen());
    writeWatched = writes;
    recordings.olhar();
  } catch (err) {
    log.warn(`Gemini Notebook: ${err.message}`);
  }
};
const nbReview = () => {
  try {
    if (nbOn() && notebook.revise(outside.data, { cats: store.data.app.cats_off !== true }).length) nbLook();
  } catch (err) {
    log.warn(`Gemini Notebook: ${err.message}`);
  }
};
setInterval(nbLook, Number(process.env.MEMORIA_NB_OLHAR_MS) || 15000).unref();
setInterval(nbReview, 3600000).unref();
// O Home Assistant que reiniciou esquece os sensores; a cada 5 minutos, o sensor.memoria_agora
// sumido manda todos de novo, também o do Uso da IA
setInterval(() => sensor.check().then((cameBack) => cameBack && usage.enabled() && usage.publish()).catch(() => {}), (DEV && Number(process.env.MEMORIA_SENSORES_MS)) || 5 * 60 * 1000).unref();
// Quem abre, para os outros apps e o menu do Home Assistant; e quem deixou de administrar
setInterval(() => access.conferir().catch((err) => log.warn(`Quem abre: ${err.message}`)), 60000).unref();
access.publish();
// Ao abrir e a cada hora, os apagados que fizeram 30 dias; o Criar backup sozinho, 1 minuto depois de abrir e a cada hora
const cleanDeleted = () => {
  if (store.arquivo.naoAbriu) return;
  store.guardados.limpa(store.data);
  store.guardados.gravar();
  if (store.guardados.faltaLer.size) return; // sem saber quais são os apagados, nenhuma foto sai
  // E as fotos que nenhuma folha, nenhum apagado e nenhuma versão usa
  photos.limpa(() => [
    ...store.data.pages.map((p) => p.text),
    ...store.guardados.itens.flatMap((x) => x.folhas.map((p) => p.text)),
    ...[...store.guardados.folhas.values()].flat().map((v) => v.text),
    ...(fs.existsSync(store.versionsDir) ? fs.readdirSync(store.versionsDir).map((n) => fs.readFileSync(path.join(store.versionsDir, n), "utf8")) : []),
  ]);
};
for (const n of fs.existsSync(DATA_DIR) ? fs.readdirSync(DATA_DIR) : []) if (/^importar-[a-f0-9]{12}\.tmp$/.test(n)) fs.rmSync(path.join(DATA_DIR, n), { force: true }); // cortado no meio
cleanDeleted();
setInterval(cleanDeleted, 3600000).unref();
// A cópia do dia do banco (memoria-copia.db), ao abrir e a cada hora (ela sai quando a de antes fez um dia)
store.dailyBackup();
setInterval(() => store.dailyBackup(), 3600000).unref();
lookAt.logo(60000); // As que ficaram sem descrição (o app reiniciou, a IA não respondeu), também de 10 em 10 minutos
setInterval(() => lookAt.passes(), 600000).unref();
setTimeout(autoBackup, (DEV && Number(process.env.MEMORIA_BACKUP_MS)) || 60000).unref();
setInterval(autoBackup, 3600000).unref();
setTimeout(nbReview, 60000).unref();
setTimeout(refreshTables, (DEV && Number(process.env.MEMORIA_TABELAS_MS)) || 60000).unref();
setInterval(refreshTables, 3600000).unref(); // de hora em hora, o LiveTables vê se passou um dia
endsWithIt(server, () => store.flush(), () => historyLog.gravar(), () => ha.stop());
