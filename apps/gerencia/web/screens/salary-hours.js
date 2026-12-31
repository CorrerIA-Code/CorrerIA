/* O salário por hora. */
import { dateField, ic } from "../components/date-field.js";
import { keyRow, moreHeader, moreLead, labelIc, fieldLabel } from "../components/search.js";
import { TOP_SHEET, STACK, openSheet, closeSheet, renderSheet } from "../components/sheet.js";
import { $ } from "../core/constants.js";
import { render } from "../core/render.js";
import { persist } from "../core/save.js";
import { S, clearDaysOff } from "../core/state.js";
import { WEEKDAYS, LONG_MONTHS, addYm, activeIn, recurringDate, dateInMonth, monthDay, businessDay, capitalize, materialize, monthName, instance, recurringReceipts, sumDay, ymFrom, ymToday } from "../helpers/cash-math.js";
import { MONTHS, NF2, brl, today, iso, merge, moneyNum, pData, parseNum, plural, uid } from "../helpers/format.js";
import { classes, html, doMerge, live, chunks, renderInto, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ADDED, otherButton, afterTheOther, trashFooter } from "./benefit-form.js";
import { btOther, eachForm, inUnit, otherForm, round2 } from "./entry-form-parts.js";
import { notice } from "./home.js";
import { whoGets, subOptions } from "./settings.js";
import { TEXT } from "../shared/text-sizes.js";

