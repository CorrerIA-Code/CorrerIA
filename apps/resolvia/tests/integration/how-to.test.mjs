// «Como se faz» e o Trazer de volta pelo CorrerIA, com o servidor de verdade e um MemorIA de mentira. Folhas e tarefas inventadas.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { Stack, waitFor, items } from "./_harness.mjs";

const HOME = "todo.casa";
const SHEETS = [{ id: "filtro1", titulo: "Limpar o filtro", bloco: "Casa" }, { id: "horta1", titulo: "Regar a horta", bloco: "Jardim" }];

describe("2.195.0: a folha que explica a tarefa", () => {
  let stack;
  let c;
  let memoria;
  const tool = async (name, arguments_) => {
    const { chave: key } = JSON.parse(fs.readFileSync(path.join(stack.dirs.share, "resolvia", "correria.json"), "utf8"));
    const res = await fetch(`${stack.appUrl}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${key}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: name, argumentos: arguments_ }) });
    return (await res.json()).texto;
  };
  const sheetOf = async (name) => (((await c.call("resolvia/tarefa/get")).folhas || {})[HOME] || {})[name];

  before(async () => {
    stack = await new Stack().start();
    c = await stack.client({ "x-remote-user-id": "u-ana", "x-remote-user-display-name": "Ana" });
    memoria = http.createServer((req, res) => (res.writeHead(200, { "content-type": "application/json" }), res.end(JSON.stringify({ folhas: SHEETS }))));
    await new Promise((r) => memoria.listen(0, "127.0.0.1", r));
  });
  after(async () => {
    if (stack) await stack.stop();
    memoria.closeAllConnections();
    memoria.close();
  });

  it("sem o MemorIA, a tela sabe; com ele, o caminho e as folhas", async () => {
    assert.deepEqual(await c.call("resolvia/folhas/get"), { tem: false, abre: null, erro: "" });
    assert.match((await c.call("resolvia/folhas/get", { lista: true })).erro, /1\.140\.0/);
    stack.writeShare("memoria/integracao.json", { url: `http://127.0.0.1:${memoria.address().port}`, chave: "inventada", versao: "1.140.0", painel: "/app/a1b2c3d4_memoria", folhas: "/api/integracao/folhas", abre_folha: "/folha/" });
    assert.deepEqual(await c.call("resolvia/folhas/get", { lista: true }), { tem: true, abre: "/app/a1b2c3d4_memoria/folha/", erro: "", folhas: SHEETS });
  });

  it("a folha vai com a tarefa: criada pelo CorrerIA, apagada e trazida de volta com tudo", async () => {
    await c.call("resolvia/prefs/set_app", { prefs: { folhas_on: true, repeat_on: true, correria_on: true } });
    await waitFor(() => fs.existsSync(path.join(stack.dirs.share, "resolvia", "correria.json")), { what: "correria.json" });
    assert.match(await tool("criar_tarefa", { lista: "Casa", texto: "Cuidar do filtro", prazo: "2027-03-10", repetir_dias: 30, como_se_faz: "limpar" }), /como se faz: Limpar o filtro/);
    assert.deepEqual(await sheetOf("cuidar do filtro"), { id: "filtro1", titulo: "Limpar o filtro" });
    const spoken = await tool("apagar_tarefa", { id: "Cuidar do filtro", lista: "Casa" });
    const id = /Para desfazer: resolvia_trazer_de_volta, id ([0-9a-f]+)\.$/.exec(spoken);
    assert.ok(id, spoken);
    await waitFor(async () => !(await sheetOf("cuidar do filtro")), { what: "a folha saiu com a tarefa" });
    assert.equal(JSON.parse(await tool("apagados", {})).apagados[0].id, id[1]);
    assert.match(await tool("trazer_de_volta", { id: id[1] }), /^De volta em Casa: Cuidar do filtro\./);
    const back = (await items(c, HOME)).find((i) => i.summary === "Cuidar do filtro");
    assert.equal(back.due, "2027-03-10");
    assert.deepEqual(await sheetOf("cuidar do filtro"), { id: "filtro1", titulo: "Limpar o filtro" });
    assert.match(await tool("repeticoes", {}), /Cuidar do filtro/);
    assert.equal(await tool("apagados", {}), "Nenhuma tarefa apagada nos últimos 30 dias.");
  });
});
