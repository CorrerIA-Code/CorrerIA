/* O telefone e o horário como aparecem na loja e no Roteiro: Ligar, WhatsApp, e quem fecha logo. A janela que corrige os dois é a screens/store-contact.js. */
import { FAIR, G, nameOfStoreId } from "../core/state.js";
import { CLOSING_SOON, holidayOn, hourTxt } from "../helpers/opening-hours.js";
import { callLink, chatLink, contactOf, openNow } from "../helpers/store-contact.js";
import * as icons from "../shared/icon-set.js";
import { chunks, html } from "../shared/lit.js";
import { drawIcon } from "./icons.js";

// na linha da loja, ao lado do Mapa
export function phoneChips(id, name, row){
  var c = contactOf(id, row), zap = chatLink(c), n = c.fone || c.zap;
  return chunks([n ? html`<a class="src map-a" href="${callLink(n)}" aria-label="${'Ligar para ' + name}">${drawIcon(icons.PHONE)}${n}</a>` : '',
    zap ? html`<a class="src map-a" href="${zap}" target="_blank" rel="noopener" aria-label="${'Abrir a conversa com ' + name + ' no WhatsApp'}">${drawIcon(icons.MESSAGE_CIRCLE)}WhatsApp</a>` : '']);
}
export function contactButton(id, name, row){
  var c = contactOf(id, row), has = c.fone || Object.keys(c.horas).length;
  return html`<button type="button" class="ghost big ic-btn store-btn" data-contact="${id}" data-name="${name}" aria-label="${'Telefone e horário de ' + name}">${drawIcon(icons.PHONE)}${has ? 'Telefone e horário' : 'Pôr telefone e horário'}</button>`;
}
/* Ligar e Pedir pelo WhatsApp: message é o pedido já escrito, e quem aperta o enviar é a pessoa */
export function callButtons(id, message, beside){
  var c = contactOf(id), n = c.fone || c.zap, zap = chatLink(c, message);
  return chunks([n ? html`<a class="ghost big" href="${callLink(n)}" aria-label="${'Ligar para ' + nameOfStoreId(id)}">${drawIcon(icons.PHONE)}<span>Ligar</span></a>` : '', beside || '',
    zap ? html`<a class="ghost big" href="${zap}" target="_blank" rel="noopener" aria-label="${'Pedir pelo WhatsApp em ' + nameOfStoreId(id)}">${drawIcon(icons.MESSAGE_CIRCLE)}<span>Pedir pelo WhatsApp</span></a>` : '']);
}
function untilTxt(m){ return m < 60 ? (m === 1 ? '1 minuto' : m + ' minutos') : Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + m % 60 + ' min' : ''); }
// nas Ações do item: quem tem pressa quer a loja mais perto, e não a mais barata
export function needTodayButton(it){ return it.setor === FAIR ? '' : html`<button type="button" class="ghost big ic-btn" data-need-today="${it.produto}">${drawIcon(icons.ZAP)}Preciso hoje</button>`; }
/* No alto do Roteiro: a loja que fecha logo, a que está fechada e a véspera de feriado */
export function hoursNotice(ids){
  var now = new Date(), rows = [], at = ids.map(function(id){ return {nome:G[id].nome, st:openNow(id, now)}; });
  var soon = at.filter(function(x){ return x.st.aberta && x.st.faltam !== null && x.st.faltam <= CLOSING_SOON; }).sort(function(a, b){ return a.st.faltam - b.st.faltam; });
  soon.forEach(function(x, i){ rows.push(x.nome + ' fecha em ' + untilTxt(x.st.faltam) + (i || ids.length < 2 ? '.' : ': comece por lá.')); });
  at.forEach(function(x){ if (x.st.aberta === false) rows.push(x.nome + ' está fechada agora' + (x.st.hora && !x.st.dias ? ': abre às ' + hourTxt(x.st.hora) : '') + '.'); });
  if (holidayOn(now)) rows.push('Hoje é feriado: ligue antes de sair.');
  else if (holidayOn(now, 1)) rows.push('Amanhã é feriado: ligue antes, se for deixar para amanhã.');
  return rows.length ? html`<div class="route-notice" id="route-hours"><div class="route-notice ra-line">${drawIcon(icons.CLOCK, 'ra-ic')}<span class="ra-t">${rows.join(' ')}</span></div></div>` : '';
}
