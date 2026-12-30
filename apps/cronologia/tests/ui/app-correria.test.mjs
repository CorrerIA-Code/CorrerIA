// tests/ui: o app dentro do CorrerIA (?painel=1&conversa=1), com a MockApi da prévia: o que a página em volta manda (a
// Conversa aberta, o quadro, os blocos, a resposta do Pedir algo) e o que o app conta para ela (pronto, conversa, sair,
// pedir), só com a página de cima e da mesma origem. O Pedir algo: o texto vai para a Conversa do CorrerIA sem abri-la, a
// resposta aparece embaixo, com Sim e Não quando a IA espera o sim, Abrir na Conversa e o X; a resposta sem o Sim some em
// 40 s. O Ctrl + Espaço, ali dentro, abre e fecha a Conversa de lá.
import { registerHooks } from "node:module";
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "../_source.mjs";

registerHooks({ load: (url, ctx, next) => (url.endsWith(".woff2") ? { format: "module", source: `export default ${JSON.stringify(url)};`, shortCircuit: true } : next(url, ctx)) });
globalThis.__APP_VERSION__ = "0.0.0";
const defs = {};
globalThis.customElements = { define: (n, c) => (defs[n] = c), get: (n) => defs[n] };
globalThis.location = new URL("http://localhost:8099/?painel=1&conversa=1");
const kept = {};
globalThis.localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => (kept[k] = String(v)), removeItem: (k) => delete kept[k] };
const { installDom } = await import("../_dom.mjs");
installDom();
for (const [name, fn] of Object.entries({ pushState: (s) => (history.state = s), replaceState: (s) => (history.state = s), back() {}, forward() {}, go() {} }))
  if (typeof history[name] !== "function") history[name] = fn;
// a página em volta (o CorrerIA): o que o app manda para ela
const spokenList = [];
const correria = { postMessage: (m, origin) => spokenList.push([m, origin]) };
window.parent = correria;
const { render, text, controls } = await import("../_lit.mjs");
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
  spokenList.length = 0;
  return app;
}
/** Uma mensagem da página em volta (de cima e da mesma origem, salvo o que vier em `de`). */
const send = (app, data, src = {}) => app._onParentMsg({ origin: location.origin, source: correria, data, ...src });
const last = () => spokenList.at(-1)[0];

