// tests: ResolvIA: a tarefa que a CronologIA guarda aqui abre o Editar dela na CronologIA, num quadro (<tela>/?editar=<calendário>|<uid>&janela=1),
// que avisa pronto, salvo e fechou.
import "./_lit.mjs";
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { nothing } from "../frontend/vendor/lit-all.min.js";
import { render, text } from "./_lit.mjs";
import { ChronoMixin, chronoAddress, chronoStyles } from "../frontend/src/core/cronologia-tasks.js";
import { visibleHeight } from "../frontend/src/helpers/util.js";

const SCREEN = "/api/hassio_ingress/CrOnO_123";
const ITEM_LIST = { id: "todo.casa", name: "Casa" };
const ITEM = { uid: "u-1", summary: "Trocar o filtro" };
const M = { pontos: 5, tipo: "manutencao", cal: "calendar.casa", ev: "ev-9" };

class Base {
  constructor(over = {}) {
    this._sheet = null;
    this.toasts = [];
    this.opened = [];
    this.edits = [];
    this._pts = { placar: { tela: SCREEN } };
    this.espelho = { "u-1": M };
    Object.assign(this, over);
  }
  _mirrored(list, uid) {
    return this.espelho[uid] || null;
  }
  _openSheet(name) {
    this._sheet = name;
    this.opened.push(name);
  }
  _closeSheet() {
    this._sheet = null;
  }
  _showToast(t) {
    this.toasts.push(t);
  }
  _openEdit(list, item, noCrono) {
    this.edits.push([item.summary, noCrono]);
    this._sheet = "item";
  }
  requestUpdate() {}
  _storesPop() {
    return "super";
  }
}
const App = ChronoMixin(Base);

/** Uma .sheet de lá, desenhada: a altura do scroll e da caixa, o fundo de cada filho e o padding de baixo. */
const sheetOf = (scrollHeight, clientHeight, backgrounds, padB) => ({
  scrollHeight,
  clientHeight,
  getClientRects: () => [1],
  getBoundingClientRect: () => ({ top: 0 }),
  children: backgrounds.map((b) => ({ getBoundingClientRect: () => ({ bottom: b, height: b ? 10 : 0 }) })),
  _pad: padB,
});

