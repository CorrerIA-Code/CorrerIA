// Os passos dentro da tarefa. O que o servidor guarda (store.js), a lista colada, o que outro aparelho mudou no meio e a tela (steps.js). Tarefas
// inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { render, text } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { Store, normalize, stepsList, MAX_STEPS } from "../rootfs/app/data/store.js";
import { readList, stepsOk, mergeSteps, howManySteps } from "../frontend/src/components/steps.js";
import { screenOf } from "./_panel.mjs";
import { tmpDir, fakeLog } from "./_helpers.mjs";

const HOME = "todo.casa";
const p = (t, f = false) => ({ t, f });
const newOne = () => new Store(tmpDir("resolvia-passos-"), fakeLog());

describe("o que o servidor guarda", () => {
  it("cada passo com o texto limpo, sem os vazios nem os repetidos, até o limite", () => {
    assert.deepEqual(stepsList(["  Comprar  a tinta ", "", "COMPRAR A TINTA", { t: "Lixar", f: true }, { t: "Pintar", f: 1 }, null, 7]), [p("Comprar a tinta"), p("Lixar", true), p("Pintar"), p("7")]);
    assert.deepEqual(stepsList("Comprar"), []);
    assert.equal(stepsList(Array.from({ length: 90 }, (_, i) => `Passo ${i}`)).length, MAX_STEPS);
    assert.equal(stepsList(["x".repeat(500)])[0].t.length, 200);
  });

  it("põe, risca, volta e tira; com outro nome, vão junto", () => {
    const s = newOne();
    s.setSteps(HOME, "Pintar o quarto", ["Comprar a tinta", "Lixar"]);
    assert.deepEqual(s.markStep(HOME, "pintar o QUARTO", "lixar", true), [p("Comprar a tinta"), p("Lixar", true)]);
    assert.deepEqual(s.markStep(HOME, "Pintar o quarto", "Lixar", true), [p("Comprar a tinta"), p("Lixar", true)], "já estava");
    assert.equal(s.markStep(HOME, "Pintar o quarto", "Envernizar", true), null);
    s.setSteps(HOME, "Pintar a sala", s.stepsFor(HOME, "Pintar o quarto"), "Pintar o quarto");
    assert.deepEqual([s.stepsFor(HOME, "Pintar o quarto"), s.stepsFor(HOME, "Pintar a sala").length], [[], 2]);
    assert.equal(s.cleanSteps(HOME, "Pintar a sala"), true, "a que se repete volta com eles por fazer");
    assert.equal(s.cleanSteps(HOME, "Pintar a sala"), false, "nada feito: nada a mudar");
    s.setSteps(HOME, "Pintar a sala", []);
    assert.deepEqual(s.passos, {});
    assert.throws(() => s.setSteps("light.sala", "x", ["y"]), /to-do/);
    assert.throws(() => s.setSteps(HOME, " ", ["y"]), /name/);
  });

  it("a tarefa apagada, a lista que trocou de id e o Começar do zero", () => {
    const s = newOne();
    s.setSteps(HOME, "Pintar", ["Lixar"]);
    s.setSteps(HOME, "Regar", ["Encher o regador"]);
    s.forgetTask(HOME, "pintar");
    assert.deepEqual(Object.keys(s.passos[HOME]), ["regar"]);
    s.renameLists({ [HOME]: "todo.lar" });
    assert.deepEqual(s.stepsFor("todo.lar", "Regar"), [p("Encher o regador")]);
    assert.equal(s.erase().passos, 1);
    assert.deepEqual(s.passos, {});
  });

  it("um arquivo com qualquer coisa no lugar deles", () => {
    assert.deepEqual(normalize({ passos: { [HOME]: { Pintar: ["Lixar", { t: "Pintar", f: true }], vazio: [], ruim: "x" }, "light.y": { a: ["b"] }, "todo.x": null } }).passos, { [HOME]: { pintar: [p("Lixar"), p("Pintar", true)] } });
    assert.deepEqual(normalize({ passos: [1] }).passos, {});
  });
});

