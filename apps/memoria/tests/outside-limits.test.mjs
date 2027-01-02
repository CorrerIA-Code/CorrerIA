// Os limites do que entra e do que sai: o que o MemorIA entrega ao CronologIA e ao InventarIA, o que está para vencer e as receitas que usam aquilo, os
// arquivos de texto trazidos, as fotos que a IA ainda não leu e a conversa gravada que ela resumiu. Tudo inventado, e hoje é sábado, 26/12/2026.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { clockOf, cutMarked, homeBlocks, itemAnnotations } from "../rootfs/app/integrations/shared-now.js";
import { expiringIn, freeDay, isThisOne, useBefore } from "../rootfs/app/integrations/expiring.js";
import { buildSchedule } from "../rootfs/app/services/schedule.js";
import { readText, textOf } from "../rootfs/app/services/text-files.js";
import { PhotoReader } from "../rootfs/app/ai/look-at-photos.js";
import { readSaved } from "../rootfs/app/ai/ai.js";
import { photoMark } from "../rootfs/app/helpers/links.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";

const TODAY = new Date(2026, 11, 26, 10);

describe("o que vai ao CronologIA", () => {
  it("um dia que não existe não vale: fica o relógio do servidor", () => {
    assert.deepEqual(clockOf("08:30", "2026-12-26"), new Date(2026, 11, 26, 8, 30));
    for (const bad of ["2026-13-05", "2026-02-31", "2026-12-00"]) assert.equal(clockOf("08:30", bad, TODAY), TODAY, bad);
  });

  it("um texto que cabe na conta vai inteiro; o que passa para na última linha que cabe com as reticências", () => {
    assert.equal(cutMarked("abc\nde", 6), "abc\nde");
    assert.equal(cutMarked("abc\nde\nf", 6), "abc…");
    assert.equal(cutMarked("abc\nde\nf", 7), "abc\nde…");
  });

  it("depois de dois milhões de letras, cada bloco leva até 1500", () => {
    const letters = { b1: 2_000_000, b2: 1500, b3: 1501 };
    const data = {
      blocks: Object.keys(letters).map((id, order) => ({ id, name: id, order })),
      pages: Object.entries(letters).map(([block, n]) => ({ id: `f${block}`, block, created: 1, text: "a".repeat(n) })),
    };
    assert.deepEqual(homeBlocks(data).map((b) => [b.texto.length, b.texto.at(-1)]), [[2_000_000, "a"], [1500, "a"], [1500, "…"]]);
  });

  it("o texto cortado só leva as marcas quando sobrou uma parte em negrito", () => {
    const first = { id: "p1", block: "b1", created: 1, text: "a".repeat(2_000_000) };
    const marked = (text) => homeBlocks({ blocks: [{ id: "b1", name: "A", order: 0 }, { id: "b2", name: "B", order: 1 }], pages: [first, { id: "p2", block: "b2", created: 1, text }] })[1].texto_formatado;
    const long = "b".repeat(1499);
    assert.equal(marked(`Oi\n**sim**\n${long}`), "Oi\n**sim**…");
    assert.equal(marked(`Oi\nsim\n${long}\n**não**`), undefined);
  });

  it("no mesmo minuto, os trechos vêm na ordem dos blocos", () => {
    const blocks = [["b1", 2], ["b2", 1], ["b3", 3]].map(([id, order]) => ({ id, name: id, order, times: ["08:00"] }));
    assert.deepEqual(buildSchedule({ blocks, pages: [] }).map((e) => e.block), ["b2", "b1", "b3"]);
  });
});

describe("o que vai ao InventarIA", () => {
  const at = (day) => new Date(2026, 10, day, 12).getTime();
  const note = (blockDay, pageDay, text = "Lavadora\nLimpar o filtro") =>
    itemAnnotations({ blocks: [{ id: "b1", name: "Lavadora", equips: ["lav-001"], updated: blockDay && at(blockDay) }], pages: [{ id: "p1", block: "b1", text, updated: pageDay && at(pageDay) }] }, "lav-001")[0];

  it("a data da anotação é a da última mudança, no bloco ou na folha", () => {
    for (const [block, page, last] of [[3, 5, 5], [5, 3, 5], [0, 4, 4], [4, 0, 4]]) assert.equal(note(block, page).atualizada, new Date(at(last)).toISOString(), `${block} e ${page}`);
  });

  it("o trecho vai inteiro até 140 letras", () => {
    const excerpt = (n) => note(1, 1, `Lavadora\n${"a".repeat(n)}`).trecho;
    assert.deepEqual([excerpt(140), excerpt(141)], ["a".repeat(140), `${"a".repeat(139)}…`]);
  });

  it("o endereço que o MemorIA publica é o que a instalação diz", async () => {
    process.env.MEMORIA_URL_INTERNA = "http://memoria.exemplo:8099/";
    try {
      const { Integration } = await import("../rootfs/app/integrations/shared-now.js");
      const shareDir = tmpDir();
      new Integration({ dataDir: tmpDir(), shareDir, port: 1, version: "1", log: fakeLog() }).publish();
      assert.equal(JSON.parse(fs.readFileSync(path.join(shareDir, "integracao.json"), "utf8")).url, "http://memoria.exemplo:8099");
    } finally {
      delete process.env.MEMORIA_URL_INTERNA;
    }
  });
});

