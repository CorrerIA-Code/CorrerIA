// MemorIA: o Cardápio da semana. As contas (services/week-menu.js), o que o store guarda, as ferramentas do CorrerIA, a janela e a linha do Agora
// (frontend/src/screens/week-menu.js) e o servidor de verdade.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { click, render, text } from "./_lit.mjs";
import { tmpDir } from "./_helpers.mjs";
import { close, enable } from "./_server.mjs";
import { home } from "./fixtures/home.mjs";
import { Store } from "../rootfs/app/data/store.js";
import { callTool, listTools, putOnList, featuresOf, ToolError } from "../rootfs/app/ai/tools.js";
import { withMealPlan, todays, dayOk, weekItems, menuIn, changeMenu, sheetName, onDay, pastWeeks, repeatWeek, week } from "../rootfs/app/services/week-menu.js";
import { toIsoDay } from "../rootfs/app/shared/dates.js";

const { html } = await import("../frontend/vendor/lit-all.min.js");
const { MealPlanMixin } = await import("../frontend/src/screens/week-menu.js");
const TODAY = new Date(2026, 11, 26, 18, 30); // um sábado
after(() => close());

const LASAGNA = "Lasanha\nIngredientes\n3 ovos\n500 g de carne moída\nModo de preparo\nAsse por 40 minutos";
const CAKE = "Bolo de fubá\n☐ 2 ovos\n☐ 1 xícara de fubá\n☑ Leite";
const data = (menu, o = {}) => ({
  blocks: [{ id: "receitas01", name: "Receitas", cardapio: true, menu, ...o }],
  pages: [{ id: "lasanha001", block: "receitas01", text: LASAGNA }, { id: "bolofuba01", block: "receitas01", text: CAKE }, { id: "embranco01", block: "receitas01", text: " \n" }],
});

