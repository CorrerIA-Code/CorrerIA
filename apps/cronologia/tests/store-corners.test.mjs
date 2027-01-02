// O que a casa guarda, nas beiradas: o que se perde ao ler um arquivo com um pedaço estragado, os limites e o que sai por velho.
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { at, makeLog, stashes, tmpDir } from "./helpers.mjs";
import { Store } from "../rootfs/app/data/store.js";

const NOW = at(2026, 11, 2, 14, 0).getTime();
const DAY = 86400000;
const ago = (ms) => new Date(NOW - ms).toISOString();
let dir;
let log;

beforeEach(() => {
  mock.timers.enable({ apis: ["setTimeout", "Date"], now: NOW });
  dir = tmpDir("cronologia-store-corners-");
  log = makeLog();
});
afterEach(() => {
  mock.timers.reset();
  fs.rmSync(dir, { recursive: true, force: true });
});

const fresh = () => new Store(dir, log);
/** A casa aberta com estes dados já guardados. */
const opened = (data) => {
  stashes(dir, "dados", { version: 1, calendars: {}, app: {}, ...data });
  return fresh();
};
const code = (fn) => {
  try {
    fn();
  } catch (e) {
    return e.code;
  }
  return null;
};

describe("Os ajustes que voltam vazios", () => {
  it("de quantos em quantos minutos ler o tempo: o escolhido fica, e o de fábrica não ocupa lugar", () => {
    const s = fresh();
    s.setApp({ tempo_cada: 45 });
    assert.equal(s.data.app.tempo_cada, 45);
    s.setApp({ tempo_cada: 30 });
    assert.equal(s.data.app.tempo_cada ?? null, null);
  });

  it("um ajuste que chega vazio volta ao de fábrica, sem derrubar os outros", () => {
    const s = fresh();
    s.setApp({ accent: "verde", score: null, alerts: null, sono_sensores: null, ai_search: null, people: { Ana: null, Beto: { cor: "verde" } } });
    const { app } = s.data;
    assert.equal(app.accent, "verde");
    assert.equal(app.score.enabled, false);
    assert.deepEqual(app.score.participants, []);
    assert.equal(app.alerts.meds, true);
    assert.equal(app.alerts.late, 30);
    assert.equal(app.people.Beto.cor, "verde");
  });

  it("um demérito pode valer até cem mil pontos, e não mais", () => {
    const s = fresh();
    s.setApp({ demerits: [{ id: "toalha", title: "Toalha na cama", points: 100000 }, { id: "sapato", title: "Sapato na sala", points: 100001 }] });
    assert.deepEqual(s.data.app.demerits, [{ id: "toalha", title: "Toalha na cama", points: 100000 }]);
  });
});

describe("Um pedaço estragado não leva o resto", () => {
  it("as marcas: sai a que não tem hora, e as outras ficam", () => {
    const s = opened({ checks: { "banho|2026-11-01": { at: ago(DAY), by: "Ana", kind: "rotina" }, "lixo|2026-11-01": { by: "Ana" }, "pia|2026-11-01": null } });
    assert.deepEqual(Object.keys(s.data.checks), ["banho|2026-11-01"]);
  });

  it("as trocas de evento pela metade: fica só a que tem os dois calendários, o evento e as duas horas", () => {
    const whole = { cal: "calendar.casa", para: "calendar.ana", uid: "u1", antes: { start: "2026-11-03" }, depois: { start: "2026-11-04" } };
    const s = opened({ trocas: [
      null,
      "texto",
      { ...whole, uid: "a", cal: "casa" },
      { ...whole, uid: "b", cal: undefined },
      { ...whole, uid: "c", para: "ana" },
      { ...whole, uid: "d", para: undefined },
      { ...whole, uid: "" },
      { ...whole, uid: "e", antes: {} },
      { ...whole, uid: "f", depois: {} },
      whole,
    ] });
    assert.deepEqual(s.data.trocas.map((t) => t.uid), ["u1"]);
  });

  it("de qual evento veio qual: fica só o par inteiro", () => {
    const s = opened({ caminho: [null, 7, { de: "u1" }, { para: "u2" }, { de: "u1", para: "u2" }] });
    assert.deepEqual(s.data.caminho, [{ de: "u1", para: "u2" }]);
  });

  it("a rotina feita em parte lembra de quem ela é depois de o app reiniciar", () => {
    const parts = { list: [{ frac: 0.25, at: ago(3600000), by: "Ana", points: 2 }], de: "limpeza|2026-11-02", quem: "Ana" };
    const s = opened({ parts: { "limpeza|2026-11-02": parts, "pia|2026-11-02": { list: [{ frac: 0.5, at: ago(3600000), by: "Beto", points: 1 }] }, "chao|2026-11-02": { done: 0.5 } } });
    assert.equal(s.data.parts["limpeza|2026-11-02"].de, "limpeza|2026-11-02");
    assert.equal(s.data.parts["limpeza|2026-11-02"].quem, "Ana");
    assert.equal("de" in s.data.parts["pia|2026-11-02"], false, "a que não diz de quem é continua sem dizer");
    assert.equal("chao|2026-11-02" in s.data.parts, false);
  });
});

