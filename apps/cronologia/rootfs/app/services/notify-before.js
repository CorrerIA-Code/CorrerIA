// O Avisar antes de um compromisso. Puro (nada do Node): a tela também importa. O aviso é guardado em minutos; 0 é o próprio dia, só no de dia todo,
// que conta das 9 da manhã.
import { foldText } from "./kinds.js";

const [HOUR, DAY] = [60, 1440];
/** Até quanto antes, por unidade do Outro. */
export const BEFORE_MAX = { minutos: 600, horas: 72, dias: 30 };
export const HOUR_OF_DAY = 9; // o de dia todo não tem hora: conta desta
/** As prontas da janela, em minutos: [as do compromisso com hora, as do de dia todo]. */
export const BEFORE_PRESETS = [
  [[10, "10 minutos"], [60, "1 hora"], [DAY, "1 dia"]],
  [[0, "No dia"], [DAY, "1 dia"]],
];
/** O calendário já avisa no celular por outro aplicativo (o do Google, o do Outlook…)? true, false ou undefined: ninguém respondeu. prefs: os calendars do store. */
export const jaAvisa = (prefs, cal) => ((prefs || {})[cal] || {}).avisa;
/** Só até a 1.280: os que contavam como avisando sozinhos, pela integração. O data/calendar-prefs.js põe a resposta deles, uma vez. */
export const AVISAVAM = new Set(["google", "ms365_calendar", "office365"]);

/** O que serve de aviso: um número inteiro de minutos, de 0 a 30 dias; senão, null. */
export const cleanBefore = (v) => (Number.isInteger(v) && v >= 0 && v <= BEFORE_MAX.dias * DAY ? v : null);
/** 90 -> {n: 90, unit: "minutos"}; 120 -> {n: 2, unit: "horas"}; 2880 -> {n: 2, unit: "dias"}. */
export const beforeOf = (min) => (min % DAY === 0 ? { n: min / DAY, unit: "dias" } : min % HOUR === 0 ? { n: min / HOUR, unit: "horas" } : { n: min, unit: "minutos" });
/** O do Outro em minutos; fora da faixa, null. */
export const beforeMin = ({ n, unit }) => (/^\d+$/.test(String(n)) && Number(n) >= 1 && Number(n) <= (BEFORE_MAX[unit] || 0) ? Number(n) * { minutos: 1, horas: HOUR, dias: DAY }[unit] : null);
const ONE = { minutos: "minuto", horas: "hora", dias: "dia" };
/** «10 minutos», «1 hora», «2 dias». */
export const timeBefore = (min) => (({ n, unit }) => `${n} ${n === 1 ? ONE[unit] : unit}`)(beforeOf(min));
/** «10 minutos antes», «No dia, às 9h». */
export const beforeText = (min) => (min === 0 ? `No dia, às ${HOUR_OF_DAY}h` : `${timeBefore(min)} antes`);
/** O aviso que serve ao trocar o Dia todo: em minutos ou horas não há dia todo; e «no dia» é só dele. */
export const beforeOnDay = (min, allDay) => (min == null ? null : allDay ? (min % DAY === 0 ? min : 0) : min || HOUR);
/** O pedido à ferramenta do CorrerIA: «10 minutos», «1 hora antes», «no dia» ou «nao» (null). Não entendeu: undefined. */
export function requestedBefore(v) {
  const t = foldText(v).trim().replace(/\s+antes$/, "");
  if (t === "nao") return null;
  if (t === "no dia") return 0;
  const m = /^(\d{1,3})\s*(min|minutos?|h|horas?|dias?)$/.exec(t);
  const min = m && beforeMin({ n: m[1], unit: m[2][0] === "m" ? "minutos" : m[2][0] === "h" ? "horas" : "dias" });
  return min || undefined;
}
