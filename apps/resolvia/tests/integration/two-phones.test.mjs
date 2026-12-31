// Dois celulares na mesma casa, com as funções de verdade da tela (save.js) e do servidor. RE-F01: o Salvar manda só o que a pessoa mudou (as
// notas da Ana sumiam quando o Beto, com a mesma tarefa aberta, mudava o prazo); o mesmo campo mudado dos dois lados é dito antes de ir por cima.
// RE-F07: a tarefa apagada em outro aparelho deixa a janela aberta. RE-F04 e RE-F08: o Desfazer do Apagar devolve tudo o que a tarefa tinha. RE-F09:
// dois com o mesmo nome numa lista sem data. Pessoas e tarefas inventadas.
import { describe, it, before, after, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { Stack, waitFor } from "./_harness.mjs";
import { httpServer, json } from "../_helpers.mjs";
import { phone, disables } from "../_panel.mjs";

const HOME = "todo.casa";
const GOOGLE = "todo.google_tasks"; // prazo sem horário
const SHOPPING = "todo.shopping_list"; // sem data e sem notas: o app guarda os dois
const ALEXA = "todo.notas_da_assistente_to_do_list";
const JPG = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(300, 9), Buffer.from([0xff, 0xd9])]);
const ROOMS = [{ id: "sala", nome: "Sala", cor: "azul" }, { id: "cozinha", nome: "Cozinha" }, { id: "quarto", nome: "Quarto" }];
const ITEMS = [{ id: "tv_1", nome: "TV da sala", comodo: "sala" }, { id: "pia_1", nome: "Pia", comodo: "cozinha" }];
const KEY = "chave-inventada";

