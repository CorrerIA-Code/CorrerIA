// O Voltar do celular nas janelas (shared/lit/navigation.js): cada janela, cada passo e o que abre por cima dela tem uma entrada no histórico, e o
// Voltar fecha uma coisa de cada vez. O histórico é de mentira, com as entradas de verdade. O mesmo teste nos três apps.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import "./_lit.mjs";
import { with_ } from "./_screen.mjs";

const { APP } = await import("../frontend/src/core/app.js");
const { NavigationBase } = await import("../frontend/src/shared/navigation.js");

let h;
/** Um histórico com as entradas empilhadas; o go anda e avisa quem ouve o popstate. */
function historyLog(onGoBack = () => {}) {
  h = {
    pilha: [{}],
    get state() {
      return this.pilha.at(-1);
    },
    pushState(s) {
      this.pilha.push(s);
    },
    replaceState(s) {
      this.pilha[this.pilha.length - 1] = s;
    },
    go(n) {
      this.pilha.length += n;
      onGoBack();
    },
    back() {
      this.go(-1);
    },
  };
  globalThis.history = h;
}
class Screen extends with_(NavigationBase) {
  constructor(o = {}) {
    super();
    this.foi = [];
    this.focos = 0;
    this._storeOpened = () => {};
    this.campos[".sheet"] = { contains: () => false, focus: () => this.focos++ };
    Object.assign(this, o);
  }
  _go(...a) {
    this.foi.push(a);
  }
  _fromMenu() {
    return !!h.state.rvUp;
  }
  _configTabs() {
    return [["integracoes", "Integrações"], ["dados", "Dados"]];
  }
  _view() {
    return { name: "config", tab: this.aba };
  }
}
let mouse = true;
globalThis.matchMedia = () => ({ matches: mouse });
beforeEach(() => ((mouse = true), historyLog()));
afterEach(() => mock.timers.reset());

describe("abrir uma janela", () => {
  it("põe uma entrada; no computador, o foco vai para ela; trocar de janela não põe outra", async () => {
    const t = new Screen();
    await t._openSheet("confirm", { title: "x" });
    assert.deepEqual([t._sheet, h.pilha.length, h.state.rvSheet, t.focos], ["confirm", 2, true, 1]);
    await t._openSheet("backups", {});
    assert.deepEqual([t._sheet, h.pilha.length, t.focos], ["backups", 2, 1]);
    mouse = false;
    const phone = new Screen();
    await phone._openSheet("confirm");
    assert.equal(phone.focos, 0, "no celular, o teclado não abre sozinho");
  });

  it("espera o Voltar que ainda está andando; aberta por outro app, sem entrada", async () => {
    const t = new Screen();
    let release;
    t._popping = new Promise((ok) => (release = ok));
    const goes = t._openSheet("confirm");
    assert.equal(t._sheet, null);
    release();
    await goes;
    assert.equal(t._sheet, "confirm");
    historyLog();
    const o = new Screen({ _noInputs: () => true });
    await o._openSheet("item");
    o._openSubSheet("confirm", {});
    assert.deepEqual([h.pilha.length, o._sheet, o.updates], [1, "confirm", 1]);
  });

  it("uma por cima da outra guarda a de baixo; sem nenhuma, abre como a primeira", async () => {
    const t = new Screen();
    await t._openSubSheet("lembrar", { a: 1 });
    assert.equal(t._parentSheet, undefined);
    await t._openSubSheet("confirm", { b: 2 });
    assert.deepEqual([t._parentSheet.sheet, t._parentSheet.form, h.state.rvSub, h.pilha.length], ["lembrar", { a: 1 }, true, 3]);
    await t._openSubSheet("outra", {}, true);
    assert.equal(h.pilha.length, 3, "a entrada da câmera vira a desta janela");
  });
});

