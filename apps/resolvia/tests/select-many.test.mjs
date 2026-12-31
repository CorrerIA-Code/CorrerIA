// Selecionar várias tarefas (frontend/src/screens/selection.js e core/save.js), na tela de uma lista e em Tarefas, sem navegador: marcar, apagar com a
// pergunta e o Desfazer, mover para outra lista, sair, e o Adiar do Agora. O Alterar está no change-many.test.mjs. Tarefas inventadas.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { text, click, labels, controls } from "./_lit.mjs";
import { openHouse, noNetwork, isOff, HOME, GARDEN, SHOPPING, PLAIN, ROOMS } from "./_house.mjs";
import { NO_CONNECTION } from "../frontend/src/helpers/util.js";

const [WATER, WASH, SWEEP, LAMP, PRUNE] = ["Regar a horta", "Lavar o carro", "Varrer a garagem", "Trocar a lâmpada", "Podar a roseira"];

/** A tela da lista da casa, já no Selecionar, com estas marcadas. */
function selecting(names = [], house = {}) {
  const p = openHouse(house);
  p.tela = HOME;
  click(page(p), "Selecionar");
  for (const name of names) click(page(p), name);
  return p;
}
/** Tarefas com «a» na busca, já no Selecionar, com estas marcadas. */
function searching(names = [], house = {}) {
  const p = openHouse(house);
  p._query = "a";
  click(p._renderSearch(), "Selecionar");
  for (const name of names) click(p._renderSearch(), name);
  return p;
}
beforeEach(() => mock.method(console, "error", () => {})); // cada pedido que o teste derruba
afterEach(() => mock.restoreAll());
const page = (p) => p._renderList(HOME);
const howMany = (view) => /\d+ selecionados?/.exec(text(view))?.[0] || "nenhuma";
const TWO = { points: { [HOME]: { "lavar o carro": 10 } }, place: { on: true, equips_on: false, ...ROOMS } };

describe("marcar várias tarefas", () => {
  it("na lista: cada toque marca ou desmarca, e em cima diz quantas; sem nenhuma, os botões ficam desligados", () => {
    const p = selecting();
    assert.deepEqual([howMany(page(p)), ["Apagar", "Alterar"].map((label) => isOff(page(p), label))], ["nenhuma", [true, true]]);
    click(page(p), WATER);
    assert.deepEqual([howMany(page(p)), ["Apagar", "Alterar"].map((label) => isOff(page(p), label))], ["1 selecionado", [false, false]]);
    click(page(p), WASH);
    assert.equal(howMany(page(p)), "2 selecionados");
    click(page(p), WATER);
    assert.deepEqual([howMany(page(p)), p._bulkRows().map((r) => r.i.summary)], ["1 selecionado", [WASH]]);
    click(page(p), "Todos");
    assert.equal(howMany(page(p)), "3 selecionados", "a concluída não entra");
    click(page(p), "Nenhum");
    assert.equal(howMany(page(p)), "nenhuma");
  });

  it("segurar uma tarefa começa com ela marcada; o X ou outra tela terminam a seleção, e a entrada do Voltar sai", () => {
    const p = openHouse();
    p.tela = HOME;
    p._startSelect(p._list(HOME), p.item(HOME, WASH));
    assert.deepEqual([howMany(page(p)), p.history.state], ["1 selecionado", { rvSel: true }]);
    p._path = "/buscar";
    assert.equal(p._selOn(HOME), false);
    p._path = "";
    click(page(p), "Cancelar seleção");
    assert.deepEqual([p._sel, p.history.state, labels(page(p)).includes("Selecionar")], [null, {}, true]);
    // num aparelho que não deixa mexer no histórico, a seleção funciona igual
    p.history.pushState = () => {
      throw new Error("bloqueado");
    };
    click(page(p), "Selecionar");
    click(page(p), "Cancelar seleção");
    assert.equal(p._sel, null);
  });

  it("em Tarefas: de várias listas; a rotina que vem do CronologIA não se marca, e diz por quê", () => {
    const p = searching([], { points: {} });
    p._pts.espelho = { [HOME]: { h2: { pontos: 5, tipo: "rotina" } } };
    assert.match(text(p._renderSearch()) + JSON.stringify(controls(p._renderSearch())), /Vem do CronologIA: mude por lá\./);
    click(p._renderSearch(), "Todos");
    assert.deepEqual(p._bulkRows().map((r) => r.i.summary), [WATER, SWEEP, PRUNE]);
    click(p._renderSearch(), PRUNE);
    assert.equal(howMany(p._renderSearch()), "2 selecionados");
    click(p._renderSearch(), PRUNE);
    p._path = "/lista/todo.casa";
    assert.equal(p._bselOn(), false, "em outra tela, não está selecionando");
    p._path = "";
    click(p._renderSearch(), "Cancelar seleção");
    assert.deepEqual([p._bsel, p._bulkRows()], [null, []]);
    p._startBulk(p._list(GARDEN), p.item(GARDEN, PRUNE)); // segurar
    assert.equal(howMany(p._renderSearch()), "1 selecionado");
  });
});

