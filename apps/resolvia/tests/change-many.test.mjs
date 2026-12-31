// Selecionar › Alterar (frontend/src/screens/selection.js e core/save.js), sem navegador: o prazo, o horário, o lugar, quem faz, a lista e os pontos de
// várias tarefas de uma vez, o que a janela mostra e o que fica guardado. Numa quarta-feira, 23 de setembro. Tarefas inventadas.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import { text, click, fire, labels } from "./_lit.mjs";
import { openHouse, noNetwork, refusal, field, chosen, isOff, HOME, GARDEN, PLAIN, ROOMS } from "./_house.mjs";
import { NO_CONNECTION } from "../frontend/src/helpers/util.js";

const [WATER, WASH, SWEEP] = ["Regar a horta", "Lavar o carro", "Varrer a garagem"];
const PLACE = { on: true, equips_on: true, ...ROOMS };
/** Sem a área Bens, a janela já mostra os cômodos. */
const ROOMS_ONLY = { on: true, equips_on: false, comodos: ROOMS.comodos.slice(0, 2), itens: [] };

beforeEach(() => {
  mock.timers.enable({ apis: ["Date"], now: new Date(2026, 8, 23, 12) });
  mock.method(console, "error", () => {}); // cada pedido que o teste derruba
});
afterEach(() => {
  mock.timers.reset();
  mock.restoreAll();
});

/** A janela Alterar aberta com estas tarefas da lista da casa. */
function changing(names = [WATER, WASH], house = {}) {
  const p = openHouse(house);
  p.tela = HOME;
  click(p._renderList(HOME), "Selecionar");
  for (const name of names) click(p._renderList(HOME), name);
  click(p._renderList(HOME), "Alterar");
  return p;
}
const pick = (p, name, ...options) => options.forEach((label) => click(field(p.window, name), label));
const on = (p, name) => chosen(field(p.window, name));
const apply = (p) => click(p.window, "Aplicar");
const dues = (p, id = HOME) => Object.fromEntries(p.saved.tasks[id].map((i) => [i.summary, i.due ?? null]));

describe("a janela Alterar", () => {
  it("abre com tudo em Manter e o Aplicar desligado; o que a pessoa escolhe e volta para Manter não conta", () => {
    const p = changing([WATER, WASH], { points: {}, place: ROOMS_ONLY });
    const fields = ["prazo", "comodo", "quem-faz", "lista", "pontos"];
    assert.match(text(p.window), /^Alterar 2 tarefas Prazo Manter Hoje Amanhã Sábado Próx\. semana Outra data Sem prazo Cômodo /);
    assert.deepEqual([fields.flatMap((name) => on(p, name)), isOff(p.window, "Aplicar")], [Array(5).fill("Manter"), true]);
    for (const [name, option] of [["prazo", "Hoje"], ["comodo", "Sala"], ["quem-faz", "Nós mesmos"], ["lista", "Jardim"], ["pontos", "+10"]]) {
      pick(p, name, option);
      assert.deepEqual([on(p, name), isOff(p.window, "Aplicar")], [[option], false]);
      pick(p, name, "Manter");
      assert.deepEqual([on(p, name), isOff(p.window, "Aplicar")], [["Manter"], true]);
    }
  });

  it("mostra só o que a casa usa: com as opções desligadas e uma lista só, nada para mudar", () => {
    const lists = { [HOME]: { nome: "Casa", itens: [{ summary: WATER }] } };
    const p = changing([WATER], { lists, app: { due_off: true, ext_off: true } });
    assert.equal(text(p.window), "Alterar 1 tarefa Aplicar");
    p.saved.tasks[HOME] = [];
    p._setItems(HOME, []); // concluída ou apagada em outro aparelho
    assert.deepEqual(labels(p.window), []);
  });

  it("o X com uma escolha feita pergunta antes; o Descartar não muda nada, e a seleção continua", () => {
    const p = changing();
    pick(p, "prazo", "Amanhã");
    click(p.window, "Fechar");
    assert.equal(p._sheet, "bulk");
    click(p._renderLeave(), "Descartar");
    assert.deepEqual([p._sheet, dues(p)[WASH], p._bulkRows().length], [null, null, 2]);
  });
});