describe("as contas", () => {
  it("os 7 dias, de hoje em diante, com o nome de cada um, também na virada do ano", () => {
    assert.deepEqual(week(TODAY).map((d) => d.nome), ["Hoje", "Amanhã", "Segunda, 28/12", "Terça, 29/12", "Quarta, 30/12", "Quinta, 31/12", "Sexta, 01/01"]);
    assert.deepEqual([week(TODAY)[0].dia, week(TODAY)[6].dia, toIsoDay(TODAY)], ["2026-12-26", "2027-01-01", "2026-12-26"]);
    assert.deepEqual(["2026-12-26", "2026-02-30", "26/12/2026", "", null].map(dayOk), [true, false, false, false, false]);
  });
  it("um dia por vez: põe, troca, tira, e os que já passaram continuam guardados", () => {
    let m = changeMenu(undefined, "2026-12-26", { page: "lasanha001" }, TODAY);
    m = changeMenu({ ...m, "2026-12-12": { txt: "Pizza" }, "2025-12-24": { txt: "Sopa" } }, "2026-12-27", { txt: "  Sobras   de ontem " }, TODAY);
    assert.deepEqual(m, { "2026-12-26": { page: "lasanha001" }, "2026-12-12": { txt: "Pizza" }, "2025-12-24": { txt: "Sopa" }, "2026-12-27": { txt: "Sobras de ontem" } });
    assert.deepEqual(changeMenu({ "2026-12-26": { txt: "Pizza" } }, "2026-12-26", { page: "bolofuba01" }, TODAY), { "2026-12-26": { page: "bolofuba01" } });
    assert.equal(changeMenu({ "2026-12-26": { txt: "Pizza" } }, "2026-12-26", null, TODAY), undefined);
    assert.equal(changeMenu({}, "2026-12-26", { page: "x", txt: 3 }, TODAY), undefined);
    assert.equal(changeMenu({}, "2026-12-26", { txt: "a".repeat(280) }, TODAY)["2026-12-26"].txt.length, 200);
  });
  it("as semanas que já foram, da mais nova para a mais antiga, e a repetida nos dias livres, no mesmo dia da semana", () => {
    const d = data({
      "2026-12-26": { txt: "Peixe" }, // hoje, sábado: já escolhido, fica
      "2026-12-19": { page: "lasanha001" }, "2026-12-20": { txt: "Pizza" }, "2026-12-22": { page: "apagada001" }, "2026-12-25": { page: "bolofuba01" },
      "2025-12-27": { txt: "Rabanada" },
    });
    const b = d.blocks[0];
    assert.deepEqual(pastWeeks(d, b, TODAY).map((w) => [w.de, w.ate, w.rotulo, w.nomes.length]), [["2026-12-19", "2026-12-25", "19/12 a 25/12", 3], ["2025-12-27", "2026-01-02", "27/12/2025 a 02/01", 1]]);
    assert.deepEqual(repeatWeek(d, b, "2026-12-19", TODAY).map((x) => [x.dia, x.nome, x.oque]), [["2026-12-27", "Amanhã", "Pizza"], ["2027-01-01", "Sexta, 01/01", "Bolo de fubá"]], "o sábado de hoje fica com o peixe");
    assert.deepEqual([pastWeeks(d, { id: "x" }, TODAY), pastWeeks(d, { menu: { "2026-12-30": { txt: "Sopa" } } }, TODAY), repeatWeek(d, b, "2026-02-30", TODAY), repeatWeek(d, b, "2024-01-06", TODAY)], [[], [], [], []]);
  });
  it("três anos de cardápio: tudo continua ao importar, e a conta das semanas é rápida", () => {
    const menu = {};
    for (let i = 1; i <= 1100; i++) menu[toIsoDay(new Date(2026, 11, 26 - i, 12))] = { txt: `Prato ${i}` };
    assert.equal(Object.keys(menuIn(menu)).length, 1100);
    const d = data(menu);
    const started = performance.now();
    assert.equal(pastWeeks(d, d.blocks[0], TODAY).length, 158);
    assert.ok(performance.now() - started < 1000);
  });
  it("de um arquivo, só o que vale", () => {
    assert.deepEqual(menuIn({ "2026-12-26": { page: "lasanha001", lixo: 1 }, "2026-13-01": { txt: "Pizza" }, "2026-12-27": "Pizza", "2026-12-28": { txt: "Sopa" } }), { "2026-12-26": { page: "lasanha001" }, "2026-12-28": { txt: "Sopa" } });
    for (const v of [undefined, null, [], "x", {}, { "2026-12-26": null }]) assert.equal(menuIn(v), undefined);
  });
  it("o de hoje: a folha, o texto, a folha apagada e a em branco; com mais de um bloco, o nome de cada um", () => {
    const d = data({ "2026-12-26": { page: "lasanha001" }, "2026-12-27": { txt: "Pizza" }, "2026-12-28": { page: "apagada001" }, "2026-12-29": { page: "embranco01" } });
    const b = d.blocks[0];
    assert.deepEqual(["2026-12-26", "2026-12-27", "2026-12-28", "2026-12-29", "2026-12-30"].map((x) => onDay(d, b, x)), [{ nome: "Lasanha", page: "lasanha001" }, { nome: "Pizza" }, null, null, null]);
    assert.equal(onDay(d, null, "2026-12-26"), null);
    assert.deepEqual(["☐ Pão", "[x] Sopa", "[Torta](https://exemplo.com/t)", ""].map((t) => sheetName({ text: t })), ["Pão", "Sopa", "Torta", ""]);
    assert.equal(sheetName(null), "");
    d.blocks.push({ id: "lanches001", name: "Lanches", cardapio: true, menu: { "2026-12-26": { txt: "Pão de queijo" } } }, { id: "velho00001", name: "Velho", cardapio: true, archived: 1, menu: b.menu }, { id: "outro00001", name: "Outro", menu: b.menu });
    assert.deepEqual(withMealPlan(d).map((x) => x.name), ["Receitas", "Lanches"]);
    assert.deepEqual(todays(d, withMealPlan(d), "2026-12-26").map((x) => [x.rotulo, x.nome]), [["Receitas", "Lasanha"], ["Lanches", "Pão de queijo"]]);
    assert.deepEqual(todays(d, withMealPlan(d), "2026-12-27").map((x) => [x.rotulo, x.nome]), [["Hoje", "Pizza"]]);
  });
  it("o que comprar: as receitas somadas, um de cada nome, dizendo de qual receita; a repetida conta uma vez", () => {
    const d = data({ "2026-12-26": { page: "lasanha001" }, "2026-12-27": { page: "bolofuba01" }, "2026-12-28": { page: "lasanha001" }, "2026-12-29": { txt: "Pizza" } });
    assert.deepEqual(weekItems(d, d.blocks[0], TODAY), [
      { linha: "3 ovos (Lasanha) · 2 ovos (Bolo de fubá)", nome: "Ovos", on: true }, { linha: "500 g de carne moída (Lasanha)", nome: "Carne moída", on: true },
      { linha: "1 xícara de fubá (Bolo de fubá)", nome: "Fubá", on: true }, { linha: "Leite (Bolo de fubá)", nome: "Leite", on: false },
    ]);
    d.blocks[0].menu = { "2026-12-26": { page: "lasanha001" }, "2026-12-20": { page: "bolofuba01" } }; // o dia que já foi não entra
    assert.deepEqual(weekItems(d, d.blocks[0], TODAY).map((i) => i.linha), ["3 ovos", "500 g de carne moída"]);
    d.blocks[0].menu = { "2026-12-27": { txt: "Pizza" } };
    assert.deepEqual(weekItems(d, d.blocks[0], TODAY), []);
  });
  it("o que já se tem numa receita e falta na outra entra na compra, em qualquer ordem; o que se tem nas duas, não", () => {
    const sheets = [{ id: "receitaa01", block: "receitas01", text: "Panqueca\n☑ 2 ovos\n☑ Sal\n☐ Farinha" }, { id: "receitab01", block: "receitas01", text: "Omelete\n☐ 3 ovos\n☑ Sal" }];
    for (const [first, second] of [sheets, [...sheets].reverse()]) {
      const d = { ...data({ "2026-12-26": { page: first.id }, "2026-12-27": { page: second.id } }), pages: sheets };
      assert.deepEqual(Object.fromEntries(weekItems(d, d.blocks[0], TODAY).map((i) => [i.nome.toLowerCase(), i.on])), { ovos: true, sal: false, farinha: true });
    }
  });
});

