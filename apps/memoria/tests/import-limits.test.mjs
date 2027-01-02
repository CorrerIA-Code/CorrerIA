// O que entra e o que sai dos dados (data/data.js, data/photos.js, services/text-files.js), nos cantos: o .zip estragado, o arquivo que não é um backup,
// a ordem dos blocos no CSV, a foto cortada e o texto de outro alfabeto. Uma casa inventada (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { backupZip, parseImport, toCSV } from "../rootfs/app/data/data.js";
import { jpegSize } from "../rootfs/app/data/photos.js";
import { textOf } from "../rootfs/app/services/text-files.js";
import { makeZip, readZip } from "../rootfs/app/shared/zip.js";
import { bytes, tmpDir } from "./_helpers.mjs";

/** O código e a mensagem do que fn joga. */
const failure = (fn) => {
  try {
    fn();
  } catch (err) {
    return [err.code, err.message];
  }
  return null;
};
/** Um JPEG só com o cabeçalho, cortado logo depois do número de cores. */
const jpeg = (w, h, start = [0xff, 0xd8]) => Buffer.from([...start, 0xff, 0xe0, 0, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 0xff, 0xc0, 0, 17, 8, h >> 8, h & 255, w >> 8, w & 255, 3]);

describe("importar", () => {
  const photo = { name: "fotos/ab12cd3h.jpg", data: jpeg(40, 30) };

  it("um .zip estragado diz o que houve e é recusado como arquivo, não como uma falha do app", () => {
    const zip = makeZip([{ name: "memoria.json", data: JSON.stringify({ blocks: [], pages: [] }) }]);
    const [code, message] = failure(() => parseImport(zip.subarray(0, zip.length - 30), "backup.zip"));
    assert.equal(code, "invalid_format");
    assert.match(message, /\S/);
  });

  it("o que não é culpa do arquivo continua com o nome do erro: o arquivo que sumiu do disco, o pedido sem arquivo", () => {
    assert.equal(failure(() => parseImport(path.join(tmpDir("memoria-nada-"), "sumiu.zip"), "sumiu.zip"))[0], "ENOENT");
    assert.equal(failure(() => parseImport(undefined, "x.json"))[0] === "invalid_format", false);
  });

  it("um .zip com fotos e um memoria.json que não é de uma casa passa o que leu, para o app recusar com o recado certo", () => {
    for (const json of [null, 5, "texto"]) assert.equal(parseImport(makeZip([{ name: "memoria.json", data: JSON.stringify(json) }, photo]), "x.zip"), json);
    const raw = parseImport(makeZip([{ name: "memoria.json", data: '{"blocks":[],"pages":[]}' }, photo]), "x.zip");
    assert.deepEqual([raw, raw.fotos_do_zip.map((f) => f.id)], [{ blocks: [], pages: [] }, ["ab12cd3h"]]);
  });
});

describe("exportar", () => {
  it("os blocos saem na ordem da casa, no CSV e na pasta de textos; na mesma ordem, o mais antigo primeiro", async () => {
    const block = (id, name, order, created) => ({ id, name, order, created, periods: [], times: [] });
    const blocks = [block("c", "Viagem", 2, 1), block("a", "Mercado", 0, 9), block("d", "Ideias", 1, 8), block("b", "Festa", 1, 3)];
    const data = { periods: {}, categories: [], blocks, pages: blocks.map((b) => ({ id: `p${b.id}`, block: b.id, text: `folha de ${b.name}`, times: [], created: 1000, updated: 1000 })) };
    const want = ["Mercado", "Festa", "Ideias", "Viagem"];
    assert.deepEqual(toCSV(data).toString("utf8").split("\r\n").slice(1, 5).map((l) => l.split(";")[0].replace(/"/g, "")), want);
    const files = readZip(await bytes(backupZip(data, "1.0.0"))).map((f) => f.name).filter((n) => n.startsWith("blocos/"));
    assert.deepEqual(files, want.map((n) => `blocos/${n}.md`));
  });
});

describe("a foto", () => {
  it("o tamanho se lê até no último byte do cabeçalho; sem ele, não é uma foto", () => {
    const whole = jpeg(1600, 1200);
    assert.deepEqual(jpegSize(whole), { w: 1600, h: 1200, cores: 3 });
    assert.equal(jpegSize(whole.subarray(0, whole.length - 1)), null);
  });

  it("os dois primeiros bytes têm de ser os de um JPEG", () => {
    for (const start of [[0x00, 0xd8], [0xff, 0x00], [0x00, 0x00]]) assert.equal(jpegSize(jpeg(1600, 1200, start)), null, String(start));
  });
});

describe("o texto de um arquivo", () => {
  it("só os dois bytes juntos dizem que é UTF-16; um deles sozinho é uma letra do Windows", () => {
    for (const [first, second, text] of [[0xff, 0x61, "ÿab"], [0x61, 0xfe, "aþb"], [0xfe, 0x61, "þab"], [0x61, 0xff, "aÿb"]]) assert.equal(textOf(Buffer.from([first, second, 0x62])), text);
    assert.equal(textOf(Buffer.from([0xff, 0xfe, 0x61, 0x00])), "a");
    assert.equal(textOf(Buffer.from([0xfe, 0xff, 0x00, 0x61])), "a");
  });
});
