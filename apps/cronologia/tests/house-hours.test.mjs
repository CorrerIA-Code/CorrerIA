// services/house-hours.js: a hora em que cada aviso sai, quantos dias antes, o Adiar do remédio e as partes do dia que a casa escolheu. Os horários
// dos dois lados de cada limite são feitos à mão.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { chosenDays, cleanDayParts, cleanNotice, cleanQuiet, daysBefore, isNoticeTime, isQuiet, keptHour, MAX_BEFORE, quietOf, snoozeOf, snoozeSaid } from "../rootfs/app/services/house-hours.js";

const at = (time, day = 29) => new Date(2026, 11, day, ...time.split(":").map(Number)).getTime();
const goes = (which, chosen, times) => times.map((t) => isNoticeTime(which, chosen, at(t)));

describe("a hora do aviso", () => {
  it("a chuva e a diarista, das 18h às 21h; as vacinas e os documentos, das 10h às 20h", () => {
    for (const which of ["chuva", "diarista"]) assert.deepEqual(goes(which, undefined, ["17:59", "18:00", "20:59", "21:00"]), [false, true, true, false], which);
    for (const which of ["vacinas", "documentos"]) assert.deepEqual(goes(which, null, ["09:59", "10:00", "19:59", "20:00"]), [false, true, true, false], which);
  });
  it("na hora escolhida, pelo mesmo tempo; não passa para o dia seguinte; a hora que não existe fica na de início", () => {
    assert.deepEqual(goes("chuva", "06:30", ["06:29", "06:30", "09:29", "09:30", "18:00"]), [false, true, true, false, false]);
    assert.deepEqual(goes("vacinas", "21:15", ["21:14", "21:15", "23:59"]), [false, true, true]);
    assert.equal(isNoticeTime("vacinas", "21:15", at("02:00", 30)), false);
    for (const wrong of ["24:00", "7:30", "18:60", 1080]) assert.deepEqual(goes("diarista", wrong, ["17:59", "18:00"]), [false, true], String(wrong));
  });
  it("só a hora diferente da de início se guarda", () => {
    assert.deepEqual([keptHour("chuva", "18:00"), keptHour("chuva", "18:01"), keptHour("vacinas", "18:00"), keptHour("vacinas", "25:00")], [{}, { hora: "18:01" }, { hora: "18:00" }, {}]);
  });
});

describe("quantos dias antes", () => {
  it("do maior para o menor, sem repetir, de 0 a 730; os de início não se guardam", () => {
    assert.deepEqual(daysBefore("documentos", [0, 15, 60, 15]), [60, 15, 0]);
    assert.deepEqual(daysBefore("vacinas", [MAX_BEFORE, MAX_BEFORE + 1, -1, 2.5, "3"]), [730]);
    assert.deepEqual([daysBefore("documentos", [0, 30, 90]), daysBefore("vacinas", [7]), daysBefore("vacinas", []), daysBefore("vacinas", "7")], [null, null, null, null]);
    assert.deepEqual([chosenDays("documentos", [5]), chosenDays("documentos", null), chosenDays("vacinas", [])], [[5], [90, 30, 0], [7]]);
  });
  it("a opção: ligada sem avisar, avisar sem ligar, e a desligada, que não fica", () => {
    assert.deepEqual(cleanNotice("vacinas", { on: 1, hora: "08:00", antes: [3, 1] }), { on: true, avisar: false, hora: "08:00", antes: [3, 1] });
    assert.deepEqual(cleanNotice("vacinas", { avisar: true, hora: "10:00", antes: [7] }), { on: false, avisar: true });
    assert.deepEqual([cleanNotice("vacinas", { hora: "08:00", antes: [3] }), cleanNotice("vacinas", "sim"), cleanNotice("vacinas", null)], [null, null, null]);
  });
});

describe("o Adiar do remédio", () => {
  it("de 1 minuto a 12 horas; fora disso, 15 minutos", () => {
    assert.deepEqual([1, 720, 0, 721, 7.5, "30", null].map(snoozeOf), [1, 720, 15, 15, 15, 15, 15]);
  });
  it("em palavras", () => {
    assert.deepEqual([1, 45, 60, 61, 120, 720].map(snoozeSaid), ["1 min", "45 min", "1 hora", "61 min", "2 horas", "12 horas"]);
  });
});

describe("as partes do dia", () => {
  it("guarda as três quando uma muda; as de início e as fora de ordem, não", () => {
    assert.deepEqual(cleanDayParts({ noite: "19:30" }), { manha: "05:00", tarde: "12:00", noite: "19:30" });
    assert.deepEqual(cleanDayParts({ manha: "06:00", tarde: "25:00" }), { manha: "06:00", tarde: "12:00", noite: "18:00" });
    for (const same of [null, {}, "x", { manha: "05:00", tarde: "12:00", noite: "18:00" }]) assert.equal(cleanDayParts(same), null);
    for (const wrong of [{ manha: "12:00" }, { manha: "13:00" }, { tarde: "18:00" }, { noite: "11:00" }]) assert.equal(cleanDayParts(wrong), null, JSON.stringify(wrong));
  });
});

describe("as horas em que a casa dorme, no minuto", () => {
  const sleeps = (hours, times) => times.map((t) => isQuiet(hours, at(t)));
  it("de uma noite para a outra, e de dia", () => {
    assert.deepEqual(sleeps({ de: "22:30", ate: "06:15" }, ["22:29", "22:30", "23:59", "00:00", "06:14", "06:15"]), [false, true, true, true, true, false]);
    assert.deepEqual(sleeps({ de: "13:05", ate: "14:50" }, ["13:04", "13:05", "14:49", "14:50"]), [false, true, true, false]);
  });
  it("mudar só o começo ou só o fim já vale; com um dos dois vazio, não", () => {
    for (const one of [{ de: "22:00", ate: "08:00" }, { de: "23:00", ate: "07:00" }]) assert.deepEqual(cleanQuiet(one), one);
    for (const half of [{ de: "", ate: "07:00" }, { de: "22:00", ate: "" }, { de: "22:00" }]) assert.deepEqual([cleanQuiet(half), quietOf(half, null)], [null, { de: "22:00", ate: "07:00" }], JSON.stringify(half));
  });
});
