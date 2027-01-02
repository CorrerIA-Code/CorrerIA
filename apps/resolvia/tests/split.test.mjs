// «Dividir as tarefas»: a conta (services/split-tasks.js), o que o servidor guarda, o aviso do que vence hoje, as ferramentas do CorrerIA e a janela da
// tela (split-tasks.js). Pessoas e tarefas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, click, fire, labels, controls, hostOf, noSite } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { html } from "../frontend/vendor/lit-all.min.js";
import { loads, divide, weightOf, passesOn, NO_TIME } from "../rootfs/app/services/split-tasks.js";
import { withAmount, cleanField } from "../rootfs/app/services/per-task.js";
import { dueToday } from "../rootfs/app/services/due-alert.js";
import { Tools } from "../rootfs/app/ai/tools.js";
import { Store } from "../rootfs/app/data/store.js";
import { SplitMixin } from "../frontend/src/components/split-tasks.js";
import { OnNowMixin } from "../frontend/src/screens/now-extras.js";
import { PointsMixin } from "../frontend/src/screens/points.js";
import { RoomsMixin } from "../frontend/src/screens/rooms.js";
import { ExternalMixin } from "../frontend/src/components/external.js";
import { F, whoseGroups } from "../frontend/src/helpers/util.js";
import { fakeLog, local, tmpDir } from "./_helpers.mjs";
import { taskKey } from "../rootfs/app/helpers/task-key.js";

const HOME = "todo.casa";
const GARDEN = "todo.jardim";
const howManyOf = (src) => Object.values(src).reduce((o, n) => ({ ...o, [n]: (o[n] || 0) + 1 }), {});

describe("a conta da divisão", () => {
  const twelve = Array.from({ length: 12 }, (_, i) => ({ k: `t${i}`, pontos: 0, m: 0, nao: [] }));

  it("por quantidade: 12 tarefas entre 4 pessoas, 3 para cada", () => {
    assert.deepEqual(howManyOf(divide(twelve, ["Ana", "Beto", "Carla", "Davi"])), { Ana: 3, Beto: 3, Carla: 3, Davi: 3 });
    assert.deepEqual(howManyOf(divide(twelve.slice(0, 5), ["Ana", "Beto"])), { Ana: 3, Beto: 2 });
  });

  it("pelo tempo e pelos pontos: o que fica igual é a soma", () => {
    const t = [["a", 60], ["b", 10], ["c", 20], ["d", 30]].map(([k, m]) => ({ k, m, pontos: m / 10 }));
    for (const by of ["tempo", "pontos"]) {
      const src = divide(t, ["Ana", "Beto"], by);
      assert.deepEqual(src, { a: "Ana", d: "Beto", c: "Beto", b: "Beto" }, by);
      const c = loads(t, ["Ana", "Beto"], by, src);
      assert.deepEqual([c.get("Ana").m, c.get("Beto").m, c.get("Beto").n], [60, 60, 3]);
    }
    assert.deepEqual([weightOf({}, "tempo"), weightOf({}, "pontos"), weightOf({ m: 40 }, "quantidade")], [NO_TIME, 1, 1]);
  });

  it("a mais pesada não puxa as leves: recebe quem tem menos peso; com o mesmo peso, quem tem menos tarefas; e as iguais, na ordem da lista", () => {
    for (const [heavy, other] of [["Ana", "Beto"], ["Beto", "Ana"]]) {
      const only = { nao: [other] }; // a primeira vai para a heavy, também quando ela não é a primeira da casa
      const points = [{ k: "a", pontos: 10, ...only }, { k: "b", pontos: 3 }, { k: "c", pontos: 3 }, { k: "d", pontos: 3 }];
      assert.deepEqual(divide(points, ["Ana", "Beto"], "pontos"), { a: heavy, b: other, c: other, d: other }, "10 contra 9");
      const time = [{ k: "a", m: 30, ...only }, { k: "b", m: 15 }, { k: "c", m: 15 }, { k: "d", m: 10 }];
      assert.deepEqual(divide(time, ["Ana", "Beto"], "tempo"), { a: heavy, b: other, c: other, d: heavy }, "30 minutos cada, uma tarefa contra duas");
    }
    assert.deepEqual(divide(["a", "b", "c", "d"].map((k) => ({ k })), ["Ana", "Beto"]), { a: "Ana", b: "Beto", c: "Ana", d: "Beto" });
    assert.deepEqual(loads([{ k: "a" }, { k: "b", m: 20, pontos: 5 }], ["Ana"], "tempo", { a: "Ana", b: "Ana" }).get("Ana"), { peso: 35, n: 2, m: 20, pontos: 5 }, "sem o tempo dito, a conta usa 15 minutos, e o total mostra só os ditos");
  });

  it("quem não faz não recebe; o que ninguém faz fica sem ninguém", () => {
    const t = [{ k: "x" }, { k: "y" }, { k: "z" }, { k: "vidro", nao: ["davi"] }, { k: "telhado", nao: ["Ana", "Davi"] }];
    const src = divide(t, ["Ana", "Davi"]);
    assert.equal(src.vidro, "Ana");
    assert.equal(src.telhado, "");
    assert.deepEqual(howManyOf({ x: src.x, y: src.y, z: src.z, vidro: src.vidro }), { Ana: 2, Davi: 2 }, "o resto compensa");
  });

  it("uma que muda de mão vai para quem tem menos, e as outras ficam", () => {
    const t = [{ k: "a" }, { k: "b" }, { k: "c", nao: ["Ana"] }];
    assert.deepEqual(passesOn(t, ["Ana", "Beto", "Carla"], "quantidade", { a: "Ana", b: "Beto", c: "Ana" }, "c"), { a: "Ana", b: "Beto", c: "Carla" });
    const src = { a: "Ana" };
    assert.equal(passesOn(t, ["Ana"], "quantidade", src, "não existe"), src);
  });
});

