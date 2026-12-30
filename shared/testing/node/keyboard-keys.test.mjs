// O teclado no computador, numa página de mentira (tests/_page.mjs) com o app dentro de um Shadow DOM, como nos apps em Lit. (o data-focus).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { newPage } from "./_page.mjs";

newPage();
await import("../frontend/src/shared/keyboard-keys.js");
const { tecladoComputador: computerKeyboard, realcarBusca: highlightSearch } = window;

const OPTIONS = { janelas: ".sheet, .leave-box", adicionar: ".tab.fab" };
const GREEN = 'style="background-color: rgb(26, 127, 55)"';

/** O app: um host com Shadow DOM na página, o HTML dentro e o teclado ligado como nos apps. */
function app(html, options = OPTIONS, page = {}) {
  const p = newPage(page);
  const host = p.html("<app-teste></app-teste>");
  const root = host.attachShadow({ mode: "open" });
  p.html(html, root);
  computerKeyboard({ raiz: () => root, ...options });
  const $ = (s) => root.querySelector(s);
  return { p, host, raiz: root, $, foco: () => p.ativo().id || p.ativo().localName };
}

describe("teclas: o Tab fica dentro da janela aberta", () => {
  const DIALOG = `
    <nav class="lateral"><button id="sidebar">Agora</button></nav>
    <div class="sheet" role="dialog">
      <div class="sheet-head"><h2>Nova tarefa</h2><button id="x" tabindex="-1" aria-label="Fechar">x</button></div>
      <label class="field"><span class="flabel" tabindex="-1" aria-expanded="true">Título</span><input id="titulo"></label>
      <div class="field"><span class="flabel" tabindex="-1" aria-expanded="true">Onde</span>
        <div class="chip-row"><button id="nenhum">Nenhum</button><button id="casa" class="on">Casa</button><button id="bens">Bens</button></div>
      </div>
      <button id="pulado" data-sem-tab>Ajuda</button>
      <div inert><button id="inerte">Inerte</button></div>
      <button id="escondido" hidden>Escondido</button>
      <button id="fantasma" style="visibility: hidden">Fantasma</button>
      <button id="salvar" class="btn primary">Salvar</button>
    </div>`;

  it("da última parada volta à primeira, e o contrário; o campo de escolhas é uma parada só, na escolhida", () => {
    const { p, $, foco: focus } = app(DIALOG);
    $("#salvar").focus();
    const ev = p.tecla("Tab");
    assert.ok(ev.defaultPrevented, "o navegador não leva o foco para a tela de trás");
    assert.equal(focus(), "titulo");
    p.tecla("Tab");
    assert.equal(focus(), "casa", "no Onde, a escolhida (Casa), não a primeira");
    p.tecla("Tab");
    assert.equal(focus(), "salvar", "o X, os títulos que fecham, o data-sem-tab, o inert e o escondido ficam fora");
    p.tecla("Tab", { shiftKey: true });
    assert.equal(focus(), "casa");
    p.tecla("Tab", { shiftKey: true });
    p.tecla("Tab", { shiftKey: true });
    assert.equal(focus(), "salvar", "com o Shift, da primeira para a última");
  });

  it("de uma opção que não é a escolhida, o Tab sai do campo; sem nenhuma escolhida, a parada é a primeira", () => {
    const { p, $, foco: focus } = app(DIALOG.replace(' class="on"', ""));
    $("#bens").focus();
    p.tecla("Tab");
    assert.equal(focus(), "salvar");
    $("#bens").focus();
    p.tecla("Tab", { shiftKey: true });
    assert.equal(focus(), "titulo");
    p.tecla("Tab");
    assert.equal(focus(), "nenhum");
  });

  it("com o foco na tela de trás, o Tab entra na janela (pelo começo; com o Shift, pelo fim)", () => {
    const { p, $, foco: focus } = app(DIALOG);
    $("#sidebar").focus();
    p.tecla("Tab");
    assert.equal(focus(), "titulo");
    $("#sidebar").focus();
    p.tecla("Tab", { shiftKey: true });
    assert.equal(focus(), "salvar");
  });

  it("a pergunta de salvar por cima da janela: o Tab fica nela", () => {
    const { p, $, foco: focus } = app(`${DIALOG}<div class="leave-box"><button id="descartar">Descartar</button><button id="sim">Salvar</button></div>`);
    $("#sim").focus();
    p.tecla("Tab");
    assert.equal(focus(), "descartar");
    p.tecla("Tab");
    assert.equal(focus(), "sim");
  });

  it("sem janela aberta (ou fechada, escondida), o Tab é o do navegador", () => {
    const { p, $, foco: focus } = app(DIALOG.replace('class="sheet"', 'class="sheet" hidden'));
    $("#sidebar").focus();
    assert.equal(p.tecla("Tab").defaultPrevented, false);
    assert.equal(focus(), "sidebar");
    const blank = app(`<div class="sheet"><p>Nada para focar</p></div><button id="b">B</button>`);
    blank.$("#b").focus();
    assert.equal(blank.p.tecla("Tab").defaultPrevented, false, "uma janela sem nada que pegue o foco");
  });

  it("um atalho que o app já tratou, o Ctrl, o Alt e o ⌘ ficam com o app; uma caixa de seleção aberta cuida das teclas dela", () => {
    const { p, $, foco: focus } = app(DIALOG);
    $("#salvar").focus();
    for (const mods of [{ ctrlKey: true }, { altKey: true }, { metaKey: true }]) assert.equal(p.tecla("Tab", mods).defaultPrevented, false);
    p.html('<div class="ss-wrap"><button>Opção</button></div>');
    assert.equal(p.tecla("Tab").defaultPrevented, false);
    assert.equal(focus(), "salvar");
    p.doc.querySelector(".ss-wrap").remove();
    p.tecla("Tab");
    assert.equal(focus(), "titulo", "fechada a caixa, o Tab volta a valer");
  });

  it("uma tecla que outro já tratou (antes, na janela) fica com ele", () => {
    const p = newPage();
    p.win.addEventListener("keydown", (e) => e.preventDefault(), true);
    p.html(DIALOG);
    computerKeyboard({ raiz: () => p.doc, janelas: ".sheet" });
    p.doc.getElementById("salvar").focus();
    p.tecla("Tab");
    assert.equal(p.ativo().id, "salvar");
  });
});

