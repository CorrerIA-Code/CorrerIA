// O que a janela mostra enquanto salva e quando não dá certo (save.js), e as frases de quando a conexão cai. O caminho inteiro, com o servidor de
// verdade: tests/integration/two-phones.test.mjs e tests/integration/no-connection.test.mjs. Tarefas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { dashboard } from "./_panel.mjs";
import { render, text } from "./_lit.mjs";
import { F, NO_CONNECTION, NO_ANSWER, why, noConnection, didNotSave } from "../frontend/src/helpers/util.js";

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
const home = (features = 127, items = []) => ({ id: "todo.casa", name: "Casa", features, items });

describe("2.175.0: o aviso dentro da janela", () => {
  const p = dashboard();
  p._list = (id) => ({ id, shopping: id === "todo.compras" });
  it("o que não deu certo, o que é bom saber antes, e o item que outro apagou; sem nada a dizer, nada", () => {
    const v = p._noticeSave({ erro: NO_CONNECTION, aviso: "outro" });
    assert.equal(text(v), NO_CONNECTION);
    assert.match(render(v).html, /^<div class="imp-error saved-notice " role="alert">/);
    const a = p._noticeSave({ aviso: "Também mudou em outro aparelho." });
    assert.equal(text(a), "Também mudou em outro aparelho.");
    assert.match(render(a).html, /class="imp-error saved-notice soft"/);
    assert.equal(text(p._noticeSave({ sumiu: "item" })), "Essa tarefa foi apagada em outro aparelho. O que você escreveu está aqui.");
    assert.equal(text(p._noticeSave({ sumiu: "item", listId: "todo.compras" })), "Esse item foi apagado em outro aparelho. O que você escreveu está aqui.");
    assert.equal(text(p._noticeSave({ sumiu: "lista" })), "Essa lista não existe mais. O que você escreveu está aqui.");
    assert.equal(text(p._noticeSave({})), "");
  });
  it("o ícone do botão tocado gira; o dos outros fica", () => {
    assert.match(render(p._icSave({ busy: "salvar" }, "salvar", "plus")).html, /class="i ai-spin"/);
    assert.doesNotMatch(render(p._icSave({ busy: "salvar" }, "outro", "plus")).html, /ai-spin/);
    assert.doesNotMatch(render(p._icSave({}, "salvar", "nao-existe")).html, /ai-spin/);
  });
  it("vem à vista, com os botões embaixo dele (quem salva pelo Enter está no alto da janela)", async () => {
    const q = dashboard();
    const wasDone = [];
    const el = (name, more = {}) => ({ scrollIntoView: (o) => wasDone.push([name, o.block]), ...more });
    q.renderRoot = { querySelector: (s) => (s === ".sheet .saved-notice" ? el("aviso", { nextElementSibling: el("botões") }) : null) };
    q._showNotice();
    await new Promise((r) => setImmediate(r));
    assert.deepEqual(wasDone, [["botões", "nearest"], ["aviso", "nearest"]]);
    q.renderRoot = null;
    q._showNotice();
    q.updateComplete = null;
    q._showNotice();
  });
  it("cada janela que salva tem o aviso em cima dos botões, e nenhum botão dela aceita outro toque enquanto salva", () => {
    assert.equal(src.match(/\$\{this\._noticeSave\(f\)\}\n\s+<div class="sheet-actions/g).length, 5, "Item, Nova lista, Revisar a lista, Alterar e Personalizar");
    for (const fn of ["_saveItem()", "_saveItem(true)", "_deleteItem()", "_saveNewList()", "_saveNewList(true)", "_importAdd()", "_importAdd(true)", "_applyBulk()", "_saveCustomize()"]) {
      const button = src.split("\n").filter((l) => l.includes("<button") && l.includes(`this.${fn}`));
      // (o Apagar da tarefa que vem da CronologIA está numa janela só de ver, que não salva)
      assert.ok(button.some((b) => /\?disabled=\$\{[^}]*!!f\.busy\}/.test(b)), fn);
    }
  });
  it("mudar um campo da janela tira o aviso do Salvar que não foi; o resto não", () => {
    const q = dashboard();
    q._stores = { chaves: ["summary", "date"] };
    q._form = { summary: "a", erro: NO_CONNECTION };
    q._setForm({ equipQ: "procurando" });
    assert.equal(q._form.erro, NO_CONNECTION);
    q._setForm({ summary: "ab" });
    assert.deepEqual([q._form.erro, q._form.aviso], ["", ""]);
  });
});

describe("2.175.0: o prazo que cada lista aceita", () => {
  const p = dashboard();
  const fields = (f, ...a) => p._dueFields(home(f), ...a);
  it("com a data e o horário, só com a data, e para tirar", () => {
    assert.deepEqual(fields(F.DUE_DATE | F.DUE_DATETIME, "2027-01-05", "14:00", false), { due_datetime: "2027-01-05 14:00:00" });
    assert.deepEqual(fields(F.DUE_DATE, "2027-01-05", "14:00", false), { due_date: "2027-01-05" });
    assert.deepEqual(fields(F.DUE_DATETIME, "2027-01-05", null, false), { due_datetime: "2027-01-05 09:00:00" });
    assert.deepEqual(fields(F.CREATE, "2027-01-05", null, false), {});
    assert.deepEqual([fields(F.DUE_DATE, null, null, true), fields(F.DUE_DATETIME, null, null, true), fields(F.CREATE, null, null, true), fields(F.DUE_DATE, null, null, false)], [{ due_date: null }, { due_datetime: null }, {}, {}]);
  });
});

describe("2.175.0: o que a pessoa lê quando não dá certo", () => {
  it("sem conexão, a frase da família; o motivo que veio; sem motivo, o que fazer", () => {
    assert.equal(why(Object.assign(new Error("x"), { code: "disconnected" })), NO_CONNECTION);
    assert.equal(why(Object.assign(new Error("x"), { code: "ha_fora" })), NO_CONNECTION);
    assert.equal(why(new TypeError("Failed to fetch")), NO_CONNECTION);
    assert.equal(why(Object.assign(new Error(NO_ANSWER), { code: "timeout" })), NO_ANSWER);
    assert.equal(why(new Error("")), "Não deu certo. Tente de novo.");
    assert.equal(why(null, "Outra frase."), "Outra frase.");
    assert.equal(noConnection(null), false);
  });
  it("dentro de um salvar, fica na conta dele; fora, o aviso de baixo na hora", () => {
    const notices = [];
    const host = { _salvando: null, _showToast: (t) => notices.push(t) };
    didNotSave(host, new Error("Lista cheia"), "os pontos", "Não consegui salvar os pontos");
    didNotSave(host, new Error("Lista cheia"));
    assert.deepEqual(notices, ["Não consegui salvar os pontos", "Lista cheia"]);
    host._salvando = { faltou: [] };
    didNotSave(host, Object.assign(new Error("x"), { code: "timeout" }), "os pontos", "não aparece");
    assert.deepEqual([notices.length, host._salvando.faltou], [2, [{ oque: "os pontos", porque: "x", rede: true }]]);
  });
  it("um toque da lista (concluir) não entra na conta do salvar que estiver andando; dentro do Home Assistant, quem diz é ele", async () => {
    const p = dashboard();
    const error = console.error;
    console.error = () => {};
    try {
      p.hass = { callService: async () => Promise.reject(new Error("Recusado")) };
      p._salvando = { faltou: [] };
      assert.equal(await p._call("update_item", {}, "todo.casa", true), false);
      assert.deepEqual([p.toasts, p._salvando.faltou], [["Recusado"], []]);
      p._inHA = () => true;
      p._salvando = null;
      await p._call("update_item", {}, "todo.casa");
      assert.equal(p.toasts.length, 1);
    } finally {
      console.error = error;
    }
  });
});

describe("2.175.0: achar o item da janela", () => {
  const p = dashboard();
  const i = (uid, summary, status = "needs_action") => ({ uid, summary, status });
  it("pela chave; com outra chave, pelo nome, mas nunca um dos que já tinham o mesmo nome", () => {
    const f = { key: "u1", de: { summary: "Pão", iguais: ["u9"] } };
    assert.equal(p._oItem(f, home(127, [i("u1", "Pão de queijo")])).uid, "u1");
    assert.equal(p._oItem(f, home(127, [i("u9", "Pão"), i("u2", "Pão")])).uid, "u2");
    assert.equal(p._oItem(f, home(127, [i("u9", "Pão"), i("u3", "Pão", "completed")])), null);
    assert.equal(p._oItem({ key: "u1" }, home(127, [i("u2", "Pão")])), null);
    assert.equal(p._oItem({ key: "u1", de: { summary: "Pão" } }, home(127, [i("u2", "Pão")])).uid, "u2");
    assert.equal(p._oItem(f, null), null);
  });
  it("a lista que não respondeu não é um item apagado", async () => {
    const q = dashboard();
    q.hass = { states: { "todo.casa": { state: "unavailable", attributes: { friendly_name: "Casa", supported_features: 127 } } }, entities: {}, devices: {}, connected: false, callWS: async () => ({}) };
    q._setItems("todo.casa", [i("u1", "Pão")]);
    q.edits("todo.casa", "Pão");
    q._setForm({ description: "integral" });
    q._setItems("todo.casa", undefined);
    await q._saveItem();
    assert.deepEqual([q._sheet, q._form.sumiu, q.aviso], ["item", undefined, "Essa lista não respondeu. Espere um pouco e tente de novo."]);
  });
  it("sem conexão, os dados guardados não são lidos de novo, e a recusa sem resposta não diz que o item saiu", async () => {
    const q = dashboard();
    q.hass = { connected: false, callWS: async () => assert.fail("não pergunta") };
    await q._rereadData();
    q.hass = { callWS: async () => Promise.reject(new Error("caiu")) };
    assert.equal(await q._leftList({ key: "u1" }, home()), false);
    q.hass = { callWS: async () => ({}) };
    assert.equal(await q._leftList({ key: "u1" }, home()), false);
  });
});
