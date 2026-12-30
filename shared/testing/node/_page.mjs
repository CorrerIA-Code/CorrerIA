// Uma página de mentira, sem navegador (não é um arquivo de teste: o runner só pega *.test.mjs), igual nos três apps em
// Lit, para os arquivos da tela que mexem no DOM de verdade (keyboard-keys.js, fold-all.js, new-tab.js, field-value.js,
// phone-keyboard.js, unsaved-changes.js): elementos com atributos, classes, filhos e texto; o Shadow DOM (o host, o activeElement de
// cada raiz); o foco (focus, blur, focusin e focusout); eventos que descem e sobem (a captura e a borbulha, o
// composedPath, o preventDefault e o stopPropagation); os seletores CSS que esses arquivos usam (a tag, #id, .classe,
// [atributo], [atributo="valor"], :not(), :scope e os combinadores « », «>», «+» e «~», com vírgula); um HTML curto que
// vira elementos; o MutationObserver; o requestAnimationFrame; o getComputedStyle.
//
//   const p = newPage();             põe window, document, Node, Element, getComputedStyle… no globalThis
//   p.html(`<div class="sheet">…</div>`, onde)   cria os elementos dentro de onde (o body, se não vier) e devolve o 1º
//   p.tecla("Tab", { shiftKey: true })  o keydown no elemento com o foco (devolve o evento: defaultPrevented…)
//   p.quadros()                         roda o que o requestAnimationFrame recebeu
//   p.ativo()                           o elemento com o foco, também dentro do Shadow DOM
//
// Visível (getClientRects): na página, sem hidden nele nem em volta, sem style="display: none". A posição na tela: o
// atributo pos="x y largura altura" (sem ele, 0 0 100 40). O elementFromPoint só conhece quem tem o pos: o último da página fica por cima.
//
// O que roda o arquivo da tela pelo import (e não pelo vm, que a cobertura do Node não conta): ponha a página antes do
// import, porque o arquivo procura o window quando carrega.

const NATIVES = new Set(["button", "input", "select", "textarea"]);
const EMPTIES = new Set(["input", "br", "img", "hr", "meta", "link", "source", "col", "wbr"]);
let current = null; // a página de agora: o document, o window, os observadores e os quadros

// ------------------------------------------------------------------ os seletores

