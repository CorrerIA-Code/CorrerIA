// O texto dos botões que nunca corta, numa página de mentira (tests/_page.mjs) com uma medida de mentira: a largura do texto é o número de letras
// vezes a letra, o ícone soma 20 px e, com a linha de baixo, conta a palavra mais comprida. e, com o print do Adicionar e abrir outro sem o ícone:
// "Botões devem ter ícone" (o ícone sai só depois da letra até 80%). Igual nos três apps em Lit.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { newPage, Element, Event } from "./_page.mjs";

let p = newPage();
await import("../frontend/src/shared/no-clipping.js");
const { semCorte: noCut } = window;

// ------------------------------------------------------------------ a medida de mentira
const fontOf = (b) => parseFloat(b.style.getPropertyValue("font-size")) || +(b.getAttribute("fs") || 16);
const width = (t, fs) => t.length * fs * 0.6;
function measure(el) {
  const b = el.closest("button") || el;
  const fs = fontOf(b);
  const t = el.textContent.trim();
  const ic = el === b && b.querySelector("svg") && !b.classList.contains("choice-no-ic") ? 20 : 0;
  if (b.classList.contains("choice-part")) return 0;
  if (b.classList.contains("choice-wrap")) return Math.max(0, ...t.split(/\s+/).map((w) => width(w, fs))) + ic;
  return width(t, fs) + ic;
}
function ownHeight(el) {
  const q = el.classList && el.classList.contains("choice-wrap") && !el.style.getPropertyValue("font-size") ? el.getAttribute("ohq") : null;
  return +(inRow(el, "ohl") ?? q ?? el.getAttribute("oh") ?? 40);
}
// numa linha só (.choice-line no pai): a largura wl e a altura ohl, quando vierem
const inRow = (el, a) => (el.parentNode && el.parentNode.classList && el.parentNode.classList.contains("choice-line") ? el.getAttribute(a) : null);
Object.defineProperties(Element.prototype, {
  clientWidth: { configurable: true, get() { return +(inRow(this, "wl") || this.getAttribute("w") || (this.localName === "button" ? 100 : 0)); } },
  scrollWidth: { configurable: true, get() { const cw = this.clientWidth; return this.localName === "button" || this.hasAttribute("w") ? Math.max(cw, Math.ceil(measure(this))) : cw; } },
  clientHeight: { configurable: true, get() { return +(this.getAttribute("h") || 40); } },
  scrollHeight: { configurable: true, get() { return +(this.getAttribute("sh") || this.getAttribute("h") || 40); } },
  // ohq: a altura na linha de baixo com a letra de sempre (o nome pede mais linhas do que cabem); numa fileira com
  // «estica» (a grade que estica a linha), cada botão tem a altura do mais alto
  offsetHeight: { configurable: true, get() {
    const parent = this.parentNode;
    if (this.localName === "button" && parent && parent.hasAttribute && parent.hasAttribute("estica")) return Math.max(...parent.children.map(ownHeight));
    return ownHeight(this);
  } },
});
// o estilo de mentira guarda a prioridade (o !important)
const styleOf = Object.getOwnPropertyDescriptor(Element.prototype, "style").get;
Object.defineProperty(Element.prototype, "style", {
  configurable: true,
  get() {
    const st = styleOf.call(this);
    if (!st.getPropertyPriority) {
      const prio = {};
      const set = st.setProperty;
      st.setProperty = (k, v, pr) => { prio[k] = pr || ""; set(k, v); };
      st.getPropertyPriority = (k) => prio[k] || "";
    }
    return st;
  },
});

/** Uma página nova com o getComputedStyle que diz a letra do botão. */
function page() {
  p = newPage();
  const before = globalThis.getComputedStyle;
  globalThis.getComputedStyle = (el) => ({ ...before(el), fontSize: fontOf(el) + "px" });
  return p;
}
const lane = (names, { w = 100, fs = 16, ic = true, attrs = "" } = {}) =>
  `<div class="seg">${names.map((n) => `<button w="${w}" fs="${fs}" ${attrs}>${ic ? "<svg></svg>" : ""}${n}</button>`).join("")}</div>`;
const buttons = (root) => root.querySelectorAll(".seg > button");
const clipped = (root) => buttons(root).filter((b) => noCut.corta(b)).map((b) => b.textContent.trim());

