/* Os blocos de uma lista: ordenar, agrupar e selecionar. */
import { S, statusN } from "../core/state.js";
import { closedList, plural } from "../helpers/format.js";
import { html, nothing, chunks } from "../shared/lit.js";
import { hdr } from "./header.js";
import { withSide, closedFold, stored, ic } from "./icons.js";
import { SORT_ORDERS, posterTit, groups, titleRow, ordOps, orderNow } from "./title-row.js";

function sortBlock(ts) {
  if (S.sel) return '';
  const { k, inv } = orderNow(ts), f = closedFold('odisseia-ordenar-fechado'), ops = ordOps(ts), how = SORT_ORDERS[k][inv ? 3 : 2];
  const name = x => SORT_ORDERS[x][0] || (S.tela === 'vistos' ? `${statusN((ts[0] || {}).tipo, 'visto')} em` : 'Adicionado');
  return html`<div class="agrupar ordenar${f ? ' fechado' : ''}"><button class="agrupar-l" id="ordenar-l" tabindex="-1" data-a="ordenar-dobra" aria-expanded="${!f}">${ic('ordenar', 'ic-s')}<span>Ordenar por</span>${f ? html`<span class="agrupar-val">· ${name(k)}, ${how.replace(' primeiro', '')}</span>` : ''}${ic('chev', 'ic-s seta')}</button>
      <div class="modo agrupar-seg${ops.length === 4 ? ' n2' : ''}" role="group" aria-labelledby="ordenar-l" ?hidden=${f}>${ops.map(x => html`<button class="${k === x ? 'on' : ''}" data-a="ordenar" data-v="${x}" aria-pressed="${k === x}" aria-label=${k === x ? `${name(x)}, ${how}. Inverter a ordem` : nothing} title=${k === x ? how[0].toUpperCase() + how.slice(1) : nothing}>${ic(k !== x ? SORT_ORDERS[x][1] : inv ? 'arrow-up' : 'arrow-down', 'ic-s')}<span>${name(x)}</span></button>`)}</div></div>`;
}
// O Abrir tudo e o Fechar tudo dos grupos do Agrupar por; com o Procurar, ao lado dele (o Buscar); sem, na linha da contagem, antes do Selecionar (o
// Concluídos); já com um grupo
export const FOLD_GROUPS = html`<button type="button" class="dobrar-tudo" data-cabecas=".card.gcard > .rot" data-escopo="#app" data-min="1" hidden></button>`;
// Sem o cartão de fora; cada grupo do Agrupar por é um cartão da tela (o ícone, quantos e a seta, que fecha; o aparelho lembra) e, com o Nenhum, um
// cartão só com o nome da lista. Em cima, a linha da contagem («7 filmes») com o Selecionar à direita
export function selList(ts, opts = {}) {
  const mode = stored('odisseia-modo') === 'lista' ? 'lista' : 'capas', sel = S.sel;
  if (sel) { const vis = new Set(ts.map(t => t.id)); for (const id of [...sel]) if (!vis.has(id)) sel.delete(id); }
  const side = sel && sel.size ? (S.e.titulos.find(t => sel.has(t.id)) || {}).tipo : '';
  const theyCan = ts.filter(t => t.tipo === (side || (ts[0] || {}).tipo));
  S.podem = theyCan.map(t => t.id);
  const n = sel ? sel.size : 0, allItems = n > 0 && n === theyCan.length, unit = opts.unidade || ['título', 'títulos'];
  const bar = sel ? html`<div class="ssum sel"><button class="fechar" data-a="sel-fim" aria-label="Cancelar seleção">${ic('x', 'ic-s')}</button><span class="sel-n">${n ? plural(n, 'selecionado', 'selecionados') : 'Selecionar'}</span>
        <button class="btn fino" data-a="sel-todos">${ic('list-checks', 'ic-s')}${allItems ? 'Nenhum' : 'Todos'}</button></div>`
    : html`<div class="ssum"><span class="ssum-n">${plural(ts.length, unit[0], unit[1])}</span><button class="btn fino" data-a="sel-comecar">${ic('list-checks', 'ic-s')}Selecionar</button></div>`;
  const ag = stored('odisseia-agrupar') || '';
  const o = { mais1: opts.mais1, sits: opts.sits, sel, lado: side, curta: mode === 'lista', catToque: true, comSit: opts.comSit, comData: opts.comData, semTipo: opts.semTipo, porCat: ag === 'categoria' };
  const ul = l => mode === 'capas' && withSide() ? html`<ul class="cartazes">${l.map(t => posterTit(t, o))}</ul>` : html`<ul class="titulos${mode === 'lista' ? ' curtas' : ''}">${l.map(t => titleRow(t, o))}</ul>`;
  const gs = ag ? groups(ts, ag) : [{ k: 'todos', c: null, nome: opts.nome || 'Títulos', ts }], F = closedList();
  // Quantos, à direita do nome do grupo; num grupo só, a linha de cima já diz. data-resultados: a seta para baixo no Procurar vai para a lista (o
  // keyboard-keys.js)
  return html`<div class="lista-g" id="${opts.id}" data-resultados>${bar}${gs.map((g, i) => {
    const k = 'grupo:' + (ag || 'nenhum') + ':' + g.k;
    const labelText = hdr(ag === 'genero' ? 'texto' : ag ? 'tag' : opts.icone || 'list', g.nome, k, gs.length > 1 ? html`<span class="cont">${plural(g.ts.length, unit[0], unit[1])}</span>` : '', { cor: g.c && g.c.cor });
    return html`<section class="card gcard${F.has(k) ? ' fechada' : ''}" id="grupo-${i}">${labelText}${ul(g.ts)}</section>`;
  })}${sel ? html`<div class="selbar dois"><button class="btn perigo" data-a="sel-apagar" ?disabled=${!n}>${ic('trash', 'ic-s')}Apagar</button><button class="btn pri" data-a="sel-alterar" ?disabled=${!n}>${ic('pencil', 'ic-s')}${n ? 'Alterar ' + plural(n, 'título', 'títulos') : 'Alterar'}</button></div>` : ''}</div>`;
}
// O Capas e o Lista numa linha do cartão do alto, embaixo do Agrupar por e como ele (fecha e abre; fechado, o escolhido ao lado, em cinza)
const VIEW = [['capas', 'Capas', 'image'], ['lista', 'Lista', 'list']];
function viewAsBlock() {
  if (S.sel) return '';
  const mode = stored('odisseia-modo') === 'lista' ? 'lista' : 'capas', vf = closedFold('odisseia-ver-fechado');
  return html`<div class="agrupar vercomo${vf ? ' fechado' : ''}"><button class="agrupar-l" id="vercomo-l" tabindex="-1" data-a="vercomo-dobra" aria-expanded="${!vf}">${ic('layout-grid', 'ic-s')}<span>Ver como</span>${vf ? html`<span class="agrupar-val">· ${VIEW.find(([k]) => k === mode)[1]}</span>` : ''}${ic('chev', 'ic-s seta')}</button>
      <div class="modo agrupar-seg n2" role="group" aria-labelledby="vercomo-l" ?hidden=${vf}>${VIEW.map(([k, name, i]) => html`<button class="${mode === k ? 'on' : ''}" data-a="modo" data-v="${k}" aria-pressed="${mode === k}">${ic(i, 'ic-s')}<span>${name}</span></button>`)}</div></div>`;
}
// O título fecha o bloco (fechado, o escolhido ao lado), as escolhas numa barra só, do mesmo tamanho, e cada grupo com o ícone, o nome,
// quantos e a seta. Fora do cartão da lista, logo embaixo do Filtros; o Nenhum por último: o Filtros e o Agrupar por, com o que eles
// mostram abertos, num cartão só (`.alto-card`), embaixo da busca
const AG = [['categoria', 'Categoria', 'tag'], ['genero', 'Gênero', 'texto'], ['', 'Nenhum', 'list']];
function groupBlock() {
  if (S.sel) return '';
  const ag = stored('odisseia-agrupar') || '', agF = closedFold('odisseia-agrupar-fechado');
  return html`<div class="agrupar${agF ? ' fechado' : ''}"><button class="agrupar-l" id="agrupar-l" tabindex="-1" data-a="agrupar-dobra" aria-expanded="${!agF}">${ic('layers', 'ic-s')}<span>Agrupar por</span>${agF ? html`<span class="agrupar-val">· ${(AG.find(([k]) => k === ag) || AG[2])[1]}</span>` : ''}${ic('chev', 'ic-s seta')}</button>
      <div class="modo agrupar-seg" role="group" aria-labelledby="agrupar-l" ?hidden=${agF}>${AG.map(([k, n, i]) => html`<button class="${ag === k ? 'on' : ''}" data-a="agrupar" data-v="${k}" aria-pressed="${ag === k}">${ic(i, 'ic-s')}<span>${n}</span></button>`)}</div></div>`;
}
// Cada um na sua linha, em qualquer largura; na 0.74.0 os dois dividiam a linha no computador
export const rowsTop = ts => chunks([groupBlock(), sortBlock(ts), viewAsBlock()]);
/* A barra das abas rola com o dedo; quando não cabem todas, a borda daquele lado apaga com uma seta (o markAllTabs diz onde há mais), e a aba
   escolhida fica sempre inteira à vista */
export const tabBar = (buttons, cls = '', name = '') => html`<div class="abas-wrap${cls ? ' ' + cls : ''}"><div class="abas" role="tablist" aria-label=${name || nothing}>${buttons}</div><span class="abas-fim esq" aria-hidden="true">${ic('back', 'ic-s')}</span><span class="abas-fim dir" aria-hidden="true">${ic('chev', 'ic-s')}</span></div>`;
