// A ponte: atende pelo nome "supervisor", só na rede de dentro, e leva os pedidos dos apps ao Home Assistant de verdade. O token do
// Home Assistant fica só aqui: os apps usam a chave deste site. No caminho, três coisas são acertadas para quem está fora do Home
// Assistant:
//   - um aviso no celular que abre /app/<app>/… passa a abrir o endereço do site;
//   - a foto que um app manda à IA do Home Assistant sobe à pasta de mídia dele antes do pedido, no mesmo caminho, e sai depois;
//   - o que os apps perguntam ao Supervisor (a tela de cada um) é respondido aqui.
// As listas e as agendas criadas no site são da house.js, que responde a tudo quando a base da casa é o site (os modos estão na requests.js).
import crypto from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import https from "node:https";
import path from "node:path";
import { ofPanel } from "./apps.js";
import { Wire } from "./wire.js";
import { withServices, doMerge, rest } from "./requests.js";
import { accept } from "./ws.js";

const OUT_MARK = new Set(["connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade", "host", "expect"]);
const MEDIA = "media-source://media_source/local/";
const OUTSIDE = "/core/api/correria/agendas";
const MINUTE = 60000;
const MAX_BODY = 32 * 1024 * 1024;
const KINDS = { ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif", ".heic": "image/heic", ".heif": "image/heif",
  ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".mp4": "video/mp4", ".webm": "video/webm" };

/** Os endereços dos apps num pedido ao Home Assistant, com o endereço inteiro do site: {url: "/app/x_cronologia/evento/1"} → {url:
 *  "https://casa.exemplo/correria/cronologia/evento/1"}. Num texto comum, também os que vêm entre parênteses (o link de um aviso). */
export function withSite(v, site) {
  if (!site) return v;
  if (typeof v === "string") {
    const u = ofPanel(v);
    if (u) return site + u;
    return v.includes("](/") ? v.replace(/\]\((\/[^)\s]+)\)/g, (everything, h) => (ofPanel(h) ? `](${site}${ofPanel(h)})` : everything)) : v;
  }
  if (Array.isArray(v)) return v.map((x) => withSite(x, site));
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, withSite(x, site)]));
  return v;
}

/** As fotos da pasta de mídia que um pedido cita: os caminhos dentro dela, sem repetir. */
export function ofMedia(v, findings = new Set()) {
  if (typeof v === "string") {
    if (v.startsWith(MEDIA)) {
      const rel = v.slice(MEDIA.length);
      if (rel && !rel.split("/").some((p) => !p || p === "." || p === "..") && !/[\\\0]/.test(rel)) findings.add(rel);
    }
  } else if (v && typeof v === "object") for (const x of Object.values(v)) ofMedia(x, findings);
  return findings;
}

export class Bridge {
  /** ha: o endereço do Home Assistant (http://…:8123); token: o dele; chave: a que os apps mandam; site: https://… */
  constructor({ ha = "", token = "", base = "ha", chave: key, site = "", midia: media = "", apps = [], ip = "", casa: home, log = console.log }) {
    this.abertas = new Set(); // o que fecha cada ligação (WebSocket) aberta com um app
    this.fora = false; // com ele só para os aparelhos: não responde, e o site tenta de novo a cada minuto
    this.ligar(ha, token, base);
    this.casa = home;
    this.chave = key;
    this.site = site;
    this.midia = media;
    this.apps = apps;
    this.ip = ip;
    this.log = log;
    this.noHA = new Map(); // o que subiu à mídia → quantos pedidos usam
    this.servidor = http.createServer((req, res) => this.pedido(req, res).catch((e) => this._error(res, e)));
    this.servidor.on("upgrade", (req, socket, head) => this.connection(req, socket, head));
  }

  /** O Home Assistant desta casa e a base ("ha" ou "site"). As ligações de antes caem, e os apps ligam de novo sozinhos. */
  ligar(ha, token, base = "ha") {
    this.ha = String(ha || "").replace(/\/+$/, "");
    this.token = token;
    this.base = base;
    this._cameBack();
    for (const close of [...this.abertas]) close();
  }

  /** "ha", "site" ou "aparelhos" (requests.js); "" enquanto ninguém escolheu: os apps esperam. */
  modo() {
    if (this.base === "site") return this.ha ? "aparelhos" : "site";
    return this.ha ? "ha" : "";
  }

