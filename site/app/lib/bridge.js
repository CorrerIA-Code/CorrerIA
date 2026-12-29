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
import { doPainel } from "./apps.js";
import { Fio } from "./wire.js";
import { comServicos, juntar, rest } from "./requests.js";
import { aceitar } from "./ws.js";

const FORA = new Set(["connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade", "host", "expect"]);
const MIDIA = "media-source://media_source/local/";
const DE_FORA = "/core/api/correria/agendas";
const MINUTO = 60000;
const MAX_CORPO = 32 * 1024 * 1024;
const TIPOS = { ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif", ".heic": "image/heic", ".heif": "image/heif",
  ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".mp4": "video/mp4", ".webm": "video/webm" };

/** Os endereços dos apps num pedido ao Home Assistant, com o endereço inteiro do site: {url: "/app/x_cronologia/evento/1"} → {url:
 *  "https://casa.exemplo/correria/cronologia/evento/1"}. Num texto comum, também os que vêm entre parênteses (o link de um aviso). */
export function comSite(v, site) {
  if (!site) return v;
  if (typeof v === "string") {
    const u = doPainel(v);
    if (u) return site + u;
    return v.includes("](/") ? v.replace(/\]\((\/[^)\s]+)\)/g, (tudo, h) => (doPainel(h) ? `](${site}${doPainel(h)})` : tudo)) : v;
  }
  if (Array.isArray(v)) return v.map((x) => comSite(x, site));
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, comSite(x, site)]));
  return v;
}

/** As fotos da pasta de mídia que um pedido cita: os caminhos dentro dela, sem repetir. */
export function daMidia(v, achados = new Set()) {
  if (typeof v === "string") {
    if (v.startsWith(MIDIA)) {
      const rel = v.slice(MIDIA.length);
      if (rel && !rel.split("/").some((p) => !p || p === "." || p === "..") && !/[\\\0]/.test(rel)) achados.add(rel);
    }
  } else if (v && typeof v === "object") for (const x of Object.values(v)) daMidia(x, achados);
  return achados;
}

export class Ponte {
  /** ha: o endereço do Home Assistant (http://…:8123); token: o dele; chave: a que os apps mandam; site: https://… */
  constructor({ ha = "", token = "", base = "ha", chave, site = "", midia = "", apps = [], ip = "", casa, log = console.log }) {
    this.abertas = new Set(); // o que fecha cada ligação (WebSocket) aberta com um app
    this.fora = false; // com ele só para os aparelhos: não responde, e o site tenta de novo a cada minuto
    this.ligar(ha, token, base);
    this.casa = casa;
    this.chave = chave;
    this.site = site;
    this.midia = midia;
    this.apps = apps;
    this.ip = ip;
    this.log = log;
    this.noHA = new Map(); // o que subiu à mídia → quantos pedidos usam
    this.servidor = http.createServer((req, res) => this.pedido(req, res).catch((e) => this._erro(res, e)));
    this.servidor.on("upgrade", (req, socket, head) => this.ligacao(req, socket, head));
  }

  /** O Home Assistant desta casa e a base ("ha" ou "site"). As ligações de antes caem, e os apps ligam de novo sozinhos. */
  ligar(ha, token, base = "ha") {
    this.ha = String(ha || "").replace(/\/+$/, "");
    this.token = token;
    this.base = base;
    this._voltou();
    for (const fechar of [...this.abertas]) fechar();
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
    this.vigia = setInterval(() => this.comando({ type: "get_config" }).then(() => {
      this._voltou();
      for (const fechar of [...this.abertas]) fechar(); // os apps ligam de novo e leem os aparelhos
    }, () => {}), MINUTO);
    this.vigia.unref();
  }

  _voltou() {
    this.fora = false;
    clearInterval(this.vigia);
  }

  _vale(chave) {
    const a = Buffer.from(String(chave || "")), b = Buffer.from(this.chave);
    return a.length === b.length && crypto.timingSafeEqual(a, b);
  }

