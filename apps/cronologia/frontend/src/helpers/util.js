// Pure helpers shared by the CronologIA screens.
import { CAL_AUTO } from "../../../rootfs/app/helpers/colors.js";
import { rruleOf } from "../../../rootfs/app/services/kinds.js";
import { onRightDay, endDay, monthEndText, ruleEnd } from "../../../rootfs/app/helpers/recurrence.js";
import { NO_CONNECTION } from "../shared/phrases.js";
import { PALETTE, hexToRgba, pad, ymd, hm, fromYmd } from "../shared/basics.js";
export { noticeTime, inTime, PALETTE, hexToRgba, fold, foldKeepLength, clip, ymd, hm, fromYmd, greeting, prepareImage } from "../shared/basics.js";
export { visibleHeight } from "../shared/frame-height.js";
export { NO_CONNECTION } from "../shared/phrases.js";
/** Ninguém respondeu (a conexão, a demora): não foi uma recusa, e pode ter entrado. */
export const noResponse = (err) => err instanceof TypeError || ["ha_fora", "disconnected", "timeout", "ha_error"].includes(err.code);
/**
 * O aviso do que não deu certo: o quê e o porquê («Não consegui salvar: esse calendário não deixa mudar eventos»). Sem a conexão, só a frase da
 * família; o porquê que já diz para tentar de novo também vai sozinho, e o da mudança que o app ainda vai terminar também: não é «não consegui».
 */
export function failedMsg(whatItIs, err) {
  const why = err instanceof TypeError || ["ha_fora", "disconnected"].includes(err.code) ? NO_CONNECTION : err.message;
  return err.code === "termina" || /tente de novo\.$/i.test(why) ? why : `${whatItIs}: ${why}`;
}
// Calendars without a chosen color get these, in order (from helpers/colors.js, the same order on the server, which gives a person the color of their
// calendar)
const AUTO = CAL_AUTO;

export const colorById = (id) => PALETTE.find((c) => c.id === id);

/**
 * A saved color that is not of the palette (an old #hex, the name of a color of another app) becomes the nearest
 * one of the palette (one palette in all the apps of the family); unknown: null.
 */
export function nearestColor(v) {
  if (!v || typeof v !== "string") return null;
  const id = v.trim().toLowerCase();
  const byId = colorById(id) || PALETTE.find((c) => c.label.toLowerCase() === id || c.id === id.normalize("NFD").replace(/[\u0300-\u036f]/g, ""));
  if (byId) return byId;
  const m = /^#?([0-9a-f]{6})$/i.exec(id);
  if (!m) return null;
  const rgb = (h) => [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
  const [r, g, b] = rgb(m[1]);
  let best = null;
  let dist = Infinity;
  for (const c of PALETTE) {
    const [r2, g2, b2] = rgb(c.fill.slice(1));
    // weighted for the eye (a bit more for green, less for blue)
    const d = 2 * (r - r2) ** 2 + 4 * (g - g2) ** 2 + 3 * (b - b2) ** 2;
    if (d < dist) {
      dist = d;
      best = c;
    }
  }
  return best;
}
export const autoColor = (i) => colorById(AUTO[i % AUTO.length]);

export function colorVars(color, dark, prefix = "c") {
  return `--${prefix}:${color.fill};--${prefix}i:${dark ? color.claro || color.fill : color.ink};--${prefix}s:${hexToRgba(color.fill, dark ? 0.18 : 0.15)};`;
}

export const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

/**
 * O campo de número: um campo de texto com inputmode="numeric"; o que não é número sai ao digitar (negativo: aceita o menos na frente). Devolve o
 * que ficou.
 */
export const numberOnly = (e, negative = false) => {
  const t = e.target.value;
  const v = (negative && t.trim().startsWith("-") ? "-" : "") + t.replace(/\D/g, "");
  if (v !== t) e.target.value = v;
  return v;
};
/** "o nome", "o nome e a data", "o nome, a data e o local". */
export const withAnd = (l) => (l.length > 1 ? `${l.slice(0, -1).join(", ")} e ${l.at(-1)}` : l[0] || "");
export const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);

