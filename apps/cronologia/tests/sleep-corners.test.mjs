// A noite de cada pessoa, nas beiradas: a hora em que ela acaba, o que é só soneca, os minutos que contam, e a opção desligada que não lê nada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { at, makeLog } from "./helpers.mjs";
import { SleepNights, tonight } from "../rootfs/app/integrations/sleep.js";

const NOW = at(2026, 11, 3, 8, 0); // terça
const night = (values, now = NOW) => {
  const ids = Object.fromEntries(Object.keys(values).map((k) => [k, `sensor.${k}`]));
  return tonight(ids, (id) => ({ state: String(values[id.slice(7)]), attributes: { unit_of_measurement: "min" } }), now);
};
const iso = (d, h, m = 0) => at(2026, 11, d, h, m).toISOString();

describe("O que é a noite", () => {
  it("acabou agora vale; acabou daqui a um minuto, ainda não", () => {
    assert.equal(night({ dormiu: 400, inicio: iso(2, 23), fim: iso(3, 8) }).dormiu, 400);
    assert.equal(night({ dormiu: 400, inicio: iso(2, 23), fim: iso(3, 8, 1) }), null);
  });
  it("começar na hora em que acaba não é noite, e começar ao meio-dia de hoje é soneca", () => {
    assert.equal(night({ dormiu: 400, inicio: iso(3, 7), fim: iso(3, 7) }), null);
    const late = at(2026, 11, 3, 16);
    assert.equal(night({ dormiu: 60, inicio: iso(3, 12), fim: iso(3, 13) }, late), null);
    assert.equal(night({ dormiu: 60, inicio: iso(3, 11, 59), fim: iso(3, 13) }, late).dormiu, 60, "antes do meio-dia, quem trabalha à noite");
  });
  it("sem o total, o tempo entre as duas horas, em minutos, sem o acordado", () => {
    assert.equal(night({ inicio: iso(2, 22), fim: iso(3, 6), acordado: 30 }).dormiu, 450);
    assert.equal(night({ inicio: iso(3, 5, 59), fim: iso(3, 6) }).dormiu, 1, "um minuto ainda é dormir");
  });
  it("um tempo acordado de zero minutos é um número; o negativo não", () => {
    const r = night({ dormiu: 400, inicio: iso(2, 23), fim: iso(3, 6), acordado: 0, leve: -5 });
    assert.equal(r.acordado, 0);
    assert.equal("leve" in r, false);
  });
});

describe("A opção desligada", () => {
  const make = (o = {}) => {
    const t = { asked: 0, kept: [] };
    t.nights = new SleepNights({ ha: { send: async () => (t.asked++, []) }, log: makeLog(), onChange() {}, enabled: () => true, escolhas: () => ({ Ana: { dormiu: "sensor.sono" } }), guardar: (v) => t.kept.push(v), ...o });
    return t;
  };
  it("não pergunta nada ao Home Assistant, e sem sensor escolhido também não", async () => {
    const off = make({ enabled: () => false });
    await off.nights.ler();
    const none = make({ escolhas: () => ({}) });
    await none.nights.ler();
    const on = make();
    await on.nights.ler();
    assert.deepEqual([off.asked, none.asked, on.asked], [0, 0, 1]);
  });
  it("não escolhe sensor por ninguém: nem desligada, nem quando a casa já escolheu", () => {
    const people = [{ name: "Ana" }];
    const off = make({ enabled: () => false, escolhas: () => undefined });
    off.nights.registro([], []);
    off.nights.trazDeAntes(people);
    assert.deepEqual(off.kept, []);
    let choice;
    const chosen = make({ escolhas: () => choice });
    chosen.nights.registro([], []);
    choice = { Ana: { dormiu: "sensor.sono" } };
    chosen.nights.trazDeAntes(people);
    assert.deepEqual(chosen.kept, []);
    const first = make({ escolhas: () => undefined });
    first.nights.registro([], []);
    first.nights.trazDeAntes(people);
    assert.equal(first.kept.length, 1);
  });
});