describe("semcorte: o corte", () => {
  it("corta quando o texto passa da largura; escondido, sem texto ou com folga, não", () => {
    page();
    const b = p.html(`<button w="40" fs="16">Lançamentos</button>`);
    assert.equal(noCut.corta(b), true);
    b.setAttribute("w", "200");
    assert.equal(noCut.corta(b), false);
    b.hidden = true;
    assert.equal(noCut.corta(b), false, "escondido");
    const topEdge = p.html(`<button w="200" h="40" sh="80">Oi</button>`);
    assert.equal(noCut.corta(topEdge), true, "o texto passa da altura");
  });

  it("uma parte de dentro que corta (o «…»), menos o ícone e o que é marcado como fora", () => {
    page();
    const b = p.html(`<button w="300"><span w="20">Recebimento</span></button>`);
    assert.equal(noCut.corta(b), true);
    const outside = p.html(`<button w="300"><span w="20" data-sc-fora>Recebimento</span><svg><g w="2">x</g></svg></button>`);
    assert.equal(noCut.corta(outside), false);
  });
});

describe("semcorte: os passos da fileira", () => {
  it("1: a linha de baixo, com o ícone e a altura de antes como mínima", () => {
    page();
    // «Pagar e receber» (15 × 9,6 + 20 = 164) não cabe em 100; na linha de baixo, a palavra maior com o ícone (87,2) cabe
    p.html(lane(["Pagar e receber", "Tudo"], { w: 100 }));
    assert.deepEqual(clipped(document), ["Pagar e receber"]);
    assert.equal(noCut.conferir(document), 1);
    const [b] = buttons(document);
    assert.ok(b.classList.contains("choice-wrap"));
    assert.ok(!buttons(document).some((x) => x.classList.contains("choice-no-ic")), "o ícone fica");
    assert.equal(b.style.getPropertyValue("min-height"), "40px");
    assert.equal(b.style.getPropertyPriority("min-height"), "important");
    assert.equal(b.style.getPropertyValue("font-size"), "", "a letra fica");
    assert.deepEqual(clipped(document), []);
    assert.ok(document.head.querySelector("style[data-semcorte]"), "o estilo no head");
  });

  it("2: a letra diminui de 5% em 5% até caber, com o ícone", () => {
    page();
    // «Lançamentos» com 16 px e o ícone: 125,6; em 120 cabe com 95% (100,32 + 20)
    p.html(lane(["Lançamentos", "Fluxo"], { w: 120 }));
    noCut.conferir(document);
    const [b, f] = buttons(document);
    assert.equal(b.style.getPropertyValue("font-size"), "15.20px");
    assert.equal(f.style.getPropertyValue("font-size"), "15.20px", "a fileira toda com a mesma letra");
    assert.ok(!buttons(document).some((x) => x.classList.contains("choice-no-ic")), "o ícone fica");
    assert.deepEqual(clipped(document), []);
  });

  it("2: na linha de baixo, mais linhas do que a altura de antes também é cortar", () => {
    page();
    // na linha de baixo com a letra de sempre, o botão iria a 60 px: a letra diminui até voltar aos 40
    p.html(lane(["Pagar e receber"], { w: 100, attrs: 'ohq="60"' }));
    noCut.conferir(document);
    const [b] = buttons(document);
    assert.equal(b.style.getPropertyValue("font-size"), "15.20px");
    assert.ok(!b.classList.contains("choice-no-ic"));
    assert.equal(noCut.corta(b), false);
  });

  it("1: as alturas de antes medidas antes de mudar um botão, também numa fileira esticada", () => {
    page();
    // Na grade que estica, o «Pagar e receber» na linha de baixo vai a 56 px e leva o «Banco» junto: o Banco guardava 56 como a altura de antes, a
    // fileira ficava presa em 56 e o Pagar e receber, sempre «mais alto que antes», perdia o ícone e a palavra. Medidas antes, as duas ficam com 40,
    // e a letra resolve.
    p.html(`<div class="seg" estica><button w="100" fs="16" ohq="56"><svg></svg>Pagar e receber</button><button w="100" fs="16"><svg></svg>Banco</button></div>`);
    noCut.conferir(document);
    const [a, b] = buttons(document);
    assert.equal(a.style.getPropertyValue("min-height"), "40px");
    assert.equal(b.style.getPropertyValue("min-height"), "40px", "a altura de antes do Banco");
    assert.equal(a.style.getPropertyValue("font-size"), "15.20px");
    assert.ok(!buttons(document).some((x) => x.classList.contains("choice-no-ic") || x.classList.contains("choice-part")), "o ícone e a palavra ficam");
    assert.deepEqual(clipped(document), []);
  });

  it("3: sem o ícone, a fileira toda, só depois da letra em 80%; sem ele, a letra volta ao maior tamanho que cabe", () => {
    page();
    // «Categoria» em 88: com o ícone, nem com 80% (69,12 + 20); sem ele, cabe com a letra de sempre (86,4)
    const cat = p.html(lane(["Categoria", "Cômodo"], { w: 88 }));
    // «Lançamentos» em 96: com o ícone, nem com 80% (84,48 + 20); sem ele, cabe com 90% (95,04)
    const lan = p.html(lane(["Lançamentos", "Fluxo"], { w: 96 }));
    noCut.conferir(document);
    const letters = (f) => f.querySelectorAll("button").map((b) => b.style.getPropertyValue("font-size"));
    assert.deepEqual(letters(cat), ["16.00px", "16.00px"], "a letra de sempre: ficava em 12,8 px sem precisar");
    assert.deepEqual(letters(lan), ["14.40px", "14.40px"]);
    assert.ok(buttons(document).every((x) => x.classList.contains("choice-no-ic")), "a fileira toda sem o ícone");
    assert.ok(!buttons(document).some((x) => x.classList.contains("choice-part")));
    assert.deepEqual(clipped(document), []);
    // só subindo: um nome maior entrou na fileira sem os ícones: a letra desce de novo antes de a palavra quebrar
    p.html(`<button w="96" fs="16"><svg></svg>Recebimentos</button>`, lan);
    noCut.conferir(document, false);
    assert.deepEqual(letters(lan), ["12.80px", "12.80px", "12.80px"], "a 12,8 px, «Recebimentos» (92,16) cabe");
    assert.ok(lan.querySelectorAll("button").every((x) => x.classList.contains("choice-no-ic") && !x.classList.contains("choice-part")));
    assert.deepEqual(clipped(document), []);
  });

  it("2: com o ícone, a letra para nos 12 px; sem ele, só passa disso para não partir uma palavra", () => {
    page();
    // «Lançamentos» com 14 px: 92,4, mais 20 do ícone. Em 100, cabe com o ícone e 12 px (99,2)
    const one = p.html(lane(["Lançamentos", "Fluxo"], { w: 100, fs: 14 }));
    // em 95 cabia com o ícone e 11,2 px (93,92): agora o ícone sai, e a letra volta aos 14
    const two = p.html(lane(["Lançamentos", "Fluxo"], { w: 95, fs: 14 }));
    // em 75, nem sem o ícone cabe com 12 (79,2): vai a 11,2 (73,92), e a palavra fica inteira
    const threeItems = p.html(lane(["Lançamentos", "Fluxo"], { w: 75, fs: 14 }));
    // a letra que já é de 12 px não diminui com o ícone
    const four = p.html(lane(["Lançamentos", "Fluxo"], { w: 95, fs: 12 }));
    noCut.conferir(document);
    const how = (f) => f.querySelectorAll("button").map((b) => [b.style.getPropertyValue("font-size"), b.classList.contains("choice-no-ic"), b.classList.contains("choice-part")]);
    assert.deepEqual(how(one), [["12.00px", false, false], ["12.00px", false, false]]);
    assert.deepEqual(how(two), [["14.00px", true, false], ["14.00px", true, false]]);
    assert.deepEqual(how(threeItems), [["11.20px", true, false], ["11.20px", true, false]]);
    assert.deepEqual(how(four), [["", true, false], ["", true, false]]);
    assert.deepEqual(clipped(document), []);
  });

  it("4: até 80% e sem o ícone; se ainda não cabe, a palavra quebra", () => {
    page();
    p.html(lane(["Lançamentos"], { w: 40 }));
    noCut.conferir(document);
    const [b] = buttons(document);
    assert.equal(b.style.getPropertyValue("font-size"), "12.80px");
    assert.ok(b.classList.contains("choice-no-ic"));
    assert.ok(b.classList.contains("choice-part"));
    assert.deepEqual(clipped(document), []);
  });

  it("sem a altura e sem a letra medidas, sobe assim mesmo", () => {
    page();
    globalThis.getComputedStyle = () => ({ fontSize: "" });
    p.html(lane(["Lançamentos"], { w: 40, attrs: 'oh="0"' }));
    noCut.conferir(document);
    const [b] = buttons(document);
    assert.equal(b.style.getPropertyValue("min-height"), "");
    assert.equal(b.style.getPropertyValue("font-size"), "");
    assert.ok(b.classList.contains("choice-part"));
  });

  it("do começo (a largura mudou): volta ao de antes, com o estilo de antes; sem ele, só sobe", () => {
    page();
    p.html(`<div class="seg"><button w="40" fs="16" style="font-size: 16px; min-height: 30px">Lançamentos</button></div>`);
    noCut.conferir(document);
    const [b] = buttons(document);
    assert.ok(b.classList.contains("choice-part"));
    b.setAttribute("w", "300");
    noCut.conferir(document, false);
    assert.ok(b.classList.contains("choice-part"), "sem o do começo, fica como estava");
    noCut.conferir(document);
    assert.equal(b.className, "", "do começo, sem as classes");
    assert.equal(b.style.getPropertyValue("font-size"), "16px", "a letra de antes");
    assert.equal(b.style.getPropertyValue("min-height"), "30px", "a altura de antes");
  });

  it("um botão sem texto ou marcado como fora fica de fora (e volta ao de antes)", () => {
    page();
    p.html(lane(["Lançamentos"], { w: 40 }));
    noCut.conferir(document);
    const [b] = buttons(document);
    b.setAttribute("data-sc-fora", "");
    noCut.conferir(document, false);
    assert.equal(b.className, "");
    p.html(`<div class="seg"><button w="10"><svg></svg></button></div>`);
    assert.equal(noCut.conferir(document), 0);
  });
});

