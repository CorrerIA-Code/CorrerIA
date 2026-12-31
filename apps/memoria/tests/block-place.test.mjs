// De quem é o bloco e onde ele fica, na janela do bloco (frontend/src/screens/edit-block.js): as pessoas da casa, o Só eu vejo, o Onde, os cômodos e
// os equipamentos do InventarIA, com a busca do shared/equip-picker.js, e o Gemini Notebook. Uma casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { click, controls, fire, labels, render, text } from "./_lit.mjs";
import { openNotebook, settle, stopClock } from "./_notebook.mjs";

stopClock();
const ROOMS = [{ id: "coz", nome: "Cozinha", cor: "verde" }, { id: "sala", nome: "Sala" }, { id: "bens", nome: "Bens", tipo: "bens" }];
const ITEMS = [
  { id: "coz-001", nome: "Geladeira", zona: "Bancada", comodo: "coz" },
  { id: "coz-002", nome: "Fogão", comodo: "coz" },
  { id: "sal-001", nome: "Televisão", comodo: "sala" },
  { id: "bem-001", nome: "Carro", comodo: "bens" },
  { id: "bem-002", nome: "Moto", comodo: "bens" },
];
const many = Array.from({ length: 12 }, (_, i) => ({ id: `gar-${i}`, nome: `Caixa ${String(i + 1).padStart(2, "0")}`, comodo: "sala" }));

/** A janela do bloco aberta, com o InventarIA lido. */
async function dialog({ block = {}, app = { rooms_on: true, equips_on: true, owners_off: true }, rooms = ROOMS, items = ITEMS } = {}) {
  const c = await openNotebook({ blocks: [{ id: "treino", name: "Treino", ...block }], app });
  c._rooms = { encontrado: true, comodos: rooms, itens: items };
  c._openBlockSheet(c._block("treino"));
  return c;
}
const taps = (c, ...names) => names.forEach((name) => click(c.dialog, name));
const search = (c, value) => fire(c.dialog, "Procurar equipamento", "input", { target: { value } });
const pressed = (c, name) => /aria-(pressed|checked)="true"/.test(controls(c.dialog).find((x) => x.text === name).attrs);
const saves = async (c) => {
  await click(c.dialog, "Salvar");
  await settle();
  return c.server.sent.at(-1)[1];
};

