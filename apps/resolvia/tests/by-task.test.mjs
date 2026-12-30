// Os mapas do que o app guarda de cada tarefa (data/by-task.js): limpar o do arquivo e pôr, trocar ou tirar o valor de uma.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { cleanByTask, isList, withTask } from "../rootfs/app/data/by-task.js";

const positive = (v) => (Number(v) > 0 ? Number(v) : null);

describe("cleanByTask: the map that came from a file", () => {
  it("keeps only the lists and the values that are good, with the key of the task", () => {
    const raw = { "todo.casa": { "Lavar a Louça": "5", Pão: 0, "": 3, " ": 3 }, "todo.vazia": { a: -1 }, "sensor.x": { a: 1 }, "todo.B": { a: 1 }, "todo.lista": [1], "todo.nada": null };
    assert.deepEqual(cleanByTask(raw, positive), { "todo.casa": { "lavar a louca": 5 } });
    for (const bad of [null, undefined, 5, "x", [1]]) assert.deepEqual(cleanByTask(bad, positive), {});
  });

  it("takes at most max tasks of each list, and the key as keyOf writes it", () => {
    const raw = { "todo.casa": { A: 1, B: 2, C: 3 } };
    assert.deepEqual(cleanByTask(raw, positive, { max: 2 }), { "todo.casa": { a: 1, b: 2 } });
    assert.deepEqual(cleanByTask(raw, positive, { max: 2, keyOf: String }), { "todo.casa": { A: 1, B: 2 } });
  });
});

describe("withTask: the value of one task", () => {
  const all = { "todo.casa": { pao: 1, leite: 2 }, "todo.outra": { x: 9 } };

  it("puts, changes and removes, without touching the map it got", () => {
    const before = structuredClone(all);
    assert.deepEqual(withTask(all, "todo.casa", "pao", 7), { "todo.casa": { pao: 7, leite: 2 }, "todo.outra": { x: 9 } });
    assert.deepEqual(withTask(all, "todo.nova", "a", true), { ...all, "todo.nova": { a: true } });
    assert.deepEqual(withTask(all, "todo.outra", "x", null), { "todo.casa": { pao: 1, leite: 2 } }, "a lista que ficou vazia sai");
    assert.deepEqual(withTask(undefined, "todo.casa", "a", 1), { "todo.casa": { a: 1 } });
    assert.deepEqual(all, before);
  });

  it("a new name takes the place of the old one", () => {
    assert.deepEqual(withTask(all, "todo.casa", "pao frances", 1, "pao")["todo.casa"], { leite: 2, "pao frances": 1 });
    assert.deepEqual(withTask(all, "todo.casa", "pao", 3, "pao")["todo.casa"], { pao: 3, leite: 2 }, "o mesmo nome fica");
  });

  it("asks for a list and a name", () => {
    for (const id of ["sensor.x", "", null, 5]) assert.throws(() => withTask(all, id, "a", 1), /Not a to-do entity/);
    assert.throws(() => withTask(all, "todo.casa", "", 1), /Task name required/);
    assert.equal(isList("todo.casa_1"), true);
  });
});
