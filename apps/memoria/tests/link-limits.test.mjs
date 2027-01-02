// Os links da folha, o ano da casa e os prazos que cada casa escolhe, nos cantos (helpers/links.js, services/year.js, services/block-days.js). Uma casa
// inventada (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { normalizeUrl, parseLinks, shortUrl } from "../rootfs/app/helpers/links.js";
import { homeYear } from "../rootfs/app/services/year.js";
import { itemKey } from "../rootfs/app/services/chart-data.js";
import { DUE_DAYS, IDLE_DAYS, dueOf, dueOk, hoursOk, idleOf, idleOk } from "../rootfs/app/services/block-days.js";

const urls = (text) => parseLinks(text).filter((p) => p.type === "link").map((p) => p.url);

describe("os links", () => {
  it("o colchete e o parêntese que são do endereço ficam nele; os da frase em volta, não", () => {
    assert.deepEqual(urls("https://exemplo.com.br/lista[1]"), ["https://exemplo.com.br/lista[1]"]);
    assert.deepEqual(urls("[veja https://exemplo.com.br/lista]"), ["https://exemplo.com.br/lista"]);
    assert.deepEqual(urls("https://exemplo.com.br/a]b"), ["https://exemplo.com.br/a]b"]);
    assert.deepEqual(urls("(https://exemplo.com.br/bolo_(doce))"), ["https://exemplo.com.br/bolo_(doce)"]);
  });

  it("um [nome](endereço) sem nome nenhum ainda é um link, só com o endereço", () => {
    assert.deepEqual(urls("[ ](https://exemplo.com.br/bolo)"), ["https://exemplo.com.br/bolo"]);
  });

  it("o nome de até 40 letras e o endereço de até 36 aparecem inteiros; um a mais, com reticências", () => {
    const label = (name) => parseLinks(`[${name}](https://exemplo.com.br)`)[0].label;
    assert.deepEqual([label("n".repeat(40)), label("n".repeat(41))], ["n".repeat(40), `${"n".repeat(39)}…`]);
    const short = (n, rest = "") => shortUrl(`https://exemplo.com.br/${"a".repeat(n)}${rest}`); // «exemplo.com.br/» tem 15
    assert.deepEqual([short(21), short(21, "?x=1"), short(20, "?x=1"), short(22)], [`exemplo.com.br/${"a".repeat(21)}`, `exemplo.com.br/${"a".repeat(21)}`, `exemplo.com.br/${"a".repeat(20)}…`, `exemplo.com.br/${"a".repeat(20)}…`]);
  });

  it("o que tem espaço no meio não é um endereço", () => {
    for (const no of ["", "  ", "exemplo.com.br/bolo de fubá", "bolo de fubá"]) assert.equal(normalizeUrl(no), null, no);
    assert.equal(normalizeUrl(" exemplo.com.br/bolo "), "https://exemplo.com.br/bolo");
  });
});

describe("o ano da casa", () => {
  const at = (y, m, d) => new Date(y, m - 1, d, 10).getTime();
  const page = (id, block, when, text = "") => ({ id, block, text, created: when, updated: when });
  const year = (data, hist = null, now = at(2026, 12, 20)) => homeYear(data, hist, { ano: 2026, now });
  const blocks = [{ id: "b1", name: "Mercado" }, { id: "b2", name: "Viagem" }, { id: "b3", name: "Festa" }];

  it("o bloco que mais cresceu é o que ganhou mais folhas; com um bloco só, não há o que comparar", () => {
    const pages = [page("p1", "b1", at(2026, 2, 1)), page("p2", "b2", at(2026, 3, 1)), page("p3", "b2", at(2026, 3, 2)), page("p4", "b2", at(2026, 3, 3)), page("p5", "b3", at(2026, 4, 1)), page("p6", "b3", at(2026, 4, 2))];
    assert.deepEqual(year({ blocks, pages }).mais, ["O bloco que mais cresceu foi Viagem, com 3 folhas."]);
    assert.deepEqual(year({ blocks, pages: pages.slice(0, 4) }).mais, ["O bloco que mais cresceu foi Viagem, com 3 folhas."], "com dois blocos");
    assert.deepEqual(year({ blocks, pages: pages.slice(0, 1) }).mais, []);
  });

  it("os itens marcados são só os do ano pedido", () => {
    const pages = [page("p1", "b1", at(2025, 2, 1), "☑ Café\n☑ Leite\n☑ Pão\n☐ Sal")];
    const checks = { [itemKey("p1", "Café")]: ["2026-01-02", "2026-01-03"], [itemKey("p1", "Leite")]: ["2026-01-02", "2026-02-03"], [itemKey("p1", "Pão")]: ["2025-01-02", "2025-12-31"] };
    assert.deepEqual(year({ blocks, pages }, { checks }).mais, ["2 itens marcados nas listas."]);
  });
});

it("os prazos da casa: um número inteiro, do menor ao maior; fora disso, vale o de início", () => {
  const ok = (fn, list) => list.filter(fn);
  assert.deepEqual(ok(idleOk, [1, 2, 2.5, 3650, 3651, "30", null]), [2, 3650]);
  assert.deepEqual(ok(dueOk, [0, 1, 1.5, 365, 366, "14", null]), [1, 365]);
  assert.deepEqual(ok(hoursOk, [0, 1, 1.5, 24, 25, "2", null]), [1, 24]);
  assert.deepEqual([idleOf({ parado: 2 }), idleOf({ parado: 1 }), idleOf({ parado: "60" }), idleOf(null)], [2, IDLE_DAYS, IDLE_DAYS, IDLE_DAYS]);
  assert.deepEqual([dueOf({ vence: 365 }), dueOf({ vence: 366 }), dueOf({}), dueOf(null)], [365, DUE_DAYS, DUE_DAYS, DUE_DAYS]);
});
