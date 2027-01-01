// Quem consertou, com o servidor de verdade e um GerencIA de mentira: guardar, o gasto uma vez só, apagar e desfazer, o que os outros apps leem e o
// Começar do zero. Gente e valores inventados.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { Stack, waitFor } from "./_harness.mjs";
import { httpServer, json } from "../_helpers.mjs";

let stack, c, ge, refusal;
const newItem = (m = {}) => ({ nome: "Carla Refrigeração", fone: "(51) 99999-1234", valor: 250, oque: "Trocar a borracha", data: "2026-11-10", garantia: "2027-02-08", itens: ["geladeira_1"], ...m });
const didPost = () => ge.requests.filter((r) => r.method === "POST").length;

before(async () => {
  ge = await httpServer((req, res) => (req.method === "GET" ? json(res, 200, { categorias: [] }) : refusal ? json(res, 400, { erro: "O mês está fechado." }) : json(res, 200, { ok: true, id: `l${didPost()}` })));
  stack = await new Stack({}).start();
  c = await stack.client();
});
after(async () => {
  if (stack) await stack.stop();
  await ge.close();
});

describe("Quem consertou", () => {
  it("sem o GerencIA, guarda e diz que o gasto não foi", async () => {
    assert.deepEqual(await c.call("resolvia/consertos/get"), { consertos: [], gerencia: false });
    const r = await c.call("resolvia/consertos/set", { conserto: newItem(), gasto: true });
    assert.match(r.falhou, /GerencIA não está ligado/);
    assert.deepEqual([r.consertos.length, r.consertos[0].fone, r.consertos[0].gasto], [1, "51999991234", ""]);
    await assert.rejects(c.call("resolvia/consertos/set", { conserto: { nome: "" } }));
    assert.equal((await c.call("resolvia/consertos/del", { conserto: r.id })).consertos.length, 0);
  });

  it("com ele: o gasto vai uma vez, também com o mesmo pedido mandado de novo e no Editar", async () => {
    stack.writeShare("gerencia/integracao.json", JSON.stringify({ url: ge.url, chave: "inventada", recebimentos: "/api/integracao/nova" }));
    const notices = await c.subscribe("resolvia/data/subscribe");
    const request = { n: "abcdefabcdefabcdefab", conserto: newItem(), gasto: true };
    const [r, onceMore] = [await c.call("resolvia/consertos/set", request), await c.call("resolvia/consertos/set", request)];
    assert.deepEqual([r.gerencia, r.consertos.length, r.consertos[0].gasto, onceMore.id === r.id, didPost()], [true, 1, "l1", true, 1]);
    await waitFor(() => notices.events.length, { what: "as telas abertas ficam sabendo" });
    const m = await c.call("resolvia/consertos/set", { conserto: { ...r.consertos[0], valor: 300, gasto: "" }, gasto: true });
    assert.deepEqual([m.consertos[0].valor, m.consertos[0].gasto, didPost()], [300, "l1", 1]);
    assert.equal(m.valor_mudou, true, "o gasto de lá ficou com o valor de antes");
    // o mesmo conserto, editado antes de a resposta do primeiro chegar: um só, com um gasto só
    const fresh = (n, value) => c.call("resolvia/consertos/set", { n, conserto: newItem({ id: "0123456789abcdef0123", nome: "Davi", itens: [], valor: value }), gasto: true });
    const [, two] = await Promise.all([fresh("aaaaaaaaaaaaaaaaaaaa", 80), fresh("bbbbbbbbbbbbbbbbbbbb", 90)]);
    assert.deepEqual([two.consertos.filter((x) => x.nome === "Davi").map((x) => [x.valor, x.gasto]), two.valor_mudou, didPost()], [[[90, "l2"]], true, 2]);
    await c.call("resolvia/consertos/del", { conserto: two.id });
    // apagar e desfazer: volta com o lançamento dele
    await c.call("resolvia/consertos/del", { conserto: r.id });
    const v = await c.call("resolvia/consertos/set", { conserto: m.consertos[0], volta: true });
    assert.deepEqual([v.consertos[0].id, v.consertos[0].gasto], [r.id, "l1"]);
    refusal = true;
    assert.equal((await c.call("resolvia/consertos/set", { conserto: newItem({ nome: "Beto", itens: [] }), gasto: true })).falhou, "O mês está fechado.");
  });

  it("os outros apps só leem com a opção ligada, e só os de um item", async () => {
    await c.call("resolvia/prefs/set_app", { prefs: { consertos_on: true } });
    const readData = await waitFor(() => stack.presence().consertos, { what: "os consertos no integracao.json" });
    assert.deepEqual(readData.map((x) => [x.nome, x.fone, "gasto" in x]), [["Carla Refrigeração", "51999991234", false]]);
    await c.call("resolvia/prefs/set_app", { prefs: { ext_off: true } });
    await waitFor(() => !("consertos" in stack.presence()), { what: "sem os Serviços externos, nada" });
    await c.call("resolvia/data/erase", {});
    assert.deepEqual((await c.call("resolvia/consertos/get")).consertos, []);
  });
});
