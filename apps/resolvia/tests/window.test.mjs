// O Adicionar do CorrerIA (frontend/src/core/window-only.js; o contrato «Adicionar pelo CorrerIA», o mesmo nos 8 apps). à janela do próprio app por cima
// do CorrerIA: "pode criar". Aqui, sem navegador: o endereço, os avisos para a página em volta, as ordens dela, o histórico na memória (nenhuma
// entrada no do navegador) e o caminho da janela no app.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { KINDS, newDialogRequest, notify, listenCommands, historyInMemory, DialogMixin } from "../frontend/src/core/window-only.js";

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
  win.arrives = (data, { source = correria, origin = win.location.origin } = {}) => win.dispatchEvent({ type: "message", data, source, origin });
  win.avisos = () => correria.recebidas.map((r) => r.dados);
  return win;
}

describe("o endereço da janela", () => {
  it("?novo=<tipo>&janela=1: só a janela; sem o janela=1, o app normal; sem o novo, nada", () => {
    assert.deepEqual(newDialogRequest(`${SCREEN}/?novo=item&janela=1`), { tipo: "item", janela: true });
    assert.deepEqual(newDialogRequest(`${SCREEN}/?janela=1&novo=%20item%20`), { tipo: "item", janela: true });
    assert.deepEqual(newDialogRequest(`${SCREEN}/?novo=item`), { tipo: "item", janela: false });
    assert.deepEqual(newDialogRequest(`${SCREEN}/?novo=item&janela=0`), { tipo: "item", janela: false });
    assert.equal(newDialogRequest(`${SCREEN}/`), null);
    assert.equal(newDialogRequest(`${SCREEN}/?novo=&janela=1`), null);
    assert.equal(newDialogRequest("não é um endereço"), null);
    assert.equal(newDialogRequest(`${SCREEN}/?novo=${"x".repeat(90)}&janela=1`).tipo.length, 40);
    // A Nova tarefa da ficha de um item do InventarIA já vem com o item; um id estranho fica de fora
    assert.deepEqual(newDialogRequest(`${SCREEN}/?novo=item&janela=1&equipamento=i-geladeira_01`), { tipo: "item", janela: true, equip: "i-geladeira_01" });
    assert.deepEqual(newDialogRequest(`${SCREEN}/?novo=item&janela=1&equipamento=${encodeURIComponent("<x>")}`), { tipo: "item", janela: true });
    // O nome, o dia e a hora do que outro app já sabe; sem o dia, a hora não vale
    assert.deepEqual(newDialogRequest(`${SCREEN}/?novo=item&janela=1&nome=${encodeURIComponent("Marcar o  exame")}&data=2027-01-08&hora=15:30`), { tipo: "item", janela: true, nome: "Marcar o exame", data: "2027-01-08", hora: "15:30" });
    assert.deepEqual(newDialogRequest(`${SCREEN}/?novo=item&janela=1&nome=Exame&data=2027-13-01&hora=15:30`), { tipo: "item", janela: true, nome: "Exame" });
  });

  it("o que o + daqui cria pela janela: o Item", () => {
    assert.deepEqual(KINDS, ["item", "lista"]); // A Lista (a Nova lista)
  });
});

describe("os avisos para a página em volta", () => {
  it("só para a de cima, com a origem desta página", () => {
    const win = page();
    assert.equal(notify({ novo: "pronto", tipo: "item" }, win), true);
    assert.deepEqual(win.correria.recebidas, [{ dados: { novo: "pronto", tipo: "item" }, origem: "https://casa.local:8123" }]);
  });

  it("fora de um quadro, nenhum aviso; a página em volta de outra origem também não", () => {
    const outside = page(undefined, { quadro: false });
    assert.equal(notify({ novo: "pronto", tipo: "item" }, outside), false);
    assert.equal(notify({ novo: "pronto" }, null), false);
    const another = page(undefined, { recusa: true });
    assert.equal(notify({ novo: "pronto", tipo: "item" }, another), false);
    assert.deepEqual(another.correria.recebidas, []);
  });
});

describe("as ordens da página em volta", () => {
  it("{novo: \"fechar\"} só da de cima e da mesma origem; o resto não conta; e para quando pedem", () => {
    const win = page();
    const sortOrders = [];
    const to = listenCommands((o) => sortOrders.push(o), win);
    win.arrives({ novo: "fechar" });
    win.arrives({ novo: "fechar" }, { source: {} }); // outra página (um outro quadro)
    win.arrives({ novo: "fechar" }, { origin: "https://outra.casa" });
    win.arrives({ novo: "abrir" });
    win.arrives(null);
    win.arrives("fechar");
    assert.deepEqual(sortOrders, [{ novo: "fechar" }]);
    to();
    win.arrives({ novo: "fechar" });
    assert.equal(sortOrders.length, 1);
    assert.deepEqual(win.ouvintes.message, []);
  });
});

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

