// The connection with the CorrerIA (the contact of CorrerIA Code on the WhatsApp, and the MCP server the Claude and the Gemini connect to): with
// Mais › Configurações › Integrações › CorrerIA on (off by default), the app writes share/<app>/correria.json ({app, nome, assunto, url, ip_url,
// chave, versao, ferramentas, gravado_em}: the same contract for every app of the family, see the AGENTS.md of the CorrerIA) and answers
// /api/integracao/ferramentas with "Authorization: Bearer <chave>". The key is its own, kept in /data/correria.key (600). Off: the file goes away
// and no key works (401). The last use (who, when and which tool) goes to /data/correria-uso.json, for the screen. The same file in the ResolvIA,
// the CronologIA and the MemorIA: what changes is in the options. The helpers (writePrivate, keyIn, addressOf, bearerIs, localIso)
// also serve the share/<app>/integracao.json. extra: what this app adds to the file (the contract «Adicionar pelo CorrerIA»: tela, novos);
// rememberScreen and storedScreen keep the address of the screen in the browser (/data/tela.txt), from the header of the ingress. The central of the
// CorrerIA (CorrerIA 1.131.0, «Central do CorrerIA (v1)» in its CONTRATO.md): the Claude and the Gemini of the CorrerIA in the AI selects of this
// app (centrais) and the one way to the AI (generateData).
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { writeAttachments } from "./ai-attachments.js";
import { phrase } from "./ai-errors.js";
import { speechNotice } from "./speech-privacy.js";
import { resultOf } from "./usage.js";

export const ROUTE = "/api/integracao/ferramentas";

/**
 * Um campo que a ferramenta não tem: a frase que diz à IA quais valem, e ela chama de novo (a mesma do InventarIA e do
 * OdisseIA). Sem isto, o campo sumia e a IA dizia à pessoa que tinha gravado. campos: todos os da ferramenta, também os de
 * uma opção desligada (a ferramenta diz qual opção); valem: os que ela tem agora. "" quando está tudo certo.
 */
export function unknownArgument(args, fields, areValid = fields) {
  const leftover = Object.keys(args).filter((k) => !fields.includes(k)).sort();
  return leftover.length ? `Argumento desconhecido: ${leftover.join(", ")}. Valem: ${areValid.join(", ") || "nenhum"}.` : "";
}

const pad = (n) => String(n).padStart(2, "0");
/** "2026-11-08T09:41:00": the local time (the time of the house), as the other apps write it. */
export const localIso = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;

/** Writes a file only the owner reads (600), all at once (tmp + rename). */
export function writePrivate(file, text) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = path.join(path.dirname(file), `.${path.basename(file)}.tmp`);
  fs.writeFileSync(tmp, text, { mode: 0o600 });
  fs.chmodSync(tmp, 0o600);
  fs.renameSync(tmp, file);
}

/** The first IPv4 address of this container that is not the loopback (the internal network of the apps), or null. */
export function ipOf(nets = os.networkInterfaces()) {
  for (const list of Object.values(nets || {})) for (const n of list || []) if (n && (n.family === "IPv4" || n.family === 4) && !n.internal) return n.address;
  return null;
}

/** {url, ip_url}: how the other apps reach this one, by its name on the network of the apps and, as a spare, by its
 * address. url: an address given by hand (the *_URL_INTERNA of development), used as it is. */
export function addressOf(port, url = "", host = () => os.hostname(), ip = () => ipOf()) {
  if (url) return { url: url.replace(/\/+$/, ""), ip_url: null };
  const a = ip();
  return { url: `http://${host()}:${port}`, ip_url: a ? `http://${a}:${port}` : null };
}

/** The key of a connection (32 random bytes, urlsafe), made once and kept in a file only the owner reads. */
export function keyIn(file) {
  let k = "";
  try {
    k = fs.readFileSync(file, "utf8").trim();
  } catch {
    /* the first time */
  }
  if (k.length < 32) {
    k = crypto.randomBytes(32).toString("base64url");
    writePrivate(file, k);
  }
  try {
    fs.chmodSync(file, 0o600);
  } catch {
    /* the file system may not keep modes */
  }
  return k;
}