describe("2.153.0: o Editar da CronologIA", () => {
  it("o endereço: a tela da CronologIA, o calendário e o uid juntos no editar; sem um deles, nada", () => {
    assert.equal(chronoAddress(SCREEN, M), `${SCREEN}/?editar=${encodeURIComponent("calendar.casa|ev-9")}&janela=1`);
    assert.equal(chronoAddress("", M), "");
    assert.equal(chronoAddress(SCREEN, null), "");
    assert.equal(chronoAddress(SCREEN, { pontos: 1, tipo: "rotina" }), "", "uma CronologIA de antes, sem o cal e o ev");
  });

  it("abre o quadro e ouve só o quadro dele, da mesma origem: pronto, salvo e fechou", async () => {
    const listeners = new Set();
    const before = { add: globalThis.addEventListener, rem: globalThis.removeEventListener, loc: globalThis.location, gcs: globalThis.getComputedStyle };
    globalThis.addEventListener = (n, f) => n === "message" && listeners.add(f);
    globalThis.removeEventListener = (n, f) => listeners.delete(f);
    globalThis.location = { origin: "http://casa" };
    globalThis.getComputedStyle = (el) => ({ paddingBottom: String(el._pad || 0), borderBottomWidth: "0" });
    const posts = [];
    const board = { contentWindow: { postMessage: (m, o) => posts.push([m, o]) } };
    const send = (data, source = board.contentWindow, origin = "http://casa") => [...listeners].forEach((f) => f({ data, source, origin }));
    try {
      const a = new App();
      a.renderRoot = { querySelector: (q) => (q === ".sheet-cr iframe" ? board : null) };
      assert.equal(a._renderCrono(), nothing, "antes de abrir, nada");
      assert.equal(a._openCrono(ITEM_LIST, ITEM), true);
      assert.equal(a._sheet, "crono");
      assert.match(render(a._renderCrono()).html, /<iframe title="Editar no CronologIA" src="\/api\/hassio_ingress\/CrOnO_123\/\?editar=calendar\.casa%7Cev-9&janela=1"/);
      assert.match(text(a._renderCrono()), /Abrindo o CronologIA/);
      assert.equal(a._chronoHeight(), "", "sem a medida, a altura de sempre");
      // antes do pronto, o X fecha direto
      await a._chronoClose();
      assert.deepEqual([a._sheet, posts], [null, []]);
      a._openCrono(ITEM_LIST, ITEM);
      board.contentDocument = { body: { children: [{ shadowRoot: { querySelectorAll: () => [sheetOf(300, 300, [80, 280], 20)] } }] } };
      send({ novo: "pronto" }, {});
      send({ novo: "pronto" }, board.contentWindow, "http://outro");
      send("pronto");
      assert.equal(a._cq.pronto, false, "de outro quadro, de outra origem ou sem o formato: nada");
      send({ novo: "pronto" });
      assert.equal(a._cq.pronto, true);
      assert.equal(a._cq.alt, 300, "a altura de dentro da janela de lá");
      assert.equal(a._chronoHeight(), "height:300px;");
      a._chronoMeasure(a._cq);
      assert.equal(a._cq.alt, 300, "a mesma: nada muda");
      a._chronoClose();
      assert.deepEqual(posts, [[{ novo: "fechar" }, "http://casa"]], "o X daqui pede o fechar à janela de lá");
      // um link chega: a janela de lá pergunta, e a pessoa fica nela. O link é esquecido, e não abre quando ela salvar
      let forgot = 0;
      a._forgetsLink = () => forgot++;
      a._chronoClose({ link: true });
      assert.deepEqual(posts.pop(), [{ novo: "fechar", link: true }, "http://casa"]);
      send({ novo: "continua" });
      assert.deepEqual([forgot, a._sheet], [1, "crono"]);
      send({ novo: "salvo", nome: "Trocar o filtro da geladeira" });
      assert.equal(a._sheet, null);
      assert.equal(a.toasts.at(-1), "Salvo no CronologIA: Trocar o filtro da geladeira");
      assert.equal(listeners.size, 0, "e para de ouvir");
      await a._chronoEnd(a._cq, "de novo");
      assert.equal(a.toasts.length, 1, "o fim uma vez só");
      a._openCrono(ITEM_LIST, ITEM);
      send({ novo: "salvo" });
      assert.equal(a.toasts.at(-1), "Salvo no CronologIA: Trocar o filtro", "sem o nome, o da tarefa");
      a._openCrono(ITEM_LIST, ITEM);
      send({ novo: "pronto" });
      send({ novo: "fechou" });
      assert.equal(a._sheet, null);
      assert.equal(a.toasts.length, 2, "fechou sem salvar: sem aviso");
      // o quadro sumiu: o X fecha aqui
      a._openCrono(ITEM_LIST, ITEM);
      send({ novo: "pronto" });
      a.renderRoot = { querySelector: () => null };
      await a._chronoClose();
      assert.equal(a._sheet, null);
    } finally {
      Object.assign(globalThis, { addEventListener: before.add, removeEventListener: before.rem, location: before.loc, getComputedStyle: before.gcs });
    }
  });

  it("sem a tela da CronologIA, sem o cal e o ev, ou dentro de uma janela do CorrerIA: a janela de só ver", () => {
    assert.equal(new App({ _pts: { placar: { tela: "" } } })._openCrono(ITEM_LIST, ITEM), false);
    assert.equal(new App({ _pts: null })._openCrono(ITEM_LIST, ITEM), false);
    assert.equal(new App({ espelho: { "u-1": { pontos: 1, tipo: "rotina" } } })._openCrono(ITEM_LIST, ITEM), false);
    assert.equal(new App({ _dialog: { tipo: "item" } })._openCrono(ITEM_LIST, ITEM), false);
  });

  it("sem o pronto em 10 s, a janela de só ver (o _openEdit sem a CronologIA); fechada antes, não abre outra", async () => {
    const before = { add: globalThis.addEventListener, rem: globalThis.removeEventListener };
    globalThis.addEventListener = () => {};
    globalThis.removeEventListener = () => {};
    mock.timers.enable({ apis: ["setTimeout"] });
    try {
      const a = new App();
      a._openCrono(ITEM_LIST, ITEM);
      mock.timers.tick(10000);
      await new Promise((r) => setImmediate(r));
      assert.equal(a.toasts.at(-1), "O CronologIA não abriu.");
      assert.deepEqual(a.edits, [["Trocar o filtro", true]]);
      const b = new App();
      b._openCrono(ITEM_LIST, ITEM);
      b._sheet = null;
      mock.timers.tick(10000);
      await new Promise((r) => setImmediate(r));
      assert.deepEqual([b._sheet, b.edits, b.toasts], [null, [], []]);
      const c = new App();
      c._openCrono(ITEM_LIST, ITEM);
      c._cq.pronto = true;
      mock.timers.tick(10000);
      assert.deepEqual(c.edits, [], "pronto: o tempo não faz nada");
    } finally {
      mock.timers.reset();
      Object.assign(globalThis, { addEventListener: before.add, removeEventListener: before.rem });
    }
  });

  it("o Voltar com a janela pronta devolve a entrada dela e pede o fechar; senão, o de sempre", () => {
    const before = { h: globalThis.history, add: globalThis.addEventListener, rem: globalThis.removeEventListener };
    let front = 0;
    globalThis.history = { forward: () => front++ };
    globalThis.addEventListener = () => {};
    globalThis.removeEventListener = () => {};
    mock.timers.enable({ apis: ["setTimeout"] });
    try {
      const a = new App();
      assert.equal(a._storesPop(), "super", "sem a janela da CronologIA, o de sempre");
      a._openCrono(ITEM_LIST, ITEM);
      assert.equal(a._storesPop(), "super", "antes do pronto, o de sempre (ela fecha)");
      a._cq.pronto = true;
      let asked = 0;
      a._chronoClose = () => asked++;
      assert.equal(a._storesPop(), true);
      assert.deepEqual([front, asked, a._guardaPula], [1, 1, true]);
      assert.equal(a._storesPop(), "super", "o popstate do forward: o de sempre (o unsaved-changes.js limpa o pula)");
      mock.timers.tick(800);
      assert.equal(a._guardaPula, false, "depois de 800 ms, limpa sozinho");
      a._storesPop();
      a._guardaPula = false;
      mock.timers.tick(800);
      assert.equal(a._guardaPula, false, "já limpo: fica");
    } finally {
      mock.timers.reset();
      Object.assign(globalThis, { history: before.h, addEventListener: before.add, removeEventListener: before.rem });
    }
  });

  it("alturaDentro: o scroll de uma janela que rola; o fim do último filho mais o padding; sem como medir, 0", () => {
    const before = globalThis.getComputedStyle;
    globalThis.getComputedStyle = (el) => ({ paddingBottom: String(el._pad || 0), borderBottomWidth: "1" });
    try {
      const doc = (sheets, shadowEl = true) => ({ contentDocument: { body: { children: shadowEl ? [{ shadowRoot: { querySelectorAll: () => sheets } }] : [] }, querySelectorAll: () => sheets } });
      assert.equal(visibleHeight(doc([sheetOf(900, 600, [], 0)])), 900, "rola: o scroll");
      assert.equal(visibleHeight(doc([sheetOf(300, 300, [80, 0, 250], 20)])), 271, "o fim do último filho, o padding e a borda");
      assert.equal(visibleHeight(doc([sheetOf(300, 300, [100], 0)], false)), 101, "sem o Shadow DOM, no documento");
      assert.equal(visibleHeight(doc([])), 0);
      assert.equal(visibleHeight({ get contentDocument() { throw new Error("outra origem"); } }), 0);
      assert.equal(visibleHeight(null), 0);
    } finally {
      globalThis.getComputedStyle = before;
    }
  });

  it("a tela: o toque numa tarefa espelhada tenta a CronologIA, o X e o Esc fecham por ela, e a janela é larga", () => {
    const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8");
    assert.match(src, /if \(!noCrono && this\._mirrored\(list\.id, item\.uid\) && this\._openCrono\(list, item\)\) return;/);
    assert.match(src, /if \(this\._sheet === "crono"\) return this\._chronoClose\(why\);/);
    assert.match(src, /WIDE_DIALOGS = new Set\(\[[^\]]*"crono"/);
    assert.match(src, /class ResolviaPanel extends (?:\w+\()*QueueMixin\(SaveMixin\(HowToMixin\(ChronoMixin\(DialogMixin\((\w+Mixin\()*StoreMixin\(/);
    assert.match(chronoStyles, /\.sheet\.sheet-cr \{ height: min\(860px, 94dvh\); max-height: 94dvh;/);
  });
});

describe("2.153.0: o Editar da CronologIA, os cantos", () => {
  it("depois do pronto, mede a cada 250 ms; sem o quadro, sem medida; o nome vazio é o da tarefa; o X sem janela", async () => {
    const listeners = new Set();
    const before = { add: globalThis.addEventListener, rem: globalThis.removeEventListener, loc: globalThis.location };
    globalThis.addEventListener = (n, f) => listeners.add(f);
    globalThis.removeEventListener = (n, f) => listeners.delete(f);
    globalThis.location = { origin: "http://casa" };
    mock.timers.enable({ apis: ["setTimeout", "setInterval"] });
    try {
      const a = new App();
      await a._chronoClose();
      assert.equal(a._sheet, null, "sem a janela, nada");
      const board = { contentWindow: {} };
      a.renderRoot = { querySelector: () => board };
      a._openCrono(ITEM_LIST, ITEM);
      let measurements = 0;
      const measure = a._chronoMeasure.bind(a);
      a._chronoMeasure = (q) => (measurements++, measure(q));
      [...listeners].forEach((f) => f({ data: { novo: "pronto" }, source: board.contentWindow, origin: "http://casa" }));
      mock.timers.tick(500);
      assert.equal(measurements, 3, "uma no pronto e uma a cada 250 ms");
      assert.equal(a._cq.alt, undefined, "sem o documento de dentro, sem medida");
      a.renderRoot = undefined;
      measure(a._cq);
      a.renderRoot = { querySelector: () => board };
      [...listeners].forEach((f) => f({ data: { novo: "salvo", nome: "" }, source: board.contentWindow, origin: "http://casa" }));
      assert.equal(a.toasts.at(-1), "Salvo no CronologIA: Trocar o filtro");
      mock.timers.tick(500);
      assert.equal(measurements, 3, "fechada, para de medir");
      // a mensagem que chega com a janela já fechada (o quadro sumiu)
      a._openCrono(ITEM_LIST, ITEM);
      a.renderRoot = undefined;
      [...listeners].forEach((f) => f({ data: { novo: "pronto" }, source: board.contentWindow, origin: "http://casa" }));
      assert.equal(a._cq.pronto, false);
    } finally {
      mock.timers.reset();
      Object.assign(globalThis, { addEventListener: before.add, removeEventListener: before.rem, location: before.loc });
    }
  });
});
