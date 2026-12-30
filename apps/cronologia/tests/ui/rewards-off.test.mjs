// Usar recompensas desligado: a Pontuação sai do Mais, e os pontos saem das janelas, da Ordem dos cartões e das frases; ligado de novo, tudo volta.
// Tudo inventado (a prévia).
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
const { text: withNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { renderChartsOrder, renderReportOrder } = await import("../../frontend/src/screens/reports/card-order.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => withNbsp(t).replaceAll("\u00a0", " ");
const icon = () => "";

const app = new defs["cronologia-app"]();
if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
app.api = new MockApi();
await app._start();
for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
const score = (enabled) => (app._home = { ...app._home, score: { ...app._home.score, enabled, participants: ["Ana", "Beto"] } });
/** O que a tela diz com as recompensas ligadas e, depois, desligadas; no fim, ligadas de novo. */
function both(view) {
  score(true);
  const on = text(view());
  score(false);
  const off = text(view());
  score(true);
  assert.equal(text(view()), on, "ligado de novo, volta como estava");
  return { on, off };
}

describe("Usar recompensas desligado", () => {
  it("o Mais: sem a Pontuação, e os Gráficos sem os pontos", () => {
    const { on, off } = both(() => app._renderMenu());
    assert.match(on, /Pontuação Deméritos e o que vale pontos\./);
    assert.match(on, /Agenda, dias da semana, remédios, rotinas e pontos\./);
    assert.doesNotMatch(off, /Pontuação|pontos/);
    assert.match(off, /Gráficos Agenda, dias da semana, remédios e rotinas\./);
    assert.match(off, /Calendários .*Família .*Relatório .*Configurações .*Sobre/, "o resto do menu fica");
  });

  it("a rotina e a manutenção sem o campo dos pontos, e os que ela já tinha ficam guardados", () => {
    for (const kind of ["rotina", "manutencao"]) {
      app._form = { mode: "add", kind, points: 20 };
      const { on, off } = both(() => app._pointsField());
      assert.match(on, /^Pontos para quem fizer Sem pontos \+5/, kind);
      assert.equal(off, "", kind);
      assert.equal(app._form.points, 20);
    }
  });

  it("a Ordem dos cartões dos Gráficos e a do Relatório sem os Pontos por pessoa, que guardam o lugar", () => {
    app._saveAppPrefs({ charts_order: ["pontos", "resumo"] });
    for (const order of [renderChartsOrder, renderReportOrder]) {
      const { on, off } = both(() => order(app, icon));
      assert.match(on, /Pontos por pessoa/);
      assert.doesNotMatch(off, /Pontos/);
      assert.match(off, /Quem faz o quê/);
    }
    assert.equal(app._app("charts_order", null)[0], "pontos");
  });

  it("as frases: a semana, o aparelho e o Procurar da Tela cheia", () => {
    const week = both(() => app._renderOptions());
    assert.match(week.on, /Vale para o calendário e o placar\./);
    assert.match(week.off, /Vale para o calendário\./);
    app._homeDevices = [];
    app._form = { modo: "marca", id: "", faz: "", aparelho: "", estados: [] };
    const device = both(() => app._renderDeviceSheet());
    assert.match(device.on, /A rotina aparece feita\. Os pontos não vão para ninguém\./);
    assert.match(device.off, /A rotina aparece feita\. Quando/);
    score(true);
    assert.equal(app._searchFinds(), "compromissos, rotinas, remédios, contas, tarefas, anotações e deméritos");
    score(false);
    assert.equal(app._searchFinds(), "compromissos, rotinas, remédios, contas, tarefas e anotações");
  });
});
