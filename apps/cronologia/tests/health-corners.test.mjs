// Os cantos das medidas, das alergias e dos aparelhos: o menor e o maior valor que valem, a pressão dita «12 por 8», a escala do gráfico, quem tem
// alergia, e as tabelas baixadas que não servem. Contado à mão. Pessoas e aparelhos inventados.
import { at } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { checks, chart, cleanMarks, readState } from "../rootfs/app/services/measure-rules.js";
import { checkAllergens, otherOnes, homeAllergies } from "../rootfs/app/services/allergies.js";
import { cleanAllowance } from "../rootfs/app/services/allowance.js";
import { checkStates, canTell, dizComPalavras, cleanChoice, estadosQueTeve, homeDevices } from "../rootfs/app/services/device-rules.js";
import allergens from "../rootfs/app/tables/allergens.json" with { type: "json" };
import appliances from "../rootfs/app/tables/appliance-states.json" with { type: "json" };

describe("uma medida", () => {
  const pressure = (v, w) => {
    const c = checks({ t: "pressao", v, w });
    return c.erro ? "erro" : `${c.v}/${c.w}`;
  };
  it("o menor e o maior valem, e o que passa deles, não", () => {
    const ok = (t, v) => !checks({ t, v }).erro;
    assert.deepEqual([0.05, 500, 500.1].map((v) => ok("peso", v)), [true, true, false]);
    assert.deepEqual([24.9, 25, 45, 45.1].map((v) => ok("temperatura", v)), [false, true, true, false]);
    assert.deepEqual([pressure(300, 20), pressure(301, 80), pressure(40, 30), pressure(39, 30)], ["300/20", "erro", "40/30", "erro"]);
  });
  it("«12 por 8» é 120/80, até 30 por 20; o que não é dito assim fica como está", () => {
    assert.deepEqual([pressure(12, 8), pressure(30, 20), pressure("12", "8")], ["120/80", "300/200", "120/80"]);
    assert.deepEqual([pressure(120, 20), pressure(30, 25), pressure(120, 120), pressure(120, 19)], ["120/20", "erro", "erro", "erro"]);
  });
  it("o que se guarda da última de cada sensor, no limite do tamanho", () => {
    assert.deepEqual(cleanMarks({ ["k".repeat(260)]: "v".repeat(40), ["k".repeat(261)]: "v", x: "v".repeat(41) }), { ["k".repeat(260)]: "v".repeat(40) });
  });
  it("a pressão em bar vira mmHg", () => {
    const { n } = readState("pressao", { state: "0.16", attributes: { unit_of_measurement: "bar" } });
    assert.ok(Math.abs(n - 120.01) < 0.01, String(n));
  });
});

describe("a escala do gráfico", () => {
  const list = (t, values) => values.map((v, i) => ({ t, v, em: at(2026, 11, 1 + i, 8).toISOString() }));
  const scale = (t, values) => chart(list(t, values)).escala.map((x) => [x.n, Math.round(x.y * 1000) / 1000]);
  it("a temperatura de 36 a 39 vai de grau em grau, do pé ao alto", () => {
    assert.deepEqual(scale("temperatura", [36, 39]), [["36", 1], ["37", 0.667], ["38", 0.333], ["39", 0]]);
  });
  it("o peso de 60 a 66 vai de 2 em 2, e o que não mudou tem um passo do tamanho dele", () => {
    assert.deepEqual(scale("peso", [60, 66]), [["60", 1], ["62", 0.667], ["64", 0.333], ["66", 0]]);
    assert.deepEqual(scale("peso", [100, 100]), [["100", 1], ["101", 0]]);
  });
  it("vai da primeira à última medida", () => {
    const l = list("peso", [60, 61, 62]);
    assert.deepEqual([chart(l).de, chart(l).ate], [l[0].em, l[2].em]);
  });
});

describe("as alergias", () => {
  it("quem tem só das da lista, ou só das que escreveu, vai para o EconomIA; o pet e quem não tem nenhuma, não", () => {
    const people = { Ana: { alergias: ["leite"] }, Beto: { alergia_outra: "Kiwi" }, Davi: {}, Aurora: null, Rex: { pet: true, alergias: ["leite"], alergia_outra: "Frango" } };
    assert.deepEqual(homeAllergies(people), [{ nome: "Ana", evita: ["leite"], outras: [] }, { nome: "Beto", evita: [], outras: ["Kiwi"] }]);
  });
  it("a que a pessoa escreve tem 3 letras ou mais", () => {
    assert.deepEqual(otherOnes("Uva, xi, , Noz"), ["Uva", "Noz"]);
  });
  it("a tabela baixada: até 40 alimentos, com o nome de até 30 letras", () => {
    const rows = allergens.data.alergias;
    const more = (n, nome = "Outro") => ({ alergias: [...rows, ...Array.from({ length: n - rows.length }, (_, i) => ({ id: `outro${"abcdefghijklmnopqrstuvwxyz"[i % 26]}${"ab"[Math.floor(i / 26)]}`, nome, icone: "leaf" }))] });
    assert.doesNotThrow(() => checkAllergens(more(40)));
    assert.throws(() => checkAllergens(more(41)), /alergias/);
    assert.doesNotThrow(() => checkAllergens(more(rows.length + 1, "N".repeat(30))));
    assert.throws(() => checkAllergens(more(rows.length + 1, "N".repeat(31))), /alergias/);
  });
});