describe("O Extrato de antes", () => {
  const point = (key, points, when) => ({ key, at: when, who: "Ana", points, title: "Louça", kind: "rotina" });

  it("casa de antes do Extrato: um ponto só já é ganho, e um a menos é perdido", () => {
    const s = opened({ score: { entries: [point("a", 1, ago(3 * DAY)), point("b", -1, ago(2 * DAY))] } });
    assert.deepEqual(s.data.score.log.map((l) => [l.key, l.type, l.points]), [["a", "ganhou", 1], ["b", "perdeu", -1]]);
  });

  it("o número da próxima linha segue o maior, com e sem a conta guardada", () => {
    const line = { id: 7, type: "ganhou", key: "a", who: "Ana", points: 1, at: ago(DAY) };
    const s = opened({ score: { entries: [], log: [line] } });
    assert.equal(s.data.score.log_seq, 7);
    s.addPoints({ key: "b", who: "Ana", points: 2, title: "Pia", kind: "rotina" });
    assert.equal(s.data.score.log.at(-1).id, 8);
  });

  it("a linha sem chave acha o ponto de até 3 segundos, e não o de 3 segundos", () => {
    const t = NOW - DAY;
    const line = (id, title) => ({ id, type: "ganhou", who: "Ana", title, points: 1, at: new Date(t).toISOString() });
    const s = opened({ score: {
      entries: [{ ...point("perto", 1, new Date(t + 2999).toISOString()), title: "Perto" }, { ...point("longe", 1, new Date(t + 3000).toISOString()), title: "Longe" }],
      log: [line(1, "Perto"), line(2, "Longe")],
    } });
    assert.deepEqual(s.data.score.log.map((l) => l.key), ["perto", undefined]);
  });

  it("um ponto só é ganho, e não perdido; o fechamento leva quem ganhou e o prêmio", () => {
    const s = fresh();
    s.addPoints({ key: "a", who: "Ana", points: 1, title: "Louça", kind: "rotina" });
    s.addPoints({ key: "b", who: "Beto", points: -1, title: "Toalha", kind: "demerito" });
    s.closePeriod({ key: "2026-10-26", start: "2026-10-26", end: "2026-11-01", totals: { Ana: 1, Beto: -1 }, winner: "Ana", reward: "Cinema" }, null);
    const { log: lines } = s.data.score;
    assert.deepEqual(lines.slice(0, 2).map((l) => l.type), ["ganhou", "perdeu"]);
    assert.equal(lines[2].winner, "Ana");
    assert.equal(lines[2].reward, "Cinema");
  });

  it("a página do Extrato traz só o que falta para encher, também quando o resto é de muito antes", () => {
    const old = (n) => ({ id: n, type: "ganhou", key: `v${n}`, who: "Ana", points: 1, title: "Louça", at: ago((500 - n) * DAY) });
    const s = opened({ score: { entries: [], log: [old(1), old(2), old(3), { ...old(4), at: ago(DAY) }, { ...old(5), at: ago(3600000) }] } });
    assert.deepEqual(s.data.score.log.map((l) => l.id), [4, 5], "os de mais de 400 dias ficam à parte");
    assert.deepEqual(s.logPage(0, 3).map((l) => l.id), [5, 4, 3]);
    assert.deepEqual(s.logPage(0, 40).map((l) => l.id), [5, 4, 3, 2, 1]);
  });

  it("os prêmios do período: um de cada um, e sem nenhum não quebra", () => {
    const s = fresh();
    s.setPrizes("2026-11-02", "Pizza", { Ana: "Cinema", Beto: "" });
    assert.equal(s.prizeOf("2026-11-02", "Ana"), "Cinema");
    assert.equal(s.prizeOf("2026-11-02", "Beto"), "Pizza");
    s.setPrizes("2026-11-02", "Pizza", "Cinema");
    assert.equal(s.prizeOf("2026-11-02", "Ana"), "Pizza", "um texto no lugar da lista não vira prêmio de ninguém");
    assert.deepEqual(s.data.score.prizes, {});
  });
});

