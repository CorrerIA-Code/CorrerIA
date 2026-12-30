// A ligação da tela com o servidor do app (/ws e os POST) e com o Home Assistant em volta (tema, pessoa, vibração, endereço).
import { checkAccess, requestAccess, noAccess } from "./access.js";
import { APP } from "../core/app.js";
import { failure, noSentence, FAILED_MSG, NO_CONNECTION, NO_ANSWER } from "./phrases.js";

/** Home Assistant away from the app for this long, the screen says so (a short drop is not noticed). */
const HA_DOWN_MS = 3000;
/** Sem a conexão, um pedido espera a volta por este tempo; depois a tela ouve que não foi (esperava sem fim). */
const QUEUE_MS = 5000;
/** Com alguém esperando, a conexão é tentada de novo em até 1 s (e não nos 15 s de quem ficou fora). */
const RETURN_MS = 1000;
/** Um pedido mandado e sem resposta (a rede do celular que morreu sem avisar). */
const RESPONSE_MS = 15000;

/** Um pedido por HTTP (o que leva um arquivo ou a voz). O que deu errado: o que o servidor disse ou, sem ele, a frase da família. */
export async function askFor(path, opts, noText = noSentence) {
  let res;
  try {
    res = await fetch(new URL(path, location.href), { method: "POST", ...opts });
  } catch {
    throw failure(NO_CONNECTION, "disconnected");
  }
  const body = await res.json().catch(() => null);
  if (res.ok && body) return body;
  throw body && body.error ? Object.assign(failure(body.error, body.code), "tem" in body ? { tem: body.tem } : {}) : noText(res);
}
/** O corpo dos pedidos por HTTP: um JSON, a voz (PCM de 16 kHz, 16 bits) e um arquivo com o nome dele. */
export const jsonBody = (x) => ({ headers: { "content-type": "application/json" }, body: JSON.stringify(x) });
export const voiceBody = (pcm) => ({ headers: { "content-type": "application/octet-stream" }, body: pcm.buffer.slice(pcm.byteOffset, pcm.byteOffset + pcm.byteLength) });
export const fileBody = (file) => ({ headers: { "content-type": "application/octet-stream", "x-file-name": encodeURIComponent(file.name || "") }, body: file });

/** O WebSocket do app: a fila de quem está sem conexão, as assinaturas que voltam e o aviso do Home Assistant fora.
 *  comLimite: os pedidos que também têm um limite para a resposta; fila: 0 = quem espera a volta espera sem limite. */
export class AppConnection {
  constructor(url, { onStatus, onHa, onDados: onData, comLimite: withLimit = null, fila: queue = QUEUE_MS } = {}) {
    this.url = url;
    this.onStatus = onStatus;
    this.onHa = onHa;
    this.onDados = onData; // the data that did not open or is not being saved (data-notice.js)
    this.comLimite = withLimit;
    this.fila = queue;
    this.haUp = true; // the app has Home Assistant (the server says when it goes away and comes back)
    this.nextId = 1;
    this.pending = new Map();
    this.subs = new Set();
    this.byId = new Map();
    this.queue = [];
    this.open = false;
    this.everOpened = false;
    this.backoff = 1000;
    this.reconnectHandlers = [];
    this._connect();
  }

  _connect() {
    this._return = null;
    const ws = new WebSocket(this.url);
    this.ws = ws;
    ws.onopen = () => {
      this.open = true;
      this.backoff = 1000;
      const again = this.everOpened;
      this.everOpened = true;
      for (const sub of this.subs) this._startSub(sub);
      for (const q of this.queue.splice(0)) {
        ws.send(q.text);
        this._limit(q.id);
      }
      // the server says right away when Home Assistant is still away: a second without that, it is back
      if (!this.haUp) this._haT = setTimeout(() => this._ha(true), 1000);
      if (this.onDados) this.onDados(null); // the server says it again, if there still is something to say
      if (this.onStatus) this.onStatus(true);
      if (again) for (const f of this.reconnectHandlers) f();
    };
    ws.onmessage = (ev) => {
      let msg;
      try {
        msg = JSON.parse(ev.data);
      } catch {
        return;
      }
      if (msg.type === "result") {
        const p = this.pending.get(msg.id);
        if (!p) return;
        this.pending.delete(msg.id);
        clearTimeout(p.t);
        if (msg.success) return p.resolve(msg.result);
        const { message, code, page } = msg.error || {};
        p.reject(Object.assign(failure(message || APP.falhou || FAILED_MSG, code), page ? { page } : {}));
      } else if (msg.type === "event") {
        const sub = this.byId.get(msg.id);
        if (sub) sub.cb(msg.event);
      } else if (msg.type === "ha") this._ha(msg.up !== false);
      else if (msg.type === "sem_acesso") noAccess();
      else if (msg.type === "dados" && this.onDados) this.onDados({ voltou: msg.voltou, nao_abriu: msg.nao_abriu, falha: msg.falha, ...(msg.sem_banco ? { sem_banco: true } : {}) });
    };
    ws.onclose = () => {
      const was = this.open;
      this.open = false;
      clearTimeout(this._haT);
      this.byId.clear();
      // o que esperava na fila e a tela já ouviu como falha («Sem conexão») nunca vai depois, quando a conexão volta
      // (o Apagar, o Restaurar ou o Começar do zero minutos depois; tentar de novo criava em dobro)
      this.queue = this.queue.filter((q) => !this.pending.has(q.id));
      for (const [, p] of this.pending) {
        clearTimeout(p.t);
        p.reject(failure(NO_CONNECTION, "disconnected"));
      }
      this.pending.clear();
      if (was && this.onStatus) this.onStatus(false);
      if (!was) checkAccess(); // nem abriu
      this._waits(this.backoff);
      this.backoff = Math.min(this.backoff * 2, 15000);
    };
  }