  /** O Home Assistant dos aparelhos não respondeu: o site tenta de novo a cada minuto. */
  caiu() {
    if (this.fora) return;
    this.fora = true;
    this.vigia = setInterval(() => this.command({ type: "get_config" }).then(() => {
      this._cameBack();
      for (const close of [...this.abertas]) close(); // os apps ligam de novo e leem os aparelhos
    }, () => {}), MINUTE);
    this.vigia.unref();
  }

  _cameBack() {
    this.fora = false;
    clearInterval(this.vigia);
  }

  _vale(key) {
    const a = Buffer.from(String(key || "")), b = Buffer.from(this.chave);
    return a.length === b.length && crypto.timingSafeEqual(a, b);
  }

  _error(res, e) {
    this.log("Ponte: o Home Assistant não respondeu:", e.message);
    if (!res.headersSent) this._json(res, 502, { result: "error", message: "O Home Assistant não respondeu." });
    else res.destroy();
  }

  _json(res, status, d) {
    const c = Buffer.from(JSON.stringify(d));
    res.writeHead(status, { "content-type": "application/json", "content-length": c.length });
    res.end(c);
  }

  // ---- http
  async pedido(req, res) {
    if (!this._vale(String(req.headers.authorization || "").replace(/^Bearer\s+/i, "") || req.headers["x-supervisor-token"])) return this._json(res, 401, { message: "Unauthorized" });
    const u = req.url;
    if (u === OUTSIDE) return this._fromOutside(req, res);
    if (u === "/core/api" || u.startsWith("/core/api/") || u.startsWith("/core/api?")) return this._toHA(req, res, u.slice("/core".length));
    return this._supervisor(res, u.split("?")[0]);
  }

  /** As agendas do Google e do Outlook: o CorrerIA pergunta como estão (GET) e traz as escolhidas com o acesso (POST). base: com ela no Home
   *  Assistant, nada disto vale. Num Home Assistant de verdade este endereço não existe. */
  async _fromOutside(req, res) {
    const base = this.modo(), { fora: outside } = this.casa;
    if (req.method === "GET") return this._json(res, 200, { base, ...outside.estado() });
    let d = null;
    try {
      d = JSON.parse(String(await this._body(req)));
    } catch (e) {
      if (!(e instanceof SyntaxError)) throw e;
    }
    if (!d || typeof d.contas !== "object" || !d.contas) return this._json(res, 400, { message: "O pedido não vale." });
    return this._json(res, 200, { base, ...outside.receber(d.contas) });
  }

  /** O que veio no pedido; null: passou do tamanho. */
  async _body(req) {
    const parts = [];
    let n = 0;
    for await (const p of req) {
      n += p.length;
      if (n > MAX_BODY) return null;
      parts.push(p);
    }
    return Buffer.concat(parts);
  }

  /** O que os apps perguntam ao Supervisor: a tela de cada app e o endereço desta casa na rede. O resto não existe fora dele. */
  _supervisor(res, p) {
    const app = /^\/addons\/[a-z0-9]+_([a-z0-9_]+)\/info$/.exec(p);
    const a = app && this.apps.find((x) => x.slug === app[1]);
    if (a) return this._json(res, 200, { result: "ok", data: { slug: `correria_${a.slug}`, name: a.nome, state: "started", ingress: true, ingress_url: `${a.tela}/` } });
    if (p === "/network/info" && this.ip) return this._json(res, 200, { result: "ok", data: { interfaces: [{ primary: true, ipv4: { address: [`${this.ip}/24`] } }] } });
    return this._json(res, 404, { result: "error", message: "Isto só existe dentro do Home Assistant." });
  }

