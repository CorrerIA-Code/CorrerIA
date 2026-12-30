// tests/ui: «Revezar» no Quem faz da rotina: os botões na ordem do toque, o «vez de Davi» das linhas, da agenda, da ficha, da Tela cheia e do
// Placar, no app inteiro com a MockApi da prévia. A casa é a inventada (Aurora, Davi e Mimi).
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
const { text, controls } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { routineSub, afterSub } = await import("../../frontend/src/screens/routines/labels.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { parseKind } = await import("../../rootfs/app/services/kinds.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const t = (v) => text(v).replace(/\s+/g, " ").trim();
const HINT = "Toque nas pessoas na ordem da vez. Quando a rotina fica feita, a vez passa para a próxima.";
const DISHES = "Lavar a louça";

async function when(fn, o) {
  for (let i = 0; i < 300; i++) {
    const v = fn();
    if (v) return v;
    await waits(10);
  }
  assert.fail(`não chegou: ${o}`);
}
/** O app da prévia; com `ordem`, a Lavar a louça (todo dia) com quem se reveza. */
async function open(order = null) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  app.api.prefs.app.people = { ...app.api.prefs.app.people, Mimi: { pet: true } };
  if (order) for (const c of Object.values(app.api.model.calendars)) for (const e of c.events) if (e.summary === DISHES) e.description = `#rotina\nPontos: 10\nReveza: ${order.join("; ")}`;
  await app._start();
  await when(() => app._ready, "o CronologIA");
  await when(() => (app._ix().routines || []).length, "o índice da casa");
  app._avisos = [];
  app._showToast = (msg, action) => app._avisos.push(action ? [msg, action] : [msg]);
  return app;
}
const routine = (app, name = DISHES) => app._ix().routines.find((r) => r.summary === name);
const registration = (app, name = DISHES) => app._ix().catalog.find((r) => r.summary === name);
/** Os botões do Quem faz: [o que diz, marcado]. */
const buttons = (app) => controls(app._whoField("Quem faz")).map((c) => [c.text, /aria-pressed="true"/.test(c.attrs)]);
const plays = (app, name) => controls(app._whoField("Quem faz")).find((c) => c.text.endsWith(name)).on.click();
const newOne = async (app) => {
  app._openKindForm({ kind: "rotina" });
  await when(() => app._sheet === "form", "a janela");
};

