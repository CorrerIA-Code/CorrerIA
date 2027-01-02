// As pessoas da casa no servidor: por quanto tempo a lista vale, quem escreveu e o que cada login pode abrir nos outros apps. As peças abrem aqui mesmo,
// numa pasta vazia, e o Home Assistant é de mentira (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { tmpDir } from "./_helpers.mjs";

const HOME = tmpDir();
Object.assign(process.env, { DATA_DIR: path.join(HOME, "data"), SHARE_DIR: path.join(HOME, "share", "memoria"), MEMORIA_DEV: "1" });
for (const d of [process.env.DATA_DIR, process.env.SHARE_DIR]) fs.mkdirSync(d, { recursive: true });
const { ha, access } = await import("../rootfs/app/services/context.js");
const P = await import("../rootfs/app/services/people.js");

const person = (id, name, user) => ({ entity_id: `person.${id}`, attributes: { friendly_name: name, user_id: user } });

describe("as pessoas da casa", () => {
  it("antes da primeira lista, quem escreve é o nome do login", () => {
    assert.equal(P.whoWrites({ id: "u-ana", name: "ana.login" }), "ana.login");
    assert.equal(P.whoWrites({ id: "u-ana" }), "");
  });

  it("a lista vale por um minuto, e sem o Home Assistant vale a última", async (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: 1_000_000 });
    let asked = 0;
    let ready = true;
    Object.defineProperty(ha, "ready", { configurable: true, get: () => ready });
    ha.sendNow = async () => (asked++, [person("beto", "Beto", "u-beto"), person("ana", "Ana", "u-ana"), { entity_id: "light.sala" }]);
    const names = async (fresh) => (await P.peopleSafe(fresh)).map((p) => p.name);
    assert.deepEqual([await names(), asked], [["Ana", "Beto"], 1]);
    for (const [passed, fresh, times] of [[59_999, false, 1], [1, false, 2], [5, false, 2], [5, true, 3]]) {
      t.mock.timers.tick(passed);
      await names(fresh);
      assert.equal(asked, times, `${passed} ${fresh}`);
    }
    ready = false;
    t.mock.timers.tick(200_000);
    assert.deepEqual([await names(), asked], [["Ana", "Beto"], 3]);
  });

  it("quem escreve é a pessoa deste login; sem ela, o nome do login", async () => {
    for (const [user, name] of [[{ id: "u-beto", name: "beto.login" }, "Beto"], [{ id: "u-outro", name: "visita" }, "visita"], [{ name: "sem id" }, "sem id"], [{ id: "" }, ""]]) assert.equal(P.whoWrites(user), name);
    assert.deepEqual([(await P.peopleFor({ id: "u-ana" })).person, (await P.peopleFor({ id: "" })).person, (await P.peopleFor({ id: "u-outro" })).person], ["Ana", "", ""]);
  });

  it("o caminho para outro app só vai para quem abre esse app", () => {
    const e = { kind: "gravacoes", janelas: { cronologia: "/api/hassio_ingress/abc", resolvia: "" } };
    assert.deepEqual(P.ofPerson(e, "u-ana").janelas, { cronologia: "/api/hassio_ingress/abc", resolvia: "" });
    assert.equal(P.ofPerson({ kind: "page" }, "u-ana").janelas, undefined);
    fs.mkdirSync(path.join(access.share, "cronologia"), { recursive: true });
    fs.writeFileSync(path.join(access.share, "cronologia", "acesso.json"), JSON.stringify({ todos: false, quem: [] }));
    assert.deepEqual(P.ofPerson(e, "u-beto").janelas, { cronologia: "", resolvia: "" }, "quem não abre a CronologIA não recebe o endereço dela");
  });
});