describe("o cômodo e o equipamento", () => {
  it("sem as opções ligadas, a janela não fala deles, e o que o bloco tinha fica guardado", async () => {
    const c = await dialog({ block: { rooms: ["coz"] }, app: {} });
    assert.doesNotMatch(text(c.dialog), /Onde|Cômodo|Equipamento/);
    taps(c, "Liso");
    assert.deepEqual(await saves(c), { paper: "liso", id: "treino" });
    assert.deepEqual(c.server.store.block("treino").rooms, ["coz"]);
  });

  it("Casa mostra os cômodos dela, cada um na cor dele; Todos marca e desmarca; escolher Bens troca pelo carro", async () => {
    const c = await dialog();
    assert.ok(pressed(c, "Nenhum"));
    assert.doesNotMatch(text(c.dialog), /Cozinha/);
    taps(c, "Casa", "Cozinha");
    assert.deepEqual([c._form.rooms, pressed(c, "Cozinha"), pressed(c, "Todos")], [["coz"], true, false]);
    assert.ok(!labels(c.dialog).includes("Carro"));
    taps(c, "Todos");
    assert.match(text(c.dialog), /Cômodos/);
    taps(c, "Todos", "Sala", "Sala");
    assert.deepEqual(c._form.rooms, []);
    taps(c, "Bens");
    assert.match(text(c.dialog), /Bem .*Carro/);
    taps(c, "Bens", "Carro", "Outro bem", "Moto");
    assert.match(text(c.dialog), /Bens Carro Bens .*Moto Bens/);
    assert.deepEqual(await saves(c), { rooms: ["bens"], equips: ["bem-001", "bem-002"], id: "treino" });
  });

  it("sem a área Bens, os cômodos vêm direto, e o Nenhum limpa", async () => {
    const c = await dialog({ rooms: ROOMS.slice(0, 1), block: { rooms: ["coz"] } });
    assert.doesNotMatch(text(c.dialog), /Onde|Todos os/);
    assert.ok(pressed(c, "Cozinha"));
    taps(c, "Nenhum");
    assert.deepEqual(await saves(c), { rooms: [], id: "treino" });
  });

  it("o equipamento: os do cômodo primeiro, a busca acha os outros, o × tira", async () => {
    const c = await dialog({ rooms: ROOMS.slice(0, 2) });
    assert.match(text(c.dialog), /Escolha o cômodo ou busque entre 5 equipamentos\./);
    taps(c, "Cozinha");
    assert.ok(labels(c.dialog).includes("Geladeira Bancada") && !labels(c.dialog).includes("Televisão"));
    taps(c, "Geladeira Bancada");
    assert.match(text(c.dialog), /Geladeira Bancada · Cozinha/);
    taps(c, "Outro equipamento");
    fire(c.dialog, "Procurar em Cozinha", "input", { target: { value: "tele" } });
    assert.match(text(c.dialog), /Em outros cômodos Televisão Sala/);
    taps(c, "Televisão Sala");
    assert.match(text(c.dialog), /Equipamentos/);
    taps(c, "Tirar Geladeira", "Outro equipamento");
    fire(c.dialog, "Procurar em Cozinha", "input", { target: { value: "bancada" } });
    assert.ok(labels(c.dialog).includes("Geladeira Bancada"), "pelo lugar em que ele fica também");
    assert.deepEqual(await saves(c), { rooms: ["coz"], equips: ["sal-001"], id: "treino" });
  });

  it("um cômodo sem nenhum equipamento diz para buscar nos outros", async () => {
    const c = await dialog({ rooms: ROOMS.slice(0, 2), items: ITEMS.slice(0, 1) });
    assert.match(text(c.dialog), /entre 1 equipamento\./);
    taps(c, "Sala");
    assert.match(text(c.dialog), /Nenhum equipamento em Sala\. Busque nos outros cômodos\./);
  });

  it("só com o Usar equipamentos, a busca é na casa toda, sem dizer o cômodo; dez de cada vez, com o Ver mais", async () => {
    const c = await dialog({ app: { equips_on: true, owners_off: true }, rooms: ROOMS.slice(0, 2), items: [...ITEMS.slice(0, 3), ...many] });
    assert.match(text(c.dialog), /Busque entre 15 equipamentos\./);
    search(c, "caixa");
    assert.equal(labels(c.dialog).filter((x) => /^Caixa/.test(x)).length, 10);
    taps(c, "Ver mais (2)");
    assert.equal(labels(c.dialog).filter((x) => /^Caixa/.test(x)).length, 12);
    search(c, "piscina");
    assert.match(text(c.dialog), /Nada com esse nome\. Tente outra palavra\./);
    assert.ok(!labels(c.dialog).includes("Ver mais (2)"));
    search(c, "fogao");
    taps(c, "Fogão");
    assert.match(text(c.dialog), /Fogão Outro equipamento/);
    assert.deepEqual(await saves(c), { equips: ["coz-002"], id: "treino" });
  });
});

