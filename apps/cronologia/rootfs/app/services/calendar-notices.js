// A agenda avisa no celular. O Avisar antes de um compromisso (sem tipo: o remédio tem o aviso dele, services/phone-notices.js) fica nos dados do app
// (store.data.avisar), e não no evento: a descrição é da pessoa. Quem recebe é a pessoa do calendário; no de ninguém, todos da casa que têm celular.
// E, com a opção ligada, quando outra pessoa cria, muda ou apaga um compromisso no calendário de alguém, essa pessoa fica sabendo. O calendário
// que já avisa por outro aplicativo (a pessoa diz qual, em Mais › Calendários) fica de fora.
import crypto from "node:crypto";
import { parseKind, occurrenceKey, personCalendar, foldText } from "./kinds.js";
import { HOUR_OF_DAY, cleanBefore, jaAvisa } from "./notify-before.js";
import { actor } from "../helpers/actor.js";
import { msFrom, dayOf } from "../data/series.js";
import { PLENTY } from "../helpers/plenty.js";

const DAY = 86400000;
const CREATE = 1;
const AFTER = 3 * 3600000; // o «na hora» de um compromisso com hora ainda sai por este tempo (o app podia estar desligado)
const MAX = PLENTY; // de quantos compromissos o app guarda o aviso
const NO = -1; // só este dia da série, sem aviso
const WEEK = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const pad = (n) => String(n).padStart(2, "0");
const dayOnly = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s);
export const hashOf = (key) => crypto.createHash("sha1").update(key).digest("hex").slice(0, 10);
const isSameText = (a, b) => !!a && !!b && foldText(a) === foldText(b);
const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);

/** O instante que o aviso conta: o começo; no de dia todo, as 9h do primeiro dia. */
export const accountOf = (ev) => msFrom(ev.start) + (dayOnly(ev.start) ? HOUR_OF_DAY * 3600000 : 0);

/** «hoje às 15:00», «amanhã, o dia todo», «quinta, 31/12 às 15:00». */
export function whenIs(ev, now = Date.now()) {
  const d = new Date(msFrom(ev.start));
  const today = new Date(now);
  const n = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(today.getFullYear(), today.getMonth(), today.getDate())) / DAY);
  const day = { [-1]: "ontem", 0: "hoje", 1: "amanhã" }[n] || `${WEEK[d.getDay()]}, ${pad(d.getDate())}/${pad(d.getMonth() + 1)}`;
  return `${day}${dayOnly(ev.start) ? ", o dia todo" : ` às ${pad(d.getHours())}:${pad(d.getMinutes())}`}`;
}

/** Os avisos guardados, conferidos: {"cal|uid" ou "cal|uid|vez": {min, em}}. */
export function cleanNotify(raw, clean = cleanBefore) {
  const out = {};
  for (const [k, v] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(-MAX)) {
    if (!/^calendar\.[a-z0-9_]+\|./.test(k) || k.length > 600 || !v || typeof v !== "object") continue;
    const min = v.min === NO ? NO : clean(v.min);
    if (min != null) out[k] = { min, em: Number.isFinite(Date.parse(v.em)) ? v.em : new Date(0).toISOString() };
  }
  return out;
}

export class CalendarNotifies {
  /**
   * home: as pessoas, os celulares e os calendários lidos; achar(cal, título, começo) -> "cal|uid": o Home Assistant não devolve o uid do evento que
   * cria; mandar(celular, {title, message, data}); espera: quanto junta as mudanças antes de avisar; campo e limpa: onde o aviso fica nos dados e o
   * que serve (a Hora de sair, services/leave-notice.js, guarda do mesmo jeito).
   */
  constructor({ store, log, home, achar: find, mandar: doSend, url = () => null, espera: waits = 20000, campo: field = "avisar", limpa: clean = cleanBefore }) {
    Object.assign(this, { store, log, home, achar: find, mandar: doSend, url, espera: waits, campo: field, limpa: clean });
    this.mudancas = new Map(); // "de quem|quem mudou" -> [{oque, ev,...}]
    this.relogio = null;
  }

  alone(cal) {
    return jaAvisa(this.store.data.calendars, cal) === true;
  }

  /** Os calendários em que este aviso não vale. */
  fora(cal) {
    return this.alone(cal);
  }

