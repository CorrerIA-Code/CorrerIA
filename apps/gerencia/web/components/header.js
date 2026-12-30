/* O alto das telas, o aviso (toast) e as peças pequenas. */
import { DEMO, DEFAULT_INDICES } from "../core/constants.js";
import { monthName } from "../helpers/cash-math.js";
import { S } from "../core/state.js";
import { fDataC, today, iso } from "../helpers/format.js";
import { owner } from "../helpers/investments-math.js";
import { chatButton } from "../screens/chat.js";
import { attrs, html, nothing, chunks } from "../shared/lit.js";
import { ic } from "./date-field.js";
import { addAttrs } from "./nav.js";
import { speakButton } from "./voice.js";

/* ------------------------------------------------------------------ peças */
export const TOAST = { icone: 'back', ms: 3200 };

// Cabeçalho no padrão EconomIA: marca com "IA" na cor do app, saudação e linha de situação.
export function syncInfo() {
  const I = S.d.indices;
  const q = I.atualizado_em ? new Date(I.atualizado_em) : null;
  const time = q ? q.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : '';
  if (I.erro) return ['error', 'Sem conexão com o Banco Central'];
  if (I.fonte === 'manual') return ['manual', 'Índices digitados à mão'];
  if (I.fonte === 'bcb' && q) return ['', iso(q) === iso(today()) ? `Índices do Banco Central de hoje, ${time}` : `Índices do Banco Central de ${fDataC(q)}`];
  // com Atualizar sozinho desligado, os do Banco Central não vêm: ficam os de partida
  return ['manual', DEMO ? `Exemplo com os índices de ${monthName(DEFAULT_INDICES.mes)}` : I.auto === false ? `Índices de ${I.mes ? monthName(I.mes) : 'partida'}` : 'Esperando os índices do Banco Central'];
}
// O ícone do app ao lado do nome (no alto e na barra lateral), na cor escolhida em Aparência, como no ResolvIA e no CronologIA:
// as duas plaquinhas "R$" do placar.
export const appIcon = () => html`<svg class="app-ic" viewBox="0 0 32 32" aria-hidden="true">
  <rect x="2" y="5" width="13.2" height="22" rx="3.2" fill="var(--accent)"/><rect x="16.8" y="5" width="13.2" height="22" rx="3.2" fill="var(--accent)"/>
  <rect x="2" y="5" width="28" height="11" rx="3.2" fill="#fff" fill-opacity=".16"/>
  <path d="M2 16h2.4M12.8 16h2.4M16.8 16h2.4M27.6 16h2.4" stroke="var(--bg)" stroke-width="1.6"/>
  <text x="8.6" y="23.2" text-anchor="middle" font-family="Barlow Condensed, Arial Narrow, sans-serif" font-weight="700" font-size="18.5" fill="var(--on-accent)">R</text>
  <text x="23.4" y="23.2" text-anchor="middle" font-family="Barlow Condensed, Arial Narrow, sans-serif" font-weight="700" font-size="18.5" fill="var(--on-accent)">$</text></svg>`;
// A linha embaixo do título só aparece sem conexão com o Banco Central status: [classe, texto] da linha embaixo do título (sem ele, a dos
// índices; false, sem a linha); volta: numa tela de Mais, o caminho de volta para o menu no alto ("‹ Mais"), como no InventarIA (padrão da
// família): o título de cada tela com o ícone (o da aba de baixo ou o da linha do Mais), como as seções
const SCREEN_ICON = { Agora: 'clock', Caixa: 'fluxo', Investimentos: 'trend', Mais: 'dots', Bancos: 'bank', Fixos: 'repeat', Financiamentos: 'hand-coins', Reembolsos: 'banknote-down', Categorias: 'tag', 'Índices e oportunidades': 'trend', 'Índices': 'trend', 'Benefícios': 'gift', 'Configurações': 'sliders', Sobre: 'info', 'Relatório': 'clipboard-list', 'Gráficos': 'chart-column' };
export function header(title, actions = '', status = null, back = false) {
  const [cls, txt] = status || syncInfo();
  return html`<header class="header"><div class="header-top"><p class="eyebrow"><button type="button" class="brand brand-mark" data-a="tab" data-v="inicio" tabindex="-1" aria-label="GerencIA: ir para o Agora" title="Agora">${appIcon()}Gerenc<span>IA</span></button>${S.usuario ? html`<span class="eb-sep"> · </span>Olá, ${S.usuario.split(' ')[0]}` : ''}</p>${chatButton()}${speakButton()}</div>
    ${back ? html`<button class="uplink${back === 'lateral' ? ' in-side' : ''}" data-a="mais-volta">${ic('chevL', 'ic-s')}Mais</button>` : ''}
    ${title || actions ? html`<div class="header-line"><h1>${SCREEN_ICON[title] ? html`<span class="more-ic" aria-hidden="true">${ic(SCREEN_ICON[title])}</span>` : ''}${title}</h1>${actions}</div>` : ''}${topActions(!!actions)}</header>
    ${status === null && cls === 'error' ? html`<p class="sync ${cls}"><span class="dot" aria-hidden="true"></span><span>${txt}</span></p>` : ''}`;
}

