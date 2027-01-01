// Configurações › Integrações: os cartões IA, Falar e Uso da IA (shared/lit/ai-panels.js), com o que cada app põe a mais (settings-ai.js): o que cada
// estado diz, o que a escolha guarda, o Verificar de novo e o que aparece quando o servidor não responde. O mesmo teste nos três apps.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, fire, labels, noSite } from "./_lit.mjs";
import { with_ } from "./_screen.mjs";
import { APP_NAME, readFileSync } from "./_source.mjs";

const { APP } = await import("../frontend/src/core/app.js");
const folder = APP_NAME === "cronologia" ? "settings/" : "";
const { SettingsAi } = await import(`../frontend/src/screens/${folder}settings-ai.js`);

const GEMINI = { id: "ai_task.gemini", name: "Gemini", available: true, images: true };
const OLLAMA = { id: "ai_task.ollama", name: "Ollama", available: false, images: false };
const READY_ONE = { ready: true, images: true, using: GEMINI, entities: [GEMINI, OLLAMA] };

class Integrations extends with_(SettingsAi) {
  // o MemorIA tem a chave do Gravar conversa no cartão do Falar, e o ligar dele lê a IA e a fala de novo
  _renderRecordToggle() {
    return "";
  }
  _setAiOn(on) {
    return this._saveAppPrefs({ ai_off: on ? null : true });
  }
  get ia() {
    return text(this._renderAiPanel());
  }
  get fala() {
    return text(this._renderVoicePanel());
  }
}
const choose = (view, field, value) => fire(view, field, "change", { target: { value } });
const options = (view, field) => {
  const { html } = render(view);
  const src = html.indexOf(`aria-label="${field}"`);
  return [...html.slice(src, html.indexOf("</select>", src)).matchAll(/<option value="([^"]*)"([^>]*)>([^<]*)</g)].map(([, id, sel, name]) => [id, name.trim(), /selected/.test(sel)]);
};