/* ------------------------------------------------------------------ Salário por hora */
// As mesmas contas do hourly_salary.py (estado, aplicar), que o servidor também faz ao gravar. As horas de um mês viram o salário do mês seguinte (as de
// dezembro, o que entra em 10/1); no mês de agora, a previsão é a média por dia útil já passado vezes os dias úteis do mês (sábado, domingo e
// feriados fora); sem horas, a estimativa. O salário fica com o valor das horas enquanto não é recebido (isHourLocked, como a conta de luz).
const HOURS_EST = 160, MAX_HOURS = 744, HOURS_NOTE_RE = /(?:^| · )?Horas: .*$/;
function hoursOf(v) {
  if (v == null || typeof v === 'boolean') return null;
  let n;
  if (typeof v === 'number') n = v;
  else {
    const t = String(v).trim().toLowerCase().replace(/\s/g, ''), m = /^(\d{1,3})(?:h|:)(\d{1,2})?(?:min|m)?$/.exec(t);
    if (m) { const mi = +(m[2] || 0); if (mi >= 60) return null; n = +m[1] + mi / 60; } else n = parseNum(t);
  }
  if (!Number.isFinite(n)) return null;
  n = round2(n);
  return n > 0 && n <= MAX_HOURS ? n : null;
}
// «7,5», «172» (uma casa, sem o «,0»): o mesmo do fmt_h do hourly_salary.py
export const fmtH = h => { const t = (Math.floor(round2(h) * 10 + 0.5) / 10).toFixed(1).replace('.', ','); return t.endsWith(',0') ? t.slice(0, -2) : t; };
// As horas de uma linha como foram lançadas («9,25»: 7:30 às 17:30 com 45 min de pausa); o mesmo do fmt_lance do hourly_salary.py
export const hoursTxt = h => String(round2(h)).replace('.', ',');
export const monthNameH = ym => LONG_MONTHS[+ym.slice(5, 7) - 1];
const businessDaysTxt = n => `${n} ${n === 1 ? 'dia útil' : 'dias úteis'}`;
export function hoursCfg(d = S.d) {
  const a = d.ajustes, e = a.hora_mes;
  return { ligado: a.hora_on === true, fixo: String(a.hora_fixo || ''), valor: +a.hora_valor || 0, estimativa: e == null || e === '' || !Number.isFinite(+e) ? HOURS_EST : +e };
}
const hoursList = (d = S.d) => (d.horas || []).filter(x => x && typeof x === 'object');
export function monthHours(ym, d = S.d) { let s = 0; for (const x of hoursList(d)) if (String(x.data || '').slice(0, 7) === ym) s += +x.horas || 0; return round2(s); }
function workdaysUntil(a, m, until) { let n = 0; for (let day = 1; day <= until; day++) if (businessDay(iso(new Date(a, m - 1, day)))) n++; return n; }
function fixedHours(d, c) { return d.recorrencias.find(r => r.id === c.fixo && r.tipo === 'receita') || null; }
function enterHours(d, r, ym) {
  const x = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym && !l.pulado);
  return x && pData(x.data) ? String(x.data).slice(0, 10) : recurringDate(r, ym);
}
export function hoursState(d = S.d, h = today()) {
  const c = hoursCfg(d), r = fixedHours(d, c), ym = iso(h).slice(0, 7), a = h.getFullYear(), m = h.getMonth() + 1;
  const total = workdaysUntil(a, m, new Date(a, m, 0).getDate()), doneList = monthHours(ym, d);
  const todayHas = hoursList(d).some(x => String(x.data || '') === iso(h));
  const pastItems = workdaysUntil(a, m, h.getDate() - 1) + (businessDay(iso(h)) && todayHas ? 1 : 0);
  let media = 0, forecast, source = 'estimativa';
  if (doneList > 0 && pastItems > 0) { media = round2(doneList / pastItems); forecast = round2(Math.max(doneList, doneList / pastItems * total)); source = 'media'; }
  else forecast = round2(Math.max(doneList, c.estimativa));
  const ant = addYm(ym, -1), hPrev = monthHours(ant, d), to = addYm(ym, 1);
  return Object.assign({}, c, { mes: ym, horas: doneList, uteis: pastItems, uteis_mes: total, media, previsao: forecast, fonte: source,
    fixo_nome: r ? String(r.descricao || '') : '', pronto: !!(c.ligado && r && c.valor > 0), para: to, entra: r ? enterHours(d, r, to) : '',
    atual: round2(doneList * c.valor), projetado: round2(forecast * c.valor), anterior: { mes: ant, horas: hPrev, valor: round2(hPrev * c.valor) } });
}
function hoursForecastObs(e) {
  const m = monthNameH(e.mes);
  if (e.fonte === 'media') return `Horas: ${m}, ${fmtH(e.horas)} h em ${businessDaysTxt(e.uteis)} (${fmtH(e.media)} h por dia) · previsão de ${fmtH(e.previsao)} h em ${businessDaysTxt(e.uteis_mes)}`;
  if (e.horas > 0) return `Horas: ${m}, ${fmtH(e.horas)} h até agora · previsão de ${fmtH(e.previsao)} h pela estimativa`;
  return `Horas: ${m}, previsão de ${fmtH(e.previsao)} h pela estimativa`;
}
const hoursFinalObs = (ym, h) => `Horas: ${monthNameH(ym)}, ${fmtH(h)} h`;
// põe as horas no salário: o deste mês (as do mês passado) e o do mês seguinte (a previsão), enquanto não forem recebidos;
// e o valor padrão do fixo, a estimativa vezes a hora (os meses mais à frente). true se mudou.
export function applyHours(d, h = today()) {
  const e = hoursState(d, h);
  if (!e.pronto) return false;
  const r = fixedHours(d, e), targets = [];
  if (e.anterior.horas > 0) targets.push([e.mes, e.anterior.horas, hoursFinalObs(e.anterior.mes, e.anterior.horas)]);
  targets.push([e.para, e.previsao, hoursForecastObs(e)]);
  let changed = false;
  for (const [ym, hh, obs] of targets) {
    if (!activeIn(r, ym)) continue;
    let x = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
    if (x && (x.pago || x.pulado)) continue;
    if (!x) { x = materialize(instance(r, ym)); d.lancamentos.push(x); changed = true; }
    const value = round2(hh * e.valor), rest = String(x.obs || '').replace(HOURS_NOTE_RE, '').replace(/^[ ·]+|[ ·]+$/g, '');
    const newRemark = (rest ? rest + ' · ' : '') + obs;
    if (x.valor !== value || x.obs !== newRemark) { x.valor = value; x.obs = newRemark; changed = true; }
  }
  const defaultValue = round2(e.estimativa * e.valor);
  if (defaultValue > 0 && (+r.valor || 0) !== defaultValue) { r.valor = defaultValue; changed = true; }
  return changed;
}
// o mês ainda não recebido do fixo do salário por hora: o valor vem das horas (como a conta de luz, lockedElectricity)
// (deste mês em diante: um mês passado ainda não recebido fica livre)
export function isHourLocked(f) {
  const c = hoursCfg();
  return c.ligado && !!c.fixo && !!f.id && f.tipo === 'receita' && f.recorrencia === c.fixo && !f.pago && (f.competencia || ymFrom(f.data)) >= ymToday();
}
export function helpTime(f) {
  const mh = addYm(f.competencia || ymFrom(f.data), -1), e = hoursState();
  const src = mh <= e.mes ? `Vem das horas de ${monthNameH(mh)} e muda sozinho.` : `Pela estimativa de ${fmtH(e.estimativa)} h.`;
  return `${src} Para pôr o valor que entrou, marque como recebido.`;
}
// o salário deste mês do fixo, com as horas do mês passado (o recurringCard mostra ele no lugar do valor padrão)
export const recurringHours = rid => hoursCfg().ligado && rid === hoursCfg().fixo ? S.d.lancamentos.find(l => l.recorrencia === rid && l.competencia === ymToday() && !l.pulado && /(?:^| · )Horas: /.test(l.obs || '')) : null;

