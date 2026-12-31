// Mais › Configurações › Opções › Prazos › Avisar o que vence hoje: once a day, at the chosen time, each
// person of the house gets on their phone what is due today on their lists (Personalizar › De quem é) and
// on the lists of everyone (the lists shown, with deadlines on). Nothing due today: no alert.
// It goes to the user, never to a device picked here: each person of Home Assistant gets it on the phones tied
// to them there (Configurações › Pessoas, the devices of the person). Tapping the alert opens the app on Prazos.
import os from "node:os";
import { datesInfo } from "../data/store.js";
import { appTitle, trackerDevices, trackerPhones } from "../shared/phones.js";
import { foldTrim } from "../shared/text.js";
import { taskKey } from "../helpers/task-key.js";
import { toIsoDay } from "../shared/dates.js";

const pad = (n) => String(n).padStart(2, "0");
export const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/;
export const PHONE_RE = /^mobile_app_[a-z0-9_]+$/;
export const DEFAULT_TIME = "08:00";
const LATE_MS = 10 * 60 * 1000; // depois disso, o aviso diz que atrasou
const TRY_FOR = 30 * 60 * 1000; // o aviso que nenhum celular recebeu (o Home Assistant reiniciando) sai de novo, de minuto em minuto, por este tempo
const MAX_LINES = 5;
const coded = (code, message) => Object.assign(new Error(message), { code });

/**
 * The list goes to whom? whom: a name or several (people sharing a phone); no owner: everyone's;
 * whom undefined: anyone's, without looking.
 */
export function listFor(prefs, whom) {
  if (whom === undefined || !(prefs && prefs.owner)) return true;
  const names = (Array.isArray(whom) ? whom : [whom]).filter(Boolean);
  return names.some((n) => foldTrim(n) === foldTrim(prefs.owner));
}

/** Address of this app in Home Assistant, for the alert's "open" and Opções › Atalho no celular: /app/<slug> since HA
 * 2026.2 (the old /hassio/ingress/<slug> now opens the default dashboard). Hostname a1b2c3d4-resolvia ->
 * /app/a1b2c3d4_resolvia (RESOLVIA_HOST takes the place of the hostname in the tests); outside Home Assistant, null. */
export function ingressUrl(host = process.env.RESOLVIA_HOST || os.hostname()) {
  return /^[a-z0-9]+-resolvia$/.test(host) ? `/app/${host.replace("-", "_")}` : null;
}

/** The local day and time of a due date of Home Assistant ("2026-11-06" or "2026-11-06T15:00:00-03:00"). */
export function dueParts(due) {
  if (typeof due !== "string" || !due) return null;
  if (/^\d{4}-\d{2}-\d{2}$/.test(due)) return { day: due, time: null };
  const d = new Date(due);
  if (!Number.isFinite(d.getTime())) return null;
  return { day: toIsoDay(d), time: `${pad(d.getHours())}:${pad(d.getMinutes())}` };
}

/**
 * What is due today and how many are late, from the items of each list.
 * lists: Map entity_id -> {name, features, prefs}; items: Map entity_id -> items of Home Assistant.
 * Hidden lists and lists whose dates are only information are left out; with whom (the person of a phone,
 * or null for a phone of nobody), the lists of other people too.
 */
export function dueToday(lists, items, now = new Date(), whom = undefined, days = 0) {
  const today = toIsoDay(now);
  const before = days ? toIsoDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() + days)) : "";
  const out = [];
  const soon = []; // What is due exactly that many days from now
  let late = 0;
  for (const [id, l] of lists) {
    if (!l || (l.prefs && l.prefs.hidden) || datesInfo(l.prefs, l.features)) continue;
    const itemList = listFor(l.prefs, whom);
    if (!itemList && !l.quem) continue;
    for (const i of items.get(id) || []) {
      if (!i || i.status === "completed" || !i.summary) continue;
      const its = l.quem && l.quem[taskKey(i.summary)]; // A tarefa dividida avisa só quem ficou com ela
      if (!(its ? listFor({ owner: its }, whom) : itemList)) continue;
      const p = dueParts(i.due);
      if (!p) continue;
      if (p.day === today || p.day === before) (p.day === today ? out : soon).push({ list: id, listName: l.name, summary: String(i.summary).trim(), time: p.time });
      else if (p.day < today) late++;
    }
  }
  // the timed ones first, by the time; then the rest, by the name
  for (const xs of [out, soon]) xs.sort((a, b) => (a.time || "99").localeCompare(b.time || "99") || a.summary.localeCompare(b.summary, "pt-BR"));
  return { today: out, late, soon, days };
}

