// tests/ui: as divisórias da Tela cheia, numa página de mentira (tests/_page.mjs): a divisória entre duas colunas e a de cima do bloco de baixo de
// uma coluna; arrastar muda o tamanho (com os mínimos), as setas do teclado também, dois cliques voltam ao de sempre, e o aparelho guarda o tamanho.
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { newPage, draw, Event } from "../_page.mjs";

newPage();
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { PanelMixin } = await import("../../frontend/src/screens/now/wall-panel.js");
const { pnSizes, pnStore, PN_SIZE_KEY } = await import("../../frontend/src/screens/now/panel-rules.js");

class Home {
  constructor() {
    this.desenhos = 0;
    this.lugares = 0;
  }
  requestUpdate() {
    this.desenhos++;
  }
}
const Panel = PanelMixin(Home);
beforeEach(() => delete kept[PN_SIZE_KEY]);

/** O modelo do Lit de uma divisória como elemento da página, com os eventos dela ligados ao painel. */
function divider(dashboard, model) {
  const { html, fns } = draw(model);
  const tmp = globalThis.document.createElement("div");
  tmp.innerHTML = html;
  const el = tmp.firstElementChild;
  for (const [k, v] of el._attrs) if (k.startsWith("data-on-")) el.addEventListener(k.slice(8), (e) => fns[+v].call(dashboard, e));
  el.setPointerCapture = () => {};
  return el;
}
const ev = (kind, extra = {}) => new Event(kind, { bubbles: true, cancelable: true, button: 0, pointerId: 1, ...extra });

describe("Tela cheia: the divider between two columns", () => {
  function columns() {
    const pg = newPage();
    const dashboard = new Panel();
    dashboard.renderRoot = pg.doc;
    dashboard._tellChatSlot = () => dashboard.lugares++; // o lugar da Conversa do CorrerIA, contado
    const cx = pg.html('<div class="wall-cols"><div class="wall-col" pos="0 0 400 600"></div><div class="wall-col" pos="410 0 400 600"></div><div class="wall-col" pos="820 0 400 600"></div></div>');
    const bar = divider(dashboard, dashboard._pnSplitV(0, "three"));
    cx.insertBefore(bar, cx.children[1]);
    return { pg, painel: dashboard, cx, barra: bar };
  }
  const widths = (cx) => [1, 2, 3].map((k) => cx.style[`--wall-c${k}`]);

  it("dragging to the right widens the left column and narrows the next one; letting go keeps the widths", () => {
    const { painel: dashboard, cx, barra: bar } = columns();
    bar.dispatchEvent(ev("pointerdown", { clientX: 405 }));
    assert.ok(bar.classList.contains("on"));
    bar.dispatchEvent(ev("pointermove", { clientX: 505 }));
    assert.deepEqual(widths(cx), ["500fr", "300fr", "400fr"]);
    assert.ok(dashboard.lugares >= 1, "the Conversa of the CorrerIA follows");
    bar.dispatchEvent(ev("pointerup"));
    assert.equal(bar.classList.contains("on"), false);
    assert.deepEqual(pnSizes().three, [500, 300, 400]);
    bar.dispatchEvent(ev("pointermove", { clientX: 900 }));
    assert.deepEqual(widths(cx), ["500fr", "300fr", "400fr"], "let go: the mouse does not move it more");
  });

  it("each column keeps at least 220 px; the right button does not drag", () => {
    const { cx, barra: bar } = columns();
    bar.dispatchEvent(ev("pointerdown", { clientX: 405 }));
    bar.dispatchEvent(ev("pointermove", { clientX: 2000 }));
    assert.deepEqual(widths(cx), ["580fr", "220fr", "400fr"]);
    bar.dispatchEvent(ev("pointermove", { clientX: -2000 }));
    assert.deepEqual(widths(cx), ["220fr", "580fr", "400fr"]);
    bar.dispatchEvent(ev("pointercancel"));
    const { barra: b2 } = columns();
    const d = ev("pointerdown", { button: 2, clientX: 405 });
    b2.dispatchEvent(d);
    assert.equal(d.defaultPrevented, false);
  });

  it("the arrows move it 24 px; other keys nothing; two clicks go back to the widths of always", () => {
    const { painel: dashboard, cx, barra: bar } = columns();
    const k = ev("keydown", { key: "ArrowRight" });
    bar.dispatchEvent(k);
    assert.ok(k.defaultPrevented);
    assert.deepEqual(widths(cx), ["424fr", "376fr", "400fr"]);
    bar.dispatchEvent(ev("keydown", { key: "ArrowLeft" }));
    assert.deepEqual(widths(cx), ["376fr", "424fr", "400fr"], "from the widths on the screen");
    assert.deepEqual(pnSizes().three, [376, 424, 400]);
    bar.dispatchEvent(ev("keydown", { key: "Enter" }));
    bar.dispatchEvent(ev("dblclick"));
    assert.equal(pnSizes().three, undefined);
    assert.deepEqual(widths(cx), [undefined, undefined, undefined]);
    assert.ok(dashboard.desenhos >= 3);
  });
});

