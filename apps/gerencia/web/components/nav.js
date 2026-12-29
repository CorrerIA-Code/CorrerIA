/* A barra lateral e a de baixo. */
import { $, DEMO, VERSAO } from "../core/constants.js";
import { render } from "../core/render.js";
import { dobraLado } from "../core/shared-html.js";
import { S, salvarUI } from "../core/state.js";
import { brlLado, corOk } from "../helpers/format.js";
import { bancoDe, corDaPessoa, dono, pessoas, valorHoje } from "../helpers/investments-math.js";
import { falaAgora, numeroAgora, seloAgora, setNUMERO } from "../screens/home.js";
import { attrs, desenhar, html, juntar, nothing, pedacos } from "../shared/lit.js";
import { CURTO, vestirLado } from "../shared/side-menu.js";
import { ic } from "./date-field.js";
import { iconeApp } from "./header.js";
import { maisTela } from "./search.js";

/* ------------------------------------------------------------------ render */
const ABAS = [
  ['inicio', 'Agora', 'clock'], ['caixa', 'Caixa', 'fluxo'], ['add', 'Adicionar', 'plus'],
  ['investimentos', 'Invest', 'wallet'], ['mais', 'Mais', 'dots'],
];
// O laranja do alto e o + da barra dizem sempre Adicionar, com a ação de cada tela (o case 'novo'); como o botaoAdicionar do CorrerIA, quando o
// toque cria uma coisa só, o aria-label diz «Adicionar: <a coisa>» e o title, a coisa; quando abre a escolha (Agora, Mais e as outras telas), os
// dois «Adicionar»
function coisaNova() {
  const t = S.ui.tab === 'mais' && S.ui.maisTela;
  if (t) return { bancos: 'Novo banco', caixa: 'Novo fixo', financia: 'Novo financiamento', reembolsos: 'Nova despesa', categorias: 'Nova categoria' }[t] || '';  // Nos Benefícios, a escolha
  if (S.ui.tab === 'investimentos') return 'Novo investimento';
  if (S.ui.tab === 'caixa') return S.ui.cxFiltro === 'entradas' ? 'Novo recebimento' : 'Nova despesa';
  return '';
}
export function attrsAdicionar() {
  const c = coisaNova();
  return c ? { 'aria-label': `Adicionar: ${c.toLowerCase()}`, title: c } : { 'aria-label': 'Adicionar', title: 'Adicionar' };
}
export function pintarNav() {
  setNUMERO(numeroAgora());
  desenhar(pedacos(ABAS.map(([k, n, i]) => k === 'add'
    ? html`<button class="add" data-a="novo" ${attrs(attrsAdicionar())}><span class="pill">${ic('plus')}</span></button>`
    : html`<button class="${S.ui.tab === k ? 'on' : ''}" data-a="tab" data-v="${k}" aria-current=${S.ui.tab === k ? 'page' : nothing} ${attrs(k === 'inicio' ? falaAgora() : null)}>${ic(i)}${n}${k === 'inicio' ? seloAgora() : ''}</button>`)), $('#nav .in'));
}

