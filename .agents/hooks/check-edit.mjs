// Hook do Claude (PostToolUse em Edit e Write): confere o arquivo que acabou de mudar, e só ele. Um erro de digitação aparece na hora, e não na publicação.
// Python: se abre. JavaScript: o eslint. JSON: se abre. O que a pessoa lê: a conferência da escrita (tools/writing.py).
// Saída 2 = o que achou, no stderr, vai para o Claude; a edição já está feita. O que não dá para conferir passa (saída 0). Só módulos do Node.
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";

const PYTHON = process.platform === "win32" ? "python" : "python3";
const COMPILES = "import ast,sys;p=sys.argv[1];ast.parse(open(p,encoding='utf-8').read(),p)";
// a cópia de trabalho do arquivo, e não a do hook: a conversa pode ter começado numa pasta de cima
const rootOf = (folder) => existsSync(join(folder, "tools", "writing.py")) ? folder : dirname(folder) === folder ? "" : rootOf(dirname(folder));
const run = (command, args) => {
  const r = spawnSync(command, args, { cwd: ROOT, encoding: "utf8", timeout: 15000, env: { ...process.env, PYTHONUTF8: "1" } });
  return r.error || r.status === null ? "" : r.status ? `${r.stdout}${r.stderr}`.trim() : "";
};

let path = "";
try { path = resolve(String(JSON.parse(readFileSync(0, "utf8")).tool_input.file_path || "")); } catch { process.exit(0); }
const ROOT = existsSync(path) ? rootOf(dirname(path)) : "";
if (!ROOT) process.exit(0);
const inside = relative(ROOT, path).replaceAll("\\", "/");

const found = [];
if (path.endsWith(".py")) found.push(run(PYTHON, ["-c", COMPILES, path]).split("\n").slice(-4).join("\n"));
const eslint = join(ROOT, "node_modules", "eslint", "bin", "eslint.js");
if (/\.m?js$/.test(path) && existsSync(eslint)) found.push(run(process.execPath, [eslint, "--quiet", "--no-warn-ignored", path]));
if (path.endsWith(".json")) { try { JSON.parse(readFileSync(path, "utf8")); } catch (e) { found.push(`${inside}: ${e.message}`); } }
if (/\.(m?js|py|md)$/.test(path)) found.push(run(PYTHON, [join(ROOT, "tools", "writing.py"), path]));
const text = found.filter(Boolean).join("\n").slice(0, 3000);
if (text) { process.stderr.write(`${text}\n`); process.exit(2); }
