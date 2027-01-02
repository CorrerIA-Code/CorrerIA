// As contas pequenas que a casa vê de perto: as partes em %, a linha comprida que vira nome e notas, as cinco do Comece por aqui e quem consertou
// (services/chart-signal.js, helpers/long-name.js, services/start-here.js e services/repairs.js). Casa inventada.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { percents } from "../rootfs/app/services/chart-signal.js";
import { splitLong } from "../rootfs/app/helpers/long-name.js";
import { pickStart, strongestFirst } from "../rootfs/app/services/start-here.js";
import { cleanPhone, repairOk } from "../rootfs/app/services/repairs.js";
import { setCountry, usePhoneCodes } from "../rootfs/app/shared/phone-codes.js";

describe("as partes de um todo, em %", () => {
  it("o que falta para 100 vai para quem estava mais perto de subir", () => {
    assert.deepEqual(percents([9, 4]), [69, 31], "69,2 e 30,8");
    assert.deepEqual(percents([7, 5, 1]), [54, 38, 8], "53,8, 38,5 e 7,7");
  });
});

describe("a linha comprida vira nome e notas", () => {
  const word = (n) => "a".repeat(n);
  it("o nome leva tudo o que cabe em 255 letras, sem partir uma palavra", () => {
    assert.deepEqual(splitLong(`${word(127)} ${word(127)}`), { name: `${word(127)} ${word(127)}`, rest: "" }, "255 exatas ficam inteiras");
    assert.deepEqual(splitLong(`${word(127)} ${word(127)} resto`), { name: `${word(127)} ${word(127)}`, rest: "resto" }, "a palavra que termina na letra 255 ainda é do nome");
    assert.deepEqual(splitLong(`x ${word(254)} resto`), { name: "x", rest: `${word(254)} resto` }, "a que passa uma letra vai inteira para as notas");
  });
});

describe("as cinco do Comece por aqui", () => {
  const rows = (list, ...scores) => scores.map((score, place) => ({ list, place, score, why: [], name: `${list} ${place + 1}` }));
  const names = (xs) => xs.map((r) => r.name);

  it("no empate, primeiro a que está mais em cima na lista dela", () => {
    assert.deepEqual(names(strongestFirst([...rows("casa", 4, 4, 4), ...rows("jardim", 4, 4)])), ["casa 1", "jardim 1", "casa 2", "jardim 2", "casa 3"]);
  });

  it("uma lista comprida deixa lugar para a outra, mesmo com as dela na frente", () => {
    const all = strongestFirst([...rows("casa", 20, 18, 16, 14, 12), ...rows("jardim", 9), ...rows("mercado", 3)]);
    assert.deepEqual(names(pickStart(all)), ["casa 1", "casa 2", "jardim 1", "mercado 1", "casa 3"]);
  });
});

describe("quem consertou", () => {
  const repair = (more) => repairOk({ nome: "Carla", data: "2026-12-10", ...more });
  it("zero não é um preço, e a garantia que acaba no mesmo dia ainda é uma garantia", () => {
    assert.deepEqual([repair({ valor: 0 }).valor, repair({ valor: 0.5 }).valor], [null, 0.5]);
    assert.equal(repair({ garantia: "2026-12-10" }).garantia, "2026-12-10");
  });

  it("numa casa fora do Brasil, só o código do próprio país sai do telefone", () => {
    usePhoneCodes(JSON.parse(readFileSync(new URL("../../../shared/tables/phone-codes.json", import.meta.url), "utf8")).data);
    setCountry("PT");
    assert.deepEqual(["+351 912 345 678", "+44 20 7946 0958", "351 234 567"].map(cleanPhone), ["912345678", "442079460958", "351234567"]);
    setCountry("BR");
  });
});