describe("teclas: as setas nos campos de escolhas", () => {
  // duas linhas de dois botões (pos="x y largura altura"), e um inativo
  const GRID = `
    <section class="panel">
      <div class="seg">
        <button id="a" pos="0 0 100 40">A</button><button id="b" pos="110 0 100 40">B</button>
        <button id="c" pos="0 50 100 40">C</button><button id="d" pos="110 50 100 40">D</button>
        <button id="off" disabled pos="220 0 100 40">Inativo</button>
      </div>
      <div class="seg"><button id="so" pos="0 100 100 40">Sozinho</button><button id="sumido" hidden>Sumido</button></div>
      <div class="seg"><input id="nota" pos="0 150 100 40"><button id="n2" pos="110 150 100 40">Ok</button></div>
    </section>`;

  it("para o lado, a opção do lado (no fim da linha, a primeira da de baixo); Home e End, a primeira e a última", () => {
    const { p, $, foco: focus } = app(GRID);
    $("#a").focus();
    const ev = p.tecla("ArrowRight");
    assert.ok(ev.defaultPrevented && ev._stopped, "a tela de trás não se mexe");
    assert.equal(focus(), "b");
    p.tecla("ArrowRight");
    assert.equal(focus(), "c");
    p.tecla("End");
    assert.equal(focus(), "d", "o inativo fica de fora");
    p.tecla("ArrowRight");
    assert.equal(focus(), "d", "na última, fica");
    p.tecla("Home");
    assert.equal(focus(), "a");
    assert.ok(p.tecla("ArrowLeft").defaultPrevented, "na primeira, fica, sem rolar a página");
    assert.equal(focus(), "a");
  });

  it("para cima e para baixo, a opção da linha de cima ou de baixo, a mais perto na mesma coluna", () => {
    const { p, $, foco: focus } = app(GRID);
    $("#b").focus();
    p.tecla("ArrowDown");
    assert.equal(focus(), "d");
    p.tecla("ArrowLeft");
    p.tecla("ArrowUp");
    assert.equal(focus(), "a", "de C, a de cima na mesma coluna");
    $("#d").focus();
    const end = p.tecla("ArrowDown");
    assert.equal(end.defaultPrevented, false, "sem linha embaixo e fora de uma janela, a página rola como sempre");
    assert.equal(focus(), "d");
  });

  it("num campo de texto, numa escolha sozinha ou fora de uma escolha, as setas ficam com o navegador", () => {
    const { p, $ } = app(`${GRID}<button id="solto">Solto</button>`);
    for (const id of ["nota", "so", "solto"]) {
      $(`#${id}`).focus();
      assert.equal(p.tecla("ArrowRight").defaultPrevented, false, id);
    }
    $("#a").focus();
    assert.equal(p.tecla("Enter").defaultPrevented, false, "o Enter escolhe pelo próprio botão");
  });

  it("com uma janela aberta, as escolhas da tela de trás não andam", () => {
    const { p, $ } = app(`${GRID}<div class="sheet"><button id="ok">Ok</button></div>`);
    $("#a").focus();
    assert.equal(p.tecla("ArrowRight").defaultPrevented, false);
  });

  // numa janela: o título, o Onde (duas linhas) e o Prazo (uma linha)
  const DIALOG = `
    <div class="sheet">
      <input id="t" pos="0 0 300 40">
      <div class="chip-row">
        <button id="s1" pos="0 50 100 40">Nenhum</button><button id="s2" class="on" pos="110 50 100 40">Casa</button>
        <button id="s3" pos="0 100 100 40">Bens</button>
      </div>
      <div class="chip-row" role="radiogroup">
        <button id="p1" pos="0 150 100 40" role="radio">Hoje</button><button id="p2" pos="110 150 100 40" role="radio" aria-checked="false">Amanhã</button>
      </div>
    </div>`;

  it("numa janela, sem linha ali, o campo de antes ou o seguinte (sem dar a volta)", () => {
    const { p, $, foco: focus } = app(DIALOG);
    $("#s2").focus();
    p.tecla("ArrowDown");
    assert.equal(focus(), "s3", "a linha de baixo do Onde");
    p.tecla("ArrowDown");
    assert.equal(focus(), "p1", "depois do Onde, o Prazo");
    p.tecla("ArrowRight");
    const end = p.tecla("ArrowDown");
    assert.ok(end.defaultPrevented, "no último campo, fica, sem rolar a tela de trás");
    assert.equal(focus(), "p2");
    p.tecla("ArrowUp");
    assert.equal(focus(), "s2", "de volta ao Onde, na escolhida");
    $("#s1").focus();
    p.tecla("ArrowUp");
    assert.equal(focus(), "t", "antes do Onde, o título");
  });

  it("no primeiro campo da janela, a seta para cima fica nele", () => {
    const { p, $, foco: focus } = app(DIALOG.replace('<input id="t" pos="0 0 300 40">', ""));
    $("#s1").focus();
    assert.ok(p.tecla("ArrowUp").defaultPrevented);
    assert.equal(focus(), "s1");
  });
});

describe("teclas: a busca e a lista de resultados", () => {
  const SEARCH = `
    <div class="sheet">
      <div class="search"><input type="search" id="q" value="bal"></div>
      <ul data-results>
        <li><button id="r1">Balança</button><button id="r1x" aria-label="Apagar">x</button></li>
        <li><button id="r2">Balde</button></li>
        <li><button id="r3" disabled>Balão</button></li>
        <li><span class="grp-h" tabindex="-1">Cozinha</span><button id="r4">Bala</button></li>
      </ul>
      <button id="depois">Limpar</button>
      <button id="salvar" class="btn primary">Salvar</button>
    </div>`;

  it("a seta para baixo vai do campo ao primeiro resultado; as setas andam entre eles; para cima no primeiro, o campo", () => {
    const { p, host, $, foco: focus } = app(SEARCH);
    $("#q").focus();
    p.ponteiro("pointerdown", $("#q"));
    const ev = p.tecla("ArrowDown");
    assert.ok(ev.defaultPrevented);
    assert.equal(focus(), "r1");
    assert.equal(host.getAttribute("data-focus"), "teclado", "do campo à lista, agora é o teclado que anda");
    p.tecla("ArrowDown");
    assert.equal(focus(), "r2");
    p.tecla("ArrowDown");
    assert.equal(focus(), "r4", "o inativo fica de fora");
    p.tecla("ArrowDown");
    assert.equal(focus(), "r4", "no último, fica");
    p.tecla("Home");
    assert.equal(focus(), "r1");
    p.tecla("End");
    assert.equal(focus(), "r4");
    p.tecla("ArrowUp");
    p.tecla("ArrowUp");
    assert.equal(focus(), "r1");
    p.tecla("ArrowUp");
    assert.equal(focus(), "q", "para cima no primeiro, volta ao campo");
  });

  it("o Tab pula a lista: do campo ou de um resultado, o que vem depois dela; com o Shift, de um resultado, o campo", () => {
    const { p, $, foco: focus } = app(SEARCH);
    $("#q").focus();
    p.tecla("Tab");
    assert.equal(focus(), "depois");
    for (const id of ["r1", "r1x", "r2", "r4"]) {
      assert.equal($(`#${id}`).tabIndex, -1, `${id} fora do Tab`);
      assert.ok($(`#${id}`).hasAttribute("data-res"));
    }
    $("#r2").focus();
    p.tecla("Tab");
    assert.equal(focus(), "depois");
    $("#r2").focus();
    p.tecla("Tab", { shiftKey: true });
    assert.equal(focus(), "q");
  });

  it("para os lados, os outros botões da linha; deles, para baixo e para cima, a linha seguinte e a de antes", () => {
    const { p, $, foco: focus } = app(SEARCH);
    $("#q").focus();
    p.tecla("ArrowDown");
    assert.ok(p.tecla("ArrowRight").defaultPrevented);
    assert.equal(focus(), "r1x");
    assert.equal(p.tecla("ArrowRight").defaultPrevented, false, "no último, a página fica com a tecla");
    p.tecla("ArrowDown");
    assert.equal(focus(), "r2", "a linha seguinte, no botão que a abre");
    p.tecla("ArrowUp");
    p.tecla("ArrowRight");
    p.tecla("ArrowLeft");
    assert.equal(focus(), "r1");
    p.tecla("ArrowRight");
    p.tecla("ArrowUp");
    assert.equal(focus(), "q", "da primeira linha, o campo");
  });

  it("o data-abre: o botão que abre a linha vem antes do primeiro (o círculo de resolver fica para o lado)", () => {
    const { p, $, foco: focus } = app(`
      <input type="search" id="q">
      <div data-results>
        <div data-resultado><button id="c1">✓</button><div role="button" tabindex="0" data-abre id="n1">Balança</div></div>
        <div data-resultado><button id="c2">✓</button><div role="button" tabindex="0" data-abre id="n2">Balde</div></div>
      </div>`);
    $("#q").focus();
    p.tecla("ArrowDown");
    assert.equal(focus(), "n1");
    p.tecla("ArrowLeft");
    assert.equal(focus(), "c1");
    p.tecla("ArrowDown");
    assert.equal(focus(), "n2");
    p.tecla("Tab");
    for (const id of ["c1", "n1", "c2", "n2"]) assert.equal($(`#${id}`).tabIndex, -1, `${id} fora do Tab`);
  });

  it("os resultados em vários cartões, um por grupo: a seta passa de um para o outro; a lista de outra busca fica de fora", () => {
    const { p, $, foco: focus } = app(`
      <aside><input type="search" id="sidebar"><div data-results><button data-resultado id="l1">Casa</button></div></aside>
      <input type="search" id="q">
      <section data-results><h2>Sala</h2><button data-resultado id="a1">Um</button></section>
      <section data-results></section>
      <section data-results><h2>Cozinha</h2><button data-resultado id="b1">Dois</button><button data-resultado id="b2">Três</button></section>
      <input type="search" id="q2">
      <section data-results><button data-resultado id="o1">Outra</button></section>`);
    $("#q").focus();
    for (const id of ["a1", "b1", "b2", "b2"]) {
      p.tecla("ArrowDown");
      assert.equal(focus(), id);
    }
    p.tecla("Home");
    assert.equal(focus(), "a1");
    p.tecla("ArrowUp");
    assert.equal(focus(), "q");
    $("#sidebar").focus();
    p.tecla("ArrowDown");
    p.tecla("ArrowDown");
    assert.equal(focus(), "l1", "a da barra lateral é só dela");
  });

  it("uma lista marcada dentro de outra conta uma vez; um campo sem lista dele vai à primeira depois", () => {
    const { p, $, foco: focus } = app(`
      <input type="search" id="q1"><input type="search" id="q">
      <div data-results><div data-results><button data-resultado id="a1">Um</button></div><button data-resultado id="a2">Dois</button></div>`);
    $("#q").focus();
    for (const id of ["a1", "a2", "a2"]) {
      p.tecla("ArrowDown");
      assert.equal(focus(), id);
    }
    $("#q1").focus();
    p.tecla("ArrowDown");
    assert.equal(focus(), "a1");
  });

  it("sem resultados, a seta fica no campo", () => {
    const blank = app(`<input type="search" id="q"><ul data-results></ul><ul data-results><li><span>Nada</span></li></ul>`);
    blank.$("#q").focus();
    assert.equal(blank.p.tecla("ArrowDown").defaultPrevented, false);
    assert.equal(blank.foco(), "q");
  });

  it("fora de uma janela, com data-busca: o Shift + Tab volta ao campo; o Tab, o navegador (os resultados já estão fora dele)", () => {
    const { p, $, foco: focus } = app(`
      <ul data-results><li><button id="antes">Antes do campo</button></li></ul>
      <div data-busca><input id="q2"></div>
      <ol data-results><li><button id="r1">Um</button></li><li><button id="r2">Dois</button></li></ol>
      <button id="fim">Fim</button>`);
    $("#q2").focus();
    p.tecla("ArrowDown");
    assert.equal(focus(), "r1", "a lista depois do campo, não a de antes");
    assert.equal(p.tecla("Tab").defaultPrevented, false);
    $("#r2").focus();
    p.tecla("Tab", { shiftKey: true });
    assert.equal(focus(), "q2");
    $("#antes").focus();
    p.tecla("Tab", { shiftKey: true });
    assert.equal(focus(), "antes", "uma lista sem campo antes dela");
  });
});

