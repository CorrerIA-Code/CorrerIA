// Escrever na folha (frontend/src/components/ink.js): a barra com a caixa, o negrito, o maior, a cor, o emoji e a foto, o Enter numa lista de caixas, as
// letras desenhadas por cima do campo e o teclado do celular. O que se escreve chega ao caderno do servidor. Uma casa inventada.
import { describe, it, mock, afterEach } from "node:test";
import assert from "node:assert/strict";
import { controls, labels, render, text } from "./_lit.mjs";
import { openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
afterEach(() => {
  for (const name of ["visualViewport", "innerHeight", "frameElement", "parent"]) delete globalThis[name];
});
/** O Diário aberto nesta folha; com `caret`, escrevendo, com o cursor (ou a seleção) ali. */
async function openDiary(sheetText, caret, end = caret) {
  const c = await openNotebook({ blocks: [{ id: "diario", name: "Diário" }], pages: [{ id: "folha01", block: "diario", text: sheetText }] }, "/bloco/diario");
  if (caret != null) {
    c.ink().focus();
    await c.redraws();
    c.ink().setSelectionRange(caret, end);
  }
  return c;
}
/** Um toque num botão da barra: o dedo desce (o campo não perde o foco) e sobe. */
const tap = (c, name) => {
  const button = controls(c._renderWriteBar()).find((x) => x.text === name || x.aria === name);
  let kept = false;
  button.on.pointerdown({ preventDefault: () => (kept = true) });
  assert.ok(kept, "o teclado continua aberto");
  button.on.click({});
};
const saved = async (c) => {
  mock.timers.tick(600);
  await settle();
  return c.server.store.page("folha01").text;
};
const cursor = (c) => [c.ink().selectionStart, c.ink().selectionEnd];

describe("a Caixa de marcar", () => {
  it("vira a linha do cursor numa caixa, e outro toque a desfaz; o que a linha tinha de recuo fica", async () => {
    const c = await openDiary("Comprar\n  pão", 13);
    tap(c, "Caixa de marcar");
    assert.deepEqual([c.ink().value, cursor(c)], ["Comprar\n  ☐ pão", [15, 15]]);
    assert.equal(await saved(c), "Comprar\n  ☐ pão");
    tap(c, "Caixa de marcar");
    assert.deepEqual([c.ink().value, cursor(c)], ["Comprar\n  pão", [13, 13]]);
  });

  it("fora do campo, põe uma caixa nova no fim; numa folha vazia, na primeira linha", async () => {
    const c = await openDiary("Comprar");
    tap(c, "Caixa de marcar");
    assert.deepEqual([c.ink().value, cursor(c), c.renderRoot.activeElement === c.ink()], ["Comprar\n☐ ", [10, 10], true]);
    const blank = await openNotebook({ blocks: [{ id: "diario", name: "Diário" }] }, "/bloco/diario");
    tap(blank, "Caixa de marcar");
    assert.deepEqual([blank._pagesOf("diario").map((p) => p.text), cursor(blank)], [["☐ "], [2, 2]]);
  });

  it("o Enter faz outra caixa embaixo; numa caixa vazia, a lista acaba; fora de uma, é o do teclado", async () => {
    const c = await openDiary("☐ Pão", 5);
    c.ink().enter();
    c.ink().type("Leite");
    assert.equal(await saved(c), "☐ Pão\n☐ Leite");
    c.ink().enter();
    assert.equal(c.ink().value, "☐ Pão\n☐ Leite\n☐ ");
    c.ink().enter();
    assert.deepEqual([c.ink().value, cursor(c)], ["☐ Pão\n☐ Leite\n", [14, 14]]);
    c.ink().enter();
    assert.equal(c.ink().value, "☐ Pão\n☐ Leite\n\n");
    c.ink().setSelectionRange(5, 5);
    c.ink().enter();
    assert.equal(c.ink().value, "☐ Pão\n☐ \n☐ Leite\n\n", "no meio da lista");
    c.ink().setSelectionRange(0, 5);
    c.ink().enter();
    assert.equal(c.ink().value, "\n\n☐ \n☐ Leite\n\n", "com um pedaço escolhido, o Enter o troca");
    c.ink().on.beforeinput({ inputType: "insertText", data: "a", target: c.ink(), preventDefault: () => assert.fail("uma letra é do teclado") });
  });
});

describe("o negrito, o maior e as cores", () => {
  it("valem no que está escolhido, também quando o toque no botão desfez a escolha", async () => {
    const c = await openDiary("Reunião às dez", 0, 7);
    tap(c, "Negrito");
    assert.equal(await saved(c), "**Reunião** às dez");
    const { on } = controls(c._renderWriteBar()).find((x) => x.aria === "Maior");
    c.ink().setSelectionRange(15, 18);
    on.mousedown({ preventDefault() {} });
    c.ink().setSelectionRange(18, 18);
    on.click({});
    assert.equal(c.ink().value, "**Reunião** às ++dez++");
    await c.redraws();
    assert.match(render(c._renderPad()).html, /<span data-o="17" class="\s+lg\s*">dez<\/span>/, "e já aparece maior");
  });

  it("sem escolher, valem na palavra do cursor; a cor fecha a caixinha dela, e o Sem cor a tira", async () => {
    const c = await openDiary("Reunião às dez", 3);
    tap(c, "Cor");
    assert.deepEqual(labels(c._renderWriteBar()).slice(0, 6), ["Vermelho", "Laranja", "Verde", "Azul", "Lilás", "Sem cor"]);
    tap(c, "Verde");
    assert.deepEqual([c.ink().value, labels(c._renderWriteBar())[0]], ["{verde:Reunião} às dez", "Caixa de marcar"]);
    tap(c, "Cor");
    tap(c, "Sem cor");
    assert.equal(c.ink().value, "Reunião às dez");
    tap(c, "Cor");
    tap(c, "Sem cor");
    assert.deepEqual([c.ink().value, c._wpop], ["Reunião às dez", ""], "sem cor nenhuma, nada muda");
  });

  it("aparecem já escritos, por cima do campo, com os códigos da parte do cursor à vista e a mesma rolagem", async () => {
    const c = await openDiary("**Pão** e {azul:leite}\n", 3);
    const letters = render(c._renderPad()).html;
    assert.match(letters, /ink-mirror/);
    assert.match(letters, /<span data-o="2" class=" ?lb[^"]*">Pão<\/span>/);
    assert.match(letters, /<span data-o="16" class="[^"]*lc c-azul">leite<\/span>/);
    const spans = Array.from({ length: 7 }, () => ({ toggleAttribute: (name, on) => name === "data-no" && spans.on.push(on) }));
    spans.on = [];
    const mirror = { scrollTop: 0, children: spans };
    c.ink().parentElement = { querySelector: () => mirror };
    c._codes(c.ink());
    assert.deepEqual(spans.on, [true, false, true, false, false, false, false]);
    c.ink().scrollTop = 64;
    c.ink().on.scroll({ target: c.ink() });
    assert.equal(mirror.scrollTop, 64);
    c.ink().parentElement = { querySelector: () => null };
    c._codes(c.ink());
    assert.equal(spans.on.length, 7, "sem as letras por cima, nada a mostrar");
  });
});

describe("o emoji e a foto", () => {
  it("o emoji entra no lugar do cursor, e os últimos usados vêm primeiro", async () => {
    const c = await openDiary("Bom dia", 3);
    tap(c, "Emoji");
    assert.equal(labels(c._renderWriteBar())[0], "✅");
    tap(c, "🎉");
    assert.deepEqual([c.ink().value, cursor(c)], ["Bom🎉 dia", [5, 5]]);
    tap(c, "☕");
    assert.deepEqual(labels(c._renderWriteBar()).slice(0, 3), ["☕", "🎉", "✅"]);
    assert.equal(labels(c._renderWriteBar()).filter((x) => x === "☕").length, 1);
    tap(c, "Emoji");
    assert.equal(labels(c._renderWriteBar())[0], "Caixa de marcar", "outro toque fecha");
  });

  it("a foto se tira ou se escolhe", async () => {
    const c = await openDiary("Bom dia", 3);
    const asked = [];
    c._deleteSheetPhoto = () => asked.push("tirar");
    c._chooseSheetPhoto = () => asked.push("escolher");
    tap(c, "Foto");
    tap(c, "Tirar foto");
    tap(c, "Escolher foto");
    assert.deepEqual(asked, ["tirar", "escolher"]);
  });

  it("sem folha na tela, a barra não faz nada", async () => {
    const c = await openNotebook({}, "/blocos");
    for (const act of [() => c._inkCheck(), () => c._inkEmoji("☕"), () => c._inkFormat("negrito"), () => c._inkDone()]) act();
    assert.deepEqual(c.haptics, []);
  });
});

describe("o teclado do celular", () => {
  it("a barra sobe com ele e desce quando ele fecha; o Pronto acaba a escrita", async () => {
    globalThis.innerHeight = 800;
    globalThis.visualViewport = { offsetTop: 0, height: 800 };
    const c = await openDiary("☐ Pão", 5);
    assert.deepEqual([c.attributes.has("writing"), c.style.css.get("--kb"), c._editing], [true, undefined, "folha01"]);
    globalThis.visualViewport.height = 480;
    mock.timers.tick(250);
    assert.equal(c.style.css.get("--kb"), "320px");
    globalThis.visualViewport.height = 800;
    mock.timers.tick(250);
    assert.equal(c.style.css.has("--kb"), false);
    globalThis.visualViewport.height = 480;
    mock.timers.tick(250);
    tap(c, "Pronto");
    await c.redraws();
    assert.deepEqual([c.attributes.has("writing"), c.style.css.has("--kb"), c._editing, c.renderRoot.activeElement], [false, false, null, null]);
    assert.match(text(c._renderPad()), /Pão/);
    assert.ok(labels(c._renderPad()).includes("Marcar como feito: Pão"), "a caixa volta a se marcar");
  });

  it("dentro do Home Assistant, conta o que falta da página em volta; de outro endereço, só a do app", async () => {
    globalThis.innerHeight = 700;
    globalThis.frameElement = { getBoundingClientRect: () => ({ bottom: 756.4 }) };
    globalThis.parent = { innerHeight: 756, visualViewport: { offsetTop: 0, height: 500 } };
    const c = await openDiary("Pão", 3);
    assert.equal(c.style.css.get("--kb"), "256px");
    globalThis.parent = { innerHeight: 600 };
    mock.timers.tick(250);
    assert.equal(c.style.css.get("--kb"), "156px");
    Object.defineProperty(globalThis, "frameElement", { configurable: true, get: () => { throw new Error("SecurityError"); } });
    mock.timers.tick(250);
    assert.equal(c.style.css.has("--kb"), false);
  });

  it("o Voltar que tira a folha da tela com o campo aberto também acaba a escrita", async () => {
    const c = await openDiary("Pão", 3);
    c._path = "/blocos";
    await c.redraws();
    assert.deepEqual([c._editing, c.attributes.has("writing")], [null, false]);
  });
});
