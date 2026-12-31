/* O Rastreio de encomendas: o cartão das Configurações, a janela que acompanha um código e o histórico de cada encomenda. */
import { action, api } from "../api/server.js";
import { $, ic } from "../components/icons.js";
import { quotaRange } from "../components/quota.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, label, ownerOnly, rowTitle } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { asText, html, live, nothing, travar, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { toast } from "../shared/toast.js";
import { whenG } from "./find-things.js";
import { joinAnd } from "./boards.js";
import { loadRounds, typed, whoGets } from "./settings-messages.js";

const SITE = 'https://pacotevicio.dev';
const FIELDS = ['trk-code', 'trk-name'];
const MAX_LISTED = 12;
const typedText = id => String(S.num[id] || '').trim();
const setting = e => (e || {}).rastreio || {};
export const isTrackingOn = e => !!setting(e).ligado;
export const canTrack = e => isTrackingOn(e) && !!setting(e).chave;

/* O plano grátis do PacoteVício pede este crédito, com o link, onde o rastreio aparece: não tire nem esconda */
export const trackingCredit = () => html`<p class="tip-text trk-credit">Rastreio fornecido por ${site(SITE, 'PacoteVicio.dev')}</p>`;

const steps = again => html`<div class="yt-learn-more"><ol>
    ${again ? html`<li>Entre em ${site(SITE, 'PacoteVício')}.</li>` : html`<li>Em ${site(SITE, 'PacoteVício')}, crie a conta e confirme o telefone.</li><li>Escolha o plano. O site mostra qual é grátis e quantas consultas ele dá.</li>`}
    <li>Em <b>Chaves de API</b>, crie uma chave e copie.</li><li>Cole ${again ? 'aqui em cima' : 'aqui embaixo'} e toque em <b>Salvar e testar</b>.</li></ol></div>`;

function keyPart(R) {
  return html`${R.chave ? '' : steps()}
      <div class="form-field">${label('f-trk-key', 'key', 'Chave do PacoteVício')}<input id="f-trk-key" class="inp" type="password" data-escrito autocomplete="off" spellcheck="false"
        placeholder="${R.chave ? asText(R.chave) + ' · cole outra para trocar' : 'Cole aqui'}" .value=${valorVivo(typed('f-trk-key', ''))}></div>
      ${R.chave ? html`<details class="usage-last yt-how-to trk-how" ?open=${live(!!S.trackHow)}><summary>${ic('chev', 'ic-s')}${ic('key', 'ic-s')}Como criar outra chave</summary>${steps(true)}</details>` : ''}
      <div class="data-actions${R.chave ? ' two-cols' : ''}">${R.chave ? html`<button class="btn risk" data-a="trk-key-delete">${ic('trash', 'ic-s')}Apagar a chave</button>` : ''}<button class="btn pri" data-a="trk-key-save">${ic('check', 'ic-s')}Salvar e testar</button></div>`;
}

/* Quem pede o CPF, o catálogo do PacoteVício diz; antes da primeira leitura dele, o campo fica à vista sem o nome */
const documentPart = R => (R.pedem_cpf || ['?']).length || R.documento ? html`<div class="form-field" id="trk-document">${label('f-trk-cpf', 'user', 'CPF de quem recebe')}
      <div class="ch-ed-new round-other"><input id="f-trk-cpf" class="inp" type="text" inputmode="numeric" data-escrito maxlength="18" autocomplete="off" placeholder="${R.documento ? asText(R.documento) : 'Só números'}" .value=${valorVivo(typed('f-trk-cpf', ''))}>
        <button class="btn pri" data-a="trk-cpf-save">${ic('check', 'ic-s')}Salvar</button></div>
      <span class="tip-text">${(R.pedem_cpf || []).length ? `Quem pede: ${joinAnd(R.pedem_cpf)}. ` : ''}O CPF só vai na consulta das encomendas de quem pede.</span>
      ${R.documento ? html`<button class="btn risk op-test" data-a="trk-cpf-delete">${ic('trash', 'ic-s')}Apagar o CPF</button>` : ''}</div>` : '';

