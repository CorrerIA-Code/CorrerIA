// O Agora (frontend/src/screens/notebook-paper.js): o bloco e a folha da hora, a linha dos próximos horários, espiar outro, dois na mesma hora e o que
// ele diz quando não há o que abrir. Uma casa inventada, às 8 h.
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { click, controls, labels, text } from "./_lit.mjs";
import { at, openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const TIMED = {
  blocks: [
    { id: "treino", name: "Treino", times: ["08:00"], dur: 60 },
    { id: "mercado", name: "Mercado", times: ["09:30"] },
    { id: "diario", name: "Diário", periods: ["noite"] },
  ],
  pages: [{ id: "corrida1", block: "treino", text: "Correr" }, { id: "corrida2", block: "treino", text: "Nadar" }, { id: "feira01", block: "mercado", text: "Pão", times: ["09:30"] }],
};
/** Os cartões da linha do alto: o que está escrito, com * no de agora e ~ no espiado. */
const line = (c) =>
  controls(c._renderNow())
    .filter((x) => /class="tchip/.test(x.attrs))
    .map((x) => `${/ on /.test(x.attrs) ? "*" : /peek/.test(x.attrs) ? "~" : ""}${x.text}`);
const passes = async (c, hour, minute = 0) => {
  mock.timers.setTime(at(hour, minute));
  c._tick();
  await c.redraws();
};

describe("o que está aberto agora", () => {
  it("o bloco da hora, na última folha, e os horários seguintes; na hora do outro, ele toma o lugar", async () => {
    const c = await openNotebook(TIMED);
    assert.deepEqual([c._pad, line(c)], [{ block: "treino", page: "corrida2" }, ["*08:00 Treino", "09:30 Mercado +1", "18:00 Diário"]]);
    assert.match(text(c._renderNow()), /^Treino 08:00/);
    await passes(c, 9, 30);
    assert.deepEqual([c._pad, line(c)], [{ block: "mercado", page: "feira01" }, ["*09:30 Mercado +1", "18:00 Diário", "08:00 Treino"]]);
  });

  it("quem escreve quando o tempo da folha acaba continua nela, com o período do dia no alto", async () => {
    const c = await openNotebook(TIMED);
    c.ink().focus();
    await passes(c, 9, 5);
    assert.deepEqual([c._pad.block, line(c)], ["treino", ["09:30 Mercado +1", "18:00 Diário", "08:00 Treino"]]);
    assert.match(text(c._renderNow()), /^Treino Manhã/);
  });

  it("na Tela cheia larga, a TV da casa, o Agora é de todos; no aparelho de cada um, só o dele", async () => {
    const c = await openNotebook({ blocks: [{ id: "treino", name: "Treino", times: ["07:00"] }, { id: "mercado", name: "Mercado", times: ["08:00"], owner: "Beto" }] });
    assert.deepEqual(line(c), ["*07:00 Treino"]);
    Object.assign(c, { _full: true, _wide: true });
    assert.deepEqual(line(c), ["*08:00 Mercado", "07:00 Treino"]);
  });

  it("abrir uma folha do bloco que já está no Agora não sai dele", async () => {
    const c = await openNotebook(TIMED);
    await c._openPage("treino", "corrida1");
    assert.deepEqual([c._path, c._pad.page], ["", "corrida1"]);
  });

  it("espiar outro horário mostra a folha dele; o Voltar do celular e o Voltar para agora trazem a de agora", async () => {
    const c = await openNotebook(TIMED);
    click(c._renderNow(), "18:00 Diário");
    assert.deepEqual([c._pad, history.state.rvPeek, line(c)[2]], [{ block: "diario", page: "new" }, true, "~18:00 Diário"]);
    assert.match(text(c._renderNow()), /^Diário Espiando 18:00 Voltar para agora/);
    history.back();
    await settle();
    assert.deepEqual([c._pad.block, c._peek], ["treino", null]);
    click(c._renderNow(), "09:30 Mercado");
    click(c._renderNow(), "18:00 Diário");
    assert.equal(history.entries.length, 2, "outro espiado não põe outra entrada");
    click(c._renderNow(), "Voltar para agora");
    await settle();
    assert.deepEqual([c._pad.block, history.index], ["treino", 0]);
    click(c._renderNow(), "08:00 Treino");
    assert.equal(c._peek, null, "o de agora não se espia");
  });

  it("dois na mesma hora: a folha com horário vem primeiro, e um toque troca pelo bloco", async () => {
    const c = await openNotebook(TIMED);
    await passes(c, 10);
    const view = () => controls(c._renderNow()).filter((x) => /class="pick list/.test(x.attrs));
    assert.deepEqual(view().map((x) => [x.text, / on/.test(x.attrs.split("style")[0])]), [["Mercado · folha", true], ["Mercado", false]]);
    click(c._renderNow(), "Mercado");
    assert.deepEqual(view().map((x) => / on/.test(x.attrs.split("style")[0])), [false, true]);
    c._removeBlock("mercado", true);
    assert.deepEqual([c._pad, line(c)], [null, ["18:00 Diário", "08:00 Treino"]], "sem ele, nada vale a esta hora");
  });

  it("o número vermelho e o que o leitor de tela diz contam as anotações abertas e as conversas gravadas", async () => {
    const c = await openNotebook(TIMED);
    assert.deepEqual([c._openNow(), c._nowLabel(c._openNow())], [1, "Agora: 1 anotação aberta"]);
    c.recordings = 2;
    assert.equal(c._nowLabel(c._openNow()), "Agora: 1 anotação aberta e 2 conversas gravadas");
    await passes(c, 9, 5);
    assert.equal(c._nowLabel(c._openNow()), "Agora: 2 conversas gravadas");
    c.recordings = 0;
    assert.equal(c._nowLabel(c._openNow()), "Agora");
  });
});

describe("sem nada para abrir", () => {
  it("antes de os dados chegarem, a hora que passa não mexe em nada", async () => {
    const c = await openNotebook(TIMED);
    const { _pad: pad, _data: data } = c;
    c._data = null;
    await Promise.all([c._tick(), c._enterView(), c._onEvent({ kind: "block", block: {} })]);
    c._data = data;
    assert.equal(c._pad, pad);
  });

  it("passou o tempo do último: diz que não há nada, e um toque num horário espia", async () => {
    const c = await openNotebook(TIMED);
    await passes(c, 9, 5);
    assert.match(text(c._renderNow()), /^Agora 09:30 Mercado \+1 18:00 Diário 08:00 Treino Nada agora Toque num horário para espiar\.$/);
    click(c._renderNow(), "18:00 Diário");
    assert.equal(c._pad.block, "diario");
    history.back();
    await settle();
    assert.equal(c._pad, null);
  });

  it("a casa nova começa por um bloco ou por um backup, que só quem administra importa", async () => {
    const c = await openNotebook();
    c._pickImport = () => c.opened.push(["importar"]);
    assert.match(text(c._renderNow()), /^Agora Vamos começar Crie um bloco de anotações/);
    click(c._renderNow(), "Importar backup");
    click(c._renderNow(), "Novo bloco");
    assert.deepEqual([c.opened, c._sheet], [[["importar"]], "block"]);
    c._manages = () => false;
    assert.deepEqual(labels(c._renderNow()), ["Novo bloco"]);
    assert.deepEqual([labels(c._blank("notebook-pen", "Comece um bloco", "", true)), c._openNow()], [["Novo bloco"], 0], "e em Blocos também");
    c.dataFailed = true;
    assert.match(text(c._renderNow()), /Os dados não abriram$/, "a casa não está vazia");
  });

  it("nenhum bloco com horário: diz como pôr um, e de quem são os que têm", async () => {
    const named = (names) => names.map((owner, i) => ({ id: `outro${i}`, name: `Lista ${i + 1}`, times: ["08:00"], owner }));
    const said = async (blocks) => {
      const c = await openNotebook({ blocks: [{ id: "mercado", name: "Mercado" }, ...blocks] });
      return { c, page: text(c._renderNow()) };
    };
    const { c, page } = await said([]);
    assert.match(page, /^Agora Manhã Nada com horário Um bloco ou uma folha com horário abre aqui sozinho\..*Ver blocos Novo bloco$/);
    click(c._renderNow(), "Ver blocos");
    await settle();
    assert.equal(c._path, "/blocos");
    assert.match((await said(named(["Beto"]))).page, /Lista 1 é de Beto: só abre no Agora de Beto\./);
    const fromSheet = await openNotebook({ blocks: [{ id: "diario", name: "Diário", owner: "Beto" }, { id: "mercado", name: "Mercado" }], pages: [{ id: "folha01", block: "diario", text: "x", times: ["08:00"] }] });
    assert.match(text(fromSheet._renderNow()), /Diário é de Beto/, "também quando só uma folha dele tem horário");
    assert.match((await said(named(["Beto", "Beto", "Beto", "Beto"]))).page, /Os blocos de outras pessoas \(Lista 1, Lista 2, Lista 3…\) só abrem no Agora delas\./);
  });

  it("só arquivados e de outras pessoas: diz onde ficam", async () => {
    const c = await openNotebook({ blocks: [{ id: "mercado", name: "Mercado", archived: 5 }, { id: "treino", name: "Treino", owner: "Beto" }] });
    assert.match(text(c._renderNow()), /^Agora Nada para agora Os blocos arquivados e os de outras pessoas ficam em Blocos\./);
  });

  it("nos Gráficos e no Relatório falta a primeira folha, e o botão é o Adicionar", async () => {
    const c = await openNotebook({ blocks: [{ id: "mercado", name: "Mercado" }] }, "/relatorio");
    click(c._blank("clipboard-list", "Nada ainda", "", false, true), "Adicionar");
    assert.deepEqual(c.opened, [["_openNew"]]);
  });
});
