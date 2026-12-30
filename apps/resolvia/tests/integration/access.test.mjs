// Opções › Quem abre este app, com o servidor de verdade: cada pedido da tela, a ligação /ws, os endereços com chave dos outros apps e o caminho
// para eles. A Ana administra; o Beto e o tablet da sala, não. As regras: tests/access.test.mjs.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "../_source.mjs";
import path from "node:path";
import { Stack, waitFor } from "./_harness.mjs";
import { brand } from "../../rootfs/app/shared/access.js";

const NO = { error: "Este módulo não está liberado para você.", codigo: "sem_acesso" };

describe("Quem abre este módulo, no servidor", () => {
  let stack;
  before(async () => (stack = await new Stack().start()));
  after(() => stack && stack.stop());
  const grab = (route, who, more = {}) => fetch(stack.appUrl + route, { ...more, headers: { ...more.headers, "x-remote-user-id": who } });
  const change = async (who, body) => {
    const r = await grab("/api/acesso", who, { method: "POST", body: JSON.stringify(body) });
    return [r.status, await r.json()];
  };
  const screen = (who) => stack.client({ "x-remote-user-id": who });

  it("nasce para a casa toda; fechado, quem não pode não recebe nada, e a tela aberta dele fecha na hora", async () => {
    const [tablet, beto] = [await screen("u-tablet"), await screen("u-beto")];
    for (const c of [tablet, beto]) await c.subscribe("todo/item/subscribe", { entity_id: "todo.casa" });
    assert.deepEqual(await (await grab("/api/acesso", "u-beto")).json(), { administra: false });
    assert.equal((await change("u-beto", { todos: false }))[0], 403);

    const heard = [];
    tablet.ws.addEventListener("message", (m) => heard.push(JSON.parse(m.data)));
    const didClose = new Promise((ok) => tablet.ws.addEventListener("close", ok));
    const [st, e] = await change("u-ana", { todos: false, quem: ["u-beto"] });
    assert.deepEqual([st, e.todos, e.logins.map((u) => [u.nome, u.pode])], [200, false, [["Ana", true], ["Beto", true], ["Tablet da sala", false]]]);
    await didClose;
    assert.deepEqual(heard, [{ type: "sem_acesso" }]);

    const post = (body) => ({ method: "POST", body });
    for (const [route, more] of [["/resolvia.js"], ["/api/export/json"], ["/relatorio"], ["/api/photo/0123456789abcdef.jpg"], ["/api/acesso"], ["/api/import", post("{}")], ["/api/chat", post("{}")], ["/api/acesso", post('{"todos":true}')]]) {
      const r = await grab(route, "u-tablet", more);
      assert.deepEqual([r.status, await r.json()], [403, NO], route);
    }
    const r = await grab("/", "u-tablet");
    const t = await r.text();
    assert.deepEqual([r.status, t.includes(NO.error), t.includes("resolvia.js")], [403, true, false]);
    await assert.rejects(() => screen("u-tablet"), "a ligação é recusada");
    for (const who of ["u-ana", "u-beto"]) assert.equal((await grab("/api/export/json", who)).status, 200, who);

    const ana = await screen("u-ana");
    await ana.call("call_service", { domain: "todo", service: "add_item", service_data: { item: "Trocar a senha do portão" }, target: { entity_id: "todo.casa" } });
    await waitFor(() => [...beto.listeners.values()].flat().some((x) => JSON.stringify(x).includes("senha do portão")), { what: "o Beto vê a tarefa nova" });
    assert.equal(heard.length, 1, "o tablet não ouve mais nada");
  });

  it("os endereços com chave dos outros apps continuam, e eles sabem quem abre", async () => {
    const ana = await screen("u-ana");
    await ana.call("resolvia/prefs/set_app", { prefs: { correria_on: true } });
    const file = path.join(stack.dirs.share, "resolvia", "correria.json");
    await waitFor(() => fs.existsSync(file), { what: "correria.json" });
    const { chave: key } = JSON.parse(fs.readFileSync(file, "utf8"));
    assert.equal((await grab("/api/integracao/ferramentas", "u-tablet", { headers: { authorization: `Bearer ${key}` } })).status, 200);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(stack.dirs.share, "resolvia", "acesso.json"), "utf8")), { versao: 1, todos: false, quem: ["u-ana", "u-beto"].map(brand).sort() });
  });

  it("o caminho para outro app, e as folhas do MemorIA, só para quem abre esse app", async () => {
    const SCREEN = "/api/hassio_ingress/cronologia00";
    stack.writeShare("cronologia/integracao.json", { app: "cronologia", versao: "1.256.0", gravado_em: new Date().toISOString(), tela: SCREEN, resolvia: true, placar: { ativo: true, participantes: [{ nome: "Ana" }] } });
    stack.writeShare("memoria/integracao.json", { url: "http://127.0.0.1:9", chave: "inventada", painel: "/app/a1b2c3d4_memoria", folhas: "/api/integracao/folhas", abre_folha: "/folha/" });
    for (const app of ["cronologia", "memoria"]) stack.writeShare(`${app}/acesso.json`, { versao: 1, todos: false, quem: [brand("u-ana")] });
    const [ana, beto] = [await screen("u-ana"), await screen("u-beto")];
    await waitFor(async () => ((await ana.call("resolvia/points/get")).placar || {}).tela === SCREEN, { what: "o caminho do CronologIA" });
    assert.equal((await beto.call("resolvia/points/get")).placar.tela, "");
    assert.deepEqual(await ana.call("resolvia/folhas/get"), { tem: true, abre: "/app/a1b2c3d4_memoria/folha/", erro: "" });
    assert.deepEqual(await beto.call("resolvia/folhas/get", { lista: true }), { tem: true, abre: null, erro: "", fechado: true });
  });

  it("com o Home Assistant fora do ar, quem já podia segue entrando; a escolha fica fora do Exportar", async () => {
    assert.ok(!(await (await grab("/api/export/json", "u-ana")).text()).includes("u-beto"));
    await stack.fake.stop();
    for (const who of ["u-ana", "u-beto"]) assert.equal((await grab("/", who)).status, 200, who);
    assert.equal((await grab("/", "u-tablet")).status, 403);
    assert.ok(await screen("u-beto"));
  });
});
