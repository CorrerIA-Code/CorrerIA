// Uma tela de mentira para os testes iguais dos três apps em Lit (não é um arquivo de teste): o que os arquivos do shared/lit pedem ao app em volta
// deles. Vem antes do import do arquivo da tela.
//
//   const t = new (com(CameraMixin))({ aiStatus: { ready: true } });   o servidor responde pelo nome do pedido: um valor, uma função ou um Error
//   t.pedidos                                                           o que foi mandado a ele: [["aiStatus"], ["voiceText", pcm]…]
//   t.prefs, t.toasts, t.haptics, t.sheets                              as opções guardadas, os avisos, a vibração e as janelas abertas (_lit.mjs)
//   t.campos["#rv-scan"] = { click() {} }                               o que o renderRoot.querySelector acha
import { Host } from "./_lit.mjs";
import { APP_NAME } from "./_source.mjs";

/** Os pedidos do ResolvIA que vão pelo WebSocket, com o nome que têm nos outros dois. */
const VIA_WS = { "resolvia/ai/usage": "aiUsage", "resolvia/novidades": "novidades" };

/** O servidor do app: {api, hass, pedidos}. O que não está nas respostas, ele não sabe fazer (um servidor de uma versão antiga). */
export function server(responses = {}) {
  const requests = [];
  const asks = async (name, ...args) => {
    requests.push([name, ...args]);
    const r = responses[name];
    if (r instanceof Error) throw r;
    return typeof r === "function" ? r(...args) : r;
  };
  const api = new Proxy({}, { get: (_, name) => (name in responses ? (...args) => asks(name, ...args) : undefined) });
  const callWS = ({ type, ...data }) => {
    const [, action] = /^resolvia\/memoria_ia\/(\w+)$/.exec(type) || [];
    return action ? asks("memoriaIa", action, data) : asks(VIA_WS[type] || type, data);
  };
  const resolvia = new Proxy({}, { get: (_, name) => (name === "data" ? api : api[name]) });
  return { api, pedidos: requests, hass: { callWS, ...(APP_NAME === "resolvia" ? { resolvia } : {}) } };
}

class Screen extends Host {
  constructor(responses = {}) {
    super();
    const { api, hass, pedidos: requests } = server(responses);
    Object.assign(this, { api, hass, pedidos: requests, campos: {}, recusaGuardar: false, updateComplete: Promise.resolve(true) });
    this.renderRoot = { querySelector: (s) => this.campos[s] || null, querySelectorAll: () => [] };
  }
  /** recusaGuardar: o servidor não guardou a opção (o aviso já apareceu). */
  async _saveAppPrefs(p) {
    if (this.recusaGuardar) return false;
    return super._saveAppPrefs(p);
  }
  // o MemorIA guarda as opções dentro dos ajustes
  _saveSettings({ app }) {
    return this._saveAppPrefs(app);
  }
}

/** Uma classe de tela com os mixins por cima, do último para o primeiro. */
export const with_ = (...mixins) => mixins.reduce((B, M) => M(B), Screen);

/** O histórico do navegador, só a entrada de agora: {rvSheet, rvCam…}; ele guarda o que entrou e o que foi trocado. */
export function historyLog(state = {}) {
  const h = { state, entraram: 0, trocaram: 0, pushState: (s) => ((h.state = s), h.entraram++), replaceState: (s) => ((h.state = s), h.trocaram++), back() {}, go() {} };
  globalThis.history = h;
  return h;
}

/** O navegador do aparelho: a câmera, o microfone, a área de transferência e o nome dele. */
export const device = (o = {}) => Object.defineProperty(globalThis, "navigator", { value: { userAgent: "", ...o }, configurable: true, writable: true });