  async _toHA(req, res, path) {
    const service = req.method === "POST" && /^\/api\/services\/(notify|persistent_notification|ai_task|google_generative_ai_conversation|openai_conversation)\//.test(path);
    const mode = this.modo();
    if (!mode) return this._json(res, 502, { message: "Falta escolher a base da casa." }); // os apps tentam de novo sozinhos
    let body = null;
    if (req.method === "POST" && (service || mode !== "ha" || path.startsWith("/api/services/todo/"))) {
      body = await this._body(req);
      if (!body) return this._json(res, 413, { message: "O pedido é grande demais." });
    }
    const myOne = await rest(this.casa, req.method, path, body, this.fora);
    if (myOne) return this._json(res, myOne.status, myOne.d);
    const hdr = { authorization: `Bearer ${this.token}` };
    for (const [k, v] of Object.entries(req.headers)) if (!OUT_MARK.has(k) && k !== "authorization" && k !== "x-supervisor-token") hdr[k] = v;
    if (["/api/states", "/api/services"].includes(path) && req.method === "GET") {
      const merge = (d) => (path === "/api/states" ? doMerge(this.casa, { type: "get_states" }, d) : withServices(this.casa, d));
      let r;
      try {
        r = await this._isInt("GET", path, { authorization: hdr.authorization });
      } catch (e) {
        if (mode === "ha") throw e;
        this.caiu();
        return this._json(res, 200, (await rest(this.casa, "GET", path, null, true)).d);
      }
      return this._json(res, r.status, r.status === 200 ? merge(JSON.parse(r.corpo.toString("utf8"))) : {});
    }
    if (!body) {
      const src = this._askFor(req.method, path, hdr, (r) => {
        res.writeHead(r.statusCode, this._return(r.headers));
        r.pipe(res);
        r.on("error", () => res.destroy());
      }, (e) => this._error(res, e));
      req.pipe(src);
      req.on("error", () => src.destroy());
      res.on("close", () => src.destroy());
      return;
    }
    let drop = async () => {};
    try {
      const d = withSite(JSON.parse(body.toString("utf8")), this.site);
      drop = await this.doUpload(ofMedia(d));
      body = Buffer.from(JSON.stringify(d));
    } catch (e) {
      if (!(e instanceof SyntaxError)) throw e; // um corpo que não é JSON vai como veio
    }
    try {
      const r = await this._isInt(req.method, path, { ...hdr, "content-length": body.length }, body);
      res.writeHead(r.status, { ...this._return(r.headers), "content-length": r.corpo.length });
      res.end(r.corpo);
    } finally {
      await drop();
    }
  }

  _return(h) {
    return Object.fromEntries(Object.entries(h).filter(([k]) => !OUT_MARK.has(k) && k !== "set-cookie"));
  }

  _askFor(method, path, headers, came, failed) {
    const u = new URL(this.ha + path);
    const r = (u.protocol === "https:" ? https : http).request(u, { method: method, headers }, came);
    r.on("error", failed);
    return r;
  }

  _isInt(method, path, headers, body) {
    return new Promise((ok, error) => {
      const r = this._askFor(method, path, headers, async (v) => {
        try {
          const p = [];
          for await (const x of v) p.push(x);
          ok({ status: v.statusCode, headers: v.headers, corpo: Buffer.concat(p) });
        } catch (e) {
          error(e);
        }
      }, error);
      r.end(body);
    });
  }

  /** Um pedido daqui mesmo ao Home Assistant: o JSON da resposta, ou o erro. */
  async requestJson(method, path, d) {
    const body = d === undefined ? undefined : Buffer.from(JSON.stringify(d));
    const r = await this._isInt(method, path, { authorization: `Bearer ${this.token}`, ...(body ? { "content-type": "application/json", "content-length": body.length } : {}) }, body);
    if (r.status >= 400) throw new Error(`o Home Assistant respondeu ${r.status}`);
    return JSON.parse(r.corpo.toString("utf8") || "null");
  }

  // ---- as fotos para a IA do Home Assistant
  /** Sobe à mídia do Home Assistant o que o pedido cita e devolve como tirar de lá. O Home Assistant só aceita imagem, áudio e vídeo. */
  async doUpload(rels) {
    const mineList = [];
    for (const rel of this.midia ? rels : []) {
      const kind = KINDS[path.extname(rel).toLowerCase()];
      const file = path.join(this.midia, ...rel.split("/"));
      if (!kind || !fs.existsSync(file)) continue;
      this.noHA.set(rel, (this.noHA.get(rel) || 0) + 1);
      mineList.push(rel);
      if (this.noHA.get(rel) > 1) continue;
      const f = new FormData();
      f.set("media_content_id", MEDIA + path.posix.dirname(rel));
      f.set("file", new Blob([fs.readFileSync(file)], { type: kind }), path.posix.basename(rel));
      try {
        const r = await fetch(`${this.ha}/api/media_source/local_source/upload`, { method: "POST", headers: { authorization: `Bearer ${this.token}` }, body: f });
        await r.arrayBuffer();
        if (!r.ok) this.log("Ponte: a foto não subiu ao Home Assistant:", r.status);
      } catch (e) {
        this.log("Ponte: a foto não subiu ao Home Assistant:", e.message);
      }
    }
    return async () => {
      for (const rel of mineList) {
        const n = this.noHA.get(rel) - 1;
        if (n > 0) {
          this.noHA.set(rel, n);
          continue;
        }
        this.noHA.delete(rel);
        await this.command({ type: "media_source/local_source/remove", media_content_id: MEDIA + rel }).catch((e) => this.log("Ponte: a foto ficou na mídia do Home Assistant:", e.message));
      }
    };
  }

