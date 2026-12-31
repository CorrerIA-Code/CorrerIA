// Quem escreve no Agora (frontend/src/screens/notebook-paper.js, components/ink.js e core/save.js), sem navegador: a hora de outro bloco não troca a
// folha debaixo das mãos, a folha nova aberta com o teclado, marcar um item comprido ou com a conexão caída e o campo que some com o foco nele. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text } from "./_lit.mjs";
import { server, with_ } from "./_screen.mjs";
import { buildSchedule } from "../rootfs/app/services/schedule.js";
import { Store } from "../rootfs/app/data/store.js";
import { tmpDir, fakeLog } from "./_helpers.mjs";
import { byCreated } from "../frontend/src/helpers/util.js";

const { NotebookPaper } = await import("../frontend/src/screens/notebook-paper.js");
const { InkMixin } = await import("../frontend/src/components/ink.js");
const { SaveMixin } = await import("../frontend/src/core/save.js");

/** Um editor da folha: `part` é a página do caderno aberto (l, a esquerda; r, a direita). */
const editor = (part = "") => ({ dataset: { part }, value: "", selectionStart: 0, selectionEnd: 0, scrollTop: 0, matches: (s) => s === "textarea.ink", focus() {}, blur() {}, setSelectionRange() {} });

/** O Agora às 8 h, com o Treino (às 8 h) aberto na última folha e o Mercado para as 9 h. */
class Notebook extends with_(NotebookPaper, InkMixin, SaveMixin) {
  constructor(responses = {}) {
    super();
    this.api = server(responses).api;
    this._online = true;
    this._now = new Date(2026, 4, 12, 8, 0).getTime();
    this._data = {
      periods: {},
      app: {},
      blocks: [{ id: "treino", name: "Treino", times: ["08:00"], order: 0 }, { id: "mercado", name: "Mercado", times: ["09:00"], order: 1 }],
      pages: [
        { id: "corrida1", block: "treino", text: "Aquecer\nCorrer", times: [], created: 1, updated: 1 },
        { id: "pao0001", block: "mercado", text: "☐ Pão\n☐ Leite\n☐ Ovos", times: [], created: 2, updated: 1 },
      ],
      marks: {},
      wifi: {},
    };
    for (const p of this._data.pages) this._confirms(p);
    this.editores = [editor()];
    this.renderRoot = { activeElement: null, querySelector: () => this.editores[0], querySelectorAll: () => this.editores };
    this._slotKey = null;
    this._tickAt(8, 0);
    this._pad = this._nowPad();
  }
  _view() {
    return { name: "now" };
  }
  _schedule() {
    return buildSchedule(this._data);
  }
  _page(id) {
    return this._data.pages.find((p) => p.id === id);
  }
  _pagesOf(b) {
    return this._data.pages.filter((p) => p.block === b).sort(byCreated);
  }
  _block(id) {
    return this._data.blocks.find((b) => b.id === id);
  }
  _putPage(p) {
    this._data = { ...this._data, pages: [...this._data.pages.filter((x) => x.id !== p.id), p] };
  }
  _fullOn() {
    return false;
  }
  _spread() {
    return this.editores.length > 1;
  }
  /** O relógio da tela chega a esta hora. */
  _tickAt(h, m) {
    const real = Date.now;
    Date.now = () => new Date(2026, 4, 12, h, m).getTime();
    try {
      this._tick();
    } finally {
      Date.now = real;
    }
  }
}

describe("a hora de outro bloco com alguém escrevendo no Agora", () => {
  it("a folha não troca enquanto se escreve, também na página da direita do caderno aberto; troca quando a escrita acaba", () => {
    for (const parts of [[""], ["l", "r"]]) {
      const c = new Notebook();
      assert.deepEqual(c._pad, { block: "treino", page: "corrida1" });
      c.editores = parts.map(editor);
      c.renderRoot.activeElement = c.editores.at(-1);
      c._tickAt(9, 0);
      assert.deepEqual(c._pad, { block: "treino", page: "corrida1" }, `${parts.length} páginas`);
      c.renderRoot.activeElement = null;
      c._tickAt(9, 1);
      assert.deepEqual(c._pad, { block: "mercado", page: "pao0001" });
    }
  });
});

