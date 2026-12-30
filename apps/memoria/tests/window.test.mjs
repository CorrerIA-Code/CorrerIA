// O frontend/src/core/window-only.js, numa janela de mentira. O modo janela pelo endereço, o
// histórico só na memória (o navegador não ganha entrada nenhuma; o app recebe o popstate como sempre), os avisos só para
// a página em volta com a origem desta e as ordens só dela e da mesma origem.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { dialogFromUrl, historyInMemory, notify, listenCommands } from "../frontend/src/core/window-only.js";

/** Uma janela de mentira: o history do navegador (que conta as entradas de verdade), os ouvintes e a janela de cima. */
function fakeDialog({ dentro: inside = true, origem: origin = "http://casa.local:8123" } = {}) {
  const listeners = {};
  const ofBrowser = [];
  const win = {
    location: { origin: origin },
    history: {
      state: null,
      pushState: (st) => ofBrowser.push(["push", st]),
      replaceState: (st) => ofBrowser.push(["replace", st]),
      go: (n) => ofBrowser.push(["go", n]),
      back: () => ofBrowser.push(["back"]),
      forward: () => ofBrowser.push(["forward"]),
    },
    Event: class {
      constructor(type) {
        this.type = type;
      }
    },
    addEventListener: (t, f) => (listeners[t] = [...(listeners[t] || []), f]),
    removeEventListener: (t, f) => (listeners[t] = (listeners[t] || []).filter((x) => x !== f)),
    dispatchEvent: (e) => (listeners[e.type] || []).forEach((f) => f(e)),
  };
  const sent = [];
  win.parent = inside ? { postMessage: (msg, target) => sent.push([msg, target]) } : win;
  const send = (data, { source = win.parent, origin: originValue = origin } = {}) => (listeners.message || []).forEach((f) => f({ data, source, origin: originValue }));
  return { win, ouvintes: listeners, doNavegador: ofBrowser, enviados: sent, manda: send };
}
const tickMark = () => new Promise((r) => setTimeout(r, 5));

describe("window-only.js: o modo janela pelo endereço", () => {
  it("?novo=<tipo>&janela=1: o tipo; sem o janela=1, nada", () => {
    assert.deepEqual(dialogFromUrl("?novo=folha&janela=1"), { tipo: "folha" });
    assert.deepEqual(dialogFromUrl("?janela=1&novo=categoria"), { tipo: "categoria" });
    assert.deepEqual(dialogFromUrl("?janela=1"), { tipo: "" }, "sem o tipo: o app avisa o erro");
    assert.equal(dialogFromUrl("?novo=folha"), null);
    assert.equal(dialogFromUrl("?novo=folha&janela=0"), null);
    assert.equal(dialogFromUrl(""), null);
    assert.equal(dialogFromUrl(), null);
    assert.equal(dialogFromUrl(`?janela=1&novo=${"x".repeat(80)}`).tipo.length, 40, "cortado");
  });

  it("1.98.0: a Nova folha de um equipamento do InventarIA leva o id e o nome do item", () => {
    assert.deepEqual(dialogFromUrl("?novo=folha&janela=1&equipamento=it-12&nome=Geladeira%20%20Frost%20"), { tipo: "folha", equipamento: "it-12", nome: "Geladeira Frost" });
    assert.deepEqual(dialogFromUrl("?novo=folha&janela=1&equipamento=it_1.b"), { tipo: "folha", equipamento: "it_1.b" }, "sem o nome");
    assert.deepEqual(dialogFromUrl("?novo=folha&janela=1&equipamento=a%20b&nome=X"), { tipo: "folha" }, "um id que não é um id fica de fora, com o nome");
    assert.deepEqual(dialogFromUrl(`?novo=folha&janela=1&equipamento=${"x".repeat(81)}`), { tipo: "folha" }, "comprido demais");
    assert.equal(dialogFromUrl(`?novo=folha&janela=1&equipamento=e1&nome=${"n".repeat(120)}`).nome.length, 80, "o nome cortado");
  });
});