describe("inside the CorrerIA: what the page around says and what the app tells it", () => {
  it("the Conversa of the CorrerIA open or closed, with something new: the button shows it; another origin or page is not heard", async () => {
    const app = await open();
    send(app, { conversa: { aberta: true, novidade: true, pedir: true } });
    assert.deepEqual([app._conv.aberta, app._conv.novidade, app._conv.pedir], [true, true, true]);
    const before = app._conv;
    send(app, { conversa: { aberta: true, novidade: true, pedir: true } });
    assert.equal(app._conv, before, "the same: nothing to draw again");
    send(app, { conversa: { aberta: false } }, { origin: "http://outro:8099" });
    send(app, { conversa: { aberta: false } }, { source: {} });
    send(app, { conversa: "sim" });
    send(app, null);
    assert.equal(app._conv.aberta, true, "only the page on top, of the same origin, with an object");
    const conv = controls(app.render()).find((c) => c.aria === "Conversar");
    assert.ok(conv, "the Conversar of the CorrerIA at the top");
    assert.match(conv.attrs, /aria-pressed="true"/);
    assert.match(conv.attrs, /is-new/);
    conv.on.click();
    assert.deepEqual(last(), { painel: "conversa" });
    assert.equal(spokenList.at(-1)[1], location.origin, "only to this origin");
    controls(app.render()).find((c) => c.aria === "Sair da tela cheia").on.click();
    assert.deepEqual(last(), { painel: "sair" });
    // A Conversa fixada lá (o alfinete) chega como fixa; mudar só ela também desenha de novo
    assert.equal(app._conv.fixa, false);
    send(app, { conversa: { aberta: true, novidade: true, pedir: true, fixa: true } });
    assert.notEqual(app._conv, before);
    assert.equal(app._conv.fixa, true);
  });

  it("com a IA do CorrerIA desligada, sem o Conversar; o Sair fica, e um CorrerIA de antes, que não diz, continua com ele", async () => {
    const app = await open();
    const names = () => controls(app.render()).filter((c) => /full-btn/.test(c.attrs)).map((c) => c.aria);
    send(app, { conversa: { aberta: false, conversar: false } });
    assert.equal(names().includes("Conversar"), false);
    assert.ok(names().includes("Sair da tela cheia"));
    send(app, { conversa: { aberta: false, conversar: true } });
    assert.ok(names().includes("Conversar"), "ligada de novo, volta");
    send(app, { conversa: { aberta: true } });
    assert.ok(names().includes("Conversar"));
  });

  it("1.221.0: quantas mensagens da Conversa a pessoa não leu, no botão Conversar; zero, sem número; um CorrerIA de antes, o ponto", async () => {
    const app = await open();
    const conv = () => controls(app.render()).find((c) => /full-btn conv/.test(c.attrs));
    send(app, { conversa: { aberta: false, novidade: true, novas: 3 } });
    assert.equal(app._conv.novas, 3);
    assert.equal(conv().aria, "Conversar: 3 mensagens não lidas");
    assert.match(render(app.render()).html, /<span class="top-lbl">Conversar<\/span><span class="side-badge" aria-hidden="true">3<\/span>/, "com o desenho do número do Agora");
    assert.doesNotMatch(conv().attrs, /is-new/, "com o número, sem o ponto");
    // só o número mudou: desenha de novo; o mesmo, não
    const before = app._conv;
    send(app, { conversa: { aberta: false, novidade: true, novas: 3 } });
    assert.equal(app._conv, before);
    send(app, { conversa: { aberta: false, novidade: true, novas: 1 } });
    assert.notEqual(app._conv, before);
    assert.equal(conv().aria, "Conversar: 1 mensagem não lida");
    send(app, { conversa: { aberta: false, novidade: true, novas: 120 } });
    assert.match(render(app.render()).html, /class="side-badge" aria-hidden="true">99\+</);
    for (const newList of [0, -2, "x", undefined]) {
      send(app, { conversa: { aberta: false, novidade: false, novas: newList } });
      assert.deepEqual([app._conv.novas, conv().aria], [0, "Conversar"], `novas ${newList}`);
      assert.doesNotMatch(conv().attrs, /is-new/);
    }
    // um CorrerIA de antes da 1.158.0: só a novidade
    send(app, { conversa: { aberta: false, novidade: true } });
    assert.match(conv().attrs, /class="full-btn conv\s+is-new"/);
    const css = readFileSync(new URL("../../frontend/src/screens/now/wall-panel.js", import.meta.url), "utf8").replace(/\s+/g, " ");
    assert.equal((css.match(/\.full-btn\.conv > \.side-badge \{ position: absolute; top: -6px; right: -6px;/g) || []).length, 3, "sem o nome no botão, no canto dele");
  });

  it("1.152.0: o Adicionar do CorrerIA no alto, depois do Sair, só quando ele diz que há o que criar; o toque manda o lugar dele", async () => {
    const app = await open();
    send(app, { conversa: { aberta: false } });
    const ofTop = () => controls(app.render()).find((c) => c.aria === "Adicionar" && /full-btn/.test(c.attrs));
    assert.equal(ofTop(), undefined, "sem o adicionar: sem o botão");
    send(app, { conversa: { aberta: false, adicionar: true } });
    assert.equal(app._conv.adicionar, true);
    const bts = controls(app.render()).filter((c) => /full-btn/.test(c.attrs)).map((c) => c.aria);
    assert.ok(bts.indexOf("Adicionar") > bts.indexOf("Sair da tela cheia"), `depois do Sair (${bts})`);
    const add = ofTop();
    assert.match(add.attrs, /class="full-btn add"/);
    add.on.click({ currentTarget: { getBoundingClientRect: () => ({ left: 900.4, top: 12, width: 130.6, height: 44 }) } });
    assert.deepEqual(last(), { painel: "adicionar", x: 900, y: 12, w: 131, h: 44 });
    assert.equal(spokenList.at(-1)[1], location.origin);
  });

  it("1.193.0: o YouTube do CorrerIA 1.120.0 entre as Anotações e o Conversar; o toque manda youtube; aberto, ocupa o lugar da Conversa", async () => {
    const app = await open();
    app._fullOn = () => true;
    app._app_ = undefined;
    send(app, { conversa: { aberta: false } });
    const yt = () => controls(app.render()).find((c) => c.aria === "YouTube");
    assert.equal(yt(), undefined, "sem o youtube do CorrerIA: sem o botão");
    send(app, { conversa: { aberta: false, youtube: true } });
    assert.equal(app._conv.youtube, true);
    const bts = controls(app.render()).filter((c) => /full-btn/.test(c.attrs)).map((c) => c.aria);
    assert.ok(bts.indexOf("YouTube") >= 0 && bts.indexOf("YouTube") < bts.indexOf("Conversar"), `antes do Conversar (${bts})`);
    if (bts.includes("Anotações")) assert.ok(bts.indexOf("Anotações") < bts.indexOf("YouTube"), "depois das Anotações");
    assert.match(yt().attrs, /aria-pressed="false"/);
    yt().on.click();
    assert.deepEqual(last(), { painel: "youtube" });
    assert.equal(spokenList.at(-1)[1], location.origin);
    // aberto lá: o botão marcado e o lugar da Conversa no painel (o YouTube ocupa o lugar dela)
    const before = app._conv;
    send(app, { conversa: { aberta: false, youtube: true, youtube_aberto: true } });
    assert.notEqual(app._conv, before, "só o youtube_aberto mudou: desenha de novo");
    assert.match(yt().attrs, /aria-pressed="true"/);
    // A classe do YouTube, aberto cheio na cor do app como as Anotações (o .memo-btn.on) e o Conversar
    assert.match(yt().attrs, /class="full-btn yt-btn on"/);
    const css = readFileSync(new URL("../../frontend/src/screens/now/wall-panel.js", import.meta.url), "utf8").replace(/\s+/g, " ");
    const ruleDef = (sel) => (css.match(new RegExp(`\\.wall-panel > \\.brand-head \\.full-btn${sel} \\{([^}]*)\\}`, "g")) || []).map((r) => r.replace(/^[^{]*\{|\}$/g, "").trim());
    assert.deepEqual(ruleDef("\\.yt-btn\\.on"), ruleDef("\\.memo-btn\\.on"), "aberto: o mesmo cheio das Anotações");
    assert.deepEqual(ruleDef("\\.yt-btn"), ruleDef("\\.memo-btn"), "fechado: o mesmo claro das Anotações");
    assert.match(ruleDef("\\.yt-btn\\.on")[0], /background: var\(--rv-accent\); color: var\(--rv-on-accent\);/);
    assert.match(render(app.render()).html, /id="place-conversation"/);
    send(app, { conversa: { aberta: false, youtube: true, youtube_aberto: false } });
    assert.doesNotMatch(render(app.render()).html, /id="place-conversation"/);
  });

  it("o Spotify do CorrerIA entre o YouTube e o Conversar; o toque manda spotify; aberto, ocupa o lugar da Conversa", async () => {
    const app = await open();
    const source = readFileSync(new URL("../../frontend/src/core/cronologia-app.js", import.meta.url), "utf8");
    assert.match(source, /_tellParent\("pronto", \{[^}]*spotify: true/, "o pronto diz que o painel desenha o botão");
    app._fullOn = () => true;
    send(app, { conversa: { aberta: false, youtube: true } });
    const button = () => controls(app.render()).find((c) => c.aria === "Spotify");
    assert.equal(button(), undefined, "desligado lá, ou um CorrerIA de antes: sem o botão");
    send(app, { conversa: { aberta: false, youtube: true, spotify: true } });
    const names = controls(app.render()).filter((c) => /full-btn/.test(c.attrs)).map((c) => c.aria);
    assert.ok(names.indexOf("YouTube") < names.indexOf("Spotify") && names.indexOf("Spotify") < names.indexOf("Conversar"), String(names));
    assert.match(button().attrs, /aria-pressed="false"/);
    button().on.click();
    assert.deepEqual(last(), { painel: "spotify" });
    const before = app._conv;
    send(app, { conversa: { aberta: false, youtube: true, spotify: true, spotify_aberto: true } });
    assert.notEqual(app._conv, before, "só o spotify_aberto mudou: desenha de novo");
    assert.match(button().attrs, /class="full-btn spotify-btn on"/);
    assert.match(render(app.render()).html, /id="place-conversation"/);
    const notes = controls(app.render()).find((c) => c.aria === "Anotações");
    if (notes) {
      notes.on.click();
      assert.deepEqual(last(), { painel: "spotify" }, "as Anotações recolhem o Spotify, como fecham a Conversa");
    }
  });

  it("a rádio do CorrerIA depois do Spotify; o toque manda radio; aberta, ocupa o lugar da Conversa", async () => {
    const app = await open();
    const source = readFileSync(new URL("../../frontend/src/core/cronologia-app.js", import.meta.url), "utf8");
    assert.match(source, /_tellParent\("pronto", \{[^}]*radio: true/, "o pronto diz que o painel desenha o botão");
    app._fullOn = () => true;
    send(app, { conversa: { aberta: false, spotify: true } });
    const button = () => controls(app.render()).find((c) => c.aria === "Rádio");
    assert.equal(button(), undefined, "desligada lá, ou um CorrerIA de antes: sem o botão");
    send(app, { conversa: { aberta: false, spotify: true, radio: true } });
    const names = controls(app.render()).filter((c) => /full-btn/.test(c.attrs)).map((c) => c.aria);
    assert.ok(names.indexOf("Spotify") < names.indexOf("Rádio") && names.indexOf("Rádio") < names.indexOf("Conversar"), String(names));
    button().on.click();
    assert.deepEqual(last(), { painel: "radio" });
    const before = app._conv;
    send(app, { conversa: { aberta: false, spotify: true, radio: true, radio_aberto: true } });
    assert.notEqual(app._conv, before, "só o radio_aberto mudou: desenha de novo");
    assert.match(button().attrs, /aria-pressed="true"/);
    assert.match(render(app.render()).html, /id="place-conversation"/);
  });

  it("1.252.0: a Visita em casa do CorrerIA 1.181.0: o botão antes do Conversar; com visita, o painel e o Procurar ficam sem os remédios e as contas", async () => {
    const app = await open();
    app._fullOn = () => true;
    send(app, { conversa: { aberta: false, youtube: true } });
    const bt = () => controls(app.render()).find((c) => /visit-btn/.test(c.attrs));
    assert.equal(bt(), undefined, "a opção desligada lá, ou um CorrerIA de antes: sem o botão");
    assert.equal(app._withVisit(), false);
    send(app, { conversa: { aberta: false, youtube: true, visita: false } });
    const bts = controls(app.render()).filter((c) => /full-btn/.test(c.attrs)).map((c) => c.aria);
    const v = bts.indexOf("Visita em casa: esconder o dinheiro, os remédios e as contas");
    assert.ok(bts.indexOf("YouTube") < v && v < bts.indexOf("Conversar"), `entre o YouTube e o Conversar (${bts})`);
    assert.match(bt().attrs, /aria-pressed="false"/);
    bt().on.click();
    assert.deepEqual(last(), { painel: "visita" });
    // o painel de sempre
    const ix = app._ix();
    app._billsList = () => [{ id: 7, title: "Conta de luz", due: "2026-01-05", value: 120, paid: false, plan: null, overdue: true }];
    const medicine = { kind: "remedio", key: "calendar.casa|r9|x", cal: "calendar.casa", uid: "r9", summary: "Remédio X", dose: "1 comprimido", who: "Davi", next: "2026-01-05", time: "08:00", late: true };
    const routine = { key: "calendar.casa|t9|x", cal: "calendar.casa", uid: "t9", summary: "Arrumar a cama", late: 1 };
    app._ix = () => ({ ...ix, meds: [{ ...medicine, start: "2026-01-05T08:00:00", state: "atrasado" }], routines: [routine], catalog: [medicine, { ...routine, kind: "rotina" }], gerencia: { contas: [{ id: 7, descricao: "Conta de luz", vencimento: "2026-01-05", valor: 120, atrasada: true }] } });
    const planData = () => app._planPanel([]);
    const everything = (p) => [...p.current, ...p.next, ...p.later, ...p.late, ...Object.values(p.groups).flat()];
    assert.deepEqual([everything(planData()).filter((x) => x.kind !== "tarefa").map((x) => x.kind), planData().contas.length], [["remedio", "rotina"], 1]);
    const finds = (q) => ((app._pnBusca = q), text(app._pnFound(new Date(app._now))));
    assert.match(finds("remédio x"), /Remédios.*Remédio X/s);
    assert.match(finds("conta de"), /Contas.*Conta de luz/s);
    // chegou a visita
    send(app, { conversa: { aberta: false, youtube: true, visita: true } });
    assert.equal(app._withVisit(), true);
    assert.match(bt().attrs, /class="full-btn visit-btn on"/);
    assert.equal(bt().aria, "Visita em casa: mostrar tudo de novo");
    const p = planData();
    assert.deepEqual([everything(p).filter((x) => x.kind === "remedio"), p.contas], [[], []]);
    assert.ok(everything(p).some((x) => x.kind === "rotina"), "as rotinas ficam");
    for (const q of ["remédio x", "conta de"]) assert.doesNotMatch(finds(q), /Remédio X|Remédios|Conta de luz|Contas/, q);
    assert.match(finds("arrumar"), /Arrumar a cama/);
    app._pnBusca = "";
    // foi embora
    send(app, { conversa: { aberta: false, youtube: true, visita: false } });
    assert.ok(planData().contas.length);
  });

  it("the quadro and the blocos of the CorrerIA; its own message (with painel) is not read as blocos", async () => {
    const app = await open();
    send(app, { quadro: { titulo: "Clima da casa", linhas: [{ nome: "Sala", valor: "24 °C" }], n: 1, de: 2 } });
    assert.equal(app._board.titulo, "Clima da casa");
    send(app, { quadro: null });
    assert.equal(app._board, null);
    send(app, { painel: "pronto", blocos: 9 });
    assert.equal(app._blocos, undefined);
    send(app, { blocos: null });
    assert.equal(app._blocos, null, "null: the panel of always");
  });

  it("Pedir algo: the text goes to the Conversa of the CorrerIA; the answer with Sim and Não; Abrir na Conversa; the X", async () => {
    const app = await open();
    send(app, { conversa: { aberta: false, pedir: true } });
    let v = render(app.render()).html;
    assert.match(v, /placeholder="Pedir algo…"/);
    const form = () => controls(app.render()).find((c) => c.on.submit && /wall-ask/.test(c.attrs));
    const field = { value: "  Ligar as luzes da sala  " };
    form().on.submit({ preventDefault() {}, currentTarget: { querySelector: () => field } });
    assert.deepEqual(last(), { painel: "pedir", texto: "Ligar as luzes da sala" });
    assert.equal(field.value, "", "the line is clear for the next one");
    assert.match(text(app.render()), /Pensando…/);
    form().on.submit({ preventDefault() {}, currentTarget: { querySelector: () => ({ value: "outra" }) } });
    assert.equal(spokenList.length, 1, "while thinking, nothing else goes");
    send(app, { pedido: { resposta: "Ligo as 3 luzes da sala?", confirmar: true } });
    assert.match(text(app.render()), /Ligo as 3 luzes da sala\?/);
    controls(app.render()).find((c) => c.text === "Sim").on.click();
    assert.deepEqual(last(), { painel: "pedir", texto: "Sim" });
    send(app, { pedido: { resposta: "Quer mesmo?", confirmar: true } });
    controls(app.render()).find((c) => c.text === "Não").on.click();
    assert.deepEqual(last(), { painel: "pedir", texto: "Não" });
    send(app, { pedido: { erro: "A IA do CorrerIA não respondeu" } });
    assert.match(text(app.render()), /A IA do CorrerIA não respondeu/);
    controls(app.render()).find((c) => c.text === "Abrir na Conversa").on.click();
    assert.equal(app._request, null);
    assert.deepEqual(last(), { painel: "conversa" });
    send(app, { pedido: { resposta: "Feito." } });
    controls(app.render()).find((c) => c.aria === "Fechar a resposta").on.click();
    assert.equal(app._request, null);
    form().on.submit({ preventDefault() {}, currentTarget: { querySelector: () => ({ value: "   " }) } });
    assert.equal(app._request, null, "nothing written: nothing goes");
  });

  it("an answer without the Sim goes away in 40 s; one waiting for the Sim stays", async () => {
    const app = await open();
    mock.timers.enable({ apis: ["setTimeout"] });
    try {
      app._setRequest({ resposta: "Feito." });
      mock.timers.tick(39999);
      assert.ok(app._request);
      mock.timers.tick(1);
      assert.equal(app._request, null);
      app._setRequest({ resposta: "Ligo?", confirmar: true });
      mock.timers.tick(60000);
      assert.ok(app._request, "waits for the yes");
    } finally {
      mock.timers.reset();
    }
  });

  it("Ctrl + Espaço inside the CorrerIA asks it to open or close its Conversa; nothing around: nothing breaks", async () => {
    const app = await open();
    let hasStopped = 0;
    app._onKey({ ctrlKey: true, code: "Space", key: " ", preventDefault: () => hasStopped++ });
    assert.deepEqual(last(), { painel: "conversa" });
    assert.equal(hasStopped, 1);
    window.parent = {};
    try {
      app._tellParent("sair");
    } finally {
      window.parent = correria;
    }
  });
});
