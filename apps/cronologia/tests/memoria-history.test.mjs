// O histórico da janela do Adicionar pelo CorrerIA na memória (o mesmo do window-only.js do ResolvIA 2.126.0, com os testes dele) e o app que o liga só
// no ?novo=<tipo>&janela=1
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { historyInMemory } from "../frontend/src/shared/memory-history.js";

const SCREEN = "https://casa.local:8123/api/hassio_ingress/Tk3n-Ab_12345";
const after = () => new Promise((r) => setTimeout(r, 5));

/** O history do navegador, de mentira: guarda cada chamada (nenhuma pode acontecer na janela). */
class BrowserHistory {
  constructor() {
    this.chamadas = [];
  }
  get state() {
    return null;
  }
  pushState(s) {
    this.chamadas.push(["pushState", s]);
  }
  replaceState(s) {
    this.chamadas.push(["replaceState", s]);
  }
  back() {
    this.chamadas.push(["back"]);
  }
  forward() {
    this.chamadas.push(["forward"]);
  }
  go(n) {
    this.chamadas.push(["go", n]);
  }
}

/** Uma página (window) de mentira: o endereço, o history, os eventos e a página em volta (o CorrerIA). */
function page(href = `${SCREEN}/?novo=item&janela=1`, { quadro: board = true, recusa: refusal = false } = {}) {
  const listeners = {};
  const correria = {
    recebidas: [],
    postMessage(data, origin) {
      if (refusal) throw new Error("outra origem");
      this.recebidas.push({ dados: data, origem: origin });
    },
  };
  const win = {
    location: new URL(href),
    history: new BrowserHistory(),
    Event,
    addEventListener(t, f) {
      (listeners[t] ||= []).push(f);
    },
    removeEventListener(t, f) {
      listeners[t] = (listeners[t] || []).filter((x) => x !== f);
    },
    dispatchEvent(ev) {
      for (const f of [...(listeners[ev.type] || [])]) f(ev);
      return true;
    },
    ouvintes: listeners,
    correria,
  };
  win.parent = board ? correria : win;
  /** Uma mensagem que chega a esta página (de quem, de que origem). */
  win.chega = (data, { source = correria, origin = win.location.origin } = {}) => win.dispatchEvent({ type: "message", data, source, origin });
  win.avisos = () => correria.recebidas.map((r) => r.dados);
  return win;
}

describe("o histórico na memória", () => {
  it("as entradas andam na memória, com o popstate de sempre (depois); o do navegador fica como estava", async () => {
    const win = page();
    const pops = [];
    win.addEventListener("popstate", (e) => pops.push(e.state));
    const h = historyInMemory(win);
    assert.equal(historyInMemory(win), h, "uma vez só");
    assert.deepEqual([h.pos, h.tamanho, win.history.state], [0, 1, null]);
    win.history.pushState({ rvSheet: true }, "");
    win.history.pushState({ rvSheet: true, rvSub: true }, "");
    assert.deepEqual([h.pos, h.tamanho], [2, 3]);
    assert.deepEqual(win.history.state, { rvSheet: true, rvSub: true });
    win.history.replaceState({ rvSheet: true, rvSub: false }, "");
    assert.deepEqual(win.history.state, { rvSheet: true, rvSub: false });
    win.history.back();
    assert.deepEqual(pops, [], "o popstate vem depois, como o do navegador");
    await after();
    assert.deepEqual(pops, [{ rvSheet: true }]);
    win.history.forward();
    await after();
    assert.deepEqual(pops.at(-1), { rvSheet: true, rvSub: false });
    win.history.go(-2);
    await after();
    assert.deepEqual([h.pos, pops.at(-1)], [0, null]);
    // fora da pilha (e o go(0)): nada, como no navegador
    win.history.back();
    win.history.go(5);
    win.history.go(0);
    win.history.go();
    await after();
    assert.equal(pops.length, 3);
    // uma entrada nova tira as da frente
    win.history.pushState({ rvSheet: true }, "");
    assert.deepEqual([h.pos, h.tamanho], [1, 2]);
    win.history.forward();
    await after();
    assert.equal(pops.length, 3);
    assert.deepEqual(win.history.chamadas, [], "nenhuma entrada no histórico do navegador");
  });

  it("o state é uma cópia (mudar o que veio não muda a entrada), também do que o structuredClone recusa", () => {
    const win = page();
    historyInMemory(win);
    win.history.pushState({ rvSheet: true, lista: ["todo.casa"] }, "");
    win.history.state.lista.push("todo.compras");
    assert.deepEqual(win.history.state, { rvSheet: true, lista: ["todo.casa"] });
    win.history.replaceState({ rvSheet: true, fn: () => 1 }, ""); // uma função: o structuredClone recusa, o JSON tira
    assert.deepEqual(win.history.state, { rvSheet: true });
  });

  it("com o PopStateEvent da página, o evento é dele", async () => {
    const win = page();
    win.PopStateEvent = class extends Event {
      constructor(type, init) {
        super(type);
        this.state = init.state;
        this.dela = true;
      }
    };
    let ev = null;
    win.addEventListener("popstate", (e) => (ev = e));
    historyInMemory(win);
    win.history.pushState({ rvCam: true }, "");
    win.history.back();
    await after();
    assert.equal(ev.dela, true);
    assert.equal(ev.state, null);
  });
});

describe("o app liga o histórico na memória só na janela", () => {
  it("o cronologia-app.js chama o historicoNaMemoria com o JANELA, antes de qualquer entrada", () => {
    const app = readFileSync(new URL("../frontend/src/core/cronologia-app.js", import.meta.url), "utf8");
    assert.match(app, /const DIALOG = [^\n]*\n[^\n]*\nif \(DIALOG && typeof window !== "undefined"\) historyInMemory\(window\);/);
    assert.match(app, /^import \{ historyInMemory \} from "\.\.\/shared\/memory-history\.js";/m);
  });
});
