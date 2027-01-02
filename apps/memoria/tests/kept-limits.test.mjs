// Os Apagados e as Versões desta folha (data/kept.js) nos cantos: o último dia do prazo, a folha apagada duas vezes (sozinha e com o bloco) e um
// registro do banco que não presta. Uma casa inventada (Ana e Beto), com o relógio na mão.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { DELETED_ONES, SHEETS, STOP_POINT, Stored } from "../rootfs/app/data/kept.js";
import { fakeLog } from "./_helpers.mjs";

const DAY = 86400000;
const T0 = new Date(2026, 11, 20, 10, 0).getTime();
const block = { id: "viagem00001", name: "Viagem" };
const sheet = (id, text, extra = {}) => ({ id, block: block.id, text, times: [], created: T0 - 5 * DAY, updated: T0 - 5 * DAY, ...extra });
const house = (pages = [], blocks = [block]) => ({ blocks, pages });

/** Os guardados sobre um banco de mentira, com o que já estava nele; time.now é o relógio. */
function opens(inBank = {}, options = {}) {
  const wrote = {};
  const time = { now: T0 };
  const bank = { aoRefazer: [], lerSe: (doc) => structuredClone(inBank[doc] || {}), gravar: (doc, d) => void (wrote[doc] = structuredClone(d)) };
  return { stored: new Stored(bank, fakeLog(), { agora: () => time.now, options: () => options }), time, wrote };
}
const names = (stored, data) => stored.lista(data).map((x) => `${x.tipo} ${x.nome}`);

describe("os Apagados", () => {
  it("o apagado fica os 30 dias inteiros, e sai quando eles se completam; com o prazo da casa, o dela", () => {
    for (const [days, options] of [[30, {}], [7, { apagados_dias: 7 }]]) {
      const { stored, time } = opens({}, options);
      stored.didDelete("folha", block, [sheet("mala0000001", "Mala")]);
      time.now = T0 + days * DAY - 1;
      assert.deepEqual(names(stored, house()), ["folha Mala"], `${days} dias, menos um instante`);
      time.now = T0 + days * DAY;
      assert.deepEqual(names(stored, house()), [], `${days} dias`);
    }
  });

  it("o bloco voltou sem as folhas, e uma delas também foi apagada sozinha: cada folha aparece uma vez só", () => {
    const { stored, time } = opens();
    const [suitcase, tickets] = [sheet("mala0000001", "Mala"), sheet("passagem001", "Passagens")];
    stored.didDelete("bloco", block, [suitcase, tickets]);
    time.now += 1000;
    stored.didDelete("folha", block, [suitcase]);
    assert.deepEqual(names(stored, house()), ["folha Mala", "folha Passagens"]);
  });

  it("a folha que volta traz as marcas dela, e a que não tinha nenhuma volta sem marca", () => {
    const { stored } = opens();
    const marks = { mala0000001: { at: "2026-12-20T09:00", lines: ["Meias"] } };
    stored.didDelete("bloco", block, [sheet("mala0000001", "☐ Meias"), sheet("passagem001", "Passagens")], marks);
    assert.deepEqual(stored.acha("mala0000001", house()).marcas, marks);
    assert.deepEqual(stored.acha("passagem001", house()).marcas, {});
  });
});

describe("as Versões desta folha", () => {
  it("parada há uma hora certa, a folha já ganha a versão; um instante antes, ainda não", () => {
    const { stored } = opens();
    const page = sheet("mala0000001", "Meias", { updated: T0 - STOP_POINT + 1 });
    stored.willChange(page);
    assert.deepEqual(stored.versoes({ ...page, text: "Meias e botas" }), []);
    page.updated = T0 - STOP_POINT;
    stored.willChange(page);
    assert.deepEqual(stored.versoes({ ...page, text: "Meias e botas" }), [{ em: T0 - STOP_POINT, text: "Meias" }]);
  });
});

describe("o que está no banco e não presta", () => {
  it("o apagado sem hora, sem id ou sem texto não aparece nem atrapalha os outros", () => {
    const item = (x) => ({ tipo: "folha", em: T0 - DAY, bloco: block, folhas: [sheet("mala0000001", "Mala")], marcas: {}, ...x });
    const bad = [item({ em: "ontem", folhas: [sheet("ruim0000001", "Sem hora")] }), item({ em: 0, folhas: [sheet("ruim0000002", "Hora zero")] }), item({ folhas: [{ text: "Sem id" }] }), item({ folhas: [{ id: "ruim0000003" }] }), item({ folhas: [null] })];
    const { stored } = opens({ [DELETED_ONES]: { itens: [...bad, item({})] } });
    assert.deepEqual(stored.itens.map((x) => x.folhas[0].text), ["Mala"]);
    assert.deepEqual(names(stored, house()), ["folha Mala"]);
  });

  it("a versão sem hora ou sem texto não aparece entre as da folha", () => {
    const versions = [{ em: T0 - DAY, text: "Meias" }, { em: T0 - 2 * DAY }, { text: "Sem hora" }, { em: "ontem", text: "Hora escrita" }, { em: -5, text: "De antes de 1970" }, null];
    const { stored } = opens({ [SHEETS]: { folhas: { mala0000001: versions } } });
    assert.deepEqual(stored.versoes(sheet("mala0000001", "Agora")), [{ em: T0 - DAY, text: "Meias" }]);
  });

  it("a hora em que a folha sumiu não se lê: as versões dela ficam o prazo inteiro, a partir de agora", () => {
    const { stored, time } = opens({ [SHEETS]: { folhas: { mala0000001: [{ em: T0 - DAY, text: "Meias" }] }, sumiram: { mala0000001: "ontem" } } });
    stored.limpa(house());
    assert.equal(stored.folhas.has("mala0000001"), true);
    time.now = T0 + 30 * DAY - 1;
    stored.limpa(house());
    assert.equal(stored.folhas.has("mala0000001"), true, "ainda no prazo");
    time.now = T0 + 30 * DAY;
    stored.limpa(house());
    assert.equal(stored.folhas.has("mala0000001"), false);
  });
});
