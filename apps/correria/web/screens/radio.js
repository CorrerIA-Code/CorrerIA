/* A rádio: o cartão em Configurações › Integrações, a tela Rádio (Mais e Tela cheia), as favoritas, a busca e onde tocar. */
import { RADIO, playHere, setVolumeHere, stopHere, wakeSound } from "../api/radio-player.js";
import { action, api, askFor } from "../api/server.js";
import { stored, stash, ic } from "../components/icons.js";
import { WAS_MISSING, cardAgain, came } from "../components/news-badge.js";
import { openScreen } from "../core/navigation.js";
import { reportToPanel } from "../core/panel-messages.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, rowTitle } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { html, nothing, chunks, travar, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { openConversation, armCollapse, collectBack } from "./full-screen.js";
import { screenTop } from "./more.js";
import { typed } from "./settings-messages.js";

const PLACE = 'correria-radio-onde', QUERY = 'radio-query', STEP = 10, REFRESH = 10000, ASK_EVERY = 3000;
/* button: o CronologIA desenha o botão no alto do painel (o pronto dele diz); sem isso, ele fica no alto da Conversa */
export const RADIO_PANEL = { button: false };
export const hasRadio = e => !!((e || {}).radio || {}).on;
export const isRadioOpen = () => !!(S.cheia && S.aberta && S.tela === 'radio');

export function radioCard(e) {
  const on = hasRadio(e), name = 'Usar a rádio';
  return html`<section class="card" id="radio">${hdr('radio', 'Rádio')}
      <div class="line-sw"><div>${rowTitle('radio', name)}<span>Estações do mundo todo em Mais › Rádio${e.painel && e.cheia ? ', na Tela cheia' : ''} e nas caixas de som.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="radio-toggle" role="switch" aria-checked="${on}" aria-label="${name}"></button></div>
      ${on ? html`<p class="tip-text">A lista é do ${site(e.radio.site, 'Radio Browser')}, feita por voluntários.</p>` : ''}</section>`;
}

/* ---------- o que se sabe agora */
const boxes = () => (S.radio || {}).boxes || [];
const favorites = () => (S.radio || {}).favorites || [];
/* Onde tocar, guardado no aparelho; a caixa que saiu da casa volta para esta tela */
const place = () => { const id = stored(PLACE) || ''; return boxes().some(b => b.id === id && !b.off) ? id : ''; };
const nameOf = id => (boxes().find(b => b.id === id) || { name: 'Nesta tela' }).name;
const playingAt = id => (id ? (boxes().find(b => b.id === id) || {}).station : RADIO.state && RADIO.station) || null;
const country = code => { try { return code && code !== 'BR' ? new Intl.DisplayNames(['pt-BR'], { type: 'region' }).of(code) : ''; } catch { return ''; } };
const about = s => [[s.state, country(s.country)].filter(Boolean).join(', '), s.tags.join(', '), s.bitrate ? `${s.bitrate} kbps` : ''].filter(Boolean).join(' · ');
const keep = r => { S.radio = r; came('radio'); render(); };
export const loadRadio = () => askFor('radio').then(keep).catch(err => { WAS_MISSING.radio = err; render(); });
setInterval(() => { if (S.tela === 'radio' && S.radio && !document.hidden) askFor('radio').then(keep).catch(() => {}); }, REFRESH);  // a caixa parada ou mudada por outra pessoa; sem resposta, fica o que estava

