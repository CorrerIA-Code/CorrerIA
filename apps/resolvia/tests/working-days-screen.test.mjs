// Na janela do item, a chave Somente dias úteis embaixo da repetição; ela vai na regra (uteis), volta ao editar e muda a data que a repetição pôs. O
// resolvia-panel.js não abre no node: os métodos saem do código, como no tests/review-screen.test.mjs.
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { nextOne, following, first, comesBackLater, daysBetween } from "../rootfs/app/services/repeat-types.js";
import { ymd, dueInfo } from "../frontend/src/helpers/util.js";

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
const REPEAT_PICKS = [{ days: 1 }, { days: 7 }];
const method = (name, args) => {
  const re = args.replace(/[{}]/g, (c) => `\\${c}`);
  const m = new RegExp(String.raw`\n  ${name}\(${re}\) \{([\s\S]*?)\n  \}\n`).exec(src);
  assert.ok(m, name);
  return new Function("nextOne", "following", "first", "comesBackLater", "daysBetween", "ymd", "parseDue", "REPEAT_PICKS", `return function (${args}) {${m[1]}\n};`)(nextOne, following, first, comesBackLater, daysBetween, ymd, (d) => (d ? { date: d.slice(0, 10) } : null), REPEAT_PICKS);
};
const repSpec = method("_repSpec", "f");
const t = { _repSpec: repSpec, _repKey: (f) => JSON.stringify(repSpec(f)) };
t._repForm = method("_repForm", "rule").bind(t);

