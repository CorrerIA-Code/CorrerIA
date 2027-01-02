// O que a tela pede ao servidor e nenhum teste pedia: o Ler agora da etiqueta, os estados de um aparelho, as cidades dos alertas, a guia da diarista e as
// informações de um remédio pela IA. O servidor de verdade contra o Home Assistant de mentira.
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";
import { kept } from "../helpers.mjs";
import { startStack, waitFor } from "./harness.mjs";

describe("O que a tela pede", () => {
  let stack, c, ibge, hub;
  const asked = [];
  const listen = (server) => new Promise((r) => server.listen(0, "127.0.0.1", () => r(`http://127.0.0.1:${server.address().port}`)));
  before(async () => {
    ibge = http.createServer((req, res) => {
      asked.push(req.url);
      res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify([{ "municipio-id": 5208707, "municipio-nome": "Goiânia", "mesorregiao-nome": "Centro Goiano" }, { "municipio-id": 5211909, "municipio-nome": "Jataí", "mesorregiao-nome": "Sul Goiano" }]));
    });
    // o CorrerIA de mentira, que sabe do remédio
    hub = http.createServer((req, res) => {
      req.resume();
      req.on("end", () => res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify({ data: JSON.stringify({ resumo: "Para dor e febre." }), ia: "correria.claude", modelo: "de-mentira", uso: {} })));
    });
    const [places, url] = [await listen(ibge), await listen(hub)];
    const ia = { id: "correria.claude", nome: "Claude (pelo CorrerIA)", modelo: "de-mentira" };
    stack = await startStack({ env: { IBGE_URL: places }, fakeEnv: { FAKE_APARELHOS: "1" }, share: { "correria/central.json": { versao: 1, url, ip_url: null, gerar: { rota: "/api/central/gerar", pesquisar: true }, ia: [ia], gravado_em: new Date().toISOString() } } });
    c = await stack.client();
  });
  after(async () => {
    if (stack) await stack.stop();
    for (const server of [ibge, hub]) server.closeAllConnections(), server.close();
  });

  it("o Ler agora: o número da janela precisa valer, e parar acaba a espera", async () => {
    for (const pedido of [undefined, 1234567, "curto", "COM MAIUSCULA", "a".repeat(41)]) await assert.rejects(c.call("cronologia/etiqueta/ler", { pedido }), /Pedido inválido/);
    const waiting = c.call("cronologia/etiqueta/ler", { pedido: "janela01" });
    await new Promise((r) => setTimeout(r, 200));
    assert.deepEqual(await c.call("cronologia/etiqueta/parar", { pedido: "janela01" }), {});
    assert.deepEqual(await waiting, {});
  });

  it("os estados que um sensor já teve; sem dizer qual, nenhum", async () => {
    assert.deepEqual(await c.call("cronologia/aparelho/estados", {}), { estados: [] });
    const { aparelhos } = await c.call("cronologia/aparelho/lista", { palavras: true });
    assert.ok(aparelhos.flatMap((a) => a.opcoes).some((o) => o.id === "sensor.secadora_fase"));
    const { estados } = await c.call("cronologia/aparelho/estados", { sensor: "sensor.secadora_fase" });
    assert.ok(estados.some((e) => e.estado === "Secando"));
  });

  it("as cidades de uma região; sem a região, nenhuma pergunta sai", async () => {
    assert.deepEqual(await c.call("cronologia/tempo/cidades", { regiao: "Sul Goiano" }), [{ ibge: "5211909", nome: "Jataí" }]);
    const { length } = asked;
    assert.deepEqual(await c.call("cronologia/tempo/cidades", {}), []);
    assert.equal(asked.length, length);
  });

  it("as informações de um remédio pela IA ficam guardadas, menos quando a tela diz que não", async () => {
    await c.call("cronologia/prefs/set_app", { prefs: { correria_on: true, ai_entity: "correria.claude", ai_search: "correria.claude" } });
    const list = async () => Object.keys((await c.call("cronologia/med_info/list")).items);
    await c.call("cronologia/med_info/fetch", { nome: "Dipirona", quem: "Davi", salvar: false });
    assert.deepEqual(await list(), []);
    const got = await c.call("cronologia/med_info/fetch", { nome: "Dipirona", quem: "Davi" });
    assert.deepEqual(await list(), [got.key]);
  });

  it("a guia da diarista paga, o Desfazer, e um mês que não existe", async () => {
    const stored = (month) => waitFor(() => kept(stack.dirs.data).faxina.guia === month, { what: `a guia ${month || "desfeita"}` });
    await c.call("cronologia/diarista/guia", { mes: "2026-11" });
    await stored("2026-11");
    await c.call("cronologia/diarista/guia", { mes: "2026-11", paga: false });
    await stored("");
    for (const mes of [undefined, "", "novembro", "2026-1"]) await assert.rejects(c.call("cronologia/diarista/guia", { mes }), /Mês inválido/);
  });

  it("o Começar do zero com a conexão caindo no meio: diz quais ficaram, e os que não chegou a pedir também", async () => {
    for (const n of [1, 2, 3]) await c.call("calendar/event/create", { entity_id: "calendar.casa", event: { summary: `Conta ${n}`, start: `2026-01-0${n}`, end: `2026-01-0${n + 1}`, description: "#conta" } });
    const reset = async (trouble) => {
      await stack.falhas(trouble);
      const { ficou } = await c.call("cronologia/data/reset", {}, { timeout: 60000 });
      await stack.falhas({});
      for (const f of ficou) assert.ok(f.quais.length <= 3 && f.quais.every((name) => typeof name === "string" && name));
      return Object.fromEntries(ficou.filter((f) => f.motivo === "ficou").map((f) => [f.nome, f.eventos]));
    };
    // recusados um por um, ficam todos; com a conexão caindo no primeiro, também
    const all = await reset({ ws: ["calendar/event/delete"] });
    assert.ok(Object.values(all).some((n) => n >= 3));
    assert.deepEqual(await reset({ como: { "calendar/event/delete": "cai" } }), all);
  });
});