// Os dias úteis sem nenhuma hora lançada, a mesma conta do dias_sem_horas do hourly_salary.py, com o de hoje depois do Horário do aviso das horas
function isTimeToNotify(a, now) {
  if (a.hora_aviso !== true || !(a.hora_aviso_dias || [1, 2, 3, 4, 5]).includes(now.getDay())) return false;
  const [h, m] = String(a.hora_aviso_hora || '18:00').split(':').map(Number);
  return now.getHours() * 60 + now.getMinutes() >= h * 60 + m;
}
export function daysWithoutTime(now = new Date()) {
  const d = S.d, c = hoursCfg(d), r = fixedHours(d, c), ls = hoursList(d).filter(x => x.data), with_ = new Set(ls.map(x => String(x.data).slice(0, 10)));
  if (!(c.ligado && r && c.valor > 0 && with_.size)) return [];
  const hj = iso(now), ym = hj.slice(0, 7), x = d.lancamentos.find(l => l.recorrencia === r.id && l.competencia === ym);
  // os do mês passado também, enquanto o salário deles (o deste mês) não foi recebido nem pulado
  const isOpen = activeIn(r, ym) && !(x && (x.pago || x.pulado)), until = isTimeToNotify(d.ajustes, now) ? sumDay(hj, 1) : hj;
  // acima de 24 h numa linha é o total da semana ou do mês: ele cobre os outros dias
  const totalsList = new Set(ls.filter(l => +l.horas > 24).map(l => String(l.data).slice(0, 7))), outside = new Set([...with_, ...(d.ajustes.hora_folgas || [])]), first = [...with_].sort()[0], out = [];
  for (let s = `${isOpen ? addYm(ym, -1) : ym}-01`; s < until; s = sumDay(s, 1)) if (s > first && !outside.has(s) && !totalsList.has(s.slice(0, 7)) && businessDay(s)) out.push(s);
  return out;
}
const shortDayH = s => `${WEEKDAYS[pData(s).getDay()]}., ${monthDay(s)}`;
const longDayH = s => { const dt = pData(s); return `${capitalize(WEEKDAYS[dt.getDay()])}, ${dt.getDate()} de ${MONTHS[dt.getMonth()]}`; };
export function hoursNotices() {
  const l = daysWithoutTime(), n = l.length;
  return n ? [notice(n, { 'data-a': 'horas-dias' }, 'warning', 'clock', plural(n, 'dia sem horas', 'dias sem horas'), merge([...l.slice(0, 5).map(shortDayH), n > 5 ? `mais ${n - 5}` : '']))] : [];
}
// a janela do aviso: um dia por linha. Lançar abre o Lançar horas naquele dia, por cima; Não trabalhei tira o dia da conta (a
// folga, em hora_folgas), sem mudar a previsão nem o salário. Sem mais nenhum dia, a janela fecha
export function buildDaysWithoutHours() {
  const l = daysWithoutTime(), bt = (a, s, i, t) => html`<button class="btn out" data-a="${a}" data-v="${s}" aria-label="${t}: ${shortDayH(s)}">${ic(i)}${t}</button>`;
  return { titulo: 'Dias sem horas', icone: 'clock',
    corpo: chunks(l.map(s => html`<div class="hours-day"><b>${longDayH(s)}</b><div class="btns-2">${bt('horas-nova', s, 'plus', 'Lançar')}${bt('horas-folga', s, 'coffee', 'Não trabalhei')}</div></div>`)) || html`<p class="note-text">Nenhum dia sem horas.</p>`,
    pe: l.length > 1 ? html`<button class="btn out is-wide" data-a="horas-folga">${ic('coffee')}Não trabalhei nos ${l.length} dias</button>` : '' };
}
export const removeSlacks = (d, days) => { d.ajustes.hora_folgas = clearDaysOff(d.ajustes.hora_folgas).filter(s => !days.includes(s)); };
export function didNoWork(days) {
  if (!days.length) return;
  persist(d => { d.ajustes.hora_folgas = clearDaysOff([...(d.ajustes.hora_folgas || []), ...days]); },
    days.length === 1 ? `Não trabalhei em ${monthDay(days[0])}` : `Não trabalhei em ${days.length} dias`, d => removeSlacks(d, days))
    .then(ok => { if (ok && TOP_SHEET && TOP_SHEET.montar === buildDaysWithoutHours && !daysWithoutTime().length) closeSheet(); });
}