describe("Os limites do que se guarda", () => {
  const longest = "x".repeat(600);
  const tooLong = "x".repeat(601);

  it("a chave de 600 letras vale; a de 601, não", () => {
    const s = fresh();
    s.setCheck(longest, { by: "Ana", kind: "rotina" });
    assert.equal(s.data.checks[longest].by, "Ana");
    assert.equal(code(() => s.setCheck(tooLong, { by: "Ana" })), "invalid_format");
    s.setParts(longest, { list: [{ frac: 0.5, at: ago(0), by: "Ana", points: 1 }] });
    assert.equal(s.data.parts[longest].done, 0.5);
    assert.equal(code(() => s.setParts(tooLong, null)), "invalid_format");
    s.setVez(longest, { nome: "Ana", i: 0 });
    assert.equal(s.data.vez[longest].nome, "Ana");
    assert.equal(code(() => s.setVez(tooLong, null)), "invalid_format");
    s.setCheck("a", { by: "Beto", kind: "rotina" });
    s.mudaChave("a", "y".repeat(600));
    assert.equal(s.data.checks["y".repeat(600)].by, "Beto");
    assert.equal("a" in s.data.checks, false);
  });

  it("os dias abertos de uma rotina: a chave de 600 letras continua depois de reabrir", () => {
    const s = opened({ abertas: { [longest]: 1, [tooLong]: 1 } });
    assert.deepEqual(Object.keys(s.data.abertas), [longest]);
  });

  it("a vez que acaba sai do lugar, sem erro", () => {
    const s = fresh();
    s.setVez("louca", { nome: "Ana", i: 0 });
    s.setVez("louca", null);
    assert.equal("louca" in s.data.vez, false);
  });

  it("a parte que ninguém terminou sai depois de 30 dias, e não no dia 30", () => {
    const s = fresh();
    const half = (ms) => ({ list: [{ frac: 0.5, at: ago(ms), by: "Ana", points: 1 }] });
    s.setParts("no-dia", half(30 * DAY));
    s.setParts("depois", half(30 * DAY + 60000));
    s.setParts("hoje", half(0));
    assert.deepEqual(Object.keys(s.data.parts).sort(), ["hoje", "no-dia"]);
  });

  it("a dose que tira meio comprimido lembra quanto tirou; a que não tira nada não anota", () => {
    const s = fresh();
    s.setCheck("a", { by: "Ana", kind: "remedio", tirou: { chave: "Losartana|Ana", n: 0.5 } });
    s.setCheck("b", { by: "Ana", kind: "remedio", tirou: { chave: "Losartana|Ana", n: 0 } });
    assert.deepEqual(s.data.checks.a.tirou, { chave: "Losartana|Ana", n: 0.5 });
    assert.equal("tirou" in s.data.checks.b, false);
  });

  it("o remédio muda de nome: só a marca que tirou dele passa para o nome novo", () => {
    const s = fresh();
    s.setStock("Losartana|Ana", { nome: "Losartana", quem: "Ana", tem: 10, sai: 1 });
    s.setCheck("a", { by: "Ana", kind: "remedio", tirou: { chave: "Losartana|Ana", n: 1 } });
    s.setCheck("b", { by: "Ana", kind: "rotina" });
    s.changeStock("Losartana|Ana", "Losartana 50|Ana", "Losartana 50", "Ana");
    assert.equal(s.data.checks.a.tirou.chave, "Losartana 50|Ana");
    assert.equal("tirou" in s.data.checks.b, false);
    assert.equal(s.data.estoque["Losartana 50|Ana"].tem, 10);
  });

  it("passou do limite, o que sai é o remédio guardado há mais tempo, e não o de agora", () => {
    const s = fresh();
    const info = (em) => ({ resumo: "Serve para baixar a febre", nome: "Febre", quem: "Ana", em });
    const stock = (em) => ({ nome: "Febre", quem: "Ana", tem: 5, sai: 1, em });
    s.data.med_info = Object.fromEntries(Array.from({ length: 5000 }, (_, i) => [`m${i}|Ana`, info(ago(i === 2500 ? 90 * DAY : 5 * DAY))]));
    s.data.estoque = Object.fromEntries(Array.from({ length: 5000 }, (_, i) => [`m${i}|Ana`, stock(ago(i === 2500 ? 90 * DAY : 5 * DAY))]));
    s.setMedInfo("novo|Ana", info(ago(0)));
    s.setStock("novo|Ana", { nome: "novo", quem: "Ana", tem: 5, sai: 1 });
    for (const map of [s.data.med_info, s.data.estoque]) {
      assert.equal(Object.keys(map).length, 5000);
      assert.ok("novo|Ana" in map);
      assert.equal("m2500|Ana" in map, false);
    }
  });

  it("apagar as informações de um remédio que não existe não apaga nem quebra", () => {
    const s = fresh();
    assert.equal(s.deleteMedInfo("Losartana|Ana"), false);
    s.data.med_info = undefined;
    assert.equal(s.deleteMedInfo("Losartana|Ana"), false);
  });

  it("o aviso mandado sai da lembrança depois de 3 dias, e não no terceiro", () => {
    const s = opened({ sent: { "a|no-dia": { on: ago(3 * DAY) }, "a|depois": { on: ago(3 * DAY + 60000) }, "a|ontem": { on: ago(DAY) } } });
    assert.deepEqual(Object.keys(s.data.sent).sort(), ["a|no-dia", "a|ontem"]);
  });
});

