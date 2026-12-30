// A Etiqueta de encostar de uma rotina ou de um remédio: a etiqueta NFC gravada pelo aplicativo do Android (routes/tag-touch.js) ou no Home Assistant
// (o evento tag_scanned). A pessoa toca em Ler agora na janela do item e encosta o celular; daí em diante, cada toque marca Feito em nome de quem
// encostou. A etiqueta é do item, e não de um dia nem
// do uid do evento: fica pelo tipo, pelo nome e por quem faz ou toma (o remédio com três horários são três eventos).
import crypto from "node:crypto";
import { foldText, ymdOf } from "../services/kinds.js";
import { READ_MS, tagOfThe } from "../services/touch-tag.js";
import { asActor } from "../helpers/actor.js";
import { routinesAt } from "../services/routines-at.js";
import { PLENTY } from "../helpers/plenty.js";

const HOUR = 3600000;
const STORES = 3 * READ_MS; // a resposta fica à espera da tela que caiu enquanto o celular lia
const AGAIN = 5000; // o mesmo toque lido duas vezes; pouco, para quem lê e já experimenta
const BEFORE = HOUR; // a dose de daqui a até 1 hora já vale
const AFTER = 12 * HOUR;
const MAX = PLENTY;
const MAX_TOUCHES = 20; // os últimos toques do aplicativo em cada etiqueta: o que chega de novo não marca outra vez
const LATE = 10000; // depois disso, o celular já disse que o toque ia esperar, e a resposta vai num aviso
const NO_CONNECTION = ["ha_fora", "disconnected"];
const pad = (n) => String(n).padStart(2, "0");
const hm = (ms) => (({ d }) => `${pad(d.getHours())}:${pad(d.getMinutes())}`)({ d: new Date(ms) });
const text = (s, n = 200) => (typeof s === "string" ? s.trim().slice(0, n) : "");

const touchIds = (v) => (Array.isArray(v) ? v : []).filter((id) => typeof id === "string" && /^[\w-]{16,40}$/.test(id)).slice(-MAX_TOUCHES);

/** As etiquetas guardadas, conferidas: {id da etiqueta: {chave, nome, toques}}. */
export function cleanTags(raw) {
  const out = {};
  for (const [tag, v] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(-MAX)) {
    if (!tag || tag.length > 255 || !v || !/^(rotina|remedio)\|[^|]+\|/.test(v.chave || "")) continue;
    const taps = touchIds(v.toques);
    out[tag] = { chave: String(v.chave).slice(0, 200), nome: text(v.nome), ...(taps.length ? { toques: taps } : {}) };
  }
  return out;
}

/** «O toque foi às 22:10.», e o dia quando não foi hoje. */
const touchTime = (at, now) => {
  const d = new Date(at);
  return `O toque foi ${ymdOf(d) === ymdOf(new Date(now)) ? "" : `em ${pad(d.getDate())}/${pad(d.getMonth() + 1)}, `}às ${hm(at)}.`;
};

export class Tags {
  /** home: as ocorrências, as pessoas e o Feito; mandar(celular, {title, message, data}). */
  constructor({ store, log, home, mandar: doSend, espera: waits = READ_MS }) {
    Object.assign(this, { store, log, home, mandar: doSend, espera: waits });
    this.leituras = new Map(); // o número do pedido -> {pessoa, ate, r, pronto, resolve}
    this.ultima = { tag: "", em: 0 };
  }

  get todas() {
    return this.store.data.etiquetas;
  }

  /** Para a tela: {chave do item: id da etiqueta}. */
  indice() {
    return Object.fromEntries(Object.entries(this.todas).map(([tag, v]) => [v.chave, tag]));
  }

  // ------------------------------------------------------------------ o Ler agora

  /**
   * A próxima etiqueta que a pessoa encostar: {tag, de}; de: o nome do item que já a usa. {} quando ninguém encostou a tempo.
   * pedido: o número da janela; o mesmo de novo (o celular que lê perde a conexão por um instante) continua o que estava.
   */
  ler(request, person = "", now = Date.now()) {
    for (const [k, l] of this.leituras) if (now > l.ate + STORES) this.leituras.delete(k);
    const was = this.leituras.get(request);
    if (was) return was.pronto;
    const l = { pessoa: person, ate: now + this.espera };
    l.pronto = new Promise((ok) => (l.resolve = ok));
    l.relogio = setTimeout(() => l.resolve({}), this.espera);
    if (l.relogio.unref) l.relogio.unref();
    this.leituras.set(request, l);
    return l.pronto;
  }

