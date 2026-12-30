// O visibleHeight do util.js mede o que a janela de outro app tem dentro (a .sheet dos apps em Lit, que ocupa a página toda), num quadro da mesma
// origem.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { visibleHeight } from "../frontend/src/helpers/util.js";

const sheet = (scrollHeight, clientHeight, backgrounds, padB = 0, visible = true) => ({
  scrollHeight,
  clientHeight,
  getClientRects: () => (visible ? [1] : []),
  getBoundingClientRect: () => ({ top: 10 }),
  children: backgrounds.map((b) => ({ getBoundingClientRect: () => ({ height: b ? 5 : 0, bottom: b }) })),
  _padB: padB,
});
const doc = (sheets, shadowEl = true) => {
  const root = { querySelectorAll: () => sheets };
  return shadowEl ? { body: { children: [{}, { shadowRoot: root }] } } : { body: { children: [{}] }, ...root };
};

describe("1.183.0: alturaDentro", () => {
  const before = globalThis.getComputedStyle;
  globalThis.getComputedStyle = (el) => ({ paddingBottom: `${el._padB}px`, borderBottomWidth: el._borda || "" });

  it("a janela que cabe: até o fim do último filho, com o recuo de baixo; a de cima é a que vale", () => {
    assert.equal(visibleHeight({ contentDocument: doc([sheet(900, 900, [50, 228, 0], 22)]) }), 240);
    assert.equal(visibleHeight({ contentDocument: doc([sheet(900, 900, [400], 0), sheet(900, 900, [110], 10)]) }), 110);
    const withBorder = sheet(900, 900, [100], 10);
    withBorder._borda = "1px";
    assert.equal(visibleHeight({ contentDocument: doc([withBorder]) }), 101);
  });

  it("a que rola: a altura toda; sem a sombra (a página sem um app em Lit), procura na página", () => {
    assert.equal(visibleHeight({ contentDocument: doc([sheet(1500, 800, [790])]) }), 1500);
    assert.equal(visibleHeight({ contentDocument: doc([sheet(900, 900, [300], 20)], false) }), 310);
  });

  it("nada para medir: 0 (o CSS diz a altura)", () => {
    assert.equal(visibleHeight(null), 0);
    assert.equal(visibleHeight({}), 0);
    assert.equal(visibleHeight({ contentDocument: {} }), 0);
    assert.equal(visibleHeight({ contentDocument: doc([]) }), 0);
    assert.equal(visibleHeight({ contentDocument: doc([sheet(900, 900, [300], 0, false)]) }), 0, "escondida");
    const another = {};
    Object.defineProperty(another, "contentDocument", { get: () => { throw new Error("outra origem"); } });
    assert.equal(visibleHeight(another), 0);
    globalThis.getComputedStyle = before;
  });
});
