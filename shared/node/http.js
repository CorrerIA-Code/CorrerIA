// O HTTP dos três apps em Node: quem pode entrar, os cabeçalhos, as respostas (JSON, arquivos, gzip) e os arquivos da tela.
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { csp } from "./seguranca.js";

const stamp = () => new Date().toISOString().replace("T", " ").slice(0, 19);
/** O registro do app (o log que o Home Assistant mostra). */
export const log = {
  info: (m) => console.log(`${stamp()} INFO ${m}`),
  warn: (m) => console.warn(`${stamp()} WARNING ${m}`),
  error: (m) => console.error(`${stamp()} ERROR ${m}`),
};

const INGRESS_IPS = new Set(["172.30.32.2"]);
/** Só o ingress do Home Assistant (e quem desenvolve) chega à tela e aos dados. */
export function allowed(req, dev = false) {
  if (dev) return true;
  const ip = (req.socket.remoteAddress || "").replace(/^::ffff:/, "");
  return INGRESS_IPS.has(ip);
}

export const SEC_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "same-origin",
  "Permissions-Policy": "geolocation=(), payment=(), usb=(), camera=(self), microphone=(self)",
  "Cross-Origin-Resource-Policy": "same-origin",
};
const HTML_CSP = csp("", { connect: "ws: wss:" });

const acceptsGzip = (req) => /\bgzip\b/i.test(String((req && req.headers && req.headers["accept-encoding"]) || ""));
export const parseUrl = (u) => {
  try {
    return new URL(u || "/", "http://x");
  } catch {
    return null;
  }
};
export const semEndereco = (res) => void res.writeHead(400, { "Content-Type": "text/plain; charset=utf-8" }).end("Endereço inválido.");
const etagMatch = (req, etag) => String((req && req.headers && req.headers["if-none-match"]) || "").split(",").some((t) => t.trim().replace(/^W\//, "") === etag.replace(/^W\//, ""));
const gzipAsync = (buf, opts = {}) => new Promise((ok, falhou) => zlib.gzip(buf, opts, (err, gz) => (err ? falhou(err) : ok(gz))));

export function sendJson(res, status, obj) {
  // uma resposta só: com o gzip assíncrono, um 500 de um erro depois não passa na frente da resposta que já saiu
  if (res.headersSent || res.respondendo) return;
  res.respondendo = true;
  const body = Buffer.from(JSON.stringify(obj));
  const headers = { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", Vary: "Accept-Encoding", ...SEC_HEADERS };
  const enviar = (corpo, extra) => {
    if (res.writableEnded || res.destroyed) return;
    res.writeHead(status, { ...headers, ...extra, "Content-Length": corpo.length });
    res.end(corpo);
  };
  if (body.length < 1024 || !acceptsGzip(res.req)) return enviar(body);
  gzipAsync(body, { level: 1 }).then((gz) => enviar(gz, { "Content-Encoding": "gzip" }), () => enviar(body));
}

export function download(res, body, type, name) {
  res.writeHead(200, { "Content-Type": type, "Content-Length": body.length, "Content-Disposition": `attachment; filename="${name}"`, "Cache-Control": "no-store", ...SEC_HEADERS });
  res.end(body);
}

const JS = "text/javascript; charset=utf-8";
const HTML = "text/html; charset=utf-8";
const gzipCache = new Map(); // arquivo -> {key, gz}

/** Os arquivos da tela: a página, os js (nomes sem a extensão) e as letras; o resto é 404. -> (req, res, url) */
export function arquivosDaTela(www, nomes) {
  const FILES = { "/": ["index.html", HTML], "/index.html": ["index.html", HTML], ...Object.fromEntries(nomes.map((n) => [`/${n}.js`, [`${n}.js`, JS]])) };
  return (req, res, url) => {
    const font = url.pathname.match(/^\/fonts\/([a-z0-9-]+\.woff2)$/);
    const file = font ? [`fonts/${font[1]}`, "font/woff2", true] : FILES[url.pathname];
    if (!file || (req.method !== "GET" && req.method !== "HEAD")) return void res.writeHead(404).end("Not found");
    const full = path.join(www, file[0]);
    fs.stat(full, (err, st) => {
      if (err) return void res.writeHead(404).end("Not found");
      const etag = `W/"${st.size.toString(16)}-${Math.trunc(st.mtimeMs).toString(16)}"`;
      const headers = {
        "Content-Type": file[1],
        "Cache-Control": file[2] ? "public, max-age=604800" : "no-cache",
        ETag: etag,
        Vary: "Accept-Encoding",
        ...SEC_HEADERS,
        ...(file[1] === HTML ? { "Content-Security-Policy": HTML_CSP } : {}),
      };
      if (etagMatch(req, etag)) return void res.writeHead(304, headers).end();
      if (st.size >= 1024 && !file[2] && acceptsGzip(req)) return mandaComprimido(req, res, full, st, headers);
      res.writeHead(200, { ...headers, "Content-Length": st.size });
      if (req.method === "HEAD") return res.end();
      fs.createReadStream(full).on("error", () => { if (!res.headersSent) res.writeHead(404); res.end(); }).pipe(res);
    });
  };
}

/** Um pedido comprime; os que chegam junto esperam o mesmo resultado. */
function mandaComprimido(req, res, full, st, headers) {
  const key = `${st.size}-${st.mtimeMs}`;
  let hit = gzipCache.get(full);
  if (!hit || hit.key !== key) {
    hit = { key, gz: fs.promises.readFile(full).then((buf) => gzipAsync(buf)) };
    hit.gz.catch(() => { if (gzipCache.get(full) === hit) gzipCache.delete(full); });
    gzipCache.set(full, hit);
  }
  hit.gz.then((gz) => {
    if (res.writableEnded || res.destroyed) return;
    res.writeHead(200, { ...headers, "Content-Encoding": "gzip", "Content-Length": gz.length });
    res.end(req.method === "HEAD" ? undefined : gz);
  }, () => { if (!res.headersSent) res.writeHead(404); res.end("Not found"); });
}

/** O fim do programa: guarda o que falta, para o que está andando e sai. parar: o que roda antes de o servidor fechar. */
export function encerraCom(server, ...parar) {
  const shutdown = () => {
    log.info("Encerrando…");
    for (const fn of parar) fn();
    server.close();
    setTimeout(() => process.exit(0), 300);
  };
  process.on("SIGTERM", shutdown);
  process.on("SIGINT", shutdown);
}
