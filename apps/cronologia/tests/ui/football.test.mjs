// CronologIA: os jogos do time na agenda (a linha, a ficha, o dia que não conta como algo a fazer) e o cartão Futebol das Integrações. Times inventados.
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
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} })) if (typeof history[name] !== "function") history[name] = fn;
const { click, fire, render, text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const DAY = 86400000;

async function newApp(api = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = Object.assign(new MockApi(), api);
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await wait(10);
  app.toasts = [];
  app._showToast = (t) => app.toasts.push(t);
  return app;
}
const day = (n) => new Date(new Date().setHours(0, 0, 0, 0) + n * DAY);
const setGames = (app, ...games) => (app._home = { ...app._home, football: { on: true, time: "Time Azul", jogos: games } });
const game = (over) => ({ id: 1, quando: day(0).getTime() + 16 * 3600000, hora: true, campeonato: "Brasileirão", casa: "Time Azul", fora: "Time Verde", situacao: "vai", placar: null, ...over });
const games = (app, from = 0, to = 1) => app._events(day(from), day(to)).filter((e) => e.football);

describe("os jogos do time na agenda", () => {
  it("com hora, duas horas; adiado ou sem horário, no dia todo; o placar no nome", async () => {
    const app = await newApp();
    assert.equal(games(app).length, 0, "desligado de início");
    setGames(app, game(), game({ id: 2, hora: false, situacao: "adiado" }), game({ id: 3, quando: day(-1).getTime() + 16 * 3600000, situacao: "acabou", placar: [2, 1] }));
    const [postponed, timed] = games(app);
    assert.deepEqual([timed.summary, timed.allDay, timed.end - timed.start, postponed.allDay], ["Time Azul x Time Verde", false, 7200000, true]);
    assert.equal(games(app, -1, 0)[0].summary, "Time Azul 2 x 1 Time Verde");
    assert.match(text(app._renderRow(postponed, day(0))), /Brasileirão · Adiado/);
  });

  it("não é algo a fazer: não pinta o dia nem conta como evento de hoje", async () => {
    const app = await newApp();
    setGames(app, game({ id: 3, quando: day(-1).getTime() + 16 * 3600000, situacao: "acabou", placar: [2, 1] }));
    const past = games(app, -1, 0);
    assert.equal(app._dayState(past, day(-1), new Date()), "", "o jogo de ontem não ficou para trás");
    assert.equal(app._checkOf(past[0]), null);
  });

  it("o toque abre a ficha, só para ver", async () => {
    const app = await newApp();
    setGames(app, game({ situacao: "agora", placar: [1, 0] }));
    app._openEvent(games(app)[0]);
    assert.equal(app._sheet, "match");
    const v = app._renderMatchSheet();
    assert.match(text(v), /Time Azul 1 x 0 Time Verde .*Brasileirão .*Hoje, às 16:00 .*Jogando agora .*1 x 0 · o placar chega com alguns minutos de atraso/);
    assert.equal((render(v).html.match(/<button/g) || []).length, 1, "só o Fechar");
  });
});

describe("Integrações › Futebol", () => {
  it("os passos, a chave, o campeonato e o time", async () => {
    const app = await newApp();
    await app._loadFootball();
    const card = () => app._renderFootballPanel();
    assert.match(text(card()), /Crie a chave grátis em football-data\.org.*Salvar e testar/);
    assert.doesNotMatch(text(card()), /Mostrar os jogos na agenda/, "sem a chave, nada para ligar");
    click(card(), "Salvar e testar");
    assert.equal(app.toasts.at(-1), "Cole a chave da football-data.org.");
    await app._saveFootballKey("0123456789abcdef");
    assert.equal(app.toasts.at(-1), "Chave da football-data.org funcionando");
    assert.equal(app._app("football_on"), true, "liga com a chave");
    assert.match(text(card()), /••••cdef .*/);
    assert.match(text(card()), /Campeonato Brasileirão Campeonato Inglês Time Escolha o time Time Azul Time Verde Time Amarelo/);
    await app._pickFootballTeam("10");
    assert.equal(app.toasts.at(-1), "Os jogos do Time Azul vão para a agenda");
    assert.deepEqual(app._app("football_team"), { id: 10, nome: "Time Azul", liga: "BSA" });
    assert.match(text(card()), /2 jogos do Time Azul nos próximos 90 dias\./);
    fire(card(), "Campeonato", "change", { target: { value: "PL" } });
    await wait(20);
    assert.match(text(card()), /Escolha o time Azul Real Verde City/);
    fire(card(), "Mostrar os jogos na agenda", "change", { target: { checked: false } });
    await wait(20);
    assert.doesNotMatch(text(card()), /Campeonato/, "desligado, sem as escolhas");
    await app._saveFootballKey(null);
    assert.equal(app.toasts.at(-1), "Chave da football-data.org apagada");
  });

  it("a chave recusada, os times que não vieram e quem não administra", async () => {
    const no = async () => {
      throw new Error("A football-data.org não aceitou a chave.");
    };
    const app = await newApp({ footballKey: no });
    await app._loadFootball();
    await app._saveFootballKey("0123456789abcdef");
    assert.equal(app.toasts.at(-1), "A football-data.org não aceitou a chave.");
    app.api.football.key = "0123456789abcdef";
    app.api.footballTeams = no;
    await app._saveAppPrefs({ football_on: true });
    await app._loadFootball();
    assert.match(text(app._renderFootballPanel()), /Sem a lista dos times A football-data\.org não aceitou a chave\./);
    app._isAdmin = () => false;
    assert.match(text(app._renderFootballPanel()), /Só quem administra muda as chaves/);
    app.api.footballState = no;
    await app._loadFootball();
    assert.match(app._footballError, /Não consegui ver o Futebol/);
    app.api = {};
    await app._loadFootball();
    assert.equal(text(app._renderFootballPanel()), "", "o servidor de antes não tem");
  });
});
