/* A dobra Mais opções de um cartão, fechada: o que quase ninguém precisa mudar, com o valor de início já escolhido. Fica aberta enquanto a pessoa mexe
   (o S.leuAberto, do events.js). */
import { S } from "../core/state.js";
import { rowTitle } from "../core/theme.js";
import { weatherChoice } from "../screens/settings-messages.js";
import { html, live } from "../shared/lit.js";
import { ic } from "./icons.js";

export const moreOptions = (id, body) => html`<details class="usage-last was-read more-options" data-v="mais-${id}" ?open=${live(!!(S.leuAberto || {})['mais-' + id])}><summary>${ic('chev', 'ic-s')}${ic('sliders-horizontal', 'ic-s')}Mais opções</summary>${body}</details>`;
/** Um número da casa (services/number_options.py), com o título e uma frase embaixo. */
export const numberField = (key, icon, title, hint = '') => html`<div class="form-field" id="number-${key}">${rowTitle(icon, title)}${weatherChoice(key)}${hint ? html`<span class="tip-text">${hint}</span>` : ''}</div>`;

const CARES = [['rapido', 'Rápido', 'zap'], ['medio', 'Médio', 'gauge'], ['caprichado', 'Caprichado', 'sparkles']];
/** Integrações › IA: o quanto ela pensa e o quanto lembra. */
export function aiMore(e) {
  const c = e.config || {}, now = e.capricho || 'medio', phone = [c.whatsapp && 'WhatsApp', (e.telegram || {}).on && 'Telegram'].filter(Boolean).join(' e no ');
  return moreOptions('ia', html`<div class="form-field" id="ai-care">${rowTitle('gauge', 'Capricho da resposta')}
      <div class="chips-time" role="radiogroup" aria-label="Capricho da resposta">${CARES.map(([k, name, icon]) => html`<button role="radio" aria-checked="${k === now}" class="chip${k === now ? ' on' : ''}" data-a="ia-capricho" data-v="${k}">${ic(icon, 'ic-s')}${name}</button>`)}</div>
      <span class="tip-text">Quanto mais capricho, mais a IA pensa: a resposta demora e gasta mais. Na IA do Home Assistant, quem decide é ela.</span></div>
    ${numberField('conversa_mensagens', 'conversas', 'Quantas mensagens a IA lembra', 'As últimas desta conversa vão junto com cada pergunta. Mais mensagens gastam mais.')}
    ${phone ? numberField('conversa_horas', 'clock', `No ${phone}, a conversa recomeça depois de`) : ''}`);
}