// o cartão do Agora: a previsão do mês, quanto dá no salário, o que já foi lançado e os botões
export function hoursCard() {
  const e = hoursState();
  if (!e.pronto) return '';
  const nm = monthNameH(e.mes), missing = Math.max(0, round2(e.previsao - e.horas)), w = e.previsao > 0 ? Math.min(100, e.horas / e.previsao * 100) : 0;
  return html`<div class="card hours-card" id="horas"><div class="rot">${labelIc('clock')}<span class="rot-t">Horas de ${nm}</span><b class="hours-rv">${fmtH(e.previsao)} h</b></div>
    <div class="hours-hero"><span class="hours-k">${e.fonte === 'media' ? 'Previsão do mês' : 'Pela estimativa'}</span><b class="hours-v">${fmtH(e.previsao)} h</b>
      <span class="hours-q"><b>${brl(e.projetado, 0)}</b> no salário de ${nm}, que entra em ${monthDay(e.entra)}</span></div>
    <div class="end-rail hours-rail" aria-hidden="true"><i class="already" style="width:${w.toFixed(2)}%"></i></div>
    <div class="hours-bk"><span>${fmtH(e.horas)} h lançadas</span>${missing ? html`<span>faltam ${fmtH(missing)} h</span>` : ''}</div>
    <div class="cash-summary hours-nums"><div><span>Lançadas</span><b>${fmtH(e.horas)} h</b><small>${brl(e.atual, 0)}</small></div>
      <div><span>Por dia útil</span><b>${e.media ? fmtH(e.media) + ' h' : '–'}</b><small>${e.uteis} de ${e.uteis_mes} dias</small></div>
      <div><span>Estimativa</span><b>${fmtH(e.estimativa)} h</b><small>${brl(round2(e.estimativa * e.valor), 0)}</small></div></div>
    <div class="btns-2 hours-bts"><button class="btn new-button" data-a="horas-nova">${ic('plus')}Lançar horas</button><button class="btn out" data-a="horas-ver">${ic('list-checks')}Ver horas</button></div></div>`;
}

