// tests/ui: o Ler com IA › Colar mensagem do app inteiro (com a MockApi da prévia, como o app-screens.test.mjs): a mensagem
// colada, o Encontrar compromissos (a IA da MockApi acha os eventos), a revisão (desmarcar um, mudar o título de outro) e o
// Adicionar, que cria só os marcados no calendário escolhido; sem texto, sem IA, sem nada achado e com a IA falhando, o que
// a pessoa lê.
import { registerHooks } from "node:module";
import { describe, it } from "node:test";
import assert from "node:assert/strict";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { text, controls, click } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await new Promise((r) => setTimeout(r, 10));
  assert.equal(app._ready, true, app._bootError || "the app opened");
  app._path = "";
  return app;
}
const play = (app, re) => {
  const c = controls(app.render()).find((x) => re.test(x.text) || re.test(x.aria));
  assert.ok(c, `the button ${re}`);
  return c.on.click({ preventDefault() {}, stopPropagation() {}, target: {}, currentTarget: {} });
};
const until = async (cond, ms = 4000) => {
  for (let t = 0; t < ms && !cond(); t += 20) await new Promise((r) => setTimeout(r, 20));
  assert.ok(cond(), "in time");
};

describe("Ler com IA › Colar mensagem", () => {
  it("the message pasted, the events found, one left out and one renamed, and only the chosen ones added", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true };
    app._openImport("text");
    assert.equal(app._sheet, "import");
    assert.equal(app._form.step, "text");
    app._setForm({ text: "Dentista sexta às 15h e a reunião da escola segunda às 19h" });
    play(app, /^Encontrar compromissos$/);
    assert.equal(app._form.step, "loading");
    assert.match(text(app.render()), /Procurando compromissos com IA/);
    await until(() => app._form.step === "review");
    const items = app._form.items;
    assert.ok(items.length >= 2, `events found (${items.length})`);
    assert.ok(items.every((i) => i.on), "all chosen at first");
    // the first one left out, the second renamed
    controls(app.render()).filter((c) => c.aria === "Incluir")[0].on.click();
    assert.equal(app._form.items[0].on, false);
    controls(app.render()).filter((c) => c.aria === "Título" && c.on.input)[1].on.input({ target: { value: "Reunião na escola" } });
    assert.equal(app._form.items[1].title, "Reunião na escola");
    const createdList = [];
    const create = app.api.createEvent.bind(app.api);
    app.api.createEvent = async (cal, ev) => (createdList.push([cal, ev.summary]), create(cal, ev));
    await app._importAdd();
    const expected = app._form ? app._form.items.filter((i) => i.on).length : items.length - 1;
    assert.equal(createdList.length, expected, "only the chosen ones");
    assert.ok(createdList.some(([, s]) => s === "Reunião na escola"), "with the title changed");
    assert.ok(!createdList.some(([, s]) => s === items[0].title && items[0].title !== "Reunião na escola"), "not the one left out");
    assert.match(app.toasts ? app.toasts.join(" ") : text(app.render()), /adicionad/);
  });

  it("o Adicionar e abrir outro adiciona e volta para as opções, limpo, no mesmo calendário; a janela fica", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true };
    app._openImport("text");
    app._setForm({ text: "Dentista sexta às 15h e a reunião da escola segunda às 19h" });
    play(app, /^Encontrar compromissos$/);
    await until(() => app._form.step === "review");
    const cal = app._form.target;
    const n = app._form.items.length;
    const toasts = [];
    app._showToast = (t) => toasts.push(t);
    const buttons = controls(app.render()).map((c) => c.text.replace(/\s+/g, " ").trim());
    const k = buttons.indexOf("Adicionar e abrir outro");
    assert.ok(k >= 0 && /^Adicionar \d+ compromissos?/.test(buttons[k + 1]), `o outro logo antes do Adicionar (${buttons})`);
    const createdList = [];
    const create = app.api.createEvent.bind(app.api);
    app.api.createEvent = async (c, ev) => (createdList.push(ev.summary), create(c, ev));
    await app._importAdd(true);
    assert.equal(createdList.length, n);
    assert.equal(app._sheet, "import", "a janela fica");
    assert.equal(app._form.step, "pick");
    assert.equal(app._form.text, "");
    assert.deepEqual(app._form.items, []);
    assert.equal(app._form.target, cal, "o mesmo calendário");
    assert.deepEqual(toasts, ["Adicionado. Pode adicionar o próximo."]);
  });

  it("without text, the button waits; without an AI, it says how; nothing found or the AI failing, it says so and keeps the text", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: false };
    app._openImport("text");
    app._readText();
    assert.equal(app._form.step, "text", "nothing written: nothing to read");
    app._setForm({ text: "amanhã às 10h" });
    app._readText();
    assert.match(app._form.error, /escolha uma IA em Mais › Configurações › Integrações/);
    app._ai = { ...app._ai, ready: true };
    app.api.extract = async () => ({ events: [] });
    app._readText();
    await until(() => app._form.step === "text" && !!app._form.error);
    assert.match(app._form.error, /Não encontrei compromissos com data nessa mensagem/);
    assert.equal(app._form.text, "amanhã às 10h", "the text stays");
    app.api.extract = async () => {
      throw new Error("A IA não respondeu");
    };
    app._readText();
    await until(() => app._form.error === "A IA não respondeu");
    assert.equal(app._form.step, "text");
    app.api.extract = async () => {
      throw new Error("");
    };
    app._readText();
    await until(() => app._form.error === "Algo deu errado");
  });

  it("the AI stopped halfway: what it read is there, and Ler o resto goes on from the photo where it stopped", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true };
    app._openImport("text");
    const asked = [];
    const event = (title) => ({ title, date: "2026-12-04", start: "15:00", end: "", end_date: "", location: "", notes: "", repeat: "" });
    app.api.extract = async ({ images }) => {
      asked.push(images.map((x) => x.data));
      if (asked.length === 2) throw new Error("A IA não respondeu");
      return asked.length === 1 ? { events: [event("Jogo 1")], fotos_resto: 2 } : { events: [event("Jogo 2")] };
    };
    await app._runExtract({ images: ["a", "b", "c"].map((data) => ({ data, mime: "image/png" })) });
    assert.deepEqual([app._form.step, app._form.items.length, app._form.rest.images.length], ["review", 1, 2]);
    assert.match(text(app._renderSheet()), /A IA parou no meio, e falta um pedaço\. Ler o resto/);
    app._readRest();
    await until(() => app._form.note === "A IA não respondeu");
    assert.equal(app._form.rest.images.length, 2, "falhou de novo: dá para tentar outra vez");
    app._readRest();
    await until(() => app._form.items.length === 2);
    assert.deepEqual([asked, app._form.rest, app._form.items.map((x) => x.title)], [[["a", "b", "c"], ["b", "c"], ["b", "c"]], null, ["Jogo 1", "Jogo 2"]]);
  });

  it("Cancelar no Ler o resto: a revisão ainda diz que falta um pedaço, e o botão continua", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true };
    app._openImport("text");
    let release;
    const event = { title: "Jogo 1", date: "2026-12-04", start: "15:00", end: "", end_date: "", location: "", notes: "", repeat: "" };
    app.api.extract = async () => ({ events: [event], resto: "e sábado às 9h a feira" });
    await app._runExtract({ text: "jogo sexta às 15h e sábado às 9h a feira" });
    app.api.extract = () => new Promise((r) => (release = r));
    click(app._renderSheet(), "Ler o resto");
    assert.equal(app._form.step, "loading");
    click(app._renderSheet(), "Cancelar");
    release({ events: [{ ...event, title: "Tarde demais" }] });
    await until(() => app._form.step === "review");
    assert.deepEqual([app._form.items.map((x) => x.title), app._form.rest.text], [["Jogo 1"], "e sábado às 9h a feira"]);
    assert.match(text(app._renderSheet()), /A IA parou no meio, e falta um pedaço\. Ler o resto/);
  });

  it("closed in the middle of the reading: what comes back later is not shown", async () => {
    const app = await open();
    app._ai = { ...app._ai, ready: true };
    let release;
    app.api.extract = () => new Promise((r) => (release = r));
    app._openImport("text");
    app._setForm({ text: "sexta às 15h" });
    app._readText();
    app._closeSheet();
    release({ events: [{ title: "Tarde demais", start: "2026-12-04T15:00:00" }] });
    await new Promise((r) => setTimeout(r, 20));
    assert.notEqual(app._sheet, "import");
  });
});