describe("de quem é o bloco", () => {
  it("Todos ou uma pessoa, cada uma na cor dela; quem não é mais da casa continua na escolha", async () => {
    const c = await openNotebook({ blocks: [{ id: "treino", name: "Treino", owner: "Carla" }] });
    c._pessoas = [{ nome: "Beto", cor: "azul" }];
    c._openBlockSheet(c._block("treino"));
    const names = controls(c.dialog).filter((x) => /role="radio"/.test(x.attrs)).map((x) => x.text);
    assert.deepEqual(names.slice(0, 4), ["Todos", "Ana", "Beto", "Carla"]);
    assert.ok(pressed(c, "Carla"));
    taps(c, "Todos");
    assert.deepEqual(await saves(c), { owner: "", id: "treino" });
  });

  it("sem as pessoas do Home Assistant, o nome é escrito", async () => {
    const c = await dialog({ app: {} });
    c._people = [];
    fire(c.dialog, "De quem é", "input", { target: { value: " Beto " } });
    assert.deepEqual(await saves(c), { owner: "Beto", id: "treino" });
  });

  it("o Só eu vejo escolhe quem está usando; escolher outra pessoa o desliga", async () => {
    const c = await dialog({ app: {} });
    fire(c.dialog, "Só eu vejo", "change", { target: { checked: true } });
    assert.deepEqual([c._form.so, c._form.owner], [true, "Ana"]);
    taps(c, "Ana");
    assert.equal(c._form.so, true);
    taps(c, "Beto");
    assert.deepEqual([c._form.so, c._form.owner], [false, "Beto"]);
    fire(c.dialog, "Só eu vejo", "change", { target: { checked: true } });
    fire(c.dialog, "Só eu vejo", "change", { target: { checked: false } });
    assert.deepEqual([c._form.so, c._form.owner], [false, "Ana"], "a pessoa fica");
    fire(c.dialog, "Só eu vejo", "change", { target: { checked: true } });
    assert.deepEqual(await saves(c), { owner: "Ana", so: true, id: "treino" });
    assert.ok(c.server.store.block("treino").so);
    c._openBlockSheet(c._block("treino"));
    c._user.login = false;
    assert.ok(!labels(c.dialog, "change").includes("Só eu vejo"), "sem o login, ninguém saberia de quem é");
  });

  it("com o Controle por pessoa desligado, só aparece no bloco que já é Só eu vejo, para desligar", async () => {
    const c = await dialog({ app: { owners_off: true } });
    assert.doesNotMatch(text(c.dialog), /De quem é/);
    c._setForm({ so: true });
    assert.match(text(c.dialog), /De quem é Só eu vejo/);
  });
});

describe("a opção Gemini Notebook", () => {
  const withNotebook = async (block) => {
    const c = await openNotebook({ blocks: [{ id: "treino", name: "Treino", ...block }], app: {} });
    c._data.app = { correria: true };
    c._notebook = { conectado: true, blocos: { treino: { estado: "fila", texto: "Na fila" } } };
    c.api.notebookMandar = async (id) => ({ conectado: true, blocos: { [id]: { estado: "ok", texto: "Mandado hoje" } } });
    c._openBlockSheet(c._block("treino"));
    return c;
  };

  it("ligada, o bloco vai ao salvar, e a janela diz como está; sem o CorrerIA ligado ao Google, ela não aparece", async () => {
    const c = await withNotebook();
    assert.doesNotMatch(text(c.dialog), /Na fila/);
    fire(c.dialog, "Gemini Notebook", "change", { target: { checked: true } });
    assert.match(text(c.dialog), /Na fila/);
    fire(c.dialog, "Mandar de novo quando mudar", "change", { target: { checked: true } });
    assert.deepEqual(await saves(c), { nb: true, nb_auto: true, id: "treino" });
    assert.equal(c.toasts.at(-1), "Na fila do CorrerIA para o Gemini Notebook");
    c._openBlockSheet(c._block("treino"));
    assert.match(text(c.dialog), /Mandado hoje/);
    assert.match(render(c.dialog).html, /nb-status ok/);
    c._notebook = { conectado: true, blocos: { treino: { estado: "erro", texto: "Não foi" } } };
    assert.match(render(c.dialog).html, /nb-status bad[^]*Não foi/);
    c._notebook = null;
    assert.ok(!labels(c.dialog, "change").includes("Gemini Notebook"));
  });

  it("desligada, sai também o mandar de novo; o que não deu para mandar, diz", async () => {
    const c = await withNotebook({ nb: true, nb_auto: true });
    fire(c.dialog, "Gemini Notebook", "change", { target: { checked: false } });
    assert.ok(!labels(c.dialog, "change").includes("Mandar de novo quando mudar"));
    assert.deepEqual(await saves(c), { nb: false, id: "treino" });
    assert.equal(c.server.store.block("treino").nb_auto, undefined);
    c.api.notebookMandar = () => Promise.reject(new Error("o CorrerIA não respondeu"));
    await c._nbSend("treino");
    assert.equal(c.toasts.at(-1), "Não consegui mandar: o CorrerIA não respondeu");
  });
});