/** The same key? Compared in constant time (the hashes have the same length, whatever was sent). */
export function sameKey(given, key) {
  if (typeof given !== "string" || typeof key !== "string" || !key) return false;
  const digest = (s) => crypto.createHash("sha256").update(s).digest();
  return crypto.timingSafeEqual(digest(given), digest(key));
}

/** The request brings the key ("Authorization: Bearer <key>")? */
export function bearerIs(headers, key) {
  const h = String((headers && headers.authorization) || "");
  return h.startsWith("Bearer ") && sameKey(h.slice(7).trim(), key);
}

/** The address of the screen of this app in the browser, inside the Home Assistant: /api/hassio_ingress/<token>. */
export const SCREEN_RE = /^\/api\/hassio_ingress\/[A-Za-z0-9_-]+$/;
const screenList = new Map(); // arquivo -> the address last kept there (one read of the disk per start, not one per request)

/** The address of the screen kept in the file (/data/tela.txt), checked; "" before the first time the screen opened. */
export function storedScreen(file) {
  try {
    const t = fs.readFileSync(file, "utf8").trim();
    return SCREEN_RE.test(t) ? t : "";
  } catch {
    return "";
  }
}

/** A request of the screen (through the ingress): its address in the browser, the X-Ingress-Path the ingress sends with
 * every request, kept in the file (600) when it changes. {tela: the address known ("" none yet), mudou: it changed now,
 * so the files that carry it are written again}. Anything else in the header (another path, a direct request) is ignored.
 * The Home Assistant 2027.12 sends only the X-Forwarded-Prefix, with the same address. While both come, the X-Ingress-Path
 * is the one read: an older Home Assistant lets a X-Forwarded-Prefix of the browser through. */
export function rememberScreen(headers, file) {
  const p = String((headers && (headers["x-ingress-path"] || headers["x-forwarded-prefix"])) || "").replace(/\/+$/, "");
  if (!screenList.has(file)) screenList.set(file, storedScreen(file));
  const before = screenList.get(file);
  if (!SCREEN_RE.test(p) || p === before) return { tela: before, mudou: false };
  screenList.set(file, p);
  try {
    writePrivate(file, p);
  } catch {
    /* only after a restart it is missing, until the screen is opened again */
  }
  return { tela: p, mudou: true };
}

/** The fields every correria.json has (the contract): extra() never changes them. */
const RECURRINGS = new Set(["app", "nome", "assunto", "url", "ip_url", "chave", "versao", "ferramentas", "gravado_em"]);

/** The last use kept on disk, checked ({cliente, em, nome}), or null. Also reads the name of before (correria_uso.json). */
function readUse(files) {
  for (const f of files) {
    try {
      const u = JSON.parse(fs.readFileSync(f, "utf8"));
      if (u && typeof u.cliente === "string" && Number.isFinite(Date.parse(u.em))) return { cliente: u.cliente.slice(0, 40), em: u.em, nome: String(u.nome || "").slice(0, 40) };
    } catch {
      /* never used */
    }
  }
  return null;
}