describe("teclas: o F2 e o F4", () => {
  const SCREEN = `
    <main>
      <section class="panel" id="card"><input id="nome"><button class="btn primary" id="verde" ${GREEN}>Salvar</button></section>
      <section class="panel" id="card2"><input id="outro"><button class="btn primary" id="azul">Salvar</button></section>
      <nav><button class="tab fab" aria-label="Adicionar" id="mais" hidden>+</button><button class="tab fab" aria-label="Adicionar" id="mais2"><span id="cruz">+</span></button></nav>
    </main>`;
  const taps = (root) => {
    const l = [];
    root.addEventListener("click", (e) => l.push(e.target.id));
    return l;
  };

  it("o F2 toca no Adicionar à vista (sem ele, no da barra escondida); com uma janela aberta, nada", () => {
    const { p, raiz: root } = app(SCREEN);
    const l = taps(root);
    assert.ok(p.tecla("F2").defaultPrevented);
    assert.deepEqual(l, ["mais2"]);
    root.querySelector("#mais2").remove();
    p.tecla("F2");
    assert.deepEqual(l, ["mais2", "mais"], "no computador, a barra de baixo fica escondida");
    for (const mods of [{ shiftKey: true }, { repeat: true }, { ctrlKey: true }]) p.tecla("F2", mods);
    root.querySelector("#mais").remove();
    assert.ok(p.tecla("F2").defaultPrevented, "sem o botão, só não faz nada");
    p.html('<div class="sheet"><button id="j">Ok</button></div>', root);
    root.querySelector("#j").focus();
    assert.equal(p.tecla("F2").defaultPrevented, false);
    assert.deepEqual(l, ["mais2", "mais"]);
  });

  it("o F1 põe o foco no Procurar: o da janela de cima, senão o da tela (antes que o da barra lateral); sem busca, nada", () => {
    const { p, raiz: root } = app(`
      <aside class="side"><input id="sidebar" type="search" aria-label="Procurar nas listas"></aside>
      <main><input id="nome"><input id="tela" type="search" aria-label="Procurar nos itens" hidden><input id="tela2" type="search" aria-label="Procurar nos itens"></main>`);
    const $ = (s) => root.querySelector(s);
    $("#tela2").value = "lei";
    let sel = 0;
    $("#tela2").select = () => sel++;
    const ev = p.tecla("F1");
    assert.ok(ev.defaultPrevented, "o F1 do navegador (a ajuda) não abre");
    assert.equal(p.ativo().id, "tela2", "o da tela à vista, não o escondido nem o da lateral");
    assert.equal(sel, 1, "o texto já escolhido");
    assert.equal(document.documentElement.getAttribute("data-focus"), "teclado");
    $("#nome").focus();
    for (const mods of [{ shiftKey: true }, { repeat: true }, { ctrlKey: true }]) p.tecla("F1", mods);
    assert.equal(p.ativo().id, "nome", "com Shift, repetido ou Ctrl, nada");
    $("#tela2").remove();
    p.tecla("F1");
    assert.equal(p.ativo().id, "sidebar", "a tela sem busca: o da barra lateral");
    // passando o mouse, o campo diz a tecla
    p.ponteiro("pointerover", $("#sidebar"));
    assert.equal($("#sidebar").title, "Procurar nas listas (F1)");
    // com uma janela aberta, a busca dela; a janela sem busca, nada
    p.html('<div class="sheet"><button id="ok">Ok</button></div>', root);
    $("#ok").focus();
    assert.equal(p.tecla("F1").defaultPrevented, false);
    assert.equal(p.ativo().id, "ok");
    p.html('<div data-busca><input id="jan"></div>', $(".sheet"));
    p.tecla("F1");
    assert.equal(p.ativo().id, "jan");
    p.ponteiro("pointerover", $("#sidebar"));
    assert.equal($("#sidebar").title, "Procurar nas listas (F1)", "o da tela de trás não muda (já dizia)");
    $("#sidebar").title = "";
    p.ponteiro("pointerover", $("#sidebar"));
    assert.equal($("#sidebar").title, "", "com a janela aberta, o F1 é o da janela");
    $(".sheet").remove();
    $("#sidebar").remove();
    $("#nome").focus();
    assert.equal(p.tecla("F1").defaultPrevented, false, "sem busca nenhuma");
    assert.equal(p.ativo().id, "nome");
  });

  it("o F3 toca no Conversar à vista; com uma janela aberta ou sem ele, nada; a opção pode ser uma função", () => {
    const { p, raiz: root } = app(`
      <main><button aria-label="Conversar com a IA" id="esc" hidden>c</button><button aria-label="Conversar com a IA" id="conv">c</button><input id="nome"></main>`);
    const l = taps(root);
    root.querySelector("#nome").focus();
    assert.ok(p.tecla("F3").defaultPrevented, "o F3 do navegador (procurar de novo) não age");
    assert.deepEqual(l, ["conv"], "o que está à vista, também escrevendo num campo");
    for (const mods of [{ shiftKey: true }, { repeat: true }, { ctrlKey: true }]) p.tecla("F3", mods);
    assert.deepEqual(l, ["conv"]);
    p.ponteiro("pointerover", root.querySelector("#conv"));
    assert.equal(root.querySelector("#conv").title, "Conversar com a IA (F3)");
    p.html('<div class="sheet"><button id="ok">Ok</button></div>', root);
    assert.equal(p.tecla("F3").defaultPrevented, false, "com uma janela aberta, nada");
    root.querySelector(".sheet").remove();
    root.querySelector("#conv").remove();
    assert.equal(p.tecla("F3").defaultPrevented, false, "sem o Conversar à vista (o Usar IA desligado), nada");
    assert.deepEqual(l, ["conv"]);
    let n = 0;
    const f = app("<main></main>", { ...OPTIONS, conversar: () => n++ });
    assert.ok(f.p.tecla("F3").defaultPrevented);
    assert.equal(n, 1, "o CorrerIA: a Conversa é uma tela");
    assert.equal(app("<main></main>", { ...OPTIONS, conversar: "" }).p.tecla("F3").defaultPrevented, false);
  });

  it("o Ctrl+> abre tudo, o Ctrl+< fecha tudo e o F6 toca no botão: o da janela, o do cartão do foco ou o primeiro da tela", () => {
    const { p, raiz: root, $ } = app(`
      <aside class="side"><button class="fold-all-button" id="sidebar" data-estado="fechar">Fechar tudo</button></aside>
      <main>
        <button class="fold-all-button" id="oculto" hidden>Abrir tudo</button>
        <button class="fold-all-button" id="tela" data-estado="fechar">Fechar tudo</button>
        <section class="panel"><input id="campo"><button class="fold-all-button" id="cartao" data-estado="abrir">Abrir tudo</button></section>
      </main>`);
    const requests = [];
    window.dobrarTudo = { alternar: (b, wants) => requests.push([b.id, wants]) };
    const l = taps(root);
    const ev = p.tecla(">", { ctrlKey: true, shiftKey: true, code: "Period" });
    assert.ok(ev.defaultPrevented);
    assert.deepEqual(requests, [["tela", "abrir"]], "sem foco num cartão: o primeiro da tela, não o escondido nem o da lateral");
    p.tecla("<", { ctrlKey: true, shiftKey: true, code: "Comma" });
    p.tecla(",", { metaKey: true, code: "Comma" });
    assert.deepEqual(requests.slice(1), [["tela", "fechar"], ["tela", "fechar"]], "com o Shift ou sem ele, e o ⌘ do Mac");
    $("#campo").focus();
    p.tecla(".", { ctrlKey: true, code: "Period" });
    assert.deepEqual(requests.at(-1), ["cartao", "abrir"], "o do cartão onde está o foco");
    p.tecla("F6");
    assert.deepEqual(l, ["cartao"], "o F6 faz o que o botão diz");
    for (const mods of [{ shiftKey: true }, { repeat: true }]) p.tecla("F6", mods);
    p.tecla(">", { ctrlKey: true, repeat: true, code: "Period" });
    p.tecla("c", { ctrlKey: true, code: "KeyC" });
    assert.equal(requests.length, 4, "repetido ou outra tecla com o Ctrl, nada");
    p.ponteiro("pointerover", $("#cartao"));
    assert.equal($("#cartao").title, "Abrir tudo (F6 ou Ctrl+>)");
    // a janela: só o dela
    p.html('<div class="sheet"><div class="fold-all-line"><button class="fold-all-button" id="jan" data-estado="fechar">Fechar tudo</button></div><button id="ok">Ok</button></div>', root);
    $("#ok").focus();
    p.tecla("<", { ctrlKey: true, code: "Comma" });
    assert.deepEqual(requests.at(-1), ["jan", "fechar"]);
    p.ponteiro("pointerover", $("#jan"));
    assert.equal($("#jan").title, "Fechar tudo (F6 ou Ctrl+<)");
    $("#jan").remove();
    assert.equal(p.tecla("F6").defaultPrevented, false, "a janela sem o botão: nada (o da tela de trás fica)");
    assert.equal(p.tecla(">", { ctrlKey: true, code: "Period" }).defaultPrevented, false);
    delete window.dobrarTudo;
    root.querySelector(".sheet").remove();
    assert.equal(p.tecla(">", { ctrlKey: true, code: "Period" }).defaultPrevented, false, "sem o fold-all.js, nada");
  });

  it("sem a raiz do app (antes do primeiro desenho), o F1, o F3, o F6 e o Ctrl+> não fazem nada", () => {
    const { p } = app(
      '<main><input id="b" type="search"><button aria-label="Conversar com a IA" id="c">c</button><button class="fold-all-button" id="d">Abrir tudo</button></main>',
      { ...OPTIONS, raiz: () => null },
    );
    window.dobrarTudo = { alternar: () => assert.fail("sem a raiz, nada") };
    for (const [k, m] of [["F1"], ["F3"], ["F6"], [">", { ctrlKey: true, code: "Period" }]]) assert.equal(p.tecla(k, m).defaultPrevented, false, k);
    delete window.dobrarTudo;
    assert.equal(p.ativo().localName, "body");
  });

  it("o F3 como função: passando o mouse, nenhum botão diz o F3", () => {
    const { p, $ } = app('<main><button aria-label="Conversar com a IA" id="c">c</button></main>', { ...OPTIONS, conversar: () => {} });
    p.ponteiro("pointerover", $("#c"));
    assert.equal($("#c").title, "", "a Conversa é uma tela (o CorrerIA), não um botão");
  });

  it("o F6 com o Abrir tudo só na barra lateral, e o foco num cartão sem ele: o da barra lateral", () => {
    const { p, raiz: root, $ } = app(`
      <aside class="side"><button class="fold-all-button" id="sidebar" data-estado="abrir">Abrir tudo</button></aside>
      <main><section class="panel"><input id="campo"></section></main>`);
    const l = taps(root);
    $("#campo").focus();
    assert.ok(p.tecla("F6").defaultPrevented);
    assert.deepEqual(l, ["sidebar"]);
  });

  it("o F2 com uma função; sem a opção adicionar, nada", () => {
    let n = 0;
    const { p } = app("<main></main>", { ...OPTIONS, adicionar: () => n++ });
    p.tecla("F2");
    assert.equal(n, 1);
    const without = app("<main></main>", { janelas: ".sheet" });
    assert.equal(without.p.tecla("F2").defaultPrevented, false);
  });

  it("o F4 sem janela: o botão verde do cartão do foco, depois de o campo entregar o que foi escrito", async () => {
    const { p, raiz: root, $, foco: focus } = app(SCREEN);
    const l = taps(root);
    let hasLeft = 0;
    $("#nome").addEventListener("focusout", () => hasLeft++);
    $("#nome").focus();
    const ev = p.tecla("F4");
    assert.ok(ev.defaultPrevented && ev._stopped);
    assert.equal(hasLeft, 1, "o blur antes do toque (o change)");
    assert.notEqual(focus(), "nome");
    assert.deepEqual(l, [], "o toque vem logo depois");
    await new Promise((r) => setTimeout(r, 5));
    assert.deepEqual(l, ["verde"]);
    $("#outro").focus();
    assert.equal(p.tecla("F4").defaultPrevented, false, "fora de uma janela, só o verde");
    $("#outro").blur();
    assert.equal(p.tecla("F4").defaultPrevented, false, "sem foco, nenhum cartão");
    for (const mods of [{ shiftKey: true }, { repeat: true }]) assert.equal(p.tecla("F4", mods).defaultPrevented, false);
  });

  it("o F4 numa janela: o verde de cima (sem verde, o último principal); o inativo e o inert não contam", async () => {
    const { p, raiz: root, $ } = app(`
      <section class="panel"><button class="btn primary" id="atras" ${GREEN}>Salvar</button></section>
      <div class="sheet"><input id="t">
        <button class="btn primary" id="p1">Criar</button><button class="btn pri" id="p2">Adicionar</button>
        <button class="btn primary" id="p3" disabled>Inativo</button><button class="btn primary" id="p4" aria-disabled="true">Inativo</button>
        <div inert><button class="btn primary" id="p5">Inerte</button></div>
      </div>`);
    const l = taps(root);
    $("#t").focus();
    p.tecla("F4");
    await new Promise((r) => setTimeout(r, 5));
    assert.deepEqual(l, ["p2"]);
    p.html(`<div class="sheet"><button data-principal id="v1" ${GREEN}>Salvar</button><button class="btn primary" id="v2">Outro</button></div>`, root);
    p.tecla("F4");
    await new Promise((r) => setTimeout(r, 5));
    assert.deepEqual(l, ["p2", "v1"], "a janela de cima, o verde");
    p.html('<div class="sheet"><button id="nada">Fechar</button></div>', root);
    assert.equal(p.tecla("F4").defaultPrevented, false, "uma janela sem botão principal");
  });

  it("o F4 quando a tela é desenhada de novo antes do toque: o botão novo; sem ele, nenhum", async () => {
    const { p, raiz: root } = app(`<div class="sheet"><button class="btn primary" id="velho" ${GREEN}>Salvar</button></div>`);
    const l = taps(root);
    p.tecla("F4");
    root.querySelector(".sheet").innerHTML = `<button class="btn primary" id="novo" ${GREEN}>Salvar</button>`;
    await new Promise((r) => setTimeout(r, 5));
    assert.deepEqual(l, ["novo"]);
    p.tecla("F4");
    root.querySelector(".sheet").remove();
    await new Promise((r) => setTimeout(r, 5));
    assert.deepEqual(l, ["novo"], "o botão que saiu da tela não é tocado");
  });

  it("passando o mouse, o Adicionar e o verde dizem a tecla; o dedo e o que não é botão, nada", () => {
    const { p, $ } = app(`${SCREEN}<p id="texto">Oi</p><section class="panel"><input id="sem"><button class="btn primary" id="vazio" ${GREEN}></button></section>`);
    p.ponteiro("pointerover", $("#cruz"));
    assert.equal($("#mais2").title, "Adicionar (F2)", "o nome (aria-label) e a tecla");
    $("#nome").focus();
    p.ponteiro("pointerover", $("#verde"));
    assert.equal($("#verde").title, "Salvar (F4)");
    p.ponteiro("pointerover", $("#azul"));
    assert.equal($("#azul").title, "", "um botão que o F4 não toca");
    $("#sem").focus();
    p.ponteiro("pointerover", $("#vazio"));
    assert.equal($("#vazio").title, "F4", "sem nome, só a tecla");
    $("#mais2").title = "";
    p.ponteiro("pointerover", $("#mais2"), { pointerType: "touch" });
    assert.equal($("#mais2").title, "");
    p.ponteiro("pointerover", $("#texto"));
    p.ponteiro("pointerover", $("#mais2"), { pointerType: undefined });
    assert.equal($("#mais2").title, "Adicionar (F2)", "sem o tipo do ponteiro, o mouse");
  });
});

