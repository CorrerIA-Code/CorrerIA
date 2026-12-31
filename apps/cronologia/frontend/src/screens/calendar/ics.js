// Reads the events of an .ics file (from an e-mail invitation, another
// calendar export…) so they can be reviewed and added to a calendar.
import { ymd, hm, fromYmd } from "../../helpers/util.js";

// O que veio sem nome no arquivo. Até a 1.282.1 ele entrava no calendário como «Evento»
const NO_NAME = "Compromisso", NO_NAME_BEFORE = "Evento";
/** Para comparar com o calendário: o sem nome de antes e o de hoje são o mesmo, e trazer o arquivo de novo não dobra. */
export const withNameOfToday = (e) => (e.summary === NO_NAME_BEFORE ? { ...e, summary: NO_NAME } : e);

// one pass: "\\n" is a backslash and an n (C:\\novos), "\n" a line break
const unescape = (s) => s.replace(/\\([nN,;\\])/g, (m, c) => (c === "n" || c === "N" ? "\n" : c));

function unfold(text) {
  return text.replace(/\r\n/g, "\n").replace(/\n[ \t]/g, "").split("\n");
}

function parseLine(line) {
  // the first ":" outside quotes (a parameter like ALTREP="https://…" has its own)
  let colon = -1;
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    if (line[i] === '"') quoted = !quoted;
    else if (line[i] === ":" && !quoted) {
      colon = i;
      break;
    }
  }
  if (colon < 0) return null;
  const head = line.slice(0, colon);
  const value = line.slice(colon + 1);
  const [name, ...params] = head.split(";");
  const p = {};
  for (const x of params) {
    const [k, v] = x.split("=");
    if (k) p[k.toUpperCase()] = (v || "").replace(/^"|"$/g, "");
  }
  return { name: name.toUpperCase(), params: p, value };
}

/** Offset (ms) of a time zone at a given UTC instant, using the browser's Intl. */
function tzOffset(tz, utcMs) {
  try {
    const f = new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" });
    const parts = Object.fromEntries(f.formatToParts(new Date(utcMs)).map((x) => [x.type, x.value]));
    const asUtc = Date.UTC(+parts.year, +parts.month - 1, +parts.day, +parts.hour % 24, +parts.minute, +parts.second);
    return asUtc - utcMs;
  } catch {
    return null;
  }
}

const WD = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];
/** «20261101T020000» como se fosse UTC: a hora do relógio daquele fuso, em ms. */
const wallMs = (v) => {
  const m = /^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})/.exec(v || "");
  return m ? Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]) : null;
};
/** «-0500» -> ms */
const offsetMs = (v) => {
  const m = /^([+-])(\d{2})(\d{2})/.exec(v || "");
  return m ? (m[1] === "-" ? -1 : 1) * (+m[2] * 60 + +m[3]) * 60000 : null;
};

/**
 * Os fusos que o arquivo descreve (o VTIMEZONE): Map nome → partes {start, to, from, rule}. O Outlook dá aos fusos os nomes do Windows («Eastern
 * Standard Time»), que o navegador não conhece, e a reunião das 10h de Nova York ficava às 10h daqui.
 */
function fileZones(lines) {
  const zones = new Map();
  let name = "";
  let part = null;
  for (const line of lines) {
    if (/^BEGIN:VTIMEZONE/i.test(line)) name = "";
    else if (/^BEGIN:(STANDARD|DAYLIGHT)/i.test(line)) part = {};
    else if (/^END:(STANDARD|DAYLIGHT)/i.test(line)) {
      if (name && part && part.start != null && part.to != null) zones.set(name, [...(zones.get(name) || []), part]);
      part = null;
    } else {
      const p = /^(TZID|DTSTART|TZOFFSETTO|TZOFFSETFROM|RRULE)[:;]/i.test(line) ? parseLine(line) : null;
      if (!p) continue;
      if (p.name === "TZID" && !part) name = p.value.trim();
      else if (!part) continue;
      else if (p.name === "DTSTART") part.start = wallMs(p.value.trim());
      else if (p.name === "TZOFFSETTO") part.to = offsetMs(p.value.trim());
      else if (p.name === "TZOFFSETFROM") part.from = offsetMs(p.value.trim());
      else if (p.name === "RRULE") part.rule = Object.fromEntries(p.value.trim().toUpperCase().split(";").map((x) => x.split("=")));
    }
  }
  return zones;
}