describe("o cartão IA", () => {
  it("pronta: qual está em uso; a escolha é guardada, e a IA é conferida de novo", async () => {
    const t = new Integrations({ aiStatus: READY_ONE });
    await t._refreshAi();
    assert.match(t.ia, /Pronta para ler fotos Usando Gemini, a IA padrão do Home Assistant\./);
    assert.doesNotMatch(t.ia, /Como configurar/, "com a IA pronta, sem os passos");
    assert.deepEqual(options(t._renderAiPanel(), "IA para conversar"), [
      ["", "Padrão do Home Assistant", true],
      ["ai_task.gemini", "Gemini", false],
      ["ai_task.ollama", "Ollama (indisponível)", false],
    ]);
    assert.deepEqual(options(t._renderAiPanel(), "IA para ler fotos e PDFs").map(([id]) => id), ["", "ai_task.gemini"], "só as que leem fotos");
    await choose(t._renderAiPanel(), "IA para conversar", "ai_task.gemini");
    await choose(t._renderAiPanel(), "IA para ler fotos e PDFs", "ai_task.gemini");
    await choose(t._renderAiPanel(), "IA para ler fotos e PDFs", "");
    assert.deepEqual(t.prefs, [{ ai_entity: "ai_task.gemini" }, { ai_photos: "ai_task.gemini" }, { ai_photos: null }]);
    assert.deepEqual(t.toasts, Array(3).fill(`IA do ${APP.nome} atualizada`));
    assert.equal(t.pedidos.length, 4, "uma conferida ao abrir e uma depois de cada escolha");
    assert.match(t.ia, /Usando Gemini\./);
  });

  it("de onde vem a IA: só cita as do CorrerIA com o Usar com o CorrerIA, com a IA ligada ou não", async () => {
    const key = APP_NAME === "memoria" ? "correria" : "correria_on";
    for (const off of [{}, { ai_off: true }]) {
      for (const [prefs, sentence] of [[{ [key]: true }, "Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA."], [{}, "Usa a IA do Home Assistant."]]) {
        const t = new Integrations({ aiStatus: READY_ONE });
        Object.assign(t._app_, off, prefs);
        await t._refreshAi();
        assert.ok(t.ia.includes(sentence), t.ia);
        assert.equal(t.ia.includes("CorrerIA"), key in prefs, t.ia);
      }
    }
  });

  it("a que o app usa para as fotos, quando é outra, também aparece", async () => {
    const t = new Integrations({ aiStatus: { ...READY_ONE, photos: { id: "x", name: "Claude" } } });
    await t._refreshAi();
    assert.match(t.ia, /Para fotos, Claude\./);
  });

  it("não guardou: nem o aviso nem a conferida", async () => {
    const t = new Integrations({ aiStatus: READY_ONE, voiceStatus: { ready: true } });
    t.recusaGuardar = true;
    await t._chooseAi("ai_task.gemini");
    await t._chooseVoice("stt.whisper");
    assert.deepEqual([t.toasts, t.pedidos], [[], []]);
  });

  it("a escolhida que saiu do Home Assistant continua na caixa, com o nome dela", async () => {
    const t = new Integrations({ aiStatus: READY_ONE });
    await t._refreshAi();
    t._app_.ai_entity = "correria.claude";
    assert.deepEqual(options(t._renderAiPanel(), "IA para conversar").at(-1), ["correria.claude", "Claude pelo CorrerIA", true]);
  });

  it("sem IA nenhuma: os passos; que só lê mensagens: os passos também; fora do ar: o motivo, sem os passos", async () => {
    const t = new Integrations({ aiStatus: { ready: false, sem_ia: true, entities: [] } });
    await t._refreshAi();
    assert.match(t.ia, /Não configurada Nenhuma IA no Home Assistant\. Siga os passos abaixo\. Como configurar No Home Assistant, abra Configurações/);
    assert.ok(!labels(t._renderAiPanel(), "change").includes("IA para conversar"));
    t._ai = { ready: false, sem_ia: true, entities: [GEMINI] };
    assert.match(t.ia, /Escolha uma na lista abaixo\./);
    t._ai = { ready: true, images: false, using: OLLAMA, entities: [OLLAMA] };
    assert.match(t.ia, /Só lê mensagens .*Como configurar/);
    t._ai = { ready: false, reason: "O Gemini não respondeu.", entities: [GEMINI] };
    assert.match(t.ia, /A IA não está pronta O Gemini não respondeu\./);
    assert.doesNotMatch(t.ia, /Como configurar/);
  });

  it("no site sem o Home Assistant, os passos são os de lá", async () => {
    const back = noSite({ base: "site" });
    try {
      const t = new Integrations({});
      t._ai = { ready: false, sem_ia: true, entities: [] };
      assert.match(t.ia, /Nenhuma IA escolhida\. Siga os passos abaixo\./);
      assert.doesNotMatch(t.ia, /Home Assistant/);
      t._voice = { ready: false, reason: "x" };
      assert.match(t.fala, /Sem fala para texto Veja abaixo como ligar\./);
      assert.doesNotMatch(t.fala, /Home Assistant/);
    } finally {
      back();
    }
  });

  it("Verificar de novo: enquanto confere, diz e o botão espera; se falhar, o motivo", async () => {
    let release;
    const t = new Integrations({ aiStatus: () => new Promise((ok) => (release = ok)) });
    const goes = click(t._renderAiPanel(), "Verificar de novo");
    assert.match(t.ia, /Verificando…/);
    assert.match(render(t._renderAiPanel()).html, /class="btn outline" disabled/);
    release(READY_ONE);
    await goes;
    assert.match(t.ia, /Pronta para ler fotos/);
    await t._refreshAi(false);
    assert.equal(t.pedidos.length, 1, "conferida há menos de um minuto: não pergunta de novo");
    const f = new Integrations({ aiStatus: new Error("O servidor parou") });
    f._ai = READY_ONE;
    await f._refreshAi();
    assert.match(f.ia, /A IA não está pronta Usando Gemini, .* O servidor parou|A IA não está pronta O servidor parou/);
    assert.equal(f._ai.entities.length, 2, "a lista que já tinha chegado fica");
  });

  it("Usar IA: desligar guarda e o cartão fica só com a chave; ligar também guarda", async () => {
    const t = new Integrations({ aiStatus: READY_ONE, voiceStatus: { ready: true } });
    await fire(t._renderAiPanel(), "Usar IA", "change", { target: { checked: false } });
    assert.deepEqual(t.prefs, [{ ai_off: true }]);
    assert.deepEqual(labels(t._renderAiPanel(), "change"), ["Usar IA"]);
    assert.deepEqual(labels(t._renderAiPanel()), [], "nem o Verificar de novo");
    await fire(t._renderAiPanel(), "Usar IA", "change", { target: { checked: true } });
    assert.deepEqual(t.prefs[1], { ai_off: null });
  });

  it("num servidor que ainda não tem a IA, nada é pedido", async () => {
    const t = new Integrations({});
    await t._refreshAi();
    await t._loadVoice();
    assert.deepEqual(t.pedidos, []);
  });
});