/* ---------- a tela */
const roundButton = (action, icon, label, value, extra = '', pressed = nothing) => html`<button class="bt-icon${extra}" data-a="${action}" data-v="${value}" aria-label="${label}" aria-pressed=${pressed} title="${label}">${ic(icon, 'ic-s')}</button>`;
function stationRow(s) {
  const saved = favorites().some(f => f.id === s.id), on = (playingAt(place()) || {}).id === s.id;
  return html`<li><span><b>${s.name}</b><small>${about(s)}</small></span>
      ${roundButton('radio-favorite', 'heart', saved ? `Tirar ${s.name} das favoritas` : `Pôr ${s.name} nas favoritas`, s.id, saved ? ' on' : '', String(saved))}
      ${on ? roundButton('radio-stop', 'stop', `Parar ${s.name}`, place(), ' on') : roundButton('radio-play', 'play', `Tocar ${s.name}`, s.id)}</li>`;
}
/* Uma linha por lugar em que a rádio toca: aqui e em cada caixa */
function playingRow(id) {
  const box = boxes().find(b => b.id === id), station = id ? box.station : RADIO.station, volume = id ? box.volume : RADIO.volume, where = nameOf(id);
  const state = !id && RADIO.error ? html`<small class="error" role="alert">${RADIO.error}</small>` : html`<small>${!id && RADIO.state === 'loading' ? 'Abrindo… · ' : ''}${where}${volume === null ? '' : ` · volume ${volume}%`}</small>`;
  const louder = by => html`<button class="bt-icon" data-a="radio-volume" data-v="${id}" data-by="${by}" aria-label="${by > 0 ? 'Aumentar' : 'Diminuir'} o volume: ${where}" title="${by > 0 ? 'Aumentar' : 'Diminuir'} o volume" ?disabled=${by > 0 ? volume >= 100 : volume <= 0}>${ic(by > 0 ? 'plus' : 'minus', 'ic-s')}</button>`;
  return html`<li><span><b>${station.name}</b>${state}</span>
      ${!id && RADIO.error ? roundButton('radio-play', 'play', `Tocar ${station.name} de novo`, station.id) : volume === null ? '' : [louder(-STEP), louder(STEP)]}
      ${roundButton('radio-stop', !id && RADIO.error ? 'x' : 'stop', `${!id && RADIO.error ? 'Fechar' : 'Parar'}: ${where}`, id)}</li>`;
}
function placeCard() {
  const at = place(), chip = (id, icon, name, off) => html`<button class="chip${at === id ? ' on' : ''}" data-a="radio-place" data-v="${id}" role="radio" aria-checked="${at === id}" ?disabled=${off}>${ic(icon, 'ic-s')}${name}</button>`;
  const playing = [...(RADIO.station ? [''] : []), ...boxes().filter(b => b.station).map(b => b.id)], off = boxes().filter(b => b.off).map(b => b.name), problem = (S.radio || {}).problem;
  return html`<section class="card" id="radio-place">${hdr('speaker', 'Onde tocar')}
      <div class="chips-time" role="radiogroup" aria-label="Onde tocar">${chip('', 'monitor', 'Nesta tela', false)}${boxes().map(b => chip(b.id, 'speaker', b.name, b.off))}</div>
      ${off.length ? html`<p class="tip-text">Sem rede agora: ${off.join(', ')}.</p>` : ''}${problem ? html`<div class="status manual"><span>As caixas não apareceram. ${problem}</span></div>` : ''}
      ${playing.length ? html`<ul class="zips">${playing.map(playingRow)}</ul>` : ''}</section>`;
}
function searchCard() {
  const F = S.radioFound || {}, text = typed(QUERY, '');
  const list = F.busy ? html`<p class="empty-text">Procurando…</p>` : F.error ? html`<div class="status error"><span>${F.error}</span></div>` : !F.list ? '' : F.list.length ? html`<ul class="zips">${F.list.slice(0, F.shown || 40).map(stationRow)}</ul>${F.list.length > (F.shown || 40) ? html`<button class="btn out" data-a="radio-more">${ic('plus', 'ic-s')}Mostrar mais</button>` : ''}` : html`<p class="empty-text">Nenhuma rádio com «${F.text}». Tente outro nome, a cidade ou o gênero.</p>`;
  return html`<section class="card" id="radio-search">${hdr('busca', 'Procurar')}
      <div class="ch-ed-new round-other"><input id="${QUERY}" class="inp" type="text" data-escrito autocomplete="off" spellcheck="false" enterkeyhint="search" maxlength="200" placeholder="Nome, cidade ou gênero" aria-label="Procurar uma rádio" .value=${valorVivo(text)}
          @keydown=${ev => { if (ev.key === 'Enter' && !ev.isComposing) search(); }}>
        <button class="btn pri" data-a="radio-search" ?disabled=${!!F.busy}>${ic('busca', 'ic-s')}Procurar</button></div>
      ${list}</section>`;
}
export function radioScreen() {
  const top = screenTop('Rádio', 'Mais');
  if (!S.radio) return chunks([top, WAS_MISSING.radio ? cardAgain('radio') : html`<p class="empty-text">Abrindo…</p>`]);
  const saved = favorites();
  return html`${top}${placeCard()}
      <section class="card" id="radio-favorites">${hdr('heart', 'Favoritas')}${saved.length ? html`<ul class="zips">${saved.map(stationRow)}</ul>` : html`<p class="empty-text">Nenhuma favorita. Procure uma rádio e toque no coração.</p>`}</section>
      ${searchCard()}`;
}
/* A rádio tocando aqui, no alto da Conversa: por ele se chega ao Parar */
export const radioNotice = () => (RADIO.station && RADIO.state ? html`<button class="notice-top is-new" data-a="tela-radio">${ic('radio', 'ic-s')}<span>Tocando ${RADIO.station.name}</span>${ic('chev', 'ic-s')}</button>` : '');

