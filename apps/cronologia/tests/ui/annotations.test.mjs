// O Anotações do alto da Tela cheia dentro do CorrerIA (?painel=1&conversa=1).
import { at } from "../helpers.mjs";
import "../_lit.mjs";
import { describe, it, mock, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { html, nothing } from "../../frontend/vendor/lit-all.min.js";
import { text, render, click, fakeApi, hostOf } from "../_lit.mjs";
import { CarMixin } from "../../frontend/src/screens/family/car-ui.js";
import { HowMixin } from "../../frontend/src/screens/routines/how-to-ui.js";
import { MemoriaMixin, memoOpenAt, collapseDelayMs, MEMO_LAST_KEY, MEMO_PIN_KEY, memoriaStyles } from "../../frontend/src/screens/now/memoria-card.js";
import { WeatherMixin } from "../../frontend/src/screens/calendar/weather-ui.js";
import { PanelMixin } from "../../frontend/src/screens/now/wall-panel.js";
import { cleanBlocks } from "../../frontend/src/screens/now/panel-cards.js";
import { TasksMixin } from "../../frontend/src/screens/routines/tasks.js";
import { RewardsMixin } from "../../frontend/src/screens/score/rewards.js";
import { ModelsMixin } from "../../frontend/src/screens/routines/models.js";

// the storage of the device (the Fixar and the last sheet opened), in memory
const disco = new Map();
Object.defineProperty(globalThis, "localStorage", {
  configurable: true,
  writable: true,
  value: { getItem: (k) => (disco.has(k) ? disco.get(k) : null), setItem: (k, v) => disco.set(k, String(v)), removeItem: (k) => disco.delete(k) },
});

const NOW = at(2026, 11, 8, 20, 50);
const T = (start, extra = {}) => ({ inicio: start, agora: false, ontem: false, amanha: false, bloco: "Diário", bloco_id: "b1", cor: "lilas", folha_id: `f${start}`, titulo: "", texto: `Folha das ${start}`, tipo: "trecho", outros: 0, ...extra });
const OK = (excerpts, extra = {}) => ({ ligado: true, encontrado: true, erro: null, versao: "1.73.1", painel: null, pessoa: "", trechos: excerpts, ...extra });
const CURRENT = [T("18:00", { agora: true }), T("07:00", { amanha: true }), T("12:00", { amanha: true, bloco: "Cozinha", bloco_id: "b2", folha_id: "fc" })];
const AFTER = [T("07:00", { amanha: true }), T("12:00", { amanha: true, bloco: "Cozinha", bloco_id: "b2", folha_id: "fc" })];

class App extends hostOf(MemoriaMixin) {
  constructor({ app = { memoria_on: true }, memo = OK(CURRENT), conv = { aberta: false, recolher_ms: 60000 } } = {}) {
    super(fakeApi({ memoriaNow: memo }));
    this._app_ = { ...app };
    this._memo = memo;
    this._now = NOW.getTime();
    this._dark = false;
    this._ready = true;
    this._embedChat = true;
    this._conv = conv;
  }
  _accent() {
    return { id: "turquesa", fill: "#3CCBDA", ink: "#0B7285" };
  }
  _view() {
    return { name: "now" };
  }
}

describe("1.150.0: Anotações dentro do CorrerIA", () => {
  // os tempos da folha aberta nunca de verdade (o teste não espera um minuto)
  beforeEach(() => (disco.clear(), mock.timers.enable({ apis: ["setTimeout"] })));
  afterEach(() => mock.timers.reset());

  it("o botão sempre com o MemorIA ligado e respondendo, também sem folha agora; nunca desligado ou sem resposta", () => {
    const has = (o) => render(new App(o)._renderMemoBtn()).html.includes("memo-btn");
    assert.ok(has({}), "com a folha de agora");
    assert.ok(has({ memo: OK(AFTER) }), "só com as próximas");
    assert.ok(has({ memo: OK([]) }), "sem bloco que abre sozinho");
    assert.ok(!has({ app: {} }), "Trechos no Agora desligado");
    assert.ok(!has({ memo: OK([], { erro: "O MemorIA não respondeu." }) }), "o MemorIA sem responder");
    assert.ok(!has({ memo: { ligado: true, encontrado: false, erro: null, trechos: [] } }), "o MemorIA não achado");
    assert.ok(!has({ memo: null }), "antes da resposta");
    const app = new App();
    assert.match(text(app._renderMemoBtn()), /Anotações/);
    assert.match(render(app._renderMemoBtn()).html, /aria-pressed="false"/, "fechada no começo, também com a folha de agora");
  });

  it("abre a folha de agora; sem ela, a última aberta aqui; sem nenhuma, a próxima", () => {
    let app = new App();
    click(app._renderMemoBtn(), "Anotações");
    assert.equal(app._memoForce, true);
    assert.match(text(app._renderMemoryPanel(true)), /Folha das 18:00/, "a de agora");
    assert.match(render(app._renderMemoBtn()).html, /class="full-btn memo-btn on"/);
    // sem folha agora e nada guardado: a próxima
    app = new App({ memo: OK(AFTER) });
    click(app._renderMemoBtn(), "Anotações");
    assert.match(text(app._renderMemoryPanel(true)), /Folha das 07:00/);
    // andou até a da Cozinha: ela fica guardada no aparelho
    app._memoStep(1);
    assert.deepEqual(JSON.parse(disco.get(MEMO_LAST_KEY)), { folha_id: "fc", bloco_id: "b2" });
    app._memoDoOpen(false);
    click(app._renderMemoBtn(), "Anotações");
    assert.match(text(app._renderMemoryPanel(true)), /Cozinha[\s\S]*Folha das 12:00/, "volta na última que estava aberta");
    // a regra, por si
    assert.equal(memoOpenAt(CURRENT, { folha_id: "fc" }), 0, "com a de agora, ela");
    assert.equal(memoOpenAt(AFTER, { folha_id: "fc" }), 1);
    assert.equal(memoOpenAt(AFTER, { folha_id: "outra", bloco_id: "b2" }), 1, "outra folha do mesmo bloco: o bloco");
    assert.equal(memoOpenAt(AFTER, { folha_id: "sumiu", bloco_id: "zz" }), 0, "a de antes não está mais: a próxima");
    assert.equal(memoOpenAt(AFTER, null), 0);
    assert.equal(memoOpenAt([], null), 0);
    // de novo no botão: fecha
    click(app._renderMemoBtn(), "Anotações");
    assert.equal(app._memoForce, false);
  });

  it("sem bloco que abre sozinho: diz isso no lugar da folha", () => {
    const app = new App({ memo: OK([]) });
    click(app._renderMemoBtn(), "Anotações");
    assert.match(text(app._renderMemoryPanel(true)), /Nenhum bloco do MemorIA abre sozinho\./);
    assert.equal(render(new App({ memo: OK([]) })._renderMemoryPanel(true)).html.trim(), "", "fechada: nada");
  });

  it("1.221.0: o Recolher do CorrerIA vale de 1 minuto a um dia (acima de 1 hora, a folha fechava em 3 minutos)", () => {
    for (const [v, ms] of [[60000, 60000], [3600000, 3600000], [3600001, 3600001], [7200000, 7200000], ["90000", 90000], [59999, 0], [86400000, 86400000], [86400001, 0], [0, 0], ["x", 0], [undefined, 0]])
      assert.equal(collapseDelayMs(v), ms, String(v));
    const app = new App({ conv: { aberta: false, recolher_ms: 120 * 60000 } });
    click(app._renderMemoBtn(), "Anotações");
    mock.timers.tick(119 * 60000);
    assert.equal(app._memoForce, true, "119 minutos: ainda aberta");
    mock.timers.tick(60000);
    assert.equal(app._memoForce, false, "120 minutos sem mexer: fecha");
  });

  it("fecha sozinha no tempo do Recolher da Conversa do CorrerIA, sem mexer nela; o Fixar segura", () => {
    {
      const app = new App({ conv: { aberta: false, recolher_ms: 60000 } });
      click(app._renderMemoBtn(), "Anotações");
      mock.timers.tick(59000);
      assert.equal(app._memoForce, true);
      app._memoArm(); // um toque na folha conta de novo
      mock.timers.tick(59000);
      assert.equal(app._memoForce, true, "mexeu: conta de novo");
      mock.timers.tick(1000);
      assert.equal(app._memoForce, false, "1 minuto sem mexer: fecha");
      // sem o recolher_ms (um CorrerIA de antes): o Voltar para a folha de agora daqui (3 minutos)
      app._conv = { aberta: false };
      click(app._renderMemoBtn(), "Anotações");
      mock.timers.tick(179000);
      assert.equal(app._memoForce, true);
      mock.timers.tick(1000);
      assert.equal(app._memoForce, false);
      // o Fixar, no alto da folha aberta: não fecha mais
      app._conv = { aberta: false, recolher_ms: 60000 };
      click(app._renderMemoBtn(), "Anotações");
      const sheet = app._renderMemoryPanel(true);
      assert.match(render(sheet).html, /class="memo-pin-button\s*" aria-pressed="false"/);
      // Só o alfinete, como o Fixar da Conversa do CorrerIA; o nome fica no aria-label e no title
      assert.match(render(sheet).html, /class="memo-pin-button\s*"[^>]*title="Fixar a folha aberta"[^>]*>\s*(?:<!--[^>]*-->\s*)*<svg/);
      assert.doesNotMatch(text(sheet), /Fixar/, "sem o nome escrito ao lado");
      assert.match(memoriaStyles.cssText, /\.memo-pin-button \{[^}]*width: 40px;[^}]*height: 40px;[^}]*border-radius: 50%;/, "o círculo de 40 px da Conversa na Tela cheia");
      click(sheet, "Fixar a folha aberta");
      assert.equal(disco.get(MEMO_PIN_KEY), "1", "guardado no aparelho");
      assert.match(render(app._renderMemoryPanel(true)).html, /class="memo-pin-button on" aria-pressed="true"/);
      mock.timers.tick(10 * 60000);
      assert.equal(app._memoForce, true, "fixada: fica");
      app._memoStep(1);
      mock.timers.tick(10 * 60000);
      assert.match(text(app._renderMemoryPanel(true)), /amanhã 07:00/, "fixada, fica também na que a pessoa escolheu");
      click(app._renderMemoryPanel(true), "Soltar a folha");
      assert.equal(disco.has(MEMO_PIN_KEY), false);
      mock.timers.tick(60000);
      assert.equal(app._memoForce, false, "solta: fecha no tempo");
      assert.doesNotMatch(render(new App()._renderMemoryPanel(true)).html, /memo-pin-button/, "a folha de agora sem o botão: o Fixar é da aberta pelo Anotações");
    }
  });

  it("uma ou a outra: o Anotações com a Conversa aberta fecha a Conversa; a Conversa abrindo fecha a folha", () => {
    const app = new App({ conv: { aberta: true, recolher_ms: 60000 } });
    let didClose = 0;
    const bt = app._renderMemoBtn(true, () => didClose++);
    assert.match(render(bt).html, /aria-pressed="false"/);
    click(bt, "Anotações");
    assert.equal(didClose, 1, "a Conversa fecha");
    assert.equal(app._memoForce, true);
    // o CorrerIA conta que a Conversa fechou: a folha fica
    app._memoConversation({ aberta: true, recolher_ms: 60000 }, { aberta: false, recolher_ms: 60000 });
    assert.equal(app._memoForce, true);
    // a pessoa abre a Conversa: a folha sai
    app._memoConversation({ aberta: false, recolher_ms: 60000 }, { aberta: true, recolher_ms: 60000 });
    assert.equal(app._memoForce, false);
  });

  it("1.184.0: com a Conversa fixada, o Anotações abre a folha embaixo dela, sem fechá-la", () => {
    const app = new App({ conv: { aberta: true, fixa: true, recolher_ms: 60000 } });
    let didClose = 0;
    const bt = app._renderMemoBtn(true, () => didClose++);
    assert.match(render(bt).html, /aria-pressed="false"/);
    click(bt, "Anotações");
    assert.equal(didClose, 0, "a Conversa fixada fica");
    assert.equal(app._memoForce, true);
    // as duas abertas: o botão marcado, e outro toque fecha só a folha
    const bt2 = app._renderMemoBtn(true, () => didClose++);
    assert.match(render(bt2).html, /aria-pressed="true"/);
    click(bt2, "Anotações");
    assert.equal(app._memoForce, false);
    assert.equal(didClose, 0);
  });

  it("1.184.0: com a folha fixada, a Conversa abrindo não a fecha (as duas, uma embaixo da outra); solta, fecha como antes", () => {
    const app = new App();
    app._memoDoOpen(true);
    app._memoPin(true);
    app._memoConversation({ aberta: false, recolher_ms: 60000 }, { aberta: true, recolher_ms: 60000 });
    assert.equal(app._memoForce, true, "fixada: fica");
    app._memoPin(false);
    app._memoConversation({ aberta: false, recolher_ms: 60000 }, { aberta: true, recolher_ms: 60000 });
    assert.equal(app._memoForce, false, "solta: sai");
  });

  it("o Spotify e a rádio abrindo também tiram a folha", () => {
    for (const open of ["spotify_aberto", "radio_aberto"]) {
      const app = new App();
      app._memoDoOpen(true);
      app._memoConversation({ aberta: false, [open]: false, recolher_ms: 60000 }, { aberta: false, [open]: true, recolher_ms: 60000 });
      assert.equal(app._memoForce, false, open);
    }
  });

  it("o YouTube abrindo tira a folha; fixada, ela fica embaixo", () => {
    const app = new App();
    app._memoDoOpen(true);
    app._memoConversation({ aberta: false, youtube_aberto: false, recolher_ms: 60000 }, { aberta: false, youtube_aberto: true, recolher_ms: 60000 });
    assert.equal(app._memoForce, false, "nada fixado: só o YouTube à direita");
    app._memoDoOpen(true);
    app._memoConversation({ aberta: false, youtube_aberto: true, recolher_ms: 60000 }, { aberta: false, youtube_aberto: true, recolher_ms: 60000 });
    assert.equal(app._memoForce, true, "o YouTube que já estava aberto não tira a folha aberta depois");
    app._memoPin(true);
    app._memoConversation({ aberta: false, youtube_aberto: false, recolher_ms: 60000 }, { aberta: false, youtube_aberto: true, recolher_ms: 60000 });
    assert.equal(app._memoForce, true, "a folha fixada fica, embaixo do YouTube");
    app._memoPin(false);
  });

  it("o aparelho que não guarda (modo privado, ou sem o armazenamento): abre e fixa só por agora; o guardado quebrado vale nada", () => {
    const before = globalThis.localStorage;
    const failure = () => {
      throw new Error("sem acesso");
    };
    try {
      for (const ls of [{ getItem: failure, setItem: failure, removeItem: failure }, undefined]) {
        globalThis.localStorage = ls;
        const app = new App({ memo: OK(AFTER) });
        click(app._renderMemoBtn(), "Anotações");
        assert.equal(app._memoForce, true);
        assert.match(text(app._renderMemoryPanel(true)), /Folha das 07:00/);
        app._memoPin(true);
        app._memoPin(false);
        assert.equal(app._memoPinned(), false);
      }
    } finally {
      globalThis.localStorage = before;
    }
    disco.set(MEMO_LAST_KEY, "{quebrado");
    const app = new App({ memo: OK(AFTER) });
    click(app._renderMemoBtn(), "Anotações");
    assert.match(text(app._renderMemoryPanel(true)), /Folha das 07:00/, "a próxima");
  });

  it("fora do CorrerIA, como era: só com alguma folha e o tempo do Voltar para a folha de agora", () => {
    const app = new App({ memo: OK([]) });
    app._embedChat = false;
    assert.equal(render(app._renderMemoBtn()).html.trim(), "");
    app._memo = OK(AFTER);
    app._app_.memo_back = 5;
    assert.equal(app._memoBackMs(), 5 * 60000);
  });
});

