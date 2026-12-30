// O portão: a única porta do site. Quem não entrou só vê a página de entrar. Quem entrou vê a casca (a página em volta do app, no
// lugar da do Home Assistant), e cada pedido da tela segue para o app como o Home Assistant mandaria: do mesmo endereço de rede e com
// quem é a pessoa nos cabeçalhos. Sem senha passam só o WhatsApp e o conector MCP, que têm a conferência deles no CorrerIA.
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { APPS, ROOT, shellUi, ofShell, ofPanel } from "./apps.js";
import { DEMO_CSP, DEMO_DAYS } from "./demo.js";
import { Refusal, PASSWORD_MIN, SESSION_DAYS } from "./people.js";
import { NAME, TEXT } from "./text-sizes.js";
import { fromWatch } from "./watch.js";
import { tagTouch } from "./tag-touch.js";

const WWW = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "www");
const HERE = `${ROOT}/-`; // as páginas do próprio site: nenhum app usa este nome
const KINDS = { ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".woff2": "font/woff2", ".png": "image/png", ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json" };
const HOP_HEADERS = new Set(["connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade", "proxy-connection"]);
/** Só o Home Assistant (aqui, o portão) diz quem é a pessoa: o que vier de fora com estes nomes não passa. */
const LOCAL_ONLY = /^(?:x-remote-user|x-ingress|x-hass|x-supervisor|x-forwarded|x-real-ip|forwarded$|cf-)/;
/** O que os outros apps e o CorrerIA pedem entre si, com chave, pela rede de dentro: pela internet, não. */
const FROM_INSIDE = /^\/+api\/+(?:integracao|central)(?:\/|$)/i;
const OPEN_ONES = new Set(["/ajudante/entrar", "/ajudante/vez", "/webhook", "/mcp", "/registrar", "/token", "/autorizar", "/autorizar/estado",
  "/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp", "/.well-known/oauth-authorization-server",
  "/.well-known/oauth-authorization-server/mcp", "/.well-known/openid-configuration", "/.well-known/openid-configuration/mcp"]);
const OF_HA = /^\/(?:config|calendar|todo|profile|lovelace|history|logbook|energy|media-browser|developer-tools|home|map)(?:\/|$)/;
const CSP = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'";
const SO_HTTPS = { "strict-transport-security": "max-age=31536000" };
const INSURANCE = { "x-content-type-options": "nosniff", "referrer-policy": "same-origin", "content-security-policy": CSP, "x-frame-options": "DENY", "permissions-policy": "camera=(self), microphone=(self), geolocation=(self), clipboard-write=(self)" };

/** Um corpo num pedido que não leva corpo, ou de um jeito que o app não sabe onde acaba. */
export const misplacedBody = ({ method, headers }) => {
  if (["POST", "PUT", "PATCH"].includes(method)) return false;
  return !!headers["transfer-encoding"] || (method !== "DELETE" && Number(headers["content-length"] || 0) !== 0);
};
const brand = (login) => crypto.createHash("sha256").update(String(login)).digest("hex").slice(0, 16);
const html = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const noScript = (d) => JSON.stringify(d).replace(/[<>&\u2028\u2029]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, "0")}`);

/** O aparelho, para a pessoa reconhecer na lista: «Chrome no Android». */
export function deviceOf(ua) {
  const t = String(ua || "");
  const where = /iPhone/.test(t) ? "iPhone" : /iPad/.test(t) ? "iPad" : /Android/.test(t) ? "Android" : /Windows/.test(t) ? "Windows" : /Mac OS X/.test(t) ? "Mac" : /Linux/.test(t) ? "Linux" : "";
  const with_ = /CorrerIA\//.test(t) ? "Aplicativo" : /Edg\//.test(t) ? "Edge" : /OPR\//.test(t) ? "Opera" : /SamsungBrowser/.test(t) ? "Samsung Internet" : /Firefox\//.test(t) ? "Firefox" : /Chrome\/|CriOS/.test(t) ? "Chrome" : /Safari\//.test(t) ? "Safari" : "Navegador";
  return where ? `${with_} no ${where}` : with_;
}

export class Gate {
  /**
   * apps: os de montar(); pessoas: Pessoas; logins(): os logins do Home Assistant ([{id, nome, admin}]), ou null sem resposta;
   * share: a pasta comum (quem abre cada app); tunel: o endereço da porta do túnel do CorrerIA; site: https://…; casa: a
   * Ligacao com o Home Assistant; acervo: a Casa, com as listas e as agendas do site; haNaTela: o endereço dele para quem usa, se for outro; ipDe: o cabeçalho com o endereço de quem chamou (só o que fica na frente deste site põe);
   * demo: a casa inventada (Demo), com os apps dela, ou null.
   */
  constructor({ apps, pessoas: peopleList, logins, share, tunel: tunnel, site, casa: home, acervo: collection, avisos: notices, haNaTela: haOnScreen = "", ipDe: ipOf = "", semHttps: noHttps = false, versao: version = "", demo = null, log = console.log }) {
    Object.assign(this, { apps, pessoas: peopleList, logins, share, tunel: tunnel, site, casa: home, acervo: collection, avisos: notices, ipDe: ipOf, semHttps: noHttps, versao: version, demo, log });
    this.telas = [...apps, ...(demo ? demo.apps : [])];
    this.outroHA = String(haOnScreen || "").replace(/\/+$/, "");
    this.cookie = noHttps ? "correria" : "__Host-correria";
    this.ligadas = new Set(); // as ligações abertas (WebSocket): {sessao, login, socket}
    this.servidor = http.createServer((req, res) => this.pedido(req, res).catch((e) => this._broke(res, e)));
    this.servidor.on("upgrade", (req, socket, head) => this.connection(req, socket, head).catch(() => socket.destroy()));
    this.servidor.requestTimeout = 60 * 60 * 1000; // um arquivo grande pode demorar; o alto do pedido tem o limite do Node
    this.servidor.maxConnections = 2000;
  }

  /** O endereço do Home Assistant para quem está na tela. */
  get haNaTela() {
    return this.outroHA || this.casa.endereco;
  }

  _broke(res, e) {
    if (e.codigo) return this._json(res, 400, { erro: e.message }); // uma recusa da house.js
    if (e instanceof Refusal) return this._json(res, e.status, { erro: e.message });
    this.log("Portão:", e.message);
    if (res.headersSent) return res.destroy();
    this._json(res, 500, { erro: "Algo deu errado aqui. Tente de novo." });
  }

  // ---- respostas
  _headers(length) {
    return { ...INSURANCE, ...(this.semHttps ? {} : SO_HTTPS), "cache-control": "no-store", "content-length": length };
  }

  _answer(res, status, body, hdr = {}) {
    const b = Buffer.isBuffer(body) ? body : Buffer.from(body);
    res.writeHead(status, { ...this._headers(b.length), ...hdr });
    res.end(res.semCorpo ? undefined : b);
  }

  _json(res, status, d, hdr = {}) {
    const b = Buffer.from(JSON.stringify(d));
    res.writeHead(status, { ...this._headers(b.length), ...hdr, "content-type": "application/json; charset=utf-8" });
    res.end(res.semCorpo ? undefined : b);
  }

  _go(res, to, hdr = {}) {
    this._answer(res, 302, "", { location: to, ...hdr });
  }

  _page(res, status, title, body, data = null, extra = {}) {
    this._answer(res, status, `<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light dark">
