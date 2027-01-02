// O que nenhum teste percorria: os jogos do time pela conversa, o remédio que toca no silencioso, os avisos de tempestade, quem fez a manutenção que chega
// depois, e as marcações antigas de um evento que mudou de uid.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { at, makeLog, tmpDir } from "./helpers.mjs";
import { liveTools } from "./live-tools.mjs";
import { FarEvents } from "../rootfs/app/data/far-events.js";
import { Store } from "../rootfs/app/data/store.js";
import { Mirror } from "../rootfs/app/integrations/mirror.js";
import { buildDescription, parseKind } from "../rootfs/app/services/kinds.js";

const NOW = at(2026, 11, 3, 10, 0);
const DAY = 86400000;
beforeEach(() => mock.timers.enable({ apis: ["Date"], now: NOW.getTime() }));
afterEach(() => mock.timers.reset());
const house = (o = {}) => liveTools({ now: () => NOW, ...o });

describe("Pela conversa", () => {
  it("os jogos do time: os próximos e os últimos placares; desligado, diz onde ligar", async () => {
    const game = (id, situacao, more = {}) => ({ id, quando: at(2026, 11, 8, 16).getTime(), hora: true, campeonato: "Brasileirão", casa: "Time Azul", fora: "Time Verde", situacao, placar: null, ...more });
    const withTeam = (index) => {
      const h = house();
      h.tools.football = { index: () => index };
      return h;
    };
    const on = withTeam({ on: true, time: "Time Azul", jogos: [game(1, "acabou", { placar: [2, 1] }), game(2, "vai")] });
    const said = await on.ask("jogos_do_time");
    assert.match(said, /Próximos jogos do Time Azul:\n- .*Time Verde/);
    assert.match(said, /Últimos placares:\n- .*2/);
    await assert.rejects(house().ask("jogos_do_time"), /estão desligados/);
    await assert.rejects(withTeam({ on: false, jogos: [] }).ask("jogos_do_time"), /estão desligados/);
  });

  it("o remédio passa a tocar no silencioso, e deixa; a rotina não", async () => {
    const h = house({ google: false });
    const make = (summary, k) => h.criar({ summary, start: "2026-11-03", end: "2026-11-04", description: buildDescription(k) });
    make("Insulina", { kind: "remedio", who: "Ana" });
    const medicine = h.chave(h.vez("Insulina"));
    make("Louça", { kind: "rotina", who: "Ana" });
    const chore = h.chave(h.vez("Louça"));
    const loud = () => !!parseKind(h.eventos().find((e) => e.summary === "Insulina").description).alto;
    await h.ask("editar_compromisso", { id: medicine, tocar_no_silencioso: true });
    assert.equal(loud(), true);
    await h.ask("editar_compromisso", { id: h.chave(h.vez("Insulina")), tocar_no_silencioso: false });
    assert.equal(loud(), false);
    await assert.rejects(h.ask("editar_compromisso", { id: chore, tocar_no_silencioso: true }), /só vale para remédio/);
  });

  it("de quantos em quantos minutos ler os avisos de tempestade: de 15 a 360", async () => {
    const h = house();
    assert.match(await h.ask("avisos", { leitura_minutos: 15 }), /a cada 15 minutos/);
    assert.equal(h.store.data.app.tempo_cada, 15);
    await h.ask("avisos", { leitura_minutos: 360 });
    for (const bad of [14, 361, "60", 20.5]) await assert.rejects(h.ask("avisos", { leitura_minutos: bad }), /de 15 a 360/);
    assert.equal(h.store.data.app.tempo_cada, 360);
  });

  it("o Não avisar entre: duas horas diferentes, ou nunca", async () => {
    const h = house();
    for (const bad of ["22:00-22:00", "22:00", "22:00-25:00", "sempre", "-07:00"]) await assert.rejects(h.ask("mudar_opcoes", { nao_avisar_entre: bad }), /como 22:00-07:00, ou nunca/, bad);
    await h.ask("mudar_opcoes", { nao_avisar_entre: "nunca" });
    assert.equal((await h.ask("opcoes")).opcoes.nao_avisar_entre, "nunca");
  });
});