// Lançar horas: as horas, o dia (até hoje) e a observação; embaixo, como o mês fica com elas
export let HF = null;
export function openHours(id, ym, about) {
  const x = id ? hoursList().find(y => y.id === id) : null;
  if (id && !x) { toast('Essa linha de horas não existe mais.'); return; }
  const hj = iso(today()), data = x ? x.data : pData(ym) ? ym : ym && ym < hj.slice(0, 7) ? dateInMonth(ym, 31) : hj;  // Ou o dia
  const pause = x && x.pausa != null ? +x.pausa : 60, other = !PAUSES.some(([v]) => v === pause);
  HF = { id: x ? x.id : null, horas: x ? hoursTxt(x.horas) : '', data, obs: x ? x.obs || '' : '', erro: '',
    ini: x && x.ini || '', fim: x && x.fim || '', pausa: pause, outro: other, ...inUnit(other ? pause : 45, ['minutos', 'horas']) };
  openSheet(buildHours, () => { HF = null; }, about);
}
/* Com o Início e o Fim, as Horas saem do horário menos a pausa (o Fim antes do Início passa da meia-noite). «7:30», «7h30», «0730» e «7» valem. */
const PAUSES = [[0, 'Sem pausa', 'x'], [30, '30 min', 'coffee'], [60, '1 h', 'coffee'], [90, '1h30', 'coffee']];
export const pauseTxt = n => n < 60 ? `${n} min` : `${Math.floor(n / 60)}${n % 60 ? 'h' + String(n % 60).padStart(2, '0') : ' h'}`;
// A pausa em minutos: a pronta ou a do Outro (f.outro); com o número fora da faixa, null, e as horas não mudam
export const pauseOf = f => f.outro ? eachForm(f) || null : +f.pausa || 0;
export function minDe(v) {
  const m = /^(\d{1,2})(?:[:h]?(\d{2}))?h?$/.exec(String(v || '').trim().toLowerCase().replace(/\s/g, ''));
  if (!m) return null;
  const h = +m[1], mi = +(m[2] || 0);
  return h < 24 && mi < 60 ? h * 60 + mi : null;
}
export const hhmm = n => `${String(Math.floor(n / 60)).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`;
function hoursFromSchedule(f) {
  const a = minDe(f.ini), b = minDe(f.fim), p = pauseOf(f);
  if (a == null || b == null || p == null) return null;
  const d = (b > a ? b - a : b - a + 1440) - p;
  return d > 0 ? round2(d / 60) : null;
}
// o Horas segue o horário, sem desenhar a folha de novo (o cursor fica no campo)
export function followSchedule() {
  const n = hoursFromSchedule(HF);
  if (n == null) return;
  HF.horas = hoursTxt(n);
  const el = $('#hf-hours');
  if (el && document.activeElement !== el) el.value = HF.horas;
}
export function previewHours() {
  const f = HF, n = hoursOf(f.horas), ym = ymFrom(f.data);
  if (!n || !pData(f.data)) return '';
  const d2 = Object.assign({}, S.d, { horas: hoursList().filter(y => y.id !== f.id).concat([{ id: '_', data: f.data, horas: n }]) }), c = hoursCfg();
  if (ym === ymToday()) {
    const e = hoursState(d2);
    return html`Com estas ${hoursTxt(n)} h, ${monthNameH(ym)} fica com <b>${fmtH(e.horas)} h em ${businessDaysTxt(e.uteis)}</b>${e.media ? `, ${fmtH(e.media)} h por dia` : ''}. Previsão de ${fmtH(e.previsao)} h, ${brl(e.projetado, 0)} no salário de ${monthNameH(ym)}.`;
  }
  const t = monthHours(ym, d2);
  return html`Com estas ${hoursTxt(n)} h, ${monthNameH(ym)} fica com <b>${fmtH(t)} h</b>, ${brl(round2(t * c.valor), 0)} no salário de ${monthNameH(ym)}.`;
}
function buildHours() {
  const f = HF, p = previewHours();
  const body = html`<div class="form-field"><label for="hf-hours">Horas</label><div class="prefix large hours-prefix" ${classes({ error: f.erro })}><input id="hf-hours" data-hf="horas" aria-required="true" inputmode="decimal" autocomplete="off" placeholder="8" .value=${valorVivo(f.horas)}><span>h</span></div>
      ${f.erro ? html`<div class="msg-error">${f.erro}</div>` : html`<div class="help-text">Como 8, 7,5 ou 7:30.</div>`}</div>
    <div class="form-field hf-schedule" data-valor="horario"><div class="lbl">Horário</div><div class="duo">
      <div class="prefix"><span>Início</span><input id="hf-ini" data-hf="ini" inputmode="numeric" autocomplete="off" maxlength="5" placeholder="07:30" .value=${valorVivo(f.ini)} aria-label="Início"></div>
      <div class="prefix"><span>Fim</span><input id="hf-end" data-hf="fim" inputmode="numeric" autocomplete="off" maxlength="5" placeholder="17:30" .value=${valorVivo(f.fim)} aria-label="Fim"></div></div>
      <div class="sub-lbl">${ic('coffee', 'ic-s')}Pausa</div>
      <div class="seg mini hf-pause" role="radiogroup" aria-label="Pausa">${PAUSES.map(([v, t, i]) => { const on = !f.outro && +f.pausa === v; return html`<button type="button" class="${on ? 'on' : ''}" role="radio" aria-checked="${on}" data-a="hf-pausa" data-v="${v}">${ic(i, 'ic-s')}${t}</button>`; })}
        ${btOther(f.outro, { role: 'radio', 'aria-checked': !!f.outro, 'data-a': 'hf-pausa', 'data-v': 'outro' }, eachForm(f) && pauseTxt(eachForm(f)))}</div>
      ${f.outro ? otherForm(f, 'hf', 'hf-pausa', ['minutos', 'horas'], { antes: '', erro: f.erroCada }) : ''}
      <div class="help-text">Com o início e o fim, as horas saem sozinhas.</div></div>
    ${dateField('hf-data', 'Dia', f.data, { 'data-hf': 'data' }, { tipo: 'passado', max: iso(today()) })}
    <div class="form-field"><label for="hf-obs">Observação</label><textarea id="hf-obs" class="inp grow" rows="1" data-hf="obs" maxlength="${TEXT}" placeholder="Ex.: projeto, cliente" .value=${valorVivo(f.obs)}></textarea></div>
    <p class="composition-ex hours-prev" id="hf-prev" ?hidden=${live(!p)}>${ic('clock', 'ic-s')}<span ${renderInto(p)}></span></p>`;
  return { titulo: f.id ? 'Editar horas' : 'Lançar horas', icone: 'clock', corpo: body,
    pe: html`${f.id ? trashFooter('horas-apagar') : otherButton('horas-salvar')}<button class="btn pri is-wide" data-a="horas-salvar">${ic(f.id ? 'check' : 'plus')}${f.id ? 'Salvar' : 'Adicionar'}</button>` };
}
export function saveHours(isOther) {
  const f = HF, n = hoursOf(f.horas), other = !f.id && !!isOther;
  if (n == null) { f.erro = 'Coloque as horas, como 8, 7,5 ou 7:30.'; renderSheet(); return; }
  if (!pData(f.data) || f.data > iso(today())) { f.erro = 'Escolha um dia até hoje.'; renderSheet(); return; }
  const obs = String(f.obs || '').replace(/\s+/g, ' ').trim().slice(0, TEXT), id = f.id;
  // O horário fica junto, para a próxima edição (só quando as horas são as dele)
  const a = minDe(f.ini), b = minDe(f.fim), hor = a != null && b != null && hoursFromSchedule(f) === n ? { ini: hhmm(a), fim: hhmm(b), pausa: pauseOf(f) } : {};
  if (a != null && b != null && pauseOf(f) == null) { f.erroCada = true; renderSheet(); return; }
  persist(d => {
    d.horas = hoursList(d);
    const o = Object.assign({ id: id || uid(), data: f.data, horas: n }, hor, obs ? { obs } : {}), i = id ? d.horas.findIndex(y => y.id === id) : -1;
    if (i >= 0) d.horas[i] = o; else d.horas.push(o);
  }, id ? 'Horas salvas' : other ? ADDED : `${hoursTxt(n)} h lançadas`, true).then(ok => {
    if (!ok) return;
    // Por cima dos Dias sem horas, volta para eles; lançado o último, os dois fecham
    if (!other) { const src = STACK[STACK.length - 1]; closeSheet(false, !(src && src.montar === buildDaysWithoutHours && !daysWithoutTime().length)); return; }
    HF = { id: null, horas: '', data: f.data, obs: f.obs, erro: '', ini: '', fim: '', pausa: f.pausa, outro: f.outro, cada: f.cada, cadaUn: f.cadaUn };  // As próximas no mesmo dia e com a mesma observação
    afterTheOther('#hf-hours');
  });
}
export function deleteHours() {
  const id = HF && HF.id;
  if (!id) return;
  persist(d => { d.horas = hoursList(d).filter(y => y.id !== id); }, 'Horas apagadas', true).then(ok => { if (ok) closeSheet(false, true); });
}

