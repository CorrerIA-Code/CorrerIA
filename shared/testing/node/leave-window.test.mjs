// Sair de uma janela, a tabela inteira: cada caminho (o X, o toque fora e o Esc; o Voltar do celular, uma entrada ou as duas de uma vez; um link de fora)
// × cada janela (sozinha, aberta de dentro de outra, a de outro módulo, e esta mesma aberta por outro módulo) × sem e com mudança × o que a pessoa
// responde. Em todos: nada do que foi escrito some sem ela dizer, o link deixado de lado não abre depois, e dá sempre para sair. Com o Voltar, a
// pergunta e a janela de outro módulo de verdade de cada app; o histórico, o servidor e o outro módulo são de mentira.
import { describe, it, before, after, mock } from "node:test";
import assert from "node:assert/strict";
import "./_lit.mjs";
import { with_ } from "./_screen.mjs";
import { APP_NAME } from "./_source.mjs";
import { newPage, textOf, buttonsOf } from "./_page.mjs";

newPage();
globalThis.location = { origin: "http://casa" };
const { NavigationMixin } = await import("../frontend/src/core/navigation.js");
const { StoreMixin } = await import("../frontend/src/shared/unsaved-changes.js");

const none = (B) => B;
/** O que muda de um app para o outro: a janela de outro módulo que ele abre, e ele mesmo aberto por outro módulo (o MemorIA, só pelo CorrerIA). */
const HERE = {
  cronologia: async () => {
    const { TasksMixin } = await import("../frontend/src/screens/routines/tasks.js");
    const { EmbeddedMixin } = await import("../frontend/src/core/embedded.js");
    return {
      host: TasksMixin,
      opensOther(app) {
        app._todosAll = () => ({ items: [{ key: "k", uid: "u1", list: "todo.casa", summary: "Regar" }], app: { tela: "/rv" } });
        app._openTask("k");
      },
      insideOther: true, // a janela de outro módulo também abre de dentro de uma daqui
      inner: EmbeddedMixin,
      embeds(app) {
        Object.assign(app, { _dialog: { tipo: "rotina" }, _janelaFase: "aberta" });
      },
      order: (app, d) => app._dialogOrder({ source: window.parent, origin: location.origin, data: { novo: "fechar", ...d } }),
      saved: (app) => (app._janelaSalvo = true),
      back: (app) => app._backToParent(),
    };
  },
  resolvia: async () => {
    const { ChronoMixin } = await import("../frontend/src/core/cronologia-tasks.js");
    const { DialogMixin } = await import("../frontend/src/core/window-only.js");
    return {
      host: ChronoMixin,
      opensOther(app) {
        app._mirrored = () => ({ cal: "calendar.casa", ev: "u1" });
        app._pts = { placar: { tela: "/cr" } };
        app._openCrono({ id: "todo.casa" }, { uid: "u1", summary: "Regar" });
      },
      inner: DialogMixin,
      embeds(app) {
        Object.assign(app, { _janelaWin: window, _dialog: { tipo: "item", fase: "aberta", ultimo: null, salvando: false, hist: history } });
      },
      order: (app, d) => app._dialogOrder(d),
      saves: (app) => app._dialogSave(),
      saved: (app, ok) => app._dialogSaved(ok, "Regar", () => {}),
      back: (app) => ((app._stores = null), app._sheetBack()),
    };
  },
  memoria: async () => {
    const { OtherAppMixin } = await import("../frontend/src/screens/other-app.js");
    return {
      host: OtherAppMixin,
      opensOther(app) {
        app._openSheet("fazer", {}); // as tarefas lidas de uma conversa: uma janela sem Salvar, para onde se volta
        app._opensOther({ tela: "/cr", app: "CronologIA", tipo: "evento", nome: "Regar" }, () => {});
      },
      under: "fazer",
      back: (app) => app._subDone(),
    };
  },
}[APP_NAME];
const here = await HERE();

/** O histórico do navegador: o go avisa depois, como o de verdade. */
function browserHistory(tells) {
  const pile = [{}];
  let i = 0;
  const goes = (n) => setTimeout(() => i + n >= 0 && i + n < pile.length && ((i += n), tells()), 0);
  return {
    get state() {
      return pile[i];
    },
    get pos() {
      return i;
    },
    pushState: (s) => (pile.splice(i + 1, pile.length, s), i++),
    replaceState: (s) => (pile[i] = s),
    go: goes,
    back: () => goes(-1),
    forward: () => goes(1),
  };
}