describe("o que se guarda", () => {
  it("de quem é e quem não faz: nomes curtos, sem repetir", () => {
    assert.deepEqual(cleanField("quem", { [HOME]: { varrer: " Ana ", b: "", c: 5, d: "x".repeat(260) } }), { [HOME]: { varrer: "Ana", d: "x".repeat(200) } });
    assert.deepEqual(cleanField("nao_faz", { [HOME]: { varrer: ["Ana", "Ana", "", 3, "Davi"], b: [], c: "Ana" } }), { [HOME]: { varrer: ["Ana", "Davi"] } });
  });

  it("o aviso do que vence hoje vai só para quem ficou com a tarefa", () => {
    const today = local(2026, 11, 4, 8);
    const itemList = (more) => new Map([[HOME, { name: "Casa", features: F.DUE_DATE, prefs: {}, ...more }]]);
    const items = new Map([[HOME, [{ uid: "1", summary: "Varrer", status: "needs_action", due: "2026-11-04" }, { uid: "2", summary: "Lavar", status: "needs_action", due: "2026-11-04" }]]]);
    const src = (l, who) => dueToday(l, items, today, who).today.map((x) => x.summary);
    const with_ = itemList({ quem: { varrer: "Ana" } });
    assert.deepEqual([src(with_, "ana"), src(with_, "Beto"), src(with_, undefined)], [["Lavar", "Varrer"], ["Lavar"], ["Lavar", "Varrer"]]);
    const ofBeto = itemList({ prefs: { owner: "Beto" }, quem: { varrer: "Ana" } });
    assert.deepEqual([src(ofBeto, "Ana"), src(ofBeto, "Beto")], [["Varrer"], ["Lavar"]], "a lista é do Beto; a dividida é da Ana");
    assert.deepEqual(src(itemList({ prefs: { owner: "Beto" } }), "Ana"), []);
  });

  it("Agrupar por De quem é: a pessoa da tarefa vem antes da dona da lista", () => {
    const l = { id: HOME, owner: "Beto" };
    const g = whoseGroups([{ l, hits: [{ summary: "a" }, { summary: "b" }] }], (x, i) => (i.summary === "a" ? "Ana" : x.owner));
    assert.deepEqual(g.map((x) => [x.name, x.rows.map((r) => r.i.summary)]), [["Ana", ["a"]], ["Beto", ["b"]]]);
    assert.deepEqual(whoseGroups([{ l: { id: "x" }, hits: [{ summary: "c" }] }]).map((x) => x.name), ["De todos"]);
  });
});

