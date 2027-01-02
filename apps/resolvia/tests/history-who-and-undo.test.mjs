// data/history.js: o que fica nos Gráficos quando a pessoa desfaz, quando a tarefa volta para a vez seguinte e quando se diz depois quem fez.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { DAY, History } from "../rootfs/app/data/history.js";
import { appDatabase } from "../rootfs/app/data/tables.js";
import { fakeLog, kept, local, tmpDir } from "./_helpers.mjs";

const HOME = "todo.casa";
const TODAY = "2026-12-10";
const MIN = 60000;
const open = (uid, due = null) => ({ uid, summary: uid, status: "needs_action", due });
const done = (uid, due = null) => ({ uid, summary: uid, status: "completed", due });

/** O histórico de uma casa nova, às 10h de 10/12/2026, com o relógio e a gravação na mão do teste. */
function house(t) {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const dir = tmpDir("resolvia-hist-");
  const log = fakeLog();
  const clock = { now: local(2026, 12, 10, 10, 0).getTime() };
  const h = new History({ banco: appDatabase(dir, log), log, now: () => clock.now });
  return { h, clock, log, stored: (k) => kept(dir, `historico_${k}`), names: () => h.feitas.map((e) => [e.u, e.q || ""]) };
}

describe("histórico: desmarcar uma tarefa", () => {
  it("só tira a conclusão dela: a outra da mesma lista, feita depois, fica", (t) => {
    const { h, clock, names } = house(t);
    h.observar(HOME, [open("louça"), open("lixo")]);
    h.observar(HOME, [done("louça"), open("lixo")]);
    clock.now += MIN;
    h.observar(HOME, [done("louça"), done("lixo")]);
    h.observar(HOME, [open("louça"), done("lixo")]);
    assert.deepEqual(names(), [["lixo", ""]]);
    assert.deepEqual(h.dias[TODAY].l[HOME], { f: 1 });
  });

  it("a concluída há mais tempo, com prazo, que alguém reabre, volta como criada, e o histórico segue contando", (t) => {
    const { h, clock, names } = house(t);
    h.observar(HOME, [open("vacina", TODAY), open("lixo")]);
    h.observar(HOME, [done("vacina", TODAY), open("lixo")]);
    clock.now += 2 * 60 * MIN;
    h.observar(HOME, [done("vacina", TODAY), done("lixo")]); // outra conclusão, mais de meia hora depois: a da vacina já não é de agora
    h.observar(HOME, [open("vacina", "2026-12-20"), done("lixo")]);
    assert.deepEqual(names(), [["vacina", ""], ["lixo", ""]]);
    assert.deepEqual(h.dias[TODAY].l[HOME], { f: 2, c: 1 });
  });

  it("sem prazo ao concluir, e reaberta com um: foi a pessoa que desfez, e a conclusão sai", (t) => {
    const { h, clock, names } = house(t);
    h.observar(HOME, [open("armário")]);
    h.observar(HOME, [done("armário")]);
    clock.now += MIN;
    h.observar(HOME, [open("armário", "2026-12-20")]);
    assert.deepEqual(names(), []);
    assert.deepEqual(h.dias[TODAY].l[HOME], { f: 0 });
  });
});

describe("histórico: duas que se repetem, feitas quase juntas", () => {
  it("as duas voltam para a vez seguinte, e as duas conclusões ficam", (t) => {
    const { h, clock, names } = house(t);
    h.observar(HOME, [open("horta", TODAY), open("lixo", TODAY)]);
    h.observar(HOME, [done("horta", TODAY), open("lixo", TODAY)]);
    clock.now += MIN;
    h.observar(HOME, [done("horta", TODAY), done("lixo", TODAY)]);
    clock.now += MIN;
    h.observar(HOME, [open("horta", "2026-12-11"), open("lixo", "2026-12-17")]);
    assert.deepEqual(names(), [["horta", ""], ["lixo", ""]]);
    assert.deepEqual(h.dias[TODAY].l[HOME], { f: 2, c: 2 });
  });

  it("a que volta no dia seguinte, pela repetição, conta como criada", (t) => {
    const { h, clock, names } = house(t);
    h.observar(HOME, [open("horta")]);
    h.observar(HOME, [done("horta")]);
    clock.now += DAY;
    const other = new History({ banco: h.banco, log: h.log, now: () => clock.now }); // o módulo reabriu: nada do que é de agora ficou na memória
    other.vistos = { [HOME]: { horta: 1 } };
    other.observar(HOME, [open("horta")], { sozinha: () => true });
    assert.deepEqual(other.dias["2026-12-11"].l[HOME], { c: 1 });
    assert.deepEqual(names(), [["horta", ""]]);
  });
});