  // ---- WebSocket
  wsHA(ha = this.ha) {
    return new WebSocket(`${ha.replace(/^http/, "ws")}/api/websocket`);
  }

  /** Um comando daqui ao Home Assistant (a lista de logins): abre, pergunta e fecha. O erro traz o tipo: token, sem_poder ou nenhum. */
  command(msg, waits = 10000, { ha, token } = this) {
    return new Promise((ok, error) => {
      if (!ha) throw new Error("falta ligar o site a ele");
      const w = this.wsHA(ha);
      const end = (fn, v) => {
        clearTimeout(t);
        fn(v);
        w.close();
      };
      const t = setTimeout(() => end(error, new Error("o Home Assistant demorou demais")), waits);
      w.addEventListener("error", () => end(error, new Error("sem ligação com o Home Assistant")));
      w.addEventListener("close", () => end(error, new Error("o Home Assistant fechou a ligação")));
      w.addEventListener("message", (ev) => {
        const d = JSON.parse(ev.data);
        if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: token }));
        else if (d.type === "auth_invalid") end(error, Object.assign(new Error("o Home Assistant recusou o token"), { tipo: "token" }));
        else if (d.type === "auth_ok") w.send(JSON.stringify({ id: 1, ...msg }));
        else if (d.id === 1 && d.type === "result") d.success ? end(ok, d.result) : end(error, Object.assign(new Error((d.error && d.error.message) || "o Home Assistant recusou"), { tipo: d.error && d.error.code === "unauthorized" ? "sem_poder" : "" }));
      });
    });
  }

  connection(req, socket, head) {
    socket.on("error", () => {});
    if (req.url.split("?")[0] !== "/core/websocket" && req.url.split("?")[0] !== "/core/api/websocket") return socket.end("HTTP/1.1 404 Not Found\r\nConnection: close\r\n\r\n");
    const app = accept(req, socket, head);
    if (!app) return;
    let thread = null;
    const waits = setTimeout(() => app.fechar(1008), 10000); // quem não se apresenta não fica
    const close = () => {
      clearTimeout(waits);
      this.abertas.delete(close);
      app.fechar(1001);
      if (thread) thread.fechar();
    };
    this.abertas.add(close);
    app.on("fim", close);
    app.enviar(JSON.stringify({ type: "auth_required", ha_version: "" }));
    app.on("mensagem", (m) => {
      if (thread) return thread.mensagem(m);
      let d = null;
      try {
        d = JSON.parse(m);
      } catch {
        /* não é uma apresentação */
      }
      if (!d || d.type !== "auth" || !this._vale(d.access_token || d.api_password)) {
        app.enviar(JSON.stringify({ type: "auth_invalid", message: "Invalid access" }));
        return close();
      }
      clearTimeout(waits);
      if (!this.modo()) return close(); // o app tenta de novo, até alguém escolher a base
      thread = new Wire(this, app, close);
    });
  }

  /** Uma mensagem do app: quase todas vão como vieram; uma chamada de serviço com um endereço ou uma foto é acertada antes. */
  doApp(m, ha, app) {
    if (typeof m !== "string" || !/"call_service"/.test(m) || !(m.includes("/app/") || m.includes(MEDIA))) return ha.send(m);
    let d;
    try {
      d = withSite(JSON.parse(m), this.site);
    } catch {
      return ha.send(m);
    }
    const photos = ofMedia(d);
    if (!photos.size) return ha.send(JSON.stringify(d));
    this.doUpload(photos).then((drop) => {
      if (ha.readyState !== 1) return drop();
      const came = (ev) => {
        if (typeof ev.data !== "string" || !ev.data.includes(`"id":${d.id}`)) return;
        const r = JSON.parse(ev.data);
        if (![].concat(r).some((x) => x.id === d.id && x.type === "result")) return;
        ha.removeEventListener("message", came);
        app.off("fim", drop);
        drop();
      };
      ha.addEventListener("message", came);
      app.on("fim", drop);
      ha.send(JSON.stringify(d));
    });
  }
}
