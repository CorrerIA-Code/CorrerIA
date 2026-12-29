// O portão: a única porta do site. Quem não entrou só vê a página de entrar. Quem entrou vê a casca (a página em volta do app, no
// lugar da do Home Assistant), e cada pedido da tela segue para o app como o Home Assistant mandaria: do mesmo endereço de rede e com
// quem é a pessoa nos cabeçalhos. Sem senha passam só o WhatsApp e o conector MCP, que têm a conferência deles no CorrerIA.
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { APPS, RAIZ, casca, daCasca, doPainel } from "./apps.js";
import { DEMO_CSP, DEMO_DIAS } from "./demo.js";
import { Recusa, SENHA_MIN, SESSAO_DIAS } from "./people.js";
import { doRelogio } from "./watch.js";
import { tagTouch } from "./tag-touch.js";

const WWW = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "www");
const AQUI = `${RAIZ}/-`; // as páginas do próprio site: nenhum app usa este nome
const TIPOS = { ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".woff2": "font/woff2", ".png": "image/png", ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json" };
const DA_LIGACAO = new Set(["connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade", "proxy-connection"]);
/** Só o Home Assistant (aqui, o portão) diz quem é a pessoa: o que vier de fora com estes nomes não passa. */
const SO_DAQUI = /^(?:x-remote-user|x-ingress|x-hass|x-supervisor|x-forwarded|x-real-ip|forwarded$|cf-)/;
/** O que os outros apps e o CorrerIA pedem entre si, com chave, pela rede de dentro: pela internet, não. */
const DE_DENTRO = /^\/+api\/+(?:integracao|central)(?:\/|$)/i;
const ABERTAS = new Set(["/ajudante/entrar", "/ajudante/vez", "/webhook", "/mcp", "/registrar", "/token", "/autorizar", "/autorizar/estado",
  "/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp", "/.well-known/oauth-authorization-server",
  "/.well-known/oauth-authorization-server/mcp", "/.well-known/openid-configuration", "/.well-known/openid-configuration/mcp"]);
const DO_HA = /^\/(?:config|calendar|todo|profile|lovelace|history|logbook|energy|media-browser|developer-tools|home|map)(?:\/|$)/;
const CSP = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'";
const SO_HTTPS = { "strict-transport-security": "max-age=31536000" };
const SEGURO = { "x-content-type-options": "nosniff", "referrer-policy": "same-origin", "content-security-policy": CSP, "x-frame-options": "DENY", "permissions-policy": "camera=(self), microphone=(self), geolocation=(self), clipboard-write=(self)" };

/** Um corpo num pedido que não leva corpo, ou de um jeito que o app não sabe onde acaba. */
export const corpoForaDoLugar = ({ method, headers }) => {
  if (["POST", "PUT", "PATCH"].includes(method)) return false;
  return !!headers["transfer-encoding"] || (method !== "DELETE" && Number(headers["content-length"] || 0) !== 0);
};
const marca = (login) => crypto.createHash("sha256").update(String(login)).digest("hex").slice(0, 16);
const html = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const noScript = (d) => JSON.stringify(d).replace(/[<>&\u2028\u2029]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, "0")}`);

/** O aparelho, para a pessoa reconhecer na lista: «Chrome no Android». */
export function aparelhoDe(ua) {
  const t = String(ua || "");
  const onde = /iPhone/.test(t) ? "iPhone" : /iPad/.test(t) ? "iPad" : /Android/.test(t) ? "Android" : /Windows/.test(t) ? "Windows" : /Mac OS X/.test(t) ? "Mac" : /Linux/.test(t) ? "Linux" : "";
  const com = /CorrerIA\//.test(t) ? "Aplicativo" : /Edg\//.test(t) ? "Edge" : /OPR\//.test(t) ? "Opera" : /SamsungBrowser/.test(t) ? "Samsung Internet" : /Firefox\//.test(t) ? "Firefox" : /Chrome\/|CriOS/.test(t) ? "Chrome" : /Safari\//.test(t) ? "Safari" : "Navegador";
  return onde ? `${com} no ${onde}` : com;
}

export class Portao {
  /**
   * apps: os de montar(); pessoas: Pessoas; logins(): os logins do Home Assistant ([{id, nome, admin}]), ou null sem resposta;
   * share: a pasta comum (quem abre cada app); tunel: o endereço da porta do túnel do CorrerIA; site: https://…; casa: a
   * Ligacao com o Home Assistant; acervo: a Casa, com as listas e as agendas do site; haNaTela: o endereço dele para quem usa, se for outro; ipDe: o cabeçalho com o endereço de quem chamou (só o que fica na frente deste site põe);
   * demo: a casa inventada (Demo), com os apps dela, ou null.
   */
  constructor({ apps, pessoas, logins, share, tunel, site, casa, acervo, avisos, haNaTela = "", ipDe = "", semHttps = false, versao = "", demo = null, log = console.log }) {
    Object.assign(this, { apps, pessoas, logins, share, tunel, site, casa, acervo, avisos, ipDe, semHttps, versao, demo, log });
    this.telas = [...apps, ...(demo ? demo.apps : [])];
    this.outroHA = String(haNaTela || "").replace(/\/+$/, "");
    this.cookie = semHttps ? "correria" : "__Host-correria";
    this.ligadas = new Set(); // as ligações abertas (WebSocket): {sessao, login, socket}
    this.servidor = http.createServer((req, res) => this.pedido(req, res).catch((e) => this._quebrou(res, e)));
    this.servidor.on("upgrade", (req, socket, head) => this.ligacao(req, socket, head).catch(() => socket.destroy()));
    this.servidor.requestTimeout = 60 * 60 * 1000; // um arquivo grande pode demorar; o alto do pedido tem o limite do Node
    this.servidor.maxConnections = 2000;
  }

  /** O endereço do Home Assistant para quem está na tela. */
  get haNaTela() {
    return this.outroHA || this.casa.endereco;
  }

  _quebrou(res, e) {
    if (e.codigo) return this._json(res, 400, { erro: e.message }); // uma recusa da house.js
    if (e instanceof Recusa) return this._json(res, e.status, { erro: e.message });
    this.log("Portão:", e.message);
    if (res.headersSent) return res.destroy();
    this._json(res, 500, { erro: "Algo deu errado aqui. Tente de novo." });
  }

  // ---- respostas
  _headers(length) {
    return { ...SEGURO, ...(this.semHttps ? {} : SO_HTTPS), "cache-control": "no-store", "content-length": length };
  }

  _responder(res, status, corpo, cab = {}) {
    const b = Buffer.isBuffer(corpo) ? corpo : Buffer.from(corpo);
    res.writeHead(status, { ...this._headers(b.length), ...cab });
    res.end(res.semCorpo ? undefined : b);
  }

  _json(res, status, d, cab = {}) {
    const b = Buffer.from(JSON.stringify(d));
    res.writeHead(status, { ...this._headers(b.length), ...cab, "content-type": "application/json; charset=utf-8" });
    res.end(res.semCorpo ? undefined : b);
  }

  _ir(res, para, cab = {}) {
    this._responder(res, 302, "", { location: para, ...cab });
  }

  _pagina(res, status, titulo, corpo, dados = null, extra = {}) {
    this._responder(res, status, `<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light dark">
