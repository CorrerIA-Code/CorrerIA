// As tabelas que mudam por fora (shared/live-tables.js) e o calendário de vacinas que vem numa delas.
import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { LiveTables } from "../rootfs/app/shared/live-tables.js";
import { calendarVersion, checkCalendar, known, dosesOf, nameOf, useCalendar } from "../rootfs/app/services/vaccine-rules.js";

const HOUR = 3600000;
const NOW = Date.parse("2026-12-29T15:00:00Z");
const bundled = JSON.parse(fs.readFileSync(new URL("../rootfs/app/tables/vaccines.json", import.meta.url), "utf8"));
const copy = () => structuredClone(bundled.data);

describe("as tabelas que mudam por fora", () => {
  let dir, reply, asked, said, changed, now;
  const table = (updated, value) => ({ name: "taxes", updated, source: "https://exemplo.org", data: { value } });
  const write = (folder, t) => {
    fs.mkdirSync(path.join(dir, folder), { recursive: true });
    fs.writeFileSync(path.join(dir, folder, "taxes.json"), typeof t === "string" ? t : JSON.stringify(t));
  };
  const open = () =>
    new LiveTables({
      valid: { taxes: (d) => { if (!d || !Number.isInteger(d.value)) throw new Error("o valor"); } },
      bundled: path.join(dir, "a"), saved: path.join(dir, "b"), base: "https://tabelas", clock: () => now,
      log: { info: (m) => said.push(m), warn: (m) => said.push(m) }, changed: (n) => changed.push(n),
      get: async (url) => (asked.push(url), reply instanceof Error ? Promise.reject(reply) : { ok: reply !== null, status: 404, text: async () => (typeof reply === "string" ? reply : JSON.stringify(reply)) }),
    });
  beforeEach(() => {
    dir = fs.mkdtempSync(path.join(os.tmpdir(), "tabelas-"));
    [asked, said, changed, now, reply] = [[], [], [], NOW, table("2026-12-20", 2)];
    write("a", table("2026-12-01", 1));
  });

  it("a do módulo vale até vir uma mais nova, que continua valendo depois de reiniciar", async () => {
    const t = open();
    assert.deepEqual(t.data("taxes"), { value: 1 });
    assert.deepEqual(await t.refresh(), { changed: ["taxes"], failed: [] });
    assert.deepEqual([t.data("taxes"), changed, asked], [{ value: 2 }, ["taxes"], ["https://tabelas/taxes.json"]]);
    assert.deepEqual(open().data("taxes"), { value: 2 });
    assert.deepEqual(t.list({ taxes: "Impostos" }), [{ nome: "Impostos", conferida: "2026-12-20", fonte: "https://exemplo.org" }]);
  });
  it("corrigida duas vezes no mesmo dia, a segunda também vale", async () => {
    const t = open();
    await t.refresh({ force: true });
    reply = table("2026-12-20", 3);
    assert.deepEqual((await t.refresh({ force: true })).changed, ["taxes"]);
    assert.deepEqual([t.data("taxes"), open().data("taxes")], [{ value: 3 }, { value: 3 }]);
    assert.deepEqual((await t.refresh({ force: true })).changed, []);
  });
  it("com o relógio da máquina atrasado, vale a que veio com o módulo", () => {
    now = NOW - 400 * 24 * HOUR;
    assert.deepEqual(open().data("taxes"), { value: 1 });
  });
  it("uma vez por dia; falhou, de novo em 6 horas; o Atualizar agora não espera", async () => {
    const t = open();
    await t.refresh();
    fs.utimesSync(path.join(dir, "b", "taxes.json"), NOW / 1000, NOW / 1000);
    now = NOW + 22 * HOUR;
    await t.refresh();
    await open().refresh();
    assert.equal(asked.length, 1);
    now = NOW + 24 * HOUR;
    reply = null;
    assert.deepEqual(await t.refresh(), { changed: [], failed: ["taxes"] });
    now += 5 * HOUR;
    await t.refresh();
    assert.equal(asked.length, 2);
    await t.refresh({ force: true });
    assert.equal(asked.length, 3);
    assert.match(said.at(-1), /fica a de 2026-12-20 \(o GitHub respondeu 404\)/);
  });
  it("a que não confere não entra, nem a mais velha; um arquivo estragado não derruba o módulo", async () => {
    const t = open();
    for (reply of [table("2026-12-20", "2"), table("2027-02-01", 2), table("ontem", 2), { ...table("2026-12-20", 2), name: "outra" }, "<html>", "null", " ".repeat(3 * 1024 * 1024), new Error("sem rede")]) assert.deepEqual((await t.refresh({ force: true })).failed, ["taxes"]);
    reply = table("2026-11-01", 9);
    assert.deepEqual(await t.refresh({ force: true }), { changed: [], failed: [] });
    assert.deepEqual([t.data("taxes"), open().data("taxes")], [{ value: 1 }, { value: 1 }]);
    write("b", "{");
    assert.deepEqual(open().data("taxes"), { value: 1 });
  });
});