  /** O calendário é de quem: {nome, celulares}; o de ninguém, nome "" e os celulares de todos. */
  whose(cal) {
    const people = this.store.data.app.people || {};
    const names = this.nomes();
    const cals = [...this.home.calState()].filter(([id, st]) => st && this.home.features(id) & CREATE).map(([id, st]) => ({ id, name: (this.store.data.calendars[id] || {}).name || (st.attributes || {}).friendly_name || id }));
    const name = names.find((n) => (personCalendar(n, people, cals) || {}).id === cal) || "";
    return { nome: name, celulares: name ? this.home.phonesOf(name) : this.todos(names) };
  }

  /** Quem é da casa, sem os pets. */
  nomes() {
    return ((this.home.index && this.home.index.people) || [...this.home.persons.values()]).filter((p) => !p.pet && p.name).map((p) => p.name);
  }

  /** Os celulares de todos da casa. */
  todos(names = this.nomes()) {
    return [...new Set(names.flatMap((n) => this.home.ownPhones(n)))];
  }

  // ------------------------------------------------------------------ o Avisar antes

  /** O aviso deste dia: o só dele ou o da série. */
  ofEvent(cal, raw) {
    const notify = this.store.data[this.campo];
    const a = notify[occurrenceKey(cal, raw)] || notify[`${cal}|${raw.uid}`];
    return a && a.min !== NO ? a : null;
  }

  /** min: em minutos; null tira. rid: só aquele dia da série. */
  guarda(cal, uid, min, rid = "") {
    const notify = this.store.data[this.campo];
    const [series, key] = [`${cal}|${uid}`, `${cal}|${uid}${rid ? `|${rid}` : ""}`];
    const v = this.limpa(min);
    delete notify[key];
    // a série toda com outro aviso: vale para todos os dias dela
    if (!rid) for (const k of Object.keys(notify)) if (k.startsWith(`${series}|`)) delete notify[k];
    if (v != null || (rid && notify[series])) notify[key] = { min: v == null ? NO : v, em: new Date().toISOString() };
    for (const stale of Object.keys(notify).slice(0, -MAX)) delete notify[stale];
    this.store.save();
    if (v != null) this.segue(cal);
    this.home.changed();
  }

  /** O calendário entra nos que o app acompanha: é por ali que ele sabe da hora de agora. */
  segue(cal) {
    if (!this.home.tracked.has(cal)) this.home.track(cal);
  }

  /** O evento que acabou de ser criado: o aviso entra quando ele aparece no calendário. */
  async storeNew(cal, ev, min) {
    if (this.limpa(min) == null || parseKind(ev.description) || this.fora(cal)) return;
    try {
      const key = await this.achar(cal, ev.summary, ev.start);
      this.guarda(cal, key.slice(cal.length + 1), min);
    } catch (err) {
      this.log.warn(`${this.campo === "sair" ? "Hora de sair" : "Avisar antes"} de «${ev.summary}»: ${err.message}`);
    }
  }

  /** Para a tela: {"cal|uid": minutos}; o dia sem aviso de uma série com aviso, -1. */
  indice() {
    return Object.fromEntries(Object.entries(this.store.data[this.campo]).map(([k, v]) => [k, v.min]));
  }

  /** A cada volta do relógio: o que chegou na hora de avisar. */
  async tick(now = Date.now()) {
    // com o aviso de quando outra pessoa muda, os calendários das pessoas também: é deles o «era» e o «agora é»
    if (this.store.data.app.agenda_mudou === true) for (const cal of this.home.calState().keys()) if (!this.alone(cal) && this.whose(cal).nome) this.segue(cal);
    const cals = new Set(Object.keys(this.store.data.avisar).map((k) => k.slice(0, k.indexOf("|"))));
    for (const cal of cals) {
      if (this.alone(cal) || !this.home.calState().has(cal)) continue;
      this.segue(cal);
      for (const raw of this.home.eventosDe(cal)) {
        const a = raw.uid && this.ofEvent(cal, raw);
        if (!a || parseKind(raw.description)) continue;
        const key = occurrenceKey(cal, raw);
        const when = accountOf(raw) - a.min * 60000;
        // o «no dia» de um compromisso de dia todo sai até o fim do dia
        const runsOut = a.min ? accountOf(raw) : dayOnly(raw.start) ? msFrom(raw.start) + DAY : accountOf(raw) + AFTER;
        // o aviso posto depois da hora dele não toca na hora de salvar
        if (now < when || now >= runsOut || Date.parse(a.em) > when) continue;
        if (this.store.wasSent(key, "antes", now) || this.store.data.checks[key]) continue;
        const { celulares: phones } = this.whose(cal);
        this.store.markSent(key, "antes", phones);
        const n = await this.envia(phones, `📅 ${raw.summary}`, this.texto(raw, now), `cronologia-agenda-${hashOf(key)}`);
        if (phones.length) this.store.received(key, n, "antes", now);
      }
    }
  }

