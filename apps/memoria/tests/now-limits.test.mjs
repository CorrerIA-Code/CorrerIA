// O Agora, o Wi-Fi da visita e o histórico de cada login, nos cantos (services/schedule.js, services/wifi.js, services/private.js). Uma casa inventada.
import { test } from "node:test";
import assert from "node:assert/strict";
import { buildSchedule, currentAt } from "../rootfs/app/services/schedule.js";
import { wifiError, wifiOf } from "../rootfs/app/services/wifi.js";
import { historyFor } from "../rootfs/app/services/private.js";

test("dois blocos no mesmo horário: abre o primeiro na ordem da casa, e não o que foi criado antes", () => {
  const blocks = [{ id: "ideias00001", name: "Ideias", times: ["18:00"], order: 2 }, { id: "mercado0001", name: "Mercado", times: ["18:00"], order: 1 }, { id: "festa000001", name: "Festa", times: ["18:00"], order: 3 }];
  const entries = buildSchedule({ blocks, pages: [] });
  assert.deepEqual(entries.map((e) => e.block), ["mercado0001", "ideias00001", "festa000001"]);
  assert.equal(currentAt(entries, 18 * 60).main.block, "mercado0001");
});

test("o Wi-Fi da visita: a senha tem de 8 a 63 letras, e o nome da rede até 32 bytes", () => {
  const field = (rede, senha) => (wifiError({ rede, senha }) || {}).campo;
  assert.deepEqual([7, 8, 63, 64].map((n) => field("Casa", "x".repeat(n))), ["senha", undefined, undefined, "senha"]);
  assert.deepEqual([field("r".repeat(32), "12345678"), field("r".repeat(33), "12345678"), field("é".repeat(16), "12345678"), field("é".repeat(17), "12345678")], [undefined, "rede", undefined, "rede"]);
  assert.deepEqual(wifiOf({ rede: "Casa", senha: "x".repeat(63) }), { rede: "Casa", senha: "x".repeat(63) });
});

test("o histórico que vai para a tela nunca leva de quem era o bloco apagado, nem o bloco de cada item", () => {
  const whole = { desde: "2026-12-01", edicoes: [["2026-12-02", "diario00001", "Ana", 1], ["2026-12-02", "mercado0001", "Beto", 2]], marcas: [], checks: {} };
  const data = { blocks: [{ id: "mercado0001", name: "Mercado" }], pages: [] };
  const seen = { ...whole, edicoes: [["2026-12-02", "mercado0001", "Beto", 2]] };
  assert.deepEqual(historyFor({ ...whole, so: { diario00001: "u-ana" } }, data, "u-beto"), seen);
  assert.deepEqual(historyFor({ ...whole, so: { diario00001: "u-ana" } }, data, "u-ana"), whole);
  assert.deepEqual(historyFor({ ...whole, donos: {} }, data, "u-beto"), whole);
});
