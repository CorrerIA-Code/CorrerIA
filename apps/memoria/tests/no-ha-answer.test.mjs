// MemorIA, igual nos três apps em Lit: sem resposta do Home Assistant, os cartões do Falar e da IA dizem isso, sem os passos de quem não tem
// nenhuma; e os cartões do Sobre dobram.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, noSite } from "./_lit.mjs";

const { nothing } = await import("../frontend/vendor/lit-all.min.js");
const { SettingsAi } = await import("../frontend/src/screens/settings-ai.js");
const { CameraMixin } = await import("../frontend/src/components/camera.js");
const { FoldsMixin } = await import("../frontend/src/components/folds.js");
/** O que a tela põe em volta dos cartões, com o que falta no Node. */
const Screen = FoldsMixin(CameraMixin(SettingsAi(class {})));
const OUT_MARK = "O Home Assistant não respondeu. Espere um pouco e tente de novo.";
const STEPS = /Como configurar/;
const screen = (o = {}) => Object.assign(new Screen(), {
  _app: () => "",
  _aiOn: () => true,
  _secHead: (ic, name) => name,
  _switch: () => nothing,
  _renderRecordToggle: () => nothing, // 1.136.0 (record.test.mjs)
  requestUpdate() {},
  api: { aiStatus: async () => ({}), voiceStatus: async () => ({}) },
  ...o,
});

