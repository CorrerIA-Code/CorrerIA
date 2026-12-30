// CronologIA: os dias que faltam, na tela: a chave, a janela das figuras de dentro do compromisso, o cartão do Agora, a faixa da Tela cheia, o dia
// da festa e o Parar com o Desfazer. Tudo inventado (a prévia, com o services/countdown.js de verdade).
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
const { click, controls, fire, text: withNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const { addDays, ymd } = await import("../../frontend/src/helpers/util.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => withNbsp(t).replaceAll("\u00a0", " ");
const CAL = "calendar.pessoal";
const day = (n) => ymd(addDays(new Date(), n));

async function newApp(app0 = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { contagem_on: true, away: null, ...app0 });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  app.avisos = [];
  app._showToast = (sentence, action) => app.avisos.push([sentence, action]);
  app.put = (summary, n, more = {}) => {
    app.api.model.create(CAL, { summary, start: `${day(n)}T15:00:00`, end: `${day(n)}T17:00:00`, ...more });
    const { uid } = app.api.model.calendars[CAL].events.at(-1);
    return toEvent(CAL, { uid, summary, start: `${day(n)}T15:00:00-03:00`, end: `${day(n)}T17:00:00-03:00`, ...more });
  };
  app.chegou = async () => {
    app.api._pushHome();
    await waits(110);
  };
  /** Conta os dias pela janela, como a pessoa. */
  app.conta = async (e, name = "") => {
    app._openSheet("event", { ev: e });
    click(app._renderCountButton(e), app._countOf(e) ? "Mudar a contagem" : "Contar os dias");
    if (name) click(app._renderCountSheet(), name);
    const n = app.avisos.length;
    click(app._renderCountSheet(), app._form.chave ? "Salvar" : "Contar os dias");
    for (let i = 0; i < 60 && app.avisos.length === n; i++) await waits(20);
    await app.chegou();
  };
  return app;
}

describe("contar os dias", () => {
  it("a chave nas Opções, desligada de início; sem ela, nada", async () => {
    const app = await newApp({ contagem_on: null });
    const e = app.put("Viagem para a praia", 12);
    assert.deepEqual([app._renderCountButton(e), app._renderCountNow(), app._renderCountPanel(), app._countdowns()], [nothing, nothing, nothing, []]);
    const changed = [];
    app._saveAppPrefs = (p) => changed.push(p);
    fire(app._renderAgreeOptions(), "Contar os dias", "change", { target: { checked: true } });
    fire(app._renderAgreeOptions(), "Contar os dias", "change", { target: { checked: false } });
    assert.deepEqual(changed, [{ contagem_on: true }, { contagem_on: null }]);
  });

  it("a janela já vem com a figura do nome; daí, o Agora e a Tela cheia dizem quanto falta", async () => {
    const app = await newApp();
    const e = app.put("Viagem para a praia", 12);
    assert.equal(app._renderCountButton(app.put("Ontem", -1)), nothing, "o que passou, não");
    app._openSheet("event", { ev: e });
    click(app._renderCountButton(e), "Contar os dias");
    assert.equal(app._sheet, "contar");
    const isMarked = () => controls(app._renderCountSheet()).filter((c) => /pick on/.test(c.attrs)).map((c) => c.text);
    assert.deepEqual(isMarked(), ["Praia"]);
    click(app._renderCountSheet(), "Viagem");
    assert.deepEqual(isMarked(), ["Viagem"]);
    click(app._renderCountSheet(), "Contar os dias");
    for (let i = 0; i < 60 && !app.avisos.length; i++) await waits(20);
    await app.chegou();
    assert.deepEqual([app.avisos[0][0], app._sheet], ["Faltam 12 dias", "event"]);
    assert.equal(text(app._renderCountButton(e)), "Mudar a contagem");
    assert.match(text(app._renderCountNow()), /^Contando os dias .*Viagem para a praia .* 12 dias$/);
    assert.equal(text(app._renderCountPanel()), "Faltam 12 dias Viagem para a praia");
    app._cals = () => [{ id: CAL, hidden: true }];
    assert.deepEqual(app._countdowns(), [], "o calendário que a pessoa esconde não conta para ela");
  });

  it("no dia, é festa; amanhã, falta 1 dia; a mais perto primeiro", async () => {
    const app = await newApp();
    await app.conta(app.put("Show na praça", 1));
    await app.conta(app.put("Festa da Ana", 0));
    const v = app._renderCountNow();
    assert.match(text(v), /Festa da Ana Hoje É hoje! Show na praça Amanhã.* 1 dia$/);
    assert.equal(controls(v).filter((c) => /conta-linha hoje/.test(c.attrs)).length, 1);
    assert.match(text(app._renderCountPanel()), /^É hoje! Festa da Ana Falta 1 dia Show na praça$/);
  });

  it("Mudar a contagem troca a figura; Parar tira, e o Desfazer traz de volta com a mesma figura", async () => {
    const app = await newApp();
    const e = app.put("Mudança", 5);
    await app.conta(e);
    assert.equal(app._countOf(e).figura, "especial");
    await app.conta(e, "Festa");
    assert.equal(app._countOf(e).figura, "festa");
    click(app._renderCountButton(e), "Mudar a contagem");
    click(app._renderCountSheet(), "Parar de contar");
    await waits(150);
    await app.chegou();
    const [sentence, action] = app.avisos.at(-1);
    assert.deepEqual([sentence, action.label, app._countOf(e), app._sheet], ["Parou de contar", "Desfazer", null, "event"]);
    await action.run();
    await app.chegou();
    assert.equal(app._countOf(e).figura, "festa");
  });

  it("a quarta é recusada com as que já contam; o erro fica na janela", async () => {
    const app = await newApp();
    const one = app.put("Jogo 1", 1);
    await app.conta(one);
    for (const n of [2, 3]) await app.conta(app.put(`Jogo ${n}`, n));
    await app.conta(app.put("Jogo 4", 4));
    assert.match(app.avisos.at(-1)[0], /Até 3 contagens\. Pare uma antes: Jogo 1, Jogo 2, Jogo 3/);
    assert.equal(app._sheet, "contar");
    app._backToParent();
    app.api.removeCountdown = async () => Promise.reject(new Error("x"));
    click(app._renderCountButton(one), "Mudar a contagem");
    click(app._renderCountSheet(), "Parar de contar");
    await waits(20);
    assert.match(app.avisos.at(-1)[0], /^Não consegui parar/);
  });

  it("o toque no cartão abre o compromisso, também um longe; o que não está mais lá, avisa", async () => {
    const app = await newApp();
    const e = app.put("Formatura", 200);
    await app.conta(e);
    app._closeSheet();
    const didOpen = [];
    app._openEvent = (x) => didOpen.push(x.summary);
    await app._openCount(app._countdowns()[0]);
    assert.deepEqual(didOpen, ["Formatura"]);
    Object.assign(app._store, { ensure: () => true, query: () => [] });
    await app._openCount({ data: day(200), chave: "x" });
    assert.match(app.avisos.at(-1)[0], /Não achei na agenda/);
  });

  it("na Ordem dos cartões, só com a chave", async () => {
    const app = await newApp();
    assert.match(text(app._renderNowCardsSheet()), /Contando os dias Só com um compromisso contando/);
    const without = await newApp({ contagem_on: null });
    assert.doesNotMatch(text(without._renderNowCardsSheet()), /Contando os dias/);
  });
});
