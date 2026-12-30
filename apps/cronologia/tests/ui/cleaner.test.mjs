// CronologIA: o dia da diarista na tela: o cartão do Agora (a visita e a guia do eSocial) e as opções. Tudo inventado (a prévia).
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
const { click, fire, text } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const { slipWhen } = await import("../../frontend/src/screens/now/cleaner-ui.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const PHONE_NUM = "5551999991234";

async function newApp(cleaner, api = {}) {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = Object.assign(new MockApi(), api);
  if (cleaner) app.api.prefs.app.diarista = cleaner;
  await app._start();
  for (let i = 0; i < 100 && !(app._ready && app._home); i++) await waits(10);
  app.avisos = [];
  app._showToast = (sentence, undo) => app.avisos.push([sentence, undo]);
  return app;
}
const IS_ENABLED = { on: true, palavra: "Diarista", fone: PHONE_NUM, avisar: false, conta: false, valor: 0 };

describe("o cartão do Agora", () => {
  it("desligado não aparece, nem na Ordem dos cartões", async () => {
    const app = await newApp();
    assert.equal(text(app._renderCleaner()), "");
    assert.doesNotMatch(text(app._renderNowCardsSheet()), /Dia da diarista/);
    const b = await newApp(IS_ENABLED);
    assert.match(text(b._renderNowCardsSheet()), /Dia da diarista/);
    b._home = { ...b._home, diarista: { tem: true } };
    assert.match(text(b._renderNowCardsSheet()), /Dia da diarista Só na véspera e no dia/);
  });

  it("a visita: os cômodos, o que falta, o WhatsApp e o copiar", async () => {
    const app = await newApp(IS_ENABLED);
    assert.match(text(app._renderCleaner()), /^Diarista amanhã às 08:00 Banheiro Limpar o box · Lavar o piso Cozinha Limpar o forno Falta comprar Água sanitária · Esponja Mandar no WhatsApp Copiar mensagem Guia do eSocial vence amanhã É a guia de 11\/2026/);
    const copied = [];
    app._copyTextOf = (...a) => copied.push(a);
    click(app._renderCleaner(), "Copiar mensagem");
    assert.equal(copied[0][1], "Mensagem copiada");
    assert.match(copied[0][0], /^Oi! Tudo certo para amanhã, às 08:00\?/);
    app._home = { ...app._home, diarista: { tem: false, visita: { ...app._home.diarista.visita, comodos: [], falta: [] } } };
    assert.match(text(app._renderCleaner()), /Nenhum cômodo atrasado\. Mandar no WhatsApp/);
    assert.doesNotMatch(text(app._renderCleaner()), /Falta comprar|eSocial/);
  });

  it("a guia: Já paguei, com o Desfazer; sem a visita, sozinha; a frase do vencimento", async () => {
    const app = await newApp(IS_ENABLED);
    const requests = [];
    app.api.slipPaid = async (...a) => (requests.push(a), a[1] ? null : Promise.reject(new Error("Sem resposta.")));
    const { guia: guide } = app._home.diarista;
    app._home = { ...app._home, diarista: { tem: true, guia: { ...guide, dias: -2 } } };
    assert.match(text(app._renderCleaner()), /^Guia do eSocial venceu /);
    assert.match(text(app._renderCleaner()), /Abrir o eSocial/);
    app._home = { ...app._home, pages: { ...app._home.pages, esocial: "" } };
    assert.match(text(app._renderCleaner()), /procure por eSocial doméstico no site gov\.br\. Já paguei/, "a página saiu do ar: sem o botão, a frase diz onde");
    click(app._renderCleaner(), "Já paguei");
    await waits(5);
    assert.equal(app.avisos[0][0], "Guia do eSocial: paga");
    await app.avisos[0][1].run();
    assert.deepEqual(requests, [["2026-11", true], ["2026-11", false]]);
    assert.equal(app.avisos[1][0], "Sem resposta.");
    assert.deepEqual([0, 1, 4, -1].map((days) => slipWhen({ vence: "2026-12-18", dias: days })), ["vence hoje", "vence amanhã", "vence sexta, 18/12", "venceu sexta, 18/12"]);
  });

  it("não marcou: diz o erro e não diz que pagou", async () => {
    const app = await newApp(IS_ENABLED);
    app.api.slipPaid = async () => Promise.reject(new Error("Sem resposta."));
    await app._paidGuide("2026-11");
    assert.deepEqual(app.avisos.map((a) => a[0]), ["Sem resposta."]);
  });
});

describe("Opções › Dia da diarista", () => {
  const field = (value) => ({ target: { value } });
  it("desligado, só a chave; ligado, os campos", async () => {
    const app = await newApp();
    const hasSaved = [];
    app._saveAppPrefs = (p) => hasSaved.push(p.diarista);
    assert.doesNotMatch(text(app._renderCleanerOptions()), /Nome na agenda/);
    fire(app._renderCleanerOptions(), "Preparar a mensagem", "change", { target: { checked: true } });
    assert.deepEqual(hasSaved[0], { ...IS_ENABLED, fone: "" });
  });

  it("o nome, o telefone e o valor", async () => {
    const app = await newApp({ ...IS_ENABLED, conta: true, valor: 180.5 });
    const hasSaved = [];
    app._saveAppPrefs = (p) => hasSaved.push(p.diarista);
    const screen = () => app._renderCleanerOptions();
    assert.match(text(screen()), /Nome na agenda.*WhatsApp da diarista.*Avisar na véspera.*Pôr o pagamento no GerencIA.*Valor do dia/);
    fire(screen(), "Nome na agenda", "change", field("  "));
    fire(screen(), "Nome na agenda", "change", field("Faxina"));
    assert.deepEqual(hasSaved.splice(0).map((x) => x.palavra), ["Diarista", "Faxina"]);
    const other = field("51 98888-1234");
    fire(screen(), "WhatsApp da diarista", "change", other);
    assert.equal(other.target.value, "(51) 98888-1234");
    fire(screen(), "WhatsApp da diarista", "change", field("(51) 99999-1234")); // o de antes
    fire(screen(), "WhatsApp da diarista", "change", field("1234"));
    assert.match(app.avisos[0][0], /telefone com o DDD/);
    fire(screen(), "WhatsApp da diarista", "change", field(""));
    assert.deepEqual(hasSaved.splice(0).map((x) => x.fone), ["5551988881234", ""]);
    fire(screen(), "Valor do dia", "change", field("200"));
    fire(screen(), "Valor do dia", "change", field(""));
    assert.deepEqual(hasSaved.map((x) => x.valor), [200, 0]);
  });

  it("o dia da guia: o da tabela em cinza, o da pessoa, e o que não é um dia", async () => {
    const app = await newApp(IS_ENABLED);
    const hasSaved = [];
    app._saveAppPrefs = (p) => hasSaved.push(p.diarista.dia);
    const change = (value) => fire(app._renderCleanerOptions(), "Vencimento da guia do eSocial", "change", field(value));
    assert.match(text(app._renderCleanerOptions()), /Vencimento da guia do eSocial Sem um dia aqui, vale o da lei\./);
    change("7");
    change("");
    change("31");
    assert.deepEqual(hasSaved, [7]);
    assert.match(app.avisos[0][0], /de 1 a 28/);
  });

  it("sem o GerencIA e sem o EconomIA: o que ligar antes", async () => {
    const app = await newApp(IS_ENABLED, { semEconomia: true });
    app._home = { ...app._home, gerencia: { ligado: false } };
    assert.match(text(app._renderCleanerOptions()), /Ligue antes o GerencIA em Integrações\./);
    assert.match(text(app._renderCleanerOptions()), /ligue no EconomIA: Mais › Configurações › Opções › Reposição › Remédios e limpeza do CronologIA/);
  });
});
