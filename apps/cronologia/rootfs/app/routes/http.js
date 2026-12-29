// Cada endereço do app e quem responde por ele.
import { fileURLToPath } from "node:url";
import { ROTA as ROTA_ACESSO } from "../shared/access.js";
import { arquivosDaTela, log, sendJson } from "../shared/http.js";
import { acesso, usuarioDe, pedido } from "../services/context.js";
import { handleChat, handleExtract, handleVoice } from "./ai.js";
import { handleAnexos } from "./attachments.js";
import { handleData, handleImport, handleExport } from "./data.js";
import { handleRelatorio, handleFolha } from "./report.js";
import { handleTagTouch } from "./tag-touch.js";
import { noteIngress } from "../integrations/presence.js";

const WWW = fileURLToPath(new URL("../www", import.meta.url));
const telaEstatica = arquivosDaTela(WWW, ["cronologia"]);

export const naoFoi = (res) => (err) => { log.warn(`HTTP: ${err.message}`); if (!res.headersSent) sendJson(res, 500, { erro: "Erro interno." }); };

/** Um pedido da tela, de quem abre o CronologIA. */
export function daTela(req, res, url) {
  const safeAsync = (fn) => pedido(fn).catch(naoFoi(res));
  noteIngress(req);
  if (url.pathname === ROTA_ACESSO) return safeAsync(() => acesso.rota(req, res, usuarioDe(req.headers), sendJson));
  if (url.pathname === "/api/extract" && req.method === "POST") return handleExtract(req, res);
  if (url.pathname === "/api/chat" && req.method === "POST") return handleChat(req, res);
  if (url.pathname === "/api/voice" && req.method === "POST") return handleVoice(req, res);
  if (url.pathname === "/api/export/ics" && req.method === "GET") return safeAsync(() => handleExport(url, res));
  if (url.pathname === "/api/relatorio" && req.method === "GET") return safeAsync(() => handleRelatorio(url, res, false));
  if (url.pathname === "/api/relatorio.pdf" && req.method === "GET") return safeAsync(() => handleRelatorio(url, res, true));
  if ((url.pathname === "/api/folha-medica" || url.pathname === "/api/folha-medica.pdf") && req.method === "GET") return safeAsync(() => handleFolha(url, res, url.pathname.endsWith(".pdf")));
  const exp = url.pathname.match(/^\/api\/export\/(json|csv|zip|banco)$/);
  if (exp && req.method === "GET") return safeAsync(() => handleData(exp[1], res, usuarioDe(req.headers)));
  if (url.pathname === "/api/etiqueta/toque") return safeAsync(() => handleTagTouch(req, res));
  if (url.pathname === "/api/import" && req.method === "POST") return handleImport(req, res);
  if (url.pathname === "/api/anexos" || url.pathname.startsWith("/api/anexos/")) return safeAsync(() => handleAnexos(req, res, url));
  return telaEstatica(req, res, url);
}
