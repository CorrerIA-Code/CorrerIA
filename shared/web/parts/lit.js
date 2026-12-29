/* O Lit das telas dos apps em Python e o pouco que elas usam a mais. */
import { Directive, PartType, directive, html, keyed, live, noChange, nothing, render, repeat, svg, unsafeHTML } from "../vendor/lit-all.min.js";

export { html, keyed, live, nothing, repeat, svg };

/* Um botão travado enquanto o pedido vai e volta. A pintura seguinte do lugar em que ele está solta: antes o botão nascia de novo a cada uma, agora é
   o mesmo. markBusy: travado e com outra coisa escrita («Criando…»), e quem solta devolve o que havia dentro, que é do Lit. */
const TRAVADOS = new Map();
export function travar(el) { el.disabled = true; if (!TRAVADOS.has(el)) TRAVADOS.set(el, null); }
export function markBusy(el, template) {
  travar(el);
  if (!TRAVADOS.get(el)) TRAVADOS.set(el, [...el.childNodes]);
  const fragment = document.createDocumentFragment();
  render(template, fragment);
  el.replaceChildren(fragment);
}
export function clearBusy(el) {
  const nodes = TRAVADOS.get(el);
  if (nodes) el.replaceChildren(...nodes);
  el.disabled = false;
  TRAVADOS.delete(el);
}

/** Desenha num elemento da página. O Lit não tira o que já estava lá (o «Abrindo…»): na primeira vez, sai aqui; e também depois de um
    el.textContent = …, que leva as marcas dele junto. */
export function desenhar(marca, el) {
  [...TRAVADOS.keys()].forEach(b => { if (el.contains(b) || !b.isConnected) clearBusy(b); });
  if (el._$litPart$?.startNode.parentNode !== el) { delete el._$litPart$; el.replaceChildren(); }
  render(marca, el);
  // o botão que se apagou com o foco (a seta no último mês) o larga agora, e quem desenhou escolhe para onde ele vai; o que só espera o pedido fica
  const focused = document.activeElement;
  if (focused && focused.disabled && !TRAVADOS.has(focused)) focused.blur();
}
/** Um pedaço solto, desenhado uma vez, para pôr à mão num elemento que outro desenhou: o.prepend(buildElement(html`<b>1</b>`)). */
export function buildElement(template) {
  const fragment = document.createDocumentFragment();
  render(template, fragment);
  return fragment.firstElementChild;
}
/** O mesmo pedaço em texto, para o arquivo solto que não tem o Lit: o ícone que o select-sheet.js recebe. */
export function renderToText(template) {
  const element = buildElement(template), walker = document.createTreeWalker(element, NodeFilter.SHOW_COMMENT), marks = [];
  while (walker.nextNode()) marks.push(walker.currentNode); // as marcas do Lit
  marks.forEach(mark => mark.remove());
  return element.outerHTML;
}
/** Desenha no fim de um elemento, sem mexer no que já está nele; chamado de novo, só atualiza o que pôs. */
export const acrescentar = (marca, el) => render(marca, el);
/** Desenha logo depois de um elemento da página, ao lado dele. */
export const renderAfter = (marca, el) => render(marca, el.parentNode, { renderBefore: (el._after ??= el.parentNode.insertBefore(document.createComment(''), el.nextSibling)) });
/** Um texto que já vem pronto do nosso servidor (um gráfico, o relatório). Nunca o que uma pessoa escreveu nem o que veio de fora. */
export const pronto = texto => (texto ? unsafeHTML(texto) : '');
/** O miolo de um ícone (o que vai dentro do <svg>), da tabela de desenhos do app: um template só por desenho. */
const ICON_TEMPLATES = new Map();
export function desenhoSvg(texto) {
  if (!texto) return '';
  if (!ICON_TEMPLATES.has(texto)) ICON_TEMPLATES.set(texto, svg(Object.assign([texto], { raw: [texto] })));
  return ICON_TEMPLATES.get(texto);
}

const cheio = x => (Array.isArray(x) ? x.some(cheio) : x != null && x !== '' && x !== nothing);
/** Pedaços um depois do outro; sem nenhum, '' (e não uma lista vazia, que num «se» conta como cheia). */
export const pedacos = lista => (cheio(lista) ? lista : '');
/** O h += … de quem monta a tela aos poucos: h = juntar(h, html`…`). Uma lista só, em que o que já estava não muda de lugar: o campo que está no começo
    continua o mesmo quando, depois dele, um pedaço entra ou sai (com html`${h}…`, um dentro do outro, tudo nascia de novo). */
const MONTADAS = new WeakSet();
export function juntar(h, ...mais) {
  const l = [...(MONTADAS.has(h) ? h : h === '' ? [] : [h]), ...mais];
  if (!cheio(l)) return '';
  MONTADAS.add(l);
  return l;
}
/** A linha de uma lista que muda de ordem ou perde linhas: keyedRow(id, html`<li>…`), e a lista com o keyedRows([…]). Cada linha leva o elemento dela para o
    lugar novo, com o foco e a caixa marcada; sem isso, o elemento fica no lugar e passa a ser o de outra linha. */