export function trackingCard(e) {
  const R = setting(e), on = !!R.ligado, sw = (action, value, icon, name, text) => html`<div class="line-sw"><div>${rowTitle(icon, name)}<span>${text}</span></div>
        <button class="sw${value ? ' on' : ''}" data-a="${action}" role="switch" aria-checked="${!!value}" aria-label="${name}"></button></div>`;
  if (on && R.chave && R.avisos && S.rondas == null && !S.rondasPedidas) { S.rondasPedidas = true; loadRounds(); }  // com as pessoas do Quem recebe
  const status = !R.chave ? '' : R.erro ? html`<div class="status error"><span>${R.erro}</span></div>` : html`<div class="status">Chave ${R.chave} · funcionando</div>`;
  return html`<section class="card" id="tracking">${hdr('package', 'Rastreio de encomendas')}
      ${sw('trk-on', on, 'map-pin', 'Acompanhar pelo código', 'Cole o código de uma compra e veja onde ela está, sem abrir o site da transportadora.')}
      ${on ? html`<div class="sub-op"><div class="sub-box">${status}
        ${R.parou ? html`<div class="status manual"><span>${R.parou}</span></div>` : ''}
        ${R.cota ? html`${quotaRange('Usado no mês', R.cota.usado, R.cota.limite, 'consultas')}<p class="tip-text trk-back">Recomeça em ${R.cota.volta}.</p>` : ''}
        ${ownerOnly(html`${keyPart(R)}${R.chave ? documentPart(R) : ''}`)}
        ${R.chave ? html`${sw('trk-notices', R.avisos, 'bell', 'Avisar no celular', 'Quando a encomenda sai para entrega, espera a retirada, tem imposto a pagar, não é entregue ou chega.')}
          ${R.avisos ? whoGets({ para: ((e || {}).emails || {}).recebe }, 'emails-pessoa', 'trk-test', 'Escolha quem recebe.') : ''}
          <span class="tip-text">A lista fica em Mais › Encomendas.</span>` : ''}</div></div>` : ''}</section>`;
}

/* ---------- Mais › Encomendas */
/* As linhas de baixo do nome: a transportadora e o código, a última movimentação e o que falta para ter notícia */
export function trackingLines(x) {
  const R = x.rastreio, last = R.ultima;
  return html`<small>${[x.de, R.transportadora, R.codigo].filter(Boolean).join(' · ')}${x.guardado ? ' · No InventarIA' : ''}</small>
      ${last ? html`<small class="trk-last">${[last.texto, last.onde, last.quando && whenG(last.quando)].filter(Boolean).join(' · ')}</small>` : ''}${R.porque ? html`<small class="error">${R.porque}</small>` : ''}`;
}
/* O histórico inteiro, do mais novo para o mais antigo, com o crédito do PacoteVício no lugar e com o texto com que ele vem; o link fica no fim da
   tela, sempre à vista */
export function trackingHistory(x) {
  const R = x.rastreio, busy = (S.trackBusy || {})[x.id];
  return html`<details class="usage-last trk-hist" data-v="${x.id}" ?open=${live(!!(S.trackOpen || {})[x.id])}><summary>${ic('chev', 'ic-s')}${ic('history', 'ic-s')}Histórico</summary>
      ${R.eventos.length ? html`<ul>${[...R.eventos].reverse().map(ev => html`<li><b>${ev.quando ? whenG(ev.quando) : 'Sem a hora'}</b><span class="t">${ev.texto}${ev.onde ? ` · ${ev.onde}` : ''}</span></li>`)}</ul>`
    : html`<p class="empty-text">Nenhuma movimentação.</p>`}
      ${x.grupo === 'chegou' ? '' : html`<button class="btn out op-test" data-a="trk-refresh" data-v="${x.id}" ?disabled=${busy} aria-busy=${busy ? 'true' : nothing}>${ic('refresh', 'ic-s')}${busy ? 'Atualizando…' : 'Atualizar agora'}</button>`}
      ${R.vista_em ? html`<p class="tip-text">Última consulta: ${whenG(R.vista_em)}.</p>` : ''}</details>`;
}
/* O que o alto da tela diz quando as encomendas não se atualizam sozinhas */
export function trackingNotice(e) {
  const R = setting(e), text = !R.ligado ? '' : !R.chave ? 'Falta a chave do PacoteVício. Cole em Mais › Configurações › Integrações › Rastreio de encomendas.' : R.erro || R.parou;
  return text ? html`<section class="card" id="trk-notice"><div class="status ${R.erro ? 'error' : 'manual'}"><span>${text}</span></div></section>` : '';
}
export const followButton = e => (canTrack(e) ? html`<div class="data-actions new-end"><button class="btn new-button" data-a="trk-new">${ic('plus', 'ic-s')}Acompanhar encomenda</button></div>` : '');