describe("teclas: o data-focus (o contorno só com o teclado)", () => {
  it("o mouse e o dedo marcam «ponteiro»; o Tab e as teclas que andam, «teclado», no <html> e no host do app", () => {
    const { p, host, $ } = app('<input id="campo"><button id="bt">Ok</button><textarea id="nota"></textarea>');
    const html = p.doc.documentElement;
    p.ponteiro("pointerdown", $("#bt"));
    assert.deepEqual([html.getAttribute("data-focus"), host.getAttribute("data-focus")], ["ponteiro", "ponteiro"]);
    $("#campo").focus();
    for (const k of ["ArrowDown", "ArrowLeft", "Home", "End", "PageDown", "a"]) p.tecla(k);
    assert.equal(host.getAttribute("data-focus"), "ponteiro", "num campo de texto, as setas andam no texto");
    p.tecla("Tab");
    assert.deepEqual([html.getAttribute("data-focus"), host.getAttribute("data-focus")], ["teclado", "teclado"]);
    p.ponteiro("pointerdown", $("#bt"));
    $("#bt").focus();
    p.tecla("PageDown");
    assert.equal(host.getAttribute("data-focus"), "teclado");
    p.ponteiro("pointerdown", $("#nota"));
    $("#nota").focus();
    p.tecla("ArrowUp");
    assert.equal(html.getAttribute("data-focus"), "ponteiro");
  });

  it("sem opções: a raiz é o documento, sem janelas nem Adicionar; as escolhas com role", () => {
    const p = newPage();
    p.html('<div role="radiogroup"><button id="u" role="radio" aria-checked="true">Um</button><button id="d" role="radio">Dois</button></div>');
    computerKeyboard();
    p.doc.getElementById("u").focus();
    p.tecla("ArrowRight");
    assert.equal(p.ativo().id, "d");
    assert.equal(p.tecla("Tab").defaultPrevented, false, "sem janelas, o Tab é o do navegador");
    assert.equal(p.tecla("F2").defaultPrevented, false);
    assert.equal(p.doc.documentElement.getAttribute("data-focus"), "teclado");
  });

  it("uma raiz que ainda não existe não quebra", () => {
    const p = newPage();
    computerKeyboard({ raiz: () => null, janelas: ".sheet", adicionar: ".fab" });
    p.ponteiro("pointerdown", p.doc.body);
    assert.equal(p.doc.documentElement.getAttribute("data-focus"), "ponteiro");
    for (const k of ["Tab", "F4", "ArrowDown"]) assert.equal(p.tecla(k).defaultPrevented, false, k);
    assert.ok(p.tecla("F2").defaultPrevented, "o F2 é do app, mesmo sem o botão à vista");
    p.html('<input type="search" id="q"><ul data-results><li><button id="r">Um</button></li></ul>');
    p.doc.getElementById("q").focus();
    assert.equal(p.tecla("ArrowDown").defaultPrevented, false, "a busca sem a raiz: nenhuma lista");
    p.doc.getElementById("r").focus();
    assert.ok(p.tecla("ArrowUp").defaultPrevented, "o resultado anda, mas sem o campo para voltar");
    assert.equal(p.ativo().id, "r");
  });

  it("uma lista marcada sem o campo de busca à vista (um item só) é uma lista comum: o Tab passa por ela", () => {
    const { p, $, raiz: root, foco: focus } = app(`<div class="sheet"><input type="search" id="q">
      <ul data-results><li><div role="button" tabindex="0" id="n">Um</div><button id="x">x</button></li></ul><button id="fim">Fim</button></div>`);
    $("#q").focus();
    p.tecla("Tab");
    assert.equal(focus(), "fim");
    assert.equal($("#n").tabIndex, -1);
    root.querySelector("#q").remove();
    p.tecla("Tab");
    assert.equal(focus(), "n");
    assert.equal($("#n").getAttribute("tabindex"), "0", "volta o que era");
    p.tecla("Tab");
    assert.equal(focus(), "x");
    assert.equal($("#x").hasAttribute("tabindex"), false);
    assert.equal($("#x").hasAttribute("data-res"), false);
  });

  it("a busca da barra lateral não vale para a lista da tela", () => {
    const { p, $, foco: focus } = app('<aside><input type="search" id="sidebar"></aside><ul data-results><li><button id="r">Um</button></li></ul>');
    $("#r").focus();
    p.tecla("Tab");
    assert.equal($("#r").tabIndex, 0);
    p.tecla("ArrowUp");
    assert.equal(focus(), "r");
  });

  it("o Adicionar por uma função não ganha a dica; sem janelas, o F4 só toca no verde", () => {
    const { p, $ } = app('<section class="panel"><input id="i"><button class="btn primary" id="azul">Salvar</button></section><button id="mais">+</button>', { adicionar: () => {} });
    p.ponteiro("pointerover", $("#mais"));
    assert.equal($("#mais").title, "");
    $("#i").focus();
    assert.equal(p.tecla("F4").defaultPrevented, false);
  });
});

