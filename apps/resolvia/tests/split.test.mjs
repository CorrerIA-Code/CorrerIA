// «Dividir as tarefas»: a conta (services/split-tasks.js), o que o servidor guarda, o aviso do que vence hoje, as ferramentas do CorrerIA e a janela da
// tela (split-tasks.js). Pessoas e tarefas inventadas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { text, click, fire, labels, controls, hostOf, noSite } from "./_lit.mjs"; // antes da tela: o Lit pede um HTMLElement
import { html } from "../frontend/vendor/lit-all.min.js";
import { cargas, divide, pesoDe, repassa, SEM_TEMPO } from "../rootfs/app/services/split-tasks.js";
import { comValor, limpaCampo } from "../rootfs/app/services/per-task.js";
import { dueToday } from "../rootfs/app/services/due-alert.js";
import { Ferramentas } from "../rootfs/app/ai/tools.js";
import { Store } from "../rootfs/app/data/store.js";
import { DividirMixin } from "../frontend/src/components/split-tasks.js";
import { NoAgoraMixin } from "../frontend/src/screens/now-extras.js";
import { PointsMixin } from "../frontend/src/screens/points.js";
import { RoomsMixin } from "../frontend/src/screens/rooms.js";
import { ExternalMixin } from "../frontend/src/components/external.js";
import { F, gruposDeQuem, taskKey } from "../frontend/src/helpers/util.js";
import { fakeLog, local, tmpDir } from "./_helpers.mjs";

const CASA = "todo.casa";
const JARDIM = "todo.jardim";
const quantas = (de) => Object.values(de).reduce((o, n) => ({ ...o, [n]: (o[n] || 0) + 1 }), {});

describe("a conta da divisão", () => {
  const doze = Array.from({ length: 12 }, (_, i) => ({ k: `t${i}`, pontos: 0, m: 0, nao: [] }));

  it("por quantidade: 12 tarefas entre 4 pessoas, 3 para cada", () => {
    assert.deepEqual(quantas(divide(doze, ["Ana", "Beto", "Carla", "Davi"])), { Ana: 3, Beto: 3, Carla: 3, Davi: 3 });
    assert.deepEqual(quantas(divide(doze.slice(0, 5), ["Ana", "Beto"])), { Ana: 3, Beto: 2 });
  });

  it("pelo tempo e pelos pontos: o que fica igual é a soma", () => {
    const t = [["a", 60], ["b", 10], ["c", 20], ["d", 30]].map(([k, m]) => ({ k, m, pontos: m / 10 }));
    for (const por of ["tempo", "pontos"]) {
      const de = divide(t, ["Ana", "Beto"], por);
      assert.deepEqual(de, { a: "Ana", d: "Beto", c: "Beto", b: "Beto" }, por);
      const c = cargas(t, ["Ana", "Beto"], por, de);
      assert.deepEqual([c.get("Ana").m, c.get("Beto").m, c.get("Beto").n], [60, 60, 3]);
    }
    assert.deepEqual([pesoDe({}, "tempo"), pesoDe({}, "pontos"), pesoDe({ m: 40 }, "quantidade")], [SEM_TEMPO, 1, 1]);
  });

  it("quem não faz não recebe; o que ninguém faz fica sem ninguém", () => {
    const t = [{ k: "x" }, { k: "y" }, { k: "z" }, { k: "vidro", nao: ["davi"] }, { k: "telhado", nao: ["Ana", "Davi"] }];
    const de = divide(t, ["Ana", "Davi"]);
    assert.equal(de.vidro, "Ana");
    assert.equal(de.telhado, "");
    assert.deepEqual(quantas({ x: de.x, y: de.y, z: de.z, vidro: de.vidro }), { Ana: 2, Davi: 2 }, "o resto compensa");
  });

  it("uma que muda de mão vai para quem tem menos, e as outras ficam", () => {
    const t = [{ k: "a" }, { k: "b" }, { k: "c", nao: ["Ana"] }];
    assert.deepEqual(repassa(t, ["Ana", "Beto", "Carla"], "quantidade", { a: "Ana", b: "Beto", c: "Ana" }, "c"), { a: "Ana", b: "Beto", c: "Carla" });
    const de = { a: "Ana" };
    assert.equal(repassa(t, ["Ana"], "quantidade", de, "não existe"), de);
  });
});