/** A casa de teste com um bloco de receitas. */
function store() {
  const dir = tmpDir("memoria-cardapio-");
  fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify(home(TODAY.getTime())));
  const opens = () => new Store(dir, { info() {}, warn() {}, error() {} });
  const store = opens();
  const b = store.saveBlock({ name: "Receitas", cardapio: true });
  const l = store.savePage({ block: b.id, text: LASAGNA });
  const f = store.savePage({ block: b.id, text: CAKE });
  return { store, abre: opens, b, l, f };
}

describe("o que fica guardado", () => {
  it("a opção e o cardápio voltam ao abrir; desligada, o escolhido fica para quando ligar de novo", () => {
    const { store: shop, abre: opens, b, l } = store();
    shop.saveCardapio(b.id, "2026-12-26", { page: l.id }, TODAY);
    shop.saveCardapio(b.id, "2026-12-27", { txt: "Pizza" }, TODAY);
    shop.saveBlock({ id: b.id, name: "Receitas da casa" }); // o que não veio não muda
    shop.flush();
    let r = opens().block(b.id);
    assert.deepEqual([r.cardapio, r.menu], [true, { "2026-12-26": { page: l.id }, "2026-12-27": { txt: "Pizza" } }]);
    shop.saveBlock({ id: b.id, cardapio: false });
    shop.flush();
    r = opens().block(b.id);
    assert.deepEqual(["cardapio" in r, Object.keys(r.menu).length], [false, 2]);
    shop.saveCardapio(b.id, "2026-12-26", null, TODAY);
    assert.equal("menu" in shop.saveCardapio(b.id, "2026-12-27", null, TODAY), false);
  });
  it("o dia que não existe, o bloco e a folha apagados dizem o que houve; a folha que volta volta ao dia", () => {
    const { store: shop, b, l } = store();
    assert.throws(() => shop.saveCardapio("naoexiste1", "2026-12-26", { txt: "Pizza" }), /bloco foi apagado/);
    assert.throws(() => shop.saveCardapio(b.id, "2026-02-30", { txt: "Pizza" }), /dia inválido/);
    assert.throws(() => shop.saveCardapio(b.id, "2026-12-26", { page: "naoexiste1" }), /folha foi apagada/);
    shop.saveCardapio(b.id, "2026-12-26", { page: l.id }, TODAY);
    const page = shop.page(l.id);
    shop.deletePage(l.id);
    assert.equal(onDay(shop.data, shop.block(b.id), "2026-12-26"), null);
    shop.data.pages.push(page);
    assert.equal(onDay(shop.data, shop.block(b.id), "2026-12-26").nome, "Lasanha");
  });
});

