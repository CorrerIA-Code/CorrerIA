// A janela só fecha depois do sim do servidor. Sem conexão (ou com o Home Assistant fora), ela fica aberta com tudo o que a pessoa escreveu e o
// motivo; outro toque tenta de novo, sem pôr em dobro o que já entrou. Vale para o Adicionar, o Adicionar e abrir outro, o Salvar, o Mover, o
// Revisar a lista, o Alterar, a Nova lista e o Personalizar; e para o Apagar e o Desfazer. Com as funções de verdade da tela (save.js) e do
// servidor. Tarefas inventadas.
import { describe, it, before, after, beforeEach } from "node:test";
import assert from "node:assert/strict";
import fs from "../_source.mjs";
import path from "node:path";
import { Stack, waitFor } from "./_harness.mjs";
import { httpServer, json } from "../_helpers.mjs";
import { phone, disables } from "../_panel.mjs";
import { NO_CONNECTION, NO_ANSWER, parseDue } from "../../frontend/src/helpers/util.js";

const HOME = "todo.casa";
const GOOGLE = "todo.google_tasks";
const JPG = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(300, 9), Buffer.from([0xff, 0xd9])]);
const noNetwork = () => Object.assign(new Error(NO_CONNECTION), { code: "disconnected" });
const refused = () => new Error("Não foi desta vez");
/** Só estes pedidos caem (a vez conta a partir de 1; sem ela, todos). */
const falls = (kind, error = noNetwork, occasion = 0) => {
  let k = 0;
  return (x) => (x === kind && (!occasion || ++k === occasion) ? (error === "perdeu" ? error : error()) : null);
};