it("a mesada de quem veio sem os valores não derruba a dos outros", () => {
  assert.deepEqual(cleanAllowance({ on: true, pessoas: { Ana: null, Beto: { fixo: 10, ponto: 0 } } }, ["Ana", "Beto"]), { on: true, pessoas: { Beto: { fixo: 10, ponto: 0 } } });
});

describe("os aparelhos", () => {
  it("a tabela baixada: até 600 palavras por lista, e só «outros» pode vir vazia", () => {
    const changed = (more) => () => checkStates({ ...appliances.data, ...more });
    const words = (n) => Array.from({ length: n }, (_, i) => `palavra_${i}`);
    assert.doesNotThrow(changed({ outros: [] }));
    assert.doesNotThrow(changed({ outros: words(600) }));
    assert.throws(changed({ outros: words(601) }), /outros/);
    for (const name of ["trabalhando", "terminou", "parado"]) assert.throws(changed({ [name]: [] }), new RegExp(name));
  });
  it("o sensor com uma lista de estados só diz quando termina se sabe o trabalho e o fim", () => {
    const [works] = appliances.data.trabalhando.filter((w) => !w.endsWith("*"));
    const [ends] = appliances.data.terminou.filter((w) => !w.endsWith("*"));
    const of = (options, device_class = "enum") => canTell({ entity_id: "sensor.lavadora", state: works, attributes: { device_class, options } });
    assert.deepEqual([of([works, ends]), of([works]), of([ends]), of([works, ends], "temperature"), of(undefined)], ["terminou", "", "", "", ""]);
  });
  it("o estado dito com palavras vai até 60 letras, e o que se guarda, até 80", () => {
    const says = (n) => dizComPalavras({ entity_id: "sensor.lavadora", state: "e".repeat(n) });
    assert.deepEqual([says(60), says(61)], [true, false]);
    const [ok, long] = ["e".repeat(80), "f".repeat(81)];
    assert.deepEqual(cleanChoice({ id: "sensor.lavadora", faz: "terminou", modo: "marca", estados: [ok, long] }).estados, [ok]);
    assert.deepEqual(estadosQueTeve({ state: ok }, [{ s: long }]).map((x) => x.estado), [ok]);
  });
  it("a tomada que mede: de 1 a 5000 watts; 0, menos ou mais é o de sempre", () => {
    const of = (ligado) => cleanChoice({ id: "sensor.tomada", faz: "terminou", modo: "marca", ligado }).ligado;
    assert.deepEqual([1, 0.5, 5000, 0, -5, 5001].map(of), [1, 0.5, 5000, undefined, undefined, undefined]);
  });
  it("Outros aparelhos só mostra os que falam com palavras e a tabela não conhece; e as saídas da tomada vão em ordem", () => {
    const states = [
      { entity_id: "sensor.cafeteira", state: "moendo", attributes: { friendly_name: "Cafeteira" } },
      { entity_id: "sensor.sala", state: "21.5", attributes: { friendly_name: "Sala" } },
      { entity_id: "switch.regua_2", state: "on", attributes: { friendly_name: "Régua Saída 2" } },
      { entity_id: "switch.regua_10", state: "on", attributes: { friendly_name: "Régua Saída 10" } },
      { entity_id: "switch.regua_1", state: "on", attributes: { friendly_name: "Régua Saída 1" } },
    ];
    const more = { ents: { entities: states.slice(2).map((s) => ({ ei: s.entity_id, di: "d1" })) }, devs: [{ id: "d1", name: "Régua" }] };
    assert.deepEqual(homeDevices({ states, ...more, comPalavras: true }).map((a) => a.nome), ["Cafeteira"]);
    const [plug] = homeDevices({ states, ...more });
    assert.deepEqual([plug.nome, plug.opcoes.map((o) => o.nome)], ["Régua", ["Saída 1", "Saída 2", "Saída 10"]]);
  });
});
