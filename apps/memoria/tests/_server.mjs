// O servidor de verdade com o Home Assistant de mentira (dev/fake-ha.mjs: a Ana é u-ana, o Beto é u-beto), para os testes:
// ligar(dados) abre os dois numa pasta nova; tela(usuario) é uma tela aberta (pede e ouve os avisos; pede.ws é a ligação). fechar() no fim.
import { spawn } from "node:child_process";
import fs from "node:fs";
import net from "node:net";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { ROOT, tmpDir } from "./_helpers.mjs";

const openItems = [];
const port = () =>
  new Promise((ok) => {
    const s = net.createServer();
    s.listen(0, "127.0.0.1", () => {
      const { port } = s.address();
      s.close(() => ok(port));
    });
  });

function open(file, env, isReady) {
  const cleaned = { ...process.env };
  for (const k of ["SUPERVISOR_TOKEN", "NODE_TEST_CONTEXT", "NODE_OPTIONS"]) delete cleaned[k];
  // no Windows, o kill encerra na hora: o app recebe o SIGTERM pelo canal de mensagens (_windows-signal.mjs)
  const channel = process.platform === "win32" && file.endsWith("server.js");
  const p = spawn(process.execPath, [...(channel ? ["--import", pathToFileURL(path.join(ROOT, "tests/_windows-signal.mjs")).href] : []), path.join(ROOT, file)], { cwd: ROOT, env: { ...cleaned, ...env }, stdio: ["ignore", "pipe", "pipe", ...(channel ? ["ipc"] : [])] });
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

/** Os dados (um objeto) numa pasta nova, ou a pasta de antes (dir): {dir, share, url, tela, para}. */
export async function enable(data, { dir = tmpDir("memoria-serv-"), env = {} } = {}) {
  fs.mkdirSync(path.join(dir, "media"), { recursive: true });
  if (data) fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify(data));
  const [ha, portNumber] = [await port(), await port()];
  const share = path.join(dir, "share", "memoria");
  const homeHa = await open("dev/fake-ha.mjs", { FAKE_HA_PORT: String(ha), FAKE_HA_TOKEN: "dev", FAKE_MEDIA_DIR: path.join(dir, "media") }, /fake Home Assistant on/);
  const app = await open(
    "rootfs/app/server.js",
    { MEMORIA_DEV: "1", PORT: String(portNumber), HA_WS_URL: `ws://127.0.0.1:${ha}/api/websocket`, HA_REST_URL: `http://127.0.0.1:${ha}/api`, HA_TOKEN: "dev", DATA_DIR: dir, SHARE_DIR: share, MEDIA_DIR: path.join(dir, "media"), TABELAS_URL: "http://127.0.0.1:9/tables", ...env },
    /ouvindo na porta/,
  );
  const screen = async (user = "") => {
    const ws = new WebSocket(`ws://127.0.0.1:${portNumber}/ws`, user ? { headers: { "x-remote-user-id": user } } : undefined);
    await new Promise((ok, failed) => ((ws.onopen = ok), (ws.onerror = failed)));
    const waits = new Map();
    let n = 0;
    const asks = (kind, rest = {}) =>
      new Promise((ok, failed) => {
        waits.set(++n, { ok, falhou: failed });
        ws.send(JSON.stringify({ id: n, type: `memoria/${kind}`, ...rest }));
      });
    asks.avisos = [];
    asks.ws = ws;
    ws.onmessage = (m) => {
      const msg = JSON.parse(m.data);
      if (msg.type === "event") asks.avisos.push(msg.event);
      const p = waits.get(msg.id);
      if (msg.type !== "result" || !p) return;
      if (msg.success) p.ok(msg.result);
      else p.falhou(Object.assign(new Error(msg.error.message), { code: msg.error.code }));
    };
    await asks("subscribe");
    // o nome da pessoa só chega com o Home Assistant conectado, que com o computador cheio demora: espera, para o teste não depender da pressa
    for (const end = Date.now() + 8000; user && Date.now() < end && !(await asks("people")).person; ) await new Promise((r) => setTimeout(r, 25));
    return asks;
  };
  /** Fecha só este servidor (o app grava ao sair) e espera ele acabar. */
  const to = () =>
    new Promise((ok) => {
      homeHa.kill("SIGKILL");
      app.once("exit", ok);
      app.kill("SIGKILL");
    });
  /** O Home Assistant cai, e o app fica. */
  const noHa = () => new Promise((ok) => (homeHa.once("exit", ok), homeHa.kill("SIGKILL")));
  return { dir, share, url: `http://127.0.0.1:${portNumber}`, ha: `http://127.0.0.1:${ha}/api`, tela: screen, para: to, semHa: noHa };
}

/** Fecha tudo. O app sai pelo SIGTERM, como no Home Assistant: grava o que tem e deixa a medida da cobertura; o que não sai em 3 s é morto. */
export const close = () =>
  Promise.all(openItems.splice(0).map((p) => new Promise((ok) => {
    if (p.exitCode !== null || p.signalCode) return ok();
    const end = setTimeout(() => p.kill("SIGKILL"), 3000);
    p.once("exit", () => (clearTimeout(end), ok()));
    if (p.connected) p.send("SIGTERM");
    else p.kill(p.spawnfile && /server\.js$/.test(p.spawnargs.at(-1)) ? "SIGTERM" : "SIGKILL");
  })));

/** Espera fn() dar algo (os avisos e as gravações chegam logo depois da resposta). */
export async function until(fn, ms = 5000) {
  const end = Date.now() + ms;
  for (;;) {
    const v = fn();
    if (v) return v;
    if (Date.now() > end) throw new Error("não chegou a tempo");
    await new Promise((ok) => setTimeout(ok, 25));
  }
}
