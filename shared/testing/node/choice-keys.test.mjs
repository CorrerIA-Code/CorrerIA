// O Tab nas escolhas, no Voltar e no Ver mais..
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { newPage } from "./_page.mjs";

newPage();
await import("../frontend/src/shared/keyboard-keys.js");
const { tecladoComputador: computerKeyboard } = window;

function app(html, options = { janelas: ".sheet" }) {
  const p = newPage();
  const host = p.html("<app-teste></app-teste>");
  const root = host.attachShadow({ mode: "open" });
  p.html(html, root);
  computerKeyboard({ raiz: () => root, ...options });
  const $ = (s) => root.querySelector(s);
  return { p, raiz: root, $, foco: () => p.ativo().id || p.ativo().localName };
}

// as cores: rádios de mesmo nome, duas linhas de três (pos="x y largura altura")
const COLORS = `
  <div class="sheet" role="dialog">
    <div class="sheet-head"><button id="voltar" aria-label="Voltar">‹</button><h2>Nova categoria</h2></div>
    <input id="nome">
    <div class="field"><span>Cor</span><div class="colors">
      <label><input type="radio" name="cor" id="c1" pos="0 0 40 40"></label><label><input type="radio" name="cor" id="c2" pos="50 0 40 40" checked></label><label><input type="radio" name="cor" id="c3" pos="100 0 40 40"></label>
      <label><input type="radio" name="cor" id="c4" pos="0 50 40 40"></label><label><input type="radio" name="cor" id="c5" pos="50 50 40 40"></label><label><input type="radio" name="cor" id="c6" pos="100 50 40 40" disabled></label>
    </div></div>
    <button id="mais">Ver mais (13)</button>
    <button id="add" class="btn primary">Adicionar</button>
  </div>`;

describe("teclas: as escolhas que são rádios", () => {
  it("o Tab para uma vez nas cores (na escolhida) e vai para o que vem depois; o ‹ Voltar e o Ver mais ficam fora", () => {
    const { p, $, foco: focus } = app(COLORS);
    $("#nome").focus();
    p.tecla("Tab");
    assert.equal(focus(), "c2", "a cor escolhida, não a primeira");
    p.tecla("Tab");
    assert.equal(focus(), "add", "das cores, o Adicionar: nem cada cor, nem o Ver mais");
    p.tecla("Tab");
    assert.equal(focus(), "nome", "o ‹ Voltar do alto da janela fica fora (o Esc faz o mesmo)");
    assert.equal($("#voltar").tabIndex, -1);
    assert.equal($("#mais").tabIndex, -1);
    p.tecla("Tab", { shiftKey: true });
    p.tecla("Tab", { shiftKey: true });
    assert.equal(focus(), "c2");
  });

  it("as setas andam nas cores e já escolhem (a de baixo e a de cima na mesma coluna); a inativa fica de fora", () => {
    const { p, $, foco: focus } = app(COLORS);
    const tappedItems = [];
    for (const r of ["#c1", "#c3", "#c5"]) $(r).addEventListener("click", (e) => { tappedItems.push(e.target.id); e.target.checked = true; });
    $("#c2").focus();
    const ev = p.tecla("ArrowDown");
    assert.ok(ev.defaultPrevented);
    assert.equal(focus(), "c5", "a de baixo, na mesma coluna");
    assert.deepEqual(tappedItems, ["c5"], "a seta escolhe, como no navegador");
    p.tecla("ArrowRight");
    assert.equal(focus(), "c5", "a inativa não conta: na última, fica");
    p.tecla("ArrowUp");
    p.tecla("ArrowRight");
    assert.equal(focus(), "c3");
    p.tecla("Home");
    assert.equal(focus(), "c1");
    assert.deepEqual(tappedItems, ["c5", "c3", "c1"]);
    $("#c1").focus();
    p.tecla("ArrowLeft");
    assert.deepEqual(tappedItems, ["c5", "c3", "c1"], "a já escolhida não é tocada de novo");
  });

  it("um rádio sem nome ou fora de um grupo é uma parada como as outras", () => {
    const { p, $, foco: focus } = app(`<div class="sheet"><input id="a"><input type="radio" id="solto"><button id="b">B</button></div>`);
    $("#a").focus();
    p.tecla("Tab");
    assert.equal(focus(), "solto");
    p.tecla("Tab");
    assert.equal(focus(), "b");
    $("#solto").focus();
    assert.equal(p.tecla("ArrowRight").defaultPrevented, false, "sem campo, a seta é a do navegador");
  });

  it("os rádios de um campo do app (o seletor das escolhas) também", () => {
    const { p, $, foco: focus } = app(`<div class="sheet"><input id="a"><div class="seg"><label><input type="radio" name="d" id="d1"></label><label><input type="radio" name="d" id="d2"></label></div><button id="b">B</button></div>`);
    $("#a").focus();
    p.tecla("Tab");
    assert.equal(focus(), "d1", "sem nenhuma escolhida, a primeira");
    p.tecla("Tab");
    assert.equal(focus(), "b");
  });
});

