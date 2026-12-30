// tests/ui: as janelas e os passos que o app-screens.test.mjs e o app-events.test.mjs não abrem, no app inteiro com a
// MockApi da prévia: a pergunta Só este / Este e os próximos / Toda a série (ao salvar e ao apagar), a confirmação do
// Apagar, o Ler com IA no texto, procurando e na revisão dos eventos achados, o Qualquer hora, o Personalizar de um
// calendário, o Quem fez, o Feito em parte, uma conta do GerencIA, o Outlook e a janela sem calendário. Em cada uma, cada
// botão e cada campo (o toque, o que se escreve, as teclas): nenhum quebra o app, e ele continua desenhando. E o que cada
// passo mostra.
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
const { render, text, controls } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const BROKEN = /is not a function|Cannot read properties of (undefined|null)|is not iterable|is not defined/;

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  const today = new Date();
  const src = new Date(today.getFullYear(), today.getMonth() - 1, 1), until = new Date(today.getFullYear(), today.getMonth() + 2, 1);
  app._store.ensure(src, until);
  // cada calendário chega por si: espera os eventos que os testes usam (no GitHub, mais lento, só alguns tinham chegado)
  const readyItems = () => { const evs = app._store.query(src, until); return evs.length && simple(app, evs, true) && simple(app, evs, false); };
  for (let i = 0; i < 150 && !readyItems(); i++) await waits(20);
  return { app, evs: app._store.query(src, until) };
}
const draws = (app, where) => {
  const html = render(app.render()).html;
  assert.doesNotMatch(html, /boot-msg/, where);
  return html;
};
// o alvo e o evento de mentira: o bastante para o que os handlers leem
const target = (extra = {}) => ({
  value: "Ana", checked: true, files: [], dataset: {}, style: { setProperty() {} }, closest: () => null, querySelector: () => null,
  getAttribute: () => null, getBoundingClientRect: () => ({ left: 0, top: 0, width: 300, height: 50 }), focus() {}, blur() {}, select() {},
  q: { value: "Pilates" }, ...extra,
});
const event = (kind, extra = {}) => {
  const t = target();
  return { type: kind, target: t, currentTarget: t, key: "a", detail: { value: "2026-12-09" }, clientX: 10, clientY: 10, button: 0,
    touches: [{ clientX: 10, clientY: 10 }], changedTouches: [{ clientX: 200, clientY: 12 }], // um arrasto para o lado
    composedPath: () => [t], preventDefault() {}, stopPropagation() {}, ...extra };
};
const VARIANTS = { click: [{}], keydown: [{ key: "Enter" }, { key: "Escape" }], input: [{}, { target: target({ value: "" }) }], change: [{}, { target: target({ checked: false, value: "" }) }] };

/** Cada controle do que `abre` desenha, cada evento dele com cada variante, de novo a partir da janela recém-aberta. */
async function eachControl(app, where, opens, screen = false) {
  const broken = [];
  let n = 0;
  const view = async () => {
    app._sheet = null;
    app._leaving = false;
    app._form = null;
    await opens();
    // só os controles da janela (os da tela de trás, o app-screens.test.mjs aperta); com `tela`, os da tela
    return controls(screen ? app.render() : app._renderSheet()).filter((c) => Object.keys(c.on).length);
  };
  const total = (await view()).length;
  for (let i = 0; i < total; i++) {
    const kinds = Object.keys(((await view())[i] || { on: {} }).on);
    for (const kind of kinds)
      for (const v of VARIANTS[kind] || [{}]) {
        const c = (await view())[i];
        if (!c || !c.on[kind]) continue;
        n++;
        const notesDown = (e) => {
          if (BROKEN.test(String(e && e.message))) broken.push(`${where} › ${c.text || c.aria || c.tag} (${kind}): ${e.message}`);
        };
        try {
          const r = c.on[kind].call(app, event(kind, v));
          if (r && typeof r.then === "function") r.catch(notesDown);
          await Promise.race([r, waits(60)]);
        } catch (e) {
          notesDown(e);
        }
        draws(app, `${where} after ${kind} on «${c.text || c.aria || c.tag}»`);
      }
  }
  return { n, quebrados: broken };
}
const simple = (app, evs, repeats) =>
  evs.find((e) => {
    const c = app._cal(e.cal);
    return c && c.canCreate && c.canUpdate && c.canDelete && !e.kind && !e.gerencia && !e.todo && !e.movedDone && !/#/.test(e.description || "") && !!e.rid === repeats && !e.allDay;
  });