  _erro(res, e) {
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
    if (u === DE_FORA) return this._deFora(req, res);
    if (u === "/core/api" || u.startsWith("/core/api/") || u.startsWith("/core/api?")) return this._aoHA(req, res, u.slice("/core".length));
    return this._supervisor(res, u.split("?")[0]);
  }

  /** As agendas do Google e do Outlook: o CorrerIA pergunta como estão (GET) e traz as escolhidas com o acesso (POST). base: com ela no Home
   *  Assistant, nada disto vale. Num Home Assistant de verdade este endereço não existe. */
  async _deFora(req, res) {
    const base = this.modo(), { fora } = this.casa;
    if (req.method === "GET") return this._json(res, 200, { base, ...fora.estado() });
    let d = null;
    try {
      d = JSON.parse(String(await this._corpo(req)));
    } catch (e) {
      if (!(e instanceof SyntaxError)) throw e;
    }
    if (!d || typeof d.contas !== "object" || !d.contas) return this._json(res, 400, { message: "O pedido não vale." });
    return this._json(res, 200, { base, ...fora.receber(d.contas) });
  }

  /** O que veio no pedido; null: passou do tamanho. */
  async _corpo(req) {
    const partes = [];
    let n = 0;
    for await (const p of req) {
      n += p.length;
      if (n > MAX_CORPO) return null;
      partes.push(p);
    }
    return Buffer.concat(partes);
  }

  /** O que os apps perguntam ao Supervisor: a tela de cada app e o endereço desta casa na rede. O resto não existe fora dele. */
  _supervisor(res, p) {
    const app = /^\/addons\/[a-z0-9]+_([a-z0-9_]+)\/info$/.exec(p);
    const a = app && this.apps.find((x) => x.slug === app[1]);
    if (a) return this._json(res, 200, { result: "ok", data: { slug: `correria_${a.slug}`, name: a.nome, state: "started", ingress: true, ingress_url: `${a.tela}/` } });
    if (p === "/network/info" && this.ip) return this._json(res, 200, { result: "ok", data: { interfaces: [{ primary: true, ipv4: { address: [`${this.ip}/24`] } }] } });
    return this._json(res, 404, { result: "error", message: "Isto só existe dentro do Home Assistant." });
  }

  async _aoHA(req, res, caminho) {
    const servico = req.method === "POST" && /^\/api\/services\/(notify|persistent_notification|ai_task|google_generative_ai_conversation|openai_conversation)\//.test(caminho);
    const modo = this.modo();
    if (!modo) return this._json(res, 502, { message: "Falta escolher a base da casa." }); // os apps tentam de novo sozinhos
    let corpo = null;
    if (req.method === "POST" && (servico || modo !== "ha" || caminho.startsWith("/api/services/todo/"))) {
      corpo = await this._corpo(req);
      if (!corpo) return this._json(res, 413, { message: "O pedido é grande demais." });
    }
    const meu = await rest(this.casa, req.method, caminho, corpo, this.fora);
    if (meu) return this._json(res, meu.status, meu.d);
    const cab = { authorization: `Bearer ${this.token}` };
    for (const [k, v] of Object.entries(req.headers)) if (!FORA.has(k) && k !== "authorization" && k !== "x-supervisor-token") cab[k] = v;
    if (["/api/states", "/api/services"].includes(caminho) && req.method === "GET") {
      const junta = (d) => (caminho === "/api/states" ? juntar(this.casa, { type: "get_states" }, d) : comServicos(this.casa, d));
      let r;
      try {
        r = await this._inteiro("GET", caminho, { authorization: cab.authorization });
      } catch (e) {
        if (modo === "ha") throw e;
        this.caiu();
        return this._json(res, 200, (await rest(this.casa, "GET", caminho, null, true)).d);
      }
      return this._json(res, r.status, r.status === 200 ? junta(JSON.parse(r.corpo.toString("utf8"))) : {});
    }
    if (!corpo) {
      const de = this._pedir(req.method, caminho, cab, (r) => {
        res.writeHead(r.statusCode, this._volta(r.headers));
        r.pipe(res);
        r.on("error", () => res.destroy());
      }, (e) => this._erro(res, e));
      req.pipe(de);
      req.on("error", () => de.destroy());
      res.on("close", () => de.destroy());
      return;
    }
    let soltar = async () => {};
    try {
      const d = comSite(JSON.parse(corpo.toString("utf8")), this.site);
      soltar = await this.subir(daMidia(d));
      corpo = Buffer.from(JSON.stringify(d));
    } catch (e) {
      if (!(e instanceof SyntaxError)) throw e; // um corpo que não é JSON vai como veio
    }
    try {
      const r = await this._inteiro(req.method, caminho, { ...cab, "content-length": corpo.length }, corpo);
      res.writeHead(r.status, { ...this._volta(r.headers), "content-length": r.corpo.length });
      res.end(r.corpo);
    } finally {
      await soltar();
    }
  }