describe("semcorte: numa linha quando cabe", () => {
  const grid = (n, { extra = "", attrs = "", d = "grid" } = {}) =>
    `<div class="chip-row" style="display: ${d}" ${extra}>${Array.from({ length: n }, (_, i) =>
      `<button class="pick" fs="10" pos="${(i % 4) * 110} ${Math.floor(i / 4) * 50} 100 40" ${attrs}>Opção ${i + 1}</button>`).join("")}</div>`;
  const big = () => { page(); window.midias.push("(min-width: 1000px)"); };

  it("com 1000 px ou mais, a grade que quebrou vira uma linha só, sem contar como ajudada", () => {
    big();
    const g = p.html(grid(6));
    assert.equal(noCut.conferir(document), 0);
    assert.ok(g.classList.contains("choice-line"));
    assert.equal(g.style.getPropertyValue("--choice-n"), "6");
    assert.equal(g.querySelector("button").className, "pick", "os botões como estão");
  });

  it("não vai: um nome que corta, um botão mais alto, já numa linha, mais de 8, outra coisa no meio, sem grade, de fora", () => {
    big();
    const cuts = p.html(grid(6, { attrs: 'wl="20"' }));
    const topEdge = p.html(grid(6, { attrs: 'ohl="80"' }));
    const justOne = p.html(grid(3));
    const many = p.html(grid(9));
    const mixed = p.html(`<div class="chip-row" style="display: grid"><button class="pick" pos="0 0 100 40">A</button><input><button class="pick" pos="0 50 100 40">B</button></div>`);
    const block = p.html(grid(6, { d: "block" }));
    const outside = p.html(grid(6, { extra: "data-choice-grid" }));
    const flex = p.html(grid(6, { d: "inline-grid" }));
    noCut.conferir(document);
    for (const [g, name] of [[cuts, "corta"], [topEdge, "alto"], [justOne, "uma só"], [many, "9"], [mixed, "misto"], [block, "bloco"], [outside, "fora"]])
      assert.ok(!g.classList.contains("choice-line"), name);
    assert.equal(cuts.style.getPropertyValue("--choice-n"), "", "voltou");
    assert.ok(flex.classList.contains("choice-line"), "inline-grid também");
  });

  it("no celular, não; a largura mudou: confere do começo", () => {
    page();
    const g = p.html(grid(6));
    noCut.conferir(document);
    assert.ok(!g.classList.contains("choice-line"));
    window.midias.push("(min-width: 1000px)");
    noCut.conferir(document);
    assert.ok(g.classList.contains("choice-line"));
    window.midias.pop();
    noCut.conferir(document);
    assert.ok(!g.classList.contains("choice-line"), "a tela ficou pequena: sai");
  });

  it("só subindo: fica enquanto cabe, acompanha um botão novo e sai se um corta ou se não pode mais", () => {
    big();
    const g = p.html(grid(5));
    noCut.conferir(document);
    assert.ok(g.classList.contains("choice-line"));
    p.html(`<button class="pick" fs="10" pos="0 0 100 40">Mais</button>`, g);
    noCut.conferir(document, false);
    assert.equal(g.style.getPropertyValue("--choice-n"), "6");
    g.querySelector("button").setAttribute("wl", "10");
    noCut.conferir(document, false);
    assert.ok(!g.classList.contains("choice-line"), "um nome cortou");
    const h = p.html(grid(5));
    noCut.conferir(document, false);
    assert.ok(h.classList.contains("choice-line"));
    h.setAttribute("data-choice-grid", "");
    noCut.conferir(document, false);
    assert.ok(!h.classList.contains("choice-line"), "não pode mais");
  });

  it("sem o matchMedia e com os botões soltos na raiz, nada", () => {
    page();
    window.matchMedia = undefined;
    const g = p.html(grid(6));
    noCut.conferir(document);
    assert.ok(!g.classList.contains("choice-line"));
    const host = p.html("<app-teste></app-teste>");
    const root = host.attachShadow({ mode: "open" });
    p.html(`<button class="pick" pos="0 0 100 40">A</button><button class="pick" pos="0 50 100 40">B</button>`, root);
    window.matchMedia = () => ({ matches: true });
    assert.equal(noCut.conferir(root), 0);
  });
});

