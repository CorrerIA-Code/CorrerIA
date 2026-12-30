// Opções › Quem abre este app, no servidor de verdade: cada pedido da tela, a ligação /ws, os endereços dos outros apps e o caminho para eles. A Ana
// administra; o Beto e o tablet da sala, não. As regras: tests/access.test.mjs.
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { brand } from "../rootfs/app/shared/access.js";
import { until, close, enable } from "./_server.mjs";

const NO = { error: "Este módulo não está liberado para você.", codigo: "sem_acesso" };
const page = { id: "folha000001", block: "bloco000001", text: "Senha do portão: azul", created: 1, updated: 1 };
const data = { blocks: [{ id: "bloco000001", name: "Casa", created: 1 }], pages: [page] };

describe("Quem abre este módulo, no servidor", () => {
  let c;
  before(async () => (c = await enable(data)));
  after(close);
  const grab = (route, who, more = {}) => fetch(c.url + route, { ...more, headers: { ...more.headers, "x-remote-user-id": who } });
  const change = async (who, body) => {
    const r = await grab("/api/acesso", who, { method: "POST", body: JSON.stringify(body) });
    return [r.status, await r.json()];
  };
  const fell = (ws) => new Promise((ok) => ws.addEventListener("close", ok));

  it("nasce para a casa toda; fechado, quem não pode não recebe nada, e a tela aberta dele fecha na hora", async () => {
    const tablet = await c.tela("u-tablet").catch((e) => e); // sem pessoa na casa: a tela abre do mesmo jeito
    assert.equal(typeof tablet, "function");
    const beto = await c.tela("u-beto");
    assert.deepEqual(await (await grab("/api/acesso", "u-beto")).json(), { administra: false });
    assert.deepEqual(await change("u-beto", { todos: false }), [403, { error: "Só quem administra escolhe quem abre o módulo." }]);

    const heard = [];
    tablet.ws.addEventListener("message", (m) => heard.push(JSON.parse(m.data)));
    const didClose = fell(tablet.ws);
    const [st, e] = await change("u-ana", { todos: false, quem: ["u-beto"] });
    assert.deepEqual([st, e.todos, e.logins.map((u) => [u.nome, u.pode])], [200, false, [["Ana", true], ["Beto", true], ["Tablet da sala", false]]]);
    await didClose;
    assert.deepEqual(heard.filter((m) => m.type !== "ha"), [{ type: "sem_acesso" }]);

    for (const [route, more] of [["/memoria.js"], ["/api/export/json"], ["/relatorio"], ["/api/acesso"], ["/api/import", { method: "POST", body: "{}" }], ["/api/acesso", { method: "POST", body: '{"todos":true}' }]]) {
      const r = await grab(route, "u-tablet", more);
      assert.deepEqual([r.status, await r.json()], [403, NO], route);
      assert.equal((await grab(route, "u-que-saiu", more)).status, 403, route);
    }
    const r = await grab("/", "u-tablet");
    const t = await r.text();
    assert.deepEqual([r.status, t.includes(NO.error), t.includes("memoria.js")], [403, true, false]);
    await assert.rejects(() => c.tela("u-tablet"), "a ligação é recusada");
    for (const who of ["u-ana", "u-beto"]) assert.equal((await grab("/api/export/json", who)).status, 200, who);

    const ana = await c.tela("u-ana");
    await ana("page/save", { page: { ...page, text: "Senha do portão: verde" } });
    await until(() => beto.avisos.find((a) => a.kind === "page"));
    assert.equal(heard.length, 1, "o tablet não ouve mais nada");
  });

  it("os endereços com chave dos outros apps continuam, e eles sabem quem abre", async () => {
    const j = JSON.parse(fs.readFileSync(path.join(c.share, "integracao.json"), "utf8"));
    const r = await fetch(`${c.url}/api/integracao/folhas`, { headers: { Authorization: `Bearer ${j.chave}`, "x-remote-user-id": "u-tablet" } });
    assert.equal(r.status, 200);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(c.share, "acesso.json"), "utf8")), { versao: 1, todos: false, quem: ["u-ana", "u-beto"].map(brand).sort() });
  });

  it("o caminho para outro app só vai para quem abre esse app", async () => {
    const put = (app, name, d) => {
      fs.mkdirSync(path.join(path.dirname(c.share), app), { recursive: true });
      fs.writeFileSync(path.join(path.dirname(c.share), app, name), JSON.stringify(d));
    };
    for (const app of ["cronologia", "resolvia"]) put(app, "integracao.json", { app, tela: `/api/hassio_ingress/${app}00000`, janela_com: ["nome", "data", "hora"] });
    put("cronologia", "acesso.json", { versao: 1, todos: false, quem: [brand("u-ana")] });
    const [ana, beto] = [await c.tela("u-ana"), await c.tela("u-beto")];
    const dialogs = async (t) => Object.entries((await t("bootstrap")).gravar.janelas).filter(([, v]) => v).map(([k]) => k);
    assert.deepEqual([await dialogs(ana), await dialogs(beto)], [["cronologia", "resolvia"], ["resolvia"]]);
    await ana("settings/save", { app: { tour: true } });
    const its = await until(() => ana.avisos.find((a) => a.kind === "gravacoes"));
    const dele = await until(() => beto.avisos.find((a) => a.kind === "gravacoes"));
    assert.ok(its.janelas.cronologia && !dele.janelas.cronologia && dele.janelas.resolvia);
  });

  it("com o Home Assistant fora do ar, quem já podia segue entrando", async () => {
    await c.semHa();
    for (const who of ["u-ana", "u-beto"]) assert.equal((await grab("/api/export/json", who)).status, 200, who);
    assert.equal((await grab("/api/export/json", "u-tablet")).status, 403);
    assert.equal(fs.existsSync(path.join(c.dir, "acesso.json")), true);
    assert.ok(!(await (await grab("/api/export/json", "u-ana")).text()).includes("u-beto"), "a escolha não vai no Exportar");
  });
});