describe("o calendário de vacinas da tabela", () => {
  const on = (birth, vac, day) => dosesOf({ nasc: birth, vac }, day).filter((d) => d.grupo !== "feitas").map((d) => `${d.id} ${d.quando}`);
  it("a poliomielite tem dois reforços, aos 15 meses e aos 4 anos, com 6 meses entre eles", () => {
    const three = { "vip:1": "2022-03-01", "vip:2": "2022-05-01", "vip:3": "2022-07-01" };
    const polio = (vac, day) => on("2022-01-01", { ...three, ...vac }, day).filter((d) => d.startsWith("vip"));
    assert.deepEqual(polio({ "vip:4": "2023-04-01" }, "2026-01-02"), ["vip:5 2026-01-01"], "quem só tomou o dos 15 meses não está em dia aos 4 anos");
    assert.deepEqual(polio({ "vip:4": "2025-12-10" }, "2025-12-29"), ["vip:5 2026-06-11"], "o 1º atrasado empurra o 2º por 6 meses");
    assert.deepEqual(polio({ "vip:4": "2023-04-01", "vip:5": "2026-01-10" }, "2026-02-01"), []);
    assert.deepEqual(polio({ "vip:4": "2023-04-01" }, "2027-01-01"), [], "depois dos 5 anos, não se dá mais");
    assert.equal(nameOf("vip:5"), "Poliomielite (VIP), 2º reforço");
  });
  it("o 2º reforço da tríplice bacteriana espera 6 meses do 1º; aos 85 anos, a pneumocócica 20", () => {
    const dtp = on("2022-01-01", { "penta:3": "2022-07-01", "dtp:1": "2025-10-01" }, "2025-12-29").filter((d) => d.startsWith("dtp"));
    assert.deepEqual(dtp, ["dtp:2 2026-04-02"]);
    const pneumo = (birth) => on(birth, {}, "2026-12-29").filter((d) => d.startsWith("pneumo20"));
    assert.deepEqual([pneumo("1941-06-01"), pneumo("1950-06-01"), pneumo("1985-06-01")], [["pneumo20:1 2026-06-01"], ["pneumo20:1 2035-06-01"], []]);
  });
  it("a que veio confere, e trocar o calendário troca as contas", () => {
    checkCalendar(bundled.data);
    assert.equal(calendarVersion(), "outubro de 2026");
    const next = copy();
    next.versao = "março de 2027";
    next.series.push({ nome: "Nova", contra: "", doses: [{ id: "nova:1", dose: "Dose única", de: 0, ate: 1800 }] });
    checkCalendar(next);
    useCalendar(next);
    try {
      assert.deepEqual([calendarVersion(), known("nova:1")], ["março de 2027", true]);
    } finally {
      useCalendar(bundled.data);
    }
    assert.equal(known("nova:1"), false);
  });
  it("um calendário estragado é recusado", () => {
    const bad = {
      "sem o ano": (d) => delete d.ano,
      "quase vazio": (d) => (d.series = d.series.slice(0, 3)),
      "uma dose repetida": (d) => (d.series[2].doses[1].id = "penta:1"),
      "a idade ao contrário": (d) => (d.series[2].doses[0].ate = 1),
      "a idade que não é número": (d) => (d.series[2].doses[0].de = "2"),
      "um intervalo absurdo": (d) => (d.series[2].doses[1].int = 99999),
      "o mínimo maior que o intervalo": (d) => (d.series[2].doses[1].min = 90),
      "depois de uma que não existe": (d) => (d.series[2].doses[1].depois = "x:1"),
      "sem uma que as contas usam": (d) => (d.series = d.series.filter((s) => s.nome !== "Febre amarela")),
      "sem a dos pets": (d) => delete d.pets,
      "sem as que se repetem": (d) => (d.periodicas = []),
      "de quantos em quantos meses": (d) => (d.periodicas[0].cada = 0),
    };
    for (const [why, spoil] of Object.entries(bad)) {
      const d = copy();
      spoil(d);
      assert.throws(() => checkCalendar(d), /vacinas:|undefined|null/, why);
    }
    assert.throws(() => checkCalendar(null));
  });
});
