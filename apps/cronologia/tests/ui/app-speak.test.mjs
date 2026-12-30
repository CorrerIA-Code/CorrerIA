// tests/ui: o Falar no app inteiro, com a MockApi da prévia: o que foi dito vai para a fala para texto do Home Assistant e o texto, para a IA, que
// acha os eventos; pouco som: «Não ouvi nada»; a fala para texto falhando: a janela volta ao microfone com o erro; fechada a janela no meio, o que
// volta depois não aparece. E o cartão Integrações › Falar: a fala para texto escolhida fica guardada, e o Verificar de novo pergunta de novo.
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
const { text, controls, render } = await import("../_lit.mjs");
await import("../../frontend/src/core/cronologia-app.js");
const { MockApi } = await import("../../frontend/preview/mock-api.js");
const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (cond, ms = 5000) => {
  for (let t = 0; t < ms && !cond(); t += 20) await waits(20);
  assert.ok(cond(), "in time");
};

async function open() {
  const app = new defs["cronologia-app"]();
  if (!app.renderRoot) Object.defineProperty(app, "renderRoot", { value: { querySelector: () => null, querySelectorAll: () => [] }, configurable: true });
  app.api = new MockApi();
  await app._start();
  for (let i = 0; i < 100 && !app._ready; i++) await waits(10);
  assert.equal(app._ready, true, app._bootError || "the app opened");
  app._path = "";
  app._ai = { ...app._ai, ready: true };
  const notices = [];
  app._showToast = (t) => notices.push(t);
  return { app, avisos: notices };
}
/** O microfone de mentira: `amostras` de som gravadas (16 kHz) quando a pessoa toca em Pronto. */
const microphone = (samples) => ({ stop: () => new Int16Array(samples), cancel() {}, seconds: () => samples / 16000 });

describe("Falar", () => {
  it("what was said becomes text and the AI finds the events: the review", async () => {
    const { app } = await open();
    app._openSheet("import", { target: app._defaultCal(), step: "voice", rec: "on", text: "", images: [], items: [], error: null });
    assert.match(text(app.render()), /Ouvindo…/);
    // o Falar sem o .is-wide, a janela pequena
    assert.match(render(app.render()).html, /<div class="sheet\s+speak\s/);
    const texts = [];
    const transcribe = app.api.voiceText.bind(app.api);
    app.api.voiceText = async (pcm) => (texts.push(pcm.length), transcribe(pcm));
    app._rec = microphone(16000 * 3);
    controls(app.render()).find((c) => c.text === "Pronto").on.click();
    assert.equal(app._form.step, "loading");
    assert.match(text(app.render()), /Transcrevendo o que você disse/);
    assert.match(render(app.render()).html, /<div class="sheet\s+speak\s/, "transcrevendo: ainda pequena");
    await until(() => app._form.step === "review");
    assert.match(render(app.render()).html, /<div class="sheet is-wide\s/, "a revisão: a janela larga de novo");
    assert.deepEqual(texts, [48000], "the 3 seconds went to the speech to text");
    assert.equal(app._form.heard, "Dentista quinta às 15 horas na Clínica Sorriso");
    assert.ok(app._form.items.length > 0, "the events found");
  });

  it("almost no sound: «Não ouvi nada»; the speech to text failing: back to the microphone with the error", async () => {
    const { app } = await open();
    app._openSheet("import", { target: app._defaultCal(), step: "voice", rec: "on", text: "", images: [], items: [], error: null });
    app._rec = microphone(1000);
    await app._finishVoice();
    assert.equal(app._form.error, "Não ouvi nada. Toque no microfone e fale.");
    app.api.voiceText = async () => {
      throw new Error("A fala para texto não respondeu");
    };
    app._rec = microphone(16000 * 2);
    await app._finishVoice();
    assert.deepEqual([app._form.step, app._form.rec, app._form.error], ["voice", "off", "A fala para texto não respondeu"]);
    app.api.voiceText = async () => {
      throw new Error("");
    };
    app._rec = microphone(16000 * 2);
    await app._finishVoice();
    assert.equal(app._form.error, "Não consegui transcrever.");
    await app._finishVoice();
    assert.equal(app._form.error, "Não consegui transcrever.", "without the microphone open: nothing");
  });

  it("closed in the middle: what the speech to text says later is not shown", async () => {
    const { app } = await open();
    app._openSheet("import", { target: app._defaultCal(), step: "voice", rec: "on", text: "", images: [], items: [], error: null });
    let release;
    app.api.voiceText = () => new Promise((r) => (release = r));
    app._rec = microphone(16000 * 2);
    const end = app._finishVoice();
    app._importToken = 0; // fechada
    release({ text: "tarde demais" });
    await end;
    assert.notEqual(app._form.text, "tarde demais");
  });

  it("Integrações › Falar: the speech to text chosen is kept; Verificar de novo asks again", async () => {
    const { app, avisos: notices } = await open();
    app._path = "/config/integracoes";
    await app._loadVoice(true);
    const prefs = [];
    const write = app._saveAppPrefs.bind(app);
    app._saveAppPrefs = async (p) => (prefs.push(p), write(p));
    const box = controls(app.render()).find((c) => c.aria === "Passar a fala para texto" && c.on.change);
    assert.ok(box, "the list of the speech to text");
    await box.on.change({ target: { value: "stt.whisper" } });
    assert.deepEqual(prefs, [{ voice_engine: "stt.whisper" }]);
    assert.equal(notices.at(-1), "Passar a fala para texto: atualizado");
    await app._chooseVoice("");
    assert.deepEqual(prefs.at(-1), { voice_engine: null }, "Automático");
    let questions = 0;
    const status = app.api.voiceStatus.bind(app.api);
    app.api.voiceStatus = async (f) => (questions++, status(f));
    // o do cartão Falar (o da IA vem antes, no cartão IA)
    await controls(app.render()).filter((c) => c.text === "Verificar de novo").at(-1).on.click();
    assert.equal(questions, 1);
    app.api.voiceStatus = async () => {
      throw new Error("sem resposta");
    };
    await app._loadVoice(true);
    assert.deepEqual(app._voice, { ready: false, fora: true, reason: "sem resposta" });
    assert.match(text(app.render()), /Sem fala para texto/);
    assert.doesNotMatch(text(app.render()), /Como configurar/, "sem resposta, os passos não ajudariam");
  });
});
