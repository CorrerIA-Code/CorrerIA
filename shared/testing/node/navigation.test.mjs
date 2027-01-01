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
    this._storesPop = () => !!this.pergunta; // (o unsaved-changes.js) com mudança, a pergunta, e a janela fica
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

describe("o que o Voltar tirou", () => {
  /** Uma tela com o que para e o que se espera anotados. */
  const open = async (sheet, form = {}, o = {}) => {
    const t = new Screen({ parou: [], _popWaiters: [], ...o });
    for (const n of ["_stopVoice", "_chatStop", "_chatMicCancel"]) t[n] = () => t.parou.push(n);
    t._setForm = (changes) => (t._form = { ...t._form, ...changes });
    t._hasChanged = () => !!t.mudou;
    await t._openSheet(sheet, form);
    t._popWaiters = [() => t.parou.push("esperava")];
    return t;
  };

  it("só o microfone, o menu do clipe ou as perguntas: a janela continua", async () => {
    const t = await open("item", { step: "voice", rec: "on" }, { _rec: {} });
    t._overSync();
    assert.equal(t._overClosed(), false, "a entrada ainda está lá");
    h.pilha.pop();
    assert.deepEqual([t._overClosed(), t._sheet, t._form.rec, t.parou], [true, "item", "off", ["_stopVoice", "esperava"]]);
    t._rec = null;
    assert.equal(t._overClosed(), false, "nada aberto por cima");
    const chat = await open("chat", null, { _chatRec: {} });
    assert.deepEqual([chat._overClosed(), chat.parou], [true, ["_chatMicCancel", "esperava"]]);
    chat._cam = {};
    assert.equal(chat._overClosed(), false, "com a câmera aberta, é ela que fecha");
  });

  it("o passo do Ler com IA: volta para as opções, e a leitura que vinha não vale mais", async () => {
    const t = await open(APP.janelaIa, { step: "text", error: "x" }, { _importToken: 7 });
    assert.equal(t._stepLeft(), false, "sem passo nenhum");
    t._stepEnter();
    assert.equal(t._stepLeft(), false, "a entrada dele ainda está lá");
    h.pilha.pop();
    assert.deepEqual([t._stepLeft(), t._form, t._step, t._importToken, t.parou], [true, { step: "pick", error: null, note: null }, false, 0, ["_stopVoice", "esperava"]]);
    t._stepEnter();
    h.pilha.length = 1; // saiu a janela inteira
    assert.deepEqual([t._stepLeft(), t._step], [false, false], "quem fecha é o resto do Voltar");
  });

  it("a janela aberta de dentro de outra: a de baixo volta com o que já estava escrito", async () => {
    const t = await open("item", { nome: "Arroz" });
    t._stores = "guardado";
    await t._openSubSheet("lembrar", { b: 1 });
    t._leaving = true;
    assert.equal(t._subLeft(), false);
    h.pilha.pop();
    assert.deepEqual([t._subLeft(), t._sheet, t._form, t._stores, t._leaving, t._parentSheet], [true, "item", { nome: "Arroz" }, "guardado", false, null]);
    assert.deepEqual(t.parou, ["_stopVoice", "esperava"]);
    await t._openSubSheet("lembrar", {});
    h.pilha.pop();
    t.pergunta = true;
    assert.deepEqual([t._subLeft(), t._sheet], [true, "lembrar"], "com mudança, a pergunta é sobre ela, e as duas ficam");
    t.pergunta = false;
    h.pilha.length = 1;
    assert.deepEqual([t._subLeft(), t._sheet, t._parentSheet], [false, "item", null], "saíram as duas entradas: a de baixo responde por ela, no resto do Voltar");
  });

  it("o X da de cima volta para a de baixo; com mudança ou sem nenhuma embaixo, não é aqui", async () => {
    const t = await open("item", { nome: "Arroz" });
    assert.equal(t._closesSub(), false);
    await t._openSubSheet("lembrar", {});
    t.mudou = true;
    assert.deepEqual([t._closesSub(), t._sheet], [false, "lembrar"], "a pergunta vem antes");
    t.mudou = false;
    assert.deepEqual([t._closesSub(), t._sheet, t._form, h.pilha.length, t._overPop], [true, "item", { nome: "Arroz" }, 2, undefined]);
    assert.deepEqual(t.parou, ["_stopVoice", "_chatStop"]);
    await t._openSubSheet("chat", {});
    t._chatRec = {};
    t._overSync();
    assert.deepEqual([t._closesSub(), h.pilha.length, t._overPop], [true, 2, true], "a entrada do microfone sai junto");
    historyLog();
    const alone = await open("item", { a: 1 }, { _noInputs: () => true });
    alone._openSubSheet("lembrar", {});
    alone.updates = 0;
    assert.deepEqual([alone._closesSub(), alone._sheet, h.pilha.length, alone.updates], [true, "item", 1, 1], "a janela de outro app não tem entradas");
  });
});