const NOTHING = ["_releaseImages", "_stopVoice", "_chatStop", "_chatMicCancel", "_tagFor", "_closeCamera", "_searchLeft", "_haptic", "_enterView", "_peekOff"];
class App extends with_(StoreMixin, here.host, here.inner || none, NavigationMixin) {
  constructor() {
    super();
    Object.assign(this, { _form: null, went: 0, saves: [], _path: "" });
    for (const name of NOTHING) this[name] = () => {};
  }
  _storeSave(sheet) {
    return { rotina: "_save", aparelho: "_save" }[sheet] || "";
  }
  _importPop = () => false;
  _photoPop = () => false;
  _inHA = () => true;
  /** O Salvar das janelas: diz que está gravando, espera o servidor e fecha, continua limpa (o Adicionar e abrir outro) ou fica, se não deu. */
  async _save() {
    const mine = this._stores;
    if (this.silent) this.silent = false; // uma janela que não diz que está gravando
    else this._setForm({ busy: "salvar" });
    if (this._dialog && here.saves && !this.another) here.saves(this);
    const how = await (this.server || Promise.resolve("vai"));
    if (this._stores !== mine) return;
    if (how === "falha") {
      this._setForm({ busy: "" });
      if (this._dialog && here.saves) here.saved(this, false);
      return;
    }
    this.saves.push(this._form.nome);
    if (how === "outro") return this._openSheet("rotina", { nome: "", busy: "" });
    if (this._parentSheet) return here.back(this);
    this._closeSheet();
    if (this._dialog) here.saved(this, true);
  }
}

/** O tempo passa (os relógios são de mentira), com o que cada espera soltou no meio. */
async function settle(ms = 1000) {
  for (let i = 0; i < ms / 50; i++) {
    await new Promise(setImmediate);
    mock.timers.tick(50);
  }
  await new Promise(setImmediate);
}
before(() => mock.timers.enable({ apis: ["setTimeout", "setInterval"] }));
after(() => mock.timers.reset());

/** A janela de outro módulo, pelo combinado: pronto, a pergunta dela, continua e fechou. */
function otherModule(changed, listeners) {
  const other = { asks: false, waits: false, open: true };
  const says = (novo) => listeners.forEach((fn) => fn({ source: board.contentWindow, origin: location.origin, data: { novo } }));
  const stays = () => {
    if (other.waits) says("continua");
    other.asks = other.waits = false;
  };
  const ends = () => ((other.open = false), says("fechou"));
  const board = {
    contentWindow: {
      postMessage(m) {
        if (!changed) return ends();
        if (other.asks && m.fora) return stays();
        if (other.asks && !m.link) return stays(), ends();
        other.asks = true;
        other.waits ||= !!m.link;
      },
    },
  };
  const does = { Descartar: ends, Salvar: () => ((other.saved = true), (other.open = false), says("salvo")), continuar: stays };
  return Object.assign(other, { board, says, answer: (name) => ((other.asks = false), does[name]()) });
}

/** Abre a janela do caso (kind, um dos KINDS), já com algo escrito se changed. embedded: esta, aberta por outro módulo. */
async function open(kind, changed, embedded = false) {
  newPage();
  const listeners = new Set();
  const app = new App();
  const told = [];
  const win = { location, parent: { postMessage: (m) => told.push(m) }, addEventListener: (n, fn) => n === "message" && listeners.add(fn), removeEventListener: (_, fn) => listeners.delete(fn), dispatchEvent() {} };
  globalThis.window = win;
  globalThis.matchMedia = () => ({ matches: false });
  globalThis.history = win.history = browserHistory(() => app._onPopState());
  if (embedded) here.embeds(app);
  const c = { app, told, kind, embedded, waits: false };
  const write = (nome) => app._setForm({ nome });
  if (kind !== "outro módulo") await app._openSheet("rotina", { nome: "" });
  if (kind === "dentro de outra") {
    write("Regar a horta");
    await app._openSubSheet("aparelho", { nome: "" });
  }
  if (kind === "outro módulo dentro de uma daqui") write("Regar a horta");
  if (kind.startsWith("outro")) {
    c.other = otherModule(changed, listeners);
    app.campos[".sheet-rv iframe"] = app.campos[".sheet-cr iframe"] = c.other.board;
    here.opensOther(app);
    c.other.says("pronto");
  } else if (changed) write("Regador");
  await settle(100);
  c.parent = kind === "dentro de outra" || kind === "outro módulo dentro de uma daqui";
  c.sheet = app._sheet;
  c.under = c.parent ? "rotina" : kind === "outro módulo" ? here.under || null : null;
  return c;
}
/** O que a janela aberta por outro módulo disse desde a última vez: o link que esperava lá abre quando ela fecha, e é esquecido com o «continua». */
const hears = (c) => {
  if (!c.embedded) return;
  if (c.app._dialogView) c.app._dialogView();
  for (const { novo } of c.told.splice(0)) {
    if (novo === "continua") c.waits = false;
    if (novo === "fechou" || novo === "salvo") {
      if (c.waits) c.app.went++;
      c.waits = false;
      c.ended = true;
    }
  }
};
const settles = async (c, ms) => (await settle(ms), hears(c));
const question = (c) => (c.other && c.other.open && c.app._sheet === c.sheet ? c.other.asks : /^Salvar as mudanças\?/.test(textOf(c.app._renderLeave())));
const closes = (app) => (APP_NAME === "memoria" ? app._sheetBack() : app._requestClose()); // o do toque fora e do Esc
const link = (c) => {
  if (!c.embedded) return void c.app._fromOutside(() => c.app.went++ || c.app._closeSheet());
  c.waits = true;
  here.order(c.app, { link: true });
};
const EXITS = {
  "o X, o toque fora e o Esc": (c) => (c.embedded ? here.order(c.app, { fora: true }) : closes(c.app)),
  "o Voltar": (c) => (c.embedded ? here.order(c.app, {}) : history.back()),
  "o Voltar que tira as duas entradas": (c) => history.go(-2),
  "um link de fora": link,
};
/** As respostas à pergunta. fica: a pessoa continua na janela; lado: o link que esperava foi deixado de lado. */
const ANSWERS = {
  Descartar: { do: (c) => taps(c, "Descartar") },
  Salvar: { do: (c) => taps(c, "Salvar") },
  "tocar fora da pergunta": { stays: true, aside: true, do: (c) => taps(c, "continuar") },
  "o Esc, ou o toque fora de novo": { stays: true, aside: true, do: EXITS["o X, o toque fora e o Esc"] },
  "o Voltar de novo": { aside: true, do: EXITS["o Voltar"] },
};
function taps(c, name) {
  if (c.other && c.other.open && c.app._sheet === c.sheet) return c.other.answer(name);
  const buttons = buttonsOf(c.app._renderLeave());
  const el = {};
  if (name === "continuar") return buttons[0].fn({ target: el, currentTarget: el });
  return buttons.find((b) => b.texto === name).fn();
}

