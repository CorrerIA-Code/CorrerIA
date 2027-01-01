// MemorIA: a tela do Gravar conversa (record.js), o microfone que manda o som aos poucos (recorder.js) e a janela de cadastro de outro app
// (other-app.js), com um microfone e uma página inventados.
import { afterEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, text } from "./_lit.mjs";

const { html, nothing } = await import("../frontend/vendor/lit-all.min.js");
const listeners = new Map();
globalThis.window = Object.assign(globalThis.window || {}, {
  addEventListener: (k, f) => listeners.set(k, f), removeEventListener: (k, f) => listeners.get(k) === f && listeners.delete(k),
});
globalThis.location = { origin: "http://ha.local", href: "http://ha.local/app/memoria/" };
globalThis.document = Object.assign(globalThis.document || {}, { visibilityState: "visible", addEventListener: window.addEventListener, removeEventListener: window.removeEventListener });
const band = { readyState: "live", stop() { this.readyState = "ended"; } };
let micFailure = null;
const lockList = [];
Object.defineProperty(globalThis, "navigator", {
  configurable: true,
  value: {
    mediaDevices: { getUserMedia: async () => { if (micFailure) throw micFailure; band.readyState = "live"; return { getTracks: () => [band] }; } },
    wakeLock: { request: async () => { const t = { release: () => lockList.splice(lockList.indexOf(t), 1) }; lockList.push(t); return t; } },
  },
});
let no = null;
window.AudioContext = class {
  constructor() { this.sampleRate = 48000; this.state = "running"; }
  createMediaStreamSource() { return { connect() {}, disconnect() {} }; }
  createScriptProcessor() { return (no = { connect() {}, disconnect() {} }); }
  close() { this.state = "closed"; return Promise.resolve(); }
};
/** `s` segundos de som no microfone inventado (48 kHz). */
const speech = (s, v = 0.5) => no.onaudioprocess && no.onaudioprocess({ inputBuffer: { getChannelData: () => new Float32Array(Math.round(s * 48000)).fill(v) } });
const occasion = () => new Promise((ok) => setTimeout(ok, 0));

const { VoiceRecorder } = await import("../frontend/src/components/recorder.js");
const { WriteMixin } = await import("../frontend/src/screens/record.js");
const { OtherAppMixin, visibleHeight } = await import("../frontend/src/screens/other-app.js");
const { buildSheet } = await import("../rootfs/app/ai/conversation-page.js");
const error = (code, message = "Não deu.", more = {}) => Object.assign(new Error(message), { code }, more);

describe("o microfone que manda aos poucos", () => {
  it("cada pedaço vai em ordem, em 16 kHz, e o que não foi espera", async () => {
    const wasDone = [];
    let falls = null;
    const g = new VoiceRecorder(() => {}, async (pos, b) => { if (falls) throw falls; wasDone.push([pos, b.length]); });
    await g.start();
    speech(1);
    g.drain();
    await g.envia();
    assert.deepEqual(wasDone, [[0, 32000]]);
    falls = error("disconnected");
    speech(2);
    g.drain();
    await assert.rejects(g.envia(), { code: "disconnected" });
    speech(1);
    g.drain();
    falls = null;
    await Promise.all([g.envia(), g.envia()]);
    assert.deepEqual(wasDone.slice(1), [[32000, 64000], [96000, 32000]]);
    assert.equal(g.seconds(), 4);
    falls = error("falta", "Falta um pedaço.", { tem: 64000 });
    speech(1);
    g.drain();
    await assert.rejects(g.envia());
    falls = null;
    await g.envia();
    assert.deepEqual(wasDone.at(-1), [64000, 32000], "continua de onde o servidor está");
    g.cancel();
  });

  it("um pedaço comprido vai repartido; o resto que não dá um ponto inteiro espera", async () => {
    const wasDone = [];
    const g = new VoiceRecorder(null, async (pos, b) => void wasDone.push(b.length));
    await g.start();
    speech(70);
    g.drain();
    await g.envia();
    assert.deepEqual(wasDone, [960000, 960000, 320000]);
    no.onaudioprocess({ inputBuffer: { getChannelData: () => new Float32Array(4) } });
    g.drain();
    assert.equal(g.sobra.length, 1);
    g.fecha();
    assert.equal(g.stream, null);
  });

  it("parou: a faixa que acabou ou nada novo há 4 segundos; o Continuar segue contando", async () => {
    const g = new VoiceRecorder(null, async () => {});
    assert.equal(g.parou(), true, "nem começou");
    await g.start();
    speech(1);
    assert.equal(g.parou(), false);
    g.ouvido.em -= 5000;
    assert.equal(g.parou(), true);
    speech(1);
    assert.equal(g.parou(), false);
    band.readyState = "ended";
    assert.equal(g.parou(), true);
    await g.continues();
    assert.equal(g.parou(), false);
    speech(1);
    assert.equal(g.seconds(), 3);
    g.cancel();
  });
});