describe("arrastar para o lado", () => {
  const drags = (name, from, to, o = {}) => {
    const t = new Screen({ abas: [], ...o });
    t._view = () => ({ name });
    t._goTab = (path) => t.abas.push(path);
    t._tabOrder = () => [["agora", ""], ["meio", "/meio"], ["mais", "/mais"]];
    t._swipeOut = (v) => (v.name === "dentro" ? (d) => t.abas.push(`volta ${d}`) : null);
    t.renderRoot.querySelector = () => null;
    t._sw = { x: from, y: 300, at: Date.now() };
    t._onSwipeEnd({ changedTouches: [{ clientX: to, clientY: 300 }] });
    assert.equal(t._sw, null);
    return [t.abas, t.haptics.length];
  };

  it("vai à aba do lado, e não passa da primeira nem da última", () => {
    assert.deepEqual(drags("agora", 300, 100), [["/meio"], 1]);
    assert.deepEqual(drags("meio", 100, 300), [[""], 1]);
    assert.deepEqual(drags("agora", 100, 300), [[], 0]);
    assert.deepEqual(drags("mais", 300, 100), [[], 0]);
    assert.deepEqual(drags("outra", 300, 100), [[], 0], "uma tela que não é aba");
    assert.deepEqual(drags("agora", 300, 270), [[], 0], "um toque não é arrastar");
  });

  it("dentro de outra tela, só para a direita, que volta; com uma janela ou a câmera, nada", () => {
    assert.deepEqual(drags("dentro", 100, 300), [["volta -1"], 1]);
    assert.deepEqual(drags("dentro", 300, 100), [[], 0]);
    assert.deepEqual(drags("agora", 300, 100, { _sheet: "item" }), [[], 0]);
    assert.deepEqual(drags("agora", 300, 100, { _cam: {} }), [[], 0]);
  });

  it("a tela que toma o lugar de outra conta pela que está à vista", () => {
    assert.deepEqual(drags("trocada", 300, 100, { _shownView: () => ({ name: "meio" }) }), [["/mais"], 1]);
  });
});

describe("as telas", () => {
  it("do Ler com IA para a escolha da IA, com ela à vista; a aba em que se estava dá o lugar, e o Agora fica no caminho", async () => {
    for (const [name, replaces] of [["config", true], ["now", false]]) {
      const t = new Screen({ fechou: 0 });
      t._closeSheet = () => t.fechou++;
      t._view = () => ({ name });
      t._go = (...a) => (t.foi.push(a), Promise.resolve());
      t.campos["#leitura-ia"] = { scrollIntoView: (o) => t.foi.push(o.block) };
      t._goAiSettings();
      await new Promise((r) => setImmediate(r));
      assert.deepEqual([t.fechou, t.foi], [1, [["/config", replaces], "start"]]);
    }
  });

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