/** Quando a parte começa a valer num ano: a data dela ou, com a regra, o «segundo domingo de março» daquele ano. null: não vale. */
function beginsIn(part, year) {
  const s = new Date(part.start);
  if (!part.rule) return part.start;
  if (year < s.getUTCFullYear()) return null;
  const month = part.rule.BYMONTH ? +part.rule.BYMONTH - 1 : s.getUTCMonth();
  const days = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const [, n, wd] = /^([+-]?\d+)?(SU|MO|TU|WE|TH|FR|SA)$/.exec(part.rule.BYDAY || "") || [];
  let day = Math.min(s.getUTCDate(), days);
  if (wd) {
    const among = part.rule.BYMONTHDAY ? part.rule.BYMONTHDAY.split(",").map(Number) : null;
    const hits = Array.from({ length: days }, (_, i) => i + 1).filter((d) => new Date(Date.UTC(year, month, d)).getUTCDay() === WD.indexOf(wd) && (!among || among.includes(d)));
    day = hits.at(n && +n < 0 ? +n : (n ? +n : 1) - 1) || hits.at(-1);
  }
  const at = Date.UTC(year, month, day, s.getUTCHours(), s.getUTCMinutes());
  const until = wallMs(part.rule.UNTIL);
  return until != null && at > until ? null : at;
}

/** A diferença para o UTC (ms) de um fuso do arquivo na hora do relógio dele: a da última mudança antes dela. */
function zoneOffset(parts, wall) {
  const year = new Date(wall).getUTCFullYear();
  const last = parts
    .flatMap((part) => [year - 1, year].map((y) => ({ at: beginsIn(part, y), to: part.to })))
    .filter((x) => x.at != null && x.at <= wall)
    .sort((a, b) => b.at - a.at)[0];
  return last ? last.to : parts[0].from ?? parts[0].to;
}

/** DTSTART/DTEND value -> {allDay, date: Date}. zones: os fusos que o arquivo traz. */
function parseDate(prop, zones = new Map()) {
  const v = prop.value.trim();
  const m = /^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})?(Z)?)?$/.exec(v);
  if (!m) return null;
  const [, y, mo, d, h, mi, s, z] = m;
  if (h == null || prop.params.VALUE === "DATE") return { allDay: true, date: new Date(+y, +mo - 1, +d) };
  if (z) return { allDay: false, date: new Date(Date.UTC(+y, +mo - 1, +d, +h, +mi, +(s || 0))) };
  const tz = prop.params.TZID;
  if (tz) {
    const guess = Date.UTC(+y, +mo - 1, +d, +h, +mi, +(s || 0));
    const off = tzOffset(tz, guess);
    if (off != null) {
      const first = guess - off;
      const off2 = tzOffset(tz, first);
      return { allDay: false, date: new Date(guess - (off2 != null ? off2 : off)) };
    }
    if (zones.has(tz)) return { allDay: false, date: new Date(guess - zoneOffset(zones.get(tz), guess)) };
  }
  return { allDay: false, date: new Date(+y, +mo - 1, +d, +h, +mi, +(s || 0)) }; // floating: device time
}

