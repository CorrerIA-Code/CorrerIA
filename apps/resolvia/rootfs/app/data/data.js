// Dados: exports (JSON, CSV, ZIP), backups in the share folder, imports and
// the list of automatic versions, the same set the other apps offer.
// The items live in the Home Assistant to-do lists; the files carry a copy of
// them next to the app's own data (list names, colors, repeating tasks).
import path from "node:path";
import { source, openZip } from "../shared/zip.js";
import { label } from "../services/repeat-types.js";
import { BackupFolder, csvCell, dateTime, listVersions as versions, MAX_OPEN, MAX_DATA, notABackup, readVersion as version, safeName, versionRe } from "../shared/backup-files.js";
import { taskKey } from "../helpers/task-key.js";

export { diskError, fileStamp, receiveFile } from "../shared/backup-files.js";

export const APP = { nome: "ResolvIA", chave: "resolvia" };
export const VERSION_RE = versionRe(APP.chave);

const dueText = (due) => {
  if (!due) return "";
  if (/^\d{4}-\d{2}-\d{2}$/.test(due)) return `${due.slice(8, 10)}/${due.slice(5, 7)}/${due.slice(0, 4)}`;
  const t = Date.parse(due);
  return Number.isFinite(t) ? dateTime(t) : due;
};

/** The names of the lists that did not answer (data/restore.js, lists). */
export const listsOutside = (lists) => lists.filter((l) => l.fora).map((l) => l.name);

/**
 * Everything: the app data plus every list with its items. Idades ({todo.x: {uid: ms}}, data/ages.js), since when each pending item is there, and
 * historico (data/history.js), what the charts tell: Restaurar gives both back. A list that did not answer (fora) goes with its name, for what the
 * app keeps of its tasks, and listas_fora says that its items are not there.
 */
export function snapshot(store, lists, version, { idades: ages = {}, historico: historyLog = null } = {}) {
  const outside = listsOutside(lists);
  return {
    app_name: "ResolvIA",
    app_version: version,
    exported_at: new Date().toISOString(),
    prefs: store.data.prefs,
    rules: store.data.rules,
    points: store.data.points,
    rooms: store.data.rooms || {},
    equips: store.data.equips || {},
    ext: store.data.ext || {},
    photos: store.data.photos || {}, // Which photos are of which task (the files stay in /data/fotos)
    anexos: store.data.anexos || {}, // The name each attachment had and when it came
    dues: store.data.dues || {},
    notas: store.data.notas || {}, // The notes the app keeps for the lists without notes
    passos: store.data.passos || {},
    chegar: store.data.chegar || {},
    consertos: store.data.consertos || [],
    tempos: store.data.tempos || {}, // Quanto tempo cada tarefa leva
    depois: store.data.depois || {}, // As paradas que ficaram para depois
    quem: store.data.quem || {}, // De quem é cada tarefa dividida, e quem não faz o quê
    nao_faz: store.data.nao_faz || {},
    folhas: store.data.folhas || {}, // A folha do MemorIA que explica cada tarefa
    lists: lists.map((l) => ({
      entity_id: l.entity_id,
      name: l.name,
      ...(l.ha_name && l.ha_name !== l.name ? { ha_name: l.ha_name } : {}),
      items: l.items.map((i) => {
        const o = { uid: i.uid, summary: i.summary, status: i.status };
        if (i.due) o.due = i.due;
        if (i.description) o.description = i.description;
        const at = i.status !== "completed" && (ages[l.entity_id] || {})[i.uid];
        if (at) o.desde = new Date(at).toISOString();
        return o;
      }),
    })),
    ...(outside.length ? { listas_fora: outside } : {}),
    ...(historyLog ? { historico: historyLog } : {}),
  };
}

const ruleOf = (snap, entityId, item) => Object.values(snap.rules || {}).find((r) => r.entity_id === entityId && (r.uid === item.uid || (!r.uid && r.match === item.summary)));

/** For Excel: ";" separated, with BOM, one row per item. */
export function toCSV(snap) {
  const rows = [["Lista", "Item", "Situação", "Prazo", "Notas", "Repete", "Pontos"]];
  const pts = (id, summary) => {
    const map = (snap.points || {})[id] || {};
    return map[taskKey(summary)] || "";
  };
  for (const l of snap.lists) {
    for (const i of l.items) {
      const r = ruleOf(snap, l.entity_id, i);
      rows.push([l.name, i.summary, i.status === "completed" ? "concluído" : "pendente", dueText(i.due), i.description || "", r ? (r.tipo ? label(r) : `${r.days} ${r.days === 1 ? "dia" : "dias"} depois de concluir`) : "", pts(l.entity_id, i.summary)]);
    }
  }
  return Buffer.from("﻿" + rows.map((r) => r.map(csvCell).join(";")).join("\r\n") + "\r\n", "utf8");
}

/** One text file per list, as a checklist. */
function listText(l) {
  const line = (i) => `- [${i.status === "completed" ? "x" : " "}] ${i.summary}${i.due ? ` (prazo ${dueText(i.due)})` : ""}${i.description ? `\n      ${i.description.replace(/\n/g, "\n      ")}` : ""}`;
  return `# ${l.name}\n\n${l.items.map(line).join("\n")}\n`;
}

