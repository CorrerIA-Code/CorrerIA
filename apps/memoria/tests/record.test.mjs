// MemorIA: a tela do Gravar conversa (record.js), o microfone que manda o som aos poucos (recorder.js) e a janela de cadastro de outro app
// (other-app.js), com um microfone e uma página inventados.
import { afterEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, text } from "./_lit.mjs";

const { html, nothing } = await import("../frontend/vendor/lit-all.min.js");
const ouvintes = new Map();
globalThis.window = Object.assign(globalThis.window || {}, {
  addEventListener: (k, f) => ouvintes.set(k, f), removeEventListener: (k, f) => ouvintes.get(k) === f && ouvintes.delete(k),
});
globalThis.location = { origin: "http://ha.local", href: "http://ha.local/app/memoria/" };
globalThis.document = Object.assign(globalThis.document || {}, { visibilityState: "visible", addEventListener: window.addEventListener, removeEventListener: window.removeEventListener });
const faixa = { readyState: "live", stop() { this.readyState = "ended"; } };
let micFalha = null;
const travas = [];
Object.defineProperty(globalThis, "navigator", {
  configurable: true,
  value: {
    mediaDevices: { getUserMedia: async () => { if (micFalha) throw micFalha; faixa.readyState = "live"; return { getTracks: () => [faixa] }; } },
    wakeLock: { request: async () => { const t = { release: () => travas.splice(travas.indexOf(t), 1) }; travas.push(t); return t; } },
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
const fala = (s, v = 0.5) => no.onaudioprocess && no.onaudioprocess({ inputBuffer: { getChannelData: () => new Float32Array(Math.round(s * 48000)).fill(v) } });
const vez = () => new Promise((ok) => setTimeout(ok, 0));

const { Gravador } = await import("../frontend/src/components/recorder.js");
const { GravarMixin } = await import("../frontend/src/screens/record.js");
const { OutroAppMixin, alturaDentro } = await import("../frontend/src/screens/other-app.js");
const { montarFolha } = await import("../rootfs/app/ai/conversation-page.js");
const erro = (code, message = "Não deu.", mais = {}) => Object.assign(new Error(message), { code }, mais);

describe("o microfone que manda aos poucos", () => {
  it("cada pedaço vai em ordem, em 16 kHz, e o que não foi espera", async () => {
    const foi = [];
    let cai = null;
    const g = new Gravador(() => {}, async (pos, b) => { if (cai) throw cai; foi.push([pos, b.length]); });
    await g.start();
    fala(1);
    g.drena();
    await g.envia();
    assert.deepEqual(foi, [[0, 32000]]);
    cai = erro("disconnected");
    fala(2);
    g.drena();
    await assert.rejects(g.envia(), { code: "disconnected" });
    fala(1);
    g.drena();
    cai = null;
    await Promise.all([g.envia(), g.envia()]);
    assert.deepEqual(foi.slice(1), [[32000, 64000], [96000, 32000]]);
    assert.equal(g.seconds(), 4);
    cai = erro("falta", "Falta um pedaço.", { tem: 64000 });
    fala(1);
    g.drena();
    await assert.rejects(g.envia());
    cai = null;
    await g.envia();
    assert.deepEqual(foi.at(-1), [64000, 32000], "continua de onde o servidor está");
    g.cancel();
  });

  it("um pedaço comprido vai repartido; o resto que não dá um ponto inteiro espera", async () => {
    const foi = [];
    const g = new Gravador(null, async (pos, b) => void foi.push(b.length));
    await g.start();
    fala(70);
    g.drena();
    await g.envia();
    assert.deepEqual(foi, [960000, 960000, 320000]);
    no.onaudioprocess({ inputBuffer: { getChannelData: () => new Float32Array(4) } });
    g.drena();
    assert.equal(g.sobra.length, 1);
    g.fecha();
    assert.equal(g.stream, null);
  });

  it("parou: a faixa que acabou ou nada novo há 4 segundos; o Continuar segue contando", async () => {
    const g = new Gravador(null, async () => {});
    assert.equal(g.parou(), true, "nem começou");
    await g.start();
    fala(1);
    assert.equal(g.parou(), false);
    g.ouvido.em -= 5000;
    assert.equal(g.parou(), true);
    fala(1);
    assert.equal(g.parou(), false);
    faixa.readyState = "ended";
    assert.equal(g.parou(), true);
    await g.continua();
    assert.equal(g.parou(), false);
    fala(1);
    assert.equal(g.seconds(), 3);
    g.cancel();
  });
});

const FOLHA = montarFolha({ titulo: "Consulta da Ana", resumo: "- Ok.", fazer: [{ texto: "Voltar na consulta", data: "2027-01-08", hora: "15:30" }, { texto: "Tomar o xarope" }], falas: [] });
class Fim { disconnectedCallback() { this.saiu = true; } _renderHojeNoAgora() { return "HOJE"; } _fechar() { this._closeSheet(); } }
function tela(o = {}) {
  const t = new (GravarMixin(OutroAppMixin(Fim)))();
  return Object.assign(t, {
    avisos: [], pedidos: [], _gravar: { da: true, aviso: "O áudio vai para o Google.", gravacoes: [], janelas: { cronologia: "/c", resolvia: "/r" } }, _opcoes: { gravar_on: true }, _esperaGravar: 1,
    _app: (k, d) => (k in t._opcoes ? t._opcoes[k] : d), _aiEff: () => t._ai || { ready: true }, _blocks: () => t._blocos || [{ id: "b1", name: "Saúde" }, { id: "b2", name: "Escola" }], _defaultTarget: () => "b1", _cv: () => "",
    _page: (id) => (id === "f1" ? (t._folha ||= { id, block: "b1", text: FOLHA }) : null), _poeFolha: (p) => (t._folha = p), _openPage: (...a) => t.pedidos.push(["abre", ...a]), _dateTime: () => "27/12/2026 às 14:05",
    _openSheet: async (s, f) => { t._sheet = s; t._form = f; }, _openSubSheet: (s, f) => { t._sheet = s; t._form = f; }, _closeSheet: async () => { t._sheet = null; t._form = null; }, _setForm: (f) => (t._form = { ...t._form, ...f }),
    _openConfirm: (c) => { t._sheet = "confirm"; t.confirma = c; }, _sheetHead: (n) => html`<h3>${n}</h3>`, _secHead: (ic, n, d) => html`<h2>${n}</h2><p>${d}</p>`, _showToast: (x) => t.avisos.push(x), _haptic() {}, _fullOn: () => false,
    _switch: (on, rotulo, ev) => html`<button aria-label=${rotulo} @click=${() => ev({ target: { checked: !on } })}></button>`, _saveSettings: (s) => t.pedidos.push(["opcoes", s]), requestUpdate() {},
    api: {
      gravarComecar: async (b) => { if (t.falhaComecar) throw t.falhaComecar; t.pedidos.push(["comecar", b]); return { id: "g1" }; },
      gravarSom: async (id, pos, b) => { if (t.falhaSom) throw t.falhaSom; t.pedidos.push(["som", id, pos, b.length]); return { tem: t.tem || pos + b.length }; },
      gravarEscrever: async (id) => { if (t.falhaEscrever) throw t.falhaEscrever; t.pedidos.push(["escrever", id]); },
      gravarApagar: async (id) => { t.pedidos.push(["apagar", id]); if (t.falhaApagar) throw t.falhaApagar; },
      checkLine: async (...a) => { if (t.falhaLinha) throw t.falhaLinha; t.pedidos.push(["linha", ...a]); return { id: "f1", block: "b1", text: FOLHA.replace("☐ Voltar", "☑ Voltar").replace("15:30", "15:30 (na agenda)") }; },
    },
    ...o,
  });
}
const abertas = [];
afterEach(() => {
  micFalha = null;
  for (const t of abertas.splice(0)) if (t._grav) t.disconnectedCallback();
});
async function gravando(o) {
  const t = tela(o);
  abertas.push(t);
  await t._openGravar("b2");
  click(t._renderGravar(), "Começar a gravar");
  await vez();
  await vez();
  return t;
}

describe("o Gravar conversa", () => {
  it("só com a chave ligada, o CorrerIA que separa as vozes e a IA; nunca na janela de outro app", () => {
    assert.equal(tela()._temGravar(), true);
    for (const o of [{ _opcoes: {} }, { _gravar: null }, { _gravar: { da: false } }, { _ai: { ready: false, off: true } }, { janela: {} }]) assert.equal(tela(o)._temGravar(), false);
  });

  it("a chave no Falar: o que ela faz, para onde o áudio vai e o que falta", () => {
    const t = tela({ _opcoes: {} });
    assert.doesNotMatch(text(t._renderChaveGravar()), /Google/);
    click(t._renderChaveGravar(), "Gravar conversa");
    t._opcoes = { gravar_on: true };
    assert.match(text(t._renderChaveGravar()), /Avise quem vai ser gravado\. O áudio vai para o Google\./);
    click(t._renderChaveGravar(), "Gravar conversa");
    assert.deepEqual(t.pedidos, [["opcoes", { app: { gravar_on: true } }], ["opcoes", { app: { gravar_on: null } }]]);
    t._gravar.da = false;
    assert.match(text(t._renderChaveGravar()), /Falta a chave do Gemini no CorrerIA/);
  });

  it("escolhe o bloco, avisa e começa; com um bloco só, sem a escolha", async () => {
    const t = tela();
    await t._openGravar();
    assert.match(text(t._renderGravar()), /Avise quem vai ser gravado[^]*Saúde[^]*Escola/);
    click(t._renderGravar(), "Escola");
    assert.equal(t._form.target, "b2");
    t._blocos = [{ id: "b1", name: "Saúde" }];
    assert.doesNotMatch(text(t._renderGravar()), /No bloco/);
  });

  it("grava, manda, e a janela fechada não para a gravação", async () => {
    const t = await gravando();
    assert.deepEqual(t.pedidos, [["comecar", "b2"]]);
    assert.equal(travas.length, 1, "a tela acesa");
    fala(3);
    for (let i = 0; i < 5; i++) t._gravTick(t._grav);
    await vez();
    assert.deepEqual(t.pedidos.at(-1), ["som", "g1", 0, 96000]);
    assert.match(text(t._renderGravar()), /Gravando 0:03 [^]*a gravação continua/);
    await t._closeSheet();
    assert.match(text(t._renderFaixaGravar()), /Gravando 0:03/);
    click(t._renderFaixaGravar(), /Gravando/);
    assert.equal(t._sheet, "gravar");
    assert.equal(ouvintes.has("beforeunload"), true);
    let segurou = false;
    ouvintes.get("beforeunload")({ preventDefault: () => (segurou = true) });
    assert.equal(segurou, true);
    ouvintes.get("visibilitychange")();
    fala(2);
    click(t._renderGravar(), "Pronto");
    assert.match(text(t._renderGravar()), /Guardando a gravação…/);
    assert.match(text(t._renderFaixaGravar()), /Guardando/);
    await new Promise((ok) => setTimeout(ok, 20));
    assert.deepEqual(t.pedidos.slice(-2), [["som", "g1", 96000, 64000], ["escrever", "g1"]]);
    assert.deepEqual([t._grav, t._sheet, faixa.readyState, ouvintes.has("beforeunload")], [null, null, "ended", false]);
    assert.match(t.avisos.at(-1), /^Escrevendo a folha\./);
    assert.equal(t._renderFaixaGravar(), nothing);
  });

  it("sem a rede: diz, guarda e manda quando ela volta, também no Pronto", async () => {
    const t = await gravando();
    t.falhaSom = erro("disconnected");
    fala(1);
    for (let i = 0; i < 5; i++) t._gravTick(t._grav);
    await vez();
    assert.match(text(t._renderGravar()), /Sem conexão\. O áudio espera neste aparelho\./);
    const fim = t._terminaGravar();
    t._terminaGravar(); // dois toques
    await new Promise((ok) => setTimeout(ok, 10));
    assert.ok(t._grav, "espera a rede");
    t.falhaSom = null;
    await fim;
    assert.deepEqual(t.pedidos.slice(-2), [["som", "g1", 0, 32000], ["escrever", "g1"]]);
  });

  it("o microfone parou: a janela e a faixa dizem, e o Continuar segue", async () => {
    const t = await gravando();
    fala(1);
    t._gravTick(t._grav);
    faixa.readyState = "ended";
    t._gravTick(t._grav);
    assert.match(text(t._renderGravar()), /A gravação parou 0:01[^]*Toque em Continuar/);
    assert.match(text(t._renderFaixaGravar()), /A gravação parou/);
    micFalha = Object.assign(new Error("x"), { name: "NotReadableError" });
    await t._seguirGravando();
    assert.match(t.avisos.at(-1), /outro app/);
    micFalha = null;
    click(t._renderGravar(), "Continuar");
    await vez();
    assert.equal(t._grav.parou, false);
    fala(1);
    t._gravTick(t._grav);
    assert.equal(t._grav.secs, 2);
  });

  it("descartar pergunta; fechada em outro aparelho, diz; 2 horas, termina sozinha; nada ouvido, sai", async () => {
    let t = await gravando();
    fala(1);
    t._gravTick(t._grav);
    click(t._renderGravar(), "Descartar a gravação");
    assert.match(t.confirma.text, /^1 segundo de conversa sai sem virar folha\.$/);
    await t.confirma.run();
    await vez();
    assert.deepEqual([t._grav, t.pedidos.at(-1)], [null, ["apagar", "g1"]]);

    t = await gravando();
    t.falhaSom = erro("gone");
    fala(1);
    for (let i = 0; i < 5; i++) t._gravTick(t._grav);
    await vez();
    assert.deepEqual([t._grav, t.avisos.at(-1)], [null, "Esta gravação foi fechada em outro aparelho."]);

    t = await gravando();
    t._grav.max = 2;
    fala(2);
    t._gravTick(t._grav);
    await new Promise((ok) => setTimeout(ok, 10));
    assert.deepEqual(t.pedidos.at(-1), ["escrever", "g1"]);

    t = await gravando();
    t.falhaEscrever = erro("invalid_format", "Não ouvi nada.");
    await t._terminaGravar();
    assert.deepEqual([t.avisos.at(-1), t.pedidos.at(-1)], ["Não ouvi nada.", ["apagar", "g1"]]);
  });

  it("não começou: o microfone bloqueado, o servidor que recusa e quem desistiu", async () => {
    micFalha = Object.assign(new Error("x"), { name: "NotAllowedError" });
    let t = await gravando();
    assert.equal(t._grav, undefined);
    assert.match(text(t._renderGravar()), /O microfone está bloqueado/);
    micFalha = null;
    t = await gravando({ falhaComecar: erro("sem_espaco", "Pouco espaço livre.") });
    assert.match(text(t._renderGravar()), /Pouco espaço livre\./);
    assert.equal(faixa.readyState, "ended", "o microfone foi solto");
    t = tela();
    await t._openGravar();
    const vai = t._comecaGravar();
    t._comecaGravar(); // dois toques
    await t._closeSheet();
    await vai;
    assert.deepEqual([t._grav, t.pedidos], [undefined, []]);
  });
});

describe("os cartões no Agora", () => {
  const G = (o) => ({ id: "g9", bloco: "b1", uid: "u", em: 1, segundos: 1920, ...o });
  const com = (o, mais) => tela({ _gravar: { da: true, gravacoes: [G(o)], janelas: { cronologia: "/c", resolvia: "/r" } }, ...mais });

  it("cada estado com o que dá para fazer, e o número do Agora", async () => {
    let t = com({ estado: "escrevendo", parte: 1, partes: 4 });
    assert.match(text(t._renderHojeNoAgora()), /Escrevendo a folha… Conversa de 27\/12\/2026 às 14:05, 32 min\. Parte 2 de 4\. HOJE/);
    assert.equal(t._gravacoesPendentes(), 0);
    t = com({ estado: "gravando", segundos: 0 });
    assert.match(text(t._renderHojeNoAgora()), /Gravando em outra tela Conversa de 27\/12\/2026 às 14:05\./);
    t = com({ estado: "falhou", erro: "Os pedidos de hoje acabaram." });
    assert.equal(t._gravacoesPendentes(), 1);
    assert.match(text(t._renderHojeNoAgora()), /A folha não saiu[^]*Os pedidos de hoje acabaram\./);
    click(t._renderHojeNoAgora(), "Tentar de novo");
    t.falhaEscrever = erro("x", "Não deu.");
    await t._escreveGravacao("g9");
    assert.deepEqual([t.pedidos, t.avisos], [[["escrever", "g9"]], ["Não deu."]]);
    click(t._renderHojeNoAgora(), "Apagar a gravação");
    t.falhaApagar = erro("x", "Sem conexão.");
    await t.confirma.run();
    await vez();
    assert.deepEqual([t.pedidos.at(-1), t.avisos.at(-1)], [["apagar", "g9"], "Sem conexão."]);
    t = com({ estado: "falhou", erro: "Não ouvi nenhuma fala nesta gravação.", vazia: true });
    assert.doesNotMatch(text(t._renderHojeNoAgora()), /Tentar de novo/);
    assert.equal(text(com({ estado: "parada" }, { _fullOn: () => true })._renderHojeNoAgora()), "HOJE", "na Tela cheia, não");
  });

  it("a que parou: continua no mesmo som ou vira folha", async () => {
    const t = com({ estado: "parada" }, { tem: 64000 });
    abertas.push(t);
    click(t._renderHojeNoAgora(), "Escrever a folha");
    click(t._renderHojeNoAgora(), "Continuar");
    await new Promise((ok) => setTimeout(ok, 10));
    assert.deepEqual(t.pedidos, [["escrever", "g9"], ["som", "g9", 0, 0]]);
    assert.deepEqual([t._grav.id, t._grav.rec.pos, t._grav.rec.seconds()], ["g9", 64000, 2]);
    assert.equal(t._gravacoes().length, 0, "a daqui é a faixa que mostra");
  });

  it("a pronta: abre a folha e sai; o que fazer, sem sair", () => {
    const t = com({ estado: "pronta", page: "f1", nome: "Consulta da Ana" });
    assert.match(text(t._renderHojeNoAgora()), /Consulta da Ana/);
    click(t._renderHojeNoAgora(), "O que fazer");
    assert.deepEqual([t._sheet, t.pedidos], ["fazer", []]);
    click(t._renderHojeNoAgora(), "Abrir a folha");
    assert.deepEqual(t.pedidos, [["abre", "b1", "f1"], ["apagar", "g9"]]);
    const sem = com({ estado: "pronta", page: "outra", nome: "X" });
    click(sem._renderHojeNoAgora(), "Abrir a folha");
    assert.match(sem.avisos[0], /foi apagada/);
  });
});

describe("O que fazer", () => {
  const quadro = { contentWindow: { mandou: [], postMessage(m) { this.mandou.push(m); } }, contentDocument: null };
  const diz = (novo, mais = {}) => ouvintes.get("message")({ source: quadro.contentWindow, origin: location.origin, data: { novo }, ...mais });
  const aberta = () => { const t = tela({ renderRoot: { querySelector: () => quadro } }); t._openFazer("f1"); return t; };

  it("cada linha com os apps que aceitam; sem nenhum, a opção some", () => {
    const t = aberta();
    assert.match(text(t._renderFazer()), /Voltar na consulta 08\/01\/2027 às 15:30 Pôr na agenda Virar remédio Virar tarefa Tomar o xarope/);
    t._gravar.janelas.cronologia = "";
    assert.doesNotMatch(text(t._renderFazer()), /Pôr na agenda/);
    assert.equal(t._temFazer(t._page("f1")), true);
    t._gravar.janelas.resolvia = "";
    assert.equal(t._temFazer(t._page("f1")), false);
    assert.equal(tela()._temFazer(null), false);
    t._folha = { id: "f1", text: "nada" };
    assert.match(text(t._renderFazer()), /não tem mais nada/);
  });

  it("a janela do outro app abre preenchida; salva, a linha fica marcada e volta para a lista", async () => {
    const t = aberta();
    click(t._renderFazer(), "Pôr na agenda: Voltar na consulta");
    assert.equal(t._outro.url, "/c/?novo=evento&janela=1&nome=Voltar+na+consulta&data=2027-01-08&hora=15%3A30");
    assert.match(text(t._renderOutro()), /Abrindo a CronologIA…/);
    diz("pronto", { origin: "http://outro" });
    assert.equal(t._outro.pronto, false, "de outra origem não vale");
    diz("pronto");
    assert.equal(t._outro.pronto, true);
    diz("adicionado");
    diz("salvo");
    await vez();
    assert.deepEqual(t.pedidos, [["linha", "f1", 6, "Voltar na consulta: 08/01/2027 às 15:30", true, "evento"]], "uma vez só");
    assert.deepEqual([t._sheet, t._outro, ouvintes.has("message")], ["fazer", null, false]);
    assert.match(text(t._renderFazer()), /Voltar na consulta 08\/01\/2027 às 15:30 Na agenda Tomar o xarope/);
    t.falhaLinha = erro("changed", "Esta linha mudou.");
    click(t._renderFazer(), "Virar tarefa: Tomar o xarope");
    assert.equal(t._outro.url, "/r/?novo=item&janela=1&nome=Tomar+o+xarope");
    diz("salvo");
    await vez();
    assert.equal(t.avisos.at(-1), "Salvo em ResolvIA. A linha da folha não foi marcada: Esta linha mudou.");
  });

  it("o X e o Voltar pedem o fechar a ela; antes do pronto, fecha direto", () => {
    let foi = 0;
    globalThis.history = { forward: () => foi++ };
    const t = aberta();
    assert.equal(t._outroPop(), false, "nada aberto");
    click(t._renderFazer(), "Virar remédio: Tomar o xarope");
    t._fechar();
    assert.equal(t._sheet, "fazer");
    t._fechar();
    assert.equal(t._sheet, null, "a de sempre");
    t._openFazer("f1");
    click(t._renderFazer(), "Virar remédio: Tomar o xarope");
    diz("pronto");
    t._fechar();
    assert.deepEqual([quadro.contentWindow.mandou.at(-1), t._sheet], [{ novo: "fechar" }, "outro"]);
    assert.equal(t._outroPop(), true);
    assert.equal(t._outroPop(), true, "o forward que ele mesmo pediu");
    assert.equal(foi, 1);
    diz("fechou");
    assert.deepEqual([t._sheet, t.pedidos], ["fazer", []]);
    t._outroFim({ fim: true });
    assert.equal(t._renderOutro(), nothing);
  });

  it("sem o pronto em 10 segundos, desiste e diz", (ctx) => {
    ctx.mock.timers.enable({ apis: ["setTimeout", "setInterval"] });
    const t = aberta();
    click(t._renderFazer(), "Virar tarefa: Tomar o xarope");
    ctx.mock.timers.tick(10000);
    assert.deepEqual([t._sheet, t.avisos], ["fazer", ["ResolvIA não abriu. Tente de novo."]]);
    click(t._renderFazer(), "Virar tarefa: Tomar o xarope");
    diz("pronto");
    const s = { getClientRects: () => [1], scrollHeight: 500, clientHeight: 400 };
    quadro.contentDocument = { body: { children: [{ shadowRoot: { querySelectorAll: () => [s] } }] } };
    ctx.mock.timers.tick(250);
    assert.equal(t._outro.alt, 500);
    ctx.mock.timers.tick(250);
    t._sheet = null; // a tela saiu daqui por outro caminho
    ctx.mock.timers.tick(250);
    assert.deepEqual([t._outro, t._sheet], [null, null]);
    quadro.contentDocument = null;
  });

  it("a altura de dentro do quadro", () => {
    assert.equal(alturaDentro(null), 0);
    assert.equal(alturaDentro({ get contentDocument() { throw new Error("outra origem"); } }), 0);
    const doc = (l) => ({ contentDocument: { body: { children: [] }, querySelectorAll: () => l } });
    assert.equal(alturaDentro(doc([])), 0);
    globalThis.getComputedStyle = () => ({ paddingBottom: "20px", borderBottomWidth: "1px" });
    const caixa = (top, bottom) => ({ getBoundingClientRect: () => ({ top, bottom, height: bottom - top }), getClientRects: () => [1] });
    assert.equal(alturaDentro(doc([{ ...caixa(100, 900), scrollHeight: 800, clientHeight: 800, children: [caixa(110, 300), caixa(0, 0)] }])), 221);
  });
});
