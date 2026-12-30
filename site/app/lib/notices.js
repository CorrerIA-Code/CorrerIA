// Os avisos do site, no Windows e no Android (Web Push). Cada navegador em que a pessoa liga «Receber avisos» vira um celular dela para os
// apps: notify.mobile_app_site_<id>, com o rastreador device_tracker.site_<id> na pessoa. O aviso sai daqui para o serviço de avisos do
// navegador (Google, Microsoft ou Mozilla) cifrado com a chave daquele navegador (RFC 8291) e assinado com a do site (RFC 8292): o serviço
// entrega sem ler. O botão tocado volta como o evento mobile_app_notification_action, com o login de quem tocou, como no Home Assistant.
import crypto from "node:crypto";
import path from "node:path";
import { INVALIDO } from "./calendar.js";
import { doPainel } from "./apps.js";
import { gravar, ler } from "./safe-write.js";
import { Recusa } from "./people.js";

export const EVENTO = "mobile_app_notification_action";
const DIA = 24 * 60 * 60; // em segundos: um aviso que não chega em um dia não serve mais
const GUARDA = 90 * DIA * 1000; // como uma sessão
const MAX_UNKNOWN = 20; // os serviços desconhecidos que entram no registro, um por vez que o site liga
const COMANDO = /^(?:command_|request_location_update$|delete_alert$|update_|TTS$)/; // ordens ao aplicativo do Home Assistant: um navegador não faz
const NAO_FOI = "O aparelho não recebeu o aviso.";
const NAO_RECEBE = "Este navegador não recebe os avisos do site. Use o Chrome, o Edge, o Firefox ou o Safari.";
const DESCONHECIDO = "O site não manda avisos para este navegador. Use o Chrome, o Edge, o Firefox ou o Safari. Quem administra vê o endereço do serviço no registro do site.";

const erro = (codigo, frase) => Object.assign(new Error(frase), { codigo });
const b64 = (b) => Buffer.from(b).toString("base64url");
const corta = (t, n) => (t.length > n ? `${t.slice(0, n - 1).trimEnd()}…` : t);
const idDe = (servico) => (/^mobile_app_site_([a-f0-9]{8})$/.exec(String(servico)) || [])[1];

// ---- a chave do site e o que vai cifrado
/** Um par de chaves do site (P-256): a pública vai ao navegador, a privada assina. */
export function novasChaves() {
  const { privateKey } = crypto.generateKeyPairSync("ec", { namedCurve: "P-256" });
  const { x, y, d } = privateKey.export({ format: "jwk" });
  return { publica: b64(Buffer.concat([Buffer.from([4]), Buffer.from(x, "base64url"), Buffer.from(y, "base64url")])), privada: d };
}

/** O cabeçalho que diz ao serviço de avisos que o pedido é deste site. */
export function assinar(chaves, endereco, agora = Date.now()) {
  const p = Buffer.from(chaves.publica, "base64url");
  const key = crypto.createPrivateKey({ format: "jwk", key: { kty: "EC", crv: "P-256", x: b64(p.subarray(1, 33)), y: b64(p.subarray(33)), d: chaves.privada } });
  const t = [{ typ: "JWT", alg: "ES256" }, { aud: new URL(endereco).origin, exp: Math.floor(agora / 1000) + DIA / 2, sub: "mailto:avisos@example.com" }].map((x) => b64(JSON.stringify(x))).join(".");
  return `vapid t=${t}.${b64(crypto.sign("sha256", Buffer.from(t), { key, dsaEncoding: "ieee-p1363" }))}, k=${chaves.publica}`;
}