const isAddress = (u) => {
  try {
    return !!new URL(u).host;
  } catch {
    return false;
  }
};

/** Splits text into plain parts and links (for descriptions); o ponto, a vírgula e os outros sinais do fim da frase não são do endereço. */
export function splitLinks(text) {
  const out = [];
  const s = text || "";
  let last = 0;
  for (const m of s.matchAll(/https?:\/\/[^\s<>"')]+/g)) {
    const url = m[0].replace(/[.,;:!?*\]}]+$/, "");
    if (!isAddress(url)) continue;
    if (m.index > last) out.push({ text: s.slice(last, m.index) });
    out.push({ url });
    last = m.index + url.length;
  }
  if (last < s.length) out.push({ text: s.slice(last) });
  return out;
}

// ---------- dates ----------

export const WEEKDAYS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
export const WEEKDAYS_SHORT = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];
export const MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
export const MONTHS_SHORT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
export const startOfDay = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
export const addDays = (d, n) => {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes(), d.getSeconds());
  x.setDate(x.getDate() + n);
  return x;
};
export const addMonths = (d, n) => new Date(d.getFullYear(), d.getMonth() + n, 1);
export const sameDay = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
export const dayDiff = (a, b) => Math.round((startOfDay(a) - startOfDay(b)) / 86400000);
export const startOfWeek = (d, weekStart = 0) => addDays(startOfDay(d), -((d.getDay() - weekStart + 7) % 7));

/** "AAAA-MM-DD" (all-day) or an ISO date-time -> Date. */
export const parseWhen = (s) => (/^\d{4}-\d{2}-\d{2}$/.test(s) ? fromYmd(s) : new Date(s));

/** ISO with the device's offset, which Home Assistant converts to its time zone. */
export function isoLocal(d) {
  const off = -d.getTimezoneOffset();
  const sign = off >= 0 ? "+" : "-";
  return `${ymd(d)}T${hm(d)}:00${sign}${pad(Math.floor(Math.abs(off) / 60))}:${pad(Math.abs(off) % 60)}`;
}

/** "Hoje", "Amanhã", "Ontem" or "quinta, 22 de outubro". */
/** O dia para o leitor de tela, com a data também em hoje, amanhã e ontem: "Hoje, segunda-feira, 28 de dezembro". */
export function dayName(d, now = new Date()) {
  const label = dayLabel(d, now);
  return Math.abs(dayDiff(d, now)) > 1 ? label : `${label}, ${WEEKDAYS[d.getDay()]}, ${d.getDate()} de ${MONTHS[d.getMonth()]}`;
}

export function dayLabel(d, now = new Date(), { long = true, cap: up = true } = {}) {
  const diff = dayDiff(d, now);
  let s;
  if (diff === 0) s = "hoje";
  else if (diff === 1) s = "amanhã";
  else if (diff === -1) s = "ontem";
  else {
    s = `${WEEKDAYS[d.getDay()]}, ${d.getDate()} de ${long ? MONTHS[d.getMonth()] : MONTHS_SHORT[d.getMonth()]}`;
    if (d.getFullYear() !== now.getFullYear()) s += ` de ${d.getFullYear()}`;
  }
  return up ? cap(s) : s;
}

/** "segunda, 19 de outubro" (always the date, never "hoje"). */
export const dateLong = (d) => `${WEEKDAYS[d.getDay()]}, ${d.getDate()} de ${MONTHS[d.getMonth()]}`;
export const dateShort = (d, now = new Date()) => `${d.getDate()} ${MONTHS_SHORT[d.getMonth()]}${d.getFullYear() !== now.getFullYear() ? ` ${d.getFullYear()}` : ""}`;