describe("Alterar o prazo e o horário", () => {
  it("todas ficam para o dia e a hora escolhidos; as outras tarefas, como estavam", async () => {
    const p = changing();
    assert.equal(field(p.window, "horario"), null, "sem o dia, não há horário");
    pick(p, "prazo", "Amanhã");
    assert.deepEqual([on(p, "prazo"), on(p, "horario")], [["Amanhã"], ["Dia todo"]]);
    pick(p, "horario", "08:00");
    assert.deepEqual(on(p, "horario"), ["08:00"]);
    await apply(p);
    assert.deepEqual(dues(p), { [WATER]: "2026-09-24T08:00:00", [WASH]: "2026-09-24T08:00:00", [SWEEP]: null, "Trocar a lâmpada": null });
    assert.deepEqual([p.toasts, p._sheet, p._sel], [["2 tarefas alteradas"], null, null]);
  });

  it("Outra data abre o mês e mostra o dia escolhido; Outro horário abre a caixa das horas, e Dia todo a limpa", async () => {
    const p = changing();
    pick(p, "prazo", "Outra data", "Próximo mês", "15");
    assert.deepEqual([on(p, "prazo"), p._form.cal], [["15 out"], null]);
    pick(p, "horario", "08:00");
    let opened = null;
    const box = {};
    p.renderRoot.querySelector = (selector) => (selector === "#rv-bulk-time" ? box : null);
    window.__selectSheet = { open: (el) => (opened = el.value) };
    pick(p, "horario", "Outro horário");
    assert.equal(opened, "08:00", "a caixa abre na hora marcada");
    delete window.__selectSheet;
    fire(p.window, "Horário", "change", { target: { value: "19:30" } });
    assert.deepEqual(on(p, "horario"), ["19:30"]);
    pick(p, "horario", "Dia todo");
    await apply(p);
    assert.equal(dues(p)[WASH], "2026-10-15");
  });

  it("Sem prazo tira o de todas; a da lista que não tem prazo fica de fora, e o aviso diz", async () => {
    const lists = { [HOME]: { nome: "Casa", itens: [{ summary: WATER, due: "2026-09-20" }] }, [GARDEN]: { nome: "Jardim", faz: PLAIN, itens: [{ summary: SWEEP }] } };
    const p = openHouse({ lists });
    p._query = "a";
    click(p._renderSearch(), "Selecionar");
    click(p._renderSearch(), "Todos");
    click(p._renderSearch(), "Alterar");
    pick(p, "prazo", "Sem prazo");
    assert.deepEqual(on(p, "prazo"), ["Sem prazo"]);
    await apply(p);
    assert.deepEqual([dues(p), p.toasts, p._bsel], [{ [WATER]: null }, ["1 de 2 tarefas alteradas: o resto não aceita a mudança"], null]);
  });
});