describe("o que se guarda", () => {
  it("de quem é e quem não faz: nomes curtos, sem repetir", () => {
    assert.deepEqual(limpaCampo("quem", { [CASA]: { varrer: " Ana ", b: "", c: 5, d: "x".repeat(60) } }), { [CASA]: { varrer: "Ana", d: "x".repeat(40) } });
    assert.deepEqual(limpaCampo("nao_faz", { [CASA]: { varrer: ["Ana", "Ana", "", 3, "Davi"], b: [], c: "Ana" } }), { [CASA]: { varrer: ["Ana", "Davi"] } });
  });

  it("o aviso do que vence hoje vai só para quem ficou com a tarefa", () => {
    const hoje = local(2026, 11, 4, 8);
    const lista = (mais) => new Map([[CASA, { name: "Casa", features: F.DUE_DATE, prefs: {}, ...mais }]]);
    const itens = new Map([[CASA, [{ uid: "1", summary: "Varrer", status: "needs_action", due: "2026-11-04" }, { uid: "2", summary: "Lavar", status: "needs_action", due: "2026-11-04" }]]]);
    const de = (l, quem) => dueToday(l, itens, hoje, quem).today.map((x) => x.summary);
    const com = lista({ quem: { varrer: "Ana" } });
    assert.deepEqual([de(com, "ana"), de(com, "Beto"), de(com, undefined)], [["Lavar", "Varrer"], ["Lavar"], ["Lavar", "Varrer"]]);
    const doBeto = lista({ prefs: { owner: "Beto" }, quem: { varrer: "Ana" } });
    assert.deepEqual([de(doBeto, "Ana"), de(doBeto, "Beto")], [["Varrer"], ["Lavar"]], "a lista é do Beto; a dividida é da Ana");
    assert.deepEqual(de(lista({ prefs: { owner: "Beto" } }), "Ana"), []);
  });

  it("Agrupar por De quem é: a pessoa da tarefa vem antes da dona da lista", () => {
    const l = { id: CASA, owner: "Beto" };
    const g = gruposDeQuem([{ l, hits: [{ summary: "a" }, { summary: "b" }] }], (x, i) => (i.summary === "a" ? "Ana" : x.owner));
    assert.deepEqual(g.map((x) => [x.name, x.rows.map((r) => r.i.summary)]), [["Ana", ["a"]], ["Beto", ["b"]]]);
    assert.deepEqual(gruposDeQuem([{ l: { id: "x" }, hits: [{ summary: "c" }] }]).map((x) => x.name), ["De todos"]);
  });
});

// ------------------------------------------------------------ as ferramentas

const CASA4 = [{ name: "Ana", phone: true, home: true }, { name: "Beto", phone: true, home: true }, { name: "Carla", phone: false, home: false }, { name: "Davi", phone: false, home: null }];
function ferr({ on = {}, pessoas = CASA4, falhou = [] } = {}) {
  const store = new Store(tmpDir("resolvia-dividir-"), fakeLog());
  const itens = ["Varrer", "Lavar o carro", "Limpar os vidros", "Varrer"].map((summary, k) => ({ uid: `u${k}`, summary, status: "needs_action" }));
  const gravou = [];
  const f = new Ferramentas({
    store,
    lists: async () => [{ id: CASA, name: "Casa", features: 127, hidden: false, owner: "", unavailable: false, due: true }],
    items: async () => itens,
    call: async () => {},
    changed() {},
    recurring: { rules: () => [], ruleFor: () => null, setRule() {} },
    inventaria: { state: { comodos: [], itens: [] } },
    placar: { read: () => null, mirrored: () => null },
    on: () => ({ due: true, dividir: true, tempo: true, points: true, ...on }),
    prefs: () => store.prefs.app,
    recipients: async () => [],
    divisao: { pessoas: async () => pessoas, grava: async (x, avisar) => (gravou.push([x, avisar]), falhou) },
    now: () => local(2026, 11, 4, 10).getTime(),
  });
  return { f, store, gravou, run: async (nome, argumentos) => (await f.chamar(nome, argumentos, { pessoa: "Ana" })) };
}
const id = (k) => `${CASA}:u${k}`;

