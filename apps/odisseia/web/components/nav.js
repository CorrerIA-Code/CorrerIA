/* A barra lateral e a de baixo. */
import { salvarBusca } from "../api/lists.js";
import { ir } from "../core/navigation.js";
import { render } from "../core/render.js";
import { NOMES, S } from "../core/state.js";
import { estiloCor } from "../core/theme.js";
import { ligados, semAcento, temTudo } from "../helpers/format.js";
import { ICONE_APP } from "../screens/home.js";
import { numeroAgora } from "../screens/more.js";
import { catDaBusca, soAgora, unicas } from "../screens/search.js";
import { CURTO, dicaLado, dobraLado, vestirLado } from "../shared/side-menu.js";
import { guarda, navItens } from "./fields.js";
import { addRotulo } from "./header.js";
import { $, esc, ic } from "./icons.js";
import { selecaoDe, voltarSelecao } from "./window.js";

export function soFiltro(f) {
  Object.assign(S.busca, { texto: '', tipo: '', situacao: '', quem: '', categoria: '', agora: '', ate: '' }, f);
  salvarBusca();
  if (S.tela !== 'buscar' || S.folha) { ir('buscar'); return; }
  render();
  window.scrollTo(0, 0);  // A lista nova pelo começo
}
/* No computador, as Categorias embaixo do Quero ver e do Visto, como as Listas no ResolvIA e os Cômodos no InventarIA: a cor, o nome inteiro e
   quantos títulos, com o Procurar em cima. O toque (e o link /categoria/<id>) abre o Buscar só com ela, e a linha acesa é a dela. Sem as categorias
   únicas, por tipo */
const catsLado = () => (unicas() ? ligados().slice(0, 1) : ligados()).map(k => [k, S.e.categorias[k] || []]).filter(([, cs]) => cs.length);
export function soCategoria(id) {
  S.catPend = S.e ? '' : id;  // o caminho chegou antes dos dados: abre quando eles vierem
  if (!S.e) return;
  const g = catsLado().find(([, cs]) => cs.some(c => c.id === id));
  soFiltro(g ? { categoria: id, tipo: unicas() || ligados().length === 1 ? '' : g[0] } : {});  // a que não existe mais: tudo
}
function soCat() {
  const b = S.busca, id = S.tela === 'buscar' && !b.texto && !b.quem && !b.situacao && !soAgora() && !(b.tipo && unicas()) ? catDaBusca() : '';
  return id && catsLado().some(([, cs]) => cs.some(c => c.id === id)) ? id : '';
}
function ladoCategorias() {
  const gs = catsLado(), acesa = soCat(), conta = new Map(), chave = (k, id) => (unicas() ? '' : k) + id;
  if (!gs.length) return '';
  S.e.titulos.forEach(t => { const k = chave(t.tipo, t.categoria); conta.set(k, (conta.get(k) || 0) + 1); });
  const linhas = gs.map(([k, cs]) => [k, cs.map(c => `<button type="button" class="side-list" data-resultado data-a="lado-cat" data-v="${esc(c.id)}" data-caminho="/categoria/${esc(c.id)}" style="${estiloCor(c.cor)}"${acesa === c.id ? ' aria-current="page"' : ''}><span class="dot"></span><span class="sl-name">${esc(c.nome)}</span><span class="side-num">${conta.get(chave(k, c.id)) || 0}</span></button>`).join('')]);
  return `<div class="side-h">Categorias<small>${gs.reduce((n, [, cs]) => n + cs.length, 0)}</small></div>
      <label class="side-busca">${ic('search')}<input id="lado-q" type="search" placeholder="Procurar" aria-label="Procurar categoria" enterkeyhint="search" autocomplete="off"></label>
      <div class="side-lists" data-resultados>${linhas.map(([k, h]) => `<div class="side-grupo">${gs.length > 1 ? `<p class="side-sub">${NOMES[k]}</p>` : ''}${h}</div>`).join('')}<p class="side-vazio" hidden>Nada com esse nome. Tente outra palavra.</p></div>`;
}
// o Procurar da barra: esconde as linhas que não casam (sem acento nem maiúscula) e o nome do tipo que ficou sem nenhuma
export let LADO_Q = '';
export function setLADO_Q(v) { return (LADO_Q = v); }
export function filtrarLado() {
  const alvo = semAcento(LADO_Q.trim()), gs = [...document.querySelectorAll('#lado .side-grupo')];
  gs.forEach(g => {
    const ls = [...g.querySelectorAll('.side-list')];
    ls.forEach(b => { b.hidden = !!alvo && !temTudo(semAcento(b.querySelector('.sl-name').textContent), alvo); });
    g.hidden = ls.every(b => b.hidden);
  });
  const vazio = $('#lado .side-vazio');
  if (vazio) vazio.hidden = gs.some(g => !g.hidden);
}
/* o nome nunca corta nem dobra: a letra da lista inteira (a mesma em todas as linhas) é a maior em que todos cabem numa
   linha, de 16 a 13 px, medida em negrito, como fica a linha acesa. O nome que nem com 13 px cabe continua na linha de
   baixo, entre as palavras, sem encolher os outros */
