// O Falar (shared/lit/speak.js e voice.js): o microfone que abre, o tempo e a voz na tela, o Pronto que manda o que foi dito para a fala para texto,
// e o que a pessoa lê quando o microfone não abre, quando não se ouve nada e quando o servidor falha. O mesmo teste nos três apps.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, labels } from "./_lit.mjs";
import { com, aparelho } from "./_screen.mjs";

const { html } = await import("../frontend/vendor/lit-all.min.js");
const { APP } = await import("../frontend/src/core/app.js");
const { SpeakBase } = await import("../frontend/src/shared/speak.js");
const { VOICE_RATE, VOICE_MAX_S } = await import("../frontend/src/shared/voice.js");

beforeEach(() => mock.timers.enable({ apis: ["setInterval"] }));
afterEach(() => mock.timers.reset());
const passa = () => mock.timers.tick(120); // de quanto em quanto a tela mostra o tempo e a voz

/** Um microfone: fala(segundos, volume) é o som que chega. taxa: a única em que o navegador grava. */
function microfone({ taxa = VOICE_RATE, nega = null, parado = false, naHora = null } = {}) {
  const m = { solto: false, retomou: 0, pedidos: 0 };
  window.AudioContext = class {
    constructor(o) {
      if (o && o.sampleRate !== taxa) throw new Error("só na minha taxa");
      Object.assign(this, { sampleRate: taxa, state: parado ? "suspended" : "running", destination: {} });
    }
    async resume() {
      m.retomou++;
    }
    createMediaStreamSource = () => ({ connect() {}, disconnect() {} });
    createScriptProcessor = () => (m.no = { connect() {}, disconnect() {}, onaudioprocess: null });
    async close() {
      this.state = "closed";
    }
  };
  m.fala = (s, volume = 0.1) => m.no.onaudioprocess({ inputBuffer: { getChannelData: () => new Float32Array(Math.round(s * taxa)).fill(volume) } });
  aparelho({
    mediaDevices: {
      async getUserMedia() {
        m.pedidos++;
        if (nega) throw Object.assign(new Error("x"), { name: nega });
        if (naHora) naHora();
        return { getTracks: () => [{ stop: () => (m.solto = true) }] };
      },
    },
  });
  return m;
}

class Falando extends com(SpeakBase) {
  constructor(respostas, voz = { ready: true }) {
    super(respostas);
    this._voice = voz;
    this.lidos = [];
    this._openSheet(APP.janelaIa, { step: "pick" });
  }
  _readText() {
    this.lidos.push(this._form.text);
  }
  desenho(o) {
    return this._renderVoiceBody(html`<h3>Falar</h3>`, { exemplo: "leite, pão e café", ...o });
  }
  get tela() {
    return text(this.desenho());
  }
}
const comeca = async (t) => (await click(t.desenho(), "Começar a falar"), t);

describe("falar e mandar", () => {
  it("o microfone abre, a tela mostra o tempo e a voz, e o Pronto manda o que foi dito para virar texto", async () => {
    const m = microfone();
    const t = new Falando({ voiceText: { text: "comprar leite e pão" } });
    assert.match(t.tela, /^Falar Toque no microfone e fale Por exemplo: leite, pão e café\./);
    assert.match(render(t.desenho()).html, /class="btn primary" disabled/, "sem ter falado, sem Pronto");
    const vai = click(t.desenho(), "Começar a falar");
    assert.match(t.tela, /Abrindo o microfone…/);
    await vai;
    m.fala(3, 0.1);
    passa();
    assert.match(t.tela, /Ouvindo… 0:03 Toque de novo quando terminar\./);
    assert.match(render(t.desenho()).html, /--lvl:0\.50/, "o círculo cresce com a voz");
    const manda = click(t.desenho(), "Pronto: enviar o que falei");
    assert.deepEqual([t._form.step, t._form.loadingText, t._form.prevStep], ["loading", "Transcrevendo o que você disse…", "voice"]);
    await manda;
    assert.equal(m.solto, true, "o microfone é solto");
    const [[nome, som]] = t.pedidos;
    assert.deepEqual([nome, som.constructor.name, som.length], ["voiceText", "Int16Array", 3 * VOICE_RATE]);
    assert.deepEqual([t.lidos, t._form.heard], [["comprar leite e pão"], "comprar leite e pão"]);
  });

  it("o navegador que só grava em 48 kHz: o som vai em 16 kHz; o que abriu parado é retomado", async () => {
    const m = microfone({ taxa: 48000, parado: true });
    const t = await comeca(new Falando({ voiceText: { text: "oi" } }));
    assert.equal(m.retomou, 1);
    m.fala(2, -0.5);
    await t._finishVoice();
    const som = t.pedidos[0][1];
    assert.deepEqual([som.length, som[0]], [2 * VOICE_RATE, -16384]);
  });

  it("depois de dois minutos, termina sozinho", async () => {
    const m = microfone();
    const t = await comeca(new Falando({ voiceText: { text: "muito" } }));
    m.fala(VOICE_MAX_S - 1);
    passa();
    assert.match(t.tela, /1:59/);
    m.fala(1);
    passa();
    assert.equal(t._form.step, "loading");
    assert.equal(t.pedidos.length, 1);
  });

  it("onde quem termina é o Pronto de baixo, o círculo só mostra a voz", async () => {
    const m = microfone();
    const t = await comeca(new Falando({ voiceText: { text: "x" } }));
    m.fala(1);
    passa();
    const d = t.desenho({ soMostra: true, vai: html`<p>Vai para Casa.</p>` });
    assert.match(text(d), /Toque em Pronto quando terminar\. Vai para Casa\./);
    assert.deepEqual(labels(d), ["Pronto"]);
  });

  it("tocar duas vezes abre um microfone só", async () => {
    const m = microfone();
    const t = new Falando();
    await Promise.all([t._startVoice(), t._startVoice()]);
    assert.equal(m.pedidos, 1);
  });
});

