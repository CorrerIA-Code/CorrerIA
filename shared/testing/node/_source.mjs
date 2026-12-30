// O node:fs dos testes que leem o código do app como texto. Uma tela ou um servidor dividido em vários arquivos é lido pelo nome
// do assunto: o _source.json diz quais arquivos fazem um «styles.js» ou um «server.js», e eles vêm juntos, na ordem. Um nome sem
// a pasta é procurado, e a lista de frontend/src traz também o que está dentro das pastas. O resto é o node:fs de sempre.
import nodeFs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export * from "node:fs";

const APP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
/** A pasta do app: «resolvia», «cronologia» ou «memoria». */
export const APP_NAME = path.basename(APP);
const ROOTS = ["frontend/src", "rootfs/app"];
const PARTS = JSON.parse(nodeFs.readFileSync(path.join(APP, "tests", "_source.json"), "utf8"));

const relative = (f) => {
  const p = f instanceof URL || /^file:/.test(String(f)) ? fileURLToPath(f) : typeof f === "string" ? f : "";
  return p ? path.relative(APP, path.resolve(p)).replaceAll("\\", "/") : "";
};
const rootOf = (rel) => ROOTS.find((r) => rel === r || rel.startsWith(`${r}/`));

/** Os .js de uma pasta do código, também os de dentro das pastas dela: «core/keys.js». */
function itemList(dir) {
  return nodeFs
    .readdirSync(path.join(APP, dir), { withFileTypes: true })
    .flatMap((e) => (e.isDirectory() ? (/^(www|vendor|fonts|node_modules)$/.test(e.name) ? [] : itemList(`${dir}/${e.name}`).map((f) => `${e.name}/${f}`)) : e.name.endsWith(".js") ? [e.name] : []));
}
const allLists = new Map();
const allItems = (root) => {
  if (!allLists.has(root)) allLists.set(root, itemList(root));
  return allLists.get(root);
};

/** Os arquivos que fazem um nome: as partes dele, ele mesmo ou o único com esse nome em outra pasta. */
export function partsOf(rel) {
  const root = rootOf(rel);
  if (!root || !/\.js$/.test(rel)) return null;
  if (PARTS[rel]) return PARTS[rel];
  if (nodeFs.existsSync(path.join(APP, rel))) return [rel];
  const name = path.posix.basename(rel);
  const [splitUp] = Object.keys(PARTS).filter((k) => k.startsWith(root) && path.posix.basename(k) === name);
  if (splitUp) return PARTS[splitUp];
  const findings = allItems(root).filter((f) => path.posix.basename(f) === name);
  if (findings.length > 1) throw new Error(`${name}: há ${findings.length} com esse nome (${findings.join(", ")}). Diga a pasta.`);
  return findings.length ? [`${root}/${findings[0]}`] : null;
}

/** Um CSS dividido é um só: de cada parte, só o que está dentro do css`…`. */
const soCss = (text) => {
  const src = text.search(/css`\n/);
  return src < 0 ? text : text.slice(src + 5, text.lastIndexOf("`;"));
};
const asText = (options) => /^utf-?8$/i.test(typeof options === "string" ? options : (options && options.encoding) || "");

export function readFileSync(f, options) {
  const parts = asText(options) && partsOf(relative(f));
  if (!parts) return nodeFs.readFileSync(f, options);
  const texts = parts.map((p) => nodeFs.readFileSync(path.join(APP, p), "utf8").replaceAll("\r\n", "\n"));
  return (parts.length > 1 && parts.every((p) => p.includes("/styles/")) ? texts.map(soCss) : texts).join("\n");
}

export function readdirSync(dir, options) {
  const rel = relative(dir).replace(/\/$/, "");
  return !options && ROOTS.includes(rel) ? [...allItems(rel)] : nodeFs.readdirSync(dir, options);
}

export default { ...nodeFs, readFileSync, readdirSync };