describe("window-only.js: o histórico só na memória", () => {
  it("o pushState e o replaceState mudam o state daqui, e o navegador não ganha nada", () => {
    const { win, doNavegador: ofBrowser } = fakeDialog();
    const h = historyInMemory(win);
    assert.equal(win.history.state, null);
    win.history.pushState({ rvSheet: true }, "");
    assert.deepEqual(win.history.state, { rvSheet: true });
    win.history.pushState({ ...win.history.state, rvStep: true }, "");
    assert.deepEqual(win.history.state, { rvSheet: true, rvStep: true });
    win.history.replaceState({ rvSheet: true, rvCam: false }, "");
    assert.deepEqual(win.history.state, { rvSheet: true, rvCam: false });
    assert.equal(h.tamanho(), 3);
    assert.deepEqual(ofBrowser, [], "nenhuma entrada no navegador");
  });

  it("o state é uma cópia: mudar o objeto depois não muda a entrada", () => {
    const { win } = fakeDialog();
    historyInMemory(win);
    const st = { rvSheet: true };
    win.history.pushState(st, "");
    st.rvSheet = false;
    assert.deepEqual(win.history.state, { rvSheet: true });
  });

  it("o back, o go e o forward andam na pilha e avisam com o popstate depois (como o navegador)", async () => {
    const { win, doNavegador: ofBrowser } = fakeDialog();
    const h = historyInMemory(win);
    const seenItems = [];
    win.addEventListener("popstate", () => seenItems.push(win.history.state));
    win.history.pushState({ a: 1 }, "");
    win.history.pushState({ a: 2 }, "");
    win.history.back();
    assert.deepEqual(seenItems, [], "ainda não: o popstate vem depois");
    await tickMark();
    assert.deepEqual(seenItems, [{ a: 1 }]);
    win.history.forward();
    await tickMark();
    assert.deepEqual(seenItems.at(-1), { a: 2 });
    win.history.go(-2);
    await tickMark();
    assert.equal(win.history.state, null);
    assert.equal(h.onde(), 0);
    const before = seenItems.length;
    win.history.back();
    win.history.go(0);
    win.history.go();
    await tickMark();
    assert.equal(seenItems.length, before, "no começo da pilha (e o go(0)): nada acontece");
    win.history.go(5);
    await tickMark();
    assert.deepEqual(win.history.state, { a: 2 }, "o forward além do fim para no fim");
    // um pushState depois de voltar corta o que vinha à frente
    win.history.back();
    await tickMark();
    win.history.pushState({ b: 1 }, "");
    assert.equal(h.tamanho(), 3);
    win.history.forward();
    await tickMark();
    assert.deepEqual(win.history.state, { b: 1 });
    assert.deepEqual(ofBrowser, []);
  });

  it("sem o PopStateEvent (um navegador antigo), o Event comum", async () => {
    const { win } = fakeDialog();
    historyInMemory(win);
    let kind = "";
    win.addEventListener("popstate", (e) => (kind = e.type));
    win.history.pushState({ x: 1 }, "");
    win.history.back();
    await tickMark();
    assert.equal(kind, "popstate");
  });
});

describe("window-only.js: os avisos e as ordens", () => {
  it("o aviso vai para a página em volta, só para a mesma origem; fora de um quadro, não vai", () => {
    const f = fakeDialog();
    assert.equal(notify({ novo: "pronto", tipo: "folha" }, f.win), true);
    assert.deepEqual(f.enviados, [[{ novo: "pronto", tipo: "folha" }, "http://casa.local:8123"]]);
    const outside = fakeDialog({ dentro: false });
    assert.equal(notify({ novo: "pronto", tipo: "folha" }, outside.win), false);
    const broken = fakeDialog();
    broken.win.parent.postMessage = () => {
      throw new Error("outra origem");
    };
    assert.equal(notify({ novo: "salvo", tipo: "bloco" }, broken.win), false);
  });

  it("a ordem fechar só da página em volta e da mesma origem; qualquer outra coisa, nada", () => {
    const f = fakeDialog();
    let n = 0;
    const disable = listenCommands(() => n++, f.win);
    f.manda({ novo: "fechar" });
    assert.equal(n, 1);
    f.manda({ novo: "fechar" }, { origin: "http://outro.site" });
    f.manda({ novo: "fechar" }, { source: {} });
    f.manda({ novo: "abrir" });
    f.manda("fechar");
    f.manda(null);
    assert.equal(n, 1, "de outra origem, de outra janela ou outra ordem: nada");
    disable();
    f.manda({ novo: "fechar" });
    assert.equal(n, 1, "desligado");
    const outside = fakeDialog({ dentro: false });
    let m = 0;
    listenCommands(() => m++, outside.win);
    outside.manda({ novo: "fechar" }, { source: outside.win });
    assert.equal(m, 0, "fora de um quadro, ninguém manda");
  });
});
