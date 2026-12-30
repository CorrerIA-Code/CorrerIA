// O texto dos botões que nunca corta (frontend/src/shared/no-clipping.js), no que depende de onde o texto está: o «…» por uma fração de pixel, a área do
// toque em volta de um botão pequeno, o nome colado na borda e as escolhas que, no celular, vão para duas colunas. Numa página de mentira em que
// cada elemento diz onde está (pos), onde fica o texto dele (t: a esquerda e a largura) e o estilo (css). O mesmo teste nos três apps.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { newPage, Element } from "./_page.mjs";

let p = newPage();
await import("../frontend/src/shared/no-clipping.js");
const { semCorte: noCut } = window;

const widthOf = (el) => el.getBoundingClientRect().width;
Object.defineProperties(Element.prototype, {
  clientWidth: { configurable: true, get() { return widthOf(this); } },
  // passa: quanto o de dentro passa da borda; com o choice-measure, sem a área do toque
  scrollWidth: { configurable: true, get() { return widthOf(this) + +(this.classList.contains("choice-measure") ? this.getAttribute("passa-sem") || 0 : this.getAttribute("passa") || 0); } },
  clientHeight: { configurable: true, get() { return 40; } },
  scrollHeight: { configurable: true, get() { return 40; } },
  offsetHeight: { configurable: true, get() { return 40; } },
});

/** Uma página com esse HTML; largura: a da tela. */
function page(html, width = 390) {
  p = newPage();
  p.win.innerWidth = width;
  const ofPg = globalThis.getComputedStyle;
  globalThis.getComputedStyle = (el, pseudo) => {
    if (pseudo) return { position: el.classList.contains("choice-measure") ? "static" : el.getAttribute("antes") || "static" };
    const css = {};
    for (const [, k, v] of (el.getAttribute("css") || "").matchAll(/([\w-]+):([^;]+)/g)) css[k.replace(/-(\w)/g, (_, l) => l.toUpperCase())] = v;
    return { ...ofPg(el), fontSize: "16px", ...css };
  };
  p.doc.createRange = () => {
    let el = null;
    const place = () => {
      const t = (el.nodeType === 3 ? el.parentNode : el).getAttribute("t");
      const [left, width] = t ? t.split(" ").map(Number) : [0, 0];
      return { left, width, right: left + width };
    };
    return { selectNodeContents: (n) => (el = n), getBoundingClientRect: place, getClientRects: () => [place()] };
  };
  return p.html(html);
}

describe("o corte que a largura arredondada não mostra", () => {
  const ELLIPSIS = "text-overflow:ellipsis;overflow-x:hidden;white-space:nowrap";
  const with_ = (t, css = ELLIPSIS) => noCut.corta(page(`<button pos="0 0 100 40"><span pos="10 0 59 20" t="10 ${t}" css="${css}">Categoria</span></button>`));
  it("o «…» aparece com uma fração de pixel a mais", () => {
    assert.equal(with_(59.4), true);
    assert.equal(with_(58.9), false);
    assert.equal(with_(56), false);
    assert.equal(with_(56, `${ELLIPSIS};padding-left:4px`), true, "o respiro de dentro também ocupa");
  });
  it("sem o «…», o texto que quebra a linha não é corte", () => {
    assert.equal(with_(80, "text-overflow:clip;overflow-x:hidden;white-space:nowrap"), false);
    assert.equal(with_(80, "text-overflow:ellipsis;overflow-x:hidden;white-space:normal"), false);
    assert.equal(with_(80, `${ELLIPSIS};display:flex`), false);
  });
});

describe("a área do toque em volta de um botão pequeno", () => {
  it("ela passa da borda e não é texto; o texto que passa é", () => {
    const b = page('<button pos="0 0 28 28" passa="16" antes="absolute">+</button>');
    assert.equal(noCut.corta(b), false);
    assert.equal(b.classList.contains("choice-measure"), false, "a medida não deixa marca");
    assert.equal(noCut.corta(page('<button pos="0 0 28 28" passa="16" passa-sem="9" antes="absolute">Mais</button>')), true);
    assert.equal(noCut.corta(page('<button pos="0 0 28 28" passa="16">Mais</button>')), true);
  });
});

