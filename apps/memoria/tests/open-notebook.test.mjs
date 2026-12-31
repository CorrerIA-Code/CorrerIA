// O caderno aberto em duas páginas e o lugar do cursor (frontend/src/components/ink.js): o que cabe na página da esquerda, as teclas que passam de uma
// para a outra, o toque que abre o campo onde o dedo caiu, as caixas, os links e os telefones da folha, e a altura dela na tela. Uma casa inventada.
import { describe, it, mock, afterEach } from "node:test";
import assert from "node:assert/strict";
import { click, controls, labels, render, text } from "./_lit.mjs";
import { offline, openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const LINE = 32;
afterEach(() => {
  for (const name of ["caretPositionFromPoint", "caretRangeFromPoint"]) delete document[name];
});
const openSheet = async (sheetText, setUp = () => {}) => {
  const c = await openNotebook({ blocks: [{ id: "diario", name: "Diário", times: ["08:00"] }], pages: [{ id: "folha01", block: "diario", text: sheetText }] }, "/bloco/diario");
  setUp(c);
  await c.redraws();
  return c;
};
/** A tela larga, com `fits` linhas na página da esquerda, medidas linha a linha como no navegador. */
const wide = (fits) => (c) => {
  Object.assign(c, { _wide: true, _spreadWide: true });
  const leaf = {
    querySelector(selector) {
      if (selector === ".measure") return { querySelectorAll: () => ((c._page(c._pad.page) || {}).text || "").split("\n").map((_, i) => ({ getClientRects: () => [{ bottom: (i + 1) * LINE }] })) };
      if (selector === ".ink-view:not(.measure)") return null;
      return { classList: { contains: () => false }, clientHeight: c.fits * LINE, getBoundingClientRect: () => ({ top: 0 }) };
    },
  };
  c.fits = fits;
  c.fakes[".pad.spread .leaf.left"] = leaf;
};
const sides = (c) => ["l", "r"].map((part) => c.ink(part)?.value);
const cursorIn = (c, part) => c.renderRoot.activeElement === c.ink(part) && c.ink(part).selectionStart;
const view = (c) => c._renderPad({ tall: true });

describe("o caderno aberto em duas páginas", () => {
  it("o que não cabe na esquerda segue na direita; a janela maior traz as linhas de volta", async () => {
    const c = await openSheet("um\ndois\ntrês\nquatro", wide(2));
    assert.deepEqual(sides(c), ["um\ndois", "três\nquatro"]);
    c.fits = 9;
    await c.redraws();
    assert.deepEqual(sides(c), ["um\ndois\ntrês\nquatro", undefined]);
    c.fits = 0;
    await c.redraws();
    assert.equal(c.ink("l").value, "um", "uma linha sempre fica");
  });

  it("escrever na direita guarda a folha inteira, e a linha que muda de página leva o cursor", async () => {
    const c = await openSheet("um\ndois\ntrês", wide(2));
    c.ink("r").focus();
    c.ink("r").setSelectionRange(4, 4);
    c.ink("r").type("!");
    assert.equal(c._page("folha01").text, "um\ndois\ntrês!");
    c.fits = 3;
    await c.redraws();
    assert.deepEqual([sides(c)[1], cursorIn(c, "l")], [undefined, 13]);
    c.ink("l").type("\nquatro");
    await c.redraws();
    assert.deepEqual([sides(c)[1], cursorIn(c, "r")], ["quatro", 6]);
    mock.timers.tick(600);
    await settle();
    assert.equal(c.server.store.page("folha01").text, "um\ndois\ntrês!\nquatro");
  });

  it("as setas passam de uma página para a outra, na mesma coluna; no meio do texto, são do navegador", async () => {
    const c = await openSheet("um\ndois\ntrês\nquatro", wide(2));
    const from = (part, pos, key, more) => {
      c.ink(part).focus();
      c.ink(part).setSelectionRange(pos, pos);
      const handled = c.ink(part).press(key, more);
      return handled ? [cursorIn(c, "l"), cursorIn(c, "r")] : false;
    };
    assert.deepEqual(from("l", 7, "ArrowRight"), [false, 0]);
    assert.deepEqual(from("l", 5, "ArrowDown"), [false, 2]);
    assert.deepEqual(from("r", 0, "ArrowLeft"), [7, false]);
    assert.deepEqual(from("r", 2, "ArrowUp"), [5, false]);
    for (const args of [["l", 1, "ArrowDown"], ["l", 1, "ArrowRight"], ["r", 2, "ArrowLeft"], ["r", 8, "ArrowUp"], ["l", 7, "ArrowRight", { shiftKey: true }], ["r", 2, "Backspace"], ["l", 2, "Delete"]]) assert.equal(from(...args), false, args.join());
    c.ink("l").setSelectionRange(0, 7);
    assert.equal(c.ink("l").press("ArrowRight"), false, "com um pedaço escolhido");
    c.fits = 3;
    await c.redraws();
    assert.deepEqual([sides(c)[1], from("r", 6, "ArrowUp")], ["quatro", [12, false]], "com uma linha só na direita, a coluna que a de cima não tem é o fim dela");
  });

  it("o Backspace no começo da direita e o Delete no fim da esquerda juntam as duas linhas", async () => {
    for (const [part, pos, key] of [["r", 0, "Backspace"], ["l", 7, "Delete"]]) {
      const c = await openSheet("um\ndois\ntrês\nquatro", wide(2));
      c.ink(part).focus();
      c.ink(part).setSelectionRange(pos, pos);
      assert.equal(c.ink(part).press(key), true);
      assert.equal(c._page("folha01").text, "um\ndoistrês\nquatro", key);
      await c.redraws();
      assert.equal(cursorIn(c, "l"), 7, key);
    }
  });

  it("virar para a folha nova põe o cursor nela, e o papel em branco da direita também", async () => {
    const c = await openSheet("um", wide(9));
    controls(view(c)).find((x) => /ink blank/.test(x.attrs)).on.click();
    assert.equal(cursorIn(c, "l"), 2);
    click(view(c), "Virar para uma folha nova");
    await c.redraws();
    assert.deepEqual([c._pad.page, cursorIn(c, "l"), c._turn], ["new", 0, null], "sem a animação de virar");
    click(view(c), "Folha anterior");
    assert.deepEqual([c._pad.page, c.renderRoot.activeElement], ["folha01", null]);
  });
});

describe("o toque na folha lida abre o campo onde o dedo caiu", () => {
  const SHEET = "☐ Pão\nVer https://exemplo.com.br hoje";
  const label = "Folha 1 de 1 do bloco Diário";
  const tapView = async (c, ev = {}) => {
    const sheet = controls(view(c)).find((x) => /data-escrever/.test(x.attrs));
    assert.equal(sheet.aria, label);
    sheet.on.click({ target: { closest: () => null }, ...ev });
    await c.redraws();
  };
  const letter = (o) => ({ nodeType: 3, parentElement: { dataset: { o } } });

  it("pela letra embaixo do dedo, no Chrome e no Safari; sem ela, no fim do pedaço tocado; sem nada, no fim da folha", async () => {
    let c = await openSheet(SHEET);
    document.caretPositionFromPoint = () => ({ offsetNode: letter("2"), offset: 1 });
    await tapView(c, { clientX: 10, clientY: 10 });
    assert.deepEqual([c.renderRoot.activeElement === c.ink(), c.ink().selectionStart, c._editing], [true, 3, "folha01"]);
    assert.ok(!labels(view(c)).includes("Marcar como feito: Pão"), "escrevendo, o texto como ele é");
    c = await openSheet(SHEET);
    delete document.caretPositionFromPoint;
    document.caretRangeFromPoint = () => ({ startContainer: letter("6"), startOffset: 2 });
    await tapView(c, { clientX: 10, clientY: 10 });
    assert.equal(c.ink().selectionStart, 8);
    c = await openSheet(SHEET);
    document.caretRangeFromPoint = () => { throw new Error("fora da tela"); };
    await tapView(c, { clientX: 10, clientY: 10, target: { closest: (s) => (s === "[data-o]" ? { dataset: { o: "2" }, textContent: "Pão" } : null) } });
    assert.equal(c.ink().selectionStart, 5);
    for (const node of [null, { nodeType: 1 }]) {
      c = await openSheet(SHEET);
      document.caretPositionFromPoint = () => node && { offsetNode: node, offset: 0 };
      await tapView(c, { clientX: 10, clientY: 10 });
      assert.equal(c.ink().selectionStart, SHEET.length);
    }
  });

  it("pelo Enter também; mas num link, numa caixa e na Tela cheia, não", async () => {
    const c = await openSheet(SHEET);
    await tapView(c, { target: { closest: () => ({}) } });
    const { on } = controls(view(c)).find((x) => /data-escrever/.test(x.attrs));
    on.keydown({ key: "Enter", target: { closest: () => ({}) } });
    c._full = true;
    on.click({ target: { closest: () => null } });
    assert.equal(c._editing, null);
    c._full = false;
    on.keydown({ key: "Enter", target: { closest: () => null } });
    assert.equal(c._editing, "folha01");
  });

  it("no caderno aberto, na página daquela letra; e a folha comprida rola até o cursor", async () => {
    const c = await openSheet(`☐ Pão\ndois\n${"mais\n".repeat(20)}fim`, wide(2));
    c._measureSplit = () => {};
    document.caretPositionFromPoint = () => ({ offsetNode: letter("11"), offset: 80 });
    await tapView(c, { clientX: 10, clientY: 10 });
    assert.equal(cursorIn(c, "r"), 80);
    assert.ok(c.ink("r").scrollTop > 0, "a linha do cursor fica à vista");
    c.ink("r").setSelectionRange(0, 0);
    c._scrollToCaret(c.ink("r"), 0);
    assert.equal(c.ink("r").scrollTop, 0);
  });
});

describe("o que a folha lida tem para tocar", () => {
  it("em Blocos, a caixa muda o texto; no Agora, vale só para esta vez", async () => {
    const c = await openSheet("Comprar\n☐ Pão\n☐ ");
    assert.ok(labels(view(c)).includes("Marcar como feito: item"), "a caixa sem nada também tem nome");
    let stopped = 0;
    click(view(c), "Marcar como feito: Pão", { stopPropagation: () => stopped++ });
    await settle();
    assert.deepEqual([c.server.store.page("folha01").text, stopped], ["Comprar\n☑ Pão\n☐ ", 1]);
    c._path = "";
    c._enterView();
    await c.redraws();
    click(view(c), "Desmarcar: Pão");
    await settle();
    assert.equal(c.server.store.page("folha01").text, "Comprar\n☑ Pão\n☐ ");
    assert.ok(labels(view(c)).includes("Marcar como feito: Pão"));
    assert.deepEqual(c.server.store.data.marks.folha01, { at: "2026-05-12T08:00", lines: ["Pão"] });
    const { length } = c.server.sent;
    await c._markLine(c._page("folha01"), 0);
    await c._markLine(c._page("folha01"), 2);
    assert.equal(c.server.sent.length, length, "uma linha sem caixa ou sem nome não se marca");
    c.server.fails = offline();
    click(view(c), "Marcar como feito: Pão");
    await settle();
    assert.equal(c.toasts.at(-1), "Não consegui marcar: Sem conexão com o MemorIA");
  });

  it("o link abre fora do app, o telefone tem o Ligar e o WhatsApp, e a foto aparece", async () => {
    const c = await openSheet("Ver [Receita](https://exemplo.com.br/bolo) e ligar (11) 91234-5678 já\n[Foto ab12cd3h]");
    const page = text(view(c));
    assert.match(page, /Ver Receita e ligar \(11\) 91234-5678 Ligar WhatsApp já/);
    assert.match(render(view(c)).html, /alt="Foto ab12cd3h"/);
    const opened = [];
    globalThis.open = (...args) => opened.push(args[0]);
    click(view(c), "Receita", { currentTarget: { href: "https://exemplo.com.br/bolo" } });
    let stopped = 0;
    click(view(c), "Receita", { currentTarget: {}, preventDefault: () => stopped++ });
    assert.deepEqual([opened, stopped], [["https://exemplo.com.br/bolo"], 1], "sem o endereço no botão, a tela abre");
    delete globalThis.open;
  });

  it("o negrito, o maior e a cor aparecem sem as marcas; na página da direita, também um texto simples sabe onde começa", async () => {
    const c = await openSheet("**Pão** ++grande++ {azul:leite}\num\nsó texto", wide(2));
    const drawn = render(view(c)).html;
    assert.match(drawn, /class="fmt b\s*">Pão</);
    assert.match(drawn, /class="fmt\s+big\s*">grande</);
    assert.match(drawn, /class="fmt\s+c-azul">leite</);
    assert.match(drawn, /<span data-o="35">só texto<\/span>/);
  });
});

describe("a letra da folha", () => {
  it("com a de mão desligada, a folha lida, a escrita, a medida e as outras do Rolar usam a normal", async () => {
    const c = await openSheet("**Pão**\num\ndois", wide(1));
    const drawn = () => render(view(c)).html.match(/class="ink[^"]*"/g);
    assert.ok(drawn().every((x) => !/normal/.test(x)));
    c._data.app = { hand: false };
    assert.ok(drawn().length > 3 && drawn().every((x) => /normal/.test(x)));
    c.ink("l").focus();
    assert.ok(drawn().some((x) => /ink-mirror/.test(x)) && drawn().every((x) => /normal/.test(x)));
    c._data = { ...c._data, app: { hand: false, view: "rolar" }, pages: [...c._data.pages, { ...c._data.pages[0], id: "folha02", created: 9 }] };
    assert.ok(drawn().some((x) => /still/.test(x)) && drawn().every((x) => /normal/.test(x)));
  });
});

describe("a altura da folha", () => {
  /** A tela de um bloco, de 600 px, com 80 px de título em cima da folha. */
  const measured = (c) => {
    const css = new Map();
    const pad = {
      style: { getPropertyValue: (k) => css.get(k) || "", setProperty: (k, v) => css.set(k, v), removeProperty: (k) => css.delete(k) },
      closest: () => ({ offsetHeight: 480 }),
      querySelector: () => ({ offsetHeight: 400 }),
      querySelectorAll: () => c.areas || [],
    };
    c.fakes.main = { clientHeight: 600, scrollTop: 90, querySelector: () => pad };
    return css;
  };

  it("a folha ocupa o que sobra embaixo do título; fora da tela do bloco, a dela", async () => {
    let css;
    const c = await openSheet("Pão", (x) => (css = measured(x)));
    assert.equal(css.get("--page-h"), "519px");
    c.fakes.main.clientHeight = 100;
    c._fitPad();
    assert.equal(css.get("--page-h"), "170px", "nunca menor que isto");
    c._full = true;
    c._fitPad();
    assert.equal(css.has("--page-h"), false);
  });

  it("no Rolar, cada campo cresce com o texto, sem levar a tela para cima; o navegador que já faz isso, faz", async () => {
    const c = await openSheet("Pão", measured);
    const area = (behind) => ({ style: {}, scrollHeight: 640, classList: { contains: () => behind } });
    c.areas = [area(false), area(true)];
    c._data.app = { view: "rolar" };
    c._fitPad();
    assert.deepEqual([c.areas.map((x) => x.style.height), c.fakes.main.scrollTop], [["640px", ""], 90]);
    globalThis.CSS = { supports: () => true };
    c.areas = [area(false)];
    c._fitPad();
    assert.equal(c.areas[0].style.height, undefined);
    delete globalThis.CSS;
  });
});