describe("As versões e a casa vazia", () => {
  it("uma parte, um fechamento ou uma linha já fazem da casa uma casa com marcas", () => {
    const s = fresh();
    assert.equal(s.hasBrands(), false);
    assert.equal(s.vazia(), true);
    s.data.checks = { a: { at: ago(0) } };
    s.data.parts = { b: { list: [] } };
    assert.equal(s.hasBrands(), true, "uma marca e uma parte, juntas");
    s.data.checks = {};
    s.data.parts = {};
    s.data.score.log = [{ id: 1 }];
    s.data.score.history = [{ key: "2026-10-26" }];
    assert.equal(s.hasBrands(), true, "uma linha e um fechamento, juntos");
  });

  it("as cópias de antes e as automáticas têm cada uma o seu lugar", () => {
    const s = fresh();
    s.setApp({ accent: "verde" });
    s.flush();
    const names = () => fs.readdirSync(path.join(dir, "versoes")).filter((f) => f.endsWith(".json"));
    for (let i = 0; i < 12; i++) {
      mock.timers.tick(11 * 60000);
      s.setApp({ accent: i % 2 ? "verde" : "azul" });
      s.flush();
    }
    const auto = names().length;
    s.previousBackup("antes-de-apagar");
    assert.equal(names().filter((f) => f.includes("antes-de-apagar")).length, 1);
    assert.equal(names().length, auto + 1, "a cópia de antes não tira uma automática");
    for (let i = 0; i < 12; i++) {
      mock.timers.tick(11 * 60000);
      s.setApp({ accent: i % 2 ? "verde" : "azul" });
      s.flush();
    }
    assert.equal(names().filter((f) => f.includes("antes-de-apagar")).length, 1, "e as automáticas não tiram a de antes");
    assert.equal(names().length, auto + 1);
  });

  it("casa sem dado nenhum: não há o que copiar antes de apagar", () => {
    const s = fresh();
    assert.equal(s.previousBackup("antes-de-apagar"), "");
    assert.equal(fs.existsSync(path.join(dir, "versoes")) && fs.readdirSync(path.join(dir, "versoes")).length > 0, false);
  });

  it("o banco que não deixa ler avisa no registro, e a cópia não sai", () => {
    const s = fresh();
    s.setApp({ accent: "verde" });
    s.flush();
    const read = s.banco.ler;
    s.banco.ler = () => {
      throw Object.assign(new Error("disco com defeito"), { code: "EIO" });
    };
    assert.equal(s.version("auto", true), null);
    s.banco.ler = read;
    assert.ok(log.lines.some((l) => JSON.stringify(l).includes("disco com defeito")));
  });
});