/* ---------- a janela */
export const isNewParcelDirty = () => S.janela === 'trk-new' && FIELDS.some(typedText);
export function newParcelBody() {
  const busy = !!S.trackAdding, names = setting(S.e).transportadoras || [];
  return html`<div class="form-field">${label('trk-code', 'hash', 'Código')}<input id="trk-code" class="inp" type="text" data-escrito maxlength="60" aria-required="true" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="AA123456785BR" .value=${valorVivo(typed('trk-code', ''))}>
        ${names.length ? html`<span class="tip-text">Vale para ${joinAnd(names.length > MAX_LISTED ? [...names.slice(0, MAX_LISTED), 'outras'] : names)}.</span>` : ''}</div>
      <div class="form-field">${label('trk-name', 'package', 'Nome')}<input id="trk-name" class="inp" type="text" data-escrito maxlength="200" autocomplete="off" placeholder="Tênis da Ana" .value=${valorVivo(typed('trk-name', ''))}></div>
      <div class="window-footer"><div class="data-actions two-cols other-footer"><button class="btn out other" data-a="trk-add-more" ?disabled=${busy}>${ic('plus', 'ic-s')}Adicionar e abrir outro</button>
        <button class="btn pri" data-a="trk-add" ?disabled=${busy} aria-busy=${busy ? 'true' : nothing}>${ic('plus', 'ic-s')}${busy ? 'Procurando…' : 'Adicionar'}</button></div></div>`;
}
const clearNewParcel = () => FIELDS.forEach(id => { delete S.num[id]; });
export function closeNewParcel() { clearNewParcel(); S.janela = null; }

let opened = 0;  // a vez da janela: a resposta que chega depois de fechar não mexe na seguinte
async function addParcel(another) {
  if (!typedText('trk-code')) { toast('Escreva o código de rastreio.'); refuse($('#trk-code')); return; }
  const turn = opened, isHere = () => opened === turn && S.janela === 'trk-new';
  S.trackAdding = true; render();
  let failed = '';
  try {
    S.enc = await api.post('encomendas/acompanhar', { codigo: typedText('trk-code'), nome: typedText('trk-name') });
    const x = S.enc.itens.find(i => i.id === S.enc.nova);
    if (isHere()) { if (another) clearNewParcel(); else closeNewParcel(); }
    toast(another ? 'Adicionado. Pode adicionar o próximo.' : `${x.nome}: ${x.frase}`);
  } catch (err) { failed = err.message; }
  S.trackAdding = false; render();
  if (failed) { toast(failed); if (isHere()) refuse($('#trk-code')); }
}
async function refreshParcel(id) {
  S.trackBusy = { ...S.trackBusy, [id]: true }; render();
  try {
    S.enc = await api.post('encomendas/atualizar', { id });
    const x = S.enc.itens.find(i => i.id === id);
    toast(x ? `${x.nome}: ${x.frase}` : 'Atualizado');
  } catch (err) { toast(err.message); }
  delete S.trackBusy[id]; render();
}

async function saveField(el, id, route, body, empty, done) {
  if (!typedText(id)) { toast(empty); refuse($('#' + id)); return; }
  travar(el);
  if (await action('rastreio/' + route, { [body]: typedText(id) }, done)) { delete S.num[id]; render(); } else { el.disabled = false; refuse($('#' + id)); }
}

/* Os toques daqui: os data-a que começam por trk- */
export async function clickTracking(a, el) {
  const R = setting(S.e);
  if (a === 'trk-on') await action('rastreio/mudar', { ligado: !R.ligado }, `Rastreio de encomendas ${R.ligado ? 'desligado' : 'ligado'}`);
  else if (a === 'trk-notices') await action('rastreio/mudar', { avisos: !R.avisos }, `Aviso das encomendas ${R.avisos ? 'desligado' : 'ligado'}`);
  else if (a === 'trk-test') { try { await api.post('rastreio/testar', {}); toast('Aviso enviado para o seu celular.'); } catch (err) { toast(err.message); } }
  else if (a === 'trk-key-save') await saveField(el, 'f-trk-key', 'chave', 'chave', 'Cole a chave do PacoteVício.', 'Chave do PacoteVício funcionando');
  else if (a === 'trk-key-delete') await action('rastreio/chave', { chave: '' }, R.documento ? 'Chave e CPF apagados' : 'Chave do PacoteVício apagada');
  else if (a === 'trk-cpf-save') await saveField(el, 'f-trk-cpf', 'documento', 'documento', 'Escreva o CPF.', 'CPF salvo');
  else if (a === 'trk-cpf-delete') await action('rastreio/documento', { documento: '' }, 'CPF apagado');
  else if (a === 'trk-new') { clearNewParcel(); opened += 1; S.janela = 'trk-new'; render(); }
  else if (a === 'trk-add' || a === 'trk-add-more') await addParcel(a === 'trk-add-more');
  else if (a === 'trk-refresh') await refreshParcel(el.dataset.v);
}