// ------------------------------------------------------------ as ferramentas

const HOME4 = [{ name: "Ana", phone: true, home: true }, { name: "Beto", phone: true, home: true }, { name: "Carla", phone: false, home: false }, { name: "Davi", phone: false, home: null }];
function toolDef({ on = {}, pessoas: peopleList = HOME4, falhou: failed = [] } = {}) {
  const store = new Store(tmpDir("resolvia-dividir-"), fakeLog());
  const items = ["Varrer", "Lavar o carro", "Limpar os vidros", "Varrer"].map((summary, k) => ({ uid: `u${k}`, summary, status: "needs_action" }));
  const wrote = [];
  const f = new Tools({
    store,
    lists: async () => [{ id: HOME, name: "Casa", features: 127, hidden: false, owner: "", unavailable: false, due: true }],
    items: async () => items,
    call: async () => {},
    changed() {},
    recurring: { rules: () => [], ruleFor: () => null, setRule() {} },
    inventaria: { state: { comodos: [], itens: [] } },
    placar: { read: () => null, mirrored: () => null },
    on: () => ({ due: true, dividir: true, tempo: true, points: true, ...on }),
    prefs: () => store.prefs.app,
    recipients: async () => [],
    divisao: { pessoas: async () => peopleList, grava: async (x, notify) => (wrote.push([x, notify]), failed) },
    now: () => local(2026, 11, 4, 10).getTime(),
  });
  return { f, store, gravou: wrote, run: async (name, arguments_) => (await f.callFn(name, arguments_, { pessoa: "Ana" })) };
}
const id = (k) => `${HOME}:u${k}`;

