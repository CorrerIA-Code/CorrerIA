/* O campo de busca e a busca dentro das Configurações. */
import { nadaAchado } from "../api/server.js";
import { rgbHex } from "../core/constants.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { corDoApp } from "../core/theme.js";
import { buscaNasLinhas } from "../screens/more.js";
import { finOn } from "../screens/purchase-simulator.js";
import { reembOn } from "../screens/refunds.js";
import { html, live, valorVivo } from "../shared/lit.js";
import { PALETA } from "../shared/palette.js";
import { ic } from "./date-field.js";
import { mosaicoG } from "./drag-row.js";

/* ------------------------------------------------------------------ Mais: um menu, como no InventarIA */
// Mais abre um menu: cada função tem a sua linha e a sua tela (Bancos, Caixa, Invest), o Relatório de patrimônio abre
// direto, depois Configurações, com as abas Integrações, Dados, Aparência e Opções, e Sobre por último.
// A tela aberta fica em S.ui.maisTela ('' é o menu); a aba de Configurações, em S.ui.maisAba.
export const MAIS_TELAS = { bancos: 'Bancos', caixa: 'Fixos', financia: 'Financiamentos', reembolsos: 'Reembolsos', categorias: 'Categorias', invest: 'Índices e oportunidades', beneficios: 'Benefícios', graficos: 'Gráficos', relatorio: 'Relatório', config: 'Configurações', sobre: 'Sobre' };
export const CONFIG_ABAS = [
  ['integracoes', 'Integrações', 'blocks'], ['dados', 'Dados', 'archive'], ['aparencia', 'Aparência', 'palette'], ['opcoes', 'Opções', 'toggle-right'],
];
export const maisTela = () => S.ui.tab === 'mais' && Object.keys(MAIS_TELAS).includes(S.ui.maisTela) && (S.ui.maisTela !== 'financia' || finOn()) && (S.ui.maisTela !== 'reembolsos' || reembOn()) ? S.ui.maisTela : '';
export const maisAba = () => CONFIG_ABAS.some(([k]) => k === S.ui.maisAba) ? S.ui.maisAba : 'integracoes';
export const iaOn = () => S.d.ajustes.ia !== false;
// cabeçalho de seção: o ícone num quadradinho no tom da cor do app e o título grande
// the header of a card: an icon tile (like the CronologIA and the ResolvIA), the title and, on the right, a number
export const rotIc = (icone, tom = '') => html`<span class="rot-ic ${tom}" aria-hidden="true">${ic(icone)}</span>`;
export const maisCab = (icone, titulo, aside = '', extra = '') => html`<div class="mais-head"><span class="mais-ic" aria-hidden="true">${ic(icone)}</span>${aside ? html`<div class="mais-t"><h2>${titulo}</h2><b class="mais-aside">${aside}</b></div>` : html`<h2>${titulo}</h2>`}${extra}</div>`;
// O Abrir tudo do que está dentro de um cartão vai no título dele, à direita, antes da seta
export const dobrarRot = (cabecas, escopo) => html`<button type="button" class="dobrar-tudo dt-rot" data-cabecas="${cabecas}" data-escopo="${escopo}" data-min="1" hidden></button>`;
export const maisLead = t => html`<p class="painel-lead">${t}</p>`;
export const chave = (k, on, rotulo, acao = 'ajuste', fora = false) => html`<button class="sw${on ? ' on' : ''}" data-a="${acao}" data-k="${k}" role="switch" aria-checked="${on}" aria-label="${rotulo}" ?disabled=${fora}></button>`;
export const DESLIGADAS_PADRAO = new Set(['dividir', 'reembolsos', 'financia', 'dicas_aviso', 'email', 'compras', 'openfinance', 'email_aviso', 'correria', 'op_aviso', 'hora_on', 'en_aviso', 'ben_auto', 'hora_aviso', 'conta_aviso', 'inv_aviso']);
// toda linha com título tem um ícone pequeno antes dele
const ICONE_LINHA = { 'ias-guardar': 'lock', 'iac-futuras': 'card', ia: 'ia', email: 'mail', compras: 'card', openfinance: 'bank', 'lf-ir': 'receipt', op_aviso: 'send', en_aviso: 'send', sensores: 'activity', fundos: 'layers', cor_dia: 'calendar', dicas: 'percent',
  prever_dia: 'fluxo', dividir: 'users', financia: 'hand-coins', reembolsos: 'banknote-down', 'lf-racha': 'users', 'lf-reemb': 'banknote-down', 'lf-gratis': 'hourglass', corrigir: 'refresh', dicas_auto: 'clock', dicas_aviso: 'send', email_aviso: 'send', conta_aviso: 'send', inv_aviso: 'send', oportunidades: 'target', bens: 'sofa', correria: 'zap', integracao: 'calendar-days', hora_on: 'clock', ben_auto: 'ia', hora_aviso: 'send', backup_auto: 'calendar-clock' };