export class Correria {
  /**
   * about: {app, nome, assunto}, what goes in the file (app: the id, the prefix of the tools). dir: the folder of this
   * app in share (share/<app>). enabled(): the switch is on. url: the address the other apps use (the *_URL_INTERNA of
   * development; none: the name of this machine and the port). host and ip: the tests swap them. onUse(): a tool was used.
   * extra(): {campo: valor} this app adds to the file, after the address (tela, novos...); a fixed field is never changed.
   */
  constructor({ about, dir, dataDir, port, version, log, enabled = () => false, url = "", host = () => os.hostname(), ip = () => ipOf(), onUse = () => {}, extra = () => ({}), central = "" }) {
    this.about = { app: about.app, nome: about.nome, assunto: about.assunto };
    // the central of the CorrerIA: share/correria/central.json, beside share/<app> (central: another file, in the tests)
    this.centralFile = central || path.join(path.dirname(dir), "correria", "central.json");
    this.centralTimeout = 120000;
    this.keyFile = path.join(dataDir, "correria.key");
    this.useFile = path.join(dataDir, "correria-uso.json");
    this.file = path.join(dir, "correria.json");
    this.port = port;
    this.version = version;
    this.log = log;
    this.enabled = enabled;
    this.url = url;
    this.host = host;
    this.ip = ip;
    this.onUse = onUse;
    this.extra = extra;
    this.key = null;
    this.warned = false;
    this.warnedExtra = false;
    this.last = readUse([this.useFile, path.join(dataDir, "correria_uso.json")]); // {cliente, em, nome}
  }

  /** The key of this connection, made once and kept in /data/correria.key (600). */
  chave() {
    if (!this.key) this.key = keyIn(this.keyFile);
    return this.key;
  }

  /** {url, ip_url}: how the other apps reach this one. */
  address() {
    return addressOf(this.port, this.url, this.host, this.ip);
  }

  /** What extra() gives, without the fixed fields and the undefined ones; an extra() that fails: nothing more (warned once). */
  extras() {
    let e;
    try {
      e = this.extra();
      this.warnedExtra = false;
    } catch (err) {
      if (!this.warnedExtra) this.log.warn(`CorrerIA: não consegui montar o que vai a mais em ${this.file}: ${err.message}`);
      this.warnedExtra = true;
      return {};
    }
    const out = {};
    for (const [k, v] of Object.entries(e && typeof e === "object" ? e : {})) if (!RECURRINGS.has(k) && v !== undefined) out[k] = v;
    return out;
  }

  /** Writes (on) or removes (off) share/<app>/correria.json, atomically and only for the owner (600). True when written. */
  publish() {
    try {
      if (!this.enabled()) {
        fs.rmSync(this.file, { force: true });
        return false;
      }
      const body = { ...this.about, ...this.address(), ...this.extras(), chave: this.chave(), versao: this.version, ferramentas: ROUTE, gravado_em: localIso() };
      writePrivate(this.file, JSON.stringify(body, null, 1));
      this.warned = false;
      return true;
    } catch (err) {
      if (!this.warned) this.log.warn(`CorrerIA: não consegui gravar ${this.file}: ${err.message}`);
      this.warned = true;
      return false;
    }
  }

  /** On, but the file is gone (removed by hand, a share folder restored): write it again. */
  ensure() {
    if (this.enabled() && !fs.existsSync(this.file)) this.publish();
  }

  /** On, and the header carries this key ("Bearer <key>"); off, no key works. */
  authorized(headers) {
    return this.enabled() && bearerIs(headers, this.chave());
  }

  /** A tool was used: who (Claude, Gemini, WhatsApp, CorrerIA), when and which tool, for the screen. Gives it back. */
  used(client, name) {
    const who = String(client || "").replace(/\s+/g, " ").trim().slice(0, 40);
    this.last = { cliente: who || "CorrerIA", em: localIso(), nome: String(name || "").slice(0, 40) };
    try {
      writePrivate(this.useFile, JSON.stringify(this.last));
    } catch {
      /* only the screen misses it */
    }
    this.onUse();
    return this.last;
  }

  /** What the screen shows (Mais › Configurações › Integrações › CorrerIA). */
  state() {
    return { on: this.enabled(), ultimo: this.last };
  }

  /**
   * The Claude, the Gemini, the ChatGPT and the OpenRouter of the CorrerIA for the AI selects, shaped as the AI tasks of Home Assistant ({id, name,
   * images, available, central, modelo}): only with the CorrerIA option on here and listed in central.json.
   */
  centrais() {
    const c = this.enabled() ? readCentral(this.centralFile) : null;
    return c ? c.ia.map((x) => ({ id: x.id, name: x.nome, images: x.imagens !== false, available: true, central: true, modelo: x.modelo, ...(c.pesquisar && x.pesquisar !== false ? { pesquisar: true } : {}) })) : [];
  }

