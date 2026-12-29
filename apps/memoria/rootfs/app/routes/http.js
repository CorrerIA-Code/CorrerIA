// Cada endereço do app e quem responde por ele.
import { fileURLToPath } from "node:url";
import { ROTA as ACCESS_ROUTE } from "../shared/access.js";
import { arquivosDaTela, log, parseUrl, semEndereco, sendJson } from "../shared/http.js";
import { notarTela } from "../integrations/notebook-screen.js";
import { usuarioDe, acesso } from "../services/context.js";
import { handleChat, handleExtract, handleReceita, handleVoice, handleGravar } from "./ai.js";
import { handleExport, handleImport } from "./data.js";
import { handleFotoNova, handleFoto, handleEmojis } from "./photos.js";
import { handleReport, handleWifiPdf } from "./report.js";

const WWW = fileURLToPath(new URL("../www", import.meta.url));
const telaEstatica = arquivosDaTela(WWW, ["memoria", "select-sheet", "ha-theme"]);

/** um erro numa rota vira 500, sem derrubar o app */
export function erroInterno(res, err) {
  log.warn(`HTTP: ${err && err.stack ? err.stack : err}`);
  if (!res.headersSent) sendJson(res, 500, { erro: "Erro interno." });
}

/** Um pedido da tela, de quem abre o MemorIA. */
export function daTela(req, res) {
  notarTela(req);
  const url = parseUrl(req.url);
  if (!url) return semEndereco(res);
  // também o que a função joga antes da promessa
  const seguro = async (fn) => {
    try { return await fn(); } catch (err) { return erroInterno(res, err); }
  };
  if (url.pathname === ACCESS_ROUTE) return seguro(() => acesso.rota(req, res, usuarioDe(req.headers), sendJson));
  if (url.pathname === "/api/extract" && req.method === "POST") return seguro(() => handleExtract(req, res));
  if (url.pathname === "/api/chat" && req.method === "POST") return seguro(() => handleChat(req, res));
  if (url.pathname === "/api/import" && req.method === "POST") return seguro(() => handleImport(req, res));
  if (url.pathname === "/api/voice" && req.method === "POST") return seguro(() => handleVoice(req, res));
  if (url.pathname === "/api/gravar" && req.method === "POST") return seguro(() => handleGravar(url, req, res));
  if (url.pathname === "/api/foto" && req.method === "POST") return seguro(() => handleFotoNova(req, res));
  if (url.pathname === "/api/receita" && req.method === "POST") return seguro(() => handleReceita(req, res));
  const foto = url.pathname.match(/^\/foto\/([a-z0-9]{8})$/);
  if (foto && (req.method === "GET" || req.method === "HEAD")) return seguro(() => handleFoto(foto[1], req, res));
  const exp = url.pathname.match(/^\/api\/export\/(json|csv|zip|banco)$/);
  if (exp && req.method === "GET") return seguro(() => handleExport(exp[1], res, usuarioDe(req.headers)));
  if (url.pathname === "/wifi.pdf" && req.method === "GET") return seguro(() => handleWifiPdf(url, res, usuarioDe(req.headers)));
  if (url.pathname === "/relatorio/emojis" && req.method === "POST") return seguro(() => handleEmojis(req, res));
  if ((url.pathname === "/relatorio" || url.pathname === "/relatorio.pdf") && req.method === "GET") {
    try {
      return handleReport(url, res, url.pathname.endsWith(".pdf"), usuarioDe(req.headers));
    } catch (err) {
      log.warn(`Relatório: ${err.message}`);
      if (!res.headersSent) res.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" }).end("Não deu para montar o relatório.");
      return;
    }
  }
  return telaEstatica(req, res, url);
}
