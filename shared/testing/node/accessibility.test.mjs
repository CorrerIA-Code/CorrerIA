// O que a tela diz ao leitor de tela e a linha que se move e se apaga pelo teclado (accessibility.js), numa página de mentira (tests/_pagina.mjs) com
// o app dentro de um Shadow DOM, como nos apps em Lit. O leitor de tela de verdade e o navegador: o screen_reader.py.
import { afterEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { novaPagina } from "./_pagina.mjs";

novaPagina();
globalThis.CSS ||= { escape: (s) => s };
await import("../frontend/src/shared/accessibility.js");
const { accessibility } = window;

const OPTIONS = { janelas: ".sheet", grupos: ".chip-row, .seg" };
let stop = () => {};

/** O app: um host com Shadow DOM na página e o HTML dentro. */
function open(html, options = OPTIONS) {
  const page = novaPagina();
  window.accessibility = accessibility;
  document.documentElement.setAttribute("data-foco", "teclado");
  const host = page.html("<app-teste></app-teste>");
  const root = host.attachShadow({ mode: "open" });
  page.html(html, root);
  stop = accessibility.start({ raiz: () => root, ...options });
  const $ = (s) => root.querySelector(s);
  return { page, host, root, $, add: (more, where = root) => page.html(more, where), said: () => root.querySelector("[data-say]")?.textContent ?? document.body.querySelector("[data-say]")?.textContent, focus: () => page.ativo().id || page.ativo().localName };
}
/** O tempo passa: o que espera a tela mudar e o que o leitor de tela lê. */
const pass = async (ms = 400) => { for (let i = 0; i < ms; i += 20) { mock.timers.tick(20); await Promise.resolve(); } };
const timers = () => mock.timers.enable({ apis: ["setTimeout"] });
afterEach(() => { stop(); mock.timers.reset(); });

describe("accessibility: a escolhida diz que está escolhida", () => {
  const CHIPS = `<div class="chip-row"><button id="a" class="pick on">Casa</button><button id="b" class="pick">Rua</button><button id="more" class="add">Nova</button></div>`;
  it("todas as opções do campo ganham o aria-pressed; o que não é opção, não", () => {
    const { $ } = open(CHIPS);
    assert.deepEqual(["#a", "#b", "#more"].map((s) => $(s).getAttribute("aria-pressed")), ["true", "false", null]);
  });
  it("mudou a escolhida, muda o estado", async () => {
    const { $ } = open(CHIPS);
    $("#a").classList.remove("on");
    $("#b").classList.add("on");
    await Promise.resolve();
    assert.deepEqual(["#a", "#b"].map((s) => $(s).getAttribute("aria-pressed")), ["false", "true"]);
  });
  it("na barra de baixo e num link, o aria-current; o que o app já diz fica como está", () => {
    const { $ } = open(`<div class="tabs"><button id="t1" class="tab on">Agora</button><button id="t2" class="tab">Mais</button></div>
      <p><a id="l" class="on" href="#">Hoje</a></p><div class="seg"><button id="r" class="on" role="radio" aria-checked="true">Dia</button><button id="s">Mês</button></div>`);
    assert.equal($("#t1").getAttribute("aria-current"), "page");
    assert.equal($("#t2").getAttribute("aria-current"), "false");
    assert.equal($("#l").getAttribute("aria-current"), "page");
    assert.equal($("#r").getAttribute("aria-pressed"), null);
    assert.equal($("#s").getAttribute("aria-pressed"), null);
  });
});

describe("accessibility: a janela", () => {
  it("ganha o papel e o nome, que é o título dela; com nome, fica como está", async () => {
    const { $, add } = open(`<div class="sheet" id="w1"><h2></h2><h3>Nova tarefa</h3></div><div role="dialog" id="w2" aria-label="Foto"><div class="sheet"><h3>Outro</h3></div></div>`);
    assert.equal($("#w1").getAttribute("role"), "dialog");
    assert.equal($("#w1").getAttribute("aria-modal"), "true");
    assert.equal($("#w1").getAttribute("aria-labelledby"), $("h3").id);
    assert.equal($("#w2").getAttribute("aria-labelledby"), null);
    // o título desenhado de novo, sem o id
    $("h3").remove();
    add("<h3>Editar tarefa</h3>", $("#w1"));
    await Promise.resolve();
    assert.equal($("#w1").querySelector("h3").id, $("#w1").getAttribute("aria-labelledby"));
  });
  it("num navegador antigo, sem o CSS.escape, o nome que já aponta para o título fica", () => {
    const { CSS } = globalThis;
    delete globalThis.CSS;
    try {
      const { $ } = open(`<div class="sheet" id="old" role="dialog" aria-labelledby="own"><h2>Outro</h2><p id="own">Nova tarefa</p></div>`);
      assert.equal($("#old").getAttribute("aria-labelledby"), "own");
    } finally {
      globalThis.CSS = CSS;
    }
  });
  it("sem título, continua sem nome (o teste da tela acusa)", () => {
    const { $ } = open(`<div class="sheet" role="dialog"><p>Texto</p></div>`);
    assert.equal($(".sheet").getAttribute("aria-labelledby"), null);
  });
  it("aberta, recebe o foco; fechada, ele volta para quem a abriu", async () => {
    const { $, add, page, focus } = open(`<button id="open">Editar</button>`);
    page.quadros();
    $("#open").focus();
    const w = add(`<div class="sheet" id="w"><h3>Editar</h3><button id="in">Salvar</button></div>`);
    await Promise.resolve();
    page.quadros();
    assert.equal(focus(), "w");
    $("#in").focus();
    w.remove();
    page.ativo().blur?.();
    await Promise.resolve();
    page.quadros();
    assert.equal(focus(), "open");
  });
  it("o foco que se perde com ela aberta volta para ela; com a folha de uma caixa de seleção por cima, não", async () => {
    const { $, add, page, focus } = open(`<button id="open">Editar</button>`);
    add(`<div class="sheet" id="w"><h3>Editar</h3><input id="name"></div>`);
    $("#name").focus();
    page.quadros();
    // o teclado do celular tira o foco do campo que o navegador escolheu
    $("#name").blur();
    page.quadros();
    assert.equal(focus(), "w");
    let choosing = true;
    window.__selectSheet = { isOpen: () => choosing };
    page.ativo().blur();
    page.quadros();
    assert.equal(page.ativo(), document.body);
    choosing = false;
    accessibility.refresh();
    page.quadros();
    assert.equal(focus(), "w");
    delete window.__selectSheet;
  });
  it("o app que já pôs o foco num campo dela, fica", async () => {
    const { $, add, page, focus } = open(`<button id="open">Editar</button>`);
    page.quadros();
    add(`<div class="sheet" tabindex="-1"><h3>Editar</h3><input id="name"></div>`);
    $("#name").focus();
    await Promise.resolve();
    page.quadros();
    assert.equal(focus(), "name");
  });
});

const row = (name, extra = "") => `<div class="nc-row" data-card="${name}"><button class="name" id="n-${name}">${name}</button><button class="grip" tabindex="-1" aria-label="Arrastar ${name}"></button>${extra}</div>`;
/** Uma lista que muda a ordem como os apps: a linha vai para o lugar da outra. */
function list(names, options) {
  const app = open(`<div class="rows">${names.map((n) => row(n)).join("")}</div>`, options);
  const box = app.$(".rows"), steps = [];
  box.addEventListener("row-move", (e) => {
    steps.push(e.detail.step);
    const rows = [...box.children], r = e.composedPath()[0].closest(".nc-row"), to = rows[rows.indexOf(r) + e.detail.step];
    r.remove();
    if (e.detail.step < 0) box.insertBefore(r, to);
    else box.insertBefore(r, to.nextSibling);
  });
  return { ...app, steps, order: () => [...box.children].map((r) => r.getAttribute("data-card")).join(" ") };
}

describe("accessibility: a linha muda de lugar com Alt e as setas", () => {
  it("o foco vai junto e o leitor de tela diz o lugar novo", async () => {
    timers();
    const { $, page, order, said, focus } = list(["Agenda", "Contas", "Remédios"]);
    $("#n-Agenda").focus();
    const e = page.tecla("ArrowDown", { altKey: true });
    assert.equal(e.defaultPrevented, true);
    await pass();
    assert.equal(order(), "Contas Agenda Remédios");
    assert.equal(focus(), "n-Agenda");
    assert.equal(said(), "Agenda: 2 de 3");
    page.tecla("ArrowUp", { altKey: true });
    await pass();
    assert.equal(order(), "Agenda Contas Remédios");
  });
  it("na ponta da lista, só avisa; a tecla presa não repete", async () => {
    timers();
    const { $, page, steps, said } = list(["Agenda", "Contas"]);
    $("#n-Agenda").focus();
    page.tecla("ArrowUp", { altKey: true });
    await pass();
    assert.equal(said(), "Já é a primeira");
    $("#n-Contas").focus();
    page.tecla("ArrowDown", { altKey: true });
    await pass();
    assert.equal(said(), "Já é a última");
    page.tecla("ArrowUp", { altKey: true, repeat: true });
    assert.deepEqual(steps, []);
  });
  it("o app que não mudou a ordem (o servidor recusou): nada é dito, e a próxima tecla vale", async () => {
    timers();
    const { $, page, said } = open(`<div>${row("Agenda")}${row("Contas")}</div>`);
    let asked = 0;
    $("div").addEventListener("row-move", () => asked++);
    $("#n-Agenda").focus();
    await pass();
    page.tecla("ArrowDown", { altKey: true });
    page.tecla("ArrowDown", { altKey: true });
    assert.equal(asked, 1, "uma por vez");
    await pass(3000);
    assert.doesNotMatch(said() || "", /de 2/);
    page.tecla("ArrowDown", { altKey: true });
    assert.equal(asked, 2);
  });
  it("a tela desenhada de novo: a linha se acha pelo nome", async () => {
    timers();
    const { $, page, focus } = open(`<div class="rows">${row("Agenda")}${row("Contas")}</div>`);
    $(".rows").addEventListener("row-move", () => { const box = $(".rows"); [...box.children].forEach((r) => r.remove()); page.html(row("Contas") + row("Agenda"), box); });
    $("#n-Agenda").focus();
    page.tecla("ArrowDown", { altKey: true });
    await pass();
    assert.equal(focus(), "n-Agenda");
  });
  it("fora de uma linha, numa lista de uma linha só, com o Ctrl ou numa caixa de seleção, a tecla é do navegador", () => {
    const { $, page } = open(`<button id="out">Fora</button><div>${row("Agenda", '<select id="s"></select>')}</div>`);
    for (const [id, keys] of [["#out", { altKey: true }], ["#n-Agenda", { altKey: true }], ["#n-Agenda", {}], ["#n-Agenda", { altKey: true, ctrlKey: true }], ["#s", { altKey: true }]]) {
      $(id).focus();
      assert.equal(page.tecla("ArrowDown", keys).defaultPrevented, false, id);
    }
  });
  it("na primeira linha com a alça, o leitor de tela diz como mudar a ordem, uma vez", async () => {
    timers();
    const { $, page } = list(["Agenda", "Contas"]);
    accessibility.spoken = "";
    $("#n-Agenda").focus();
    await pass();
    assert.equal(accessibility.spoken, "Para mudar a ordem, Alt com as setas");
    accessibility.spoken = "";
    $("#n-Contas").focus();
    await pass();
    assert.equal(accessibility.spoken, "");
    assert.equal(page.tecla("ArrowDown").defaultPrevented, false, "a seta sozinha é do app");
  });
  it("com o dedo ou o mouse, a dica não é dita", async () => {
    timers();
    const { $ } = list(["Agenda", "Contas"]);
    document.documentElement.setAttribute("data-foco", "ponteiro");
    accessibility.spoken = "";
    $("#n-Agenda").focus();
    await pass();
    assert.equal(accessibility.spoken, "");
  });
  it("sem outro botão na linha, a alça ganha a parada, e as setas do lado vão à lixeira", async () => {
    timers();
    const line = (n) => `<div class="nc-row"><span>${n}</span><button class="grip" id="g-${n}" tabindex="-1" aria-label="Arrastar ${n}"></button><button id="x-${n}" tabindex="-1" aria-label="Tirar ${n}"></button></div>`;
    const { $, page, focus } = open(`<div class="rows">${line("a")}${line("b")}</div>`);
    page.tecla("Tab");
    assert.equal($("#g-a").tabIndex, 0);
    $("#g-a").focus();
    page.tecla("ArrowDown");
    assert.equal(focus(), "g-b");
    page.tecla("ArrowRight");
    assert.ok(["x-b", "g-b"].includes(focus()));
    page.tecla("ArrowLeft");
    assert.equal(focus(), "g-b");
  });
});

const trashRow = (id, before = `<input id="f-${id}">`) => `<li id="r-${id}">${before}<button id="t-${id}" tabindex="-1" aria-label="Tirar ${id}"></button></li>`;
function trashList(ids, before) {
  const app = open(`<div class="sheet" tabindex="-1" id="w"><h3>Passos</h3><ul>${ids.map((i) => trashRow(i, before)).join("")}</ul><button id="add">Novo passo</button></div>`);
  app.$("ul").addEventListener("click", (e) => { const li = e.composedPath()[0].closest("li"); app.page.ativo().blur?.(); li.remove(); });
  return app;
}

describe("accessibility: a lixeira da linha pelo teclado", () => {
  it("Alt com o Delete toca nela, e o foco fica na linha que tomou o lugar; na última, na de antes", async () => {
    timers();
    const { $, page, focus } = trashList(["a", "b"]);
    $("#f-a").focus();
    assert.equal(page.tecla("Delete", { altKey: true }).defaultPrevented, true);
    await pass();
    assert.equal($("#r-a"), null);
    assert.equal(focus(), "f-b");
    page.tecla("Delete", { altKey: true });
    await pass();
    assert.equal(focus(), "w", "sem linhas, a janela");
  });
  it("fora da linha, e o Delete sozinho, nada", () => {
    const { $, page } = trashList(["a"]);
    $("#add").focus();
    assert.equal(page.tecla("Delete", { altKey: true }).defaultPrevented, false);
    $("#f-a").focus();
    assert.equal(page.tecla("Delete").defaultPrevented, false);
    assert.ok($("#r-a"));
  });
  it("a pergunta que se abre fica com o foco", async () => {
    timers();
    const { $, add, page, focus } = open(`<ul>${trashRow("a")}</ul>`);
    $("#t-a").addEventListener("click", () => { page.ativo().blur?.(); add(`<div class="sheet" id="ask" tabindex="-1"><h3>Tirar?</h3></div>`).focus(); });
    $("#f-a").focus();
    page.tecla("Delete", { altKey: true });
    await pass(1500);
    assert.equal(focus(), "ask");
  });
  it("a linha com mais nada para o Tab: uma parada na lista, e as setas andam", () => {
    const { $, page, focus } = trashList(["a", "b", "c"], "<span>texto</span>");
    page.tecla("Tab");
    assert.deepEqual(["a", "b", "c"].map((i) => $(`#t-${i}`).tabIndex), [0, -1, -1]);
    $("#t-a").focus();
    page.tecla("ArrowDown");
    assert.equal(focus(), "t-b");
    page.tecla("Tab");
    assert.deepEqual(["a", "b", "c"].map((i) => $(`#t-${i}`).tabIndex), [-1, 0, -1], "a parada fica onde o foco estava");
    page.tecla("ArrowUp");
    page.tecla("ArrowUp");
    assert.equal(focus(), "t-a");
    page.tecla("ArrowRight");
    assert.equal(focus(), "t-a");
    // a linha ganhou um campo: a lixeira sai do Tab
    page.html('<input id="novo">', $("#r-a"));
    page.tecla("Tab");
    assert.equal($("#t-a").tabIndex, -1);
  });
});

describe("accessibility: o resto", () => {
  it("passando o mouse, a alça e a lixeira dizem a tecla", () => {
    const { $, page } = open(`<ul>${trashRow("a")}</ul><button class="grip" id="g" title="Arrastar para mudar a ordem"></button><button id="x">Outro</button>`);
    const over = (id) => { for (let i = 0; i < 2; i++) page.ponteiro("pointerover", $(id)); return $(id).title; };
    assert.equal(over("#g"), "Arrastar para mudar a ordem (Alt com as setas)");
    assert.equal(over("#t-a"), "Tirar a (Alt+Delete)");
    assert.ok(!over("#x"));
  });
  it("a tela que se desenha logo depois não leva a frase embora", async () => {
    timers();
    const { add, $ } = open(`<main></main>`);
    accessibility.say("Agenda: 2 de 3");
    for (let i = 0; i < 4; i++) {
      add("<p>chegou</p>", $("main"));
      await pass(60);
    }
    assert.equal(document.body.querySelector("[data-say]"), null, "espera a tela parar");
    await pass(300);
    assert.equal(document.body.querySelector("[data-say]").textContent, "Agenda: 2 de 3");
  });
  it("o que se diz vai para dentro da janela aberta", async () => {
    timers();
    const { $, said } = open(`<div class="sheet"><h3>Passos</h3></div>`);
    accessibility.say("Salvo");
    accessibility.say("Pronto");
    await pass();
    assert.equal(said(), "Pronto");
    assert.ok($(".sheet [data-say]"));
  });
  it("sem a tela ainda (o app abrindo), nada quebra", () => {
    const page = novaPagina();
    stop = accessibility.start({ raiz: () => null });
    accessibility.refresh();
    page.quadros();
    page.tecla("ArrowDown", { altKey: true });
    page.tecla("Tab");
    assert.equal(document.body.querySelector("[data-say]"), null);
  });
});