const SHEET = buildSheet({ titulo: "Consulta da Ana", resumo: "- Ok.", fazer: [{ texto: "Voltar na consulta", data: "2027-01-08", hora: "15:30" }, { texto: "Tomar o xarope" }], falas: [] });
class End { disconnectedCallback() { this.saiu = true; } _renderTodayInNow() { return "TODAY"; } _requestClose() { this._closeSheet(); } }
function screen(o = {}) {
  const t = new (WriteMixin(OtherAppMixin(End)))();
  return Object.assign(t, {
    avisos: [], pedidos: [], _recording: { da: true, aviso: "O áudio vai para o Google.", gravacoes: [], janelas: { cronologia: "/c", resolvia: "/r" } }, _opcoes: { gravar_on: true }, _esperaGravar: 1,
    _app: (k, d) => (k in t._opcoes ? t._opcoes[k] : d), _aiEff: () => t._ai || { ready: true }, _blocks: () => t._blocos || [{ id: "b1", name: "Saúde" }, { id: "b2", name: "Escola" }], _defaultTarget: () => "b1", _cv: () => "",
    _page: (id) => (id === "f1" ? (t._sheetOwn ||= { id, block: "b1", text: SHEET }) : null), _putSheet: (p) => (t._sheetOwn = p), _openPage: (...a) => t.pedidos.push(["abre", ...a]), _dateTime: () => "27/12/2026 às 14:05",
    _openSheet: async (s, f) => { t._sheet = s; t._form = f; }, _openSubSheet: (s, f) => { t._sheet = s; t._form = f; }, _closeSheet: async () => { t._sheet = null; t._form = null; }, _setForm: (f) => (t._form = { ...t._form, ...f }),
    _openConfirm: (c) => { t._sheet = "confirm"; t.confirma = c; }, _sheetHead: (n) => html`<h3>${n}</h3>`, _secHead: (ic, n, d) => html`<h2>${n}</h2><p>${d}</p>`, _showToast: (x) => t.avisos.push(x), _haptic() {}, _fullOn: () => false,
    _switch: (on, label, ev) => html`<button aria-label=${label} @click=${() => ev({ target: { checked: !on } })}></button>`, _saveSettings: (s) => t.pedidos.push(["opcoes", s]), requestUpdate() {},
    api: {
      gravarComecar: async (b) => { if (t.falhaComecar) throw t.falhaComecar; t.pedidos.push(["comecar", b]); return { id: "g1" }; },
      gravarSom: async (id, pos, b) => { if (t.falhaSom) throw t.falhaSom; t.pedidos.push(["som", id, pos, b.length]); return { tem: t.tem || pos + b.length }; },
      gravarEscrever: async (id) => { if (t.falhaEscrever) throw t.falhaEscrever; t.pedidos.push(["escrever", id]); },
      gravarApagar: async (id) => { t.pedidos.push(["apagar", id]); if (t.falhaApagar) throw t.falhaApagar; },
      checkLine: async (...a) => { if (t.falhaLinha) throw t.falhaLinha; t.pedidos.push(["linha", ...a]); return { id: "f1", block: "b1", text: SHEET.replace("☐ Voltar", "☑ Voltar").replace("15:30", "15:30 (na agenda)") }; },
    },
    ...o,
  });
}
const openOnes = [];
afterEach(() => {
  micFailure = null;
  for (const t of openOnes.splice(0)) if (t._grav) t.disconnectedCallback();
});
async function isRecording(o) {
  const t = screen(o);
  openOnes.push(t);
  await t._openRecord("b2");
  click(t._renderRecord(), "Começar a gravar");
  await occasion();
  await occasion();
  return t;
}

