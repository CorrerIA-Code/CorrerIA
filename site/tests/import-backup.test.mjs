// O backup do Home Assistant que vira os dados do site: o formato é o do Supervisor (um .tar com um .tar.gz por app, e a pasta data dentro).
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { Readable } from "node:stream";
import { test } from "node:test";
import { gzipSync } from "node:zlib";
import { readTar } from "../app/lib/tar.js";
import { program, bring } from "../app/import-backup.js";

const octal = (n, t) => `${n.toString(8).padStart(t - 1, "0")}\0`;
function header(name, dimension, kind, { modo: mode = 0o644, antes: before = "", magico: magic = "ustar\x0000" } = {}) {
  const h = Buffer.alloc(512);
  h.write(name, 0, 100);
  h.write(octal(mode, 8), 100);
  h.write(typeof dimension === "string" ? dimension : octal(dimension, 12), 124, "latin1");
  h.write(octal(1766800000, 12), 136);
  h.write("        ", 148);
  h.write(kind, 156);
  h.write(magic, 257, "latin1");
  h.write(before, 345);
  h.write(`${h.reduce((s, x) => s + x, 0).toString(8).padStart(6, "0")}\0 `, 148);
  return h;
}
const full = (b) => Buffer.concat([b, Buffer.alloc((512 - (b.length % 512)) % 512)]);
/** Um .tar com [nome, texto (null: pasta), {tipo}]; nome comprido ou com acento vai no pax, como o Python faz. */
function tar(...l) {
  const p = [];
  for (const [name, inside, o = {}] of l) {
    const b = Buffer.from(inside ?? "");
    let short = name;
    if (Buffer.byteLength(name) > 99 || /[^\x20-\x7e]/.test(name)) {
      const pair = ` path=${name}\n`;
      let n = Buffer.byteLength(pair) + 2;
      while (Buffer.byteLength(`${n}${pair}`) !== n) n++;
      const x = Buffer.from(`${n}${pair}`);
      p.push(header("PaxHeader", x.length, "x"), full(x));
      short = "curto";
    }
    p.push(header(short, b.length, o.tipo || (inside === null ? "5" : "0"), o), full(b));
  }
  return Buffer.concat([...p, Buffer.alloc(1024)]);
}
const app = (...l) => gzipSync(tar(["./addon.json", "{}"], ["data", null], ...l));

function home(...chunks) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "trazer-")), data = path.join(root, "dados"), backup = path.join(root, "backup");
  fs.mkdirSync(backup);
  if (chunks.length) fs.writeFileSync(path.join(backup, "casa.tar"), tar(...chunks));
  const said = [];
  return { dados: data, backup, disse: said, ler: (...p) => fs.readFileSync(path.join(data, ...p), "utf8"), exists: (...p) => fs.existsSync(path.join(data, ...p)),
    run: (...a) => program(a, { SITE_PASTA: data, SITE_BACKUP: backup }, (t) => said.push(t)), fim: () => fs.rmSync(root, { recursive: true, force: true }) };
}
const INFO = ["./backup.json", JSON.stringify({ slug: "abc", addons: [{ slug: "a1b2c3d4_ofertas_do_bairro", version: "1.170.0" }] })];

test("cada app vai para a pasta dele, com o que a share tem dos 8; o resto do Home Assistant fica de fora", async (t) => {
  const longText = `data/anexos/${"pasta-comprida/".repeat(9)}Lição da Ana.txt`;
  const c = home(["./a1b2c3d4_ofertas_do_bairro.tar.gz", app(["data/lista.json", '["café"]'], [longText, "oi"], ["data/chrome", null], ["data/chrome/Trava", "", { tipo: "2" }])],
    ["./core_mosquitto.tar.gz", app(["data/segredo", "x"])], ["./local_gerencia.tar", tar(["data/options.json", '{"a":1}'], ["data/um", "1", { antes: "" }])],
    ["./share.tar.gz", gzipSync(tar([".", null], ["./economia", null], ["./economia/acesso.json", "{}"], ["./familia/memoria_ia.json", "[]"], ["./cameras/dia.mp4", "video"]))], ["./homeassistant.tar.gz", "cifrado"], INFO);
  t.after(c.fim);
  assert.equal(await c.run(), 0, c.disse.join("\n"));
  assert.equal(c.ler("economia", "lista.json"), '["café"]');
  assert.equal(c.ler("economia", ...longText.split("/").slice(1)), "oi", "o nome comprido e com acento");
  assert.equal(fs.statSync(path.join(c.dados, "economia", "lista.json")).mtimeMs, 1766800000000);
  assert.ok(!c.exists("economia", "chrome", "Trava"), "atalho não entra");
  assert.equal(c.ler("economia", "options.json"), "{}\n");
  assert.equal(c.ler("gerencia", "options.json"), '{"a":1}');
  assert.deepEqual(fs.readdirSync(path.join(c.dados, "share")).sort(), ["economia", "familia"]);
  assert.deepEqual(fs.readdirSync(c.dados).sort(), ["correria", "cronologia", "economia", "gerencia", "inventario", "media", "memoria", "odisseia", "resolvia", "share", "site"]);
  assert.match(c.disse.join("\n"), /EconomIA 1\.170\.0: 2 arquivos, 1 KB\n {2}|GerencIA: 2 arquivos/);
  assert.match(c.disse.join("\n"), /começam vazios: CorrerIA, CronologIA, ResolvIA, MemorIA, InventarIA, OdisseIA\./);
});