describe("pelo CorrerIA", () => {
  const uses = (store, name, args = {}) => callTool(name, args, { store, now: TODAY });
  const bad = (f, re) => assert.throws(f, (err) => err instanceof ToolError && re.test(err.message));
  it("só com um bloco com o cardápio; ligar e desligar pelo editar_bloco", () => {
    const { store: shop, b } = store();
    const names = (on) => listTools(featuresOf({}, on)).ferramentas.map((f) => f.nome).filter((n) => /cardapio/.test(n));
    assert.deepEqual([names({}), names({ cardapio: true })], [[], ["cardapio", "mudar_cardapio"]]);
    bad(() => uses(shop, "editar_bloco", { bloco: "Receitas", cardapio: "sim" }), /cardapio: true/);
    uses(shop, "editar_bloco", { bloco: "Receitas", cardapio: false });
    assert.equal("cardapio" in shop.block(b.id), false);
    bad(() => uses(shop, "cardapio"), /Nenhum bloco com o Cardápio/);
    uses(shop, "editar_bloco", { bloco: "Receitas", cardapio: true });
    assert.equal(shop.block(b.id).cardapio, true);
  });
  it("lê e muda: a folha pelo nome ou pelo id, o texto e o tirar", () => {
    const { store: shop, b, l } = store();
    const r = uses(shop, "mudar_cardapio", { dia: "hoje", folha: "lasanha" });
    assert.deepEqual([r.texto, r.events[0].kind], ["26/12/2026: Lasanha.", "block"]);
    assert.equal(uses(shop, "mudar_cardapio", { dia: "2026-12-28", folha: l.id }).texto, "28/12/2026: Lasanha.");
    assert.equal(uses(shop, "mudar_cardapio", { dia: "amanhã", texto: "Pizza", bloco: "Receitas" }).texto, "27/12/2026: Pizza.");
    const readData = JSON.parse(uses(shop, "cardapio").texto);
    assert.deepEqual(readData.blocos.map((x) => x.bloco), ["Receitas"]);
    assert.deepEqual(readData.blocos[0].dias.slice(0, 4).map((d) => [d.nome, d.escolha, d.folha]), [["Hoje", "Lasanha", l.id], ["Amanhã", "Pizza", undefined], ["Segunda, 28/12", "Lasanha", l.id], ["Terça, 29/12", "", undefined]]);
    assert.equal(uses(shop, "mudar_cardapio", { dia: "hoje", tirar: true }).texto, "26/12/2026: nada escolhido.");
    assert.equal(onDay(shop.data, shop.block(b.id), "2026-12-26"), null);
  });
  it("o que falta ou não existe, dito por extenso", () => {
    const { store: shop } = store();
    bad(() => uses(shop, "mudar_cardapio", { dia: "hoje" }), /Diga a folha ou o texto/);
    bad(() => uses(shop, "mudar_cardapio", { dia: "sexta", texto: "Pizza" }), /^dia: data inválida/);
    bad(() => uses(shop, "mudar_cardapio", { dia: "hoje", folha: "Feijoada" }), /Folha não encontrada: Feijoada\. As folhas do bloco Receitas: Lasanha/);
    bad(() => uses(shop, "mudar_cardapio", { dia: "hoje", texto: "Pizza", bloco: "Mercado" }), /está sem o Cardápio da semana/);
    shop.saveBlock({ name: "Lanches", cardapio: true });
    bad(() => uses(shop, "mudar_cardapio", { dia: "hoje", texto: "Pizza" }), /Diga o bloco do cardápio: Receitas .*, Lanches/);
    assert.equal(JSON.parse(uses(shop, "cardapio").texto).blocos.length, 2);
    assert.equal(JSON.parse(uses(shop, "cardapio", { bloco: "Lanches" }).texto).blocos.length, 1);
    const empty = shop.saveBlock({ name: "Doces", cardapio: true });
    bad(() => uses(shop, "mudar_cardapio", { dia: "hoje", folha: "Pudim", bloco: empty.id }), /nenhuma escrita/);
  });
  it("por_na_lista com semana: true: os ingredientes de todas as receitas dos próximos dias", async () => {
    const { store: shop, b, l, f } = store();
    const c = { pedidos: [], saber: async () => ({ itens: [{ nome: "Ovos", item: "Ovos", na_lista: true }] }), por: async (n) => (c.pedidos.push(n), { postos: n, novos: n, lista: "" }) };
    await assert.rejects(putOnList(shop, { semana: true }, c), /não tem receita com ingredientes/);
    const today = new Date();
    shop.saveCardapio(b.id, week(today)[0].dia, { page: l.id }, today);
    shop.saveCardapio(b.id, week(today)[2].dia, { page: f.id }, today);
    assert.equal(await putOnList(shop, { semana: true }, c), "Na lista de compras do EconomIA: Carne moída, Fubá. Ficaram de fora: Ovos (já está na lista).");
  });
});

