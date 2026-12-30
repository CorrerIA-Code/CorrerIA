// Integração, 1.222.0: só quem administra o Home Assistant importa, restaura, apaga tudo e, 1.264.0, muda a chave dos voos (o Beto não; a Ana sim).
import { startStack } from "./harness.mjs";
import { describe, it, after } from "node:test";
import assert from "node:assert/strict";
import { ONLY_WHO, DONT_KNOW } from "../../rootfs/app/shared/admin-only.js";

describe("1.222.0: só quem administra", () => {
  const stacks = [];
  after(async () => {
    for (const s of stacks) await s.stop();
  });
  const home = async (id) => {
    const stack = await startStack({ env: { CRONOLOGIA_DEV_USER_ID: id } });
    stacks.push(stack);
    const c = await stack.client();
    const doImport = async (body) => {
      // o usuário vai no cabeçalho, como o Home Assistant manda
      const r = await fetch(`${stack.url}/api/import`, { method: "POST", body: body, headers: { "x-file-name": "casa.json", "x-remote-user-id": id } });
      return { status: r.status, ...(await r.json()) };
    };
    return { stack, c, importar: doImport };
  };
  const refusal = async (promiseMade, sentence) => assert.rejects(promiseMade, (e) => String(e.message).includes(sentence));

  it("o Beto é recusado nos quatro, nada muda, e o Exportar e o Criar backup funcionam", async () => {
    const { stack, c, importar: doImport } = await home("u-beto");
    const { name } = await c.call("cronologia/backups/create");
    const before = await c.call("cronologia/versions/list");
    await refusal(c.call("cronologia/data/reset"), ONLY_WHO.zerar);
    await refusal(c.call("cronologia/backups/restore", { name }), ONLY_WHO.restaurar);
    await refusal(c.call("cronologia/versions/restore", { name: "x.json" }), ONLY_WHO.restaurar);
    const r = await doImport("isto nem é lido");
    assert.deepEqual([r.status, r.error], [403, ONLY_WHO.importar]);
    assert.deepEqual(await c.call("cronologia/versions/list"), before, "nenhuma cópia nova");
    assert.equal((await fetch(`${stack.url}/api/export/json`)).status, 200);
    // sem a resposta do Home Assistant: 503, e nada muda
    await stack.falhas({ ws: ["config/auth/list"] });
    await refusal(c.call("cronologia/data/reset"), DONT_KNOW);
    assert.equal((await doImport("x")).status, 503);
  });

  it("a Ana faz os quatro", async () => {
    const { c, importar: doImport, stack } = await home("u-ana");
    const { name } = await c.call("cronologia/backups/create");
    await c.call("cronologia/data/reset");
    await c.call("cronologia/backups/restore", { name });
    const [v] = await c.call("cronologia/versions/list");
    await c.call("cronologia/versions/restore", { name: v.name });
    const json = await (await fetch(`${stack.url}/api/export/json`)).text();
    assert.equal((await doImport(json)).status, 200);
  });

  it("1.264.0: a chave dos voos, só quem administra põe e apaga; os outros veem que ela existe", async () => {
    const ana = await home("u-ana");
    assert.equal((await ana.c.call("cronologia/voos/chave", { key: "chave-da-ana" })).tem_chave, true);
    assert.equal((await ana.c.call("cronologia/voos/chave", { key: null })).tem_chave, false);
    const { stack, c } = await home("u-beto");
    await refusal(c.call("cronologia/voos/chave", { key: "chave-do-beto" }), "Só quem administra muda as chaves e as contas da casa.");
    assert.equal((await c.call("cronologia/voos/estado")).tem_chave, false, "nada foi guardado");
    await stack.falhas({ ws: ["config/auth/list"] });
    await refusal(c.call("cronologia/voos/chave", { key: null }), DONT_KNOW);
  });
});
