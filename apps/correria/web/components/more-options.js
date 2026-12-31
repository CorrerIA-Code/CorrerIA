/* A dobra Mais opções de um cartão, a mesma do shared/browser/number-field.js: o que quase ninguém precisa mudar, com o valor de início já escolhido. */
import { rowTitle } from "../core/theme.js";
import { numberLook } from "../screens/settings-data.js";
import { weatherChoice } from "../screens/settings-messages.js";
import { html } from "../shared/lit.js";
import { moreOptions as sharedFold } from "../shared/number-field.js";
import { ic } from "./icons.js";

let fold;
export const moreOptions = (id, body) => (fold ||= sharedFold({ html, look: numberLook }))(id, () => body);
/** Um número da casa (services/number_options.py), com o título e uma frase embaixo. */
export const numberField = (key, icon, title, hint = '') => html`<div class="form-field" id="number-${key}">${rowTitle(icon, title)}${weatherChoice(key)}${hint ? html`<span class="tip-text">${hint}</span>` : ''}</div>`;

const CARES = [['rapido', 'Rápido', 'zap'], ['medio', 'Médio', 'gauge'], ['caprichado', 'Caprichado', 'sparkles']];
/** Integrações › IA: o quanto ela pensa e o quanto lembra. */
export function aiMore(e, wait) {
  const c = e.config || {}, now = e.capricho || 'medio', phone = [c.whatsapp && 'WhatsApp', (e.telegram || {}).on && 'Telegram'].filter(Boolean).join(' e no ');
  return moreOptions('ia', html`<div class="form-field" id="ai-care">${rowTitle('gauge', 'Capricho da resposta')}
      <div class="chips-time" role="radiogroup" aria-label="Capricho da resposta">${CARES.map(([k, name, icon]) => html`<button role="radio" aria-checked="${k === now}" class="chip${k === now ? ' on' : ''}" data-a="ia-capricho" data-v="${k}">${ic(icon, 'ic-s')}${name}</button>`)}</div>
      <span class="tip-text">Quanto mais capricho, mais a IA pensa: a resposta demora e gasta mais. Na IA do Home Assistant, quem decide é ela.</span></div>
    ${numberField('conversa_mensagens', 'conversas', 'Quantas mensagens a IA lembra', 'As últimas desta conversa vão junto com cada pergunta. Mais mensagens gastam mais.')}
    ${phone ? numberField('conversa_horas', 'clock', `No ${phone}, a conversa recomeça depois de`) : ''}
    ${wait}`);
}
