// tests/ui, no app inteiro, com a MockApi da prévia: o cartão Quem abre este app nas Opções (logo antes do Atalho no celular), o que a tela diz de
// um app que a pessoa não abre, e /evento/<id> (o Procurar do CorrerIA), que abre a ficha.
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
const { text } = await import("../_lit.mjs");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
await import("../../frontend/src/core/cronologia-app.js");
const { parseKind } = await import("../../rootfs/app/services/kinds.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

async function open() {
  const app = new defs["cronologia-app"]();
  Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 200 && !(app._ready && app._home); i++) await waits(10);
  assert.ok(app._ready && app._home, app._bootError || "o CronologIA abriu");
  const notices = [];
  app._showToast = (t) => notices.push(t);
  return { app, avisos: notices };
}

describe("Quem abre este módulo, nas Opções", () => {
  it("o cartão vem logo antes do Atalho no celular", async () => {
    const { app } = await open();
    app._path = "/config/opcoes";
    app._shortcut = "/app/a1b2c3d4_cronologia";
    app.render();
    for (let i = 0; i < 50 && !app._access; i++) await waits(10);
    const t = text(app.render());
    const [who, shortcut] = ["Quem abre este módulo", "Atalho no celular"].map((x) => t.indexOf(x));
    assert.ok(who > 0 && shortcut > who, `${who} ${shortcut}`);
    assert.ok(t.slice(who, shortcut).includes("Todos da casa"));
    assert.deepEqual((await app._accessCall({ todos: false, quem: ["u-beto"] })).logins.map((u) => u.pode), [true, true, false]);
  });
});

describe("um app que a pessoa não abre", () => {
  it("as Integrações dizem por que nada aparece, e o Agora não mostra nada de lá", async () => {
    const { app } = await open();
    app._prefs = { ...app._prefs, app: { ...app._prefs.app, gerencia_on: true, odisseia_on: true, memoria_on: true } };
    app._home = { ...app._home, gerencia: { ligado: false, fechado: true, contas: [], categorias: [], erro: null }, odisseia: { ligado: true, encontrado: true, fechado: true, painel: null, saem: [] } };
    app._memo = { ligado: true, encontrado: true, fechado: true, erro: null, trechos: [] };
    const says = (view) => text(view).replace(/\s+/g, " ");
    assert.match(says(app._renderGerenciaPanel()), /O GerencIA não está liberado para você As contas de lá só aparecem para quem abre o GerencIA\./);
    assert.match(says(app._renderOdisseiaPanel()), /O OdisseIA não está liberado para você O que sai só aparece para quem abre o OdisseIA\./);
    assert.match(says(app._renderMemorySettings()), /O MemorIA não está liberado para você As folhas só aparecem para quem abre o MemorIA\./);
    assert.match(says(app._renderCleanerOptions()), /Pôr o pagamento no GerencIA Só para quem abre o GerencIA\.|Dia da diarista/);
    assert.equal(app._renderGerenciaNotices(), nothing);
    assert.equal(app._memoAnswers(), false);
    assert.equal(app._memoHas(), false);
  });
});

describe("/evento/<id>", () => {
  /** O primeiro compromisso da casa de mentira que passa em vale. */
  const one = async (app, isValid) => {
    for (const cal of app._cals()) {
      const { events } = await app.api.listEvents(cal.id, new Date(Date.now() - 3 * 864e5).toISOString(), new Date(Date.now() + 20 * 864e5).toISOString());
      const e = events.find(isValid);
      if (e) return `${cal.id}|${e.uid || e.summary}|${e.recurrence_id || e.start}`;
    }
    return "";
  };

  it("o compromisso, a rotina, o remédio e a manutenção abrem a ficha de cada um, com os dados já lidos ou não", async () => {
    const { app } = await open();
    for (const kind of ["", "rotina", "remedio", "manutencao"]) {
      const id = await one(app, (e) => (parseKind(e.description) || { kind: "" }).kind === kind);
      assert.ok(id, kind || "compromisso");
      const openItems = [];
      app._openEvent = (e) => openItems.push(e.key);
      const isReady = app._ready;
      app._ready = false;
      app._eventAsks(id);
      app._newStep();
      assert.equal(app._eventoQuer, id, "espera os dados");
      app._ready = isReady;
      app._newStep();
      assert.equal(app._eventoQuer, "");
      for (let i = 0; i < 100 && !openItems.length; i++) await waits(10);
      assert.deepEqual(openItems, [id]);
    }
    delete app._openEvent;
  });

  it("o que não está mais na agenda, um calendário que saiu e um pedido que falha: o aviso", async () => {
    const { app, avisos: notices } = await open();
    const cal = app._cals()[0].id;
    await app._eventOpens(`${cal}|nao-existe|2026-12-30`);
    await app._eventOpens("calendar.que_saiu|u1|2026-12-30");
    app.api.listEvents = async () => {
      throw new Error("sem resposta");
    };
    await app._eventOpens(`${cal}|u1|2026-12-30`);
    assert.deepEqual(notices, ["Este compromisso não existe mais.", "Este compromisso não existe mais.", "Não consegui abrir o compromisso. Tente de novo."]);
  });
});
