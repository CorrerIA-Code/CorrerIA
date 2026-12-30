// tests/ui: Mais › Configurações no app inteiro, com a MockApi da prévia: em Integrações, a IA de cada uso (Para conversar e
// Para ler fotos e PDFs) fica guardada e o Uso da IA é lido de novo (e sem ele, nada quebra); em Opções, o Atalho no celular: o Copiar
// copia o caminho, e sem a área de transferência (o http) o caminho fica selecionado para copiar com o dedo; o caminho até
// as configurações da IA, de uma janela.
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
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));

/** O app aberto; a raiz dele acha só o campo do Atalho (o que o _copyShortcut procura). */
async function open(field = null) {
  const app = new defs["cronologia-app"]();
  Object.defineProperty(app, "renderRoot", { value: { querySelector: (s) => (s === "#cr-shortcut" ? field : null), querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  const notices = [];
  app._showToast = (t) => notices.push(t);
  return { app, avisos: notices };
}

describe("Integrações", () => {
  it("the AI of each use is kept: Para conversar and Para ler fotos e PDFs", async () => {
    const { app, avisos: notices } = await open();
    app._path = "/config/integracoes";
    const prefs = [];
    const write = app._saveAppPrefs.bind(app);
    app._saveAppPrefs = async (p) => (prefs.push(p), write(p));
    const box = (name) => controls(app.render()).find((c) => c.aria === name && c.on.change);
    assert.ok(box("IA para conversar"), "the list of the AIs");
    await box("IA para conversar").on.change({ target: { value: "ai_task.google_ai_task" } });
    await box("IA para ler fotos e PDFs").on.change({ target: { value: "" } });
    assert.deepEqual(prefs, [{ ai_entity: "ai_task.google_ai_task" }, { ai_photos: null }]);
    assert.deepEqual(notices, ["IA do CronologIA atualizada", "IA do CronologIA atualizada"]);
  });

  it("Uso da IA read again; failing, nothing is shown and nothing breaks; an api without it, nothing is asked", async () => {
    const { app } = await open();
    await app._loadUsage();
    assert.ok(app._usage, "the use of the AI");
    app.api.aiUsage = async () => {
      throw new Error("sem resposta");
    };
    const before = app._usage;
    await app._loadUsage();
    assert.equal(app._usage, before, "o que já tinha chegado continua");
    app._usage = null;
    await app._loadUsage();
    assert.match(text(app._renderUsage()), /O CronologIA não respondeu\. Tentar de novo/);
    app._usageErro = "";
    app.api = { ...app.api, aiUsage: undefined };
    app._usage = "antes";
    await app._loadUsage();
    assert.equal(app._usage, "antes");
  });

  it("Atalho no celular: Copiar copies the path; without the clipboard, the path is selected to copy by hand", async () => {
    const field = { value: "/app/a1b2c3d4_cronologia", foco: 0, selecionado: 0, focus() { this.foco++; }, select() { this.selecionado++; } };
    const { app, avisos: notices } = await open(field);
    app._shortcut = field.value;
    app._path = "/config/opcoes";
    assert.match(text(app.render()), /Atalho no celular.*Caminho/s);
    const copied = [];
    Object.defineProperty(navigator, "clipboard", { value: { writeText: async (t) => copied.push(t) }, configurable: true });
    try {
      await controls(app.render()).find((c) => c.text === "Copiar").on.click();
      assert.deepEqual(copied, ["/app/a1b2c3d4_cronologia"]);
      assert.equal(notices.at(-1), "Caminho copiado");
      Object.defineProperty(navigator, "clipboard", { value: undefined, configurable: true });
      await app._copyShortcut();
      assert.equal(notices.at(-1), "Toque e segure no texto para copiar");
      assert.deepEqual([field.foco, field.selecionado], [1, 1]);
    } finally {
      delete navigator.clipboard;
    }
    app._shortcut = null;
    assert.doesNotMatch(text(app.render()), /Atalho no celular/, "without the path, no card");
  });

  it("from a sheet, the way to the settings of the AI: the sheet closes and Configurações opens", async () => {
    const { app } = await open();
    app._path = "";
    app._openSheet("export", { cals: [], range: "12m" });
    app._goAiSettings();
    await waits(20);
    assert.equal(app._sheet, null);
    assert.equal(app._path, "/config");
  });

  it("Voos (AirLabs) em Integrações, Dias fora e banner de Férias no Agora", async () => {
    const { app, avisos: notices } = await open();
    const state = {
      tem_chave: false,
      cota: null,
      voos: [],
    };
    app.api.voosEstado = async () => structuredClone(state);
    app.api.voosChave = async (key) => {
      state.tem_chave = Boolean(key);
      state.cota = key ? { mes: "2026-12", usadas: 1, limite: 1000, restam: 999, real: false } : null;
      return structuredClone(state);
    };
    app.api.voosTestar = async () => ({ ok: true, msg: "Pronta: 1 de 1.000 consultas usadas neste mês (restam 999).", cota: state.cota });
    app.api.voosAdicionar = async ({ codigo: code, data, nota: note }) => {
      state.voos.push({
        id: "v1",
        codigo: code.toUpperCase(),
        data,
        nota: note,
        status: { situacao: "scheduled", situacao_txt: "Programado", origem: "TST", destino: "EXM", partida_prev: `${data} 14:30`, partida_est: `${data} 14:55`, terminal_partida: "2", portao_partida: "14", atraso_min: 25 },
      });
      return structuredClone(state);
    };
    app.api.voosRemover = async (id) => {
      state.voos = state.voos.filter((v) => v.id !== id);
      return structuredClone(state);
    };
    app.api.voosAtualizar = async () => structuredClone(state);

    await app._loadFlights();
    app._path = "/config/integracoes";
    assert.match(text(app.render()), /Voos \(AirLabs\)/);

    // Salvar sem chave avisa
    await app._saveAirLabsKey();
    assert.match(notices.at(-1), /Cole a chave/);

    // Salvar chave + testar
    app._airlabsKey = "chave-teste";
    await app._saveAirLabsKey();
    assert.equal(app._voos.tem_chave, true);
    assert.equal(app._airlabsKey, "");
    await app._testAirLabs();
    assert.match(text(app.render()), /1 de 1\.000/);
    // Quem não administra vê o uso do mês e o Testar, sem o campo nem o Apagar
    assert.match(text(app._renderAirLabsPanel()), /Salvar e testar.*Testar.*Apagar/s);
    app._manages = () => false;
    const noField = text(app._renderAirLabsPanel());
    assert.match(noField, /1 de 1\.000.*Só quem administra muda as chaves e as contas da casa\..*Testar/s);
    assert.doesNotMatch(noField, /Salvar e testar|Apagar|Cole a chave/);
    delete app._manages;

    // Adicionar voo na mesma janela de Pessoa ou pet (Pessoas e férias) e sem formulário inline em Férias
    const today = new Date(app._now).toISOString().slice(0, 10);
    await app._saveAppPrefs({ away: { from: today, to: today } });
    app._path = "/mais/avisos";
    assert.doesNotMatch(text(app.render()), /Adicionar voo/);
    app._openFlightForm();
    assert.equal(app._sheet, "pessoa");
    assert.match(text(app._renderPersonSheet()), /Novo voo.*Pessoa ou pet.*Voo.*Código do voo.*Data do voo.*Observações.*Adicionar e abrir outro Adicionar/s);
    await app._saveFlightForm(); // sem código
    assert.match(notices.at(-1), /Escreva o código/);
    app._setForm({ codigo: "LA3021", date: today, nota: "Ida" });
    await app._saveFlightForm();
    assert.match(text(app.render()), /LA3021.*TST → EXM.*Portão 14/s);

    // Card IA mostra seletor "Para pesquisar na internet"
    app._ai = {
      ready: true,
      images: true,
      using: { id: "ai_task.gemini", name: "Gemini" },
      entities: [
        { id: "ai_task.gemini", name: "Gemini", images: true, available: true },
        { id: "correria.claude", name: "Claude pelo CorrerIA", images: true, available: true, central: true, pesquisar: true },
      ],
      agents: [{ id: "conversation.perplexity", name: "Perplexity", available: true }],
    };
    app._path = "/config/integracoes";
    const iaTxt = text(app.render());
    assert.match(iaTxt, /Para pesquisar na internet/);
    assert.match(iaTxt, /Perplexity/);

    // Banner no Agora
    app._path = "";
    assert.match(text(app.render()), /LA3021.*Atrasado 25 min/s);

    // Atualizar, remover e apagar chave
    await app._refreshFlights("v1");
    await app._removeFlight("v1");
    assert.equal(app._voos.voos.length, 0);
    await app._deleteAirLabs();
    assert.equal(app._voos.tem_chave, false);
  });
});