const cache = new Map();
function split(s) {
  const out = [];
  let level = 0, quotes = null, ini = 0;
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (quotes) {
      if (c === quotes) quotes = null;
    } else if (c === '"' || c === "'") quotes = c;
    else if (c === "(" || c === "[") level++;
    else if (c === ")" || c === "]") level--;
    else if (c === "," && !level) {
      out.push(s.slice(ini, i));
      ini = i + 1;
    }
  }
  out.push(s.slice(ini));
  return out.map((x) => x.trim()).filter(Boolean);
}
function parseCompound(s, i) {
  const comp = { tag: null, id: null, classes: [], attrs: [], pseudos: [] };
  const name = () => {
    const m = /^[\w-]+/.exec(s.slice(i));
    if (!m) throw new Error(`seletor que a página de mentira não entende: ${s}`);
    i += m[0].length;
    return m[0];
  };
  while (i < s.length) {
    const c = s[i];
    if (c === "*") i++;
    else if (/[\w-]/.test(c)) comp.tag = name().toLowerCase();
    else if (c === "#") (i++, (comp.id = name()));
    else if (c === ".") (i++, comp.classes.push(name()));
    else if (c === "[") {
      const end = s.indexOf("]", i);
      const m = /^\s*([\w:-]+)\s*(?:([~|^$*]?=)\s*(?:"([^"]*)"|'([^']*)'|([^\s\]]+)))?\s*$/.exec(s.slice(i + 1, end));
      if (!m) throw new Error(`atributo que a página de mentira não entende: ${s}`);
      comp.attrs.push({ nome: m[1].toLowerCase(), op: m[2] || null, valor: m[3] ?? m[4] ?? m[5] ?? null });
      i = end + 1;
    } else if (c === ":") {
      i++;
      const p = name();
      let arg = null;
      if (s[i] === "(") {
        let level = 0, j = i;
        for (; j < s.length; j++) if (s[j] === "(") level++; else if (s[j] === ")" && !--level) break;
        arg = s.slice(i + 1, j);
        i = j + 1;
      }
      if (!["not", "is", "has", "scope", "checked", "disabled"].includes(p)) throw new Error(`:${p} a página de mentira não entende`);
      // :has(> .filho) e :has(.neto): cada parte, só os filhos ou todos os de dentro
      const itemList = arg == null ? null : p === "has" ? split(arg).map((x) => ({ filho: x[0] === ">", l: compileSrc(x.replace(/^>\s*/, "")) })) : compileSrc(arg);
      comp.pseudos.push({ p, lista: itemList });
    } else break;
  }
  return [comp, i];
}
function parseComplex(s) {
  const steps = [];
  let i = 0, comb = null;
  while (i < s.length) {
    let space = false;
    while (i < s.length && /\s/.test(s[i])) (i++, (space = true));
    if (i >= s.length) break;
    if (">+~".includes(s[i])) {
      comb = s[i++];
      continue;
    }
    if (space && !comb) comb = " ";
    const [comp, end] = parseCompound(s, i);
    steps.push({ comb: steps.length ? comb || " " : null, comp });
    comb = null;
    i = end;
  }
  return steps;
}
function compileSrc(sel) {
  if (!cache.has(sel)) cache.set(sel, split(sel).map(parseComplex));
  return cache.get(sel);
}
function homeAttr(el, { nome: name, op, valor: value }) {
  const v = el.getAttribute(name);
  if (v == null) return false;
  if (!op) return true;
  if (op === "=") return v === value;
  if (op === "~=") return v.split(/\s+/).includes(value);
  if (op === "^=") return v.startsWith(value);
  if (op === "$=") return v.endsWith(value);
  if (op === "*=") return v.includes(value);
  return v === value || v.startsWith(value + "-"); // |=
}
function compositeHome(el, c, scope) {
  if (c.tag && el.localName !== c.tag) return false;
  if (c.id && el.id !== c.id) return false;
  for (const k of c.classes) if (!el.classList.contains(k)) return false;
  for (const a of c.attrs) if (!homeAttr(el, a)) return false;
  for (const { p, lista: itemList } of c.pseudos) {
    if (p === "not" && homeList(el, itemList, scope)) return false;
    if (p === "is" && !homeList(el, itemList, scope)) return false;
    if (p === "scope" && el !== scope) return false;
    if (p === "has" && !itemList.some(({ filho: child, l }) => (child ? el.children : el._all).some((c) => homeList(c, l, c)))) return false;
    if (p === "checked" && !el.checked) return false;
    if (p === "disabled" && !el.disabled) return false;
  }
  return true;
}
function homeOf(el, steps, k, scope) {
  if (!compositeHome(el, steps[k].comp, scope)) return false;
  if (k === 0) return true;
  const comb = steps[k].comb;
  if (comb === ">") return !!el.parentElement && homeOf(el.parentElement, steps, k - 1, scope);
  if (comb === "+") return !!el.previousElementSibling && homeOf(el.previousElementSibling, steps, k - 1, scope);
  const nxt = comb === "~" ? (n) => n.previousElementSibling : (n) => n.parentElement;
  for (let n = nxt(el); n; n = nxt(n)) if (homeOf(n, steps, k - 1, scope)) return true;
  return false;
}
const homeList = (el, itemList, scope) => itemList.some((steps) => homeOf(el, steps, steps.length - 1, scope));

// ------------------------------------------------------------------ os eventos

class Event {
  constructor(type, init = {}) {
    Object.assign(this, { bubbles: false, cancelable: true, composed: false, detail: null }, init);
    this.type = type;
    this.defaultPrevented = false;
    this._stopped = false;
    this._parouJa = false;
    this._path = [];
  }
  preventDefault() {
    if (this.cancelable) this.defaultPrevented = true;
  }
  stopPropagation() {
    this._stopped = true;
  }
  stopImmediatePropagation() {
    this._stopped = this._parouJa = true;
  }
  composedPath() {
    return this._path;
  }
}
class CustomEvento extends Event {}

