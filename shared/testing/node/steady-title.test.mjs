// O steady-title.js (o mesmo arquivo no ResolvIA, no MemorIA e no EconomIA): o título do cartão que fecha fica no mesmo lugar
// da tela, também no fim da página (a folga embaixo), contra uma caixa que rola de mentira.
import { describe, it } from "node:test";
import assert from "node:assert/strict";

let now = 1000;
performance.now = () => now;
const raf = [];
const inDialog = {};
const styles = new Map();
globalThis.window = globalThis;
window.addEventListener = (ev, fn) => ((inDialog[ev] ||= []).push(fn));
window.removeEventListener = (ev, fn) => (inDialog[ev] = (inDialog[ev] || []).filter((f) => f !== fn));
globalThis.requestAnimationFrame = (fn) => raf.push(fn);
globalThis.getComputedStyle = (el) => styles.get(el) || { overflowY: "visible", paddingBottom: "0px" };

/** Uma caixa que rola: o conteúdo, a parte à vista, a rolagem cortada no fim como no navegador, e o padding de baixo. */
function box({ conteudo: content, visivel: visible, topo: top = 0, base = 10, rola: scrolls = true }) {
  const ouv = {};
  const p = {
    conteudo: content,
    clientHeight: visible,
    _topo: top,
    style: { paddingBottom: "", removeProperty(k) { if (k === "padding-bottom") this.paddingBottom = ""; } },
    get extra() { return this.style.paddingBottom ? parseFloat(this.style.paddingBottom) - base : 0; },
    get scrollHeight() { return this.conteudo + this.extra; },
    get scrollTop() { return this._topo; },
    set scrollTop(v) { this._topo = Math.max(0, Math.min(v, this.scrollHeight - this.clientHeight)); },
    addEventListener: (ev, fn) => (ouv[ev] = fn),
    removeEventListener: (ev) => delete ouv[ev],
    ouv,
    encolhe(n) { this.conteudo -= n; this.scrollTop = this._topo; },
  };
  styles.set(p, { overflowY: scrolls ? "auto" : "visible", get paddingBottom() { return p.style.paddingBottom || `${base}px`; } });
  return p;
}
const title = (p, y, parent = { parentElement: p }) => ({ isConnected: true, ...parent, getBoundingClientRect: () => ({ top: y - p.scrollTop }) });
const page = box({ conteudo: 3000, visivel: 800, rola: false, base: 0 });
const body = { style: page.style };
styles.set(body, { paddingBottom: "0px" });
globalThis.document = { scrollingElement: page, documentElement: page, body: body };
await import("../frontend/src/shared/steady-title.js");
const { semPular: noSkip } = window;
const waits = () => new Promise((r) => setTimeout(r, 0));
const boards = () => raf.splice(0).forEach((f) => f());