describe("o nome colado na borda", () => {
  const BORDER = "border-left-width:1px;border-right-width:1px;border-left-style:solid;border-left-color:rgb(0, 0, 0)";
  const BREATHING_ROOM = "padding-left:12px;padding-right:12px";
  const touchesEdge = (inside, css, t = "") => noCut.encosta(page(`<button pos="0 0 100 40" css="${css}" ${t && `t="${t}"`}>${inside}</button>`));
  it("com borda ou fundo à vista, o texto precisa de folga dos dois lados", () => {
    for (const css of [`${BORDER};${BREATHING_ROOM}`, `background-color:#eee;${BREATHING_ROOM}`, `background-image:linear-gradient(red, blue);${BREATHING_ROOM}`]) {
      assert.equal(touchesEdge("Compras", css, "2 90"), true, css);
      assert.equal(touchesEdge("Compras", css, "13 83"), true, "só na direita");
      assert.equal(touchesEdge("Compras", css, "13 74"), false);
    }
  });
  it("sem borda nem fundo, o botão é só o texto: não há onde encostar", () => {
    for (const css of [BREATHING_ROOM, `background-color:transparent;${BREATHING_ROOM}`, `background-color:rgba(0, 0, 0, 0);${BREATHING_ROOM}`, `background-color:rgb(0 0 0 / 0);${BREATHING_ROOM}`, `border-left-width:1px;border-left-style:none;${BREATHING_ROOM}`]) assert.equal(touchesEdge("Compras", css, "1 98"), false, css);
  });
  it("o botão que já nasce com menos respiro fica como é", () => {
    assert.equal(touchesEdge("Compras", "background-color:#eee;padding-left:3px;padding-right:3px", "3 94"), false);
  });
  it("o ícone conta; o número por cima do canto e o que está escondido, não", () => {
    const css = `background-color:#eee;${BREATHING_ROOM}`;
    assert.equal(touchesEdge('<svg pos="2 0 20 20"></svg><span t="30 40">Casa</span>', css), true);
    assert.equal(touchesEdge('<svg pos="14 0 20 20"></svg><span t="38 40">Casa</span>', css), false);
    assert.equal(touchesEdge('<span t="20 40">Casa</span><i css="position:absolute" t="92 14">3</i><b css="display:none" t="0 99">x</b><b css="visibility:hidden" t="0 99">x</b>', css), false);
  });
  it("escondido ou vazio, não há o que medir", () => {
    const b = page(`<button pos="0 0 100 40" css="background-color:#eee" hidden t="0 99">Casa</button>`);
    assert.equal(noCut.encosta(b), false);
    assert.equal(touchesEdge("", "background-color:#eee"), false);
  });
});

describe("no celular, as escolhas apertadas vão para duas colunas", () => {
  const lane = ({ n = 4, w = 80, texto: text = 72, attrs = 'role="radiogroup" css="display:grid"', topo: top = () => 0 } = {}) =>
    `<div class="seg" ${attrs}>${Array.from({ length: n }, (_, i) => `<button pos="${i * w} ${top(i)} ${w} 40" t="${i * w + (w - text) / 2} ${text}">Escolha</button>`).join("")}</div>`;
  const twoOf = (html, width) => {
    const sec = page(html, width);
    const helped = noCut.conferir(document);
    return [sec.classList.contains("choice-two"), helped];
  };
  it("quatro coladas viram duas e duas, com a altura de antes", () => {
    assert.deepEqual(twoOf(lane()), [true, 1]);
    const sec = document.querySelector(".seg");
    assert.equal(sec.style.getPropertyValue("--choice-h"), "40px");
    assert.ok(![...sec.children].some((b) => b.classList.contains("choice-wrap")), "sem diminuir a letra nem quebrar o nome");
    noCut.conferir(document, false);
    assert.equal(sec.classList.contains("choice-two"), true, "fica enquanto a largura é a mesma");
  });
  it("a tela virada, com lugar: voltam para uma linha", () => {
    twoOf(lane());
    const sec = document.querySelector(".seg");
    [...sec.children].forEach((b, i) => (b.setAttribute("pos", `${i * 200} 0 200 40`), b.setAttribute("t", `${i * 200 + 60} 72`)));
    assert.equal(noCut.conferir(document), 0);
    assert.deepEqual([sec.classList.contains("choice-two"), sec.style.getPropertyValue("--choice-h")], [false, ""]);
  });
  it("com folga, no computador, as abas, com três, ou já em mais de uma linha: ficam como estão", () => {
    assert.deepEqual(twoOf(lane({ texto: 60 })), [false, 0]);
    assert.deepEqual(twoOf(lane(), 1200), [false, 0]);
    for (const attrs of ['role="tablist" css="display:grid"', 'css="display:flex"', 'role="group" css="display:grid" data-choice-grid']) assert.equal(twoOf(lane({ attrs }))[0], false, attrs);
    assert.equal(twoOf(lane({ n: 3 }))[0], false);
    assert.equal(twoOf(lane({ topo: (i) => (i > 1 ? 50 : 0) }))[0], false);
    assert.equal(twoOf(lane({ attrs: 'role="group" css="display:flex"' }))[0], true, "num grupo de escolhas, também sem a grade");
  });
});