describe("Alterar o lugar", () => {
  it("um cômodo, vários, todos ou nenhum", async () => {
    const p = changing([WASH], { place: ROOMS_ONLY });
    pick(p, "comodo", "Sala", "Cozinha");
    assert.deepEqual(on(p, "comodo"), ["Todos", "Sala", "Cozinha"], "os dois são a casa toda");
    pick(p, "comodo", "Sala");
    assert.deepEqual(on(p, "comodo"), ["Cozinha"], "tocar de novo tira");
    pick(p, "comodo", "Todos");
    await apply(p);
    assert.deepEqual(p.saved.rooms[HOME], { "lavar o carro": ["sala", "cozinha"] });
    click(p._renderList(HOME), "Selecionar");
    click(p._renderList(HOME), WASH);
    click(p._renderList(HOME), "Alterar");
    pick(p, "comodo", "Todos", "Todos");
    assert.deepEqual(on(p, "comodo"), ["Nenhum"]);
    pick(p, "comodo", "Sala", "Nenhum");
    await apply(p);
    assert.deepEqual(p.saved.rooms[HOME], {});
  });

  it("com os Bens, primeiro Onde; o equipamento prende o cômodo dele", async () => {
    const p = changing([WATER, WASH], { place: PLACE });
    assert.deepEqual([on(p, "onde"), field(p.window, "comodo"), field(p.window, "equipamento")], [["Manter"], null, null]);
    pick(p, "onde", "Casa", "Casa");
    assert.match(text(field(p.window, "equipamento")), /^Equipamento Manter Nenhum Escolha o cômodo ou busque entre 2 equipamentos\.$/);
    pick(p, "comodo", "Cozinha");
    assert.match(text(field(p.window, "equipamento")), /Fogão$/);
    fire(field(p.window, "equipamento"), "Procurar em Cozinha", "input", { target: { value: "tele" } });
    pick(p, "equipamento", "Televisão Sala");
    assert.match(text(field(p.window, "comodo")), /Vem do equipamento\.$/);
    assert.deepEqual([on(p, "comodo"), isOff(p.window, "Cozinha")], [["Sala"], true]);
    pick(p, "equipamento", "Outro equipamento");
    fire(field(p.window, "equipamento"), "Procurar em Sala", "input", { target: { value: "fog" } });
    pick(p, "equipamento", "Fogão Cozinha");
    assert.match(text(field(p.window, "comodo")), /Vem dos equipamentos\.$/);
    pick(p, "equipamento", "Tirar Televisão");
    await apply(p);
    const kept = { "regar a horta": ["fogao"], "lavar o carro": ["fogao"] };
    assert.deepEqual([p.saved.equips[HOME], p.saved.rooms[HOME]], [kept, { "regar a horta": ["cozinha"], "lavar o carro": ["cozinha"] }]);
  });

  it("um bem; Nenhum tira o lugar e o equipamento; e o cômodo não troca o que vem do equipamento da tarefa", async () => {
    const again = (p, name) => (click(p._renderList(HOME), "Selecionar"), click(p._renderList(HOME), name), click(p._renderList(HOME), "Alterar"));
    const p = changing([WASH], { place: PLACE });
    pick(p, "onde", "Bens");
    assert.equal(text(field(p.window, "equipamento")), "Equipamento Nenhum Carro", "só os bens");
    pick(p, "equipamento", "Carro");
    await apply(p);
    assert.deepEqual([p.saved.equips[HOME], p.saved.rooms[HOME]], [{ "lavar o carro": ["carro"] }, { "lavar o carro": ["bens"] }]);
    again(p, WASH);
    pick(p, "onde", "Casa");
    pick(p, "comodo", "Sala");
    await apply(p);
    assert.deepEqual([p.saved.rooms[HOME], p.toasts.at(-1)], [{ "lavar o carro": ["bens"] }, "0 de 1 tarefa alterada: o resto não aceita a mudança"]);
    again(p, WASH);
    pick(p, "onde", "Nenhum");
    await apply(p);
    assert.deepEqual([p.saved.equips[HOME], p.saved.rooms[HOME]], [{}, {}]);
    // de volta para Manter, nada a aplicar
    again(p, WASH);
    pick(p, "onde", "Nenhum", "Manter");
    assert.equal(isOff(p.window, "Aplicar"), true);
    pick(p, "onde", "Casa");
    pick(p, "equipamento", "Nenhum");
    assert.deepEqual(on(p, "equipamento"), ["Nenhum"]);
    pick(p, "equipamento", "Manter");
    assert.equal(isOff(p.window, "Aplicar"), true);
  });

  it("com muitos equipamentos no cômodo, o Ver mais mostra os outros", () => {
    const itens = Array.from({ length: 12 }, (_, i) => ({ id: `l${i}`, nome: `Luminária ${String(i + 1).padStart(2, "0")}`, comodo: "sala" }));
    const p = changing([WASH], { place: { ...ROOMS_ONLY, equips_on: true, itens } });
    pick(p, "comodo", "Sala");
    const shown = () => labels(field(p.window, "equipamento")).filter((label) => label.startsWith("Luminária")).length;
    assert.equal(shown(), 10);
    pick(p, "equipamento", "Ver mais (2)");
    assert.equal(shown(), 12);
  });
});

