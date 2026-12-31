/* Configurações › Integrações: os serviços grátis de fora, cada um desligado de início. */
import { action } from "../api/server.js";
import { $, ic } from "../components/icons.js";
import { quotaRange } from "../components/quota.js";
import { site } from "../shared/ai-usage.js";
import { S } from "../core/state.js";
import { hdr, label, ownerOnly, rowTitle } from "../core/theme.js";
import { noSite } from "../shared/house.js";
import { html, live, travar, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { clearTyped, typed } from "./settings-messages.js";

const SWITCHES = { air: ['air_on', 'Qualidade do ar', 'a'], tavily: ['tavily_on', 'Pesquisa pelo Tavily', 'a'] };  // a chave no config.json, o nome no aviso e o fim de «ligada»

function toggleRow(id, on, icon, name, hint) {
  return html`<div class="line-sw"><div>${rowTitle(icon, name)}<span>${hint}</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="service-toggle" data-v="${id}" role="switch" aria-checked="${on}" aria-label="${name}"></button></div>`;
}

const LEVEL_CLASS = { good: '', moderate: '', sensitive: ' manual' };  // os outros são os ruins
export const airText = air => `${air.palavra} · ${air.indice}`;
export const isAirBad = air => !['good', 'moderate'].includes(air.nivel);

export function airCard(e) {
  const A = e.air || {}, air = A.agora;
  const place = noSite() ? 'Diga onde fica a casa em Administrar o site › Lugares e tempo.' : 'No Home Assistant, ponha o endereço em Configurações › Sistema › Geral.';
  const status = !A.on ? '' : air ? html`<div class="status${LEVEL_CLASS[air.nivel] ?? ' error'}"><span><b>${airText(air)}</b>${air.evitar ? ` · ${air.evitar}` : ''}</span></div>`
    : html`<div class="status manual"><span>${A.erro ? `${A.erro}${/onde fica/.test(A.erro) ? ` ${place}` : ''}` : 'Buscando a qualidade do ar…'}</span></div>`;
  return html`<section class="card" id="air">${hdr('wind', 'Qualidade do ar')}
      ${toggleRow('air', !!A.on, 'wind', 'Mostrar a qualidade do ar', 'Junto da previsão do tempo, com o que evitar quando o ar está ruim.')}
      ${status}
      ${A.on ? html`<p class="tip-text">Dados da ${site('https://open-meteo.com/en/docs/air-quality-api', 'Open-Meteo')} e do ${site('https://atmosphere.copernicus.eu/', 'CAMS')}.</p>` : ''}</section>`;
}

// Os serviços com chave: o nome no cartão e nos avisos, o ícone, para que serve e os passos com os links
const KEYS = {
  safe_browsing: {
    name: 'Google Safe Browsing', icon: 'shield',
    lead: 'O «É golpe?» confere cada link na lista de sites suspeitos do Google. A lista não é perfeita: pode faltar um site ruim ou aparecer um bom.',
    gone: 'Esta conferência está parada: o Google mudou o endereço dela. O resto do «É golpe?» continua funcionando.',
    steps: () => html`<li>No ${site('https://console.cloud.google.com/projectcreate', 'Google Cloud')}, crie um projeto ou escolha um que você já tem.</li>
        <li>Ative a ${site('https://console.cloud.google.com/apis/library/safebrowsing.googleapis.com', 'Safe Browsing API')} nele. É grátis e não pede cartão.</li>
        <li>Em ${site('https://console.cloud.google.com/apis/credentials', 'Credenciais')}, toque em <b>Criar credenciais › Chave de API</b>.</li>
        <li>Copie a chave, cole aqui e toque em <b>Salvar e testar</b>.</li>`,
  },
  tavily: {
    name: 'Tavily', icon: 'globe',
    lead: 'Pesquisa na internet para a Conversa, sem gastar a busca da IA. O plano grátis dá pesquisas todo mês.',
    steps: () => html`<li>Crie uma conta grátis em ${site('https://app.tavily.com/', 'app.tavily.com')}. Não pede cartão.</li>
        <li>Copie a chave, que começa com tvly-, cole aqui e toque em <b>Salvar e testar</b>.</li>`,
  },
};

/** O cartão de um serviço com chave. extra: o que entra embaixo do estado, com a chave. */
export function serviceKeyCard(e, id, extra = '') {
  const X = KEYS[id], { key = '', stopped } = (e.services || {})[id] || {}, steps = html`<div class="yt-learn-more"><ol>${X.steps()}</ol></div>`;
  return html`<section class="card" id="service-${id}">${hdr(X.icon, X.name)}<p class="lead">${X.lead}</p>
      ${key && stopped ? html`<div class="status error" id="stopped-${id}"><span>${X.gone}</span></div>` : key ? html`<div class="status">Chave ${key} · funcionando</div>${extra}` : ''}
      ${ownerOnly(html`<div class="form-field">${label('f-key-' + id, 'key', 'Chave da API')}
        <input id="f-key-${id}" class="inp" type="password" data-escrito autocomplete="off" spellcheck="false" placeholder="${key ? `${key} · cole outra para trocar` : 'Cole aqui'}" .value=${valorVivo(typed('f-key-' + id, ''))}></div>
      ${key ? html`<details class="usage-last ch-how-to" data-v="${id}" ?open=${live(!!((S.chComo || {})[id]))}><summary>${ic('chev', 'ic-s')}${ic('key', 'ic-s')}Como criar outra chave</summary>${steps}</details>` : steps}
      <div class="data-actions${key ? ' two-cols' : ''}">${key ? html`<button class="btn risk" data-a="service-key-delete" data-v="${id}">${ic('trash', 'ic-s')}Apagar</button>` : ''}<button class="btn pri" data-a="service-key-save" data-v="${id}">${ic('check', 'ic-s')}Salvar e testar</button></div>`)}</section>`;
}

/** O Tavily: com a chave, a pessoa liga e desliga, vê os créditos do mês e o que acontece quando eles acabam. */
export function tavilyCard(e) {
  const T = e.tavily;
  return serviceKeyCard(e, 'tavily', !T ? '' : html`${toggleRow('tavily', T.on, 'globe', 'Pesquisar pelo Tavily', 'Quando os créditos do mês acabam, a IA de sempre pesquisa.')}
      ${T.on && T.cota ? quotaRange('Usado neste mês', T.cota.usadas, T.cota.limite, 'créditos', T.acabou) : T.on && T.acabou ? html`<div class="status error">Os créditos do mês acabaram.</div>` : ''}
      ${T.on && T.erro ? html`<div class="status manual">${T.erro}</div>` : ''}`);
}

async function saveKey(id, el) {
  const { name } = KEYS[id], key = (($('#f-key-' + id) || {}).value || '').trim();
  if (!key) { toast(`Cole a chave do ${name}.`); return; }
  travar(el);
  if (await action('services/key', { service: id, key }, `Chave do ${name} funcionando`)) clearTyped('f-key-' + id); else el.disabled = false;
}

/** O toque num botão destes cartões; false: não é daqui. */
export async function clickServices(actionName, el) {
  if (actionName === 'service-key-save') { await saveKey(el.dataset.v, el); return true; }
  if (actionName === 'service-key-delete') { await action('services/key', { service: el.dataset.v, key: '' }, `Chave do ${KEYS[el.dataset.v].name} apagada`); return true; }
  if (actionName !== 'service-toggle') return false;
  const [key, name, ending] = SWITCHES[el.dataset.v], on = el.classList.contains('on');
  if (S.e) await action('config', { [key]: !on }, `${name} ${on ? 'desligad' : 'ligad'}${ending}`);
  return true;
}
