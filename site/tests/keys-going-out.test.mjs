// O acesso do Google e do Outlook e a chave do tempo só saem para o domínio do dono deles (key-domains.json): com um endereço trocado, nada sai, e o site diz o de sempre.
import { test } from "node:test";
import assert from "node:assert/strict";
import { ACCOUNTS, ExternalAccess } from "../app/lib/external.js";
import { readWeather } from "../app/lib/weather.js";

const AWAY = "https://exemplo.com", KEY = "segredo-inventado";

test("nenhuma chave vai a outro site", async (t) => {
  const went = t.mock.method(globalThis, "fetch", async () => new Response("{}")), logged = [];
  for (const [account, { nome: name }] of Object.entries(ACCOUNTS)) {
    const place = { contas: { [account]: {} }, _access: () => KEY, agora: () => 0, log: (...x) => logged.push(x.join(" ")) };
    await assert.rejects(ExternalAccess.prototype._oneRequest.call(place, { conta: account, id: "a", tipo: "agenda" }, "GET", `${AWAY}/me`), (e) => e.message.includes(`${name} não respondeu.`) && !e.message.includes(KEY));
  }
  for (const source of ["openweather", "weatherapi"])
    await assert.rejects(readWeather(source, { lat: -22.9, lon: -47.06, chave: KEY, bases: { [source]: AWAY } }), (e) => e.codigo === "tempo_mudo" && !e.message.includes(KEY));
  assert.equal(went.mock.callCount(), 0);
  assert.deepEqual(logged, []);
});
