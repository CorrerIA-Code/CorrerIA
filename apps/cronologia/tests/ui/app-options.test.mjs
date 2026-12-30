// tests/ui: cada tela do app inteiro (com a MockApi da prévia) com as opções de Mais › Configurações trocadas, no celular
// e no computador: a IA desligada (o Conversar some), a semana a partir do domingo, o Local e observações, o Quem fez nos
// Feitos, as integrações (ResolvIA, GerencIA, MemorIA, CorrerIA, os sensores) ligadas, as contas do GerencIA
// escondidas, as tarefas sem prazo e fora do calendário, a cor do dia, as férias agora. Cada tela desenha, duas vezes,
// sem quebrar nem voltar ao «Abrindo a agenda…».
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
const { render, text } = await import("../_lit.mjs");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { MENU, CONFIG_TABS } = await import("../../frontend/src/core/routes.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const PATHS = ["", "/calendario", "/recompensas", "/rotinas", "/mais", ...MENU.map(([, p]) => p), ...CONFIG_TABS.map(([k]) => `/config/${k}`)];

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  return app;
}
const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

const VARIANTS = [
  ["the AI off", { ai_off: true }],
  ["the week from Sunday, Local e observações, Quem fez", { week_start: 0, event_details: true, who_pick: true }],
  ["the integrations on", { resolvia_on: true, gerencia_on: true, memoria_on: true, correria_on: true, sensors_on: true }],
  ["the bills of the GerencIA hidden; the tasks without a deadline and out of the calendar", { gerencia_on: true, gerencia_hidden: true, todo_undated: true, todo_off_calendar: true, resolvia_on: true }],
  ["the colour of the day; on vacation now", { accent_daily: true, away: { from: today(), to: today() } }],
];

describe("each screen with the options of Configurações changed", () => {
  for (const [name, prefs] of VARIANTS)
    it(name, async () => {
      const app = await open();
      await app._saveAppPrefs(prefs);
      await waits(30);
      for (const width of [390, 1280]) {
        globalThis.innerWidth = width;
        app._wide = width >= 1100;
        app._desk = width >= 1000;
        for (const p of PATHS) {
          app._path = p;
          for (const occasion of [1, 2]) assert.doesNotMatch(render(app.render()).html, /boot-msg/, `${name} › ${p || "/"} (${width} px, ${occasion})`);
        }
      }
      if (prefs.ai_off) {
        app._path = "";
        assert.doesNotMatch(text(app.render()), /Conversar/, "the AI off: no Conversar");
      }
    });
});

describe("Ordem dos cartões: what each card says under its name", () => {
  it("an integration off; on with nothing now; Agora and Hoje with nothing; Ninguém em casa only when marked", async () => {
    const app = await open();
    const rows = () => {
      const t = text(app._renderNowCardsSheet()).replace(/\s+/g, " ");
      return Object.fromEntries(["Contas do GerencIA", "Avisos do GerencIA", "MemorIA", "Tarefas do ResolvIA", "Ninguém em casa", "Agora ou a seguir", "Hoje"].map((n) => [n, (t.split(` ${n} `)[1] || "").split(" ").slice(0, 3).join(" ")]));
    };
    await app._saveAppPrefs({ gerencia_on: false, memoria_on: false, resolvia_on: false, away: null });
    let l = rows();
    for (const n of ["Contas do GerencIA", "Avisos do GerencIA", "MemorIA", "Tarefas do ResolvIA"]) assert.match(l[n], /^Integração desligada/, n);
    assert.match(l["Ninguém em casa"], /^Só com dias/); // O Férias virou Ninguém em casa
    app._nowShown = { now: false, day: false };
    await app._saveAppPrefs({ gerencia_on: true, memoria_on: true, resolvia_on: true });
    app._renderGerenciaNotices = () => nothing;
    app._renderBillsPanel = () => nothing;
    app._renderMemoryPanel = () => nothing;
    app._renderTodosPanel = () => nothing;
    l = rows();
    for (const n of ["Contas do GerencIA", "Avisos do GerencIA", "MemorIA", "Tarefas do ResolvIA", "Agora ou a seguir"]) assert.match(l[n], /^Sem nada agora/, n);
    assert.match(l.Hoje, /^Nada mais hoje/);
  });
});
