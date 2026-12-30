// Os dados pela tela: exportar, importar, versões, backups, apagados, cópias e começar do zero.
import { screenRequest } from "../shared/ha.js";
import { toICS } from "../helpers/events.js";
import { seriesOf, ownerOf, msFrom } from "../data/series.js";
import { ymdFrom } from "../data/history.js";
import { appData, eventsCSV, backupZip, parseImport, listVersions, readVersion, fileStamp } from "../data/data.js";
import { oldBackups } from "../data/old-copies.js";
import { VERSION } from "../helpers/version.js";
import { download, log, sendJson } from "../shared/http.js";
import { MAX_UPLOAD, store, accountOf, say, backups, files, coded, adminsOnly, tables, tableTitles } from "../services/context.js";
import { home, deleted } from "../services/wiring.js";
import { isCal, fetchEvents, checkRange, isConnected, inTime, nameOfCal, allEvents, appEvents } from "../services/calendars.js";
import { zipAttachments, versionAttachments, bringData, putAlso, bringBack, noCopies, startFromScratch } from "../services/swap-data.js";
import { makeBackup } from "../services/copies.js";

/** Os dados: versões, backups, apagados, cópias e começar do zero. */
export const dataRoutes = {
  // ---- Dados: versions, backups in share/cronologia
  // the card «Os dados não abriram» of Agora, read: it goes away for the whole house
  "cronologia/dados/entendi"(id) {
    store.arquivo.entendi();
    return this.result(id);
  },

  // Dados › Tabelas › Atualizar agora
  async "cronologia/tables/refresh"(id) {
    const titles = tableTitles();
    const { changed, failed } = await tables.refresh({ force: true });
    home.changed();
    return this.result(id, { changed: changed.map((name) => titles[name]).filter(Boolean), failed: failed.length, tables: tables.list(titles) });
  },

  "cronologia/versions/list"(id) {
    return this.result(id, listVersions(store.versionsDir));
  },

  async "cronologia/versions/restore"(id, type, msg) {
    // The copy of before Começar do zero has the events: they come back to the calendars
    const raw = readVersion(store.versionsDir, String(msg.name || ""));
    return this.result(id, await bringData(raw, "antes-de-restaurar", `versão ${msg.name}`, versionAttachments(msg.name)));
  },

  // O que o Restaurar deixou de fora por já estar no calendário em outro dia ou horário, e a pessoa quer também
  async "cronologia/data/bring"(id, type, msg) {
    return this.result(id, await putAlso(msg.events));
  },

  // Dados › Apagados, os nomes do MemorIA
  "cronologia/apagados/list"(id) {
    return this.result(id, deleted.lista());
  },

  async "cronologia/apagados/voltar"(id, type, msg) {
    const to = String(msg.entity_id || "");
    if (to && !isCal(to)) return this.error(id, "invalid_format", "Não é um calendário");
    return this.result(id, await bringBack([].concat(msg.ids || []).map(String), to));
  },

  "cronologia/copias/list"(id) {
    return this.result(id, oldBackups(home));
  },

  async "cronologia/copias/tirar"(id, type, msg) {
    return this.result(id, await noCopies([].concat(msg.keys || []).map(String)));
  },

  // Começar do zero: the marks, the placar and the app's events in the calendars that are on here go (only those with its mark, 1.176.16); the
  // settings stay. The copy in Versões anteriores keeps them, and restoring brings them back.
  async "cronologia/data/reset"(id) {
    return this.result(id, await startFromScratch());
  },

  "cronologia/backups/list"(id) {
    return this.result(id, backups.list());
  },

  async "cronologia/backups/create"(id) {
    return this.result(id, await makeBackup());
  },

  async "cronologia/backups/restore"(id, type, msg) {
    const raw = backups.read(String(msg.name || ""));
    return this.result(id, await bringData(raw, "antes-de-restaurar", `backup ${msg.name}`, zipAttachments(backups.bytes(String(msg.name)))));
  },
};

/** Baixar banco de dados: uma cópia do cronologia.db para abrir em outro programa. Só quem administra. */
async function downloadDatabase(res, uid) {
  try {
    store.arquivo.conferir();
    const no = await adminsOnly(uid, "banco");
    if (no) return sendJson(res, no.status, { error: no.message, code: no.code });
    store.flush(); // o que está na memória vai antes para o banco
    download(res, store.banco.baixar(), "application/vnd.sqlite3", `cronologia-${fileStamp().slice(0, 10)}.db`);
  } catch (err) {
    log.warn(`Baixar banco de dados: ${err.message}`);
    sendJson(res, 502, { error: say(err) });
  }
}