describe("o que está para vencer", () => {
  it("o ingrediente no fim do nome não faz o produto", () => {
    for (const [i, p] of [["Chocolate", "Biscoito chocolate"], ["Leite", "Bebida leite Aurora"]]) assert.equal(isThisOne(i, p), false, `${i} × ${p}`);
  });

  it("a lista vai de hoje a 365 dias, e no mesmo dia pela ordem do alfabeto", () => {
    const item = (nome, validade) => ({ nome, validade });
    const list = [item("Ontem", "2026-12-25"), item("Queijo", "2026-12-26"), item("Atum", "2026-12-26"), item("Mel", "2027-12-26"), item("Sal", "2027-12-27")];
    for (const items of [list, [...list].reverse()]) assert.deepEqual(expiringIn(items, TODAY).map((x) => x.nome), ["Atum", "Queijo", "Mel"]);
  });

  const recipe = (id, text) => ({ id, block: "b2", created: 1, text });
  const house = (menu = {}) => ({ app: {}, blocks: [{ id: "b1", name: "Casa" }, { id: "b2", name: "Receitas", cardapio: true, vence: 30, menu }], pages: [recipe("p1", "Vitamina\n☐ 1 xícara de leite"), recipe("p2", "☐\n☐ 1 xícara de leite")] });
  const uses = (vence, data = house()) => useBefore(data, "b2", data.pages, [{ nome: "Leite Aurora", tambem: [], vence }], TODAY).map((r) => [r.nome, r.vence]);

  it("o prazo é o do bloco das receitas, com o primeiro e o último dia", () => {
    for (const day of ["2026-12-26", "2027-01-25"]) assert.deepEqual(uses(day), [["Vitamina", day]], day); // 26/12 mais 30 dias
    for (const day of ["2026-12-25", "2027-01-26"]) assert.deepEqual(uses(day), [], day);
  });

  it("o dia livre pode ser o próprio dia em que vence", () => {
    const data = house({ "2026-12-26": { txt: "Pizza" }, "2026-12-27": { txt: "Sopa" } });
    assert.equal(freeDay(data, data.blocks[1], "2026-12-28", TODAY).dia, "2026-12-28");
    assert.equal(freeDay(data, data.blocks[1], "2026-12-27", TODAY), null);
  });
});

describe("os arquivos de texto trazidos", () => {
  it("um texto antigo que tem só um dos dois sinais do UTF-16 é lido letra por letra", () => {
    for (const [bytes, text] of [[[0xff, 0x61], "ÿa"], [[0x61, 0xfe], "aþ"], [[0xfe, 0x61], "þa"], [[0x61, 0xff], "aÿ"]]) assert.equal(textOf(Uint8Array.from(bytes)), text);
    assert.equal(textOf(Uint8Array.from([0xff, 0xfe, 0x61, 0])), "a");
    assert.equal(textOf(Uint8Array.from([0xfe, 0xff, 0, 0x61])), "a");
  });

  it("o dia, a hora e os horários da folha voltam como eram", () => {
    const b = readText("x.md", "# Casa\n\nArquivado em 05/03/2026\nAbre sozinho: 20:00, 07:30\n\n## Folha 1 · 09/02/2026 08:15 · às 18:00, 06:45\n\nRegar\n");
    assert.deepEqual([b.arquivado, b.horarios], [new Date(2026, 2, 5).getTime(), ["07:30", "20:00"]]);
    assert.deepEqual(b.folhas, [{ texto: "Regar", criada: new Date(2026, 1, 9, 8, 15).getTime(), horarios: ["06:45", "18:00"] }]);
  });
});

describe("o que a IA lê", () => {
  it("faltam as fotos postas desde que a chave foi ligada, as gravadas com a folha e as de antes até o dia pedido", () => {
    const ids = ["aaaaaa1h", "aaaaaa2h", "aaaaaa3h", "aaaaaa4h", "aaaaaa5h", "aaaaaa6h"];
    const arrived = { [ids[0]]: 100, [ids[1]]: 101, [ids[2]]: 499, [ids[3]]: 500, [ids[4]]: 2000, [ids[5]]: 2001 };
    const pages = [{ id: "p1", updated: 1000, text: ids.map(photoMark).join("\n") }];
    const reader = new PhotoReader({ store: { data: { pages } }, fotos: { quando: (id) => arrived[id] }, chave: () => ({ desde: 500, ate: 100 }), log: fakeLog() });
    assert.deepEqual(reader.faltam(), [ids[0], ids[3], ids[4]]);
  });

  it("as vozes e o que fazer valem em lista ou em linhas, e uma voz sem número ou sem nome fica de fora", () => {
    const read = (more) => readSaved({ titulo: "Consulta", resumo: "Tudo bem", ...more });
    assert.deepEqual(read({ fazer: "Comprar o remédio|2026-12-28|09:00\nLigar para o Beto" }).fazer, [{ texto: "Comprar o remédio", data: "2026-12-28", hora: "09:00" }, { texto: "Ligar para o Beto", data: "", hora: "" }]);
    assert.deepEqual(read({ fazer: [5, "Ligar para o Beto", null] }).fazer.map((x) => x.texto), ["Ligar para o Beto"]);
    assert.deepEqual(read({ vozes: ["1|0|Médica", "1|voz|Ana", "parte|2|Ana", "1|3", "2|1|Beto"] }).nomes, { "1|0": "Médica", "2|1": "Beto" });
  });
});