describe("o Gravar conversa", () => {
  it("só com a chave ligada, o CorrerIA que separa as vozes e a IA; nunca na janela de outro app", () => {
    assert.equal(screen()._hasSave(), true);
    for (const o of [{ _opcoes: {} }, { _recording: null }, { _recording: { da: false } }, { _ai: { ready: false, off: true } }, { janela: {} }]) assert.equal(screen(o)._hasSave(), false);
  });

  it("a chave no Falar: o que ela faz, para onde o áudio vai e o que falta", () => {
    const t = screen({ _opcoes: {} });
    assert.doesNotMatch(text(t._renderRecordToggle()), /Google/);
    click(t._renderRecordToggle(), "Gravar conversa");
    t._opcoes = { gravar_on: true };
    assert.match(text(t._renderRecordToggle()), /Avise quem vai ser gravado\. O áudio vai para o Google\./);
    click(t._renderRecordToggle(), "Gravar conversa");
    assert.deepEqual(t.pedidos, [["opcoes", { app: { gravar_on: true } }], ["opcoes", { app: { gravar_on: null } }]]);
    t._recording.da = false;
    assert.match(text(t._renderRecordToggle()), /Falta a chave do Gemini no CorrerIA/);
  });

  it("escolhe o bloco, avisa e começa; com um bloco só, sem a escolha", async () => {
    const t = screen();
    await t._openRecord();
    assert.match(text(t._renderRecord()), /Avise quem vai ser gravado[^]*Saúde[^]*Escola/);
    click(t._renderRecord(), "Escola");
    assert.equal(t._form.target, "b2");
    t._blocos = [{ id: "b1", name: "Saúde" }];
    assert.doesNotMatch(text(t._renderRecord()), /No bloco/);
  });

  it("grava, manda, e a janela fechada não para a gravação", async () => {
    const t = await isRecording();
    assert.deepEqual(t.pedidos, [["comecar", "b2"]]);
    assert.equal(lockList.length, 1, "a tela acesa");
    speech(3);
    for (let i = 0; i < 5; i++) t._recTick(t._grav);
    await occasion();
    assert.deepEqual(t.pedidos.at(-1), ["som", "g1", 0, 96000]);
    assert.match(text(t._renderRecord()), /Gravando 0:03 [^]*a gravação continua/);
    await t._closeSheet();
    assert.match(text(t._renderRecordStrip()), /Gravando 0:03/);
    click(t._renderRecordStrip(), /Gravando/);
    assert.equal(t._sheet, "gravar");
    assert.equal(listeners.has("beforeunload"), true);
    let held = false;
    listeners.get("beforeunload")({ preventDefault: () => (held = true) });
    assert.equal(held, true);
    listeners.get("visibilitychange")();
    speech(2);
    click(t._renderRecord(), "Pronto");
    assert.match(text(t._renderRecord()), /Guardando a gravação…/);
    assert.match(text(t._renderRecordStrip()), /Guardando/);
    await new Promise((ok) => setTimeout(ok, 20));
    assert.deepEqual(t.pedidos.slice(-2), [["som", "g1", 96000, 64000], ["escrever", "g1"]]);
    assert.deepEqual([t._grav, t._sheet, band.readyState, listeners.has("beforeunload")], [null, null, "ended", false]);
    assert.match(t.avisos.at(-1), /^Escrevendo a folha\./);
    assert.equal(t._renderRecordStrip(), nothing);
  });

  it("sem a rede: diz, guarda e manda quando ela volta, também no Pronto", async () => {
    const t = await isRecording();
    t.falhaSom = error("disconnected");
    speech(1);
    for (let i = 0; i < 5; i++) t._recTick(t._grav);
    await occasion();
    assert.match(text(t._renderRecord()), /Sem conexão\. O áudio espera neste aparelho\./);
    const end = t._finishSave();
    t._finishSave(); // dois toques
    await new Promise((ok) => setTimeout(ok, 10));
    assert.ok(t._grav, "espera a rede");
    t.falhaSom = null;
    await end;
    assert.deepEqual(t.pedidos.slice(-2), [["som", "g1", 0, 32000], ["escrever", "g1"]]);
  });

  it("o microfone parou: a janela e a faixa dizem, e o Continuar segue", async () => {
    const t = await isRecording();
    speech(1);
    t._recTick(t._grav);
    band.readyState = "ended";
    t._recTick(t._grav);
    assert.match(text(t._renderRecord()), /A gravação parou 0:01[^]*Toque em Continuar/);
    assert.match(text(t._renderRecordStrip()), /A gravação parou/);
    micFailure = Object.assign(new Error("x"), { name: "NotReadableError" });
    await t._keepRecording();
    assert.match(t.avisos.at(-1), /outro app/);
    micFailure = null;
    click(t._renderRecord(), "Continuar");
    await occasion();
    assert.equal(t._grav.parou, false);
    speech(1);
    t._recTick(t._grav);
    assert.equal(t._grav.secs, 2);
  });

  it("descartar pergunta; fechada em outro aparelho, diz; 2 horas, termina sozinha; nada ouvido, sai", async () => {
    let t = await isRecording();
    speech(1);
    t._recTick(t._grav);
    click(t._renderRecord(), "Descartar a gravação");
    assert.match(t.confirma.text, /^1 segundo de conversa sai sem virar folha\.$/);
    await t.confirma.run();
    await occasion();
    assert.deepEqual([t._grav, t.pedidos.at(-1)], [null, ["apagar", "g1"]]);

    t = await isRecording();
    t.falhaSom = error("gone");
    speech(1);
    for (let i = 0; i < 5; i++) t._recTick(t._grav);
    await occasion();
    assert.deepEqual([t._grav, t.avisos.at(-1)], [null, "Esta gravação foi fechada em outro aparelho."]);

    t = await isRecording();
    t._grav.max = 2;
    speech(2);
    t._recTick(t._grav);
    await new Promise((ok) => setTimeout(ok, 10));
    assert.deepEqual(t.pedidos.at(-1), ["escrever", "g1"]);

    t = await isRecording();
    t.falhaEscrever = error("invalid_format", "Não ouvi nada.");
    await t._finishSave();
    assert.deepEqual([t.avisos.at(-1), t.pedidos.at(-1)], ["Não ouvi nada.", ["apagar", "g1"]]);
  });

  it("não começou: o microfone bloqueado, o servidor que recusa e quem desistiu", async () => {
    micFailure = Object.assign(new Error("x"), { name: "NotAllowedError" });
    let t = await isRecording();
    assert.equal(t._grav, undefined);
    assert.match(text(t._renderRecord()), /O microfone está bloqueado/);
    micFailure = null;
    t = await isRecording({ falhaComecar: error("sem_espaco", "Pouco espaço livre.") });
    assert.match(text(t._renderRecord()), /Pouco espaço livre\./);
    assert.equal(band.readyState, "ended", "o microfone foi solto");
    t = screen();
    await t._openRecord();
    const goes = t._startsRecording();
    t._startsRecording(); // dois toques
    await t._closeSheet();
    await goes;
    assert.deepEqual([t._grav, t.pedidos], [undefined, []]);
  });
});

