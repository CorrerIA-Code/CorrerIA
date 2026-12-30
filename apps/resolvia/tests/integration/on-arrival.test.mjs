// Quando chegar em, com o servidor de verdade e o Home Assistant de mentira: quem chega ao lugar recebe, conclui no próprio aviso, e a tarefa que
// muda de nome, de lista ou se apaga. Casa inventada.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { Stack, items, waitFor } from "./_harness.mjs";
import { phone, disables } from "../_panel.mjs";

const HOME = "todo.casa";
const GOOGLE = "todo.google_tasks";
let stack, c, ana;
const goes = (entity_id, state, attributes) => fetch(`${stack.haUrl}/dev/state`, { method: "POST", body: JSON.stringify({ entity_id, state, attributes }) });
const notices = async () => (await (await fetch(`${stack.haUrl}/dev/notifications`)).json()).filter((n) => /📍/.test(n.title || ""));
const stored = async (summary, id = HOME) => {
  await ana._loadArrive();
  return ana._arriveOf(id, summary);
};

before(async () => {
  stack = await new Stack({ fakeEnv: { FAKE_HA_EXTRA: "1", FAKE_PERSON_NO_PHONE: "1" } }).start();
  c = await stack.client();
  ana = await phone(stack.appUrl, [HOME, GOOGLE]);
  await waitFor(() => ana.item(HOME, "Passar pano na casa"), { what: "a lista" });
});
after(async () => {
  disables();
  if (stack) await stack.stop();
});

describe("Quando chegar em", () => {
  it("os lugares do mapa e de quem falta a localização", async () => {
    await ana._loadArrive();
    assert.deepEqual(ana._places, [{ id: "zone.home", nome: "Casa" }, { id: "zone.mercado", nome: "Mercado" }, { id: "zone.trabalho", nome: "Trabalho" }]);
    await ana._loadUnplaced();
    assert.deepEqual(ana._semLugar, ["Carla"]);
    await goes("zone.farmacia", "0", { friendly_name: "Farmácia" });
    await waitFor(async () => (await ana._loadArrive(), ana._places.some((z) => z.nome === "Farmácia")), { what: "o lugar marcado agora no mapa" });
    await goes("zone.farmacia", null);
    await waitFor(async () => (await ana._loadArrive(), ana._places.length === 3), { what: "o lugar apagado do mapa" });
  });

  it("a Ana anota, o Beto chega ao mercado, recebe e conclui no aviso", async () => {
    ana._openAdd(HOME);
    ana._setForm({ summary: "Comprar pilhas AA", chegar: ["zone.mercado"] });
    await ana._saveItem();
    assert.equal(ana._sheet, null, ana.aviso);
    await waitFor(() => ana.item(HOME, "Comprar pilhas AA"), { what: "o item na lista" });
    assert.deepEqual(await stored("Comprar pilhas AA"), ["zone.mercado"]);
    await goes("person.beto", "not_home");
    await goes("person.beto", "Mercado");
    const [n] = await waitFor(async () => { const a = await notices(); return a.length && a; }, { what: "o aviso no celular do Beto" });
    assert.deepEqual([n.title, n.message], ["ResolvIA · 📍 Mercado", "Comprar pilhas AA"]);
    assert.match(n.service || "", /celular_do_beto/);
    await stack.fire("mobile_app_notification_action", { action: n.data.actions[0].action });
    await waitFor(async () => (await items(c, HOME)).some((i) => i.summary === "Comprar pilhas AA" && i.status === "completed"), { what: "concluída pelo aviso" });
    await goes("person.ana", "Mercado");
    await new Promise((r) => setTimeout(r, 300));
    assert.equal((await notices()).length, 1, "feita, não lembra mais ninguém");
  });

  it("com outro nome e em outra lista, o lugar vai junto; apagada, sai", async () => {
    ana._openAdd(HOME);
    ana._setForm({ summary: "Pegar a encomenda", chegar: ["zone.trabalho"] });
    await ana._saveItem();
    await waitFor(() => ana.item(HOME, "Pegar a encomenda"), { what: "o item" });
    await ana._loadArrive();
    ana.edits(HOME, "Pegar a encomenda");
    ana._setForm({ summary: "Pegar as encomendas", chegar: ["zone.trabalho", "zone.home"] });
    await ana._saveItem();
    assert.deepEqual([await stored("Pegar a encomenda"), await stored("Pegar as encomendas")], [[], ["zone.trabalho", "zone.home"]]);
    await waitFor(() => ana.item(HOME, "Pegar as encomendas"), { what: "o nome novo" });
    ana.edits(HOME, "Pegar as encomendas");
    ana._setForm({ target: GOOGLE });
    await ana._saveItem();
    assert.deepEqual([await stored("Pegar as encomendas"), await stored("Pegar as encomendas", GOOGLE)], [[], ["zone.trabalho", "zone.home"]]);
    const backup = await c.call("resolvia/chegar/get", {});
    assert.deepEqual(backup.chegar[GOOGLE], { "pegar as encomendas": ["zone.trabalho", "zone.home"] });
    await assert.rejects(c.call("resolvia/chegar/set", { entity_id: "light.sala", summary: "x", lugares: [] }));
  });

  it("a lista da Ana só lembra a Ana", async () => {
    await c.call("resolvia/prefs/set_app", { prefs: { owners_on: true } });
    await c.call("resolvia/prefs/set_list", { entity_id: HOME, prefs: { owner: "Ana" } });
    await c.call("resolvia/chegar/set", { entity_id: HOME, summary: "Passar pano na casa", lugares: ["zone.trabalho"] });
    const before = (await notices()).length;
    await goes("person.beto", "Trabalho");
    await goes("person.ana", "Trabalho");
    const a = await waitFor(async () => { const x = await notices(); return x.length > before && x; }, { what: "o aviso da Ana" });
    await new Promise((r) => setTimeout(r, 300));
    const newOnes = (await notices()).slice(before).filter((n) => n.message.startsWith("Passar pano"));
    assert.equal(a.length > before, true);
    assert.deepEqual(newOnes.map((n) => /celular_da_ana/.test(n.service)), [true]);
  });
});
