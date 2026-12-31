// Dados: exports (JSON, CSV, ZIP), backups in the share folder, imports and the list of automatic versions, the same set the other apps offer. The
// events themselves live in the calendars; the ZIP carries a copy of them (.ics per calendar and a CSV) next to the app data (cronologia.json).
// Cronologia.json has the events of the app too (the medicines, chores, bills and maintenance, one entry per series: data/series.js), and restoring
// it creates in the calendars the ones that are missing (data/bring-back.js).
import fs from "node:fs";
import path from "node:path";
import { makeZip, readZip } from "../shared/zip.js";
import { toICS } from "../helpers/events.js";
import { parseKind, KINDS } from "../services/kinds.js";
import { BackupFolder, csvCell, dateTime, fileStamp, listVersions as versions, notABackup, readVersion as version, safeName, versionRe } from "../shared/backup-files.js";

export { fileStamp };

export const APP = { nome: "CronologIA", chave: "cronologia" };
export const VERSION_RE = versionRe(APP.chave);

const csv = (rows) => Buffer.from("﻿" + rows.map((r) => r.map(csvCell).join(";")).join("\r\n") + "\r\n", "utf8");

/** O histórico dos gráficos, que mora fora do Store (data/history.js). */
export const chartHistory = (store) => {
  const h = store.graficos && store.graficos.copia();
  return h ? { historico: h } : {};
};

/**
 * What the app keeps (without the alerts already sent and the changes under way: data/swap-event.js), and its events of each calendar:
 * [{entity_id, name, events: séries}].
 * fora: the calendars that did not answer (their events are not in the file).
 */
export function appData(store, version, events = [], outside = []) {
  const { sent, mirror, longe: far, trocas: swaps, caminho: path, ...rest } = store.data;
  return { app_name: "CronologIA", app_version: version, exported_at: new Date().toISOString(), ...rest, ...(store.antigas ? { antigas: store.antigas.all() } : {}), ...chartHistory(store), events, ...(outside.length ? { calendarios_fora: outside } : {}) };
}