// Computador (1000 px ou mais): barra lateral no lugar das abas de baixo, como no ResolvIA, no CronologIA e no InventarIA.
// Seções, Buscar (tecla /), os bancos e as pessoas com dinheiro aqui; cada um abre a Carteira já filtrada.
export function irBuscar() {
  // como o Buscar dos outros apps: procura em todos os investimentos
  Object.assign(S.ui, { tab: 'investimentos', filtro: 'todos', pessoa: null, banco: null });
  salvarUI(); render(); window.scrollTo(0, 0);
  const q = $('#q'); if (q) q.focus();
}
vestirLado();
export function pintarLado() {
  let el = $('#lado');
  if (!el) { el = document.createElement('aside'); el.id = 'lado'; el.setAttribute('aria-label', 'Menu'); document.body.prepend(el); }
  const d = S.d, u = S.ui, tab = u.tab;
  // com um banco ou uma pessoa aberta, só ele fica marcado (como a lista aberta no ResolvIA)
  const naCarteira = tab === 'investimentos';
  const itemAberto = naCarteira && ((u.banco && u.filtro === 'todos') || (u.filtro === 'terc' && u.pessoa && !u.banco));
  // O data-caminho do abanova.js
  const noRel = tab === 'mais' && (maisTela() === 'relatorio' || maisTela() === 'graficos');
  const link = (k, n, i) => html`<button class="side-link" data-a="tab" data-v="${k}" data-caminho="/${k === 'inicio' ? 'agora' : k}" aria-current=${tab === k && !(k === 'investimentos' && itemAberto) && !(k === 'mais' && noRel) ? 'page' : nothing} ${attrs(k === 'inicio' ? falaAgora() : null)} title=${CURTO ? n : nothing}>${ic(i)}<span>${n}</span>${k === 'inicio' ? seloAgora() : ''}</button>`;
  let h = juntar(html`<div class="side-alto"><button type="button" class="side-brand marca" data-a="tab" data-v="inicio" tabindex="-1" aria-label="GerencIA: ir para o Agora" title="Agora">${iconeApp()}${CURTO ? '' : html`Gerenc<span>IA</span>`}</button>${dobraLado()}</div><nav class="side-nav" aria-label="Seções">
    ${link('inicio', 'Agora', 'clock')}
    ${/* Sem o Buscar; a tecla / continua */ ''}
    ${/* Sem o número das atrasadas */ ''}    ${link('caixa', 'Caixa', 'fluxo')}
    ${link('investimentos', 'Investimentos', 'wallet')}
    ${ ''}<button class="side-link" data-a="mais-tela" data-v="graficos" data-caminho="/graficos" aria-current=${maisTela() === 'graficos' ? 'page' : nothing} title=${CURTO ? 'Gráficos' : nothing}>${ic('chart-column')}<span>Gráficos</span></button>
    <button class="side-link" data-a="mais-tela" data-v="relatorio" data-caminho="/relatorio" aria-current=${maisTela() === 'relatorio' ? 'page' : nothing} title=${CURTO ? 'Relatório' : nothing}>${ic('clipboard-list')}<span>Relatório</span></button>
    ${/* O Relatório de oportunidades e benefícios é uma aba do Relatório (sem a linha Oportunidades) */ ''}
    ${link('mais', 'Mais', 'dots')}</nav>`);
  const pb = new Map();
  for (const i of d.investimentos) pb.set(i.banco || '', (pb.get(i.banco || '') || 0) + valorHoje(i));
  const bancos = [...pb].sort((a, b) => b[1] - a[1]);
  if (bancos.length) {
    h = juntar(h, html`<div class="side-h"><span>Bancos</span><small>${bancos.length}</small></div><div class="side-lista">${bancos.map(([id, v]) => {
      const b = bancoDe(id), on = naCarteira && u.banco === (id || '-') && u.filtro === 'todos';
      return html`<button class="side-item" data-a="lado-banco" data-v="${id || '-'}" data-caminho="/banco/${encodeURIComponent(id || '-')}" aria-current=${on ? 'page' : nothing}><span class="side-tile" style="--c:${corOk(b?.cor) || 'var(--c0)'}">${(b?.nome || '?').slice(0, 1).toUpperCase()}</span><span class="sl-nome">${b?.nome || 'Sem banco'}</span><span class="sl-num">${brlLado(v)}</span></button>`;
    })}</div>`);
  }
  const ps = pessoas();
  if (ps.length) {
    h = juntar(h, html`<div class="side-h"><span>De terceiros</span><small>${ps.length}</small></div><div class="side-lista">${ps.map(p => {
      const v = d.investimentos.filter(i => i.titular === 'terceiros' && dono(i) === p).reduce((s2, i) => s2 + valorHoje(i), 0);
      const on = naCarteira && u.filtro === 'terc' && u.pessoa === p && !u.banco;
      return html`<button class="side-item" data-a="pessoa" data-v="${p}" data-caminho="/pessoa/${encodeURIComponent(p)}" aria-current=${on ? 'page' : nothing}><span class="side-tile${corDaPessoa(p) ? '' : ' terc'}" style=${corDaPessoa(p) ? `--c:${corDaPessoa(p)}` : nothing}>${p.slice(0, 1).toUpperCase()}</span><span class="sl-nome">${p}</span><span class="sl-num">${brlLado(v)}</span></button>`;
    })}</div>`);
  }
  h = juntar(h, html`<apps-do-site></apps-do-site><p class="side-foot">GerencIA ${VERSAO}${DEMO ? ' · prévia' : ''}</p>`);
  desenhar(h, el);
}