describe("marcar no Agora um item comprido", () => {
  it("de mais de 200 letras, ele continua marcado depois que o servidor guarda, e um toque desmarca", async () => {
    const store = new Store(tmpDir(), fakeLog());
    const c = new Notebook({ markLine: (...x) => store.markLine(...x) });
    const item = `Separar para a viagem: ${Array.from({ length: 40 }, (_, i) => `coisa ${i}`).join(", ")}`;
    c._data.pages[1].text = `☐ ${item}\n☐ Pão`;
    store.replaceAll({ ...c._data, version: 1 });
    c._tickAt(9, 0);
    for (const lines of [[item], []]) {
      await c._markLine(c._page("pao0001"), 0);
      c._data = { ...c._data, marks: store.data.marks };
      assert.deepEqual([...c._marksOf("pao0001")], lines);
    }
  });
});

describe("marcar no Agora com a conexão caída", () => {
  it("vários toques que não foram: nenhum fica marcado, e o que já estava continua", async () => {
    const fails = [];
    const c = new Notebook({ markLine: () => new Promise((ok, no) => fails.push(() => no(new Error("Sem conexão com o MemorIA")))) });
    c._tickAt(9, 0);
    const at = c._occ();
    c._data = { ...c._data, marks: { pao0001: { at, lines: ["Ovos"] }, corrida1: { at: "2026-05-12T08:00", lines: ["x"] } } };
    const ticks = [0, 1].map((n) => c._markLine(c._page("pao0001"), n));
    assert.deepEqual([...c._marksOf("pao0001")], ["Ovos", "Pão", "Leite"], "na hora");
    for (const f of fails) f();
    await Promise.all(ticks);
    assert.deepEqual(c._data.marks, { corrida1: { at: "2026-05-12T08:00", lines: ["x"] }, pao0001: { at, lines: ["Ovos"] } });
    assert.deepEqual(c.toasts, Array(2).fill("Não consegui marcar: Sem conexão com o MemorIA"));
    const undo = c._markLine(c._page("pao0001"), 2);
    assert.equal(c._marksOf("pao0001").size, 0);
    fails.at(-1)();
    await undo;
    assert.deepEqual([...c._marksOf("pao0001")], ["Ovos"], "a que ia sair volta");
  });
});

describe("arrastar para uma folha nova com o teclado aberto", () => {
  it("a caixa que se escreve nela continua no editor, com o cursor à vista", () => {
    globalThis.matchMedia = () => ({ matches: true }); // sem a animação
    const c = new Notebook();
    c._renderInkView = () => "a vista das caixas";
    c._wifiCard = c._cv = c._renderLeafTop = () => "";
    c._splitOf = () => null;
    // escrevendo na última folha: o editor é o mesmo, e o navegador não diz que o foco chegou de novo
    c.renderRoot.activeElement = c.editores[0];
    c._editing = "corrida1";
    c._flip(1);
    assert.deepEqual(c._pad, { block: "treino", page: "new" });
    c._onInkText("☐ Alongar");
    const page = c._page(c._pad.page);
    assert.deepEqual([page.text, c._editing], ["☐ Alongar", page.id]);
    assert.doesNotMatch(text(c._renderPad()), /a vista das caixas/);
    c._editing = null;
    assert.match(text(c._renderPad()), /a vista das caixas/, "acabou de escrever: a vista volta");
  });
});

describe("o Voltar com o teclado aberto", () => {
  it("no Firefox e no Safari, que não avisam que o campo saiu com o foco, as abas voltam no lugar da barra de escrever", () => {
    const c = new Notebook();
    c.toggleAttribute = (name, on) => (c.atributo = [name, on]);
    c.style = { removeProperty() {} };
    c._editing = "corrida1";
    c._wpop = "cor";
    c.renderRoot.activeElement = c.editores[0];
    c._writingLeft();
    assert.equal(c._editing, "corrida1", "escrevendo, nada muda");
    c.renderRoot.activeElement = null;
    c._writingLeft();
    assert.deepEqual([c._editing, c._wpop, c.atributo], [null, "", ["writing", false]]);
  });
});