  /** A próxima tentativa de conexão, daqui a ms. */
  _waits(ms) {
    clearTimeout(this._return);
    this._voltaMs = ms;
    this._return = setTimeout(() => this._connect(), ms);
  }

  onReconnect(fn) {
    this.reconnectHandlers.push(fn);
  }

  /** {type: "ha", up}: back is told at once; away, only when it lasts. */
  _ha(up) {
    clearTimeout(this._haT);
    if (up === this.haUp) return;
    const say = () => {
      this.haUp = up;
      if (this.onHa) this.onHa(up);
    };
    if (up) say();
    else this._haT = setTimeout(say, HA_DOWN_MS);
  }

  _send(obj) {
    const text = JSON.stringify(obj);
    if (this.open) this.ws.send(text);
    else {
      this.queue.push({ id: obj.id, type: obj.type, text });
      if (this.fila && this._return && this._voltaMs > RETURN_MS) this._waits(RETURN_MS);
    }
  }

  sendMessagePromise(msg) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      const p = { resolve, reject, type: msg.type, t: null };
      this.pending.set(id, p);
      this._send({ ...msg, id });
      if (this.open) this._limit(id);
      // (antes da primeira conexão, o bootstrap espera: a tela diz que está abrindo)
      else if (this.fila && this.everOpened) p.t = setTimeout(() => this._givesUp(id), this.fila);
    });
  }

  /** Mandado: agora espera a resposta, que em alguns pedidos também tem um limite. */
  _limit(id) {
    const p = this.pending.get(id);
    if (!p) return;
    clearTimeout(p.t);
    p.t = this.comLimite && this.comLimite.test(p.type) ? setTimeout(() => this._givesUp(id, failure(NO_ANSWER, "timeout")), RESPONSE_MS) : null;
  }

  /** A tela ouve que não foi: o pedido sai também da fila (nunca vai depois). */
  _givesUp(id, err = failure(NO_CONNECTION, "disconnected")) {
    const p = this.pending.get(id);
    if (!p) return;
    clearTimeout(p.t);
    this.pending.delete(id);
    this.queue = this.queue.filter((q) => q.id !== id);
    p.reject(err);
  }

  /** A pessoa fechou a janela sem salvar: o que ela tinha mandado e ainda espera a conexão não vai depois. */
  larga(kinds) {
    for (const q of this.queue) if (kinds.includes(q.type)) this._givesUp(q.id, failure(NO_CONNECTION, "largado"));
  }

  subscribeMessage(cb, msg) {
    const sub = { cb, msg, id: null, first: null };
    this.subs.add(sub);
    const ready = new Promise((resolve, reject) => {
      sub.first = { resolve, reject };
    });
    if (this.open) this._startSub(sub);
    return ready.then(() => async () => {
      this.subs.delete(sub);
      if (sub.id != null) {
        this.byId.delete(sub.id);
        if (this.open) this.sendMessagePromise({ type: "unsubscribe_events", subscription: sub.id }).catch(() => {});
      }
    });
  }

  _startSub(sub) {
    const id = this.nextId++;
    sub.id = id;
    this.byId.set(id, sub);
    this.pending.set(id, {
      resolve: () => {
        if (sub.first) sub.first.resolve();
        sub.first = null;
      },
      reject: (err) => {
        if (err.code === "disconnected") return; // retried after reconnect
        this.byId.delete(id);
        this.subs.delete(sub);
        if (sub.first) sub.first.reject(err);
        sub.first = null;
      },
    });
    this.ws.send(JSON.stringify({ ...sub.msg, id }));
  }
}

/** O endereço do WebSocket do app, do lado da página. */
export function wsAddress() {
  const url = new URL("ws", location.href);
  url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
  return url.href;
}