describe("the sheets and steps the other screen tests do not open", () => {
  it("a janela fica com a cor do app; a cor do calendário só no que o mostra", async () => {
    const { app, evs } = await open();
    const e = simple(app, evs, false) || simple(app, evs, true);
    const color = app._cal(e.cal).color.fill;
    const tagDialog = (h) => /<div class="sheet[^>]*>/.exec(h)[0];
    app._openEvent(e);
    let h = render(app._renderSheet()).html;
    assert.doesNotMatch(tagDialog(h), /--rv-accent|--c:/, "a ficha do evento sem a cor do calendário");
    assert.match(h, new RegExp(`class="sheet-head ev-head" style="--c:${color};`), "o pontinho do calendário na cor dele");
    assert.match(h, /<svg class="i sh-ic"[^]*?<h3 class="display">[^]*?<p class="ev-cal"><span class="ev-swatch"><\/span>/, "o ícone no quadrado, como nas outras janelas");
    app._openForm({ ev: e });
    h = render(app._renderSheet()).html;
    assert.doesNotMatch(tagDialog(h), /--rv-accent|--c:/, "o Editar sem a cor do calendário");
  });
  it("what each one shows", async () => {
    const { app, evs } = await open();
    const pilates = simple(app, evs, true);
    app._askDelete(pilates);
    assert.match(text(app.render()), /Só este.*Este e os próximos.*Toda a série/s);
    app._openForm({ ev: pilates });
    await app._saveForm();
    assert.equal(app._sheet, "scope");
    assert.doesNotMatch(text(app.render()), /Toda a série/, "editing: only this one or this and the next ones");
    app._ai = { ...app._ai, ready: true };
    await app._openImport("text", { text: "Dentista sexta às 15h" });
    assert.match(text(app.render()), /Encontrar compromissos/);
    app._setForm({ step: "loading", loadingText: "Procurando compromissos com IA…", prevStep: "text" });
    assert.match(text(app.render()), /Procurando compromissos com IA/);
    app._openSheet("nocal", {});
    assert.ok(text(app.render()).length > 0);
    app._openSheet("outlook", {});
    assert.match(text(app.render()), /Outlook/);
  });

  it("every control of each one: nothing breaks the app", async () => {
    globalThis.innerWidth = 390;
    const { app, evs } = await open();
    app._ai = { ...app._ai, ready: true };
    const pilates = simple(app, evs, true);
    const planData = simple(app, evs, false);
    const findings = (await app.api.extract({ text: "x" })).events.map((e) => ({ ...e, on: true }));
    const account = evs.find((e) => e.gerencia);
    const cases = [
      ["scope (edit)", async () => (app._openForm({ ev: pilates }), await app._saveForm())],
      ["scope (delete)", () => app._askDelete(pilates)],
      ["confirm (delete)", () => app._askDelete(planData)],
      ["Ler com IA › text", () => app._openImport("text", { text: "Dentista sexta às 15h" })],
      ["Ler com IA › loading", async () => (await app._openImport("text"), app._setForm({ step: "loading", prevStep: "text", loadingText: "Procurando…" }))],
      ["Ler com IA › review", async () => (await app._openImport("pick"), app._setForm({ step: "review", items: findings.map((x) => ({ ...x })), provider: "IA" }))],
      ["Ler com IA › review, nothing chosen", async () => (await app._openImport("pick"), app._setForm({ step: "review", items: findings.map((x) => ({ ...x, on: false })), note: "Nada novo" }))],
      ["Qualquer hora", () => ((app._path = "/calendario"), app._openAnyDay(new Date()))],
      ["Personalizar", () => app._openCalSheet(app._writable()[0])],
      ["Quem fez", () => app._openSheet("who", { points: 10, title: "Lavar a louça", run: async () => {} })],
      ["Feito em parte", () => app._openSheet("parte", { it: { key: "k", summary: "Regar as plantas", points: 10, part: null }, frac: 0.5, by: null })],
      ["Outlook", () => app._openSheet("outlook", {})],
      ["no calendar", () => app._openSheet("nocal", {})],
    ];
    if (account) cases.push(["a bill of the GerencIA", () => app._openSheet("bill", { b: { id: account.gerencia.id, c: account.gerencia } })]);
    // editing what is there: each model, a plain event all day, one that repeats every week; and the new event repeating
    for (const [kind, tag] of [["remedio", "#remédio"], ["conta", "#conta"], ["rotina", "#rotina"], ["manutencao", "#manutenção"]]) {
      const e = evs.find((x) => (x.description || "").toLowerCase().startsWith(tag));
      if (e) cases.push([`editing a ${kind}`, () => app._openKindForm({ kind, ev: e })]);
    }
    cases.push(
      ["editing an event, all day", () => (app._openForm({ ev: planData }), app._setForm({ allDay: true }))],
      ["editing one that repeats", () => app._openForm({ ev: pilates })],
      ["a new event every week, until a day", () => (app._openForm({}), app._setForm({ repeat: "WEEKLY", until: "2027-01-31", title: "Aula" }))],
      ["the prize of now and of the next one", () => app._openPrize("current")],
      ["the prize of the next one", () => app._openPrize("next")],
      ["the backups", async () => (await app._openBackups(), await waits(120))],
      ["the versions", async () => (await app._openVersions(), await waits(200))],
      ["bring tasks", () => app._openBring()],
      ["Ler com IA › the choices", () => app._openImport("pick")],
      ["export", () => app._openSheet("export", { cals: app._visible().map((c) => c.id), range: "12m" })],
    );
    const hist = (app._score().history || [])[0];
    if (hist) cases.push(["a closed period", async () => (await app._openPeriodLog(hist), await waits(50))]);
    let total = 0;
    const broken = [];
    for (const [where, opens] of cases) {
      const r = await eachControl(app, where, opens);
      total += r.n;
      broken.push(...r.quebrados);
    }
    await waits(300);
    assert.ok(total > 50, `many controls (${total})`);
    assert.deepEqual(broken, [], "no control breaks the app");
  });

  it("the calendar in each mode: every button and every touch (the days, the weeks, Hoje, ‹ ›, the events, Qualquer hora)", async () => {
    globalThis.innerWidth = 390;
    const { app } = await open();
    let total = 0;
    const broken = [];
    for (const mode of ["mes", "semana", "3dias", "dia", "lista"]) {
      const r = await eachControl(app, `calendar ${mode}`, () => {
        app._path = "/calendario";
        app._setMode(mode);
        app._cursor = new Date();
        app._query = "";
      }, true);
      total += r.n;
      broken.push(...r.quebrados);
    }
    await waits(300);
    assert.ok(total > 50, `many controls (${total})`);
    assert.deepEqual(broken, [], "no control breaks the app");
  });
});
