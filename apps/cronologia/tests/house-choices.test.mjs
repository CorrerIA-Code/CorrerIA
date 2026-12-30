// O que a casa escolhe para os avisos do tempo: o Não avisar entre (o do CorrerIA, quando ele está ligado) e de quanto em quanto ler. E o horário livre com as partes do
// dia da casa. Tudo inventado.
import { describe, it, afterEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { tmpDir } from "./helpers.mjs";
import { HouseChoices } from "../rootfs/app/integrations/house-choices.js";
import { cleanQuiet, isQuiet, quietOf, readEvery, QUIET } from "../rootfs/app/services/house-hours.js";
import { PARTS, schedules } from "../rootfs/app/services/free-time.js";
import { useDayParts } from "../rootfs/app/services/kinds.js";
import { readAlerts } from "../rootfs/app/integrations/civil-defense.js";

const at = (h, m = 0) => new Date(2026, 11, 29, h, m).getTime();

describe("o Não avisar entre", () => {
  it("passa da meia-noite; quem trabalha à noite dorme de dia; vazio, avisa sempre", () => {
    assert.deepEqual([21, 22, 3, 6, 7, 12].map((h) => isQuiet(QUIET, at(h))), [false, true, true, true, false, false]);
    assert.deepEqual([7, 8, 15, 16].map((h) => isQuiet({ de: "08:00", ate: "16:00" }, at(h))), [false, true, true, false]);
    assert.equal(isQuiet({ de: "", ate: "" }, at(3)), false);
  });
  it("vale o do CorrerIA, depois o daqui, depois o de início; o que não vale não passa", () => {
    const [there, own] = [{ de: "23:00", ate: "09:00" }, { de: "", ate: "" }];
    assert.deepEqual([quietOf(there, own), quietOf(null, own), quietOf({ de: "x" }, null)], [there, own, QUIET]);
    assert.deepEqual([cleanQuiet(own), cleanQuiet(QUIET), cleanQuiet({ de: "10:00", ate: "10:00" }), cleanQuiet("x")], [own, null, null, null]);
  });
  it("o casa.json do CorrerIA: lido de novo quando muda; sem ele ou pela metade, nada", () => {
    const dir = tmpDir("cronologia-casa-");
    const file = path.join(dir, "correria", "casa.json");
    const c = new HouseChoices(dir);
    assert.deepEqual(c.read(), {});
    fs.mkdirSync(path.dirname(file));
    fs.writeFileSync(file, JSON.stringify({ nao_avisar: { de: "23:00", ate: "09:00" } }));
    assert.deepEqual(c.read().nao_avisar, { de: "23:00", ate: "09:00" });
    fs.writeFileSync(file, '{"nao_av');
    fs.utimesSync(file, new Date(), new Date(Date.now() + 5000));
    assert.deepEqual(c.read(), {});
    fs.rmSync(dir, { recursive: true, force: true });
  });
  it("de quanto em quanto ler: de 15 minutos a 6 horas; e o tamanho da lista, para dizer o gasto", async () => {
    assert.deepEqual([15, 360, 14, 361, "60", null].map(readEvery), [15, 360, 30, 30, 30, 30]);
    let size = 0;
    const feed = Buffer.from('<feed xmlns="x"><title>t</title></feed>');
    await readAlerts([feed], { ibge: "0", points: [] }, (n) => (size = n)).catch(() => {});
    assert.equal(size, feed.length);
  });
});

describe("Achar um horário livre com as partes do dia da casa", () => {
  afterEach(() => useDayParts(null));
  const first = (parte) => schedules({ eventos: [], de: new Date(2026, 11, 29), ate: new Date(2026, 11, 30), minutos: 60, parte })[0].inicio.getHours();
  it("de início, das 8h às 22h, e a manhã desde as 5h; a casa que acorda às 10h não recebe as 9h", () => {
    assert.deepEqual(PARTS.map((p) => [p.de / 60, p.ate / 60]), [[8, 22], [5, 12], [12, 18], [18, 22]]);
    assert.deepEqual([first("manha"), first("noite")], [9, 19]);
    useDayParts({ manha: "10:00", tarde: "14:00", noite: "20:00" });
    assert.deepEqual(PARTS.map((p) => [p.de / 60, p.ate / 60]), [[10, 22], [10, 14], [14, 20], [20, 22]]);
    assert.deepEqual([first("manha"), first("noite")], [10, 20]);
    useDayParts({ manha: "10:00", tarde: "16:00", noite: "22:00" }); // quem trabalha até tarde
    assert.deepEqual([PARTS[0].ate / 60, PARTS[3].de / 60, PARTS[3].ate / 60, first("noite")], [24, 22, 24, 22]);
  });
});
