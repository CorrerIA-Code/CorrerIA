// Helpers/colors.js, a cor de cada pessoa e pet, no índice (Home.peopleInfo) e no `pessoas` do share/cronologia/integracao.json (Home.peopleWithColor);
// a paleta igual à da tela e à do store.
import { makeLog, tmpDir } from "./helpers.mjs";
import { describe, it, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { COLORS, CAL_AUTO, PERSON_AUTO, calendarOrder, calendarsWithColor, peopleColors, leastUsedColor, personByName } from "../rootfs/app/helpers/colors.js";
import { COLORS as PALETTE_VALUE, Store } from "../rootfs/app/data/store.js";
import { Home } from "../rootfs/app/services/home.js";
import { PEOPLE_COLORS, personWritten, peopleOfCronologia, colorOfPerson } from "../rootfs/app/shared/people-colors.js";
import { PALETTE, autoColor } from "../frontend/src/helpers/util.js";
import { platform } from "../rootfs/app/helpers/calendar-services.js";

const dirs = [];
after(() => dirs.forEach((d) => fs.rmSync(d, { recursive: true, force: true })));

describe("1.213.0: helpers/colors.js", () => {
  it("a paleta é a mesma da tela e do store; as automáticas são dela", () => {
    assert.deepEqual(COLORS, PALETTE.map((c) => c.id));
    assert.deepEqual(COLORS, PALETTE_VALUE);
    assert.deepEqual([...CAL_AUTO].sort(), [...COLORS].sort());
    assert.ok(PERSON_AUTO.every((c) => COLORS.includes(c)));
    assert.deepEqual(CAL_AUTO.map((_, i) => autoColor(i).id), CAL_AUTO, "a tela usa a mesma ordem para os calendários sem cor");
  });

  it("o grupo de cada integração: o nome conhecido; senão o id com a primeira maiúscula; sem nada, Outros", () => {
    assert.equal(platform("google"), "Google Agenda");
    assert.equal(platform("meu_calendario"), "Meu calendario");
    assert.equal(platform(null), "Outros");
    assert.equal(platform(""), "Outros");
    assert.deepEqual(calendarOrder([{ grupo: "B", orig: "a" }, { grupo: "A", orig: "z" }, { grupo: "A", orig: "b" }]).map((r) => r.orig), ["b", "z", "a"]);
  });

  it("os calendários na ordem de Mais › Calendários, com a cor escolhida ou a automática pela posição", () => {
    const states = new Map([
      ["calendar.trabalho", { attributes: { friendly_name: "Trabalho" } }],
      ["calendar.ana", { attributes: { friendly_name: "Pessoal (Ana)" } }],
      ["calendar.casa", { attributes: {} }],
    ]);
    const ents = { "calendar.trabalho": { platform: "google" }, "calendar.ana": { platform: "google" }, "calendar.casa": { platform: "local_calendar" } };
    const prefs = { "calendar.trabalho": { color: "rosa", hidden: true }, "calendar.ana": { name: "Agenda da Ana", color: "nada" } };
    assert.deepEqual(calendarsWithColor(states, ents, prefs), [
      { id: "calendar.casa", name: "calendar.casa", cor: "turquesa", hidden: false },
      { id: "calendar.ana", name: "Agenda da Ana", cor: "lilas", hidden: false },
      { id: "calendar.trabalho", name: "Trabalho", cor: "rosa", hidden: true },
    ]);
    assert.deepEqual(calendarsWithColor({ "calendar.x": null }, null, null), [{ id: "calendar.x", name: "calendar.x", cor: "turquesa", hidden: false }], "um objeto, sem registro nem preferências");
    assert.deepEqual(calendarsWithColor(null), []);
    assert.deepEqual(calendarsWithColor(new Map([["calendar.y", {}]])).map((c) => c.cor), ["turquesa"], "sem o registro: todos em Outros");
  });

  it("a cor de cada um: a escolhida; sem ela, a do calendário; sem calendário, a livre, quem joga o placar primeiro", () => {
    const cals = [
      { id: "calendar.ana", name: "Agenda da Ana", cor: "azul" },
      { id: "calendar.rex", name: "Rex", cor: "ouro" },
      { id: "calendar.casa", name: "Casa", cor: "turquesa" },
    ];
    const people = { Beto: { cor: "verde" }, Rex: { pet: true }, Caio: { cal: "calendar.casa" }, Duda: { cal: false }, Fábio: { cor: "nada" } };
    const m = peopleColors({ nomes: ["Ana", "Beto", "Caio", "Duda", "Rex", "Eva", "Fabio"], people, cals, primeiro: ["Eva", "eva", ""] });
    assert.deepEqual(Object.fromEntries(m), { beto: "verde", ana: "azul", caio: "turquesa", eva: "rosa", duda: "laranja", rex: "lilas", fabio: "ouro" }, "o ouro do calendário Rex não conta: o Rex é pet");
    assert.equal(m.size, 7, "Eva uma vez só");
    assert.deepEqual(Object.fromEntries(peopleColors()), {}, "sem ninguém");
  });

  it("com as 12 cores tomadas, a seguinte volta ao começo da ordem", () => {
    const names = Array.from({ length: 14 }, (_, i) => `Pessoa ${String(i).padStart(2, "0")}`);
    const m = peopleColors({ nomes: names });
    assert.equal(new Set([...m.values()].slice(0, 12)).size, 12);
    assert.deepEqual([...m.values()].slice(12), ["turquesa", "rosa"]);
  });

  it("a cor de quem entra agora: a menos usada, na ordem das pessoas", () => {
    assert.equal(leastUsedColor(), "turquesa");
    assert.equal(leastUsedColor(["turquesa"]), "rosa");
    assert.equal(leastUsedColor(["turquesa", "turquesa", "rosa", "xx", undefined]), "laranja");
    assert.equal(leastUsedColor(COLORS), "turquesa", "todas uma vez: de novo a primeira");
  });

  it("os outros apps acham a pessoa pelo nome inteiro sem acento; senão pelo primeiro nome, se for um só", () => {
    const itemList = [{ nome: "Ana Souza", cor: "azul" }, { nome: "Beto", cor: "verde" }, { nome: "Beto Lima", cor: "rosa" }, { name: "Rex", cor: "ouro" }];
    assert.equal(personByName(itemList, "Ána SOUZA").cor, "azul");
    assert.equal(personByName(itemList, "ana").cor, "azul", "o primeiro nome, de uma pessoa só");
    assert.equal(personByName(itemList, "Beto").cor, "verde", "o nome inteiro vem antes");
    const [clara, eduarda] = [{ name: "Maria Clara" }, { name: "Maria Eduarda" }];
    assert.deepEqual(["maria eduarda", "Maria", "Maria Lima", ""].map((n) => personWritten([clara, eduarda], n)), [eduarda, undefined, undefined, undefined]);
    assert.deepEqual([personWritten(["Ana Souza", "Beto"], "ána"), personWritten(["Ana Souza"], "Ana Lima")], ["Ana Souza", undefined]);
    assert.equal(personByName(itemList, "Beto Silva"), null, "dois Betos: neutro");
    assert.equal(personByName(itemList, " rex ").cor, "ouro", "a lista da tela (name)");
    assert.equal(personByName(itemList, "Zé"), null);
    assert.equal(personByName(itemList, ""), null);
    assert.equal(personByName(null, "Ana"), null);
    assert.equal(personByName([null, { nome: "Ana" }], "Ana").nome, "Ana");
    assert.equal(personByName([{ nome: "Ana  Maria" }], "ana maria").nome, "Ana  Maria", "os espaços a mais não contam");
  });

  it("shared/people-colors.js (igual no ResolvIA e no MemorIA): a lista limpa do integracao.json e a cor pelo nome", () => {
    assert.deepEqual(PEOPLE_COLORS, COLORS);
    const j = { pessoas: [{ nome: " Ana ", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }, { nome: "ana", cor: "azul" }, { nome: "Zé", cor: "roxo" }, { nome: "", cor: "rosa" }, null, { nome: 3, cor: "rosa" }, { nome: "Beto", pet: "sim", cor: "menta" }] };
    assert.deepEqual(peopleOfCronologia(j), [{ nome: "Ana", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }, { nome: "Beto", pet: false, cor: "menta" }]);
    assert.deepEqual(peopleOfCronologia({}), []);
    assert.deepEqual(peopleOfCronologia(null), []);
    assert.equal(peopleOfCronologia({ pessoas: Array.from({ length: 90 }, (_, i) => ({ nome: `P${i}`, cor: "rosa" })) }).length, 80, "até 80");
    assert.deepEqual([60, 300].map((n) => peopleOfCronologia({ pessoas: [{ nome: "x".repeat(n), cor: "rosa" }] })[0].nome.length), [60, 200], "o nome inteiro, até o tamanho que Mais › Família aceita");
    const itemList = peopleOfCronologia(j);
    assert.equal(colorOfPerson(itemList, "ANA"), "rosa");
    assert.equal(colorOfPerson(itemList, "Rex"), "ouro");
    assert.equal(colorOfPerson(itemList, "Zé"), "", "sem achar: neutro");
    assert.equal(colorOfPerson([{ nome: "Lia", cor: "nada" }], "Lia"), "", "uma cor fora da paleta: neutro");
  });
});

describe("1.213.0: Home, a cor das pessoas no índice e no integracao.json", () => {
  const home = (app, { states, reg } = {}) => {
    const dir = tmpDir("cronologia-cores-");
    dirs.push(dir);
    const store = new Store(dir, makeLog());
    store.setApp(app);
    const calStates = states || new Map([["calendar.pessoal_ana", { attributes: { friendly_name: "Pessoal (Ana)" } }], ["calendar.casa", { attributes: { friendly_name: "Casa" } }]]);
    const home = new Home({ ha: { send: async () => null, subscribe: () => ({ unsubscribe() {} }), on() {} }, store, log: makeLog(), calState: () => calStates, calReg: reg, gerencia: { state: { ligado: false } }, onChange() {} });
    home.persons.set("person.ana", { id: "person.ana", name: "Ana", trackers: [] });
    home.persons.set("person.beto", { id: "person.beto", name: "Beto", trackers: [] });
    return { home, store };
  };

  it("a escolhida em Mais › Família, a do calendário da pessoa e a livre; o pet sem calendário", () => {
    const { home: house } = home({ people: { Rex: { pet: true }, Beto: { cor: "menta" } } });
    const info = house.peopleInfo([]);
    assert.deepEqual(info.map((p) => [p.name, p.cor]), [["Ana", "lilas"], ["Beto", "menta"], ["Rex", "turquesa"]]);
    house.index = { people: info };
    assert.deepEqual(house.peopleWithColor(), [{ nome: "Ana", pet: false, cor: "lilas" }, { nome: "Beto", pet: false, cor: "menta" }, { nome: "Rex", pet: true, cor: "turquesa" }]);
  });

  it("a ordem dos calendários segue o registro (o grupo), como na tela; sem índice, ninguém", () => {
    const reg = () => ({ "calendar.casa": { platform: "local_calendar" }, "calendar.pessoal_ana": { platform: "google" } });
    const states = new Map([["calendar.pessoal_ana", { attributes: { friendly_name: "Agenda da Ana" } }], ["calendar.casa", { attributes: { friendly_name: "Casa" } }]]);
    const { home: house } = home({}, { states, reg });
    assert.equal(house.peopleInfo([]).find((p) => p.name === "Ana").cor, "lilas", "Calendário local, depois Google Agenda: o 2º da ordem");
    const without = home({}, { states, reg: () => null }).home;
    assert.equal(without.peopleInfo([]).find((p) => p.name === "Ana").cor, "turquesa", "sem registro, os dois em Outros: Agenda da Ana, depois Casa");
    assert.deepEqual(without.peopleWithColor(), []);
  });

  it("o calendário escondido não dá a cor; a Home sem calState não quebra", () => {
    const { home: house, store } = home({ score: { enabled: true, participants: ["Beto"] } });
    store.setCalendar("calendar.pessoal_ana", { hidden: true });
    assert.deepEqual(house.peopleInfo([]).map((p) => [p.name, p.cor]), [["Ana", "rosa"], ["Beto", "turquesa"]], "Beto joga o placar: a primeira livre");
    house.calState = undefined;
    assert.equal(house.peopleInfo([]).length, 2);
  });
});
