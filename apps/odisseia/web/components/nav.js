/* A barra lateral e a de baixo. */
import { saveSearch } from "../api/lists.js";
import { goTo } from "../core/navigation.js";
import { render } from "../core/render.js";
import { NAMES, S } from "../core/state.js";
import { colorStyle } from "../core/theme.js";
import { enabled, noAccent, hasAll } from "../helpers/format.js";
import { APP_ICON } from "../screens/home.js";
import { numberNow } from "../screens/more.js";
import { searchCat, searchWho, onlyNow, uniqueOnes } from "../screens/search.js";
import { attrs, draw, html, nothing, repeat, valorVivo } from "../shared/lit.js";
import { SHORT, sideHint, foldsSide, putOnSide } from "../shared/side-menu.js";
import { stashes, navItems } from "./fields.js";
import { addLabel } from "./header.js";
import { $, withSide, ic } from "./icons.js";
import { SIDE } from "./side-state.js";

export function filterOnly(f) {
  Object.assign(S.busca, { texto: '', tipo: '', situacao: '', quem: '', categoria: '', agora: '', ate: '' }, f);
  saveSearch();
  if (S.tela !== 'buscar' || S.folha) { goTo('buscar'); return; }
  render();
  window.scrollTo(0, 0);  // A lista nova pelo começo
}
/* No computador, as Categorias embaixo do Quero ver e do Visto, como as Listas no ResolvIA e os Cômodos no InventarIA: a cor, o nome inteiro e
   quantos títulos, com o Procurar em cima. O toque (e o link /categoria/<id>) abre o Buscar só com ela, e a linha acesa é a dela. Sem as categorias
   únicas, por tipo */
const sideCats = () => (uniqueOnes() ? enabled().slice(0, 1) : enabled()).map(k => [k, S.e.categorias[k] || []]).filter(([, cs]) => cs.length);
export function categoryOnly(id) {
  S.catPend = S.e ? '' : id;  // o caminho chegou antes dos dados: abre quando eles vierem
  if (!S.e) return;
  const g = sideCats().find(([, cs]) => cs.some(c => c.id === id));
  filterOnly(g ? { categoria: id, tipo: uniqueOnes() || enabled().length === 1 ? '' : g[0] } : {});  // a que não existe mais: tudo
}
function catOnly() {
  const b = S.busca, id = S.tela === 'buscar' && !b.texto && !searchWho() && !b.situacao && !onlyNow() && !(b.tipo && uniqueOnes()) ? searchCat() : '';
  return id && sideCats().some(([, cs]) => cs.some(c => c.id === id)) ? id : '';
}
function categoriesSide() {
  const gs = sideCats(), lit = catOnly(), account = new Map(), key = (k, id) => (uniqueOnes() ? '' : k) + id;
  if (!gs.length) return '';
  S.e.titulos.forEach(t => { const k = key(t.tipo, t.categoria); account.set(k, (account.get(k) || 0) + 1); });
  const rows = gs.map(([k, cs]) => [k, repeat(cs, c => c.id, c => html`<button type="button" class="side-list" data-resultado data-a="lado-cat" data-v="${c.id}" data-caminho="/categoria/${c.id}" style="${colorStyle(c.cor)}" aria-current=${lit === c.id ? 'page' : nothing}><span class="dot"></span><span class="sl-name">${c.nome}</span><span class="side-num">${account.get(key(k, c.id)) || 0}</span></button>`)]);
  return html`<div class="side-h">Categorias<small>${gs.reduce((n, [, cs]) => n + cs.length, 0)}</small></div>
      <label class="side-search">${ic('search')}<input id="side-q" type="search" placeholder="Procurar" aria-label="Procurar categoria" enterkeyhint="search" autocomplete="off" .value=${valorVivo(SIDE_Q)}></label>
      <div class="side-lists" data-results>${rows.map(([k, h]) => html`<div class="side-group">${gs.length > 1 ? html`<p class="side-sub">${NAMES[k]}</p>` : ''}${h}</div>`)}<p class="side-empty" hidden>Nada com esse nome. Tente outra palavra.</p></div>`;
}
// o Procurar da barra: esconde as linhas que não casam (sem acento nem maiúscula) e o nome do tipo que ficou sem nenhuma
export let SIDE_Q = '';
export function setSIDEQ(v) { return (SIDE_Q = v); }
export function filterSide() {
  const target = noAccent(SIDE_Q.trim()), gs = [...document.querySelectorAll('#sidebar .side-group')];
  gs.forEach(g => {
    const ls = [...g.querySelectorAll('.side-list')];
    ls.forEach(b => { b.hidden = !!target && !hasAll(noAccent(b.querySelector('.sl-name').textContent), target); });
    g.hidden = ls.every(b => b.hidden);
  });
  const empty = $('#sidebar .side-empty');
  if (empty) empty.hidden = gs.some(g => !g.hidden);
}
/* o nome nunca corta nem dobra: a letra da lista inteira (a mesma em todas as linhas) é a maior em que todos cabem numa
   linha, de 16 a 13 px, medida em negrito, como fica a linha acesa. O nome que nem com 13 px cabe continua na linha de
   baixo, entre as palavras, sem encolher os outros */
