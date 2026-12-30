// Só quem administra o Home Assistant importa, restaura e apaga tudo (shared/admin-only.js; a tela esconde os botões dos outros, e quem decide é o
// servidor). Antes, uma criança ou uma visita com usuário no Home Assistant tocava em Apagar tudo, e os itens das listas da casa sumiam. No
// dev/fake-ha.mjs, a Ana administra e o Beto não.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "../_source.mjs";
import path from "node:path";
import { Stack, items, rawPost } from "./_harness.mjs";
import { DONT_KNOW } from "../../rootfs/app/shared/admin-only.js";

const HOME = "todo.casa";
const RESTORES = "Só quem administra restaura uma cópia.";
const DELETES = "Só quem administra apaga tudo.";
const CAN_IMPORT = "Só quem administra importa dados.";

/** Uma casa com uma cor, um backup e uma versão; quem pede é a pessoa de cada cliente. */
async function open(fakeEnv = {}) {
  const stack = await new Stack({ fakeEnv }).start();
  const noName = await stack.client(); // o modo de desenvolvimento, sem ninguém identificado
  await noName.call("resolvia/prefs/set_list", { entity_id: HOME, prefs: { name: "Minha Casa", color: "menta" } });
  const backup = await noName.call("resolvia/backups/create");
  await noName.call("resolvia/backups/restore", { name: backup.name }); // e fica uma versão de antes
  await noName.call("resolvia/prefs/set_list", { entity_id: HOME, prefs: { color: "azul" } });
  const version = (await noName.call("resolvia/versions/list"))[0];
  const snap = await (await fetch(`${stack.appUrl}/api/export/json`)).text();
  const doImport = async (user, body = snap) => {
    const res = await fetch(`${stack.appUrl}/api/import`, { method: "POST", body: body, headers: { "x-file-name": "resolvia.json", ...(user ? { "x-remote-user-id": user } : {}) } });
    return { status: res.status, ...(await res.json()) };
  };
  /** O que não pode mudar: as escolhas, os itens, as versões, os backups e nada pela metade em /data. */
  const snapshotView = async () => ({
    prefs: await noName.call("resolvia/prefs/get"),
    itens: (await items(noName, HOME)).map((i) => [i.uid, i.summary, i.status]),
    versoes: (await noName.call("resolvia/versions/list")).map((v) => v.name),
    backups: (await noName.call("resolvia/backups/list")).backups.map((b) => b.name),
    sobras: fs.readdirSync(stack.dirs.data).filter((f) => f.startsWith("importar-")),
  });
  return { stack, semNome: noName, backup, versao: version, importar: doImport, retrato: snapshotView };
}

describe("só quem administra importa, restaura e apaga tudo", () => {
  let s;
  before(async () => {
    s = await open();
  });
  after(() => s && s.stack.stop());

  it("o Beto não importa, não restaura e não apaga: a frase diz por quê, e nada muda na casa", async () => {
    const beto = await s.stack.client({ "x-remote-user-id": "u-beto" });
    const before = await s.retrato();
    assert.ok(before.itens.length && before.versoes.length && before.backups.length, JSON.stringify(before));
    await assert.rejects(beto.call("resolvia/versions/restore", { name: s.versao.name }), { code: "unauthorized", message: RESTORES });
    await assert.rejects(beto.call("resolvia/backups/restore", { name: s.backup.name }), { code: "unauthorized", message: RESTORES });
    await assert.rejects(beto.call("resolvia/data/erase"), { code: "unauthorized", message: DELETES });
    assert.deepEqual(await s.importar("u-beto"), { status: 403, error: CAN_IMPORT, code: "unauthorized" });
    // também com um arquivo grande: a resposta chega (a conexão não cai no meio), e nada dele fica no disco
    assert.equal(await rawPost(s.stack, "/api/import", 6 * 1024 * 1024, { "x-file-name": "grande.zip", "x-remote-user-id": "u-beto" }), `HTTP 403 ${JSON.stringify({ error: CAN_IMPORT, code: "unauthorized" })}`);
    assert.deepEqual(await s.retrato(), before);
  });

  it("quem o Home Assistant não conhece também não", async () => {
    const who = await s.stack.client({ "x-remote-user-id": "u-que-saiu" });
    await assert.rejects(who.call("resolvia/data/erase"), { code: "unauthorized", message: DELETES });
    assert.equal((await s.importar("u-que-saiu")).status, 403);
  });

  it("o Beto exporta e cria um backup, como todos", async () => {
    const beto = await s.stack.client({ "x-remote-user-id": "u-beto" });
    const newItem = await beto.call("resolvia/backups/create");
    assert.ok(fs.existsSync(path.join(s.stack.dirs.share, "resolvia", newItem.name)));
    for (const f of ["json", "csv", "zip"]) assert.equal((await fetch(`${s.stack.appUrl}/api/export/${f}`, { headers: { "x-remote-user-id": "u-beto" } })).status, 200, f);
    assert.ok((await beto.call("resolvia/versions/list")).length, "e vê o que há");
  });

  it("a Ana restaura a versão e o backup, importa e apaga tudo", async () => {
    const ana = await s.stack.client({ "x-remote-user-id": "u-ana" });
    const color = async () => (await ana.call("resolvia/prefs/get")).lists[HOME].color;
    await ana.call("resolvia/versions/restore", { name: s.versao.name });
    assert.equal(await color(), "menta");
    assert.equal((await s.importar("u-ana")).status, 200);
    assert.equal(await color(), "azul");
    await ana.call("resolvia/backups/restore", { name: s.backup.name });
    assert.equal(await color(), "menta");
    assert.ok((await ana.call("resolvia/data/erase")).items > 0);
  });
});

describe("só quem administra, sem a resposta do Home Assistant", () => {
  let s;
  before(async () => {
    s = await open({ FAKE_HA_FAIL: "config/auth/list" });
  });
  after(() => s && s.stack.stop());

  it("na dúvida, ninguém importa, restaura, apaga nem cria lista: a frase pede para tentar de novo, e nada muda", async () => {
    const ana = await s.stack.client({ "x-remote-user-id": "u-ana" });
    const before = await s.retrato();
    for (const [kind, data] of [["resolvia/versions/restore", { name: s.versao.name }], ["resolvia/backups/restore", { name: s.backup.name }], ["resolvia/data/erase", {}], ["resolvia/lists/create", { name: "Viagem" }]]) {
      await assert.rejects(ana.call(kind, data), { code: "unavailable", message: DONT_KNOW }, kind);
    }
    assert.deepEqual(await s.importar("u-ana"), { status: 503, error: DONT_KNOW, code: "unavailable" });
    assert.deepEqual(await s.retrato(), before);
  });
});