describe("resolvia_dividir_tarefas", () => {
  it("primeiro a proposta, sem gravar; quem saiu de casa fica de fora", async () => {
    const t = toolDef();
    const txt = await t.run("dividir_tarefas", { ids: [id(0), id(1), id(2), id(3)] });
    assert.match(txt, /^Proposta \(nada gravado\):\nAna \(1 tarefa\):\n- Varrer \(id todo\.casa:u3\)\nBeto \(1 tarefa\):[^]*\nDavi \(1 tarefa\):/);
    assert.doesNotMatch(txt, /Carla/);
    assert.equal(t.gravou.length, 0);
  });

  it("com valer, grava com as trocas e diz a quem o aviso não chegou", async () => {
    const t = toolDef({ falhou: ["Beto"] });
    const txt = await t.run("dividir_tarefas", { ids: [id(0), id(1), id(2)], pessoas: ["ana", "Beto"], trocas: [{ id: id(1), pessoa: "Carla" }], valer: true });
    assert.match(txt, /^Dividido:/);
    assert.match(txt, /Carla \(1 tarefa\):\n- Lavar o carro/);
    assert.match(txt, /O aviso não chegou a Beto\./);
    const [[items, notify]] = t.gravou;
    assert.equal(notify, true);
    assert.deepEqual(items.find((x) => x.summary === "Lavar o carro"), { entity_id: HOME, summary: "Lavar o carro", quem: "Carla" });
    await t.run("dividir_tarefas", { ids: [id(0), id(1)], pessoas: ["Ana", "Beto"], valer: true, avisar: false });
    assert.equal(t.gravou[1][1], false);
  });

  it("pelo tempo e pelos pontos, com a soma; quem não faz não recebe", async () => {
    const t = toolDef();
    t.store.putInTasks("tempos", [{ entity_id: HOME, summary: "Varrer", valor: 20 }, { entity_id: HOME, summary: "Lavar o carro", valor: 60 }]);
    t.store.setPoints(HOME, "Varrer", 5);
    t.store.putInTasks("nao_faz", [{ entity_id: HOME, summary: "Limpar os vidros", valor: ["Ana", "Beto"] }]);
    const who = { ids: [id(0), id(1), id(2)], pessoas: ["Ana", "Beto"] };
    const duration = await t.run("dividir_tarefas", { ...who, por: "tempo" });
    assert.match(duration, /Ana \(1 tarefa, 60 min\)[^]*Beto \(1 tarefa, 20 min\)[^]*Ninguém faz:\n- Limpar os vidros/);
    assert.match(await t.run("dividir_tarefas", { ...who, por: "pontos" }), /1 tarefa, 5 pontos/);
    t.store.putInTasks("nao_faz", [{ entity_id: HOME, summary: "Varrer", valor: ["Ana", "Beto"] }]);
    await assert.rejects(t.run("dividir_tarefas", { ...who, ids: [id(0), id(2)], valer: true }), /Ninguém faz essas/);
  });

  it("o que falta ou não existe é dito", async () => {
    const t = toolDef();
    await assert.rejects(t.run("dividir_tarefas", { ids: [id(0)] }), /duas tarefas ou mais/);
    await assert.rejects(t.run("dividir_tarefas", { ids: [id(0), id(1)], pessoas: ["Zeca"] }), /Não achei Zeca na casa\. As pessoas: Ana, Beto, Carla, Davi/);
    await assert.rejects(t.run("dividir_tarefas", { ids: [id(0), id(1)], pessoas: ["Ana"] }), /pelo menos duas pessoas/);
    await assert.rejects(t.run("dividir_tarefas", { ids: [id(0), id(1)], trocas: [{ id: "todo.casa:zz", pessoa: "Ana" }] }), /trocas: use os ids/);
    await assert.rejects(toolDef({ pessoas: [] }).run("dividir_tarefas", { ids: [id(0), id(1)] }), /nenhuma/);
    await assert.rejects(toolDef({ on: { dividir: false } }).run("editar_tarefa", { id: id(0), de_quem: "Ana" }), /Dividir as tarefas está/);
  });

  it("de_quem numa tarefa: põe, aparece, conta em por_pessoa e sai", async () => {
    const t = toolDef();
    await t.run("editar_tarefa", { id: id(1), de_quem: "Ana" });
    assert.equal(t.store.ofTask("quem", HOME, "Lavar o carro"), "Ana");
    assert.match(await t.run("tarefas", {}), /"de_quem": ?"Ana"/);
    const r = JSON.parse(await t.run("por_pessoa", {}));
    assert.deepEqual([r.pessoas, r.da_casa.pendentes], [[{ nome: "Ana", pendentes: 1, atrasadas: 0, hoje: 0 }], 3]);
    await t.run("editar_tarefa", { id: id(1), de_quem: "" });
    assert.equal(t.store.ofTask("quem", HOME, "Lavar o carro"), null);
  });

  it("de_quem com o nome dito pela metade fica como a casa o guarda, na tarefa e na lista; quem não é da casa é recusado", async () => {
    const t = toolDef({ on: { owners: true }, pessoas: [{ name: "Ana Souza" }, { name: "Beto Souza" }, { name: "Beto Lima" }] });
    await t.run("editar_tarefa", { id: id(1), de_quem: "ana" });
    await t.run("alterar_tarefas", { ids: [id(2)], de_quem: "beto lima" });
    await t.run("editar_lista", { lista: "Casa", de_quem: "Ana" });
    assert.deepEqual([t.store.ofTask("quem", HOME, "Lavar o carro"), t.store.ofTask("quem", HOME, "Limpar os vidros"), t.store.owners[HOME]], ["Ana Souza", "Beto Lima", "Ana Souza"], "o aviso do que vence hoje acha a pessoa pelo nome inteiro");
    for (const [tool, who] of [["editar_tarefa", { id: id(1) }], ["editar_lista", { lista: "Casa" }]])
      for (const de_quem of ["Zeca", "Beto"]) await assert.rejects(t.run(tool, { ...who, de_quem }), /Não achei (Zeca|Beto) na casa\. As pessoas: Ana Souza, Beto Souza, Beto Lima\./);
    await t.run("editar_lista", { lista: "Casa", de_quem: "todos" });
    assert.equal(t.store.owners[HOME], undefined);
    const away = toolDef({ pessoas: [] });
    await away.run("editar_tarefa", { id: id(1), de_quem: "Ana" });
    assert.equal(away.store.ofTask("quem", HOME, "Lavar o carro"), "Ana", "sem as pessoas, fica o nome dito");
  });
});

