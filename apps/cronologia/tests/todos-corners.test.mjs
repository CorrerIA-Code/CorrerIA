// As tarefas do ResolvIA na agenda, nas beiradas: o que ainda está atrasado, o que foi feito há dois dias, a ordem, e o arquivo dele com um pedaço vazio.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { at, isoLocal, makeLog } from "./helpers.mjs";
import { TodoLists } from "../rootfs/app/integrations/todos.js";

const NOW = at(2026, 11, 2, 14, 0).getTime();
const LIST = "todo.casa";
const MIN = 60000;
const day = (n) => `2026-11-${String(n).padStart(2, "0")}`;
/** Uma lista com estas tarefas, e o arquivo do ResolvIA (null: sem ele). */
function house(items = [], app = null, { now = NOW, lists = {} } = {}) {
  const file = app && { app: "resolvia", versao: "2.200.0", gravado_em: new Date(now).toISOString(), ...app };
  const t = new TodoLists({ ha: { send: async () => null, subscribe: () => ({ unsubscribe() {} }) }, log: makeLog(), onChange() {}, readApp: () => file });
  for (const [id, [name, list]] of Object.entries({ [LIST]: ["Casa", items], ...lists })) {
    t.setState(id, { state: "1", attributes: { friendly_name: name, supported_features: 127 } });
    t.items.set(id, list);
  }
  return t;
}
const task = (uid, more = {}) => ({ uid, summary: uid, status: "needs_action", ...more });
const done = (uid, due) => task(uid, { due, status: "completed" });

describe("O que aparece na agenda", () => {
  it("a feita aparece até dois dias depois do prazo; a de três, não", () => {
    const t = house([done("hoje", day(2)), done("dois", "2026-10-31"), done("três", "2026-10-30"), task("aberta antiga", { due: "2026-08-01" })]);
    assert.deepEqual(t.index(NOW).items.map((i) => i.uid).sort(), ["aberta antiga", "dois", "hoje"]);
  });

  it("com hora, atrasa depois da hora; no dia todo, só amanhã; a feita nunca", () => {
    const late = (due, more) => house([task("x", { due, ...more })]).index(NOW).items[0].overdue;
    assert.equal(late(isoLocal(new Date(NOW))), false, "na hora certa ainda dá");
    assert.equal(late(isoLocal(new Date(NOW - MIN))), true);
    assert.equal(late(day(2)), false);
    assert.equal(late(day(1)), true);
    assert.equal(late(day(1), { status: "completed" }), false);
  });

  it("a tarefa sem nome e sem observação não quebra a lista", () => {
    const t = house([{ uid: "a", status: "needs_action" }, { uid: "b", status: "needs_action", due: day(3) }]);
    const { items } = t.index(NOW, [], { undated: true });
    assert.deepEqual(items.map((i) => [i.uid, i.summary, i.description]), [["b", "", ""], ["a", "", ""]]);
    const full = house([task("c", { description: "no mercado" })]).index(NOW, [], { undated: true }).items[0];
    assert.deepEqual([full.summary, full.description], ["c", "no mercado"]);
  });

  it("a lista diz quantas estão abertas, e quantas têm prazo", () => {
    const [list] = house([task("a"), task("b", { due: day(3) }), done("c", day(1))]).index(NOW).lists;
    assert.equal(list.open, 2);
  });

  it("a ordem: as de prazo pelo dia e pelo nome, sem olhar a lista; as sem prazo, por lista e nome", () => {
    const t = house([task("b2"), task("b1", { due: day(3) }), task("b10", { due: day(3) })], null, { lists: { "todo.ana": ["Ana", [task("z"), task("b2b", { due: day(3) })]] } });
    assert.deepEqual(t.index(NOW, [], { undated: true }).items.map((i) => i.uid), ["b1", "b2b", "b10", "z", "b2"]);
  });
});

describe("O arquivo do ResolvIA", () => {
  it("vale por duas horas; com duas horas certas, ele parou", () => {
    const at2h = (ms) => !!house([], { gravado_em: new Date(NOW - ms).toISOString() }).app(NOW);
    assert.equal(at2h(120 * MIN - 1), true);
    assert.equal(at2h(120 * MIN), false);
  });

  it("é lido de novo um minuto depois", () => {
    let reads = 0;
    const t = house([], {});
    const read = t.readApp;
    t.readApp = () => (reads++, read());
    t.app(NOW);
    t.app(NOW + MIN - 1);
    assert.equal(reads, 1);
    t.app(NOW + MIN);
    assert.equal(reads, 2);
  });

  it("um ponto e um anexo contam; zero e menos, não", () => {
    const t = house([], { pontos: { [LIST]: { louca: 1, pia: 0, chao: -3, "so meio": 0.5 } }, anexos: { [LIST]: { louca: 1, pia: 0, chao: -1, roupa: 120 } } });
    assert.deepEqual(["Louça", "pia", "chão", "Só meio"].map((s) => t.pointsOf(LIST, s, t.app(NOW))), [1, 0, 0, 1]);
    assert.deepEqual(t.app(NOW).anexos, { [LIST]: { louca: 1, roupa: 99 } });
  });

  it("os pedaços vazios ou de outro feitio não tiram o resto", () => {
    const whole = {
      prazos_app: { [LIST]: { louca: day(5) } }, anexos: { [LIST]: { louca: 2 } }, pontos: { [LIST]: { louca: 3 } }, repete: { [LIST]: { a: 7 } },
      comodos: { lista: [{ id: "sala", nome: "Sala" }], tarefas: { [LIST]: { louca: ["sala", "com espaço", 7, null] } } },
    };
    const good = house([], whole).app(NOW);
    assert.deepEqual([good.prazosApp, good.anexos, good.comodos.tarefas], [{ [LIST]: { louca: day(5) } }, { [LIST]: { louca: 2 } }, { [LIST]: { louca: ["sala"] } }]);
    const bad = house([], {
      prazos_app: { [LIST]: null, "todo.outra": "texto", "nao-e-lista": { louca: day(5) }, "todo.certa": { louca: day(5) } },
      anexos: { [LIST]: null, "todo.outra": "texto", "nao-e-lista": { louca: 2 }, "todo.certa": { louca: 2 } },
      comodos: { lista: [{ id: "sala", nome: "Sala" }], tarefas: { [LIST]: null, "todo.outra": "texto", "nao-e-lista": { louca: "sala" }, "todo.certa": { louca: "sala" } } },
      pontos: null, repete: null,
    }).app(NOW);
    assert.deepEqual([bad.prazosApp, bad.anexos, bad.comodos.tarefas], [{ "todo.certa": { louca: day(5) } }, { "todo.certa": { louca: 2 } }, { "todo.certa": { louca: ["sala"] } }]);
    assert.deepEqual([bad.pontos, bad.repete], [{}, {}]);
    const empty = house([], { prazos_app: null, anexos: null, comodos: null, equipamentos: { lista: "nada" }, donos: null }).app(NOW);
    assert.deepEqual([empty.prazosApp, empty.anexos, empty.comodos, empty.equipamentos, empty.donos], [{}, {}, null, null, null]);
    const noTasks = house([], { comodos: { lista: [{ id: "sala", nome: "Sala" }], tarefas: null } }).app(NOW);
    assert.deepEqual(noTasks.comodos.tarefas, {});
  });
});
