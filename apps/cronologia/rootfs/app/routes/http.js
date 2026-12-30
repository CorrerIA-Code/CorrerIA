// Cada endereço do app e quem responde por ele.
import { fileURLToPath } from "node:url";
import { ROUTE as ROTA_ACESSO } from "../shared/access.js";
import { screenFiles, log, sendJson } from "../shared/http.js";
import { access, accountOf, request } from "../services/context.js";
import { handleChat, handleExtract, handleVoice } from "./ai.js";
import { handleAttachments } from "./attachments.js";
import { handleData, handleImport, handleExport } from "./data.js";
import { handleReport, handleSheet } from "./report.js";
import { handleTagTouch } from "./tag-touch.js";
import { noteIngress } from "../integrations/presence.js";

const WWW = fileURLToPath(new URL("../www", import.meta.url));
const staticScreen = screenFiles(WWW, ["cronologia"]);

export const didNotGo = (res) => (err) => { log.warn(`HTTP: ${err.message}`); if (!res.headersSent) sendJson(res, 500, { erro: "Não consegui fazer isso. Tente de novo." }); };

/** Um pedido da tela, de quem abre o CronologIA. */
export function fromScreen(req, res, url) {
  const safeAsync = (fn) => request(fn).catch(didNotGo(res));
  noteIngress(req);
  if (url.pathname === ROTA_ACESSO) return safeAsync(() => access.rota(req, res, accountOf(req.headers), sendJson));
  if (url.pathname === "/api/extract" && req.method === "POST") return handleExtract(req, res);
  if (url.pathname === "/api/chat" && req.method === "POST") return handleChat(req, res);
  if (url.pathname === "/api/voice" && req.method === "POST") return handleVoice(req, res);
  if (url.pathname === "/api/export/ics" && req.method === "GET") return safeAsync(() => handleExport(url, res));
  if (url.pathname === "/api/relatorio" && req.method === "GET") return safeAsync(() => handleReport(url, res, false));
  if (url.pathname === "/api/relatorio.pdf" && req.method === "GET") return safeAsync(() => handleReport(url, res, true));
  if ((url.pathname === "/api/folha-medica" || url.pathname === "/api/folha-medica.pdf") && req.method === "GET") return safeAsync(() => handleSheet(url, res, url.pathname.endsWith(".pdf")));
  const exp = url.pathname.match(/^\/api\/export\/(json|csv|zip|banco)$/);
  if (exp && req.method === "GET") return safeAsync(() => handleData(exp[1], res, accountOf(req.headers)));
  if (url.pathname === "/api/etiqueta/toque") return safeAsync(() => handleTagTouch(req, res));
  if (url.pathname === "/api/import" && req.method === "POST") return handleImport(req, res);
  if (url.pathname === "/api/anexos" || url.pathname.startsWith("/api/anexos/")) return safeAsync(() => handleAttachments(req, res, url));
  return staticScreen(req, res, url);
}