// Ver horas: as linhas de um mês, com o total, a média por dia útil e o salário
export let HV = null;
export function openViewHours() { HV = { ym: ymToday() }; openSheet(buildViewHours, () => { HV = null; }); }
export function buildViewHours() {
  const ym = HV.ym, current = ym === ymToday(), c = hoursCfg(), tot = monthHours(ym), [a, m] = ym.split('-').map(Number);
  const e = current ? hoursState() : null, workdays = workdaysUntil(a, m, new Date(a, m, 0).getDate());
  const r = fixedHours(S.d, c), enters = r ? enterHours(S.d, r, addYm(ym, 1)) : '';
  const rows = hoursList().filter(x => String(x.data).slice(0, 7) === ym).sort((x, y) => String(y.data).localeCompare(String(x.data)));
  // Os dias marcados com Não trabalhei, no meio das horas, com o Desfazer (o dia com horas mostra as horas)
  const daysOff = (S.d.ajustes.hora_folgas || []).filter(s => s.slice(0, 7) === ym && !rows.some(x => x.data === s)).map(s => ({ data: s, folga: true }));
  const nums = current
    ? html`<div><span>Lançadas</span><b>${fmtH(tot)} h</b><small>${brl(e.atual, 0)}</small></div><div><span>Por dia útil</span><b>${e.media ? fmtH(e.media) + ' h' : '–'}</b><small>${e.uteis} de ${e.uteis_mes} dias</small></div>
      <div><span>Previsão</span><b>${fmtH(e.previsao)} h</b><small>${brl(e.projetado, 0)}</small></div>`
    : html`<div><span>Lançadas</span><b>${fmtH(tot)} h</b><small>${rows.length} ${rows.length === 1 ? 'linha' : 'linhas'}</small></div><div><span>Por dia útil</span><b>${tot ? fmtH(round2(tot / workdays)) + ' h' : '–'}</b><small>${workdays} dias úteis</small></div>
      <div><span>No salário</span><b>${brl(round2(tot * c.valor), 0)}</b>${enters ? html`<small>entra em ${monthDay(enters)}</small>` : ''}</div>`;
  const body = html`<div class="month-nav hours-view-nav"><button class="icbtn" data-a="hv-mes" data-v="-1" aria-label="Mês anterior">${ic('chevL')}</button>
      <div class="month-name">${ic('calendar', 'ic-s')}${capitalize(monthName(ym))}</div>
      <button class="icbtn" data-a="hv-mes" data-v="1" aria-label="Próximo mês" ?disabled=${current}>${ic('chev')}</button></div>
    <div class="cash-summary hours-nums">${nums}</div>
    ${rows.length ? '' : html`<p class="note-text">Nenhuma hora lançada em ${monthNameH(ym)}.</p>`}
    ${rows.length || daysOff.length ? html`<div class="hours-view-list">${[...rows, ...daysOff].sort((x, y) => String(y.data).localeCompare(String(x.data))).map(x => x.folga
      ? html`<div class="op"><span class="op-ic neutro">${ic('coffee')}</span><span class="op-t"><b>${longDayH(x.data)}</b><span>Não trabalhei</span></span><button class="btn small" data-a="horas-folga-tirar" data-v="${x.data}" aria-label="Desfazer: ${shortDayH(x.data)}">${ic('undo-2', 'ic-s')}Desfazer</button></div>`
      : html`<button class="op" data-a="horas-editar" data-id="${x.id}"><span class="op-ic ok">${ic('clock')}</span>
      <span class="op-t"><b>${longDayH(x.data)}</b>${x.obs ? html`<span>${x.obs}</span>` : ''}</span><span class="op-n incoming">${hoursTxt(x.horas)} h</span>${ic('chev', 'chev')}</button>`)}</div>` : ''}`;
  return { titulo: `Horas de ${monthNameH(ym)}`, icone: 'clock', corpo: body,
    pe: html`<button class="btn new-button is-wide" data-a="horas-nova" data-v="${ym}">${ic('plus')}Lançar horas</button>` };
}