/** O fim de um evento de dia inteiro é o dia seguinte (o padrão do calendário): na planilha, o último dia. */
const lastDay = (s) => {
  const d = new Date(`${String(s).slice(0, 10)}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() - 1);
  return Number.isFinite(+d) ? d.toISOString().slice(0, 10) : s;
};

const when = (s, allDay) => {
  if (!s) return "";
  if (allDay) return `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}`;
  return dateTime(Date.parse(s));
};

/** Events for Excel: ";" separated, with BOM, one row per occurrence. */
export function eventsCSV(calendars) {
  const rows = [["Calendário", "Título", "Início", "Fim", "Dia todo", "Local", "Repete", "Modelo", "Observações"]];
  for (const cal of calendars) {
    for (const e of cal.events) {
      const k = parseKind(e.description);
      rows.push([cal.name, e.summary, when(e.start, e.all_day), when(e.all_day && e.end ? lastDay(e.end) : e.end, e.all_day), e.all_day ? "sim" : "", e.location || "", e.rrule || "", k ? KINDS[k.kind].label : "", e.description || ""]);
    }
  }
  return csv(rows);
}

/** Points of the Recompensas, for Excel. */
export function pointsCSV(data) {
  const rows = [["Quando", "Quem", "Pontos", "O que", "Tipo"]];
  const kinds = { rotina: "rotina", manutencao: "manutenção", extra: "avulso", tarefa: "tarefa do ResolvIA", demerito: "demérito" };
  const olds = Object.values((data.antigas && data.antigas.pontos) || {}).flat();
  for (const e of [...olds, ...((data.score && data.score.entries) || [])].sort((a, b) => Date.parse(a.at) - Date.parse(b.at))) rows.push([dateTime(Date.parse(e.at)), e.who, e.points, e.title, kinds[e.kind] || e.kind]);
  return csv(rows);
}

/** The full backup: app data, the events of every calendar (.ics + CSV), the points. fora: the calendars that did not answer. */
export function backupZip(data, calendars, version, range, attachments = [], outside = []) {
  const files = [
    { name: "cronologia.json", data: JSON.stringify(data, null, 1) },
    { name: "eventos.csv", data: eventsCSV(calendars) },
    { name: "pontos.csv", data: pointsCSV(data) },
  ];
  const used = new Set();
  for (const cal of calendars) {
    let base = safeName(cal.name, "Calendário");
    for (let n = 2; used.has(base.toLowerCase()); n++) base = `${safeName(cal.name, "Calendário")} ${n}`;
    used.add(base.toLowerCase());
    files.push({ name: `calendarios/${base}.ics`, data: toICS([cal]) });
  }
  files.push({
    name: "README.txt",
    data:
      `Backup do CronologIA ${version} criado em ${dateTime(Date.now())}.\n` +
      "cronologia.json tem os dados do CronologIA: nome e cor das agendas, preferências, pessoas e avisos, o placar das\n" +
      "Recompensas, as marcações de Tomei, Paguei e Feito, e os remédios, rotinas, contas e manutenções.\n" +
      `A pasta calendarios tem os compromissos de cada calendário (${range}) em .ics, que abrem no Google Agenda,\n` +
      "no Outlook e no iPhone; eventos.csv e pontos.csv abrem no Excel.\n" +
      (attachments.length ? "A pasta anexos tem os arquivos anexados às contas, às manutenções e aos remédios.\n" : "") +
      (outside.length ? `Sem resposta na hora do backup, e por isso fora dele: ${outside.join(", ")}.\n` : "") +
      "Para restaurar: em Mais › Configurações › Dados › Importar, toque em Escolher arquivo e abra este .zip. Os remédios,\n" +
      "rotinas, contas e manutenções que faltarem voltam aos calendários.\n" +
      "Para trazer os outros compromissos: no mesmo lugar, toque em Escolher .ics, um calendário de cada vez. O que já está no\n" +
      "calendário não entra de novo.\n",
  });
  // Os Anexos (anexos/indice.json e os arquivos), que voltam no Importar e no Restaurar
  return makeZip([...files, ...attachments]);
}

/** As entradas de um .zip (para os anexos do Importar e do Restaurar); um .json ou um .zip quebrado, nenhuma. */
export function zipEntries(buf) {
  if (!(buf.length > 3 && buf[0] === 0x50 && buf[1] === 0x4b)) return [];
  try {
    return readZip(buf);
  } catch {
    return [];
  }
}
const object = (v) => !!v && typeof v === "object" && !Array.isArray(v);
const full = (v) => (Array.isArray(v) ? v.length > 0 : object(v) && Object.keys(v).length > 0);

/**
 * Importar troca tudo o que o app guarda, então o arquivo precisa ser mesmo dele: com o app_name (todo Exportar e todo backup) ou, sem
 * ele, com as partes dos dados do app; e com alguma coisa dentro. Antes, bastava uma palavra em comum: o integracao.json, que fica na mesma pasta
 * dos backups, apagava as pessoas, os pontos e as marcações.
 */
function check(raw) {
  const refusal = (text) => Object.assign(new Error(text), { code: "invalid_format" });
  if (!object(raw)) throw notABackup(APP.nome);
  const name = typeof raw.app_name === "string" ? raw.app_name.slice(0, 40) : "";
  if (name && name !== "CronologIA") throw refusal(`Este arquivo é do ${name}. Escolha um backup do CronologIA.`);
  if (!name && !(object(raw.app) && object(raw.calendars))) throw notABackup(APP.nome);
  const score = object(raw.score) ? raw.score : {};
  const registrations = [raw.calendars, raw.checks, raw.events, score.entries, score.history].some(full);
  if (!registrations && !(name && full(raw.app))) throw name ? refusal("Este arquivo não tem nada para importar.") : notABackup(APP.nome);
  return raw;
}

/** A .zip backup or a .json file -> the raw app data (normalized later by the store). */
export function parseImport(buf, fileName = "") {
  let text;
  const isZip = buf.length > 3 && buf[0] === 0x50 && buf[1] === 0x4b;
  if (isZip || /\.zip$/i.test(fileName)) {
    const entries = readZip(buf).filter((e) => !e.name.startsWith("__MACOSX/") && !path.basename(e.name).startsWith("._"));
    const entry = entries.find((e) => path.basename(e.name) === "cronologia.json") || entries.find((e) => /\.json$/i.test(e.name));
    if (!entry) throw notABackup(APP.nome);
    text = entry.data.toString("utf8");
  } else {
    text = buf.toString("utf8");
  }
  let raw;
  try {
    raw = JSON.parse(text.replace(/^﻿/, ""));
  } catch {
    throw notABackup(APP.nome);
  }
  return check(raw);
}

// ------------------------------------------------------------------ versions

/** What a copy holds, for the list: calendars customized, points, marks. */
export function summarize(d) {
  return {
    calendars: Object.keys(d.calendars || {}).length,
    points: ((d.score && d.score.entries) || []).length,
    checks: Object.keys(d.checks || {}).length,
    // The copy of before Começar do zero has the events taken out of the calendars
    events: (Array.isArray(d.events) ? d.events : []).reduce((n, c) => n + ((c && Array.isArray(c.events) && c.events.length) || 0), 0),
  };
}

export class Backups extends BackupFolder {
  constructor(options) {
    super({ app: APP, ler: parseImport, ...options });
  }

  /** O .zip vem pronto: num temporário e depois o nome (um backup pela metade nunca aparece na lista), e ficam os mais novos, quantos a casa escolheu. */
  save(zip) {
    this.confere();
    const name = this.newName();
    const tmp = path.join(this.dir, `.${name}.${process.pid}.tmp`);
    fs.writeFileSync(tmp, zip);
    fs.renameSync(tmp, path.join(this.dir, name));
    this.trim(name);
    return { name, folder: this.folderLabel };
  }

  read(name) {
    return parseImport(this.bytes(name), name);
  }

  /** O .zip como está (os anexos dele voltam no Restaurar). */
  bytes(name) {
    return fs.readFileSync(this.arquivo(name));
  }
}

export const listVersions = (dir) => versions(dir, VERSION_RE, summarize);
export const readVersion = (dir, name) => version(dir, name, VERSION_RE);
