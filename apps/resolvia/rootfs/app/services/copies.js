// O backup na pasta share, sozinho ou pelo botão, e as fotos e os anexos das tarefas em /data/fotos.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { PHOTO_RE } from "../data/store.js";
import { backupFiles, diskError, listsOutside } from "../data/data.js";
import { zipStream } from "../shared/zip.js";
import { VERSION } from "../helpers/version.js";
import { log } from "../shared/http.js";
import { stored, DATA_DIR, store, PHOTO_DIR, notebook, ha, todoStates, backups } from "./context.js";
import { restore } from "./wiring.js";
import { homeSnapshot } from "./house.js";

/** The files that no task has any more: out. Ao iniciar, só os parados há 30 dias (uma versão anterior restaurada pode
 * querer a foto de volta); os que a pessoa tirou da tarefa, na hora. */
export function sweepPhotos(files = null) {
  // os dados não abriram: a casa vazia não usa foto nenhuma, e a de verdade usa
  if (!files && store.arquivo.naoAbriu) return;
  try {
    const used = new Set([...store.photosInUse(), ...stored.files()]);
    for (const f of files || (fs.existsSync(PHOTO_DIR) ? fs.readdirSync(PHOTO_DIR) : [])) {
      if (!PHOTO_RE.test(f) || used.has(f)) continue;
      const full = path.join(PHOTO_DIR, f);
      if (!files && Date.now() - fs.statSync(full).mtimeMs < 30 * 86400000) continue;
      fs.rmSync(full, { force: true });
      notebook.forget([f]);
    }
  } catch (err) {
    log.warn(`Fotos: ${err.message}`);
  }
}
/** What an import cut in the middle (the power went) left on the disk goes, at the start. */
export function clearImport() {
  for (const [dir, leftover] of [[DATA_DIR, /^importar-[a-f0-9]{12}\.tmp$/], [PHOTO_DIR, /^[a-f0-9]{16}\.(?:jpg|png|pdf)\.tmp$/]]) {
    for (const f of fs.existsSync(dir) ? fs.readdirSync(dir) : []) if (leftover.test(f)) fs.rmSync(path.join(dir, f), { force: true });
  }
}
/** The photos in use, for the .zip: [{name, path, size}], read one at a time when their turn comes. */
function photoFiles() {
  const out = [];
  for (const name of store.photosInUse()) {
    try {
      const full = path.join(PHOTO_DIR, name);
      out.push({ name, path: full, size: fs.statSync(full).size });
    } catch {
      /* a file that is gone: the task shows no photo */
    }
  }
  return out;
}
/** The .zip of Exportar and of the backups (shared/zip.js): {size, write}. */
export const zipDoBackup = (snap) => zipStream(backupFiles(snap, VERSION, photoFiles()));
/**
 * The photos that came in a .zip (Importar, Restaurar): back to /data/fotos, without touching the ones there, one at a time.
 * With the disk full (or a broken one), the ones put now go, and nothing else changes in the house.
 */
export async function putPhotos(raw) {
  const piecesOfFish = [];
  try {
    for (const p of (raw && raw.fotos_do_zip) || []) {
      const full = path.join(PHOTO_DIR, p.name);
      if (fs.existsSync(full)) continue;
      fs.mkdirSync(PHOTO_DIR, { recursive: true });
      piecesOfFish.push(`${full}.tmp`);
      await fs.promises.writeFile(`${full}.tmp`, p.data, { mode: 0o600 });
      fs.renameSync(`${full}.tmp`, full);
      piecesOfFish.push(full);
    }
  } catch (err) {
    for (const f of piecesOfFish) fs.rmSync(f, { force: true });
    throw diskError(err);
  }
}

/** fora: the lists that did not answer, and are not in it. */
export async function makeBackup(lists = null) {
  store.arquivo.conferir(); // never an empty house in the place of the one that did not open
  await ha.whenReady();
  const snap = homeSnapshot(lists || (await restore.lists()));
  const out = await backups.save(zipDoBackup(snap));
  log.info(`Backup criado em ${out.folder}/${out.name} (${snap.lists.length} listas)`);
  return { ...out, fora: snap.listas_fora || [] };
}

/**
 * Dados › Criar backup sozinho: the same ZIP, when there is none of the last days the house chose. On unless turned off; a house without any item (a new one) has
 * nothing to keep, and a copy of it would take the place of a good one. With a list that does not answer it waits for the next hour, for up to a day.
 */
let doingBackup = false;
let waited = 0;
export async function autoBackup() {
  if (doingBackup || store.prefs.app.backup_auto === false || store.arquivo.naoAbriu || !ha.ready || !todoStates.size) return;
  doingBackup = true;
  try {
    if (backups.falta()) {
      // ele nunca enche o disco: espera, e Dados diz que está parado (o sem_espaco da lista); o Criar backup do botão vale
      if (backups.noSpace()) return log.warn("Backup sozinho: falta espaço livre na pasta share");
      const lists = await restore.lists();
      if (listsOutside(lists).length && waited++ < 24) return;
      if (lists.some((l) => l.items.length)) await makeBackup(lists);
      waited = 0;
    }
  } catch (err) {
    log.warn(`Backup sozinho: ${err.message}`);
  } finally {
    doingBackup = false;
  }
}
