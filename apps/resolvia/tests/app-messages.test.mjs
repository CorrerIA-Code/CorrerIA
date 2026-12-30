// app-messages.js (o mesmo arquivo no CronologIA e no ResolvIA): o que um app manda ao outro por evento espera em share/<app>/recados.json, e o outro faz
// ao abrir, uma vez só. Aqui os dois lados são duas instâncias, com o relógio de mentira.
import { fakeLog as makeLog, tmpDir } from "./_helpers.mjs";
import { describe, it, beforeEach, afterEach, mock } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { AppMessages, VALID_MS, MAX_VOICE_NOTES } from "../rootfs/app/shared/app-messages.js";

const NOW = new Date(2026, 11, 31, 23, 50).getTime();
const MIN = 60000;
const DAY = 24 * 60 * MIN;
let share;
let calendar; // a pasta /data de quem recebe

beforeEach(() => {
  mock.timers.enable({ apis: ["Date"], now: NOW });
  share = tmpDir("recados-share-");
  calendar = tmpDir("recados-data-");
});
afterEach(() => mock.timers.reset());

const file = (app) => path.join(share, app, "recados.json");
const json = (f) => JSON.parse(fs.readFileSync(f, "utf8"));
const send = (extra = {}) => new AppMessages({ app: "resolvia", outro: "cronologia", shareDir: share, dataDir: tmpDir("recados-outro-"), log: makeLog(), eventos: ["resolvia_comodo"], fazer: () => {}, ...extra });
/** Quem recebe: feitos guarda [evento, dados sem o id, quando foi mandado]. */
function receives(extra = {}) {
  const done = [];
  const log = makeLog();
  const r = new AppMessages({ app: "cronologia", outro: "resolvia", shareDir: share, dataDir: calendar, log, eventos: ["cronologia_pontos"], fazer: (ev, { recado: messageLeft, ...d }, at) => void done.push([ev, d, at]), ...extra });
  return { r, feitos: done, log };
}