describe("a lista colada e o que outro aparelho mudou", () => {
  it("uma linha por passo, sem o tracinho, o número e a caixinha; a marcada fica feita", () => {
    assert.deepEqual(readList("- Comprar a tinta\n2) Lixar\r\n\n• [x] Tirar os móveis\n[ ] Pintar\n☑ Forrar o chão\n3 demãos de tinta\n1.5 litro de tinta"), [
      p("Comprar a tinta"), p("Lixar"), p("Tirar os móveis", true), p("Pintar"), p("Forrar o chão", true), p("3 demãos de tinta"), p("1.5 litro de tinta"),
    ]);
    assert.equal(howManySteps([p("a", true), p("b")]), "1 de 2");
    assert.deepEqual(stepsOk(null), []);
  });

  it("ao salvar: o que o outro riscou, pôs ou tirou vale; onde os dois mexeram, vale o daqui", () => {
    const before = [p("A"), p("B"), p("C"), p("D")];
    // daqui: tirou o C, riscou o D, pôs o E; de lá: riscou o A, tirou o B e o D, pôs o F
    assert.deepEqual(mergeSteps(before, [p("A"), p("B"), p("D", true), p("E")], [p("A", true), p("C"), p("F")]), [p("A", true), p("D", true), p("E"), p("F")]);
    assert.deepEqual(mergeSteps(before, before, before), before);
    assert.deepEqual(mergeSteps([], [p("A")], []), [p("A")]);
  });
});