// No computador, as ações ficam no alto à direita, como no ResolvIA e no CronologIA: Conversar, Falar, esconder valores e Adicionar. O Ler com IA
// saiu daqui; fica no Adicionar (e o dos investimentos, na tela deles)
function topActions(withEye) {
  const eye = withEye
    ? html`<button class="mic-top eye-top" data-a="olho" aria-label="${S.oculto ? 'Mostrar' : 'Esconder'} valores" title="${S.oculto ? 'Mostrar' : 'Esconder'} valores">${ic(S.oculto ? 'eyeOff' : 'eye')}<span class="top-lbl">${S.oculto ? 'Mostrar' : 'Esconder'} valores</span></button>` : '';
  return html`<div class="top-acts">${chatButton()}${speakButton()}${eye}
    <button class="btn new-button" data-a="novo" ${attrs(addAttrs())}>${ic('plus', 'ic-s')}Adicionar</button></div>`;
}

// Placar de cotações com plaquinhas que viram (split-flap): o destaque principal do Início.
let LAST_SCOREBOARD = null;
export function scoreboard({ cab: hdr, data, valor: value, palavra: word, cols, texto: text, rotulo: label, aviso: notice }) {
  const chars = [...value];
  const sep = ch => ch === '.' || ch === ',';
  const nSep = chars.filter(sep).length;
  const n = (chars.length - nSep) + nSep * 0.32 + (word ? 0 : 0.9);
  const becomes = LAST_SCOREBOARD !== value;
  LAST_SCOREBOARD = value;
  let i = 0;
  const littleSigns = chunks(chars.map((ch, k) => sep(ch)
    ? html`<span class="flap point"><span>${ch}</span></span>`
    : html`<span class="flap${word && k >= chars.length - 2 ? ' accent-text' : ''}" style="--i:${i++}"><span>${ch}</span></span>`));
  return html`<section class="scoreboard${becomes ? ' turn-over' : ''}">
    <div class="scoreboard-header"><span class="led" aria-hidden="true"></span><span>${hdr}</span><span class="dt">${data}</span></div>
    <div class="scoreboard-num" style="--n:${n.toFixed(2)}" role="img" aria-label="${label || value}">${word ? '' : html`<span class="currency" aria-hidden="true">R$</span>`}${littleSigns}</div>
    ${text ? html`<p class="scoreboard-txt">${text}</p>`
      : html`<div class="scoreboard-cols">${cols.map(([k, v, ac]) => html`<div><span>${k}</span><b class=${ac ? ac === true ? 'accent-text' : ac : nothing}>${v}</b></div>`)}</div>${notice || ''}`}
  </section>`;
}

export function tagOwner(i) {
  return i.titular === 'terceiros'
    ? html`<span class="tag third">${ic('users')}De ${owner(i)}</span>`
    : html`<span class="tag mine">${ic('user')}Meu</span>`;
}

export function whenDue(days) {
  if (days < 0) return 'venceu';
  if (days === 0) return 'hoje';
  if (days === 1) return 'amanhã';
  return `em ${days} dias`;
}
