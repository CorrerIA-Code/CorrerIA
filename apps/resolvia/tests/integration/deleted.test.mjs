// O item apagado pelo app fica 30 dias nos Apagados, com o que era dele, e sai de lá quando volta; mudar de lista não apaga nada; o Criar backup
// sozinho, ligado de início, cria um por semana.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Stack, waitFor, items } from "./_harness.mjs";

const HOME = "todo.casa";
const svc = (service, service_data, entity_id = HOME) => ({ domain: "todo", service, service_data, target: { entity_id } });

describe("2.183.0: os Apagados e o backup sozinho", () => {
  let stack;
  let c;
  const finds = async (summary, id = HOME) => (await items(c, id)).find((i) => i.summary === summary);
  const deleted = async () => (await c.call("resolvia/apagados/list")).map((x) => x.item.summary);
  const newOne = async (summary, extra = {}) => {
    await c.call("call_service", svc("add_item", { item: summary, ...extra }));
    return (await finds(summary)).uid;
  };

  before(async () => {
    stack = await new Stack().start();
    c = await stack.client({ "x-remote-user-id": "u-ana", "x-remote-user-display-name": "Ana" });
    await c.call("resolvia/prefs/set_app", { prefs: { points_on: true, rooms_on: true, equips_on: true, repeat_on: true } });
  });
  after(() => stack && stack.stop());

  it("apagado: guarda o prazo, os pontos, o cômodo, o equipamento, quem faz e a repetição; de volta, sai", async () => {
    const uid = await newOne("Trocar o filtro", { due_date: "2027-01-10" });
    const src = { entity_id: HOME, summary: "Trocar o filtro" };
    await c.call("resolvia/points/set", { ...src, points: 5 });
    await c.call("resolvia/rooms/set", { ...src, room: "sala" });
    await c.call("resolvia/equips/set", { ...src, equip: "tv_1" });
    await c.call("resolvia/external/set", { ...src, value: "Loja X" });
    await c.call("resolvia/tarefa/set", { campo: "nao_faz", itens: [{ ...src, valor: ["Beto"] }] });
    await c.call("resolvia/recurring/set", { ...src, uid, tipo: "meses", cada: 6, dia: 10, desde: "2027-01" });
    await c.call("call_service", svc("remove_item", { item: [uid] }));
    const [x] = await c.call("resolvia/apagados/list");
    assert.deepEqual([x.lista, x.nome, x.item.summary, x.item.due], [HOME, "Casa", "Trocar o filtro", "2027-01-10"]);
    assert.deepEqual([x.tinha.points, x.tinha.rooms, x.tinha.equips, x.tinha.ext], [5, ["sala"], ["tv_1"], "Loja X"]);
    assert.deepEqual(x.tinha.nao, ["Beto"]);
    assert.deepEqual([x.tinha.regra.tipo, x.tinha.regra.cada, x.tinha.regra.dia, x.tinha.regra.desde], ["meses", 6, 10, "2027-01"]);
    assert.deepEqual(stack.guardado("apagados").itens.map((g) => g.id), [x.id]);
    await newOne("Trocar o filtro");
    assert.deepEqual(await deleted(), []);
  });

  it("duas com o mesmo nome: Trazer de volta uma deixa a outra nos Apagados, e a apagada com outra igual na lista também aparece", async () => {
    const summary = "Ligar para o dentista";
    const inList = async () => (await items(c, HOME)).filter((i) => i.summary === summary).map((i) => i.due);
    const inDeleted = async () => (await c.call("resolvia/apagados/list")).filter((x) => x.item.summary === summary);
    const uids = {};
    for (const due_date of ["2027-01-02", "2027-01-09"]) {
      await c.call("call_service", svc("add_item", { item: summary, due_date }));
      uids[due_date] = (await items(c, HOME)).find((i) => i.summary === summary && i.due === due_date).uid;
    }
    await c.call("call_service", svc("remove_item", { item: [uids["2027-01-02"]] }));
    assert.deepEqual((await inDeleted()).map((x) => x.item.due), ["2027-01-02"], "a outra continua na lista");
    await c.call("call_service", svc("remove_item", { item: [uids["2027-01-09"]] }));
    const [newer, older] = await inDeleted();
    assert.deepEqual([newer.item.due, older.item.due], ["2027-01-09", "2027-01-02"]);
    await c.call("call_service", { ...svc("add_item", { item: summary, due_date: "2027-01-02" }), volta: older.id });
    assert.deepEqual([await inList(), (await inDeleted()).map((x) => x.id)], [["2027-01-02"], [newer.id]]);
    await c.call("call_service", { ...svc("add_item", { item: summary, due_date: "2027-01-09" }), volta: newer.id });
    assert.deepEqual([(await inList()).sort(), await inDeleted()], [["2027-01-02", "2027-01-09"], []]);
  });

  it("só mudou de lista: nada nos Apagados; a que não estava na lista também não", async () => {
    const uid = await newOne("Levar o casaco");
    await c.call("call_service", { ...svc("remove_item", { item: [uid] }), fica: true });
    await waitFor(async () => !(await finds("Levar o casaco")), { what: "saiu da lista" });
    assert.deepEqual(await deleted(), []);
  });

  it("um pedido recusado pelo Home Assistant não guarda nada", async () => {
    await stack.addList({ entity_id: "todo.fixa", name: "Sem apagar", features: 5, items: ["Regar a horta"] });
    const { uid } = await waitFor(() => finds("Regar a horta", "todo.fixa").catch(() => null), { what: "a lista nova" });
    await assert.rejects(c.call("call_service", svc("remove_item", { item: [uid] }, "todo.fixa")));
    assert.deepEqual(await deleted(), []);
  });

  it("Começar do zero esvazia os Apagados", async () => {
    const uid = await newOne("Lavar o carro");
    await c.call("call_service", svc("remove_item", { item: [uid] }));
    assert.deepEqual(await deleted(), ["Lavar o carro"]);
    await c.call("resolvia/data/erase");
    assert.deepEqual(await deleted(), []);
  });
});