describe("quando não dá", () => {
  it("o microfone que não abre: o motivo, e dá para tentar de novo", async () => {
    for (const [nega, diz] of [
      ["NotAllowedError", /O microfone está bloqueado para o/],
      ["NotFoundError", /Não achei um microfone neste aparelho\./],
      ["NotReadableError", /O microfone está sendo usado por outro app\. Feche o outro e tente de novo\./],
      ["Estranho", /Não consegui abrir o microfone\. Tente de novo\./],
    ]) {
      microfone({ nega });
      const cala = mock.method(console, "warn", () => {});
      const t = await comeca(new Falando());
      cala.mock.restore();
      assert.match(t.tela, diz);
      assert.equal(t._rec, null);
      assert.ok(labels(t.desenho()).includes("Começar a falar"));
    }
  });

  it("sem https, o porquê; num navegador que não deixa, também", async () => {
    aparelho();
    globalThis.isSecureContext = false;
    assert.match((await comeca(new Falando())).tela, /O microfone só funciona .*num endereço seguro \(https\)/);
    globalThis.isSecureContext = true;
    assert.match((await comeca(new Falando())).tela, /Este navegador não deixa usar o microfone aqui\./);
  });

  it("quase nada de som: «Não ouvi nada», e nada vai ao servidor", async () => {
    const m = microfone();
    const t = await comeca(new Falando({ voiceText: { text: "x" } }));
    m.fala(0.3);
    await t._finishVoice();
    assert.match(t.tela, /Não ouvi nada\. Toque no microfone e fale\.$|Não ouvi nada\. Toque no microfone e fale\. Pronto$/);
    assert.deepEqual(t.pedidos, []);
  });

  it("a fala para texto falhou: volta ao microfone, com o que o servidor disse ou a frase do app", async () => {
    for (const [erro, diz] of [["O Whisper não respondeu.", "O Whisper não respondeu."], ["", APP.naoTranscreveu]]) {
      const m = microfone();
      const cala = mock.method(console, "warn", () => {});
      const t = await comeca(new Falando({ voiceText: new Error(erro) }));
      m.fala(2);
      await t._finishVoice();
      cala.mock.restore();
      assert.deepEqual([t._form.step, t._form.rec, t._form.error], ["voice", "off", diz]);
    }
  });

  it("sem fala para texto na casa, o motivo fica embaixo", () => {
    assert.match(new Falando({}, { ready: false, reason: "Nenhuma fala para texto." }).tela, /Nenhuma fala para texto\./);
    new Falando({}, null).desenho(); // ainda não se sabe
  });
});

describe("fechar no meio", () => {
  it("enquanto o microfone abre: ele é solto", async () => {
    const t = new Falando();
    const m = microfone({ naHora: () => (t._form = null) });
    await t._startVoice();
    assert.equal(m.solto, true);
    const o = new Falando();
    microfone({ nega: "NotAllowedError" });
    const vai = o._startVoice();
    o._form = null;
    await vai;
    assert.equal(o._form, null, "o erro que chega depois não reabre a janela");
    await o._startVoice();
    assert.equal(o._rec, null, "sem a janela, nada abre");
  });

  it("ouvindo: o microfone é solto e o tempo para", async () => {
    const m = microfone();
    const t = await comeca(new Falando({ voiceText: { text: "x" } }));
    m.fala(2);
    t._stopVoice();
    assert.equal(m.solto, true);
    const antes = t._form;
    passa();
    assert.equal(t._form, antes);
    await t._finishVoice();
    assert.deepEqual(t.pedidos, [], "nada do que foi dito sai do aparelho");
    t._stopVoice();
  });

  it("enquanto transcreve: o que chega depois não aparece", async () => {
    for (const r of [{ text: "tarde" }, new Error("tarde")]) {
      const m = microfone();
      const t = await comeca(new Falando({ voiceText: r }));
      m.fala(2);
      const vai = t._finishVoice();
      t._importToken = 0;
      await vai;
      assert.deepEqual([t.lidos, t._form.step], [[], "loading"]);
    }
  });
});

it("a janela fica pequena no Falar e no Transcrevendo depois dele; nos outros passos e nas outras janelas, não", () => {
  const t = new Falando();
  const em = (sheet, form) => (t._openSheet(sheet, form), t._passoFalar());
  assert.equal(em(APP.janelaIa, { step: "voice" }), true);
  assert.equal(em(APP.janelaIa, { step: "loading", prevStep: "voice" }), true);
  assert.equal(em(APP.janelaIa, { step: "loading", prevStep: "text" }), false);
  assert.equal(em("confirm", { step: "voice" }), false);
  assert.equal(em(APP.janelaIa, null), false);
});