class Target {
  constructor() {
    this._ouvintes = [];
  }
  addEventListener(kind, fn, op) {
    const capture = op === true || !!(op && op.capture);
    if (!this._ouvintes.some((o) => o.tipo === kind && o.fn === fn && o.captura === capture)) this._ouvintes.push({ tipo: kind, fn, captura: capture });
  }
  removeEventListener(kind, fn, op) {
    const capture = op === true || !!(op && op.capture);
    this._ouvintes = this._ouvintes.filter((o) => !(o.tipo === kind && o.fn === fn && o.captura === capture));
  }
  /** O caminho até a janela: os pais e, num evento composed, o host de cada Shadow DOM. */
  dispatchEvent(ev) {
    const path = [];
    for (let n = this; n; ) {
      path.push(n);
      if (n.parentNode) n = n.parentNode;
      else if (n.host) n = ev.composed ? n.host : null;
      else if (n.nodeType === 9 && current && n === current.doc) n = current.win;
      else n = null;
    }
    ev.target = this;
    ev._path = path;
    const callFn = (no, capture) => {
      ev.currentTarget = no;
      for (const o of [...no._ouvintes]) {
        if (o.tipo !== ev.type || (capture !== null && o.captura !== capture)) continue;
        o.fn.call(no, ev);
        if (ev._parouJa) return;
      }
    };
    for (let i = path.length - 1; i > 0 && !ev._stopped; i--) callFn(path[i], true);
    if (!ev._stopped) callFn(path[0], null);
    for (let i = 1; i < path.length && ev.bubbles && !ev._stopped; i++) callFn(path[i], false);
    ev.currentTarget = null;
    return !ev.defaultPrevented;
  }
}

// ------------------------------------------------------------------ os nós

class No extends Target {
  static ELEMENT_NODE = 1;
  static TEXT_NODE = 3;
  static DOCUMENT_POSITION_DISCONNECTED = 1;
  static DOCUMENT_POSITION_PRECEDING = 2;
  static DOCUMENT_POSITION_FOLLOWING = 4;
  static DOCUMENT_POSITION_CONTAINS = 8;
  static DOCUMENT_POSITION_CONTAINED_BY = 16;
  constructor(nodeType) {
    super();
    this.nodeType = nodeType;
    this.parentNode = null;
    this.childNodes = [];
  }
  get parentElement() {
    return this.parentNode && this.parentNode.nodeType === 1 ? this.parentNode : null;
  }
  get children() {
    return this.childNodes.filter((n) => n.nodeType === 1);
  }
  get firstChild() {
    return this.childNodes[0] || null;
  }
  get nextSibling() {
    const siblings = this.parentNode ? this.parentNode.childNodes : [];
    return siblings[siblings.indexOf(this) + 1] || null;
  }
  get firstElementChild() {
    return this.children[0] || null;
  }
  get textContent() {
    return this.childNodes.map((n) => n.textContent).join("");
  }
  set textContent(t) {
    for (const n of [...this.childNodes]) this.removeChild(n);
    if (t !== "" && t != null) this.appendChild(new Text(t));
  }
  /** A página de agora (nela mesma, null, como no navegador). */
  get ownerDocument() {
    return this.nodeType === 9 || !current ? null : current.doc;
  }
  getRootNode() {
    let n = this;
    while (n.parentNode) n = n.parentNode;
    return n;
  }
  get isConnected() {
    for (let n = this; n; ) {
      const r = n.getRootNode();
      if (r.nodeType === 9) return true;
      n = r.host || null;
    }
    return false;
  }
  contains(o) {
    for (let n = o; n; n = n.parentNode) if (n === this) return true;
    return false;
  }
  insertBefore(n, ref) {
    if (n.parentNode) n.parentNode.removeChild(n);
    const i = ref ? this.childNodes.indexOf(ref) : -1;
    if (i < 0) this.childNodes.push(n);
    else this.childNodes.splice(i, 0, n);
    n.parentNode = this;
    changed(this, "childList");
    return n;
  }
  appendChild(n) {
    return this.insertBefore(n, null);
  }
  removeChild(n) {
    const i = this.childNodes.indexOf(n);
    if (i >= 0) {
      this.childNodes.splice(i, 1);
      n.parentNode = null;
      changed(this, "childList");
    }
    return n;
  }
  append(...ns) {
    for (const n of ns) this.appendChild(typeof n === "string" ? new Text(n) : n);
  }
  prepend(...ns) {
    const ref = this.childNodes[0] || null;
    for (const n of ns) this.insertBefore(typeof n === "string" ? new Text(n) : n, ref);
  }
  /** Os elementos de dentro, na ordem da página (sem entrar num Shadow DOM). */
  get _all() {
    const out = [];
    const goTo = (n) => {
      for (const c of n.childNodes)
        if (c.nodeType === 1) {
          out.push(c);
          goTo(c);
        }
    };
    goTo(this);
    return out;
  }
  querySelectorAll(sel) {
    const l = compileSrc(sel);
    return this._all.filter((el) => homeList(el, l, this));
  }
  querySelector(sel) {
    return this.querySelectorAll(sel)[0] || null;
  }
  compareDocumentPosition(o) {
    if (o === this) return 0;
    const r = this.getRootNode();
    if (o.getRootNode() !== r) return No.DOCUMENT_POSITION_DISCONNECTED;
    if (this.contains(o)) return No.DOCUMENT_POSITION_CONTAINED_BY | No.DOCUMENT_POSITION_FOLLOWING;
    if (o.contains(this)) return No.DOCUMENT_POSITION_CONTAINS | No.DOCUMENT_POSITION_PRECEDING;
    const order = r._all;
    return order.indexOf(o) > order.indexOf(this) ? No.DOCUMENT_POSITION_FOLLOWING : No.DOCUMENT_POSITION_PRECEDING;
  }
}