describe("resolvia_dividir_tarefas", () => {
  it("primeiro a proposta, sem gravar; quem saiu de casa fica de fora", async () => {
    const t = ferr();
    const txt = await t.run("dividir_tarefas", { ids: [id(0), id(1), id(2), id(3)] });
    assert.match(txt, /^Proposta \(nada gravado\):\nAna \(1 tarefa\):\n- Varrer \(id todo\.casa:u3\)\nBeto \(1 tarefa\):[^]*\nDavi \(1 tarefa\):/);
    assert.doesNotMatch(txt, /Carla/);
    assert.equal(t.gravou.length, 0);
  });

  it("com valer, grava com as trocas e diz a quem o aviso não chegou", async () => {
    const t = ferr({ falhou: ["Beto"] });
    const txt = await t.run("dividir_tarefas", { ids: [id(0), id(1), id(2)], pessoas: ["ana", "Beto"], trocas: [{ id: id(1), pessoa: "Carla" }], valer: true });
    assert.match(txt, /^Dividido:/);
    assert.match(txt, /Carla \(1 tarefa\):\n- Lavar o carro/);
    assert.match(txt, /O aviso não chegou a Beto\./);
    const [[itens, avisar]] = t.gravou;
    assert.equal(avisar, true);
    assert.deepEqual(itens.find((x) => x.summary === "Lavar o carro"), { entity_id: CASA, summary: "Lavar o carro", quem: "Carla" });
    await t.run("dividir_tarefas", { ids: [id(0), id(1)], pessoas: ["Ana", "Beto"], valer: true, avisar: false });
    assert.equal(t.gravou[1][1], false);
  });

  it("pelo tempo e pelos pontos, com a soma; quem não faz não recebe", async () => {
    const t = ferr();
    t.store.poeNasTarefas("tempos", [{ entity_id: CASA, summary: "Varrer", valor: 20 }, { entity_id: CASA, summary: "Lavar o carro", valor: 60 }]);
    t.store.setPoints(CASA, "Varrer", 5);
    t.store.poeNasTarefas("nao_faz", [{ entity_id: CASA, summary: "Limpar os vidros", valor: ["Ana", "Beto"] }]);
    const quem = { ids: [id(0), id(1), id(2)], pessoas: ["Ana", "Beto"] };
    const tempo = await t.run("dividir_tarefas", { ...quem, por: "tempo" });
    assert.match(tempo, /Ana \(1 tarefa, 60 min\)[^]*Beto \(1 tarefa, 20 min\)[^]*Ninguém faz:\n- Limpar os vidros/);
    assert.match(await t.run("dividir_tarefas", { ...quem, por: "pontos" }), /1 tarefa, 5 pontos/);
    t.store.poeNasTarefas("nao_faz", [{ entity_id: CASA, summary: "Varrer", valor: ["Ana", "Beto"] }]);
    await assert.rejects(t.run("dividir_tarefas", { ...quem, ids: [id(0), id(2)], valer: true }), /Ninguém faz essas/);
  });

  it("o que falta ou não existe é dito", async () => {
    const t = ferr();
    await assert.rejects(t.run("dividir_tarefas", { ids: [id(0)] }), /duas tarefas ou mais/);
    await assert.rejects(t.run("dividir_tarefas", { ids: [id(0), id(1)], pessoas: ["Zeca"] }), /Não achei Zeca na casa\. As pessoas: Ana, Beto, Carla, Davi/);
    await assert.rejects(t.run("dividir_tarefas", { ids: [id(0), id(1)], pessoas: ["Ana"] }), /pelo menos duas pessoas/);
    await assert.rejects(t.run("dividir_tarefas", { ids: [id(0), id(1)], trocas: [{ id: "todo.casa:zz", pessoa: "Ana" }] }), /trocas: use os ids/);
    await assert.rejects(ferr({ pessoas: [] }).run("dividir_tarefas", { ids: [id(0), id(1)] }), /nenhuma/);
    await assert.rejects(ferr({ on: { dividir: false } }).run("editar_tarefa", { id: id(0), de_quem: "Ana" }), /Dividir as tarefas está/);
  });

  it("de_quem numa tarefa: põe, aparece, conta em por_pessoa e sai", async () => {
    const t = ferr();
    await t.run("editar_tarefa", { id: id(1), de_quem: "Ana" });
    assert.equal(t.store.daTarefa("quem", CASA, "Lavar o carro"), "Ana");
    assert.match(await t.run("tarefas", {}), /"de_quem": ?"Ana"/);
    const r = JSON.parse(await t.run("por_pessoa", {}));
    assert.deepEqual([r.pessoas, r.da_casa.pendentes], [[{ nome: "Ana", pendentes: 1, atrasadas: 0, hoje: 0 }], 3]);
    await t.run("editar_tarefa", { id: id(1), de_quem: "" });
    assert.equal(t.store.daTarefa("quem", CASA, "Lavar o carro"), null);
  });
});

