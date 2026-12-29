// Integração: a chave da football-data.org, o time escolhido e os jogos no índice da casa e na ferramenta do CorrerIA, com o servidor de verdade contra o
// Home Assistant simulado e uma football-data.org de mentira. Times inventados.
import http from "node:http";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { startStack, waitFor } from "./harness.mjs";

const KEY = "0123456789abcdef0123456789abcdef";
const team = (id, shortName) => ({ id, name: shortName, shortName, tla: "TIM", crest: null });
let stack, c, api;
const asked = [];

before(async () => {
  api = http.createServer((req, res) => {
    asked.push([req.url, req.headers["x-auth-token"]]);
    const ok = req.headers["x-auth-token"] === KEY;
    const matches = [{ id: 7, utcDate: new Date(Date.now() + 86400000).toISOString(), status: "TIMED", competition: { code: "BSA", name: "x" }, homeTeam: team(11, "Time Azul"), awayTeam: team(12, "Time Verde"), score: { fullTime: { home: null, away: null } } }];
    res.writeHead(ok ? 200 : 403, { "content-type": "application/json" });
    res.end(JSON.stringify(!ok ? { message: "Your API token is invalid." } : req.url.includes("/matches") ? { matches } : req.url === "/competitions/" ? { competitions: [{ code: "BSA", name: "x", area: { name: "Brazil" } }] } : { teams: [team(11, "Time Azul"), team(12, "Time Verde")] }));
  });
  await new Promise((done) => api.listen(0, "127.0.0.1", done));
  stack = await startStack({ env: { FOOTBALL_URL: `http://127.0.0.1:${api.address().port}` } });
  c = await stack.client();
});
after(async () => {
  if (stack) await stack.stop();
  await new Promise((done) => (api.closeAllConnections(), api.close(done)));
});

describe("os jogos do time", () => {
  it("da chave ao índice da casa", async () => {
    const h = await stack.home(c);
    assert.equal((await c.call("cronologia/football/state")).chave, "");
    await assert.rejects(c.call("cronologia/football/key", { key: "fedcba9876543210fedcba9876543210" }), /não aceitou a chave/);
    const st = await c.call("cronologia/football/key", { key: KEY });
    assert.deepEqual([st.chave, st.ligas.BSA], ["••••cdef", "Brasileirão"]);
    assert.deepEqual(await c.call("cronologia/football/teams", { league: "BSA" }), [{ id: 11, nome: "Time Azul" }, { id: 12, nome: "Time Verde" }]);
    await assert.rejects(c.call("cronologia/football/teams", { league: "x" }), /campeonato/);
    await c.call("cronologia/prefs/set_app", { prefs: { football_on: true, football_team: { id: 11, nome: "Time Azul", liga: "BSA" }, correria_on: true } });
    const index = await h.wait((x) => x.football && x.football.on && x.football.jogos.length, "o jogo no índice");
    assert.deepEqual([index.football.jogos[0].casa, index.football.jogos[0].campeonato], ["Time Azul", "Brasileirão"]);
    await waitFor(() => asked.some(([url]) => url.startsWith("/teams/11/matches?")), { what: "o pedido dos jogos" });
    await c.call("cronologia/prefs/set_app", { prefs: { football_on: null } });
    await h.wait((x) => x.football && !x.football.on && !x.football.jogos.length, "desligado, sem os jogos");
  });
});