  /** A pessoa desistiu (Cancelar) ou fechou a janela. */
  para(request) {
    const l = this.leituras.get(request);
    if (!l) return;
    clearTimeout(l.relogio);
    l.resolve({});
    this.leituras.delete(request);
  }

  // ------------------------------------------------------------------ de que item é

  /** tag: o id dela; "" tira a do item. Um item tem uma etiqueta, e a etiqueta é de um item só. */
  guarda(ev, tag) {
    const key = tagOfThe(ev);
    if (!key) return;
    const { etiquetas: tags } = this.store.data;
    const { toques: taps } = tags[tag] || {};
    for (const [t, v] of Object.entries(tags)) if (v.chave === key || t === tag) delete tags[t];
    if (text(tag, 255)) tags[text(tag, 255)] = { chave: key, nome: text(ev.summary), ...(taps ? { toques: taps } : {}) };
    for (const t of Object.keys(tags).slice(0, -MAX)) delete tags[t];
    this.store.save();
    this.home.changed();
  }

  /** O nome ou quem faz mudou: a etiqueta vai junto, quando nenhum outro horário ficou com o de antes. */
  mudou(was, ev, uid) {
    const [src, to] = [tagOfThe(was), tagOfThe(ev)];
    const tag = src && to && src !== to && this.indice()[src];
    if (!tag) return;
    const today = new Date().setHours(0, 0, 0, 0);
    for (const o of this.home.occurrences()) if (o.start >= today && o.raw.uid !== uid && tagOfThe(o.raw) === src) return;
    this.guarda(ev, tag);
  }

  // ------------------------------------------------------------------ o toque

  /** O evento tag_scanned do Home Assistant. */
  async lida(ev, now = Date.now()) {
    const tag = text(ev && ev.data && ev.data.tag_id, 255);
    if (!tag) return null;
    const who = this.home.whoTouched(String(ev.data.device_id || ""), String((ev.context && ev.context.user_id) || ""));
    const r = await this.touched({ tag, who: who, at: now, now: now });
    if (r.read) return r.read;
    if (!r.title) return null;
    await this.responde(who, r.title, r.message, tag);
    return { title: r.title, message: r.message };
  }

  /**
   * O toque lido pelo aplicativo do Android: at, a hora dele; id, o número dele, que não marca duas vezes. retry: a agenda não respondeu, e o
   * aplicativo manda de novo. Quem encostou lê a resposta na tela; a do toque que esperou vai num aviso.
   */
  async fromApp({ tag, id, who, at, now }) {
    const item = this.todas[tag];
    if (item && (item.toques || []).includes(id)) return { known: true, repeated: true };
    if (item && !this.readyFor(item)) return { known: true, retry: true };
    if (item) {
      item.toques = [...(item.toques || []), id].slice(-MAX_TOUCHES); // antes de marcar: se o app cai no meio, o mesmo toque não marca de novo
      this.store.save();
    }
    const r = await this.touched({ tag, who, at, now });
    if (r.retry) {
      item.toques = item.toques.filter((x) => x !== id);
      this.store.save();
    } else if (r.title && now - at > LATE) await this.responde(who, r.title, r.message, tag);
    return r;
  }

  /** O item está na agenda, ou ela já foi lida e ele saiu mesmo. */
  readyFor(item) {
    if ([...this.home.occurrences()].some((o) => tagOfThe(o.raw) === item.chave)) return true;
    return this.home.ha.ready && [...this.home.tracked.values()].every((t) => t.lido);
  }

  /** De quem é a etiqueta e o que o toque faz: {known, read, repeated, retry, title, message}. */
  async touched({ tag, who, at, now }) {
    const item = this.todas[tag];
    const late = now - at > LATE;
    // o Ler agora aberto; a de um item, encostada por outra pessoa da casa, é o Feito dela
    const waiting = late ? null : [...this.leituras.values()].find((l) => !l.r && now <= l.ate && (!item || !who || !l.pessoa || foldText(who) === foldText(l.pessoa)));
    if (waiting) {
      clearTimeout(waiting.relogio);
      waiting.r = { tag, ...(item ? { de: item.nome } : {}) };
      waiting.resolve(waiting.r);
      this.ultima = { tag, em: at };
      return { known: true, read: waiting.r };
    }
    if (!item) return { known: false };
    if (this.ultima.tag === tag && Math.abs(at - this.ultima.em) < AGAIN) return { known: true, repeated: true };
    this.ultima = { tag, em: at };
    try {
      const [title, message] = await asActor({ by: this.home.participant(who) || who || "Etiqueta", via: "" }, () => this.marca(item, who, at, late ? now : 0));
      return { known: true, title, message: late ? `${message} ${touchTime(at, now)}` : message };
    } catch (err) {
      this.log.warn(`Etiqueta de «${item.nome}»: ${err.message}`);
      const retry = NO_CONNECTION.includes(err.code);
      if (retry) this.ultima = { tag: "", em: 0 };
      return { known: true, retry, title: `⚠️ ${item.nome}`, message: "Não consegui marcar. Marque no CronologIA." };
    }
  }