describe("apagar as marcadas", () => {
  it("pergunta quantas e de onde; o Cancelar não apaga; o Apagar tira, e o Desfazer devolve com os pontos e o cômodo", async () => {
    const p = selecting([WATER, WASH], TWO);
    p.saved.rooms = { [HOME]: { "lavar o carro": ["sala"] } };
    click(page(p), "Apagar");
    assert.equal(text(p.window), "Apagar 2 tarefas? Saem da lista, com a repetição. Depois, o Desfazer põe de volta. Cancelar Apagar");
    click(p.window, "Cancelar");
    assert.deepEqual([p._sheet, p.tasks(HOME).length, howMany(page(p))], [null, 4, "2 selecionados"]);
    click(page(p), "Apagar");
    await click(p.window, "Apagar");
    assert.deepEqual([p.tasks(HOME), p.toasts, p._sheet, p._sel], [[SWEEP, LAMP], ["2 tarefas apagadas"], null, null]);
    assert.deepEqual([p.saved.points[HOME], p.saved.rooms[HOME]], [{}, {}], "o servidor esqueceu o que era delas");
    await p.undos.at(-1).run();
    assert.deepEqual(p.tasks(HOME), [SWEEP, LAMP, WATER, WASH]);
    assert.deepEqual([p.item(HOME, WATER).due, p.saved.points[HOME], p.saved.rooms[HOME]], ["2026-09-20", { "lavar o carro": 10 }, { "lavar o carro": ["sala"] }]);
  });

  it("uma só diz o nome; de duas listas, diz as listas; a que não deixa apagar fica de fora", async () => {
    const lists = { [HOME]: { nome: "Casa", itens: [{ summary: WATER }] }, [GARDEN]: { nome: "Jardim", itens: [{ summary: PRUNE }] }, [SHOPPING]: { nome: "Quintal", faz: PLAIN, itens: [{ summary: SWEEP }] } };
    const p = searching([WATER], { lists });
    click(p._renderSearch(), "Apagar");
    assert.match(text(p.window), /^Apagar “Regar a horta”\? Sai da lista, com a repetição\./);
    click(p.window, "Cancelar");
    click(p._renderSearch(), "Todos");
    click(p._renderSearch(), "Apagar");
    assert.match(text(p.window), /^Apagar 2 tarefas\? Saem das listas, com a repetição\./);
    await click(p.window, "Apagar");
    assert.deepEqual([p.tasks(HOME), p.tasks(GARDEN), p.tasks(SHOPPING), p._bsel, p.toasts], [[], [], [SWEEP], null, ["2 tarefas apagadas"]]);
    // só a que não se apaga: o botão desligado, e nem a pergunta
    p._startBulk(p._list(SHOPPING), p.item(SHOPPING, SWEEP));
    assert.equal(isOff(p._renderSearch(), "Apagar"), true);
    p._confirmDeleteSel();
    assert.equal(p._sheet, null);
  });

  it("sem conexão, as tarefas voltam para a lista, com o motivo", async () => {
    const p = selecting([WATER, WASH]);
    p.recusa = noNetwork("remove_item");
    click(page(p), "Apagar");
    await click(p.window, "Apagar");
    assert.deepEqual([p.tasks(HOME).length, p._list(HOME).pending, p.toasts], [4, 3, [NO_CONNECTION]]);
  });
});

