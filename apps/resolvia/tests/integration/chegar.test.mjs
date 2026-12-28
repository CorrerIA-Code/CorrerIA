// Quando chegar em, com o servidor de verdade e o Home Assistant de mentira: quem chega ao lugar recebe, conclui no próprio aviso, e a tarefa que
// muda de nome, de lista ou se apaga. Casa inventada.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { Stack, items, waitFor } from "./_harness.mjs";
import { celular, desliga } from "../_painel.mjs";

const CASA = "todo.casa";
const GOOGLE = "todo.google_tasks";
let stack, c, ana;
const vai = (entity_id, state, attributes) => fetch(`${stack.haUrl}/dev/state`, { method: "POST", body: JSON.stringify({ entity_id, state, attributes }) });
const avisos = async () => (await (await fetch(`${stack.haUrl}/dev/notifications`)).json()).filter((n) => /📍/.test(n.title || ""));
const guardados = async (summary, id = CASA) => {
  await ana._loadChegar();
  return ana._chegarOf(id, summary);
};

before(async () => {
  stack = await new Stack({ fakeEnv: { FAKE_HA_EXTRA: "1", FAKE_PERSON_NO_PHONE: "1" } }).start();
  c = await stack.client();
  ana = await celular(stack.appUrl, [CASA, GOOGLE]);
  await waitFor(() => ana.item(CASA, "Passar pano na casa"), { what: "a lista" });
});
after(async () => {
  desliga();
  if (stack) await stack.stop();
});

describe("Quando chegar em", () => {
  it("os lugares do mapa e de quem falta a localização", async () => {
    await ana._loadChegar();
    assert.deepEqual(ana._lugares, [{ id: "zone.home", nome: "Casa" }, { id: "zone.mercado", nome: "Mercado" }, { id: "zone.trabalho", nome: "Trabalho" }]);
    await ana._loadSemLugar();
    assert.deepEqual(ana._semLugar, ["Carla"]);
    await vai("zone.farmacia", "0", { friendly_name: "Farmácia" });
    await waitFor(async () => (await ana._loadChegar(), ana._lugares.some((z) => z.nome === "Farmácia")), { what: "o lugar marcado agora no mapa" });
    await vai("zone.farmacia", null);
    await waitFor(async () => (await ana._loadChegar(), ana._lugares.length === 3), { what: "o lugar apagado do mapa" });
  });

  it("a Ana anota, o Beto chega ao mercado, recebe e conclui no aviso", async () => {
    ana._openAdd(CASA);
    ana._setForm({ summary: "Comprar pilhas AA", chegar: ["zone.mercado"] });
    await ana._saveItem();
    assert.equal(ana._sheet, null, ana.aviso);
    await waitFor(() => ana.item(CASA, "Comprar pilhas AA"), { what: "o item na lista" });
    assert.deepEqual(await guardados("Comprar pilhas AA"), ["zone.mercado"]);
    await vai("person.beto", "not_home");
    await vai("person.beto", "Mercado");
    const [n] = await waitFor(async () => { const a = await avisos(); return a.length && a; }, { what: "o aviso no celular do Beto" });
    assert.deepEqual([n.title, n.message], ["ResolvIA · 📍 Mercado", "Comprar pilhas AA"]);
    assert.match(n.service || "", /celular_do_beto/);
    await stack.fire("mobile_app_notification_action", { action: n.data.actions[0].action });
    await waitFor(async () => (await items(c, CASA)).some((i) => i.summary === "Comprar pilhas AA" && i.status === "completed"), { what: "concluída pelo aviso" });
    await vai("person.ana", "Mercado");
    await new Promise((r) => setTimeout(r, 300));
    assert.equal((await avisos()).length, 1, "feita, não lembra mais ninguém");
  });

  it("com outro nome e em outra lista, o lugar vai junto; apagada, sai", async () => {
    ana._openAdd(CASA);
    ana._setForm({ summary: "Pegar a encomenda", chegar: ["zone.trabalho"] });
    await ana._saveItem();
    await waitFor(() => ana.item(CASA, "Pegar a encomenda"), { what: "o item" });
    await ana._loadChegar();
    ana.edita(CASA, "Pegar a encomenda");
    ana._setForm({ summary: "Pegar as encomendas", chegar: ["zone.trabalho", "zone.home"] });
    await ana._saveItem();
    assert.deepEqual([await guardados("Pegar a encomenda"), await guardados("Pegar as encomendas")], [[], ["zone.trabalho", "zone.home"]]);
    await waitFor(() => ana.item(CASA, "Pegar as encomendas"), { what: "o nome novo" });
    ana.edita(CASA, "Pegar as encomendas");
    ana._setForm({ target: GOOGLE });
    await ana._saveItem();
    assert.deepEqual([await guardados("Pegar as encomendas"), await guardados("Pegar as encomendas", GOOGLE)], [[], ["zone.trabalho", "zone.home"]]);
    const copia = await c.call("resolvia/chegar/get", {});
    assert.deepEqual(copia.chegar[GOOGLE], { "pegar as encomendas": ["zone.trabalho", "zone.home"] });
    await assert.rejects(c.call("resolvia/chegar/set", { entity_id: "light.sala", summary: "x", lugares: [] }));
  });

  it("a lista da Ana só lembra a Ana", async () => {
    await c.call("resolvia/prefs/set_app", { prefs: { owners_on: true } });
    await c.call("resolvia/prefs/set_list", { entity_id: CASA, prefs: { owner: "Ana" } });
    await c.call("resolvia/chegar/set", { entity_id: CASA, summary: "Passar pano na casa", lugares: ["zone.trabalho"] });
    const antes = (await avisos()).length;
    await vai("person.beto", "Trabalho");
    await vai("person.ana", "Trabalho");
    const a = await waitFor(async () => { const x = await avisos(); return x.length > antes && x; }, { what: "o aviso da Ana" });
    await new Promise((r) => setTimeout(r, 300));
    const novos = (await avisos()).slice(antes).filter((n) => n.message.startsWith("Passar pano"));
    assert.equal(a.length > antes, true);
    assert.deepEqual(novos.map((n) => /celular_da_ana/.test(n.service)), [true]);
  });
});