class Text extends No {
  constructor(t) {
    super(3);
    this.data = String(t);
  }
  get textContent() {
    return this.data;
  }
  set textContent(t) {
    this.data = String(t);
  }
  get nodeValue() {
    return this.data;
  }
}

// background-color vira backgroundColor; uma propriedade própria (--wall-c1) fica como é
const camel = (k) => (k.trim().startsWith("--") ? k.trim() : k.trim().replace(/-([a-z])/g, (_, c) => c.toUpperCase()));
function readStyle(s) {
  const st = {};
  for (const d of String(s || "").split(";")) {
    const i = d.indexOf(":");
    if (i > 0) st[camel(d.slice(0, i))] = d.slice(i + 1).trim();
  }
  st.setProperty = (k, v) => (st[camel(k)] = v);
  st.getPropertyValue = (k) => st[camel(k)] || "";
  st.removeProperty = (k) => delete st[camel(k)];
  return st;
}

class Element extends No {
  constructor(tag) {
    super(1);
    this.localName = String(tag).toLowerCase();
    this._attrs = new Map();
    this.shadowRoot = null;
    this._estilo = null;
  }
  get tagName() {
    return this.localName.toUpperCase();
  }
  getAttribute(k) {
    k = k.toLowerCase();
    return this._attrs.has(k) ? this._attrs.get(k) : null;
  }
  setAttribute(k, v) {
    k = k.toLowerCase();
    this._attrs.set(k, String(v));
    if (k === "style") this._estilo = null;
    changed(this, "attributes", k);
  }
  hasAttribute(k) {
    return this._attrs.has(k.toLowerCase());
  }
  removeAttribute(k) {
    k = k.toLowerCase();
    if (this._attrs.delete(k)) changed(this, "attributes", k);
  }
  toggleAttribute(k, on = !this.hasAttribute(k)) {
    if (on) this.setAttribute(k, "");
    else this.removeAttribute(k);
    return on;
  }
  get id() {
    return this.getAttribute("id") || "";
  }
  set id(v) {
    this.setAttribute("id", v);
  }
  /** Os data-…: o data-inicio-fechado é o dataset.inicioFechado. */
  get dataset() {
    const attr = (k) => `data-${String(k).replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}`;
    return new Proxy({}, { get: (_, k) => this.getAttribute(attr(k)) ?? undefined, set: (_, k, v) => (this.setAttribute(attr(k), v), true), has: (_, k) => this.hasAttribute(attr(k)) });
  }
  get className() {
    return this.getAttribute("class") || "";
  }
  set className(v) {
    this.setAttribute("class", v);
  }
  get classList() {
    const read = () => this.className.split(/\s+/).filter(Boolean);
    const write = (l) => this.setAttribute("class", l.join(" "));
    return {
      contains: (c) => read().includes(c),
      add: (...cs) => write([...new Set([...read(), ...cs])]),
      remove: (...cs) => write(read().filter((x) => !cs.includes(x))),
      toggle: (c, on = !read().includes(c)) => (write(on ? [...new Set([...read(), c])] : read().filter((x) => x !== c)), on),
    };
  }
  get style() {
    return (this._estilo ||= readStyle(this.getAttribute("style")));
  }
  get hidden() {
    return this.hasAttribute("hidden");
  }
  set hidden(v) {
    this.toggleAttribute("hidden", !!v);
  }
  get disabled() {
    return this.hasAttribute("disabled");
  }
  set disabled(v) {
    this.toggleAttribute("disabled", !!v);
  }
  get readOnly() {
    return this.hasAttribute("readonly");
  }
  get name() {
    return this.getAttribute("name") || "";
  }
  get form() {
    return this.localName === "form" ? null : this.closest("form");
  }
  get title() {
    return this.getAttribute("title") || "";
  }
  set title(v) {
    this.setAttribute("title", v);
  }
  get type() {
    return (this.getAttribute("type") || (this.localName === "button" ? "submit" : this.localName === "input" ? "text" : "")).toLowerCase();
  }
  set type(v) {
    this.setAttribute("type", v);
  }
  get htmlFor() {
    return this.getAttribute("for") || "";
  }
  get value() {
    if (this._value != null) return this._value;
    return this.localName === "textarea" ? this.textContent : this.getAttribute("value") || "";
  }
  set value(v) {
    this._value = String(v);
  }
  get checked() {
    return this._marcado != null ? this._marcado : this.hasAttribute("checked");
  }
  set checked(v) {
    this._marcado = !!v;
  }
  get selectedOptions() {
    const ops = this.querySelectorAll("option");
    const sel = ops.filter((o) => o.hasAttribute("selected"));
    return sel.length ? sel : ops.slice(0, 1);
  }
  get isContentEditable() {
    const c = this.closest("[contenteditable]");
    return !!c && c.getAttribute("contenteditable") !== "false";
  }
  get tabIndex() {
    const t = this.getAttribute("tabindex");
    if (t != null && /^\s*-?\d+\s*$/.test(t)) return parseInt(t, 10);
    return NATIVES.has(this.localName) || (this.localName === "a" && this.hasAttribute("href")) ? 0 : -1;
  }
  set tabIndex(v) {
    this.setAttribute("tabindex", String(v));
  }
  get innerHTML() {
    return this.textContent;
  }
  set innerHTML(h) {
    for (const n of [...this.childNodes]) this.removeChild(n);
    build(String(h), this);
  }
  get previousElementSibling() {
    const p = this.parentNode;
    if (!p) return null;
    const siblings = p.children;
    return siblings[siblings.indexOf(this) - 1] || null;
  }
  get nextElementSibling() {
    const p = this.parentNode;
    if (!p) return null;
    const siblings = p.children;
    return siblings[siblings.indexOf(this) + 1] || null;
  }
  after(...ns) {
    const p = this.parentNode;
    const ref = p.childNodes[p.childNodes.indexOf(this) + 1] || null;
    for (const n of ns) p.insertBefore(typeof n === "string" ? new Text(n) : n, ref);
  }
  before(...ns) {
    for (const n of ns) this.parentNode.insertBefore(typeof n === "string" ? new Text(n) : n, this);
  }
  remove() {
    if (this.parentNode) this.parentNode.removeChild(this);
  }
  matches(sel) {
    return homeList(this, compileSrc(sel), this);
  }
  closest(sel) {
    const l = compileSrc(sel);
    for (let n = this; n && n.nodeType === 1; n = n.parentNode) if (homeList(n, l, n)) return n;
    return null;
  }
  attachShadow() {
    this.shadowRoot = new Root(this);
    return this.shadowRoot;
  }
  getBoundingClientRect() {
    const [left, top, width, height] = (this.getAttribute("pos") || "0 0 100 40").trim().split(/\s+/).map(Number);
    return { left, top, width, height, x: left, y: top, right: left + width, bottom: top + height };
  }
  getClientRects() {
    if (!this.isConnected) return [];
    for (let n = this; n; n = n.parentNode || n.host) if (n.nodeType === 1 && (n.hidden || n.style.display === "none")) return [];
    return [this.getBoundingClientRect()];
  }
  /** O foco: só no que pode ter (um campo, um botão, um link, um tabindex), como no navegador. */
  focus() {
    if (!current) return;
    const can = (NATIVES.has(this.localName) && !this.disabled) || (this.localName === "a" && this.hasAttribute("href")) || this.hasAttribute("tabindex") || this.isContentEditable;
    if (!can || current.doc._foco === this) return;
    const before = current.doc._foco;
    current.doc._foco = this;
    this.focos = (this.focos || 0) + 1;
    if (before) before.dispatchEvent(new Event("focusout", { bubbles: true, composed: true, relatedTarget: this }));
    this.dispatchEvent(new Event("focusin", { bubbles: true, composed: true, relatedTarget: before }));
  }
  blur() {
    if (!current || current.doc._foco !== this) return;
    current.doc._foco = null;
    this.dispatchEvent(new Event("focusout", { bubbles: true, composed: true }));
  }
  setSelectionRange(start, end) {
    this.selecao = [start, end];
  }
  click() {
    if (this.disabled) return;
    this.dispatchEvent(new Event("click", { bubbles: true, composed: true, button: 0 }));
  }
  scrollIntoView(o) {
    this.rolou = o === undefined ? true : o;
  }
  /** A rolagem de dentro (scrollTo e scrollBy, com números ou {left, top}). */
  scrollTo(a, b) {
    const o = a && typeof a === "object" ? a : { left: a, top: b };
    if (o.left != null) this.scrollLeft = o.left;
    if (o.top != null) this.scrollTop = o.top;
  }
  scrollBy(a, b) {
    const o = a && typeof a === "object" ? a : { left: a, top: b };
    this.scrollTo({ left: (this.scrollLeft || 0) + (o.left || 0), top: (this.scrollTop || 0) + (o.top || 0) });
  }
}