/** Ninguém fica preso: pelo X e, na pergunta, pelo Salvar, tudo fecha, e o histórico volta ao começo. */
async function leavesAll(c) {
  for (let i = 0; i < 6 && c.app._sheet; i++) {
    if (!question(c)) closes(c.app);
    await settles(c, 300);
    if (question(c)) taps(c, "Salvar");
    await settles(c);
  }
  assert.equal(c.app._sheet, null, "dá para sair");
  if (!c.embedded || APP_NAME !== "cronologia") assert.equal(history.pos, 0, "sem entradas que sobram no Voltar");
}

const KINDS = ["sozinha", "dentro de outra", ...(here.host ? ["outro módulo"] : []), ...(here.insideOther ? ["outro módulo dentro de uma daqui"] : [])];
const PLACES = [...KINDS.map((k) => [k, false]), ...(here.inner ? [["sozinha", true], ["dentro de outra", true]] : [])];
const nameOf = (kind, embedded) => `a janela ${kind}${embedded ? ", aberta por outro módulo" : ""}`;
const exitsOf = (kind, embedded) => Object.keys(EXITS).filter((x) => x !== "o Voltar que tira as duas entradas" || (kind === "dentro de outra" && !embedded));

/** O que a de baixo tinha continua nela. */
const underStays = (c) => assert.deepEqual([c.app._sheet, (c.app._form || {}).nome], c.under === "rotina" ? ["rotina", "Regar a horta"] : [c.under, undefined], "a de baixo, com o que foi escrito nela");

/** A pessoa responde à pergunta; o que se espera de cada resposta, e do link que esperava (isLink). */
async function responds(c, name, isLink) {
  const answer = ANSWERS[name];
  const linkNow = isLink && !answer.aside;
  answer.do(c);
  await settles(c);
  if (answer.stays) {
    assert.deepEqual([c.app._sheet, question(c)], [c.sheet, false], "continua editando");
    if (!c.other) assert.equal(c.app._form.nome, "Regador");
  } else if (linkNow && !c.parent) assert.deepEqual([c.app._sheet, c.app.went], [null, 1], "fechou, e o link abriu");
  else {
    underStays(c);
    assert.equal(question(c), linkNow, "a de baixo só pergunta pelo link que ainda espera");
  }
  if (name === "Salvar" && !c.other) assert.deepEqual(c.app.saves, ["Regador"]);
  await leavesAll(c);
  assert.equal(c.app.went, linkNow ? 1 : 0, linkNow ? "o link abriu uma vez" : "o link deixado de lado não abre depois");
  if (!c.other) assert.deepEqual(c.app.saves, [...(name === "Salvar" || answer.stays ? ["Regador"] : []), ...(c.parent ? ["Regar a horta"] : [])], "só saiu sem salvar o que a pessoa descartou");
}

