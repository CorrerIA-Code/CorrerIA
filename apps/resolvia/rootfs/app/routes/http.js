// Cada endereço do app e quem responde por ele.
import { fileURLToPath } from "node:url";
import { NAO_DEU } from "../integrations/error-phrase.js";
import { ROTA as ROTA_ACESSO } from "../shared/access.js";
import { lembrarTela } from "../shared/correria.js";
import { arquivosDaTela, log, sendJson } from "../shared/http.js";
import { ha, acesso, TELA_ARQ, correria, usuarioDe } from "../services/context.js";
import { handleData, handleImport } from "./data.js";
import { handleExtract, handleChat, handleVoice } from "./ai.js";
import { handlePhotoUp, handlePhotoGet } from "./photos.js";
import { handleReport } from "./report.js";
import { publishPresence } from "../integrations/presence.js";

const WWW = fileURLToPath(new URL("../www", import.meta.url));
const telaEstatica = arquivosDaTela(WWW, ["resolvia", "select-sheet", "ha-theme"]);

export const naoFoi = (res) => (err) => { log.warn(`HTTP: ${err.message}`); if (!res.headersSent) sendJson(res, 500, { error: NAO_DEU, erro: NAO_DEU }); };

/** Um pedido da tela, de quem abre o ResolvIA. */
export function daTela(req, res, url) {
  const safeAsync = (fn) => ha.pedido(fn).catch(naoFoi(res));
  if (url.pathname === ROTA_ACESSO) return safeAsync(() => acesso.rota(req, res, usuarioDe(req.headers), sendJson));
  // A tela no navegador (o ingress diz a cada pedido); mudou, o correria.json é gravado de novo
  if (lembrarTela(req.headers, TELA_ARQ).mudou) {
    correria.publish();
    publishPresence(); // A tela também no integracao.json (o InventarIA abre a janela Novo item daqui)
  }
  if (url.pathname === "/api/extract" && req.method === "POST") return handleExtract(req, res);
  if (url.pathname === "/api/chat" && req.method === "POST") return handleChat(req, res);
  if (url.pathname === "/api/voice" && req.method === "POST") return safeAsync(() => handleVoice(req, res));
  if (url.pathname === "/api/photo" && req.method === "POST") return handlePhotoUp(req, res);
  const foto = url.pathname.match(/^\/api\/photo\/([a-f0-9]{16}\.(?:jpg|png|pdf))$/);
  if (foto && (req.method === "GET" || req.method === "HEAD")) return handlePhotoGet(foto[1], req, res, url.searchParams.get("baixar") === "1");
  const exp = url.pathname.match(/^\/api\/export\/(json|csv|zip|banco)$/);
  if (exp && req.method === "GET") return safeAsync(() => handleData(exp[1], res, usuarioDe(req.headers)));
  if (url.pathname === "/api/import" && req.method === "POST") return handleImport(req, res);
  if ((url.pathname === "/relatorio" || url.pathname === "/relatorio.pdf") && req.method === "GET") {
    return ha.pedido(() => handleReport(url, res, url.pathname.endsWith(".pdf"))).catch((err) => {
      const naoAbriu = err.code === "nao_abriu";
      log.warn(`Relatório: ${err.message}`);
      if (!res.headersSent) res.writeHead(naoAbriu ? 502 : 500, { "Content-Type": "text/plain; charset=utf-8" }).end(naoAbriu ? err.message : "Não deu para montar o relatório.");
    });
  }
  return telaEstatica(req, res, url);
}
