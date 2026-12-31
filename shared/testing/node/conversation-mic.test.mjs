// O microfone da Conversa (shared/lit/conversation.js): o que se fala vira texto e vai para a IA, o Cancelar, o tempo que acaba e o microfone que não
// abre. O mesmo teste nos três apps.
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { click, labels, text } from "./_lit.mjs";
import { device } from "./_screen.mjs";
import { browser, open, settle } from "./_conversation.mjs";

const { APP } = await import("../frontend/src/core/app.js");
const { VOICE_RATE } = await import("../frontend/src/shared/voice.js");

describe("o microfone", () => {
  const talk = async (p) => {
    click(p.view, "Falar");
    await settle();
  };
  const finish = async (p) => {
    click(p.view, "Pronto: enviar o que falei");
    await settle();
  };

  it("ouve, vira texto e vai para a IA; sem nada entendido, não manda", async () => {
    let words = "o que vence hoje";
    const p = await open(undefined, { voiceText: (pcm) => (p.done.push(pcm.length), { text: words }) });
    await talk(p);
    assert.equal(browser.mic.open, 1);
    browser.mic.hears(1);
    await finish(p);
    assert.deepEqual([p.done, browser.mic.open, p.sent.messages.at(-1).text], [[VOICE_RATE], 0, "o que vence hoje"]);
    words = "";
    p.sent = null;
    await talk(p);
    browser.mic.hears(1);
    await finish(p);
    assert.deepEqual([p.sent, p._chatState().busy], [null, false]);
  });

  it("curto demais, não ouviu; o servidor que falha, diz", async () => {
    const p = await open(undefined, { voiceText: new Error("") });
    await talk(p);
    browser.mic.hears(0.1);
    await finish(p);
    assert.match(text(p.view), /Não ouvi nada\. Toque no microfone e fale\./);
    await talk(p);
    assert.doesNotMatch(text(p.view), /Não ouvi nada/);
    browser.mic.hears(1);
    await finish(p);
    assert.ok(text(p.view).includes(APP.naoTranscreveu));
  });

  it("Cancelar e sair da Conversa fecham o microfone sem mandar nada", async () => {
    const p = await open();
    await talk(p);
    click(p.view, /^Cancelar/);
    assert.deepEqual([browser.mic.open, p._chatState().rec], [0, null]);
    await talk(p);
    p._chatStop();
    assert.deepEqual([browser.mic.open, p._chatState().rec, p.sent], [0, null, undefined]);
    p._chatStop();
    p._setChat({ rec: "on" });
    await p._chatMic();
    assert.equal(p._chatState().rec, null, "a gravação que já tinha parado");
  });

  it("no tempo do Falar por até, para e manda sozinho", async () => {
    const p = await open(undefined, { voiceText: { text: "comprei pão" } });
    p._app_.falar_minutos = 1;
    await talk(p);
    browser.mic.hears(1);
    mock.timers.tick(60000);
    await settle();
    assert.deepEqual([browser.mic.open, p.sent.messages.at(-1).text], [0, "comprei pão"]);
  });

  it("bloqueado, diz como liberar; fechado antes de abrir, não fica ligado; e sem microfone, não há botão", async () => {
    const p = await open();
    p._chatMic();
    p._chatMic();
    p._chatMicCancel();
    await settle();
    assert.equal(browser.mic.open, 0);
    device({ mediaDevices: { getUserMedia: async () => Promise.reject(Object.assign(new Error("x"), { name: "NotFoundError" })) } });
    await talk(p);
    assert.match(text(p.view), /Não achei um microfone neste aparelho\./);
    device({});
    assert.ok(!labels(p.view).includes("Falar"));
  });
});
