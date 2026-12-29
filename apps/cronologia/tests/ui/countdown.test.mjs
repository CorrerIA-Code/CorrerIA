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
const guardado = {};
globalThis.localStorage = { getItem: (k) => (k in guardado ? guardado[k] : null), setItem: (k, v) => (guardado[k] = String(v)), removeItem: (k) => delete guardado[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [nome, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[nome] !== "function") history[nome] = fn;
const { click, controls, fire, text: comNbsp } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { toEvent } = await import("../../frontend/src/core/events.js");
const { nothing } = await import("../../frontend/vendor/lit-all.min.js");
const { addDays, ymd } = await import("../../frontend/src/helpers/util.js");
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const text = (t) => comNbsp(t).replaceAll("\u00a0", " ");
const CAL = "calendar.pessoal";
const dia = (n) => ymd(addDays(new Date(), n));

async function novoApp(app0 = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  Object.assign(app.api.prefs.app, { contagem_on: true, away: null, ...app0 });
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await espera(10);
  app.avisos = [];
  app._showToast = (frase, acao) => app.avisos.push([frase, acao]);
  app.poe = (summary, n, mais = {}) => {
    app.api.model.create(CAL, { summary, start: `${dia(n)}T15:00:00`, end: `${dia(n)}T17:00:00`, ...mais });
    const { uid } = app.api.model.calendars[CAL].events.at(-1);
    return toEvent(CAL, { uid, summary, start: `${dia(n)}T15:00:00-03:00`, end: `${dia(n)}T17:00:00-03:00`, ...mais });
  };
  app.chegou = async () => {
    app.api._pushHome();
    await espera(110);
  };
  /** Conta os dias pela janela, como a pessoa. */
  app.conta = async (e, nome = "") => {
    app._openSheet("event", { ev: e });
    click(app._renderContaBotao(e), app._contaDe(e) ? "Mudar a contagem" : "Contar os dias");
    if (nome) click(app._renderContarSheet(), nome);
    const n = app.avisos.length;
    click(app._renderContarSheet(), app._form.chave ? "Salvar" : "Contar os dias");
    for (let i = 0; i < 60 && app.avisos.length === n; i++) await espera(20);
    await app.chegou();
  };
  return app;
}

describe("contar os dias", () => {
  it("a chave nas Opções, desligada de início; sem ela, nada", async () => {
    const app = await novoApp({ contagem_on: null });
    const e = app.poe("Viagem para a praia", 12);
    assert.deepEqual([app._renderContaBotao(e), app._renderContagemAgora(), app._renderContagemPainel(), app._contagens()], [nothing, nothing, nothing, []]);
    const mudou = [];
    app._saveAppPrefs = (p) => mudou.push(p);
    fire(app._renderCombinarOpcoes(), "Contar os dias", "change", { target: { checked: true } });
    fire(app._renderCombinarOpcoes(), "Contar os dias", "change", { target: { checked: false } });
    assert.deepEqual(mudou, [{ contagem_on: true }, { contagem_on: null }]);
  });

  it("a janela já vem com a figura do nome; daí, o Agora e a Tela cheia dizem quanto falta", async () => {
    const app = await novoApp();
    const e = app.poe("Viagem para a praia", 12);
    assert.equal(app._renderContaBotao(app.poe("Ontem", -1)), nothing, "o que passou, não");
    app._openSheet("event", { ev: e });
    click(app._renderContaBotao(e), "Contar os dias");
    assert.equal(app._sheet, "contar");
    const marcada = () => controls(app._renderContarSheet()).filter((c) => /pick on/.test(c.attrs)).map((c) => c.text);
    assert.deepEqual(marcada(), ["Praia"]);
    click(app._renderContarSheet(), "Viagem");
    assert.deepEqual(marcada(), ["Viagem"]);
    click(app._renderContarSheet(), "Contar os dias");
    for (let i = 0; i < 60 && !app.avisos.length; i++) await espera(20);
    await app.chegou();
    assert.deepEqual([app.avisos[0][0], app._sheet], ["Faltam 12 dias", "event"]);
    assert.equal(text(app._renderContaBotao(e)), "Mudar a contagem");
    assert.match(text(app._renderContagemAgora()), /^Contando os dias .*Viagem para a praia .* 12 dias$/);
    assert.equal(text(app._renderContagemPainel()), "Faltam 12 dias Viagem para a praia");
    app._cals = () => [{ id: CAL, hidden: true }];
    assert.deepEqual(app._contagens(), [], "o calendário que a pessoa esconde não conta para ela");
  });

  it("no dia, é festa; amanhã, falta 1 dia; a mais perto primeiro", async () => {
    const app = await novoApp();
    await app.conta(app.poe("Show na praça", 1));
    await app.conta(app.poe("Festa da Ana", 0));
    const v = app._renderContagemAgora();
    assert.match(text(v), /Festa da Ana Hoje É hoje! Show na praça Amanhã.* 1 dia$/);
    assert.equal(controls(v).filter((c) => /conta-linha hoje/.test(c.attrs)).length, 1);
    assert.match(text(app._renderContagemPainel()), /^É hoje! Festa da Ana Falta 1 dia Show na praça$/);
  });

  it("Mudar a contagem troca a figura; Parar tira, e o Desfazer traz de volta com a mesma figura", async () => {
    const app = await novoApp();
    const e = app.poe("Mudança", 5);
    await app.conta(e);
    assert.equal(app._contaDe(e).figura, "especial");
    await app.conta(e, "Festa");
    assert.equal(app._contaDe(e).figura, "festa");
    click(app._renderContaBotao(e), "Mudar a contagem");
    click(app._renderContarSheet(), "Parar de contar");
    await espera(150);
    await app.chegou();
    const [frase, acao] = app.avisos.at(-1);
    assert.deepEqual([frase, acao.label, app._contaDe(e), app._sheet], ["Parou de contar", "Desfazer", null, "event"]);
    await acao.run();
    await app.chegou();
    assert.equal(app._contaDe(e).figura, "festa");
  });

  it("a quarta é recusada com as que já contam; o erro fica na janela", async () => {
    const app = await novoApp();
    const um = app.poe("Jogo 1", 1);
    await app.conta(um);
    for (const n of [2, 3]) await app.conta(app.poe(`Jogo ${n}`, n));
    await app.conta(app.poe("Jogo 4", 4));
    assert.match(app.avisos.at(-1)[0], /Até 3 contagens\. Pare uma antes: Jogo 1, Jogo 2, Jogo 3/);
    assert.equal(app._sheet, "contar");
    app._voltarAoPai();
    app.api.contagemTirar = async () => Promise.reject(new Error("x"));
    click(app._renderContaBotao(um), "Mudar a contagem");
    click(app._renderContarSheet(), "Parar de contar");
    await espera(20);
    assert.match(app.avisos.at(-1)[0], /^Não consegui parar/);
  });

  it("o toque no cartão abre o compromisso, também um longe; o que não está mais lá, avisa", async () => {
    const app = await novoApp();
    const e = app.poe("Formatura", 200);
    await app.conta(e);
    app._closeSheet();
    const abriu = [];
    app._openEvent = (x) => abriu.push(x.summary);
    await app._abreContagem(app._contagens()[0]);
    assert.deepEqual(abriu, ["Formatura"]);
    Object.assign(app._store, { ensure: () => true, query: () => [] });
    await app._abreContagem({ data: dia(200), chave: "x" });
    assert.match(app.avisos.at(-1)[0], /Não achei na agenda/);
  });

  it("na Ordem dos cartões, só com a chave", async () => {
    const app = await novoApp();
    assert.match(text(app._renderNowCardsSheet()), /Contando os dias Só com um compromisso contando/);
    const sem = await novoApp({ contagem_on: null });
    assert.doesNotMatch(text(sem._renderNowCardsSheet()), /Contando os dias/);
  });
});