/** O elemento com o foco visto de uma raiz: o host do Shadow DOM, na raiz de fora. */
function seen(focus, root) {
  for (let n = focus; n; ) {
    const r = n.getRootNode();
    if (r === root) return n;
    n = r.host || null;
  }
  return null;
}

class Root extends No {
  constructor(host) {
    super(11);
    this.host = host;
  }
  get activeElement() {
    return current ? seen(current.doc._foco, this) : null;
  }
  elementFromPoint(x, y) {
    return deCima(this, x, y);
  }
}

class Document extends No {
  constructor() {
    super(9);
    this._foco = null;
    this.documentElement = this.appendChild(new Element("html"));
    this.head = this.documentElement.appendChild(new Element("head"));
    this.body = this.documentElement.appendChild(new Element("body"));
  }
  get activeElement() {
    return seen(this._foco, this) || this.body;
  }
  elementFromPoint(x, y) {
    return deCima(this, x, y);
  }
  get scrollingElement() {
    return this.documentElement;
  }
  createElement(tag) {
    return new Element(tag);
  }
  createTextNode(t) {
    return new Text(t);
  }
  getElementById(id) {
    return this._all.find((e) => e.id === id) || null;
  }
  // o que o Lit procura quando carrega
  createTreeWalker() {
    return {};
  }
  createComment(t = "") {
    return new Text(t);
  }
  importNode(n) {
    return n;
  }
}