describe("recados: guardar e fazer", () => {
  it("o que foi mandado com o outro fechado é feito quando ele abre, na ordem, com a hora em que foi mandado, e uma vez só", async () => {
    receives(); // ele já abriu uma vez, antes
    const src = send();
    const ev = src.guardar("cronologia_pontos", { acao: "somar", chave: "a" });
    assert.match(ev.recado, /^[a-z0-9]{8}-[a-f0-9]{8}$/);
    assert.deepEqual(json(file("resolvia")), { app: "resolvia", recados: [{ id: ev.recado, em: NOW, evento: "cronologia_pontos", dados: { acao: "somar", chave: "a" } }] });
    mock.timers.tick(MIN);
    src.guardar("cronologia_pontos", { acao: "desfazer", chave: "a" });
    mock.timers.tick(20 * MIN); // já é ano novo
    const a = receives();
    await a.r.conferir();
    assert.deepEqual(a.feitos, [["cronologia_pontos", { acao: "somar", chave: "a" }, NOW], ["cronologia_pontos", { acao: "desfazer", chave: "a" }, NOW + MIN]]);
    await a.r.conferir();
    assert.equal(a.feitos.length, 2);
    const b = receives();
    await b.r.conferir();
    assert.deepEqual(b.feitos, [], "nem depois de reabrir");
  });

  it("com os dois abertos, o evento e o arquivo são o mesmo recado; o que faltava antes dele é feito primeiro", async () => {
    const { r, feitos: done } = receives();
    const src = send();
    src.guardar("cronologia_pontos", { n: 1 }); // o evento deste se perdeu
    const ev = src.guardar("cronologia_pontos", { n: 2 });
    await r.chegou("cronologia_pontos", ev);
    await r.chegou("cronologia_pontos", ev);
    await r.conferir();
    assert.deepEqual(done.map((x) => x[1].n), [1, 2]);
  });

  it("o evento de um app de antes vem sem o id e vale na hora, a cada vez; um id estragado também", async () => {
    const { r, feitos: done } = receives();
    r.chegou("cronologia_pontos", { n: 1 });
    assert.equal(done.length, 1, "sem esperar nada, como sempre");
    await r.chegou("cronologia_pontos", { n: 1 });
    await r.chegou("cronologia_pontos", { n: 1, recado: "../x" });
    assert.deepEqual(done.map((x) => [x[1].n, x[2]]), [[1, NOW], [1, NOW], [1, NOW]]);
  });

  it("na primeira vez que esta versão abre, o que já estava no arquivo não é feito: chegou pelo evento, na versão de antes", async () => {
    const src = send();
    src.guardar("cronologia_pontos", { n: 1 });
    mock.timers.tick(MIN);
    const { r, feitos: done } = receives();
    await r.conferir();
    assert.deepEqual(done, []);
    src.guardar("cronologia_pontos", { n: 2 });
    await r.conferir();
    assert.deepEqual(done.map((x) => x[1].n), [2]);
    // o arquivo do que já fez, estragado: recomeça do agora, sem repetir
    fs.writeFileSync(path.join(calendar, "recados.json"), "{");
    mock.timers.tick(MIN);
    const b = receives();
    await b.r.conferir();
    assert.deepEqual(b.feitos, []);
  });

  it("espera 7 dias, e no máximo 300; os mais velhos saem também quando passa do tamanho", async () => {
    receives();
    const src = send();
    src.guardar("cronologia_pontos", { n: 0 });
    mock.timers.tick(VALID_MS - MIN);
    const a = receives();
    a.r.pode = () => false; // só olha
    assert.equal(a.r.esperando().length, 1);
    mock.timers.tick(MIN);
    assert.equal(a.r.esperando().length, 0);
    const fullScreen = Array.from({ length: MAX_VOICE_NOTES }, (_, i) => ({ id: `my425arm-${String(i).padStart(8, "0")}`, em: Date.now(), evento: "cronologia_pontos", dados: { n: i + 1 } }));
    fs.writeFileSync(file("resolvia"), JSON.stringify({ recados: fullScreen }));
    const another = send();
    another.guardar("cronologia_pontos", { n: MAX_VOICE_NOTES + 1 });
    const queue = json(file("resolvia")).recados;
    assert.deepEqual([queue.length, queue[0].dados.n, queue.at(-1).dados.n], [MAX_VOICE_NOTES, 2, MAX_VOICE_NOTES + 1]);
    for (let i = 0; i < 8; i++) another.guardar("cronologia_pontos", { n: `g${i}`, tarefas: ["x".repeat(99000)] });
    assert.deepEqual(json(file("resolvia")).recados.map((r) => r.dados.n), ["g3", "g4", "g5", "g6", "g7"]);
  });

  it("o que espera sobrevive a quem mandou reabrir", () => {
    const src = send();
    src.guardar("cronologia_pontos", { n: 1 });
    send().guardar("cronologia_pontos", { n: 2 });
    assert.deepEqual(json(file("resolvia")).recados.map((r) => r.dados.n), [1, 2]);
  });
});