function letraLado() {
  const lista = $('#lado .side-lists');
  if (!lista) return;
  const nomes = [...lista.querySelectorAll('.sl-name')], larg = x => x.getBoundingClientRect().width, texto = document.createRange();
  const passam = px => { lista.dataset.letra = px; return nomes.filter(n => { texto.selectNodeContents(n); return larg(texto) > larg(n); }); };
  lista.classList.add('medindo');
  const compridos = new Set(passam(13));
  [16, 15, 14, 13].find(px => passam(px).length <= compridos.size);
  nomes.forEach(n => n.classList.toggle('comprido', compridos.has(n)));
  lista.classList.remove('medindo');
}
addEventListener('resize', () => { clearTimeout(letraLado.t); letraLado.t = setTimeout(letraLado, 120); });
if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener('loadingdone', letraLado);
const aba = () => (S.tela === 'graficos' && !guarda() ? 'graficos' : ['config', 'sobre', 'categorias', 'graficos', 'relatorio', 'pesquisas', 'biblioteca'].includes(S.tela) ? 'mais' : S.tela);
// Na barra lateral também os Gráficos e o Relatório, antes do Mais
const LADO_MAIS = [['graficos', 'Gráficos', 'chart'], ['relatorio', 'Relatório', 'relatorio']];
const ladoMais = () => LADO_MAIS.filter(([k]) => !navItens().some(x => x[0] === k));
// a barra lateral à vista: o mesmo @media do styles.css (#lado); as telas que ela lista (as situações abrem o Buscar)
export const LADO_MQ = '(min-width: 1000px)';
export const comLado = () => { try { return matchMedia(LADO_MQ).matches; } catch { return false; } };
export const telasDoLado = () => new Set([...navItens().map(([k]) => k).filter(k => k !== '+'), ...LADO_MAIS.map(([k]) => k)]);
vestirLado();
export function pintarNav() {
  // O número vermelho ao lado do Agora: quantas linhas do Agora pedem uma ação (o .side-badge do ResolvIA)
  const N = numeroAgora(), selo = N ? `<span class="side-badge" aria-hidden="true">${N > 99 ? '99+' : N}</span>` : '';
  const dito = k => (N && k === 'agora' ? ` aria-label="Agora: ${N === 1 ? '1 item precisa' : `${N} itens precisam`} de atenção"` : '');
  $('#nav').innerHTML = `<div class="in n${navItens().length}">${navItens().map(([k, n, i]) => k === '+' ? `<button class="add" data-a="adicionar" ${addRotulo()}><span class="pill">${ic(i)}</span></button>`
    : `<button class="${aba() === k ? 'on' : ''}" data-a="ir" data-v="${k}"${aba() === k ? ' aria-current="page"' : ''}${dito(k)}>${ic(i)}<span>${n}</span>${k === 'agora' ? selo : ''}</button>`).join('')}</div>`;
  pintarLado(`<div class="side-alto"><button type="button" class="side-brand ir-inicio" data-a="ir" data-v="agora" tabindex="-1" aria-label="Ir para o Agora" title="Agora">${ICONE_APP}${CURTO ? '' : 'Odisse<span>IA</span>'}</button>${dobraLado()}</div><nav class="side-nav">${navItens().flatMap(x => x[0] === 'mais' ? [...ladoMais(), x] : [x]).map(([k, nome, i]) => k === '+' ? ''
    : `<button class="side-link" data-a="ir" data-v="${k}" data-caminho="/${k === 'agora' ? '' : k}"${(LADO_MAIS.some(l => l[0] === S.tela) ? S.tela : aba()) === k && !(k === 'buscar' && soCat()) ? ' aria-current="page"' : ''}${dito(k)}${dicaLado(nome)}>${ic(i)}<span>${nome}</span>${k === 'agora' ? selo : ''}</button>`).join('')}</nav>
      ${comLado() ? ladoCategorias() : ''}
      <apps-do-site></apps-do-site>
      <div class="side-foot">OdisseIA v${esc(S.e.versao)}</div>`);
}
// A barra do lado só se redesenha quando muda, e o foco (o Procurar com o cursor, a linha das setas) fica onde estava
let LADO_HTML = '';
function pintarLado(html) {
  const lado = $('#lado'), a = lado.contains(document.activeElement) ? document.activeElement : null, sel = a && selecaoDe(a);
  if (html === LADO_HTML) return;
  lado.innerHTML = LADO_HTML = html;
  const q = $('#lado-q'), caminho = a && a.dataset.caminho;
  if (q) q.value = LADO_Q;
  letraLado();
  filtrarLado();
  const volta = !a ? null : a.id === 'lado-q' ? q : a.classList.contains('side-dobra') ? lado.querySelector('.side-dobra') : caminho != null ? lado.querySelector(`[data-caminho="${CSS.escape(caminho)}"]`) : null;
  if (volta) { volta.focus({ preventScroll: true }); voltarSelecao(volta, sel); }
}
