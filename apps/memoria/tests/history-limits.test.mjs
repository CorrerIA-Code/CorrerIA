// O histórico dos Gráficos (data/history.js) nos cantos: a folha esvaziada, a ordem do Continuar, o último dia do prazo e um item do banco que não
// presta. Uma casa inventada (Ana e Beto), com o relógio na mão.
import { test } from "node:test";
import assert from "node:assert/strict";
import { CHECKS, EDITIONS, History } from "../rootfs/app/data/history.js";
import { itemKey } from "../rootfs/app/services/chart-data.js";
import { fakeLog } from "./_helpers.mjs";

const DAY = 86400000;
const T0 = new Date(2026, 11, 20, 10, 0).getTime();

/** O histórico sobre um banco de mentira, com o que já estava nele; wrote é o que foi gravado. */
function opens(inBank = {}, options = {}) {
  const wrote = {};
  const time = { now: T0 };
  const bank = { aoRefazer: [], lerSe: (doc) => structuredClone(inBank[doc] || {}), gravar: (doc, d) => void (wrote[doc] = structuredClone(d)) };
  return { history: new History(bank, fakeLog(), { agora: () => time.now, options: () => options }), time, wrote };
}

test("apagar todo o texto de uma folha também é mexer nela; criar uma em branco, não", () => {
  const { history } = opens();
  history.wroteOut({ id: "feira000001", block: "mercado0001", text: "" }, { text: "Feira", updated: T0 - DAY }, "Ana");
  history.wroteOut({ id: "feira000002", block: "mercado0001", text: " " }, null, "Ana");
  assert.deepEqual(history.estado().edicoes, [["2026-12-20", "mercado0001", "Ana", 1]]);
});

test("uma folha sem bloco ou sem id não entra na conta", () => {
  const { history } = opens();
  history.wroteOut({ id: "feira000001", text: "Feira" }, null, "Ana");
  history.wroteOut({ block: "mercado0001", text: "Feira" }, null, "Ana");
  history.wroteOut(null, null, "Ana");
  assert.deepEqual(history.estado().edicoes, []);
});

test("o Continuar da Nova folha: a folha mexida por último vem primeiro, também a que era a penúltima", () => {
  const { history } = opens();
  const writes = (id, n) => history.wroteOut({ id, block: "mercado0001", text: `texto ${n}` }, n ? { text: "texto", updated: T0 } : null, "Ana");
  writes("feira000001", 0);
  writes("padaria0001", 0);
  assert.deepEqual(history.todays("Ana"), ["padaria0001", "feira000001"]);
  writes("feira000001", 1);
  assert.deepEqual(history.todays("Ana"), ["feira000001", "padaria0001"]);
});

test("o histórico fica os 400 dias que a casa escolheu, com o último deles; o de um dia antes sai ao gravar", () => {
  const [last, out] = ["2025-11-15", "2025-11-14"]; // de 15/11/2025 a 20/12/2026 são 400 dias: 365 até 15/11/2026, e mais 35
  const { history, wrote } = opens(
    {
      [EDITIONS]: { desde: out, dias: { [out]: { "mercado0001|Ana": 1 }, [last]: { "mercado0001|Ana": 2 } }, marcas: { [out]: ["mercado0001"], [last]: ["mercado0001"] } },
      [CHECKS]: { desde: out, itens: { "a:1": { b: "mercado0001", d: out, f: out }, "a:2": { b: "mercado0001", d: out, f: last }, "a:3": { b: "mercado0001", d: out } } },
    },
    { historico_dias: 400 },
  );
  history.didMark("reforma0001");
  history._dirty(CHECKS);
  history.gravar();
  assert.deepEqual(Object.keys(wrote[EDITIONS].dias), [last]);
  assert.deepEqual(Object.keys(wrote[EDITIONS].marcas), [last, "2026-12-20"]);
  assert.deepEqual(Object.keys(wrote[CHECKS].itens), ["a:2", "a:3"], "o item que ainda está aberto não tem prazo");
});

test("o item aberto com o dia ilegível no banco volta a contar, desde a última mudança da folha", () => {
  const key = itemKey("feira000001", "Café");
  const { history } = opens({ [CHECKS]: { desde: "2026-12-01", itens: { [key]: { b: "mercado0001", d: "ontem" } } } });
  const data = { pages: [{ id: "feira000001", block: "mercado0001", text: "☐ Café", updated: new Date(2026, 11, 18, 9).getTime() }] };
  history.seed(data); // o ilegível sai
  history.seed(data); // e o item entra de novo, como um que o registro ainda não tem
  assert.deepEqual(history.estado().checks, { [key]: ["2026-12-18"] });
});