describe("histórico: dizer depois quem fez", () => {
  it("«Foi Beto» um dia depois ainda acha a conclusão de ontem", (t) => {
    const { h, clock, names } = house(t);
    h.observar(HOME, [open("louça")]);
    h.observar(HOME, [done("louça")]);
    h.quem(HOME, "louça", "Ana");
    clock.now += DAY;
    h.quem(HOME, "louça", "Beto");
    assert.deepEqual(names(), [["louça", "Beto"]]);
    assert.deepEqual(h.dias[TODAY].q, { Ana: { f: 0 }, Beto: { f: 1 } });
  });

  it("sem dizer o nome, quem já estava fica", (t) => {
    const { h, names } = house(t);
    h.observar(HOME, [open("louça")]);
    h.observar(HOME, [done("louça")]);
    h.quem(HOME, "louça", "Ana");
    h.quem(HOME, "louça", " ");
    assert.deepEqual(names(), [["louça", "Ana"]]);
    assert.deepEqual(h.dias[TODAY].q, { Ana: { f: 1 } });
  });

  it("quem mexeu na lista no Home Assistant é de quem é a última conclusão", (t) => {
    const { h, clock, names } = house(t);
    h.observar(HOME, [open("louça"), open("lixo")]);
    h.observar(HOME, [done("louça"), open("lixo")]);
    clock.now += MIN;
    h.observar(HOME, [done("louça"), done("lixo")]);
    clock.now += 2000;
    h.touchedIn(HOME, "Beto");
    assert.deepEqual(names(), [["louça", ""], ["lixo", "Beto"]]);
    assert.deepEqual(h.dias[TODAY].q, { Beto: { f: 1 } });
  });

  it("o retrato do dia, tirado depois, não apaga as que a pessoa concluiu", (t) => {
    const { h } = house(t);
    h.observar(HOME, [open("louça"), open("lixo")]);
    h.observar(HOME, [done("louça"), open("lixo")]);
    h.quem(HOME, "louça", "Ana");
    h.retrato({ [HOME]: { p: 1, a: 0, h: 0 } }, { Ana: { p: 1, a: 0 }, Beto: { p: 0, a: 0 } });
    assert.deepEqual(h.dias[TODAY].q, { Ana: { f: 1, p: 1, a: 0 }, Beto: { p: 0, a: 0 } });
  });
});

describe("histórico: o que se grava e o que volta de uma cópia", () => {
  it("numa casa que ainda não concluiu nada, o retrato do dia fica gravado", (t) => {
    const { h, stored, log } = house(t);
    h.options = () => ({ historico_dias: 400 });
    h.retrato({ [HOME]: { p: 3, a: 1, h: 0 } });
    h.flush();
    assert.deepEqual(stored("dias").dias, { [TODAY]: { l: { [HOME]: { p: 3, a: 1, h: 0 } }, q: {} } });
    assert.deepEqual(log.of("warn"), []);
  });

  it("a lista que só está nos dias de antes muda de endereço, e fica gravado", (t) => {
    const { h, stored } = house(t);
    h.retrato({ [HOME]: { p: 3, a: 1, h: 0 } });
    h.flush();
    h.renameLists({ [HOME]: "todo.lar" });
    t.mock.timers.tick(3000);
    assert.deepEqual(Object.keys(stored("dias").dias[TODAY].l), ["todo.lar"]);
  });

  it("uma cópia feita antes do primeiro retrato do dia não apaga o dia de hoje", (t) => {
    const { h, clock } = house(t);
    const backup = { em: clock.now - MIN, inicio: "2026-12-01", dias: { "2026-12-09": { l: { [HOME]: { p: 5 } }, q: {} } }, feitas: [] };
    h.retrato({ [HOME]: { p: 3, a: 1, h: 0 } });
    assert.equal(h.restaurar(backup), true);
    assert.equal(h.dias["2026-12-09"].l[HOME].p, 5);
    assert.deepEqual(h.dias[TODAY].l[HOME], { p: 3, a: 1, h: 0, c: 0 });
  });
});
