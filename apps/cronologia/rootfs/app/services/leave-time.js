// A Hora de sair de um compromisso com Local. Puro (nada do Node): a tela também importa. Guarda quanto antes do começo a pessoa quer chegar, em
// minutos; 0 é na hora.
import { foldText } from "./kinds.js";
import { requestedBefore, timeBefore } from "./notify-before.js";
import { viaInternet } from "../helpers/calendar-services.js";

/** Até quanto antes, por unidade do Outro. */
export const ARRIVE_MAX = { minutos: 600, horas: 12 };
/** As prontas da janela, em minutos. */
export const ARRIVE_PRESETS = [[0, "Na hora"], [10, "10 min antes"], [120, "2 h antes"]];
/** O que serve: um número inteiro de minutos, de 0 a 12 horas; senão, null. */
export const cleanArrive = (v) => (Number.isInteger(v) && v >= 0 && v <= ARRIVE_MAX.horas * 60 ? v : null);
/** O compromisso tem hora e um lugar para ir. */
export const canLeave = ({ location, allDay }) => !allDay && !!String(location || "").trim() && !viaInternet(location);
/** «na hora», «10 minutos antes». */
export const arriveText = (min) => (min ? `${timeBefore(min)} antes` : "na hora");
/** O pedido à ferramenta do CorrerIA: «na hora», «2 horas antes» ou «nao» (null). Não entendeu: undefined. */
export function arriveOrder(v) {
  const t = foldText(v).trim();
  if (t === "na hora") return 0;
  if (t === "no dia") return undefined;
  const min = requestedBefore(v);
  return min === null ? null : min === undefined || cleanArrive(min) == null ? undefined : min;
}