test("com dados no site, só com --de-novo, e os de antes ficam guardados", async (t) => {
  const c = home(["./x_resolvia.tar.gz", app(["data/tarefas.json", "novas"])], ["./share.tar.gz", gzipSync(tar(["./resolvia/a", "nova"]))]);
  t.after(c.fim);
  fs.mkdirSync(path.join(c.dados, "resolvia"), { recursive: true });
  fs.writeFileSync(path.join(c.dados, "resolvia", "tarefas.json"), "de antes");
  fs.mkdirSync(path.join(c.dados, "memoria"));
  fs.writeFileSync(path.join(c.dados, "memoria", "folhas.json"), "as folhas");
  assert.equal(await c.run("casa.tar"), 1);
  assert.match(c.disse.at(-1), /já tem dados.*--de-novo/);
  assert.equal(c.ler("resolvia", "tarefas.json"), "de antes");
  const r = await bring({ raiz: c.dados, arquivo: path.join(c.backup, "casa.tar"), deNovo: true, agora: new Date(2026, 11, 28, 9, 5, 7) });
  assert.equal(r.antes, "antes-2026-12-28-090507");
  assert.deepEqual([c.ler("resolvia", "tarefas.json"), c.ler(r.antes, "resolvia", "tarefas.json"), c.ler("memoria", "folhas.json")], ["novas", "de antes", "as folhas"], "o app que não está no backup fica como está");
  assert.equal(await c.run("--de-novo"), 0);
  assert.match(c.disse.join("\n"), /Os dados de antes estão em dados\/antes-/);
  assert.match(c.disse.join("\n"), /continuam como estavam: MemorIA\.\n.*começam vazios: CorrerIA, CronologIA, GerencIA, InventarIA, EconomIA, OdisseIA\./, "o MemorIA, que tinha dados aqui, não começa vazio");
});

test("um backup que não serve diz por quê, e nada muda", async (t) => {
  const cases = [
    [[], /nenhum arquivo \.tar na pasta backup/],
    [[INFO], /não tem nenhum dos 8 módulos/],
    [[["./x_resolvia.tar.gz", `SecureTar\x02${"\0".repeat(600)}`]], /protegido por senha/],
    [[["./x_resolvia.tar.gz", app(["data/a", "1"])], ["./y_resolvia.tar.gz", app()]], /tem dois ResolvIA/],
    [[["./x_resolvia.tar.gz", app(["data/../../fora", "1"])]], /nome de arquivo estranho/],
    [[["./x_resolvia.tar.gz", app(["data/a", "1"]).subarray(0, 60)]], /Não consegui ler o backup/],
    [[["./x_resolvia.tar.gz", gzipSync(Buffer.alloc(600, 7))]], /não é um arquivo \.tar/],
  ];
  for (const [chunks, says] of cases) {
    const c = home(...chunks);
    t.after(c.fim);
    assert.equal(await c.run(), 1);
    assert.match(c.disse.at(-1), says);
    assert.ok(!c.exists(".trazendo") && !c.exists("resolvia"), "nada pela metade");
  }
  const c = home(INFO);
  t.after(c.fim);
  assert.equal(await c.run("outro.tar"), 1);
  assert.match(c.disse.at(-1), /Não achei o arquivo outro\.tar/);
  fs.writeFileSync(path.join(c.backup, "casa.tar"), tar(INFO).subarray(0, 700));
  assert.equal(await c.run(), 1);
  assert.match(c.disse.at(-1), /acaba no meio/);
});

test("o .tar: os nomes compridos do ustar e do GNU, o tamanho enorme e o que não foi lido", async () => {
  const names = async (b, le = false) => {
    const r = [];
    for await (const e of readTar(Readable.from([b.subarray(0, 700), b.subarray(700)]))) r.push([e.nome, e.tipo, le ? Buffer.concat(await Array.fromAsync(e.corpo())).toString() : e.tamanho]);
    return r;
  };
  const gnu = "g".repeat(150);
  const b = Buffer.concat([header("fim.txt", 3, "0", { antes: "uma/pasta" }), full(Buffer.from("abc")), header("././@LongLink", 151, "L", { magico: "ustar  \0" }), full(Buffer.from(`${gnu}\0`)), header("curto", 1, "0", { magico: "ustar  \0" }), full(Buffer.from("z")),
    header("g", 5, "g"), full(Buffer.from("lixo.")), header("grande", `\x80${"\0".repeat(9)}\x02\x01`, "0"), full(Buffer.alloc(513, 65)), Buffer.alloc(512)]);
  assert.deepEqual(await names(b), [["uma/pasta/fim.txt", "arquivo", 3], [gnu, "arquivo", 1], ["grande", "arquivo", 513]]);
  assert.deepEqual((await names(b, true)).map((x) => x[2].length), [3, 1, 513]);
});