/* ---------- os toques */
async function search() {
  const text = String(S.num[QUERY] || '').trim();
  if (!text) { toast('Escreva o nome, a cidade ou o gênero.'); return; }
  const mine = S.radioFound = { text, busy: true };
  render();
  try { mine.list = (await askFor(`radio/search?q=${encodeURIComponent(text)}`)).stations; } catch (err) { mine.error = err.message; }
  mine.busy = false;
  if (S.radioFound === mine) render();
}
let playTurn = 0;  // a estação que demora a responder não toma o lugar da que se tocou depois
async function play(id, el) {
  const box = place(), turn = playTurn += 1;
  if (!box) wakeSound();
  travar(el);
  try {
    const r = await api.post('radio/play', { id, box });
    if (box) { toast(`Tocando em ${nameOf(box)}`); await askFor('radio').then(keep); } else if (turn === playTurn) playHere(r.station, r.browser);
  } catch (err) { toast(err.message); }
  el.disabled = false;
  render();
}
async function change(route, body, done) {
  try { keep(await api.post(`radio/${route}`, body)); } catch (err) { toast(err.message); return false; }
  if (done) toast(done);
  return true;
}
let volumeTurn = Promise.resolve();  // o segundo de dois toques seguidos espera o primeiro voltar, para contar com ele
async function changeVolume(id, by) {
  if (!id) { setVolumeHere(RADIO.volume + by); return; }
  await (volumeTurn = volumeTurn.then(() => {
    const box = boxes().find(b => b.id === id);
    return box && change('volume', { box: id, value: Math.min(100, Math.max(0, box.volume + by)) });
  }));
}
export function openRadio() {
  if (!hasRadio(S.e)) return;
  if (S.tela !== 'radio') S.radioFound = null;  // o campo da busca nasce vazio
  if (S.cheia && !S.aberta) openConversation('radio'); else openScreen('radio');
  loadRadio();
  if (S.cheia) { armCollapse(); reportToPanel(); }
}
export function toggleRadio() { if (isRadioOpen()) collectBack(); else openRadio(); }

/* ---------- o que a IA pede para a Tela cheia («toca a rádio tal na tela»): ela pergunta de poucos em poucos segundos */
let asking = null, seen = null;
export function watchRadio(on) {
  clearInterval(asking);
  asking = seen = null;
  if (on) { askedRadio(); asking = setInterval(askedRadio, ASK_EVERY); }
}
async function askedRadio() {
  if (!S.cheia || !hasRadio(S.e) || document.hidden) return;
  let r;
  try { r = await askFor('radio/asked'); } catch { return; }
  const isNew = seen !== null && r.n !== seen;  // o pedido de antes de abrir a Tela cheia já passou
  seen = r.n;
  if (!isNew || !S.cheia) return;
  if (r.volume !== undefined) setVolumeHere(r.volume);
  if (r.stop) stopHere();
  if (r.station) { playHere(r.station, r.browser); openRadio(); }
}

/** O toque num botão da rádio; false: não é daqui. */
export async function clickRadio(actionName, el) {
  const value = el.dataset.v;
  if (actionName === 'tela-radio') openRadio();
  else if (actionName === 'radio-panel') toggleRadio();
  else if (actionName === 'radio-toggle') {
    const on = el.classList.contains('on');
    if (await action('config', { radio_on: !on }, `Rádio ${on ? 'desligada' : 'ligada'}`) && on) stopHere();
    watchRadio(S.cheia && !on);
  } else if (actionName === 'radio-place') { stash(PLACE, value); render(); }
  else if (actionName === 'radio-search') await search();
  else if (actionName === 'radio-more') { S.radioFound.shown = (S.radioFound.shown || 40) + 40; render(); }
  else if (actionName === 'radio-play') await play(value, el);
  else if (actionName === 'radio-volume') await changeVolume(value, Number(el.dataset.by));
  else if (actionName === 'radio-favorite') {
    if (!el.classList.contains('on')) await change('favorite', { id: value, on: true }, 'Nas favoritas da casa');
    else if (await change('favorite', { id: value, on: false })) toast('Saiu das favoritas', { rotulo: 'Desfazer', fazer: () => change('favorite', { id: value, on: true }) });
  }
  else if (actionName !== 'radio-stop') return false;
  else if (value) await change('stop', { box: value });
  else stopHere();
  return true;
}
