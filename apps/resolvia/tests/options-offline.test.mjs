// As Configurações sem conexão (core/lists.js e shared/lit/options-waiting.js): duas chaves mudadas em seguida, e nenhuma foi guardada. As duas voltam
// ao que eram, com o aviso; antes, a segunda voltava e trazia a primeira ligada, como se estivesse guardada. Listas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { screenOf } from "./_panel.mjs";

/** O painel com o servidor na mão do teste: cada pedido espera o answers[i].ok ou o .fails. */
function options({ prefs = {}, app = {} } = {}) {
  const c = screenOf({ "todo.casa": { nome: "Casa", itens: [] } }, { prefs, app });
  const answers = [];
  Object.assign(c, { _prefsRemote: true, toasts: [], _showToast: (t) => c.toasts.push(t) });
  c.hass = { ...c.hass, callWS: () => new Promise((ok, no) => answers.push({ ok, fails: () => no(Object.assign(new Error("Sem conexão"), { code: "disconnected" })) })) };
  return { c, answers };
}

describe("as Configurações sem conexão", () => {
  it("duas chaves mudadas em seguida: nenhuma guardada, as duas voltam e a pessoa é avisada", async () => {
    const { c, answers } = options({ app: { tempo_on: true } });
    const both = [c._saveAppPrefs({ rever_on: true }), c._saveAppPrefs({ tempo_on: null })];
    assert.deepEqual(c._prefs.app, { rever_on: true }, "a tela muda no toque");
    answers[0].fails();
    assert.equal(await both[0], false);
    assert.deepEqual(c._prefs.app, {}, "a primeira volta; a segunda ainda espera");
    answers[1].fails();
    assert.equal(await both[1], false);
    assert.deepEqual(c._prefs.app, { tempo_on: true }, "o que o servidor tem");
    assert.equal(c.toasts.length, 2);
  });

  it("a mesma chave tocada duas vezes volta ao que era antes da primeira", async () => {
    const { c, answers } = options();
    const both = [c._saveAppPrefs({ rever_on: true }), c._saveAppPrefs({ rever_on: null })];
    answers[0].fails();
    answers[1].fails();
    await Promise.all(both);
    assert.deepEqual(c._prefs.app, {});
  });

  it("a primeira foi guardada e a segunda não: só a segunda volta", async () => {
    const { c, answers } = options();
    const both = [c._saveAppPrefs({ rever_on: true }), c._saveAppPrefs({ tempo_on: true })];
    answers[0].ok({ lists: {}, app: { rever_on: true } });
    answers[1].fails();
    assert.deepEqual(await Promise.all(both), [true, false]);
    assert.deepEqual(c._prefs.app, { rever_on: true });
  });

  it("o Mostrar de uma lista e uma opção do módulo também", async () => {
    const { c, answers } = options({ prefs: { "todo.casa": { name: "Casa da Ana" } } });
    const all = [c._saveAppPrefs({ rever_on: true }), c._saveListPrefs("todo.casa", { hidden: true }), c._saveListPrefs("todo.outra", { hidden: true })];
    for (const a of answers) a.fails();
    await Promise.all(all);
    assert.deepEqual(c._prefs, { lists: { "todo.casa": { name: "Casa da Ana" } }, app: {} });
  });
});