describe("a tela", () => {
  const ALL_LISTS = () => ({ [HOME]: { nome: "Casa", itens: [{ summary: "Pintar o quarto" }, { summary: "Regar" }] } });
  const screen = (steps = { [HOME]: { "pintar o quarto": [p("Comprar a tinta", true), p("Lixar"), p("Pintar")] } }, more = []) => {
    const t = screenOf(ALL_LISTS(), { mais: ["_notesOn", "_renderItemSheet", "_renderDetails", "_detailsSays", ...more] });
    const requests = [];
    let no = structuredClone(steps);
    Object.assign(t, { _passos: structuredClone(steps), _haptic() {}, _canImport: () => false, _whatIsMissing: () => null, _timeBox: () => null, toasts: [], _showToast: (x) => t.toasts.push(x), _openSheet: (n, f) => ((t._sheet = n), (t._form = f)), _requestClose: () => t._closeSheet() });
    t.hass = {
      ...t.hass,
      callWS: async (m) => {
        requests.push(m);
        if (t.cai) throw t.cai;
        if (m.type === "resolvia/passos/marcar") no[m.entity_id][m.summary.toLowerCase()].find((x) => x.t === m.passo).f = m.feito;
        if (m.type === "resolvia/passos/set") no = { [m.entity_id]: { [m.summary.toLowerCase()]: m.passos } };
        return { passos: structuredClone(no) };
      },
    };
    t.mandou = requests;
    return t;
  };
  const home = (t) => t._list(HOME);

  it("na lista: «1 de 3» na tarefa, e o toque abre a janela Passos; a sem passos abre o Editar", () => {
    const t = screen();
    const row = render(t._renderItem(home(t), t.item(HOME, "Pintar o quarto")));
    assert.match(row.html, /tag instructions/);
    assert.match(text(t._renderItem(home(t), t.item(HOME, "Pintar o quarto"))), /1 de 3/);
    assert.doesNotMatch(text(t._renderItem(home(t), t.item(HOME, "Regar"))), / de /);
    t._openTask(home(t), t.item(HOME, "Pintar o quarto"));
    assert.deepEqual([t._sheet, t._form.nome], ["passos", "Pintar o quarto"]);
    t._openTask(home(t), t.item(HOME, "Regar"));
    assert.deepEqual([t._sheet, t._form.mode, t._form.passos], ["item", "edit", []]);
    t._openTask(home(t), { ...t.item(HOME, "Pintar o quarto"), status: "completed" });
    assert.equal(t._sheet, "item", "a concluída abre o Editar");
  });

  it("a janela: cada toque risca na hora e grava; sem conexão, volta como estava, com o motivo", async () => {
    const t = screen();
    t._openTask(home(t), t.item(HOME, "Pintar o quarto"));
    assert.match(text(t._renderSteps()), /Passos Pintar o quarto 1 de 3 Comprar a tinta Lixar Pintar Editar tarefa Concluir/);
    await t._markStep(home(t), "Pintar o quarto", t._stepsOf(HOME, "Pintar o quarto")[1]);
    assert.deepEqual(t.mandou.at(-1), { type: "resolvia/passos/marcar", entity_id: HOME, summary: "Pintar o quarto", passo: "Lixar", feito: true });
    assert.match(text(t._renderSteps()), /2 de 3/);
    t.cai = Object.assign(new Error("x"), { code: "disconnected" });
    await t._markStep(home(t), "Pintar o quarto", t._stepsOf(HOME, "Pintar o quarto")[1]);
    assert.match(text(t._renderSteps()), /2 de 3/);
    assert.equal(t.toasts.length, 1);
    t.cai = Object.assign(new Error("Este passo não está mais na tarefa."), { code: "gone" });
    const n = t.mandou.length;
    await t._markStep(home(t), "Pintar o quarto", t._stepsOf(HOME, "Pintar o quarto")[2]);
    await new Promise((r) => setImmediate(r));
    assert.deepEqual(t.mandou.slice(n).map((m) => m.type), ["resolvia/passos/marcar", "resolvia/passos/get"], "saiu em outro aparelho: lê de novo");
    t._items.set(HOME, []);
    assert.doesNotMatch(text(t._renderSteps()), /Concluir/, "a tarefa saiu da lista");
  });

  it("o Concluir da janela conclui a tarefa; o Editar tarefa abre com os passos", async () => {
    const t = screen();
    const item = t.item(HOME, "Pintar o quarto");
    const done = [];
    t._toggle = (l, i) => done.push([l.id, i.summary]);
    t._openTask(home(t), item);
    await t._completeFromSteps(home(t), item);
    assert.deepEqual([t._sheet, done], [null, [[HOME, "Pintar o quarto"]]]);
    t._openEdit(home(t), item);
    assert.equal(t._form.passos.length, 3);
    assert.match(render(t._renderItemSheet()).html, /instructions-field[\s\S]*· 1 de 3/);
  });

  it("o campo: o Enter põe a linha de baixo, o Backspace tira a vazia, a lista colada vira uma linha para cada", async () => {
    const t = screen();
    const focuses = [];
    t._focusStep = (i, keyboard) => focuses.push([i, keyboard]);
    t._openAdd(HOME);
    assert.match(text(t._renderStepsField(t._form)), /Passos · Nenhum Adicionar passo/);
    t._newStep(0);
    t._newStep(1);
    assert.deepEqual([t._form.passos, focuses.splice(0)], [[p("")], [[0, false], [0, false]]], "uma linha vazia só");
    const keyName = (key, i, more = {}) => {
      const e = { key, ...more, parou: 0, preventDefault: () => e.parou++ };
      t._stepKey(e, i);
      return e.parou;
    };
    assert.equal(keyName("Enter", 0), 1);
    assert.equal(t._form.passos.length, 1, "vazia, o Enter não põe outra");
    t._setForm({ passos: [p("Lixar"), p("Pintar")] });
    assert.equal(keyName("Enter", 0), 1);
    assert.deepEqual([t._form.passos.map((x) => x.t), focuses.splice(0)], [["Lixar", "", "Pintar"], [[1, true]]]);
    assert.equal(keyName("Backspace", 1), 1);
    assert.deepEqual([t._form.passos.map((x) => x.t), focuses.splice(0)], [["Lixar", "Pintar"], [[0, true]]]);
    assert.equal(keyName("Backspace", 1) + keyName("a", 0) + keyName("Enter", 0, { isComposing: true }) + keyName("Enter", 0, { shiftKey: true }), 0);
    const paste = (s, i) => {
      const e = { clipboardData: { getData: () => s }, parou: 0, preventDefault: () => e.parou++ };
      t._pastesSteps(e, i);
      return e.parou;
    };
    assert.equal(paste("uma linha só", 0), 0, "entra no texto, como sempre");
    assert.equal(paste("- Forrar o chão\n- Lixar\n- Limpar", 0), 1);
    assert.deepEqual(t._form.passos.map((x) => x.t), ["Lixar", "Forrar o chão", "Limpar", "Pintar"]);
    assert.match(text(t._renderStepsField(t._form)), /· 4 /);
    assert.match(t._detailsSays(t._form), /4 passos/);
  });

  it("gravar: só quando mudou, ou com outro nome; recusado, o aviso diz o quê", async () => {
    const t = screen();
    const was = t._stepsOf(HOME, "Pintar o quarto");
    await t._saveTaskSteps(HOME, "Pintar o quarto", { passos: was, passosOrig: was });
    assert.equal(t.mandou.length, 0);
    await t._saveTaskSteps(HOME, "Pintar a sala", { passos: was, passosOrig: was }, "Pintar o quarto");
    assert.equal(t.mandou[0].previous_summary, "Pintar o quarto");
    t.cai = Object.assign(new Error("Não deu."), { code: "x" });
    await t._setTaskSteps(HOME, "Pintar a sala", []);
    assert.match(t.toasts[0], /Não consegui guardar os passos/);
    await t._loadSteps();
    assert.equal(t._stepsOf(HOME, "Pintar a sala").length, 3, "sem resposta, ficam os de antes");
    t.hass = { ...t.hass, resolvia: undefined };
    await t._loadSteps();
    await t._setTaskSteps(HOME, "x", []);
    assert.equal(t.mandou.length, 3);
  });
});