<title>${html(title)}</title><link rel="icon" href="${HERE}/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="${HERE}/icon-180.png"><link rel="manifest" href="${HERE}/site.webmanifest">
<meta name="theme-color" content="#fafafa" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#111111" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="${HERE}/site.css?v=${html(this.versao)}">${data ? `<script type="application/json" id="dados">${noScript(data)}</script>` : ""}</head>
${body}</html>`, { "content-type": "text/html; charset=utf-8", ...extra });
  }

  // ---- quem é
  _ip(req) {
    const v = this.ipDe && String(req.headers[this.ipDe] || "").split(",").pop().trim(); // o último é o que está logo na frente deste site
    return v || String(req.socket.remoteAddress || "").replace(/^::ffff:/, "");
  }

  _cookie(req, name = this.cookie) {
    for (const p of String(req.headers.cookie || "").split(";")) {
      const i = p.indexOf("=");
      if (i > 0 && p.slice(0, i).trim() === name) return p.slice(i + 1).trim();
    }
    return "";
  }

  _byCookie(key, days = SESSION_DAYS, name = this.cookie) {
    return { "set-cookie": `${name}=${key}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${key ? days * 86400 : 0}${this.semHttps ? "" : "; Secure"}` };
  }

  /** Os cookies de quem troca de casa neste navegador. O que os apps guardam nele é limpo: nada da casa demo aparece na de verdade, nem o
   *  contrário. A marca lembra que o demo passou por aqui, mesmo depois de a sessão dele acabar. */
  _homeSwap(key, demo) {
    const c = this._byCookie(key, demo ? DEMO_DAYS : SESSION_DAYS), m = this._byCookie(demo ? "1" : "", 400, `${this.cookie}-demo`);
    return { "set-cookie": [c["set-cookie"], m["set-cookie"]], "clear-site-data": '"storage"' };
  }

  /** O cookie de quem entra na casa de verdade. */
  _entered(req, key) {
    return this._cookie(req, `${this.cookie}-demo`) ? this._homeSwap(key, false) : this._byCookie(key);
  }

  /** {id (da sessão), login, nome, admin} de quem está na tela; null sem sessão, ou com o login desligado no Home Assistant. */
  async quem(req) {
    const key = this._cookie(req), d = this.demo && this.demo.sessao(key);
    return d || this.whoHas(this.pessoas.sessao(key));
  }

  /** A pessoa de uma sessão (people.js), como o Home Assistant a tem agora. */
  async whoHas(s) {
    if (!s) return null;
    const itemList = await this.logins();
    if (!itemList) return { ...s, admin: false };
    const u = itemList.find((x) => x.id === s.login);
    return u ? { ...s, nome: u.nome, admin: u.admin } : null;
  }

  /** O pedido veio deste site? Uma página de fora não manda nada em nome da pessoa. */
  _fromHere(req) {
    const o = req.headers.origin;
    if (!o || o === "null") return !o && !["cross-site", "same-site"].includes(String(req.headers["sec-fetch-site"] || ""));
    try {
      return new URL(o).host === req.headers.host;
    } catch {
      return false;
    }
  }

  /** A pessoa abre este app? A escolha é a do próprio app (Quem abre este app), que ele publica na pasta comum. */
  canOpen(app, who) {
    if (who.admin) return true;
    try {
      const d = JSON.parse(fs.readFileSync(path.join(this.share, app.id, "acesso.json"), "utf8"));
      return d.todos !== false || !Array.isArray(d.quem) || d.quem.includes(brand(who.login));
    } catch {
      return true; // sem a escolha publicada, quem decide é o app
    }
  }

  // ---- os pedidos
  async pedido(req, res) {
    res.semCorpo = req.method === "HEAD";
    const i = req.url.indexOf("?"), p = i < 0 ? req.url : req.url.slice(0, i), q = i < 0 ? "" : req.url.slice(i);
    if (!p.startsWith("/")) return this._answer(res, 400, "");
    if (OPEN_ONES.has(p.replace(/\/$/, "")) || /^\/alexa\/[\w-]{16}\.mp3$/.test(p)) return this._carryOver(req, res, this.tunel, req.url, { "cf-connecting-ip": this._ip(req), "x-forwarded-proto": "https" });
    if (p === "/") return this._go(res, ROOT + q);
    if (p === "/robots.txt") return this._answer(res, 200, "User-agent: *\nDisallow: /\n", { "content-type": "text/plain" });
    if (p === `${ROOT}/admin`) return this.daqui(req, res, "/admin", new URLSearchParams(q));
    if (p.startsWith(`${HERE}/`)) return this.daqui(req, res, p.slice(HERE.length), new URLSearchParams(q));
    const app = this.telas.find((a) => p.startsWith(`${a.tela}/`) || p === a.tela);
    if (app) return this.toApp(req, res, app, p.slice(app.tela.length) || "/", q);
    if (req.method !== "GET" && req.method !== "HEAD") return this._answer(res, 404, "");
    const dashboard = ofPanel(p + q);
    if (dashboard) return this._go(res, dashboard);
    const c = ofShell(p);
    const who = c || OF_HA.test(p) ? await this.quem(req) : null;
    if (c) {
      if (!who) return this._go(res, `${HERE}/entrar?voltar=${encodeURIComponent(p + q)}`, this._cookie(req) ? this._byCookie("") : {});
      return this._shellUi(res, who);
    }
    if (who && !who.demo && this.haNaTela) return this._go(res, this.haNaTela + p + q); // um endereço do Home Assistant, como /config/zone
    return this._page(res, 404, "Não achei esta página", `<body><main class="box"><h1>Não achei esta página</h1><a class="btn" href="${ROOT}">Abrir o CorrerIA</a></main></body>`);
  }

  _shellUi(res, who) {
    const apps = (who.demo ? this.demo.apps : this.apps).filter((a) => this.canOpen(a, who)).map((a) => ({ id: a.id, nome: a.nome, tela: `${a.tela}/`, endereco: shellUi(a.id) }));
    this._page(res, 200, "CorrerIA", `<body class="shell"><home-assistant></home-assistant><script type="module" src="${HERE}/shell.js?v=${html(this.versao)}"></script></body>`,
      { apps, pessoa: { id: who.login, nome: who.nome, admin: who.admin }, ha: who.demo ? "" : this.haNaTela, base: who.demo ? "ha" : this.casa.base, aparelhos: who.demo || !!this.casa.endereco, site: HERE, demo: !!who.demo });
  }

  // ---- os apps
  _forwardHeaders(req, app, who) {
    const h = {};
    for (const [k, v] of Object.entries(req.headers)) if (!HOP_HEADERS.has(k) && !LOCAL_ONLY.test(k)) h[k] = v;
    // o cookie deste site não chega aos apps
    const otherItems = String(h.cookie || "").split(";").filter((c) => c.trim() && !c.trim().startsWith(`${this.cookie}=`)).join(";").trim();
    if (otherItems) h.cookie = otherItems;
    else delete h.cookie;
    return { ...h, ...this._whose(req, app, who) };
  }

  /** Quem é a pessoa e por onde ela veio, como o Home Assistant diz aos apps. */
  _whose(req, app, who) {
    return { "x-ingress-path": app.tela, "x-forwarded-for": this._ip(req), "x-forwarded-proto": this.semHttps ? "http" : "https", "x-forwarded-host": req.headers.host || "",
      "x-remote-user-id": who.login, "x-remote-user-name": this._ascii(who.nome), "x-remote-user-display-name": this._ascii(who.nome) };
  }

  /** Um nome com acento num cabeçalho: em UTF-8, byte a byte, como o Home Assistant manda. */
  _ascii(t) {
    return Buffer.from(String(t).replace(/[\r\n\0]/g, " "), "utf8").toString("latin1");
  }

  _blocked(path) {
    let c;
    try {
      c = decodeURIComponent(path);
    } catch {
      return true; // um endereço que não se lê não passa
    }
    return FROM_INSIDE.test(c) || /(?:^|\/)\.\.(?:\/|$)/.test(c) || /[\\\0]/.test(c);
  }

  async toApp(req, res, app, path, q) {
    const who = await this.quem(req);
    if (!who) {
      const doc = ["document", "iframe"].includes(String(req.headers["sec-fetch-dest"] || "")) || /text\/html/.test(req.headers.accept || "");
      if (!doc) return this._json(res, 401, { erro: "Entre de novo no site." });
      return this._page(res, 401, "Entre de novo", `<body><main class="box"><h1>Entre de novo</h1><p>Faz tempo que este aparelho não abre o site.</p><a class="btn pri" href="${HERE}/entrar" target="_top">Entrar</a></main></body>`, null,
        { "x-frame-options": "SAMEORIGIN", "content-security-policy": CSP.replace("frame-ancestors 'none'", "frame-ancestors 'self'") });
    }
    if (!!app.demo !== !!who.demo || this._blocked(path)) return this._answer(res, 404, ""); // a casa demo e a de verdade nunca se cruzam
    if (!["GET", "HEAD", "OPTIONS"].includes(req.method) && !this._fromHere(req)) return this._json(res, 403, { erro: "Este pedido não veio do site." });
    if (app.demo) return this._ready(res, app, path);
    return this._carryOver(req, res, app.url, path + q, this._forwardHeaders(req, app, who), app);
  }

  /** Um app da casa demo: a página pronta, que não pergunta nada a servidor nenhum. */
  _ready(res, app, path) {
    const a = this.demo.arquivo(app, path);
    if (!a) return this._json(res, 404, { erro: "Não achei." });
    this._answer(res, 200, a.corpo, { "content-type": a.tipo, "cache-control": "no-cache", "x-frame-options": "SAMEORIGIN", "content-security-policy": DEMO_CSP });
  }

  /** Leva o pedido adiante, sem guardar nada, e traz a resposta. Cada um na sua ligação (agent: false): o que sobrasse de um pedido podia ser
   *  lido pelo app como outro pedido, com outra pessoa no nome. */
  _carryOver(req, res, base, path, hdr, app = null) {
    if (misplacedBody(req)) return this._json(res, 400, { erro: "Este pedido veio errado." }, { connection: "close" });
    const u = new URL(base);
    const h = app ? hdr : { ...Object.fromEntries(Object.entries(req.headers).filter(([k]) => !HOP_HEADERS.has(k) && !LOCAL_ONLY.test(k) && k !== "cookie")), ...hdr };
    return new Promise((end) => {
      const src = http.request({ host: u.hostname, port: u.port || 80, method: req.method, path: path, headers: h, agent: false }, (r) => {
        const back = Object.fromEntries(Object.entries(r.headers).filter(([k]) => !HOP_HEADERS.has(k)));
        if (app && !back["content-security-policy"] && !back["x-frame-options"]) back["x-frame-options"] = "SAMEORIGIN";
        res.writeHead(r.statusCode, back);
        r.pipe(res);
        r.on("error", () => res.destroy());
        r.on("close", end);
      });
      src.on("error", (e) => {
        end();
        if (res.headersSent || res.destroyed) return res.destroy();
        this.log(`Portão: ${app ? app.nome : "o CorrerIA"} não respondeu:`, e.message);
        const name = app ? app.nome : "CorrerIA";
        if (!/text\/html/.test(req.headers.accept || "")) return this._json(res, 502, { erro: `O ${name} não respondeu. Tente de novo.` });
        this._page(res, 502, `${name} não respondeu`, `<body><main class="box"><h1>O ${name} não respondeu</h1><p>Se ele acabou de ligar ou de atualizar, espere um minuto.</p><a class="btn pri" href="">Tentar de novo</a></main></body>`, null,
          { "x-frame-options": "SAMEORIGIN", "content-security-policy": CSP.replace("frame-ancestors 'none'", "frame-ancestors 'self'") });
      });
      res.on("close", () => src.destroy());
      req.on("error", () => src.destroy());
      req.pipe(src);
    });
  }

  async connection(req, socket, head) {
    socket.on("error", () => {});
    const deny = (n, t) => socket.end(`HTTP/1.1 ${n} ${t}\r\nConnection: close\r\nContent-Length: 0\r\n\r\n`);
    const i = req.url.indexOf("?"), p = i < 0 ? req.url : req.url.slice(0, i), q = i < 0 ? "" : req.url.slice(i);
    const app = this.telas.find((a) => p.startsWith(`${a.tela}/`));
    if (!app) return deny(404, "Not Found");
    const path = p.slice(app.tela.length);
    const who = await this.quem(req);
    if (!who) return deny(401, "Unauthorized");
    if (misplacedBody(req)) return deny(400, "Bad Request");
    if (app.demo || who.demo || !this._fromHere(req) || this._blocked(path)) return deny(403, "Forbidden"); // as páginas do demo não têm com quem falar
    const u = new URL(app.url);
    const src = http.request({ host: u.hostname, port: u.port || 80, path: path + q, agent: false, headers: { ...this._forwardHeaders(req, app, who), connection: "Upgrade", upgrade: req.headers.upgrade || "websocket" } });
    src.on("error", () => deny(502, "Bad Gateway"));
    src.on("response", (r) => {
      deny(r.statusCode, r.statusMessage || "");
      r.resume();
    });
    src.on("upgrade", (r, la, rest) => {
      const topEdge = [`HTTP/1.1 101 Switching Protocols`];
      for (let k = 0; k < r.rawHeaders.length; k += 2) topEdge.push(`${r.rawHeaders[k]}: ${r.rawHeaders[k + 1]}`);
      socket.write(`${topEdge.join("\r\n")}\r\n\r\n`);
      if (rest.length) socket.write(rest);
      if (head.length) la.write(head);
      const thisOne = { sessao: who.id, login: who.login, socket };
      this.ligadas.add(thisOne);
      const end = () => {
        this.ligadas.delete(thisOne);
        socket.destroy();
        la.destroy();
      };
      for (const s of [socket, la]) s.on("close", end).on("error", end);
      socket.setTimeout(0);
      socket.pipe(la);
      la.pipe(socket);
    });
    src.end();
  }

  /** Quem saiu (ou perdeu o acesso) não fica com a tela ligada, e o celular dele não conta mais nada. Os avisos olham a sessão a cada envio. */
  _drop() {
    this.acervo.aparelho.conferir();
    const alive = new Set([...this.pessoas.d.sessoes.map((s) => s.id), ...(this.demo ? this.demo.alive() : [])]);
    for (const l of [...this.ligadas]) if (!alive.has(l.sessao)) l.socket.destroy();
  }

  // ---- as páginas do site
  async daqui(req, res, p, q) {
    if (p.startsWith("/api/")) return this.api(req, res, p.slice(5));
    if (req.method !== "GET" && req.method !== "HEAD") return this._answer(res, 405, "");
    const screen = (name, title, data) => this._page(res, 200, title, `<body><main id="screen" class="box"></main><script type="module" src="${HERE}/site.js?v=${html(this.versao)}"></script></body>`, { tela: name, raiz: HERE, senha: PASSWORD_MIN, nomes: NAME, textos: TEXT, ...data });
    if (p === "/vivo") return this._answer(res, 200, "ok", { "content-type": "text/plain", "cache-control": "no-store" }); // para o Docker saber que abriu
    if (p === "/entrar") {
      const goBack = this._goBack(q.get("voltar"));
      if (await this.quem(req)) return this._go(res, goBack);
      return screen("entrar", "Entrar", { voltar: goBack, demo: !!this.demo, comeco: this.pessoas.vazio() });
    }
    if (/^\/convite\/[\w-]{20,80}$/.test(p)) {
      const key = p.slice(9), c = this.pessoas.convite(key);
      if (!c) return screen("sem-convite", "Convite", {});
      const itemList = await this.logins();
      // no primeiro acesso, quem administra escolhe a base da casa: o próprio site ou o Home Assistant, ligado ali mesmo
      if (!itemList) return c.login ? screen("sem-casa", "Convite", {}) : screen("comecar", "O primeiro acesso", { chave: key, endereco: this.casa.endereco });
      const u = c.login && itemList.find((x) => x.id === c.login);
      if (c.login && !u) return screen("sem-convite", "Convite", {});
      return screen("convite", "Criar a senha", { chave: key, nome: u ? u.nome : "", quem: u ? null : itemList.filter((x) => x.admin).map(({ id, nome: name }) => ({ id, nome: name })) });
    }
    if (p === "/pessoas") return this._go(res, `${ROOT}/admin`);
    if (p === "/conta" || p === "/admin" || p === "/responder") {
      const who = await this.quem(req);
      if (!who) return this._go(res, `${HERE}/entrar?voltar=${encodeURIComponent(p === "/admin" ? `${ROOT}/admin` : HERE + p)}`);
      if (p === "/admin" && (who.demo || !who.admin)) return this._go(res, `${HERE}/conta`);
      if (who.demo) return screen("demo", "Casa demo", {});
      if (p === "/responder") return screen("responder", "Responder", {});
      return screen(p.slice(1), p === "/conta" ? "A sua conta" : "Administrar o site", { nome: who.nome, admin: who.admin, base: this.casa.base });
    }
    return this._arquivo(res, p, q);
  }

  /** Para onde ir depois de entrar: só um lugar deste site. */
  _goBack(v) {
    const t = String(v || "");
    return /^\/correria(?:[/?#]|$)/.test(t) && !/[\\\r\n]/.test(t) && !t.startsWith(`${HERE}/entrar`) ? t : ROOT;
  }

  _arquivo(res, p, q) {
    const name = p === "/addresses.js" ? path.join(WWW, "..", "lib", "addresses.js") : path.join(WWW, path.posix.normalize(p));
    const kind = KINDS[path.extname(p)];
    if (!kind || p.includes("..") || p.includes("\\") || !fs.existsSync(name)) return this._answer(res, 404, "");
    this._answer(res, 200, fs.readFileSync(name), { "content-type": kind, "cache-control": q.get("v") || kind.startsWith("font") ? "public, max-age=31536000, immutable" : "no-cache" });
  }

  async _body(req) {
    const parts = [];
    let n = 0;
    for await (const p of req) {
      n += p.length;
      if (n > 16384) throw new Refusal("O pedido é grande demais.", 413);
      parts.push(p);
    }
    try {
      const d = JSON.parse(Buffer.concat(parts).toString("utf8") || "{}");
      return d && typeof d === "object" && !Array.isArray(d) ? d : {};
    } catch {
      throw new Refusal("Não entendi o pedido.");
    }
  }

  async api(req, res, route) {
    if (route.startsWith("relogio/")) return fromWatch(this, req, res, route.slice(8));
    const device = deviceOf(req.headers["user-agent"]);
    if (req.method === "GET") {
      const who = await this.quem(req);
      if (!who) throw new Refusal("Entre de novo no site.", 401);
      if (who.demo) throw new Refusal("Não achei.", 404);
      if (route === "conta") return this._json(res, 200, { aparelhos: this.pessoas.aparelhos(who.login).map((a) => ({ ...a, este: a.id === who.id, avisos: !!this.avisos.daSessao(a.id) })) });
      if (route === "avisos") return this._json(res, 200, { chave: this.avisos.chave });
      if (route === "casa" && who.admin) return this._json(res, 200, await this.casa.estado());
      if (route === "acervo" && who.admin) return this._json(res, 200, { itens: this.acervo.summary(), trazer: this.acervo.doHA.pode });
      if (route === "acervo/trazer" && who.admin) return this._json(res, 200, { itens: await this.acervo.doHA.lista() });
      if (route === "lugares" && who.admin && this.casa.base === "site") return this._json(res, 200, this.acervo.lugar.publicItem());
      if (route === "pessoas" && who.admin) return this._json(res, 200, { pessoas: await this._pessoas(who) });
      throw new Refusal("Não achei.", 404);
    }
    if (req.method !== "POST" || !this._fromHere(req)) throw new Refusal("Este pedido não veio do site.", 403);
    const d = await this._body(req);
    if (route === "entrar") {
      const demo = this.demo && this.demo.entrar(d.nome, d.senha);
      if (demo) return this._json(res, 200, { ok: true }, this._homeSwap(demo, true));
      const key = await this.pessoas.entrar({ nome: d.nome, senha: d.senha, ip: this._ip(req), aparelho: device });
      const s = this.pessoas.sessao(key), itemList = await this.logins();
      if (itemList && !itemList.some((u) => u.id === s.login)) {
        this.pessoas.sair(s.login, s.id);
        throw new Refusal("O seu login não está mais no Home Assistant. Fale com quem administra a casa.", 403);
      }
      return this._json(res, 200, { ok: true }, this._entered(req, key));
    }
    if (route === "convite") {
      const c = this.pessoas.convite(d.chave), itemList = await this.logins();
      if (!itemList) throw new Refusal("O Home Assistant não respondeu. Tente de novo.", 503);
      // o primeiro convite é de quem administra: outra pessoa entra pelo convite dela
      if (c && !itemList.some((u) => u.id === (c.login || d.login) && (c.login || u.admin))) throw new Refusal("Escolha quem é você.");
      const login = await this.pessoas.accept(d.chave, d);
      this._drop();
      return this._json(res, 200, { ok: true }, this._entered(req, this.pessoas.openSession(login, device)));
    }
    if (route === "ligar" || route === "comecar") {
      const c = this.pessoas.convite(d.chave);
      if (!c || c.login || !this.pessoas.vazio()) throw new Refusal("Este endereço não vale mais.", 410);
      if (route === "ligar") {
        await this.casa.salvar(d);
        return this._json(res, 200, { ok: true });
      }
      const login = await this.pessoas.primeira(d.chave, d);
      this.casa.soSite();
      return this._json(res, 200, { ok: true }, this._entered(req, this.pessoas.openSession(login, device)));
    }
    const who = await this.quem(req);
    if (!who) throw new Refusal("Entre de novo no site.", 401);
    if (route === "sair") {
      if (who.demo) this.demo.sair(who.id);
      else this.pessoas.sair(who.login, who.id);
      this._drop();
      return this._json(res, 200, { ok: true }, who.demo ? this._homeSwap("", false) : this._byCookie(""));
    }
    if (who.demo) throw new Refusal("Na casa demo não há senha nem pessoas para mudar.", 403);
    if (route === "conta/desconectar") {
      this.pessoas.sair(who.login, d.id ? String(d.id) : null, who.id);
      this._drop();
      return this._json(res, 200, { ok: true });
    }
    if (route === "conta/relogio") return this._json(res, 200, { codigo: this.pessoas.codigo(who) }); // o aplicativo do celular o entrega ao relógio
    if (route === "conta/senha") {
      await this.pessoas.changePassword(who.login, d.atual, d.nova, who.id);
      this._drop();
      return this._json(res, 200, { ok: true });
    }
    if (route === "avisos/ligar") return this._json(res, 200, { ligado: this.avisos.ligar(who, d.assinatura, d.deNovo === true) });
    if (route === "avisos/desligar") return this.avisos.desligar(who.id), this._json(res, 200, { ok: true });
    if (route === "avisos/testar") return await this.avisos.testar(who.id), this._json(res, 200, { ok: true });
    if (route === "avisos/tocou") return this.avisos.didPlay(who, d), this._json(res, 200, { ok: true });
    if (route === "aparelho") return this._json(res, 200, this.acervo.aparelho.counted(who, d)); // o aplicativo do Android (device.js)
    if (route === "etiqueta") return this._json(res, 200, await tagTouch(this, req, who, d)); // a de encostar, lida pelo aplicativo do Android
    if (route === "aparelho/mandar") return this._json(res, 200, this.acervo.aparelho.didSend(who, d));
    if (!who.admin) throw new Refusal("Só quem administra o site muda isso.", 403);
    if (route === "casa/ligar") {
      await this.casa.salvar(d, this.pessoas.d.daqui.some((x) => x.id === who.login) ? null : who.login);
      return this._json(res, 200, { ok: true });
    }
    if (route === "casa/desligar") {
      if (this.casa.base !== "site") throw new Refusal("As pessoas, as listas e as agendas vêm do Home Assistant: sem ele, ninguém entra.");
      this.casa.soSite();
      return this._json(res, 200, { ok: true });
    }
    if (route === "acervo/salvar") {
      if (d.id) this.acervo.rename(String(d.id), d.nome);
      else this.acervo.criar(String(d.tipo || ""), d.nome);
      return this._json(res, 200, { ok: true });
    }
    if (route === "acervo/trazer") return this._json(res, 200, await this.acervo.doHA.trazer([].concat(d.ids || []).map(String)));
    if (route === "acervo/apagar") {
      this.acervo.apagar(String(d.id || ""));
      return this._json(res, 200, { ok: true });
    }
    if (this.casa.base === "site") {
      const { lugar: place } = this.acervo;
      if (route === "lugares/procurar") return this._json(res, 200, { achados: await place.procurar(d.texto) });
      if (route === "lugares/salvar") return this._json(res, 200, { id: place.salvar(d) });
      if (route === "lugares/apagar") return place.apagar(String(d.id || "")), this._json(res, 200, { ok: true });
      if (route === "tempo/escolher") return await place.escolher(d), this._json(res, 200, { ok: true });
    }
    const itemList = (await this.logins()) || [], u = itemList.find((x) => x.id === d.login);
    if (route === "pessoas/cadastrar") {
      if (d.login === who.login && !d.admin) throw new Refusal("Você não pode deixar de administrar o site por aqui. Peça a outra pessoa que administra.");
      const login = this.pessoas.cadastrar({ login: String(d.login || ""), nome: d.nome, admin: d.admin === true }, itemList.filter((x) => !x.daqui).map((x) => x.nome));
      this.acervo.folksChanged();
      return this._json(res, 200, { login });
    }
    if (route === "pessoas/apagar") {
      if (d.login === who.login) throw new Refusal("Você não pode tirar o seu próprio acesso.");
      this.pessoas.apagar(String(d.login || ""));
      this.acervo.lugar.forgetOf(d.login);
      this._drop();
      return this._json(res, 200, { ok: true });
    }
    if (route === "pessoas/convidar") {
      if (!u) throw new Refusal("Esta pessoa não está mais na lista.");
      return this._json(res, 200, { convite: `${this.site || ""}${HERE}/convite/${this.pessoas.convidar(u.id, u.nome)}` });
    }
    if (route === "pessoas/tirar") {
      if (d.login === who.login) throw new Refusal("Você não pode tirar o seu próprio acesso.");
      this.pessoas.tirar(String(d.login || ""));
      this.acervo.lugar.forgetOf(d.login);
      this._drop();
      return this._json(res, 200, { ok: true });
    }
    throw new Refusal("Não achei.", 404);
  }

  async _pessoas(who) {
    const itemList = (await this.logins()) || [];
    const src = this.pessoas.d;
    const row = (u) => ({ login: u.id, nome: u.nome, admin: u.admin, daqui: !!u.daqui, eu: u.id === who.login, entra: src.pessoas.some((p) => p.login === u.id), convite: src.convites.some((c) => c.login === u.id), aparelhos: this.pessoas.aparelhos(u.id).length });
    // quem tem senha aqui e não está mais no Home Assistant não entra, e aparece para ser tirado
    const outside = src.pessoas.filter((p) => !itemList.some((u) => u.id === p.login)).map((p) => ({ login: p.login, nome: p.nome, admin: false, eu: false, entra: true, saiu: true, convite: false, aparelhos: 0 }));
    return [...itemList.map(row), ...outside];
  }
}

export { APPS };
