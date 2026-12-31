/* Os assuntos acompanhados: o cartão das Configurações, a lista do Mais com o que saiu de novo em cada um e a janela que cria ou muda um. */
import { action, api, askFor, putStrip } from "../api/server.js";
import { $, ic } from "../components/icons.js";
import { WAS_MISSING, cardAgain, together, came } from "../components/news-badge.js";
import { openScreen } from "../core/navigation.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, foldAllBt, label, rowTitle } from "../core/theme.js";
import { html, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { whenG } from "./find-things.js";
import { screenTop } from "./more.js";
import { HOURS, loadRounds, typed, whoGets } from "./settings-messages.js";

const TITLE = 'Assuntos acompanhados', NAME = 'Avisar o que saiu de novo', MAX_DAYS = 365;
const EVERY = [[7, 'Toda semana'], [15, 'A cada 15 dias'], [30, 'Todo mês']];
const WEEKDAYS = [['Seg', 'segunda-feira'], ['Ter', 'terça-feira'], ['Qua', 'quarta-feira'], ['Qui', 'quinta-feira'], ['Sex', 'sexta-feira'], ['Sáb', 'sábado'], ['Dom', 'domingo']];
const WHERE = [['celular', 'phone', 'No celular'], ['telegram', 'send', 'No Telegram'], ['dois', 'check', 'Nos dois']];
const typedText = id => String(S.num[id] || '').trim();
const setting = e => (e || {}).assuntos || {};
export const hasTopics = e => !!setting(e).ligado && (e || {}).ia_on !== false;

/* ---------- Configurações › Integrações › Acompanhar assuntos */
export function topicsCard(e) {
  const on = !!setting(e).ligado;
  return html`<section class="card" id="follow-topics">${hdr('newspaper', 'Acompanhar assuntos')}
      <div class="line-sw"><div>${rowTitle('newspaper', NAME)}<span>Escolha um assunto, como um jogo, um autor ou um concurso. A IA pesquisa de tempos em tempos e conta só a novidade.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="tp-on" role="switch" aria-checked="${on}" aria-label="${NAME}"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box">${setting(e).pesquisa ? '' : html`<div class="status manual"><span>Nenhuma IA daqui pesquisa na internet. Ligue o Claude, o Gemini ou o ChatGPT nesta tela. Com outra IA, ligue também o Tavily.</span></div>`}
        <span class="tip-text">A lista fica em Mais › Assuntos acompanhados.</span></div></div>` : ''}</section>`;
}

/* ---------- Mais › Assuntos acompanhados */
let again = 0;
/* A busca roda no servidor: a lista é lida de novo enquanto uma anda e a tela está à vista */
function got(topics) {
  S.topics = topics;
  clearTimeout(again);
  if (topics.itens.some(t => t.buscando)) again = setTimeout(() => { if (S.tela === 'assuntos') loadTopics(); }, 3000);
}
export const loadTopics = () => askFor('assuntos').then(r => { got(r); came('assuntos'); render(); }).catch(err => { WAS_MISSING.assuntos = err; render(); });
const GROUPS = [['espera', 'info', 'Para conferir'], ['novas', 'bell', 'Com novidades'], ['erro', 'alert', 'Não deram certo'], ['nada', 'check', 'Sem novidade']];
const upper = text => text.charAt(0).toUpperCase() + text.slice(1);
const about = t => [upper(t.quando), t.grupo !== 'espera' && t.buscado && `última busca ${whenG(t.buscado)}`, !['espera', 'pausado'].includes(t.grupo) && !t.buscando && `próxima ${whenG(t.proxima)}`].filter(Boolean).join(' · ');
const host = link => new URL(link).hostname.replace(/^www\./, '');
const dayOf = iso => `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`;

function newsItem(n) {
  const taste = (value, icon, name) => html`<button class="btn out small${n.gosto === value ? ' on' : ''}" data-a="tp-taste" data-v="${n.id}" data-taste="${value}" aria-pressed="${n.gosto === value}">${ic(icon, 'ic-s')}${name}</button>`;
  return html`<li class="tp-news"><a href="${n.link}" target="_blank" rel="noopener noreferrer">${together(n.nome)}${ic('external-link', 'ic-s')}</a><span class="t">${together(n.porque)}</span>
      <small>${[host(n.link), n.quando && `saiu em ${dayOf(n.quando)}`].filter(Boolean).join(' · ')}</small>
      <div class="tp-taste">${taste('gostei', 'heart', 'Gostei')}${taste('dispenso', 'thumbs-down', 'Não me interessa')}</div></li>`;
}
/* O que se abre e fecha na linha: o S.trackOpen guarda, como no histórico das encomendas */
const isOpen = (key, first) => { const kept = (S.trackOpen || {})[key]; return kept == null ? first : kept; };
function newsOf(t) {
  const now = t.novidades.slice(0, t.trouxe), before = t.novidades.slice(t.trouxe), stopped = t.grupo === 'pausado', key = t.id + '-antes';
  return html`<details class="usage-last trk-hist" data-v="${t.id}" ?open=${live(isOpen(t.id, t.grupo === 'novas'))}><summary>${ic('chev', 'ic-s')}${ic('newspaper', 'ic-s')}Novidades${t.novidades.length ? ` (${t.novidades.length})` : ''}</summary>
      ${now.length ? html`<ul>${now.map(newsItem)}</ul>` : t.novidades.length ? '' : html`<p class="empty-text">Nenhuma novidade até agora.</p>`}
      ${before.length ? html`<details class="usage-last trk-hist" data-v="${key}" ?open=${live(isOpen(key, false))}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Das outras buscas (${before.length})</summary><ul>${before.map(newsItem)}</ul></details>` : ''}
      <div class="data-actions two-cols tp-do">${stopped ? '' : html`<button class="btn out" data-a="tp-search" data-v="${t.id}" ?disabled=${t.buscando} aria-busy=${t.buscando ? 'true' : nothing}>${ic('refresh', 'ic-s')}${t.buscando ? 'Buscando…' : 'Buscar agora'}</button>`}
        <button class="btn out" data-a="tp-pause" data-v="${t.id}">${ic(stopped ? 'play' : 'pause', 'ic-s')}${stopped ? 'Voltar a acompanhar' : 'Pausar'}</button></div></details>`;
}
function row(t) {
  const waits = t.grupo === 'espera', quiet = t.sites.filter(s => s.calado).map(s => s.endereco), name = upper(t.assunto);
  return html`<li data-topic="${t.id}"><span><b>${name}</b><small class="${t.grupo === 'erro' ? 'error' : ''}">${together(t.frase)}</small><small>${about(t)}</small>
        ${waits && (t.interessa || t.sites.length) ? html`<small>${[t.interessa, t.sites.map(s => s.endereco).join(', ')].filter(Boolean).join(' · ')}</small>` : ''}${t.resto ? html`<small>${t.resto}</small>` : ''}
        ${quiet.length ? html`<small>Nada veio de ${quiet.join(' nem de ')} nas últimas buscas. Confira o endereço em Editar.</small>` : ''}</span>
      <button class="bt-icon" data-a="tp-edit" data-v="${t.id}" aria-label="Editar ${name}" title="Editar">${ic('pencil', 'ic-s')}</button>
      <button class="bt-icon" data-a="tp-delete" data-v="${t.id}" aria-label="Apagar ${name}" title="Apagar">${ic('trash', 'ic-s')}</button>${waits ? html`<div class="data-actions tp-approve"><button class="btn out" data-a="tp-approve" data-v="${t.id}">${ic('check', 'ic-s')}Acompanhar</button></div>` : newsOf(t)}</li>`;
}
export function topicsScreen() {
  const T = S.topics, top = screenTop(TITLE, 'Mais'), missing = WAS_MISSING.assuntos ? cardAgain('assuntos') : '';
  if (!T) return chunks([top, missing || html`<p class="empty-text">Abrindo…</p>`]);
  const cards = GROUPS.map(([g, icon, name]) => { const L = T.itens.filter(t => t.grupo === g); return L.length ? html`<section class="card" id="tp-${g}">${hdr(icon, name)}<ul class="zips">${L.map(row)}</ul></section>` : ''; });
  const stopped = T.itens.filter(t => t.grupo === 'pausado');
  return html`${top}${missing}${T.falta ? html`<section class="card" id="tp-notice"><div class="status manual"><span>${T.falta}</span></div></section>` : ''}
      ${T.itens.length ? chunks([foldAllBt('.card > .rot'), cards]) : html`<section class="card"><p class="empty-text">Nenhum assunto acompanhado. Toque em Acompanhar assunto e escreva o primeiro.</p></section>`}
      ${stopped.length ? html`<section class="card" id="tp-pausado"><details class="usage-last trk-hist" data-v="pausados" ?open=${live(isOpen('pausados', false))}><summary>${ic('chev', 'ic-s')}${ic('pause', 'ic-s')}Pausados (${stopped.length})</summary><ul class="zips">${stopped.map(row)}</ul></details></section>` : ''}
      <div class="data-actions new-end"><button class="btn new-button" data-a="tp-new">${ic('plus', 'ic-s')}Acompanhar assunto</button></div>`;
}

/* ---------- a janela. S.topic: {id, assunto, interessa, sites, cada, other, dia, hora, recebe, onde}; o que se escreve fica no S.num até salvar */
const TEXTS = ['tp-subject', 'tp-want', 'tp-site', 'tp-days'];
const me = () => (((S.avisoPessoas || {}).pessoas) || []).filter(p => p.eu).map(p => p.id);
const receivers = X => X.recebe || me();
const address = (X, i) => String(typed('tp-addr-' + i, X.sites[i].endereco)).trim();
const signature = X => JSON.stringify([typed('tp-subject', X.assunto), typed('tp-want', X.interessa), X.sites.map((s, i) => address(X, i)), typedText('tp-site'), X.cada, X.other && typed('tp-days', X.cada), X.dia, X.hora,
  X.recebe && [...X.recebe].sort(), X.onde]);
export const isTopicDirty = () => S.janela === 'topic' && !!S.topic && S.topic.orig !== signature(S.topic);
const clearTyped = () => Object.keys(S.num).filter(id => TEXTS.includes(id) || id.startsWith('tp-addr-')).forEach(id => { delete S.num[id]; });
export function closeTopic() { clearTyped(); S.topic = S.janela = null; }

function openTopic(id) {
  const t = id ? S.topics.itens.find(x => x.id === id) : null;
  clearTyped();
  S.topic = t ? { id, assunto: t.assunto, interessa: t.interessa, sites: t.sites.map(s => ({ ...s })), cada: t.cada, other: !EVERY.some(([n]) => n === t.cada), dia: t.dia, hora: t.hora, recebe: [...t.recebe], onde: t.onde }
    : { id: '', assunto: '', interessa: '', sites: [], cada: 15, other: false, dia: null, hora: '09:00', recebe: null, onde: 'celular' };
  S.topic.orig = signature(S.topic);
  S.janela = 'topic';
  if (S.avisoPessoas === undefined && !S.rondasPedidas) { S.rondasPedidas = true; loadRounds(); }  // com as pessoas do Quem recebe
  render();
}

const radio = (action, value, on, icon, name) => html`<button role="radio" aria-checked="${on}" class="chip${on ? ' on' : ''}" data-a="${action}" data-v="${value}">${ic(icon, 'ic-s')}${name}</button>`;
function sitesField(X) {
  const hint = (s, i) => (s.calado ? 'Nada veio deste site nas últimas buscas. O endereço pode estar errado.' : !address(X, i) ? `Não achei o endereço de «${s.nome}». Escreva aqui em cima.` : s.found ? `Confira se este é o endereço de «${s.nome}».` : '');
  return html`<div class="form-field" id="tp-sites">${rowTitle('globe', 'Sites de preferência')}
      ${X.sites.map((s, i) => html`<div class="ch-ed-new tp-site"><input id="tp-addr-${i}" class="inp" type="text" inputmode="url" data-escrito maxlength="253" autocomplete="off" autocapitalize="none" spellcheck="false" aria-label="Endereço de ${s.nome}" placeholder="exemplo.com.br" .value=${valorVivo(typed('tp-addr-' + i, s.endereco))}>
        <button class="bt-icon" data-a="tp-site-remove" data-v="${i}" aria-label="Tirar ${s.nome}" title="Tirar">${ic('x', 'ic-s')}</button></div>${hint(s, i) ? html`<span class="tip-text">${hint(s, i)}</span>` : ''}`)}
      <div class="ch-ed-new tp-site"><input id="tp-site" class="inp" type="text" data-escrito maxlength="253" autocomplete="off" autocapitalize="none" spellcheck="false" enterkeyhint="done" aria-label="Outro site" placeholder="moddb" .value=${valorVivo(typed('tp-site', ''))}>
        <button class="btn out" data-a="tp-site-add" ?disabled=${S.siteAdding} aria-busy=${S.siteAdding ? 'true' : nothing}>${ic('plus', 'ic-s')}${S.siteAdding ? 'Procurando…' : 'Adicionar'}</button></div>
      <span class="tip-text">${X.sites.length ? 'São duas buscas de cada vez: uma nesses sites e outra no resto da internet. Para ficar só neles, escreva «só nesses sites» em O que interessa.' : 'Escreva o nome ou o endereço, um por vez. O que sair nesses sites vem primeiro na lista.'}</span></div>`;
}
export function topicBody() {
  const X = S.topic, T = S.topics || {}, busy = !!S.topicSaving, days = Number(typed('tp-days', X.cada)), off = T.telegram && X.onde !== 'celular' ? ((S.avisoPessoas || {}).pessoas || []).filter(p => receivers(X).includes(p.id) && !T.telegram.includes(p.id)).map(p => p.nome) : [];
  return html`<div class="form-field">${label('tp-subject', 'newspaper', 'Assunto')}<input id="tp-subject" class="inp" type="text" data-escrito maxlength="200" aria-required="true" autocomplete="off" placeholder="mods novos de Half-Life 2" .value=${valorVivo(typed('tp-subject', X.assunto))}></div>
      <div class="form-field">${label('tp-want', 'target', 'O que interessa')}<textarea id="tp-want" class="inp" rows="2" data-escrito maxlength="4000" placeholder="só os que já dá para baixar" .value=${valorVivo(typed('tp-want', X.interessa))}></textarea>
        <span class="tip-text">A IA conta tudo o que achar. Para receber menos, escreva aqui: «no máximo 3».</span></div>
      ${sitesField(X)}
      <div class="form-field" id="tp-every">${rowTitle('calendar', 'De quanto em quanto tempo')}<div class="chips-time" role="radiogroup" aria-label="De quanto em quanto tempo">${EVERY.map(([n, name]) => radio('tp-every', n, !X.other && X.cada === n, 'calendar', name))}${radio('tp-every', 'other', X.other, 'pencil', 'Outro')}</div>
        ${X.other ? html`<input id="tp-days" class="inp tp-days" type="text" inputmode="numeric" data-digitos maxlength="3" autocomplete="off" aria-label="Dias" placeholder="Dias" .value=${valorVivo(typed('tp-days', X.cada || ''))}><span class="tip-text">De 1 a ${MAX_DAYS} dias.</span>` : ''}
        ${T.quem ? html`<span class="tip-text">Quem pesquisa é ${T.quem}. Cada busca gasta um pouco da chave.</span>` : ''}</div>
      ${X.other && days < 7 ? '' : html`<div class="form-field" id="tp-weekday">${rowTitle('calendar-days', 'Dia da semana')}<div class="chips-time seven-cols" data-choice-grid role="group" aria-label="Dia da semana">${WEEKDAYS.map(([name, whole], i) => html`<button class="chip${X.dia === i ? ' on' : ''}" data-a="tp-weekday" data-v="${i}" aria-pressed="${X.dia === i}" aria-label="${whole}">${name}</button>`)}</div>
        <span class="tip-text">Se tanto faz, deixe sem marcar.</span></div>`}
      <div class="form-field">${label('tp-hour', 'clock', 'Horário')}<select id="tp-hour" class="inp" data-tp-hour aria-label="Horário">${HOURS.concat(HOURS.includes(X.hora) ? [] : [X.hora]).sort().map(h => html`<option value="${h}" .selected=${live(h === X.hora)}>${h}</option>`)}</select></div>
      ${whoGets({ para: receivers(X) }, 'tp-person', 'tp-test', 'Escolha quem recebe.')}
      ${T.telegram ? html`<div class="form-field" id="tp-where">${rowTitle('bell', 'Onde chega')}<div class="chips-time three-cols" role="radiogroup" aria-label="Onde chega">${WHERE.map(([v, icon, name]) => radio('tp-where', v, X.onde === v, icon, name))}</div>
        ${off.length ? html`<span class="tip-text">Falta ligar o Telegram de ${off.join(' e de ')}, em Mais › Configurações › Integrações › Telegram.</span>` : ''}</div>` : ''}
      <div class="window-footer"><div class="data-actions${X.id ? ' footer-delete' : ' two-cols other-footer'}">${X.id ? html`<button class="btn risk only-ic" data-a="tp-delete" data-v="${X.id}" aria-label="Apagar assunto" title="Apagar assunto">${ic('trash', 'ic-s')}</button>` : html`<button class="btn out other" data-a="tp-save-more" ?disabled=${busy}>${ic('plus', 'ic-s')}Adicionar e abrir outro</button>`}
        <button class="btn pri" data-a="tp-save" ?disabled=${busy} aria-busy=${busy ? 'true' : nothing}>${ic(X.id ? 'check' : 'plus', 'ic-s')}${X.id ? 'Salvar' : 'Adicionar'}</button></div></div>`;
}

/* Os endereços como estão nos campos: os índices mudam quando um site entra ou sai */
function keepAddresses(X) {
  X.sites = X.sites.map((s, i) => ({ ...s, endereco: address(X, i) }));
  Object.keys(S.num).filter(id => id.startsWith('tp-addr-')).forEach(id => { delete S.num[id]; });
}
async function addSite() {
  const X = S.topic;
  if (!typedText('tp-site')) { toast('Escreva o nome ou o endereço do site.'); refuse($('#tp-site')); return false; }
  S.siteAdding = true; render();
  let site = null;
  try { site = await api.post('assuntos/site', { nome: typedText('tp-site'), assunto: typed('tp-subject', X.assunto) }); } catch (err) { toast(err.message); }
  S.siteAdding = false;
  if (site && S.topic === X) {
    keepAddresses(X);
    if (site.endereco && X.sites.some(s => s.endereco === site.endereco)) toast(`${site.endereco} já está na lista.`); else X.sites.push({ ...site, found: site.nome !== site.endereco });
    delete S.num['tp-site'];
  }
  render();
  return !!(site && site.endereco);
}
async function save(another) {
  if (S.siteAdding || S.topicSaving) return;  // o outro toque, enquanto o endereço do site é procurado, salvaria de novo
  const X = S.topic, subject = String(typed('tp-subject', X.assunto)).trim(), days = X.other ? Number(typed('tp-days', X.cada)) : X.cada;
  if (!subject) { toast('Escreva o assunto.'); refuse($('#tp-subject')); return; }
  if (typedText('tp-site') && !await addSite()) return;  // escreveu o site e não tocou em Adicionar
  if (S.topic !== X) return;  // fechou a janela enquanto o site era procurado
  const missing = X.sites.findIndex((s, i) => !address(X, i));
  if (missing >= 0) { toast(`Falta o endereço de «${X.sites[missing].nome}».`); refuse($('#tp-addr-' + missing)); return; }
  if (!(days >= 1 && days <= MAX_DAYS)) { toast(`De 1 a ${MAX_DAYS} dias.`); refuse($('#tp-days')); return; }
  keepAddresses(X);
  S.topicSaving = true; render();
  let failed = '';
  try {
    got(await api.post('assuntos/salvar', { id: X.id, assunto: subject, interessa: String(typed('tp-want', X.interessa)).trim(), sites: X.sites.map(s => ({ nome: s.nome, endereco: s.endereco })), cada: days,
      dia: days < 7 ? null : X.dia, hora: X.hora, recebe: X.recebe || (me().length ? me() : undefined), onde: X.onde }));  // sem a lista das pessoas, o servidor põe quem está na tela
    if (S.topic === X && another) {
      const { cada: each, other, dia: day, hora: time, recebe: receives, onde: where } = X;
      openTopic(''); Object.assign(S.topic, { cada: each, other, dia: day, hora: time, recebe: receives, onde: where }); S.topic.orig = signature(S.topic);
      const box = document.querySelector('#window .window'); if (box) box.scrollTop = 0;
    } else if (S.topic === X) closeTopic();
    toast(another ? 'Adicionado. Pode adicionar o próximo.' : X.id ? 'Assunto salvo' : 'Adicionado. A primeira busca começou.');
  } catch (err) { failed = err.message; }
  S.topicSaving = false; render();
  if (failed) toast(failed);
}
/* Um pedido sobre um assunto da lista: a lista nova, ou o aviso do que não deu. */
async function change(route, id, more = {}) {
  try { got(await api.post('assuntos/' + route, { id, ...more })); render(); return true; } catch (err) { toast(err.message); return false; }
}
export function pickHour(value) { S.topic.hora = value; render(); }

/* Os toques daqui: os data-a que começam por tp- */
export async function clickTopics(a, el) {
  const id = el.dataset.v, X = S.topic, on = setting(S.e).ligado;
  if (a === 'tp-open') { if (hasTopics(S.e)) { openScreen('assuntos'); loadTopics(); } }
  else if (a === 'tp-on') await action('assuntos/mudar', { ligado: !on }, `Acompanhar assuntos ${on ? 'desligado' : 'ligado'}`);
  else if (a === 'tp-new' || a === 'tp-edit') openTopic(a === 'tp-edit' ? id : '');
  else if (a === 'tp-search') await change('buscar', id);
  else if (a === 'tp-approve') { if (await change('acompanhar', id)) toast(S.topics.itens.some(t => t.id === id && t.buscando) ? 'Acompanhando. A busca começou.' : 'Acompanhando'); }
  else if (a === 'tp-pause') { const stop = S.topics.itens.find(t => t.id === id).grupo !== 'pausado'; if (await change(stop ? 'pausar' : 'voltar', id)) toast(stop ? 'Assunto pausado' : 'Acompanhando de novo'); }
  else if (a === 'tp-taste') { const n = S.topics.itens.flatMap(t => t.novidades).find(x => x.id === id), v = el.dataset.taste; await change('gosto', id, { gosto: n && n.gosto === v ? '' : v }); }
  else if (a === 'tp-delete') { if (X) closeTopic(); if (await change('apagar', id)) toast('Assunto apagado', { rotulo: 'Desfazer', fazer: () => change('trazer-de-volta', id) }); }
  else if (a === 'tp-test') { try { await api.post('assuntos/testar', {}); toast('Aviso enviado para o seu celular.'); } catch (err) { toast(err.message); } }
  else if (!X) return;
  else if (a === 'tp-every') { X.other = id === 'other'; if (!X.other) { X.cada = Number(id); delete S.num['tp-days']; } render(); }
  else if (a === 'tp-weekday') { X.dia = X.dia === Number(id) ? null : Number(id); render(); }
  else if (a === 'tp-where') { X.onde = id; render(); }
  else if (a === 'tp-person') { await putStrip(id, () => receivers(X), async list => { X.recebe = list; render(); }); }
  else if (a === 'tp-site-add') await addSite();
  else if (a === 'tp-site-remove') { keepAddresses(X); X.sites.splice(Number(id), 1); render(); }
  else if (a === 'tp-save' || a === 'tp-save-more') await save(a === 'tp-save-more');
}
