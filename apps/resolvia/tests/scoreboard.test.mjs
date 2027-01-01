import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Scoreboard, GivenKeys, UNDO_MS, LEFT_MS } from "../rootfs/app/integrations/scoreboard.js";
import { tmpDir } from "./_helpers.mjs";

const NOW = Date.UTC(2026, 10, 2, 15, 0, 0);
const HOUR = 3_600_000;

function file(over = {}) {
  return {
    app: "CronologIA",
    versao: "1.40.0",
    gravado_em: new Date(NOW - 10 * 60_000).toISOString(),
    placar: { ativo: true, periodo: "quinzena", participantes: ["Ana", "José", "  ", 3, "P".repeat(50)], usuarios: { "user-ana": "Ana", "user-jose": "José", "user-p": "P".repeat(50), "user-x": "Fulano", "user-y": 7 } },
    espelho: {
      "todo.casa": { "uid-1": { pontos: 10, tipo: "rotina" }, "uid-2": { pontos: 5000, tipo: "outro" }, "uid-3": { pontos: -3 }, "uid-4": "x", ["u".repeat(400)]: { pontos: "7" } },
      "light.x": { a: { pontos: 1 } },
      "todo.Bad": { a: { pontos: 1 } },
    },
    ...over,
  };
}

function scoreboard(content) {
  const dir = tmpDir("resolvia-share-");
  const write = (c) => {
    fs.mkdirSync(path.join(dir, "cronologia"), { recursive: true });
    fs.writeFileSync(path.join(dir, "cronologia", "integracao.json"), typeof c === "string" ? c : JSON.stringify(c));
  };
  if (content !== null) write(content);
  return { p: new Scoreboard({ shareDir: dir }), write };
}

