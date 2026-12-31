// Virar a folha (frontend/src/screens/notebook-paper.js): os botões da beira e o dedo, a folha nova depois da última, a Tela cheia que dá a volta, o
// modo Rolar e a tela de um bloco. Uma casa inventada.
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { click, controls, labels, render, text } from "./_lit.mjs";
import { at, openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const HOUSE = {
  categories: [{ id: "catcasa", name: "Casa" }],
  blocks: [{ id: "treino", name: "Treino", category: "catcasa", owner: "Ana" }, { id: "mercado", name: "Mercado" }],
  pages: [
    { id: "corrida1", block: "treino", text: "Aquecer", times: ["07:00"], created: at(7) - 86400000 },
    { id: "corrida2", block: "treino", text: "☐ Correr\nVer https://exemplo.com.br", created: at(7) },
    { id: "corrida3", block: "treino", text: "Nadar", created: at(7, 30) },
  ],
};
const PAD = { touches: [], changedTouches: [] };
const openTraining = (house = HOUSE) => openNotebook(house, "/bloco/treino");
const pad = (c) => c._renderPad({ tall: true });
/** O dedo, de um lugar a outro da folha. */
const drags = (c, from, to, ms = 100) => {
  const { on } = controls(pad(c)).find((x) => /class="pad/.test(x.attrs));
  on.touchstart({ ...PAD, touches: [{ clientX: from[0], clientY: from[1] }] });
  mock.timers.tick(ms);
  on.touchend({ ...PAD, changedTouches: [{ clientX: to[0], clientY: to[1] }] });
};
const turned = async (c) => {
  mock.timers.tick(600);
  await c.redraws();
};

describe("virar a folha", () => {
  it("para trás, a de antes entra quando a volta acaba; para a frente, já está embaixo da que sai", async () => {
    const c = await openTraining();
    assert.match(text(pad(c)), /hoje, 07:30 3\/3/);
    click(pad(c), "Folha anterior");
    assert.equal(c._pad.page, "corrida3");
    assert.match(text(pad(c)), /2\/3 ☐? ?Correr/, "a folha que vira é a de antes");
    click(pad(c), "Folha anterior");
    await turned(c);
    assert.deepEqual([c._pad.page, c._turn], ["corrida2", null], "um toque no meio da volta não conta");
    click(pad(c), "Próxima folha");
    assert.deepEqual([c._pad.page, c._turn.dir, c._turn.snap.id], ["corrida3", "next", "corrida2"]);
    await turned(c);
    assert.equal(c._turn, null);
  });

  it("depois da última vem uma folha nova, com o cursor nela; numa em branco, não vira outra", async () => {
    const c = await openTraining();
    click(pad(c), "Virar para uma folha nova");
    await turned(c);
    assert.deepEqual([c._pad.page, c.renderRoot.activeElement === c.ink()], ["new", true]);
    assert.match(text(pad(c)), /folha nova 4\/4/);
    c._flip(1);
    assert.equal(c._turn, null);
    c.ink().type(" ");
    assert.equal(c._pagesOf("treino").length, 3, "só espaços ainda não é uma folha");
    c.ink().type("Pedalar");
    const [, , , fresh] = c._pagesOf("treino");
    assert.deepEqual([fresh.text, c._pad.page], [" Pedalar", fresh.id]);
    c.ink().value = "";
    c.ink().type("");
    c._flip(1);
    assert.deepEqual([c.toasts, c._pad.page], [["Escreva nesta folha antes de abrir outra."], fresh.id]);
    c.ink().focus();
    click(pad(c), "Folha anterior");
    assert.equal(c.renderRoot.activeElement, null, "o teclado desce");
    await turned(c);
    await settle();
    assert.deepEqual([c._pad.page, c._page(fresh.id)], ["corrida3", undefined], "a que ficou em branco não se guarda");
  });

  it("o dedo para o lado vira; para baixo, curto ou parado muito tempo, não", async () => {
    const c = await openTraining();
    drags(c, [100, 100], [120, 100]);
    drags(c, [100, 100], [200, 180]);
    drags(c, [100, 100], [200, 100], 700);
    const { on } = controls(pad(c)).find((x) => /class="pad/.test(x.attrs));
    on.touchstart({ ...PAD });
    on.touchend({ ...PAD, changedTouches: [{ clientX: 300, clientY: 100 }] });
    assert.equal(c._turn, null);
    drags(c, [100, 100], [200, 110]);
    await turned(c);
    assert.equal(c._pad.page, "corrida2");
    drags(c, [200, 100], [100, 100]);
    await turned(c);
    assert.equal(c._pad.page, "corrida3");
  });

  it("na primeira folha não há a de antes; e quem pediu menos movimento não vê a volta", async () => {
    const c = await openTraining();
    globalThis.matchMedia = () => ({ matches: true });
    c._flip(-1);
    c._flip(-1);
    assert.deepEqual([c._pad.page, c._turn], ["corrida1", null]);
    c._flip(-1);
    assert.equal(c._pad.page, "corrida1");
    assert.ok(!labels(pad(c)).includes("Folha anterior"));
    assert.match(text(pad(c)), /ontem, 07:00 07:00 1\/3/);
  });
});

describe("a Tela cheia", () => {
  it("dá a volta nas folhas, sem folha nova nem o ⋯, e um toque não escreve", async () => {
    const c = await openTraining();
    c._full = true;
    globalThis.matchMedia = () => ({ matches: true });
    await c.redraws();
    assert.deepEqual(labels(pad(c)).filter((x) => /folha/i.test(x)), ["Folha anterior", "Primeira folha"]);
    click(pad(c), "Primeira folha");
    assert.equal(c._pad.page, "corrida1");
    click(pad(c), "Última folha");
    assert.equal(c._pad.page, "corrida3");
    await c.redraws();
    c.ink().focus();
    assert.deepEqual([c.renderRoot.activeElement, c._editing], [null, null]);
    c._setPad({ block: "treino", page: "new" });
    c._flip(1);
    assert.equal(c._pad.page, "new");
  });
});

describe("o modo Rolar", () => {
  it("mostra todas as folhas; um toque numa a abre ali, sem a tela pular, e a Nova folha vai no fim", async () => {
    const c = await openTraining({ ...HOUSE, app: { view: "rolar" } });
    const main = { scrollTop: 140 };
    c.fakes.main = main;
    c._fitPad = () => {};
    assert.match(text(pad(c)), /1\/3 Aquecer .*2\/3.*3\/3/);
    const first = "Folha 1 de 3 do bloco Treino";
    click(pad(c), first, { target: { closest: () => null } });
    main.scrollTop = 0;
    await c.redraws();
    assert.deepEqual([c._pad.page, main.scrollTop], ["corrida1", 140]);
    const second = controls(pad(c)).find((x) => x.aria === "Folha 2 de 3 do bloco Treino");
    let stopped = 0;
    second.on.keydown({ key: "a", preventDefault: () => stopped++ });
    second.on.click({ target: { closest: () => ({}) } });
    assert.equal(c._pad.page, "corrida1", "o link da folha só abre o link");
    second.on.keydown({ key: " ", preventDefault: () => stopped++ });
    assert.deepEqual([c._pad.page, stopped], ["corrida2", 1]);
    click(pad(c), "Nova folha");
    await settle();
    assert.deepEqual([c._pad.page, c.renderRoot.activeElement === c.ink()], ["new", true]);
    assert.match(text(pad(c)), /folha nova 4\/4$/);
  });

  it("no Agora, só a folha da hora", async () => {
    const c = await openNotebook({ ...HOUSE, app: { view: "rolar" } });
    assert.match(text(c._renderPad()), /1\/3/);
    assert.doesNotMatch(text(c._renderPad()), /2\/3|Nova folha/);
  });
});

describe("a tela de um bloco", () => {
  it("diz o nome, a categoria e de quem é; o Voltar volta", async () => {
    const c = await openTraining();
    assert.match(text(c._renderBlock("treino")), /Olá, Ana Casa · de Ana Treino/);
    click(c._renderBlock("treino"), "Voltar");
    await settle();
    assert.equal(c._path, "");
  });

  it("arquivado, diz desde quando, e o Desarquivar o traz de volta", async () => {
    const c = await openNotebook({ blocks: [{ id: "treino", name: "Treino", archived: new Date(2025, 10, 8).getTime() }] }, "/bloco/treino");
    assert.match(text(c._renderBlock("treino")), /Arquivado em 08\/11\/2025\. Não abre sozinho\./);
    click(c._renderBlock("treino"), /^Arquivado/);
    assert.equal(c._sheet, "block");
    c._closeSheet();
    await click(c._renderBlock("treino"), "Desarquivar");
    assert.deepEqual([c.toasts, c._block("treino").archived], [["Bloco de volta aos blocos"], undefined]);
    assert.doesNotMatch(text(c._renderBlock("treino")), /Arquivado/);
    c._block("treino").archived = at(7);
    assert.match(text(c._renderBlock("treino")), /Arquivado em 12\/05\. /);
  });

  it("apagado em outro aparelho, diz, e leva para Blocos", async () => {
    const c = await openTraining();
    c._user = { name: "" };
    assert.doesNotMatch(text(c._renderBlock("sumiu01")), /Olá/, "sem saber quem está usando");
    assert.match(text(c._renderBlock("sumiu01")), /Bloco não encontrado O bloco pode ter sido apagado em outro aparelho\./);
    click(c._renderBlock("sumiu01"), "Ver blocos");
    await settle();
    assert.equal(c._path, "/blocos");
  });

  it("aberta numa folha escolhida; a que já está aberta só troca de folha", async () => {
    const c = await openTraining();
    await c._openPage("treino", "corrida1");
    assert.equal(c._pad.page, "corrida1");
    await c._openPage("mercado", "new");
    await settle();
    assert.deepEqual([c._path, c._pad, history.index], ["/bloco/mercado", { block: "mercado", page: "new" }, 2]);
    assert.match(render(pad(c)).html, /Escreva a primeira folha deste bloco/);
    await c._openPage("treino");
    assert.deepEqual(c._pad, { block: "treino", page: "corrida3" });
  });
});
