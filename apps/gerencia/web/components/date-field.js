/* O campo de data com o calendário. */
import { LONG_MONTHS } from "../helpers/cash-math.js";
import { MONTHS, addMonths, today, iso, pData } from "../helpers/format.js";
import { append, attrs, desenhoSvg, html, live, nothing, renderAtEnd } from "../shared/lit.js";
import { P } from "./icons.js";

export const ic = (n, c = 'ic') => html`<svg class="${c}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${desenhoSvg(P[n])}</svg>`;

/* ------------------------------------------------------------------ campo de data */
// O campo de data da família (o modelo é o Prazo do ResolvIA): atalhos em botões (Hoje, Amanhã, Sábado, Próx. semana;
// Hoje e Ontem numa data que não passa de hoje) e Outra data, que abre o mês ali embaixo, na própria janela (nada da
// janela de data do celular). ‹ e › trocam o mês; tocar no nome do mês mostra os meses do ano (para um vencimento longe).
// O valor fica num campo escondido com o mesmo data-* de antes (data-lf="data", data-f="vencimento"...): escolher
// muda o valor e manda o "input", e quem cuidava do campo continua cuidando.
//   dateField(id, rotulo, valor, liga, { tipo: 'futuro'|'passado'|'livre'|'longe', min, max, opcional, ajuda })
export const DC = {}; // por id: as opções do campo e o mês aberto ({mes: 'AAAA-MM', meses: true} ou nada)
const START_DAYS = ['D', 'S', 'T', 'Q', 'Q', 'S', 'S'];
export const LONG_DAYS = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'];
export const addDays = (d, n) => { const x = new Date(d); x.setDate(x.getDate() + n); return x; };
// os atalhos de cada tipo de data (os que passam do mínimo ou do máximo ficam de fora)
function dateShortcuts(kind, h = today()) {
  if (kind === 'passado') return [['Hoje', iso(h)], ['Ontem', iso(addDays(h, -1))]];
  if (kind === 'livre') return [['Hoje', iso(h)], ['Ontem', iso(addDays(h, -1))], ['Amanhã', iso(addDays(h, 1))]];
  // O vencimento de um investimento, a validade de um benefício e as milhas que vencem: daqui a meses ou anos
  if (kind === 'longe') return [['6 meses', 6], ['1 ano', 12], ['2 anos', 24]].map(([t, n]) => [t, iso(addMonths(h, n))]);
  const dow = h.getDay(), sab = (6 - dow + 7) % 7 || 7, sec = (1 - dow + 7) % 7 || 7;
  const r = [['Hoje', iso(h)], ['Amanhã', iso(addDays(h, 1))]];
  if (sab > 1) r.push(['Sábado', iso(addDays(h, sab))]);
  if (sec > 1) r.push(['Próx. semana', iso(addDays(h, sec))]);
  return r;
}
// "9 dez" (com o ano quando não é o deste ano): o texto do Outra data com uma data escolhida
function shortDate(s, h = today()) {
  const d = pData(s);
  return d ? `${d.getDate()} ${MONTHS[d.getMonth()]}${d.getFullYear() !== h.getFullYear() ? ' ' + d.getFullYear() : ''}` : '';
}
const monthOf = s => (/^\d{4}-\d{2}/.test(s || '') ? s.slice(0, 7) : iso(today()).slice(0, 7));
function changeMonth(ym, n) { const [y, m] = ym.split('-').map(Number), d = new Date(y, m - 1 + n, 1); return iso(d).slice(0, 7); }
export function dateField(id, label, value, turnsOn, op = {}) {
  DC[id] = Object.assign(DC[id] && JSON.stringify(DC[id].liga) === JSON.stringify(turnsOn) ? { mes: DC[id].mes, meses: DC[id].meses } : {}, { rotulo: label, liga: turnsOn, tipo: op.tipo || 'futuro', min: op.min || '', max: op.max || '', opcional: !!op.opcional, ajuda: op.ajuda || '' });
  // op.dobra: fecha pelo título, como os outros campos; fechado, a data (ou Sem data) ao lado
  const val = op.dobra ? html`<span class="fl-val">· ${/^\d{4}-\d{2}-\d{2}$/.test(value || '') ? shortDate(value) : 'Sem data'}</span>` : '';
  return html`<div class="form-field date-choice${op.dobra ? ' fold-c' : ''}" data-fold=${op.dobra || nothing} data-dc="${id}" ${renderAtEnd(dcBody(id, value))}><div class="lbl" id="${id}-l">${label}${val}</div></div>`;
}
function dcBody(id, value) {
  const o = DC[id], v = /^\d{4}-\d{2}-\d{2}$/.test(value || '') ? value : '';
  const inside = x => (!o.min || x >= o.min) && (!o.max || x <= o.max);
  const at = dateShortcuts(o.tipo).filter(([, x]) => inside(x)), fast = at.some(([, x]) => x === v);
  const another = v && !fast;
  return html`<input type="hidden" id="${id}" ${attrs(o.liga)} data-dcv value=${live(v)}>
    <div class="chips date-choice-ch" role="group" aria-labelledby="${id}-l">${at.map(([t, x]) => html`<button type="button" class="chip${x === v ? ' on' : ''}" aria-pressed="${x === v}" data-a="dc" data-id="${id}" data-v="${x}">${ic('calendar-days', 'ic-s')}${t}</button>`)}
      <button type="button" class="chip date-choice-other${another ? ' on' : ''}" aria-pressed="${another}" aria-expanded="${!!o.mes}" data-a="dc-cal" data-id="${id}">${ic('calendar', 'ic-s')}<span>${another ? shortDate(v) : 'Outra data'}</span></button>
      ${o.opcional && v ? html`<button type="button" class="chip" data-a="dc" data-id="${id}" data-v="">${ic('x', 'ic-s')}<span>Sem data</span></button>` : ''}</div>
    ${o.mes ? dcMonth(id, v) : ''}${o.ajuda ? html`<div class="help-text">${o.ajuda}</div>` : ''}`;
}
// o mês (ou, tocando no nome, os meses do ano): domingo primeiro, como nos calendários do Brasil
function dcMonth(id, v) {
  const o = DC[id], [y, m] = o.mes.split('-').map(Number), hj = iso(today());
  const inside = x => (!o.min || x >= o.min) && (!o.max || x <= o.max);
  const nav = (n, txt, can) => html`<button type="button" class="icbtn cal-nav" data-a="dc-mes" data-id="${id}" data-v="${n}" aria-label="${txt}" ?disabled=${!can}>${ic(n < 0 ? 'chevL' : 'chev')}</button>`;
  if (o.meses) {
    const ok = k => (!o.max || `${y}-${String(k + 1).padStart(2, '0')}-01` <= o.max) && (!o.min || iso(new Date(y, k + 1, 0)) >= o.min);
    return html`<div class="cal" role="group" aria-label="Escolher o mês">
      <div class="cal-header">${nav(-12, 'Ano anterior', !o.min || +o.min.slice(0, 4) < y)}<button type="button" class="cal-heading" data-a="dc-meses" data-id="${id}" aria-label="Voltar aos dias">${y}</button>${nav(12, 'Próximo ano', !o.max || +o.max.slice(0, 4) > y)}</div>
      <div class="cal-month-list">${MONTHS.map((t, k) => { const ym = `${y}-${String(k + 1).padStart(2, '0')}`; return html`<button type="button" class="cal-m${ym === monthOf(v) && v ? ' on' : ''}${ym === hj.slice(0, 7) ? ' hoje' : ''}" data-a="dc-ir" data-id="${id}" data-v="${ym}" ?disabled=${!ok(k)}>${t}</button>`; })}</div></div>`;
  }
  const prim = new Date(y, m - 1, 1), days = new Date(y, m, 0).getDate(), cels = [];
  for (let i = 0; i < prim.getDay(); i++) cels.push(html`<span></span>`);
  for (let d = 1; d <= days; d++) {
    const x = `${o.mes}-${String(d).padStart(2, '0')}`, dt = new Date(y, m - 1, d);
    cels.push(html`<button type="button" class="cal-d${x === v ? ' on' : ''}${x === hj ? ' hoje' : ''}" data-a="dc" data-id="${id}" data-v="${x}" aria-pressed="${x === v}" aria-current=${x === hj ? 'date' : nothing} aria-label="${LONG_DAYS[dt.getDay()]}, ${d} de ${LONG_MONTHS[m - 1]} de ${y}" ?disabled=${!inside(x)}>${d}</button>`);
  }
  const before = iso(addDays(prim, -1)), after = iso(new Date(y, m, 1));
  return html`<div class="cal" role="group" aria-label="Escolher a data">
    <div class="cal-header">${nav(-1, 'Mês anterior', !o.min || before >= o.min)}<button type="button" class="cal-heading" data-a="dc-meses" data-id="${id}" aria-live="polite" aria-label="${LONG_MONTHS[m - 1]} de ${y}: escolher o mês">${LONG_MONTHS[m - 1][0].toUpperCase() + LONG_MONTHS[m - 1].slice(1)} de ${y}</button>${nav(1, 'Próximo mês', !o.max || after <= o.max)}</div>
    <div class="cal-day-grid">${START_DAYS.map(t => html`<span class="cal-s" aria-hidden="true">${t}</span>`)}${cels}</div></div>`;
}
// redesenha só o campo (o resto da janela fica como está)
export function dcRender(id) {
  const box = document.querySelector(`[data-dc="${id}"]`), inp = document.getElementById(id);
  if (!box || !DC[id]) return;
  const had = box.contains(document.activeElement);
  append(dcBody(id, inp ? inp.value : ''), box);
  if (had) dcFocus(id);
}
// o foco fica no campo de data depois de redesenhar: no dia escolhido do mês aberto, ou no botão escolhido
export function dcFocus(id) {
  const b = document.querySelector(`[data-dc="${id}"] .cal-d.on, [data-dc="${id}"] .cal-m.on, [data-dc="${id}"] .cal-heading, [data-dc="${id}"] .chip.on`) || document.querySelector(`[data-dc="${id}"] .date-choice-other`);
  if (b) b.focus({ preventScroll: true });
}
// escolher uma data: o valor vai para o campo escondido (o "input" de sempre) e o mês fecha
function dcChoose(id, v) {
  const inp = document.getElementById(id);
  if (!inp || !DC[id]) return;
  DC[id].mes = null; DC[id].meses = false;
  inp.value = v;
  inp.dispatchEvent(new Event('input', { bubbles: true }));
  dcRender(id);
}
export function dcAction(a, id, v) {
  const o = DC[id], inp = document.getElementById(id);
  if (!o) return;
  if (a === 'dc') return dcChoose(id, v);
  if (a === 'dc-cal') { o.mes = o.mes ? null : monthOf(inp && inp.value || (o.min > iso(today()) ? o.min : o.max && o.max < iso(today()) ? o.max : '')); o.meses = false; }
  else if (a === 'dc-mes') o.mes = changeMonth(o.mes, +v);
  else if (a === 'dc-meses') o.meses = !o.meses;
  else if (a === 'dc-ir') { o.mes = v; o.meses = false; }
  dcRender(id);
  if (a === 'dc-cal' && o.mes) { const c = document.querySelector(`[data-dc="${id}"] .cal`); if (c && c.scrollIntoView) c.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
}