describe("O que chega depois, e o que é de muito antes", () => {
  it("a manutenção concluída no ResolvIA antes de dizer quem: quando o nome chega, os pontos vão para ela", async () => {
    const [CAL, LIST] = ["calendar.casa", "todo.casa"];
    const calls = [];
    const store = { data: { app: { mirror: { maint_list: LIST } }, mirror: {}, checks: {}, parts: {} }, save() {}, pointsByKey: () => null };
    const home = { index: { maint: [] }, occurrences: () => [], inIndex: () => true, check: () => calls.push(["check"]), lateMaintPoints: (...a) => calls.push(a) };
    const todos = { states: new Map([[LIST, { attributes: { supported_features: 127 } }]]), items: new Map([[LIST, []]]), app: () => null, refresh() {} };
    const m = new Mirror({ ha: { send: async () => {} }, store, todos, home, log: makeLog() });
    m.schedule = () => {};
    const done = { occKey: "k1", pointsKey: "k1|2026-11-03", at: NOW.getTime(), who: null };
    store.data.mirror["manutencao|calendar.casa|filtro"] = { list: LIST, uid: "t-filtro", tag: "aaaaaaaa", type: "manutencao", cal: CAL, evUid: "filtro", written: { summary: "Trocar o filtro" }, lastDone: done };
    await m.onPoints("somar", LIST, "t-filtro", "Beto", NOW.getTime() + 60000);
    assert.deepEqual(calls, [["k1|2026-11-03", CAL, "filtro", "Trocar o filtro", "Beto"]]);
    assert.equal(done.who, "Beto");
    await m.onPoints("somar", LIST, "t-filtro", "Ana", NOW.getTime() + 120000);
    assert.equal(calls.length, 1, "quem já foi dito não muda");
  });

  it("o evento mudou de uid: as marcações, os pontos e o Extrato de um ano atrás vão para o novo", () => {
    const dir = tmpDir("cronologia-unwalked-");
    try {
      const store = new Store(dir, makeLog());
      const when = new Date(NOW.getTime() - 450 * DAY).toISOString();
      const key = "calendar.casa|u1|20250810";
      store.antigas.keep({ marks: { [key]: { at: when, by: "Ana", kind: "rotina" } }, points: [{ key, at: when, who: "Ana", points: 5, title: "Louça" }], log: [{ id: 1, key, at: when, type: "ganhou", who: "Ana", points: 5 }] });
      store.antigas.begin("2025-01-01");
      store.antigas.follow(new Map([["calendar.casa|u1", {}]]), (k) => k.replace("|u1|", "|novo|"));
      const all = JSON.stringify(store.antigas.all());
      assert.equal(all.includes("|u1|"), false);
      assert.equal(all.split("calendar.casa|novo|20250810").length - 1, 3, "a marcação, o ponto e a linha");
      // só nos pontos, sem marcação nenhuma com o uid de antes
      store.antigas.keep({ marks: {}, points: [{ key: "calendar.casa|u2|20250811", at: when, who: "Ana", points: 5, title: "Pia" }], log: [] });
      store.antigas.follow(new Map([["calendar.casa|u2", {}]]), (k) => k.replace("|u2|", "|outro|"));
      assert.ok(JSON.stringify(new Store(dir, makeLog()).antigas.all()).includes("calendar.casa|outro|20250811"), "e fica gravado");
    } finally {
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });

  it("os dias de longe de um calendário só contam depois de lidos", () => {
    const far = new FarEvents({ store: { data: {}, save() {} }, ler: async () => [], mudou() {}, log: makeLog() });
    assert.equal(far.leu("calendar.casa"), false);
    far.cals.set("calendar.casa", { lido: true });
    far.cals.set("calendar.ana", { lido: false });
    assert.deepEqual([far.leu("calendar.casa"), far.leu("calendar.ana")], [true, false]);
  });
});