// ------------------------------------------------------------ a tela

class Base extends hostOf(PointsMixin, RoomsMixin, ExternalMixin) {}
const Screen = SplitMixin(OnNowMixin(Base));
function screen({ app = { dividir_on: true }, pessoas: peopleList = HOME4, linhas: rows } = {}) {
  const t = new Screen(null);
  const home = { id: HOME, name: "Casa", features: 127 };
  const garden = { id: GARDEN, name: "Jardim", features: 127, owner: "Beto" };
  Object.assign(t, {
    mandou: [],
    toasts: [],
    _prefs: { app: structuredClone(app) },
    _sheet: null,
    _form: null,
    _daTarefa: {},
    _people: ["Ana", "Beto"],
    _app: (k, d) => t._prefs.app[k] ?? d,
    _saveAppPrefs: async (m) => {
      for (const [k, v] of Object.entries(m)) if (v == null) delete t._prefs.app[k];
        else t._prefs.app[k] = v;
      return true;
    },
    _ownersOn: () => false,
    _aiOn: () => false,
    _ptsActive: () => !!t.pontos,
    _rawPoints: (id, name) => (t.pontos || {})[name] || 0,
    _personColor: (n) => (n === "Ana" ? "--c:#f00" : ""),
    _bulkRows: () => rows || [{ l: home, i: { summary: "Varrer" } }, { l: home, i: { summary: "varrer" } }, { l: home, i: { summary: "Lavar o carro" } }, { l: garden, i: { summary: "Regar" } }, { l: garden, i: { summary: "Podar" } }],
    _bsel: { keys: new Set() },
    _endBulk: () => (t.acabou = "tarefas"),
    _endSelect: () => (t.acabou = "lista"),
    _haptic() {},
    _showToast: (x, action) => t.toasts.push({ x, acao: action }),
    _openSheet: (s, f) => ((t._sheet = s), (t._form = f)),
    _closeSheet: () => ((t._sheet = null), (t._form = null)),
    _requestClose: () => ((t._sheet = null), (t._form = null)),
    _setForm: (m) => (t._form = { ...t._form, ...m }),
    hass: {
      resolvia: {},
      callWS: async (m) => {
        t.mandou.push(m);
        if (t.cai) throw t.cai;
        if (m.type === "resolvia/dividir/pessoas") return peopleList;
        const put = (field, x, value) => (t._daTarefa = { ...t._daTarefa, [field]: withAmount(field, t._daTarefa[field], x.entity_id, taskKey(x.summary), value, x.previous_summary && taskKey(x.previous_summary)) });
        if (m.type === "resolvia/tarefa/set") for (const x of m.itens) put(m.campo, x, x.valor);
        if (m.type === "resolvia/dividir") for (const x of m.itens) put("quem", x, x.quem);
        return m.type === "resolvia/dividir" ? { ...t._daTarefa, falhou: t.falhou || [] } : t._daTarefa;
      },
    },
  });
  return t;
}
const pause = () => new Promise((r) => setImmediate(r));
const dialog = (t) => t._renderSplitSheet();
const parts = (t) => t._form.linhas.map((x) => [x.nome, t._form.de[x.k]]);