describe("o cartão Falar", () => {
  const WHISPER = { id: "stt.whisper", name: "Whisper" };
  it("pronto: com o que transcreve; a escolha é guardada e conferida de novo", async () => {
    const t = new Integrations({ voiceStatus: { ready: true, name: "Whisper", auto: WHISPER, options: [WHISPER, { id: "correria.gemini", name: "Gemini (pelo CorrerIA)", notice: "O áudio vai para o Google." }] } });
    assert.match(t.fala, /Verificando…/);
    await t._loadVoice();
    assert.match(t.fala, /Pronto para ouvir Transcreve com Whisper\./);
    assert.deepEqual(options(t._renderVoicePanel(), "Passar a fala para texto")[0], ["", "Automático: Whisper", true]);
    await choose(t._renderVoicePanel(), "Passar a fala para texto", "correria.gemini");
    assert.deepEqual(t.prefs, [{ voice_engine: "correria.gemini" }]);
    assert.deepEqual(t.pedidos, [["voiceStatus", false], ["voiceStatus", true]]);
    assert.deepEqual(t.toasts, ["Passar a fala para texto: atualizado"]);
    assert.match(t.fala, /O áudio vai para o Google\./, "para onde vai o que se fala");
    await choose(t._renderVoicePanel(), "Passar a fala para texto", "");
    assert.deepEqual(t.prefs[1], { voice_engine: null });
  });

  it("a escolhida que sumiu: usa a automática e diz", () => {
    const t = new Integrations({});
    t._app_.voice_engine = "correria.chatgpt";
    t._voice = { ready: true, name: "Whisper", missing: true, options: [WHISPER] };
    assert.match(t.fala, /Transcreve com Whisper\. O escolhido não foi encontrado: usando o automático\./);
    assert.deepEqual(options(t._renderVoicePanel(), "Passar a fala para texto").at(-1), ["correria.chatgpt", "ChatGPT (pelo CorrerIA) (não encontrado)", true]);
    t._app_.voice_engine = "stt.velho";
    assert.equal(options(t._renderVoicePanel(), "Passar a fala para texto").at(-1)[1], "stt.velho (não encontrado)");
  });

  it("sem fala para texto: o motivo e os passos; o Home Assistant fora do ar: o que houve e o Tentar de novo", async () => {
    const t = new Integrations({ voiceStatus: { ready: false, reason: "Nenhuma fala para texto." } });
    await t._loadVoice();
    assert.match(t.fala, /Sem fala para texto Nenhuma fala para texto\. Verificar de novo Como configurar/);
    t.pedidos.length = 0;
    t._voice = { ready: false, fora: true, reason: "O Home Assistant não respondeu. Veja se ele está aberto." };
    assert.match(t.fala, /O Home Assistant não respondeu Veja se ele está aberto\. Tentar de novo$/);
    const goes = click(t._renderVoicePanel(), "Tentar de novo");
    assert.match(t.fala, /Verificando…/);
    await goes;
    assert.deepEqual(t.pedidos, [["voiceStatus", true]]);
    assert.match(t.fala, /Como configurar/);
  });

  it("o pedido que falha não fica em «Verificando…»", async () => {
    const t = new Integrations({ voiceStatus: new Error("Algo quebrou.") });
    await t._loadVoice();
    assert.equal(t._voice.fora, true);
    assert.match(t.fala, /Algo quebrou\..* Tentar de novo$/);
  });
});

describe("a escolha que o servidor não guardou", () => {
  // o guardar de verdade do app, tirado do código dele: o componente inteiro não abre no Node
  const [screen, name, request] = { resolvia: ["resolvia-panel", "_saveAppPrefs", "resolvia/prefs/set_app"], cronologia: ["cronologia-app", "_saveAppPrefs", "setAppPrefs"], memoria: ["memoria-app", "_saveSettings", "saveSettings"] }[APP_NAME];
  const source = readFileSync(new URL(`../frontend/src/core/${screen}.js`, import.meta.url), "utf8").replace(/\r\n/g, "\n");
  const body = new RegExp(`\\n {2}(async ${name}\\(changes\\) \\{\\n[\\s\\S]*?\\n {2}\\})\\n`).exec(source)[1];
  async function withStore(response) {
    const { failedMsg, noConnection, NO_CONNECTION } = await import("../frontend/src/helpers/util.js");
    // o CronologIA não tem: nele a chave volta sozinha (o _puts)
    const { OptionsWaiting } = APP_NAME === "cronologia" ? {} : await import("../frontend/src/shared/options-waiting.js");
    const t = new Integrations({ [request]: response, aiStatus: READY_ONE, voiceStatus: { ready: true } });
    t[name] = new Function("failedMsg", "noConnection", "NO_CONNECTION", "OptionsWaiting", `return ({ ${body} }).${name}`)(failedMsg, noConnection, NO_CONNECTION, OptionsWaiting);
    return Object.assign(t, { _prefsRemote: true, _prefs: { lists: {}, app: {} }, _data: { periods: {}, app: {} }, _setPrefs() {}, _tick() {}, _puts: () => () => {}, _waitingOptions: () => new OptionsWaiting() });
  }

  it("diz que não salvou, sem dizer depois que atualizou", async () => {
    const t = await withStore(new Error("O disco está cheio."));
    await t._chooseAi("ai_task.gemini");
    assert.equal(t.toasts.length, 1, t.toasts.join(" | "));
    assert.match(t.toasts[0], /^Não consegui salvar/);
    await t._chooseVoice("stt.whisper");
    assert.equal(t.toasts.length, 2);
    assert.match(t.toasts[1], /^Não consegui salvar/);
  });

  it("guardada, diz que atualizou", async () => {
    const t = await withStore({ app: {} });
    await t._chooseAi("ai_task.gemini");
    await t._chooseVoice("stt.whisper");
    assert.deepEqual(t.toasts, [`IA do ${APP.nome} atualizada`, "Passar a fala para texto: atualizado"]);
  });
});

