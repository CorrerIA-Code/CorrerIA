// Como se faz: a folha guardada por "cal|uid" (integrations/how-to.js) e a ligação com o MemorIA (shared/how-to-pages.js), contra um MemorIA de mentira. O
// evento que troca de uid está no tests/integration/how-to.test.mjs. Tudo inventado.
import { describe, it, before, after, beforeEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { HowTo, cleanSheets, MAX_SHEET_COUNT } from "../rootfs/app/integrations/how-to.js";
import { Sheets, sheetOk } from "../rootfs/app/shared/how-to-pages.js";
import { dataFollows } from "../rootfs/app/data/series.js";
import { isPossible } from "../rootfs/app/services/kinds.js";

const FILTER = { id: "f1", titulo: "Limpar o filtro" };
const PLANTS = { id: "f2", titulo: "Regar as plantas" };
const K = "calendar.casa|a@x";

function newItem({ on = true, folhas: sheets = {}, achar: find } = {}) {
  const f = { salvou: 0, mudou: 0, avisos: [] };
  f.store = { data: { app: { folhas_on: on || null }, folhas: sheets }, save: () => f.salvou++ };
  f.como = new HowTo({ store: f.store, log: { warn: (m) => f.avisos.push(m) }, home: { changed: () => f.mudou++ }, ...(find ? { achar: find } : {}) });
  return f;
}

describe("Como se faz: o que fica guardado", () => {
  it("vale para a rotina, a manutenção e o remédio", () => {
    assert.deepEqual(["rotina", "manutencao", "remedio", "conta", "evento", "tarefa", undefined].map(isPossible), [true, true, true, false, false, false, false]);
  });
  it("só o id e o título; o que não serve sai, e há um limite", () => {
    assert.deepEqual(cleanSheets({ [K]: { ...FILTER, texto: "não vem" }, "calendar.casa|": FILTER, "x|y": FILTER, "calendar.casa|b": { id: "../x" }, "calendar.casa|c": null, "calendar.casa|d": { id: "f9" } }), {
      [K]: FILTER,
      "calendar.casa|d": { id: "f9", titulo: "Folha" },
    });
    for (const x of [null, [], "x", 3]) assert.deepEqual(cleanSheets(x), {});
    const l = Object.keys(cleanSheets(Object.fromEntries(Array.from({ length: MAX_SHEET_COUNT + 5 }, (_, i) => [`calendar.casa|u${i}`, FILTER]))));
    assert.deepEqual([l.length, l[0]], [MAX_SHEET_COUNT, "calendar.casa|u5"], "as mais novas ficam");
  });
  it("desligado, nada aparece, e continua guardado", () => {
    const { como: how, store } = newItem({ on: false, folhas: { [K]: FILTER } });
    assert.deepEqual([how.indice(), how.ofEvent("calendar.casa", "a@x")], [{}, null]);
    store.data.app.folhas_on = true;
    assert.deepEqual([how.indice(), how.ofEvent("calendar.casa", "a@x"), how.ofEvent("calendar.casa", "outro")], [{ [K]: FILTER }, FILTER, null]);
  });
  it("guarda, troca e tira; do limite para cima, sai a mais antiga", () => {
    const f = newItem();
    f.como.guarda("calendar.casa", "a@x", FILTER);
    f.como.guarda("calendar.casa", "a@x", PLANTS);
    assert.deepEqual(f.store.data.folhas, { [K]: PLANTS });
    f.como.guarda("calendar.casa", "a@x", null);
    assert.deepEqual([f.store.data.folhas, f.mudou, f.salvou], [{}, 3, 3]);
    for (let i = 0; i <= MAX_SHEET_COUNT; i++) f.como.put(`calendar.casa|u${i}`, FILTER);
    assert.equal(Object.keys(f.como.todas).length, MAX_SHEET_COUNT);
    assert.ok(!f.como.todas["calendar.casa|u0"]);
  });
  it("o que acabou de entrar: achado no calendário, só dos três tipos; sem achar, uma linha no registro", async () => {
    const asked = [];
    const f = newItem({ achar: async (...a) => (asked.push(a), "calendar.casa|novo@x") });
    const ev = { summary: "Regar", start: "2026-12-27", description: "#rotina\nQuem faz: Davi" };
    await f.como.storeNew("calendar.casa", ev, PLANTS);
    assert.deepEqual([f.store.data.folhas, asked], [{ "calendar.casa|novo@x": PLANTS }, [["calendar.casa", "Regar", "2026-12-27", ev.description]]]);
    await f.como.storeNew("calendar.casa", { ...ev, description: "" }, PLANTS);
    await f.como.storeNew("calendar.casa", ev, undefined);
    assert.equal(asked.length, 1);
    const g = newItem();
    await g.como.storeNew("calendar.casa", ev, PLANTS);
    assert.deepEqual([g.store.data.folhas, g.avisos], [{}, ["Como se faz de «Regar»: não achei no calendário"]]);
  });
  it("a parte da série que virou outro evento leva a dela; a que já tem uma fica com a sua", async () => {
    const f = newItem({ folhas: { [K]: FILTER, "calendar.casa|b": PLANTS }, achar: async () => "calendar.casa|c" });
    f.como.copia(K, "calendar.casa|b");
    f.como.copia(K, "calendar.casa|n");
    f.como.copia("calendar.casa|nada", "calendar.casa|m");
    assert.deepEqual(f.store.data.folhas, { [K]: FILTER, "calendar.casa|b": PLANTS, "calendar.casa|n": FILTER });
    const ev = { summary: "Limpar", start: "2026-12-27", description: "#manutencao\nA cada: 6 meses" };
    await f.como.refeito("calendar.casa", "a@x", ev);
    assert.deepEqual(f.store.data.folhas["calendar.casa|c"], FILTER, "as férias");
    assert.equal(f.como.refeito("calendar.casa", "sem folha", ev), undefined);
    f.como.refeito("calendar.casa", "a@x", { ...ev, uid: "do-modulo" });
    assert.deepEqual(f.store.data.folhas["calendar.casa|do-modulo"], FILTER, "com o uid do novo, sem procurar pelo nome: pode haver outro igual no mesmo dia");
  });
  it("o evento trocou de uid: a folha vai junto", () => {
    const data = { checks: {}, score: { entries: [], log: [] }, folhas: { [K]: FILTER, "calendar.casa|b": PLANTS } };
    dataFollows(data, new Map([[K, { para: "calendar.familia|z", vezes: new Map() }]]));
    assert.deepEqual(data.folhas, { "calendar.familia|z": FILTER, "calendar.casa|b": PLANTS });
  });
});

describe("Como se faz: as folhas do MemorIA", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cr-folhas-"));
  const file = path.join(dir, "memoria", "integracao.json");
  const ITEM_LIST = [{ ...FILTER, bloco: "Casa", bloco_id: "b1", cor: "lilas", fotos: 2 }, { ...PLANTS, bloco: "Casa" }, { id: "f3", titulo: "Regar as plantas", bloco: "Sítio" }, { id: "", titulo: "sem id" }];
  let srv;
  let info;
  let answers;
  let requests;
  let clock;
  const notices = [];
  const creates = () => new Sheets({ shareRoot: dir, app: "CronologIA", log: { warn: (m) => notices.push(m) }, agora: () => clock });
  before(async () => {
    srv = http.createServer((req, res) => {
      requests.push([req.url, req.headers.authorization, req.headers["x-app"]]);
      const [code, body] = answers();
      res.writeHead(code, { "content-type": "application/json" });
      res.end(JSON.stringify(body));
    });
    await new Promise((r) => srv.listen(0, "127.0.0.1", r));
    fs.mkdirSync(path.dirname(file), { recursive: true });
  });
  beforeEach(() => {
    info = { app: "memoria", url: `http://127.0.0.1:${srv.address().port}/`, ip_url: null, chave: "segredo", versao: "1.140.0", folhas: "/api/integracao/folhas", abre_folha: "/folha/", painel: "/app/a1b2c3d4_memoria" };
    fs.writeFileSync(file, JSON.stringify(info));
    answers = () => [200, { versao: "1.140.0", folhas: ITEM_LIST }];
    requests = [];
    notices.length = 0;
    clock = 1e6;
  });
  after(() => {
    srv.closeAllConnections();
    srv.close();
    fs.rmSync(dir, { recursive: true, force: true });
  });

  it("o caminho que abre uma folha; fora do Home Assistant, ou com o MemorIA de antes, não há", async () => {
    assert.deepEqual(creates().estado(), { tem: true, abre: "/app/a1b2c3d4_memoria/folha/" });
    fs.writeFileSync(file, JSON.stringify({ ...info, painel: null }));
    assert.deepEqual(creates().estado(), { tem: true, abre: null });
    fs.writeFileSync(file, JSON.stringify({ ...info, folhas: undefined }));
    assert.deepEqual(creates().estado(), { tem: false, abre: null });
    await assert.rejects(creates().lista(), { code: "sem_memoria", message: "Instale ou atualize o MemorIA (1.140.0 ou mais novo)." });
    fs.rmSync(file);
    assert.deepEqual(creates().estado(), { tem: false, abre: null });
  });
  it("a lista, com a chave dele, e a mesma por uns segundos", async () => {
    const f = creates();
    assert.deepEqual(await f.lista(), [{ ...FILTER, bloco: "Casa" }, { ...PLANTS, bloco: "Casa" }, { id: "f3", titulo: "Regar as plantas", bloco: "Sítio" }]);
    await f.lista();
    assert.deepEqual(requests, [["/api/integracao/folhas", "Bearer segredo", "CronologIA"]]);
    clock += 60000;
    await f.lista();
    assert.equal(requests.length, 2);
  });
  it("sem resposta: uma frase para a tela e o motivo no registro", async () => {
    answers = () => [401, { erro: "Chave inválida." }];
    fs.writeFileSync(file, JSON.stringify({ ...info, ip_url: "http://127.0.0.1:9" }));
    await assert.rejects(creates().lista(), { code: "memoria", message: "O MemorIA não respondeu. Confira se ele está ligado." });
    assert.equal(notices.length, 2);
    assert.match(notices[0], /^MemorIA: resposta 401/);
  });
  it("pelo id ou pelo título, como a pessoa fala; vazio tira, e o nome de duas pede o id", async () => {
    const f = creates();
    assert.deepEqual([await f.acha("f3"), await f.acha("limpar o FILTRO"), await f.acha("filtro"), await f.acha(" "), await f.acha(null)], [{ id: "f3", titulo: "Regar as plantas" }, FILTER, FILTER, null, null]);
    await assert.rejects(f.acha("Regar as plantas"), { message: "há mais de uma folha com esse nome: Regar as plantas, em Casa (id f2); Regar as plantas, em Sítio (id f3). Diga o id." });
    await assert.rejects(f.acha("Trocar a lâmpada"), { message: 'não achei a folha "Trocar a lâmpada" no MemorIA.' });
    assert.deepEqual([sheetOk({ id: "a b" }), sheetOk("x"), sheetOk({ id: "a", titulo: "  dois   espaços " })], [null, null, { id: "a", titulo: "dois espaços" }]);
  });
});