describe("repetir uma semana, pela ferramenta", () => {
  it("mostra a que passou, repete nos dias livres e diz o que há quando não acha", () => {
    const { store: shop, b, l } = store();
    const run = (nome, args) => callTool(nome, args, { store: shop, now: TODAY }).texto;
    assert.throws(() => run("mudar_cardapio", { repetir: "2026-12-20" }), /Nenhuma semana guardada ainda/);
    assert.throws(() => run("mudar_cardapio", { texto: "Pizza" }), /Diga o dia, ou repetir/);
    assert.throws(() => run("mudar_cardapio", { repetir: "semana passada" }), /^Error: repetir: data inválida \(semana passada\)/);
    shop.saveCardapio(b.id, "2026-12-20", { page: l.id });
    shop.saveCardapio(b.id, "2026-12-22", { txt: "Peixe" });
    const past = JSON.parse(run("cardapio", { de: "2026-12-19" })).blocos[0];
    assert.deepEqual(past.dias.filter((d) => d.escolha).map((d) => [d.dia, d.escolha]), [["2026-12-20", "Lasanha"], ["2026-12-22", "Peixe"]]);
    assert.deepEqual([past.semanas_guardadas, "usar_antes_de_vencer" in past], [["2026-12-19 a 2026-12-25"], false]);
    assert.throws(() => run("mudar_cardapio", { repetir: "2026-12-02" }), /Nada guardado nessa semana\. As que há: 19\/12\/2026 a 25\/12\/2026\./);
    assert.equal(run("mudar_cardapio", { repetir: "2026-12-22" }), "Repetida a semana de 19/12/2026 a 25/12/2026: 27/12/2026: Lasanha; 29/12/2026: Peixe.");
    assert.deepEqual(shop.block(b.id).menu["2026-12-27"], { page: l.id });
    const again = callTool("mudar_cardapio", { repetir: "2026-12-22" }, { store: shop, now: TODAY });
    assert.match(again.texto, /já têm algo escolhido/);
    assert.deepEqual(again.events, [], "o servidor percorre os avisos: sem a lista, a resposta virava um erro");
    assert.throws(() => shop.repeatCardapio("naoexiste1", "2026-12-19"), /bloco foi apagado/);
    assert.throws(() => shop.repeatCardapio(b.id, "2026-02-30"), /dia inválido/);
  });
});