function sideFont() {
  const itemList = $('#sidebar .side-lists');
  if (!itemList) return;
  const names = [...itemList.querySelectorAll('.sl-name')], wid = x => x.getBoundingClientRect().width, text = document.createRange();
  const theyPass = px => { itemList.dataset.letter = px; return names.filter(n => { text.selectNodeContents(n); return wid(text) > wid(n); }); };
  itemList.classList.add('measuring');
  const long = new Set(theyPass(13));
  [16, 15, 14, 13].find(px => theyPass(px).length <= long.size);
  names.forEach(n => n.classList.toggle('long', long.has(n)));
  itemList.classList.remove('measuring');
}
addEventListener('resize', () => { clearTimeout(sideFont.t); sideFont.t = setTimeout(sideFont, 120); });
if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener('loadingdone', sideFont);
const tab = () => (S.tela === 'graficos' && !stashes() ? 'graficos' : ['config', 'sobre', 'categorias', 'graficos', 'relatorio', 'pesquisas', 'biblioteca'].includes(S.tela) ? 'mais' : S.tela);
// Na barra lateral também os Gráficos e o Relatório, antes do Mais
const MORE_SIDE = [['graficos', 'Gráficos', 'chart'], ['relatorio', 'Relatório', 'relatorio']];
const moreSide = () => MORE_SIDE.filter(([k]) => !navItems().some(x => x[0] === k));
// as telas que a barra lateral lista (as situações abrem o Buscar)
export const sideScreens = () => new Set([...navItems().map(([k]) => k).filter(k => k !== '+'), ...MORE_SIDE.map(([k]) => k)]);
SIDE.pinta = () => { putOnSide(); renderNav(); };
putOnSide();
export function renderNav() {
  // O número vermelho ao lado do Agora: quantas linhas do Agora pedem uma ação (o .side-badge do ResolvIA)
  const N = numberNow(), badge = N ? html`<span class="side-badge" aria-hidden="true">${N > 99 ? '99+' : N}</span>` : '';
  const spoken = k => (N && k === 'agora' ? { 'aria-label': `Agora: ${N === 1 ? '1 item precisa' : `${N} itens precisam`} de atenção` } : null);
  draw(html`<div class="in n${navItems().length}">${navItems().map(([k, n, i]) => k === '+' ? html`<button class="add" data-a="adicionar" ${attrs(addLabel())}><span class="pill">${ic(i)}</span></button>`
    : html`<button class="${tab() === k ? 'on' : ''}" data-a="ir" data-v="${k}" aria-current=${tab() === k ? 'page' : nothing} ${attrs(spoken(k))}>${ic(i)}<span>${n}</span>${k === 'agora' ? badge : ''}</button>`)}</div>`, $('#nav'));
  paintSide(html`<div class="side-upper"><button type="button" class="side-brand go-start" data-a="ir" data-v="agora" tabindex="-1" aria-label="OdisseIA: ir para o Agora" title="Agora">${APP_ICON}${SHORT ? '' : html`Odisse<span>IA</span>`}</button>${foldsSide()}</div><nav class="side-nav">${navItems().flatMap(x => x[0] === 'mais' ? [...moreSide(), x] : [x]).map(([k, name, i]) => k === '+' ? ''
    : html`<button class="side-link" data-a="ir" data-v="${k}" data-caminho="/${k === 'agora' ? '' : k}" aria-current=${(MORE_SIDE.some(l => l[0] === S.tela) ? S.tela : tab()) === k && !(k === 'buscar' && catOnly()) ? 'page' : nothing} ${attrs(spoken(k))} ${attrs(sideHint(name))}>${ic(i)}<span>${name}</span>${k === 'agora' ? badge : ''}</button>`)}</nav>
      ${withSide() ? categoriesSide() : ''}
      <apps-do-site></apps-do-site>
      <div class="side-foot">OdisseIA v${S.e.versao}</div>`);
}
// A letra da lista só se mede de novo quando os nomes mudam. O botão de recolher vem em texto, de shared/, e nasce de novo quando muda: o foco volta
let LADO_NOMES = '';
function paintSide(brand) {
  const side = $('#sidebar'), naDobra = side.contains(document.activeElement) && document.activeElement.classList.contains('side-fold');
  draw(brand, side);
  const names = [...side.querySelectorAll('.side-list')].map(b => b.textContent).join('\n');
  if (names !== LADO_NOMES) { LADO_NOMES = names; sideFont(); }
  filterSide();
  if (naDobra) side.querySelector('.side-fold').focus({ preventScroll: true });
}