// The photos of the tasks go in the .zip (the folder fotos) and come back on Importar and Restaurar 2.161.0 (Anexos): the PNGs and the PDFs too, in
// the same folder; each one checked by what it is (not by the name)
const PHOTO_FILE = /^fotos\/([a-f0-9]{16}\.(jpg|png|pdf))$/;
/** The kind of a file by its first bytes: "jpg", "png", "pdf" or null. */
export function fileKind(d) {
  if (!Buffer.isBuffer(d) || d.length < 4) return null;
  if (d[0] === 0xff && d[1] === 0xd8) return "jpg";
  if (d[0] === 0x89 && d[1] === 0x50 && d[2] === 0x4e && d[3] === 0x47 && d[4] === 0x0d && d[5] === 0x0a && d[6] === 0x1a && d[7] === 0x0a) return "png";
  if (d.subarray(0, 5).toString("latin1") === "%PDF-") return "pdf";
  return null;
}

/** The files of the .zip, for zipStream (shared/zip.js). photos: [{name, path, size}], each one read only when its turn comes. */
export function backupFiles(snap, version, photos = []) {
  const files = [
    { name: "resolvia.json", data: JSON.stringify(snap, null, 1) },
    { name: "resolvia.csv", data: toCSV(snap) },
  ];
  const used = new Set();
  const outside = snap.listas_fora || [];
  for (const l of snap.lists) {
    let base = safeName(l.name, "Lista");
    for (let n = 2; used.has(base.toLowerCase()); n++) base = `${safeName(l.name, "Lista")} ${n}`;
    used.add(base.toLowerCase());
    files.push({ name: `listas/${base}.md`, data: listText(l) });
  }
  for (const p of photos) if (p && PHOTO_FILE.test(`fotos/${p.name}`) && (p.path || Buffer.isBuffer(p.data))) files.push({ ...p, name: `fotos/${p.name}` });
  files.push({
    name: "README.txt",
    data:
      `Backup do ResolvIA ${version} criado em ${dateTime(Date.now())}.\n` +
      "resolvia.json tem tudo: as listas com tudo o que há nelas (prazo, notas, concluídos), os nomes, cores e ícones\n" +
      "das listas, as repetições e o histórico dos Gráficos; resolvia.csv abre no Excel; a pasta listas tem um arquivo de texto por lista;\n" +
      "a pasta fotos tem os anexos (as fotos e os PDFs).\n" +
      (outside.length ? `Sem resposta na hora do backup, e por isso fora dele: ${outside.join(", ")}.\n` : "") +
      "Para restaurar: Mais › Configurações › Dados › Importar, e escolha este .zip. O que faltar volta para as listas.\n",
  });
  return files;
}

export const MAX_ATTACHMENT = 15 * 1024 * 1024; // each attachment (the server and the screen say the same)

/**
 * A .zip backup or a .json file, in the memory or on the disk (its path) -> the raw snapshot. The attachments of the .zip (fotos_do_zip) are only
 * read one at a time, when the server puts each one back (data).
 */
export function parseImport(x, fileName = "") {
  try {
    return openBackup(x, fileName);
  } catch (err) {
    // O que o shared/zip.js diz do arquivo (com senha, incompleto) é para a pessoa: ganha um code (integrations/error-phrase.js)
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
    const entry = entries.find((e) => path.basename(e.name) === "resolvia.json") || entries.find((e) => /\.json$/i.test(e.name));
    if (!entry || entry.size > MAX_DATA) throw notABackup(APP.nome);
    text = entry.data().toString("utf8");
    photos = entries
      .map((e) => [PHOTO_FILE.exec(e.name), e])
      .filter(([m, e]) => m && e.size <= MAX_ATTACHMENT && fileKind(e.comeco(16)) === m[2])
      .map(([m, e]) => ({ name: m[1], get data() { return e.data(); } }));
  } else {
    if (f.size > MAX_DATA) throw notABackup(APP.nome);
    text = f.ler(0, f.size).toString("utf8");
  }
  let raw;
  try {
    raw = JSON.parse(text.replace(/^﻿/, ""));
  } catch {
    throw notABackup(APP.nome);
  }
  // Só o arquivo do ResolvIA (o app_name, em todo Exportar e backup desde a primeira versão deles): o de outro programa com prefs, lists ou rules
  // trocava os nomes, as cores e os pontos da casa por nada
  if (!raw || typeof raw !== "object" || raw.app_name !== "ResolvIA" || !("prefs" in raw || "lists" in raw || "rules" in raw)) throw notABackup(APP.nome);
  // the photos of the .zip, out of the way of the data (not written with it): the server puts the files back
  if (photos.length) Object.defineProperty(raw, "fotos_do_zip", { value: photos, enumerable: false });
  return raw;
}

export class Backups extends BackupFolder {
  constructor(options) {
    super({ app: APP, ler: parseImport, ...options });
  }
}

export const listVersions = (dir) =>
  versions(dir, VERSION_RE, (d) => ({
    lists: Object.keys((d.prefs && d.prefs.lists) || {}).length,
    rules: Object.keys(d.rules || {}).length,
    // The copy of before Começar do zero has the items of the lists (restoring brings the pending ones back)
    ...(Array.isArray(d.lists) ? { items: d.lists.reduce((n, l) => n + (Array.isArray(l && l.items) ? l.items.filter((i) => i && i.status !== "completed").length : 0), 0) } : {}),
  }));
export const readVersion = (dir, name) => version(dir, name, VERSION_RE);
