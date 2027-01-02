// O servidor ao abrir: de quanto em quanto tempo ele olha cada coisa, a casa nova com os avisos desligados, o fuso e o lugar que o Home Assistant diz, e o
// sensor que muda de nome.
import { after, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { kept, tmpDir } from "../helpers.mjs";
import { startStack, waitFor } from "./harness.mjs";

const SECOND = 1000;
const MINUTE = 60 * SECOND;
const HOUR = 60 * MINUTE;
const CAL = "calendar.casa";

describe("O servidor ao abrir", () => {
  let stack, c, dir;
  const stored = () => kept(stack.dirs.data);
  before(async () => {
    dir = tmpDir("cronologia-server-corners-");
    // cada relógio que o servidor liga, com o nome ou o começo do que ele faz
    const spy = path.join(dir, "spy.mjs");
    fs.writeFileSync(spy, `
      for (const kind of ["setTimeout", "setInterval"]) {
        const original = globalThis[kind];
        globalThis[kind] = Object.assign((fn, ms, ...rest) => {
          if (ms >= 10000) console.log("RELOGIO " + JSON.stringify([kind, ms, (fn.name || String(fn)).replace(/\\s+/g, " ").slice(0, 90)]));
          return original(fn, ms, ...rest);
        }, original);
      }`);
    // o servidor abre num fuso, e o Home Assistant diz outro
    stack = await startStack({ env: { NODE_OPTIONS: `--import file://${spy}`, TZ: "America/Manaus" }, fakeEnv: { FAKE_APARELHOS: "1" } });
    c = await stack.client();
  });
  after(async () => {
    if (stack) await stack.stop();
    fs.rmSync(dir, { recursive: true, force: true });
  });

  it("de quanto em quanto tempo ele olha cada coisa", async () => {
    await waitFor(() => stack.app.lines.some((l) => /ouvindo na porta/.test(l)), { what: "o servidor aberto" });
    const clocks = stack.app.lines.filter((l) => l.includes("RELOGIO ")).map((l) => JSON.parse(l.slice(l.indexOf("RELOGIO ") + 8)));
    const times = (kind, what) => clocks.filter(([k, , name]) => k === kind && name.includes(what)).map(([, ms]) => ms);
    for (const [what, first, every] of [
      ["messagesLeft.conferir", null, MINUTE],
      ["remember.tick", null, MINUTE],
      ["nextSensor.publish()", null, 5 * MINUTE],
      ["publishPresence", null, 30 * SECOND],
      ["checkAccess()", null, MINUTE],
      ["correria.ensure", null, MINUTE],
      ["awayCal.sync", 90 * SECOND, 30 * MINUTE],
      ["football.tick", 10 * SECOND, MINUTE],
      ["flights.refreshAll", 2 * MINUTE, 15 * MINUTE],
      ["fetchHolidays", 20 * SECOND, 6 * HOUR],
      ["refreshTables", MINUTE, HOUR],
      ["closeHistory", 30 * SECOND, HOUR],
      ["autoBackup", MINUTE, HOUR],
      ["deleted.limpa", null, HOUR],
      ["store.dailyBackup", null, HOUR],
    ]) {
      assert.deepEqual(times("setInterval", what), [every], `${what}: de quanto em quanto`);
      if (first) assert.deepEqual(times("setTimeout", what), [first], `${what}: a primeira vez`);
    }
    assert.ok(times("setInterval", "home .checkSensors()").every((ms) => ms === 5 * MINUTE) && times("setInterval", "home .checkSensors()").length === 1);
  });

  it("numa casa nova, o aviso dos remédios começa desligado", async () => {
    await c.call("cronologia/prefs/set_app", { prefs: { hide_past: true } });
    const app = await waitFor(() => fs.existsSync(path.join(stack.dirs.data, "cronologia.db")) && stored().app.hide_past && stored().app, { what: "as opções guardadas" });
    assert.equal(app.alerts.meds, false);
  });

  it("o fuso é o que o Home Assistant diz, e não o da máquina", async () => {
    await waitFor(() => stack.app.lines.some((l) => l.includes("Fuso horário: America/Sao_Paulo")), { what: "o fuso" });
  });

  it("o sensor que mudou de nome continua ligado à rotina; outro aviso do registro não mexe em nada", async () => {
    await c.call("calendar/event/create", { entity_id: CAL, event: { summary: "Estender a roupa", start: "2027-03-01", end: "2027-03-02", description: "#rotina" } });
    const found = await waitFor(async () => (await stack.events(CAL, 0, 900)).find((e) => e.summary === "Estender a roupa"), { what: "a rotina" });
    const device = { id: "sensor.secadora_fase", faz: "terminou", modo: "lembra", aparelho: "Secadora", estados: ["Pronto"] };
    await c.call("cronologia/aparelho/guardar", { entity_id: CAL, uid: found.uid, aparelho: device });
    const id = () => Object.values(stored().aparelhos || {}).map((v) => v.id)[0];
    await waitFor(() => id() === "sensor.secadora_fase", { what: "o aparelho guardado" });
    await stack.fire("entity_registry_updated", { action: "remove", entity_id: "sensor.outro", old_entity_id: "sensor.secadora_fase" });
    await stack.fire("entity_registry_updated", { action: "update", entity_id: "sensor.secadora_fase" });
    await stack.fire("entity_registry_updated", { action: "update", entity_id: "sensor.secadora_nova", old_entity_id: "sensor.secadora_fase" });
    await waitFor(() => id() === "sensor.secadora_nova", { what: "o nome novo" });
  });
});
