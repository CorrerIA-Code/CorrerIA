// Os dados pela tela: exportar, importar, versões, backups, apagados, cópias e começar do zero.
import { pedidoDaTela } from "../shared/ha.js";
import { toICS } from "../helpers/events.js";
import { seriesDe, donoDe, msDe } from "../data/series.js";
import { ymdDe } from "../data/history.js";
import { appData, eventsCSV, backupZip, parseImport, listVersions, readVersion, fileStamp } from "../data/data.js";
import { copiasAntigas } from "../data/old-copies.js";
import { VERSION } from "../helpers/version.js";
import { download, log, sendJson } from "../shared/http.js";
import { MAX_UPLOAD, store, usuarioDe, dizer, backups, arquivos, coded, soQuemAdministra, tables, tableTitles } from "../services/context.js";
import { home, apagados } from "../services/wiring.js";
import { isCal, fetchEvents, checkRange, conectado, daquiA, nomeDoCal, allEvents, eventosDoApp } from "../services/calendars.js";
import { anexosDoZip, anexosDaVersao, trazerDados, porTambem, trazerDeVolta, semCopias, comecarDoZero } from "../services/swap-data.js";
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
    return this.result(id, await trazerDados(raw, "antes-de-restaurar", `versão ${msg.name}`, anexosDaVersao(msg.name)));
  },

  // O que o Restaurar deixou de fora por já estar no calendário em outro dia ou horário, e a pessoa quer também
  async "cronologia/data/bring"(id, type, msg) {
    return this.result(id, await porTambem(msg.events));
  },

  // Dados › Apagados, os nomes do MemorIA
  "cronologia/apagados/list"(id) {
    return this.result(id, apagados.lista());
  },

  async "cronologia/apagados/voltar"(id, type, msg) {
    const para = String(msg.entity_id || "");
    if (para && !isCal(para)) return this.error(id, "invalid_format", "Não é um calendário");
    return this.result(id, await trazerDeVolta([].concat(msg.ids || []).map(String), para));
  },

  "cronologia/copias/list"(id) {
    return this.result(id, copiasAntigas(home));
  },

  async "cronologia/copias/tirar"(id, type, msg) {
    return this.result(id, await semCopias([].concat(msg.keys || []).map(String)));
  },

  // Começar do zero: the marks, the placar and the app's events in the calendars that are on here go (only those with its mark, 1.176.16); the
  // settings stay. The copy in Versões anteriores keeps them, and restoring brings them back.
  async "cronologia/data/reset"(id) {
    return this.result(id, await comecarDoZero());
  },

  "cronologia/backups/list"(id) {
    return this.result(id, backups.list());
  },

  async "cronologia/backups/create"(id) {
    return this.result(id, await makeBackup());
  },

  async "cronologia/backups/restore"(id, type, msg) {
    const raw = backups.read(String(msg.name || ""));
    return this.result(id, await trazerDados(raw, "antes-de-restaurar", `backup ${msg.name}`, anexosDoZip(backups.bytes(String(msg.name)))));
  },
};

/** Baixar banco: uma cópia do cronologia.db para abrir em outro programa. Só quem administra. */
async function baixarBanco(res, uid) {
  try {
    store.arquivo.conferir();
    const nao = await soQuemAdministra(uid, "banco");
    if (nao) return sendJson(res, nao.status, { error: nao.message, code: nao.code });
    store.flush(); // o que está na memória vai antes para o banco
    download(res, store.banco.baixar(), "application/vnd.sqlite3", `cronologia-${fileStamp().slice(0, 10)}.db`);
  } catch (err) {
    log.warn(`Baixar banco: ${err.message}`);
    sendJson(res, 502, { error: dizer(err) });
  }
}

/** GET /api/export/json | csv | zip | banco */
export async function handleData(fmt, res, uid) {
  if (fmt === "banco") return baixarBanco(res, uid);
  const name = `cronologia-${fileStamp()}`;
  try {
    store.arquivo.conferir();
    await conectado(); // the file never comes without the events
    const { cals, fora, range } = await allEvents();
    if (fmt === "csv") return download(res, eventsCSV(cals), "text/csv; charset=utf-8", `${name}.csv`);
    const data = appData(store, VERSION, eventosDoApp(cals), fora);
    if (fmt === "json") return download(res, Buffer.from(JSON.stringify(data, null, 1)), "application/json; charset=utf-8", `${name}.json`);
    return download(res, backupZip(data, cals, VERSION, range, arquivos.paraZip(), fora), "application/zip", `${name}.zip`);
  } catch (err) {
    sendJson(res, 502, { error: dizer(err) });
  }
}

/** POST /api/import (body = the .zip or .json file, header x-file-name). */
export async function handleImport(req, res) {
  // só quem administra; a pergunta vem antes de ler o arquivo, que é jogado fora enquanto chega
  const nao = await soQuemAdministra(usuarioDe(req.headers), "importar");
  if (nao) {
    req.resume();
    return sendJson(res, nao.status, { error: nao.message, code: nao.code });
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
      sendJson(res, 200, await pedidoDaTela(() => trazerDados(raw, "antes-de-importar", `importado de ${name || "arquivo"}`, anexosDoZip(buf))));
    } catch (err) {
      log.warn(`Importação falhou: ${err.message}`);
      sendJson(res, 400, { error: dizer(err), code: err.code || "failed" });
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
    const [de, fim] = [new Date(Math.min(a, daquiA(0, -1))), new Date(Math.max(b, daquiA(400)))];
    const nele = (e) => msDe(e.start) < b && msDe(e.end) > a;
    const cals = [];
    for (const id of ids) {
      const events = await fetchEvents(id, de.toISOString(), fim.toISOString());
      const vao = new Set(events.filter(nele).map(donoDe));
      cals.push({ entity_id: id, name: nomeDoCal(id), series: seriesDe(events, { ate: ymdDe(new Date(fim - 1)) }).filter((e) => (e.rrule ? vao.has(donoDe(e)) : nele(e))) });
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
    sendJson(res, err.code === "invalid_format" ? 400 : 502, { error: dizer(err) });
  }
}