let stack, inv, c;
let n = 0;
const name = (x) => `${x} ${++n}`;
const data = (days) => {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const photo = async () => (await (await fetch(`${stack.appUrl}/api/photo`, { method: "POST", body: JPG, headers: { "content-type": "image/jpeg" } })).json()).file;
const times = (itemList, t) => c._items.get(itemList).filter((i) => i.summary === t).length;
const comes = (itemList, t) => waitFor(() => c.item(itemList, t), { what: `${t} à vista` });
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
const newOne = async (itemList, summary, fields = {}) => {
  c._openAdd(itemList);
  c._setForm({ summary, ...fields });
  await c._saveItem();
  assert.equal(c._sheet, null, c.aviso);
  await comes(itemList, summary);
};
const didSend = (kind) => c.pedidos.filter(([x]) => x === kind).map(([, d]) => d);

const error = console.error;
before(async () => {
  console.error = () => {}; // o console da tela, com cada pedido que este teste derruba
  inv = await httpServer((req, res) => {
    if (req.url === "/api/integracao/comodos") return json(res, 200, { versao: "1.15.0", comodos: [{ id: "sala", nome: "Sala" }, { id: "cozinha", nome: "Cozinha" }] });
    if (req.url === "/api/integracao/itens") return json(res, 200, { itens: [{ id: "tv_1", nome: "TV da sala", comodo: "sala" }] });
    json(res, 404, { error: "Not found" });
  });
  stack = new Stack({ fakeEnv: { FAKE_HA_EXTRA: "1" } });
  stack.writeShare("inventario/integracao.json", { url: inv.url, chave: "chave-inventada", versao: "1.15.0" });
  stack.writeShare("cronologia/integracao.json", { app: "CronologIA", versao: "1.40.0", gravado_em: new Date().toISOString(), placar: { ativo: true, periodo: "semana", participantes: ["Ana", "Beto"], usuarios: { "user-ana": "Ana" } } }); // os pontos ligados
  await stack.start();
  const x = await stack.client();
  await x.call("resolvia/prefs/set_app", { prefs: { points_on: true, rooms_on: true, equips_on: true, ext_on: true, repeat_on: true, correria_on: true } });
  await waitFor(async () => ((await x.call("resolvia/rooms/get")).itens || []).length, { what: "os cômodos do InventarIA" });
  c = await phone(stack.appUrl, [HOME, GOOGLE, "todo.notas_da_assistente_shopping_list"]);
  await comes(HOME, "Passar pano na casa");
});
after(async () => {
  console.error = error;
  disables();
  if (stack) await stack.stop();
  if (inv) await inv.close();
});
beforeEach(() => {
  Object.assign(c, { _sheet: null, _form: null, _sel: null, _bsel: null, _movendo: null, recusa: null, tela: "", recusado: null });
  for (const k of ["pedidos", "toasts", "undos", "janela", "sheets"]) c[k].length = 0;
});

describe("2.175.0: o Adicionar espera o sim do servidor (RE-T01)", () => {
  it("enquanto o pedido anda, o botão gira e o segundo toque não manda de novo; só depois a janela fecha", async () => {
    const t = name("Teste com rede");
    let saw = null;
    c.recusa = (kind) => {
      if (kind === "add_item") {
        saw = [c._sheet, c._form.busy, c._form.summary];
        c._saveItem(); // o segundo toque
      }
      return null;
    };
    await newOne(HOME, t, { description: "com as notas" });
    assert.deepEqual(saw, ["item", "salvar", t]);
    await pause(150);
    assert.equal(times(HOME, t), 1);
    assert.deepEqual(c.janela, ["salvando", `salvo: ${t}`]);
    assert.deepEqual(c.toasts, ["Adicionado em Casa"], "quem está noutra tela ouve onde entrou");
  });

  it("sem conexão, tudo o que foi escrito fica, com o motivo; de novo, o item entra uma vez só, com tudo", async () => {
    const t = name("Teste sem rede");
    const file = await photo();
    const fields = { summary: t, description: "O telefone é 99999-0000", date: data(2), time: "14:00", points: 10, rooms: ["sala"], equips: ["tv_1"], ext: "Eletricista", photos: [file], rmodo: "depois", repeat: 7 };
    c._openAdd(HOME);
    c._setForm(fields);
    c.recusa = falls("add_item");
    await c._saveItem();
    assert.equal(c._sheet, "item");
    assert.equal(c.aviso, NO_CONNECTION);
    for (const [k, v] of Object.entries(fields)) assert.deepEqual(c._form[k], v, k);
    assert.equal(c._form.busy, "", "o botão para de girar");
    assert.deepEqual(c.toasts, [], "o aviso é o de dentro da janela");
    assert.equal(c.janela.at(-1), "não foi");
    c.recusa = null;
    await c._saveItem();
    assert.equal(c._sheet, null, c.aviso);
    await comes(HOME, t);
    assert.equal(times(HOME, t), 1);
    const due = parseDue(c.item(HOME, t).due);
    assert.deepEqual([due.date, due.time], [data(2), "14:00"]);
    assert.deepEqual([c._rawPoints(HOME, t), c._equipIdsOf(HOME, t), c._externalRaw(HOME, t), c._photosOf(HOME, t)], [10, ["tv_1"], "Eletricista", [file]]);
    await waitFor(() => c._ruleFor(HOME, c.item(HOME, t)), { what: "a repetição" });
  });

  it("o item entrou e a resposta se perdeu: o outro toque não põe em dobro", async () => {
    const t = name("Comprar gás");
    c._openAdd(HOME);
    c._setForm({ summary: t, points: 5 });
    c.recusa = falls("add_item", "perdeu");
    await c._saveItem();
    assert.deepEqual([c._sheet, c.aviso], ["item", NO_ANSWER]);
    // ainda sem conexão: a pergunta «já entrou?» também não vai, e nada é mandado no escuro
    c.recusa = (kind) => (["add_item", "todo/item/list"].includes(kind) ? noNetwork() : null);
    await c._saveItem();
    assert.deepEqual([c._sheet, c.aviso], ["item", NO_CONNECTION]);
    c.recusa = null;
    c.pedidos.length = 0;
    await c._saveItem();
    assert.equal(c._sheet, null, c.aviso);
    assert.deepEqual(didSend("add_item"), [], "já estava lá");
    await comes(HOME, t);
    assert.deepEqual([times(HOME, t), c._rawPoints(HOME, t)], [1, 5]);
  });

  it("quem fechou a janela no meio ouve pelo aviso de baixo, com o nome do item", async () => {
    const t = name("Ligar para o Beto");
    c._openAdd(HOME);
    c._setForm({ summary: t });
    c.recusa = (kind) => {
      if (kind !== "add_item") return null;
      c._closeSheet();
      return noNetwork();
    };
    await c._saveItem();
    assert.deepEqual(c.toasts, [`“${t}” não foi adicionado. ${NO_CONNECTION}`]);
    // e quando dá certo, onde entrou; a janela que abriu depois não é mexida
    c._openAdd(HOME);
    c._setForm({ summary: t });
    c.recusa = (kind) => {
      if (kind === "add_item") c._openAdd(GOOGLE, { summary: "outro" });
      return null;
    };
    await c._saveItem();
    assert.deepEqual([c.toasts.at(-1), c._form.summary, c._form.target], ["Adicionado em Casa", "outro", GOOGLE]);
  });

  it("o item entrou, os pontos e o anexo não: a janela passa a ser a dele e o Salvar manda só o que faltou", async () => {
    const t = name("Trocar o filtro");
    const file = await photo();
    c._openAdd(HOME);
    c._setForm({ summary: t, description: "o de carvão", date: data(1), points: 5, photos: [file], rooms: ["sala"] });
    c.recusa = (kind) => (["resolvia/points/set", "resolvia/photos/set"].includes(kind) ? refused() : null);
    await c._saveItem();
    assert.deepEqual([c._sheet, c._form.mode], ["item", "edit"]);
    assert.equal(c.aviso, `“${t}” foi adicionado. Faltou salvar os pontos e os anexos. Não foi desta vez`);
    await comes(HOME, t);
    c.recusa = null;
    c.pedidos.length = 0;
    await c._saveItem();
    assert.equal(c._sheet, null, c.aviso);
    assert.deepEqual([didSend("add_item").length, didSend("update_item").length, didSend("resolvia/rooms/set").length], [0, 0, 0]);
    assert.deepEqual([times(HOME, t), c._rawPoints(HOME, t), c._photosOf(HOME, t)], [1, 5, [file]]);
  });

  it("o anexo que ainda está indo é esperado; o que não foi segura a janela", async () => {
    const t = name("Guardar o recibo");
    const file = await photo();
    c._openAdd(HOME);
    c._setForm({ summary: t, photosBusy: 1 });
    setTimeout(() => c._setForm({ photos: [file], photosBusy: 0 }), 200);
    await c._saveItem();
    assert.equal(c._sheet, null, c.aviso);
    await comes(HOME, t);
    assert.deepEqual(c._photosOf(HOME, t), [file]);
    c._openAdd(HOME);
    c._setForm({ summary: `${t} b`, photosBusy: 1 });
    setTimeout(() => {
      c._salvando.faltou.push({ oque: "um anexo", porque: "O arquivo é grande demais (até 15 MB)." });
      c._setForm({ photosBusy: 0 });
    }, 100);
    await c._saveItem();
    assert.equal(c.aviso, "Faltou salvar um anexo. O arquivo é grande demais (até 15 MB).");
    assert.equal(times(HOME, `${t} b`), 0, "nada foi adicionado");
  });

  it("Adicionar e abrir outro: a janela fica, limpa, na mesma lista, no mesmo cômodo e com o mesmo equipamento", async () => {
    const t = name("Lavar o vidro");
    c._openAdd(HOME);
    c._setForm({ summary: t, description: "por dentro", points: 5, rooms: ["sala"], equips: ["tv_1"], photos: [await photo()] });
    await c._saveItem(true);
    const f = c._form;
    assert.deepEqual([c._sheet, f.mode, f.target, f.summary, f.description, f.points, f.photos, f.rooms, f.equips, f.busy], ["item", "add", HOME, "", "", 0, [], ["sala"], ["tv_1"], undefined]);
    assert.deepEqual([c.toasts, c.janela], [["Adicionado. Pode adicionar o próximo."], [`adicionado: ${t}`]]);
    await comes(HOME, t);
    // sem dar certo, ela não limpa
    c._setForm({ summary: `${t} b` });
    c.recusa = falls("add_item");
    await c._saveItem(true);
    assert.deepEqual([c._form.summary, c.aviso], [`${t} b`, NO_CONNECTION]);
  });

  it("sem o nome, ou sem uma lista que aceite itens novos: nada vai", async () => {
    c._openAdd(HOME);
    await c._saveItem();
    assert.equal(c.recusado, "summary");
    c._setForm({ summary: "Assembleia", target: "todo.avisos" });
    await c._saveItem();
    assert.equal(c.aviso, "Escolha uma lista que deixe adicionar.");
    assert.deepEqual(didSend("add_item"), []);
  });

  it("um erro do próprio app no meio não deixa o botão girando", async () => {
    try {
      c._openAdd(HOME);
      c._setForm({ summary: "Qualquer coisa" });
      c._put = async () => {
        throw new RangeError("quebrou");
      };
      await c._saveItem();
      assert.deepEqual([c._sheet, c._form.busy, c.aviso], ["item", "", "Não deu certo. Tente de novo."]);
    } finally {
      delete c._put;
    }
  });
});

describe("2.175.0: o Salvar, o Mover e o Apagar também", () => {
  it("o Salvar sem conexão deixa a janela com o que foi escrito; de novo, salva", async () => {
    const t = name("Pagar a internet");
    await newOne(HOME, t);
    c.edits(HOME, t);
    c._setForm({ description: "Vence dia 10", date: data(3) });
    c.recusa = falls("update_item");
    await c._saveItem();
    assert.deepEqual([c._sheet, c._form.description, c.aviso, c._form.busy], ["item", "Vence dia 10", NO_CONNECTION, ""]);
    c.recusa = null;
    await c._saveItem();
    assert.equal(c._sheet, null, c.aviso);
    await waitFor(() => c.item(HOME, t).description === "Vence dia 10", { what: "as notas" });
  });

  it("recusado pelo Home Assistant porque o item já saiu da lista: a janela diz que foi apagado", async () => {
    const t = name("Devolver o livro");
    await newOne(HOME, t);
    c.edits(HOME, t);
    c._setForm({ description: "na biblioteca" });
    const x = await stack.client();
    const uid = c._form.key;
    const itemList = c._items.get(HOME);
    await x.call("call_service", { domain: "todo", service: "remove_item", service_data: { item: [uid] }, target: { entity_id: HOME } });
    await waitFor(() => !c.item(HOME, t), { what: "sai da lista" });
    c._setItems(HOME, itemList); // a tela ainda não sabia
    c.recusa = falls("update_item", () => new Error("Unable to find to-do list item"));
    await c._saveItem();
    assert.deepEqual([c._sheet, c._form.sumiu], ["item", "item"]);
  });

  it("renomeada, com os pontos que não foram: o outro Salvar completa, e nada fica com o nome de antes", async () => {
    const t = name("Vacinar o gato");
    await newOne(HOME, t, { points: 5, rooms: ["sala"] });
    c.edits(HOME, t);
    c._setForm({ summary: `${t} e o cão`, points: 15 });
    c.recusa = (kind) => (["resolvia/points/set", "resolvia/place/move"].includes(kind) ? refused() : null);
    await c._saveItem();
    assert.equal(c.aviso, "Faltou salvar os pontos e o cômodo. Não foi desta vez");
    await comes(HOME, `${t} e o cão`);
    c.recusa = null;
    c.pedidos.length = 0;
    await c._saveItem();
    assert.equal(c._sheet, null, c.aviso);
    assert.deepEqual(didSend("update_item"), [], "o nome já tinha ido");
    await c.leTudo();
    assert.deepEqual([c._rawPoints(HOME, `${t} e o cão`), c._roomIdsOf(HOME, `${t} e o cão`), c._rawPoints(HOME, t), c._roomIdsOf(HOME, t)], [15, ["sala"], 0, []]);
  });

  it("o Mover que não tirou daqui: a janela diz, e o outro toque completa sem pôr em dobro lá", async () => {
    const t = name("Renovar o seguro");
    await newOne(HOME, t, { points: 5 });
    c.edits(HOME, t);
    c._setForm({ target: GOOGLE });
    c.recusa = falls("remove_item");
    await c._saveItem();
    assert.equal(c.aviso, `Já está em Google Tasks, mas não saiu daqui. ${NO_CONNECTION}`);
    await comes(GOOGLE, t);
    c.recusa = null;
    c.pedidos.length = 0;
    await c._saveItem();
    assert.equal(c._sheet, null, c.aviso);
    assert.deepEqual(didSend("add_item"), []);
    await waitFor(() => !c.item(HOME, t), { what: "sai de cá" });
    assert.deepEqual([times(GOOGLE, t), c._rawPoints(GOOGLE, t)], [1, 5]);
  });

  it("o Mover vários que não tirou daqui; e o que não moveu nenhum diz só o motivo", async () => {
    const [a, b] = [name("Varrer a calçada"), name("Podar a cerca")];
    for (const t of [a, b]) await newOne(HOME, t);
    const chooses = (...ts) => (c._sel = { listId: HOME, keys: new Set(ts.map((t) => c.item(HOME, t).uid)) });
    chooses(a, b);
    c.recusa = falls("add_item");
    await c._moveSelected(GOOGLE);
    assert.deepEqual([c.toasts.at(-1), c._sel], [NO_CONNECTION, null]);
    chooses(a);
    c.recusa = falls("remove_item");
    await c._moveSelected(GOOGLE);
    assert.equal(c.toasts.at(-1), `Já está em Google Tasks, mas não saiu daqui. ${NO_CONNECTION}`);
    await comes(GOOGLE, a);
    c.recusa = null;
    chooses(a, b);
    await c._moveSelected(GOOGLE);
    assert.equal(c.toasts.at(-1), "2 tarefas movidas para Google Tasks");
    await comes(GOOGLE, b);
    assert.deepEqual([times(GOOGLE, a), times(GOOGLE, b)], [1, 1]);
    // a lista escolhida não existe mais: nada
    c._sel = { listId: HOME, keys: new Set() };
    await c._moveSelected("todo.sumiu");
    assert.ok(c._sel);
  });

  it("o Apagar sem conexão: o item volta para a tela, com o motivo", async () => {
    const t = name("Jogar fora o sofá");
    await newOne(HOME, t);
    c.edits(HOME, t);
    c.recusa = falls("remove_item");
    await c._deleteItem();
    assert.deepEqual([c.toasts.at(-1), c.janela.at(-1)], [NO_CONNECTION, "não foi"]);
    assert.ok(c.item(HOME, t), "volta para a lista");
    // a que já não está mais lá: fecha
    c.edits(HOME, t);
    c._form.key = "outra";
    c._form.de = null;
    await c._deleteItem();
    assert.equal(c._sheet, null);
  });

  it("o Desfazer sem conexão continua à mão, e o outro toque devolve sem pôr em dobro", async () => {
    const [a, b] = [name("Limpar a calha"), name("Trocar a torneira")];
    await newOne(HOME, a, { points: 5 });
    await newOne(HOME, b, { points: 10 });
    const rows = [a, b].map((t) => ({ l: c._list(HOME), i: c.item(HOME, t) }));
    c._sel = { listId: HOME, keys: new Set(rows.map((x) => x.i.uid)) };
    await c._deleteSel(rows);
    assert.deepEqual([c.toasts.at(-1), c._sel], ["2 tarefas apagadas", null]);
    await waitFor(() => !c.item(HOME, a) && !c.item(HOME, b), { what: "saem" });
    c.recusa = falls("add_item", "perdeu", 2);
    await c.undos.at(-1).run();
    assert.deepEqual([c.toasts.at(-1), c.undos.at(-1).label], [`Voltaram 1 de 2. ${NO_ANSWER}`, "Desfazer"]);
    c.recusa = null;
    await comes(HOME, b);
    const notices = c.toasts.length;
    await c.undos.at(-1).run();
    assert.equal(c.toasts.length, notices, "deu certo: nada mais a dizer");
    assert.deepEqual([times(HOME, a), times(HOME, b), c._rawPoints(HOME, a), c._rawPoints(HOME, b)], [1, 1, 5, 10]);
    // voltou, mas os pontos não: é dito
    c.edits(HOME, a);
    await c._deleteItem();
    await waitFor(() => !c.item(HOME, a), { what: "sai de novo" });
    c.recusa = falls("resolvia/points/set", refused);
    await c.undos.at(-1).run();
    assert.equal(c.toasts.at(-1), `“${a}” voltou, mas faltou salvar os pontos.`);
  });
});

describe("2.175.0: as outras janelas que salvam", () => {
  const revise = (texts, extra = {}) => {
    c._openSheet("import", { step: "review", target: HOME, text: "", images: [], items: texts.map((text) => ({ text, on: true })), ...extra });
  };

  it("Revisar a lista: os que já entraram saem da revisão, os outros ficam com o que foi escrito; de novo, só eles", async () => {
    const ts = [name("Pilhas"), name("Lâmpada"), name("Fita")];
    revise([...ts, " "]);
    c._setForm({ items: c._form.items.map((i, k) => (k === 0 ? { ...i, room: "sala", equip: "tv_1" } : i)) });
    c.recusa = falls("add_item", noNetwork, 2);
    await c._importAdd();
    assert.deepEqual([c._sheet, c._form.step, c._form.busy], ["import", "review", ""]);
    assert.equal(c.aviso, `1 de 3 já foi adicionado. ${NO_CONNECTION}`);
    assert.deepEqual(c._form.items.map((i) => i.text), [ts[1], ts[2], " "]);
    c.recusa = null;
    await c._importAdd();
    assert.equal(c._sheet, null, c.aviso);
    assert.equal(c.toasts.at(-1), "2 tarefas adicionadas em Casa");
    for (const t of ts) await comes(HOME, t);
    assert.deepEqual(ts.map((t) => times(HOME, t)), [1, 1, 1]);
    assert.deepEqual(c._equipIdsOf(HOME, ts[0]), ["tv_1"]);
  });

  it("Revisar a lista: em duas listas, o cômodo que não foi é dito; o segundo toque não manda de novo", async () => {
    const [a, b] = [name("Sabão"), name("Esponja")];
    revise([a, b]);
    c._setForm({ items: c._form.items.map((i, k) => (k ? { ...i, list: GOOGLE } : { ...i, room: "*" })) });
    c.recusa = (kind) => {
      if (kind === "add_item") c._importAdd();
      return kind === "resolvia/rooms/set" ? refused() : null;
    };
    await c._importAdd();
    assert.equal(c.toasts.at(-1), "2 tarefas adicionadas, mas faltou salvar o cômodo. Abra e salve de novo.");
    await comes(HOME, a);
    await comes(GOOGLE, b);
    assert.deepEqual([times(HOME, a), times(GOOGLE, b)], [1, 1]);
    revise([name("Balde"), name("Rodo")]);
    c._setForm({ items: c._form.items.map((i, k) => (k ? { ...i, list: GOOGLE } : i)) });
    c.recusa = null;
    await c._importAdd();
    assert.equal(c.toasts.at(-1), "2 tarefas adicionadas em 2 listas");
  });

  it("Revisar a lista › Adicionar e abrir outro: a janela volta para o começo, limpa; aberta de outra janela, fecha", async () => {
    globalThis.history = { state: { rvStep: true, rvOver: true }, go: (k) => (c.voltou = k) };
    try {
      const t = name("Vela");
      revise([t], { text: "vela" });
      c._step = true;
      await c._importAdd(true);
      assert.deepEqual([c._sheet, c._form.step, c._form.text, c._form.items, c._form.target, c._form.busy, c.voltou], ["import", "pick", "", [], HOME, "", -2]);
      assert.deepEqual([c.toasts.at(-1), c.janela.at(-1)], ["Adicionado. Pode adicionar o próximo.", `adicionado: ${t}`]);
      history.state.rvOver = false;
      revise([name("Fósforo")]);
      await c._importAdd(true);
      assert.equal(c.voltou, -1);
      c._parentSheet = { sheet: "item" };
      revise([name("Isqueiro")]);
      await c._importAdd(true);
      assert.equal(c._sheet, null);
    } finally {
      c._parentSheet = null;
      c._step = false;
      delete globalThis.history;
    }
    // nada marcado, ou uma lista que não existe mais
    revise([]);
    await c._importAdd();
    assert.equal(c._form.busy, undefined);
    revise(["Algo"], { target: "todo.sumiu" });
    await c._importAdd();
    assert.equal(c.aviso, "Escolha uma lista que deixe adicionar.");
  });

  it("Alterar N itens: sem conexão no meio, a janela fica com as escolhas; o outro Aplicar completa", async () => {
    const [a, b] = [name("Passar a roupa"), name("Guardar a roupa")];
    for (const t of [a, b]) await newOne(HOME, t);
    const opens = (f) => {
      c._bsel = { keys: new Set([a, b].map((t) => `${HOME}|${c.item(HOME, t).uid}`)) };
      c._openSheet("bulk", f);
    };
    opens({ setPts: true, pts: 20, setDue: true, date: data(2), time: null, setExt: true, ext: "Beto", setRooms: true, rooms: ["cozinha"] });
    c.recusa = falls("update_item", noNetwork, 2);
    await c._applyBulk();
    assert.deepEqual([c._sheet, c._form.pts, c.aviso], ["bulk", 20, `1 de 2 tarefas alteradas. ${NO_CONNECTION}`]);
    assert.ok(c._bsel, "a seleção continua");
    c.recusa = null;
    await c._applyBulk();
    assert.deepEqual([c._sheet, c._bsel, c.toasts.at(-1)], [null, null, "2 tarefas alteradas"]);
    await waitFor(() => c.item(HOME, b).due === data(2), { what: "o prazo" });
    for (const t of [a, b]) assert.deepEqual([c._rawPoints(HOME, t), c._externalRaw(HOME, t), c._roomIdsOf(HOME, t)], [20, "Beto", ["cozinha"]]);
    // para outra lista, com os pontos e o prazo escolhidos; o que tem equipamento de outro cômodo não muda de cômodo
    await c._setTaskEquip(HOME, a, ["tv_1"]);
    opens({ target: GOOGLE, setPts: true, pts: 5, setDue: true, date: null, setRooms: true, rooms: ["cozinha"] });
    await c._applyBulk();
    assert.equal(c.toasts.at(-1), "1 de 2 tarefas alteradas: o resto não aceita a mudança");
    for (const t of [a, b]) await comes(GOOGLE, t);
    assert.deepEqual([c._rawPoints(GOOGLE, a), c.item(GOOGLE, a).due], [5, undefined]);
    // o que não saiu daqui não conta; sem nada selecionado, fecha
    await waitFor(() => !c.item(HOME, a) && !c.item(HOME, b), { what: "saem daqui" });
    const d = name("Engomar");
    await newOne(HOME, d);
    c._sel = { listId: HOME, keys: new Set([c.item(HOME, d).uid]) };
    c._openSheet("bulk", { target: GOOGLE });
    c.recusa = falls("remove_item", refused);
    await c._applyBulk();
    // recusado: a janela fica com as escolhas e diz o motivo; o outro Aplicar termina
    assert.deepEqual([c._sheet, c._form.target, c.aviso.endsWith("Não foi desta vez"), !!c._sel], ["bulk", GOOGLE, true, true]);
    c.recusa = null;
    await c._applyBulk();
    assert.deepEqual([c._sheet, c._sel, c.toasts.at(-1)], [null, null, "1 tarefa alterada"]);
    c._openSheet("bulk", {});
    await c._applyBulk();
    assert.equal(c._sheet, null);
  });

  it("Alterar numa lista sem data: o prazo não vai, e isso é dito", async () => {
    c._sel = { listId: "todo.alertas_dos_aparelhos_problem_list", keys: new Set() };
    const l = c._list(HOME);
    const t = name("Sem data");
    await newOne(HOME, t);
    c._bulkRows = () => [{ l: { ...l, features: 7 }, i: c.item(HOME, t) }];
    try {
      c._openSheet("bulk", { setDue: true, date: data(1), setEquips: true, equips: ["tv_1"] });
      await c._applyBulk();
      assert.equal(c.toasts.at(-1), "0 de 1 tarefa alterada: o resto não aceita a mudança");
      assert.deepEqual([c._equipIdsOf(HOME, t), c._roomIdsOf(HOME, t)], [["tv_1"], ["sala"]]);
    } finally {
      delete c._bulkRows;
    }
  });

  it("Nova lista: sem conexão, a janela fica com o nome e a cor; a que foi criada sem a resposta não é criada em dobro", async () => {
    const t = name("Mercado");
    c._openSheet("lista", { name: "", color: "verde" });
    await c._saveNewList();
    assert.equal(c.recusado, "name");
    c._setForm({ name: ` ${t} ` });
    c.recusa = falls("resolvia/lists/create");
    await c._saveNewList();
    assert.deepEqual([c._sheet, c._form.name, c._form.color, c.aviso], ["lista", ` ${t} `, "verde", NO_CONNECTION]);
    c.recusa = (kind) => {
      if (kind === "resolvia/lists/create") c._saveNewList(); // o segundo toque
      return kind === "resolvia/lists/create" ? "perdeu" : null;
    };
    await c._saveNewList();
    assert.equal(c.aviso, NO_ANSWER);
    await waitFor(() => c._L.some((l) => l.origName === t), { what: "a lista criada" });
    c.recusa = null;
    await c._saveNewList();
    assert.deepEqual([c._sheet, c.toasts.at(-1)], [null, `Lista criada: ${t}`]);
    assert.equal(c._L.filter((l) => l.origName === t).length, 1);
    // Adicionar e abrir outro: a janela fica, limpa, com a cor que menos listas usam
    const t2 = name("Farmácia");
    c._openSheet("lista", { name: t2, color: "azul" });
    await c._saveNewList(true);
    assert.deepEqual([c._sheet, c._form.name, c.toasts.at(-1), c.janela.at(-1)], ["lista", "", "Adicionado. Pode adicionar o próximo.", `adicionado: ${t2}`]);
    const t3 = name("Padaria");
    c._setForm({ name: t3 });
    c.recusa = (kind) => (kind === "resolvia/lists/create" && c._closeSheet(), null);
    await c._saveNewList(true);
    assert.equal(c.toasts.at(-1), `Lista criada: ${t3}`);
  });

  it("Personalizar: sem conexão, a janela fica e a tela volta ao que era; de novo, salva", async () => {
    const opens = () => c._openSheet("customize", { listId: HOME, name: "Nossa casa", color: "azul", icon: "house", hidden: false, deadlines: false, owner: "" });
    opens();
    c.recusa = falls("resolvia/prefs/set_list");
    await c._saveCustomize();
    assert.deepEqual([c._sheet, c._form.name, c.aviso, c._list(HOME).name], ["customize", "Nossa casa", NO_CONNECTION, "Casa"]);
    c.recusa = (kind) => (kind === "resolvia/prefs/set_list" && c._saveCustomize(), null);
    await c._saveCustomize();
    assert.deepEqual([c._sheet, c._list(HOME).name, c._list(HOME).noDue], [null, "Nossa casa", true]);
    assert.equal(didSend("resolvia/prefs/set_list").length, 2);
    c.recusa = null;
    c._openSheet("customize", { listId: HOME, name: "", color: null, icon: null, hidden: true, deadlines: true, owner: "" });
    await c._saveCustomize();
    assert.deepEqual([c._list(HOME).name, c._list(HOME).hidden, c._list(HOME).noDue], ["Casa", true, false]);
    await c._saveListPrefs(HOME, { hidden: null });
  });
});

describe("2.177.0: o mesmo item posto de novo enquanto o primeiro ainda está indo", () => {
  it("entra uma vez só; com outra nota, é outro item", async () => {
    const t = name("Comprar café");
    const adds = (fields = {}) => {
      c._openAdd(HOME);
      c._setForm({ summary: t, ...fields });
      return c._saveItem();
    };
    const one = adds();
    c._closeSheet(); // a pessoa fecha no «Salvando…» e põe de novo
    const two = adds();
    await Promise.all([one, two]);
    await comes(HOME, t);
    assert.deepEqual([c._sheet, times(HOME, t), didSend("add_item").filter((d) => d.item === t).length], [null, 1, 1]);
    await Promise.all([adds({ description: "Em grãos" }), (c._closeSheet(), adds())]);
    await waitFor(() => times(HOME, t) === 3, { what: "os outros dois" });
  });
});

describe("2.175.0: com o Home Assistant fora, ninguém espera sem fim (RE-F06)", () => {
  it("o Adicionar diz em alguns segundos, com a janela aberta; na volta, nada entra sozinho, e de novo entra uma vez só", { timeout: 60_000 }, async () => {
    const priceDrops = stack.app.count(/Disconnected from Home Assistant/);
    await stack.fake.stop();
    await waitFor(() => stack.app.count(/Disconnected from Home Assistant/) > priceDrops, { what: "o app vê a queda" });
    const t = name("Comprar gás");
    c._openAdd(HOME);
    c._setForm({ summary: t, description: "O de 13 kg" });
    const src = Date.now();
    const x = await stack.client();
    const key = JSON.parse(fs.readFileSync(path.join(stack.dirs.share, "resolvia", "correria.json"), "utf8")).chave;
    const tool = fetch(`${stack.appUrl}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${key}`, "x-app": "CorrerIA" }, body: JSON.stringify({ ferramenta: "criar_tarefa", entrada: { titulo: t, lista: "Casa" } }) }).then(async (r) => [r.status, await r.json()]);
    const backup = x.call("resolvia/backups/create").then((r) => ({ ok: r }), (e) => ({ erro: e.message }));
    await c._saveItem();
    assert.ok(Date.now() - src < 12_000, "uns 8 s, e não sem fim");
    assert.deepEqual([c._sheet, c._form.summary, c._form.description, c.aviso], ["item", t, "O de 13 kg", NO_CONNECTION]);
    // o Criar backup e uma ferramenta do CorrerIA também respondem
    const [status, body] = await tool;
    assert.ok(status >= 400 || body.erro || /não respondeu/.test(JSON.stringify(body)), JSON.stringify([status, body]));
    const b = await backup;
    assert.ok(b.ok || b.erro, JSON.stringify(b));
    assert.ok(Date.now() - src < 20_000);
    const readItems = stack.app.count(/listas de tarefas encontradas/);
    await stack.startFake();
    await waitFor(() => stack.app.count(/listas de tarefas encontradas/) > readItems, { what: "o app lê as listas de novo", timeout: 20_000 });
    await pause(500);
    const la = async () => (await x.call("todo/item/list", { entity_id: HOME })).items.filter((i) => i.summary === t).length;
    assert.equal(await la(), 0, "o que a tela já ouviu como falha não vai depois");
    await c._saveItem();
    assert.equal(c._sheet, null, c.aviso);
    assert.equal(await la(), 1);
  });

  it("2.177.0: dois Salvar com ele fora não viram dois itens quando ele volta: cada um diz na hora que não foi", { timeout: 60_000 }, async () => {
    const x = await stack.client();
    const dropAmount = async () => {
      const priceDrops = stack.app.count(/Disconnected from Home Assistant/);
      await stack.fake.stop();
      await waitFor(() => stack.app.count(/Disconnected from Home Assistant/) > priceDrops, { what: "o app vê a queda" });
    };
    const back = async () => {
      const readItems = stack.app.count(/listas de tarefas encontradas/);
      await stack.startFake();
      await waitFor(() => stack.app.count(/listas de tarefas encontradas/) > readItems, { what: "o app lê as listas de novo", timeout: 20_000 });
      await pause(500);
    };
    const t = name("Comprar gás");
    const la = async () => (await x.call("todo/item/list", { entity_id: HOME })).items.filter((i) => i.summary === t).length;
    await dropAmount();
    // a pessoa lê «Salvando…», fecha a janela e põe de novo, antes dos 8 s
    const adds = () => {
      c._openAdd(HOME);
      c._setForm({ summary: t });
      return c._saveItem();
    };
    const one = adds();
    c._closeSheet();
    const two = adds();
    await back();
    await Promise.all([one, two]);
    assert.equal(await la(), 0, "nada entra sozinho na volta");
    assert.deepEqual([c._sheet, c._form.summary, c.aviso], ["item", t, NO_CONNECTION]);
    await c._saveItem();
    assert.deepEqual([c._sheet, await la()], [null, 1]);

    // o concluir, o apagar e o mudar de lugar também dizem na hora; a leitura espera a volta
    const { uid } = (await x.call("todo/item/list", { entity_id: HOME })).items.find((i) => i.summary === t);
    await dropAmount();
    const src = Date.now();
    const target = { domain: "todo", target: { entity_id: [HOME] } };
    for (const [kind, d] of [
      ["call_service", { ...target, service: "update_item", service_data: { item: uid, status: "completed" } }],
      ["call_service", { ...target, service: "remove_item", service_data: { item: [uid] } }],
      ["todo/item/move", { entity_id: HOME, uid }],
    ])
      await assert.rejects(x.call(kind, d), { code: "disconnected" }, kind);
    assert.ok(Date.now() - src < 2000, "na hora");
    const reading = x.call("todo/item/list", { entity_id: HOME });
    await back();
    assert.ok(Array.isArray((await reading).items));
  });
});
