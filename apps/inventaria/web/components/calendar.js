/* O calendário de escolher um dia. */
import { shortDate } from "../core/state.js";
import { ic } from "../helpers/format.js";
import { draw, html } from "../shared/lit.js";

export const dayPlus = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
// Outra data: o mês no visual do app (nunca a janela de data do celular), como no ResolvIA; o domingo primeiro
const addMonth = (ym, n) => { const [y, m] = ym.split("-").map(Number); const d = new Date(y, m - 1 + n, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
// ate: o último dia que dá para escolher (os depois ficam inativos; o Vendido: até amanhã, a folga do fuso) meses: tocar no nome do mês mostra os
// meses do ano, com as setas do ano; um toque no mês volta aos dias dele
const SHORT_MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
function calHtml(ym, value, until = "", months = false) {
  const [y, m] = ym.split("-").map(Number);
  const today = dayPlus(0), n = new Date(y, m, 0).getDate(), before = new Date(y, m - 1, 1).getDay();
  if (months) {
    const month = (k) => `${y}-${String(k + 1).padStart(2, "0")}`;
    return html`<div class="tcal" role="group" aria-label="Escolher o mês"><div class="tcal-h">
        <button type="button" class="btn ghost icon" data-cal="-12" aria-label="Ano anterior">${ic("back", "sm")}</button>
        <button type="button" class="tcal-t" data-cal-meses aria-live="polite" aria-label="${y}: voltar aos dias">${y}</button>
        <button type="button" class="btn ghost icon tcal-next" data-cal="12" aria-label="Próximo ano">${ic("chev", "sm")}</button></div>
        <div class="tcal-m">${SHORT_MONTHS.map((name, k) => html`<button type="button" class="tcal-month${month(k) === String(value).slice(0, 7) ? " on" : ""}${month(k) === today.slice(0, 7) ? " hoje" : ""}" data-mes="${month(k)}" ?disabled=${until && month(k) > until.slice(0, 7)}>${name}</button>`)}</div></div>`;
  }
  const title = new Date(y, m - 1, 1).toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
  const monthName = title.charAt(0).toUpperCase() + title.slice(1);
  const day = (k) => `${ym}-${String(k).padStart(2, "0")}`;
  return html`<div class="tcal" role="group" aria-label="Escolher a data"><div class="tcal-h">
        <button type="button" class="btn ghost icon" data-cal="-1" aria-label="Mês anterior">${ic("back", "sm")}</button>
        <button type="button" class="tcal-t" data-cal-meses aria-live="polite" aria-label="${monthName}: escolher o mês e o ano">${monthName}</button>
        <button type="button" class="btn ghost icon tcal-next" data-cal="1" aria-label="Próximo mês">${ic("chev", "sm")}</button></div>
      <div class="tcal-g">${["D", "S", "T", "Q", "Q", "S", "S"].map((w) => html`<span class="tcal-w" aria-hidden="true">${w}</span>`)}${Array.from({ length: before }, () => html`<span></span>`)}${Array.from({ length: n }, (_, k) => day(k + 1)).map((d) =>
      html`<button type="button" class="tcal-d${d === value ? " on" : ""}${d === today ? " hoje" : ""}" data-day="${d}" aria-pressed="${d === value}" aria-label="${shortDate(d)}" ?disabled=${until && d > until}>${+d.slice(8)}</button>`)}</div></div>`;
}
// O mês de uma Outra data, num lugar só (a Nova tarefa, o Vendido e a Garantia até): as setas trocam o mês (ou o ano, nos meses), o nome do mês
// mostra os meses do ano, e o toque no dia escolhe e fecha o mês (aoEscolher(AAAA-MM-DD))
export function calendarCal(cal, { ate: until = "", aoEscolher: onChoose = () => {} } = {}) {
  const st = { mes: dayPlus(0).slice(0, 7), valor: "", meses: false };
  const paint = (isOpen) => { cal.hidden = !isOpen; draw(isOpen ? calHtml(st.mes, st.valor, until, st.meses) : "", cal); if (isOpen) cal.scrollIntoView({ block: "nearest" }); };
  cal.addEventListener("click", (e) => {
    const nav = e.target.closest("[data-cal]"), swap = e.target.closest("[data-cal-meses]"), month = e.target.closest("[data-mes]"), day = e.target.closest("[data-day]");
    if (nav) { st.mes = addMonth(st.mes, +nav.dataset.cal); paint(true); }
    else if (swap) { st.meses = !st.meses; paint(true); }
    else if (month && !month.disabled) { st.mes = month.dataset.mes; st.meses = false; paint(true); }
    else if (day && !day.disabled) { st.valor = day.dataset.day; st.mes = st.valor.slice(0, 7); st.meses = false; paint(false); onChoose(st.valor); }
  });
  return {
    abrir() { st.meses = false; paint(true); },
    fechar() { paint(false); },
    get aberto() { return !cal.hidden; },
    get valor() { return st.valor; },
    set valor(v) { st.valor = v || ""; if (v) st.mes = v.slice(0, 7); },
  };
}
// daqui a N meses, AAAA-MM-DD (num mês mais curto, o último dia dele: 31/01 + 1 mês = 28/02)
export const inMonths = (n) => {
  const h = new Date(), end = new Date(h.getFullYear(), h.getMonth() + n + 1, 0).getDate();
  const d = new Date(h.getFullYear(), h.getMonth() + n, Math.min(h.getDate(), end));
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