describe("recados: o que não dá para fazer", () => {
  it("pode: o que depende de uma lista que não chegou espera; os outros seguem", async () => {
    let arrived = false;
    const { r, feitos: done } = receives({ pode: (ev, d) => d.lista !== "a" || arrived });
    const src = send();
    const a = src.guardar("cronologia_pontos", { lista: "a" });
    src.guardar("cronologia_pontos", { lista: "b" });
    await r.chegou("cronologia_pontos", a);
    assert.deepEqual(done.map((x) => x[1].lista), ["b"], "nem pelo evento dele");
    arrived = true;
    await r.conferir();
    assert.deepEqual(done.map((x) => x[1].lista), ["b", "a"]);
  });

  it("um que falha fica no registro e não segura os outros nem se repete", async () => {
    const done = [];
    const { r, log } = receives({ fazer: async (ev, d) => (d.n === 1 ? Promise.reject(new Error("sem o calendário")) : done.push(d.n)) });
    const src = send();
    src.guardar("cronologia_pontos", { n: 1 });
    src.guardar("cronologia_pontos", { n: 2 });
    await r.conferir();
    await r.conferir();
    assert.deepEqual([done, log.lines], [[2], [["warn", "cronologia_pontos: sem o calendário"]]]);
  });

  it("outro evento, dados que não são dados, id inventado ou data estragada: nada; sem o arquivo, nada", async () => {
    const { r, feitos: done } = receives();
    await r.conferir();
    fs.mkdirSync(path.dirname(file("resolvia")), { recursive: true });
    const bom = { id: "my425arm-0a1b2c3d", em: NOW, evento: "cronologia_pontos", dados: { n: 1 } };
    fs.writeFileSync(file("resolvia"), JSON.stringify({ recados: [{ ...bom, evento: "homeassistant_stop" }, { ...bom, dados: [1] }, { ...bom, id: "x" }, { ...bom, em: "ontem" }, { ...bom, em: NOW + 8 * DAY }, null, bom] }));
    await r.conferir();
    assert.deepEqual(done.map((x) => x[1]), [{ n: 1 }]);
    fs.writeFileSync(file("resolvia"), JSON.stringify([bom]));
    assert.deepEqual(r.esperando(), []);
    fs.writeFileSync(file("resolvia"), " ".repeat(4000001));
    assert.deepEqual(r.esperando(), [], "grande demais: não é lido");
  });

  it("sem conseguir anotar, o evento vale (como sempre) e o arquivo espera; ao voltar a anotar, não repete", async () => {
    const { r, feitos: done, log } = receives();
    const src = send();
    const { gravar: write } = r;
    r.gravar = (file, x) => write.call(r, path.join(file, "nao", String(x.desde)), x); // a pasta é um arquivo
    const one = src.guardar("cronologia_pontos", { n: 1 });
    await r.conferir();
    assert.deepEqual(done, [], "do arquivo, não: seria feito de novo ao reabrir");
    await r.chegou("cronologia_pontos", one);
    await r.chegou("cronologia_pontos", one);
    assert.deepEqual(done.map((x) => x[1].n), [1]);
    assert.equal(log.lines.length, 1, "avisa uma vez");
    delete r.gravar;
    await r.conferir();
    assert.equal(done.length, 1);
  });

  it("quem manda sem conseguir gravar: o evento leva o id, e quem recebe faz por ele, uma vez", async () => {
    const { r, feitos: done } = receives();
    const src = send();
    fs.writeFileSync(path.join(share, "resolvia"), "não é uma pasta");
    const ev = src.guardar("cronologia_pontos", { n: 1 });
    await r.chegou("cronologia_pontos", ev);
    await r.chegou("cronologia_pontos", ev);
    assert.deepEqual(done.map((x) => x[1].n), [1]);
  });

  it("dois ao mesmo tempo: o segundo espera o primeiro acabar, e nada é feito em dobro", async () => {
    const steps = [];
    let release;
    const { r } = receives({ fazer: async (ev, d) => (steps.push(`começa ${d.n}`), d.n === 1 && (await new Promise((ok) => (release = ok))), steps.push(`acaba ${d.n}`)) });
    const src = send();
    const one = src.guardar("cronologia_pontos", { n: 1 });
    const first = r.chegou("cronologia_pontos", one);
    await r.chegou("cronologia_pontos", src.guardar("cronologia_pontos", { n: 2 }));
    assert.deepEqual(steps, ["começa 1"]);
    release();
    await first;
    assert.deepEqual(steps, ["começa 1", "acaba 1", "começa 2", "acaba 2"]);
  });
});

describe("recados: o arquivo do outro app", () => {
  it("a proteção do app deixa ler: o Home Assistant barra o que não está no apparmor.txt", () => {
    const profile = fs.readFileSync(new URL("../apparmor.txt", import.meta.url), "utf8");
    assert.match(profile, /^\s*\/share\/cronologia\/recados\.json r,\r?$/m);
  });

  it("o que existe e não abre vai para o registro, uma vez, já ao ligar; o que não há, não", async () => {
    assert.deepEqual(receives().log.lines, []);
    fs.mkdirSync(file("resolvia"), { recursive: true });
    const { r, feitos: done, log } = receives();
    await r.conferir();
    assert.deepEqual([log.lines.length, log.lines[0][0], done], [1, "warn", []]);
    assert.match(log.lines[0][1], /^Não consegui ler .*recados\.json: /);
  });
});

describe("recados: o Começar do zero", () => {
  it("tira o que este app mandou e o que ia receber, também no meio", async () => {
    const { r, feitos: done } = receives({ fazer: (ev, d) => (done.push(d.n), d.n === 1 && r.zerar()) });
    r.guardar("resolvia_comodo", { tarefa: "Regar" });
    const src = send();
    for (const n of [1, 2]) src.guardar("cronologia_pontos", { n });
    mock.timers.tick(MIN);
    await r.conferir();
    assert.deepEqual([done, json(file("cronologia")).recados], [[1], []]);
    const b = receives();
    await b.r.conferir();
    assert.deepEqual(b.feitos, []);
    src.guardar("cronologia_pontos", { n: 3 });
    await b.r.conferir();
    assert.deepEqual(b.feitos.map((x) => x[1].n), [3]);
  });
});