export const tituloLinha = (icone, titulo) => html`<b>${ic(icone, 'ic-s')}${titulo}</b>`;
// O título de um campo é um só em toda tela; o tituloLinha, claro e forte, é o nome de uma linha com a chave. Com o id, é o <label> do campo
export const rotuloCampo = (icone, titulo, id) => id ? html`<label for="${id}">${ic(icone, 'ic-s')}${titulo}</label>` : html`<div class="lbl">${ic(icone, 'ic-s')}${titulo}</div>`;
export const linhaChave = (k, on, titulo, texto, acao, fora) => html`<div class="linha-sw"><div>${tituloLinha(ICONE_LINHA[k] || 'toggle-right', titulo)}<span>${texto}</span></div>${chave(k, on, titulo, acao, fora)}</div>`;
const TAG_SW = 'M8 0h20a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8L0 13V7z', FURO_SW = 'M9.7 10a2.7 2.7 0 1 0-5.4 0a2.7 2.7 0 1 0 5.4 0z';
// A escolha de uma cor é uma só (a do app, na Aparência, a da categoria e a do banco): as 12 etiquetas com o nome embaixo, a escolhida com
// o contorno e o ✓
export const etiquetasCor = (atual, acao, rotulo) => html`<div class="tag-cores" role="radiogroup" aria-label="${rotulo}">${PALETA.map(({ nome: n, fill: hex }) =>
  html`<button type="button" class="tsw${atual === hex ? ' on' : ''}" role="radio" aria-checked="${atual === hex}" style="--a:${hex}" data-a="${acao}" data-v="${hex}">
    <svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${TAG_SW}"/><path class="sw-gap" d="${TAG_SW}"/><path class="sw-fill" d="${TAG_SW}${FURO_SW}"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg>
    <span>${n}</span></button>`)}</div>`;
// a etiqueta marcada: a da cor que vale agora (com a Cor do dia, a do dia)
export function corAppAtual() {
  const [r, g, b] = rgbHex(corDoApp().toUpperCase());
  let melhor = null, dist = 1e9;
  for (const { fill: hex } of PALETA) { const [r2, g2, b2] = rgbHex(hex); const dd = Math.abs(r - r2) + Math.abs(g - g2) + Math.abs(b - b2); if (dd < dist) { dist = dd; melhor = hex; } }
  return dist <= 24 ? melhor : null;
}

/* O campo fica sempre no alto e filtra enquanto se escreve, sem acento nem maiúscula; o X limpa. Nas Configurações, com algo escrito, os cartões de
   todas as abas. BUSCA: o que está escrito em cada busca (config, mem). */
export const BUSCA = {};
export const dobraTxt = t => String(t == null ? '' : t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
// As palavras em qualquer ordem («chave casa» acha «Chave da casa»), como nos outros apps; txt e q já sem acento nem maiúscula
export const temTudo = (txt, q) => q.split(' ').every(p => txt.includes(p));
export const temBusca = k => !!dobraTxt(BUSCA[k]);
// Lado, o que vai na mesma linha, à direita do campo. Dentro, só «Procurar»; o ph é o nome para o leitor de tela («Procurar na memória»)
export const campoBusca = (k, ph, lado = '') => {
  const campo = html`<div class="busca busca-rapida">${ic('search', 'ic-s')}<input type="search" data-ui="busca-${k}" data-busca="${k}" .value=${valorVivo(BUSCA[k] || '')} placeholder="Procurar" autocomplete="off" enterkeyhint="search" aria-label="${ph}"><kbd aria-hidden="true">/</kbd>
    <button class="icbtn mini" data-a="busca-x" data-v="${k}" aria-label="Limpar a busca" ?hidden=${live(!BUSCA[k])}>${ic('x', 'ic-s')}</button></div>`;
  return html`${lado ? html`<div class="busca-linha">${campo}${lado}</div>` : campo}
  <div class="vazio busca-nada" data-busca-nada="${k}" hidden>${nadaAchado({ 'data-a': 'busca-x', 'data-v': k })}</div>`;
};
// esconde o que não casa sem desenhar de novo (o teclado não fecha)
export function aplicarBuscas() {
  for (const inp of document.querySelectorAll('#app input[data-busca]')) {
    const k = inp.dataset.busca, q = dobraTxt(BUSCA[k]);
    const x = inp.parentNode.querySelector('[data-a="busca-x"]');
    if (x) x.hidden = !BUSCA[k];
    if (k.startsWith('mais-')) {
      const algum = buscaNasLinhas(q);
      const nada = document.querySelector(`#app [data-busca-nada="${k}"]`);
      if (nada) nada.hidden = !q || algum;
      continue;
    }
    const alvos = k === 'config' ? [...document.querySelectorAll('#app .mais-painel.abas > section.card, #app .mais-painel.config-tudo > section.card')]
      : k === 'mem' ? [...document.querySelectorAll('#memoria-ia .mem-lista > .senha-l')] : [];
    let algum = false;
    for (const a of alvos) { const ok = !q || temTudo(dobraTxt(a.textContent), q); a.hidden = !ok; if (ok) algum = true; }
    const nada = document.querySelector(`#app [data-busca-nada="${k}"]`);
    if (nada) nada.hidden = !q || algum;
  }
  if (maisTela() === 'config') mosaicoG();  // o cartão que a busca deixou sozinho, na largura toda
}
document.addEventListener('input', ev => {
  const inp = ev.target.closest && ev.target.closest('#app input[data-busca]');
  if (!inp) return;
  const k = inp.dataset.busca, antes = temBusca(k);
  BUSCA[k] = inp.value;
  // nas Configurações, o primeiro caractere (e o campo vazio de novo) troca a aba pelos cartões de todas
  if (k === 'config' && antes !== temBusca(k)) render(); else aplicarBuscas();
});
