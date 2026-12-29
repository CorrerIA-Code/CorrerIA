// O que a tela diz ao leitor de tela e a linha que se move e se apaga pelo teclado (accessibility.js), numa página de mentira (tests/_page.mjs) com
// o app dentro de um Shadow DOM, como nos apps em Lit. O leitor de tela de verdade e o navegador: o screen_reader.py.
import { afterEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { Evento, novaPagina } from "./_page.mjs";

novaPagina();
globalThis.CSS ||= { escape: (s) => s };
await import("../frontend/src/shared/accessibility.js");
const { accessibility } = window;

const OPTIONS = { janelas: ".sheet", grupos: ".chip-row, .seg" };
let stop = () => {};

/** O app: um host com Shadow DOM na página e o HTML dentro. */
function open(html, options = OPTIONS, device = {}) {
  const page = novaPagina(device);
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

/** O app no computador (ou no celular), com o relógio parado: o que se abre aqui já passou dos 5 s da primeira tela. */
async function openAt(html, { options, page: device, first = false } = {}) {
  mock.timers.enable({ apis: ["setTimeout", "Date"] });
  const app = open(html, { ...OPTIONS, abas: "[role=tab], .side button", adicionar: ".new", ...options }, device);
  const { page } = app;
  /** O tempo passa, com os quadros do navegador. */
  const settle = async (ms = 80) => { for (let i = 0; i < ms; i += 20) { mock.timers.tick(20); await Promise.resolve(); page.quadros(); } };
  /** O toque com o mouse: o navegador põe o foco no botão. */
  const touch = (el, change = () => {}) => { page.ponteiro("pointerdown", el); el.focus(); page.evento("click", el, { detail: 1 }); change(); };
  if (!first) await settle(5200);
  return { ...app, settle, touch };
}
const FIELD = 'pos="20 60 200 40"';

describe("accessibility: a janela que abre já com o cursor no campo, no computador", () => {
  const form = (inside, more = "") => `<div class="sheet" id="w" tabindex="-1" ${more}><h3>Editar item</h3>${inside}<button id="save">Salvar</button></div>`;

  it("o primeiro campo de texto à vista, com o cursor no fim do que já está escrito", async () => {
    const { add, $, page, focus, settle } = await openAt(`<main><button id="open">Editar</button></main>`);
    let placing = null;
    page.win.addEventListener("focusin", (e) => { if (e.composedPath()[0].id === "name") placing = accessibility.placing; });
    add(form(`<input id="off" disabled ${FIELD}><input id="fixed" readonly ${FIELD}><input id="check" type="checkbox" ${FIELD}><div hidden><input id="shut" ${FIELD}></div>
      <div data-no-cursor><input id="out" ${FIELD}></div><input id="far" pos="20 2000 200 40"><textarea id="name" ${FIELD}></textarea><input id="next" pos="20 120 200 40">`));
    $("#far").getRootNode().elementFromPoint = (x, y) => (y > 800 ? null : [...$(".sheet").querySelectorAll("[pos]")].find((e) => e.getClientRects().length && e.getBoundingClientRect().top <= y && y < e.getBoundingClientRect().bottom && e.id === (y < 110 ? "name" : "next")));
    $("#name").value = "Furadeira";
    await settle();
    assert.equal(focus(), "name");
    assert.deepEqual($("#name").selecao, [9, 9]);
    assert.equal(placing, true, "quem mostra sugestões sabe que não foi a pessoa");
    assert.equal(accessibility.placing, false);
  });

  it("sem campo à vista, fica na janela; o campo que chega logo depois recebe o cursor; muito depois, não", async () => {
    const { add, $, focus, settle } = await openAt(`<main><button id="open">Editar</button></main>`);
    add(form("<p>Lendo…</p>"));
    await settle(200);
    assert.equal(focus(), "w");
    add(`<input id="soon" ${FIELD}>`, $("#w"));
    await settle();
    assert.equal(focus(), "soon");
    $("#w").remove();
    await settle();
    add(form("<p>Lendo…</p>"));
    await settle(800);
    add(`<input id="late" ${FIELD}>`, $("#w"));
    await settle(200);
    assert.equal(focus(), "w");
  });

  it("o campo que o app escolheu fica; quem já mexeu na janela fica onde está", async () => {
    const { add, $, page, focus, settle } = await openAt(`<main><button id="open">Editar</button></main>`);
    add(form(`<input id="name" ${FIELD}><input id="price" pos="20 120 200 40">`));
    $("#price").focus();
    await settle();
    assert.equal(focus(), "price");
    $("#w").remove();
    await settle();
    add(form(`<p id="text">Lendo…</p>`));
    await settle(40);
    page.ponteiro("pointerdown", $("#text"));
    add(`<input id="name" ${FIELD}>`, $("#w"));
    await settle();
    assert.equal(focus(), "w", "o toque dela, depois de a janela abrir");
    $("#w").remove();
    await settle();
    add(form("<p>Lendo…</p>"));
    await settle(40);
    page.tecla("Tab");
    add(`<input id="name" ${FIELD}>`, $("#w"));
    await settle();
    assert.equal(focus(), "w", "o Tab");
  });

  it("o botão em que o navegador começa um <dialog> não é a escolha da pessoa", async () => {
    const { add, $, focus, settle } = await openAt(`<main><button id="open">Editar</button></main>`, { options: { janelas: "dialog[open]" } });
    add(`<dialog open id="d"><h2>Novo item</h2><button id="scan">Ler o código</button><input id="name" ${FIELD}></dialog>`);
    $("#scan").focus();
    await settle();
    assert.equal(focus(), "name");
  });

  it("no celular, o foco fica na janela", async () => {
    const { add, focus, settle } = await openAt(`<main><button id="open">Editar</button></main>`, { page: { celular: true } });
    add(form(`<input id="name" ${FIELD}>`));
    await settle(700);
    assert.equal(focus(), "w");
  });

  it("a janela de baixo, quando a de cima fecha, não volta para o primeiro campo; outra no mesmo lugar, sim", async () => {
    const { add, $, focus, settle } = await openAt(`<main><button id="open">Editar</button></main>`);
    add(form(`<input id="name" ${FIELD}>`));
    await settle();
    $("#save").focus();
    const ask = add(`<div class="sheet" id="ask" tabindex="-1"><h3>Salvar as mudanças?</h3><button id="yes">Salvar</button></div>`);
    await settle();
    assert.equal(focus(), "ask");
    $("#yes").focus();
    ask.remove();
    $("#yes")?.blur();
    await settle(700);
    assert.equal(focus(), "w");
    $("h3").textContent = "Colar mensagem";
    add("<p></p>", $("#w"));
    await settle();
    assert.equal(focus(), "name");
  });

  it("o Adicionar e abrir outro: o cursor volta ao primeiro campo quando ele esvazia", async () => {
    const { add, $, focus, settle, touch } = await openAt(`<main><button id="open">Editar</button></main>`);
    add(form(`<input id="name" ${FIELD}><button id="more"><svg></svg>Adicionar e abrir outro</button>`));
    await settle(700);
    $("#name").value = "Furadeira";
    touch($("#save"));
    await settle(700);
    assert.equal(focus(), "save", "os outros botões ficam com o foco");
    touch($("#more"));
    await settle(700);
    assert.equal(focus(), "more", "ainda salvando");
    $("#name").value = "";
    await settle();
    assert.equal(focus(), "name");
  });

  it("a folha de uma caixa de seleção por cima: espera", async () => {
    const { add, focus, settle, page } = await openAt(`<main><button id="open">Editar</button></main>`);
    window.__selectSheet = { isOpen: () => true };
    page.ativo().blur?.();
    add(form(`<input id="name" ${FIELD}>`));
    await settle();
    assert.notEqual(focus(), "name");
    delete window.__selectSheet;
  });

  it("o campo desenhado de novo recebe o cursor outra vez", async () => {
    const { add, $, focus, settle } = await openAt(`<main><button id="open">Editar</button></main>`);
    add(form(`<input id="name" ${FIELD}>`));
    await settle(2000);
    $("#name").blur();
    $("#name").remove();
    add(`<input id="name2" ${FIELD}>`, $("#w"));
    await settle();
    assert.equal(focus(), "name2");
  });
});

describe("accessibility: a tela que chega já com o cursor no Procurar, no computador", () => {
  const SCREEN = `<aside class="side"><input id="side-search" type="search" pos="0 300 100 40"><button data-caminho="/tarefas" id="tasks">Tarefas</button></aside>
    <main><h1>Agora</h1><p><button id="see">Ver tudo</button><a href="#" id="link">Ver</a></p></main>`;
  const goTo = ({ $, add }, title, inside) => { $("h1").textContent = title; $("p").remove(); add(`<p>${inside}</p>`, $("main")); };
  const SEARCH_FIELD = `<input id="search" type="search" ${FIELD}>`;

  it("o módulo que abre: o Procurar da primeira tela, quando os dados chegam e a abertura sai da frente", async () => {
    const { $, add, focus, settle } = await openAt("", { first: true });
    await settle(1000);
    add(SCREEN);
    await settle(1000);
    assert.equal(focus(), "body", "o da barra lateral não conta");
    add(SEARCH_FIELD, $("main"));
    const cover = add(`<div class="opening" pos="0 0 1280 800"></div>`);
    await settle(300);
    assert.equal(focus(), "body");
    cover.remove();
    await settle();
    assert.equal(focus(), "search");
  });

  it("a aba, o botão ou a linha que leva a outra tela; a mesma tela, só pela aba", async () => {
    const app = await openAt(SCREEN), { $, focus, settle, touch } = app;
    touch($("#see"));
    await settle(700);
    assert.equal(focus(), "see", "a tela é a mesma");
    touch($("#link"), () => setTimeout(() => goTo(app, "Tarefas", `${SEARCH_FIELD}<button id="row">Regar</button>`), 200));
    await settle(300);
    assert.equal(focus(), "search");
    touch($("#row"));
    await settle(700);
    assert.equal(focus(), "row");
    touch($("#tasks"));
    await settle();
    assert.equal(focus(), "search");
  });

  it("o Voltar; o que recebeu o foco pelo teclado fica", async () => {
    const app = await openAt(SCREEN), { $, page, focus, settle } = app;
    $("#link").focus();
    page.tecla("Enter");
    goTo(app, "Tarefas", SEARCH_FIELD);
    $("#tasks").focus();
    await settle(700);
    assert.equal(focus(), "tasks", "o Enter numa linha da barra lateral: as setas e o Tab seguem dali");
    page.ativo().blur();
    page.win.dispatchEvent(new Evento("popstate"));
    goTo(app, "Agora", SEARCH_FIELD);
    await settle();
    assert.equal(focus(), "search");
  });

  it("quem já está escrevendo ou já tocou noutra coisa fica", async () => {
    const app = await openAt(SCREEN), { $, page, focus, settle, touch } = app;
    touch($("#link"), () => goTo(app, "Tarefas", `<input id="other" pos="20 200 200 40">`));
    $("#other").focus();
    app.add(SEARCH_FIELD, $("main"));
    await settle(700);
    assert.equal(focus(), "other");
    $("#other").blur();
    touch($("#tasks"), () => goTo(app, "Listas", `<button id="first">Casa</button>`));
    await settle(40);
    page.ponteiro("pointerdown", $("#first"));
    $("#first").focus();
    app.add(SEARCH_FIELD, $("main"));
    await settle(700);
    assert.equal(focus(), "first");
  });

  it("com uma janela aberta, espera ela fechar", async () => {
    const app = await openAt(SCREEN), { $, add, focus, settle } = app;
    const w = add(`<div class="sheet" id="w"><h3>Item</h3><button id="go">Ver o item</button></div>`);
    await settle();
    goTo(app, "Tarefas", SEARCH_FIELD);
    await settle(200);
    assert.equal(focus(), "w");
    w.remove();
    $("#w")?.blur();
    app.page.ativo().blur?.();
    await settle();
    assert.equal(focus(), "search");
  });

  it("sem o Procurar, o campo marcado com data-main-field; sem ele, nada", async () => {
    const app = await openAt(SCREEN), { $, focus, settle, touch } = app;
    touch($("#link"), () => goTo(app, "Conversa", `<input id="any" ${FIELD}><textarea id="message" data-main-field pos="20 400 300 60"></textarea>`));
    await settle();
    assert.equal(focus(), "message");
    touch($("#tasks"), () => goTo(app, "Gráficos", `<input id="any" ${FIELD}>`));
    await settle(700);
    assert.equal(focus(), "tasks");
  });

  it("as abas da tela: a outra aba também é outra tela; a do Adicionar e a de uma janela, não", async () => {
    const tab = (id, on) => `<button role="tab" id="${id}" aria-selected="${on}">${id}</button>`;
    const app = await openAt(`<main><h1>Configurações</h1><nav class="seg">${tab("data", true)}${tab("about", false)}${tab("new", false)}</nav>${SEARCH_FIELD}</main>`), { $, add, page, focus, settle, touch } = app;
    page.ativo().blur();
    page.win.dispatchEvent(new Evento("popstate"));
    $("#data").setAttribute("aria-selected", "false");
    $("#about").setAttribute("aria-selected", "true");
    await settle();
    assert.equal(focus(), "search");
    $("#new").classList.add("new");
    touch($("#new"));
    await settle(700);
    assert.equal(focus(), "new");
    add(`<div class="sheet" id="w"><h3>Item</h3>${tab("inner", true)}</div>`);
    await settle();
    touch($("#inner"));
    $("#w").remove();
    await settle(700);
    assert.notEqual(focus(), "search");
  });

  it("no celular, nunca", async () => {
    const app = await openAt(SCREEN, { page: { celular: true } }), { $, focus, settle, touch } = app;
    touch($("#tasks"), () => goTo(app, "Tarefas", SEARCH_FIELD));
    await settle(700);
    assert.equal(focus(), "tasks");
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
