// A hora escolhida (.github/scripts/clock.sh) outra vez antes de cada arquivo de teste do Node, um arquivo de cada vez: o relógio é o da máquina inteira.
// Entra pelo NODE_OPTIONS=--import. Nos testes em Python, quem faz isso é o sitecustomize.py, ao lado.
import { execFileSync } from "node:child_process";
import { readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { isMainThread } from "node:worker_threads";

const TURN = "/tmp/clock-turn"; // de quem é a vez: o número do processo
const QUICK = "4"; // os de servidor acabam logo: começam mais perto da hora escolhida do que um visual

function alive() {
  try {
    process.kill(Number(readFileSync(TURN, "utf8")), 0);
    return true;
  } catch {
    return false;
  }
}

if (isMainThread && process.env.NODE_TEST_CONTEXT && /\.test\.mjs$/.test(process.argv[1] || "")) {
  for (;;) {
    try {
      writeFileSync(TURN, String(process.pid), { flag: "wx" });
      break;
    } catch {
      if (!alive()) rmSync(TURN, { force: true });
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 50);
    }
  }
  process.on("exit", () => rmSync(TURN, { force: true }));
  execFileSync("bash", [fileURLToPath(new URL("../../.github/scripts/clock.sh", import.meta.url)), "again", QUICK], { stdio: "ignore" });
}
