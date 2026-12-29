// Como se faz: a folha guardada por "cal|uid" (integrations/how-to.js) e a ligação com o MemorIA (shared/how-to-pages.js), contra um MemorIA de mentira. O
// evento que troca de uid está no tests/integration/how-to.test.mjs. Tudo inventado.
import { describe, it, before, after, beforeEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { Como, limpaFolhas, MAX_FOLHAS } from "../rootfs/app/integrations/how-to.js";
import { Folhas, folhaOk } from "../rootfs/app/shared/how-to-pages.js";
import { dadosSeguem } from "../rootfs/app/data/series.js";
import { temComo } from "../rootfs/app/services/kinds.js";

const FILTRO = { id: "f1", titulo: "Limpar o filtro" };
const PLANTAS = { id: "f2", titulo: "Regar as plantas" };
const K = "calendar.casa|a@x";

function novo({ on = true, folhas = {}, achar } = {}) {
  const f = { salvou: 0, mudou: 0, avisos: [] };
  f.store = { data: { app: { folhas_on: on || null }, folhas }, save: () => f.salvou++ };
  f.como = new Como({ store: f.store, log: { warn: (m) => f.avisos.push(m) }, home: { changed: () => f.mudou++ }, ...(achar ? { achar } : {}) });
  return f;
}

describe("Como se faz: o que fica guardado", () => {
  it("vale para a rotina, a manutenção e o remédio", () => {
    assert.deepEqual(["rotina", "manutencao", "remedio", "conta", "evento", "tarefa", undefined].map(temComo), [true, true, true, false, false, false, false]);
  });
  it("só o id e o título; o que não serve sai, e há um limite", () => {
    assert.deepEqual(limpaFolhas({ [K]: { ...FILTRO, texto: "não vem" }, "calendar.casa|": FILTRO, "x|y": FILTRO, "calendar.casa|b": { id: "../x" }, "calendar.casa|c": null, "calendar.casa|d": { id: "f9" } }), {
      [K]: FILTRO,
      "calendar.casa|d": { id: "f9", titulo: "Folha" },
    });
    for (const x of [null, [], "x", 3]) assert.deepEqual(limpaFolhas(x), {});
    const l = Object.keys(limpaFolhas(Object.fromEntries(Array.from({ length: MAX_FOLHAS + 5 }, (_, i) => [`calendar.casa|u${i}`, FILTRO]))));
    assert.deepEqual([l.length, l[0]], [MAX_FOLHAS, "calendar.casa|u5"], "as mais novas ficam");
  });
  it("desligado, nada aparece, e continua guardado", () => {
    const { como, store } = novo({ on: false, folhas: { [K]: FILTRO } });
    assert.deepEqual([como.indice(), como.doEvento("calendar.casa", "a@x")], [{}, null]);
    store.data.app.folhas_on = true;
    assert.deepEqual([como.indice(), como.doEvento("calendar.casa", "a@x"), como.doEvento("calendar.casa", "outro")], [{ [K]: FILTRO }, FILTRO, null]);
  });
  it("guarda, troca e tira; do limite para cima, sai a mais antiga", () => {
    const f = novo();
    f.como.guarda("calendar.casa", "a@x", FILTRO);
    f.como.guarda("calendar.casa", "a@x", PLANTAS);
    assert.deepEqual(f.store.data.folhas, { [K]: PLANTAS });
    f.como.guarda("calendar.casa", "a@x", null);
    assert.deepEqual([f.store.data.folhas, f.mudou, f.salvou], [{}, 3, 3]);
    for (let i = 0; i <= MAX_FOLHAS; i++) f.como.poe(`calendar.casa|u${i}`, FILTRO);
    assert.equal(Object.keys(f.como.todas).length, MAX_FOLHAS);
    assert.ok(!f.como.todas["calendar.casa|u0"]);
  });
  it("o que acabou de entrar: achado no calendário, só dos três tipos; sem achar, uma linha no registro", async () => {
    const pediu = [];
    const f = novo({ achar: async (...a) => (pediu.push(a), "calendar.casa|novo@x") });
    const ev = { summary: "Regar", start: "2026-12-27", description: "#rotina\nQuem faz: Davi" };
    await f.como.guardaNovo("calendar.casa", ev, PLANTAS);
    assert.deepEqual([f.store.data.folhas, pediu], [{ "calendar.casa|novo@x": PLANTAS }, [["calendar.casa", "Regar", "2026-12-27", ev.description]]]);
    await f.como.guardaNovo("calendar.casa", { ...ev, description: "" }, PLANTAS);
    await f.como.guardaNovo("calendar.casa", ev, undefined);
    assert.equal(pediu.length, 1);
    const g = novo();
    await g.como.guardaNovo("calendar.casa", ev, PLANTAS);
    assert.deepEqual([g.store.data.folhas, g.avisos], [{}, ["Como se faz de «Regar»: não achei no calendário"]]);
  });
  it("a parte da série que virou outro evento leva a dela; a que já tem uma fica com a sua", async () => {
    const f = novo({ folhas: { [K]: FILTRO, "calendar.casa|b": PLANTAS }, achar: async () => "calendar.casa|c" });
    f.como.copia(K, "calendar.casa|b");
    f.como.copia(K, "calendar.casa|n");
    f.como.copia("calendar.casa|nada", "calendar.casa|m");
    assert.deepEqual(f.store.data.folhas, { [K]: FILTRO, "calendar.casa|b": PLANTAS, "calendar.casa|n": FILTRO });
    const ev = { summary: "Limpar", start: "2026-12-27", description: "#manutencao\nA cada: 6 meses" };
    await f.como.refeito("calendar.casa", "a@x", ev);
    assert.deepEqual(f.store.data.folhas["calendar.casa|c"], FILTRO, "as férias");
    assert.equal(f.como.refeito("calendar.casa", "sem folha", ev), undefined);
  });
  it("o evento trocou de uid: a folha vai junto", () => {
    const data = { checks: {}, score: { entries: [], log: [] }, folhas: { [K]: FILTRO, "calendar.casa|b": PLANTAS } };
    dadosSeguem(data, new Map([[K, { para: "calendar.familia|z", vezes: new Map() }]]));
    assert.deepEqual(data.folhas, { "calendar.familia|z": FILTRO, "calendar.casa|b": PLANTAS });
  });
});

describe("Como se faz: as folhas do MemorIA", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cr-folhas-"));
  const arq = path.join(dir, "memoria", "integracao.json");
  const LISTA = [{ ...FILTRO, bloco: "Casa", bloco_id: "b1", cor: "lilas", fotos: 2 }, { ...PLANTAS, bloco: "Casa" }, { id: "f3", titulo: "Regar as plantas", bloco: "Sítio" }, { id: "", titulo: "sem id" }];
  let srv;
  let info;
  let responde;
  let pedidos;
  let relogio;
  const avisos = [];
  const cria = () => new Folhas({ shareRoot: dir, app: "CronologIA", log: { warn: (m) => avisos.push(m) }, agora: () => relogio });
  before(async () => {
    srv = http.createServer((req, res) => {
      pedidos.push([req.url, req.headers.authorization, req.headers["x-app"]]);
      const [codigo, corpo] = responde();
      res.writeHead(codigo, { "content-type": "application/json" });
      res.end(JSON.stringify(corpo));
    });
    await new Promise((r) => srv.listen(0, "127.0.0.1", r));
    fs.mkdirSync(path.dirname(arq), { recursive: true });
  });
  beforeEach(() => {
    info = { app: "memoria", url: `http://127.0.0.1:${srv.address().port}/`, ip_url: null, chave: "segredo", versao: "1.140.0", folhas: "/api/integracao/folhas", abre_folha: "/folha/", painel: "/app/a1b2c3d4_memoria" };
    fs.writeFileSync(arq, JSON.stringify(info));
    responde = () => [200, { versao: "1.140.0", folhas: LISTA }];
    pedidos = [];
    avisos.length = 0;
    relogio = 1e6;
  });
  after(() => {
    srv.closeAllConnections();
    srv.close();
    fs.rmSync(dir, { recursive: true, force: true });
  });

  it("o caminho que abre uma folha; fora do Home Assistant, ou com o MemorIA de antes, não há", async () => {
    assert.deepEqual(cria().estado(), { tem: true, abre: "/app/a1b2c3d4_memoria/folha/" });
    fs.writeFileSync(arq, JSON.stringify({ ...info, painel: null }));
    assert.deepEqual(cria().estado(), { tem: true, abre: null });
    fs.writeFileSync(arq, JSON.stringify({ ...info, folhas: undefined }));
    assert.deepEqual(cria().estado(), { tem: false, abre: null });
    await assert.rejects(cria().lista(), { code: "sem_memoria", message: "Instale ou atualize o MemorIA (1.140.0 ou mais novo)." });
    fs.rmSync(arq);
    assert.deepEqual(cria().estado(), { tem: false, abre: null });
  });
  it("a lista, com a chave dele, e a mesma por uns segundos", async () => {
    const f = cria();
    assert.deepEqual(await f.lista(), [{ ...FILTRO, bloco: "Casa" }, { ...PLANTAS, bloco: "Casa" }, { id: "f3", titulo: "Regar as plantas", bloco: "Sítio" }]);
    await f.lista();
    assert.deepEqual(pedidos, [["/api/integracao/folhas", "Bearer segredo", "CronologIA"]]);
    relogio += 60000;
    await f.lista();
    assert.equal(pedidos.length, 2);
  });
  it("sem resposta: uma frase para a tela e o motivo no registro", async () => {
    responde = () => [401, { erro: "Chave inválida." }];
    fs.writeFileSync(arq, JSON.stringify({ ...info, ip_url: "http://127.0.0.1:9" }));
    await assert.rejects(cria().lista(), { code: "memoria", message: "O MemorIA não respondeu. Confira se ele está ligado." });
    assert.equal(avisos.length, 2);
    assert.match(avisos[0], /^MemorIA: resposta 401/);
  });
  it("pelo id ou pelo título, como a pessoa fala; vazio tira, e o nome de duas pede o id", async () => {
    const f = cria();
    assert.deepEqual([await f.acha("f3"), await f.acha("limpar o FILTRO"), await f.acha("filtro"), await f.acha(" "), await f.acha(null)], [{ id: "f3", titulo: "Regar as plantas" }, FILTRO, FILTRO, null, null]);
    await assert.rejects(f.acha("Regar as plantas"), { message: "há mais de uma folha com esse nome: Regar as plantas, em Casa (id f2); Regar as plantas, em Sítio (id f3). Diga o id." });
    await assert.rejects(f.acha("Trocar a lâmpada"), { message: 'não achei a folha "Trocar a lâmpada" no MemorIA.' });
    assert.deepEqual([folhaOk({ id: "a b" }), folhaOk("x"), folhaOk({ id: "a", titulo: "  dois   espaços " })], [null, null, { id: "a", titulo: "dois espaços" }]);
  });
});