// Configurações › Integrações › Salário por hora, logo depois da Conta de luz e do mesmo jeito: a chave, o fixo (o salário), o valor da hora e a
// estimativa
export function hourlySalaryCard() {
  const c = hoursCfg(), recs = recurringReceipts();
  let body = doMerge(keyRow('hora_on', c.ligado, 'Atualizar o fixo pelas horas', 'O salário de cada mês fica com o valor das horas até ser recebido.'));
  if (c.ligado) {
    const v = c.fixo;
    const recurring = recs.length ? html`<div class="form-field">${fieldLabel('repeat', 'Fixo (o salário)', 'hours-fixed')}<select class="inp" id="hours-fixed" data-hora="fixo">
        <option value="" .selected=${live(!recs.some(r => r.id === v))}>Escolha</option>${recs.map(r => html`<option value="${r.id}" .selected=${live(r.id === v)}>${r.descricao || 'Recebimento'} · todo dia ${+r.dia || 1}</option>`)}</select></div>`
      : html`<p class="note-text">Cadastre o salário como um recebimento fixo, em Mais › Fixos, para escolher aqui.</p>`;
    body = doMerge(body, subOptions(html`${recurring}<div class="hours-2"><div class="form-field">${fieldLabel('wallet', 'Valor da hora', 'hours-value')}<div class="prefix"><span>R$</span><input id="hours-value" data-hora="valor" inputmode="decimal" autocomplete="off" placeholder="0,00" .value=${valorVivo(c.valor ? NF2.format(c.valor) : '')}></div></div>
        <div class="form-field">${fieldLabel('calendar', 'Estimativa', 'hours-month')}<div class="prefix"><input id="hours-month" data-hora="mes" inputmode="decimal" autocomplete="off" placeholder="${HOURS_EST}" .value=${valorVivo(fmtH(c.estimativa))} aria-label="Estimativa de horas do mês"><span>h</span></div></div></div>`));
    // As horas do mês, a previsão e o Recebido? ficam no Agora e no Caixa: o Avisar no celular, como o das oportunidades: o Horário, os Dias, Quem
    // recebe e o Testar
    const notice = S.d.ajustes.hora_aviso === true;
    body = doMerge(body, keyRow('hora_aviso', notice, 'Avisar no celular', 'Lembra de lançar as horas nos dias e no horário escolhidos.'));
    body = doMerge(body, notice ? subOptions(hoursNotice()) : '');
  }
  return html`<section class="card" id="salario-hora">${moreHeader('clock', 'Salário por hora')}
    ${moreLead('As horas que você lança viram o valor de um recebimento fixo.')}
    ${body}</section>`;
}
const DAY_NAMES = ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado'];
function hoursNotice() {
  const a = S.d.ajustes, time = a.hora_aviso_hora || '18:00', days = new Set(a.hora_aviso_dias || [1, 2, 3, 4, 5]);
  // o horário numa caixa de seleção do app (de meia em meia hora), como o das oportunidades
  const hourList = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, '0')}:${k % 2 ? '30' : '00'}`);
  if (!hourList.includes(time)) hourList.push(time), hourList.sort();
  // os dias como os da CronologIA: a letra no celular; no computador, as 3 letras, quando cabem (o cartão tem meia largura e
  // «Domingo» não cabe em um sétimo dele); fica pelo menos um
  return html`<div class="form-field"><label for="hours-notice-time">${ic('clock', 'ic-s')}Horário</label><select id="hours-notice-time" class="inp" data-hora-aviso-hora>${hourList.map(x => html`<option value="${x}" .selected=${live(x === time)}>${x}</option>`)}</select></div>
    <div class="form-field"><div class="lbl" id="hours-notice-days">${ic('calendar', 'ic-s')}Dias</div><div class="wdp-row" role="group" aria-labelledby="hours-notice-days">${DAY_NAMES.map((n, i) =>
      html`<button type="button" class="wdp${days.has(i) ? ' on' : ''}" data-a="hora-aviso-dia" data-v="${i}" aria-pressed="${days.has(i)}" aria-label="${n}"><span class="wdp-l" aria-hidden="true">${'DSTQQSS'[i]}</span><span class="wdp-n">${n.slice(0, 3)}</span></button>`)}</div></div>
    ${whoGets('hora_aviso_para', true, 'horas')}`;
}
export function saveTimeField(el) {
  const k = el.dataset.hora;
  if (k === 'fixo') { const v = el.value; persist(d => { d.ajustes.hora_fixo = v; }, v ? 'Fixo do salário escolhido' : 'Sem fixo'); return; }
  const txt = String(el.value || '').trim(), n = txt ? (k === 'valor' ? moneyNum : parseNum)(txt) : 0;
  const [lim, key, msg] = k === 'valor' ? [100000, 'hora_valor', 'Valor da hora salvo'] : [MAX_HOURS, 'hora_mes', 'Estimativa salva'];
  if (!Number.isFinite(n) || n < 0 || n > lim) { toast(k === 'valor' ? 'Use um valor de R$ 0 a R$ 100.000.' : `Use de 0 a ${MAX_HOURS} horas.`); render(); return; }
  if (round2(n) === round2(S.d.ajustes[key] ?? (k === 'mes' ? HOURS_EST : 0))) return;
  persist(d => { d.ajustes[key] = round2(n); }, msg);
}