describe("teclas: fora da tela, o realce da busca e o toque fora da janela", () => {
  it("o data-offscreen segue o content-visibility", () => {
    const { p, raiz: root } = app("<div></div>");
    const card = p.html('<section class="panel" id="c1"></section>', root);
    p.evento("contentvisibilityautostatechange", card, { bubbles: false, skipped: true });
    assert.equal(card.getAttribute("data-offscreen"), "true");
    p.evento("contentvisibilityautostatechange", card, { bubbles: false, skipped: false });
    assert.equal(card.getAttribute("data-offscreen"), "false");
    p.evento("contentvisibilityautostatechange", p.doc, { bubbles: false, skipped: true });
  });

  it("realcarBusca marca o termo sem acento nem maiúscula, fora dos campos, da barra lateral e do alto", () => {
    const { p, $ } = app('<div id="res"><input id="q" type="search"><p id="t">Ação e outra ação</p><nav id="n">ação</nav><p id="v">  </p></div>');
    const box = $("#res");
    assert.equal(highlightSearch(box, "acao"), 0, "sem o CSS Custom Highlight, nada");
    const sv = { CSS: globalThis.CSS, Highlight: globalThis.Highlight, Range: globalThis.Range };
    const map = new Map();
    const origW = p.doc.createTreeWalker;
    try {
      globalThis.CSS = { highlights: map };
      globalThis.Highlight = class { constructor(...rs) { this.ranges = rs; } };
      globalThis.Range = class { setStart(n, s) { this.n = n; this.s = s; } setEnd(n, e) { this.e = e; } };
      const nodes = [
        { nodeValue: "acao", parentElement: $("#q") },
        { nodeValue: "ação", parentElement: $("#n") },
        { nodeValue: "  ", parentElement: $("#v") },
        { nodeValue: "ac", parentElement: $("#t") },
        { nodeValue: "Ação e outra ação", parentElement: $("#t") },
        { nodeValue: "ação", parentElement: null },
      ];
      p.doc.createTreeWalker = () => { let i = 0; return { nextNode: () => nodes[i++] || null }; };
      assert.equal(highlightSearch(box, "  Acao "), 2);
      assert.equal(map.get("search-quick").ranges.length, 2);
      assert.equal(map.get("search-quick").ranges[1].s, 13);
      assert.equal(highlightSearch(box, "nada"), 0);
      assert.equal(map.has("search-quick"), false, "sem nada achado, o realce sai");
      assert.equal(highlightSearch(box, ""), 0);
      assert.equal(highlightSearch(null, "acao"), 0);
      assert.equal(highlightSearch(box, "acao", "outro"), 2);
      assert.ok(map.has("outro"));
    } finally {
      p.doc.createTreeWalker = origW;
      for (const [k, v] of Object.entries(sv)) if (v === undefined) delete globalThis[k]; else globalThis[k] = v;
    }
  });

  it("ao escrever na busca, espera 150 ms sem tecla e só refaz quando o termo muda; com realce: false, nada", async () => {
    const sv = { CSS: globalThis.CSS, Highlight: globalThis.Highlight, Range: globalThis.Range };
    let times = 0;
    try {
      globalThis.CSS = { highlights: { delete() { times++; }, set() {} } };
      globalThis.Highlight = class {};
      globalThis.Range = class {};
      const { p, $ } = app('<input id="q" type="search"><input id="outro"><p>Leite</p>');
      p.doc.createTreeWalker = () => ({ nextNode: () => null });
      const q = $("#q");
      q.value = "le";
      p.evento("input", q);
      q.value = "lei";
      p.evento("input", q);
      p.evento("input", $("#outro"));
      assert.equal(times, 0, "ainda escrevendo");
      await new Promise((r) => setTimeout(r, 180));
      assert.equal(times, 1, "uma vez só, com o último termo");
      p.evento("search", q);
      await new Promise((r) => setTimeout(r, 180));
      assert.equal(times, 1, "o mesmo termo não refaz");
      q.value = "";
      p.evento("input", q);
      await new Promise((r) => setTimeout(r, 180));
      assert.equal(times, 2);

      const without = app('<input id="q" type="search">', { ...OPTIONS, realce: false });
      without.p.doc.createTreeWalker = () => ({ nextNode: () => null });
      const q2 = without.$("#q");
      q2.value = "x";
      without.p.evento("input", q2);
      await new Promise((r) => setTimeout(r, 180));
      assert.equal(times, 2, "o app em Lit marca sozinho");
    } finally {
      for (const [k, v] of Object.entries(sv)) if (v === undefined) delete globalThis[k]; else globalThis[k] = v;
    }
  });

  it("a marca da busca volta quando a tela se desenha de novo, e sai quando o campo esvazia ou some", async () => {
    const sv = { CSS: globalThis.CSS, Highlight: globalThis.Highlight, Range: globalThis.Range };
    let marked = false, times = 0; // vezes: quantas a tela foi marcada ou limpa
    try {
      globalThis.CSS = { highlights: { set() { marked = true; }, delete() { marked = false; times++; } } };
      globalThis.Highlight = class {};
      globalThis.Range = class { setStart() {} setEnd() {} };
      const { p, raiz: root, $ } = app('<div id="tela"><input id="q" type="search"><p>Leite</p></div>');
      p.doc.createTreeWalker = () => {
        const ns = [...root.querySelectorAll("p")].map((e) => ({ nodeValue: e.textContent, parentElement: e }));
        let i = 0;
        return { nextNode: () => ns[i++] || null };
      };
      const board = async () => { await new Promise((r) => setTimeout(r, 0)); p.quadros(); };
      const screen = (h, v) => { $("#tela").remove(); p.html(`<div id="tela">${h}</div>`, root); if ($("#q")) $("#q").value = v; };
      $("#q").value = "leite";
      p.evento("input", $("#q"));
      await new Promise((r) => setTimeout(r, 180));
      assert.deepEqual([marked, times], [true, 1]);
      // chega um dado: a lista ganha uma linha
      p.html("<p>Leite de coco</p>", $("#tela"));
      await board();
      assert.deepEqual([marked, times], [true, 2], "no quadro seguinte, marcada de novo");
      await board();
      assert.deepEqual([marked, times], [true, 2], "sem mudança, nada");
      // a tela inteira de novo: outro campo, com o mesmo id e o termo escrito
      screen('<input id="q" type="search"><p>Leite</p>', "leite");
      await board();
      assert.deepEqual([marked, times], [true, 3]);
      // o Limpar esvazia o campo e desenha a tela: a marca sai, e ninguém mais vigia
      screen('<input id="q" type="search"><p>Leite</p><p>Café</p>', "");
      await board();
      assert.deepEqual([marked, times], [false, 4]);
      p.html("<p>Pão</p>", $("#tela"));
      await board();
      assert.deepEqual([marked, times], [false, 4]);
      // a janela da busca fecha com o termo escrito: a marca sai também
      $("#q").value = "leite";
      p.evento("input", $("#q"));
      await new Promise((r) => setTimeout(r, 180));
      assert.deepEqual([marked, times], [true, 5]);
      screen("<p>Leite</p>");
      await board();
      assert.deepEqual([marked, times], [false, 6]);
    } finally {
      for (const [k, v] of Object.entries(sv)) if (v === undefined) delete globalThis[k]; else globalThis[k] = v;
    }
  });

  it("closedby=any onde falta: o toque fora passa pelo cancel (que pode segurar); dentro, nada; com o nativo, nada", () => {
    const { p, raiz: root } = app("<div></div>");
    const dlg = p.html('<dialog id="dm" closedby="any"></dialog>', root);
    dlg.open = true;
    dlg.close = () => { dlg.open = false; };
    dlg.getBoundingClientRect = () => ({ top: 100, left: 100, width: 200, height: 100 });
    p.evento("click", dlg, { clientX: 150, clientY: 150 });
    assert.equal(dlg.open, true, "dentro da janela");
    let holds = true;
    dlg.addEventListener("cancel", (ev) => { if (holds) ev.preventDefault(); });
    p.evento("click", dlg, { clientX: 10, clientY: 10 });
    assert.equal(dlg.open, true, "o cancel segurou: a pergunta de salvar vale");
    holds = false;
    p.evento("pointerdown", p.html("<p>um texto</p>", dlg));
    p.evento("click", dlg, { clientX: 10, clientY: 10 });
    assert.equal(dlg.open, true, "o toque que começou dentro (selecionar um texto) e acabou fora");
    p.evento("pointerdown", dlg);
    p.evento("click", dlg, { clientX: 10, clientY: 10 });
    assert.equal(dlg.open, false);
    dlg.open = true;
    const ev = p.evento("click", dlg, { clientX: 10, clientY: 10 });
    assert.equal(dlg.open, false);
    void ev;
    const other = p.html('<dialog id="d2"></dialog>', root);
    other.open = true;
    other.close = () => { other.open = false; };
    p.evento("click", other, { clientX: 1, clientY: 1 });
    assert.equal(other.open, true, "sem o closedby=any");
    const origDlg = globalThis.HTMLDialogElement;
    try {
      globalThis.HTMLDialogElement = { prototype: { closedBy: "" } };
      dlg.open = true;
      p.evento("click", dlg, { clientX: 10, clientY: 10 });
      assert.equal(dlg.open, true, "o navegador cuida");
    } finally {
      if (origDlg === undefined) delete globalThis.HTMLDialogElement; else globalThis.HTMLDialogElement = origDlg;
    }
  });
});

