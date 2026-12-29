// O texto dos botões que nunca corta (frontend/src/shared/no-clipping.js), no que depende de onde o texto está: o «…» por uma fração de pixel, a área do
// toque em volta de um botão pequeno, o nome colado na borda e as escolhas que, no celular, vão para duas colunas. Numa página de mentira em que
// cada elemento diz onde está (pos), onde fica o texto dele (t: a esquerda e a largura) e o estilo (css). O mesmo teste nos três apps.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { novaPagina, Elemento } from "./_page.mjs";

let p = novaPagina();
await import("../frontend/src/shared/no-clipping.js");
const { semCorte } = window;

const larguraDe = (el) => el.getBoundingClientRect().width;
Object.defineProperties(Elemento.prototype, {
  clientWidth: { configurable: true, get() { return larguraDe(this); } },
  // passa: quanto o de dentro passa da borda; com o sc-mede, sem a área do toque
  scrollWidth: { configurable: true, get() { return larguraDe(this) + +(this.classList.contains("sc-mede") ? this.getAttribute("passa-sem") || 0 : this.getAttribute("passa") || 0); } },
  clientHeight: { configurable: true, get() { return 40; } },
  scrollHeight: { configurable: true, get() { return 40; } },
  offsetHeight: { configurable: true, get() { return 40; } },
});

/** Uma página com esse HTML; largura: a da tela. */
function pagina(html, largura = 390) {
  p = novaPagina();
  p.win.innerWidth = largura;
  const doPag = globalThis.getComputedStyle;
  globalThis.getComputedStyle = (el, pseudo) => {
    if (pseudo) return { position: el.classList.contains("sc-mede") ? "static" : el.getAttribute("antes") || "static" };
    const css = {};
    for (const [, k, v] of (el.getAttribute("css") || "").matchAll(/([\w-]+):([^;]+)/g)) css[k.replace(/-(\w)/g, (_, l) => l.toUpperCase())] = v;
    return { ...doPag(el), fontSize: "16px", ...css };
  };
  p.doc.createRange = () => {
    let el = null;
    const lugar = () => {
      const t = (el.nodeType === 3 ? el.parentNode : el).getAttribute("t");
      const [left, width] = t ? t.split(" ").map(Number) : [0, 0];
      return { left, width, right: left + width };
    };
    return { selectNodeContents: (n) => (el = n), getBoundingClientRect: lugar, getClientRects: () => [lugar()] };
  };
  return p.html(html);
}

describe("o corte que a largura arredondada não mostra", () => {
  const RETICENCIAS = "text-overflow:ellipsis;overflow-x:hidden;white-space:nowrap";
  const com = (t, css = RETICENCIAS) => semCorte.corta(pagina(`<button pos="0 0 100 40"><span pos="10 0 59 20" t="10 ${t}" css="${css}">Categoria</span></button>`));
  it("o «…» aparece com uma fração de pixel a mais", () => {
    assert.equal(com(59.4), true);
    assert.equal(com(58.9), false);
    assert.equal(com(56), false);
    assert.equal(com(56, `${RETICENCIAS};padding-left:4px`), true, "o respiro de dentro também ocupa");
  });
  it("sem o «…», o texto que quebra a linha não é corte", () => {
    assert.equal(com(80, "text-overflow:clip;overflow-x:hidden;white-space:nowrap"), false);
    assert.equal(com(80, "text-overflow:ellipsis;overflow-x:hidden;white-space:normal"), false);
    assert.equal(com(80, `${RETICENCIAS};display:flex`), false);
  });
});

describe("a área do toque em volta de um botão pequeno", () => {
  it("ela passa da borda e não é texto; o texto que passa é", () => {
    const b = pagina('<button pos="0 0 28 28" passa="16" antes="absolute">+</button>');
    assert.equal(semCorte.corta(b), false);
    assert.equal(b.classList.contains("sc-mede"), false, "a medida não deixa marca");
    assert.equal(semCorte.corta(pagina('<button pos="0 0 28 28" passa="16" passa-sem="9" antes="absolute">Mais</button>')), true);
    assert.equal(semCorte.corta(pagina('<button pos="0 0 28 28" passa="16">Mais</button>')), true);
  });
});