  _volta(h) {
    return Object.fromEntries(Object.entries(h).filter(([k]) => !FORA.has(k) && k !== "set-cookie"));
  }

  _pedir(metodo, caminho, headers, veio, falhou) {
    const u = new URL(this.ha + caminho);
    const r = (u.protocol === "https:" ? https : http).request(u, { method: metodo, headers }, veio);
    r.on("error", falhou);
    return r;
  }

  _inteiro(metodo, caminho, headers, corpo) {
    return new Promise((ok, erro) => {
      const r = this._pedir(metodo, caminho, headers, async (v) => {
        try {
          const p = [];
          for await (const x of v) p.push(x);
          ok({ status: v.statusCode, headers: v.headers, corpo: Buffer.concat(p) });
        } catch (e) {
          erro(e);
        }
      }, erro);
      r.end(corpo);
    });
  }

  /** Um pedido daqui mesmo ao Home Assistant: o JSON da resposta, ou o erro. */
  async pedirJson(metodo, caminho, d) {
    const corpo = d === undefined ? undefined : Buffer.from(JSON.stringify(d));
    const r = await this._inteiro(metodo, caminho, { authorization: `Bearer ${this.token}`, ...(corpo ? { "content-type": "application/json", "content-length": corpo.length } : {}) }, corpo);
    if (r.status >= 400) throw new Error(`o Home Assistant respondeu ${r.status}`);
    return JSON.parse(r.corpo.toString("utf8") || "null");
  }

  // ---- as fotos para a IA do Home Assistant
  /** Sobe à mídia do Home Assistant o que o pedido cita e devolve como tirar de lá. O Home Assistant só aceita imagem, áudio e vídeo. */
  async subir(rels) {
    const meus = [];
    for (const rel of this.midia ? rels : []) {
      const tipo = TIPOS[path.extname(rel).toLowerCase()];
      const arq = path.join(this.midia, ...rel.split("/"));
      if (!tipo || !fs.existsSync(arq)) continue;
      this.noHA.set(rel, (this.noHA.get(rel) || 0) + 1);
      meus.push(rel);
      if (this.noHA.get(rel) > 1) continue;
      const f = new FormData();
      f.set("media_content_id", MIDIA + path.posix.dirname(rel));
      f.set("file", new Blob([fs.readFileSync(arq)], { type: tipo }), path.posix.basename(rel));
      try {
        const r = await fetch(`${this.ha}/api/media_source/local_source/upload`, { method: "POST", headers: { authorization: `Bearer ${this.token}` }, body: f });
        await r.arrayBuffer();
        if (!r.ok) this.log("Ponte: a foto não subiu ao Home Assistant:", r.status);
      } catch (e) {
        this.log("Ponte: a foto não subiu ao Home Assistant:", e.message);
      }
    }
    return async () => {
      for (const rel of meus) {
        const n = this.noHA.get(rel) - 1;
        if (n > 0) {
          this.noHA.set(rel, n);
          continue;
        }
        this.noHA.delete(rel);
        await this.comando({ type: "media_source/local_source/remove", media_content_id: MIDIA + rel }).catch((e) => this.log("Ponte: a foto ficou na mídia do Home Assistant:", e.message));
      }
    };
  }

