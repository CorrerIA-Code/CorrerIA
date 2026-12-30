// Os dados pela tela: exportar, importar, versões, backups, apagados e começar do zero.
import { default as fs } from "node:fs";
import { default as crypto } from "node:crypto";
import { default as path } from "node:path";
import { SCREEN_WAIT } from "../shared/ha.js";
import { toScreen } from "../integrations/error-phrase.js";
import { toCSV, parseImport, receiveFile, listVersions, readVersion, fileStamp } from "../data/data.js";
import { download, log, SEC_HEADERS, sendJson } from "../shared/http.js";
import { DEV, DATA_DIR, store, stored, ha, historyLog, backups, accountOf, adminsOnly, ages, tables, TABLE_TITLES, tablesForScreen } from "../services/context.js";
import { restore } from "../services/wiring.js";
import { zipDoBackup, makeBackup } from "../services/copies.js";
import { namesInList, holdPhoto, recurring } from "../services/lists.js";
import { restoreAll, eraseLists, homeSnapshot, eraseItems } from "../services/house.js";
import { remember, messagesLeft } from "../services/alerts.js";
import { suggestion, saveSuggest } from "../services/suggest-run.js";
import { publishPresence } from "../integrations/presence.js";

// Importar: a .zip with the attachments of a house (it was 30 MB: three manuals in PDF went out and did not come in)
const MAX_IMPORT = (DEV && Number(process.env.RESOLVIA_MAX_IMPORT)) || 500 * 1024 * 1024;

/** Os dados: versões, backups, apagados e começar do zero. */
export const dataRoutes = {
  // ---- Dados: versions, backups in share/resolvia
  // the card «Os dados não abriram» of Agora, read: it goes away for the whole house
  "resolvia/dados/entendi"(id) {
    store.arquivo.entendi();
    return this.result(id);
  },

  // Dados › Tabelas › Atualizar agora
  async "resolvia/tables/refresh"(id) {
    const { changed, failed } = await tables.refresh({ force: true });
    return this.result(id, { changed: changed.map((name) => TABLE_TITLES[name]).filter(Boolean), failed: failed.length, ...tablesForScreen() });
  },

  "resolvia/versions/list"(id) {
    return this.result(id, listVersions(store.versionsDir));
  },

  async "resolvia/versions/restore"(id, type, msg) {
    const raw = readVersion(store.versionsDir, String(msg.name || ""));
    // The copy of before Começar do zero has the items too (the pending ones come back to the lists)
    if (Array.isArray(raw.lists)) await ha.whenReady();
    return this.result(id, await restoreAll(raw, "antes-de-restaurar", { items: Array.isArray(raw.lists) }));
  },

  // Começar do zero: the data of the tasks and the items of the lists that are on here go; the settings stay. The copy in Versões anteriores keeps
  // the items, and restoring it brings the pending ones back. The history of the charts goes too, and the copy has it.
  async "resolvia/data/erase"(id) {
    await ha.whenReady();
    const lists = await eraseLists();
    for (const f of store.photosInUse()) holdPhoto(f);
    const backup = homeSnapshot(lists);
    const out = store.erase({ lists: backup.lists, historico: backup.historico });
    messagesLeft.zerar();
    out.items = await eraseItems(lists);
    historyLog.zerar();
    stored.zerar();
    remember.zerar();
    suggestion.last = null;
    saveSuggest();
    log.info(`Começar do zero: ${out.items} tarefas e itens, ${out.rules} repetições, ${out.points} pontos, ${out.rooms} cômodos, ${out.equips} equipamentos e ${out.ext} serviços externos apagados`);
    recurring.emit("change");
    publishPresence();
    return this.result(id, out);
  },

  "resolvia/apagados/list"(id) {
    return this.result(id, stored.fora(namesInList));
  },

  "resolvia/backups/list"(id) {
    return this.result(id, backups.list());
  },

  async "resolvia/backups/create"(id) {
    return this.result(id, await makeBackup());
  },

  async "resolvia/backups/restore"(id, type, msg) {
    await ha.whenReady();
    const raw = backups.read(String(msg.name || ""));
    return this.result(id, await restoreAll(raw, "antes-de-restaurar"));
  },
};