describe("Placar.read: the CronologIA scoreboard", () => {
  it("reads and cleans a fresh file", () => {
    const v = scoreboard(file()).p.read(NOW);
    assert.deepEqual(v.participantes, ["Ana", "José", "P".repeat(50)]);
    assert.deepEqual(v.usuarios, { "user-ana": "Ana", "user-jose": "José", "user-p": "P".repeat(50) }, "quem tem o nome comprido também é achado");
    assert.deepEqual(v.espelho, {
      "todo.casa": { "uid-1": { pontos: 10, tipo: "rotina" }, "uid-2": { pontos: 1000, tipo: "manutencao" }, "uid-3": { pontos: 0, tipo: "manutencao" }, ["u".repeat(300)]: { pontos: 7, tipo: "manutencao" } },
    });
    assert.deepEqual([v.versao, v.ativo, v.desligado, v.periodo], ["1.40.0", true, false, "quinzena"]);
    assert.equal("cada" in v, false);
  });

  it("the app by its id too (the start of integracao.json the same in every app: app, nome, versao, gravado_em)", () => {
    assert.ok(scoreboard(file({ app: "cronologia", nome: "CronologIA" })).p.read(NOW), "the id of the next versions");
    assert.ok(scoreboard(file({ nome: "CronologIA" })).p.read(NOW), "the name of before");
    assert.equal(scoreboard(file({ app: "resolvia" })).p.read(NOW), null, "another app");
  });
  it("2.173.0: cada, o Outro do O placar fecha (CronologIA 1.219.0+), em palavras; a tela recebe", (t) => {
    const with_ = (each) => file({ placar: { ativo: true, periodo: "outro", cada: each, participantes: ["Ana"] } });
    assert.deepEqual([scoreboard(with_(" 10 dias ")).p.read(NOW).periodo, scoreboard(with_(" 10 dias ")).p.read(NOW).cada], ["outro", "10 dias"]);
    assert.equal(scoreboard(with_("x".repeat(90))).p.read(NOW).cada.length, 30);
    for (const c of [undefined, "", 10, {}]) assert.equal("cada" in scoreboard(with_(c)).p.read(NOW), false);
    t.mock.timers.enable({ apis: ["Date"], now: NOW });
    assert.equal(scoreboard(with_("10 dias")).p.view("user-ana").cada, "10 dias");
  });
  it("donos_listas (1.53.0+): whose each list was there; none before", () => {
    assert.deepEqual(scoreboard(file({ donos_listas: { "todo.casa": "Ana" } })).p.read(NOW).donos, { "todo.casa": "Ana" });
    assert.equal(scoreboard(file()).p.read(NOW).donos, null);
    assert.equal(scoreboard(file({ donos_listas: ["x"] })).p.read(NOW).donos, null);
  });

  it("2.169.0: pessoas (CronologIA 1.213.0+), cada pessoa e pet com a sua cor, limpas (shared/people-colors.js); a tela recebe", (t) => {
    const j = file({ pessoas: [{ nome: "Ana", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }, { nome: "Zé", cor: "roxo" }] });
    assert.deepEqual(scoreboard(j).p.read(NOW).pessoas, [{ nome: "Ana", pet: false, cor: "rosa" }, { nome: "Rex", pet: true, cor: "ouro" }]);
    assert.deepEqual(scoreboard(file()).p.read(NOW).pessoas, [], "uma CronologIA antiga: ninguém (os botões neutros)");
    assert.deepEqual(scoreboard(file({ ...j, resolvia: false })).p.read(NOW).pessoas.length, 2, "com a integração desligada lá, as cores continuam");
    t.mock.timers.enable({ apis: ["Date"], now: NOW });
    assert.deepEqual(scoreboard(j).p.view("user-ana").pessoas.map((p) => p.cor), ["rosa", "ouro"]);
  });

  it("no CronologIA: no file, broken file, another app, or a file older than 2 hours", () => {
    assert.equal(scoreboard(null).p.read(NOW), null);
    assert.equal(scoreboard("{broken").p.read(NOW), null);
    assert.equal(scoreboard(file({ app: "EconomIA" })).p.read(NOW), null);
    assert.equal(scoreboard(file({ gravado_em: "ontem" })).p.read(NOW), null);
    assert.equal(scoreboard(file({ gravado_em: new Date(NOW - 2 * HOUR).toISOString() })).p.read(NOW), null);
    assert.ok(scoreboard(file({ gravado_em: new Date(NOW - 2 * HOUR + 1000).toISOString() })).p.read(NOW));
  });
  it("2.185.5: a CronologIA that takes what waited for it (recados) is still there for 2 days: its tasks stay its own", () => {
    const closed = (hourList, messagesLeft) => {
      const { p } = scoreboard(file({ gravado_em: new Date(NOW - hourList * HOUR).toISOString(), recados: messagesLeft }));
      const v = p.read(NOW);
      return v && [v.ativo, Object.keys(v.espelho).length > 0];
    };
    assert.deepEqual([closed(5, true), closed(47.9, true), closed(48, true)], [[true, true], [true, true], null]);
    assert.deepEqual([closed(5), closed(5, "sim"), closed(5, false)], [null, null, null], "one of before: 2 hours, as always");
  });

  it("active only with participants and the scoreboard on", () => {
    assert.equal(scoreboard(file({ placar: { ativo: true, participantes: [] } })).p.read(NOW).ativo, false);
    assert.equal(scoreboard(file({ placar: { ativo: false, participantes: ["Ana"] } })).p.read(NOW).ativo, false);
    const bare = scoreboard(file({ placar: null, espelho: null, versao: undefined })).p.read(NOW);
    assert.deepEqual(bare, { versao: "", ativo: false, desligado: false, periodo: "semana", participantes: [], usuarios: {}, espelho: {}, donos: null, tela: "", pessoas: [] });
  });

  it("2.153.0: the calendar and the event of each mirrored task (cal, ev) and the screen of the CronologIA (tela)", () => {
    const esp = { "todo.casa": { a: { pontos: 5, tipo: "rotina", cal: "calendar.casa", ev: " uid-ev " }, b: { pontos: 1, cal: "calendar.Casa X", ev: "e" }, c: { pontos: 1, cal: "calendar.casa", ev: "  " }, d: { pontos: 1, cal: "calendar.casa", ev: 7 }, e: { pontos: 1, cal: "calendar.casa", ev: "v".repeat(400) } } };
    const v = scoreboard(file({ espelho: esp, tela: "/api/hassio_ingress/AbC_12-x" })).p.read(NOW);
    assert.deepEqual(v.espelho["todo.casa"].a, { pontos: 5, tipo: "rotina", cal: "calendar.casa", ev: "uid-ev" });
    for (const k of ["b", "c", "d"]) assert.deepEqual(v.espelho["todo.casa"][k], { pontos: 1, tipo: "manutencao" }, `${k}: without a valid calendar and event, nothing to open`);
    assert.equal(v.espelho["todo.casa"].e.ev.length, 300);
    assert.equal(v.tela, "/api/hassio_ingress/AbC_12-x");
    for (const screen of ["https://outro/api/hassio_ingress/x", "/api/hassio_ingress/a/b", 7, "/app/cronologia"]) assert.equal(scoreboard(file({ tela: screen })).p.read(NOW).tela, "", String(screen));
    // the view (the screen) gets the tela of the CronologIA too
    const { p } = scoreboard(file({ tela: "/api/hassio_ingress/AbC_12-x" }));
    p.read(NOW);
    p.cache.at = Date.now();
    assert.equal(p.view("user-ana").tela, "/api/hassio_ingress/AbC_12-x");
  });

  it("the CronologIA turned the ResolvIA off: no points and nothing mirrored", () => {
    const v = scoreboard(file({ resolvia: false })).p.read(NOW);
    assert.equal(v.desligado, true);
    assert.equal(v.ativo, false);
    assert.deepEqual(v.espelho, {});
    assert.deepEqual(v.participantes, ["Ana", "José", "P".repeat(50)], "the people are still shown");
  });

  it("keeps what it read for 15 seconds", () => {
    const { p, write } = scoreboard(file());
    assert.equal(p.read(NOW).periodo, "quinzena");
    write(file({ placar: { ativo: true, periodo: "mes", participantes: ["Ana"] } }));
    assert.equal(p.read(NOW + 14_999).periodo, "quinzena");
    assert.equal(p.read(NOW + 15_000).periodo, "mes");
  });

  it("caches 'no CronologIA' too, then notices it once installed", () => {
    const { p, write } = scoreboard(null);
    assert.equal(p.read(NOW), null);
    write(file());
    assert.equal(p.read(NOW + 1000), null);
    assert.ok(p.read(NOW + 16_000));
  });
});

