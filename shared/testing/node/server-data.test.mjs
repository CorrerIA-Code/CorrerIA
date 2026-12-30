// O servidor de verdade (com o Home Assistant de mentira do dev/) aberto com o arquivo dos dados estragado: o que as telas ouvem, o Entendi, o
// Exportar e o Criar backup recusados quando nenhuma versão abre, e o restaurar que traz a casa de volta. O mesmo arquivo no ResolvIA, no CronologIA
// e no MemorIA. Uma casa inventada.
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs, { APP_NAME } from "./_source.mjs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const name = APP_NAME;
const { Store } = await import("../rootfs/app/data/store.js");
// no app que já guarda no banco SQLite (data/tables.js), os dados estão nele; nos outros, no arquivo
const { appDatabase = null } = fs.existsSync(path.join(ROOT, "rootfs", "app", "data", "tables.js")) ? await import("../rootfs/app/data/tables.js") : {};
const { DID_NOT_OPEN } = await import("../rootfs/app/shared/data-notice.js");
const FILE_PATH = `${name}.json`;
const BAD = '{"cortado": [1, 2';
const base = fs.mkdtempSync(path.join(os.tmpdir(), `${name}-ruim-`));
const openItems = [];
let ha = 0;

const port = () =>
  new Promise((ok) => {
    const s = net.createServer();
    s.listen(0, "127.0.0.1", () => {
      const { port } = s.address();
      s.close(() => ok(port));
    });
  });

/** Um programa do Node, pronto quando escreve `pronto`. */
function open(file, env, isReady) {
  const cleaned = { ...process.env };
  for (const k of ["SUPERVISOR_TOKEN", "HA_TOKEN", "NODE_TEST_CONTEXT", "NODE_OPTIONS"]) delete cleaned[k];
  const p = spawn(process.execPath, [path.join(ROOT, file)], { cwd: ROOT, env: { ...cleaned, ...env }, stdio: ["ignore", "pipe", "pipe"] });
  openItems.push(p);
  return new Promise((ok, failed) => {
    let exit = "";
    const end = setTimeout(() => failed(new Error(`${file} não abriu:\n${exit}`)), 15000);
    const read = (d) => {
      exit += d;
      if (!isReady.test(exit)) return;
      clearTimeout(end);
      ok(p);
    };
    p.stdout.on("data", read);
    p.stderr.on("data", read);
  });
}

/** O app numa pasta com o arquivo dos dados estragado e as versões {nome: texto}. */
async function app(which, versions = {}) {
  const data = path.join(base, which);
  for (const d of ["versoes", "share", "media"]) fs.mkdirSync(path.join(data, d), { recursive: true });
  fs.writeFileSync(path.join(data, FILE_PATH), BAD);
  for (const [v, text] of Object.entries(versions)) fs.writeFileSync(path.join(data, "versoes", `${name}-${v}.json`), text);
  const portNumber = await port();
  await open(
    "rootfs/app/server.js",
    {
      [`${name.toUpperCase()}_DEV`]: "1",
      PORT: String(portNumber),
      HA_WS_URL: `ws://127.0.0.1:${ha}/api/websocket`,
      HA_REST_URL: `http://127.0.0.1:${ha}/api`,
      HA_TOKEN: "dev",
      BRASILAPI_URL: "http://127.0.0.1:9/api", // os feriados: nunca a BrasilAPI de verdade nos testes
      TABELAS_URL: "http://127.0.0.1:9/tables", // e as tabelas, as que vêm com o módulo
      DATA_DIR: data,
      SHARE_DIR: name === "memoria" ? path.join(data, "share", name) : path.join(data, "share"), // o MemorIA recebe já a pasta dele
      MEDIA_DIR: path.join(data, "media"),
    },
    /ouvindo na porta/,
  );
  return { dados: data, url: `http://127.0.0.1:${portNumber}`, telas: [] };
}

/** Uma tela aberta: o que ouviu dos dados e os pedidos dela. */
async function screen(a) {
  const ws = new WebSocket(`${a.url.replace("http", "ws")}/ws`);
  const heard = [];
  const waits = new Map();
  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.type === "dados") heard.push({ voltou: msg.voltou, nao_abriu: msg.nao_abriu, falha: msg.falha });
    else if (msg.type === "result" && waits.has(msg.id)) waits.get(msg.id)(msg);
  };
  await new Promise((ok, failed) => {
    ws.onopen = ok;
    ws.onerror = failed;
  });
  let n = 0;
  const asks = (kind, rest = {}) =>
    new Promise((ok) => {
      waits.set(++n, ok);
      ws.send(JSON.stringify({ id: n, type: `${name}/${kind}`, ...rest }));
    });
  a.telas.push(ws);
  return { ouviu: heard, pede: asks };
}

