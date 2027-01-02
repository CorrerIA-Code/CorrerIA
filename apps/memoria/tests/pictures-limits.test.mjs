// Os limites das imagens que o MemorIA guarda: o cabeçalho de uma foto JPEG, a forma dela, o dia em que uma foto sem folha sai, e os desenhos dos emojis do
// relatório. As fotos e os desenhos são de mentira, e o relógio das fotos é o do teste.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Photos, MAX_PHOTO, jpegSize } from "../rootfs/app/data/photos.js";
import { Emojis, fileOf, oneEmoji } from "../rootfs/app/reports/emojis.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

const two = (n) => [n >> 8, n & 255];
/** Um JPEG de mentira, só o começo: um pedaço com o que encher e o cabeçalho com o tamanho, que acaba no número de cores. */
const jpeg = (w, h, { fill = 20, tail = 20, start = [0xff, 0xd8] } = {}) =>
  Buffer.from([...start, 0xff, 0xe0, ...two(fill + 2), ...Array(fill).fill(1), 0xff, 0xc0, 0, 17, 8, ...two(h), ...two(w), 3, ...Array(tail).fill(0)]);

test("o tamanho de uma foto sai do cabeçalho, mesmo quando ele é o fim do que chegou", () => {
  assert.deepEqual(jpegSize(jpeg(640, 480)), { w: 640, h: 480, cores: 3 });
  assert.deepEqual(jpegSize(jpeg(640, 480, { tail: 0 })), { w: 640, h: 480, cores: 3 });
});

test("o que é curto demais ou não começa como um JPEG não é foto", () => {
  assert.equal(jpeg(640, 480, { fill: 1, tail: 6 }).length, 23);
  assert.equal(jpegSize(jpeg(640, 480, { fill: 1, tail: 6 })), null);
  assert.deepEqual(jpegSize(jpeg(640, 480, { fill: 1, tail: 7 })), { w: 640, h: 480, cores: 3 });
  for (const start of [[0xff, 0], [0, 0xd8]]) assert.equal(jpegSize(jpeg(640, 480, { start })), null);
});

test("uma foto vai até 6 MB", () => assert.equal(MAX_PHOTO, 6291456));

test("uma foto até 12% mais larga ou mais alta ainda é quadrada", () => {
  const photos = new Photos(tmpDir(), fakeLog());
  const shape = (w, h) => photos.guardar(jpeg(w, h)).slice(-1);
  assert.deepEqual([shape(140, 125), shape(141, 125), shape(125, 140), shape(125, 141)], ["q", "h", "q", "v"]);
});

test("uma foto sem folha sai quando completa um dia", () => {
  const dir = tmpDir();
  const arrived = new Date(2026, 11, 26, 12).getTime();
  let now = arrived + 86399999;
  const photos = new Photos(dir, fakeLog(), { agora: () => now });
  const id = photos.guardar(jpeg(640, 480));
  fs.utimesSync(photos.caminho(id), arrived / 1000, arrived / 1000);
  photos.limpa(() => []);
  assert.ok(photos.ler(id));
  now++;
  photos.limpa(() => []);
  assert.equal(photos.ler(id), null);
});

const BYTES = 48 * 48 * 4;
/** O desenho de um emoji: só o último ponto aparece, com esta força. */
const drawing = (strength = 255) => {
  const d = Buffer.alloc(BYTES);
  d[BYTES - 1] = strength;
  return d.toString("base64");
};

test("um emoji composto vale até 40 letras", () => {
  const family = (first) => first + "\u200D👩".repeat(13);
  assert.deepEqual([family("☺").length, family("👩").length], [40, 41]);
  assert.deepEqual([oneEmoji(family("☺")), oneEmoji(family("👩"))], [true, false]);
});

test("um desenho quase transparente não é guardado", () => {
  const emojis = new Emojis(tmpDir());
  assert.equal(emojis.save({ "☕": drawing(8) }), 0);
  assert.equal(emojis.save({ "☕": drawing(9) }), 1);
});

test("um desenho é lido até o dobro do tamanho dele", () => {
  const emojis = new Emojis(tmpDir());
  assert.equal(emojis.save({ "☕": drawing().padEnd(BYTES * 2 + 1, " ") }), 0);
  assert.equal(emojis.save({ "☕": drawing().padEnd(BYTES * 2, " ") }), 1);
});

test("a pasta guarda até 800 desenhos", () => {
  const data = tmpDir();
  const emojis = new Emojis(data);
  fs.mkdirSync(path.join(data, "emojis"));
  for (let i = 0; i < 799; i++) fs.writeFileSync(path.join(data, "emojis", `${i}.rgba`), "");
  assert.equal(emojis.save({ "☕": drawing(), "🍰": drawing() }), 1);
  assert.deepEqual([fs.existsSync(path.join(data, "emojis", fileOf("☕"))), emojis.missing(["☕", "🍰"])], [true, ["🍰"]]);
});
