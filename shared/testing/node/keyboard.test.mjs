// phone-keyboard.js (o mesmo nas oito telas): com o foco num campo de texto, as páginas em volta do app (a do Home Assistant) voltam para o começo;
// no celular, nada abre o teclado sozinho; o campo obrigatório recusado ganha o foco só no computador (rejectedField).
import { afterEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { newPage, Element, Event } from "./_page.mjs";
import { calmKeyboard } from "../frontend/src/shared/phone-keyboard.js";
import { rejectedField } from "../frontend/src/shared/rejected-field.js";

const page = (scrollY = 0) => ({ scrollY, document: { scrollingElement: { scrollTop: scrollY } }, voltou: 0, scrollTo(x, y) { this.scrollY = y; this.document.scrollingElement.scrollTop = y; this.voltou++; } });
function dialog({ parent = null, top = null, vv = true } = {}) {
  const listeners = {};
  const win = { addEventListener: (n, f) => (listeners[n] = f), setTimeout: (f, ms) => setTimeout(f, ms), ouvintes: listeners };
  win.parent = parent || win;
  win.top = top || win.parent;
  if (vv) win.visualViewport = { addEventListener: (n, f) => (listeners["vv-" + n] = f) };
  return win;
}

describe("teclado: as páginas em volta não ficam roladas", () => {
  it("o foco num campo de texto põe a página de fora no começo, e de novo enquanto a janela sobe", () => {
    mock.timers.enable({ apis: ["setTimeout", "Date"] });
    const ha = page(80);
    const win = dialog({ parent: ha });
    calmKeyboard(win);
    win.ouvintes.focusin({ target: { tagName: "TEXTAREA" } });
    assert.equal(ha.scrollY, 0);
    ha.scrollY = 79; // o teclado abriu e o navegador rolou de novo
    mock.timers.tick(60);
    assert.equal(ha.scrollY, 0);
    mock.timers.tick(2000);
    const times = ha.voltou;
    ha.scrollY = 40;
    mock.timers.tick(2000);
    assert.equal(ha.voltou, times, "depois de 0,9 s, para de olhar");
    win.ouvintes["vv-resize"]();
    assert.equal(ha.scrollY, 0, "o teclado mudou a altura: volta");
    mock.timers.reset();
  });
  it("um botão não conta; o campo dentro de um componente (composedPath) conta", () => {
    const ha = page(50);
    const win = dialog({ parent: ha, vv: false });
    calmKeyboard(win);
    win.ouvintes.focusin({ target: { tagName: "BUTTON" } });
    win.ouvintes.focusin({ target: {} });
    win.ouvintes.focusin({ target: null });
    assert.equal(ha.scrollY, 50);
    win.ouvintes.focusin({ target: { tagName: "APP-PANEL" }, composedPath: () => [{ tagName: "INPUT" }] });
    assert.equal(ha.scrollY, 0);
  });
  it("sem página em volta, de outra origem ou chamado duas vezes: nada quebra, e a página do app não é tocada", () => {
    const so = dialog();
    so.scrollTo = () => assert.fail("a página do app não rola");
    calmKeyboard(so);
    calmKeyboard(so);
    so.ouvintes.focusin({ target: { tagName: "INPUT" } });
    const closed = { get document() { throw new Error("outra origem"); }, get scrollY() { throw new Error("outra origem"); } };
    const win = dialog({ parent: closed, vv: false });
    calmKeyboard(win);
    win.ouvintes.focusin({ target: { tagName: "INPUT" } });
    calmKeyboard(null);
  });
});

describe("teclado: no celular, nada abre o teclado sozinho", () => {
  const FOCUS = Element.prototype.focus; // o foco do navegador, antes do calmKeyboard
  afterEach(() => {
    Element.prototype.focus = FOCUS;
    mock.timers.reset();
  });
  function phone(html) {
    const p = newPage({ celular: true });
    p.html(html);
    calmKeyboard(p.win);
    return { p, $: (s) => p.doc.querySelector(s) };
  }
  const DIALOG = '<div class="sheet"><input id="t"><textarea id="n"></textarea><button id="b">Ok</button><input id="d" disabled><input id="r" readonly><input id="c" type="checkbox"><input id="e" type="email"><div id="ce" contenteditable="true"></div></div>';

  it("o app abre uma janela e põe o foco no campo: o foco não vem (o teclado não abre); num botão, vem", () => {
    const { p, $ } = phone(DIALOG);
    for (const id of ["t", "n", "e", "ce"]) {
      $(`#${id}`).focus();
      assert.equal(p.ativo(), p.doc.body, id);
    }
    $("#b").focus();
    assert.equal(p.ativo().id, "b");
    for (const id of ["r", "c"]) {
      $(`#${id}`).focus();
      assert.equal(p.ativo().id, id, `${id}: não é um campo onde se escreve`);
    }
    $("#d").focus();
    assert.equal(p.ativo().id, "c", "o inativo não pega o foco");
  });

  it("o toque no campo abre; enquanto a pessoa escreve, o app pode levar o foco a outro campo", () => {
    const { p, $ } = phone(DIALOG);
    p.ponteiro("pointerdown", $("#t"), { pointerType: "touch" });
    $("#t").focus();
    assert.equal(p.ativo().id, "t");
    $("#n").focus();
    assert.equal(p.ativo().id, "n", "escrevendo: o Enter que leva ao campo seguinte");
  });

  it("o toque no rótulo do campo ou numa área de escrever (data-escrever) também abre", () => {
    const { p, $ } = phone('<label id="l">Nome <input id="i"></label><label for="x2" id="l2">Outro</label><input id="x2"><div data-escrever><p id="linha">Uma folha</p></div><textarea id="f"></textarea>');
    p.ponteiro("pointerdown", $("#l"));
    $("#i").focus();
    assert.equal(p.ativo().id, "i");
    $("#i").blur();
    p.ponteiro("pointerdown", $("#l2"));
    $("#x2").focus();
    assert.equal(p.ativo().id, "x2", "o rótulo com for=");
    $("#x2").blur();
    p.ponteiro("pointerdown", $("#linha"));
    $("#f").focus();
    assert.equal(p.ativo().id, "f", "a folha do MemorIA põe o cursor na caixa");
  });

  it("o toque fora do campo não conta; o foco que o navegador põe sozinho (a primeira caixa de uma janela) sai", () => {
    const { p, $ } = phone(`${DIALOG}<label id="solto">Outro campo</label><label id="de-outro" for="zz">Outro</label>`);
    p.ponteiro("pointerdown", $("#b"));
    $("#t").focus();
    assert.equal(p.ativo(), p.doc.body);
    p.ponteiro("pointerdown", $("#solto"));
    $("#t").focus();
    assert.equal(p.ativo(), p.doc.body, "um rótulo solto");
    p.ponteiro("pointerdown", $("#de-outro"));
    $("#t").focus();
    assert.equal(p.ativo(), p.doc.body, "o rótulo de outro campo");
    FOCUS.call($("#t"));
    assert.equal(p.ativo(), p.doc.body, "o navegador pôs o foco e ele saiu");
  });

  it("o foco que o navegador pôs e saiu não abre o prazo de 1 s para o app pôr o foco num campo", () => {
    // o bug achado na cobertura: o blur desse foco contava como «a pessoa saiu de um campo», e por 1 s o app abria o teclado
    mock.timers.enable({ apis: ["Date"], now: 2_000_000 });
    const { p, $ } = phone(DIALOG);
    FOCUS.call($("#t"));
    assert.equal(p.ativo(), p.doc.body, "saiu");
    mock.timers.tick(200);
    $("#n").focus();
    assert.equal(p.ativo(), p.doc.body, "o app não consegue pôr o foco logo depois");
  });

  it("um toque na página (fora de um elemento) não conta; num navegador sem o composedPath, o toque é o target", () => {
    const { p, $ } = phone(DIALOG);
    p.doc.dispatchEvent(new Event("pointerdown", { bubbles: true }));
    $("#t").focus();
    assert.equal(p.ativo(), p.doc.body);
    const stale = new Event("pointerdown", { bubbles: true, composed: true });
    stale.composedPath = undefined;
    $("#t").dispatchEvent(stale);
    $("#t").focus();
    assert.equal(p.ativo().id, "t");
  });

  it("depois de sair de um campo, o app tem 1 s para pôr o foco noutro; um toque vale por 1,5 s", () => {
    mock.timers.enable({ apis: ["Date"], now: 1_000_000 });
    const { p, $ } = phone(DIALOG);
    p.ponteiro("pointerdown", $("#t"));
    $("#t").focus();
    $("#b").focus(); // o Salvar
    mock.timers.tick(500);
    $("#n").focus();
    assert.equal(p.ativo().id, "n", "logo depois: a pessoa estava escrevendo");
    $("#b").focus();
    mock.timers.tick(1500);
    $("#t").focus();
    assert.equal(p.ativo().id, "b", "depois de 1 s, não");
    p.ponteiro("pointerdown", $("#t"));
    mock.timers.tick(1600);
    $("#t").focus();
    assert.equal(p.ativo().id, "b", "um toque de antes não vale");
  });

  it("dentro do Shadow DOM do app, o mesmo", () => {
    const p = newPage({ celular: true });
    const root = p.html("<app-teste></app-teste>").attachShadow({ mode: "open" });
    p.html('<input id="t">', root);
    calmKeyboard(p.win);
    const t = root.querySelector("#t");
    t.focus();
    assert.equal(root.activeElement, null);
    p.ponteiro("pointerdown", t);
    t.focus();
    assert.equal(root.activeElement, t);
  });

  it("numa janela que já abre com o foco, a pessoa escreve num campo, toca num botão que some e o app volta ao campo", () => {
    mock.timers.enable({ apis: ["Date"], now: 3_000_000 });
    const p = newPage({ celular: true });
    const root = p.html("<app-teste></app-teste>").attachShadow({ mode: "open" });
    p.html('<div class="sheet" tabindex="-1"><input id="t"><input id="n"><button id="b">Desfazer</button></div>', root);
    calmKeyboard(p.win);
    const $ = (s) => root.querySelector(s);
    // dentro do Shadow DOM, o foco que passa de uma coisa para outra não avisa a janela do navegador
    const passes = (el) => (p.doc._foco = el);
    $(".sheet").focus();
    p.ponteiro("pointerdown", $("#t"));
    passes($("#t"));
    mock.timers.tick(5000);
    p.ponteiro("pointerdown", $("#b"));
    passes(null); // o botão tocado saiu da tela
    mock.timers.tick(300);
    $("#t").focus();
    assert.equal(p.ativo(), $("#t"), "o toque no botão saiu do campo há menos de 1 s");
    // o que ela escreve também conta, mesmo muito depois do toque; um texto que o app põe noutro campo, não
    passes($("#n"));
    mock.timers.tick(5000);
    $("#n").dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    $("#n").blur(); // o campo desenhado de novo
    $("#n").focus();
    assert.equal(p.ativo(), $("#n"));
    $("#b").focus();
    $("#n").dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    mock.timers.tick(5000);
    $("#t").focus();
    assert.equal(p.ativo(), $("#b"), "o app escreveu sozinho: o teclado não abre");
  });

  it("no computador (o mouse), o foco do app vale; um celular sem HTMLElement não quebra", () => {
    const p = newPage();
    const i = p.html('<input id="i">');
    calmKeyboard(p.win);
    i.focus();
    assert.equal(p.ativo(), i);
    const win = dialog({ vv: false });
    win.matchMedia = () => ({ matches: true });
    calmKeyboard(win);
    assert.equal(Element.prototype.focus, FOCUS);
  });
});

describe("teclado: campoRecusado, o campo obrigatório que o Salvar recusou", () => {
  it("no computador: o foco nele, já à vista", () => {
    const p = newPage();
    const t = p.html('<input id="t" pos="0 900 200 40">');
    assert.equal(rejectedField(t), "foco");
    assert.equal(p.ativo(), t);
    assert.deepEqual(t.rolou, { block: "center" });
  });

  it("no celular: nunca o foco (abriria o teclado); fora da tela, só a rolagem até ele", () => {
    const p = newPage({ celular: true });
    const low = p.html('<input id="baixo" pos="0 900 200 40">');
    const near = p.html('<input id="perto" pos="0 100 200 40">');
    const above = p.html('<input id="acima" pos="0 -80 200 40">');
    assert.equal(rejectedField(low, p.win), "rolou");
    assert.deepEqual(low.rolou, { block: "center" });
    assert.equal(rejectedField(near, p.win), "");
    assert.equal(near.rolou, undefined, "à vista: nada");
    assert.equal(rejectedField(above, p.win), "rolou");
    assert.equal(p.ativo(), p.doc.body);
    assert.equal(rejectedField(null, p.win), "");
  });

  it("uma janela sem matchMedia nem altura: a rolagem", () => {
    const p = newPage();
    const t = p.html('<input id="t" pos="0 10 200 40">');
    assert.equal(rejectedField(t, {}), "rolou");
    assert.equal(p.ativo(), p.doc.body);
  });
});
