// Os cantos do dia da diarista: o telefone de outro país, a opção sozinha que já fica guardada, a tabela da guia que não serve, a regra do primeiro mês
// dela e a semana que começa na segunda. Telefones e pessoas inventados.
import "./helpers.mjs";
import { describe, it, afterEach } from "node:test";
import assert from "node:assert/strict";
import { cleanPhone, cleanCleaner, cleanCleaning, checkGuide, useGuide, guideRule, hasGuide } from "../rootfs/app/services/cleaner-rules.js";
import { useHouseDial } from "../rootfs/app/shared/phone-codes.js";
import table from "../rootfs/app/tables/domestic-worker.json" with { type: "json" };

describe("o telefone numa casa de outro país", () => {
  afterEach(() => useHouseDial(""));
  const phone = (dial, s) => {
    useHouseDial(dial);
    return cleanPhone(s);
  };
  it("sem o código, ganha o da casa; com ele, fica como está", () => {
    assert.equal(phone("351", "912 345 678"), "+351912345678");
    assert.equal(phone("351", "351912345678"), "+351912345678");
    assert.equal(phone("1", "12025550123"), "+12025550123");
    assert.equal(phone("86", "13812345678"), "+8613812345678", "11 números ainda é um telefone de lá");
    assert.equal(phone("44", "351912345678"), "+351912345678", "12 já têm o código de outro");
    assert.equal(phone("45", "4512345678"), "+4512345678", "o código e os 8 números");
    assert.equal(phone("45", "45123456"), "+4545123456", "8 números que começam como o código");
  });
  it("curto demais ou comprido demais não é um telefone", () => {
    assert.deepEqual([phone("351", "123456"), phone("45", "123456"), phone("351", "12345"), phone("1", "123456")], ["+351123456", "+45123456", "", ""]);
    assert.deepEqual([phone("351", "123456789012345"), phone("351", "1234567890123456")], ["+123456789012345", ""]);
  });
});

describe("o que se guarda", () => {
  it("cada opção mudada sozinha já fica; nenhuma, nada", () => {
    const only = { palavra: "Faxina", fone: "51999991234", avisar: true, conta: true, valor: 150, dia: 28 };
    for (const [k, v] of Object.entries(only)) assert.ok(cleanCleaner({ [k]: v }), k);
    assert.equal(cleanCleaner({ dia: 28 }).dia, 28);
    assert.equal(cleanCleaner({ dia: 29 }), null);
    assert.equal(cleanCleaner({}), null);
  });
  it("os compromissos que já foram para o GerencIA, com a chave de até 600 letras; sem nada guardado, vazio", () => {
    const [ok, long] = ["k".repeat(600), "k".repeat(601)];
    assert.deepEqual(cleanCleaning({ guia: "2026-10", contas: { [ok]: "2026-11-02", [long]: "2026-11-02" } }), { guia: "2026-10", contas: { [ok]: "2026-11-02" } });
    for (const v of [null, undefined, 5]) assert.deepEqual(cleanCleaning(v), { guia: "", contas: {} });
  });
});

describe("a guia do eSocial", () => {
  afterEach(() => useGuide(table.data));
  const rule = (more) => ({ desde: "2026-01", dia: 20, dia_util: "antes", mais_de_dias: 2, ...more });
  it("a tabela baixada: no limite de cada número serve, e fora dele, não", () => {
    const check = (...regras) => () => checkGuide({ regras });
    for (const ok of [{ dia: 1 }, { dia: 28 }, { mais_de_dias: 0 }, { mais_de_dias: 6 }]) assert.doesNotThrow(check(rule(ok)), JSON.stringify(ok));
    for (const bad of [{ dia: 0 }, { dia: 29 }, { mais_de_dias: -1 }, { mais_de_dias: 7 }, { dia_util: "perto" }]) assert.throws(check(rule(bad)), /guia do eSocial/, JSON.stringify(bad));
    assert.doesNotThrow(check(...Array.from({ length: 50 }, () => rule())));
    assert.throws(check(...Array.from({ length: 51 }, () => rule())), /as regras/);
  });
  it("a regra nova vale já no primeiro mês dela", () => {
    useGuide({ regras: [rule({ desde: "2026-06", dia: 15 }), rule({ desde: "2026-01", dia: 20 })] });
    assert.deepEqual(["2025-12", "2026-05", "2026-06", "2026-07"].map((ym) => guideRule(ym).dia), [20, 20, 15, 15]);
  });
  it("mais de 2 dias por semana em 2 semanas: a semana vai de segunda a domingo", () => {
    // de segunda, 02/11, a domingo, 08/11: sexta, sábado e domingo são da mesma semana, e a segunda 09/11, da seguinte
    assert.equal(hasGuide(["2026-11-06", "2026-11-07", "2026-11-08", "2026-11-13", "2026-11-14", "2026-11-15"]), true);
    assert.equal(hasGuide(["2026-11-07", "2026-11-08", "2026-11-09", "2026-11-14", "2026-11-15", "2026-11-16"]), false);
    assert.equal(hasGuide(["2026-11-02", "2026-11-03", "2026-11-08", "2026-11-09", "2026-11-10", "2026-11-15"]), true);
  });
});