describe("mover as marcadas", () => {
  it("mostra só as listas que recebem; a escolhida fica com elas, o prazo e os pontos, e a de antes sem", async () => {
    const lists = { [HOME]: { nome: "Casa", itens: [{ uid: "h1", summary: WATER, due: "2026-09-20" }, { uid: "h2", summary: WASH }, { uid: "h3", summary: SWEEP }] }, [GARDEN]: { nome: "Jardim", itens: [] }, [SHOPPING]: { nome: "Mercado", itens: [] }, "todo.fora": { nome: "Trabalho", fora: true }, "todo.sensor": { nome: "Avisos", faz: 4 } };
    const p = selecting([WATER, WASH], { ...TWO, lists, prefs: { [SHOPPING]: { hidden: true } } });
    click(page(p), "Mover");
    assert.equal(text(p.window), "Mover 2 tarefas para Jardim", "a oculta, a sem resposta e a que não recebe ficam de fora");
    await click(p.window, "Jardim");
    assert.deepEqual([p.tasks(HOME), p.tasks(GARDEN), p.item(GARDEN, WATER).due], [[SWEEP], [WATER, WASH], "2026-09-20"]);
    assert.deepEqual([p.saved.points, p.toasts, p._sheet, p._sel], [{ [HOME]: {}, [GARDEN]: { "lavar o carro": 10 } }, ["2 tarefas movidas para Jardim"], null, null]);
  });

  it("sem conexão no meio, diz quantas foram; as outras continuam onde estavam", async () => {
    const p = selecting([WATER, WASH]);
    p.recusa = noNetwork("add_item", 2);
    click(page(p), "Mover");
    await click(p.window, "Jardim");
    assert.deepEqual([p.tasks(HOME), p.tasks(GARDEN), p.toasts], [[WASH, SWEEP, LAMP], [PRUNE, WATER], [`1 de 2 tarefas movidas para Jardim. ${NO_CONNECTION}`]]);
  });

  it("sem outra lista que receba, diz isso; o X fecha e a seleção continua", () => {
    const p = selecting([WATER], { lists: { [HOME]: { nome: "Casa", itens: [{ summary: WATER }] } } });
    click(page(p), "Mover");
    assert.equal(text(p.window), "Mover 1 tarefa para Nenhuma outra lista deixa adicionar.");
    click(p.window, "Fechar");
    assert.deepEqual([p._sheet, howMany(page(p))], [null, "1 selecionado"]);
  });

  it("com a janela ainda saindo do histórico, a seleção sai logo depois dela, e não a tela", () => {
    const p = selecting([WATER]);
    p.history.state = { rvSel: true, rvSheet: true };
    p._endSelect();
    assert.deepEqual([p._sel, p._selPopAfter, p.history.state], [null, true, { rvSel: true, rvSheet: true }]);
  });
});

describe("Agora › Atrasados › Adiar", () => {
  afterEach(() => mock.timers.reset());
  /** Numa quarta-feira; a tarefa era de domingo, às 10:00. */
  const snoozing = () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 8, 23, 12) });
    const p = openHouse({ lists: { [HOME]: { nome: "Casa", itens: [{ uid: "h1", summary: WATER, due: "2026-09-20T10:00:00" }] } } });
    p._openSnooze(p._list(HOME), p.item(HOME, WATER));
    return p;
  };

  it("um toque muda o dia e deixa o horário; o Desfazer volta o de antes", async () => {
    const p = snoozing();
    assert.equal(text(p.window), "Adiar para Regar a horta Amanhã Sábado Próx. semana Outra data");
    await click(p.window, "Amanhã");
    assert.deepEqual([p._sheet, p.saved.tasks[HOME][0].due, p.toasts], [null, "2026-09-24T10:00:00", ["Adiado para amanhã, 10:00"]]);
    await p.undos.at(-1).run();
    assert.equal(p.saved.tasks[HOME][0].due, "2026-09-20T10:00:00");
  });

  it("Outra data abre o mês, e o dia tocado vale; o X fecha sem mudar", async () => {
    const p = snoozing();
    click(p.window, "Fechar");
    assert.deepEqual([p._sheet, p.saved.tasks[HOME][0].due], [null, "2026-09-20T10:00:00"]);
    p._openSnooze(p._list(HOME), p.item(HOME, WATER));
    click(p.window, "Outra data");
    assert.match(text(p.window), /Outra data .*[Ss]etembro/);
    click(p.window, "Próximo mês");
    await click(p.window, "15");
    assert.deepEqual([p._sheet, p.saved.tasks[HOME][0].due, p.toasts], [null, "2026-10-15T10:00:00", ["Adiado para 15 out, 10:00"]]);
  });
});