/** O que o CronologIA e o MemorIA pedem igual ao servidor deles; cada Api soma o que é só do app. */
export class ApiBase {
  constructor(options = {}) {
    this.statusHandlers = [];
    this.haHandlers = [];
    this.dadosHandlers = [];
    const allItems = (queue) => (x) => queue.forEach((f) => f(x));
    this.conn = new AppConnection(wsAddress(), { onStatus: allItems(this.statusHandlers), onHa: allItems(this.haHandlers), onDados: allItems(this.dadosHandlers), ...options });
  }

  onStatus(fn) {
    this.statusHandlers.push(fn);
  }

  /** The app without Home Assistant (false, after 3 s) and with it again (true). */
  onHa(fn) {
    this.haHandlers.push(fn);
  }

  /** What happened to the data file ({voltou, nao_abriu, falha, sem_banco}); null: nothing to say (data-notice.js). */
  onDados(fn) {
    this.dadosHandlers.push(fn);
  }

  onReconnect(fn) {
    this.conn.onReconnect(fn);
  }

  call(type, payload = {}) {
    return this.conn.sendMessagePromise({ type, ...payload });
  }

  /** Um pedido deste app: «ai/status» vira «cronologia/ai/status». */
  meu(kind, payload = {}) {
    return this.call(`${APP.chave}/${kind}`, payload);
  }

  bootstrap() {
    return this.meu("bootstrap");
  }

  /** The card «Os dados não abriram», read: it goes away for the whole house. */
  dadosEntendi() {
    return this.meu("dados/entendi");
  }

  /** Memória da IA (uma só, de todos os apps): get, add {texto}, del {frase} -> {lista, max}. */
  memoriaIa(action, payload = {}) {
    return this.meu(`memoria_ia/${action}`, payload);
  }

  /** Opções › Quem abre este app (access.js). */
  acesso(body) {
    return requestAccess(body);
  }

  novidades() {
    return this.meu("novidades");
  }

  aiStatus() {
    return this.meu("ai/status");
  }

  /** Falar: whether the speech-to-text of Home Assistant works, and the engines to choose from. */
  voiceStatus(fresh = false) {
    return this.meu("voice/status", fresh ? { fresh: true } : {});
  }

  /** Dados › Apagados, o mais novo primeiro. */
  apagados() {
    return this.meu("apagados/list");
  }

  versions() {
    return this.meu("versions/list");
  }

  restoreVersion(name) {
    return this.meu("versions/restore", { name });
  }

  backups() {
    return this.meu("backups/list");
  }

  createBackup() {
    return this.meu("backups/create");
  }

  restoreBackup(name) {
    return this.meu("backups/restore", { name });
  }
}

/** As janelas em volta do app, da mais perto para a de cima (um app pode estar num quadro de outro, dentro do Home Assistant). */
function topDialogs() {
  const out = [];
  try {
    for (let w = window; w && w.parent && w.parent !== w && out.length < 10; ) out.push((w = w.parent));
  } catch {
    /* another origin: nothing to see from there up */
  }
  if (window.top && window.top !== window && !out.includes(window.top)) out.push(window.top);
  return out;
}

export function parentHass() {
  for (const w of topDialogs()) {
    try {
      const el = w.document.querySelector("home-assistant");
      if (el && el.hass) return el.hass;
    } catch {
      /* another origin */
    }
  }
  return null;
}

function haWindow() {
  for (const w of topDialogs()) {
    try {
      if (w.document.querySelector("home-assistant")) return w;
    } catch {
      /* another origin */
    }
  }
  return window.parent;
}

export const mql = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

/** Sistema: the light/dark mode of Home Assistant; outside it, the viewer's choice (the preview), else the system. */
export function detectDark() {
  const p = parentHass();
  if (p && p.themes && typeof p.themes.darkMode === "boolean") return p.themes.darkMode;
  const host = document.documentElement?.getAttribute?.("data-theme");
  if (host === "dark" || host === "light") return host === "dark";
  return !!(mql && mql.matches);
}

/** What the screen can do outside itself, embedded in Home Assistant or opened alone. */
export function appEnv() {
  const embedded = window.parent !== window;
  return {
    topbar: !embedded,
    haptic(type) {
      try {
        const p = haWindow();
        if (p !== window) p.dispatchEvent(new p.CustomEvent("haptic", { detail: type }));
      } catch {
        /* not same origin */
      }
    },
    openInHA(path) {
      try {
        const p = haWindow();
        if (p !== window && p.document) {
          p.history.pushState(null, "", path);
          p.dispatchEvent(new p.CustomEvent("location-changed", { detail: { replace: false } }));
          return;
        }
      } catch {
        /* fall through */
      }
      window.open(path, "_top");
    },
  };
}