/** "em 42 min", "em 2 h", "em 3 dias". */
export function untilLabel(ms) {
  const min = Math.round(ms / 60000);
  if (min < 1) return "agora";
  if (min < 60) return `em ${min} min`;
  const h = Math.floor(min / 60);
  const m = min % 60;
  if (h < 24) return m && h < 4 ? `em ${h} h ${m} min` : `em ${h} h`;
  const days = Math.round(h / 24);
  return `em ${plural(days, "dia", "dias")}`;
}

export function durationLabel(ms) {
  const min = Math.round(ms / 60000);
  if (min < 60) return `${min} min`;
  const h = Math.floor(min / 60);
  const m = min % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

// ---------- recurrence ----------

// short: o Não do Repete do evento. Os outros com as palavras da rotina, do remédio e da conta (Todo dia, Toda semana…; antes, Diário, Semanal,
// Mensal e Anual)
export const REPEATS = [
  { id: "", label: "Não repete", short: "Não" },
  { id: "DAILY", label: "Todo dia" },
  { id: "WEEKLY", label: "Toda semana" },
  { id: "MONTHLY", label: "Todo mês" },
  { id: "YEARLY", label: "Todo ano" },
];
/** O nome de uma delas no botão e ao lado do título fechado. */
export const repeatsName = (id) => { const r = REPEATS.find((x) => x.id === id) || REPEATS[0]; return r.short || r.label; };

/** 1.219.0 (o Outro do Repete): a regra com o «a cada {n, unit}»; os dias da semana e o fim ficam quando a unidade é a mesma. */
export function withEach(rrule, each) {
  const newOne = rruleOf(each);
  const isEqual = freqOf(rrule) === freqOf(newOne);
  const rest = String(rrule || "").replace(/^RRULE:/, "").split(";").filter((x) => x && !/^(FREQ|INTERVAL)=/.test(x) && (isEqual || /^(UNTIL|COUNT)=/.test(x)));
  return [newOne, ...rest].join(";");
}

// A janela que abre uma vez de uma série guarda o dia do mês dela (diaMes) e a data em que abriu (abriuEm): sem trocar a data, a conta do dia 31
// aberta em 28 de fevereiro continua do dia 31
export const openedInTurn = (rrule, date) => ({ diaMes: endDay(rrule), abriuEm: date });
export const seriesDay = (f) => (f.date === f.abriuEm && f.diaMes) || 0;

/** O que acontece nos meses (ou anos) sem o dia escolhido, para dizer embaixo do Repete; nos outros dias, "". */
export function inShortMonth(freq, f) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(f.date || "") || !endDay(onRightDay(`FREQ=${freq}`, f.date, seriesDay(f)))) return "";
  return freq === "YEARLY" ? "Nos anos sem 29 de fevereiro, no dia 28." : "Nos meses curtos, no último dia.";
}

/** "FREQ=WEEKLY;INTERVAL=2" -> "A cada 2 semanas". allDay: a série é de dia todo. */
export function rruleLabel(rrule, allDay = false) {
  if (!rrule) return "";
  const p = Object.fromEntries(
    rrule
      .replace(/^RRULE:/, "")
      .split(";")
      .map((x) => x.split("=")),
  );
  const n = Number(p.INTERVAL || 1);
  const unit = { DAILY: ["Todo dia", "dias"], WEEKLY: ["Toda semana", "semanas"], MONTHLY: ["Todo mês", "meses"], YEARLY: ["Todo ano", "anos"] }[p.FREQ];
  if (!unit) return "Repete";
  let s = n > 1 ? `A cada ${n} ${unit[1]}` : unit[0];
  if (p.BYDAY && p.FREQ === "WEEKLY") {
    const map = { SU: "dom", MO: "seg", TU: "ter", WE: "qua", TH: "qui", FR: "sex", SA: "sáb" };
    s += ` (${p.BYDAY.split(",").map((d) => map[d] || d).join(", ")})`;
  }
  const end = monthEndText(rrule); // «Todo mês, no último dia útil»
  if (end) s += `, ${end}`;
  if (p.COUNT) s += `, ${plural(Number(p.COUNT), "vez", "vezes")}`;
  else {
    // O fim vem em UTC, e o das 23:59 daqui já é o dia seguinte lá; numa série de dia todo vale a data escrita (como no seriesDays)
    const last = ruleEnd(p.UNTIL);
    const d = last && (allDay ? new Date(`${last.dia}T00:00:00`) : new Date(last.ms));
    if (d) s += `${end ? "," : ""} até ${d.getDate()}/${d.getMonth() + 1}/${d.getFullYear()}`;
  }
  return s;
}