  /**
   * One request to the central: POST <url><rota> (ip_url when url does not answer at all) -> {data, ia, modelo, uso}.
   * The errors, short, for the person: 429 the limit of the day (and when to try again), 401/403 the CorrerIA did not
   * let, 400 the request, 502/503/no answer the AI did not answer.
   */
  async gerar(ia, request, files = [], { pesquisar: doResearch = false } = {}) {
    const c = this.enabled() ? readCentral(this.centralFile) : null;
    if (!c || !c.ia.some((x) => x.id === ia) || (doResearch && !c.pesquisar)) throw coded("gone", hubLeft(ia));
    const attachments = doResearch ? [] : hubAttachments(files, c.pedido_mb);
    const body = { ia, task_name: request.task_name, instructions: request.instructions };
    if (request.structure) body.structure = request.structure;
    if (doResearch) body.pesquisar = true;
    if (attachments.length) body.anexos = attachments;
    const out = await this._askFor(c, c.rota, body);
    if (!out || typeof out !== "object" || !("data" in out)) throw coded("formato", "Não deu para ler a resposta da IA. Tente de novo.");
    return { data: out.data, ia: typeof out.ia === "string" ? out.ia : ia, modelo: typeof out.modelo === "string" ? out.modelo : "", uso: usageOf(out.uso) };
  }

  /**
   * The Gemini and the ChatGPT of the CorrerIA for the Falar (shared/voice.js): opcoes() are more engines, [{id, name, notice}] (none
   * with the option off here, or without their keys there); texto(id, pcm) is what was said to that one ("" when nothing was
   * understood), counted in the Uso da IA.
   */
  toSpeak(usage) {
    const central = () => (this.enabled() ? readCentral(this.centralFile) : null);
    return {
      opcoes: () => Object.entries((central() || {}).falas || {}).map(([id, f]) => ({ id, name: f.nome, notice: f.aviso })),
      texto: async (id, pcm) => {
        const c = central();
        const f = c && c.falas && c.falas[id];
        if (!f) throw coded("gone", hubLeft(id));
        const who = `O ${HUB_AIS[id]}`;
        const beginning = Date.now();
        let out = null;
        let failure = null;
        try {
          out = await this._askFor(c, f.rota, { audio: Buffer.from(pcm).toString("base64"), ...(f.escolhe ? { ia: id } : {}) }, who);
          if (!out || typeof out.texto !== "string") throw coded("formato", "Não deu para ler a resposta da IA. Tente de novo.");
          return out.texto.trim();
        } catch (err) {
          failure = err;
          throw err;
        } finally {
          usage.record({ kind: "voz", entity: id, seconds: (Date.now() - beginning) / 1000, result: resultOf(failure), uso: out ? usageOf(out.uso) : null });
        }
      },
    };
  }

  /** How long to wait for the AI: the time of the request or, when longer, what the house chose in the CorrerIA (Esperar a IA por até), in the casa.json beside the central.json. */
  patience(ms) {
    try {
      const minutes = JSON.parse(fs.readFileSync(path.join(path.dirname(this.centralFile), "casa.json"), "utf8")).ia_espera;
      return Number.isInteger(minutes) && minutes > 0 && minutes <= 15 ? Math.max(ms, minutes * 60000 + 30000) : ms;
    } catch {
      return ms;
    }
  }