describe("os cartões no Agora", () => {
  const G = (o) => ({ id: "g9", bloco: "b1", uid: "u", em: 1, segundos: 1920, ...o });
  const with_ = (o, more) => screen({ _recording: { da: true, gravacoes: [G(o)], janelas: { cronologia: "/c", resolvia: "/r" } }, ...more });

  it("cada estado com o que dá para fazer, e o número do Agora", async () => {
    let t = with_({ estado: "escrevendo", parte: 1, partes: 4 });
    assert.match(text(t._renderTodayInNow()), /Escrevendo a folha… Conversa de 27\/12\/2026 às 14:05, 32 min\. Parte 2 de 4\. TODAY/);
    assert.equal(t._pendingRecordings(), 0);
    t = with_({ estado: "gravando", segundos: 0 });
    assert.match(text(t._renderTodayInNow()), /Gravando em outra tela Conversa de 27\/12\/2026 às 14:05\./);
    t = with_({ estado: "falhou", erro: "Os pedidos de hoje acabaram." });
    assert.equal(t._pendingRecordings(), 1);
    assert.match(text(t._renderTodayInNow()), /A folha não saiu[^]*Os pedidos de hoje acabaram\./);
    click(t._renderTodayInNow(), "Tentar de novo");
    t.falhaEscrever = error("x", "Não deu.");
    await t._writeRecording("g9");
    assert.deepEqual([t.pedidos, t.avisos], [[["escrever", "g9"]], ["Não deu."]]);
    click(t._renderTodayInNow(), "Apagar a gravação");
    t.falhaApagar = error("x", "Sem conexão.");
    await t.confirma.run();
    await occasion();
    assert.deepEqual([t.pedidos.at(-1), t.avisos.at(-1)], [["apagar", "g9"], "Sem conexão."]);
    t = with_({ estado: "falhou", erro: "Não ouvi nenhuma fala nesta gravação.", vazia: true });
    assert.doesNotMatch(text(t._renderTodayInNow()), /Tentar de novo/);
    assert.equal(text(with_({ estado: "parada" }, { _fullOn: () => true })._renderTodayInNow()), "TODAY", "na Tela cheia, não");
  });

  it("quanto durou, arredondado para o minuto, sem «60 min»", () => {
    const says = (segundos) => /às 14:05, ([^.]*)\./.exec(text(with_({ estado: "escrevendo", segundos })._renderTodayInNow()))[1];
    assert.deepEqual([1, 45, 60, 1920, 3580, 3600, 5400, 7180].map(says), ["1 segundo", "45 segundos", "1 min", "32 min", "1 h 0 min", "1 h 0 min", "1 h 30 min", "2 h 0 min"]);
  });

  it("a que parou: continua no mesmo som ou vira folha", async () => {
    const t = with_({ estado: "parada" }, { tem: 64000 });
    openOnes.push(t);
    click(t._renderTodayInNow(), "Escrever a folha");
    click(t._renderTodayInNow(), "Continuar");
    await new Promise((ok) => setTimeout(ok, 10));
    assert.deepEqual(t.pedidos, [["escrever", "g9"], ["som", "g9", 0, 0]]);
    assert.deepEqual([t._grav.id, t._grav.rec.pos, t._grav.rec.seconds()], ["g9", 64000, 2]);
    assert.equal(t._recordings().length, 0, "a daqui é a faixa que mostra");
  });

  it("a pronta: abre a folha e sai; o que fazer, sem sair", () => {
    const t = with_({ estado: "pronta", page: "f1", nome: "Consulta da Ana" });
    assert.match(text(t._renderTodayInNow()), /Consulta da Ana/);
    click(t._renderTodayInNow(), "O que fazer");
    assert.deepEqual([t._sheet, t.pedidos], ["fazer", []]);
    click(t._renderTodayInNow(), "Abrir a folha");
    assert.deepEqual(t.pedidos, [["abre", "b1", "f1"], ["apagar", "g9"]]);
    t._sheetOwn = { ...t._sheetOwn, block: "b2" };
    click(t._renderTodayInNow(), "Abrir a folha");
    assert.deepEqual(t.pedidos.at(-2), ["abre", "b2", "f1"], "mudada de bloco, abre no bloco em que está");
    const without = with_({ estado: "pronta", page: "outra", nome: "X" });
    click(without._renderTodayInNow(), "Abrir a folha");
    assert.match(without.avisos[0], /foi apagada/);
  });
});

