// As contas e as «Só uma vez» que ficaram por fazer há muito tempo: anotadas enquanto ainda se sabe que ninguém as marcou, e só esquecidas com certeza.
import { it } from "node:test";
import assert from "node:assert/strict";
import { Home } from "../rootfs/app/services/home.js";

const KEY = "calendar.casa|iptu|2026-03-10";
const home = (over = {}) => {
  const c = { store: { data: { checks: {}, abertas: { [KEY]: 1 } }, saves: 0, save() { this.saves++; } }, tracked: new Map([["calendar.casa", { lido: true }]]), longe: { leu: () => true }, ...over };
  return { c, note: (found = {}) => (Home.prototype.noteOpen.call(c, found), Object.keys(c.store.data.abertas)) };
};

it("a que não apareceu só sai com a marca ou com o calendário lido inteiro", () => {
  assert.deepEqual(home().note(), [], "apagada do calendário");
  assert.deepEqual(home({ tracked: new Map() }).note(), [KEY], "o calendário ainda não respondeu");
  assert.deepEqual(home({ longe: { leu: () => false } }).note(), [KEY], "os dias de longe ainda não foram lidos");
  const paid = home({ tracked: new Map() });
  paid.c.store.data.checks[KEY] = { at: "2026-12-30T10:00:00.000Z" };
  assert.deepEqual(paid.note(), [], "paga");
});
it("grava só quando muda", () => {
  const { c, note } = home();
  note({ [KEY]: 1 });
  assert.equal(c.store.saves, 0);
  assert.deepEqual(note({ [KEY]: 1, "calendar.casa|luz|2026-10-01": 1 }).length, 2);
  assert.equal(c.store.saves, 1);
});
