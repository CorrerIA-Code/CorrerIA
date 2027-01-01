// ResolvIA 2.169.0: a cor de cada cômodo, a do InventarIA, e de cada pessoa e pet, a da CronologIA, igual em
// todos os apps: o pontinho na cor, marcado o fundo tingido e a borda, a etiqueta como a da lista; o resto da
// tela na cor do app. O tests/e2e/rv_colors.py confere na tela.
import "./_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "./_source.mjs";
import { render, click, labels, fakeHass, hostOf } from "./_lit.mjs";
import { RoomsMixin } from "../frontend/src/screens/rooms.js";
import { PointsMixin } from "../frontend/src/screens/points.js";
import { colorById, colorVars, PALETTE } from "../frontend/src/helpers/util.js";
import { PEOPLE_COLORS, peopleOfCronologia, personByName, colorOfPerson } from "../rootfs/app/shared/people-colors.js";

const color = (id, dark = false) => colorVars(colorById(id), dark);
const SVG = String.raw`<svg[^>]*><[^>]+/>(?:(?!</svg>).)*<\/svg>`; // um ícone, como o render dos testes o escreve
const Panel = hostOf(RoomsMixin, PointsMixin);
const panel = ({ dark = false, pessoas: peopleList = [{ nome: "Ana Souza", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }] } = {}) => {
  const p = new Panel(fakeHass());
  p.hass.resolvia = {};
  p._dark = dark;
  p._rooms = {
    on: true,
    equips_on: false,
    encontrado: true,
    comodos: [
      { id: "cozinha", nome: "Cozinha", cor: "laranja" },
      { id: "quarto", nome: "Quarto" }, // um InventarIA antigo: sem cor
      { id: "escritorio", nome: "Escritório", cor: "azul" },
    ],
    itens: [],
    map: { "todo.casa": { "lavar a louca": "cozinha", "arrumar a cama": "quarto", "tirar o po": ["cozinha", "quarto", "escritorio"] } },
    emap: {},
  };
  p._pts = { on: false, points: {}, placar: { ativo: false, participantes: [], pessoas: peopleList }, espelho: {} };
  return p;
};
const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");
const css = readFileSync(new URL("../frontend/src/styles/styles.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");

describe("2.169.0: a cor dos cômodos", () => {
  it("a cor do cômodo vem do InventarIA; sem ela, nada (neutro)", () => {
    const p = panel();
    assert.equal(p._roomColor("cozinha"), color("laranja"));
    assert.equal(panel({ dark: true })._roomColor("cozinha"), color("laranja", true), "no escuro, a tinta clara");
    assert.equal(p._roomColor("quarto"), "");
    assert.equal(p._roomColor("porao"), "");
    assert.equal(p._roomColor(null), "");
    p._rooms = null;
    assert.equal(p._roomColor("cozinha"), "", "sem o InventarIA lido");
  });

  it("a etiqueta do cômodo na tarefa: na cor dele, como a da lista ao lado; sem cor e com vários, neutra", () => {
    const p = panel();
    const tag = (s) => render(p._renderRoomTag("todo.casa", { summary: s })).html;
    assert.match(tag("Lavar a louca"), new RegExp(`^<span class="tag room color" style="${RegExp.escape(color("laranja"))}">${SVG}Cozinha</span>$`));
    assert.match(tag("Arrumar a cama"), new RegExp(`^<span class="tag room " style="">${SVG}Quarto</span>$`));
    assert.match(tag("Tirar o po"), new RegExp(`^<span class="tag room" title="[^"]*">${SVG}Todos os cômodos</span>$`), "a casa toda: uma etiqueta neutra");
    assert.equal(tag("Outra"), "");
  });

  it("o Cômodo do item: o botão com cor tem o pontinho e, marcado, o fundo tingido (pick list); o sem cor, a porta", () => {
    const p = panel();
    p._form = { room: "cozinha", rooms: ["cozinha"], equips: [] };
    const f = p._renderRoomField(p._form);
    assert.deepEqual(labels(f), ["Nenhum", "Todos", "Cozinha", "Quarto", "Escritório"]);
    const h = render(f).html;
    assert.ok(h.includes(`<button class="pick room list on" style="${color("laranja")}" aria-pressed="true"`), h);
    assert.match(h, /<span class="dot"><\/span><span>Cozinha<\/span>/);
    assert.ok(h.includes(`<button class="pick room list " style="${color("azul")}" aria-pressed="false"`), "Escritório: a cor, desmarcado");
    assert.match(h, new RegExp(`<button class="pick room  " style="" aria-pressed="false" +data-on-click="\\d+">${SVG}<span>Quarto</span>`), "Quarto, sem cor: neutro, com a porta");
    click(f, "Quarto");
    assert.deepEqual(p._form.rooms, ["cozinha", "quarto"]);
  });

  it("Alterar N itens, os grupos de Agrupar por › Cômodo e Fotos e mensagens usam a mesma cor", () => {
    assert.ok(src.includes("${this._houseRooms().map((c) => this._roomPick(c, (f.setRooms || locked) && rooms.includes(c.id), locked, () => toggleRoom(c.id)))}"), "Alterar N itens › Cômodo");
    assert.equal(src.split("icon: this._roomIc(id), tile: this._roomColor(id), rows: by.get(id)").length - 1, 2, "os grupos da lista e de Tarefas");
    assert.equal(src.split('<span class="tile" style=${g.tile || ""}>${icon(g.icon)}</span>').length - 1, 2, "o ícone do grupo com a cor dele");
    assert.ok(src.includes('<label class="imp-dest imp-room ${it.room ? "" : "none"}" style=${this._roomColor(it.room)}>'), "Fotos e mensagens: o cômodo de cada item");
    assert.ok(src.includes('${icon(this._roomIc(it.room))}<span class="dname">'), "2.177.0 (RE-T30): com o ícone do lugar, como na etiqueta do item");
    assert.match(css, /\.tag\.room\.color \{\n {4}border-color: transparent;\n {4}background: var\(--cs\);\n {4}color: var\(--ci\);\n {2}\}/);
    assert.match(css, /\.panel\.search-list > \.grp-h \.tile\[style\*="--cs"\] \{\n {4}background: var\(--cs\);\n {4}color: var\(--ci\);/);
  });
});

describe("2.169.0: a cor das pessoas e pets (a da CronologIA)", () => {
  it("pelo nome inteiro ou pelo primeiro, de uma pessoa só; sem a CronologIA, neutro", () => {
    const p = panel();
    assert.equal(p._personColor("Ana Souza"), color("rosa"));
    assert.equal(p._personColor("ana"), color("rosa"), "o primeiro nome");
    assert.equal(p._personColor("REX"), color("ouro"), "o pet");
    assert.equal(p._personColor("Beto"), "");
    p._pts = { on: false, placar: null };
    assert.equal(p._personColor("Ana Souza"), "", "sem a CronologIA");
    p._pts = null;
    assert.equal(p._personColor("Ana Souza"), "");
  });

  it("Quem fez?: o avatar de cada um na cor dele", () => {
    const p = panel();
    p._form = { title: "Lavar a louça", points: 5, participantes: ["Ana Souza", "Beto"], run: () => {} };
    const h = render(p._renderWhoSheet()).html;
    assert.ok(h.includes(`<button class="who-btn" style="${color("rosa")}"`), h);
    assert.match(h, /<button class="who-btn" style="" data-on-click="\d+"><span class="who-av">B<\/span><b>Beto<\/b>/);
    assert.match(css, /\.who-btn\[style\*="--cs"\] \.who-av \{\n {4}background: var\(--cs\);\n {4}color: var\(--ci\);/);
  });

  it("De quem é (Personalizar e Tarefas › Filtros), Quem recebe e Agrupar por › De quem é", () => {
    const pick = 'class="pick ${color ? "list" : ""} ${on ? "on" : ""}" style=${color} role="radio" aria-checked=${on ? "true" : "false"}';
    assert.equal(src.split(pick).length - 1, 3, "os dois De quem é e, no mesmo desenho, a Lista do Relatório (2.182.1)");
    assert.equal(src.split('const color = n ? this._personColor(n) : "";').length - 1, 2, "Todos fica neutro");
    assert.equal(src.split('color ? html`<span class="dot"></span>` : icon(n ? "user-round" : "users")').length - 1, 2, "o pontinho no lugar do ícone");
    assert.ok(src.includes('class="dw ${isOn(p) ? "on" : ""} ${p.phone ? "" : "off"} ${this._personColor(p.name) ? "color" : ""}" style=${this._personColor(p.name)}'), "Quem recebe");
    assert.ok(src.includes('whoseGroups(results, (l, i) => this._whose(l, i)).map((g) => (g.id === "quem:" ? g : { ...g, tile: this._personColor(g.name) }))'), "o grupo de cada pessoa; De todos neutro");
    assert.match(css, /\.due-who \.dw\.color\.on \{\n {4}border-color: var\(--c\);\n {4}background: var\(--cs\);/);
  });
});

describe("2.169.0: shared/people-colors.js (igual na CronologIA e no MemorIA)", () => {
  it("a lista limpa do integracao.json da CronologIA e a cor pelo nome", () => {
    assert.deepEqual(PEOPLE_COLORS, PALETTE.map((c) => c.id), "a paleta da tela");
    const j = { pessoas: [{ nome: " Ana ", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }, { nome: "ana", cor: "azul" }, { nome: "Zé", cor: "roxo" }, { nome: "", cor: "rosa" }, null, { nome: 3, cor: "rosa" }, { nome: "Beto", pet: "sim", cor: "menta" }] };
    assert.deepEqual(peopleOfCronologia(j), [{ nome: "Ana", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }, { nome: "Beto", pet: false, cor: "menta" }]);
    assert.deepEqual(peopleOfCronologia({}), []);
    assert.deepEqual(peopleOfCronologia(null), []);
    assert.equal(peopleOfCronologia({ pessoas: Array.from({ length: 90 }, (_, i) => ({ nome: `P${i}`, cor: "rosa" })) }).length, 80, "até 80");
    const long = (n) => peopleOfCronologia({ pessoas: [{ nome: "x".repeat(n), cor: "rosa" }] })[0].nome.length;
    assert.deepEqual([long(60), long(300)], [60, 200], "o nome inteiro, até o tamanho que o CronologIA aceita");
    const itemList = peopleOfCronologia(j);
    assert.equal(colorOfPerson(itemList, "ANA"), "rosa");
    assert.equal(colorOfPerson(itemList, "Zé"), "", "sem achar: neutro");
    assert.equal(colorOfPerson([{ nome: "Lia", cor: "nada" }], "Lia"), "", "uma cor fora da paleta: neutro");
  });

  it("acha a pessoa pelo nome inteiro sem acento; senão pelo primeiro nome, se for um só", () => {
    const itemList = [{ nome: "Ana Souza", cor: "azul" }, { nome: "Beto", cor: "verde" }, { nome: "Beto Lima", cor: "rosa" }, { name: "Rex", cor: "ouro" }];
    assert.equal(personByName(itemList, "Ána SOUZA").cor, "azul");
    assert.equal(personByName(itemList, "ana").cor, "azul");
    assert.equal(personByName(itemList, "Beto").cor, "verde", "o nome inteiro vem antes");
    assert.equal(personByName(itemList, "Beto Silva"), null, "dois Betos: neutro");
    assert.equal(personByName(itemList, " rex ").cor, "ouro");
    assert.equal(personByName(itemList, ""), null);
    assert.equal(personByName(null, "Ana"), null);
    assert.equal(personByName([null, { nome: "Ana" }], "Ana").nome, "Ana");
  });
});