/** Baixar banco de dados: uma cópia do resolvia.db para abrir em outro programa. Só quem administra. */
async function downloadDatabase(res, uid) {
  try {
    store.arquivo.conferir();
    const no = await ha.pedido(() => adminsOnly(uid, "banco"));
    if (no) return sendJson(res, no.status, { error: no.message, code: no.code });
    // o que está na memória vai antes para o banco
    store.flush();
    ages.flush();
    historyLog.flush();
    download(res, store.banco.baixar(), "application/vnd.sqlite3", `resolvia-${fileStamp().slice(0, 10)}.db`);
  } catch (err) {
    log.warn(`Baixar banco de dados: ${err.message}`);
    sendJson(res, 502, { error: toScreen(err).message });
  }
}

/** GET /api/export/json | csv | zip | banco */
export async function handleData(fmt, res, uid) {
  if (fmt === "banco") return downloadDatabase(res, uid);
  const name = `resolvia-${fileStamp()}`;
  try {
    store.arquivo.conferir();
    await ha.whenReady();
    const snap = homeSnapshot(await restore.lists());
    if (fmt === "json") return download(res, Buffer.from(JSON.stringify(snap, null, 1)), "application/json; charset=utf-8", `${name}.json`);
    if (fmt === "csv") return download(res, toCSV(snap), "text/csv; charset=utf-8", `${name}.csv`);
    // The .zip goes out as it is made, one attachment at a time (the memory of a Raspberry Pi)
    const zip = zipDoBackup(snap);
    res.writeHead(200, { "Content-Type": "application/zip", "Content-Length": zip.size, "Content-Disposition": `attachment; filename="${name}.zip"`, "Cache-Control": "no-store", ...SEC_HEADERS });
    await zip.write((b) => doSend(res, b));
    res.end();
  } catch (err) {
    log.warn(`Exportar: ${err.message}`);
    if (!res.headersSent) return sendJson(res, 502, { error: toScreen(err).message });
    res.destroy(); // half a file: the browser says the download failed
  }
}

/** Writes to an answer and waits for who is reading it (a slow phone): nothing piles up in the memory. Fails when they left. */
function doSend(res, b) {
  return new Promise((ok, no) => {
    const hasLeft = () => no(new Error("a tela fechou no meio do arquivo"));
    if (res.destroyed) return hasLeft();
    res.once("close", hasLeft);
    res.write(b, () => {
      res.off("close", hasLeft);
      ok();
    });
  });
}

/**
 *
 * POST /api/import (body = the .zip or .json file, header x-file-name). It goes straight to a file in /data and is
 * read from there, one attachment at a time; a bigger one still comes in by the share folder (Ver backups › Restaurar).
 *
 */
export async function handleImport(req, res) {
  // Only who administers Home Assistant; asked before reading the file, which is then thrown away as it comes
  const no = await ha.pedido(() => adminsOnly(accountOf(req.headers), "importar"));
  if (no) {
    req.resume();
    return sendJson(res, no.status, { error: no.message, code: no.code });
  }
  const tmp = path.join(DATA_DIR, `importar-${crypto.randomBytes(6).toString("hex")}.tmp`);
  let name = "";
  try {
    name = decodeURIComponent(req.headers["x-file-name"] || "");
  } catch {
    /* keep empty */
  }
  let status = 200;
  let out;
  try {
    if ((await receiveFile(req, tmp, MAX_IMPORT)) > MAX_IMPORT) {
      status = 413;
      out = { error: `O arquivo passa de ${Math.round(MAX_IMPORT / (1024 * 1024))} MB, o máximo para importar. Copie o .zip para a pasta share/resolvia do Home Assistant e use Ver backups.`, code: "too_big" };
    } else {
      const raw = parseImport(tmp, name);
      await ha.whenReady(SCREEN_WAIT);
      out = await restoreAll(raw, "antes-de-importar");
    }
  } catch (err) {
    log.warn(`Importação falhou: ${err.message}`);
    status = 400;
    const { code, message } = toScreen(err);
    out = { error: message, code };
  }
  await fs.promises.rm(tmp, { force: true }).catch(() => {}); // before the answer: "done" means nothing of it is left
  sendJson(res, status, out);
}
