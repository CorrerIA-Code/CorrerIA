/* Os blocos de uma lista: ordenar, agrupar e selecionar. */
import { S, sitN } from "../core/state.js";
import { estiloCor } from "../core/theme.js";
import { fechadas, plural } from "../helpers/format.js";
import { cab } from "./header.js";
import { dobraFechada, esc, guardada, ic } from "./icons.js";
import { comLado } from "./nav.js";
import { ORDENS, cartazTit, grupos, linhaTit, ordOps, ordemAgora } from "./title-row.js";

function ordenarBloco(ts) {
  if (S.sel) return '';
  const { k, inv } = ordemAgora(ts), f = dobraFechada('odisseia-ordenar-fechado'), ops = ordOps(ts), como = ORDENS[k][inv ? 3 : 2];
  const nome = x => ORDENS[x][0] || (S.tela === 'vistos' ? `${sitN((ts[0] || {}).tipo, 'visto')} em` : 'Adicionado');
  return `<div class="agrupar ordenar${f ? ' fechado' : ''}"><button class="agrupar-l" id="ordenar-l" tabindex="-1" data-a="ordenar-dobra" aria-expanded="${!f}">${ic('ordenar', 'ic-s')}<span>Ordenar por</span>${f ? `<span class="agrupar-val">· ${nome(k)}, ${como.replace(' primeiro', '')}</span>` : ''}${ic('chev', 'ic-s seta')}</button>
      <div class="modo agrupar-seg${ops.length === 4 ? ' n2' : ''}" role="group" aria-labelledby="ordenar-l"${f ? ' hidden' : ''}>${ops.map(x => `<button class="${k === x ? 'on' : ''}" data-a="ordenar" data-v="${x}" aria-pressed="${k === x}"${k === x ? ` aria-label="${nome(x)}, ${como}. Inverter a ordem" title="${como[0].toUpperCase() + como.slice(1)}"` : ''}>${ic(k !== x ? ORDENS[x][1] : inv ? 'arrow-up' : 'arrow-down', 'ic-s')}<span>${nome(x)}</span></button>`).join('')}</div></div>`;
}
// O Abrir tudo e o Fechar tudo dos grupos do Agrupar por; com o Procurar, ao lado dele (o Buscar); sem, na linha da contagem, antes do Selecionar (o
// Concluídos); já com um grupo
export const DOBRAR_GRUPOS = '<button type="button" class="dobrar-tudo" data-cabecas=".card.gcard > .rot" data-escopo="#app" data-min="1" hidden></button>';
// Sem o cartão de fora; cada grupo do Agrupar por é um cartão da tela (o ícone, quantos e a seta, que fecha; o aparelho lembra) e, com o Nenhum, um
// cartão só com o nome da lista. Em cima, a linha da contagem («7 filmes») com o Selecionar à direita
export function listaSel(ts, opts = {}) {
  const modo = guardada('odisseia-modo') === 'lista' ? 'lista' : 'capas', sel = S.sel;
  if (sel) { const vis = new Set(ts.map(t => t.id)); for (const id of [...sel]) if (!vis.has(id)) sel.delete(id); }
  const lado = sel && sel.size ? (S.e.titulos.find(t => sel.has(t.id)) || {}).tipo : '';
  const podem = ts.filter(t => t.tipo === (lado || (ts[0] || {}).tipo));
  S.podem = podem.map(t => t.id);
  const n = sel ? sel.size : 0, todos = n > 0 && n === podem.length, un = opts.unidade || ['título', 'títulos'];
  const barra = sel ? `<div class="ssum sel"><button class="fechar" data-a="sel-fim" aria-label="Cancelar seleção">${ic('x', 'ic-s')}</button><span class="sel-n">${n ? plural(n, 'selecionado', 'selecionados') : 'Selecionar'}</span>
        <button class="btn fino" data-a="sel-todos">${ic('list-checks', 'ic-s')}${todos ? 'Nenhum' : 'Todos'}</button></div>`
    : `<div class="ssum"><span class="ssum-n">${plural(ts.length, un[0], un[1])}</span><button class="btn fino" data-a="sel-comecar">${ic('list-checks', 'ic-s')}Selecionar</button></div>`;
  const ag = guardada('odisseia-agrupar') || '';
  const o = { mais1: opts.mais1, sits: opts.sits, sel, lado, curta: modo === 'lista', catToque: true, comSit: opts.comSit, comData: opts.comData, semTipo: opts.semTipo, porCat: ag === 'categoria' };
  const ul = l => modo === 'capas' && comLado() ? `<ul class="cartazes">${l.map(t => cartazTit(t, o)).join('')}</ul>` : `<ul class="titulos${modo === 'lista' ? ' curtas' : ''}">${l.map(t => linhaTit(t, o)).join('')}</ul>`;
  const gs = ag ? grupos(ts, ag) : [{ k: 'todos', c: null, nome: opts.nome || 'Títulos', ts }], F = fechadas();
  // Quantos, à direita do nome do grupo; num grupo só, a linha de cima já diz. data-resultados: a seta para baixo no Procurar vai para a lista (o
  // teclas.js)
  return `<div class="lista-g" id="${opts.id}" data-resultados>` + barra + gs.map((g, i) => {
    const k = 'grupo:' + (ag || 'nenhum') + ':' + g.k;
    const rot = cab(ag === 'genero' ? 'texto' : ag ? 'tag' : opts.icone || 'list', esc(g.nome), k, gs.length > 1 ? `<span class="cont">${plural(g.ts.length, un[0], un[1])}</span>` : '')
      .replace('<span class="rot-ic">', g.c ? `<span class="rot-ic cor" style="${estiloCor(g.c.cor)}">` : '<span class="rot-ic">');
    return `<section class="card gcard${F.has(k) ? ' fechada' : ''}" id="grupo-${i}">${rot}${ul(g.ts)}</section>`;
  }).join('')
    // 0.10.0 (o padrão da família): o Apagar ao lado do Alterar, com o Desfazer
    + (sel ? `<div class="selbar dois"><button class="btn perigo" data-a="sel-apagar"${n ? '' : ' disabled'}>${ic('trash', 'ic-s')}Apagar</button><button class="btn pri" data-a="sel-alterar"${n ? '' : ' disabled'}>${ic('nota', 'ic-s')}${n ? 'Alterar ' + plural(n, 'título', 'títulos') : 'Alterar'}</button></div>` : '') + '</div>';
}
// O Capas e o Lista numa linha do cartão do alto, embaixo do Agrupar por e como ele (fecha e abre; fechado, o escolhido ao lado, em cinza)
const VER = [['capas', 'Capas', 'image'], ['lista', 'Lista', 'list']];
function verComoBloco() {
  if (S.sel) return '';
  const modo = guardada('odisseia-modo') === 'lista' ? 'lista' : 'capas', vf = dobraFechada('odisseia-ver-fechado');
  return `<div class="agrupar vercomo${vf ? ' fechado' : ''}"><button class="agrupar-l" id="vercomo-l" tabindex="-1" data-a="vercomo-dobra" aria-expanded="${!vf}">${ic('image', 'ic-s')}<span>Ver como</span>${vf ? `<span class="agrupar-val">· ${VER.find(([k]) => k === modo)[1]}</span>` : ''}${ic('chev', 'ic-s seta')}</button>
      <div class="modo agrupar-seg n2" role="group" aria-labelledby="vercomo-l"${vf ? ' hidden' : ''}>${VER.map(([k, nome, i]) => `<button class="${modo === k ? 'on' : ''}" data-a="modo" data-v="${k}" aria-pressed="${modo === k}">${ic(i, 'ic-s')}<span>${nome}</span></button>`).join('')}</div></div>`;
}
// O título fecha o bloco (fechado, o escolhido ao lado), as escolhas numa barra só, do mesmo tamanho, e cada grupo com o ícone, o nome, quantos e a
// seta. 0.12.0 (PADROES.md, "O alto das listas"): fora do cartão da lista, logo embaixo do Filtros; o Nenhum por último: o Filtros e o Agrupar por,
// com o que eles mostram abertos, num cartão só (`.alto-card`), embaixo da busca
const AG = [['categoria', 'Categoria', 'tag'], ['genero', 'Gênero', 'texto'], ['', 'Nenhum', 'list']];
function agruparBloco() {
  if (S.sel) return '';
  const ag = guardada('odisseia-agrupar') || '', agF = dobraFechada('odisseia-agrupar-fechado');
  return `<div class="agrupar${agF ? ' fechado' : ''}"><button class="agrupar-l" id="agrupar-l" tabindex="-1" data-a="agrupar-dobra" aria-expanded="${!agF}">${ic('layers', 'ic-s')}<span>Agrupar por</span>${agF ? `<span class="agrupar-val">· ${(AG.find(([k]) => k === ag) || AG[2])[1]}</span>` : ''}${ic('chev', 'ic-s seta')}</button>
      <div class="modo agrupar-seg" role="group" aria-labelledby="agrupar-l"${agF ? ' hidden' : ''}>${AG.map(([k, n, i]) => `<button class="${ag === k ? 'on' : ''}" data-a="agrupar" data-v="${k}" aria-pressed="${ag === k}">${ic(i, 'ic-s')}<span>${n}</span></button>`).join('')}</div></div>`;
}
// Cada um na sua linha, em qualquer largura; na 0.74.0 os dois dividiam a linha no computador
export const altoLinhas = ts => agruparBloco() + ordenarBloco(ts) + verComoBloco();
/* A barra das abas rola com o dedo; quando não cabem todas, a borda daquele lado apaga com uma seta (o marcarAbas diz onde há mais), e a aba
   escolhida fica sempre inteira à vista */
export const barraAbas = (botoes, cls = '', nome = '') => `<div class="abas-wrap${cls ? ' ' + cls : ''}"><div class="abas" role="tablist"${nome ? ` aria-label="${nome}"` : ''}>${botoes}</div><span class="abas-fim esq" aria-hidden="true">${ic('back', 'ic-s')}</span><span class="abas-fim dir" aria-hidden="true">${ic('chev', 'ic-s')}</span></div>`;