describe("O que fazer", () => {
  const board = { contentWindow: { mandou: [], postMessage(m) { this.mandou.push(m); } }, contentDocument: null };
  const says = (newItem, more = {}) => listeners.get("message")({ source: board.contentWindow, origin: location.origin, data: { novo: newItem }, ...more });
  const opened = () => { const t = screen({ renderRoot: { querySelector: () => board } }); t._openMake("f1"); return t; };

  it("cada linha com os apps que aceitam; sem nenhum, a opção some", () => {
    const t = opened();
    assert.match(text(t._renderMake()), /Voltar na consulta 08\/01\/2027 às 15:30 Pôr na agenda Virar remédio Virar tarefa Tomar o xarope/);
    t._recording.janelas.cronologia = "";
    assert.doesNotMatch(text(t._renderMake()), /Pôr na agenda/);
    assert.equal(t._hasTodo(t._page("f1")), true);
    t._recording.janelas.resolvia = "";
    assert.equal(t._hasTodo(t._page("f1")), false);
    assert.equal(screen()._hasTodo(null), false);
    t._sheetOwn = { id: "f1", text: "nada" };
    assert.match(text(t._renderMake()), /não tem mais nada/);
  });

  it("a janela do outro app abre preenchida; salva, a linha fica marcada e volta para a lista", async () => {
    const t = opened();
    click(t._renderMake(), "Pôr na agenda: Voltar na consulta");
    assert.equal(t._outro.url, "/c/?novo=evento&janela=1&nome=Voltar+na+consulta&data=2027-01-08&hora=15%3A30");
    assert.match(text(t._renderOther()), /Abrindo a CronologIA…/);
    says("pronto", { origin: "http://outro" });
    assert.equal(t._outro.pronto, false, "de outra origem não vale");
    says("pronto");
    assert.equal(t._outro.pronto, true);
    says("adicionado");
    says("salvo");
    await occasion();
    assert.deepEqual(t.pedidos, [["linha", "f1", 6, "Voltar na consulta: 08/01/2027 às 15:30", true, "evento"]], "uma vez só");
    assert.deepEqual([t._sheet, t._outro, listeners.has("message")], ["fazer", null, false]);
    assert.match(text(t._renderMake()), /Voltar na consulta 08\/01\/2027 às 15:30 Na agenda Tomar o xarope/);
    t.falhaLinha = error("changed", "Esta linha mudou.");
    click(t._renderMake(), "Virar tarefa: Tomar o xarope");
    assert.equal(t._outro.url, "/r/?novo=item&janela=1&nome=Tomar+o+xarope");
    says("salvo");
    await occasion();
    assert.equal(t.avisos.at(-1), "Salvo em ResolvIA. A linha da folha não foi marcada: Esta linha mudou.");
  });

  it("o X e o Voltar pedem o fechar a ela; antes do pronto, fecha direto", () => {
    let wasDone = 0;
    globalThis.history = { forward: () => wasDone++ };
    const t = opened();
    assert.equal(t._otherPop(), false, "nada aberto");
    click(t._renderMake(), "Virar remédio: Tomar o xarope");
    t._requestClose();
    assert.equal(t._sheet, "fazer");
    t._requestClose();
    assert.equal(t._sheet, null, "a de sempre");
    t._openMake("f1");
    click(t._renderMake(), "Virar remédio: Tomar o xarope");
    says("pronto");
    t._requestClose();
    assert.deepEqual([board.contentWindow.mandou.at(-1), t._sheet], [{ novo: "fechar", fora: true }, "outro"]);
    // um link espera a janela fechar: ela diz se a pessoa ficou, e o link é esquecido
    let forgot = 0;
    t._forgetsLink = () => forgot++;
    t._requestClose({ link: true });
    says("continua");
    assert.deepEqual([board.contentWindow.mandou.at(-1), forgot, t._sheet], [{ novo: "fechar", link: true }, 1, "outro"]);
    assert.equal(t._otherPop(), true);
    assert.equal(t._otherPop(), true, "o forward que ele mesmo pediu");
    assert.equal(wasDone, 1);
    says("fechou");
    assert.deepEqual([t._sheet, t.pedidos], ["fazer", []]);
    t._otherEnd({ fim: true });
    assert.equal(t._renderOther(), nothing);
  });

  it("sem o pronto em 10 segundos, desiste e diz", (ctx) => {
    ctx.mock.timers.enable({ apis: ["setTimeout", "setInterval"] });
    const t = opened();
    click(t._renderMake(), "Virar tarefa: Tomar o xarope");
    ctx.mock.timers.tick(10000);
    assert.deepEqual([t._sheet, t.avisos], ["fazer", ["ResolvIA não abriu. Tente de novo."]]);
    click(t._renderMake(), "Virar tarefa: Tomar o xarope");
    says("pronto");
    const s = { getClientRects: () => [1], scrollHeight: 500, clientHeight: 400 };
    board.contentDocument = { body: { children: [{ shadowRoot: { querySelectorAll: () => [s] } }] } };
    ctx.mock.timers.tick(250);
    assert.equal(t._outro.alt, 500);
    ctx.mock.timers.tick(250);
    t._sheet = null; // a tela saiu daqui por outro caminho
    ctx.mock.timers.tick(250);
    assert.deepEqual([t._outro, t._sheet], [null, null]);
    board.contentDocument = null;
  });

  it("a altura de dentro do quadro", () => {
    assert.equal(visibleHeight(null), 0);
    assert.equal(visibleHeight({ get contentDocument() { throw new Error("outra origem"); } }), 0);
    const doc = (l) => ({ contentDocument: { body: { children: [] }, querySelectorAll: () => l } });
    assert.equal(visibleHeight(doc([])), 0);
    globalThis.getComputedStyle = () => ({ paddingBottom: "20px", borderBottomWidth: "1px" });
    const box = (top, bottom) => ({ getBoundingClientRect: () => ({ top, bottom, height: bottom - top }), getClientRects: () => [1] });
    assert.equal(visibleHeight(doc([{ ...box(100, 900), scrollHeight: 800, clientHeight: 800, children: [box(110, 300), box(0, 0)] }])), 221);
  });
});
