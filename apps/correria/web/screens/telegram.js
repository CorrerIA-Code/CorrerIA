/* Configurações › Integrações › Telegram: o token do bot da casa, quem conversa e o código que liga cada pessoa. */
import { action, api } from "../api/server.js";
import { ic } from "../components/icons.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { hdr, label, ownerOnly, rowTitle } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { asText, html, live, chunks, travar, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { confirms } from "./settings-data.js";
import { logTotal, msgList } from "./settings-mcp.js";
import { typed } from "./settings-messages.js";

const TOKEN = 'f-telegram-token', FORGET = 'telegram-forget';

const steps = T => html`<div class="yt-learn-more"><ol><li>No Telegram, abra o ${site(T.botfather, '@BotFather')} e mande <b>/newbot</b>.</li>
        <li>Escolha o nome do bot e o usuário dele, que termina em <b>bot</b>.</li>
        <li>Copie o token que o @BotFather mandar, cole aqui e toque em <b>Salvar e testar</b>.</li></ol></div>`;

function tokenPart(T) {
  const how = T.token ? html`<details class="usage-last ch-how-to" data-v="telegram" ?open=${live(!!((S.chComo || {}).telegram))}><summary>${ic('chev', 'ic-s')}${ic('key', 'ic-s')}Como criar outro bot</summary>${steps(T)}</details>` : steps(T);
  const save = html`<button class="btn pri" data-a="telegram-save">${ic('check', 'ic-s')}Salvar e testar</button>`;
  return html`<div class="form-field">${label(TOKEN, 'key', 'Token do bot')}<input id="${TOKEN}" class="inp" type="password" data-escrito autocomplete="off" autocapitalize="none" spellcheck="false" placeholder="${T.token ? `${T.token} · cole outro para trocar` : 'Cole aqui'}" .value=${valorVivo(typed(TOKEN, ''))}></div>
      ${how}
      ${S.confirma === FORGET ? confirms(FORGET, 'Apagar o token? Quem conversa pelo Telegram é desligado.', 'trash', 'Apagar')
    : html`<div class="data-actions${T.token ? ' two-cols' : ''}">${T.token ? html`<button class="btn risk" data-a="dados-pedir" data-v="${FORGET}">${ic('trash', 'ic-s')}Apagar</button>` : ''}${save}</div>`}`;
}

/* O código à vista, enquanto a pessoa não o manda ao bot. Ele chega só a quem pediu, e nunca vem no estado da tela */
function waiting(T) {
  const C = S.telegramCode;
  if (C && !T.people.some(p => p.id === C.person && !p.account)) S.telegramCode = null;  // ligou
  return S.telegramCode;
}
function codePart(T, C) {
  const { name } = T.people.find(p => p.id === C.person), late = Date.now() >= C.until;
  if (late) return html`<div class="status manual">O código de ${name} venceu.</div>
      <div class="data-actions two-cols"><button class="btn out" data-a="telegram-close">${ic('x', 'ic-s')}Cancelar</button><button class="btn pri" data-a="telegram-link" data-v="${C.person}">${ic('refresh', 'ic-s')}Novo código</button></div>`;
  return html`<div class="yt-learn-more"><ol><li>No celular de ${name}, abra o bot <b>@${T.bot.username}</b> no Telegram.</li><li>Mande o código. Ele vale uma vez, por ${Math.round(C.seconds / 60)} minutos.</li></ol>
        <p>Se o celular é este, toque em <b>Abrir o bot</b> e depois em <b>Começar</b>.</p></div>
      <div class="form-field">${label('f-telegram-code', 'key', `Código de ${name}`)}<div class="copy-button"><input id="f-telegram-code" class="inp" readonly .value=${valorVivo(C.code)}><button class="btn small out" data-a="copiar" data-v="f-telegram-code" aria-label="Copiar o código">${ic('copy', 'ic-s')}Copiar</button></div></div>
      <div class="data-actions two-cols"><button class="btn out" data-a="telegram-close">${ic('x', 'ic-s')}Cancelar</button><a class="btn pri" href="${C.url}" target="_blank" rel="noopener noreferrer">${ic('external-link', 'ic-s')}Abrir o bot</a></div>`;
}