class Panel extends hostOf(PanelMixin, WeatherMixin, TasksMixin, RewardsMixin, ModelsMixin, CarMixin, HowMixin) {
  constructor() {
    super(fakeApi());
    this._home = { meds: [], routines: [], bills: [], maint: [], checks: {}, people: [], caregivers: [], gerencia: { ligado: false, contas: [] }, score: { enabled: false, participants: [], rows: [], entries: [] } };
    this._now = NOW.getTime();
    this._embedChat = true;
    this._user = { person: "Ana" };
  }
  _all() {
    return { items: [] };
  }
  _billsList() {
    return [];
  }
  _cals() {
    return [];
  }
  _renderScoreboardNow() {
    return nothing;
  }
  _clock() {
    return html`<svg></svg>`;
  }
  _ticket(e, o) {
    return html`<div class="hero-ev ticket">${o.label} ${e.summary}</div>`;
  }
}

describe("1.150.1: o Procurar abre a folha achada, não a última aberta", () => {
  class Search extends hostOf(PanelMixin, WeatherMixin, MemoriaMixin) {
    constructor() {
      super(fakeApi());
      this._app_ = { memoria_on: true };
      this._memo = OK(AFTER);
      this._embedChat = true;
      this._conv = { aberta: false, recolher_ms: 60000 };
      this.avisos = [];
    }
    _tellParent(action) {
      this.avisos.push(action);
    }
    _accent() {
      return { id: "turquesa", fill: "#3CCBDA", ink: "#0B7285" };
    }
  }
  beforeEach(() => (disco.clear(), mock.timers.enable({ apis: ["setTimeout"] })));
  afterEach(() => mock.timers.reset());
  it("com a Cozinha guardada como a última, achar a das 07:00 abre a das 07:00", () => {
    disco.set(MEMO_LAST_KEY, JSON.stringify({ folha_id: "fc", bloco_id: "b2" }));
    const app = new Search();
    assert.equal(app._pnOpenSheet(AFTER[0]), true);
    assert.equal(app._memoForce, true);
    assert.match(text(app._renderMemoryPanel(true)), /Diário[\s\S]*Folha das 07:00/);
    assert.deepEqual(JSON.parse(disco.get(MEMO_LAST_KEY)), { folha_id: "f07:00", bloco_id: "b1" }, "a achada vira a última aberta");
    // a outra (a segunda) também, e com a Conversa aberta ela fecha antes
    app._conv = { aberta: true };
    assert.equal(app._pnOpenSheet(AFTER[1]), true);
    assert.deepEqual(app.avisos, ["conversa"]);
    assert.match(text(app._renderMemoryPanel(true)), /Cozinha[\s\S]*Folha das 12:00/);
    assert.equal(app._pnOpenSheet(T("09:00")), false, "uma que não está mais na lista");
    app._conv = { aberta: false, spotify_aberto: true };
    app._pnOpenSheet(AFTER[0]);
    assert.equal(app.avisos.at(-1), "spotify", "o Spotify dá o lugar à folha, e a música segue na barra");
    app._conv = { aberta: false, radio_aberto: true };
    app._pnOpenSheet(AFTER[0]);
    assert.equal(app.avisos.at(-1), "radio", "a rádio dá o lugar, e o som segue");
  });
});

