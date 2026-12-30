// data/old-copies.js: as cópias antigas de rotinas que ficaram no Google saem de lá pelo app; a rotina de verdade, a de outra pessoa ou de outro cômodo
// e as marcações ficam. A casa é a inventada (tests/live-house.mjs).
import { ymd, addDaysYmd } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { oldBackups, removeCopies } from "../rootfs/app/data/old-copies.js";

const HOME = "calendar.casa";
const today = ymd(new Date());
const day = (n) => addDaysYmd(today, n);
const br = (d) => d.split("-").reverse().join("/");
/** Uma rotina que volta 3 dias depois de feita, no dia dito, com os dias em que já foi feita. */
const routine = (summary, d, done, extra = "") => ({ summary, start: d, end: addDaysYmd(d, 1), description: `#rotina\nQuem faz: Ana\nPontos: 5${extra}\nVolta: 3 dias depois de feita\nFeito em: ${done.map(br).join(", ")}` });

/** Regar as plantas com três cópias e Trocar os lençóis com uma; a de Beto e a de outro cômodo não são cópias. */
function withBackups(options) {
  const home = liveHome(options);
  const done = [-1, -4, -7, -10].map(day);
  home.criar(routine("Regar as plantas", day(2), done));
  for (const n of [1, 2, 3]) home.criar(routine("Regar as plantas", done[n - 1], done.slice(n)));
  home.criar(routine("Trocar os lençóis", day(5), [day(-2), day(-9)]));
  home.criar(routine("Trocar os lençóis", day(-2), [day(-9)]));
  home.criar({ ...routine("Regar as plantas", day(-4), [day(-7)]), description: routine("", day(0), [day(-7)]).description.replace("Ana", "Beto") });
  home.criar(routine("Regar as plantas", day(-4), [day(-7)], "\nCômodo: Varanda"));
  home.criar({ summary: "Consulta", start: day(-4), end: day(-3), description: "Levar o cartão" });
  home.home.rebuild();
  home.chaves = () => oldBackups(home.home).map((x) => x.key);
  return home;
}
/** O dia de um evento do calendário (o modelo guarda a hora em ms). */
const at = (e) => ymd(new Date(e.start));
const summary = (home) => home.eventos().map((e) => `${at(e)} ${e.summary}`).sort();

describe("as cópias antigas de rotinas", () => {
  it("a lista: por nome e por dia, só as que o app esconde, e só onde dá para apagar", () => {
    const home = withBackups();
    assert.deepEqual(oldBackups(home.home).map((x) => [x.cal, x.summary, x.dia]), [
      [HOME, "Regar as plantas", day(-7)],
      [HOME, "Regar as plantas", day(-4)],
      [HOME, "Regar as plantas", day(-1)],
      [HOME, "Trocar os lençóis", day(-2)],
    ]);
    home.modelo.calendars[HOME].features = 1; // só cria (CalDAV)
    home.abre();
    home.home.rebuild();
    assert.deepEqual([home.home.index.copias.length, oldBackups(home.home)], [4, []]);
    home.home.index = null; // o app acabou de abrir
    assert.deepEqual(oldBackups(home.home), []);
  });

  it("tirar: saem só elas; as de verdade, as parecidas e as marcações ficam", async () => {
    const home = withBackups();
    const brand = `${HOME}|velha|${day(-4)}`;
    home.store.data.checks[brand] = { at: new Date().toISOString(), by: "Ana", kind: "rotina" };
    const before = JSON.stringify([home.store.data.checks, home.store.data.score]);
    assert.deepEqual(await removeCopies(home.home, home.chaves(), home.log), { sairam: 4, faltam: 0, erro: null });
    assert.deepEqual(summary(home), [`${day(-4)} Consulta`, `${day(-4)} Regar as plantas`, `${day(-4)} Regar as plantas`, `${day(2)} Regar as plantas`, `${day(5)} Trocar os lençóis`].sort());
    assert.equal(JSON.stringify([home.store.data.checks, home.store.data.score]), before);
    home.home.rebuild();
    assert.deepEqual([home.chaves(), home.home.index.copias], [[], undefined]);
    // o segundo toque, com as chaves de antes: não há mais o que tirar
    assert.deepEqual(await removeCopies(home.home, [`${HOME}|x|${day(-4)}`, "calendar.sumiu|x|y", brand], home.log), { sairam: 0, faltam: 0, erro: null });
  });

  it("confere de novo antes de apagar: a que virou a única, e a que a pessoa mudou no Google, ficam", async () => {
    const home = withBackups();
    const keys = home.chaves();
    // no Google, alguém apagou a de verdade dos lençóis e mudou o nome de uma cópia; o app ainda mostra o de antes
    const evs = home.modelo.calendars[HOME].events;
    evs.splice(evs.findIndex((e) => e.summary === "Trocar os lençóis" && at(e) === day(5)), 1);
    evs.find((e) => e.summary === "Regar as plantas" && at(e) === day(-7) && /Ana/.test(e.description)).summary = "Regar a horta";
    assert.deepEqual(home.chaves(), keys);
    assert.deepEqual(await removeCopies(home.home, keys, home.log), { sairam: 2, faltam: 0, erro: null });
    assert.ok(summary(home).includes(`${day(-2)} Trocar os lençóis`) && summary(home).includes(`${day(-7)} Regar a horta`));
    // só as que a pessoa viu: uma que apareceu depois não sai
    const another = withBackups();
    assert.equal((await removeCopies(another.home, another.chaves().slice(0, 1), another.log)).sairam, 1);
    assert.equal(another.eventos().length, 8);
  });

  it("um evento de verdade com o mesmo identificador da cópia, ou no meio de uma troca: não sai", async () => {
    const home = withBackups();
    const evs = home.modelo.calendars[HOME].events;
    const fromHere = (n, name = "Regar as plantas") => evs.find((e) => e.summary === name && at(e) === day(n) && /Ana/.test(e.description) && !/Varanda/.test(e.description));
    fromHere(-7).uid = fromHere(2).uid;
    home.sincroniza();
    home.home.rebuild();
    const keys = home.chaves();
    assert.equal(keys.length, 4);
    home.home.trocas.isSwapping = (cal, raw) => raw.summary === "Trocar os lençóis";
    assert.equal((await removeCopies(home.home, keys, home.log)).sairam, 2);
    assert.ok(fromHere(2) && fromHere(-7) && fromHere(-2, "Trocar os lençóis"));
  });

  it("recusou uma: as outras saem; a conexão caiu: para ali, e diz quantas faltam; o calendário não responde: nada sai", async () => {
    let home = withBackups();
    home.falhar = (msg, n) => n === 2 && "recusa";
    let r = await removeCopies(home.home, home.chaves(), home.log);
    assert.deepEqual([r.sairam, r.faltam, r.erro.code, home.eventos().length], [3, 1, "failed", 6]);
    home = withBackups();
    home.falhar = (msg, n) => n === 3 && "cai";
    r = await removeCopies(home.home, home.chaves(), home.log);
    assert.deepEqual([r.sairam, r.faltam, r.erro.code, home.mandadas.length, home.eventos().length], [2, 2, "disconnected", 3, 7]);
    home = withBackups();
    home.cai();
    await assert.rejects(removeCopies(home.home, home.chaves(), home.log), { code: "ha_error" });
    assert.equal(home.eventos().length, 9);
  });
});