  /** POST <url><rota> (ip_url when url does not answer at all): what a 200 brought, or the error in plain words. */
  async _askFor(c, route, content, who = "A IA pelo CorrerIA") {
    const body = JSON.stringify(content);
    const headers = { authorization: `Bearer ${this.chave()}`, "x-app": this.about.app, "content-type": "application/json" };
    let res = null;
    let failure = null;
    for (const base of [...new Set([c.url, c.ip_url].filter(Boolean))]) {
      try {
        res = await fetch(`${base}${route}`, { method: "POST", headers, body, signal: AbortSignal.timeout(this.patience(this.centralTimeout)) });
        break;
      } catch (err) {
        failure = err;
        if (err.name === "TimeoutError" || err.name === "AbortError") break; // it was asked: not again by the other way
      }
    }
    if (!res) {
      this.log.warn(`CorrerIA: a central não respondeu (${failure.message})`);
      throw coded("central_fora", `${who} não respondeu. Tente de novo.`);
    }
    let out = null;
    try {
      out = await res.json();
    } catch {
      /* not JSON */
    }
    if (res.status === 200) return out;
    const error = out && typeof out.erro === "string" ? out.erro.replace(/\s+/g, " ").trim().replace(/[.!]+$/, "").slice(0, 200) : "";
    this.log.warn(`CorrerIA: a central respondeu ${res.status}${error ? ` (${error})` : ""}`);
    if (out && typeof out.motivo === "string") throw Object.assign(coded("pagina", `${error}.`), { motivo: out.motivo });
    if (res.status === 429) {
      const when = waitText(out && out.espera != null ? out.espera : res.headers.get("retry-after"));
      throw coded("cota", `O limite do dia no CorrerIA acabou. Tente de novo ${when ? `em ${when}` : "mais tarde"}.`);
    }
    if (res.status === 401 || res.status === 403) throw coded("central_negou", "O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA.");
    if (res.status === 400) throw coded("central_recusou", `O CorrerIA recusou o pedido${error ? `: ${error}` : ""}.`);
    throw coded("central_fora", `${who} não respondeu. Tente de novo.`);
  }
}

// ---------- the central of the CorrerIA: the keys of the three stay only in the CorrerIA. With the CorrerIA option on here and the key there,
// share/correria/central.json lists them (ia) and this app asks by POST <url><gerar.rota>, with the key of its own correria.json (Bearer) and its id
// (X-App). The same request of ai_task.generate_data: only the way changes.

/** The ids of the selects and the names of Uso da IA. */
export const HUB_AIS = { "correria.claude": "Claude pelo CorrerIA", "correria.gemini": "Gemini pelo CorrerIA", "correria.chatgpt": "ChatGPT pelo CorrerIA", "correria.openrouter": "OpenRouter pelo CorrerIA" };
/** The ones that turn speech into text. */
const HUB_SPEECHES = ["correria.gemini", "correria.chatgpt"];
export const isCentral = (id) => typeof id === "string" && Object.prototype.hasOwnProperty.call(HUB_AIS, id);
/** How many MB of files fit in one request, for the CorrerIA that does not say it yet (the one of now does, in the limites of the central.json). */
const REQUEST_MB = 20;
const HUB_KINDS = new Set(["image/jpeg", "image/png", "image/webp", "image/gif", "application/pdf"]);
const hubLimit = (mb) => `Pelo CorrerIA vão fotos e PDFs, até ${mb} MB ao todo de cada vez.`;
const coded = (code, message) => Object.assign(new Error(message), { code });

/** The chosen one is gone from central.json (the key removed there, or the CorrerIA option off here): said in plain words. */
export const hubLeft = (id) => `O ${HUB_AIS[id] || "CorrerIA"} não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA.`;

/** 45 s, 12 min, 3 h 20 min: how long until the CorrerIA takes again (the espera of a 429, in seconds). */
export function waitText(seconds) {
  const n = Math.ceil(Number(seconds));
  if (!Number.isFinite(n) || n <= 0) return "";
  if (n < 60) return `${n} s`;
  if (n < 3600) return `${Math.ceil(n / 60)} min`;
  const m = Math.floor((n % 3600) / 60);
  return `${Math.floor(n / 3600)} h${m ? ` ${m} min` : ""}`;
}

const urlOf = (u) => (typeof u === "string" && /^https?:\/\/[^\s]+$/i.test(u) ? u.replace(/\/+$/, "") : "");

const routeOf = (x) => (x && typeof x.rota === "string" && /^\/[A-Za-z0-9/_-]*$/.test(x.rota) ? x.rota : "");