describe("1.150.0: a folha aberta pelo Anotações no lugar da Conversa", () => {
  const memo = html`<div class="panel memo">Folha</div>`;
  const nine = { esq_cima: { fixo: "aseguir", titulo: "A seguir" }, meio_cima: { fixo: "tarefasdia", titulo: "Tarefas do dia" }, dir_cima: { titulo: "Rede", linhas: [{ nome: "CPU", valor: "20%" }] }, dir_baixo: { fixo: "folha", titulo: "Folha do MemorIA" } };
  it("no de cima da direita, onde a Conversa abre; a do bloco Folha não aparece duas vezes", () => {
    const app = new Panel();
    app._blocos = cleanBlocks(nine);
    const dashboard = () => render(app._renderPanel({ head: nothing, events: [], memo, placar: nothing })).html;
    let h = dashboard();
    assert.ok(h.indexOf('id="quadro-dir_cima"') > 0 && h.indexOf("full-memo") > h.indexOf('id="quadro-dir_cima"'), "fechada: a folha de agora no bloco dela, embaixo");
    app._memoForce = true;
    h = dashboard();
    assert.equal((h.match(/full-memo/g) || []).length, 1, "uma vez só");
    assert.doesNotMatch(h, /quadro-dir_cima/, "no lugar do de cima da direita");
    assert.ok(h.indexOf("full-memo") > h.indexOf("pn-dir"));
    // A Conversa aberta com a folha (uma das duas fixada): a Conversa em cima e a folha embaixo, na coluna da direita
    app._conv = { aberta: true };
    h = dashboard();
    assert.equal((h.match(/full-memo/g) || []).length, 1);
    assert.ok(h.indexOf("pn-dir") < h.indexOf("place-conversation") && h.indexOf("place-conversation") < h.indexOf("full-memo"), "a Conversa em cima, a folha embaixo");
    // a folha fechada: a Conversa no de cima, e a de agora no bloco Folha, embaixo
    app._memoForce = false;
    h = dashboard();
    assert.doesNotMatch(h, /quadro-dir_cima/);
    assert.ok(h.indexOf("place-conversation") > 0 && h.indexOf("full-memo") > h.indexOf("place-conversation"));
    app._memoForce = true;
    // sem os nove blocos (o Quadro desligado no CorrerIA): as duas juntas na coluna da direita (.wall-together)
    app._blocos = null;
    assert.match(dashboard(), /wall-col wall-together[\s\S]*place-conversation[\s\S]*full-memo/);
    app._memoForce = false;
    h = dashboard();
    assert.doesNotMatch(h, /wall-together|full-memo/, "só a Conversa");
    assert.match(h, /place-conversation/);
    app._memoForce = true;
    // e sem a Conversa: na coluna da direita, como sempre
    app._conv = null;
    assert.match(dashboard(), /wall-cols three[\s\S]*full-memo/);
  });
});