/** GET /api/export/json | csv | zip | banco */
export async function handleData(fmt, res, uid) {
  if (fmt === "banco") return downloadDatabase(res, uid);
  const name = `cronologia-${fileStamp()}`;
  try {
    store.arquivo.conferir();
    await isConnected(); // the file never comes without the events
    const { cals, fora: outside, range } = await allEvents();
    if (fmt === "csv") return download(res, eventsCSV(cals), "text/csv; charset=utf-8", `${name}.csv`);
    const data = appData(store, VERSION, appEvents(cals), outside);
    if (fmt === "json") return download(res, Buffer.from(JSON.stringify(data, null, 1)), "application/json; charset=utf-8", `${name}.json`);
    return download(res, backupZip(data, cals, VERSION, range, files.toZip(), outside), "application/zip", `${name}.zip`);
  } catch (err) {
    sendJson(res, 502, { error: say(err) });
  }
}

/** POST /api/import (body = the .zip or .json file, header x-file-name). */
export async function handleImport(req, res) {
  // só quem administra; a pergunta vem antes de ler o arquivo, que é jogado fora enquanto chega
  const no = await adminsOnly(accountOf(req.headers), "importar");
  if (no) {
    req.resume();
    return sendJson(res, no.status, { error: no.message, code: no.code });
  }
  const chunks = [];
  let size = 0;
  let aborted = false;
  req.on("data", (c) => {
    size += c.length;
    // too big: stop keeping it, but read to the end so the answer (413) reaches the browser
    // (closing mid-upload made it see a broken connection); far too big: close
    if (aborted) {
      if (size > MAX_UPLOAD * 4) req.destroy();
      return;
    }
    if (size > MAX_UPLOAD) {
      aborted = true;
      chunks.length = 0;
      return;
    }
    chunks.push(c);
  });
  req.on("end", async () => {
    if (aborted) return sendJson(res, 413, { error: "O arquivo passa de 30 MB, o máximo para importar." });
    let name = "";
    try {
      name = decodeURIComponent(req.headers["x-file-name"] || "");
    } catch {
      /* keep empty */
    }
    try {
      const buf = Buffer.concat(chunks);
      const raw = parseImport(buf, name);
      sendJson(res, 200, await screenRequest(() => bringData(raw, "antes-de-importar", `importado de ${name || "arquivo"}`, zipAttachments(buf))));
    } catch (err) {
      log.warn(`Importação falhou: ${err.message}`);
      sendJson(res, 400, { error: say(err), code: err.code || "failed" });
    }
  });
}

export async function handleExport(url, res) {
  try {
    const ids = (url.searchParams.get("calendars") || "").split(",").filter(isCal);
    if (!ids.length) throw coded("invalid_format", "Escolha pelo menos um calendário");
    const start = url.searchParams.get("start");
    const end = url.searchParams.get("end");
    checkRange(start, end);
    // O período diz quais eventos vão; o que se repete vai inteiro, com a regra (por isso a leitura é maior)
    const [a, b] = [Date.parse(start), Date.parse(end)];
    const [src, finish] = [new Date(Math.min(a, inTime(0, -1))), new Date(Math.max(b, inTime(400)))];
    const inIt = (e) => msFrom(e.start) < b && msFrom(e.end) > a;
    const cals = [];
    for (const id of ids) {
      const events = await fetchEvents(id, src.toISOString(), finish.toISOString());
      const gap = new Set(events.filter(inIt).map(ownerOf));
      cals.push({ entity_id: id, name: nameOfCal(id), series: seriesOf(events, { ate: ymdFrom(new Date(finish - 1)) }).filter((e) => (e.rrule ? gap.has(ownerOf(e)) : inIt(e))) });
    }
    const body = Buffer.from(toICS(cals), "utf8");
    const t = new Date();
    const day = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
    res.writeHead(200, {
      "Content-Type": "text/calendar; charset=utf-8",
      "Content-Length": body.length,
      "Content-Disposition": `attachment; filename="cronologia-${day}.ics"`,
      "Cache-Control": "no-store",
    });
    res.end(body);
    log.info(`Exportado .ics: ${cals.map((c) => `${c.entity_id} (${c.series.length})`).join(", ")}`);
  } catch (err) {
    sendJson(res, err.code === "invalid_format" ? 400 : 502, { error: say(err) });
  }
}
