// Exports, backups in the share folder, imports and the list of versions,
// the same set the other apps (InventarIA, GerencIA) offer in "Dados".
import path from "node:path";
import { zipStream, openZip, source } from "../shared/zip.js";
import { linksToText, PHOTO_ID } from "../helpers/links.js";
import { BackupFolder, csvCell, dateTime, fileStamp, listVersions as versions, MAX_OPEN, MAX_DATA, notABackup, readVersion as version, safeName, versionRe } from "../shared/backup-files.js";

export { fileStamp };
export { MAX_BACKUPS, receiveFile } from "../shared/backup-files.js";

export const APP = { nome: "MemorIA", chave: "memoria" };
const VERSION_RE = versionRe(APP.chave);

const firstLine = (text) => ((text || "").split("\n").find((l) => l.trim()) || "").trim();
const byCreated = (a, b) => a.created - b.created || (a.id < b.id ? -1 : 1);

function orderedBlocks(data) {
  return [...data.blocks].sort((a, b) => a.order - b.order || a.created - b.created);
}

function pagesOf(data, blockId) {
  return data.pages.filter((p) => p.block === blockId).sort(byCreated);
}

/** CSV for Excel: ";" separated, with BOM, one row per page. */
export function toCSV(data) {
  const cats = new Map((data.categories || []).map((c) => [c.id, c.name]));
  const rows = [["Bloco", "Categoria", "De quem é", "Arquivado em", "Folha", "Título", "Escrita em", "Editada em", "Horários", "Texto"]];
  for (const b of orderedBlocks(data)) {
    pagesOf(data, b.id).forEach((p, i) => {
      rows.push([b.name, cats.get(b.category) || "", b.owner || "Todos", b.archived ? dateTime(b.archived).slice(0, 10) : "", i + 1, firstLine(linksToText(p.text)), dateTime(p.created), dateTime(p.updated), (p.times || []).join(" "), p.text]);
    });
  }
  return Buffer.from("﻿" + rows.map((r) => r.map(csvCell).join(";")).join("\r\n") + "\r\n", "utf8");
}

/** One Markdown file per block, pages in order. */
export function toMarkdown(data, block, periods) {
  const when = [
    ...(block.periods || []).map((id) => `${{ manha: "manhã", tarde: "tarde", noite: "noite" }[id]} (${periods[id]})`),
    ...(block.times || []),
  ];
  const cat = (data.categories || []).find((c) => c.id === block.category);
  const head =
    `# ${block.name}\n\n${cat ? `Categoria: ${cat.name}\n\n` : ""}${block.owner ? `De quem é: ${block.owner}\n\n` : ""}` +
    `${block.archived ? `Arquivado em ${dateTime(block.archived).slice(0, 10)}\n\n` : when.length ? `Abre sozinho: ${when.join(", ")}\n\n` : ""}`;
  const pages = pagesOf(data, block.id).map((p, i) => {
    const extra = (p.times || []).length ? ` · às ${p.times.join(", ")}` : "";
    const text = p.text.trim().replace(/\[Foto ([a-z0-9]{8})\](?!\()/g, "![Foto](../fotos/$1.jpg)"); // A foto do .zip
    return `## Folha ${i + 1} · ${dateTime(p.created)}${extra}\n\n${text}`;
  });
  return `${head}${pages.join("\n\n---\n\n")}\n`;
}

/** O .zip do Exportar e dos backups: {size, write} (shared/zip.js). fotos: as das folhas, [{name, path, size}]. */
export function backupZip(data, version, photos = []) {
  const files = [
    { name: "memoria.json", data: JSON.stringify(data, null, 1) },
    { name: "memoria.csv", data: toCSV(data) },
  ];
  const used = new Set();
  for (const b of orderedBlocks(data)) {
    let base = safeName(b.name, "Bloco");
    for (let n = 2; used.has(base.toLowerCase()); n++) base = `${safeName(b.name, "Bloco")} ${n}`;
    used.add(base.toLowerCase());
    files.push({ name: `blocos/${base}.md`, data: toMarkdown(data, b, data.periods) });
  }
  files.push(...photos);
  files.push({
    name: "README.txt",
    data:
      `Backup do MemorIA ${version} criado em ${dateTime(Date.now())}.\n` +
      "memoria.json tem tudo (blocos, categorias, folhas, horários e ajustes); memoria.csv abre no Excel;\n" +
      "a pasta blocos tem um arquivo de texto por bloco; a pasta fotos tem as fotos das folhas.\n" +
      "Para restaurar: Mais › Configurações › Dados › Importar, e escolha este .zip.\n",
  });
  return zipStream(files);
}
const ZIP_PHOTO = /^fotos\/([a-z0-9]{8})\.jpg$/;

/**
 * A .zip backup or a .json file, in the memory or on the disk (its path) -> the raw data object (validated later by the store). As fotos do .zip vêm
 * em fotos_do_zip, [{id, ler -> Buffer}], fora do que se grava; cada uma só é lida quando volta.
 */
export function parseImport(x, fileName = "") {
  try {
    return openBackup(x, fileName);
  } catch (err) {
    // o que o shared/zip.js diz do arquivo (com senha, incompleto) é para a pessoa
    throw err.code || err.name !== "Error" ? err : Object.assign(err, { code: "invalid_format" });
  }
}
function openBackup(x, fileName) {
  let text;
  let photos = [];
  const f = source(x);
  const isZip = f.size > 3 && f.ler(0, 2).toString("latin1") === "PK";
  if (isZip || /\.zip$/i.test(fileName)) {
    const entries = openZip(x, { maxTotal: MAX_OPEN }).filter((e) => !e.name.startsWith("__MACOSX/") && !path.basename(e.name).startsWith("._"));
    const entry = entries.find((e) => path.basename(e.name) === "memoria.json") || entries.find((e) => /\.json$/i.test(e.name));
    if (!entry || entry.size > MAX_DATA) throw notABackup(APP.nome);
    text = entry.data().toString("utf8");
    photos = entries.flatMap((e) => {
      const m = ZIP_PHOTO.exec(e.name);
      return m && PHOTO_ID.test(m[1]) && e.size <= MAX_DATA ? [{ id: m[1], ler: () => e.data() }] : [];
    });
  } else {
    if (f.size > MAX_DATA) throw notABackup(APP.nome);
    text = f.ler(0, f.size).toString("utf8");
  }
  let raw;
  try {
    raw = JSON.parse(text.replace(/^\uFEFF/, ""));
  } catch {
    throw notABackup(APP.nome);
  }
  if (photos.length && raw && typeof raw === "object") Object.defineProperty(raw, "fotos_do_zip", { value: photos, enumerable: false });
  return raw;
}

export class Backups extends BackupFolder {
  constructor(options) {
    super({ app: APP, ler: parseImport, ...options });
  }

  create(data, version, photos = []) {
    return this.save(backupZip(data, version, photos));
  }
}

export const listVersions = (dir) => versions(dir, VERSION_RE, (d) => ({ blocks: (d.blocks || []).length, pages: (d.pages || []).length }));
export const readVersion = (dir, name) => version(dir, name, VERSION_RE);
