// tests/ui: os horários e as datas das janelas do app inteiro (com a MockApi da prévia), escolhidos como a pessoa escolhe:
// o toque no campo abre a janela do app (when-picker.js, nunca a do celular), a hora e os minutos (ou o dia) são tocados nela,
// e o campo mostra o que foi escolhido. Em cada janela que tem esses campos: o novo evento, a edição de um evento, cada
// modelo (novo e editado), a tarefa e a revisão do Ler com IA.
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
const { El, installDom } = await import("../_dom.mjs");
const dom = installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
const { render, click, controls } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  app._path = "";
  const today = new Date();
  const src = new Date(today.getFullYear(), today.getMonth() - 1, 1), until = new Date(today.getFullYear(), today.getMonth() + 2, 1);
  app._store.ensure(src, until);
  for (let i = 0; i < 50 && !app._store.query(src, until).length; i++) await waits(20);
  return { app, evs: app._store.query(src, until) };
}
/** A janela do app aberta agora (a última posta no body) e o que ela desenha. */
const dialog = () => dom.doc.body.children.filter((c) => c.classes.has("wp")).pop();
const sight = () => dialog().children[1].view;
/** Os campos de horário e de data da janela aberta no app: [{tipo: "t"|"d", aria, valor, abre}]. */
let onScreen = false; // os campos de uma tela (não de uma janela)
const fields = (app) =>
  controls(onScreen ? app.render() : app._renderSheet())
    .filter((c) => /class="pickf (t|d)\b/.test(c.attrs) && c.on.click)
    .map((c) => ({ tipo: /class="pickf (t|d)\b/.exec(c.attrs)[1], aria: c.aria, valor: (/data-value="([^"]*)"/.exec(c.attrs) || [])[1] || "", abre: c.on.click }));

/** Toca no campo i, escolhe na janela (a hora hour e os 35 minutos; ou o dia 15 do mês que aparece) e devolve o escolhido. */
async function chooses(app, i, hour = 7) {
  const f = fields(app)[i];
  const p = f.abre({ currentTarget: new El("button"), preventDefault() {}, stopPropagation() {} });
  assert.ok(window.__whenPick.isOpen(), `${f.aria}: the window of the app opened`);
  let chosen;
  if (f.tipo === "t") {
    const hh = String(hour).padStart(2, "0");
    click(sight(), hh);
    click(sight(), "35");
    chosen = `${hh}:35`;
  } else {
    const day = controls(sight()).find((c) => /data-d="\d{4}-\d{2}-15"/.test(c.attrs) && !/\boff\b/.test(c.attrs));
    chosen = /data-d="([^"]+)"/.exec(day.attrs)[1];
    day.on.click();
  }
  await p;
  await waits(5);
  if (window.__whenPick.isOpen()) window.__whenPick.close();
  return { f, escolhido: chosen };
}

/** Em cada campo de horário e de data da janela que `abre` abre: escolher muda o campo. */
async function eachField(app, where, opens) {
  app._sheet = null;
  await opens();
  const n = fields(app).length;
  const changed = [];
  for (let i = 0; i < n; i++) {
    app._sheet = null;
    await opens();
    // as Partes do dia só valem em ordem: cada uma tem a sua hora
    const { f, escolhido: chosen } = await chooses(app, i, { "Tarde começa": 13, "Noite começa": 19 }[fields(app)[i].aria.split(":")[0]]);
    // what is saved by the server (the reminder of the placar) comes back a moment later: on a busy machine, more
    const saw = () => (fields(app)[i] || {}).valor === chosen || render(app._renderSheet()).html.includes(chosen) || JSON.stringify(app._form).includes(chosen);
    for (let k = 0; k < 100 && !saw(); k++) await waits(10);
    const now = fields(app)[i];
    if (now && now.valor === chosen) changed.push(f.aria);
    else if (render(app._renderSheet()).html.includes(chosen) || JSON.stringify(app._form).includes(chosen)) changed.push(f.aria);
    else assert.fail(`${where} › ${f.aria}: chose ${chosen}, the field shows ${now && now.valor}`);
  }
  return { n, mudou: changed };
}

describe("the times and the dates, chosen in the window of the app", () => {
  it("each sheet with them: the field shows what was chosen", async () => {
    globalThis.innerWidth = 390;
    const { app, evs } = await open();
    const planData = evs.find((e) => !e.kind && !e.gerencia && !e.todo && !e.movedDone && !e.allDay && !/#/.test(e.description || ""));
    const cases = [
      ["new event", () => app._openForm({})],
      ["new event, all day until another day", () => (app._openForm({}), app._setForm({ allDay: true }))],
      ["editing an event", () => app._openForm({ ev: planData })],
      ...["remedio", "conta", "rotina", "manutencao"].map((kind) => [`new ${kind}`, () => app._openKindForm({ kind })]),
      ["a new task", () => app._openSheet("todo", {})],
    ];
    for (const [kind, tag] of [["remedio", "#remédio"], ["rotina", "#rotina"], ["manutencao", "#manutenção"], ["conta", "#conta"]]) {
      const e = evs.find((x) => (x.description || "").toLowerCase().startsWith(tag));
      if (e) cases.push([`editing a ${kind}`, () => app._openKindForm({ kind, ev: e })]);
    }
    const findings = (await app.api.extract({ text: "x" })).events.map((e) => ({ ...e, on: true }));
    cases.push(["Ler com IA › review", async () => (await app._openImport("pick"), app._setForm({ step: "review", items: findings.map((x) => ({ ...x })) }))]);
    let total = 0;
    for (const [where, opens] of cases) {
      const r = await eachField(app, where, opens);
      total += r.n;
      assert.equal(r.mudou.length, r.n, where);
    }
    assert.ok(total >= 8, `many fields (${total})`);
  });

  it("a new task with a time; and on a screen, the time of the reminder of the placar", async () => {
    const { app } = await open();
    let r = await eachField(app, "a new task with a time", () => (app._openSheet("todo", {}), app._setForm({ timed: true })));
    assert.equal(r.mudou.length, r.n);
    app._sheet = null;
    await app._scorePrefs({ enabled: true, participants: ["Davi", "Aurora"], remind: "20:00" });
    onScreen = true;
    try {
      // o índice da casa de novo, com o placar ligado (as preferências chegam um instante depois)
      for (let i = 0; i < 100 && !(app._score() && app._score().enabled && app._score().remind); i++) {
        app.api._pushHome();
        await waits(20);
      }
      // O Placar foi para Configurações › Opções
      r = await eachField(app, "Configurações › Opções", () => (app._path = "/config/opcoes"));
      assert.ok(r.n >= 1, "the time of the reminder");
      assert.equal(app._app("score", {}).remind, "07:35", "kept for the house");
    } finally {
      onScreen = false;
    }
  });
});