  /** «Hoje às 15:00 · Clínica Boa Vista». */
  texto(ev, now = Date.now()) {
    const local = String(ev.location || "").replace(/\s+/g, " ").trim().slice(0, 120);
    return `${capitalize(whenIs(ev, now))}${local ? ` · ${local}` : ""}`;
  }

  /** Devolve em quantos celulares chegou: sem nenhum, quem chama tenta de novo (o received do store.js). */
  async envia(phones, title, message, tag, more = {}) {
    let received = 0;
    const url = this.url();
    const data = { tag, group: "cronologia-agenda", channel: "Agenda", importance: "high", priority: "high", ttl: 0, push: { "interruption-level": "time-sensitive" }, ...(url ? { url, clickAction: url } : {}), ...more };
    for (const phone of phones) {
      await this.mandar(phone, { title, message, data }).then(
        () => (received++, this.log.info(`Agenda: aviso para ${phone}`)),
        (err) => this.log.warn(`Agenda: o aviso para ${phone} falhou: ${err.message}`),
      );
    }
    return received;
  }

  // ------------------------------------------------------------------ outra pessoa mudou

  /**
   * Um compromisso criado (antes: null), mudado ou apagado (depois: null) por aqui. A pessoa do calendário recebe, se não foi ela.
   * As mudanças de uma vez só (o Trazer eventos, o Selecionar) chegam juntas num aviso.
   */
  mudou({ cal, para: to = cal, antes: before = null, depois: after = null }) {
    const { by } = actor();
    if (this.store.data.app.agenda_mudou !== true || !by || [before, after].some((e) => e && parseKind(e.description))) return;
    const alive = (e) => !!e && (msFrom(e.start) >= Date.now() || !!e.rrule);
    if (![before, after].some(alive)) return;
    if (before && after && cal === to && !["summary", "start", "end", "location", "description", "rrule"].some((c) => String(before[c] || "").replace(/^RRULE:/, "") !== String(after[c] || ""))) return;
    const notesDown = (where, o) => {
      if (this.alone(where)) return;
      const { nome: name } = this.whose(where);
      if (!name || isSameText(name, by)) return;
      const k = `${name}|${by}`;
      this.mudancas.set(k, [...(this.mudancas.get(k) || []), o]);
      clearTimeout(this.relogio);
      this.relogio = setTimeout(() => this.manda(), this.espera);
      if (this.relogio.unref) this.relogio.unref();
    };
    if (cal !== to) {
      notesDown(cal, { oque: "tirou", ev: before || after });
      notesDown(to, { oque: "criou", ev: after });
    } else notesDown(cal, { oque: !before ? "criou" : !after ? "tirou" : "mudou", ev: after || before, antes: before });
  }

  async manda() {
    clearTimeout(this.relogio);
    const everyOne = [...this.mudancas];
    this.mudancas.clear();
    for (const [k, itemList] of everyOne) {
      const [name, by] = k.split("|");
      const phones = this.home.phonesOf(name);
      if (!phones.length) continue;
      const [{ oque: what, ev, antes: before }] = itemList;
      const names = [...new Set(itemList.map((x) => x.ev.summary))];
      const title = itemList.length > 1 ? `📅 ${by} mudou a sua agenda` : `📅 ${by} ${{ criou: "adicionou", tirou: "apagou", mudou: "mudou" }[what]} ${ev.summary}`;
      const otherTime = what === "mudou" && (before.start !== ev.start || before.end !== ev.end) && whenIs(before) !== whenIs(ev);
      const message =
        itemList.length > 1
          ? `${itemList.length} mudanças: ${names.slice(0, 3).join(", ")}${names.length > 3 ? ` e mais ${names.length - 3}` : ""}`
          : otherTime
            ? `Era ${whenIs(before)}. Agora é ${whenIs(ev)}.`
            : this.texto(ev);
      await this.envia(phones, title, message, `cronologia-mudou-${hashOf(`${k}|${ev.summary}|${dayOf(ev.start)}`)}`);
    }
  }
}