describe("teclas: o Ir para o começo", () => {
  function withScroll(fn) {
    const sv = { IO: globalThis.IntersectionObserver, CSS: globalThis.CSS, MM: globalThis.matchMedia, ST: window.scrollTo };
    const io = { cb: null, desligou: 0 };
    globalThis.CSS = { supports: () => false };
    globalThis.IntersectionObserver = class { constructor(cb) { io.cb = cb; } observe() {} disconnect() { io.desligou++; } };
    try {
      return fn(io);
    } finally {
      if (sv.IO === undefined) delete globalThis.IntersectionObserver; else globalThis.IntersectionObserver = sv.IO;
      if (sv.CSS === undefined) delete globalThis.CSS; else globalThis.CSS = sv.CSS;
      globalThis.matchMedia = sv.MM;
      window.scrollTo = sv.ST;
    }
  }

  it("página comum: a barra e o botão de 44 px no body; aparece depois de rolar; o toque sobe e põe o foco no título", () => withScroll((io) => {
    const p = newPage();
    p.html('<main id="view"><h1 id="tit">Agora</h1><p>…</p></main>');
    const stop = computerKeyboard({ raiz: () => document });
    const btn = document.body.querySelector(".mwg-top");
    assert.ok(btn);
    assert.equal(btn.getAttribute("aria-label"), "Ir para o começo");
    assert.ok(document.body.querySelector(".mwg-progress"));
    const css = document.getElementById("mwg-scroll-css").textContent;
    assert.match(css, /width:44px;height:44px/);
    assert.doesNotMatch(css.match(/\.mwg-top\{[^}]*\}/)[0], /transparent/, "o botão sem transparência");
    assert.match(css, /body:has\(dialog\[open\]/, "some com uma janela aberta");
    io.cb([{ isIntersecting: false }]);
    assert.equal(document.documentElement.getAttribute("data-scrolled"), "1");
    io.cb([{ isIntersecting: true }]);
    assert.equal(document.documentElement.getAttribute("data-scrolled"), "0");
    let rose = null;
    window.scrollTo = (a) => { rose = a; };
    globalThis.matchMedia = () => ({ matches: false });
    p.evento("click", btn);
    assert.deepEqual(rose, { top: 0, behavior: "smooth" });
    assert.equal(p.ativo().id, "tit", "o foco no título da tela");
    assert.equal(document.getElementById("tit").getAttribute("tabindex"), "-1");
    globalThis.matchMedia = () => ({ matches: true });
    p.evento("click", btn);
    assert.deepEqual(rose, { top: 0, behavior: "auto" });
    assert.equal(computerKeyboard({ raiz: () => document })(), undefined, "uma vez só por página");
    stop();
    assert.equal(document.body.querySelector(".mwg-top"), null);
    assert.equal(document.getElementById("mwg-scroll-css"), null);
    assert.ok(io.desligou >= 1);
  }));

  it("sem título, o foco vai para o <main>; o foco que fica no botão escondido não se perde", () => withScroll(() => {
    const p = newPage();
    p.html('<main id="view" tabindex="0"><p>…</p></main><button id="outro">x</button>');
    const stop = computerKeyboard({ raiz: () => document });
    const btn = document.body.querySelector(".mwg-top");
    window.scrollTo = () => {};
    p.evento("click", btn);
    assert.equal(p.ativo().id, "view");
    assert.equal(document.getElementById("view").getAttribute("tabindex"), "0", "o tabindex do app fica");
    btn.focus();
    p.evento("focusout", btn, { relatedTarget: document.getElementById("outro") });
    assert.equal(p.ativo(), btn, "foi para outro lugar: nada");
    p.evento("focusout", btn, { relatedTarget: null });
    assert.equal(p.ativo().id, "view");
    stop();
  }));

  it("sem <main> nem título, o foco que sobra vai para o body; sem IntersectionObserver, só o CSS", () => withScroll(() => {
    delete globalThis.IntersectionObserver;
    const p = newPage();
    const stop = computerKeyboard({ raiz: () => document });
    const btn = document.body.querySelector(".mwg-top");
    window.scrollTo = () => {};
    p.evento("click", btn);
    p.evento("focusout", btn, { relatedTarget: null });
    assert.equal(document.documentElement.getAttribute("data-scrolled"), null);
    stop();
  }));

  it("app em Lit: dentro do <main> do Shadow DOM, some com a janela aberta (.root:has), o foco no h1 de dentro", () => withScroll((io) => {
    const p = newPage();
    const host = p.html("<app-teste></app-teste>");
    const root = host.attachShadow({ mode: "open" });
    p.html('<div class="root"><div class="app"><main><h1 id="t2">Listas</h1></main></div></div>', root);
    const mainEl = root.querySelector("main");
    let rose = null;
    mainEl.scrollTo = (a) => { rose = a; };
    const stop = computerKeyboard({ raiz: () => root });
    const btn = mainEl.querySelector(".mwg-top");
    assert.ok(btn);
    assert.equal(document.body.querySelector(".mwg-top"), null, "nada no body da página");
    const css = root.querySelector("#mwg-scroll-css").textContent;
    assert.match(css, /\.root:has\(\.sheet,\.leave-box,dialog\[open\]\) \.mwg-top/);
    assert.doesNotMatch(css, /:host\(:has/);
    io.cb([{ isIntersecting: false }]);
    assert.equal(mainEl.getAttribute("data-scrolled"), "1");
    globalThis.matchMedia = () => ({ matches: false });
    p.evento("click", btn);
    assert.deepEqual(rose, { top: 0, behavior: "smooth" });
    assert.equal(p.ativo().id, "t2");
    stop();
    assert.equal(mainEl.querySelector(".mwg-top"), null);
    assert.equal(root.querySelector("#mwg-scroll-css"), null);
  }));

  it("na Conversa (data-rolagem=\"fim\"), o Ir para o fim: a seta para baixo, só longe do fim, acima da caixa de escrever", () => withScroll(() => {
    const p = newPage();
    p.html('<main id="view"><h1 id="tit">Conversa</h1></main>');
    const stop = computerKeyboard({ raiz: () => document });
    const btn = document.body.querySelector(".mwg-top");
    const html = document.documentElement;
    const css = document.getElementById("mwg-scroll-css").textContent;
    assert.match(css, /html\[data-scroll-mode='fim'\]:not\(\[data-far='1'\]\) \.mwg-top\{visibility:hidden/, "perto do fim, escondido");
    assert.match(css, /html\[data-scroll-mode='fim'\]\[data-far='1'\] \.mwg-top\{visibility:visible/);
    assert.match(css, /left:calc\(var\(--mwg-end-x,50%\) - 22px\);right:auto;bottom:var\(--mwg-end-y,24px\)/);
    p.quadros();
    assert.equal(html.getAttribute("data-scroll-mode"), null, "fora da Conversa, o de sempre");
    assert.equal(btn.getAttribute("aria-label"), "Ir para o começo");
    // a Conversa chega (a tela desenhada de novo): a lista e a caixa de escrever
    const itemList = p.html('<div id="ch-lista" data-rolagem="fim" pos="100 80 600 2000"></div>', document.getElementById("view"));
    p.html('<div class="ch-footer" data-rolagem-pe pos="0 680 1280 120"></div>');
    html.scrollHeight = 3000;
    window.scrollY = 2200;
    window.innerHeight = 800;
    p.evento("scroll", window);
    p.quadros();
    assert.equal(html.getAttribute("data-scroll-mode"), "fim");
    assert.equal(btn.getAttribute("aria-label"), "Ir para o fim");
    assert.equal(btn.getAttribute("title"), "Ir para o fim");
    assert.equal(btn.querySelector("path").getAttribute("d"), "M12 5v14M19 12l-7 7-7-7", "a seta para baixo");
    assert.equal(html.getAttribute("data-far"), "0", "no fim: escondido");
    assert.equal(btn.style.getPropertyValue("--mwg-end-x"), "400px", "no meio da lista");
    assert.equal(btn.style.getPropertyValue("--mwg-end-y"), "132px", "12 px acima da caixa de escrever");
    // a pessoa sobe
    window.scrollY = 1000;
    p.evento("scroll", window);
    p.quadros();
    assert.equal(html.getAttribute("data-far"), "1");
    let wasDone = null;
    window.scrollTo = (a) => { wasDone = a; };
    globalThis.matchMedia = () => ({ matches: false });
    p.evento("click", btn);
    assert.deepEqual(wasDone, { top: 3000, behavior: "smooth" }, "vai até o fim");
    assert.equal(p.ativo(), itemList, "o foco na lista, não no título");
    // sem a caixa de escrever, 24 px do fundo; a Conversa sai, o de sempre volta
    document.querySelector(".ch-footer").remove();
    p.evento("resize", window);
    p.quadros();
    assert.equal(btn.style.getPropertyValue("--mwg-end-y"), "24px");
    itemList.remove();
    p.evento("resize", window);
    p.quadros();
    assert.equal(html.getAttribute("data-scroll-mode"), null);
    assert.equal(html.getAttribute("data-far"), null);
    assert.equal(btn.getAttribute("aria-label"), "Ir para o começo");
    assert.equal(btn.querySelector("path").getAttribute("d"), "M12 19V5M5 12l7-7 7 7");
    p.html('<div data-rolagem="fim" pos="0 0 10 10"></div>');
    p.evento("resize", window);
    p.quadros();
    assert.equal(html.getAttribute("data-scroll-mode"), "fim");
    stop();
    assert.equal(html.getAttribute("data-scroll-mode"), null, "o desligar limpa");
  }));

  it("a lista da Conversa que rola dentro dela (o CorrerIA no computador): o longe e o Ir para o fim são dela", () => withScroll(() => {
    const p = newPage();
    p.html('<main id="view"><div id="ch-lista" data-rolagem="fim" style="overflow-y: auto" pos="300 0 700 600"></div></main>');
    const itemList = document.getElementById("ch-lista");
    Object.assign(itemList, { scrollHeight: 3000, clientHeight: 600, scrollTop: 2400 });
    const stop = computerKeyboard({ raiz: () => document });
    const btn = document.body.querySelector(".mwg-top");
    const html = document.documentElement;
    html.scrollHeight = 800;
    window.scrollY = 0;
    p.quadros();
    assert.equal(html.getAttribute("data-far"), "0", "no fim da lista (a página não rola)");
    itemList.scrollTop = 900;
    p.evento("scroll", itemList, { bubbles: false }); // não sobe: a captura no documento pega
    p.quadros();
    assert.equal(html.getAttribute("data-far"), "1");
    let wasDone = null;
    itemList.scrollTo = (a) => { wasDone = a; };
    globalThis.matchMedia = () => ({ matches: false });
    p.evento("click", btn);
    assert.deepEqual(wasDone, { top: 3000, behavior: "smooth" }, "a lista vai até o fim, não a página");
    // sem a rolagem de dentro (overflow visível), a da página
    itemList.style.overflowY = "visible";
    p.evento("resize", window);
    p.quadros();
    assert.equal(html.getAttribute("data-far"), "0", "a página está no fim");
    stop();
  }));

  it("na Conversa dentro do <main> do Lit, a rolagem é a do <main>; sem requestAnimationFrame, na hora", () => withScroll(() => {
    const p = newPage();
    const host = p.html("<app-teste></app-teste>");
    const root = host.attachShadow({ mode: "open" });
    p.html('<div class="root"><main><div data-rolagem="fim" pos="0 0 390 900"></div></main></div>', root);
    const mainEl = root.querySelector("main");
    mainEl.scrollHeight = 2000;
    mainEl.clientHeight = 700;
    mainEl.scrollTop = 1300;
    const raf = globalThis.requestAnimationFrame;
    delete globalThis.requestAnimationFrame;
    try {
      const stop = computerKeyboard({ raiz: () => root });
      const btn = mainEl.querySelector(".mwg-top");
      assert.equal(mainEl.getAttribute("data-scroll-mode"), "fim");
      assert.equal(mainEl.getAttribute("data-far"), "0");
      mainEl.scrollTop = 200;
      p.evento("scroll", mainEl);
      assert.equal(mainEl.getAttribute("data-far"), "1");
      assert.match(root.querySelector("#mwg-scroll-css").textContent, /main\[data-scroll-mode='fim'\]\[data-far='1'\] \.mwg-top/);
      p.evento("click", btn);
      assert.equal(mainEl.scrollTop, 2000);
      stop();
    } finally {
      globalThis.requestAnimationFrame = raf;
    }
  }));

  it("app em Lit: o <main> que chega depois (sem o Home Assistant ainda) ou que é trocado ganha o botão", async () => {
    const sv = { IO: globalThis.IntersectionObserver, CSS: globalThis.CSS };
    globalThis.CSS = { supports: () => false };
    globalThis.IntersectionObserver = class { observe() {} disconnect() {} };
    const occasion = () => new Promise((r) => setTimeout(r, 0));
    try {
      const p = newPage();
      const host = p.html("<app-teste></app-teste>");
      const root = host.attachShadow({ mode: "open" });
      const stop = computerKeyboard({ raiz: () => root });
      assert.equal(root.querySelector(".mwg-top"), null, "sem o <main>, nada ainda");
      p.html('<div class="root"><main id="m1"><p>Abrindo…</p></main></div>', root);
      await occasion();
      assert.ok(root.querySelector("#m1 > .mwg-top"), "o <main> chegou: o botão nele");
      root.querySelector(".root").remove();
      p.html('<div class="root"><main id="m2"><h1>Agora</h1></main></div>', root);
      await occasion();
      assert.ok(root.querySelector("#m2 > .mwg-top"), "o <main> novo: o botão foi junto");
      assert.equal(root.querySelectorAll(".mwg-top").length, 1);
      assert.equal(root.querySelectorAll("#mwg-scroll-css").length, 1, "o estilo uma vez só");
      p.html("<p>mais</p>", root.querySelector("#m2"));
      await occasion();
      assert.equal(root.querySelectorAll(".mwg-top").length, 1, "o mesmo <main>: nada muda");
      assert.equal(root.querySelector("#m2").children[0].className, "mwg-progress", "no começo do <main>, antes do que o Lit desenha");
      // o Lit troca a tela e limpa o <main> depois da marca dele (o botão e a barra iam junto)
      for (const el of root.querySelectorAll("#m2 > .mwg-top, #m2 > .mwg-progress, #m2 > .mwg-sentinel")) el.remove();
      p.evento("resize", window);
      p.quadros();
      assert.deepEqual([...root.querySelector("#m2").children].slice(0, 3).map((x) => x.className), ["mwg-progress", "mwg-sentinel", "mwg-top"], "voltam para o começo do <main>");
      root.querySelector(".root").remove();
      await occasion();
      assert.equal(root.querySelector("#mwg-scroll-css"), null, "sem <main>, sem o estilo");
      p.html('<div class="root"><main id="m3"></main></div>', root);
      await occasion();
      stop();
      assert.equal(root.querySelector(".mwg-top"), null);
      assert.equal(root.querySelector("#mwg-scroll-css"), null);
    } finally {
      if (sv.IO === undefined) delete globalThis.IntersectionObserver; else globalThis.IntersectionObserver = sv.IO;
      if (sv.CSS === undefined) delete globalThis.CSS; else globalThis.CSS = sv.CSS;
    }
  });

  it("app em Lit sem o <main> ainda: nada, e o desligar não quebra", () => withScroll(() => {
    const p = newPage();
    const host = p.html("<app-teste></app-teste>");
    const root = host.attachShadow({ mode: "open" });
    const stop = computerKeyboard({ raiz: () => root });
    assert.equal(root.querySelector(".mwg-top"), null);
    stop();
  }));
  it("o lugar embaixo: no Lit, 12 px acima da barra de baixo; sem barra, o de sempre", () => withScroll(() => {
    const p = newPage();
    const host = p.html("<app-teste></app-teste>");
    const root = host.attachShadow({ mode: "open" });
    p.html('<div class="root"><div class="app"><main pos="0 0 390 740"><h1>Listas</h1></main></div></div>', root);
    p.win.innerHeight = 800;
    const stop = computerKeyboard({ raiz: () => root });
    p.quadros();
    const mainEl = root.querySelector("main");
    const btn = mainEl.querySelector(".mwg-top");
    assert.equal(btn.style.getPropertyValue("--mwg-bottom"), "72px", "a barra de 60 px e mais 12");
    const css = root.querySelector("#mwg-scroll-css").textContent;
    assert.match(css, /bottom:var\(--mwg-bottom,calc\(16px \+ env\(safe-area-inset-bottom,0px\)\)\)/, "sem barra, 16 px do fim");
    assert.doesNotMatch(css, /78px/, "nada do lugar fixo de antes");
    mainEl.getBoundingClientRect = () => {
      throw new Error("não");
    };
    p.evento("resize", p.win);
    p.quadros();
    assert.equal(btn.style.getPropertyValue("--mwg-bottom"), "72px", "a conta que dá erro: o botão fica onde estava");
    delete mainEl.getBoundingClientRect;
    mainEl.setAttribute("pos", "0 0 390 800");
    p.evento("resize", p.win);
    p.quadros();
    assert.equal(btn.style.getPropertyValue("--mwg-bottom"), "", "o <main> até o fim da tela: sem barra");
    stop();
  }));
});