const until = async (fn) => {
  for (let i = 0; i < 200; i++) {
    if (fn()) return true;
    await new Promise((r) => setTimeout(r, 25));
  }
  return false;
};

/** O texto de uma casa boa. */
function goodHome() {
  const d = fs.mkdtempSync(path.join(base, "boa-"));
  const s = new Store(d, { info() {}, warn() {}, error() {}, debug() {} });
  s.flush({ version: false });
  return JSON.stringify(stored(d));
}
/** O que o app guardou nesta pasta; o arquivo estragado, null. */
function stored(d) {
  try {
    return appDatabase ? appDatabase(d, { info() {}, warn() {}, error() {} }).ler("dados") : JSON.parse(fs.readFileSync(path.join(d, FILE_PATH), "utf8"));
  } catch {
    return null;
  }
}

let cameBack;
let blank;
before(async () => {
  ha = await port();
  await open("dev/fake-ha.mjs", { FAKE_HA_PORT: String(ha), FAKE_HA_TOKEN: "dev", FAKE_MEDIA_DIR: base }, /fake Home Assistant on/);
  [cameBack, blank] = await Promise.all([app("voltou", { "20261222-221000-auto": goodHome() }), app("vazia", { "20261222-221000-auto": "{ cortada também" })]);
});
after(async () => {
  for (const a of [cameBack, blank]) for (const ws of (a && a.telas) || []) ws.close();
  await Promise.all(openItems.map((p) => new Promise((ok) => (p.exitCode != null ? ok() : (p.once("exit", ok), p.kill("SIGKILL"))))));
  fs.rmSync(base, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
});

describe("o servidor com o arquivo dos dados estragado", () => {
  it("voltou à última versão boa: cada tela ouve a data ao entrar, o Entendi de uma vale para todas, e o Exportar funciona", async () => {
    const ana = await screen(cameBack);
    const beto = await screen(cameBack);
    const at = new Date(2026, 11, 22, 22, 10).toISOString();
    assert.ok(await until(() => ana.ouviu.length && beto.ouviu.length));
    assert.deepEqual([ana.ouviu[0], beto.ouviu[0]], [{ voltou: at, nao_abriu: false, falha: "" }, { voltou: at, nao_abriu: false, falha: "" }]);
    assert.equal((await fetch(`${cameBack.url}/api/export/json`)).status, 200);
    assert.equal((await ana.pede("dados/entendi")).success, true);
    assert.ok(await until(() => beto.ouviu.length === 2));
    assert.deepEqual(beto.ouviu[1], { voltou: "", nao_abriu: false, falha: "" });
    const carla = await screen(cameBack);
    assert.equal((await carla.pede("versions/list")).success, true);
    assert.deepEqual(carla.ouviu, [], "quem abre depois não ouve mais nada");
  });

  it("nenhuma versão abre: o Exportar e o Criar backup não guardam a casa vazia, e um backup traz a casa de volta", async () => {
    const ana = await screen(blank);
    assert.ok(await until(() => ana.ouviu.length));
    assert.deepEqual(ana.ouviu, [{ voltou: "", nao_abriu: true, falha: "" }]);
    for (const fmt of ["json", "csv", "zip", ...(appDatabase ? ["banco"] : [])]) {
      const r = await fetch(`${blank.url}/api/export/${fmt}`);
      assert.deepEqual([r.status, (await r.json()).error], [502, DID_NOT_OPEN], fmt);
    }
    const create = await ana.pede("backups/create");
    assert.deepEqual([create.success, create.error && create.error.message], [false, DID_NOT_OPEN]);
    assert.equal(fs.readFileSync(path.join(blank.dados, FILE_PATH), "utf8"), BAD, "o arquivo ruim continua no lugar, inteiro");
    // um backup da pasta share, feito pelo app que voltou
    const done = await (await screen(cameBack)).pede("backups/create");
    assert.equal(done.success, true, JSON.stringify(done));
    const src = path.join(cameBack.dados, "share", name);
    const zip = fs.readdirSync(src).find((f) => f.endsWith(".zip"));
    fs.mkdirSync(path.join(blank.dados, "share", name), { recursive: true });
    fs.copyFileSync(path.join(src, zip), path.join(blank.dados, "share", name, zip));
    const back = await ana.pede("backups/restore", { name: zip });
    assert.equal(back.success, true, JSON.stringify(back));
    assert.ok(await until(() => ana.ouviu.length === 2));
    assert.deepEqual(ana.ouviu[1], { voltou: "", nao_abriu: false, falha: "" });
    assert.equal((await fetch(`${blank.url}/api/export/json`)).status, 200);
    assert.ok(await until(() => stored(blank.dados)));
    assert.equal(fs.readdirSync(blank.dados).filter((f) => f.startsWith(`${FILE_PATH}.ilegivel-`)).length, 1);
  });
});
