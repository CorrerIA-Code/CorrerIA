/* O que avisar na chegada e na saída. */
import { api, askFor } from "../api/server.js";
import { $, ic } from "../components/icons.js";
import { WAS_MISSING, againNewsBadge, came } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { label, rowTitle } from "../core/theme.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome } from "../shared/house.js";
import { attrs, html, nothing, valorVivo } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { refuse } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { joinAnd } from "./boards.js";
import { DAYS_CHG } from "./program.js";
import { onPhone } from "./settings-apps.js";
import { typed } from "./settings-messages.js";

export const sigChg = x => JSON.stringify([x.pessoa, x.lugar, typed('arrival-until', x.ate), x.dias, x.para, x.descansa]);
export function loadArrivals() {
  return askFor('chegadas').then(r => { S.cheg = r; came('cheg'); render(); }).catch(err => { WAS_MISSING.cheg = err; render(); });
}
export function arrivalOptions() {
  if (!S.chegPedido) { S.chegPedido = true; loadArrivals(); }
  const C = S.cheg, can = manages();
  if (WAS_MISSING.cheg) return againNewsBadge('cheg');
  if (!C) return html`<p class="empty-text">Abrindo…</p>`;
  const row = x => html`<li data-chegada="${x.id}"><span><b>${x.nome}</b><small>${x.onde} · ${x.quando}</small><small>Avisa ${joinAnd(x.recebe)}</small><small class="arrival-now${x.agora.tem ? '' : ' error'}">${x.agora.texto}</small></span>
      ${can ? html`<button class="bt-icon" data-a="chegada-editar" data-v="${x.id}" aria-label="Editar a chegada de ${x.nome}" title="Editar">${ic('pencil', 'ic-s')}</button>` : ''}</li>`;
  const without = [...new Set(C.lista.filter(x => !x.agora.tem).map(x => x.nome))];
  return html`${C.lista.length ? html`<ul class="zips">${C.lista.map(row)}</ul>` : html`<p class="empty-text">Nenhuma chegada.</p>`}
      ${without.length ? html`<p class="tip-text">${joinAnd(without)}: o CorrerIA não vê a localização. ${ofHome().ha ? 'Ligue-a no app do Home Assistant, no celular de cada um.' : onPhone('Localização')}</p>` : ''}
      <div class="data-actions${C.lista.length && can ? ' two-cols' : ''}">${C.lista.length ? html`<button class="btn out" data-a="chegada-testar">${ic('send', 'ic-s')}Testar no meu celular</button>` : ''}${can ? html`<button class="btn new-button" data-a="chegada-nova">${ic('plus', 'ic-s')}Nova chegada</button>` : ''}</div>`;
}
export function openArrival(x) {
  delete S.num['arrival-until'];
  S.chg = x ? { id: x.id, pessoa: x.pessoa, lugar: x.lugar, ate: x.ate, dias: [...x.dias], para: [...x.para], descansa: x.descansa }
    : { id: '', pessoa: '', lugar: 'zone.home', ate: '', dias: [0, 1, 2, 3, 4], para: ((S.avisoPessoas || {}).pessoas || []).filter(p => p.eu).map(p => p.id), descansa: true };
  S.chg.orig = sigChg(S.chg);
  S.janela = 'chegada';
  render();
}
export function arrivalBody() {
  const X = S.chg, C = S.cheg || { pessoas: [], lugares: [] }, ofIt = id => ((S.avisoPessoas || {}).pessoas || []).find(p => p.id === id) || {};
  const person = (p, a, on, role) => {
    const c = PALETTE.find(k => k.id === ofIt(p.id).cor);
    return html`<button class="who-p${on ? ' on' : ''}${c ? ' pcor' : ''}" data-a="${a}" data-v="${p.id}" ${attrs(role)} style=${c ? `--c:${c.fill}` : nothing}>${c ? html`<i class="pdot" aria-hidden="true"></i>` : ic('user', 'ic-s')}<b>${p.nome}</b></button>`;
  };
  const with_ = C.pessoas.filter(p => p.tem || p.id === X.pessoa), without = C.pessoas.filter(p => !p.tem).map(p => p.nome);
  const chip = (action, v, on, iconName, name, role) => html`<button class="chip${on ? ' on' : ''}" data-a="${action}" data-v="${v}" ${attrs(role)}>${iconName ? ic(iconName, 'ic-s') : ''}${name}</button>`;
  const isMuted = C.pessoas.filter(p => X.para.includes(p.id) && p.id !== X.pessoa && ofIt(p.id).celular === false).map(p => p.nome);
  const who = C.pessoas.find(p => p.id === X.pessoa);
  return html`<div class="form-field" id="arrival-people">${rowTitle('user', 'Pessoa')}${with_.length ? html`<div class="who" role="radiogroup" aria-label="Pessoa">${with_.map(p => person(p, 'chg-pessoa', X.pessoa === p.id, { role: 'radio', 'aria-checked': X.pessoa === p.id }))}</div>` : ''}
        ${without.length ? html`<span class="tip-text">${joinAnd(without)}: sem localização. ${ofHome().ha ? 'Ligue o celular à pessoa no Home Assistant.' : onPhone('Localização')}</span>` : ''}${who ? html`<span class="tip-text">O celular de ${who.nome} recebe um aviso de que a chegada é acompanhada.</span>` : ''}</div>
      <div class="form-field" id="arrival-places">${rowTitle('map-pin', 'Lugar')}<div class="chips-time" role="radiogroup" aria-label="Lugar">${C.lugares.map(z => chip('chg-lugar', z.id, X.lugar === z.id, z.id === 'zone.home' ? 'casa' : 'map-pin', z.nome, { role: 'radio', 'aria-checked': X.lugar === z.id }))}</div>
        <span class="tip-text">Para pôr a escola ou o trabalho, ${ofHome().ha ? html`crie uma <a data-a="abrir-app" href="/config/zone" target="_top">zona no Home Assistant</a>` : html`crie o lugar em <b>Administrar o site › Lugares e tempo</b>`}.</span></div>
      <div class="form-field" id="arrival-time">${label('arrival-until', 'clock', 'Até que horas')}<input id="arrival-until" class="inp" type="text" inputmode="numeric" data-hora maxlength="5" autocomplete="off" placeholder="12:40" .value=${valorVivo(typed('arrival-until', X.ate))}>
        <span class="tip-text">A chegada conta a partir de 4 horas antes.</span></div>
      <div class="form-field" id="arrival-days">${rowTitle('calendar-days', 'Dias')}<div class="chips-time seven-cols" data-choice-grid role="group" aria-label="Dias">${DAYS_CHG.map((n, i) => chip('chg-dia', i, X.dias.includes(i), '', n, { 'aria-pressed': X.dias.includes(i) }))}</div></div>
      <div class="form-field" id="arrival-to">${rowTitle('users', 'Quem recebe')}<div class="who">${C.pessoas.filter(p => p.id !== X.pessoa).map(p => person(p, 'chg-quem', X.para.includes(p.id), { 'aria-pressed': X.para.includes(p.id) }))}</div>
        ${isMuted.length ? html`<span class="tip-text">Sem celular para ${joinAnd(isMuted)}: ${ofHome().comoLigar}</span>` : ''}</div>
      ${C.agenda ? html`<div class="line-sw"><div>${rowTitle('calendar', 'Descansar nos feriados e nas férias')}<span>Pela agenda do CronologIA, também no dia todo de recesso ou sem aula.</span></div>
        <button class="sw${X.descansa ? ' on' : ''}" data-a="chg-descansa" role="switch" aria-checked="${X.descansa}" aria-label="Descansar nos feriados e nas férias"></button></div>` : ''}
      <div class="window-footer"><div class="data-actions${X.id ? ' footer-delete' : ' two-cols other-footer'}">${X.id ? html`<button class="btn risk only-ic" data-a="chegada-apagar" aria-label="Apagar chegada" title="Apagar chegada">${ic('trash', 'ic-s')}</button>` : html`<button class="btn out other" data-a="chegada-outro">${ic('plus', 'ic-s')}Adicionar e abrir outro</button>`}
        <button class="btn pri" data-a="chegada-salvar">${ic(X.id ? 'check' : 'plus', 'ic-s')}${X.id ? 'Salvar' : 'Adicionar'}</button></div></div>`;
}
export async function arrivalChange(route, body, spoken, back) {
  try {
    S.cheg = await api.post(`chegadas/${route}`, body);
    if (S.e.avisos) S.e.avisos.chegada = { on: S.cheg.on };
    came('cheg'); render();
    if (spoken) toast(spoken, back ? { rotulo: 'Desfazer', fazer: back } : undefined);
    return true;
  } catch (err) { toast(err.message); return false; }
}
export async function saveArrival(other) {
  const X = S.chg;
  if (X.saving) return;  // o segundo toque, antes de o servidor responder, criaria outra igual
  const until = String(S.num['arrival-until'] == null ? X.ate : S.num['arrival-until']).trim(), time = /^(\d{1,2}):?(\d{2})$/.exec(until);
  if (!X.pessoa) { toast('Escolha a pessoa.'); return; }
  if (!time || Number(time[1]) > 23 || Number(time[2]) > 59) { toast('Escreva até que horas, como 12:40.'); refuse($('#arrival-until')); return; }
  if (!X.dias.length) { toast('Escolha ao menos um dia.'); return; }
  if (!X.para.some(p => p !== X.pessoa)) { toast('Escolha quem recebe o aviso.'); return; }
  const { orig, saving, ...v } = X, name = ((S.cheg.pessoas.find(p => p.id === X.pessoa)) || {}).nome;
  v.ate = `${time[1].padStart(2, '0')}:${time[2]}`;
  X.saving = true;
  const wasSaved = await arrivalChange('salvar', v);
  X.saving = false;
  if (!wasSaved) return;
  toast(other ? 'Adicionado. Pode adicionar o próximo.' : X.id ? 'Chegada salva' : `A chegada de ${name} avisa`);
  if (S.chg !== X) return;  // fechou a janela enquanto salvava
  delete S.num['arrival-until'];
  if (other) {  // o próximo costuma ser no mesmo lugar, na mesma hora
    S.chg = { ...v, id: '', pessoa: '' }; S.chg.orig = sigChg(S.chg); render();
    const dlg = document.querySelector('#window .window'); if (dlg) dlg.scrollTop = 0;
  } else { S.chg = S.janela = null; render(); }
}
