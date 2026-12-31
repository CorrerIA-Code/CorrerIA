// Integration: Criar backup sozinho, a instalação nova numa casa que já usava o app, a Ordem dos cartões no PDF e a conta do GerencIA paga num dia
// que já passou, no servidor de verdade contra o Home Assistant de mentira.
import { startStack, day, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "../_source.mjs";
import http from "node:http";
import path from "node:path";
import { readZip } from "../../rootfs/app/shared/zip.js";

const waits = (ms) => new Promise((r) => setTimeout(r, ms));
const zips = (s) => {
  const folder = path.join(s.dirs.share, "cronologia");
  return fs.existsSync(folder) ? fs.readdirSync(folder).filter((f) => f.endsWith(".zip")) : [];
};
const app = async (c) => (await c.call("cronologia/bootstrap")).prefs.app;
const put = (c, prefs) => c.call("cronologia/prefs/set_app", { prefs });

describe("CR-R46 e CR-R42: a instalação nova, com rotinas do app nos calendários", () => {
  let stack;
  let c;
  before(async () => {
    stack = await startStack({ env: { CRONOLOGIA_BACKUP_MS: "150" } }); // olha a cada 150 ms, e não de hora em hora
    c = await stack.client();
  });
  after(async () => {
    if (stack) await stack.stop();
  });

  it("acha as rotinas que já estavam lá e, enquanto pergunta, não cria um backup vazio por cima dos bons", async () => {
    await waitFor(async () => (await app(c)).de_antes === "tinha", { what: "as rotinas de antes" });
    await waits(700);
    assert.deepEqual(zips(stack), []);
  });
  it("Agora não: some para a casa toda, não volta ao reabrir, e o backup da semana sai sozinho, só um", async () => {
    await put(c, { de_antes: null });
    await waitFor(() => zips(stack).length === 1, { what: "o backup da semana", timeout: 30000 });
    await waits(700);
    assert.equal(zips(stack).length, 1);
    const data = readZip(fs.readFileSync(path.join(stack.dirs.share, "cronologia", zips(stack)[0]))).find((f) => f.name === "cronologia.json");
    assert.ok(JSON.parse(data.data).app, "o mesmo arquivo do Criar backup");
    await stack.reabrirApp();
    c = await stack.client();
    await waits(500);
    assert.equal("de_antes" in (await app(c)), false);
  });
  it("desligado, nenhum; ligado de novo, na hora", async () => {
    assert.equal((await put(c, { backup_auto: false })).app.backup_auto, false);
    fs.rmSync(path.join(stack.dirs.share, "cronologia", zips(stack)[0]));
    await waits(600);
    assert.deepEqual(zips(stack), []);
    assert.equal("backup_auto" in (await put(c, { backup_auto: true })).app, false);
    await waitFor(() => zips(stack).length === 1, { what: "o backup, ao ligar", timeout: 30000 });
  });
});

describe("CR-R46: o que encerra a pergunta e quem nunca a vê", () => {
  it("o primeiro Feito encerra", async () => {
    const stack = await startStack();
    try {
      const c = await stack.client();
      await waitFor(async () => (await app(c)).de_antes === "tinha", { what: "as rotinas de antes" });
      const evs = await (await fetch(`${stack.ha}/api/calendars/calendar.casa?start=${day(0)}T00:00:00-03:00&end=${day(1)}T00:00:00-03:00`, { headers: { authorization: "Bearer dev" } })).json();
      const waterPlants = evs.find((e) => e.summary === "Regar as plantas");
      const ini = waterPlants.start.dateTime || waterPlants.start.date || waterPlants.start;
      await c.call("cronologia/check/set", { key: `calendar.casa|${waterPlants.uid}|${waterPlants.recurrence_id || ini}`, done: true, kind: "rotina" });
      await waitFor(async () => !("de_antes" in (await app(c))), { what: "a pergunta encerrada" });
    } finally {
      await stack.stop();
    }
  });
  it("o calendário que chega depois de o app abrir é olhado logo, e não só na volta de 6 em 6 horas, e as telas abertas ficam sabendo", async () => {
    const stack = await startStack({ fakeEnv: { FAKE_NO_CALENDARS: "1" }, ready: /ouvindo na porta/ });
    try {
      const c = await stack.client();
      await waitFor(async () => (await app(c)).de_antes === "ver", { what: "o CronologIA aberto" });
      const screenList = [];
      await c.subscribe("cronologia/prefs/subscribe", {}, (p) => screenList.push(p.app.de_antes));
      await waits(1000);
      await fetch(`${stack.ha}/dev/calendario`, { method: "POST", body: JSON.stringify({ id: "calendar.casa" }) });
      await waitFor(() => screenList.at(-1) === "tinha", { what: "as rotinas do calendário novo, na tela aberta", timeout: 15000 });
      assert.equal((await app(c)).de_antes, "tinha");
    } finally {
      await stack.stop();
    }
  });
  it("quem começa aqui: a primeira rotina criada no app não vira uma casa de antes", async () => {
    const stack = await startStack({ fakeEnv: { FAKE_NO_CALENDARS: "1" }, ready: /ouvindo na porta/ });
    try {
      const c = await stack.client();
      assert.equal((await app(c)).de_antes, "ver");
      await assert.rejects(c.call("calendar/event/create", { entity_id: "calendar.casa", event: { summary: "Tirar o lixo", start: day(0), end: day(1), description: "#rotina" } }));
      assert.equal("de_antes" in (await app(c)), false);
    } finally {
      await stack.stop();
    }
  });
  it("a casa que já tinha os dados aqui nunca vê; e o Restaurar não traz a pergunta", async () => {
    const stack = await startStack({ data: { app: { week_start: 0, people: { Ana: { cor: "rosa" } } } } });
    try {
      const c = await stack.client();
      await waits(1200);
      assert.equal("de_antes" in (await app(c)), false);
      const { name } = await c.call("cronologia/backups/create");
      await put(c, { de_antes: "tinha" });
      await c.call("cronologia/backups/restore", { name });
      const a = await app(c);
      assert.deepEqual([a.de_antes, a.week_start], [undefined, 0]);
    } finally {
      await stack.stop();
    }
  });
});

describe("CR-R42: um calendário que não responde", () => {
  it("espera ele voltar, em vez de guardar um backup pela metade; e, se não volta, cria dizendo qual ficou de fora", async () => {
    const stack = await startStack({ data: { app: { people: { Ana: { cor: "rosa" } } } }, env: { CRONOLOGIA_BACKUP_MS: "400" } });
    try {
      await waitFor(() => zips(stack).length === 1, { what: "o backup da semana", timeout: 30000 });
      const f = path.join(stack.dirs.share, "cronologia", zips(stack)[0]);
      await stack.falhas({ rest: ["calendar.casa"] });
      fs.rmSync(f);
      await waits(2000);
      assert.deepEqual(zips(stack), [], "esperando a Casa responder");
      await waitFor(() => zips(stack).length === 1, { what: "o backup sem a Casa", timeout: 40000 });
      const zip = readZip(fs.readFileSync(path.join(stack.dirs.share, "cronologia", zips(stack)[0])));
      assert.deepEqual(JSON.parse(zip.find((x) => x.name === "cronologia.json").data).calendarios_fora, ["Casa"]);
    } finally {
      await stack.stop();
    }
  });
});

describe("CR-R42: pouco espaço livre na pasta share", () => {
  it("espera, e a lista dos backups diz; o Criar backup do botão continua valendo", async () => {
    const stack = await startStack({ data: { app: { people: { Ana: { cor: "rosa" } } } }, env: { CRONOLOGIA_BACKUP_MS: "150", CRONOLOGIA_LIVRE: "1999999999" } });
    try {
      const c = await stack.client();
      await waits(700);
      await put(c, { backup_auto: true });
      assert.deepEqual(zips(stack), [], "nem ao abrir, nem de hora em hora, nem ao ligar");
      assert.equal((await c.call("cronologia/backups/list")).sem_espaco, true);
      await c.call("cronologia/backups/create");
      assert.equal(zips(stack).length, 1);
    } finally {
      await stack.stop();
    }
  });
});

describe("a Ordem dos cartões do Relatório, no PDF", () => {
  it("segue a ordem e os escondidos guardados na casa", async () => {
    const stack = await startStack({ data: { app: { people: { Ana: { cor: "rosa" } } } } });
    try {
      const c = await stack.client();
      const pdf = async () => Buffer.from(await (await fetch(`${stack.url}/api/relatorio.pdf?periodo=30d`)).arrayBuffer());
      const before = await pdf();
      const where = (b, t) => b.indexOf(Buffer.from(t));
      assert.ok(where(before, "Tudo na agenda") > 0 && where(before, "Doses de rem") > where(before, "Tudo na agenda"));
      await put(c, { relatorio_ordem: ["doses", "resumo"], relatorio_ocultos: ["quem"] });
      const after = await pdf();
      assert.ok(where(after, "Doses de rem") > 0 && where(after, "Doses de rem") < where(after, "Tudo na agenda"));
      assert.equal(where(after, "Quem faz o qu"), -1);
    } finally {
      await stack.stop();
    }
  });
});

describe("CR-R47: a conta do GerencIA paga num dia que já passou", () => {
  let server;
  let stack;
  let c;
  const requests = [];
  before(async () => {
    server = http.createServer((req, res) => {
      const parts = [];
      req.on("data", (x) => parts.push(x));
      req.on("end", () => {
        if (req.method === "POST") requests.push([req.url, JSON.parse(Buffer.concat(parts).toString())]);
        res.writeHead(200, { "content-type": "application/json" });
        res.end(JSON.stringify(req.url.startsWith("/api/integracao/contas") ? { versao: "1.199.0", contas: [{ id: "luz", descricao: "Luz", valor: 231.4, vencimento: day(2), pago: false }], categorias: [] } : { ok: true }));
      });
    });
    await new Promise((r) => server.listen(0, "127.0.0.1", r));
    stack = await startStack({ share: { "gerencia/integracao.json": { url: `http://127.0.0.1:${server.address().port}`, chave: "segredo", paga_com_data: true, paga_sem_prazo: true } }, data: { app: { gerencia_on: true } } });
    c = await stack.client();
  });
  after(async () => {
    if (stack) await stack.stop();
    if (server) server.close();
  });
  it("o dia vai no pedido, qualquer dia até hoje; fora disso, nem chega lá", async () => {
    const h = await stack.home(c);
    const ix = await h.wait((x) => x.gerencia && x.gerencia.ligado, "as contas do GerencIA");
    assert.equal(ix.gerencia.paga_com_data, true);
    await c.call("cronologia/contas/pagar", { conta: "luz", data: day(-3) });
    await c.call("cronologia/contas/pagar", { conta: "luz" });
    await c.call("cronologia/contas/pagar", { conta: "luz", data: day(-200) });
    for (const data of [day(1), "ontem"]) await assert.rejects(c.call("cronologia/contas/pagar", { conta: "luz", data }), { code: "invalid_format", message: "O dia do pagamento é hoje ou um dia que já passou." }, data);
    await c.call("cronologia/contas/desfazer", { conta: "luz", data: day(-3) });
    assert.deepEqual(requests, [["/api/integracao/pagar", { id: "luz", data: day(-3) }], ["/api/integracao/pagar", { id: "luz" }], ["/api/integracao/pagar", { id: "luz", data: day(-200) }], ["/api/integracao/desfazer", { id: "luz" }]]);
  });
});