describe("Placar helpers (use the current time)", () => {
  it("view: the scoreboard without the user map and the mirror, plus who I am", (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: NOW });
    const { p } = scoreboard(file());
    const v = p.view("user-jose");
    assert.equal(v.eu, "José");
    assert.equal("usuarios" in v, false);
    assert.equal("espelho" in v, false);
    assert.equal("donos" in v, false);
    assert.equal(p.view("user-x").eu, null);
    assert.equal(p.view(null).eu, null);
    assert.equal(scoreboard(null).p.view("user-ana"), null);
  });

  it("participant: finds a person ignoring case and accents", (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: NOW });
    const { p } = scoreboard(file());
    assert.equal(p.participant("jose"), "José");
    assert.equal(p.participant("  ANA "), "Ana");
    assert.equal(p.participant("Maria"), null);
    assert.equal(p.participant(""), null);
    assert.equal(scoreboard(file({ placar: { ativo: false, participantes: ["Ana"] } })).p.participant("Ana"), null, "scoreboard off");
  });

  it("mirrored: a task the CronologIA keeps here", (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: NOW });
    const { p } = scoreboard(file());
    assert.deepEqual(p.mirrored("todo.casa", "uid-1"), { pontos: 10, tipo: "rotina" });
    assert.equal(p.mirrored("todo.casa", "nada"), null);
    assert.equal(p.mirrored("todo.outra", "uid-1"), null);
    assert.equal(scoreboard(null).p.mirrored("todo.casa", "uid-1"), null);
  });

  it("doCronologia: a que acabou de chegar à lista vale já, sem esperar os 15 segundos do arquivo lido", (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: NOW });
    const { p, write } = scoreboard(file({ espelho: {} }));
    assert.equal(p.ofCronologia("todo.casa", "uid-1"), null);
    write(file());
    assert.equal(p.mirrored("todo.casa", "uid-1"), null, "a tela segue com o que foi lido");
    assert.deepEqual(p.ofCronologia("todo.casa", "uid-1"), { pontos: 10, tipo: "rotina" });
  });

  it("2.185.5: doCronologia: a de só uma vez que saiu da lista ao ser feita vale por meia hora, para o «Quem fez?» respondido depois", (t) => {
    t.mock.timers.enable({ apis: ["Date"], now: NOW });
    const { p, write } = scoreboard(file());
    const ofOne = () => p.ofCronologia("todo.casa", "uid-1");
    const passes = (ms) => t.mock.timers.setTime(Date.now() + ms);
    assert.deepEqual(ofOne(), { pontos: 10, tipo: "rotina" });
    passes(16000);
    write(file({ espelho: {} }));
    assert.deepEqual([ofOne(), p.mirrored("todo.casa", "uid-1"), p.ofCronologia("todo.casa", "nada")], [{ pontos: 10, tipo: "rotina" }, null, null]);
    passes(16000);
    write("{"); // o arquivo pela metade: o que se sabia fica
    assert.deepEqual(ofOne(), { pontos: 10, tipo: "rotina" });
    passes(LEFT_MS);
    write(file({ espelho: {}, gravado_em: new Date(Date.now()).toISOString() }));
    assert.equal(ofOne(), null);
    // de volta à lista, vale a de agora; com a integração desligada lá, nenhuma
    const now = (over) => (passes(16000), write(file({ gravado_em: new Date(Date.now()).toISOString(), ...over })));
    now({ espelho: { "todo.casa": { "uid-1": { pontos: 5, tipo: "rotina" } } } });
    assert.deepEqual(ofOne(), { pontos: 5, tipo: "rotina" });
    now({ espelho: {} });
    assert.deepEqual(ofOne(), { pontos: 5, tipo: "rotina" });
    now({ resolvia: false });
    assert.equal(ofOne(), null);
  });
});