/** O app de mentira: a janela do item abre com uma entrada (no histórico de agora) e fecha no Voltar; o _requestClose é o X. */
class Base {
  constructor() {
    this._sheet = null;
    this.updates = 0;
    this.abertos = [];
    this.xs = 0;
    this.listas = true;
    this.prontos = 0;
  }
  requestUpdate() {
    this.updates++;
  }
  async _newReady() {
    this.prontos++;
    await after();
  }
  _newOpen(kind) {
    this.abertos.push(kind);
    if (!this.listas) return;
    this._sheet = "item";
    this._janelaWin.history.pushState({ rvSheet: true }, "");
  }
  _requestClose() {
    this.xs++;
    this._sheet = null;
  }
}
const App = DialogMixin(Base);
function open(href) {
  const win = page(href);
  const app = new App();
  app._dialogRead(win);
  // o Voltar do app: saiu a entrada da janela, a janela fecha
  win.addEventListener("popstate", () => {
    if (!(win.history.state && win.history.state.rvSheet)) app._sheet = null;
    app._dialogView();
  });
  return { win, app };
}

describe("a janela de cadastro sozinha (?novo=item&janela=1)", () => {
  it("abre a janela do tipo quando a tela tem o que precisa, e avisa pronto uma vez", async () => {
    const { win, app } = open();
    assert.deepEqual([app._dialog.tipo, app._dialog.fase], ["item", "abrindo"]);
    await app._dialogStart();
    assert.deepEqual([app.prontos, app.abertos, app._sheet], [1, ["item"], "item"]);
    app._dialogView();
    app._dialogView();
    assert.deepEqual(win.avisos(), [{ novo: "pronto", tipo: "item" }]);
    assert.equal(app._dialog.fase, "aberta");
    assert.deepEqual(win.history.chamadas, [], "nenhuma entrada no histórico do navegador");
  });

  it("um tipo que o app não tem: fechou com o erro, sem abrir nada", async () => {
    const { win, app } = open(`${SCREEN}/?novo=bem&janela=1`);
    await app._dialogStart();
    assert.deepEqual(win.avisos(), [{ novo: "fechou", tipo: "bem", erro: "tipo" }]);
    assert.deepEqual([app.abertos, app._sheet, app._dialog.fase], [[], null, "fim"]);
    win.arrives({ novo: "fechar" });
    assert.deepEqual(win.avisos().at(-1), { novo: "fechou", tipo: "bem", erro: "tipo" }, "a ordem de fechar depois do fim: o último aviso de novo");
  });

  it("a ordem fechar sem mudança: o Voltar do app fecha a janela, e vai o fechou", async () => {
    const { win, app } = open();
    await app._dialogStart();
    app._dialogView();
    win.arrives({ novo: "fechar" });
    await after();
    assert.equal(app._sheet, null);
    assert.deepEqual(win.avisos(), [{ novo: "pronto", tipo: "item" }, { novo: "fechou", tipo: "item" }]);
    assert.equal(app.xs, 0);
    app._dialogView();
    assert.equal(win.avisos().length, 2, "uma vez só");
    assert.deepEqual(win.history.chamadas, []);
  });

  it("a ordem fechar com a janela sem entrada na memória: o X", async () => {
    const { win, app } = open();
    app._newOpen = function () {
      this._sheet = "item";
    };
    await app._dialogStart();
    app._dialogView();
    win.arrives({ novo: "fechar" });
    assert.equal(app.xs, 1);
    app._dialogView();
    assert.deepEqual(win.avisos(), [{ novo: "pronto", tipo: "item" }, { novo: "fechou", tipo: "item" }]);
  });

  it("a ordem de um link que espera lá: a janela fecha inteira, ou diz «continua» quando a pessoa fica nela", async () => {
    const { win, app } = open();
    await app._dialogStart();
    app._dialogView();
    const asked = [];
    app._fromOutside = (go) => asked.push(go);
    app._closeSheet = () => (app._sheet = null);
    win.arrives({ novo: "fechar", link: true });
    assert.deepEqual([asked.length, app.xs, app._sheet], [1, 0, "item"], "a pergunta é a do link de fora, também com ela já aberta");
    app._dialogStays();
    assert.deepEqual(win.avisos().at(-1), { novo: "continua", tipo: "item" });
    // com a câmera aberta, só ela fecha
    app._cam = {};
    win.arrives({ novo: "fechar", link: true });
    assert.deepEqual([asked.length, win.avisos().filter((x) => x.novo === "continua").length], [1, 2]);
    app._cam = null;
    asked[0]();
    app._dialogView();
    assert.deepEqual(win.avisos().at(-1), { novo: "fechou", tipo: "item" });
    // estava salvando, com a janela à vista: o link espera o Salvar, e a pergunta vale se não der (o unsaved-changes.js)
    const b = open();
    await b.app._dialogStart();
    b.app._dialogView();
    b.app._fromOutside = (go) => asked.push(go);
    b.app._dialogSave();
    b.win.arrives({ novo: "fechar", link: true });
    b.app._dialogSaved(false, "", () => {});
    assert.deepEqual([asked.length, b.win.avisos().at(-1)], [2, { novo: "pronto", tipo: "item" }]);
    // a janela já tinha saído (o Apagar), e não deu: ela volta, e o link é esquecido
    b.app._dialogSave();
    b.app._sheet = null;
    b.win.arrives({ novo: "fechar", link: true });
    b.app._dialogSaved(false, "", () => {});
    assert.deepEqual(b.win.avisos().at(-1), { novo: "continua", tipo: "item" });
  });

  it("a ordem fechar antes de a janela abrir: fechou, e ela não abre mais", async () => {
    const { win, app } = open();
    const beginning = app._dialogStart();
    win.arrives({ novo: "fechar" });
    await beginning;
    assert.deepEqual([app.abertos, app._sheet], [[], null]);
    assert.deepEqual(win.avisos(), [{ novo: "fechou", tipo: "item" }]);
  });

  it("sem onde criar (nenhuma lista aceita itens novos): pronto com o aviso na página, e a ordem fechar dá o fechou", async () => {
    const { win, app } = open();
    app.listas = false;
    await app._dialogStart();
    assert.equal(app._dialog.fase, "vazia");
    app._dialogView();
    app._dialogView();
    assert.deepEqual(win.avisos(), [{ novo: "pronto", tipo: "item" }]);
    app._dialogOrder();
    assert.deepEqual(win.avisos().at(-1), { novo: "fechou", tipo: "item" });
    assert.equal(app._dialog.fase, "fim");
  });

  it("salvar: a janela fecha sem o fechou; a ordem de fechar espera; depois, o salvo com o nome", async () => {
    const { win, app } = open();
    await app._dialogStart();
    app._dialogView();
    app._dialogSave();
    app._sheet = null; // o _saveItem fecha a janela antes de mandar ao Home Assistant
    app._dialogView();
    win.arrives({ novo: "fechar" });
    assert.deepEqual(win.avisos(), [{ novo: "pronto", tipo: "item" }]);
    assert.equal(app._dialogSaved(true, "Comprar pilhas", () => assert.fail("salvou")), true);
    assert.deepEqual(win.avisos().at(-1), { novo: "salvo", tipo: "item", nome: "Comprar pilhas" });
    app._dialogView();
    win.arrives({ novo: "fechar" });
    assert.deepEqual(win.avisos().slice(1), [{ novo: "salvo", tipo: "item", nome: "Comprar pilhas" }, { novo: "salvo", tipo: "item", nome: "Comprar pilhas" }]);
  });

  it("salvo sem nome; e quando o Home Assistant recusa, a janela abre de novo, com o que estava", async () => {
    const { win, app } = open();
    await app._dialogStart();
    app._dialogView();
    app._dialogSave();
    app._sheet = null;
    let again = 0;
    assert.equal(app._dialogSaved(false, "Comprar pilhas", () => ((again++), (app._sheet = "item"))), true);
    assert.equal(again, 1);
    app._dialogView();
    assert.deepEqual([app._dialog.fase, win.avisos().length], ["aberta", 1], "nem fechou nem salvo");
    app._dialogSave();
    app._sheet = null;
    app._dialogSaved(true, "");
    assert.deepEqual(win.avisos().at(-1), { novo: "salvo", tipo: "item" });
  });
});

describe("fora da janela", () => {
  it("o app de sempre: nada de histórico na memória nem de avisos", async () => {
    const { win, app } = open(`${SCREEN}/`);
    assert.equal(app._dialog, null);
    await app._dialogStart();
    app._dialogView();
    app._dialogSave();
    assert.equal(app._dialogSaved(true, "Comprar pilhas", () => {}), false);
    assert.deepEqual([win.avisos(), app.abertos, win.ouvintes.message], [[], [], undefined]);
    assert.equal(win.history.__naMemoria, undefined);
  });

  it("/novo/<tipo> (o painel do Home Assistant): o app normal com a janela aberta; outro tipo, nada", async () => {
    const { win, app } = open(`${SCREEN}/`);
    assert.equal(await app._newByPath("bem"), false);
    assert.equal(await app._newByPath("item"), true);
    assert.deepEqual([app.prontos, app.abertos, app._sheet], [1, ["item"], "item"]);
    assert.deepEqual(win.history.chamadas, [["pushState", { rvSheet: true }]], "com a entrada no histórico de sempre");
  });
});