/** "PT1H30M" / "P1D" -> ms */
function parseDuration(v) {
  const m = /^([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$/.exec(v.trim());
  if (!m) return null;
  const [, sign, w, d, h, mi, s] = m;
  const ms = ((+w || 0) * 7 * 86400 + (+d || 0) * 86400 + (+h || 0) * 3600 + (+mi || 0) * 60 + (+s || 0)) * 1000;
  return sign === "-" ? -ms : ms;
}

/**
 * Events in the same shape the AI review uses: {title, date, start, end, end_date, location, notes, repeat, rrule} 1.221.0: and uid (when the file
 * has one); of a series, fora (the days taken out: EXDATE, or a cancelled one) and mudadas (the days changed: RECURRENCE-ID), [{de: the day it
 * was,...the event}]. Before, both were lost.
 */
export function parseICS(text) {
  const out = [];
  let cur = null;
  let depth = 0;
  const lines = unfold(text);
  const zones = fileZones(lines);
  for (const line of lines) {
    if (/^BEGIN:VEVENT/i.test(line)) {
      cur = { fora: [] };
      depth = 0;
      continue;
    }
    if (!cur) continue;
    if (/^BEGIN:/i.test(line)) {
      depth++; // VALARM etc.
      continue;
    }
    if (/^END:VEVENT/i.test(line)) {
      out.push(cur);
      cur = null;
      continue;
    }
    if (/^END:/i.test(line)) {
      depth--;
      continue;
    }
    if (depth > 0) continue;
    const p = parseLine(line);
    if (!p) continue;
    if (p.name === "SUMMARY") cur.summary = unescape(p.value);
    else if (p.name === "DESCRIPTION") cur.description = unescape(p.value);
    else if (p.name === "LOCATION") cur.location = unescape(p.value);
    else if (p.name === "DTSTART") cur.dtstart = parseDate(p, zones);
    else if (p.name === "DTEND") cur.dtend = parseDate(p, zones);
    else if (p.name === "DURATION") cur.duration = parseDuration(p.value);
    else if (p.name === "RRULE") cur.rrule = p.value.trim();
    else if (p.name === "STATUS") cur.status = p.value.trim().toUpperCase();
    else if (p.name === "UID") cur.uid = unescape(p.value.trim());
    else if (p.name === "RECURRENCE-ID") cur.de = parseDate(p, zones);
    else if (p.name === "EXDATE") cur.fora.push(...p.value.split(",").map((value) => parseDate({ ...p, value }, zones)).filter(Boolean));
  }
  const events = [];
  const seriesList = new Map(); // uid → the repeating event of the file
  const changedItems = out.filter((e) => e.de);
  for (const e of [...out.filter((x) => !x.de), ...changedItems]) {
    const series = e.de && seriesList.get(e.uid);
    if (series && e.status === "CANCELLED") series.fora.push(ymd(e.de.date));
    if (!e.dtstart || e.status === "CANCELLED") continue;
    const s = e.dtstart.date;
    let end = e.dtend ? e.dtend.date : e.duration != null ? new Date(s.getTime() + e.duration) : null;
    const allDay = e.dtstart.allDay;
    const ev = {
      title: (e.summary || "").trim() || NO_NAME,
      date: ymd(s),
      start: allDay ? "" : hm(s),
      end: "",
      end_date: "",
      location: (e.location || "").trim(),
      notes: (e.description || "").trim().slice(0, 50_000),
      repeat: "",
      rrule: e.rrule && /FREQ=(DAILY|WEEKLY|MONTHLY|YEARLY)/.test(e.rrule) ? e.rrule : "",
    };
    if (allDay) {
      if (end) {
        const last = new Date(end.getFullYear(), end.getMonth(), end.getDate() - 1);
        if (last > s) ev.end_date = ymd(last);
      }
    } else if (end && end > s) {
      ev.end = hm(end);
      if (ymd(end) !== ymd(s)) ev.end_date = ymd(end);
    }
    if (series) {
      series.mudadas.push({ de: ymd(e.de.date), ...ev });
      continue;
    }
    if (e.uid) ev.uid = e.uid;
    if (ev.rrule) {
      Object.assign(ev, { fora: e.fora.map((x) => ymd(x.date)), mudadas: [] });
      if (e.uid) seriesList.set(e.uid, ev);
    }
    events.push(ev);
  }
  for (const ev of events) for (const k of ["fora", "mudadas"]) if (ev[k] && !ev[k].length) delete ev[k];
  return events;
}

export { fromYmd };