describe("semcorte: a última sozinha", () => {
  // quatro por linha, com 110 px de uma a outra
  const grid = (n, { extra = "", d = "grid", cls = "pick" } = {}) =>
    `<div style="display: ${d}" ${extra}>${Array.from({ length: n }, (_, i) =>
      `<button class="${cls}" fs="10" pos="${(i % 4) * 110} ${Math.floor(i / 4) * 50} 100 40">Opção ${i + 1}</button>`).join("")}</div>`;
  const so = (g) => g.querySelectorAll("button").map((b, i) => (b.classList.contains("choice-only") ? i + 1 : 0)).filter(Boolean);

  it("a escolha que sobra sozinha na última linha vai até a borda; com duas, ou numa linha só, não", () => {
    page();
    const five = p.html(grid(5)), nine = p.html(grid(9, { d: "inline-grid" })), sixItems = p.html(grid(6)), four = p.html(grid(4));
    noCut.conferir(document);
    assert.deepEqual([so(five), so(nine), so(sixItems), so(four)], [[5], [9], [], []]);
    assert.match(document.head.querySelector("style[data-semcorte]").textContent, /\.choice-only \{ grid-column: 1 \/ -1 !important; \}/);
  });

  it("não: os botões de ação, a grade marcada, as abas, sem grade, uma por linha, outra coisa no meio", () => {
    page();
    const gs = [grid(5, { cls: "btn" }), grid(5, { cls: "pick ghost" }), grid(5, { extra: "data-choice-grid" }), grid(5, { extra: 'role="tablist"' }), grid(5, { d: "block" }),
      `<div style="display: grid">${[0, 1, 2].map((i) => `<button class="pick" pos="0 ${i * 50} 100 40">Uma ${i}</button>`).join("")}</div>`,
      grid(5).replace("</div>", "<input></div>")].map((h) => p.html(h));
    noCut.conferir(document);
    assert.deepEqual(gs.map(so), gs.map(() => []));
  });

  it("um botão novo na mesma linha: a última volta ao tamanho das outras; a largura que muda confere do começo", () => {
    page();
    const g = p.html(grid(5));
    noCut.conferir(document);
    noCut.conferir(document, false);
    assert.deepEqual(so(g), [5], "com os mesmos botões, fica");
    p.html(`<button class="pick" fs="10" pos="110 50 100 40">Nova</button>`, g);
    noCut.conferir(document, false);
    assert.deepEqual(so(g), []);
    p.html(["220 50", "330 50", "0 100"].map((o, i) => `<button class="pick" fs="10" pos="${o} 100 40">Mais ${i}</button>`).join(""), g);
    noCut.conferir(document, false);
    assert.deepEqual(so(g), [9]);
    // numa linha só (o computador): sai
    window.midias.push("(min-width: 1000px)");
    g.querySelectorAll("button").slice(6).forEach((b) => b.remove());
    noCut.conferir(document);
    assert.deepEqual([so(g), g.classList.contains("choice-line")], [[], true]);
  });
});

