// Embaixo do Todo mês (e do «A cada N meses») da conta e da rotina, em que dia do mês: no da data, no último dia do mês ou no último dia útil (de
// segunda a sexta). O dia que a pessoa escolheu fica no f.date; o que a janela mostra e grava é o da dialogDate, já no dia certo daquele mês.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { ymd } from "../../helpers/util.js";
import { withMonthEnd, atMonthEnd } from "../../../../rootfs/app/helpers/recurrence.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

/** Só a conta e a rotina que se repetem em meses. */
const byMonth = (f) =>
  f.kind === "conta" ? f.repeat === "mensal" || (f.repeat === "outro" && f.cada.unit === "meses") : f.kind === "rotina" && (f.freq === "mensal" || (f.freq === "intervalo" && f.intervalU === "meses"));

/** "ultimo", "util" ou "" (no dia da data, ou outra repetição). */
export const windowEnd = (f) => (byMonth(f) && f.noMes !== "dia" && f.noMes) || "";

/**
 * O dia que vale. Numa série que já era do fim do mês (noMesDe: como abriu), a data fica solta, para mudar só esta vez; com
 * serie (Este e os próximos), ela vai para o dia certo do mês. Na nova, o dia que já passou neste mês fica para o que vem.
 */
export function dialogDate(f, series = false, today = ymd(new Date())) {
  const release = f.mode === "edit" && f.noMes === f.noMesDe && !series;
  return release ? f.date : atMonthEnd(f.date, windowEnd(f), f.mode === "add" ? today : "");
}

/** A regra de todo mês da janela, com o fim do mês escolhido. */
export const windowRule = (rrule, f) => (windowEnd(f) ? withMonthEnd(rrule, windowEnd(f)) : rrule);

/** O mesmo para o GerencIA ({no_mes}), quando ele diz que aceita. */
export const inBillMonth = (f) => ({ ultimo: { no_mes: "ultimo_dia" }, util: { no_mes: "ultimo_dia_util" } })[windowEnd(f)] || {};

/** Os três botões. muda(noMes): o escolhido. */
export function inMonthRow(f, change) {
  if (!byMonth(f)) return nothing;
  const day = Number(String(f.date).slice(8));
  const options = [
    ["dia", "calendar-days", day ? `No dia ${day}` : "No dia da data", day ? `no dia ${day}` : nothing],
    ["ultimo", "calendar-check", "Último dia do mês", "no último dia"],
    ["util", "briefcase", "Último dia útil", "no último dia útil"],
  ];
  return html`<div class="chip-row c3 in-month" role="radiogroup" aria-label="Em que dia do mês">${options.map(([k, ic, name, spoken]) => {
    const on = f.noMes === k;
    return html`<button type="button" class="pick ${on ? "on" : ""}" role="radio" aria-checked=${on ? "true" : "false"} data-valor=${on ? spoken : nothing} @click=${() => change(k)}>${icon(ic)}<span>${name}</span></button>`;
  })}</div>`;
}
