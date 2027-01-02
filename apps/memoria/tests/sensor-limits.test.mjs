// Os sensores do MemorIA no Home Assistant (integrations/sensor.js), nos cantos: a última folha do bloco, o texto que cabe, e de quanto em quanto tempo o
// mesmo estado vai de novo. O Home Assistant só guarda o que recebe, e o relógio é do teste.
import { afterEach, beforeEach, describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { ExtraSensors, Sensor } from "../rootfs/app/integrations/sensor.js";
import { TEXT } from "../rootfs/app/shared/text-sizes.js";
import { fakeLog } from "./_helpers.mjs";

const NOW = new Date(2026, 11, 20, 10, 0);
const MINUTE = 60000;
const block = { id: "b1", name: "Diário", times: ["08:00"], periods: [], order: 0 };
const page = (id, created, text = `folha ${id}`) => ({ id, block: "b1", text, times: [], created, updated: created });
/** O armazém de uma casa com estes blocos e folhas. */
const house = (pages, blocks = [block]) => ({ data: { blocks, pages, periods: {}, app: {} }, block: (id) => blocks.find((b) => b.id === id), page: (id) => pages.find((p) => p.id === id) });

let sent;
const realFetch = globalThis.fetch;
beforeEach(() => {
  sent = [];
  mock.timers.enable({ apis: ["Date"], now: NOW.getTime() });
  globalThis.fetch = async (url, { method = "GET" } = {}) => (sent.push(`${method} ${url.split("/").pop()}`), { ok: true, status: 200 });
});
afterEach(() => {
  globalThis.fetch = realFetch;
  mock.timers.reset();
});
const build = (Kind, store, extra = {}) => new Kind({ store, log: fakeLog(), restUrl: "http://casa.exemplo/api", token: "x", enabled: () => true, ...extra });

describe("o que o sensor diz", () => {
  it("a folha de um bloco é a criada por último, qualquer que seja a ordem em que estão guardadas; no mesmo instante, sempre a mesma", () => {
    for (const pages of [[page("nova", 30), page("velha", 10), page("meio", 20)], [page("velha", 10), page("nova", 30), page("meio", 20)]]) assert.equal(build(Sensor, house(pages)).state(NOW).attributes.pagina_id, "nova");
    const twins = [page("a", 10), page("b", 10)];
    for (const pages of [twins, [...twins].reverse()]) assert.equal(build(Sensor, house(pages)).state(NOW).attributes.pagina_id, "b");
  });

  it("o texto que cabe vai inteiro, com a última letra; um a mais, com reticências", () => {
    const text = (n) => build(Sensor, house([page("p", 1, "x".repeat(n))])).state(NOW).attributes.texto;
    assert.deepEqual([text(TEXT) === "x".repeat(TEXT), text(TEXT + 1) === `${"x".repeat(TEXT - 1)}…`], [true, true]);
  });

  it("o próximo diz em que período do dia ele abre", () => {
    const period = (time) => build(ExtraSensors, house([], [{ ...block, times: [time] }])).states(NOW)["sensor.memoria_proximo"].attributes.periodo;
    assert.deepEqual(["05:00", "11:59", "12:00", "18:00", "04:59"].map(period), ["Manhã", "Manhã", "Tarde", "Noite", "Noite"]);
  });
});

describe("quando ele vai", () => {
  it("o mesmo estado só vai de novo depois de 10 minutos, para o Home Assistant que reiniciou; um que mudou vai na hora", async () => {
    for (const [Kind, each] of [[Sensor, 1], [ExtraSensors, 2]]) {
      const store = house([page("p", 1)]);
      const s = build(Kind, store);
      const publishes = async (ms) => {
        mock.timers.tick(ms);
        sent = [];
        await s.publish();
        return sent.length;
      };
      assert.deepEqual([await publishes(0), await publishes(9 * MINUTE + 59999), await publishes(1)], [each, 0, each], Kind.name);
      store.data.pages[0].text = "mudou";
      store.data.blocks[0] = { ...block, name: "Outro nome" };
      assert.ok((await publishes(1000)) >= 1, `${Kind.name}: mudou`);
    }
  });

  it("desligado, o app não pergunta pelo sensor; ligado e ainda sem nada enviado, também não", async () => {
    let on = true;
    const s = build(Sensor, house([page("p", 1)]), { enabled: () => on });
    assert.deepEqual([await s.check(), sent], [false, []]);
    await s.publish();
    sent = [];
    on = false;
    assert.deepEqual([await s.check(), sent], [false, []]);
    on = true;
    assert.deepEqual([await s.check(), sent], [false, ["GET sensor.memoria_agora"]]);
  });
});