/** O texto cifrado para um navegador (aes128gcm). chaves: {p256dh, auth}, as dele. */
export function cifrar(texto, { p256dh, auth }) {
  const dele = Buffer.from(p256dh, "base64url"), daqui = crypto.createECDH("prime256v1"), sal = crypto.randomBytes(16);
  daqui.generateKeys();
  const hkdf = (chave, s, info, n) => Buffer.from(crypto.hkdfSync("sha256", chave, s, info, n));
  const ikm = hkdf(daqui.computeSecret(dele), Buffer.from(auth, "base64url"), Buffer.concat([Buffer.from("WebPush: info\0"), dele, daqui.getPublicKey()]), 32);
  const c = crypto.createCipheriv("aes-128-gcm", hkdf(ikm, sal, "Content-Encoding: aes128gcm\0", 16), hkdf(ikm, sal, "Content-Encoding: nonce\0", 12));
  const alto = Buffer.alloc(21);
  sal.copy(alto);
  alto.writeUInt32BE(4096, 16);
  alto[20] = 65;
  return Buffer.concat([alto, daqui.getPublicKey(), c.update(Buffer.from(`${texto}\x02`)), c.final(), c.getAuthTag()]);
}

// ---- o que o app mandou → o que o navegador mostra
const alta = (d) => [d.priority, d.importance].some((x) => ["high", "max"].includes(x));
/** O endereço do toque: um lugar do site ou uma página de fora (o mapa). */
function lugar(u) {
  const t = String(u || "");
  return doPainel(t) || (/^(?:https?:\/\/|\/correria(?:[/?#]|$))/.test(t) ? t : "");
}

/** Um aviso como os apps mandam ao Home Assistant ({title, message, data}) → o do navegador ({titulo, texto, …}, ou {tira} para tirar um).
 *  null: uma ordem que só o aplicativo dele faz. */
export function doApp({ title, message, data } = {}) {
  const d = data && typeof data === "object" ? data : {}, texto = String(message ?? ""), tag = String(d.tag || "").slice(0, 200), sim = (v) => v === true || v === "true";
  if (texto === "clear_notification") return tag ? { tira: tag } : null;
  if (COMANDO.test(texto)) return null;
  const acoes = (Array.isArray(d.actions) ? d.actions : []).filter((a) => a && a.action && a.title).slice(0, 2);
  return {
    titulo: corta(String(title || "CorrerIA"), 200), texto: corta(texto, 1200), tag, abre: lugar(d.clickAction || d.url),
    fica: sim(d.sticky) || sim(d.persistent), quieto: sim(d.silent), umaVez: sim(d.alert_once), ...(alta(d) ? { alto: true } : {}), // alto: no aplicativo do Android, aparece em cima do que está aberto
    acoes: acoes.map((a) => ({ acao: corta(String(a.action), 200), nome: corta(String(a.title), 60), ...(a.uri ? { abre: lugar(a.uri) } : {}), ...(a.authenticationRequired === true ? { confere: true } : {}) })),
  };
}

/** Um aviso do sino do Home Assistant, para quem administra: sem as marcas do markdown, e o toque abre o primeiro link. */
export function doSino({ notification_id, title, message }) {
  const t = String(message || ""), link = /\]\(([^)\s]+)\)/.exec(t);
  return { title: title || "CorrerIA", message: t.replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/[*_`]{1,3}/g, ""), data: { tag: `sino-${notification_id}`, url: link ? link[1] : "/correria" } };
}

export class Avisos {
  /** pessoas: Pessoas (de quem é cada sessão). isPushService(host): o servidor é de um navegador conhecido (tables.js); para outro, o site não manda nada. admins(): os
   *  logins de quem administra. mudou(): um aparelho entrou ou saiu. emitir(tipo, dados, login): o evento aos apps. */
  constructor(pasta, { pessoas, isPushService, admins = async () => [], mudou = () => {}, emitir = () => {}, http = false, agora = () => Date.now(), log = console.log }) {
    Object.assign(this, { pessoas, isPushService, admins, mudou, emitir, http, agora, log });
    this.unknownServices = new Set();
    this.arq = path.join(pasta, "avisos.json");
    this.d = ler(this.arq, null) || { chaves: novasChaves(), aparelhos: [] };
    this.deNovo = 3000; // o quanto esperar para mandar de novo a um registro que acabou de nascer
    this.idDe = () => ""; // o id que este aparelho já tem no device.js: o server.js põe
    this.noAr = new Map(); // o aparelho e a tag → o texto que está na tela dele, até onde se sabe
  }

  _gravar() {
    gravar(this.arq, this.d);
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

  daSessao(sessao) {
    return this.vivos().find((a) => a.sessao === sessao) || null;
  }

  tem(servico) {
    const id = idDe(servico);
    return !!id && this.vivos().some((a) => a.id === id);
  }

  /** Os serviços notify dos aparelhos, como o Home Assistant os diz. */
  servicos() {
    return Object.fromEntries(this.vivos().map((a) => [`mobile_app_site_${a.id}`, {}]));
  }

  /** login → os rastreadores dele: é por eles que um app acha o celular de cada pessoa. */
  rastreadores() {
    const m = new Map();
    for (const a of this.vivos()) m.set(a.login, [...(m.get(a.login) || []), `device_tracker.site_${a.id}`]);
    return m;
  }

  _assinatura(a) {
    const s = a && typeof a === "object" ? a : {}, k = s.keys || {}, limpo = (t) => String(t || "").replace(/=+$/, "").replaceAll("+", "-").replaceAll("/", "_");
    const r = { endereco: String(s.endpoint || ""), p256dh: limpo(k.p256dh), auth: limpo(k.auth) };
    let u = null;
    try {
      u = new URL(r.endereco);
    } catch {
      /* não é um endereço */
    }
    const chaveCerta = () => {
      try {
        return cifrar("", r).length > 0; // um ponto fora da curva não cifra
      } catch {
        return false;
      }
    };
    if (!u || r.endereco.length >= 2000 || !(this.http || (u.protocol === "https:" && !u.port && !u.username)) || Buffer.from(r.auth, "base64url").length !== 16 || !chaveCerta()) throw new Recusa(NAO_RECEBE);
    if (!this.isPushService(u.hostname)) {
      this._logUnknown(u.hostname);
      throw new Recusa(DESCONHECIDO);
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
  ligar({ id: sessao, login }, assinatura, deNovo = false) {
    const nova = this._assinatura(assinatura), corte = this.agora() - GUARDA, vivos = this.vivos();
    const antes = this.d.aparelhos.find((a) => a.login === login && (a.endereco === nova.endereco || a.sessao === sessao));
    if (deNovo && !antes) return false;
    if (antes && antes.sessao === sessao && antes.endereco === nova.endereco && antes.p256dh === nova.p256dh && antes.auth === nova.auth) return true;
    const a = { id: antes ? antes.id : this.idDe(sessao) || crypto.randomBytes(4).toString("hex"), login, sessao, ...nova, em: this.agora() };
    // um navegador é de uma pessoa só, e os que não voltam ao site em 90 dias saem
    this.d.aparelhos = [...this.d.aparelhos.filter((x) => x !== antes && x.endereco !== nova.endereco && (vivos.includes(x) || x.em > corte) && this.pessoas.doLogin(x.login)), a];
    this._gravar();
    this.mudou();
    return true;
  }

  desligar(sessao) {
    this._tirar((a) => a.sessao === sessao);
  }

  _tirar(qual) {
    const ficam = this.d.aparelhos.filter((a) => !qual(a));
    if (ficam.length === this.d.aparelhos.length) return;
    this.d.aparelhos = ficam;
    this._gravar();
    this.mudou();
  }

  // ---- mandar
  /** O serviço notify de um app. */
  async mandar(servico, dados) {
    const id = idDe(servico), a = this.vivos().find((x) => x.id === id);
    if (!a) throw erro("service_not_found", "Este aparelho não recebe mais os avisos do site.");
    const v = doApp(dados);
    if (v) await this._ao(a, v, dados.data || {});
    return null;
  }

  /** O registro de agora há pouco pode levar uns segundos para valer no serviço do navegador, que até lá diz que ele não existe. */
  async _levar(a, headers, body) {
    for (let n = 1; ; n++) {
      const r = await fetch(a.endereco, { method: "POST", headers, body, redirect: "error", signal: AbortSignal.timeout(10000) });
      await r.arrayBuffer();
      if (![404, 410].includes(r.status) || n > 3 || this.agora() - a.em > 60000) return r;
      await new Promise((ok) => setTimeout(ok, this.deNovo));
    }
  }

  async _ao(a, v, d = {}) {
    const no = `${a.id} ${v.tira || v.tag}`;
    if (v.tira && !this.noAr.delete(no)) return; // nunca saiu daqui: não há o que tirar
    const cab = { authorization: assinar(this.d.chaves, a.endereco, this.agora()), "content-encoding": "aes128gcm", "content-type": "application/octet-stream", ttl: String(Number(d.timeout) > 0 ? Math.min(DIA, Math.round(Number(d.timeout))) : DIA), urgency: alta(d) ? "high" : "normal" };
    // o mesmo assunto toma o lugar do que espera o aparelho ligar: um lembrete já feito nem chega a aparecer
    if (v.tira || v.tag) cab.topic = b64(crypto.createHash("sha256").update(v.tira || v.tag).digest()).slice(0, 32);
    let r;
    try {
      r = await this._levar(a, cab, cifrar(JSON.stringify(v), a));
    } catch (e) {
      this.log("Avisos: o serviço do navegador não respondeu:", e.message);
      throw erro("home_assistant_error", NAO_FOI);
    }
    if (!r.ok) {
      this.log("Avisos: o serviço do navegador recusou:", r.status);
      if ([404, 410].includes(r.status)) this._tirar((x) => x.id === a.id); // o navegador deixou de receber
      throw erro("home_assistant_error", NAO_FOI);
    }
    if (v.tag) this.noAr.set(no, `${v.titulo}\n${v.texto}`);
  }

  async testar(sessao) {
    const a = this.daSessao(sessao);
    if (!a) throw new Recusa("Ligue o Receber avisos neste aparelho.");
    try {
      await this._ao(a, doApp({ title: "CorrerIA", message: "Os avisos chegam neste aparelho.", data: { tag: "site-teste", url: "/correria/-/conta" } }), { priority: "high" });
    } catch (e) {
      if (!e.codigo) throw e;
      throw new Recusa("O aviso não saiu. Desligue o Receber avisos, ligue de novo e teste outra vez.", 502);
    }
  }

  /** O sino do Home Assistant (persistent_notification), com a base no site: um aviso para quem administra. O mesmo texto não toca de novo. */
  async sino(servico, dados) {
    if (!["create", "dismiss"].includes(servico)) throw erro("service_not_found", `O serviço persistent_notification.${servico} não existe.`);
    if (!dados.notification_id) throw erro(INVALIDO, "Falta o nome do aviso.");
    const quem = new Set(await this.admins()), v = servico === "dismiss" ? { tira: `sino-${dados.notification_id}` } : doApp(doSino(dados));
    const para = this.vivos().filter((a) => quem.has(a.login) && (v.tira || this.noAr.get(`${a.id} ${v.tag}`) !== `${v.titulo}\n${v.texto}`));
    await Promise.all(para.map((a) => this._ao(a, v).catch((e) => {
      if (!e.codigo) throw e; // o que não chegou num aparelho não segura os outros
    })));
    return null;
  }

  /** A pessoa tocou num botão do aviso. */
  tocou({ id: sessao, login }, { acao, tag }) {
    const a = this.daSessao(sessao), t = String(acao || "");
    if (!a) throw new Recusa("Este aparelho não recebe os avisos do site.");
    if (!t || t.length > 200) throw new Recusa("Não entendi o botão.");
    this.noAr.delete(`${a.id} ${tag}`); // o aviso tocado sai da tela
    this.emitir(EVENTO, { action: t, tag: String(tag || ""), device_id: `site_${a.id}` }, login);
  }
}