// com 2 anos de uso, as 2.500 ofertas do EconomIA paravam a tela por mais de um minuto: medir um botão que o navegador não
// montou (content-visibility: auto) obriga a montar o pedaço dele
describe("semcorte: longe da tela", () => {
  it("o que está longe ou numa tela escondida não é medido; ao chegar perto, sim", async () => {
    page();
    window.requestAnimationFrame = globalThis.requestAnimationFrame;
    const before = globalThis.getComputedStyle;
    globalThis.getComputedStyle = (el) => ({ ...before(el), contentVisibility: el.hasAttribute("cv") ? "auto" : "visible" });
    const root = p.html("<app-teste></app-teste>").attachShadow({ mode: "open" });
    const item = (id) => `<div class="item" cv id="${id}">${lane(["Lançamentos", "Fluxo"], { w: 120 })}</div>`;
    p.html(`<div>${["perto", "meio", "longe", "acima"].map(item).join("")}</div><div style="display: none">${item("escondido")}</div>`, root);
    const y = { perto: 100, meio: 1500, longe: 5000, acima: -3000 };
    for (const [id] of Object.entries(y)) root.querySelector("#" + id).getBoundingClientRect = () => ({ top: y[id], bottom: y[id] + 80, left: 0, right: 300, width: 300, height: 80 });
    const readSet = new Set();
    const measures = Object.getOwnPropertyDescriptor(Element.prototype, "scrollWidth");
    Object.defineProperty(Element.prototype, "scrollWidth", { configurable: true, get() { readSet.add(this.closest(".item").id); return measures.get.call(this); } });
    const helped = (id) => root.querySelectorAll(`#${id} button`).every((b) => b.classList.contains("choice-wrap"));
    try {
      noCut.observar(root, { botoes: ".seg > button" });
      p.quadros();
      assert.deepEqual([...readSet].sort(), ["meio", "perto"]);
      assert.deepEqual(["perto", "meio", "longe", "acima", "escondido"].map(helped), [true, true, false, false, false]);
      // a pessoa rola: o navegador monta o pedaço e avisa
      y.longe = 700;
      const arrives = (skipped) => root.querySelector("#longe").dispatchEvent(Object.assign(new Event("contentvisibilityautostatechange", { bubbles: true }), { skipped }));
      arrives(true);
      p.quadros();
      assert.equal(helped("longe"), false, "o que saiu de perto não pede nada");
      arrives(false);
      p.quadros();
      assert.equal(helped("longe"), true);
    } finally {
      Object.defineProperty(Element.prototype, "scrollWidth", measures);
    }
  });
});

