// Os avisos do site, no Windows e no Android (Web Push). Cada navegador em que a pessoa liga «Receber avisos» vira um celular dela para os
// apps: notify.mobile_app_site_<id>, com o rastreador device_tracker.site_<id> na pessoa. O aviso sai daqui para o serviço de avisos do
// navegador (Google, Microsoft ou Mozilla) cifrado com a chave daquele navegador (RFC 8291) e assinado com a do site (RFC 8292): o serviço
// entrega sem ler. O botão tocado volta como o evento mobile_app_notification_action, com o login de quem tocou, como no Home Assistant.
import crypto from "node:crypto";
import path from "node:path";
import { INVALID } from "./calendar.js";
import { ofPanel } from "./apps.js";
import { write, read } from "./safe-write.js";
import { Refusal } from "./people.js";

export const EVENT = "mobile_app_notification_action";
const DAY = 24 * 60 * 60; // em segundos: um aviso que não chega em um dia não serve mais
const STORES = 90 * DAY * 1000; // como uma sessão
const MAX_UNKNOWN = 20; // os serviços desconhecidos que entram no registro, um por vez que o site liga
const MAX_ON_SCREEN = 500; // os avisos que o site lembra estarem na tela de um aparelho
const COMMAND = /^(?:command_|request_location_update$|delete_alert$|update_|TTS$)/; // ordens ao aplicativo do Home Assistant: um navegador não faz
const DID_NOT_GO = "O aparelho não recebeu o aviso.";
const NAO_RECEBE = "Este navegador não recebe os avisos do site. Use o Chrome, o Edge, o Firefox ou o Safari.";
const DESCONHECIDO = "O site não manda avisos para este navegador. Use o Chrome, o Edge, o Firefox ou o Safari. Quem administra vê o endereço do serviço no registro do site.";

const error = (code, sentence) => Object.assign(new Error(sentence), { codigo: code });
const b64 = (b) => Buffer.from(b).toString("base64url");
const cuts = (t, n) => (t.length > n ? `${t.slice(0, n - 1).trimEnd()}…` : t);
/** O que se guarda de um aviso que está na tela: só o bastante para saber se o próximo é igual, nunca o texto dele. */
const markOf = (v) => crypto.createHash("sha256").update(`${v.titulo}\n${v.texto}`).digest("base64url").slice(0, 22);
const idOf = (service) => (/^mobile_app_site_([a-f0-9]{8})$/.exec(String(service)) || [])[1];

// ---- a chave do site e o que vai cifrado
/** Um par de chaves do site (P-256): a pública vai ao navegador, a privada assina. */
export function newKeys() {
  const { privateKey } = crypto.generateKeyPairSync("ec", { namedCurve: "P-256" });
  const { x, y, d } = privateKey.export({ format: "jwk" });
  return { publica: b64(Buffer.concat([Buffer.from([4]), Buffer.from(x, "base64url"), Buffer.from(y, "base64url")])), privada: d };
}

/** O cabeçalho que diz ao serviço de avisos que o pedido é deste site. */
export function sign(keys, address, now = Date.now()) {
  const p = Buffer.from(keys.publica, "base64url");
  const key = crypto.createPrivateKey({ format: "jwk", key: { kty: "EC", crv: "P-256", x: b64(p.subarray(1, 33)), y: b64(p.subarray(33)), d: keys.privada } });
  const t = [{ typ: "JWT", alg: "ES256" }, { aud: new URL(address).origin, exp: Math.floor(now / 1000) + DAY / 2, sub: "mailto:avisos@example.com" }].map((x) => b64(JSON.stringify(x))).join(".");
  return `vapid t=${t}.${b64(crypto.sign("sha256", Buffer.from(t), { key, dsaEncoding: "ieee-p1363" }))}, k=${keys.publica}`;
}

/** O texto cifrado para um navegador (aes128gcm). chaves: {p256dh, auth}, as dele. */
export function encrypt(text, { p256dh, auth }) {
  const dele = Buffer.from(p256dh, "base64url"), fromHere = crypto.createECDH("prime256v1"), salt = crypto.randomBytes(16);
  fromHere.generateKeys();
  const hkdf = (key, s, info, n) => Buffer.from(crypto.hkdfSync("sha256", key, s, info, n));
  const ikm = hkdf(fromHere.computeSecret(dele), Buffer.from(auth, "base64url"), Buffer.concat([Buffer.from("WebPush: info\0"), dele, fromHere.getPublicKey()]), 32);
  const c = crypto.createCipheriv("aes-128-gcm", hkdf(ikm, salt, "Content-Encoding: aes128gcm\0", 16), hkdf(ikm, salt, "Content-Encoding: nonce\0", 12));
  const topEdge = Buffer.alloc(21);
  salt.copy(topEdge);
  topEdge.writeUInt32BE(4096, 16);
  topEdge[20] = 65;
  return Buffer.concat([topEdge, fromHere.getPublicKey(), c.update(Buffer.from(`${text}\x02`)), c.final(), c.getAuthTag()]);
}