describe("steady-title.js: o título que fecha fica no lugar", () => {
  it("no fim da página: a folga embaixo dá o espaço que falta; o título não se mexe; passado 1 s, a folga abaixo da tela sai ao rolar", async () => {
    const p = box({ conteudo: 2000, visivel: 900, topo: 1100 });
    const t = title(p, 1541);
    noSkip.segurar(t);
    assert.equal(t.getBoundingClientRect().top, 441);
    p.encolhe(200); // o cartão fechou: a página encurta, e a rolagem é cortada no fim
    assert.equal(t.getBoundingClientRect().top, 641, "sem o arquivo, o título desceria 200 px");
    noSkip.acertar();
    assert.deepEqual([t.getBoundingClientRect().top, p.style.paddingBottom, p.scrollTop], [441, "210px", 1100]);
    boards();
    p.ouv.scroll(); // preso: rolar não tira a folga
    assert.equal(p.style.paddingBottom, "210px");
    now += 1100;
    noSkip.acertar(); // solto: no fim da página, nada abaixo da tela
    assert.equal(noSkip._state().s, null);
    assert.equal(p.style.paddingBottom, "210px");
    p.scrollTop = 1000;
    p.ouv.scroll();
    assert.equal(p.style.paddingBottom, "110px", "rolou 100 para cima: saem 100");
    p.scrollTop = 600;
    p.ouv.scroll();
    assert.deepEqual([p.style.paddingBottom, noSkip._state().folga, "scroll" in p.ouv], ["", null, false], "e a folga toda sai");
    await waits();
  });

  it("no meio da página nada se mexe; a roda e o toque soltam; no Abrir tudo, vale o primeiro título", async () => {
    now += 5000;
    const p = box({ conteudo: 5000, visivel: 900, topo: 1000 });
    const a = title(p, 1400);
    const b = title(p, 2400);
    noSkip.segurar(a);
    noSkip.segurar(b); // no mesmo toque (o Abrir tudo): fica o primeiro
    assert.equal(noSkip._state().s.el, a);
    p.encolhe(300); // abaixo do título: nada muda na tela
    noSkip.acertar();
    assert.deepEqual([a.getBoundingClientRect().top, p.style.paddingBottom], [400, ""]);
    inDialog.wheel[0]();
    assert.equal(noSkip._state().s, null, "a roda solta");
    await waits();
    noSkip.segurar(b);
    inDialog.pointerdown[0]();
    assert.equal(noSkip._state().s, null, "um toque em outro lugar também");
    inDialog.touchmove[0](); // nada preso: nada a fazer
    noSkip.segurar(null);
    noSkip.segurar({});
    assert.equal(noSkip._state().s, null, "sem título, nada");
    await waits();
  });

  it("no Shadow DOM dos apps em Lit, sobe pelo host; sem caixa que rola, a página leva a folga no body", async () => {
    now += 5000;
    const p = box({ conteudo: 1800, visivel: 900, topo: 900 });
    const t = title(p, 1300, { parentElement: null, parentNode: { host: p } });
    noSkip.segurar(t);
    p.encolhe(100);
    boards();
    assert.equal(t.getBoundingClientRect().top, 400, "o quadro seguinte acerta");
    now += 2000;
    noSkip.acertar();
    await waits();
    const loose = { isConnected: true, parentElement: body, getBoundingClientRect: () => ({ top: 1200 - page.scrollTop }) };
    page.scrollTop = 2200;
    noSkip.segurar(loose);
    page.encolhe(150);
    noSkip.acertar();
    assert.deepEqual([loose.getBoundingClientRect().top, body.style.paddingBottom], [-1000, "150px"], "a folga no body, e o título no lugar");
    inDialog.scroll.at(-1)();
    noSkip.solta();
    assert.equal(body.style.paddingBottom, "150px", "no fim da página, nada abaixo da tela");
    page.scrollTop = 1500;
    inDialog.scroll.at(-1)();
    assert.equal(body.style.paddingBottom, "", "rolou para cima: sai");
    const disabled = title(p, 1300);
    noSkip.segurar(disabled);
    disabled.isConnected = false;
    noSkip.acertar();
    assert.equal(noSkip._state().s, null, "o título saiu da tela: solta");
  });

  it("a folga de uma caixa sai quando outra precisa; um título sem pai usa a página", async () => {
    now += 5000;
    await waits();
    const p1 = box({ conteudo: 2000, visivel: 900, topo: 1100 });
    const t1 = title(p1, 1500);
    noSkip.segurar(t1);
    p1.encolhe(200);
    noSkip.acertar();
    assert.equal(p1.style.paddingBottom, "210px");
    await waits();
    const p2 = box({ conteudo: 1500, visivel: 900, topo: 600 });
    const t2 = title(p2, 1000);
    noSkip.segurar(t2); // outro toque, em outra caixa: o primeiro é solto
    p2.encolhe(100);
    noSkip.acertar();
    assert.deepEqual([p1.style.paddingBottom, p2.style.paddingBottom, t2.getBoundingClientRect().top], ["", "110px", 400]);
    now += 2000;
    noSkip.acertar();
    await waits();
    const orphan = { isConnected: true, parentElement: null, parentNode: null, getBoundingClientRect: () => ({ top: 10 }) };
    noSkip.segurar(orphan);
    assert.equal(noSkip._state().s.p, page, "sem caixa em volta: a página");
    noSkip.solta();
    noSkip.solta(); // já solto: nada
  });
});
