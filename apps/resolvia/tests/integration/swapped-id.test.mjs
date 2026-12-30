// O id de uma lista mudou no Home Assistant (Configurações › Entidades): o nome, a cor, de quem é, os pontos, a repetição e o resto vão para o id
// novo; antes, a lista abria zerada e as que se repetem não voltavam mais.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Stack, waitFor, items } from "./_harness.mjs";

const HOME = "todo.casa";
const NEW_ONE = "todo.tarefas_da_casa";
const SHOP = "todo.notas_da_assistente_shopping_list";
const svc = (service, service_data, entity_id = HOME) => ({ domain: "todo", service, service_data, target: { entity_id } });

let stack;
let c;
before(async () => {
  stack = await new Stack().start();
  c = await stack.client({ "x-remote-user-id": "user-ana" });
  await c.call("resolvia/prefs/set_list", { entity_id: HOME, prefs: { name: "Minha Casa", color: "menta", owner: "Ana" } });
  await c.call("resolvia/prefs/set_app", { prefs: { points_on: true, rooms_on: true, owners_on: true, list_order: [SHOP, HOME], relatorio_ordem: [HOME, "resumo"], relatorio_ocultos: [SHOP] } });
  await c.call("resolvia/points/set", { entity_id: HOME, summary: "Passar pano na casa", points: 10 });
  await c.call("resolvia/rooms/set", { entity_id: HOME, summary: "Passar pano na casa", room: "sala" });
  await c.call("resolvia/external/set", { entity_id: HOME, summary: "Passar pano na casa", value: "Beto" });
  await c.call("call_service", svc("add_item", { item: "Pilhas", due_date: "2099-01-05", description: "As de sempre" }, SHOP));
  const [task] = (await items(c, HOME)).filter((i) => i.summary === "Passar pano na casa");
  await c.call("resolvia/recurring/set", { entity_id: HOME, uid: task.uid, summary: task.summary, days: 7 });
});
after(() => stack && stack.stop());

const kept = async () => JSON.parse(await (await fetch(`${stack.appUrl}/api/export/json`)).text());

describe("2.175.0: o id da lista mudou no Home Assistant", () => {
  it("com o app aberto: tudo vai para o id novo, na hora, e as telas ficam sabendo", async () => {
    const ruleList = await c.subscribe("resolvia/recurring/subscribe");
    const data = await c.subscribe("resolvia/data/subscribe");
    const before = await kept();
    await stack.renameList(HOME, NEW_ONE);
    await waitFor(async () => ((await c.call("resolvia/prefs/get")).lists[NEW_ONE] || {}).name === "Minha Casa", { what: "o nome no id novo" });
    const after = await kept();
    assert.deepEqual(after.prefs.lists, { [NEW_ONE]: { name: "Minha Casa", color: "menta", owner: "Ana" } });
    assert.deepEqual(after.prefs.app.list_order, [SHOP, NEW_ONE], "na mesma ordem");
    assert.deepEqual([after.prefs.app.relatorio_ordem, after.prefs.app.relatorio_ocultos], [[NEW_ONE, "resumo"], [SHOP]], "2.185.0: e no lugar dela do Relatório");
    assert.deepEqual([after.points, after.rooms, after.ext], [{ [NEW_ONE]: before.points[HOME] }, { [NEW_ONE]: before.rooms[HOME] }, { [NEW_ONE]: before.ext[HOME] }]);
    await waitFor(() => ruleList.events.at(-1).rules.some((r) => r.entity_id === NEW_ONE && r.summary === "Passar pano na casa" && r.days === 7), { what: "a repetição no id novo" });
    await waitFor(() => data.events.length > 0, { what: "as telas leem de novo" });
    // e ela continua valendo: concluída, marca a volta
    const [task] = (await items(c, NEW_ONE)).filter((i) => i.summary === "Passar pano na casa");
    await c.call("call_service", svc("update_item", { item: task.uid, status: "completed" }, NEW_ONE));
    await waitFor(() => ruleList.events.at(-1).rules.some((r) => r.entity_id === NEW_ONE && r.reopen_at), { what: "a volta marcada" });
    await stack.app.waitLine(/A lista todo\.casa agora é todo\.tarefas_da_casa/);
  });

  it("com o app parado: na volta, ele vê pelo registro do Home Assistant, também o prazo e as notas que guarda", async () => {
    await waitFor(() => stack.guardado().ids, { what: "os ids do registro guardados" });
    for (const x of stack.clients.splice(0)) x.close();
    if (process.platform === "win32") await new Promise((r) => setTimeout(r, 2500));
    await stack.app.stop();
    const SHOPPING = "todo.compras";
    await stack.renameList(SHOP, SHOPPING);
    await stack.startApp();
    c = await stack.client({ "x-remote-user-id": "u-ana" }); // administra: restaura
    const it1 = await waitFor(async () => { const x = (await items(c, SHOPPING)).find((i) => i.summary === "Pilhas"); return x && x.due && x; }, { what: "o prazo do app no id novo" });
    assert.deepEqual([it1.due, it1.description], ["2099-01-05", "As de sempre"]);
    const s = await kept();
    assert.deepEqual(s.prefs.app.list_order, [SHOPPING, NEW_ONE]);
    assert.equal(s.dues[SHOP], undefined);
    assert.equal("ids" in s, false, "o registro é desta casa: não vai no arquivo");
    // uma versão de antes da troca: volta na lista de agora, pelo mesmo registro
    // (ela sai na primeira gravação da volta; num computador lento, a lista já traz uma do meio do preparo, sem as notas)
    const hadBefore = ({ name }) => { const d = JSON.parse(fs.readFileSync(path.join(stack.dirs.data, "versoes", name), "utf8")); return d.notas && d.notas[SHOP] && d.ids; };
    const stale = await waitFor(async () => (await c.call("resolvia/versions/list")).find(hadBefore), { what: "uma versão com o id de antes" });
    await c.call("resolvia/versions/restore", { name: stale.name });
    const v = await kept();
    assert.deepEqual([v.notas[SHOPPING], v.notas[SHOP], v.prefs.app.list_order], [{ pilhas: "As de sempre" }, undefined, [SHOPPING, NEW_ONE]]);
  });

  it("uma lista apagada e outra criada não trocam os dados", async () => {
    await stack.removeList(NEW_ONE);
    await stack.addList({ entity_id: "todo.viagem", name: "Viagem", features: 127 });
    await waitFor(async () => (await c.call("resolvia/bootstrap")).states["todo.viagem"], { what: "a lista nova" });
    await new Promise((r) => setTimeout(r, 1500));
    const p = await c.call("resolvia/prefs/get");
    assert.equal(p.lists["todo.viagem"], undefined);
    assert.equal(p.lists[NEW_ONE].name, "Minha Casa", "o que era da apagada fica guardado");
  });
});