  /** Marca o que é da hora do toque (agora); devolve o título e a frase do aviso. lateNow: a hora de verdade, quando o toque esperou. */
  async marca(item, who, now, lateNow = 0) {
    const dele = [...this.home.occurrences()].filter((o) => tagOfThe(o.raw) === item.chave);
    const kind = item.chave.split("|")[0];
    const name = dele.length ? dele[0].raw.summary : item.nome;
    const by = who || (dele[0] && dele[0].k.who) || "";
    const sameDay = !lateNow || ymdOf(new Date(now)) === ymdOf(new Date(lateNow));
    if (!dele.length) return [`🏷️ ${name}`, "Não está mais na agenda."];
    const done = async (o, word) => {
      await this.home.check(o.key, true, `${who || "Etiqueta"} (etiqueta)`, kind, by, 0, lateNow ? now : 0);
      this.log.info(`Etiqueta: ${name} ${word}${who ? ` por ${who}` : ""}`);
    };
    if (kind === "remedio") {
      const today = ymdOf(new Date(now));
      const isValid = (o) => (o.allDay ? String(o.raw.start).slice(0, 10) === today : o.start <= now + BEFORE && o.start >= now - AFTER);
      // a dose mais perto; a que ainda vem conta em dobro: às 9h05, a das 8h que ninguém tomou vem antes da das 10h
      const far = (o) => (o.allDay ? 0 : o.start > now ? 2 * (o.start - now) : now - o.start);
      const [o] = dele.filter(isValid).sort((a, b) => far(a) - far(b));
      if (!o) return [`💊 ${name}`, `Nada para tomar ${lateNow ? "naquela hora" : "agora"}${this.proxima(dele, lateNow || now)}.`];
      const dose = o.allDay ? (sameDay ? "de hoje" : "daquele dia") : `das ${hm(o.start)}`;
      // já marcada: o toque de novo não marca outra dose
      if (this.home.marcaDe(o)) return [`💊 ${name}`, `A dose ${dose} já estava marcada.`];
      await done(o, "tomado");
      return [`💊 ${name}`, `Tomado: a dose ${dose}.`];
    }
    const keys = new Set(dele.map((o) => o.key));
    const routines = lateNow ? routinesAt(this.home, now) : (this.home.index && this.home.index.routines) || [];
    const ofDay = routines.filter((r) => keys.has(r.key) || (r.uid && dele.some((o) => o.cal === r.cal && o.raw.uid === r.uid)));
    const missing = ofDay.find((r) => !r.done);
    if (missing) {
      await done(missing, "feita");
      return [`✅ ${name}`, who ? `Feita por ${who}.` : "Feita."];
    }
    if (ofDay.length) return [`✅ ${name}`, sameDay ? "Já estava feita hoje." : "Já estava feita."];
    return [`✅ ${name}`, `Não ${sameDay ? "é de hoje" : "era daquele dia"}${this.proxima(dele, lateNow || now)}.`];
  }

  proxima(dele, now) {
    const o = dele.filter((x) => x.start > now && !this.home.marcaDe(x)).sort((a, b) => a.start - b.start)[0];
    if (!o) return "";
    const d = new Date(o.start);
    const day = ymdOf(d) === ymdOf(new Date(now)) ? "hoje" : `${pad(d.getDate())}/${pad(d.getMonth() + 1)}`;
    return `; a próxima é ${day}${o.allDay ? "" : ` às ${hm(o.start)}`}`;
  }

  /** No celular de quem encostou: o que o toque marcou. */
  async responde(who, title, message, tag) {
    const data = { tag: `cronologia-etiqueta-${crypto.createHash("sha1").update(tag).digest("hex").slice(0, 10)}`, group: "cronologia-etiqueta", channel: "Etiquetas", ttl: 0, priority: "high", timeout: 600 };
    for (const phone of who ? this.home.ownPhones(who) : []) await this.mandar(phone, { title, message, data }).catch((err) => this.log.warn(`Etiqueta: o aviso não foi para ${phone}: ${err.message}`));
  }
}