describe("semcorte: observar", () => {
  it("no Shadow DOM: o estilo na raiz, a mudança na tela só sobe, a largura confere do começo", async () => {
    page();
    window.requestAnimationFrame = globalThis.requestAnimationFrame;
    let measurement = null;
    globalThis.ResizeObserver = class {
      constructor(fn) { measurement = (w) => fn([{ contentRect: { width: w } }]); }
      observe() {}
    };
    const host = p.html("<app-teste></app-teste>");
    const root = host.attachShadow({ mode: "open" });
    p.html(lane(["Lançamentos", "Fluxo"], { w: 120 }), root);
    noCut.observar(root, { botoes: ".seg > button" });
    noCut.observar(root); // de novo: nada
    p.quadros();
    assert.ok(root.querySelector("style[data-semcorte]"), "o estilo dentro da raiz");
    assert.ok(buttons(root).every((b) => b.style.getPropertyValue("font-size") === "15.20px" && !b.classList.contains("choice-no-ic")));
    // a tela mudou (um botão novo, que corta): sobe, sem voltar
    p.html(lane(["A pagar e receber"], { w: 80 }), root);
    await Promise.resolve();
    p.quadros();
    assert.deepEqual(clipped(root), []);
    assert.equal(root.querySelectorAll("style[data-semcorte]").length, 1, "o estilo uma vez só");
    // a largura mudou: do começo
    buttons(root).forEach((b) => b.setAttribute("w", "400"));
    measurement(500);
    measurement(500); // a mesma largura: nada
    p.quadros();
    assert.ok(buttons(root).every((b) => b.className === ""), "com lugar, todos ao de sempre");
    delete globalThis.ResizeObserver;
  });

  it("a conta que dá erro: nada escapa, e a próxima mudança confere do começo", async () => {
    page();
    window.requestAnimationFrame = globalThis.requestAnimationFrame;
    const root = p.html("<app-teste></app-teste>").attachShadow({ mode: "open" });
    p.html(lane(["Lançamentos", "Fluxo"], { w: 120 }), root);
    const right = globalThis.getComputedStyle;
    globalThis.getComputedStyle = () => { throw new Error("não"); };
    noCut.observar(root, { botoes: ".seg > button" });
    assert.doesNotThrow(() => p.quadros());
    assert.ok(buttons(root).every((b) => b.style.getPropertyValue("font-size") !== "15.20px"), "a letra não chegou a mudar");
    globalThis.getComputedStyle = right;
    p.html("<p>mudou</p>", root);
    await Promise.resolve();
    p.quadros();
    assert.ok(buttons(root).every((b) => b.style.getPropertyValue("font-size") === "15.20px"), "agora ajudados");
  });

  it("no documento: as folhas de estilo de construir, as letras carregadas e sem o requestAnimationFrame", async () => {
    page();
    delete window.requestAnimationFrame;
    let isReady;
    let arrived;
    document.fonts = { ready: new Promise((r) => (isReady = r)), addEventListener: (name, f) => name === "loadingdone" && (arrived = f) };
    const times = [];
    globalThis.MutationObserver = undefined;
    p.html(lane(["Lançamentos"], { w: 120 }));
    const check = noCut.conferir;
    noCut.observar(document);
    await new Promise((r) => setTimeout(r, 30));
    assert.equal(buttons(document)[0].style.getPropertyValue("font-size"), "15.20px", "pelo setTimeout");
    buttons(document)[0].setAttribute("w", "400");
    isReady();
    await new Promise((r) => setTimeout(r, 30));
    assert.equal(buttons(document)[0].className, "", "as letras carregaram: do começo");
    buttons(document)[0].setAttribute("w", "120");
    arrived();
    await new Promise((r) => setTimeout(r, 30));
    assert.equal(buttons(document)[0].style.getPropertyValue("font-size"), "15.20px", "um peso da letra que chega depois: de novo");
    assert.equal(check, noCut.conferir);
    times.push(1);
  });

  it("a raiz com adoptedStyleSheets: a folha uma vez; se ela falha, a <style>", () => {
    page();
    globalThis.CSSStyleSheet = class { replaceSync(t) { this.t = t; } };
    const host = p.html("<app-teste></app-teste>");
    const root = host.attachShadow({ mode: "open" });
    root.adoptedStyleSheets = [];
    p.html(lane(["Oi"]), root);
    noCut.conferir(root);
    noCut.conferir(root);
    assert.equal(root.adoptedStyleSheets.length, 1);
    assert.match(root.adoptedStyleSheets[0].t, /choice-no-ic/);
    globalThis.CSSStyleSheet = class { replaceSync() { throw new Error("não"); } };
    const host2 = p.html("<app-teste></app-teste>");
    const root2 = host2.attachShadow({ mode: "open" });
    root2.adoptedStyleSheets = [];
    p.html(lane(["Oi"]), root2);
    noCut.conferir(root2);
    assert.equal(root2.adoptedStyleSheets.length, 0);
    assert.ok(root2.querySelector("style[data-semcorte]"));
    delete globalThis.CSSStyleSheet;
  });

  it("sem a raiz, nada", () => {
    assert.equal(noCut.observar(null), undefined);
    assert.equal(typeof noCut.SELETOR, "string");
  });
});
