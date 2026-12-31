// A Conversa na tela com um servidor, um microfone e um seletor de arquivos de mentira, para os testes dela (não é um arquivo de teste).
//
//   const p = await open({ reply: "Certo." }, { voiceText: { text: "oi" } });   a janela aberta, e o que a IA e a fala respondem
//   await send(p, "Oi");  p.sent                                               o que foi para a IA: { messages, context, files }
//   browser.mic.hears(1);  browser.picker.change();                            um segundo de fala; a pessoa escolheu os arquivos
import { beforeEach, afterEach, mock } from "node:test";
import { controls, fire } from "./_lit.mjs";
import { device, with_ } from "./_screen.mjs";

const { chatFresh } = await import("../frontend/src/shared/chat.js");
const { ConversationBase } = await import("../frontend/src/shared/conversation.js");
const { VOICE_RATE } = await import("../frontend/src/shared/voice.js");

/** O que o navegador de mentira tem: listeners (o que a tela ouve no documento), picker (o seletor de arquivos) e mic (open: quantos abertos; hears). */
export const browser = {};
beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout"] });
  chatFresh();
  const kept = new Map();
  globalThis.sessionStorage = globalThis.localStorage = { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => void kept.set(k, v), removeItem: (k) => void kept.delete(k) };
  globalThis.matchMedia = () => ({ matches: true });
  const listeners = (browser.listeners = {});
  globalThis.document.addEventListener = (type, run) => (listeners[type] = run);
  globalThis.document.body = { appendChild() {} };
  globalThis.document.createElement = () => {
    const picker = { style: {}, addEventListener: (_, run) => (picker.change = run), click() {}, remove: () => (picker.removed = true) };
    return (browser.picker = picker);
  };
  globalThis.FileReader = class {
    readAsDataURL(file) {
      this.result = `data:;base64,${file.name}`;
      queueMicrotask(() => this.onload());
    }
  };
  const mic = (browser.mic = { open: 0 });
  const node = { connect() {}, disconnect() {} };
  globalThis.AudioContext = class {
    sampleRate = VOICE_RATE;
    createMediaStreamSource = () => ({ ...node });
    createScriptProcessor = () => (mic.node = { ...node });
    close = async () => {};
  };
  mic.hears = (seconds) => mic.node.onaudioprocess({ inputBuffer: { getChannelData: () => new Float32Array(VOICE_RATE * seconds) } });
  device({ mediaDevices: { getUserMedia: async () => (mic.open++, { getTracks: () => [{ stop: () => mic.open-- }] }) } });
});
afterEach(() => mock.timers.reset());

/** Os pedidos e os avisos que estão no ar chegam. */
export const settle = async () => {
  for (let i = 0; i < 4; i++) await new Promise((ok) => setImmediate(ok));
};
export class Panel extends with_(ConversationBase) {
  constructor(responses) {
    super(responses);
    this._voice = { ready: true };
    this.done = [];
  }
  _chatContext() {
    return { tela: "Agora" };
  }
  _chatExamples() {
    return ["O que vence hoje?"];
  }
  _chatPool() {
    return ["O que vence hoje?", "Quem faz o quê?"];
  }
  _chatLabel(a) {
    return `Criar ${a.nome}`;
  }
  _chatIcon() {
    return "plus";
  }
  async _chatDo(k, j) {
    this.done.push([k, j]);
    this._setAction(k, j, { state: "done" });
  }
  _screenMap() {
    return { telas: [], abas: [] };
  }
  _hasConversation() {
    return true;
  }
  _isHaAndroid() {
    return !!this.android;
  }
  _openCamera(o) {
    this.camera = o;
  }
  /** O que vai para a IA: do servidor de cada app, o texto e os arquivos do último pedido. */
  _chatAsks(messages, context, files) {
    this.sent = { messages, context, files };
    return super._chatAsks(messages, context, files);
  }
  get view() {
    return this._renderChatSheet();
  }
}
/** A Conversa aberta; `answer` é o que a IA responde: um valor, uma função ou um Error. */
export async function open(answer = { reply: "Certo." }, more = {}) {
  const p = new Panel({ call: answer, chat: answer, ...more });
  p._openChat();
  await settle();
  return p;
}
export const type = (p, value) => fire(p.view, "Mensagem para a IA", "input", { target: { value } });
export const send = async (p, value) => {
  if (value != null) type(p, value);
  controls(p.view).find((c) => c.on.submit).on.submit({ preventDefault() {} });
  await settle();
};
export const pdf = (name) => ({ name, type: "application/pdf", size: 10 });
export const attached = (p) => p._chatState().files.map((f) => f.nome);