describe("a tela", () => {
  const open = (o = {}) => {
    const d = data({ "2026-12-26": { page: "lasanha001" }, "2026-12-27": { txt: "Pizza" } });
    const t = Object.assign(new (MealPlanMixin(class {}))(), {
      _data: d, _now: TODAY.getTime(), _compras: true, avisos: [], abertas: [], cheia: false,
      _block: (id) => d.blocks.find((b) => b.id === id), _pagesOf: () => d.pages, _mine: () => true, _fullOn: () => t.cheia, _haptic() {},
      _openSheet(s, f) { t._sheet = s; t._form = f; }, _openSubSheet(s, f) { t.pai = [t._sheet, t._form]; t._sheet = s; t._form = f; }, _sheetBack() { [t._sheet, t._form] = t.pai; }, _subDone() { t._sheetBack(); }, _setForm(f) { t._form = { ...t._form, ...f }; },
      _showToast(x, action) { t.avisos.push(action ? `${x} [${action.label}]` : x); t.acao = action; }, _sheetHead: (name) => html`<h3>${name}</h3>`, _whyNotCame: () => "Sem conexão. Tente de novo.",
      _openPage: (b, p) => t.abertas.push([b, p]), _openWeekShopping: (b) => t.abertas.push(["compras", b.id]),
      _onEvent: (ev) => (d.blocks[0] = ev.block), api: { cardapioDia: async (id, day, x) => ({ ...d.blocks[0], menu: changeMenu(d.blocks[0].menu, day, x, TODAY) }) }, ...o,
    });
    return t;
  };
  it("o Agora diz o de hoje, e o toque abre a receita; no bloco, o botão abre a semana", () => {
    const t = open();
    assert.match(text(t._renderTodayInNow()), /Hoje: Lasanha/);
    click(t._renderTodayInNow(), "Hoje: Lasanha");
    assert.deepEqual(t.abertas, [["receitas01", "lasanha001"]]);
    click(t._renderBlockMealPlan(t._data.blocks[0]), "Hoje: Lasanha");
    assert.deepEqual([t._sheet, t._form.bloco], ["cardapio", "receitas01"]);
    t._mine = () => false;
    assert.equal(text(t._renderTodayInNow()), "");
    const b = t._data.blocks[0];
    b.menu = { "2026-12-26": { txt: "Pizza" } };
    t._mine = () => true;
    t._sheet = null;
    click(t._renderTodayInNow(), "Hoje: Pizza"); // sem receita para abrir: a semana
    assert.equal(t._sheet, "cardapio");
    b.menu = undefined;
    assert.match(text(t._renderBlockMealPlan(b)), /^Cardápio da semana$/);
    assert.equal(text(t._renderBlockMealPlan({ ...b, archived: 1 })) + text(t._renderBlockMealPlan({ ...b, cardapio: undefined })), "");
  });
  it("na Tela cheia, só o de hoje: a receita abre, o texto não abre janela nenhuma", () => {
    const t = open();
    t.cheia = true;
    click(t._renderBlockMealPlan(t._data.blocks[0]), "Hoje: Lasanha");
    assert.deepEqual(t.abertas, [["receitas01", "lasanha001"]]);
    t._data.blocks[0].menu = { "2026-12-26": { txt: "Pizza" } };
    click(t._renderBlockMealPlan(t._data.blocks[0]), "Hoje: Pizza");
    assert.equal(t._sheet, undefined);
    t._data.blocks[0].menu = undefined;
    assert.equal(text(t._renderBlockMealPlan(t._data.blocks[0])), "");
  });
  it("a semana: os 7 dias; o Pôr tudo na lista só com o EconomIA e com o que comprar", () => {
    const t = open();
    t._openMealPlan("receitas01");
    const s = text(t._renderMealPlan());
    assert.match(s, /Hoje\s*Lasanha\s*Amanhã\s*Pizza\s*Segunda, 28\/12\s*Nada escolhido/);
    click(t._renderMealPlan(), "Pôr tudo na lista");
    assert.deepEqual(t.abertas, [["compras", "receitas01"]]);
    t._compras = false;
    assert.doesNotMatch(text(t._renderMealPlan()), /Pôr tudo/);
    t._compras = true;
    t._data.blocks[0].menu = { "2026-12-27": { txt: "Pizza" } };
    assert.doesNotMatch(text(t._renderMealPlan()), /Pôr tudo/);
    t._form = { bloco: "apagado001" };
    assert.equal(text(t._renderMealPlan()).trim(), "Cardápio da semana");
  });
  it("o dia: a folha põe, a escolhida tira com o Desfazer, e o Outro aceita um texto", async () => {
    const t = open();
    const menu = () => t._data.blocks[0].menu;
    const passed = () => new Promise((r) => setTimeout(r, 0));
    t._openMealPlan("receitas01");
    click(t._renderMealPlan(), "Segunda, 28/12 Nada escolhido");
    assert.equal(t._sheet, "cardapiodia");
    assert.match(text(t._renderMealPlanDay()), /Segunda, 28\/12\s*Bolo de fubá\s*Lasanha\s*Outro/); // em ordem, sem a folha em branco
    click(t._renderMealPlanDay(), "Bolo de fubá");
    await passed();
    assert.deepEqual([t._sheet, menu()["2026-12-28"], t.avisos], ["cardapio", { page: "bolofuba01" }, []]);
    click(t._renderMealPlan(), "Hoje Lasanha");
    assert.match(render(t._renderMealPlanDay()).html, /class="pick on" aria-pressed=(")?true/);
    click(t._renderMealPlanDay(), "Lasanha");
    await passed();
    assert.deepEqual([menu()["2026-12-26"], t.avisos.at(-1)], [undefined, "Hoje: nada escolhido [Desfazer]"]);
    await t.acao.run();
    assert.deepEqual(menu()["2026-12-26"], { page: "lasanha001" });
    // o Outro: vazio pede o texto; com texto, põe; apagado, tira; numa folha escolhida, o Salvar só fecha
    click(t._renderMealPlan(), "Terça, 29/12 Nada escolhido");
    click(t._renderMealPlanDay(), "Salvar");
    assert.equal(t.avisos.at(-1), "Escreva o que vai nesse dia.");
    t._setForm({ txt: " Sobras " });
    click(t._renderMealPlanDay(), "Salvar");
    await passed();
    assert.deepEqual(menu()["2026-12-29"], { txt: "Sobras" });
    click(t._renderMealPlan(), "Terça, 29/12 Sobras");
    assert.equal(t._form.txt, "Sobras");
    t._setForm({ txt: "" });
    click(t._renderMealPlanDay(), "Salvar");
    await passed();
    assert.equal(menu()["2026-12-29"], undefined);
    click(t._renderMealPlan(), "Hoje Lasanha");
    click(t._renderMealPlanDay(), "Salvar");
    assert.deepEqual([t._sheet, menu()["2026-12-26"]], ["cardapio", { page: "lasanha001" }]);
    click(t._renderMealPlan(), "Hoje Lasanha");
    click(t._renderMealPlanDay(), "Cancelar");
    assert.equal(t._sheet, "cardapio");
  });
  it("Repetir uma semana: só com uma que já passou; o toque preenche os dias livres, com Desfazer", async () => {
    const t = open();
    t._openMealPlan("receitas01");
    assert.doesNotMatch(text(t._renderMealPlan()), /Repetir uma semana/);
    const block = () => t._data.blocks[0];
    block().menu = { ...block().menu, "2026-12-21": { page: "bolofuba01" }, "2026-12-22": { txt: "Sopa" } };
    t.api.cardapioRepetir = async (id, start) => {
      const days = repeatWeek(t._data, block(), start, TODAY);
      return { block: { ...block(), menu: days.reduce((m, d) => changeMenu(m, d.dia, d.escolha), block().menu) }, dias: days };
    };
    click(t._renderMealPlan(), "Repetir uma semana");
    assert.equal(t._sheet, "cardapiorepetir");
    assert.match(text(t._renderRepeatWeek()), /19\/12 a 25\/12\s*Bolo de fubá · Sopa/);
    click(t._renderRepeatWeek(), "19/12 a 25/12 Bolo de fubá · Sopa");
    await new Promise((r) => setTimeout(r));
    assert.deepEqual([t._sheet, t.avisos.at(-1), block().menu["2026-12-28"], block().menu["2026-12-26"]], ["cardapio", "2 dias preenchidos [Desfazer]", { page: "bolofuba01" }, { page: "lasanha001" }]);
    await t.acao.run();
    await new Promise((r) => setTimeout(r));
    assert.deepEqual(["2026-12-28" in block().menu, "2026-12-21" in block().menu], [false, true], "o Desfazer tira só o que entrou");
    // tudo já escolhido, a falha e o bloco apagado
    for (const d of week(TODAY)) block().menu = changeMenu(block().menu, d.dia, { txt: "Peixe" });
    const w = pastWeeks(t._data, block(), TODAY)[0];
    t._openSubSheet("cardapiorepetir", { bloco: "receitas01" });
    await t._repeatWeek(block(), w);
    assert.match(t.avisos.at(-1), /já têm algo escolhido/);
    block().menu = changeMenu(block().menu, "2026-12-28", null);
    t._openSubSheet("cardapiorepetir", { bloco: "receitas01" });
    await t._repeatWeek(block(), w);
    assert.equal(t.avisos.at(-1), "Segunda, 28/12: Bolo de fubá [Desfazer]");
    t.api.cardapioRepetir = async () => Promise.reject(new Error("x"));
    t._openSubSheet("cardapiorepetir", { bloco: "receitas01" });
    await t._repeatWeek(block(), w);
    assert.deepEqual([t._sheet, t._form.busy, t.avisos.at(-1)], ["cardapiorepetir", false, "Sem conexão. Tente de novo."]);
    t._form = { bloco: "apagado001" };
    assert.equal(text(t._renderRepeatWeek()).trim(), "Repetir uma semana");
  });
  it("sem folhas, muitas folhas com o Procurar, e a falha que fica na janela", async () => {
    const t = open();
    t._openMealPlanDay("receitas01", "2026-12-28", "Segunda, 28/12");
    t._pagesOf = () => [];
    assert.match(text(t._renderMealPlanDay()), /Nenhuma folha escrita neste bloco\./);
    t._pagesOf = () => Array.from({ length: 13 }, (_, i) => ({ id: `folha0000${i}`, text: i ? `Receita ${i}` : "Pão de ló" }));
    assert.match(render(t._renderMealPlanDay()).html, /type="search"/);
    t._setForm({ sheetQ: "pao" });
    assert.match(text(t._renderMealPlanDay()), /Segunda, 28\/12\s*Pão de ló\s*Outro/);
    t._setForm({ sheetQ: "peixe" });
    assert.match(text(t._renderMealPlanDay()), /Nenhuma folha com «peixe»\./);
    t._setForm({ sheetQ: "" });
    t.api.cardapioDia = async () => Promise.reject(new Error("x"));
    await t._putOnDay({ page: "folha00001" });
    assert.deepEqual([t._sheet, t._form.busy, t.avisos.at(-1)], ["cardapiodia", false, "Sem conexão. Tente de novo."]);
    t._setForm({ busy: true });
    await t._putOnDay({ page: "folha00001" }); // o segundo toque enquanto grava
    assert.equal(t.avisos.length, 1);
    t._form = { bloco: "apagado001", nome: "Hoje" };
    assert.equal(text(t._renderMealPlanDay()).trim(), "Hoje");
  });
});

describe("no servidor de verdade", () => {
  it("grava o dia, todas as telas ouvem e o CorrerIA sabe que há um cardápio", async () => {
    const dir = tmpDir("memoria-serv-");
    const c = await enable(home(Date.now()), { dir, env: { MEMORIA_NB_OLHAR_MS: "60" } });
    const ana = await c.tela("u-ana");
    const beto = await c.tela("u-beto");
    await ana("settings/save", { app: { correria: true } });
    const features = () => JSON.parse(fs.readFileSync(path.join(dir, "share", "memoria", "correria.json"), "utf8")).recursos.cardapio;
    assert.equal(features(), false);
    const b = await ana("block/save", { block: { id: "mercado0001", cardapio: true } });
    assert.equal(b.cardapio, true);
    const day = week(new Date())[0].dia;
    const r = await ana("cardapio/dia", { block_id: b.id, dia: day, escolha: { txt: "Pizza" } });
    assert.deepEqual(r.menu, { [day]: { txt: "Pizza" } });
    const until = async (has) => {
      for (const end = Date.now() + 5000; Date.now() < end; await new Promise((x) => setTimeout(x, 20))) if (has()) return true;
      return false;
    };
    assert.ok(await until(() => beto.avisos.some((x) => x.kind === "block" && x.block.menu && x.block.menu[day].txt === "Pizza")), "a outra tela ouve");
    assert.ok(await until(() => features() === true), "o CorrerIA sabe");
    await assert.rejects(ana("cardapio/dia", { block_id: b.id, dia: "ontem", escolha: null }), /dia inválido/);
    const now = new Date();
    const lastWeek = toIsoDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6, 12));
    await ana("cardapio/dia", { block_id: b.id, dia: lastWeek, escolha: { txt: "Sopa" } });
    const start = toIsoDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 7, 12));
    const again = await ana("cardapio/repetir", { block_id: b.id, de: start });
    assert.deepEqual(again.dias.map((d) => [d.nome, d.oque]), [["Amanhã", "Sopa"]], "hoje já tem a pizza");
    for (const d of [lastWeek, again.dias[0].dia]) await ana("cardapio/dia", { block_id: b.id, dia: d, escolha: null });
    assert.equal("menu" in (await ana("cardapio/dia", { block_id: b.id, dia: day, escolha: null })), false);
  });
});
