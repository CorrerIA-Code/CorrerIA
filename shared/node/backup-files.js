// Os arquivos de cópia dos três apps em Node: os backups na pasta share, as Versões anteriores e o arquivo que chega no
// Importar. O que vai dentro e o que se lê de volta é de cada app (data/data.js).
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { everyDays, freeIn, howMany, spare } from "./kept-copies.js";

const pad = (n) => String(n).padStart(2, "0");
/** O .json, lido inteiro (o de uma casa tem poucos MB), e o .zip aberto. */
export const MAX_DATA = 100 * 1024 * 1024;
export const MAX_OPEN = 4 * 1024 ** 3;

export const fileStamp = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}`;
export const dateTime = (ms) => {
  const d = new Date(ms);
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
};
export const safeName = (name, otherwise) =>
  (name || otherwise)
    .replace(/[\\/:*?"<>|\u0000-\u001f]/g, "-")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 60) || otherwise;
export const csvCell = (v) => {
  const s = String(v == null ? "" : v);
  return /[";\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

const error = (code, text) => Object.assign(new Error(text), { code });
export const diskError = (err) => (["ENOSPC", "EDQUOT"].includes(err.code) ? error("no_space", "O disco do Home Assistant está cheio. Apague backups antigos em Configurações › Sistema › Backups e tente de novo.") : err);
export const notABackup = (name) => error("invalid_format", `Este arquivo não é um backup do ${name}. Escolha o arquivo de um Exportar ou de um backup.`);

/** O arquivo do Importar, aos pedaços, direto para o disco; -> o tamanho (acima do máximo, o resto não é guardado). */
export async function receiveFile(req, file, max) {
  let size = 0;
  let failure = null;
  const fh = await fs.promises.open(file, "w", 0o600).catch((err) => void (failure = err));
  try {
    for await (const c of req) {
      size += c.length;
      if (size > max * 4) req.destroy();
      if (size <= max && !failure) await fh.appendFile(c).catch((err) => void (failure = err));
    }
  } finally {
    if (fh) await fh.close();
  }
  if (failure) throw diskError(failure);
  return size;
}

/** A pasta share/<app>, com os backups. app: {nome, chave}; ler(arquivo, nome): o parseImport do app. */
export class BackupFolder {
  /** livre(dir): the bytes free in the folder (the tests give another); options(): what the house chose (kept-copies.js). */
  constructor({ app, ler: read, dir, folderLabel = `share/${app.chave}`, livre: free = freeIn, options = () => ({}) }) {
    this.app = app;
    this.ler = read;
    this.dir = dir;
    this.folderLabel = folderLabel;
    this.livre = free;
    this.options = options;
    this.re = new RegExp(`^${app.chave}-[\\w-]+\\.zip$`);
  }

  /** What a backup cut in the middle (the power went) left in the folder goes. */
  limpar() {
    if (!this.available()) return;
    for (const f of fs.readdirSync(this.dir)) if (/^\.backup-[a-f0-9]{8}\.parte$/.test(f)) fs.rmSync(path.join(this.dir, f), { force: true });
  }

  available() {
    try {
      fs.mkdirSync(this.dir, { recursive: true });
      fs.accessSync(this.dir, fs.constants.W_OK);
      return true;
    } catch {
      return false;
    }
  }

  /** Sem poder gravar na pasta, por quê. */
  confere() {
    if (!this.available()) throw error("no_share", `O ${this.app.nome} não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e reinicie o ${this.app.nome} em Configurações › Aplicativos do Home Assistant.`);
  }

  list() {
    if (!this.available()) return { available: false, folder: this.folderLabel, backups: [] };
    const backups = fs
      .readdirSync(this.dir)
      .filter((f) => this.re.test(f))
      .map((name) => {
        const st = fs.statSync(path.join(this.dir, name));
        return { name, size: st.size, date: st.mtimeMs };
      })
      .sort((a, b) => b.date - a.date);
    return { available: true, folder: this.folderLabel, backups, ...(this.noSpace() ? { sem_espaco: true } : {}) };
  }

  /** Less free space in the folder than the house wants to leave (without an answer from the system, there is space). */
  noSpace() {
    try {
      return this.livre(this.dir) < spare(this.options());
    } catch {
      return false;
    }
  }

  /** Criar backup sozinho: a pasta deixa gravar e não há nenhum dos últimos dias que a casa escolheu (o do botão também conta). */
  falta(now = Date.now()) {
    const { available, backups } = this.list();
    return available && !backups.some((b) => Math.abs(now - b.date) < everyDays(this.options()) * 86400000); // o de data no futuro (o relógio que voltou) não conta
  }

  /** Os mais velhos saem (cada um leva as fotos: a pasta share enchia), menos o de agora; quantos ficam é a casa que diz. */
  trim(now) {
    const keep = howMany(this.options(), "backup_guardar", this.dir, this.livre);
    for (const old of this.list().backups.filter((b) => b.name !== now).slice(keep - 1)) {
      try {
        fs.rmSync(path.join(this.dir, old.name), { force: true });
      } catch {
        /* fica para o próximo */
      }
    }
  }

  /** O nome de um backup de agora; dois no mesmo minuto ganham um número. */
  newName() {
    const base = `${this.app.chave}-${fileStamp()}`;
    let name = `${base}.zip`;
    for (let n = 2; fs.existsSync(path.join(this.dir, name)); n++) name = `${base}-${n}.zip`;
    return name;
  }

  /** zip: what zipStream gives (shared/zip.js). The file only gets its name when it is whole: a full disk leaves no broken backup in the list. */
  async save(zip) {
    this.confere();
    const part = path.join(this.dir, `.backup-${crypto.randomBytes(4).toString("hex")}.parte`);
    let name;
    try {
      const fh = await fs.promises.open(part, "w");
      try {
        await zip.write((b) => fh.appendFile(b));
      } finally {
        await fh.close();
      }
      name = this.newName();
      fs.renameSync(part, path.join(this.dir, name));
    } catch (err) {
      fs.rmSync(part, { force: true });
      throw diskError(err);
    }
    this.trim(name);
    return { name, folder: this.folderLabel };
  }

  /** O caminho de um backup que existe. */
  arquivo(name) {
    if (!this.re.test(name || "")) throw error("invalid_format", "Backup inválido.");
    const full = path.join(this.dir, name);
    if (!fs.existsSync(full)) throw error("not_found", "Esse backup não existe mais.");
    return full;
  }

  read(name) {
    return this.ler(this.arquivo(name), name);
  }
}

/** As Versões anteriores de uma pasta, da mais nova para a mais velha: {name, when, reason, ...resumo(dados)}. */
export function listVersions(dir, re, summary) {
  if (!fs.existsSync(dir)) return [];
  const out = [];
  // by when they were made (two in the same second: the later one first)
  const key = (name) => {
    const m = re.exec(name);
    return m ? m[1] + m[2] + (m[3] || "") : name;
  };
  for (const name of fs.readdirSync(dir).sort((a, b) => key(b).localeCompare(key(a)) || b.localeCompare(a))) {
    const m = re.exec(name);
    if (!m) continue;
    try {
      const d = JSON.parse(fs.readFileSync(path.join(dir, name), "utf8"));
      const [, ymd, hms, ms, reason] = m;
      const when = new Date(+ymd.slice(0, 4), +ymd.slice(4, 6) - 1, +ymd.slice(6, 8), +hms.slice(0, 2), +hms.slice(2, 4), +hms.slice(4, 6), +(ms || 0)).getTime();
      out.push({ name, when, reason: reason || "auto", ...summary(d) });
    } catch {
      /* skip broken file */
    }
  }
  return out;
}

export function readVersion(dir, name, re) {
  if (!re.test(name || "")) throw error("invalid_format", "Versão inválida.");
  const full = path.join(dir, name);
  if (!fs.existsSync(full)) throw error("not_found", "Essa versão não existe mais.");
  return JSON.parse(fs.readFileSync(full, "utf8"));
}
/** O nome de uma versão: <app>-AAAAMMDD-HHMMSS[mmm]-<motivo>.json. */
export const versionRe = (key) => new RegExp(`^${key}-(\\d{8})-(\\d{6})(\\d{3})?-?([\\w-]*)\\.json$`);