describe("a janela Dividir", () => {
  it("desligada, nem o botão nem o campo nem a etiqueta; a chave em Opções", () => {
    const t = screen({ app: {} });
    t._daTarefa = { quem: { [HOME]: { varrer: "Ana" } } };
    assert.equal(text(t._renderSelSplit()), "");
    assert.equal(text(t._renderOwnerField({})), "");
    assert.equal(text(t._renderOwnerTag(HOME, { summary: "Varrer" })), "");
    assert.equal(t._byPerson(), false);
    const sw = (on, name, ev) => html`<input aria-label=${name} .checked=${on} @change=${ev} />`;
    fire(t._renderSplitOption(sw), "Dividir as tarefas", "change", { target: { checked: true } });
    assert.deepEqual(t._prefs.app, { dividir_on: true });
    assert.equal(t._byPerson(), true);
    assert.match(text(t._renderOwnerTag(HOME, { summary: "Varrer" })), /Ana/);
    assert.equal(text(t._renderOwnerTag(HOME, { summary: "Varrer", status: "completed" })), "");
    assert.equal(t._whose({ id: HOME }, { summary: "Varrer" }), "Ana");
    assert.equal(t._whose({ id: HOME, owner: "Beto" }, { summary: "Outra" }), "Beto");
    fire(t._renderSplitOption(sw), "Dividir as tarefas", "change", { target: { checked: false } });
    assert.deepEqual(t._prefs.app, {});
  });

  it("abre com quem está em casa e já repartido; duas com o mesmo nome são uma só", async () => {
    const t = screen();
    click(t._renderSelSplit(), "Dividir");
    await pause();
    assert.equal(t._sheet, "dividir");
    assert.equal(t._form.linhas.length, 4);
    assert.deepEqual(t._form.quem, ["Ana", "Beto"]);
    assert.deepEqual(howManyOf(t._form.de), { Ana: 2, Beto: 2 });
    const x = text(dialog(t));
    assert.match(x, /Dividir 4 tarefas/);
    assert.match(x, /Ana.*2 tarefas/);
    assert.doesNotMatch(x, /Dividir por/, "sem pontos nem tempo, só a quantidade");
  });

  it("sem ninguém marcado em casa: quem o Home Assistant não sabe onde está, ou todos", async () => {
    const opens = async (peopleList) => {
      const t = screen({ pessoas: peopleList });
      await t._openSplit();
      return t._form.quem;
    };
    assert.deepEqual(await opens([{ name: "Ana", home: null }, { name: "Beto", home: null }, { name: "Carla", home: false }]), ["Ana", "Beto"]);
    assert.deepEqual(await opens([{ name: "Ana", home: false }, { name: "Beto", home: false }]), ["Ana", "Beto"]);
  });

  it("o erro ao abrir é dito; menos de duas tarefas não abre", async () => {
    const t = screen();
    t.cai = Object.assign(new Error("x"), { code: "send_failed" });
    await t._openSplit();
    assert.equal(t._sheet, null);
    assert.match(t.toasts[0].x, /Não consegui ver as pessoas/);
    const single = screen({ linhas: [{ l: { id: HOME, name: "Casa" }, i: { summary: "Varrer" } }] });
    assert.match(controls(single._renderSelSplit())[0].attrs, /disabled/);
    await single._openSplit();
    assert.equal(single._sheet, null);
    single._dividirAbre = true;
    await single._openSplit();
    assert.equal(single.mandou.length, 1);
  });

  it("tirar e pôr alguém refaz a conta; com uma pessoa só, pede duas", async () => {
    const t = screen();
    await t._openSplit();
    click(dialog(t), "Carla");
    assert.deepEqual(t._form.quem, ["Ana", "Beto", "Carla"]);
    assert.deepEqual(howManyOf(t._form.de), { Ana: 2, Beto: 1, Carla: 1 });
    assert.match(text(dialog(t)), /Sem celular no Home Assistant: Carla/);
    const back = noSite({ base: "site" });
    assert.match(text(dialog(t)), /Sem celular para Carla: cada um liga os avisos no próprio aparelho, em A sua conta\./);
    back();
    click(dialog(t), "Carla");
    click(dialog(t), "Beto");
    assert.match(text(dialog(t)), /Escolha pelo menos duas pessoas/);
    const so = screen({ pessoas: [{ name: "Ana", home: true }] });
    await so._openSplit();
    assert.match(text(dialog(so)), /O Home Assistant só tem uma pessoa\./, "sem os pontos ligados, nada do placar");
  });

  it("o toque na tarefa passa para outra pessoa", async () => {
    const t = screen();
    await t._openSplit();
    const [name, src] = parts(t)[0];
    const another = src === "Ana" ? "Beto" : "Ana";
    click(dialog(t), new RegExp(`^${name}`));
    assert.ok(labels(dialog(t)).some((x) => x.includes(`${src} não faz isso`)));
    const [part] = controls(dialog(t)).filter((b) => b.text === another && /role="radio"/.test(b.attrs));
    part.on.click();
    assert.equal(parts(t)[0][1], another);
    assert.equal(t._form.abertaOpen, "");
    click(dialog(t), new RegExp(`^${name}`));
    click(dialog(t), new RegExp(`^${name}`));
    assert.equal(t._form.abertaOpen, "", "o mesmo toque fecha");
  });

  it("«não faz isso» fica guardado, passa a tarefa adiante e o mesmo botão tira", async () => {
    const t = screen();
    await t._openSplit();
    const [x] = t._form.linhas;
    const src = t._form.de[x.k];
    click(dialog(t), new RegExp(`^${x.nome}`));
    click(dialog(t), `${src} não faz isso`);
    await pause();
    assert.deepEqual(t._daTarefa.nao_faz, { [HOME]: { varrer: [src] } });
    const another = t._form.de[x.k];
    assert.notEqual(another, src);
    click(dialog(t), `${another} não faz isso`);
    await pause();
    assert.equal(t._form.de[x.k], "");
    assert.match(text(dialog(t)), /Ninguém faz.*1 tarefa/);
    click(dialog(t), `${src} não faz isso`);
    await pause();
    assert.equal(t._form.de[x.k], src, "voltou a fazer, e a tarefa que estava sem ninguém é de quem faz");
    click(dialog(t), `${another} não faz isso`);
    await pause();
    assert.deepEqual(t._daTarefa.nao_faz, {});
    t.cai = new Error("caiu");
    const was = t._form;
    await t._doesNotDo(x, "Ana");
    assert.equal(t._form, was, "não gravou: nada muda");
  });

  it("pelos pontos e pelo tempo, só com cada recurso ligado", async () => {
    const t = screen({ app: { dividir_on: true, tempo_on: true } });
    t.pontos = { Varrer: 3 };
    t._daTarefa = { tempos: { [HOME]: { varrer: { m: 60 } } } };
    await t._openSplit();
    click(dialog(t), "Pontos");
    assert.match(text(dialog(t)), /3 pontos/);
    assert.match(text(dialog(t)), /sem pontos/);
    click(dialog(t), "Tempo");
    await pause();
    assert.match(text(dialog(t)), /1\s?h/);
    assert.match(text(dialog(t)), /· sem tempo/);
    assert.deepEqual(howManyOf(t._form.de), { Ana: 1, Beto: 3 });
  });

  it("com a IA, o palpite chega e a conta se refaz, se ninguém mexeu", async () => {
    const t = screen({ app: { dividir_on: true, tempo_on: true } });
    t._aiOn = () => true;
    await t._openSplit();
    t._guessTimes = async (rows) => {
      assert.equal(rows.length, 4);
      t._daTarefa = { tempos: { [HOME]: { varrer: { m: 100, ia: true } } } };
    };
    await t._splitBy("tempo");
    assert.deepEqual(howManyOf(t._form.de), { Ana: 1, Beto: 3 });
    t._tempoPensa = true;
    assert.match(text(dialog(t)), /Vendo quanto tempo leva/);
    t._daTarefa = { tempos: { [HOME]: { varrer: { m: 1 }, "lavar o carro": { m: 1 } }, [GARDEN]: { regar: { m: 1 }, podar: { m: 1 } } } };
    t._guessTimes = async () => assert.fail("todas têm tempo: nada a perguntar");
    await t._splitBy("tempo");
  });

  it("Dividir grava, avisa, fecha o Selecionar e o Desfazer volta", async () => {
    const t = screen();
    t._daTarefa = { quem: { [HOME]: { varrer: "Carla" } } };
    t.falhou = ["Beto"];
    await t._openSplit();
    fire(dialog(t), "Avisar no celular", "change", { target: { checked: false } });
    click(dialog(t), "Dividir");
    await pause();
    const m = t.mandou.at(-1);
    assert.equal(m.type, "resolvia/dividir");
    assert.equal(m.avisar, false);
    assert.equal(m.itens.length, 4);
    assert.equal(t._prefs.app.dividir_calado, true, "a escolha do aviso fica");
    assert.equal(t._sheet, null);
    assert.equal(t.acabou, "tarefas");
    assert.match(t.toasts[0].x, /4 tarefas divididas entre 2 pessoas\. O aviso não chegou a Beto\./);
    await t.toasts[0].acao.run();
    assert.deepEqual(t._daTarefa.quem, { [HOME]: { varrer: "Carla" } });
    t._bsel = null;
    await t._openSplit();
    assert.equal(t._form.avisar, false);
    t._setForm({ avisar: true });
    await t._splitSave();
    assert.equal(t._prefs.app.dividir_calado, undefined);
    assert.equal(t.acabou, "lista");
  });

  it("não gravou: a janela fica aberta, com a divisão", async () => {
    const t = screen();
    await t._openSplit();
    t.cai = Object.assign(new Error("x"), { code: "send_failed" });
    await t._splitSave();
    assert.equal(t._sheet, "dividir");
    assert.equal(t._form.busy, false);
    t._form = { ...t._form, busy: true };
    const n = t.mandou.length;
    await t._splitSave();
    assert.equal(t.mandou.length, n, "o segundo toque não manda de novo");
  });

  it("o De quem é do Editar tarefa: escolhe, tira e guarda com o nome novo", async () => {
    const t = screen();
    t._form = { dono: "Carla", donoOrig: "Carla" };
    assert.match(text(t._renderOwnerField(t._form)), /Todos.*Ana.*Beto.*Carla/);
    click(t._renderOwnerField(t._form), "Beto");
    assert.equal(t._form.dono, "Beto");
    await t._saveTaskOwner(HOME, "Varrer", t._form);
    assert.deepEqual(t._daTarefa.quem, { [HOME]: { varrer: "Beto" } });
    const n = t.mandou.length;
    await t._saveTaskOwner(HOME, "Varrer", { dono: "Beto", donoOrig: "Beto" });
    assert.equal(t.mandou.length, n, "nada mudou: nenhum pedido");
    await t._saveTaskOwner(HOME, "Varrer tudo", { dono: "Beto", donoOrig: "Beto" }, "Varrer");
    assert.deepEqual(t._daTarefa.quem, { [HOME]: { "varrer tudo": "Beto" } });
    click(t._renderOwnerField(t._form), "Todos");
    assert.equal(t._form.dono, null);
    t._people = undefined;
    t._loadPeople = () => (t.leu = true);
    assert.equal(text(t._renderOwnerField({})), "");
    assert.ok(t.leu);
    assert.equal(text(t._renderOwnerField({ mirrored: true })), "");
  });
});