describe("revisão: the key of the points to undo (concluir 23h50, desfazer 00h10)", () => {
  it("within an hour, the key the completion gave; after it, today's key, as always", () => {
    const clock = { t: new Date(2026, 10, 2, 23, 50).getTime() };
    const c = new GivenKeys(() => clock.t);
    assert.equal(UNDO_MS, HOUR);
    c.dar("todo.casa|u1", "resolvia|todo.casa|u1|2026-11-02");
    clock.t += 20 * 60_000; // 00h10 do dia 3
    assert.equal(c.desfazer("todo.casa|u1", "resolvia|todo.casa|u1|2026-11-03"), "resolvia|todo.casa|u1|2026-11-02");
    assert.equal(c.desfazer("todo.casa|u1", "resolvia|todo.casa|u1|2026-11-03"), "resolvia|todo.casa|u1|2026-11-03", "undone once: then today's");
    c.dar("todo.casa|u2", "resolvia|todo.casa|u2|2026-11-03");
    clock.t += HOUR;
    assert.equal(c.desfazer("todo.casa|u2", "hoje"), "hoje", "an hour later: today's key");
    // the old ones go when another is given
    c.dar("todo.casa|u3", "k3");
    clock.t += HOUR;
    c.dar("todo.casa|u4", "k4");
    assert.deepEqual([...c.dadas.keys()], ["todo.casa|u4"]);
    assert.equal(typeof new GivenKeys().now(), "number");
  });
  it("a concluída que mudou de lista: desfazer lá tira os pontos que ela deu aqui, até o fim do dia", () => {
    const clock = { t: new Date(2026, 10, 2, 9, 0).getTime() };
    const c = new GivenKeys(() => clock.t);
    c.dar("todo.casa|u1", "a chave dela");
    c.moved("todo.casa|u1", "todo.b|n1", "hoje, de casa");
    c.moved("todo.casa|u2", "todo.b|n2", "hoje, de casa"); // concluída antes de o app abrir
    c.moved("todo.casa|u2", "todo.b|n3", "hoje, de casa");
    clock.t += 9 * HOUR;
    c.dar("todo.b|n9", "outra"); // as que ainda valem ficam
    assert.deepEqual(["n1", "n2"].map((u) => c.desfazer(`todo.b|${u}`, "hoje, de b")), ["a chave dela", "hoje, de casa"]);
    clock.t += 9 * HOUR; // o dia seguinte
    assert.equal(c.desfazer("todo.b|n3", "hoje, de b"), "hoje, de b");
  });
});