let stack, inv, ana, beto;
let n = 0;
const name = (x) => `${x} ${++n}`; // cada teste com a sua tarefa
const data = (days) => {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const photo = async () => (await (await fetch(`${stack.appUrl}/api/photo`, { method: "POST", body: JPG, headers: { "content-type": "image/jpeg" } })).json()).file;
/** Os dois celulares veem o item, com o que o app guarda dele. */
const theySee = async (itemList, summary, isValid = () => true) => {
  for (const c of [ana, beto]) await waitFor(() => c.item(itemList, summary) && isValid(c.item(itemList, summary)), { what: `${summary} à vista` });
  await Promise.all([ana.leTudo(), beto.leTudo()]);
};
const some = (itemList, summary) => waitFor(() => !ana.item(itemList, summary) && !beto.item(itemList, summary), { what: `${summary} some` });
/** Põe uma tarefa pela janela da Nova tarefa. */
const newOne = async (c, itemList, summary, fields = {}) => {
  c._openAdd(itemList);
  c._setForm({ summary, ...fields });
  await c._saveItem();
  assert.equal(c._sheet, null, c.aviso);
  await theySee(itemList, summary);
};
const kept = (c, itemList, summary) => ({ pontos: c._rawPoints(itemList, summary), comodos: c._roomIdsOf(itemList, summary), equips: c._equipIdsOf(itemList, summary), quem: c._externalRaw(itemList, summary), fotos: c._photosOf(itemList, summary), regra: c._ruleFor(itemList, c.item(itemList, summary)) && c._ruleSpec(c._ruleFor(itemList, c.item(itemList, summary))) });
const clean = (c) => {
  c.pedidos.length = 0;
  c.toasts.length = 0;
  c.undos.length = 0;
  c.janela.length = 0;
};
const didSend = (c) => c.pedidos.map(([t]) => t).filter((t) => !/\/(get|list)$/.test(t));

before(async () => {
  inv = await httpServer((req, res) => {
    if (req.url === "/api/integracao/comodos") return json(res, 200, { versao: "1.15.0", comodos: ROOMS });
    if (req.url === "/api/integracao/itens") return json(res, 200, { itens: ITEMS });
    json(res, 404, { error: "Not found" });
  });
  stack = new Stack({ fakeEnv: { FAKE_HA_EXTRA: "1" } });
  stack.writeShare("inventario/integracao.json", { url: inv.url, chave: KEY, versao: "1.15.0" });
  await stack.start();
  const c = await stack.client();
  await c.call("resolvia/prefs/set_app", { prefs: { points_on: true, rooms_on: true, equips_on: true, ext_on: true, repeat_on: true } });
  await waitFor(async () => ((await c.call("resolvia/rooms/get")).itens || []).length, { what: "os cômodos do InventarIA" });
  const allLists = [HOME, GOOGLE, SHOPPING, ALEXA, "todo.sem_novos"];
  [ana, beto] = [await phone(stack.appUrl, allLists), await phone(stack.appUrl, allLists)];
  await waitFor(() => ana.item(HOME, "Passar pano na casa") && beto.item(SHOPPING, "Pão"), { what: "as listas nos dois" });
});
after(async () => {
  disables();
  if (stack) await stack.stop();
  if (inv) await inv.close();
});
beforeEach(() => {
  for (const c of [ana, beto]) {
    c._sheet = null;
    c._form = null;
    c._sel = null;
    c.recusa = null;
    c._movendo = null;
    clean(c);
  }
});

describe("2.175.0: a mesma tarefa aberta em dois celulares (RE-F01)", () => {
  it("as notas de um e o prazo do outro: ficam os dois, e só vai o que cada um mudou", async () => {
    const t = name("Chamar o encanador");
    await newOne(ana, HOME, t, { description: "O da rua de baixo" });
    for (const c of [ana, beto]) c.edits(HOME, t);
    ana._setForm({ description: "O da rua de baixo. 99999-0000, depois das 14h" });
    await ana._saveItem();
    assert.equal(ana._sheet, null);
    beto._setForm({ date: data(3) });
    clean(beto);
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    assert.deepEqual(beto.pedidos.filter(([s]) => s === "update_item").map(([, d]) => Object.keys(d).sort()), [["due_date", "item"]], "só o prazo");
    await theySee(HOME, t, (i) => i.due === data(3));
    assert.equal(ana.item(HOME, t).description, "O da rua de baixo. 99999-0000, depois das 14h", "o telefone que a Ana escreveu fica");
  });

  it("o mesmo campo mudou dos dois lados: a janela diz o que há lá e nada vai; o outro toque grava o seu", async () => {
    const t = name("Regar a horta");
    await newOne(ana, HOME, t, { description: "De manhã" });
    for (const c of [ana, beto]) c.edits(HOME, t);
    ana._setForm({ description: "Só de noite" });
    await ana._saveItem();
    await theySee(HOME, t, (i) => i.description === "Só de noite");
    beto._setForm({ description: "Dia sim, dia não" });
    clean(beto);
    await beto._saveItem();
    assert.equal(beto._sheet, "item", "a janela continua aberta");
    assert.equal(beto.aviso, "Também mudou em outro aparelho. Observações: “Só de noite”. Para ficar com o seu, salve de novo.");
    assert.equal(beto._form.description, "Dia sim, dia não");
    assert.deepEqual(didSend(beto), [], "nada foi gravado");
    await beto._saveItem();
    assert.equal(beto._sheet, null);
    await theySee(HOME, t, (i) => i.description === "Dia sim, dia não");
  });

  it("cada campo diz o que mudou no outro aparelho: o nome, o prazo, a repetição, os pontos, o cômodo, o equipamento e quem faz", async () => {
    const t = name("Limpar a cozinha");
    await newOne(ana, HOME, t);
    ana.edits(HOME, t);
    beto.edits(HOME, t);
    ana._setForm({ date: data(1), rmodo: "semana", rdias: [1], points: 10, rooms: ["cozinha"], ext: "Eletricista" });
    await ana._saveItem();
    assert.equal(ana._sheet, null, ana.aviso);
    await theySee(HOME, t, (i) => i.due);
    beto._setForm({ date: data(5), rmodo: "mes", rdia: 5, points: 20, rooms: ["quarto"], ext: true, description: "Com calma" });
    await beto._saveItem();
    const says = beto.aviso;
    assert.match(says, /^Também mudou em outro aparelho\. Prazo: Amanhã[^;]*; Repete: toda segunda; Pontos: 10; Cômodo: Cozinha; Quem faz: Eletricista\. Para ficar com o seu, salve de novo\.$/);
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    await theySee(HOME, t, (i) => i.due === data(5));
    assert.deepEqual(kept(ana, HOME, t), { pontos: 20, comodos: ["quarto"], equips: [], quem: true, fotos: [], regra: { tipo: "mes", dia: 5 } });
    // tirado lá: «nenhum», «sem prazo», «não», «Nós mesmos»; o equipamento escolhido lá é dito no lugar do cômodo
    ana.edits(HOME, t);
    beto.edits(HOME, t);
    ana._setForm({ summary: `${t} toda`, date: null, rmodo: "nao", points: 0, ext: null, rooms: [], equips: ["pia_1"] });
    await ana._saveItem();
    assert.equal(ana._sheet, null, ana.aviso);
    await theySee(HOME, `${t} toda`, (i) => !i.due);
    beto._setForm({ summary: `${t} e a sala`, date: data(2), rmodo: "depois", repeat: 7, points: 5, ext: "Ana", rooms: ["sala"] });
    await beto._saveItem();
    assert.equal(beto.aviso, `Também mudou em outro aparelho. Tarefa: “${t} toda”; Prazo: sem prazo; Repete: não; Pontos: nenhum; Equipamento: Pia; Quem faz: Nós mesmos. Para ficar com o seu, salve de novo.`);
    // mudou de novo enquanto ele lia: é dito de novo
    ana.edits(HOME, `${t} toda`);
    ana._setForm({ points: 30 });
    await ana._saveItem();
    await beto._saveItem();
    assert.match(beto.aviso, /Pontos: 30/);
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    await theySee(HOME, `${t} e a sala`);
    assert.deepEqual(kept(ana, HOME, `${t} e a sala`), { pontos: 5, comodos: ["sala"], equips: [], quem: "Ana", fotos: [], regra: { days: 7 } });
  });

  it("renomeada num, mudada no outro: o que o app guarda pelo nome vai para o nome que ficou", async () => {
    const t = name("Podar a roseira");
    await newOne(ana, HOME, t, { points: 5, rooms: ["sala"] });
    for (const c of [ana, beto]) c.edits(HOME, t);
    ana._setForm({ summary: `${t} do quintal` });
    await ana._saveItem();
    await theySee(HOME, `${t} do quintal`);
    beto._setForm({ points: 15 });
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    await theySee(HOME, `${t} do quintal`);
    assert.deepEqual(kept(ana, HOME, `${t} do quintal`), { pontos: 15, comodos: ["sala"], equips: [], quem: null, fotos: [], regra: null });
    assert.equal(ana._rawPoints(HOME, t), 0, "nada fica com o nome de antes");
  });

  it("com outra de mesmo nome na lista, renomear uma não tira o que é da que ficou", async () => {
    const t = name("Ligar para a oficina");
    await newOne(ana, HOME, t, { points: 5, rooms: ["sala"], equips: ["tv_1"], ext: "Mecânico" });
    await newOne(ana, HOME, t);
    ana.edits(HOME, t);
    ana._setForm({ summary: `${t} amanhã` });
    await ana._saveItem();
    assert.equal(ana._sheet, null, ana.aviso);
    await theySee(HOME, `${t} amanhã`);
    const had = { pontos: 5, comodos: ["sala"], equips: ["tv_1"], quem: "Mecânico", fotos: [], regra: null };
    assert.ok(ana.item(HOME, t), "a outra continua na lista");
    assert.deepEqual(kept(ana, HOME, t), had, "a que ficou continua com o que era dela");
    assert.deepEqual(kept(ana, HOME, `${t} amanhã`), had, "e a de nome novo leva também");
  });

  it("levar uma para outra lista também não tira o que é da outra de mesmo nome; levada a última, nada fica", async () => {
    const t = name("Regar a horta");
    await newOne(ana, HOME, t, { points: 5, rooms: ["sala"], equips: ["tv_1"], ext: "Jardineiro" });
    await newOne(ana, HOME, t);
    const had = { pontos: 5, comodos: ["sala"], equips: ["tv_1"], quem: "Jardineiro", fotos: [], regra: null };
    for (const left of [had, { pontos: 0, comodos: [], equips: [], quem: null, fotos: [], regra: null }]) {
      ana.edits(HOME, t);
      ana._setForm({ target: GOOGLE });
      await ana._saveItem();
      assert.equal(ana._sheet, null, ana.aviso);
      await waitFor(async () => (await ana.leTudo(), JSON.stringify(kept(ana, HOME, t)) === JSON.stringify(left)), { what: "o que ficou na lista" });
      await theySee(GOOGLE, t);
      assert.deepEqual(kept(ana, GOOGLE, t), had, "a levada leva tudo");
    }
  });

  it("numa lista que não guarda prazo nem notas, renomear uma deixa os da outra de mesmo nome", async () => {
    const t = name("Leite");
    await newOne(ana, SHOPPING, t, { date: data(3), description: "Do integral" });
    await ana.hass.callService("todo", "add_item", { item: t }, { entity_id: SHOPPING });
    await waitFor(() => ana._items.get(SHOPPING).filter((i) => i.summary === t).length === 2, { what: "os dois" });
    ana.edits(SHOPPING, t);
    ana._setForm({ summary: `${t} em pó` });
    await ana._saveItem();
    assert.equal(ana._sheet, null, ana.aviso);
    await theySee(SHOPPING, `${t} em pó`);
    for (const n of [t, `${t} em pó`]) assert.deepEqual([ana.item(SHOPPING, n).due, ana.item(SHOPPING, n).description], [data(3), "Do integral"], n);
  });

  it("quem não faz a tarefa (o Dividir) acompanha o nome novo e a outra lista, e volta no Desfazer", async () => {
    const t = name("Varrer o quintal");
    const no = (c, list, summary) => c._stored("nao_faz", list, summary);
    await newOne(ana, HOME, t);
    await ana._storesInTasks("nao_faz", [{ entity_id: HOME, summary: t, valor: ["Davi"] }], "quem não faz");
    await theySee(HOME, t);
    beto.edits(HOME, t);
    beto._setForm({ summary: `${t} todo` });
    await beto._saveItem();
    await theySee(HOME, `${t} todo`);
    assert.deepEqual([no(ana, HOME, `${t} todo`), no(ana, HOME, t)], [["Davi"], null], "o nome novo");
    beto.edits(HOME, `${t} todo`);
    beto._setForm({ target: GOOGLE });
    await beto._saveItem();
    await theySee(GOOGLE, `${t} todo`);
    assert.deepEqual(no(ana, GOOGLE, `${t} todo`), ["Davi"], "a outra lista");
    beto.edits(GOOGLE, `${t} todo`);
    await beto._deleteItem();
    await some(GOOGLE, `${t} todo`);
    await ana.leTudo();
    assert.equal(no(ana, GOOGLE, `${t} todo`), null, "apagada, nada fica");
    await beto.undos.at(-1).run();
    await theySee(GOOGLE, `${t} todo`);
    assert.deepEqual(no(ana, GOOGLE, `${t} todo`), ["Davi"], "o Desfazer");
  });

  it("os anexos se somam: o que cada um pôs fica, o que um tirou não volta", async () => {
    const t = name("Consertar o portão");
    const [a, b, c1, d] = [await photo(), await photo(), await photo(), await photo()];
    await newOne(ana, HOME, t, { photos: [a, b] });
    for (const c of [ana, beto]) c.edits(HOME, t);
    ana._setForm({ photos: [b, c1] }); // tirou o primeiro, pôs um
    await ana._saveItem();
    beto._setForm({ photos: [a, b, d] });
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    await ana.leTudo();
    assert.deepEqual([...kept(ana, HOME, t).fotos].sort(), [b, c1, d].sort());
  });

  it("nada mudou: fecha sem mandar nada", async () => {
    beto.edits(HOME, "Passar pano na casa");
    await beto._saveItem();
    assert.equal(beto._sheet, null);
    assert.deepEqual(didSend(beto), []);
    assert.deepEqual(beto.toasts, []);
  });
});

describe("2.175.0: a tarefa que outro aparelho apagou (RE-F07)", () => {
  it("a janela fica aberta com tudo o que foi escrito, e o Adicionar de novo põe a tarefa com isso", async () => {
    const t = name("Pintar a parede");
    await newOne(ana, HOME, t, { points: 5 });
    beto.edits(HOME, t);
    beto._setForm({ description: "Tinta azul", date: data(4) });
    ana.edits(HOME, t);
    await ana._deleteItem();
    await some(HOME, t);
    await beto._saveItem();
    assert.equal(beto._sheet, "item");
    assert.equal(beto._form.sumiu, "item");
    assert.deepEqual([beto._form.summary, beto._form.description, beto._form.date, beto._form.points], [t, "Tinta azul", data(4), 5]);
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    await theySee(HOME, t, (i) => i.description === "Tinta azul" && i.due === data(4));
    assert.equal(kept(ana, HOME, t).pontos, 5);
  });

  it("apagada e desfeita no outro (a chave é outra): o Salvar acha pelo nome", async () => {
    const t = name("Lavar o tapete");
    await newOne(ana, HOME, t);
    beto.edits(HOME, t);
    const before = beto._form.key;
    ana.edits(HOME, t);
    await ana._deleteItem();
    await some(HOME, t);
    await ana.undos.at(-1).run();
    await theySee(HOME, t);
    assert.notEqual(beto.item(HOME, t).uid, before);
    beto._setForm({ description: "Com sabão neutro" });
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    await theySee(HOME, t, (i) => i.description === "Com sabão neutro");
  });

  it("a lista saiu do Home Assistant: a janela diz, e o item vai para outra lista", async () => {
    await stack.addList({ entity_id: "todo.viagem", name: "Viagem", features: 127, items: ["Fazer as malas"] });
    await waitFor(() => beto._list("todo.viagem"), { what: "a lista nova" });
    await beto.hass.connection.subscribeMessage((m) => beto._setItems("todo.viagem", (m && m.items) || []), { type: "todo/item/subscribe", entity_id: "todo.viagem" });
    await waitFor(() => beto.item("todo.viagem", "Fazer as malas"), { what: "o item da lista nova" });
    beto.edits("todo.viagem", "Fazer as malas");
    beto._setForm({ description: "Levar o casaco" });
    await stack.removeList("todo.viagem");
    await waitFor(() => !beto._list("todo.viagem"), { what: "a lista sai" });
    await beto._saveItem();
    assert.equal(beto._form.sumiu, "lista");
    assert.notEqual(beto._form.target, "todo.viagem");
    beto._setForm({ target: HOME });
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    await theySee(HOME, "Fazer as malas", (i) => i.description === "Levar o casaco");
  });
});

describe("2.175.0: o Desfazer do Apagar devolve tudo (RE-F04 e RE-F08)", () => {
  const full = async (t) => {
    const file = await photo();
    await newOne(ana, HOME, t, { description: "De tarde", date: data(2), rmodo: "depois", repeat: 3, points: 10, equips: ["tv_1"], ext: "Eletricista", photos: [file] });
    return { pontos: 10, comodos: ["sala"], equips: ["tv_1"], quem: "Eletricista", fotos: [file], regra: { days: 3 } };
  };

  it("uma: a repetição, os pontos, o equipamento, quem faz, o anexo, as notas e o prazo voltam", async () => {
    const t = name("Regar as plantas");
    const everything = await full(t);
    assert.deepEqual(kept(beto, HOME, t), everything);
    beto.edits(HOME, t);
    await beto._deleteItem();
    assert.deepEqual([beto._sheet, beto.toasts.at(-1), beto.undos.at(-1).label], [null, "Tarefa apagada", "Desfazer"]);
    await some(HOME, t);
    // no servidor não fica nada (a próxima com o mesmo nome nasce sem os pontos e a foto desta)
    await waitFor(async () => (await ana.leTudo(), !ana._photosOf(HOME, t).length), { what: "o que era dela sai" });
    assert.equal(ana._rawPoints(HOME, t), 0);
    assert.ok(!ana._rules.some((r) => r.summary === t), "a repetição também sai");
    await beto.undos.at(-1).run();
    await theySee(HOME, t);
    await waitFor(() => ana._ruleFor(HOME, ana.item(HOME, t)), { what: "a repetição de volta" });
    assert.deepEqual(kept(ana, HOME, t), everything);
    assert.deepEqual([ana.item(HOME, t).description, ana.item(HOME, t).due], ["De tarde", data(2)]);
  });

  it("várias, de duas listas: todas voltam com o que tinham; a concluída volta concluída", async () => {
    const [a, b, c1] = [name("Trocar a lâmpada"), name("Pagar o condomínio"), name("Lavar o carro")];
    const everything = await full(a);
    await newOne(ana, GOOGLE, b, { points: 5 });
    await newOne(ana, HOME, c1);
    const done = beto.item(HOME, c1);
    await beto._toggle(beto._list(HOME), done);
    await waitFor(() => !beto.item(HOME, c1), { what: "concluída" });
    const rows = [[HOME, a], [GOOGLE, b]].map(([l, s]) => ({ l: beto._list(l), i: beto.item(l, s) }));
    rows.push({ l: beto._list(HOME), i: beto._items.get(HOME).find((i) => i.uid === done.uid) });
    beto._bsel = { keys: new Set() };
    await beto._deleteSel(rows);
    assert.deepEqual([beto.toasts.at(-1), beto._bsel], ["3 tarefas apagadas", null]);
    await some(HOME, a);
    await beto.undos.at(-1).run();
    await theySee(HOME, a);
    await theySee(GOOGLE, b);
    assert.deepEqual(kept(ana, HOME, a), everything);
    assert.equal(kept(ana, GOOGLE, b).pontos, 5);
    await waitFor(() => beto._items.get(HOME).some((i) => i.summary === c1 && i.status === "completed"), { what: "a concluída volta concluída" });
  });
});

describe("2.175.0: dois com o mesmo nome numa lista sem data (RE-F09)", () => {
  it("o Adicionar diz que os dois dividem o prazo e as observações, e o outro toque adiciona assim mesmo", async () => {
    const t = name("Pão integral");
    await newOne(ana, SHOPPING, t, { description: "um", date: data(1) });
    beto._openAdd(SHOPPING);
    beto._setForm({ summary: t.toUpperCase(), description: "dois", date: data(7) });
    clean(beto);
    await beto._saveItem();
    assert.equal(beto.aviso, `Já há “${t}” em Lista de compras. Com o mesmo nome, mudar o prazo e as observações de um muda também o outro. Mude o nome ou toque em Adicionar de novo.`);
    assert.deepEqual([beto._sheet, didSend(beto)], ["item", []]);
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
  });

  it("sem prazo nem notas em nenhum dos dois, ou numa lista que guarda os dela: nada a dizer", async () => {
    beto._openAdd(SHOPPING);
    beto._setForm({ summary: "Pão" });
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    beto._openAdd(HOME);
    beto._setForm({ summary: "Passar pano na casa", description: "a sala", date: data(1) });
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
  });

  it("no Editar, o nome que já existe também; o Mover diz o da lista para onde vai", async () => {
    const [a, b] = [name("Queijo minas"), name("Queijo prato")];
    await newOne(ana, SHOPPING, a, { date: data(1) });
    await newOne(ana, SHOPPING, b);
    beto.edits(SHOPPING, b);
    beto._setForm({ summary: a });
    await beto._saveItem();
    assert.equal(beto.aviso, `Já há “${a}” em Lista de compras. Com o mesmo nome, mudar o prazo de um muda também o outro. Mude o nome ou toque em Salvar de novo.`);
    beto._closeSheet();
    await newOne(ana, HOME, a, { description: "meia cura" });
    beto.edits(HOME, a);
    beto._setForm({ target: SHOPPING });
    await beto._saveItem();
    assert.match(beto.aviso, /mudar o prazo e as observações de um muda também o outro\. Mude o nome ou toque em Mover de novo\.$/);
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    assert.equal(beto.toasts.at(-1), "Movido para Lista de compras");
  });
});

describe("os Apagados com duas do mesmo nome", () => {
  it("Trazer de volta uma: as que não voltaram continuam lá", async () => {
    const t = name("Ligar para a mãe");
    const c = await stack.client();
    const deleted = async () => (await c.call("resolvia/apagados/list")).filter((x) => x.item.summary === t);
    for (const n of [2, 9, 16]) await newOne(ana, HOME, t, { date: data(n) });
    for (const n of [2, 9, 16]) await ana._deletes(ana._list(HOME), [ana._items.get(HOME).find((i) => i.summary === t && i.due === data(n))]);
    await some(HOME, t);
    assert.deepEqual((await deleted()).map((x) => x.item.due), [data(16), data(9), data(2)]);
    const [, , older] = await deleted();
    assert.equal(await ana._givesBack({ ...older, l: ana._list(HOME) }), true);
    await theySee(HOME, t, (i) => i.due === data(2));
    assert.deepEqual((await deleted()).map((x) => x.item.due), [data(16), data(9)]);
  });
});

describe("2.175.0: mover leva tudo", () => {
  it("pelo Editar: para outra lista, com a repetição, os pontos, o equipamento, quem faz e o anexo", async () => {
    const t = name("Comprar tinta");
    const file = await photo();
    await newOne(ana, HOME, t, { description: "Branca", date: data(2), time: "10:00", rmodo: "depois", repeat: 7, points: 10, equips: ["tv_1"], ext: true, photos: [file] });
    beto.edits(HOME, t);
    beto._setForm({ target: GOOGLE, description: "Branca, fosca" });
    await beto._saveItem();
    assert.equal(beto._sheet, null, beto.aviso);
    assert.equal(beto.toasts.at(-1), "Movido para Google Tasks");
    await some(HOME, t);
    await theySee(GOOGLE, t, (i) => i.description === "Branca, fosca" && i.due === data(2));
    await waitFor(() => ana._ruleFor(GOOGLE, ana.item(GOOGLE, t)), { what: "a repetição lá" });
    assert.deepEqual(kept(ana, GOOGLE, t), { pontos: 10, comodos: ["sala"], equips: ["tv_1"], quem: true, fotos: [file], regra: { days: 7 } });
  });

  it("vários pelo Selecionar; sem conexão no meio, o aviso diz quantos foram e o outro Mover completa sem pôr em dobro", async () => {
    const [a, b, c1] = [name("Separar o lixo"), name("Lavar a louça"), name("Dobrar a roupa")];
    for (const t of [a, b, c1]) await newOne(ana, HOME, t, { points: 5 });
    const chooses = () => (beto._sel = { listId: HOME, keys: new Set([a, b, c1].map((t) => beto.item(HOME, t)).filter(Boolean).map((i) => i.uid)) });
    chooses();
    let occasion = 0;
    beto.recusa = (kind) => (kind === "add_item" && ++occasion === 2 ? "perdeu" : null); // o segundo entra, e a resposta se perde
    await beto._moveSelected(GOOGLE);
    assert.match(beto.toasts.at(-1), /^1 de 3 tarefas movidas para Google Tasks\. O Home Assistant não respondeu/);
    beto.recusa = null;
    await some(HOME, a);
    await waitFor(() => beto.item(GOOGLE, b), { what: "o que entrou sem a resposta" });
    chooses();
    await beto._moveSelected(GOOGLE);
    assert.equal(beto.toasts.at(-1), "2 tarefas movidas para Google Tasks");
    for (const t of [a, b, c1]) await theySee(GOOGLE, t);
    await some(HOME, c1);
    for (const t of [a, b, c1]) {
      assert.equal(ana._items.get(GOOGLE).filter((i) => i.summary === t).length, 1, `${t} uma vez só`);
      assert.equal(kept(ana, GOOGLE, t).pontos, 5);
    }
  });
});
