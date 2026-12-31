// As novidades da versão, no Sobre: o que o CHANGELOG.md diz da versão que está rodando e das de antes. Este arquivo é igual nos apps em Node da
// família; o dos apps em Python é o release_notes.py, com a mesma leitura. Na imagem, o CHANGELOG.md fica ao lado do server.js (o
// Dockerfile copia); no repositório, ao lado do config.yaml.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const ALL_PLACES = [path.join(HERE, "..", "CHANGELOG.md"), path.join(HERE, "..", "..", "..", "CHANGELOG.md")];
export const HOW_MANY_LIST = 6; // a que está rodando e as cinco de antes

/** Uma linha só, sem as crases e com o nome de cada link; o **negrito** fica, para a tela. O R$ não se separa do número no fim da linha. */
const clean = (t) =>
  t
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/`/g, "")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/\$ (?=[-−]?\d)/g, "$\u00a0");

/** [{versao: "1.2.3", itens: ["**Nome**: o que mudou"]}], da mais nova para a mais velha. */
export function separate(text, howManyOf = HOW_MANY_LIST) {
  const versions = [];
  let isOpen = false;
  for (const row of String(text || "").split(/\r?\n/)) {
    const v = /^##\s+(\d[\d.]*)/.exec(row);
    if (v) {
      if (versions.length === howManyOf) break;
      versions.push({ versao: v[1], itens: [] });
    } else if (versions.length && row.trim()) {
      const { itens: items } = versions.at(-1);
      const item = /^\s*[-*]\s+(.*)$/.exec(row);
      if (item || !isOpen) items.push(item ? item[1] : row);
      else items[items.length - 1] += ` ${row}`; // a linha quebrada continua o item
    }
    isOpen = !!(versions.length && row.trim() && !row.startsWith("##"));
  }
  return versions.map((v) => ({ ...v, itens: v.itens.map(clean).filter(Boolean) })).filter((v) => v.itens.length);
}

/** As versões do CHANGELOG.md; [] sem o arquivo: o cartão não aparece. */
export function read(places = ALL_PLACES, howManyOf = HOW_MANY_LIST) {
  for (const file of places) {
    try {
      return separate(fs.readFileSync(file, "utf8"), howManyOf);
    } catch {
      /* o próximo lugar */
    }
  }
  return [];
}