describe("Tela cheia: the divider over the block at the bottom of a column", () => {
  function column({ comAntes: withBefore = true } = {}) {
    const pg = newPage();
    const dashboard = new Panel();
    dashboard.renderRoot = pg.doc;
    const col = pg.html(`<div class="wall-col" pos="0 0 400 800">${withBefore ? '<div class="panel" pos="0 0 400 500"></div>' : ""}<div class="panel" pos="0 520 400 280"></div></div>`);
    const bar = divider(dashboard, dashboard._pnSplitH("esquerda"));
    col.insertBefore(bar, col.children[withBefore ? 1 : 0]);
    bar.setAttribute("pos", "0 510 400 10");
    return { painel: dashboard, col, barra: bar };
  }

  it("dragging up makes the block at the bottom taller; the list above keeps 120 px; letting go keeps the height", () => {
    const { col, barra: bar } = column();
    bar.dispatchEvent(ev("pointerdown", { clientY: 515 }));
    bar.dispatchEvent(ev("pointermove", { clientY: 415 }));
    assert.ok(col.classList.contains("upper"));
    assert.equal(col.style["--wall-upper"], "380px");
    bar.dispatchEvent(ev("pointermove", { clientY: -1000 }));
    assert.equal(col.style["--wall-upper"], `${280 + (510 - 136)}px`, "up to the 120 px of the list above");
    bar.dispatchEvent(ev("pointermove", { clientY: 2000 }));
    assert.equal(col.style["--wall-upper"], "100px", "at least 100 px");
    bar.dispatchEvent(ev("pointerup"));
    assert.equal(pnSizes().esquerda, 100);
  });

  it("the arrows move it 24 px; two clicks go back; without a list above, the top of the column is the limit", () => {
    const { col, barra: bar } = column({ comAntes: false });
    bar.dispatchEvent(ev("keydown", { key: "ArrowUp" }));
    assert.equal(col.style["--wall-upper"], "304px");
    bar.dispatchEvent(ev("keydown", { key: "ArrowDown" }));
    assert.equal(col.style["--wall-upper"], "256px", "from the height on the screen");
    bar.dispatchEvent(ev("keydown", { key: "ArrowLeft" }));
    bar.dispatchEvent(ev("dblclick"));
    assert.equal(col.classList.contains("upper"), false);
    assert.equal(col.style["--wall-upper"], undefined);
    assert.equal(pnSizes().esquerda, undefined);
    const d = ev("pointerdown", { button: 1 });
    bar.dispatchEvent(d);
    assert.equal(d.defaultPrevented, false, "only the main button drags");
  });
});

describe("the sizes kept in the device", () => {
  it("only positive numbers; anything else takes the size away; a broken storage gives nothing", () => {
    pnStore("three", [1, 2, 3]);
    pnStore("esquerda", 300);
    pnStore("meio", -5);
    pnStore("two", [1, 0]);
    assert.deepEqual(pnSizes(), { three: [1, 2, 3], esquerda: 300 });
    pnStore("three", null);
    assert.deepEqual(pnSizes(), { esquerda: 300 });
    kept[PN_SIZE_KEY] = "[1,2]";
    assert.deepEqual(pnSizes(), {});
    kept[PN_SIZE_KEY] = "{quebrado";
    assert.deepEqual(pnSizes(), {});
    const set = globalThis.localStorage.setItem;
    globalThis.localStorage.setItem = () => {
      throw new Error("cheio");
    };
    try {
      pnStore("esquerda", 10);
    } finally {
      globalThis.localStorage.setItem = set;
    }
  });
});