// Repete › Toda semana com os dias da semana (toda terça e quinta): BYDAY, na ordem de domingo a sábado
export const BYDAY_CODES = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];

/** The days of a weekly rule (0 = domingo); without BYDAY, the weekday of `date` (AAAA-MM-DD). */
export function weekDaysOf(rrule, date) {
  const m = /(?:^|;)BYDAY=([A-Z,0-9+-]+)/.exec(String(rrule || "").replace(/^RRULE:/, ""));
  const days = m ? m[1].split(",").map((d) => BYDAY_CODES.indexOf(d.replace(/^[+-]?\d+/, ""))).filter((i) => i >= 0) : [];
  if (days.length) return [...new Set(days)].sort((a, b) => a - b);
  const d = /^\d{4}-\d{2}-\d{2}$/.test(date || "") ? new Date(Number(date.slice(0, 4)), Number(date.slice(5, 7)) - 1, Number(date.slice(8, 10))) : null;
  return d ? [d.getDay()] : [];
}

/** A weekly rule with these days, keeping the rest of `rrule` (the interval, the end). */
export function withWeekDays(rrule, days) {
  const parts = String(rrule || "FREQ=WEEKLY").replace(/^RRULE:/, "").split(";").filter((x) => x && !/^BYDAY=/.test(x) && !/^FREQ=/.test(x));
  const list = [...new Set(days)].filter((i) => i >= 0 && i < 7).sort((a, b) => a - b);
  return ["FREQ=WEEKLY", ...parts, ...(list.length ? [`BYDAY=${list.map((i) => BYDAY_CODES[i]).join(",")}`] : [])].join(";");
}

/** The first day from `date` (included) that is one of `days` (0 = domingo), AAAA-MM-DD. */
export function firstWeekDay(date, days) {
  if (!days.length || !/^\d{4}-\d{2}-\d{2}$/.test(date || "")) return date;
  const d = new Date(Number(date.slice(0, 4)), Number(date.slice(5, 7)) - 1, Number(date.slice(8, 10)));
  for (let k = 0; k < 7 && !days.includes(d.getDay()); k++) d.setDate(d.getDate() + 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export const freqOf = (rrule) => {
  const m = /FREQ=(\w+)/.exec(rrule || "");
  return m ? m[1] : "";
};

/**
 * Names of to-do lists without the words they share at the start, when 2 or
 * more ("Notas da Assistente Shopping list" and "… To-do list" ->
 * "Shopping list" and "To-do list"). id -> {short, group}.
 */
export function shortNames(lists) {
  const words = new Map(lists.map((l) => [l.id, String(l.name || "").split(/\s+/).filter(Boolean)]));
  const out = new Map();
  for (const l of lists) {
    const w = words.get(l.id);
    let best = 0;
    for (const o of lists) {
      if (o.id === l.id) continue;
      const v = words.get(o.id);
      let n = 0;
      while (n < w.length - 1 && n < v.length - 1 && w[n].toLowerCase() === v[n].toLowerCase()) n++;
      if (n >= 2 && n > best) best = n;
    }
    out.set(l.id, best ? { short: w.slice(best).join(" "), group: w.slice(0, best).join(" ") } : { short: l.name, group: "" });
  }
  return out;
}