describe("Integrações: sem resposta do Home Assistant, os cartões dizem isso, sem os passos de instalar", () => {
  it("o Falar com o Gemini do CorrerIA escolhido: para onde o áudio vai; sem ele lá, só que não foi encontrado", () => {
    const itemList = [{ id: "stt.w", name: "Whisper" }, { id: "correria.gemini", name: "Gemini (pelo CorrerIA)", notice: "O áudio vai para o Google, na frase da tabela." }];
    const v = screen({ _app: () => "correria.gemini", _voice: { ready: true, name: itemList[1].name, missing: false, options: itemList, auto: { name: "Whisper" } } });
    assert.match(text(v._renderVoicePanel()), /Transcreve com Gemini \(pelo CorrerIA\)\. .*O áudio vai para o Google, na frase da tabela\./);
    v._voice = { ready: true, name: "Whisper", missing: true, options: itemList.slice(0, 1), auto: { name: "Whisper" } };
    const r = text(v._renderVoicePanel());
    assert.match(r, /Gemini \(pelo CorrerIA\) \(não encontrado\)/);
    assert.doesNotMatch(r, /vai para o Google/);
    // O ChatGPT, com o aviso dele
    const c = screen({ _app: () => "correria.chatgpt", _voice: { ready: true, name: "ChatGPT (pelo CorrerIA)", missing: false, options: [{ id: "correria.chatgpt", name: "ChatGPT (pelo CorrerIA)", notice: "O áudio vai para a OpenAI." }], auto: null } });
    assert.match(text(c._renderVoicePanel()), /Transcreve com ChatGPT \(pelo CorrerIA\)\. .*O áudio vai para a OpenAI\./);
    c._voice = { ready: true, name: "Whisper", missing: true, options: itemList.slice(0, 1), auto: { name: "Whisper" } };
    assert.match(text(c._renderVoicePanel()), /ChatGPT \(pelo CorrerIA\) \(não encontrado\)/);
  });
  it("o Falar: sem a resposta, o porquê e o Tentar de novo; sem nenhum motor, os passos", async () => {
    const t = screen({ _voice: { ready: false, fora: true, reason: OUT_MARK, options: [] } });
    assert.match(text(t._renderVoicePanel()), /^Falar O Home Assistant não respondeu Espere um pouco e tente de novo\. Tentar de novo$/);
    t._voice = { ready: false, reason: "Crie um assistente de voz.", options: [] };
    assert.match(text(t._renderVoicePanel()), STEPS);
    const fell = "Sem conexão com o Home Assistant. Tente de novo.";
    t.api = { voiceStatus: async () => Promise.reject(new Error(fell)) };
    await t._loadVoice(true);
    assert.deepEqual(t._voice, { ready: false, fora: true, reason: fell });
    assert.doesNotMatch(text(t._renderVoicePanel()), STEPS);
  });

  it("no site sem o Home Assistant: os passos daqui, sem falar dele", () => {
    const back = noSite({ base: "site" });
    try {
      const t = screen({ _voice: { ready: false, reason: "Crie um assistente de voz no Home Assistant.", options: [] }, _ai: { entities: [], ready: false, sem_ia: true, reason: "Sem IA configurada." } });
      const speech = text(t._renderVoicePanel()), ia = text(t._renderAiPanel());
      assert.match(speech, /Sem fala para texto Veja abaixo como ligar\. .*cole a chave do Gemini ou do ChatGPT\./);
      assert.match(ia, /Não configurada Nenhuma IA escolhida\. Siga os passos abaixo\. .*cole a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter\./);
      assert.doesNotMatch(speech + ia, /Home Assistant/);
    } finally {
      back();
    }
  });

  it("a câmera negada (1.146.1): no Home Assistant, libera nas configurações do celular; no site, no navegador", async (t) => {
    const deny = async () => Promise.reject(Object.assign(new Error("x"), { name: "NotAllowedError" }));
    Object.defineProperty(navigator, "mediaDevices", { value: { getUserMedia: deny }, configurable: true });
    t.after(() => delete navigator.mediaDevices);
    const opens = async () => {
      const c = new Screen();
      await c._openCamera();
      return c._cam.error;
    };
    assert.equal(await opens(), "Sem permissão para usar a câmera. Libere a câmera para o app do Home Assistant nas configurações do celular, ou escolha uma foto.");
    t.after(noSite({ base: "site" }));
    assert.equal(await opens(), "Sem permissão para usar a câmera. Libere a câmera para este site nas permissões do navegador, ou escolha uma foto.");
  });

  it("a IA: «Não configurada» e os passos só sem nenhuma IA na casa", async () => {
    const card = (ai) => text(screen({ _ai: { entities: [], ...ai } })._renderAiPanel());
    const noneFound = card({ ready: false, sem_ia: true, reason: "Sem IA configurada." });
    assert.match(noneFound, /Não configurada Nenhuma IA no Home Assistant\. Siga os passos abaixo\./);
    assert.match(noneFound, STEPS);
    const outside = card({ ready: false, reason: OUT_MARK });
    assert.match(outside, /A IA não está pronta O Home Assistant não respondeu\. Espere um pouco e tente de novo\./);
    assert.doesNotMatch(outside, STEPS);
    assert.doesNotMatch(card({ ready: false, reason: "O Claude pelo CorrerIA não está disponível." }), STEPS, "a escolhida saiu: o porquê basta");
    const message = card({ ready: true, images: false, using: { name: "Casa" }, reason: "Nenhuma IA do Home Assistant lê fotos." });
    assert.match(message, /Só lê mensagens/);
    assert.match(message, STEPS, "sem quem leia fotos, os passos dizem qual modelo escolher");
    assert.doesNotMatch(card({ ready: true, images: true, using: { name: "Casa" } }), STEPS);
    // o Verificar de novo sem a conexão: o que já se sabia das IAs fica
    const t = screen({ _ai: { ready: true, images: true, entities: [{ id: "ai_task.a", name: "Casa" }], using: { name: "Casa" } }, api: { aiStatus: async () => Promise.reject(new Error(OUT_MARK)) } });
    await t._refreshAi();
    assert.equal(t._ai.reason, OUT_MARK);
    assert.equal(t._ai.entities.length, 1);
    assert.doesNotMatch(text(t._renderAiPanel()), STEPS);
  });
});

describe("os cartões do Sobre", () => {
  it("dobram como os outros, e o fechado guardado vale", () => {
    const card = (name, about) => {
      const c = { id: name, classes: new Set(), querySelector: () => null, hasAttribute: () => false, closest: (s) => (s === ".about" && about ? {} : null) };
      c.classList = { add: (x) => c.classes.add(x), contains: (x) => c.classes.has(x), toggle: (x, on) => (on ? c.classes.add(x) : c.classes.delete(x)) };
      return { attrs: {}, parentElement: c, setAttribute(k, v) { this.attrs[k] = v; } };
    };
    const [apps, data] = [card("Os módulos", true), card("Dados", false)];
    const t = screen({ renderRoot: { querySelectorAll: () => [apps, data] }, _closedCards: () => new Set(["Os módulos", "Dados"]) });
    t._applyFolds();
    assert.deepEqual([[...apps.parentElement.classes], apps.attrs["aria-expanded"]], [["dobra", "fechada"], "false"]);
    assert.deepEqual([...data.parentElement.classes], ["dobra", "fechada"]);
    assert.equal(data.attrs["aria-expanded"], "false");
  });
});
