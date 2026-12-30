// A versão da API de cada serviço de fora (shared/api-versions.js): o que a tabela pode dizer, o endereço montado e a tabela estranha, que deixa valendo a que veio com o módulo.
import { afterEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { TABLE, apiAddress, apiVersion, checkApiVersions, useApiVersions } from "../rootfs/app/shared/api-versions.js";
import { fromApi } from "../rootfs/app/shared/holidays-api.js";
import { LiveTables } from "../rootfs/app/shared/live-tables.js";

const folder = fileURLToPath(new URL("../rootfs/app/tables/", import.meta.url));
const table = JSON.parse(fs.readFileSync(path.join(folder, `${TABLE}.json`), "utf8"));

describe("the version of each outside service", () => {
  afterEach(() => useApiVersions(table.data));

  it("is only a version", () => {
    const check = checkApiVersions(["brasilapi_holidays", "openweather"]);
    check({ brasilapi_holidays: "v2", openweather: "3.0", outro: "qualquer coisa" });
    for (const bad of ["", "1", "v1/", "v1/../v2", "v1@exemplo.org", "https://exemplo.org/v1", "v1\n", "v1234", 1, null]) assert.throws(() => check({ brasilapi_holidays: bad, openweather: "2.5" }), String(bad));
    for (const bad of ["v2.5", "2.5/x", ""]) assert.throws(() => check({ brasilapi_holidays: "v1", openweather: bad }), bad);
    for (const bad of [null, [], {}, { brasilapi_holidays: "v1" }]) assert.throws(() => check(bad));
  });

  it("changes without a restart", async (t) => {
    const asked = [];
    t.mock.method(globalThis, "fetch", async (url) => (asked.push(url), { ok: false, status: 503 }));
    useApiVersions({ ...table.data, brasilapi_holidays: "v7" });
    assert.equal(apiAddress("brasilapi_holidays", "https://brasilapi.com.br/api/{v}/x"), "https://brasilapi.com.br/api/v7/x");
    await assert.rejects(fromApi(2026, { base: "https://brasilapi.com.br/api" }), /503/);
    assert.deepEqual(asked, ["https://brasilapi.com.br/api/feriados/v7/2026"]);
  });

  it("falls back to the bundled one when the downloaded has a strange value", (t) => {
    const saved = fs.mkdtempSync(path.join(os.tmpdir(), "versoes-"));
    t.after(() => fs.rmSync(saved, { recursive: true }));
    for (const [value, now] of [["v2", "v2"], ["v2@exemplo.org/v1", table.data.brasilapi_holidays]]) {
      fs.writeFileSync(path.join(saved, `${TABLE}.json`), JSON.stringify({ ...table, updated: "2027-01-15", data: { ...table.data, brasilapi_holidays: value } }));
      const tables = new LiveTables({ valid: { [TABLE]: checkApiVersions(["brasilapi_holidays"]) }, bundled: folder, saved, log: { info() {}, warn() {} }, clock: () => Date.UTC(2027, 0, 20) });
      useApiVersions(tables.data(TABLE));
      assert.equal(apiVersion("brasilapi_holidays"), now, value);
    }
  });
});