export const keyedRow = (key, row) => Object.assign(row, { rowKey: key });
export function keyedRows(list) {
  const seen = new Map();  // duas com a mesma chave (dois nomes iguais): a segunda ganha um número
  return cheio(list) ? repeat(list, row => { const n = seen.get(row.rowKey) || 0; seen.set(row.rowKey, n + 1); return n ? `${row.rowKey}#${n}` : row.rowKey; }, row => row) : '';
}
/** Pedaços com um separador entre eles. */
export const intercalar = (lista, sep) => pedacos(lista.flatMap((x, i) => (i ? [sep, x] : [x])));
/** O texto em que cada achado de re (com o g) vira marcação: trechos('um _dois_', /_(\w+?)_/g, m => html`<b>${m[1]}</b>`). */
export function trechos(texto, re, fazer) {
  const s = emTexto(texto), fora = [];
  let i = 0;
  for (const m of s.matchAll(re)) { if (m.index > i) fora.push(s.slice(i, m.index)); fora.push(fazer(m)); i = m.index + m[0].length; }
  if (i < s.length) fora.push(s.slice(i));
  return pedacos(fora);
}
/** O vazio (null, undefined) dentro de um texto: ''. Direto no html`…`, não precisa: o Lit já não mostra nada. */
export const emTexto = x => (x == null ? '' : String(x));
/** O .value de um campo: a cada pintura, o que o estado diz, sem mexer no cursor de quem já escreveu isso mesmo. E o de início (o defaultValue, que o
    value="…" punha), que diz se a pessoa mexeu e é para onde o reset() do formulário volta. */
class LiveValue extends Directive {
  render() { return noChange; }
  update({ element: el }, [x]) {
    const value = emTexto(x).replace(/\r\n?/g, '\n');
    if ('defaultValue' in el && el.defaultValue !== value) el.defaultValue = value;
    if (el.value !== value) el.value = value;
    return noChange;
  }
}
export const valorVivo = directive(LiveValue);

/* attrs({ title: 'x', disabled: true, 'aria-pressed': false }) põe um grupo de atributos no elemento, no lugar de um atributo:
   <button ${attrs(x)}>. null e nothing tiram; true e false ligam e desligam, menos em aria- e data-, em que são o valor. Confere o elemento a cada
   pintura: serve também para o atributo que o código muda à mão. */
class Atributos extends Directive {
  constructor(parte) { super(parte); if (parte.type !== PartType.ELEMENT) throw new Error('attrs(…) vai no lugar de um atributo'); this.postos = []; }
  render() { return noChange; }
  update({ element: el }, [grupo]) {
    const pede = grupo || {};
    for (const k of this.postos) if (!(k in pede)) el.removeAttribute(k);
    for (const [k, v] of Object.entries(pede)) {
      const valor = /^(aria|data)-/.test(k), sai = v == null || v === nothing || (v === false && !valor), novo = v === true && !valor ? '' : String(v);
      if (sai) el.removeAttribute(k); else if (el.getAttribute(k) !== novo) el.setAttribute(k, novo);
    }
    this.postos = Object.keys(pede);
    return noChange;
  }
}
export const attrs = directive(Atributos);

/* <li class="pk" ${classes({ on: x })}>: a classe que o código também liga e desliga à mão, conferida no elemento a cada pintura; as outras (as do
   no-clipping.js) ficam como estão. Com class="pk${x ? ' on' : ''}", o Lit lembra o que pôs, e não o que está lá. */
class ClassToggles extends Directive {
  constructor(p) { super(p); if (p.type !== PartType.ELEMENT) throw new Error('classes(…) vai no lugar de um atributo'); }
  render() { return noChange; }
  update({ element: el }, [toggles]) { for (const [name, on] of Object.entries(toggles)) el.classList.toggle(name, !!on); return noChange; }
}
export const classes = directive(ClassToggles);

/* O miolo de um elemento que também é desenhado sozinho depois: <div data-slot="x" ${renderInto(miolo())}></div> aqui, e desenhar(miolo(), el) quando só
   ele muda. Com o miolo direto dentro do <div>, os dois mexeriam no mesmo lugar. */
class RenderInto extends Directive {
  constructor(p) { super(p); if (p.type !== PartType.ELEMENT) throw new Error('renderInto(…) vai no lugar de um atributo'); }
  render() { return noChange; }
  update({ element: el }, [template]) { desenhar(template, el); return noChange; }
}
export const renderInto = directive(RenderInto);

/* O mesmo no fim de um elemento, depois do que o template já tem nele: <div ${renderAtEnd(miolo())}><p>título</p></div> aqui, e acrescentar(miolo(), el). */
class RenderAtEnd extends Directive {
  constructor(p) { super(p); if (p.type !== PartType.ELEMENT) throw new Error('renderAtEnd(…) vai no lugar de um atributo'); }
  render() { return noChange; }
  update({ element: el }, [template]) { acrescentar(template, el); return noChange; }
}
export const renderAtEnd = directive(RenderAtEnd);
