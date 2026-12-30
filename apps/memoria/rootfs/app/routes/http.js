// Cada endereço do app e quem responde por ele.
import { fileURLToPath } from "node:url";
import { ROUTE as ACCESS_ROUTE } from "../shared/access.js";
import { screenFiles, log, parseUrl, noAddress, sendJson } from "../shared/http.js";
import { noteScreen } from "../integrations/notebook-screen.js";
import { accountOf, access } from "../services/context.js";
import { handleChat, handleExtract, handleRecipe, handleVoice, handleWrite } from "./ai.js";
import { handleExport, handleImport } from "./data.js";
import { handleNewPhoto, handlePhoto, handleEmojis } from "./photos.js";
import { handleReport, handleWifiPdf } from "./report.js";

const WWW = fileURLToPath(new URL("../www", import.meta.url));
const staticScreen = screenFiles(WWW, ["memoria", "select-sheet", "ha-theme"]);

/** um erro numa rota vira 500, sem derrubar o app */
export function internalError(res, err) {
  log.warn(`HTTP: ${err && err.stack ? err.stack : err}`);
  if (!res.headersSent) sendJson(res, 500, { erro: "Não consegui fazer isso. Tente de novo." });
}

/** Um pedido da tela, de quem abre o MemorIA. */
export function fromScreen(req, res) {
  noteScreen(req);
  const url = parseUrl(req.url);
  if (!url) return noAddress(res);
  // também o que a função joga antes da promessa
  const safe = async (fn) => {
    try { return await fn(); } catch (err) { return internalError(res, err); }
  };
  if (url.pathname === ACCESS_ROUTE) return safe(() => access.rota(req, res, accountOf(req.headers), sendJson));
  if (url.pathname === "/api/extract" && req.method === "POST") return safe(() => handleExtract(req, res));
  if (url.pathname === "/api/chat" && req.method === "POST") return safe(() => handleChat(req, res));
  if (url.pathname === "/api/import" && req.method === "POST") return safe(() => handleImport(req, res));
  if (url.pathname === "/api/voice" && req.method === "POST") return safe(() => handleVoice(req, res));
  if (url.pathname === "/api/gravar" && req.method === "POST") return safe(() => handleWrite(url, req, res));
  if (url.pathname === "/api/foto" && req.method === "POST") return safe(() => handleNewPhoto(req, res));
  if (url.pathname === "/api/receita" && req.method === "POST") return safe(() => handleRecipe(req, res));
  const photo = url.pathname.match(/^\/foto\/([a-z0-9]{8})$/);
  if (photo && (req.method === "GET" || req.method === "HEAD")) return safe(() => handlePhoto(photo[1], req, res));
  const exp = url.pathname.match(/^\/api\/export\/(json|csv|zip|banco)$/);
  if (exp && req.method === "GET") return safe(() => handleExport(exp[1], res, accountOf(req.headers)));
  if (url.pathname === "/wifi.pdf" && req.method === "GET") return safe(() => handleWifiPdf(url, res, accountOf(req.headers)));
  if (url.pathname === "/relatorio/emojis" && req.method === "POST") return safe(() => handleEmojis(req, res));
  if ((url.pathname === "/relatorio" || url.pathname === "/relatorio.pdf") && req.method === "GET") {
    try {
      return handleReport(url, res, url.pathname.endsWith(".pdf"), accountOf(req.headers));
    } catch (err) {
      log.warn(`Relatório: ${err.message}`);
      if (!res.headersSent) res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" }).end("Não deu para montar o relatório.");
      return;
    }
  }
  return staticScreen(req, res, url);
}