/** share/correria/central.json, checked: {url, ip_url, rota, ia: [{id, nome, modelo, imagens?, pesquisar?}]} (ia empty without gerar;
 *  imagens and pesquisar only come false: what that one does not do); fala: {rota,
 *  nome, aviso}, with the Gemini key there (the one that tells the voices apart, MemorIA); falas: {id: {rota, nome, escolhe, aviso}}, who turns
 *  speech into text (escolhe: the request says which; the CorrerIA before the 1.195.0 has only the Gemini); pagina: the
 *  route of the Leitor de página, only with it on; or null. */
export function readCentral(file) {
  let c;
  try {
    c = JSON.parse(fs.readFileSync(file, "utf8"));
  } catch {
    return null; // no CorrerIA, or no key there
  }
  if (!c || typeof c !== "object" || Array.isArray(c)) return null;
  const url = urlOf(c.url);
  const ipUrl = urlOf(c.ip_url);
  const route = routeOf(c.gerar);
  const doResearch = Boolean(c.gerar && c.gerar.pesquisar === true);
  const nameOf = (x, id) => (typeof x.nome === "string" && x.nome.trim() ? x.nome.replace(/\s+/g, " ").trim().slice(0, 60) : HUB_AIS[id]);
  const speech = routeOf(c.transcrever) && (url || ipUrl) ? { rota: c.transcrever.rota, nome: nameOf(c.transcrever, "correria.gemini"), aviso: speechNotice("correria.gemini", c.transcrever.aviso) } : null;
  const speechRoute = url || ipUrl ? routeOf(c.falas) : "";
  const speeches = speechRoute
    ? Object.fromEntries((Array.isArray(c.falas.ia) ? c.falas.ia : []).filter((x) => x && HUB_SPEECHES.includes(x.id)).map((x) => [x.id, { rota: speechRoute, nome: nameOf(x, x.id), escolhe: true, aviso: speechNotice(x.id, x.aviso) }]))
    : speech
      ? { "correria.gemini": { ...speech, escolhe: false } }
      : {};
  const ia = [];
  for (const x of Array.isArray(c.ia) && route && (url || ipUrl) ? c.ia : []) {
    if (!x || !isCentral(x.id) || ia.some((y) => y.id === x.id)) continue;
    ia.push({ id: x.id, nome: nameOf(x, x.id), modelo: typeof x.modelo === "string" ? x.modelo.slice(0, 80) : "", ...(x.imagens === false ? { imagens: false } : {}), ...(x.pesquisar === false ? { pesquisar: false } : {}) });
  }
  const page = url || ipUrl ? routeOf(c.pagina) : "";
  const mb = c.limites && c.limites.pedido_mb;
  return { pedido_mb: Number.isInteger(mb) && mb > 0 ? mb : REQUEST_MB, url, ip_url: ipUrl, rota: route, ia, ...(page ? { pagina: page } : {}), ...(doResearch ? { pesquisar: true } : {}), ...(speech ? { fala: speech } : {}), ...(Object.keys(speeches).length ? { falas: speeches } : {}) };
}

/** The files of a request ([{data (base64), mime, nome?}]) as the central takes them: [{nome, tipo, base64}], checked. */
export function hubAttachments(files, mb = REQUEST_MB) {
  const list = Array.isArray(files) ? files : [];
  let bytes = 0;
  const out = list.map((f, i) => {
    const kind = String((f && f.mime) || "image/jpeg").toLowerCase();
    if (!HUB_KINDS.has(kind)) throw coded("invalid_format", hubLimit(mb));
    const base64 = String((f && f.data) || "").replace(/^data:[^,]*,/, "").replace(/\s+/g, "");
    bytes += Math.floor((base64.length * 3) / 4);
    const ext = kind === "application/pdf" ? "pdf" : kind.slice(6).replace("jpeg", "jpg");
    const name = String((f && f.nome) || "").replace(/\s+/g, " ").trim().slice(0, 80) || `arquivo-${i + 1}.${ext}`;
    return { nome: name, tipo: kind, base64 };
  });
  if (bytes > mb * 1024 * 1024) throw coded("invalid_format", hubLimit(mb));
  return out;
}