describe("o Falar no alto das telas", () => {
  it("só com a IA e a fala prontas; tocar abre o Falar", () => {
    const t = new Integrations({});
    const didOpen = [];
    t._openNew = t._openImport = (...a) => didOpen.push(a.at(-1));
    assert.deepEqual(labels(t._renderMicBtn()), []);
    t._voice = { ready: true };
    t._ai = READY_ONE;
    click(t._renderMicBtn(), /^Falar/);
    assert.deepEqual(didOpen, ["voice"]);
    t._app_.ai_off = true;
    assert.deepEqual(labels(t._renderMicBtn()), []);
  });
});

describe("Uso da IA", () => {
  const today = new Date();
  const day = (n) => {
    const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - n);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  };
  const USAGE = {
    hoje: { chamadas: 2, tokens: 900 },
    semana: { chamadas: 5, tokens: 1500, ias: { "ai_task.gemini": 5 } },
    mes: { chamadas: 9, tokens: 9000, ias: {} },
    dias: [{ dia: day(1), chamadas: 3 }, { dia: day(0), chamadas: 2 }],
    ultimas: [],
  };

  it("os números, e tocar num dia mostra o dele", async () => {
    const t = new Integrations({ aiUsage: USAGE });
    t._ai = READY_ONE;
    assert.match(text(t._renderUsage()), /Uso da IA .*Carregando…/);
    await t._loadUsage();
    assert.match(text(t._renderUsage()), /Hoje 2 ≈ 900 tokens 7 dias 5 .*Este mês 9/);
    assert.match(text(t._renderUsage()), /Google AI Studio/, "onde ver o consumo da IA em uso");
    click(t._renderUsage(), /: 3 pedidos$/);
    assert.match(text(t._renderUsage()), /: 3 pedidos\./);
  });

  it("não chegou: a frase e o Tentar de novo; o que já tinha chegado continua", async () => {
    const responses = { aiUsage: new Error("x") };
    const t = new Integrations(responses);
    await t._loadUsage();
    assert.match(text(t._renderUsage()), new RegExp(`O ${APP.nome} não respondeu\\. Tentar de novo$`));
    responses.aiUsage = USAGE;
    click(t._renderUsage(), "Tentar de novo");
    assert.match(text(t._renderUsage()), /Carregando…/);
    await new Promise((ok) => setImmediate(ok));
    assert.match(text(t._renderUsage()), /Hoje 2/);
    responses.aiUsage = new TypeError("Failed to fetch");
    await t._loadUsage();
    assert.match(text(t._renderUsage()), /Hoje 2/);
  });
});

describe("os outros pedidos dos cartões", () => {
  it("as Novidades da versão são lidas uma vez; se falhar, na próxima", async () => {
    const responses = { novidades: new Error("x") };
    const t = new Integrations(responses);
    await t._loadNews();
    assert.equal(t._newsItems, undefined);
    responses.novidades = { versoes: [{ v: "1" }] };
    await t._loadNews();
    await t._loadNews();
    assert.deepEqual(t._newsItems, [{ v: "1" }]);
    assert.equal(t.pedidos.length, 2);
  });

  it("a Memória da IA e o Quem abre este app vão ao servidor com o que a pessoa fez", async () => {
    const t = new Integrations({ memoriaIa: { lista: [] }, acesso: { modo: "todos" } });
    await t._aiMemoryCall("add", { texto: "A Ana não come carne" });
    await t._aiMemoryCall("get");
    await t._accessCall({ modo: "todos" });
    assert.deepEqual(t.pedidos, [["memoriaIa", "add", { texto: "A Ana não come carne" }], ["memoriaIa", "get", {}], ["acesso", { modo: "todos" }]]);
  });
});