describe("a janela da rotina", () => {
  it("Revezar é o último botão; ligado, cada pessoa tem o número da ordem do toque", async () => {
    const app = await open();
    await newOne(app);
    assert.deepEqual(buttons(app), [["A Aurora", false], ["D Davi", false], ["Revezar", false]], "os pets não fazem rotina");
    assert.doesNotMatch(t(app._whoField("Quem faz")), /ordem da vez/);
    plays(app, "Davi");
    plays(app, "Revezar");
    assert.deepEqual(buttons(app), [["A Aurora", false], ["1 Davi", true], ["Revezar", true]], "começa por quem estava escolhido");
    assert.ok(t(app._whoField("Quem faz")).endsWith(HINT));
    plays(app, "Aurora");
    assert.deepEqual(buttons(app), [["2 Aurora", true], ["1 Davi", true], ["Revezar", true]]);
    plays(app, "Davi");
    assert.deepEqual(buttons(app), [["1 Aurora", true], ["D Davi", false], ["Revezar", true]], "quem sai dá o lugar");
    plays(app, "Davi");
    plays(app, "Revezar");
    assert.deepEqual(buttons(app), [["A Aurora", true], ["D Davi", false], ["Revezar", false]], "desligado, fica a primeira");
  });
  it("Só uma vez não reveza, e a ordem volta com a repetição", async () => {
    const app = await open();
    await newOne(app);
    plays(app, "Revezar");
    plays(app, "Davi");
    plays(app, "Aurora");
    app._setForm({ freq: "uma", title: "Pintar o portão" });
    assert.deepEqual(buttons(app), [["A Aurora", false], ["D Davi", false]]);
    assert.equal(parseKind(app._kindEvents(app._form)[0].description).reveza, undefined);
    app._setForm({ freq: "semana", byday: [1] });
    assert.deepEqual(buttons(app).slice(0, 2), [["2 Aurora", true], ["1 Davi", true]]);
    assert.deepEqual(parseKind(app._kindEvents(app._form)[0].description).reveza, ["Davi", "Aurora"]);
  });
  it("com uma pessoa só, não salva e diz o que falta", async () => {
    const app = await open();
    await newOne(app);
    app._setForm({ title: "Pôr a mesa" });
    plays(app, "Aurora");
    plays(app, "Revezar");
    let field = "";
    app._refuse = (c) => (field = c);
    await app._saveKindForm();
    assert.deepEqual([app._avisos.at(-1), field, app._sheet], [["Escolha 2 pessoas ou mais para revezar"], "who", "form"]);
  });
  it("salva a ordem no evento, e a do Editar abre com ela", async () => {
    const app = await open();
    await newOne(app);
    app._setForm({ title: "Pôr a mesa" });
    for (const n of ["Revezar", "Davi", "Aurora"]) plays(app, n);
    let ev = null;
    const creates = app.api.createEvent.bind(app.api);
    app.api.createEvent = (cal, e, x) => ((ev = e), creates(cal, e, x));
    await app._saveKindForm();
    assert.match(ev.description, /^#rotina\nPontos: 10\nReveza: Davi; Aurora$/);
    const r = await when(() => routine(app, "Pôr a mesa"), "a rotina no Agora");
    assert.deepEqual([r.who, r.reveza], ["Davi", ["Davi", "Aurora"]]);
    app._openKindForm({ ev: app._eventOfItem(registration(app, "Pôr a mesa")) });
    assert.deepEqual([app._form.reveza, app._form.vez, app._form.who], [["Davi", "Aurora"], "Davi", ""]);
    app._storeOpened();
    plays(app, "Revezar");
    assert.equal(app._form.who, "Davi", "parando de revezar, fica com quem está na vez");
  });
  it("a manutenção e o remédio não têm Revezar", async () => {
    const app = await open();
    app._openKindForm({ kind: "manutencao" });
    assert.ok(!buttons(app).some(([n]) => n === "Revezar"));
  });
});

describe("de quem é a vez", () => {
  it("a linha do Agora, a de Mais › Rotinas, a do Placar e a da Tela cheia", async () => {
    const app = await open(["Aurora", "Davi"]);
    const r = routine(app);
    assert.match(routineSub(r, new Date()), /vez de Aurora$/);
    const wants = `${DISHES} vez de Aurora · todo dia`;
    assert.ok(t(app._renderCatalog()).includes(wants), t(app._renderCatalog()).slice(0, 900));
    app._catQ = "davi";
    assert.ok(t(app._renderCatalog()).includes(DISHES), "o Procurar acha quem se reveza");
    app._catQ = "";
    kept["cronologia-rotinas-agrupar"] = '"quem"';
    const groups = t(app._renderCatalog());
    delete kept["cronologia-rotinas-agrupar"];
    assert.equal(groups.split(wants).length - 1, 2, "agrupado por Quem faz, no grupo de cada um");
    assert.ok(t(app._renderWorthPoints()).includes(`${DISHES} Rotina · vez de Aurora`));
    const row = t(app._pnLine({ kind: "rotina", ref: r, at: null, title: r.summary }, Date.now(), {}));
    assert.match(row, /vez de Aurora/);
  });
  it("na agenda, hoje é de um, amanhã é do outro; feita por qualquer um, passa; o Desfazer devolve", async () => {
    const app = await open(["Aurora", "Davi"]);
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const more = (n) => new Date(today.getFullYear(), today.getMonth(), today.getDate() + n);
    await app._store.ensure(more(-3), more(6));
    const event = (n) => when(() => app._events(more(n), more(n + 1)).find((e) => e.summary === DISHES), `a do dia ${n}`);
    const times = async (ns) => {
      const out = [];
      for (const n of ns) out.push(app._whoOf(await event(n)));
      return out;
    };
    assert.deepEqual(await times([-2, 0, 1, 2, 3]), ["", "vez de Aurora", "vez de Davi", "vez de Aurora", "vez de Davi"]);
    assert.match(t(app._renderAnyRow(await event(1), more(1))), /Lavar a louça vez de Davi/);
    await app.api.setCheck(routine(app).key, true, "rotina", "Davi");
    await when(() => routine(app).done, "a marca");
    assert.deepEqual(await times([0, 1, 2]), ["vez de Aurora", "vez de Davi", "vez de Aurora"], "a feita diz de quem era; a de amanhã é a próxima");
    assert.equal(registration(app).who, "Davi");
    await app.api.setCheck(routine(app).key, false, "rotina");
    await when(() => !routine(app).done, "o Desfazer");
    assert.deepEqual([registration(app).who, ...(await times([0, 1]))], ["Aurora", "vez de Aurora", "vez de Davi"]);
    await app.api.skipCheck(routine(app).key);
    await when(() => routine(app).done, "o Pular");
    assert.deepEqual(await times([0, 1, 2]), ["", "vez de Aurora", "vez de Davi"], "a pulada não gasta a vez");
  });
  it("a ficha diz de quem é a vez e quem se reveza", async () => {
    const app = await open(["Aurora", "Davi"]);
    app._openIndexItem(routine(app));
    assert.match(t(app._renderKindFacts(app._form.ev, "info")), /Vez de Aurora Revezam: Aurora, Davi/);
    await app.api.setCheck(routine(app).key, true, "rotina", "Davi");
    await when(() => routine(app).done && registration(app).who === "Davi", "o Feito");
    app._openIndexItem(routine(app));
    assert.match(t(app._renderKindFacts(app._form.ev, "info")), /Foi a vez de Aurora\. Agora é a vez de Davi Revezam: Aurora, Davi/);
    app._openIndexItem(routine(app, "Regar as plantas"));
    assert.match(t(app._renderKindFacts(app._form.ev, "info")), /Quem faz: Davi/);
  });
  it("a que volta depois de feita, e a cópia do dia em que foi feita", async () => {
    const app = await open();
    assert.equal(afterSub({ late: 0, after: { n: 3, unit: "dias" }, who: "Davi", reveza: ["Davi", "Aurora"] }, new Date()), "hoje · vez de Davi · volta 3 dias depois");
    assert.equal(app._whoOf({ cal: "calendar.casa", summary: "Regar", start: new Date(), kind: { kind: "rotina", who: "Davi", reveza: ["Davi", "Aurora"] } }), "vez de Davi");
    assert.equal(app._whoOf({ cal: "calendar.casa", summary: "Dentista", start: new Date(), kind: null }), "");
    const e = { cal: "calendar.casa", uid: "fora", summary: "Regar", kind: { kind: "rotina", who: "", after: { n: 3, unit: "dias" } } };
    const row = { cal: "calendar.casa", uid: "outro", summary: "Regar", who: "Davi", reveza: ["Davi", "Aurora"], after: { n: 3, unit: "dias" }, description: "" };
    app._ix = () => ({ routines: [row] });
    assert.equal(app._itsRow(e), row, "a linha se acha pelo nome, com o Quem faz vazio do evento");
  });
});
