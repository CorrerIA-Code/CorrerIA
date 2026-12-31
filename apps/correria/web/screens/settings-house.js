/* Configurações: a casa. */
import { api, askFor } from "../api/server.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, ENABLE_APPS, cardAgain, againNewsBadge, came } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, shortTime, label, rowTitle } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { ofHome, noSite } from "../shared/house.js";
import { attrs, asText, html, intercalar, live, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { joinAnd } from "./boards.js";
import { when } from "./conversations.js";
import { screenTop } from "./more.js";
import { logTotal, mcpCan, whatWasRead } from "./settings-mcp.js";
import { iaOn, talkPlaces } from "./rounds-ask.js";
import { typed } from "./settings-messages.js";
import { moreOptions, numberField } from "../components/more-options.js";

// 14:32 hoje; 11/11 14:32 nos outros dias (como nos outros apps)
export function shortWhen(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return '';
  const hm = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === new Date().toDateString() ? 'hoje ' + hm : `${d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })} ${hm}`;
}

/* ---------- Configurações › Integrações › Casa: o Home Assistant como mais um app (o Assist liga e desliga o que está exposto a ele;
   ver como está, sem mexer), ligada de início; as mudanças, como as dos apps, depois do sim */
export function homeCard(e) {
  if (!ofHome().aparelhos) return '';
  const c = e.casa || {}, on = !!c.ligado, connected = !!(e.mcp || {}).ligado;
  if (!iaOn(e) && !connected) return '';  // Só uma IA mexe na casa: a daqui ou uma conectada pelo MCP
  // O preço é o da Conta de luz do GerencIA e não aparece aqui: o lead e a frase dizem o que a pessoa ganha; o «Cada mudança espera o seu
  // sim» estava errado desde a 1.69.0 (a casa faz na hora; só trancas, alarme e portões esperam)
  return html`<section class="card" id="casa">${hdr('casa', 'Casa')}
      <div class="line-sw"><div>${rowTitle('luz', 'Mexer na casa')}<span>${!c.disponivel ? 'Só dentro do Home Assistant.' : `Peça ${iaOn(e) ? talkPlaces(e, 'pela Conversa', 'pelo', 'ou') : 'a uma IA conectada'}, como "liga a luz da entrada": luzes, tomadas, cortinas, ar e cenas.`}</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="casa" role="switch" aria-checked="${on}" aria-label="Mexer na casa"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box"><p class="lead">Só o que está exposto ao Assist (no Home Assistant, <b>Configurações › Assistentes de voz › Expor</b>). Trancas, alarme e portões esperam o seu <b>sim</b>.</p></div></div>` : ''}</section>`;
}

/* ----------: Falar nas caixas da casa: em quais, o quê e o horário de silêncio. A lista é a do Home Assistant: as que dizem que são
   caixas de som e, em Outras, as que só tocam um arquivo; sem nenhuma, o que falta */
const SPEAKER_SPEECH = [['remedio', 'Remédio atrasado', 'pill'], ['ronda', 'Ronda concluída', 'ronda'], ['ronda_atrasada', 'Ronda atrasada', 'hourglass']];
export const SILENCES = [['22:00', '07:00'], ['23:00', '08:00'], ['', '']];
export function loadSpeakers() {
  return askFor('caixas').then(r => { S.caixas = r; came('caixas'); render(); }).catch(err => { WAS_MISSING.caixas = err; render(); });
}
// «7», «22», «730» e «2230»: a hora escrita à mão; o que não é hora, vazio
export const freeTime = v => { const d = String(v || '').replace(/\D/g, ''), h = d.length < 3 ? d : d.slice(0, -2), m = d.length < 3 ? '00' : d.slice(-2);
  return d && Number(h) < 24 && Number(m) < 60 ? `${h.padStart(2, '0')}:${m}` : ''; };
function speakerOptions(e, C) {
  if (!S.caixasPedidas) { S.caixasPedidas = true; loadSpeakers(); }
  const R = S.caixas, missing = txt => html`<p class="tip-text round-no-notice">${ic('alert', 'ic-s')}<span>${txt}</span></p>`;
  if (WAS_MISSING.caixas) return againNewsBadge('caixas');
  if (!R) return html`<p class="tip-text">Procurando as caixas da casa…</p>`;
  const alexa = site('https://www.home-assistant.io/integrations/alexa_devices/', 'Alexa Devices'), speech = site('https://www.home-assistant.io/integrations/tts/', 'a voz que fala');
  if (!R.caixas.length) return missing(html`Nenhuma caixa no Home Assistant. Para um Echo, ligue a integração ${alexa}. Para outra caixa de som, ligue também ${speech}.`);
  const myList = R.caixas.filter(x => C.onde.includes(x.id)), outside = myList.filter(x => x.fora).map(x => x.nome), que = SPEAKER_SPEECH.filter(([k]) => R.pode.includes(k));
  const chip = (a, v, on, iconName, name, role = { 'aria-pressed': on }) => html`<button class="chip${on ? ' on' : ''}" data-a="${a}" data-v="${v}" ${attrs(role)}>${ic(iconName, 'ic-s')}${name}</button>`;
  const one = on => ({ role: 'radio', 'aria-checked': on }), sil = SILENCES.findIndex(([src, until]) => src === C.de && until === C.ate), other = !!S.outro.caixas || sil < 0;
  const time = (id, iconName, name, v) => html`<div class="form-field">${label(id, iconName, name)}<input id="${id}" class="inp" type="text" inputmode="numeric" data-hora maxlength="5" autocomplete="off" placeholder="${name === 'De' ? '22:00' : '07:00'}" .value=${valorVivo(typed(id, v))}></div>`;
  const otherOnes = R.caixas.filter(x => x.outra && !C.onde.includes(x.id)), right = R.caixas.filter(x => !otherOnes.includes(x)), chips = l => l.map(x => chip('caixa-onde', x.id, C.onde.includes(x.id), 'speaker', x.nome));
  return html`${right.length || C.onde.length ? html`<div class="form-field" id="speakers-where">${rowTitle('speaker', 'Onde falar')}
        ${right.length ? html`<div class="chips-time" role="group" aria-label="Onde falar">${chips(right)}</div>` : ''}
        ${outside.length ? html`<span class="tip-text">Sem resposta agora: ${joinAnd(outside)}.</span>` : ''}${myList.length < C.onde.length ? html`<span class="tip-text">Uma caixa escolhida saiu do Home Assistant.</span>` : ''}</div>` : ''}
      ${otherOnes.length ? html`<div class="form-field" id="speakers-others">${rowTitle('music', 'Outras que tocam som')}
        <div class="chips-time" role="group" aria-label="Outras que tocam som">${chips(otherOnes)}</div>
        <span class="tip-text">Nem todas falam um recado. Escolha uma e toque em Testar.</span></div>` : ''}
      ${myList.some(x => x.sino) ? html`<div class="form-field" id="speakers-how-to">${rowTitle('bell', 'Como a Alexa avisa')}
        <div class="chips-time" role="radiogroup" aria-label="Como a Alexa avisa">${chip('caixa-como', '', !C.sino, 'speaker', 'Só a voz', one(!C.sino))}${chip('caixa-como', '1', C.sino, 'bell', 'Sininho antes', one(C.sino))}</div></div>` : ''}
      <div class="form-field" id="speakers-what">${rowTitle('list-checks', 'O que falar')}
        ${!que.length ? html`<span class="tip-text">Falta o que falar: ligue as Rondas ou o CronologIA.</span>` : html`<div class="chips-time" role="group" aria-label="O que falar">${que.map(([k, n, i]) => chip('caixa-que', k, C.que.includes(k), i, n))}</div>`}
        ${R.pode.includes('remedio') && C.que.includes('remedio') ? html`<span class="tip-text">O nome do remédio nunca é dito.</span>` : ''}${R.pode.includes('ronda_atrasada') && C.que.includes('ronda_atrasada') ? html`<span class="tip-text">A ronda atrasada sai às ${e.rondas.hora}, o horário do aviso das Rondas.</span>` : ''}</div>
      <div class="form-field" id="speakers-quiet">${rowTitle('moon', 'Horário de silêncio')}
        <div class="chips-time" role="radiogroup" aria-label="Horário de silêncio">${SILENCES.map(([src, until], i) => chip('caixa-silencio', i, !other && i === sil, src ? 'moon' : 'speaker', src ? `${src} às ${until}` : 'Nenhum', one(!other && i === sil)))}${chip('caixa-silencio', 'outro', other, 'pencil', 'Outro', one(other))}</div>
        ${other ? html`<div class="two-hours">${time('speakers-from', 'moon', 'De', sil < 0 ? C.de : '')}${time('speakers-until', 'sun', 'Até', sil < 0 ? C.ate : '')}<button class="btn pri" id="speakers-time-ok" data-a="caixa-silencio-salvar">${ic('check', 'ic-s')}Salvar</button></div>` : ''}</div>
      <button class="btn out op-test" data-a="caixas-testar" ?disabled=${!myList.length}>${ic('speaker', 'ic-s')}${myList.length > 1 ? 'Testar nas caixas' : 'Testar na caixa'}</button>${myList.length ? '' : html`<p class="tip-text op-why">Escolha onde falar.</p>`}`;
}
export function speakersCard(e) {
  if (!ofHome().aparelhos) return '';
  const C = e.caixas || {};
  return html`<section class="card" id="caixas">${hdr('speaker', 'Caixas de som')}
      <div class="line-sw"><div>${rowTitle('speaker', 'Falar nas caixas da casa')}<span>Quem está sem o celular na mão ouve o recado.</span></div>
        <button class="sw${C.on ? ' on' : ''}" data-a="caixas-ligar" role="switch" aria-checked="${!!C.on}" aria-label="Falar nas caixas da casa"></button></div>
      ${C.on ? html`<div class="sub-op"><div class="sub-box">${speakerOptions(e, C)}</div></div>` : ''}</section>`;
}

/* ----------: a voz do Home Assistant pergunta aos apps. O CorrerIA se apresenta a ele sozinho (o house_voice.py); aqui, os passos que faltam lá, o que a
   voz pode e de quais apps. É de quem administra */
function voiceOptions(V) {
  const missing = txt => html`<p class="tip-text round-no-notice">${ic('alert', 'ic-s')}<span>${txt}</span></p>`;
  if (!V.disponivel) return missing('Só dentro do Home Assistant.');
  if (V.versao_velha) return missing(`Precisa do Home Assistant 2026.12 ou mais novo. O seu é o ${asText(V.versao_velha)}.`);
  if (V.erro) return missing(V.erro);
  const st = V.caiu ? ['error', 'Sem ligação', html`Confira se o CorrerIA continua em <b>Configurações › Dispositivos e serviços</b>, no Home Assistant.`]
    : V.pergunta ? ['', 'Ligado', `Última pergunta ${when(V.pergunta)}.`] : V.ligada ? ['manual', 'Falta escolher na IA da voz', ''] : ['manual', 'Falta confirmar no Home Assistant', ''];
  const steps = V.pergunta ? '' : html`<div class="how-to">${rowTitle('info', 'Como configurar')}</div><ol class="instructions">
        ${V.ligada ? '' : html`<li>No Home Assistant, abra <b>Configurações › Dispositivos e serviços</b> e confirme o <b>CorrerIA</b>, no alto da tela.</li>`}
        <li>Na mesma tela, abra a IA que responde por voz, como o Gemini ou o Claude. No <b>Agente de conversação</b>, toque na engrenagem.</li>
        <li>Em <b>Ferramentas de IA</b>, marque o <b>CorrerIA</b> e salve. No Gemini, desligue antes a pesquisa do Google.</li>
        <li>Pergunte para a caixa de voz ou para o Assist do celular: «o que falta comprar?»</li></ol>`;
  const everything = (S.e || {}).registro_mcp || [], changed = everything.filter(r => r.quem.startsWith('Voz do Home Assistant'));
  const hasOlder = logTotal(S.e, 'mcp', everything) > everything.length;  // as que ainda não vieram são de todas as conexões: o Ver mais vai sem o número
  return html`<div class="status ${st[0]}"><span><b>${st[1]}</b>${st[2] ? html` · ${st[2]}` : ''}</span></div>${steps}
      <div class="form-field">${rowTitle('eye', 'O que pode por voz')}${mcpCan('voz-pode', 'voz', 'a voz', !V.muda, true)}${V.muda ? html`<span class="tip-text">Por voz, nada é apagado.</span>` : ''}</div>
      <div class="form-field" id="speech-apps">${rowTitle('list-checks', 'De quais módulos')}
        ${V.apps.length ? html`<div class="chips-time" role="group" aria-label="De quais módulos">${V.apps.map(x => html`<button class="chip${x.fora ? '' : ' on'}" data-a="voz-app" data-v="${x.id}" aria-pressed="${!x.fora}">${ic(x.fora ? 'plus' : 'check', 'ic-s')}${x.nome}</button>`)}</div>
        <span class="tip-text">A caixa responde a quem perguntar, também a uma visita.</span>` : html`<span class="tip-text">Nenhum módulo ligado. ${ENABLE_APPS}</span>`}</div>
      ${V.pergunta ? whatWasRead({ id: 'voz', leu: V.leu }) : ''}
      ${changed.length ? html`<details class="usage-last was-read" data-v="voz-mudou" ?open=${live(!!((S.leuAberto || {})['voz-mudou']))}><summary>${ic('chev', 'ic-s')}${ic('clock', 'ic-s')}Mudou por voz (${changed.length})</summary>
        <ul>${changed.map(r => html`<li><b>${shortTime(r.em)}</b><span class="t">${r.texto}${r.app ? ` · ${asText(r.app)}` : ''}</span></li>`)}</ul>
        ${hasOlder ? html`<div class="data-actions"><button class="btn out" data-a="log-mais">${ic('chev', 'ic-s')}Ver mais</button></div>` : ''}</details>` : ''}`;
}
export function voiceCard(e) {
  const V = e.voz || {};
  if (!manages() || noSite()) return ''; // no site, o CorrerIA não se apresenta ao Home Assistant
  return html`<section class="card" id="voz">${hdr('mic', 'Perguntar por voz')}
      <div class="line-sw"><div>${rowTitle('mic', 'Perguntar aos módulos por voz')}<span>«O que falta comprar?» respondido pela caixa de voz do Home Assistant ou pelo Assist do celular.</span></div>
        <button class="sw${V.ligado ? ' on' : ''}" data-a="voz" role="switch" aria-checked="${!!V.ligado}" aria-label="Perguntar aos módulos por voz"></button></div>
      ${V.ligado ? html`<div class="sub-op"><div class="sub-box">${voiceOptions(V)}</div></div>` : ''}</section>`;
}

/* ----------: o que se compartilha do celular com o Home Assistant e a pergunta «Onde guardar?» */
export const withPhone = e => !!((e || {}).celular || {}).on;
const CEL_IC = { compras: 'cart', memoria: 'book-open', quero: 'clapperboard' }, NO_WHERE = 'Nenhum módulo ligado para guardar.';
export function phoneCard(e) {
  const C = e.celular || {};
  return html`<section class="card" id="celular">${hdr('inbox', 'Mandar do celular')}
      <div class="line-sw"><div>${rowTitle('inbox', 'Mandar do celular para a casa')}<span>O produto, a receita ou o filme que você achar vai para o módulo certo.</span></div>
        <button class="sw${C.on ? ' on' : ''}" data-a="celular-ligar" role="switch" aria-checked="${!!C.on}" aria-label="Mandar do celular para a casa"></button></div>
      ${C.on ? html`<div class="sub-op"><div class="sub-box">${phoneOptions(C)}
        ${moreOptions('celular', numberField('celular_dias', 'calendar', 'O que ninguém guardou fica por', 'Depois disso, sai da lista Do celular, no Mais.'))}</div></div>` : ''}</section>`;
}
const FROM_WHERE = () => [ofHome().ha && 'Home Assistant', noSite() && 'CorrerIA'].filter(Boolean);  // No Compartilhar do Android, o aplicativo do Home Assistant e o do site
function phoneOptions(C) {
  const steps = html`<div class="yt-learn-more"><ol><li>No celular, na página ou no app onde você está, toque em <b>Compartilhar</b>.</li><li>Escolha ${intercalar(FROM_WHERE().map(x => html`<b>${x}</b>`), ' ou ')}${ofHome().ha ? '' : ', no celular com o aplicativo CorrerIA'}.</li><li>No aviso «Onde guardar?», toque no lugar.${ofHome().ha ? ' No iPhone, segure o aviso para ver os botões.' : ''}</li><li>Para mudar o nome ou ver os outros módulos, toque no próprio aviso.</li></ol></div>`;
  if (!C.onde.length) return html`${steps}<p class="tip-text">${NO_WHERE} ${ENABLE_APPS}</p>`;
  if (!C.onde.some(o => o.id === 'memoria')) return steps;
  if (!S.celBlocos && !WAS_MISSING.cel_blocos && !S.celPedidos) { S.celPedidos = true; loadPhoneBlocks(); }
  const B = (S.celBlocos || []).filter(b => b.nome !== 'Do celular'), at = B.some(b => b.id === C.bloco) ? C.bloco : '';
  const b = (v, name) => html`<button role="radio" aria-checked="${at === v}" class="chip${at === v ? ' on' : ''}" data-a="celular-bloco" data-v="${v}">${ic('book-open', 'ic-s')}${name}</button>`;
  return html`${steps}<div class="form-field" id="phone-blocks">${rowTitle('book-open', 'Bloco do MemorIA')}${WAS_MISSING.cel_blocos ? againNewsBadge('cel_blocos') : !S.celBlocos ? html`<p class="empty-text">Abrindo…</p>`
    : html`<div class="chips-time" role="radiogroup" aria-label="Bloco do MemorIA">${b('', 'Do celular')}${B.map(x => b(x.id, x.nome))}</div>`}</div>`;
}
export const loadPhoneBlocks = () => askFor('celular/blocos').then(r => { S.celBlocos = r.blocos; came('cel_blocos'); render(); }).catch(err => { WAS_MISSING.cel_blocos = err; render(); });
export const loadPhone = () => askFor('celular').then(r => { S.cel = r; came('celular'); favoritePhone(); render(); }).catch(err => { WAS_MISSING.celular = err; render(); });
const celItem = id => ((S.cel || {}).itens || []).find(x => x.id === id);
const daysKept = () => ((S.e || {}).numeros || {}).celular_dias;
export function phoneScreen() {
  const C = S.cel, top = screenTop('Do celular', 'Mais');
  if (!C) return chunks([top, WAS_MISSING.celular ? cardAgain('celular') : html`<p class="empty-text">Abrindo…</p>`]);
  const row = x => html`<li data-cel="${x.id}"><span><b>${x.nome}</b><small>${[x.site, when(x.em)].filter(Boolean).join(' · ')}</small></span>
      <button class="btn out small" data-a="cel-abrir" data-v="${x.id}">${ic('check', 'ic-s')}Guardar</button><button class="bt-icon small" data-a="cel-tirar" data-v="${x.id}" aria-label="Tirar ${x.nome} da lista" title="Tirar da lista">${ic('x', 'ic-s')}</button></li>`;
  return html`${top}${WAS_MISSING.celular ? cardAgain('celular') : ''}<section class="card" id="cel-lista">${C.itens.length ? html`<ul class="zips">${C.itens.map(row)}</ul>${daysKept() ? html`<p class="tip-text">O que não for guardado sai daqui em ${daysKept()} ${daysKept() === 1 ? 'dia' : 'dias'}.</p>` : ''}`
    : html`<p class="empty-text">Nada para guardar. No celular, toque em Compartilhar e escolha ${FROM_WHERE().join(' ou ')}.</p>`}</section>`;
}
// o toque no aviso (/celular/<id>) abre a janela daquele; se ele já foi guardado, a tela diz
function favoritePhone() {
  const id = S.celQuer;
  if (!id || !S.cel) return;
  S.celQuer = null;
  if (celItem(id)) openPhone(id); else toast('Isso já foi guardado ou saiu da lista.');
}
export function openPhone(id) {
  const x = celItem(id);
  if (!x) return;
  S.celG = { id }; S.form['cel-nome'] = x.nome; S.janela = 'cel-guardar';
  render();
}
export function phoneBody() {
  const G = S.celG, x = celItem(G.id), C = S.cel;
  if (!x) return html`<p class="empty-text">Isso já foi guardado ou saiu da lista.</p>`;
  const bt = (a, v, iconName, name) => html`<button class="btn out" data-a="${a}" data-v="${v}" ?disabled=${G.indo}>${iconName}${G.indo === v ? 'Guardando…' : name}</button>`;
  const text = x.texto && x.texto !== x.nome ? html`<p class="tip-text phone-text">${x.texto}</p>` : '';
  return html`<div class="form-field">${label('f-phone-name', 'tag', 'Nome')}<input id="f-phone-name" class="inp" type="text" data-f="cel-nome" .value=${valorVivo(S.form['cel-nome'] || '')} maxlength="200" autocomplete="off">${x.url ? html`<p class="tip-text phone-text">${ic('external-link', 'ic-s')} ${site(x.url, x.site)}</p>` : ''}${text}</div>
      <div class="form-field" id="phone-where">${rowTitle('inbox', 'Guardar em')}${C.onde.length || C.janelas.length ? html`<div class="phone-where">${C.onde.map(o => bt('cel-guardar', o.id, ic(CEL_IC[o.id], 'ic-s'), o.nome))}${C.janelas.map(o => bt('cel-janela', o.v, ic(o.app === 'cronologia' ? 'calendar' : 'list-checks', 'ic-s'), o.nome))}</div>`
      : html`<p class="lead">${NO_WHERE} ${ENABLE_APPS}</p>`}</div>`;
}
export async function celChange(route, body, spoken, back) {
  try {
    const r = await api.post(`celular/${route}`, body);
    S.cel = r; render();
    toast(spoken || r.dito, back || r.desfaz ? { rotulo: 'Desfazer', fazer: () => celChange('voltar', { id: body.id }, 'Desfeito') } : undefined);
    return true;
  } catch (err) { toast(err.message); return false; }
}
