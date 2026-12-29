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
const guardado = {};
globalThis.localStorage = { getItem: (k) => (k in guardado ? guardado[k] : null), setItem: (k, v) => (guardado[k] = String(v)), removeItem: (k) => delete guardado[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [nome, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[nome] !== "function") history[nome] = fn;
const { text } = await import("../_lit.mjs");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
await import("../../frontend/src/core/cronologia-app.js");
const { parseKind } = await import("../../rootfs/app/services/kinds.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));

async function abrir() {
  const app = new defs["cronologia-app"]();
  Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 200 && !(app._ready && app._home); i++) await espera(10);
  assert.ok(app._ready && app._home, app._bootError || "o CronologIA abriu");
  const avisos = [];
  app._showToast = (t) => avisos.push(t);
  return { app, avisos };
}

describe("Quem abre este módulo, nas Opções", () => {
  it("o cartão vem logo antes do Atalho no celular", async () => {
    const { app } = await abrir();
    app._path = "/config/opcoes";
    app._atalho = "/app/a1b2c3d4_cronologia";
    app.render();
    for (let i = 0; i < 50 && !app._acesso; i++) await espera(10);
    const t = text(app.render());
    const [quem, atalho] = ["Quem abre este módulo", "Atalho no celular"].map((x) => t.indexOf(x));
    assert.ok(quem > 0 && atalho > quem, `${quem} ${atalho}`);
    assert.ok(t.slice(quem, atalho).includes("Todos da casa"));
    assert.deepEqual((await app._acessoCall({ todos: false, quem: ["u-beto"] })).logins.map((u) => u.pode), [true, true, false]);
  });
});

describe("um app que a pessoa não abre", () => {
  it("as Integrações dizem por que nada aparece, e o Agora não mostra nada de lá", async () => {
    const { app } = await abrir();
    app._prefs = { ...app._prefs, app: { ...app._prefs.app, gerencia_on: true, odisseia_on: true, memoria_on: true } };
    app._home = { ...app._home, gerencia: { ligado: false, fechado: true, contas: [], categorias: [], erro: null }, odisseia: { ligado: true, encontrado: true, fechado: true, painel: null, saem: [] } };
    app._memo = { ligado: true, encontrado: true, fechado: true, erro: null, trechos: [] };
    const diz = (view) => text(view).replace(/\s+/g, " ");
    assert.match(diz(app._renderGerenciaPanel()), /O GerencIA não está liberado para você As contas de lá só aparecem para quem abre o GerencIA\./);
    assert.match(diz(app._renderOdisseiaPanel()), /O OdisseIA não está liberado para você O que sai só aparece para quem abre o OdisseIA\./);
    assert.match(diz(app._renderMemoriaSettings()), /O MemorIA não está liberado para você As folhas só aparecem para quem abre o MemorIA\./);
    assert.match(diz(app._renderDiaristaOpcoes()), /Pôr o pagamento no GerencIA Só para quem abre o GerencIA\.|Dia da diarista/);
    assert.equal(app._renderGerenciaAvisos(), nothing);
    assert.equal(app._memoResponde(), false);
    assert.equal(app._memoTem(), false);
  });
});

describe("/evento/<id>", () => {
  /** O primeiro evento da casa de mentira que passa em vale. */
  const um = async (app, vale) => {
    for (const cal of app._cals()) {
      const { events } = await app.api.listEvents(cal.id, new Date(Date.now() - 3 * 864e5).toISOString(), new Date(Date.now() + 20 * 864e5).toISOString());
      const e = events.find(vale);
      if (e) return `${cal.id}|${e.uid || e.summary}|${e.recurrence_id || e.start}`;
    }
    return "";
  };

  it("o compromisso, a rotina, o remédio e a manutenção abrem a ficha de cada um, com os dados já lidos ou não", async () => {
    const { app } = await abrir();
    for (const tipo of ["", "rotina", "remedio", "manutencao"]) {
      const id = await um(app, (e) => (parseKind(e.description) || { kind: "" }).kind === tipo);
      assert.ok(id, tipo || "compromisso");
      const abertos = [];
      app._openEvent = (e) => abertos.push(e.key);
      const pronto = app._ready;
      app._ready = false;
      app._eventoPede(id);
      app._novoPasso();
      assert.equal(app._eventoQuer, id, "espera os dados");
      app._ready = pronto;
      app._novoPasso();
      assert.equal(app._eventoQuer, "");
      for (let i = 0; i < 100 && !abertos.length; i++) await espera(10);
      assert.deepEqual(abertos, [id]);
    }
    delete app._openEvent;
  });

  it("o que não está mais na agenda, um calendário que saiu e um pedido que falha: o aviso", async () => {
    const { app, avisos } = await abrir();
    const cal = app._cals()[0].id;
    await app._eventoAbre(`${cal}|nao-existe|2026-12-30`);
    await app._eventoAbre("calendar.que_saiu|u1|2026-12-30");
    app.api.listEvents = async () => {
      throw new Error("sem resposta");
    };
    await app._eventoAbre(`${cal}|u1|2026-12-30`);
    assert.deepEqual(avisos, ["Este evento não existe mais.", "Este evento não existe mais.", "Não consegui abrir o evento. Tente de novo."]);
  });
});