/** Up to 5 tasks, one per line, then "e mais N". */
const rows = (xs) => [...xs.slice(0, MAX_LINES).map((t) => `• ${t.summary}${t.time ? ` às ${t.time}` : ""}`), ...(xs.length > MAX_LINES ? [`e mais ${xs.length - MAX_LINES}`] : [])];

/** «Sem Alexa e Google: as listas não responderam.», ou "" com todas. */
const didNotAnswer = (names) => (names.length ? `Sem ${names.join(", ").replace(/, ([^,]*)$/, " e $1")}: ${names.length === 1 ? "a lista não respondeu" : "as listas não responderam"}.` : "");

/**
 * The text: "Vence hoje" and its tasks; Then the ones of some days from now, in the same alert; the late ones at the end. delayed: the time it should
 * have gone, when the app was off then. missing: the names of the lists that did not answer.
 */
export function dueText({ today, late, soon = [], days = 0 }, delayed = "", missing = []) {
  const lines = rows(today);
  if (today.length && soon.length) lines.push("", `${days === 1 ? "Amanhã" : `Em ${days} dias`}:`);
  lines.push(...rows(soon));
  if (late) lines.push(late === 1 ? "E 1 atrasado." : `E ${late} atrasados.`);
  if (missing.length) lines.push("", didNotAnswer(missing));
  if (delayed) lines.push("", `Este aviso é das ${delayed}. O ResolvIA estava parado nesse horário.`);
  const n = today.length || soon.length;
  const when = today.length ? "hoje" : days === 1 ? "amanhã" : `em ${days} dias`;
  return { title: n === 1 ? `📅 Vence ${when}` : `📅 Vencem ${when}: ${n}`, message: lines.join("\n") };
}

/**
 * The settings as kept in the preferences, checked: on, the time and who gets it (Quem recebe: the person.* chosen,
 * or null for every person of the house, as before 2.54.0).
 */
export function alertSettings(app = {}) {
  return {
    on: app.due_alert === true && app.due_off !== true,
    time: TIME_RE.test(app.due_alert_time || "") ? app.due_alert_time : DEFAULT_TIME,
    people: Array.isArray(app.due_alert_people) ? app.due_alert_people.filter((p) => /^person\.[a-z0-9_]+$/.test(p)) : null,
    days: app.due_alert_days >= 1 && app.due_alert_days <= 30 ? app.due_alert_days : 0,
  };
}

export class DueAlert {
  /** lists(): Map entity_id -> {name, features, prefs}; items: Map entity_id -> items; missing(): the lists shown that have not answered yet, as in lists. */
  constructor({ ha, store, lists, items, log, missing = () => [] }) {
    this.missing = missing;
    this.ha = ha;
    this.store = store;
    this.lists = lists;
    this.items = items;
    this.log = log;
  }

  /**
   * Who gets the alert: the persons of Home Assistant, each with the phones tied to them there (the mobile
   * apps among their device trackers, named after the device, shared/phones.js): [{id, name, user_id, phones}], by name.
   */
  async recipients() {
    const [states, services, devices] = await Promise.all([this.ha.send({ type: "get_states" }), this.ha.send({ type: "get_services" }), trackerDevices(this.ha)]);
    const notify = new Set(Object.keys((services && services.notify) || {}).filter((x) => PHONE_RE.test(x)));
    const out = [];
    for (const st of states || []) {
      if (!/^person\.[a-z0-9_]+$/.test(st.entity_id || "")) continue;
      const a = st.attributes || {};
      const phones = trackerPhones(a.device_trackers, notify, devices);
      out.push({ id: st.entity_id, name: a.friendly_name || st.entity_id.slice(7), user_id: a.user_id || null, phones });
    }
    return out.sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
  }

  noteData(tag) {
    const base = ingressUrl();
    const url = base ? `${base}?aba=prazos` : null;
    // the icon of the app (the small one, on Android): every alert arrives as Home Assistant
    return { tag, group: "resolvia-prazos", channel: "Prazos", notification_icon: "mdi:checkbox-marked-circle-outline", ...(url ? { url, clickAction: url } : {}) };
  }

  async send(targets, { title, message }, tag) {
    let sent = 0;
    for (const target of targets) {
      await this.ha
        .send({ type: "call_service", domain: "notify", service: target, service_data: { title: appTitle("ResolvIA", title), message, data: this.noteData(tag) } })
        .then(() => {
          sent++;
          this.log.info(`Aviso de prazos para ${target}`);
        })
        .catch((err) => this.log.warn(`Aviso de prazos para ${target}: ${err.message}`));
    }
    return sent;
  }

  /** The names of the lists of these people that have not answered. */
  missingFor(names) {
    return this.missing().filter((l) => l.quem || listFor(l.prefs, names)).map((l) => l.name);
  }