// ------------------------------------------------------------------ o HTML curto

const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };
const decode = (s) => s.replace(/&(\w+);/g, (m, n) => ENT[n] ?? m);
function build(h, parent) {
  const re = /<!--[\s\S]*?-->|<\/([\w-]+)\s*>|<([\w-]+)((?:\s+[^\s=/>]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>"'][^\s>]*))?)*)\s*(\/?)>|([^<]+)/g;
  let here = parent;
  let m;
  while ((m = re.exec(h))) {
    if (m[1]) {
      for (let n = here; n && n !== parent; n = n.parentNode)
        if (n.localName === m[1].toLowerCase()) {
          here = n.parentNode;
          break;
        }
    } else if (m[2]) {
      const el = new Element(m[2]);
      for (const a of m[3].matchAll(/([^\s=/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g)) el._attrs.set(a[1].toLowerCase(), decode(a[2] ?? a[3] ?? a[4] ?? ""));
      here.appendChild(el);
      if (!m[4] && !EMPTIES.has(el.localName)) here = el;
    } else if (m[5]) here.appendChild(new Text(decode(m[5])));
  }
}

// ------------------------------------------------------------------ o MutationObserver

class Watcher {
  constructor(fn) {
    this.fn = fn;
    this.alvos = [];
    this.fila = [];
  }
  observe(target, op = {}) {
    this.alvos.push({ alvo: target, op });
    if (current) current.observadores.add(this);
  }
  disconnect() {
    this.alvos = [];
  }
  takeRecords() {
    return this.fila.splice(0);
  }
}
function changed(no, kind, attr) {
  if (!current) return;
  for (const ob of current.observadores)
    for (const { alvo: target, op } of ob.alvos) {
      if (!(target === no || (op.subtree && target.contains(no)))) continue;
      if (kind === "childList" && !op.childList) continue;
      if (kind === "attributes" && (!(op.attributes || op.attributeFilter) || (op.attributeFilter && !op.attributeFilter.includes(attr)))) continue;
      ob.fila.push({ type: kind, target: no, attributeName: attr || null });
      if (!ob.agendado) {
        ob.agendado = true;
        queueMicrotask(() => {
          ob.agendado = false;
          const r = ob.fila.splice(0);
          if (r.length && ob.alvos.length) ob.fn(r, ob);
        });
      }
      break;
    }
}

// ------------------------------------------------------------------ a janela

class Dialog extends Target {
  constructor(doc, mediaList) {
    super();
    this.document = doc;
    this.midias = mediaList; // as consultas do matchMedia que valem (o computador: "(hover: hover) and (pointer: fine)")
    this.innerWidth = 1280;
    this.innerHeight = 800;
    this.scrollY = 0;
    this.parent = this;
    this.top = this;
    this.location = { origin: "http://localhost:8099", pathname: "/", href: "http://localhost:8099/" };
    this.abertas = [];
    this.HTMLElement = Element;
    this.history = { state: null, avancos: 0, voltas: 0, forward: () => this.history.avancos++, back: () => this.history.voltas++, pushState() {}, replaceState() {} };
  }
  matchMedia(q) {
    return { matches: this.midias.includes(q), media: q, addEventListener() {}, removeEventListener() {} };
  }
  open(...args) {
    this.abertas.push(args);
    return null;
  }
  scrollTo(x, y) {
    this.scrollY = y;
  }
  setTimeout(fn, ms) {
    return setTimeout(fn, ms);
  }
}

/** O que está por cima num ponto da tela: o último dos que dizem onde estão (pos) e se veem. */
function deCima(root, x, y) {
  const at = (e) => { const r = e.getBoundingClientRect(); return x >= r.left && x < r.right && y >= r.top && y < r.bottom; };
  return root._all.filter((e) => e.hasAttribute("pos") && e.getClientRects().length && at(e)).pop() || null;
}

/** O estilo calculado: o visibility vem de fora para dentro; o fundo e o display, do style do próprio elemento. */
function styleOf(el) {
  let visibility = "visible";
  for (let n = el; n; n = n.parentNode || n.host)
    if (n.nodeType === 1 && n.style.visibility) {
      visibility = n.style.visibility;
      break;
    }
  return { visibility, display: el.style.display || "block", backgroundColor: el.style.backgroundColor || "rgba(0, 0, 0, 0)", overflowY: el.style.overflowY || "visible", getPropertyValue: (k) => el.style.getPropertyValue(k) };
}

export { Element, Event, No, Root };

/**
 * Uma página nova no globalThis (o window, o document e os nomes que os arquivos da tela usam), no lugar da de antes.
 * computador: true põe o mouse ("(hover: hover) and (pointer: fine)"); celular: true, o dedo
 * ("(hover: none) and (pointer: coarse)").
 */
export function newPage({ computador: computer = true, celular: phone = false } = {}) {
  const doc = new Document();
  const mediaList = [];
  if (computer && !phone) mediaList.push("(hover: hover) and (pointer: fine)");
  if (phone) mediaList.push("(hover: none) and (pointer: coarse)");
  const win = new Dialog(doc, mediaList);
  const queue = [];
  current = { doc, win, observadores: new Set() };
  Object.assign(globalThis, {
    window: win,
    document: doc,
    history: win.history,
    Node: No,
    Element: Element,
    HTMLElement: Element,
    CustomEvent: CustomEvento,
    MutationObserver: Watcher,
    getComputedStyle: styleOf,
    matchMedia: (q) => win.matchMedia(q),
    requestAnimationFrame: (fn) => queue.push(fn),
  });
  globalThis.customElements ??= { define() {}, get() {} };
  const p = {
    doc,
    win,
    /** Os elementos do HTML dentro de onde (o body, se não vier); devolve o primeiro. */
    html(h, where = doc.body) {
      const before = where.children.length;
      build(h, where);
      return where.children[before] || null;
    },
    /** O elemento com o foco, também dentro do Shadow DOM. */
    ativo: () => doc._foco || doc.body,
    /** O keydown no elemento com o foco, como o navegador manda (sobe até a janela). */
    tecla(key, mods = {}) {
      const ev = new Event("keydown", { bubbles: true, composed: true, key, ...mods });
      (doc._foco || doc.body).dispatchEvent(ev);
      return ev;
    },
    /** Um evento de ponteiro (pointerdown, pointerover…) num elemento. */
    ponteiro(kind, el, mods = {}) {
      const ev = new Event(kind, { bubbles: true, composed: true, pointerType: "mouse", button: 0, ...mods });
      el.dispatchEvent(ev);
      return ev;
    },
    /** Um evento qualquer num elemento (o auxclick, o mousedown…). */
    evento(kind, el, mods = {}) {
      const ev = new Event(kind, { bubbles: true, composed: true, ...mods });
      el.dispatchEvent(ev);
      return ev;
    },
    /** Roda o que o requestAnimationFrame recebeu (e o que ele pedir de novo, até 10 vezes). */
    quadros() {
      for (let i = 0; i < 10 && queue.length; i++) queue.splice(0).forEach((fn) => fn(0));
    },
  };
  return p;
}

// ------------------------------------------------------------------ um modelo do Lit (o html``) sem desenhar

/**
 * {html, fns}: o modelo como texto, como o navegador o teria: cada @evento=${fn} vira data-on-evento="n" (fns[n]); o
 * .prop=${v} vira prop="v"; o ?bool=${v}, bool (só quando vale); um atributo sem aspas ganha as aspas; os ícones (o
 * unsafeSVG) e o nothing, nada.
 */
export function draw(view) {
  const fns = [];
  const quotes = (v) => String(v ?? "").replace(/"/g, "&quot;");
  const goTo = (x) => {
    if (x == null || typeof x === "boolean" || typeof x === "symbol" || typeof x === "function") return "";
    if (Array.isArray(x)) return x.map(goTo).join("");
    if (typeof x !== "object") return String(x);
    if (!("strings" in x && "values" in x)) return "";
    let s = "";
    const strings = [...x.strings];
    strings.forEach((str, i) => {
      s += str;
      if (i >= x.values.length) return;
      const v = x.values[i];
      if (s.lastIndexOf("<") <= s.lastIndexOf(">")) return void (s += goTo(v)); // entre as marcas: o conteúdo
      const b = /([@.?])([\w-]+)=(["']?)$/.exec(s);
      if (b) {
        s = s.slice(0, b.index);
        if (b[3] && strings[i + 1].startsWith(b[3])) strings[i + 1] = strings[i + 1].slice(1);
        if (b[1] === "@") {
          fns.push(v);
          s += `data-on-${b[2]}="${fns.length - 1}"`;
        } else if (b[1] === ".") s += `${b[2]}="${quotes(v)}"`;
        else if (v) s += b[2];
      } else s += s.endsWith("=") ? `"${quotes(typeof v === "object" ? "" : v)}"` : quotes(typeof v === "object" ? "" : v);
    });
    return s;
  };
  return { html: goTo(view), fns };
}

/** O que a pessoa lê num modelo do Lit: sem as marcas, um espaço entre as palavras. */
export const textOf = (view) => draw(view).html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();

/**
 * Os elementos de um modelo do Lit que respondem a um evento: [{tag, classe, aria, texto, fn, on}] (o texto até o fim do
 * elemento; on: todos os eventos dele).
 */
export function buttonsOf(view, event = "click") {
  const { html, fns } = draw(view);
  const out = [];
  for (const m of html.matchAll(/<([\w-]+)((?:[^>"']|"[^"]*"|'[^']*')*)>/g)) {
    const on = {};
    for (const h of m[2].matchAll(/data-on-([\w-]+)="(\d+)"/g)) on[h[1]] = fns[+h[2]];
    if (!on[event]) continue;
    const end = html.indexOf(`</${m[1]}>`, m.index + m[0].length);
    const inside = end > 0 ? html.slice(m.index + m[0].length, end) : "";
    const attr = (k) => (new RegExp(`(?:^|\\s)${k}="([^"]*)"`).exec(m[2]) || [])[1] || "";
    out.push({ tag: m[1], classe: attr("class"), aria: attr("aria-label"), texto: inside.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim(), fn: on[event], on });
  }
  return out;
}