<title>${html(titulo)}</title><link rel="icon" href="${AQUI}/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="${AQUI}/icon-180.png"><link rel="manifest" href="${AQUI}/site.webmanifest">
<meta name="theme-color" content="#fafafa" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#111111" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="${AQUI}/site.css?v=${html(this.versao)}">${dados ? `<script type="application/json" id="dados">${noScript(dados)}</script>` : ""}</head>
${corpo}</html>`, { "content-type": "text/html; charset=utf-8", ...extra });
  }

  // ---- quem é
  _ip(req) {
    const v = this.ipDe && String(req.headers[this.ipDe] || "").split(",").pop().trim(); // o último é o que está logo na frente deste site
    return v || String(req.socket.remoteAddress || "").replace(/^::ffff:/, "");
  }

  _cookie(req, nome = this.cookie) {
    for (const p of String(req.headers.cookie || "").split(";")) {
      const i = p.indexOf("=");
      if (i > 0 && p.slice(0, i).trim() === nome) return p.slice(i + 1).trim();
    }
    return "";
  }

  _porCookie(chave, dias = SESSAO_DIAS, nome = this.cookie) {
    return { "set-cookie": `${nome}=${chave}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${chave ? dias * 86400 : 0}${this.semHttps ? "" : "; Secure"}` };
  }

  /** Os cookies de quem troca de casa neste navegador. O que os apps guardam nele é limpo: nada da casa demo aparece na de verdade, nem o
   *  contrário. A marca lembra que o demo passou por aqui, mesmo depois de a sessão dele acabar. */
  _trocaDeCasa(chave, demo) {
    const c = this._porCookie(chave, demo ? DEMO_DIAS : SESSAO_DIAS), m = this._porCookie(demo ? "1" : "", 400, `${this.cookie}-demo`);
    return { "set-cookie": [c["set-cookie"], m["set-cookie"]], "clear-site-data": '"storage"' };
  }

  /** O cookie de quem entra na casa de verdade. */
  _entrou(req, chave) {
    return this._cookie(req, `${this.cookie}-demo`) ? this._trocaDeCasa(chave, false) : this._porCookie(chave);
  }

  /** {id (da sessão), login, nome, admin} de quem está na tela; null sem sessão, ou com o login desligado no Home Assistant. */
  async quem(req) {
    const chave = this._cookie(req), d = this.demo && this.demo.sessao(chave);
    return d || this.quemTem(this.pessoas.sessao(chave));
  }

  /** A pessoa de uma sessão (people.js), como o Home Assistant a tem agora. */
  async quemTem(s) {
    if (!s) return null;
    const lista = await this.logins();
    if (!lista) return { ...s, admin: false };
    const u = lista.find((x) => x.id === s.login);
    return u ? { ...s, nome: u.nome, admin: u.admin } : null;
  }

  /** O pedido veio deste site? Uma página de fora não manda nada em nome da pessoa. */
  _daqui(req) {
    const o = req.headers.origin;
    if (!o || o === "null") return !o && !["cross-site", "same-site"].includes(String(req.headers["sec-fetch-site"] || ""));
    try {
      return new URL(o).host === req.headers.host;
    } catch {
      return false;
    }
  }

  /** A pessoa abre este app? A escolha é a do próprio app (Quem abre este app), que ele publica na pasta comum. */
  podeAbrir(app, quem) {
    if (quem.admin) return true;
    try {
      const d = JSON.parse(fs.readFileSync(path.join(this.share, app.id, "acesso.json"), "utf8"));
      return d.todos !== false || !Array.isArray(d.quem) || d.quem.includes(marca(quem.login));
    } catch {
      return true; // sem a escolha publicada, quem decide é o app
    }
  }

  // ---- os pedidos
  async pedido(req, res) {
    res.semCorpo = req.method === "HEAD";
    const i = req.url.indexOf("?"), p = i < 0 ? req.url : req.url.slice(0, i), q = i < 0 ? "" : req.url.slice(i);
    if (!p.startsWith("/")) return this._responder(res, 400, "");
    if (ABERTAS.has(p.replace(/\/$/, "")) || /^\/alexa\/[\w-]{16}\.mp3$/.test(p)) return this._levar(req, res, this.tunel, req.url, { "cf-connecting-ip": this._ip(req), "x-forwarded-proto": "https" });
    if (p === "/") return this._ir(res, RAIZ + q);
    if (p === "/robots.txt") return this._responder(res, 200, "User-agent: *\nDisallow: /\n", { "content-type": "text/plain" });
    if (p === `${RAIZ}/admin`) return this.daqui(req, res, "/admin", new URLSearchParams(q));
    if (p.startsWith(`${AQUI}/`)) return this.daqui(req, res, p.slice(AQUI.length), new URLSearchParams(q));
    const app = this.telas.find((a) => p.startsWith(`${a.tela}/`) || p === a.tela);
    if (app) return this.aoApp(req, res, app, p.slice(app.tela.length) || "/", q);
    if (req.method !== "GET" && req.method !== "HEAD") return this._responder(res, 404, "");
    const painel = doPainel(p + q);
    if (painel) return this._ir(res, painel);
    const c = daCasca(p);
    const quem = c || DO_HA.test(p) ? await this.quem(req) : null;
    if (c) {
      if (!quem) return this._ir(res, `${AQUI}/entrar?voltar=${encodeURIComponent(p + q)}`, this._cookie(req) ? this._porCookie("") : {});
      return this._casca(res, quem);
    }
    if (quem && !quem.demo && this.haNaTela) return this._ir(res, this.haNaTela + p + q); // um endereço do Home Assistant, como /config/zone
    return this._pagina(res, 404, "Não achei esta página", `<body><main class="caixa"><h1>Não achei esta página</h1><a class="btn" href="${RAIZ}">Abrir o CorrerIA</a></main></body>`);
  }

  _casca(res, quem) {
    const apps = (quem.demo ? this.demo.apps : this.apps).filter((a) => this.podeAbrir(a, quem)).map((a) => ({ id: a.id, nome: a.nome, tela: `${a.tela}/`, endereco: casca(a.id) }));
    this._pagina(res, 200, "CorrerIA", `<body class="casca"><home-assistant></home-assistant><script type="module" src="${AQUI}/shell.js?v=${html(this.versao)}"></script></body>`,
      { apps, pessoa: { id: quem.login, nome: quem.nome, admin: quem.admin }, ha: quem.demo ? "" : this.haNaTela, base: quem.demo ? "ha" : this.casa.base, aparelhos: quem.demo || !!this.casa.endereco, site: AQUI, demo: !!quem.demo });
  }

  // ---- os apps
  _cabecalhos(req, app, quem) {
    const h = {};
    for (const [k, v] of Object.entries(req.headers)) if (!DA_LIGACAO.has(k) && !SO_DAQUI.test(k)) h[k] = v;
    // o cookie deste site não chega aos apps
    const outros = String(h.cookie || "").split(";").filter((c) => c.trim() && !c.trim().startsWith(`${this.cookie}=`)).join(";").trim();
    if (outros) h.cookie = outros;
    else delete h.cookie;
    return { ...h, ...this._deQuem(req, app, quem) };
  }

  /** Quem é a pessoa e por onde ela veio, como o Home Assistant diz aos apps. */
  _deQuem(req, app, quem) {
    return { "x-ingress-path": app.tela, "x-forwarded-for": this._ip(req), "x-forwarded-proto": this.semHttps ? "http" : "https", "x-forwarded-host": req.headers.host || "",
      "x-remote-user-id": quem.login, "x-remote-user-name": this._ascii(quem.nome), "x-remote-user-display-name": this._ascii(quem.nome) };
  }

  /** Um nome com acento num cabeçalho: em UTF-8, byte a byte, como o Home Assistant manda. */
  _ascii(t) {
    return Buffer.from(String(t).replace(/[\r\n\0]/g, " "), "utf8").toString("latin1");
  }

  _barrado(caminho) {
    let c;
    try {
      c = decodeURIComponent(caminho);
    } catch {
      return true; // um endereço que não se lê não passa
    }
    return DE_DENTRO.test(c) || /(?:^|\/)\.\.(?:\/|$)/.test(c) || /[\\\0]/.test(c);
  }

  async aoApp(req, res, app, caminho, q) {
    const quem = await this.quem(req);
    if (!quem) {
      const doc = ["document", "iframe"].includes(String(req.headers["sec-fetch-dest"] || "")) || /text\/html/.test(req.headers.accept || "");
      if (!doc) return this._json(res, 401, { erro: "Entre de novo no site." });
      return this._pagina(res, 401, "Entre de novo", `<body><main class="caixa"><h1>Entre de novo</h1><p>Faz tempo que este aparelho não abre o site.</p><a class="btn pri" href="${AQUI}/entrar" target="_top">Entrar</a></main></body>`, null,
        { "x-frame-options": "SAMEORIGIN", "content-security-policy": CSP.replace("frame-ancestors 'none'", "frame-ancestors 'self'") });
    }
    if (!!app.demo !== !!quem.demo || this._barrado(caminho)) return this._responder(res, 404, ""); // a casa demo e a de verdade nunca se cruzam
    if (!["GET", "HEAD", "OPTIONS"].includes(req.method) && !this._daqui(req)) return this._json(res, 403, { erro: "Este pedido não veio do site." });
    if (app.demo) return this._pronta(res, app, caminho);
    return this._levar(req, res, app.url, caminho + q, this._cabecalhos(req, app, quem), app);
  }

  /** Um app da casa demo: a página pronta, que não pergunta nada a servidor nenhum. */
  _pronta(res, app, caminho) {
    const a = this.demo.arquivo(app, caminho);
    if (!a) return this._json(res, 404, { erro: "Não achei." });
    this._responder(res, 200, a.corpo, { "content-type": a.tipo, "cache-control": "no-cache", "x-frame-options": "SAMEORIGIN", "content-security-policy": DEMO_CSP });
  }

  /** Leva o pedido adiante, sem guardar nada, e traz a resposta. Cada um na sua ligação (agent: false): o que sobrasse de um pedido podia ser
   *  lido pelo app como outro pedido, com outra pessoa no nome. */
  _levar(req, res, base, caminho, cab, app = null) {
    if (corpoForaDoLugar(req)) return this._json(res, 400, { erro: "Este pedido veio errado." }, { connection: "close" });
    const u = new URL(base);
    const h = app ? cab : { ...Object.fromEntries(Object.entries(req.headers).filter(([k]) => !DA_LIGACAO.has(k) && !SO_DAQUI.test(k) && k !== "cookie")), ...cab };
    return new Promise((fim) => {
      const de = http.request({ host: u.hostname, port: u.port || 80, method: req.method, path: caminho, headers: h, agent: false }, (r) => {
        const volta = Object.fromEntries(Object.entries(r.headers).filter(([k]) => !DA_LIGACAO.has(k)));
        if (app && !volta["content-security-policy"] && !volta["x-frame-options"]) volta["x-frame-options"] = "SAMEORIGIN";
        res.writeHead(r.statusCode, volta);
        r.pipe(res);
        r.on("error", () => res.destroy());
        r.on("close", fim);
      });
      de.on("error", (e) => {
        fim();
        if (res.headersSent || res.destroyed) return res.destroy();
        this.log(`Portão: ${app ? app.nome : "o CorrerIA"} não respondeu:`, e.message);
        const nome = app ? app.nome : "CorrerIA";
        if (!/text\/html/.test(req.headers.accept || "")) return this._json(res, 502, { erro: `O ${nome} não respondeu. Tente de novo.` });
        this._pagina(res, 502, `${nome} não respondeu`, `<body><main class="caixa"><h1>O ${nome} não respondeu</h1><p>Se ele acabou de ligar ou de atualizar, espere um minuto.</p><a class="btn pri" href="">Tentar de novo</a></main></body>`, null,
          { "x-frame-options": "SAMEORIGIN", "content-security-policy": CSP.replace("frame-ancestors 'none'", "frame-ancestors 'self'") });
      });
      res.on("close", () => de.destroy());
      req.on("error", () => de.destroy());
      req.pipe(de);
    });
  }

  async ligacao(req, socket, head) {
    socket.on("error", () => {});
    const nega = (n, t) => socket.end(`HTTP/1.1 ${n} ${t}\r\nConnection: close\r\nContent-Length: 0\r\n\r\n`);
    const i = req.url.indexOf("?"), p = i < 0 ? req.url : req.url.slice(0, i), q = i < 0 ? "" : req.url.slice(i);
    const app = this.telas.find((a) => p.startsWith(`${a.tela}/`));
    if (!app) return nega(404, "Not Found");
    const caminho = p.slice(app.tela.length);
    const quem = await this.quem(req);
    if (!quem) return nega(401, "Unauthorized");
    if (corpoForaDoLugar(req)) return nega(400, "Bad Request");
    if (app.demo || quem.demo || !this._daqui(req) || this._barrado(caminho)) return nega(403, "Forbidden"); // as páginas do demo não têm com quem falar
    const u = new URL(app.url);
    const de = http.request({ host: u.hostname, port: u.port || 80, path: caminho + q, agent: false, headers: { ...this._cabecalhos(req, app, quem), connection: "Upgrade", upgrade: req.headers.upgrade || "websocket" } });
    de.on("error", () => nega(502, "Bad Gateway"));
    de.on("response", (r) => {
      nega(r.statusCode, r.statusMessage || "");
      r.resume();
    });
    de.on("upgrade", (r, la, resto) => {
      const alto = [`HTTP/1.1 101 Switching Protocols`];
      for (let k = 0; k < r.rawHeaders.length; k += 2) alto.push(`${r.rawHeaders[k]}: ${r.rawHeaders[k + 1]}`);
      socket.write(`${alto.join("\r\n")}\r\n\r\n`);
      if (resto.length) socket.write(resto);
      if (head.length) la.write(head);
      const esta = { sessao: quem.id, login: quem.login, socket };
      this.ligadas.add(esta);
      const fim = () => {
        this.ligadas.delete(esta);
        socket.destroy();
        la.destroy();
      };
      for (const s of [socket, la]) s.on("close", fim).on("error", fim);
      socket.setTimeout(0);
      socket.pipe(la);
      la.pipe(socket);
    });
    de.end();
  }

  /** Quem saiu (ou perdeu o acesso) não fica com a tela ligada, e o celular dele não conta mais nada. Os avisos olham a sessão a cada envio. */
  _soltar() {
    this.acervo.aparelho.conferir();
    const vivas = new Set([...this.pessoas.d.sessoes.map((s) => s.id), ...(this.demo ? this.demo.vivas() : [])]);
    for (const l of [...this.ligadas]) if (!vivas.has(l.sessao)) l.socket.destroy();
  }

  // ---- as páginas do site
  async daqui(req, res, p, q) {
    if (p.startsWith("/api/")) return this.api(req, res, p.slice(5));
    if (req.method !== "GET" && req.method !== "HEAD") return this._responder(res, 405, "");
    const tela = (nome, titulo, dados) => this._pagina(res, 200, titulo, `<body><main id="tela" class="caixa"></main><script type="module" src="${AQUI}/site.js?v=${html(this.versao)}"></script></body>`, { tela: nome, raiz: AQUI, senha: SENHA_MIN, ...dados });
    if (p === "/vivo") return this._responder(res, 200, "ok", { "content-type": "text/plain", "cache-control": "no-store" }); // para o Docker saber que abriu
    if (p === "/entrar") {
      const voltar = this._voltar(q.get("voltar"));
      if (await this.quem(req)) return this._ir(res, voltar);
      return tela("entrar", "Entrar", { voltar, demo: !!this.demo, comeco: this.pessoas.vazio() });
    }
    if (/^\/convite\/[\w-]{20,80}$/.test(p)) {
      const chave = p.slice(9), c = this.pessoas.convite(chave);
      if (!c) return tela("sem-convite", "Convite", {});
      const lista = await this.logins();
      // no primeiro acesso, quem administra escolhe a base da casa: o próprio site ou o Home Assistant, ligado ali mesmo
      if (!lista) return c.login ? tela("sem-casa", "Convite", {}) : tela("comecar", "O primeiro acesso", { chave, endereco: this.casa.endereco });
      const u = c.login && lista.find((x) => x.id === c.login);
      if (c.login && !u) return tela("sem-convite", "Convite", {});
      return tela("convite", "Criar a senha", { chave, nome: u ? u.nome : "", quem: u ? null : lista.filter((x) => x.admin).map(({ id, nome }) => ({ id, nome })) });
    }
    if (p === "/pessoas") return this._ir(res, `${RAIZ}/admin`);
    if (p === "/conta" || p === "/admin" || p === "/responder") {
      const quem = await this.quem(req);
      if (!quem) return this._ir(res, `${AQUI}/entrar?voltar=${encodeURIComponent(p === "/admin" ? `${RAIZ}/admin` : AQUI + p)}`);
      if (p === "/admin" && (quem.demo || !quem.admin)) return this._ir(res, `${AQUI}/conta`);
      if (quem.demo) return tela("demo", "Casa demo", {});
      if (p === "/responder") return tela("responder", "Responder", {});
      return tela(p.slice(1), p === "/conta" ? "A sua conta" : "Administrar o site", { nome: quem.nome, admin: quem.admin, base: this.casa.base });
    }
    return this._arquivo(res, p, q);
  }

  /** Para onde ir depois de entrar: só um lugar deste site. */
  _voltar(v) {
    const t = String(v || "");
    return /^\/correria(?:[/?#]|$)/.test(t) && !/[\\\r\n]/.test(t) && !t.startsWith(`${AQUI}/entrar`) ? t : RAIZ;
  }

  _arquivo(res, p, q) {
    const nome = p === "/addresses.js" ? path.join(WWW, "..", "lib", "addresses.js") : path.join(WWW, path.posix.normalize(p));
    const tipo = TIPOS[path.extname(p)];
    if (!tipo || p.includes("..") || p.includes("\\") || !fs.existsSync(nome)) return this._responder(res, 404, "");
    this._responder(res, 200, fs.readFileSync(nome), { "content-type": tipo, "cache-control": q.get("v") || tipo.startsWith("font") ? "public, max-age=31536000, immutable" : "no-cache" });
  }

  async _corpo(req) {
    const partes = [];
    let n = 0;
    for await (const p of req) {
      n += p.length;
      if (n > 16384) throw new Recusa("O pedido é grande demais.", 413);
      partes.push(p);
    }
    try {
      const d = JSON.parse(Buffer.concat(partes).toString("utf8") || "{}");
      return d && typeof d === "object" && !Array.isArray(d) ? d : {};
    } catch {
      throw new Recusa("Não entendi o pedido.");
    }
  }

  async api(req, res, rota) {
    if (rota.startsWith("relogio/")) return doRelogio(this, req, res, rota.slice(8));
    const aparelho = aparelhoDe(req.headers["user-agent"]);
    if (req.method === "GET") {
      const quem = await this.quem(req);
      if (!quem) throw new Recusa("Entre de novo no site.", 401);
      if (quem.demo) throw new Recusa("Não achei.", 404);
      if (rota === "conta") return this._json(res, 200, { aparelhos: this.pessoas.aparelhos(quem.login).map((a) => ({ ...a, este: a.id === quem.id, avisos: !!this.avisos.daSessao(a.id) })) });
      if (rota === "avisos") return this._json(res, 200, { chave: this.avisos.chave });
      if (rota === "casa" && quem.admin) return this._json(res, 200, await this.casa.estado());
      if (rota === "acervo" && quem.admin) return this._json(res, 200, { itens: this.acervo.resumo(), trazer: this.acervo.doHA.pode });
      if (rota === "acervo/trazer" && quem.admin) return this._json(res, 200, { itens: await this.acervo.doHA.lista() });
      if (rota === "lugares" && quem.admin && this.casa.base === "site") return this._json(res, 200, this.acervo.lugar.publico());
      if (rota === "pessoas" && quem.admin) return this._json(res, 200, { pessoas: await this._pessoas(quem) });
      throw new Recusa("Não achei.", 404);
    }
    if (req.method !== "POST" || !this._daqui(req)) throw new Recusa("Este pedido não veio do site.", 403);
    const d = await this._corpo(req);
    if (rota === "entrar") {
      const demo = this.demo && this.demo.entrar(d.nome, d.senha);
      if (demo) return this._json(res, 200, { ok: true }, this._trocaDeCasa(demo, true));
      const chave = await this.pessoas.entrar({ nome: d.nome, senha: d.senha, ip: this._ip(req), aparelho });
      const s = this.pessoas.sessao(chave), lista = await this.logins();
      if (lista && !lista.some((u) => u.id === s.login)) {
        this.pessoas.sair(s.login, s.id);
        throw new Recusa("O seu login não está mais no Home Assistant. Fale com quem administra a casa.", 403);
      }
      return this._json(res, 200, { ok: true }, this._entrou(req, chave));
    }
    if (rota === "convite") {
      const c = this.pessoas.convite(d.chave), lista = await this.logins();
      if (!lista) throw new Recusa("O Home Assistant não respondeu. Tente de novo.", 503);
      // o primeiro convite é de quem administra: outra pessoa entra pelo convite dela
      if (c && !lista.some((u) => u.id === (c.login || d.login) && (c.login || u.admin))) throw new Recusa("Escolha quem é você.");
      const login = await this.pessoas.aceitar(d.chave, d);
      this._soltar();
      return this._json(res, 200, { ok: true }, this._entrou(req, this.pessoas.abrirSessao(login, aparelho)));
    }
    if (rota === "ligar" || rota === "comecar") {
      const c = this.pessoas.convite(d.chave);
      if (!c || c.login || !this.pessoas.vazio()) throw new Recusa("Este endereço não vale mais.", 410);
      if (rota === "ligar") {
        await this.casa.salvar(d);
        return this._json(res, 200, { ok: true });
      }
      const login = await this.pessoas.primeira(d.chave, d);
      this.casa.soSite();
      return this._json(res, 200, { ok: true }, this._entrou(req, this.pessoas.abrirSessao(login, aparelho)));
    }
    const quem = await this.quem(req);
    if (!quem) throw new Recusa("Entre de novo no site.", 401);
    if (rota === "sair") {
      if (quem.demo) this.demo.sair(quem.id);
      else this.pessoas.sair(quem.login, quem.id);
      this._soltar();
      return this._json(res, 200, { ok: true }, quem.demo ? this._trocaDeCasa("", false) : this._porCookie(""));
    }
    if (quem.demo) throw new Recusa("Na casa demo não há senha nem pessoas para mudar.", 403);
    if (rota === "conta/desconectar") {
      this.pessoas.sair(quem.login, d.id ? String(d.id) : null, quem.id);
      this._soltar();
      return this._json(res, 200, { ok: true });
    }
    if (rota === "conta/relogio") return this._json(res, 200, { codigo: this.pessoas.codigo(quem) }); // o aplicativo do celular o entrega ao relógio
    if (rota === "conta/senha") {
      await this.pessoas.trocarSenha(quem.login, d.atual, d.nova, quem.id);
      this._soltar();
      return this._json(res, 200, { ok: true });
    }
    if (rota === "avisos/ligar") return this._json(res, 200, { ligado: this.avisos.ligar(quem, d.assinatura, d.deNovo === true) });
    if (rota === "avisos/desligar") return this.avisos.desligar(quem.id), this._json(res, 200, { ok: true });
    if (rota === "avisos/testar") return await this.avisos.testar(quem.id), this._json(res, 200, { ok: true });
    if (rota === "avisos/tocou") return this.avisos.tocou(quem, d), this._json(res, 200, { ok: true });
    if (rota === "aparelho") return this._json(res, 200, this.acervo.aparelho.contou(quem, d)); // o aplicativo do Android (device.js)
    if (rota === "etiqueta") return this._json(res, 200, await tagTouch(this, req, quem, d)); // a de encostar, lida pelo aplicativo do Android
    if (rota === "aparelho/mandar") return this._json(res, 200, this.acervo.aparelho.mandou(quem, d));
    if (!quem.admin) throw new Recusa("Só quem administra o site muda isso.", 403);
    if (rota === "casa/ligar") {
      await this.casa.salvar(d, this.pessoas.d.daqui.some((x) => x.id === quem.login) ? null : quem.login);
      return this._json(res, 200, { ok: true });
    }
    if (rota === "casa/desligar") {
      if (this.casa.base !== "site") throw new Recusa("As pessoas, as listas e as agendas vêm do Home Assistant: sem ele, ninguém entra.");
      this.casa.soSite();
      return this._json(res, 200, { ok: true });
    }
    if (rota === "acervo/salvar") {
      if (d.id) this.acervo.renomear(String(d.id), d.nome);
      else this.acervo.criar(String(d.tipo || ""), d.nome);
      return this._json(res, 200, { ok: true });
    }
    if (rota === "acervo/trazer") return this._json(res, 200, await this.acervo.doHA.trazer([].concat(d.ids || []).map(String)));
    if (rota === "acervo/apagar") {
      this.acervo.apagar(String(d.id || ""));
      return this._json(res, 200, { ok: true });
    }
    if (this.casa.base === "site") {
      const { lugar } = this.acervo;
      if (rota === "lugares/procurar") return this._json(res, 200, { achados: await lugar.procurar(d.texto) });
      if (rota === "lugares/salvar") return this._json(res, 200, { id: lugar.salvar(d) });
      if (rota === "lugares/apagar") return lugar.apagar(String(d.id || "")), this._json(res, 200, { ok: true });
      if (rota === "tempo/escolher") return await lugar.escolher(d), this._json(res, 200, { ok: true });
    }
    const lista = (await this.logins()) || [], u = lista.find((x) => x.id === d.login);
    if (rota === "pessoas/cadastrar") {
      if (d.login === quem.login && !d.admin) throw new Recusa("Você não pode deixar de administrar o site por aqui. Peça a outra pessoa que administra.");
      const login = this.pessoas.cadastrar({ login: String(d.login || ""), nome: d.nome, admin: d.admin === true }, lista.filter((x) => !x.daqui).map((x) => x.nome));
      this.acervo.mudouGente();
      return this._json(res, 200, { login });
    }
    if (rota === "pessoas/apagar") {
      if (d.login === quem.login) throw new Recusa("Você não pode tirar o seu próprio acesso.");
      this.pessoas.apagar(String(d.login || ""));
      this.acervo.lugar.esquecerDe(d.login);
      this._soltar();
      return this._json(res, 200, { ok: true });
    }
    if (rota === "pessoas/convidar") {
      if (!u) throw new Recusa("Esta pessoa não está mais na lista.");
      return this._json(res, 200, { convite: `${this.site || ""}${AQUI}/convite/${this.pessoas.convidar(u.id, u.nome)}` });
    }
    if (rota === "pessoas/tirar") {
      if (d.login === quem.login) throw new Recusa("Você não pode tirar o seu próprio acesso.");
      this.pessoas.tirar(String(d.login || ""));
      this.acervo.lugar.esquecerDe(d.login);
      this._soltar();
      return this._json(res, 200, { ok: true });
    }
    throw new Recusa("Não achei.", 404);
  }

  async _pessoas(quem) {
    const lista = (await this.logins()) || [];
    const de = this.pessoas.d;
    const linha = (u) => ({ login: u.id, nome: u.nome, admin: u.admin, daqui: !!u.daqui, eu: u.id === quem.login, entra: de.pessoas.some((p) => p.login === u.id), convite: de.convites.some((c) => c.login === u.id), aparelhos: this.pessoas.aparelhos(u.id).length });
    // quem tem senha aqui e não está mais no Home Assistant não entra, e aparece para ser tirado
    const fora = de.pessoas.filter((p) => !lista.some((u) => u.id === p.login)).map((p) => ({ login: p.login, nome: p.nome, admin: false, eu: false, entra: true, saiu: true, convite: false, aparelhos: 0 }));
    return [...lista.map(linha), ...fora];
  }
}

export { APPS };
