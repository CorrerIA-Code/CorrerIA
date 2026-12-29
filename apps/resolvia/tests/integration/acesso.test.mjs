// Opções › Quem abre este app, com o servidor de verdade: cada pedido da tela, a ligação /ws, os endereços com chave dos outros apps e o caminho
// para eles. A Ana administra; o Beto e o tablet da sala, não. As regras: tests/acesso.test.mjs.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "../_source.mjs";
import path from "node:path";
import { Stack, waitFor } from "./_harness.mjs";
import { marca } from "../../rootfs/app/shared/acesso.js";

const NAO = { error: "Este módulo não está liberado para você.", codigo: "sem_acesso" };

describe("Quem abre este módulo, no servidor", () => {
  let stack;
  before(async () => (stack = await new Stack().start()));
  after(() => stack && stack.stop());
  const pega = (rota, quem, mais = {}) => fetch(stack.appUrl + rota, { ...mais, headers: { ...mais.headers, "x-remote-user-id": quem } });
  const muda = async (quem, corpo) => {
    const r = await pega("/api/acesso", quem, { method: "POST", body: JSON.stringify(corpo) });
    return [r.status, await r.json()];
  };
  const tela = (quem) => stack.client({ "x-remote-user-id": quem });

  it("nasce para a casa toda; fechado, quem não pode não recebe nada, e a tela aberta dele fecha na hora", async () => {
    const [tablet, beto] = [await tela("u-tablet"), await tela("u-beto")];
    for (const c of [tablet, beto]) await c.subscribe("todo/item/subscribe", { entity_id: "todo.casa" });
    assert.deepEqual(await (await pega("/api/acesso", "u-beto")).json(), { administra: false });
    assert.equal((await muda("u-beto", { todos: false }))[0], 403);

    const ouviu = [];
    tablet.ws.addEventListener("message", (m) => ouviu.push(JSON.parse(m.data)));
    const fechou = new Promise((ok) => tablet.ws.addEventListener("close", ok));
    const [st, e] = await muda("u-ana", { todos: false, quem: ["u-beto"] });
    assert.deepEqual([st, e.todos, e.logins.map((u) => [u.nome, u.pode])], [200, false, [["Ana", true], ["Beto", true], ["Tablet da sala", false]]]);
    await fechou;
    assert.deepEqual(ouviu, [{ type: "sem_acesso" }]);

    const post = (body) => ({ method: "POST", body });
    for (const [rota, mais] of [["/resolvia.js"], ["/api/export/json"], ["/relatorio"], ["/api/photo/0123456789abcdef.jpg"], ["/api/acesso"], ["/api/import", post("{}")], ["/api/chat", post("{}")], ["/api/acesso", post('{"todos":true}')]]) {
      const r = await pega(rota, "u-tablet", mais);
      assert.deepEqual([r.status, await r.json()], [403, NAO], rota);
    }
    const r = await pega("/", "u-tablet");
    const t = await r.text();
    assert.deepEqual([r.status, t.includes(NAO.error), t.includes("resolvia.js")], [403, true, false]);
    await assert.rejects(() => tela("u-tablet"), "a ligação é recusada");
    for (const quem of ["u-ana", "u-beto"]) assert.equal((await pega("/api/export/json", quem)).status, 200, quem);

    const ana = await tela("u-ana");
    await ana.call("call_service", { domain: "todo", service: "add_item", service_data: { item: "Trocar a senha do portão" }, target: { entity_id: "todo.casa" } });
    await waitFor(() => [...beto.listeners.values()].flat().some((x) => JSON.stringify(x).includes("senha do portão")), { what: "o Beto vê a tarefa nova" });
    assert.equal(ouviu.length, 1, "o tablet não ouve mais nada");
  });

  it("os endereços com chave dos outros apps continuam, e eles sabem quem abre", async () => {
    const ana = await tela("u-ana");
    await ana.call("resolvia/prefs/set_app", { prefs: { correria_on: true } });
    const arq = path.join(stack.dirs.share, "resolvia", "correria.json");
    await waitFor(() => fs.existsSync(arq), { what: "correria.json" });
    const { chave } = JSON.parse(fs.readFileSync(arq, "utf8"));
    assert.equal((await pega("/api/integracao/ferramentas", "u-tablet", { headers: { authorization: `Bearer ${chave}` } })).status, 200);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(stack.dirs.share, "resolvia", "acesso.json"), "utf8")), { versao: 1, todos: false, quem: ["u-ana", "u-beto"].map(marca).sort() });
  });

  it("o caminho para outro app, e as folhas do MemorIA, só para quem abre esse app", async () => {
    const TELA = "/api/hassio_ingress/cronologia00";
    stack.writeShare("cronologia/integracao.json", { app: "cronologia", versao: "1.256.0", gravado_em: new Date().toISOString(), tela: TELA, resolvia: true, placar: { ativo: true, participantes: [{ nome: "Ana" }] } });
    stack.writeShare("memoria/integracao.json", { url: "http://127.0.0.1:9", chave: "inventada", painel: "/app/a1b2c3d4_memoria", folhas: "/api/integracao/folhas", abre_folha: "/folha/" });
    for (const app of ["cronologia", "memoria"]) stack.writeShare(`${app}/acesso.json`, { versao: 1, todos: false, quem: [marca("u-ana")] });
    const [ana, beto] = [await tela("u-ana"), await tela("u-beto")];
    await waitFor(async () => ((await ana.call("resolvia/points/get")).placar || {}).tela === TELA, { what: "o caminho do CronologIA" });
    assert.equal((await beto.call("resolvia/points/get")).placar.tela, "");
    assert.deepEqual(await ana.call("resolvia/folhas/get"), { tem: true, abre: "/app/a1b2c3d4_memoria/folha/", erro: "" });
    assert.deepEqual(await beto.call("resolvia/folhas/get", { lista: true }), { tem: true, abre: null, erro: "", fechado: true });
  });

  it("com o Home Assistant fora do ar, quem já podia segue entrando; a escolha fica fora do Exportar", async () => {
    assert.ok(!(await (await pega("/api/export/json", "u-ana")).text()).includes("u-beto"));
    await stack.fake.stop();
    for (const quem of ["u-ana", "u-beto"]) assert.equal((await pega("/", quem)).status, 200, quem);
    assert.equal((await pega("/", "u-tablet")).status, 403);
    assert.ok(await tela("u-beto"));
  });
});