// ------------------------------------------------------------ a tela

class Base extends hostOf(PointsMixin, RoomsMixin, ExternalMixin) {}
const Tela = DividirMixin(NoAgoraMixin(Base));
function tela({ app = { dividir_on: true }, pessoas = CASA4, linhas } = {}) {
  const t = new Tela(null);
  const casa = { id: CASA, name: "Casa", features: 127 };
  const jardim = { id: JARDIM, name: "Jardim", features: 127, owner: "Beto" };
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
    _rawPoints: (id, nome) => (t.pontos || {})[nome] || 0,
    _pessoaCor: (n) => (n === "Ana" ? "--c:#f00" : ""),
    _bulkRows: () => linhas || [{ l: casa, i: { summary: "Varrer" } }, { l: casa, i: { summary: "varrer" } }, { l: casa, i: { summary: "Lavar o carro" } }, { l: jardim, i: { summary: "Regar" } }, { l: jardim, i: { summary: "Podar" } }],
    _bsel: { keys: new Set() },
    _endBulk: () => (t.acabou = "tarefas"),
    _endSelect: () => (t.acabou = "lista"),
    _haptic() {},
    _showToast: (x, acao) => t.toasts.push({ x, acao }),
    _openSheet: (s, f) => ((t._sheet = s), (t._form = f)),
    _closeSheet: () => ((t._sheet = null), (t._form = null)),
    _fechar: () => ((t._sheet = null), (t._form = null)),
    _setForm: (m) => (t._form = { ...t._form, ...m }),
    hass: {
      resolvia: {},
      callWS: async (m) => {
        t.mandou.push(m);
        if (t.cai) throw t.cai;
        if (m.type === "resolvia/dividir/pessoas") return pessoas;
        const poe = (campo, x, valor) => (t._daTarefa = { ...t._daTarefa, [campo]: comValor(campo, t._daTarefa[campo], x.entity_id, taskKey(x.summary), valor, x.previous_summary && taskKey(x.previous_summary)) });
        if (m.type === "resolvia/tarefa/set") for (const x of m.itens) poe(m.campo, x, x.valor);
        if (m.type === "resolvia/dividir") for (const x of m.itens) poe("quem", x, x.quem);
        return m.type === "resolvia/dividir" ? { ...t._daTarefa, falhou: t.falhou || [] } : t._daTarefa;
      },
    },
  });
  return t;
}
const pausa = () => new Promise((r) => setImmediate(r));
const janela = (t) => t._renderDividirSheet();
const partes = (t) => t._form.linhas.map((x) => [x.nome, t._form.de[x.k]]);

