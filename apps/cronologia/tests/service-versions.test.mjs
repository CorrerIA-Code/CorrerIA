// Os voos e os jogos pedem com a versão da API que está na tabela (shared/api-versions.js), sem reiniciar.
import { it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { Flights } from "../rootfs/app/integrations/flights.js";
import { Football } from "../rootfs/app/integrations/football.js";
import { useApiVersions } from "../rootfs/app/shared/api-versions.js";
import { bankOf } from "./helpers.mjs";
import table from "../rootfs/app/tables/api-versions.json" with { type: "json" };

it("the version comes from the table at each request", async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "versoes-")), asked = [], log = { info() {}, warn() {} };
  const fetchFn = async (url) => (asked.push(url.split("?")[0]), { ok: false, status: 503, headers: new Headers(), json: async () => ({}), text: async () => "{}" });
  const flights = new Flights({ dir, banco: bankOf(dir), log, fetchFn }), football = new Football({ dir, settings: () => ({}), log, fetchFn });
  t.after(() => useApiVersions(table.data));
  flights.saveKey("chave-inventada-0123456789");
  for (const [airlabs, footballData] of [["v9", "v4"], ["v10", "v5"]]) {
    useApiVersions({ ...table.data, airlabs, football_data: footballData });
    await flights.testar().catch(() => {});
    await football.ask("/teams/11", { key: "0123456789abcdef0123456789abcdef" }).catch(() => {});
  }
  assert.deepEqual(asked, ["https://airlabs.co/api/v9/ping", "https://api.football-data.org/v4/teams/11", "https://airlabs.co/api/v10/ping", "https://api.football-data.org/v5/teams/11"]);
});
