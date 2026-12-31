// As telas, as abas e o Voltar do celular (frontend/src/core/navigation.js), com o histórico do navegador: cada tela no endereço dela, o arrastar entre
// as abas, e o Voltar que fecha uma coisa de cada vez sem perder o que foi escrito. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, text } from "./_lit.mjs";
import { openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const HOUSE = {
  blocks: [{ id: "treino", name: "Treino", times: ["08:00"] }, { id: "mercado", name: "Mercado", times: ["18:00"] }],
  pages: [{ id: "corrida1", block: "treino", text: "Correr" }],
};
const open = (path = "", house = HOUSE) => openNotebook(house, path);
const goes = async (c, path) => {
  c._goTab(path);
  await settle();
};
const back = async () => {
  history.back();
  await settle();
};
const screen = (c) => c._view().name;

describe("o endereço de cada tela", () => {
  it("diz a tela, o bloco e a aba das Configurações; o que não existe é o Agora", async () => {
    const c = await open();
    const views = { "/bloco/treino": "block", "/blocos/": "shelf", "/buscar": "search", "/mais": "more", "/graficos": "graficos", "/relatorio": "relatorio", "/categorias": "categorias", "/sobre": "sobre", "/config": "config", "/sumiu": "now" };
    for (const [path, name] of Object.entries(views)) {
      c._path = path;
      assert.equal(screen(c), name, path);
    }
    c._path = "/config/dados";
    assert.deepEqual(c._view(), { name: "config", tab: "dados" });
  });

  it("o Mais mostra cada tela dele; no computador, sem as que já estão na barra do lado, e sem as Categorias desligadas", async () => {
    const c = await open("/mais");
    const rows = () => c._moreRows().map(([, , name]) => name);
    assert.deepEqual(rows(), ["Categorias", "Gráficos", "Relatório", "Configurações", "Sobre"]);
    assert.equal(c._moreRows()[3][3], "Integrações, dados e backup, aparência e opções.");
    c._sideWide = true;
    c._data.app = { cats_off: true };
    assert.deepEqual(rows(), ["Configurações", "Sobre"]);
    c._full = true;
    assert.ok(rows().includes("Gráficos"), "na Tela cheia não há barra do lado");
  });

  it("o «Como faço para…?» abre a tela ou a aba que ele diz, saindo da Tela cheia", async () => {
    const c = await open();
    const map = c._screenMap();
    assert.deepEqual([map.telas.map((x) => x[1]), map.abas.length, map.raiz()], [["Categorias", "Gráficos", "Relatório", "Configurações", "Sobre"], 4, c.renderRoot]);
    c._full = true;
    c._loadBackups = () => c.opened.push("backups");
    await map.abre("/config", "dados");
    assert.deepEqual([c._path, c._full, c.opened], ["/config/dados", false, ["backups"]]);
    await map.abre("/graficos");
    assert.equal(c._path, "/graficos");
    c._data.app = { cats_off: true };
    assert.ok(!c._screenMap().telas.some((x) => x[1] === "Categorias"));
  });

  it("as Integrações abrem lendo a IA, a voz e o uso; com o Usar IA desligado, só a IA", async () => {
    const c = await open();
    for (const name of ["_refreshAi", "_loadVoice", "_loadUsage"]) c[name] = () => c.opened.push(name);
    await goes(c, "/config");
    assert.deepEqual(c.opened, ["_refreshAi", "_loadVoice", "_loadUsage"]);
    c._data.app = { ai_off: true };
    c.opened = [];
    c._enterView();
    assert.deepEqual(c.opened, ["_refreshAi"]);
  });
});

describe("as abas", () => {
  it("de uma aba, o Voltar sempre cai no Agora; o Agora tocado nele mesmo sobe a tela", async () => {
    const c = await open();
    const tops = [];
    c.fakes.main = { scrollTo: (o) => tops.push(o.top), querySelector: () => null };
    await goes(c, "/blocos");
    await goes(c, "/buscar");
    assert.deepEqual([screen(c), history.index, tops], ["search", 1, [0, 0]]);
    await back();
    assert.equal(screen(c), "now");
    await goes(c, "");
    assert.equal(tops.length, 3);
    await goes(c, "/blocos");
    c._go("/bloco/treino");
    await settle();
    await goes(c, "/blocos");
    assert.deepEqual([screen(c), history.index], ["shelf", 2], "do bloco para Blocos, sem empilhar");
    await goes(c, "");
    assert.deepEqual([screen(c), history.index], ["now", 0]);
    history.entries = [{}];
    c._path = "/blocos";
    await goes(c, "");
    assert.equal(screen(c), "now", "aberto direto em Blocos");
  });

  it("de uma tela do Mais, a aba tocada toma o lugar do menu, e o Mais volta para ele", async () => {
    const c = await open("/mais");
    c._openFromMenu("/sobre");
    await settle();
    assert.equal(c._fromMenu(), true);
    await goes(c, "/mais");
    assert.deepEqual([screen(c), history.index], ["more", 1]);
    c._openFromMenu("/sobre");
    await settle();
    await goes(c, "/buscar");
    assert.deepEqual([screen(c), history.index], ["search", 1]);
    c._go("/sobre", true);
    await settle();
    await goes(c, "/mais");
    assert.equal(screen(c), "more", "aberta sem o menu embaixo");
  });

  it("o dedo para o lado vai à aba vizinha; dentro de um bloco ou de uma tela do Mais, volta", async () => {
    const c = await open("/blocos");
    globalThis.innerWidth = 390;
    globalThis.Element ??= class {};
    const drags = async (from, to) => {
      c._onSwipeStart({ touches: [{ clientX: from, clientY: 300 }], composedPath: () => [] });
      c._onSwipeEnd({ changedTouches: [{ clientX: to, clientY: 305 }] });
      await settle();
    };
    c.fakes["main > .page, main > section"] = { animate: (frames) => c.opened.push(frames[0].transform) };
    await drags(300, 100);
    assert.equal(screen(c), "search");
    await drags(300, 100);
    assert.equal(screen(c), "more");
    await drags(100, 300);
    assert.deepEqual([screen(c), c.opened], ["search", ["translateX(40px)", "translateX(40px)", "translateX(-40px)"]]);
    c._go("/sobre");
    await settle();
    await drags(300, 100);
    assert.equal(screen(c), "sobre", "só para a direita");
    await drags(100, 300);
    assert.equal(screen(c), "more");
    c._go("/bloco/treino");
    await settle();
    await drags(100, 300);
    assert.equal(screen(c), "more");
    await drags(10, 300);
    globalThis.matchMedia = () => ({ matches: true });
    await drags(300, 100);
    assert.equal(screen(c), "more", "da beira é o Voltar do celular, e no computador não se arrasta");
    globalThis.matchMedia = () => ({ matches: false });
    c._onSwipeStart({ touches: [{}, {}] });
    assert.equal(c._sw, null, "com dois dedos, também não");
    c._openCategorySheet(null);
    await drags(300, 100);
    assert.deepEqual([screen(c), c._sw], ["more", null], "com uma janela aberta, não");
    delete globalThis.innerWidth;
  });

  it("a tecla do Procurar põe o cursor no campo que está à vista", async () => {
    const c = await open("/blocos");
    assert.equal(c._focusSearch(), false);
    const field = (offsetWidth) => ({ offsetWidth, focus: () => c.opened.push(["cursor", offsetWidth]), select: () => c.opened.push("escolhido") });
    c.fakes["main input[type=search]"] = [field(0), field(200)];
    assert.equal(c._focusSearch(), true);
    assert.deepEqual(c.opened, [["cursor", 200], "escolhido"]);
  });
});

describe("o Voltar do celular", () => {
  it("fecha a janela sem sair da tela; com algo mudado, pergunta, e o Descartar fecha", async () => {
    const c = await open("/blocos");
    c._openBlockSheet(c._block("treino"));
    await back();
    assert.deepEqual([c._sheet, c._form, screen(c)], [null, null, "shelf"]);
    c._openBlockSheet(c._block("treino"));
    click(c.dialog, "Liso");
    await back();
    assert.deepEqual([c._sheet, c._leaving, history.state.rvSheet], ["block", true, true]);
    assert.match(text(c._renderLeave()), /Salvar as mudanças\?/);
    await click(c._renderLeave(), "Descartar");
    await settle();
    assert.deepEqual([c._sheet, c._block("treino").paper, history.index], [null, "pautado", 1]);
    c._openBlockSheet(c._block("treino"));
    click(c.dialog, "Fechar");
    await settle();
    assert.equal(c._sheet, null);
  });

  it("de uma confirmação, volta para a janela de baixo com o que foi mudado nela", async () => {
    const c = await open("/blocos");
    c._openBlockSheet(c._block("mercado"));
    click(c.dialog, "Liso");
    click(c.dialog, "Apagar bloco");
    await back();
    assert.deepEqual([c._sheet, c._form.paper], ["block", "liso"]);
    c._closeSheet();
    await settle();
    await c._openConfirm({ title: "Limpar?" });
    assert.deepEqual([c._sheet, history.state.rvSub], ["confirm", undefined], "sem janela embaixo, abre como a primeira");
  });

  it("no passo da Nova folha, volta às opções; o texto escrito é o que conta como mudança", async () => {
    const c = await open("/blocos");
    c._openSheet("new", { step: "pick", text: "", block: "mercado" });
    c._setForm({ step: "text" });
    c._stepEnter();
    await back();
    assert.deepEqual([c._sheet, c._form.step, c._importToken], ["new", "pick", 0]);
    c._setForm({ step: "text" });
    c._stepEnter();
    c._setForm({ text: " " });
    assert.equal(c._hasChanged(), false);
    c._setForm({ text: "Comprar pão" });
    assert.equal(c._hasChanged(), true);
    c._leaving = true;
    await back();
    assert.deepEqual([c._sheet, c._leaving], [null, false], "com a pergunta aberta, fecha sem salvar");
  });

  it("o Salvar da pergunta cria a folha com o que a IA leu ou, sem ela, com o colado; indo, não vai de novo", async () => {
    const c = await open("/blocos");
    c._createFromText = (words) => c.opened.push(words);
    c._openSheet("new", { text: "colado", result: "" });
    c._saveNew();
    c._setForm({ result: "lido" });
    c._saveNew();
    c._setForm({ busy: true });
    c._saveNew();
    assert.deepEqual(c.opened, ["colado", "lido"]);
    c._form = null;
    assert.equal(c._newText(), "");
  });

  it("o que abre por cima (a gravação da Conversa, a câmera, a foto) sai antes da janela", async () => {
    const c = await open("/blocos");
    c._openSheet("chat", {});
    c._chatRec = {};
    await c.redraws();
    assert.equal(history.state.rvOver, true);
    c._chatRec = null;
    await c.redraws();
    assert.deepEqual([history.state.rvOver, c._sheet, c._overPop], [undefined, "chat", false]);
    c._closeCamera = (byBack) => ((c._cam = null), c.opened.push(["câmera", byBack]));
    c._cam = {};
    history.pushState({ ...history.state, rvCam: true }, "");
    await back();
    c._closesPhoto = (byBack) => ((c._foto = null), c.opened.push(["foto", byBack]));
    c._foto = "abc";
    history.pushState({ ...history.state, rvFoto: true }, "");
    await back();
    assert.deepEqual([c.opened, c._sheet], [[["câmera", true], ["foto", true]], "chat"]);
    await back();
    assert.equal(c._sheet, null);
  });

  it("fechada pelo ×, a janela leva junto a entrada do passo e a da gravação: o Voltar seguinte já é o da tela", async () => {
    const c = await open("/blocos");
    c._openSheet("new", { step: "text", text: "" });
    c._stepEnter();
    assert.equal(history.index, 3);
    c._closeSheet();
    await settle();
    c._openSheet("chat", {});
    c._chatRec = {};
    c._chatStop = () => (c._chatRec = null);
    await c.redraws();
    assert.equal(history.index, 3);
    c._closeSheet();
    await settle();
    assert.deepEqual([history.index, c._sheet, c._chatRec], [1, null, null]);
  });

  it("deixa o Selecionar de Blocos, e um bloco apagado no meio do caminho leva para Blocos", async () => {
    const c = await open("/blocos");
    c._sel = new Set(["treino"]);
    history.pushState({ ...history.state, rvSel: true }, "");
    await back();
    assert.equal(c._sel, null);
    c._go("/bloco/mercado");
    await settle();
    c._go("/config/opcoes");
    await settle();
    c._removeBlock("mercado");
    await back();
    assert.equal(c._path, "/blocos");
    c._go("/buscar");
    await settle();
    c._go("/bloco/treino");
    await settle();
    c._sheetsInPlace = () => c.opened.push("no lugar");
    await back();
    assert.deepEqual([screen(c), c.opened], ["search", ["no lugar"]]);
  });

  it("sair do Agora espiando outro horário não deixa a entrada dele no caminho da volta", async () => {
    const c = await open();
    click(c._renderNow(), "18:00 Mercado");
    await goes(c, "/blocos");
    assert.equal(history.entries.length, 2);
    await back();
    assert.deepEqual([screen(c), c._peek, c._pad.block], ["now", null, "treino"]);
  });
});

describe("um campo obrigatório vazio", () => {
  it("fica vermelho até a pessoa escrever nele", async () => {
    const c = await open("/categorias");
    c._openCategorySheet(null);
    await click(c.dialog, "Adicionar");
    assert.equal(c._missing, "name");
    c._setForm({ color: "rosa" });
    assert.equal(c._missing, "name");
    c._setForm({ name: "E" });
    assert.equal(c._missing, "");
  });
});
