// Sem conexão, o que foi anotado ou marcado fica no aparelho e vai uma vez só quando ela volta. Com as funções de verdade da tela (offline-queue.js e
// save.js), a conexão dela (app-hass.js) e o servidor. Tarefas inventadas.
import { describe, it, before, after, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { Stack, waitFor } from "./_harness.mjs";
import { phone, disables } from "../_panel.mjs";

const HOME = "todo.casa";
const disco = new Map();
const stashes = Object.getOwnPropertyDescriptor(globalThis, "localStorage");
let stack, c, x;
const error = console.error;
const onServer = async (name) => (await x.call("todo/item/list", { entity_id: HOME })).items.filter((i) => i.summary === name);
const comes = (name) => waitFor(() => c.item(HOME, name), { what: `${name} à vista` });
const notesDown = async (summary, fields = {}) => {
  c._openAdd(HOME);
  c._setForm({ summary, ...fields });
  await c._saveItem();
};
const inLine = () => JSON.parse(disco.get("resolvia-fila") || "[]");
const send = async () => {
  clearTimeout(c._filaT);
  await waitFor(() => c.hass.connected !== false && c.hass.ha !== false, { timeout: 25_000, what: "a conexão de volta" });
  await c._sendQueue();
};

before(async () => {
  console.error = () => {};
  Object.defineProperty(globalThis, "localStorage", { configurable: true, value: { getItem: (k) => disco.get(k) ?? null, setItem: (k, v) => disco.set(k, String(v)) } });
  stack = await new Stack().start();
  x = await stack.client();
  c = await phone(stack.appUrl, [HOME]);
  await comes("Passar pano na casa");
});
after(async () => {
  console.error = error;
  clearTimeout(c && c._filaT);
  disables();
  if (stack) await stack.stop();
  if (stashes) Object.defineProperty(globalThis, "localStorage", stashes);
  else delete globalThis.localStorage;
});
beforeEach(() => {
  Object.assign(c, { _sheet: null, _form: null, recusa: null });
  for (const k of ["pedidos", "toasts", "undos"]) c[k].length = 0;
});

describe("2.184.0: sem conexão, guardar e mandar depois (RE-R03)", () => {
  it("a resposta do item novo se perdeu: mandado de novo com o mesmo número, o servidor não põe outro", async () => {
    c.recusa = (t) => (t === "add_item" ? "perdeu" : null);
    await notesDown("Comprar gás");
    assert.deepEqual([c._sheet, c.toasts, inLine().length], [null, ["Vai quando a conexão voltar"], 1]);
    await comes("Comprar gás");
    // outra pessoa já fez: a pergunta «já entrou?» não acha o item, e só o número diz que é o mesmo
    await x.call("call_service", { domain: "todo", service: "update_item", service_data: { item: "Comprar gás", status: "completed" }, target: { entity_id: HOME } });
    c.recusa = null;
    await send();
    assert.deepEqual([(await onServer("Comprar gás")).map((i) => i.status), inLine(), c.toasts.at(-1)], [["completed"], [], "Adicionado em Casa"]);
  });

  it("o app fora do ar: o item e a marca esperam, e vão uma vez quando ele volta", async () => {
    await notesDown("Regar as plantas");
    await comes("Regar as plantas");
    await stack.app.stop();
    await waitFor(() => c.hass.connected === false, { what: "a tela saber que caiu" });
    await notesDown("Levar o lixo", { date: "2027-01-04", rmodo: "semana", rdias: [1] });
    await c._toggle(c._list(HOME), c.item(HOME, "Regar as plantas"));
    assert.equal(inLine().length, 2);
    assert.equal(c.item(HOME, "Regar as plantas"), null, "marcada na tela");
    await stack.startApp();
    await send();
    x = await stack.client();
    assert.deepEqual([(await onServer("Levar o lixo")).map((i) => i.due), (await onServer("Regar as plantas")).map((i) => i.status)], [["2027-01-04"], ["completed"]]);
    assert.deepEqual([inLine(), c.toasts.at(-1)], [[], "2 itens enviados"]);
    await send();
    assert.equal((await onServer("Levar o lixo")).length, 1);
  });

  it("o Home Assistant fora: o app diz, a tela guarda, e vai quando ele volta", async () => {
    await stack.fake.stop();
    await notesDown("Trocar a lâmpada");
    assert.deepEqual([c._sheet, inLine().length, c.toasts], [null, 1, ["Vai quando a conexão voltar"]]);
    await stack.startFake();
    await waitFor(async () => (await onServer("Passar pano na casa")).length, { timeout: 25_000, what: "o Home Assistant de volta" });
    await waitFor(async () => (await send(), !inLine().length), { timeout: 20_000, every: 300, what: "a fila mandada" });
    assert.equal((await onServer("Trocar a lâmpada")).length, 1);
  });
});