describe("teclas: fora de uma janela, uma parada por campo de escolhas", () => {
  const SCREEN = `
    <input id="busca">
    <div class="seg"><button id="t1">Tipo</button><button id="t2" aria-pressed="true">Quem</button><button id="t3" tabindex="0">Cômodo</button></div>
    <div class="seg"><button id="s1">Sozinho</button></div>
    <button id="mais">Mais 53</button>
    <button id="depois">Depois</button>`;

  it("o Tab do navegador para só na escolhida: as outras ganham tabindex=-1, e voltam como eram quando o foco chega nelas", () => {
    const { p, $ } = app(SCREEN);
    $("#busca").focus();
    assert.equal(p.tecla("Tab").defaultPrevented, false, "fora de uma janela, o Tab continua do navegador");
    assert.equal($("#t2").tabIndex, 0);
    assert.equal($("#t1").tabIndex, -1);
    assert.equal($("#t3").tabIndex, -1);
    assert.equal($("#s1").tabIndex, 0, "um campo de uma opção só fica como está");
    assert.equal($("#mais").tabIndex, -1, "o «Mais N» de uma lista fica fora");
    // a seta leva o foco ao Cômodo; o Tab seguinte sai do campo dele
    $("#t2").focus();
    p.tecla("ArrowRight");
    assert.equal(p.ativo().id, "t3");
    p.tecla("Tab");
    assert.equal($("#t3").getAttribute("tabindex"), "0", "o tabindex de antes volta");
    assert.equal($("#t2").tabIndex, -1);
    $("#t1").focus();
    p.tecla("Tab");
    assert.equal($("#t1").hasAttribute("tabindex"), false, "sem tabindex antes, sem tabindex agora");
    assert.equal($("#t1").hasAttribute("data-rod"), false);
  });

  it("sem escolhida, a parada é a primeira; o ‹ Voltar fora de uma janela fica no Tab", () => {
    const { p, $ } = app(`<button id="v" aria-label="Voltar">‹</button><div class="seg"><button id="a">A</button><button id="b">B</button></div>`);
    $("#v").focus();
    p.tecla("Tab");
    assert.equal($("#a").tabIndex, 0);
    assert.equal($("#b").tabIndex, -1);
    assert.equal($("#v").tabIndex, 0, "o ‹ Mais de uma tela continua no Tab");
  });

  it("sem a opção janelas, o ‹ Voltar fica no Tab; sem a raiz do app (antes do primeiro desenho), o Tab não quebra", () => {
    const { p, $ } = app(`<button id="v" aria-label="Voltar">‹</button><button id="m">Ver menos</button>`, {});
    $("#v").focus();
    p.tecla("Tab");
    assert.equal($("#v").tabIndex, 0);
    assert.equal($("#m").tabIndex, -1);
    const q = newPage();
    const b = q.html('<button id="x">X</button>');
    computerKeyboard({ raiz: () => null });
    b.focus();
    assert.equal(q.tecla("Tab").defaultPrevented, false);
  });
});
