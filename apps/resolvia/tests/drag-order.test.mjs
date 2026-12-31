// Arrastar uma tarefa pela alça para mudar a ordem (frontend/src/screens/edit-list.js), sem navegador: o que se mexe enquanto a pessoa arrasta, a ordem
// que fica na lista e a que volta quando o servidor recusa. As linhas têm 50 px de altura. Tarefas inventadas.
import { describe, it, beforeEach, after } from "node:test";
import assert from "node:assert/strict";
import { fire } from "./_lit.mjs";
import { openHouse, refusal, HOME } from "./_house.mjs";

const [WATER, WASH, SWEEP, LAMP] = ["Regar a horta", "Lavar o carro", "Varrer a garagem", "Trocar a lâmpada"]; // a lâmpada, já trocada, não se arrasta
const KEYS = ["h1", "h2", "h3"];
const LISTS = { [HOME]: { nome: "Casa", itens: [...[WATER, WASH, SWEEP].map((summary, i) => ({ uid: KEYS[i], summary })), { uid: "h4", summary: LAMP, status: "completed" }] } };
const were = [globalThis.requestAnimationFrame, globalThis.cancelAnimationFrame];
let frame = null;
beforeEach(() => {
  frame = null;
  globalThis.requestAnimationFrame = (fn) => ((frame = fn), 1);
  globalThis.cancelAnimationFrame = () => (frame = null);
});
after(() => ([globalThis.requestAnimationFrame, globalThis.cancelAnimationFrame] = were));

const classes = () => {
  const on = new Set();
  return { add: (name) => on.add(name), remove: (...names) => names.forEach((name) => on.delete(name)), contains: (name) => on.has(name) };
};

/** A lista da casa na tela, com as linhas dadas (em colunas, no computador; ou as de um grupo). */
function onScreen({ keys = KEYS, columns = 1, inGroup = false } = {}) {
  const p = openHouse({ lists: LISTS });
  p.tela = HOME;
  const container = { classList: { contains: (name) => inGroup && name === "list-grp" }, querySelectorAll: () => rows };
  const box = (i) => ({ left: (i % columns) * 200, top: Math.floor(i / columns) * 50, width: 200, height: 50 });
  const rows = keys.map((key, i) => ({ dataset: { key }, style: {}, classList: classes(), parentElement: container, getBoundingClientRect: () => box(i) }));
  let scrolled = 0;
  const scroller = { get scrollTop() { return scrolled; }, set scrollTop(to) { scrolled = Math.max(0, to); }, getBoundingClientRect: () => ({ top: 0, bottom: 400 }) };
  p.renderRoot.querySelector = (selector) => (selector === "main" ? scroller : null);
  const start = (summary, event, ev) => {
    const row = rows[keys.indexOf(p.item(HOME, summary).uid)] || { parentElement: container };
    const grip = Object.assign(new EventTarget(), { closest: () => row, setPointerCapture() {} }, ev.grip);
    fire(p._renderList(HOME), `Arrastar ${summary}`, event, { type: event, currentTarget: grip, ...ev });
    return grip;
  };
  return {
    p,
    rows,
    scroller,
    shifts: () => rows.map((r) => r.style.transform || ""),
    /** Pega a tarefa pela alça, no ponto dado; devolve o que move e o que solta. */
    take(summary, { x = 100, y = 25, ...ev } = {}) {
      const grip = start(summary, "pointerdown", { pointerType: "touch", pointerId: 1, clientX: x, clientY: y, ...ev });
      const send = (kind, at = {}) => grip.dispatchEvent(Object.assign(new Event(kind), at));
      return {
        to: (clientX, clientY) => send("pointermove", { clientX, clientY }),
        drop: (kind = "pointerup") => (send(kind), new Promise((resolve) => setImmediate(resolve))),
      };
    },
    /** O Alt com as setas, com o foco na linha. */
    async step(summary, by) {
      start(summary, "row-move", { detail: { step: by } });
      await new Promise((resolve) => setImmediate(resolve));
    },
  };
}
const moves = (p) => p.pedidos.filter(([kind]) => kind === "todo/item/move").map(([, m]) => [m.uid, m.previous_uid]);

