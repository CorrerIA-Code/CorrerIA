/* O calendário de escolher um dia. */
import { dataCurta } from "../core/state.js";
import { ic } from "../helpers/format.js";
import { desenhar, html } from "../shared/lit.js";

export const diaMais = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
// Outra data: o mês no visual do app (nunca a janela de data do celular), como no ResolvIA; o domingo primeiro
const mesMais = (ym, n) => { const [y, m] = ym.split("-").map(Number); const d = new Date(y, m - 1 + n, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
// ate: o último dia que dá para escolher (os depois ficam inativos; o Vendido: até amanhã, a folga do fuso) meses: tocar no nome do mês mostra os
// meses do ano, com as setas do ano; um toque no mês volta aos dias dele
const MESES_CURTOS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
function calHtml(ym, valor, ate = "", meses = false) {
  const [y, m] = ym.split("-").map(Number);
  const hoje = diaMais(0), n = new Date(y, m, 0).getDate(), antes = new Date(y, m - 1, 1).getDay();
  if (meses) {
    const mes = (k) => `${y}-${String(k + 1).padStart(2, "0")}`;
    return html`<div class="tcal" role="group" aria-label="Escolher o mês"><div class="tcal-h">
        <button type="button" class="btn ghost icon" data-cal="-12" aria-label="Ano anterior">${ic("back", "sm")}</button>
        <button type="button" class="tcal-t" data-cal-meses aria-live="polite" aria-label="${y}: voltar aos dias">${y}</button>
        <button type="button" class="btn ghost icon tcal-next" data-cal="12" aria-label="Próximo ano">${ic("chev", "sm")}</button></div>
        <div class="tcal-m">${MESES_CURTOS.map((nome, k) => html`<button type="button" class="tcal-mes${mes(k) === String(valor).slice(0, 7) ? " on" : ""}${mes(k) === hoje.slice(0, 7) ? " hoje" : ""}" data-mes="${mes(k)}" ?disabled=${ate && mes(k) > ate.slice(0, 7)}>${nome}</button>`)}</div></div>`;
  }
  const titulo = new Date(y, m - 1, 1).toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
  const nomeMes = titulo.charAt(0).toUpperCase() + titulo.slice(1);
  const dia = (k) => `${ym}-${String(k).padStart(2, "0")}`;
  return html`<div class="tcal" role="group" aria-label="Escolher a data"><div class="tcal-h">
        <button type="button" class="btn ghost icon" data-cal="-1" aria-label="Mês anterior">${ic("back", "sm")}</button>
        <button type="button" class="tcal-t" data-cal-meses aria-live="polite" aria-label="${nomeMes}: escolher o mês e o ano">${nomeMes}</button>
        <button type="button" class="btn ghost icon tcal-next" data-cal="1" aria-label="Próximo mês">${ic("chev", "sm")}</button></div>
      <div class="tcal-g">${["D", "S", "T", "Q", "Q", "S", "S"].map((w) => html`<span class="tcal-w" aria-hidden="true">${w}</span>`)}${Array.from({ length: antes }, () => html`<span></span>`)}${Array.from({ length: n }, (_, k) => dia(k + 1)).map((d) =>
      html`<button type="button" class="tcal-d${d === valor ? " on" : ""}${d === hoje ? " hoje" : ""}" data-day="${d}" aria-pressed="${d === valor}" aria-label="${dataCurta(d)}" ?disabled=${ate && d > ate}>${+d.slice(8)}</button>`)}</div></div>`;
}
// O mês de uma Outra data, num lugar só (a Nova tarefa, o Vendido e a Garantia até): as setas trocam o mês (ou o ano, nos meses), o nome do mês
// mostra os meses do ano, e o toque no dia escolhe e fecha o mês (aoEscolher(AAAA-MM-DD))
export function calendario(cal, { ate = "", aoEscolher = () => {} } = {}) {
  const st = { mes: diaMais(0).slice(0, 7), valor: "", meses: false };
  const pinta = (aberto) => { cal.hidden = !aberto; desenhar(aberto ? calHtml(st.mes, st.valor, ate, st.meses) : "", cal); if (aberto) cal.scrollIntoView({ block: "nearest" }); };
  cal.addEventListener("click", (e) => {
    const nav = e.target.closest("[data-cal]"), troca = e.target.closest("[data-cal-meses]"), mes = e.target.closest("[data-mes]"), dia = e.target.closest("[data-day]");
    if (nav) { st.mes = mesMais(st.mes, +nav.dataset.cal); pinta(true); }
    else if (troca) { st.meses = !st.meses; pinta(true); }
    else if (mes && !mes.disabled) { st.mes = mes.dataset.mes; st.meses = false; pinta(true); }
    else if (dia && !dia.disabled) { st.valor = dia.dataset.day; st.mes = st.valor.slice(0, 7); st.meses = false; pinta(false); aoEscolher(st.valor); }
  });
  return {
    abrir() { st.meses = false; pinta(true); },
    fechar() { pinta(false); },
    get aberto() { return !cal.hidden; },
    get valor() { return st.valor; },
    set valor(v) { st.valor = v || ""; if (v) st.mes = v.slice(0, 7); },
  };
}
// daqui a N meses, AAAA-MM-DD (num mês mais curto, o último dia dele: 31/01 + 1 mês = 28/02)
export const emMeses = (n) => {
  const h = new Date(), fim = new Date(h.getFullYear(), h.getMonth() + n + 1, 0).getDate();
  const d = new Date(h.getFullYear(), h.getMonth() + n, Math.min(h.getDate(), fim));
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