describe("o nome colado na borda", () => {
  const BORDA = "border-left-width:1px;border-right-width:1px;border-left-style:solid;border-left-color:rgb(0, 0, 0)";
  const RESPIRO = "padding-left:12px;padding-right:12px";
  const encosta = (dentro, css, t = "") => semCorte.encosta(pagina(`<button pos="0 0 100 40" css="${css}" ${t && `t="${t}"`}>${dentro}</button>`));
  it("com borda ou fundo à vista, o texto precisa de folga dos dois lados", () => {
    for (const css of [`${BORDA};${RESPIRO}`, `background-color:#eee;${RESPIRO}`, `background-image:linear-gradient(red, blue);${RESPIRO}`]) {
      assert.equal(encosta("Compras", css, "2 90"), true, css);
      assert.equal(encosta("Compras", css, "13 83"), true, "só na direita");
      assert.equal(encosta("Compras", css, "13 74"), false);
    }
  });
  it("sem borda nem fundo, o botão é só o texto: não há onde encostar", () => {
    for (const css of [RESPIRO, `background-color:transparent;${RESPIRO}`, `background-color:rgba(0, 0, 0, 0);${RESPIRO}`, `background-color:rgb(0 0 0 / 0);${RESPIRO}`, `border-left-width:1px;border-left-style:none;${RESPIRO}`]) assert.equal(encosta("Compras", css, "1 98"), false, css);
  });
  it("o botão que já nasce com menos respiro fica como é", () => {
    assert.equal(encosta("Compras", "background-color:#eee;padding-left:3px;padding-right:3px", "3 94"), false);
  });
  it("o ícone conta; o número por cima do canto e o que está escondido, não", () => {
    const css = `background-color:#eee;${RESPIRO}`;
    assert.equal(encosta('<svg pos="2 0 20 20"></svg><span t="30 40">Casa</span>', css), true);
    assert.equal(encosta('<svg pos="14 0 20 20"></svg><span t="38 40">Casa</span>', css), false);
    assert.equal(encosta('<span t="20 40">Casa</span><i css="position:absolute" t="92 14">3</i><b css="display:none" t="0 99">x</b><b css="visibility:hidden" t="0 99">x</b>', css), false);
  });
  it("escondido ou vazio, não há o que medir", () => {
    const b = pagina(`<button pos="0 0 100 40" css="background-color:#eee" hidden t="0 99">Casa</button>`);
    assert.equal(semCorte.encosta(b), false);
    assert.equal(encosta("", "background-color:#eee"), false);
  });
});

describe("no celular, as escolhas apertadas vão para duas colunas", () => {
  const fileira = ({ n = 4, w = 80, texto = 72, attrs = 'role="radiogroup" css="display:grid"', topo = () => 0 } = {}) =>
    `<div class="seg" ${attrs}>${Array.from({ length: n }, (_, i) => `<button pos="${i * w} ${topo(i)} ${w} 40" t="${i * w + (w - texto) / 2} ${texto}">Escolha</button>`).join("")}</div>`;
  const duas = (html, largura) => {
    const seg = pagina(html, largura);
    const ajudadas = semCorte.conferir(document);
    return [seg.classList.contains("sc-duas"), ajudadas];
  };
  it("quatro coladas viram duas e duas, com a altura de antes", () => {
    assert.deepEqual(duas(fileira()), [true, 1]);
    const seg = document.querySelector(".seg");
    assert.equal(seg.style.getPropertyValue("--sc-h"), "40px");
    assert.ok(![...seg.children].some((b) => b.classList.contains("sc-quebra")), "sem diminuir a letra nem quebrar o nome");
    semCorte.conferir(document, false);
    assert.equal(seg.classList.contains("sc-duas"), true, "fica enquanto a largura é a mesma");
  });
  it("a tela virada, com lugar: voltam para uma linha", () => {
    duas(fileira());
    const seg = document.querySelector(".seg");
    [...seg.children].forEach((b, i) => (b.setAttribute("pos", `${i * 200} 0 200 40`), b.setAttribute("t", `${i * 200 + 60} 72`)));
    assert.equal(semCorte.conferir(document), 0);
    assert.deepEqual([seg.classList.contains("sc-duas"), seg.style.getPropertyValue("--sc-h")], [false, ""]);
  });
  it("com folga, no computador, as abas, com três, ou já em mais de uma linha: ficam como estão", () => {
    assert.deepEqual(duas(fileira({ texto: 60 })), [false, 0]);
    assert.deepEqual(duas(fileira(), 1200), [false, 0]);
    for (const attrs of ['role="tablist" css="display:grid"', 'css="display:flex"', 'role="group" css="display:grid" data-sc-grade']) assert.equal(duas(fileira({ attrs }))[0], false, attrs);
    assert.equal(duas(fileira({ n: 3 }))[0], false);
    assert.equal(duas(fileira({ topo: (i) => (i > 1 ? 50 : 0) }))[0], false);
    assert.equal(duas(fileira({ attrs: 'role="group" css="display:flex"' }))[0], true, "num grupo de escolhas, também sem a grade");
  });
});