/** {entrada, saida, custo_usd} of the answer, as numbers (0 when missing), and precos_de (the month of the CorrerIA's
 *  price table, "2026-11"), only when it came right. */
const usageOf = (u) => {
  const n = (v) => (Number.isFinite(Number(v)) && Number(v) > 0 ? Number(v) : 0);
  const out = { entrada: Math.round(n(u && u.entrada)), saida: Math.round(n(u && u.saida)), custo_usd: n(u && u.custo_usd) };
  if (u && typeof u.precos_de === "string" && /^20\d\d-(0[1-9]|1[0-2])$/.test(u.precos_de)) out.precos_de = u.precos_de;
  return out;
};

/**
 * The error of the AI of Home Assistant in plain words (ai-errors.js): why it refused or, with no known reason, what the AI itself said. The whole text («Error generating content due to: 429
 * RESOURCE_EXHAUSTED…») goes to the log; the code tells Uso da IA what happened. Home Assistant away has its own words, and what nobody said (the time is up, `said: false`) is not
 * quoted as if the AI had said it.
 */
export function aiError(err, log = null) {
  if (err && ["ha_fora", "disconnected"].includes(err.code)) return err;
  const how = resultOf(err || new Error("erro"));
  const raw = String((err && err.message) || err).replace(/\s+/g, " ").trim().slice(0, 400);
  if (log) log.warn(`IA do Home Assistant: ${raw}`);
  return coded(how === "erro" ? "ha_error" : how, phrase(err && (err.code === "timeout" || err.said === false) ? "" : raw));
}

/**
 * The one way to the AI: the AI task of Home Assistant (ai_task.generate_data; the files written in the media folder `dir`,
 * at `rel`, for it to read, and removed after) or, for the ids of HUB_AIS (correria.claude…), the central of the CorrerIA
 * (the files as base64). pedido: {task_name, instructions, structure?}. -> {data, uso} (uso only by the CorrerIA).
 * Never another AI in place of the chosen one: a CorrerIA that fails is an error, said to the person.
 */
export async function generateData({ ha, correria, entity, pedido: request, arquivos: files = [], dir, rel, timeout = 120000, pesquisar: doResearch = false }) {
  if (isCentral(entity)) {
    if (!correria) throw coded("gone", hubLeft(entity));
    const r = await correria.gerar(entity, request, files, { pesquisar: doResearch });
    return { data: r.data, uso: r.uso };
  }
  const wait = correria && correria.patience ? correria.patience(timeout) : timeout;
  if (typeof entity === "string" && entity.startsWith("conversation.")) {
    const res = await ha
      .send({ type: "call_service", domain: "conversation", service: "process", service_data: { text: request.instructions, agent_id: entity }, return_response: true }, wait)
      .catch((err) => {
        throw aiError(err, ha.log);
      });
    const resp = res && res.response && res.response.response ? res.response.response : {};
    const speech = (resp.speech && resp.speech.plain && resp.speech.plain.speech) || "";
    if (resp.response_type === "error") {
      throw aiError(speech ? new Error(speech) : Object.assign(new Error("o assistente de conversa respondeu com erro"), { said: false }), ha.log);
    }
    return { data: speech, uso: null };
  }
  const att = files.length ? writeAttachments(dir, rel, files) : null;
  try {
    const data = { task_name: request.task_name, instructions: request.instructions, entity_id: entity };
    if (request.structure) data.structure = request.structure;
    if (att) data.attachments = att.attachments;
    const res = await ha.send({ type: "call_service", domain: "ai_task", service: "generate_data", service_data: data, return_response: true }, wait);
    return { data: res && res.response ? res.response.data : null, uso: null };
  } catch (err) {
    throw aiError(err, ha.log);
  } finally {
    if (att) att.done();
  }
}