describe("a janela Dividir", () => {
  it("desligada, nem o botão nem o campo nem a etiqueta; a chave em Opções", () => {
    const t = tela({ app: {} });
    t._daTarefa = { quem: { [CASA]: { varrer: "Ana" } } };
    assert.equal(text(t._renderSelDividir()), "");
    assert.equal(text(t._renderDonoField({})), "");
    assert.equal(text(t._renderDonoTag(CASA, { summary: "Varrer" })), "");
    assert.equal(t._porPessoa(), false);
    const sw = (on, nome, ev) => html`<input aria-label=${nome} .checked=${on} @change=${ev} />`;
    fire(t._renderDividirOption(sw), "Dividir as tarefas", "change", { target: { checked: true } });
    assert.deepEqual(t._prefs.app, { dividir_on: true });
    assert.equal(t._porPessoa(), true);
    assert.match(text(t._renderDonoTag(CASA, { summary: "Varrer" })), /Ana/);
    assert.equal(text(t._renderDonoTag(CASA, { summary: "Varrer", status: "completed" })), "");
    assert.equal(t._deQuem({ id: CASA }, { summary: "Varrer" }), "Ana");
    assert.equal(t._deQuem({ id: CASA, owner: "Beto" }, { summary: "Outra" }), "Beto");
    fire(t._renderDividirOption(sw), "Dividir as tarefas", "change", { target: { checked: false } });
    assert.deepEqual(t._prefs.app, {});
  });

  it("abre com quem está em casa e já repartido; duas com o mesmo nome são uma só", async () => {
    const t = tela();
    click(t._renderSelDividir(), "Dividir");
    await pausa();
    assert.equal(t._sheet, "dividir");
    assert.equal(t._form.linhas.length, 4);
    assert.deepEqual(t._form.quem, ["Ana", "Beto"]);
    assert.deepEqual(quantas(t._form.de), { Ana: 2, Beto: 2 });
    const x = text(janela(t));
    assert.match(x, /Dividir 4 tarefas/);
    assert.match(x, /Ana.*2 tarefas/);
    assert.doesNotMatch(x, /Dividir por/, "sem pontos nem tempo, só a quantidade");
  });

  it("sem ninguém marcado em casa: quem o Home Assistant não sabe onde está, ou todos", async () => {
    const abre = async (pessoas) => {
      const t = tela({ pessoas });
      await t._openDividir();
      return t._form.quem;
    };
    assert.deepEqual(await abre([{ name: "Ana", home: null }, { name: "Beto", home: null }, { name: "Carla", home: false }]), ["Ana", "Beto"]);
    assert.deepEqual(await abre([{ name: "Ana", home: false }, { name: "Beto", home: false }]), ["Ana", "Beto"]);
  });

  it("o erro ao abrir é dito; menos de duas tarefas não abre", async () => {
    const t = tela();
    t.cai = Object.assign(new Error("x"), { code: "send_failed" });
    await t._openDividir();
    assert.equal(t._sheet, null);
    assert.match(t.toasts[0].x, /Não consegui ver as pessoas/);
    const uma = tela({ linhas: [{ l: { id: CASA, name: "Casa" }, i: { summary: "Varrer" } }] });
    assert.match(controls(uma._renderSelDividir())[0].attrs, /disabled/);
    await uma._openDividir();
    assert.equal(uma._sheet, null);
    uma._dividirAbre = true;
    await uma._openDividir();
    assert.equal(uma.mandou.length, 1);
  });

  it("tirar e pôr alguém refaz a conta; com uma pessoa só, pede duas", async () => {
    const t = tela();
    await t._openDividir();
    click(janela(t), "Carla");
    assert.deepEqual(t._form.quem, ["Ana", "Beto", "Carla"]);
    assert.deepEqual(quantas(t._form.de), { Ana: 2, Beto: 1, Carla: 1 });
    assert.match(text(janela(t)), /Sem celular no Home Assistant: Carla/);
    const volta = noSite({ base: "site" });
    assert.match(text(janela(t)), /Sem celular para Carla: cada um liga os avisos no próprio aparelho, em A sua conta\./);
    volta();
    click(janela(t), "Carla");
    click(janela(t), "Beto");
    assert.match(text(janela(t)), /Escolha pelo menos duas pessoas/);
    const so = tela({ pessoas: [{ name: "Ana", home: true }] });
    await so._openDividir();
    assert.match(text(janela(so)), /só têm uma pessoa/);
  });

  it("o toque na tarefa passa para outra pessoa", async () => {
    const t = tela();
    await t._openDividir();
    const [nome, de] = partes(t)[0];
    const outra = de === "Ana" ? "Beto" : "Ana";
    click(janela(t), new RegExp(`^${nome}`));
    assert.ok(labels(janela(t)).some((x) => x.includes(`${de} não faz isso`)));
    const [parte] = controls(janela(t)).filter((b) => b.text === outra && /role="radio"/.test(b.attrs));
    parte.on.click();
    assert.equal(partes(t)[0][1], outra);
    assert.equal(t._form.abertaOpen, "");
    click(janela(t), new RegExp(`^${nome}`));
    click(janela(t), new RegExp(`^${nome}`));
    assert.equal(t._form.abertaOpen, "", "o mesmo toque fecha");
  });

  it("«não faz isso» fica guardado, passa a tarefa adiante e o mesmo botão tira", async () => {
    const t = tela();
    await t._openDividir();
    const [x] = t._form.linhas;
    const de = t._form.de[x.k];
    click(janela(t), new RegExp(`^${x.nome}`));
    click(janela(t), `${de} não faz isso`);
    await pausa();
    assert.deepEqual(t._daTarefa.nao_faz, { [CASA]: { varrer: [de] } });
    const outra = t._form.de[x.k];
    assert.notEqual(outra, de);
    click(janela(t), `${outra} não faz isso`);
    await pausa();
    assert.equal(t._form.de[x.k], "");
    assert.match(text(janela(t)), /Ninguém faz.*1 tarefa/);
    click(janela(t), `${de} não faz isso`);
    await pausa();
    assert.equal(t._form.de[x.k], de, "voltou a fazer, e a tarefa que estava sem ninguém é de quem faz");
    click(janela(t), `${outra} não faz isso`);
    await pausa();
    assert.deepEqual(t._daTarefa.nao_faz, {});
    t.cai = new Error("caiu");
    const era = t._form;
    await t._naoFaz(x, "Ana");
    assert.equal(t._form, era, "não gravou: nada muda");
  });

  it("pelos pontos e pelo tempo, só com cada recurso ligado", async () => {
    const t = tela({ app: { dividir_on: true, tempo_on: true } });
    t.pontos = { Varrer: 3 };
    t._daTarefa = { tempos: { [CASA]: { varrer: { m: 60 } } } };
    await t._openDividir();
    click(janela(t), "Pontos");
    assert.match(text(janela(t)), /3 pontos/);
    assert.match(text(janela(t)), /sem pontos/);
    click(janela(t), "Tempo");
    await pausa();
    assert.match(text(janela(t)), /1\s?h/);
    assert.match(text(janela(t)), /sem o tempo dito/);
    assert.deepEqual(quantas(t._form.de), { Ana: 1, Beto: 3 });
  });

  it("com a IA, o palpite chega e a conta se refaz, se ninguém mexeu", async () => {
    const t = tela({ app: { dividir_on: true, tempo_on: true } });
    await t._openDividir();
    t._palpitaTempos = async (linhas) => {
      assert.equal(linhas.length, 4);
      t._daTarefa = { tempos: { [CASA]: { varrer: { m: 100, ia: true } } } };
    };
    await t._dividirPor("tempo");
    assert.deepEqual(quantas(t._form.de), { Ana: 1, Beto: 3 });
    t._tempoPensa = true;
    assert.match(text(janela(t)), /Vendo quanto tempo leva/);
    t._daTarefa = { tempos: { [CASA]: { varrer: { m: 1 }, "lavar o carro": { m: 1 } }, [JARDIM]: { regar: { m: 1 }, podar: { m: 1 } } } };
    t._palpitaTempos = async () => assert.fail("todas têm tempo: nada a perguntar");
    await t._dividirPor("tempo");
  });

  it("Dividir grava, avisa, fecha o Selecionar e o Desfazer volta", async () => {
    const t = tela();
    t._daTarefa = { quem: { [CASA]: { varrer: "Carla" } } };
    t.falhou = ["Beto"];
    await t._openDividir();
    fire(janela(t), "Avisar no celular", "change", { target: { checked: false } });
    click(janela(t), "Dividir");
    await pausa();
    const m = t.mandou.at(-1);
    assert.equal(m.type, "resolvia/dividir");
    assert.equal(m.avisar, false);
    assert.equal(m.itens.length, 4);
    assert.equal(t._prefs.app.dividir_calado, true, "a escolha do aviso fica");
    assert.equal(t._sheet, null);
    assert.equal(t.acabou, "tarefas");
    assert.match(t.toasts[0].x, /4 tarefas divididas entre 2 pessoas\. O aviso não chegou a Beto\./);
    await t.toasts[0].acao.run();
    assert.deepEqual(t._daTarefa.quem, { [CASA]: { varrer: "Carla" } });
    t._bsel = null;
    await t._openDividir();
    assert.equal(t._form.avisar, false);
    t._setForm({ avisar: true });
    await t._dividirSalva();
    assert.equal(t._prefs.app.dividir_calado, undefined);
    assert.equal(t.acabou, "lista");
  });

  it("não gravou: a janela fica aberta, com a divisão", async () => {
    const t = tela();
    await t._openDividir();
    t.cai = Object.assign(new Error("x"), { code: "send_failed" });
    await t._dividirSalva();
    assert.equal(t._sheet, "dividir");
    assert.equal(t._form.busy, false);
    t._form = { ...t._form, busy: true };
    const n = t.mandou.length;
    await t._dividirSalva();
    assert.equal(t.mandou.length, n, "o segundo toque não manda de novo");
  });

  it("o De quem é do Editar item: escolhe, tira e guarda com o nome novo", async () => {
    const t = tela();
    t._form = { dono: "Carla", donoOrig: "Carla" };
    assert.match(text(t._renderDonoField(t._form)), /Todos.*Ana.*Beto.*Carla/);
    click(t._renderDonoField(t._form), "Beto");
    assert.equal(t._form.dono, "Beto");
    await t._saveTaskDono(CASA, "Varrer", t._form);
    assert.deepEqual(t._daTarefa.quem, { [CASA]: { varrer: "Beto" } });
    const n = t.mandou.length;
    await t._saveTaskDono(CASA, "Varrer", { dono: "Beto", donoOrig: "Beto" });
    assert.equal(t.mandou.length, n, "nada mudou: nenhum pedido");
    await t._saveTaskDono(CASA, "Varrer tudo", { dono: "Beto", donoOrig: "Beto" }, "Varrer");
    assert.deepEqual(t._daTarefa.quem, { [CASA]: { "varrer tudo": "Beto" } });
    click(t._renderDonoField(t._form), "Todos");
    assert.equal(t._form.dono, null);
    t._people = undefined;
    t._loadPeople = () => (t.leu = true);
    assert.equal(text(t._renderDonoField({})), "");
    assert.ok(t.leu);
    assert.equal(text(t._renderDonoField({ mirrored: true })), "");
  });
});