describe("2.185.0: Criar backup sozinho, ligado de início", () => {
  const zips = (s) => {
    const folder = path.join(s.dirs.share, "resolvia");
    return fs.existsSync(folder) ? fs.readdirSync(folder).filter((f) => f.endsWith(".zip")) : [];
  };
  const waits = (ms) => new Promise((r) => setTimeout(r, ms));
  const put = (c, backup_auto) => c.call("resolvia/prefs/set_app", { prefs: { backup_auto } });

  it("sem ninguém mexer, sai um, e só um na semana; desligado, nenhum; ligado de novo, na hora", async () => {
    const s = await new Stack({ appEnv: { RESOLVIA_BACKUP_MS: "150" } }).start(); // olha a cada 150 ms, e não de hora em hora
    try {
      await waitFor(() => zips(s).length === 1, { what: "o backup da semana" });
      await waits(600);
      assert.equal(zips(s).length, 1);
      const c = await s.client();
      assert.equal("backup_auto" in (await c.call("resolvia/prefs/get")).app, false, "nada guardado: é como ele começa");
      assert.equal((await put(c, false)).app.backup_auto, false);
      fs.rmSync(path.join(s.dirs.share, "resolvia", zips(s)[0]));
      await waits(600);
      assert.equal(zips(s).length, 0);
      assert.equal("backup_auto" in (await put(c, null)).app, false);
      await waitFor(() => zips(s).length === 1, { what: "o backup, ao ligar" });
    } finally {
      await s.stop();
    }
  });

  it("com menos de 2 GB livres na pasta share, espera e diz por quê; o Criar backup do botão vale", async () => {
    const s = await new Stack({ appEnv: { RESOLVIA_BACKUP_MS: "150", RESOLVIA_LIVRE: "1.9e9" } }).start();
    try {
      const notice = /WARN.* Backup sozinho: falta espaço livre na pasta share/;
      await s.app.waitLine(notice);
      await waitFor(() => s.app.count(notice) > 2, { what: "olhar de novo, para quando houver espaço" });
      const c = await s.client();
      const itemList = await c.call("resolvia/backups/list");
      assert.deepEqual([itemList.available, itemList.sem_espaco, itemList.backups, zips(s)], [true, true, [], []]);
      await c.call("resolvia/backups/create");
      assert.equal(zips(s).length, 1);
    } finally {
      await s.stop();
    }
  });

  it("com uma lista fora do ar, o sozinho espera por ela até um dia; o botão não, e os dois dizem qual ficou de fora", async () => {
    const s = await new Stack({ fakeEnv: { FAKE_HA_EXTRA: "1" }, appEnv: { RESOLVIA_BACKUP_MS: "20" } }).start(); // o CalDAV não responde
    try {
      await waitFor(() => zips(s).length === 1, { what: "o backup, depois das 24 vezes" });
      assert.ok(s.app.count(/WARN.* Backup: todo\.caldav ficou de fora/) >= 25);
      const c = await s.client();
      const made = await c.call("resolvia/backups/create");
      assert.deepEqual(made.fora, ["CalDAV"]);
      const snap = await (await fetch(`${s.appUrl}/api/export/json`)).json();
      assert.deepEqual([snap.listas_fora, snap.lists.find((l) => l.entity_id === "todo.caldav").items], [["CalDAV"], []]);
      const back = await c.call("resolvia/backups/restore", { name: made.name });
      assert.deepEqual([back.fora, back.faltou, back.added], [["CalDAV"], [], 0]);
    } finally {
      await s.stop();
    }
  });

  it("com a casa vazia, nenhum; com o primeiro item, sim", async () => {
    const s = await new Stack().start();
    try {
      const c = await s.client();
      for (const id of [HOME, "todo.notas_da_assistente_shopping_list", "todo.notas_da_assistente_to_do_list", "todo.alertas_dos_aparelhos_problem_list"]) {
        const uids = (await items(c, id)).map((i) => i.uid);
        if (uids.length) await c.call("call_service", svc("remove_item", { item: uids }, id));
      }
      await put(c, null);
      await waits(500);
      assert.deepEqual(zips(s), []);
      await c.call("call_service", svc("add_item", { item: "Comprar pão" }));
      await put(c, null);
      await waitFor(() => zips(s).length === 1, { what: "o primeiro backup" });
    } finally {
      await s.stop();
    }
  });
});
