// As horas que cada casa escolhe: a de cada aviso no celular e a que começa cada parte do dia. As contas puras, do servidor e da tela.
const HM = /^([01]\d|2[0-3]):[0-5]\d$/;
export const isTime = (v) => typeof v === "string" && HM.test(v);
export const minutesOf = (hm) => Number(hm.slice(0, 2)) * 60 + Number(hm.slice(3, 5));
const minuteNow = (d) => d.getHours() * 60 + d.getMinutes();

/** A hora de cada aviso, de início, e por quantas horas ele ainda sai se o módulo estava desligado nela. */
export const NOTICE_HOURS = { chuva: ["18:00", 3], diarista: ["18:00", 3], vacinas: ["10:00", 10], documentos: ["10:00", 10] };
export const noticeHour = (which, chosen) => (isTime(chosen) ? chosen : NOTICE_HOURS[which][0]);
/** O aviso sai agora? Da hora escolhida em diante, no mesmo dia. */
export function isNoticeTime(which, chosen, now) {
  const start = minutesOf(noticeHour(which, chosen));
  const at = minuteNow(new Date(now));
  return at >= start && at < start + NOTICE_HOURS[which][1] * 60;
}
/** A hora escolhida, para guardar: a de início não ocupa lugar. */
export const keptHour = (which, v) => (isTime(v) && v !== NOTICE_HOURS[which][0] ? { hora: v } : {});

/** Quantos dias antes o aviso das vacinas e o dos documentos saem. */
export const DAYS_BEFORE = { vacinas: [7], documentos: [90, 30, 0] };
export const MAX_BEFORE = 730;
/** Os dias escolhidos, do maior para o menor; null: os de início. */
export function daysBefore(which, v) {
  const days = [...new Set((Array.isArray(v) ? v : []).filter((n) => Number.isInteger(n) && n >= 0 && n <= MAX_BEFORE))].sort((a, b) => b - a);
  return days.length && days.join() !== DAYS_BEFORE[which].join() ? days : null;
}
export const chosenDays = (which, v) => daysBefore(which, v) || DAYS_BEFORE[which];

/** A opção das vacinas e a dos documentos: {on, avisar, hora?, antes?}; null, desligada. */
export function cleanNotice(which, raw) {
  const v = raw && typeof raw === "object" ? raw : {};
  const before = daysBefore(which, v.antes);
  return v.on || v.avisar ? { on: !!v.on, avisar: !!v.avisar, ...keptHour(which, v.hora), ...(before ? { antes: before } : {}) } : null;
}

/** O Adiar do remédio, em minutos. */
export const SNOOZE = { base: 15, min: 1, max: 720 };
export const snoozeOf = (v) => (Number.isInteger(v) && v >= SNOOZE.min && v <= SNOOZE.max ? v : SNOOZE.base);
export const snoozeSaid = (n) => (n % 60 ? `${n} min` : `${n / 60} ${n === 60 ? "hora" : "horas"}`);

/** Quando começa cada parte do dia, de início. A noite vai até a manhã seguinte. */
export const DAY_PARTS = { manha: "05:00", tarde: "12:00", noite: "18:00" };
/** As partes do dia escolhidas, na ordem do dia; null: as de início, ou as que não fazem um dia. */
export function cleanDayParts(raw) {
  const p = raw && typeof raw === "object" ? raw : {};
  const parts = Object.fromEntries(Object.entries(DAY_PARTS).map(([id, base]) => [id, isTime(p[id]) ? p[id] : base]));
  const inOrder = parts.manha < parts.tarde && parts.tarde < parts.noite;
  return inOrder && Object.keys(DAY_PARTS).some((id) => parts[id] !== DAY_PARTS[id]) ? parts : null;
}

/** O Não avisar entre: as horas em que a casa dorme. Os dois vazios: avisa a qualquer hora. Com o CorrerIA, vale o de lá (share/correria/casa.json). */
export const QUIET = { de: "22:00", ate: "07:00" };
const quietOk = (v) => !!v && typeof v === "object" && ((v.de === "" && v.ate === "") || (isTime(v.de) && isTime(v.ate) && v.de !== v.ate));
export const cleanQuiet = (v) => (quietOk(v) && (v.de !== QUIET.de || v.ate !== QUIET.ate) ? { de: v.de, ate: v.ate } : null);
export const quietOf = (correria, own) => (quietOk(correria) ? correria : quietOk(own) ? own : QUIET);
export function isQuiet({ de: src, ate: until }, now) {
  if (!src) return false;
  const [at, a, b] = [minuteNow(new Date(now)), minutesOf(src), minutesOf(until)];
  return a < b ? at >= a && at < b : at >= a || at < b;
}

/** De quanto em quanto tempo ler os avisos do INMET e da Defesa Civil, em minutos. */
export const READ_EVERY = { base: 30, min: 15, max: 360 };
export const readEvery = (v) => (Number.isInteger(v) && v >= READ_EVERY.min && v <= READ_EVERY.max ? v : READ_EVERY.base);