describe("Alterar quem faz, a lista e os pontos", () => {
  it("um serviço de fora, com o nome; Nós mesmos tira", async () => {
    const p = changing();
    pick(p, "quem-faz", "Serviço externo");
    const writes = (value) => fire(p.window, "Quem vai fazer", "input", { target: { value } });
    writes("  Jardineiro   da rua ");
    assert.equal(p._form.ext, "Jardineiro da rua");
    writes(" ");
    pick(p, "quem-faz", "Serviço externo");
    await apply(p);
    assert.deepEqual(p.saved.ext[HOME], { "regar a horta": true, "lavar o carro": true });
    click(p._renderList(HOME), "Selecionar");
    click(p._renderList(HOME), WATER);
    click(p._renderList(HOME), "Alterar");
    pick(p, "quem-faz", "Nós mesmos");
    await apply(p);
    assert.deepEqual(p.saved.ext[HOME], { "lavar o carro": true });
  });

  it("para outra lista, já com o prazo e os pontos novos", async () => {
    const p = changing([WATER, WASH], { points: { [HOME]: { "lavar o carro": 5 } } });
    pick(p, "lista", "Jardim");
    pick(p, "prazo", "Sábado");
    pick(p, "pontos", "+20");
    await apply(p);
    assert.deepEqual([p.tasks(HOME), dues(p, GARDEN)], [[SWEEP, "Trocar a lâmpada"], { "Podar a roseira": null, [WATER]: "2026-09-26", [WASH]: "2026-09-26" }]);
    assert.deepEqual([p.saved.points, p.toasts], [{ [HOME]: {}, [GARDEN]: { "regar a horta": 20, "lavar o carro": 20 } }, ["2 tarefas alteradas"]]);
  });

  it("os pontos prontos, outro número (de 0 a 1000, só com algarismos) ou nenhum", async () => {
    const p = changing([WATER, WASH], { points: { [HOME]: { "lavar o carro": 5 } } });
    pick(p, "pontos", "Outro");
    assert.deepEqual([on(p, "pontos"), p._form.pts], [["Outro"], 15]);
    const writes = (value) => {
      const target = { value };
      fire(p.window, "Pontos", "input", { target });
      return [target.value, p._form.pts];
    };
    assert.deepEqual([writes("4x0"), writes("5000"), writes("")], [["40", 40], ["5000", 1000], ["", 0]]);
    writes("35");
    await apply(p);
    assert.deepEqual(p.saved.points[HOME], { "regar a horta": 35, "lavar o carro": 35 });
    click(p._renderList(HOME), "Selecionar");
    click(p._renderList(HOME), "Todos");
    click(p._renderList(HOME), "Alterar");
    pick(p, "pontos", "Sem pontos");
    await apply(p);
    assert.deepEqual(p.saved.points[HOME], {});
  });
});

describe("Alterar sem dar certo", () => {
  it("sem conexão no meio: a janela fica com a escolha e diz quantas foram; o outro Aplicar completa", async () => {
    const p = changing();
    pick(p, "prazo", "Amanhã");
    p.recusa = noNetwork("update_item", 2);
    await apply(p);
    assert.ok(text(p.window).includes(`1 de 2 tarefas alteradas. ${NO_CONNECTION}`), text(p.window));
    assert.deepEqual([p._sheet, on(p, "prazo"), dues(p)[WATER], dues(p)[WASH], p.toasts], ["bulk", ["Amanhã"], "2026-09-24", null, []]);
    p.recusa = null;
    await apply(p);
    assert.deepEqual([p._sheet, dues(p)[WASH], p.toasts], [null, "2026-09-24", ["2 tarefas alteradas"]]);
  });

  it("o servidor recusa: a janela fica com a escolha e diz o motivo; o outro Aplicar completa", async () => {
    const p = changing();
    pick(p, "prazo", "Amanhã");
    p.recusa = refusal("update_item", "Esta lista está ocupada.");
    await apply(p);
    assert.deepEqual([dues(p)[WATER], dues(p)[WASH], p._sheet, on(p, "prazo"), p.toasts], ["2026-09-20", null, "bulk", ["Amanhã"], []]);
    assert.ok(text(p.window).includes("Esta lista está ocupada."), text(p.window));
    p.recusa = null;
    await apply(p);
    assert.deepEqual([dues(p)[WATER], dues(p)[WASH], p._sheet], ["2026-09-24", "2026-09-24", null]);
  });
});
