// Integration: Mais › Configurações › Opções › Feriados desligado, nenhum pedido à BrasilAPI (aqui, uma de mentira no processo do teste) nem feriado
// no índice da tela; ligado de novo, a busca vai na hora.
import { startStack, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import http from "node:http";

describe("1.192.0: Opções › Feriados and the BrasilAPI", () => {
  let stack;
  let c;
  let h;
  let api;
  const requests = [];

  before(async () => {
    api = http.createServer((req, res) => {
      requests.push(req.url);
      const year = Number((/\/feriados\/v1\/(\d{4})$/.exec(req.url) || [])[1]) || 2026;
      const days = ["01-01", "04-21", "05-01", "09-07", "10-12", "11-02", "11-15", "12-25"];
      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify(days.map((d) => ({ date: `${year}-${d}`, name: `Feriado ${d}` }))));
    });
    await new Promise((r) => api.listen(0, "127.0.0.1", r));
    stack = await startStack({
      data: { app: { feriados: false } },
      env: { BRASILAPI_URL: `http://127.0.0.1:${api.address().port}/api`, CRONOLOGIA_FERIADOS_MS: "100" },
    });
    c = await stack.client();
    h = await stack.home(c);
  });
  after(async () => {
    if (stack) await stack.stop();
    await new Promise((r) => api.close(r));
  });

  it("off: the timer of the start asks nothing, and the screen gets no holiday of the BrasilAPI", async () => {
    await new Promise((r) => setTimeout(r, 1500));
    assert.deepEqual(requests, []);
    const ix = await h.wait(() => true);
    assert.deepEqual(ix.feriados, {});
  });

  it("on again: asked at once, and the year comes to the screen", async () => {
    await c.call("cronologia/prefs/set_app", { prefs: { feriados: null } });
    await waitFor(() => requests.length > 0, { what: "the request to the BrasilAPI" });
    assert.match(requests[0], /^\/api\/feriados\/v1\/\d{4}$/);
    const ix = await h.wait((x) => Object.keys(x.feriados || {}).length > 0, "the holidays in the index");
    const [year, days] = Object.entries(ix.feriados)[0];
    assert.equal(days[`${year}-11-02`], "Feriado 11-02");
  });
});