function peoplePart(e, T) {
  const isManager = manages(), C = waiting(T), log = T.messages;
  const row = p => html`<div class="connection"><span class="av">${(p.name || '?').slice(0, 1).toUpperCase()}</span>
        <div class="connection-t"><b>${p.name}</b>${p.gone ? html`<span class="departed">Não está mais na casa.</span>` : html`<span>${p.account ? `${asText(p.account)} no Telegram` : 'Não conversa'}</span>`}</div>
        ${!isManager ? '' : p.account || p.gone ? html`<button class="btn small out" data-a="telegram-unlink" data-v="${p.id}" aria-label="Desligar ${p.name}">${ic('unlink', 'ic-s')}Desligar</button>`
    : html`<button class="btn small out" data-a="telegram-link" data-v="${p.id}" aria-label="Ligar ${p.name}" ?disabled=${!!C && C.person === p.id}>${ic('link', 'ic-s')}Ligar</button>`}</div>`;
  return html`<div class="lbl">${ic('users', 'ic-s')}Quem conversa</div>${chunks(T.people.map(row)) || html`<p class="empty-text">Nenhuma pessoa cadastrada na casa.</p>`}
      ${C && isManager ? codePart(T, C) : ''}
      <details class="usage-last was-read" data-v="telegram" ?open=${live(!!((S.leuAberto || {}).telegram))}><summary>${ic('chev', 'ic-s')}${ic('inbox', 'ic-s')}Últimas mensagens (${logTotal(e, 'telegram', log)})</summary>${msgList(log, 'Nenhuma mensagem.', 'telegram')}</details>`;
}

export function telegramCard(e) {
  const T = e.telegram || {}, name = 'Usar o Telegram', voice = e.fala || {};
  const status = T.problem ? html`<div class="status error"><span>${T.problem}</span></div>` : T.bot ? html`<div class="status"><span>${T.bot.name} · ${site(T.bot.url, `@${T.bot.username}`)}</span></div>` : '';
  const audio = !T.bot ? '' : voice.pronta ? html`<div class="status">Áudios viram texto pelo ${voice.nome}.</div>` : html`<div class="status manual"><span>Áudios não viram texto. ${voice.motivo || ''}</span></div>`;
  return html`<section class="card" id="telegram">${hdr('send', 'Telegram')}
      <div class="line-sw"><div>${rowTitle('send', name)}<span>As pessoas da casa conversam com os módulos por um bot no Telegram.</span></div>
        <button class="sw${T.on ? ' on' : ''}" data-a="telegram-toggle" role="switch" aria-checked="${!!T.on}" aria-label="${name}"></button></div>
      ${T.on ? html`<div class="sub-op"><div class="sub-box">${status}${audio}${ownerOnly(tokenPart(T))}${T.bot ? peoplePart(e, T) : ''}</div></div>` : ''}</section>`;
}

async function saveToken(el) {
  const token = String(S.num[TOKEN] || '').trim();
  if (!token) { toast('Cole o token do bot.'); return; }
  travar(el);
  if (!await action('telegram/token', { token }, 'Bot do Telegram funcionando')) { el.disabled = false; return; }
  delete S.num[TOKEN];
  render();
}
async function askCode(person, el) {
  travar(el);
  try {
    const code = await api.post('telegram/link', { person });
    S.telegramCode = { ...code, until: Date.now() + code.seconds * 1000 };
    setTimeout(render, code.seconds * 1000 + 200);  // venceu: a tela diz
  } catch (err) { toast(err.message); }
  el.disabled = false;
  render();
}

/** O toque num botão deste cartão; false: não é daqui. */
export async function clickTelegram(actionName, el) {
  if (actionName === 'telegram-toggle') { const on = el.classList.contains('on'); await action('config', { telegram_on: !on }, `Telegram ${on ? 'desligado' : 'ligado'}`); return true; }
  if (actionName === 'telegram-save') { await saveToken(el); return true; }
  if (actionName === 'telegram-link') { await askCode(el.dataset.v, el); return true; }
  if (actionName === 'telegram-close') { S.telegramCode = null; render(); return true; }
  if (actionName === 'telegram-unlink') { await action('telegram/unlink', { person: el.dataset.v }, `${S.e.telegram.people.find(p => p.id === el.dataset.v).name} não conversa mais pelo Telegram`); return true; }
  if (actionName !== FORGET) return false;
  S.confirma = ''; S.telegramCode = null;
  await action('telegram/forget', {}, 'Token do Telegram apagado');
  return true;
}