// ---- o que o app mandou → o que o navegador mostra
const high = (d) => [d.priority, d.importance].some((x) => ["high", "max"].includes(x));
/** O endereço do toque: um lugar do site ou uma página de fora (o mapa). */
function place(u) {
  const t = String(u || "");
  return ofPanel(t) || (/^(?:https?:\/\/|\/correria(?:[/?#]|$))/.test(t) ? t : "");
}

/** Um aviso como os apps mandam ao Home Assistant ({title, message, data}) → o do navegador ({titulo, texto, …}, ou {tira} para tirar um).
 *  null: uma ordem que só o aplicativo dele faz. */
export function doApp({ title, message, data } = {}) {
  const d = data && typeof data === "object" ? data : {}, text = String(message ?? ""), tag = String(d.tag || "").slice(0, 200), yes = (v) => v === true || v === "true";
  if (text === "clear_notification") return tag ? { tira: tag } : null;
  if (COMMAND.test(text)) return null;
  const actions = (Array.isArray(d.actions) ? d.actions : []).filter((a) => a && a.action && a.title).slice(0, 2);
  return {
    titulo: cuts(String(title || "CorrerIA"), 200), texto: cuts(text, 1200), tag, abre: place(d.clickAction || d.url),
    fica: yes(d.sticky) || yes(d.persistent), quieto: yes(d.silent), umaVez: yes(d.alert_once), ...(high(d) ? { alto: true } : {}), // alto: no aplicativo do Android, aparece em cima do que está aberto
    acoes: actions.map((a) => ({ acao: cuts(String(a.action), 200), nome: cuts(String(a.title), 60), ...(a.uri ? { abre: place(a.uri) } : {}), ...(a.authenticationRequired === true ? { confere: true } : {}) })),
  };
}

/** Um aviso do sino do Home Assistant, para quem administra: sem as marcas do markdown, e o toque abre o primeiro link. */
export function fromBell({ notification_id: notificationId, title, message }) {
  const t = String(message || ""), link = /\]\(([^)\s]+)\)/.exec(t);
  return { title: title || "CorrerIA", message: t.replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/[*_`]{1,3}/g, ""), data: { tag: `sino-${notificationId}`, url: link ? link[1] : "/correria" } };
}

export class Notices {
  /** pessoas: Pessoas (de quem é cada sessão). isPushService(host): o servidor é de um navegador conhecido (tables.js); para outro, o site não manda nada. admins(): os
   *  logins de quem administra. mudou(): um aparelho entrou ou saiu. emitir(tipo, dados, login): o evento aos apps. */
  constructor(folder, { pessoas: peopleList, isPushService, admins = async () => [], mudou: changed = () => {}, emitir: emit = () => {}, http = false, agora: now = () => Date.now(), log = console.log }) {
    Object.assign(this, { pessoas: peopleList, isPushService, admins, mudou: changed, emitir: emit, http, agora: now, log });
    this.unknownServices = new Set();
    this.arq = path.join(folder, "avisos.json");
    this.d = read(this.arq, null) || { chaves: newKeys(), aparelhos: [] };
    this.deNovo = 3000; // o quanto esperar para mandar de novo a um registro que acabou de nascer
    this.idOf = () => ""; // o id que este aparelho já tem no device.js: o server.js põe
    this.noAr = new Map(Object.entries(this.d.noAr || {})); // o aparelho e a tag → a marca do aviso que está na tela dele, até onde se sabe
  }

  _persist() {
    write(this.arq, this.d);
  }

  /** Guarda o que está nas telas: depois de o site reiniciar, o aviso já feito ainda sai do celular, e o do sino não toca de novo. */
  _persistOnScreen() {
    const known = new Set(this.d.aparelhos.map((a) => a.id));
    this.noAr = new Map([...this.noAr].filter(([k]) => known.has(k.split(" ")[0])).slice(-MAX_ON_SCREEN));
    this.d.noAr = Object.fromEntries(this.noAr);
    try {
      this._persist();
    } catch (e) {
      this.log("Avisos: não consegui guardar o que está nas telas:", e.message); // o aviso já saiu
    }
  }

  get chave() {
    return this.d.chaves.publica;
  }

  // ---- os aparelhos que recebem
  /** Só vale o aparelho com a sessão aberta: quem saiu do site não recebe mais nada. */
  vivos() {
    const s = new Map(this.pessoas.d.sessoes.map((x) => [x.id, x.login]));
    return this.d.aparelhos.filter((a) => s.get(a.sessao) === a.login);
  }

  daSessao(session) {
    return this.vivos().find((a) => a.sessao === session) || null;
  }

  tem(service) {
    const id = idOf(service);
    return !!id && this.vivos().some((a) => a.id === id);
  }

  /** Os serviços notify dos aparelhos, como o Home Assistant os diz. */
  servicos() {
    return Object.fromEntries(this.vivos().map((a) => [`mobile_app_site_${a.id}`, {}]));
  }

  /** login → os rastreadores dele: é por eles que um app acha o celular de cada pessoa. */
  trackers() {
    const m = new Map();
    for (const a of this.vivos()) m.set(a.login, [...(m.get(a.login) || []), `device_tracker.site_${a.id}`]);
    return m;
  }

  _signature(a) {
    const s = a && typeof a === "object" ? a : {}, k = s.keys || {}, cleaned = (t) => String(t || "").replace(/=+$/, "").replaceAll("+", "-").replaceAll("/", "_");
    const r = { endereco: String(s.endpoint || ""), p256dh: cleaned(k.p256dh), auth: cleaned(k.auth) };
    let u = null;
    try {
      u = new URL(r.endereco);
    } catch {
      /* não é um endereço */
    }
    const correctKey = () => {
      try {
        return encrypt("", r).length > 0; // um ponto fora da curva não cifra
      } catch {
        return false;
      }
    };
    if (!u || r.endereco.length >= 2000 || !(this.http || (u.protocol === "https:" && !u.port && !u.username)) || Buffer.from(r.auth, "base64url").length !== 16 || !correctKey()) throw new Refusal(NAO_RECEBE);
    if (!this.isPushService(u.hostname)) {
      this._logUnknown(u.hostname);
      throw new Refusal(DESCONHECIDO);
    }
    return r;
  }

  /** Só o nome do servidor: o resto do endereço é o segredo do aparelho. */
  _logUnknown(host) {
    if (this.unknownServices.has(host) || this.unknownServices.size >= MAX_UNKNOWN) return;
    this.unknownServices.add(host);
    this.log(`Avisos: um navegador recebe por ${host.slice(0, 100)}, que não está na tabela dos serviços de avisos.`);
  }

  /** O aparelho da pessoa passa a receber. deNovo: o site abriu num navegador que já recebia; só vale se era da mesma pessoa. */
  ligar({ id: session, login }, subscription, again = false) {
    const newOne = this._signature(subscription), cutoff = this.agora() - STORES, aliveItems = this.vivos();
    const before = this.d.aparelhos.find((a) => a.login === login && (a.endereco === newOne.endereco || a.sessao === session));
    if (again && !before) return false;
    if (before && before.sessao === session && before.endereco === newOne.endereco && before.p256dh === newOne.p256dh && before.auth === newOne.auth) return true;
    const a = { id: before ? before.id : this.idOf(session) || crypto.randomBytes(4).toString("hex"), login, sessao: session, ...newOne, em: this.agora() };
    // um navegador é de uma pessoa só, e os que não voltam ao site em 90 dias saem
    this.d.aparelhos = [...this.d.aparelhos.filter((x) => x !== before && x.endereco !== newOne.endereco && (aliveItems.includes(x) || x.em > cutoff) && this.pessoas.doLogin(x.login)), a];
    this._persist();
    this.mudou();
    return true;
  }

  desligar(session) {
    this._remove((a) => a.sessao === session);
  }

  _remove(which) {
    const theyStay = this.d.aparelhos.filter((a) => !which(a));
    if (theyStay.length === this.d.aparelhos.length) return;
    this.d.aparelhos = theyStay;
    this._persist();
    this.mudou();
  }

  // ---- mandar
  /** O serviço notify de um app. */
  async doSend(service, data) {
    const id = idOf(service), a = this.vivos().find((x) => x.id === id);
    if (!a) throw error("service_not_found", "Este aparelho não recebe mais os avisos do site.");
    const v = doApp(data);
    if (v) await this._to(a, v, data.data || {});
    return null;
  }

  /** O registro de agora há pouco pode levar uns segundos para valer no serviço do navegador, que até lá diz que ele não existe. */
  async _carryOver(a, headers, body) {
    for (let n = 1; ; n++) {
      const r = await fetch(a.endereco, { method: "POST", headers, body, redirect: "error", signal: AbortSignal.timeout(10000) });
      await r.arrayBuffer();
      if (![404, 410].includes(r.status) || n > 3 || this.agora() - a.em > 60000) return r;
      await new Promise((ok) => setTimeout(ok, this.deNovo));
    }
  }

  async _to(a, v, d = {}) {
    const no = `${a.id} ${v.tira || v.tag}`;
    if (v.tira) {
      if (!this.noAr.delete(no)) return; // nunca saiu daqui: não há o que tirar
      this._persistOnScreen();
    }
    const hdr = { authorization: sign(this.d.chaves, a.endereco, this.agora()), "content-encoding": "aes128gcm", "content-type": "application/octet-stream", ttl: String(Number(d.timeout) > 0 ? Math.min(DAY, Math.round(Number(d.timeout))) : DAY), urgency: high(d) ? "high" : "normal" };
    // o mesmo assunto toma o lugar do que espera o aparelho ligar: um lembrete já feito nem chega a aparecer
    if (v.tira || v.tag) hdr.topic = b64(crypto.createHash("sha256").update(v.tira || v.tag).digest()).slice(0, 32);
    let r;
    try {
      r = await this._carryOver(a, hdr, encrypt(JSON.stringify(v), a));
    } catch (e) {
      this.log("Avisos: o serviço do navegador não respondeu:", e.message);
      throw error("home_assistant_error", DID_NOT_GO);
    }
    if (!r.ok) {
      this.log("Avisos: o serviço do navegador recusou:", r.status);
      if ([404, 410].includes(r.status)) this._remove((x) => x.id === a.id); // o navegador deixou de receber
      throw error("home_assistant_error", DID_NOT_GO);
    }
    if (!v.tag) return;
    this.noAr.delete(no); // o de agora vai para o fim: quando passa do limite, saem os mais velhos
    this.noAr.set(no, markOf(v));
    this._persistOnScreen();
  }

  async testar(session) {
    const a = this.daSessao(session);
    if (!a) throw new Refusal("Ligue o Receber avisos neste aparelho.");
    try {
      await this._to(a, doApp({ title: "CorrerIA", message: "Os avisos chegam neste aparelho.", data: { tag: "site-teste", url: "/correria/-/conta" } }), { priority: "high" });
    } catch (e) {
      if (!e.codigo) throw e;
      throw new Refusal("O aviso não saiu. Desligue o Receber avisos, ligue de novo e teste outra vez.", 502);
    }
  }

  /** O sino do Home Assistant (persistent_notification), com a base no site: um aviso para quem administra. O mesmo texto não toca de novo. */
  async sino(service, data) {
    if (!["create", "dismiss"].includes(service)) throw error("service_not_found", `O serviço persistent_notification.${service} não existe.`);
    if (!data.notification_id) throw error(INVALID, "Falta o nome do aviso.");
    const who = new Set(await this.admins()), v = service === "dismiss" ? { tira: `sino-${data.notification_id}` } : doApp(fromBell(data));
    const to = this.vivos().filter((a) => who.has(a.login) && (v.tira || this.noAr.get(`${a.id} ${v.tag}`) !== markOf(v)));
    await Promise.all(to.map((a) => this._to(a, v).catch((e) => {
      if (!e.codigo) throw e; // o que não chegou num aparelho não segura os outros
    })));
    return null;
  }

  /** A pessoa tocou num botão do aviso. */
  didPlay({ id: session, login }, { acao: action, tag }) {
    const a = this.daSessao(session), t = String(action || "");
    if (!a) throw new Refusal("Este aparelho não recebe os avisos do site.");
    if (!t || t.length > 200) throw new Refusal("Não entendi o botão.");
    if (this.noAr.delete(`${a.id} ${tag}`)) this._persistOnScreen(); // o aviso tocado sai da tela
    this.emitir(EVENT, { action: t, tag: String(tag || ""), device_id: `site_${a.id}` }, login);
  }
}