describe("arrastar uma tarefa", () => {
  it("a linha acompanha o dedo, as outras abrem espaço, e a ordem nova fica na lista", async () => {
    const s = onScreen();
    const held = s.take(WATER);
    held.to(100, 90);
    assert.deepEqual(s.shifts(), ["translateY(65px)", "translateY(-50px)", ""]);
    assert.ok(s.rows[0].classList.contains("dragging") && s.rows[1].classList.contains("shifting"));
    held.to(100, 140);
    assert.deepEqual(s.shifts(), ["translateY(115px)", "translateY(-50px)", "translateY(-50px)"]);
    await held.drop();
    assert.deepEqual([s.p.tasks(HOME), moves(s.p)], [[WASH, SWEEP, WATER, LAMP], [["h1", "h3"]]]);
    assert.deepEqual(s.p._list(HOME).items.map((i) => i.summary), [WASH, SWEEP, WATER, LAMP]);
    assert.deepEqual([s.shifts(), s.rows.some((r) => r.classList.contains("dragging") || r.classList.contains("shifting")), frame], [["", "", ""], false, null]);
    // para cima, até o primeiro lugar
    const other = onScreen();
    const up = other.take(SWEEP, { y: 125 });
    up.to(100, 20);
    assert.deepEqual(other.shifts(), ["translateY(50px)", "translateY(50px)", "translateY(-105px)"]);
    await up.drop();
    assert.deepEqual([other.p.tasks(HOME), moves(other.p)], [[SWEEP, WATER, WASH, LAMP], [["h3", undefined]]]);
  });

  it("solta no mesmo lugar, com o outro botão do mouse ou numa linha que já saiu da tela: nada muda", async () => {
    const s = onScreen();
    const held = s.take(WATER, { grip: { setPointerCapture() { throw new Error("o dedo já saiu"); } } });
    held.to(100, 140);
    held.to(100, 30);
    await held.drop("pointercancel");
    const right = s.take(WATER, { pointerType: "mouse", button: 2 });
    right.to(100, 140);
    await right.drop();
    const gone = onScreen({ keys: ["h1", "h2"] });
    const lost = gone.take(SWEEP);
    lost.to(100, 25);
    await lost.drop();
    for (const { p } of [s, gone]) assert.deepEqual([moves(p), p.tasks(HOME)], [[], [WATER, WASH, SWEEP, LAMP]]);
  });

  it("o servidor recusa: a ordem de antes volta, com o aviso", async () => {
    const s = onScreen();
    s.p.recusa = refusal("todo/item/move", "Não foi desta vez");
    const held = s.take(WATER);
    held.to(100, 140);
    held.drop();
    assert.deepEqual(s.p._list(HOME).items.map((i) => i.summary), [WASH, SWEEP, WATER, LAMP], "muda já, antes da resposta");
    await new Promise((resolve) => setImmediate(resolve));
    assert.deepEqual([s.p._list(HOME).items.map((i) => i.summary), s.p.toasts], [[WATER, WASH, SWEEP, LAMP], ["Não deu para reordenar esta lista"]]);
  });

  it("o Alt com as setas anda um lugar por vez, e para nas pontas", async () => {
    const s = onScreen();
    await s.step(WATER, 1);
    assert.deepEqual(s.p.tasks(HOME), [WASH, WATER, SWEEP, LAMP]);
    const last = onScreen();
    await last.step(SWEEP, 1);
    await last.step(WATER, -1);
    assert.deepEqual([moves(last.p), last.p.tasks(HOME)], [[], [WATER, WASH, SWEEP, LAMP]]);
  });

  it("dentro de um grupo, o primeiro lugar é logo depois do que vem antes dele na lista inteira", async () => {
    const s = onScreen({ keys: ["h2", "h3"], inGroup: true });
    await s.step(SWEEP, -1);
    assert.deepEqual([s.p.tasks(HOME), moves(s.p)], [[WATER, SWEEP, WASH, LAMP], [["h3", "h1"]]]);
    // o grupo que começa a lista: o primeiro lugar é o de cima
    const top = onScreen({ keys: ["h1", "h3"], inGroup: true });
    await top.step(SWEEP, -1);
    assert.deepEqual([top.p.tasks(HOME), moves(top.p)], [[SWEEP, WATER, WASH, LAMP], [["h3", undefined]]]);
  });

  it("no computador, em duas colunas: a linha anda nas duas direções e cada vizinha vai para o lugar da outra", async () => {
    const s = onScreen({ columns: 2 });
    const held = s.take(WATER, { pointerType: "mouse", button: 0 });
    held.to(110, 70);
    assert.deepEqual(s.shifts(), ["translate(10px, 45px)", "translate(-200px, 0px)", "translate(200px, -50px)"]);
    held.to(290, 30);
    assert.deepEqual(s.shifts(), ["translate(190px, 5px)", "translate(-200px, 0px)", ""]);
    await held.drop();
    assert.deepEqual(s.p.tasks(HOME), [WASH, WATER, SWEEP, LAMP]);
  });

  it("perto do pé ou do alto da tela, a lista rola, e a linha continua com o dedo", async () => {
    const s = onScreen();
    const held = s.take(WATER);
    const scrollsTo = (y) => (held.to(100, y), frame(), [s.scroller.scrollTop, s.shifts()[0]]);
    assert.deepEqual(scrollsTo(200), [0, "translateY(175px)"], "no meio da tela, não rola");
    assert.deepEqual(scrollsTo(360), [5, "translateY(340px)"]);
    assert.deepEqual(scrollsTo(370), [12, "translateY(357px)"], "mais perto da ponta, mais depressa");
    assert.deepEqual(scrollsTo(40), [7, "translateY(22px)"]);
    assert.deepEqual([scrollsTo(40), scrollsTo(40)], [[2, "translateY(17px)"], [0, "translateY(15px)"]]);
    await held.drop();
    assert.equal(frame, null, "soltou: a tela para de rolar");
  });
});