for (const [kind, embedded] of PLACES) {
  describe(nameOf(kind, embedded), () => {
    for (const exit of exitsOf(kind, embedded)) {
      const isLink = exit === "um link de fora";
      const both = exit === "o Voltar que tira as duas entradas";
      it(`${exit}, sem mudança: fecha sem perguntar, e só ela`, async () => {
        const c = await open(kind, false, embedded);
        EXITS[exit](c);
        await settles(c);
        const asksUnder = c.parent && (isLink || both);
        assert.equal(question(c), asksUnder, asksUnder ? "a pergunta é a da de baixo" : "sem pergunta");
        if (isLink && !c.parent) assert.deepEqual([c.app.went, c.app._sheet], [1, null]);
        else {
          underStays(c);
          assert.equal(c.app.went, 0);
        }
        await leavesAll(c);
        assert.equal(c.app.went, isLink ? 1 : 0);
        if (c.parent) assert.deepEqual(c.app.saves, ["Regar a horta"]);
      });

      for (const name of Object.keys(ANSWERS)) {
        it(`${exit}, com mudança: pergunta; ${name}`, async () => {
          const c = await open(kind, true, embedded);
          EXITS[exit](c);
          await settles(c);
          assert.equal(question(c), true, "a pergunta aparece");
          assert.deepEqual([c.app._sheet, c.app.went, c.app.saves], [c.sheet, 0, []], "e a janela fica");
          if (!c.other) assert.equal(c.app._form.nome, "Regador", "com o que foi escrito");
          await responds(c, name, isLink);
        });
      }
    }
  });
}

for (const [kind, embedded] of PLACES.filter(([k]) => !k.startsWith("outro"))) {
  describe(`um link que chega durante um Salvar, com ${nameOf(kind, embedded)}`, () => {
    /** O Salvar já foi, e o servidor ainda não respondeu; responde(como) diz o que houve. */
    const saving = async (how = {}) => {
      const c = await open(kind, true, embedded);
      c.app.server = new Promise((ok) => (c.replies = (x) => ((c.app.server = null), ok(x))));
      Object.assign(c.app, how);
      if (how.asked) {
        EXITS["o X, o toque fora e o Esc"](c);
        await settles(c);
        taps(c, "Salvar");
      } else void c.app._save();
      await settles(c, 300);
      link(c);
      await settles(c);
      assert.deepEqual([c.app._sheet, c.app.went], [c.sheet, 0], "a janela e o link esperam o Salvar");
      return c;
    };
    const opensNow = async (c) => {
      await settles(c);
      if (c.parent) assert.equal(question(c), true, "a de baixo ainda pergunta por ela");
      else assert.deepEqual([c.app._sheet, c.app.went], [null, 1], "salvou, e o link abriu");
      await leavesAll(c);
      assert.equal(c.app.went, 1, "uma vez só");
      assert.deepEqual(c.app.saves, ["Regador", ...(c.parent ? ["Regar a horta"] : [])]);
    };

    it("salvou: não pergunta no meio, e o link abre quando ele termina", async () => {
      const c = await saving();
      assert.equal(question(c), false);
      c.replies("vai");
      await opensNow(c);
    });

    for (const name of Object.keys(ANSWERS)) {
      it(`não deu para salvar: a janela fica, e a pergunta vale; ${name}`, async () => {
        const c = await saving();
        c.replies("falha");
        await settles(c);
        assert.deepEqual([c.app._sheet, c.app._form.nome, question(c), c.app.went], [c.sheet, "Regador", true, 0]);
        await responds(c, name, true);
      });
    }

    it("salvou pela pergunta do X: o link que chegou no meio abre", async () => {
      const c = await saving({ asked: true });
      c.replies("vai");
      await opensNow(c);
    });

    it("a janela que não diz que está gravando: a pergunta aparece no meio, some quando ela fecha, e o link abre", async () => {
      const c = await saving({ silent: true });
      assert.equal(question(c), true);
      c.replies("vai");
      await opensNow(c);
    });

    if (!embedded) {
      it("o X no meio pergunta, e o Salvar que já tinha ido fecha a janela: o link abre", async () => {
        const c = await saving();
        closes(c.app);
        await settles(c);
        assert.equal(question(c), true);
        c.replies("vai");
        await opensNow(c);
      });

      it("dois links: vale o último", async () => {
        const c = await saving();
        const last = [];
        c.app._fromOutside(() => last.push(c.app._sheet));
        await settles(c);
        c.replies("vai");
        await settles(c);
        await leavesAll(c);
        assert.deepEqual([c.app.went, last], [0, [null]]);
      });
    }

    if (kind === "sozinha")
      it("o Adicionar e abrir outro: salvou, e o link abre no lugar da janela limpa", async () => {
        const c = await saving({ another: true });
        c.replies("outro");
        await settles(c);
        assert.deepEqual([c.app._sheet, c.app.went, c.app.saves], [null, 1, ["Regador"]]);
      });
  });
}