  // ---- WebSocket
  wsHA(ha = this.ha) {
    return new WebSocket(`${ha.replace(/^http/, "ws")}/api/websocket`);
  }

  /** Um comando daqui ao Home Assistant (a lista de logins): abre, pergunta e fecha. O erro traz o tipo: token, sem_poder ou nenhum. */
  comando(msg, espera = 10000, { ha, token } = this) {
    return new Promise((ok, erro) => {
      if (!ha) throw new Error("falta ligar o site a ele");
      const w = this.wsHA(ha);
      const fim = (fn, v) => {
        clearTimeout(t);
        fn(v);
        w.close();
      };
      const t = setTimeout(() => fim(erro, new Error("o Home Assistant demorou demais")), espera);
      w.addEventListener("error", () => fim(erro, new Error("sem ligação com o Home Assistant")));
      w.addEventListener("close", () => fim(erro, new Error("o Home Assistant fechou a ligação")));
      w.addEventListener("message", (ev) => {
        const d = JSON.parse(ev.data);
        if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: token }));
        else if (d.type === "auth_invalid") fim(erro, Object.assign(new Error("o Home Assistant recusou o token"), { tipo: "token" }));
        else if (d.type === "auth_ok") w.send(JSON.stringify({ id: 1, ...msg }));
        else if (d.id === 1 && d.type === "result") d.success ? fim(ok, d.result) : fim(erro, Object.assign(new Error((d.error && d.error.message) || "o Home Assistant recusou"), { tipo: d.error && d.error.code === "unauthorized" ? "sem_poder" : "" }));
      });
    });
  }

  ligacao(req, socket, head) {
    socket.on("error", () => {});
    if (req.url.split("?")[0] !== "/core/websocket" && req.url.split("?")[0] !== "/core/api/websocket") return socket.end("HTTP/1.1 404 Not Found\r\nConnection: close\r\n\r\n");
    const app = aceitar(req, socket, head);
    if (!app) return;
    let fio = null;
    const espera = setTimeout(() => app.fechar(1008), 10000); // quem não se apresenta não fica
    const fechar = () => {
      clearTimeout(espera);
      this.abertas.delete(fechar);
      app.fechar(1001);
      if (fio) fio.fechar();
    };
    this.abertas.add(fechar);
    app.on("fim", fechar);
    app.enviar(JSON.stringify({ type: "auth_required", ha_version: "" }));
    app.on("mensagem", (m) => {
      if (fio) return fio.mensagem(m);
      let d = null;
      try {
        d = JSON.parse(m);
      } catch {
        /* não é uma apresentação */
      }
      if (!d || d.type !== "auth" || !this._vale(d.access_token || d.api_password)) {
        app.enviar(JSON.stringify({ type: "auth_invalid", message: "Invalid access" }));
        return fechar();
      }
      clearTimeout(espera);
      if (!this.modo()) return fechar(); // o app tenta de novo, até alguém escolher a base
      fio = new Fio(this, app, fechar);
    });
  }

  /** Uma mensagem do app: quase todas vão como vieram; uma chamada de serviço com um endereço ou uma foto é acertada antes. */
  doApp(m, ha, app) {
    if (typeof m !== "string" || !/"call_service"/.test(m) || !(m.includes("/app/") || m.includes(MIDIA))) return ha.send(m);
    let d;
    try {
      d = comSite(JSON.parse(m), this.site);
    } catch {
      return ha.send(m);
    }
    const fotos = daMidia(d);
    if (!fotos.size) return ha.send(JSON.stringify(d));
    this.subir(fotos).then((soltar) => {
      if (ha.readyState !== 1) return soltar();
      const veio = (ev) => {
        if (typeof ev.data !== "string" || !ev.data.includes(`"id":${d.id}`)) return;
        const r = JSON.parse(ev.data);
        if (![].concat(r).some((x) => x.id === d.id && x.type === "result")) return;
        ha.removeEventListener("message", veio);
        app.off("fim", soltar);
        soltar();
      };
      ha.addEventListener("message", veio);
      app.on("fim", soltar);
      ha.send(JSON.stringify(d));
    });
  }
}