  /** Each phone of the people who get it (Quem recebe) with whom it belongs to and what is due today for them: [{target, names, due}]. */
  async perPhone(now) {
    const { people, days } = alertSettings(this.store.prefs.app);
    const byPhone = new Map();
    for (const r of await this.recipients()) {
      if (people && !people.includes(r.id)) continue;
      for (const ph of r.phones) byPhone.set(ph, [...(byPhone.get(ph) || []), r.name]);
    }
    const lists = this.lists();
    return [...byPhone].map(([target, names]) => ({ target, names, due: dueToday(lists, this.items, now, names, days) }));
  }

  /**
   * Every minute: at the time, once a day, to each person what is due today for them. The app was off (or without Home Assistant) at the time: it
   * goes when it is back, still on that day, and says so; the days it was off are not made up for. A list has not answered: it waits for it, for
   * TRY_FOR, and then goes saying which. No phone got it: tried again every minute, for TRY_FOR too. Turned on or moved to a time well gone, it starts
   * tomorrow.
   */
  async tick(now = new Date()) {
    const s = alertSettings(this.store.prefs.app);
    const [h, m] = s.time.split(":").map(Number);
    const at = new Date(now);
    at.setHours(h, m, 0, 0);
    const day = toIsoDay(now);
    const key = s.on ? s.time : "";
    const last = this.last;
    this.last = { when: now, key };
    if (!s.on || now < at || this.store.alertSent("prazos") === day) return false;
    if (last && last.key !== key && last.when >= at && now - at > LATE_MS) {
      this.store.markAlert("prazos", day);
      return false;
    }
    if (!this.ha.ready) return false;
    // just started: the items of the lists aren't here yet (tried again in a minute)
    if (!this.items.size) return false;
    if (this.sending) return false; // a volta de antes ainda está mandando
    this.sending = true;
    try {
      return await this.sendDay(now, at, s);
    } finally {
      this.sending = false;
    }
  }

  /** The alert of the day; it counts as sent only when some phone got it. */
  async sendDay(now, at, s) {
    const day = toIsoDay(now);
    const has = (due) => due.today.length + due.soon.length > 0;
    if (!this.trying || this.trying.day !== day) this.trying = { day, since: now, late: now - at > LATE_MS };
    const nobody = s.people && !s.people.length;
    // falta uma lista (o Home Assistant reiniciando), e o que vence nela ainda não se sabe: olha de novo daqui a um minuto, se ainda for hoje
    const lastChance = toIsoDay(new Date(now.getTime() + 2 * 60_000)) !== day;
    if (!nobody && !this.trying.first && !lastChance && this.missing().length && now - this.trying.since < TRY_FOR) return false;
    if (nobody || !has(dueToday(this.lists(), this.items, now, undefined, s.days))) {
      this.trying = null;
      this.store.markAlert("prazos", day);
      return false;
    }
    this.trying.first ||= now; // the first try of the phones
    let phones = [];
    let got = 0;
    try {
      phones = await this.perPhone(now);
      for (const { target, names, due } of phones) if (has(due)) got += await this.send([target], dueText(due, this.trying.late ? s.time : "", this.missingFor(names)), "resolvia-prazos");
    } catch (err) {
      this.log.warn(`Aviso de prazos: ${err.message}`);
    }
    // sem nenhum celular na resposta, os do app do Home Assistant podem ainda não ter subido
    const forSomeone = !phones.length || phones.some((p) => has(p.due));
    if (!got && forSomeone && now - this.trying.first < TRY_FOR) return false;
    this.trying = null;
    this.store.markAlert("prazos", day);
    return got > 0;
  }

  /** Testar: the alert of today now, on the phones of the person using the app (or "nothing due today"). */
  async test(userId, now = new Date()) {
    const all = await this.recipients();
    const me = userId ? all.find((r) => r.user_id === userId) : null;
    if (!me) throw coded("not_a_person", "Sua conta não está ligada a uma pessoa no Home Assistant.");
    if (!me.phones.length) throw coded("no_phone", "Nenhum celular ligado a você.");
    const due = dueToday(this.lists(), this.items, now, me.name, alertSettings(this.store.prefs.app).days);
    const missing = this.missingFor([me.name]);
    const text = due.today.length || due.soon.length ? dueText(due, "", missing) : { title: "📅 Prazos", message: ["Nada vence hoje. Quando vencer, o aviso vem assim.", didNotAnswer(missing)].filter(Boolean).join("\n\n") };
    const sent = await this.send(me.phones, text, "resolvia-prazos-teste");
    if (!sent) throw coded("send_failed", "O aviso não chegou ao celular. Tente de novo.");
    return { sent, today: due.today.length, soon: due.soon.length };
  }
}
