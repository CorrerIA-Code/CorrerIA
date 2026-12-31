// As escolhas de horário das janelas do bloco e da folha (frontend/src/screens/edit-block.js e edit-page.js): o + Horário, com a hora e depois os
// minutos ou digitando, e o Fica no Agora com outro tempo. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, controls, fire, labels, render, text } from "./_lit.mjs";
import { openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const HOUSE = { blocks: [{ id: "treino", name: "Treino", times: ["08:00"], dur: 60 }], pages: [{ id: "corrida1", block: "treino", text: "Correr" }] };
let opened;

/** A janela aberta, com as duas caixas escondidas (a hora e os minutos) que o select-sheet.js abre. */
async function openDialog(open) {
  const c = await openNotebook(HOUSE, "/bloco/treino");
  opened = [];
  globalThis.__selectSheet = { open: (box) => opened.push(box.name) };
  await open(c);
  const boxes = [{ name: "a primeira", value: "8" }, { name: "a segunda", value: "30" }];
  const around = { closest: () => ({ querySelectorAll: () => boxes }) };
  /** Escolhe numa das caixas, a que tem esta escolha. */
  const choose = (label, value) => {
    Object.assign(boxes[/^Minutos$/.test(label) ? 1 : 0], { value }, around);
    controls(c.dialog).findLast((x) => x.aria === label).on.change({ target: boxes[/^Minutos$/.test(label) ? 1 : 0] });
  };
  return { c, boxes, choose, tap: (label) => click(c.dialog, label, { currentTarget: around }) };
}
const blockDialog = () => openDialog((c) => c._openBlockSheet(c._block("treino")));
const pageDialog = () => openDialog((c) => c._openPageMenu());
/** As escolhas da caixa com este nome. */
const options = (c, label) => [...render(c.dialog).html.matchAll(new RegExp(`aria-label="${label}"[^>]*>(.*?)</select>`, "g"))].at(-1)[1].match(/<option value="[^"]+"/g).map((x) => x.slice(15, -1));

describe("o + Horário", () => {
  it("abre a hora, depois os minutos dela, e o horário entra na ordem, sem repetir", async () => {
    const { c, boxes, choose, tap } = await blockDialog();
    c._durPick = () => ""; // a outra escolha da janela também tem os Minutos
    tap("Outro horário");
    assert.deepEqual([opened, boxes.map((b) => b.value)], [["a primeira"], ["", ""]], "nenhuma escolhida: qualquer toque conta");
    choose("Hora", "07");
    await settle();
    assert.deepEqual([opened, options(c, "Minutos").slice(0, 3)], [["a primeira", "a segunda"], ["00", "05", "10"]]);
    assert.match(render(c.dialog).html, />07:10</);
    choose("Minutos", "10");
    assert.deepEqual([c._form.times, boxes.map((b) => b.value)], [["07:10", "08:00"], ["", ""]]);
    choose("Hora", "08");
    choose("Minutos", "00");
    assert.deepEqual(c._form.times, ["07:10", "08:00"]);
  });

  it("digitando, os dois pontos entram sozinhos; o ✓ e o Enter põem, e o que não é horário avisa e continua no campo", async () => {
    const { c, choose } = await blockDialog();
    const field = { value: "", focus: () => (field.focused = true) };
    choose("Hora", "digitar");
    assert.ok(!labels(c.dialog).includes("Outro horário"), "o campo no lugar do botão");
    field.value = "2575";
    fire(c.dialog, "Horário", "input", { target: field });
    assert.equal(field.value, "25:75");
    const ok = () => click(c.dialog, "Pôr o horário", { currentTarget: { parentElement: { querySelector: () => field } } });
    ok();
    assert.deepEqual([c.toasts, field.focused, c._form.times], [["Escreva o horário, como 07:10"], true, ["08:00"]]);
    field.value = "19h30";
    ok();
    assert.deepEqual(c._form.times, ["08:00", "19:30"]);
    choose("Hora", "digitar");
    let stopped = 0;
    fire(c.dialog, "Horário", "keydown", { key: "Enter", target: { value: "600", focus() {} }, preventDefault: () => stopped++ });
    assert.deepEqual([c._form.times, stopped], [["06:00", "08:00", "19:30"], 1]);
  });

  it("o Esc, no campo, e o × desistem do horário sem fechar a janela", async () => {
    const { c, choose } = await blockDialog();
    choose("Hora", "digitar");
    fire(c.dialog, "Horário", "keydown", { key: "Escape" });
    assert.ok(labels(c.dialog).includes("Outro horário"));
    choose("Hora", "digitar");
    click(c.dialog, "Cancelar");
    assert.ok(labels(c.dialog).includes("Outro horário"));
    assert.deepEqual([c._sheet, c._form.times], ["block", ["08:00"]]);
  });

  it("a caixa de meia em meia hora tem também o horário de agora, e só guarda um horário de verdade", async () => {
    const { c } = await blockDialog();
    const picked = [];
    const view = c._timeSelect("7:10", "Manhã começa às", (t) => picked.push(t));
    assert.equal(text(view).split(" ").indexOf("07:10"), 15);
    for (const value of ["", "18:30"]) fire(view, "Manhã começa às", "change", { target: { value } });
    assert.deepEqual(picked, ["18:30"]);
    for (const value of ["07:00", ""]) assert.equal(text(c._timeSelect(value, "x", () => {})).split(" ").length, 48);
  });
});

describe("o Fica no Agora", () => {
  it("só aparece com um horário; um dos prontos vale num toque", async () => {
    const { c, tap } = await pageDialog();
    assert.ok(!text(c.dialog).includes("Fica no Agora"));
    c._setForm({ times: ["07:00"] });
    tap("3 h");
    await c._savePageMenu();
    assert.deepEqual([c.server.store.page("corrida1").times, c.server.store.page("corrida1").dur], [["07:00"], 180]);
  });

  it("Outro tempo: as horas e os minutos; em zero horas, não há o zero, e em 24, só ele", async () => {
    const { c, choose, tap } = await pageDialog();
    c._setForm({ times: ["07:00"] });
    c._timePicker = () => "";
    tap("Outro tempo");
    choose("Horas", "1");
    await settle();
    assert.deepEqual(opened, ["a primeira", "a segunda"]);
    choose("Minutos", "30");
    assert.equal(c._form.dur, 90);
    assert.ok(labels(c.dialog).includes("1 h 30"), "o tempo escolhido no lugar do Outro tempo");
    tap("1 h 30");
    assert.equal(options(c, "Minutos")[0], "5");
    choose("Horas", "24");
    assert.deepEqual(options(c, "Minutos"), ["0"]);
    choose("Minutos", "0");
    assert.equal(c._form.dur, 1440);
    choose("Horas", "0");
    choose("Minutos", "");
    assert.equal(c._form.dur, 1440, "nada escolhido: fica o de antes");
  });

  it("tirado o último horário, a escolha some da janela", async () => {
    const { c, tap } = await pageDialog();
    c._setForm({ times: ["07:00"], dur: 60 });
    assert.match(text(c.dialog), /Fica no Agora/);
    tap("Tirar 07:00");
    assert.ok(!text(c.dialog).includes("Fica no Agora"));
    assert.ok(labels(c.dialog).includes("Escolher horário"));
  });
});