describe("um passo da janela da IA", () => {
  const inAi = async (o) => {
    const t = new Screen(o);
    await t._openSheet(APP.janelaIa, { step: "pick" });
    return t;
  };
  it("ganha uma entrada só, e só ali", async () => {
    const t = await inAi();
    t._stepEnter();
    t._stepEnter();
    assert.deepEqual([h.pilha.length, h.state.rvStep, t._step], [3, true, true]);
    historyLog();
    const another = new Screen();
    await another._openSheet("confirm");
    another._stepEnter();
    assert.equal(h.pilha.length, 2);
    historyLog();
    const onTop = await inAi({ _parentSheet: { sheet: "item" } });
    onTop._stepEnter();
    assert.equal(h.pilha.length, 2, "aberta de um item novo, o Voltar volta para ele");
  });

  it("depois da câmera, a entrada dela vira a do passo", async () => {
    const t = await inAi();
    h.pushState({ ...h.state, rvCam: true });
    t._stepEnter(true);
    assert.deepEqual([h.pilha.length, h.state.rvStep, h.state.rvCam], [3, true, false]);
  });

  it("desistir da escolha da foto tira a entrada que sobrou da câmera; sem sobra, nada", async () => {
    const t = await inAi();
    h.pushState({ ...h.state, rvCam: false });
    t._leftoverGoes();
    assert.equal(h.pilha.length, 3);
    t._leftover = true;
    t._leftoverGoes();
    assert.deepEqual([h.pilha.length, t._leftover], [2, false]);
    t._leftover = true;
    t._stepEnter();
    assert.equal(h.pilha.length, 2, "e o passo que vem aproveita a que sobrou");
  });
});

describe("o que abre por cima da janela", () => {
  it("o microfone põe uma entrada quando abre e a tira quando fecha", async () => {
    const t = new Screen();
    await t._openSheet("chat");
    t._chatRec = {};
    t._overSync();
    t._overSync();
    assert.deepEqual([h.pilha.length, h.state.rvOver], [3, true]);
    t._chatRec = null;
    t._overSync();
    assert.equal(h.pilha.length, 2);
    t._overSync();
    assert.equal(h.pilha.length, 2);
    t._cam = {};
    t._chatRec = {};
    t._overSync();
    assert.equal(h.pilha.length, 2, "com a câmera aberta, a entrada é a dela");
  });
});

describe("tirar uma entrada", () => {
  it("termina quando o Voltar chega; se ele não vier, em 0,6 s; sem a entrada, na hora", async () => {
    mock.timers.enable({ apis: ["setTimeout"] });
    const t = new Screen();
    await t._popEntry("rvSheet");
    assert.equal(t._popping, undefined);
    h.pushState({ rvSheet: true });
    const p = t._popEntry("rvSheet");
    assert.equal(t._popping, p);
    t._popWaiters[0](); // o popstate do app
    await p;
    assert.deepEqual([t._popping, t._popWaiters, h.pilha.length], [null, [], 1]);
    h.pushState({ rvSub: true });
    const q = t._popEntry("rvSub");
    mock.timers.tick(600);
    await q;
    assert.equal(t._popping, null);
  });
});

describe("as telas", () => {
  it("‹ Mais volta ao menu de onde veio, ou vai a ele; o Voltar do alto, à tela de antes ou ao Agora", () => {
    const t = new Screen();
    t._toMenu();
    assert.deepEqual(t.foi, [["/mais", true]]);
    t._openFromMenu("/config");
    assert.deepEqual([t.foi[1], t.haptics], [["/config", false, { rvUp: true }], ["light"]]);
    h.pushState({ rvUp: true });
    t._toMenu();
    assert.deepEqual([h.pilha.length, t.foi.length], [1, 2]);
    t._back();
    assert.deepEqual(t.foi[2], ["", true]);
    h.pushState({ rvDepth: 1 });
    t._back();
    assert.deepEqual([h.pilha.length, t.foi.length], [1, 3]);
  });

  it("as abas das Configurações: o endereço de cada uma, e a que não existe cai na primeira", () => {
    const t = new Screen();
    assert.deepEqual(["integracoes", "dados"].map((a) => t._configPath(a)), ["/config", "/config/dados"]);
    assert.equal(t._configTab(), "integracoes");
    t.aba = "dados";
    assert.equal(t._configTab(), "dados");
    t.aba = "inventada";
    assert.equal(t._configTab(), "integracoes");
  });

  it("o olá usa o primeiro nome de quem está na tela", () => {
    assert.equal(new Screen({ _user: { name: " Ana Maria " } })._userName(), "Ana");
    assert.equal(new Screen()._userName(), "");
  });
});

it("o navegador que não deixa mexer no histórico não derruba a tela", async () => {
  const no = () => {
    throw new Error("não");
  };
  Object.assign(h, { pushState: no, replaceState: no });
  const t = new Screen();
  await t._openSheet(APP.janelaIa, {});
  t._stepEnter();
  t._chatRec = {};
  t._overSync();
  await t._openSubSheet("confirm", {});
  assert.equal(t._sheet, "confirm");
});
