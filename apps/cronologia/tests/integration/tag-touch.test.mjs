// Integração: a rota do toque lido pelo aplicativo do Android, no servidor de verdade: quem é a pessoa, o que ela recusa e a barreira de quem abre.
import { startStack, day } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const CAL = "calendar.casa";
const TAG = "etiqueta-de-teste-0001";
let stack, c, h;
const touch = async (body, { method = "POST", user = "u-davi" } = {}) => {
  const r = await fetch(`${stack.url}/api/etiqueta/toque`, { method, headers: { "content-type": "application/json", "x-remote-user-id": user }, body: method === "GET" ? undefined : typeof body === "string" ? body : JSON.stringify(body) });
  return [r.status, await r.json()];
};
const press = (n, extra = {}) => ({ codigo: TAG, toque: `toque-de-teste-000${n}`, idade_ms: 0, ...extra });

before(async () => {
  stack = await startStack();
  c = await stack.client();
  h = await stack.home(c);
  await c.call("calendar/event/create", { entity_id: CAL, event: { summary: "Molhar a horta", start: day(0), end: day(1), description: "#rotina" }, etiqueta: TAG });
  await h.wait((x) => (x.routines || []).some((r) => r.summary === "Molhar a horta"), "a rotina");
});
after(() => stack && stack.stop());

describe("o toque pelo aplicativo do Android", () => {
  it("marca em nome de quem está no site, uma vez só, e não conhece a etiqueta de outro", async () => {
    const [status, r] = await touch(press(1));
    assert.deepEqual([status, r.conhece, r.titulo], [200, true, "✅ Molhar a horta"]);
    assert.match(r.frase, /^Feita por \S+\.$/);
    assert.deepEqual(await touch(press(1)), [200, { conhece: true, repetido: true }]);
    assert.deepEqual(await touch(press(2, { codigo: "etiqueta-desconhecida1" })), [200, { conhece: false }]);
    await h.wait((x) => (x.routines || []).some((r2) => r2.summary === "Molhar a horta" && r2.done), "a rotina feita");
  });

  it("quem não abre o CronologIA não marca nada", async () => {
    const access = await fetch(`${stack.url}/api/acesso`, { method: "POST", headers: { "x-remote-user-id": "u-davi" }, body: JSON.stringify({ todos: false, quem: [] }) });
    assert.equal(access.status, 200);
    assert.deepEqual(await touch(press(9), { user: "u-tablet" }), [403, { error: "Este módulo não está liberado para você.", codigo: "sem_acesso" }]);
  });

  it("recusa o que veio errado: o método, o código, o número do toque, a idade e o corpo", async () => {
    assert.equal((await touch(null, { method: "GET" }))[0], 405);
    const wrong = [press(3, { codigo: "x" }), press(3, { codigo: `${TAG}<img>` }), press(3, { codigo: 5 }), press(3, { toque: "" }), press(3, { idade_ms: -1 }), press(3, { idade_ms: 91 * 86400000 }), press(3, { idade_ms: "1" }), "{", "null", "[]", JSON.stringify(press(3, { a: "x".repeat(5000) }))];
    for (const body of wrong) assert.equal((await touch(body))[0], 400, JSON.stringify(body).slice(0, 80));
  });
});