describe("Somente dias úteis na janela do item", () => {
  it("a regra com uteis abre com a chave ligada e vai de volta igual", () => {
    const f = t._repForm({ days: 1, uteis: true });
    assert.equal(f.ruteis, true);
    assert.deepEqual(repSpec(f), { days: 1, uteis: true });
    assert.deepEqual(repSpec({ ...f, ruteis: false }), { days: 1 });
    assert.deepEqual(repSpec({ rmodo: "semana", rdias: [3, 1], ruteis: true }), { tipo: "semana", dias: [1, 3], uteis: true });
    assert.deepEqual(repSpec({ rmodo: "mes", rdia: 5, ruteis: true }), { tipo: "mes", dia: 5, uteis: true });
    assert.equal(repSpec({ rmodo: "nao", ruteis: true }), null);
    assert.equal(t._repForm(null).ruteis, false);
    assert.notEqual(f.repeatOrig, t._repKey({ ...f, ruteis: false }), "desligar muda o que se salva");
  });
  it("_ruleSpec leva o uteis ao mudar de lista; _setRule manda sempre true ou false", async () => {
    const ruleSpec = method("_ruleSpec", "rule");
    assert.deepEqual(ruleSpec({ days: 3, uteis: true }), { days: 3, uteis: true });
    assert.deepEqual(ruleSpec({ tipo: "mes", dia: 5 }), { tipo: "mes", dia: 5 });
    const sent = [];
    const p = { _rulesOk: true, hass: { callWS: async (m) => sent.push(m) }, _showToast() {} };
    const setRule = method("_setRule", "entityId, { uid, summary, days, tipo: kind, dias: dayList, dia: day, mes: month, cada: each, desde: since, uteis: workdays }").bind(p);
    await setRule("todo.casa", { summary: "Pão", days: 1, uteis: true });
    await setRule("todo.casa", { summary: "Pão", days: 1 });
    assert.deepEqual(sent.map((m) => m.uteis), [true, false]);
  });
  it("ligar a chave muda a data que a repetição pôs; a volta diz o dia útil", () => {
    const seen = [];
    const p = { _form: { rmodo: "mes", rdia: 2 }, _setForm: (o) => seen.push(o), _repDate: (f) => ({ date: first(repSpec(f), "2026-11-01"), dateAuto: true }) };
    method("_setRepWorkdays", "on, feat").call(p, true, 0);
    assert.deepEqual(seen[0], { ruteis: true, date: "2026-11-03", dateAuto: true }, "o dia 2 é Finados");
    const back = method("_restoreText", "rule, item").bind({ _returnLabel: (ms) => ymd(new Date(ms)), _reopenAt: (days) => Date.now() + days * 86400000, _dayMs: (d) => new Date(`${d}T12:00:00`).getTime() });
    assert.match(back({ days: 1, uteis: true }, null), /^volta \d{4}-\d\d-\d\d$/);
    assert.match(back({ days: 1 }, null), /^volta /);
    // The day it says is the one the server puts (seguinte): paid on the day, late or before
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 9, 2, 12) });
    try {
      const month = (due) => back({ tipo: "mes", dia: 2, uteis: true }, due && { due });
      assert.equal(month("2026-10-02"), "próxima 2026-11-03");
      assert.equal(month("2026-08-02"), "próxima 2026-11-03", "two months late: not one that has already passed");
      assert.equal(month("2026-11-03"), "próxima 2026-12-02", "paid before: the one after it");
      assert.equal(month(null), "próxima 2026-11-03");
    } finally {
      mock.timers.reset();
    }
  });
  it("a chave fica embaixo da repetição, só com uma repetição escolhida", () => {
    assert.match(src, /f\.rmodo && f\.rmodo !== "nao"\s*\?\s*(?:\/\/[^\n]*\n\s*)?html`<div class="row switch-row rep-weekdays">/);
    assert.match(src, /<div class="label">Somente dias úteis<\/div><div class="hint" style="white-space:normal">No fim de semana ou feriado, volta no dia útil seguinte\.<\/div>/);
    assert.match(src, /aria-label="Somente dias úteis"/);
  });
  it("o prazo num feriado diz qual", () => {
    assert.equal(dueInfo("2026-12-25", new Date(2026, 11, 13)).holiday, "Natal");
    assert.equal(dueInfo("2026-12-24", new Date(2026, 11, 13)).holiday, "");
    assert.equal(dueInfo("2026-12-25", new Date(2026, 11, 13)).text, "25 dez · Natal");
    assert.equal(dueInfo("2026-12-25", new Date(2026, 11, 27)).text, "25 dez", "o que já passou: só a data");
  });
});

describe("a ordem na janela do item", () => {
  // Na Nova tarefa, o Item, a Lista e o Prazo; o resto em Mais detalhes
  it("Repete, depois Prazo, depois Horário, no Editar tarefa", () => {
    const m = /\n  _renderItemSheet\(\) \{([\s\S]*?)\n  \}\n/.exec(src);
    assert.ok(m, "_renderItemSheet");
    assert.match(m[1], /\n {8}: html`\$\{attachments\}\$\{steps\}\$\{sheet\}\$\{where\}\$\{repeats\}\$\{dueDate\}\$\{schedule\}\$\{duration\}\$\{owner\}\$\{arrive\}\$\{place\}\$\{notesList\}\$\{itemList\}\$\{this\._rememberButton\(f\)\}`\}/);
    assert.match(m[1], /f\.mode === "add"\n {8}\? html`\$\{itemList\}\$\{dueDate\}\$\{schedule\}\$\{this\._renderDetails\(f, \[tiles, attachments, steps, sheet, where, repeats, duration, owner, arrive, \.\.\.place, notesList\]\)\}`/);
  });
  it("o nome antes das fotos, na Nova tarefa e no Editar tarefa", () => {
    const m = /\n  _renderItemSheet\(\) \{([\s\S]*?)\n  \}\n/.exec(src)[1];
    const screen = m.slice(m.lastIndexOf("return html`"));
    const NAME = '"lbl-ic")}${taskOrItem(target, "Tarefa", "Item")}</span>';
    const [item, fields] = [NAME, "this._renderDetails(f, [tiles, attachments,"].map((x) => screen.indexOf(x));
    assert.ok(item > 0 && fields > item, `o nome ${item}, os outros campos ${fields}`);
    assert.equal(m.split(NAME).length, 2, "um campo só");
  });
});
