// Os ramos dos módulos pequenos: o dono do calendário (calendar-owners.js), as etiquetas do lugar (place-tags.js) e os arquivos que o CorrerIA manda
// (ai-attachments.js). A cobertura mínima é 95% dos caminhos.
import "./_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { nothing } from "../frontend/vendor/lit-all.min.js";
import { calLabel, onCal, calOptions } from "../frontend/src/screens/family/calendar-owners.js";
import { isAllRooms, roomsShown, placeTags, ALL_ROOMS, MANY_ROOMS, MANY_EQUIPS } from "../frontend/src/components/place-tags.js";
import { correriaFiles, inArchive } from "../rootfs/app/shared/ai-attachments.js";

const flat = (v) => {
  if (v === nothing || v == null || v === false) return "";
  if (Array.isArray(v)) return v.map(flat).join("");
  if (typeof v === "object" && v.strings) return v.strings.map((s, i) => s + (i < v.values.length ? flat(v.values[i]) : "")).join("");
  return String(v);
};

describe("calendar-owners.js: the name of the person in place of the calendar", () => {
  const home = { id: "calendar.casa", name: "Casa da família" };
  const ana = { id: "calendar.ana", name: "Agenda Ana" };
  const app = { _calOwners: () => new Map([["calendar.ana", "Ana"]]), _cal: (id) => [home, ana].find((c) => c.id === id) || null };
  it("calLabel: the person, the calendar, the id, nothing", () => {
    assert.equal(calLabel(app, ana), "Ana");
    assert.equal(calLabel(app, home), "Casa da família");
    assert.equal(calLabel(app, "calendar.ana"), "Ana");
    assert.equal(calLabel(app, "calendar.sumiu"), "calendar.sumiu");
    assert.equal(calLabel(null, "calendar.casa"), "calendar.casa", "without the app, the id");
    assert.equal(calLabel(null, home), "Casa da família", "without the app, nobody is the owner");
    assert.equal(calLabel(app, null), "");
  });
  it("emCal: «para Ana», «em …», another prep, no calendar", () => {
    assert.equal(onCal(app, ana), "para Ana");
    assert.equal(onCal(app, home, 4), "em Cas…");
    assert.equal(onCal(app, home, 30, "de"), "de Casa da família");
    assert.equal(onCal({}, null), "em ");
  });
  it("calOpcoes: the people first", () => {
    assert.deepEqual(calOptions(app, [home, ana]), { pessoas: true, lista: [{ c: ana, label: "Ana" }, { c: home, label: "Casa da família" }] });
    assert.deepEqual(calOptions(undefined, [home]), { pessoas: false, lista: [{ c: home, label: "Casa da família" }] });
  });
});

describe("place-tags.js: the rooms and the equipments under the line", () => {
  const home = ["Sala", "Cozinha", "Quarto"];
  it("isAllRooms and roomsShown", () => {
    assert.equal(isAllRooms(["Sala", "Cozinha", "Quarto", ""], home), true);
    assert.equal(isAllRooms(["Sala"], home), false);
    assert.equal(isAllRooms(["Sala"], ["Sala"]), false, "one room is not all the house");
    assert.equal(isAllRooms(null, null), false);
    assert.equal(isAllRooms(), false);
    assert.deepEqual(roomsShown(home, home), [ALL_ROOMS]);
    assert.deepEqual(roomsShown(["Sala", ""], home), ["Sala"]);
    assert.deepEqual(roomsShown(null, home), []);
    assert.deepEqual(roomsShown(), []);
  });
  it("placeTags: nothing, one room, many, all, the equipments", () => {
    assert.equal(placeTags(), nothing);
    assert.equal(placeTags(null, null, null), nothing);
    assert.match(flat(placeTags(["Sala"])), /Sala/);
    assert.match(flat(placeTags(["Sala", "Cozinha"], [], home)), new RegExp(MANY_ROOMS));
    assert.match(flat(placeTags(home, [], home)), new RegExp(ALL_ROOMS));
    const one = flat(placeTags(["Sala"], ["Ar-condicionado"], home));
    assert.ok(one.includes("Sala") && one.includes("Ar-condicionado"));
    assert.match(flat(placeTags([], ["Geladeira"])), /Geladeira/);
    assert.match(flat(placeTags(["Sala"], ["Geladeira", "Fogão"])), new RegExp(MANY_EQUIPS));
  });
});

describe("ai-attachments.js: the files the CorrerIA sends to the ler_arquivo", () => {
  const photo = (kind = "image/jpeg", b64 = "data:image/jpeg;base64,/9j/ AA\nAA") => ({ tipo: kind, nome: "a.jpg", b64 });
  it("all of the message, or just the anexo; the types the AI does not read and the empty ones left out", () => {
    assert.deepEqual(correriaFiles(photo(), null), { files: [{ mime: "image/jpeg", data: "/9j/AAAA" }], total: 1 });
    assert.deepEqual(correriaFiles(photo(), []).total, 1, "an empty list: the anexo");
    const r = correriaFiles(null, [photo("IMAGE/PNG", "iVBO"), photo("image/heic"), { tipo: "image/jpeg", b64: 5 }, null, "x", photo("application/pdf", "JVBERi0=")]);
    assert.deepEqual(r, { files: [{ mime: "image/png", data: "iVBO" }, { mime: "application/pdf", data: "JVBERi0=" }], total: 3 });
    assert.deepEqual(correriaFiles({ b64: "/9j/" }, null), { files: [], total: 1 }, "without the type");
    assert.deepEqual(correriaFiles(null, null), { files: [], total: 0 });
    assert.equal(correriaFiles(null, Array.from({ length: 9 }, () => photo())).files.length, 9);
  });
  it("inArchive", () => {
    assert.equal(inArchive(1), "No arquivo");
    assert.equal(inArchive(0), "No arquivo");
    assert.equal(inArchive(3), "Nos 3 arquivos");
  });
});
