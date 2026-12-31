// A chave da AirLabs e a da football-data.org só saem para o domínio do dono delas (shared/keys/key-domains.json): com um endereço trocado, nada sai, e a tela diz o de sempre.
import { it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { bankOf } from "./helpers.mjs";
import { Flights } from "../rootfs/app/integrations/flights.js";
import { Football } from "../rootfs/app/integrations/football.js";

const AWAY = "https://exemplo.com", KEY = "0123456789abcdef0123456789abcdef";

it("nenhuma chave vai a outro site", async (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "chaves-")), went = t.mock.method(globalThis, "fetch", async () => new Response("{}"));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  fs.writeFileSync(path.join(dir, "segredos.json"), JSON.stringify({ airlabs: { key: KEY }, football: { key: KEY } }));
  const flights = new Flights({ dir, banco: bankOf(dir), base: AWAY });
  t.mock.method(flights, "chave", () => KEY);
  await assert.rejects(flights._askFor("ping"), (e) => e.code === "network" && e.message.includes("Não consegui falar com a AirLabs") && !e.message.includes(KEY));
  const football = new Football({ dir, settings: () => ({}), log: { warn() {} }, base: AWAY });
  await assert.rejects(football.ask("/competitions/"), (e) => e.message.includes("A football-data.org não respondeu.") && !e.message.includes(KEY));
  assert.equal(went.mock.callCount(), 0);
});
