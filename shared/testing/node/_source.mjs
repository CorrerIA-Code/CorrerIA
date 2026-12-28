// O node:fs dos testes que leem o código do app como texto. Uma tela ou um servidor dividido em vários arquivos é lido pelo nome
// do assunto: o _source.json diz quais arquivos fazem um «styles.js» ou um «server.js», e eles vêm juntos, na ordem. Um nome sem
// a pasta é procurado, e a lista de frontend/src traz também o que está dentro das pastas. O resto é o node:fs de sempre.
import nodeFs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export * from "node:fs";

const APP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
/** A pasta do app: «resolvia», «cronologia» ou «memoria». */
export const APP_NOME = path.basename(APP);
const RAIZES = ["frontend/src", "rootfs/app"];
const PARTES = JSON.parse(nodeFs.readFileSync(path.join(APP, "tests", "_source.json"), "utf8"));

const relativo = (f) => {
  const p = f instanceof URL || /^file:/.test(String(f)) ? fileURLToPath(f) : typeof f === "string" ? f : "";
  return p ? path.relative(APP, path.resolve(p)).replaceAll("\\", "/") : "";
};
const raizDe = (rel) => RAIZES.find((r) => rel === r || rel.startsWith(`${r}/`));

/** Os .js de uma pasta do código, também os de dentro das pastas dela: «core/keys.js». */
function lista(dir) {
  return nodeFs
    .readdirSync(path.join(APP, dir), { withFileTypes: true })
    .flatMap((e) => (e.isDirectory() ? (/^(www|vendor|fonts|node_modules)$/.test(e.name) ? [] : lista(`${dir}/${e.name}`).map((f) => `${e.name}/${f}`)) : e.name.endsWith(".js") ? [e.name] : []));
}
const listas = new Map();
const todos = (raiz) => {
  if (!listas.has(raiz)) listas.set(raiz, lista(raiz));
  return listas.get(raiz);
};

/** Os arquivos que fazem um nome: as partes dele, ele mesmo ou o único com esse nome em outra pasta. */
export function partesDe(rel) {
  const raiz = raizDe(rel);
  if (!raiz || !/\.js$/.test(rel)) return null;
  if (PARTES[rel]) return PARTES[rel];
  if (nodeFs.existsSync(path.join(APP, rel))) return [rel];
  const nome = path.posix.basename(rel);
  const [dividido] = Object.keys(PARTES).filter((k) => k.startsWith(raiz) && path.posix.basename(k) === nome);
  if (dividido) return PARTES[dividido];
  const achados = todos(raiz).filter((f) => path.posix.basename(f) === nome);
  if (achados.length > 1) throw new Error(`${nome}: há ${achados.length} com esse nome (${achados.join(", ")}). Diga a pasta.`);
  return achados.length ? [`${raiz}/${achados[0]}`] : null;
}

/** Um CSS dividido é um só: de cada parte, só o que está dentro do css`…`. */
const soCss = (texto) => {
  const de = texto.search(/css`\n/);
  return de < 0 ? texto : texto.slice(de + 5, texto.lastIndexOf("`;"));
};
const emTexto = (opcoes) => /^utf-?8$/i.test(typeof opcoes === "string" ? opcoes : (opcoes && opcoes.encoding) || "");

export function readFileSync(f, opcoes) {
  const partes = emTexto(opcoes) && partesDe(relativo(f));
  if (!partes) return nodeFs.readFileSync(f, opcoes);
  const textos = partes.map((p) => nodeFs.readFileSync(path.join(APP, p), "utf8").replaceAll("\r\n", "\n"));
  return (partes.length > 1 && partes.every((p) => p.includes("/styles/")) ? textos.map(soCss) : textos).join("\n");
}

export function readdirSync(dir, opcoes) {
  const rel = relativo(dir).replace(/\/$/, "");
  return !opcoes && RAIZES.includes(rel) ? [...todos(rel)] : nodeFs.readdirSync(dir, opcoes);
}

export default { ...nodeFs, readFileSync, readdirSync };
