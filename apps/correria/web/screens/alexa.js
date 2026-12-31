/* Os alarmes, os timers e os lembretes da Alexa. */
import { api } from "../api/server.js";
import { $, stored, ic } from "../components/icons.js";
import { WAS_MISSING, cardAgain, againNewsBadge, came } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, label, rowTitle } from "../core/theme.js";
import { manages } from "../shared/home-assistant.js";
import { attrs, asText, html, nothing, chunks, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { Recorder, talkFor, micError } from "../shared/voice-recorder.js";
import { joinAnd } from "./boards.js";
import { screenTop } from "./more.js";
import { DAYS_CHG } from "./program.js";
import { freeTime } from "./settings-house.js";
import { iaOn } from "./rounds-ask.js";
import { typed } from "./settings-messages.js";

export const loadAlexaLists = () => api.post('alexa/listas', {}).then(r => { S.alexaListas = r.listas; came('alexaListas'); render(); }).catch(err => { WAS_MISSING.alexaListas = err; render(); });
export function alexaCard(e) {
  const X = e.alexa || {}, head = hdr('speaker', 'Alexa');
  if (!X.ligada) {
    if (!manages()) return '';
    return html`<section class="card" id="alexa">${head}<p class="lead">Mande recado e áudio, marque alarmes e ligue as listas das Alexas da casa.</p>
        ${X.erro ? html`<p class="tip-text round-no-notice">${ic('alert', 'ic-s')}<span>${X.erro}</span></p>` : ''}
        ${!S.alexaUrl ? html`<div class="data-actions"><button class="btn pri" data-a="alexa-comecar">${ic('plug', 'ic-s')}Entrar na Amazon</button></div>` : html`<ol class="instructions"><li>Num computador, <a href="${S.alexaUrl}" target="_blank" rel="noopener noreferrer">abra a página da Amazon</a> e entre na sua conta.</li>
          <li>No fim, a página não abre. Copie o endereço dela.</li><li>Cole aqui e toque em <b>Ligar</b>. O endereço vale por 5 minutos.</li></ol>
        <div class="form-field" data-sem-valor>${label('alexa-end', 'globe', 'Endereço da página final')}<input id="alexa-end" class="inp" data-escrito type="text" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="https://www.amazon.com/ap/maplanding?…" .value=${valorVivo(typed('alexa-end', ''))}></div>
        <div class="data-actions"><button class="btn pri" data-a="alexa-entrar" ?disabled=${S.alexaIndo} aria-busy=${S.alexaIndo ? 'true' : nothing}>${ic('check', 'ic-s')}${S.alexaIndo ? 'Ligando…' : 'Ligar'}</button></div>`}</section>`;
  }
  const has = id => e.apps.some(a => a.app === id), L = S.alexaListas, error = (k, sentence) => (X.listas || {})[k] || sentence;
  if (manages() && has('resolvia') && !S.alexaListasPedidas) { S.alexaListasPedidas = true; loadAlexaLists(); }
  const chip = (v, name) => html`<button class="chip${X.tarefas === v ? ' on' : ''}" data-a="alexa-tarefas" data-v="${v}" role="radio" aria-checked="${X.tarefas === v}">${ic(v ? 'list-checks' : 'x', 'ic-s')}${name}</button>`;
  return html`<section class="card" id="alexa">${head}<p class="lead">${X.conta ? `Na conta de ${asText(X.conta)}. ` : ''}Mande recado e áudio em <b>Mais › Alexa</b>${iaOn(e) ? ', ou peça na Conversa' : ''}.</p>
      ${!manages() ? '' : html`${has('economia') ? html`<div class="line-sw"><div>${rowTitle('cart', 'Igualar a lista de compras')}<span>${error('compras', 'O que entra ou sai na Alexa muda no EconomIA, e o contrário.')}</span></div>
        <button class="sw${X.compras ? ' on' : ''}" data-a="alexa-compras" role="switch" aria-checked="${!!X.compras}" aria-label="Igualar a lista de compras"></button></div>` : ''}
      ${has('resolvia') ? html`<div class="form-field" id="alexa-tasks">${rowTitle('list-checks', 'Igualar a lista de tarefas com')}${WAS_MISSING.alexaListas ? againNewsBadge('alexaListas') : !L ? html`<p class="empty-text">Abrindo…</p>`
      : html`<div class="chips-time" role="radiogroup" aria-label="Igualar a lista de tarefas com">${chip('', 'Nenhuma')}${L.map(x => chip(x.id, x.nome))}</div>`}<span class="tip-text">${error('tarefas', 'As listas do ResolvIA.')}</span></div>` : ''}
      <div class="data-actions"><button class="btn out" data-a="alexa-sair">${ic('x', 'ic-s')}Sair da conta</button></div>`}</section>`;
}
const NOTICE_KIND = { alarme: ['alarm-clock', 'Alarme'], lembrete: ['bell', 'Lembrete'], timer: ['clock', 'Timer'] };
export const alexaWhere = () => { const ha = ((S.alexa || {}).aparelhos || []).map(x => x.id); return (S.alOnde || (S.alOnde = readList('correria-alexa'))).filter(id => ha.includes(id)); };
const readList = k => { try { const v = JSON.parse(stored(k) || '[]'); return Array.isArray(v) ? v : []; } catch { return []; } };
const alexaChip = (a, x, on, role) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${x.id}" ${attrs(role)}>${ic(x.tipo === 'grupo' ? 'layers' : 'speaker', 'ic-s')}${x.nome}</button>`;
export function alexaScreen() {
  const T = S.alexa, top = screenTop('Alexa', 'Mais');
  if (!T) return chunks([top, WAS_MISSING.alexa ? cardAgain('alexa') : html`<p class="empty-text">Abrindo…</p>`]);
  if (!T.aparelhos.length) return html`${top}<section class="card"><p class="empty-text">Nenhuma Alexa nesta conta da Amazon.</p></section>`;
  const where = alexaWhere(), outside = T.aparelhos.filter(x => where.includes(x.id) && !x.online).map(x => x.nome), g = S.alFala || '', isListening = g === 'ouvindo', lock = g && !isListening ? { disabled: true } : null;
  const row = a => html`<li data-alarme="${a.id}"><span><b>${a.quando_txt || NOTICE_KIND[a.tipo][1]}</b><small>${NOTICE_KIND[a.tipo][1]}${a.nome ? ` ${asText(a.nome)}` : ''} · ${a.onde}${a.ligado ? '' : ' · desligado'}</small></span>
      ${a.tipo === 'alarme' ? html`<button class="bt-icon" data-a="alexa-apagar" data-v="${a.id}" aria-label="Apagar o alarme ${a.quando_txt} em ${a.onde}" title="Apagar">${ic('trash', 'ic-s')}</button>` : ''}</li>`;
  return html`${top}${WAS_MISSING.alexa ? cardAgain('alexa') : ''}<section class="card" id="alexa-recado">${hdr('speaker', 'Mandar recado')}
        <div class="form-field" id="alexa-where" data-sem-valor>${rowTitle('speaker', 'Onde falar')}<div class="chips-time" role="group" aria-label="Onde falar">${T.aparelhos.map(x => alexaChip('alexa-onde', x, where.includes(x.id), { 'aria-pressed': where.includes(x.id) }))}</div>
          ${outside.length ? html`<span class="tip-text">Sem internet agora: ${joinAnd(outside)}.</span>` : ''}</div>
        <div class="form-field" data-sem-valor>${label('alexa-texto', 'chat', 'O que falar')}<textarea id="alexa-texto" class="inp" data-escrito rows="3" maxlength="1500" placeholder="O jantar está pronto" .value=${valorVivo(typed('alexa-texto', ''))}></textarea></div>
        <div class="line-sw"><div>${rowTitle('bell', 'Sininho antes')}<span>Toca um som antes do recado escrito.</span></div>
          <button class="sw${S.alSino ? ' on' : ''}" data-a="alexa-sino" role="switch" aria-checked="${!!S.alSino}" aria-label="Sininho antes"></button></div>
        ${isListening ? html`<p class="tip-text" role="status">Gravando. Fale até ${howLong(T.segundos || 120)}.</p>` : ''}
        <div class="data-actions two-cols"><button class="btn ${isListening ? 'pri' : 'out'}" data-a="alexa-gravar" ${attrs(T.audio ? lock : { disabled: true })}>${ic(isListening ? 'send' : 'mic', 'ic-s')}${isListening ? 'Enviar gravação' : g === 'mandando' ? 'Enviando…' : 'Gravar'}</button>
          ${isListening ? html`<button class="btn out" data-a="alexa-parar">${ic('x', 'ic-s')}Cancelar</button>` : html`<button class="btn pri" data-a="alexa-mandar" ?disabled=${g}>${ic('send', 'ic-s')}Enviar</button>`}</div>
        ${T.audio ? '' : html`<p class="tip-text op-why">Para gravar, escreva o Endereço da casa na internet em Configurações › MCP e ligue o conector.</p>`}</section>
      <section class="card" id="alexa-alarmes">${hdr('alarm-clock', 'Alarmes')}${T.avisos.length ? html`<ul class="zips">${T.avisos.map(row)}</ul>` : html`<p class="empty-text">Nenhum alarme.</p>`}
        <div class="data-actions"><button class="btn new-button" data-a="alexa-novo">${ic('plus', 'ic-s')}Novo alarme</button></div></section>`;
}
export const sigAl = x => JSON.stringify([x.onde, typed('alexa-time', x.hora), x.dias]);
export function alarmBody() {
  const X = S.al, speakers = S.alexa.aparelhos.filter(x => x.tipo !== 'grupo');
  return html`<div class="form-field" id="alexa-which" data-sem-valor>${rowTitle('speaker', 'Alexa')}<div class="chips-time" role="radiogroup" aria-label="Alexa">${speakers.map(x => alexaChip('alexa-qual', x, X.onde === x.id, { role: 'radio', 'aria-checked': X.onde === x.id }))}</div></div>
      <div class="form-field" data-sem-valor>${label('alexa-time', 'clock', 'Hora')}<input id="alexa-time" class="inp" type="text" inputmode="numeric" data-hora maxlength="5" autocomplete="off" placeholder="07:00" .value=${valorVivo(typed('alexa-time', X.hora))}></div>
      <div class="form-field" id="alexa-days" data-sem-valor>${rowTitle('calendar-days', 'Repetir')}<div class="chips-time seven-cols" data-choice-grid role="group" aria-label="Repetir">${DAYS_CHG.map((n, i) => html`<button class="chip${X.dias.includes(i) ? ' on' : ''}" data-a="alexa-dia" data-v="${i}" aria-pressed="${X.dias.includes(i)}">${n}</button>`)}</div>
        <span class="tip-text">Sem nenhum dia, toca uma vez só.</span></div>
      <div class="window-footer"><div class="data-actions"><button class="btn pri" data-a="alexa-criar" ?disabled=${S.alIndo} aria-busy=${S.alIndo ? 'true' : nothing}>${ic('plus', 'ic-s')}Adicionar</button></div></div>`;
}
export async function alexaPost(route, body, spoken) {
  try {
    const r = await api.post(`alexa/${route}`, body);
    if (r.aparelhos) { S.alexa = r; came('alexa'); }
    if (r.alexa) S.e.alexa = { ...S.e.alexa, ...r.alexa };
    const t = spoken === undefined ? r.dito : spoken;
    if (t) toast(t);
    return r;
  } catch (err) { toast(err.message); return null; }
}
export async function createAlarm() {
  const X = S.al, field = $('#alexa-time'), time = freeTime(field ? field.value : '');
  if (!X.onde) { toast('Escolha uma Alexa.'); return; }
  if (!time) { toast('Escreva a hora do alarme.'); refuse(field); return; }
  S.alIndo = true; render();
  const gave = await alexaPost('alarme', { onde: [X.onde], hora: time, dias: X.dias });
  S.alIndo = false;
  if (gave && S.al === X) { delete S.num['alexa-time']; S.al = S.janela = null; }
  render();
}
/* a gravação do recado: o mesmo Gravador da Conversa; sair da tela cancela (stopAlexa) */
let ALG = null;
export function stopAlexa() {
  if (ALG) ALG.cancel();
  ALG = null; clearTimeout(stopAlexa.t);
  if (S.alFala !== 'mandando') S.alFala = '';
}
const howLong = s => (s < 120 ? `${s} segundos` : `${Math.floor(s / 60)} minutos`);
export async function writeAlexa() {
  if (S.alFala === 'ouvindo') {
    const g = ALG;
    ALG = null; clearTimeout(stopAlexa.t);
    const b = new Uint8Array(g.stop().buffer);
    let t = '';
    for (let i = 0; i < b.length; i += 32768) t += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
    S.alFala = 'mandando'; render();
    await alexaPost('audio', { pcm: btoa(t), onde: alexaWhere() });
    S.alFala = ''; return render();
  }
  if (S.alFala) return;
  if (!alexaWhere().length) return toast('Escolha uma Alexa.');
  talkFor((S.alexa.segundos || 120) / 60);  // um recado da Alexa vai num arquivo só: o que ela toca, e não o Falar por até
  const g = ALG = new Recorder();
  S.alFala = 'abrindo'; render();
  try {
    await g.start();
    if (ALG !== g) return g.cancel();
    S.alFala = 'ouvindo';
    stopAlexa.t = setTimeout(() => { if (ALG === g) writeAlexa(); }, (S.alexa.segundos || 120) * 1000);
  } catch (err) {
    g.cancel();
    if (ALG === g) { ALG = null; S.alFala = ''; toast(micError(err)); }
  }
  render();
}
