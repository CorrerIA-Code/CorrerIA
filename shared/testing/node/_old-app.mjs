// O lado do app antigo na mudança de repositório (não é um arquivo de teste): guarda a cópia que o app novo recebe (shared/node/moved-app.js). Os apps
// antigos já saíram do ar; os testes usam isto para montar uma cópia como a que eles deixaram.
//
//   import * as moved from "../rootfs/app/shared/moved-app.js";
//   const { prepare, giveUp, stored } = oldApp(moved);
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const OUT_MARK = new Set(["options.json", "mudanca-recebida.json"]); // o options.json é do Home Assistant: cada instalação tem o seu
const ENDS = ["-wal", "-shm", "-journal", ".tmp", ".parte"];
const remove = (p) => fs.rmSync(p, { recursive: true, force: true, maxRetries: 5 });
const doMerge = (root, name) => path.join(root, ...name.split("/"));

export function oldApp({ FOLDER, STORES, ChangeError, copy, fits, total }) {
  /** Os arquivos da pasta de dados que vão, pelo caminho com barras. Nada de atalho: poderia levar para fora dela. */
  function* files(root, rel = "") {
    for (const e of fs.readdirSync(path.join(root, rel), { withFileTypes: true }).sort((a, b) => (a.name < b.name ? -1 : 1))) {
      const name = rel ? `${rel}/${e.name}` : e.name;
      if (e.isDirectory()) {
        if (rel || !(e.name.startsWith(STORES) || e.name.startsWith("."))) yield* files(root, name);
      } else if (e.isFile() && !ENDS.some((p) => e.name.endsWith(p)) && (rel || !OUT_MARK.has(e.name))) yield name;
    }
  }

  function isBank(file) {
    const f = fs.openSync(file, "r");
    try {
      const b = Buffer.alloc(16);
      fs.readSync(f, b, 0, 16, 0);
      return b.toString("latin1") === "SQLite format 3\0";
    } finally {
      fs.closeSync(f);
    }
  }

  /** O banco em uso: a cópia do próprio SQLite, inteira mesmo com alguém gravando. */
  function copyDatabase(src, to) {
    const { DatabaseSync } = process.getBuiltinModule("node:sqlite");
    const middle = `${to}.parte`;
    fs.mkdirSync(path.dirname(to), { recursive: true, mode: 0o700 });
    remove(middle);
    const where = pathToFileURL(src);
    where.searchParams.set("mode", "rw");
    const c = new DatabaseSync(where);
    try {
      c.exec("PRAGMA busy_timeout=30000");
      c.prepare("VACUUM INTO ?").run(middle);
    } finally {
      c.close();
    }
    try {
      return copy(middle, to);
    } finally {
      remove(middle);
    }
  }

  /** No app antigo: guarda a cópia completa na pasta share. Devolve {arquivos, tamanho}. ChangeError: a frase para a tela. */
  function prepare(data, share, app, version) {
    try {
      fs.mkdirSync(share, { recursive: true });
    } catch (e) {
      throw new ChangeError(`Não consegui abrir a pasta share do Home Assistant (${e.message}).`);
    }
    const names = [...files(data)];
    if (!names.length) throw new ChangeError("Este módulo ainda não tem dados para levar.");
    fits(share, names.reduce((t, n) => t + fs.statSync(doMerge(data, n)).size, 0));
    const ready = path.join(share, FOLDER);
    const part = `${ready}.parte`;
    remove(part);
    const profiles = {};
    try {
      fs.mkdirSync(part, { mode: 0o700 });
      for (const n of names) {
        const [src, to] = [doMerge(data, n), doMerge(path.join(part, "dados"), n)];
        try {
          profiles[n] = isBank(src) ? copyDatabase(src, to) : copy(src, to);
        } catch (e) {
          if (e.code !== "ENOENT") throw e; // saiu no meio (uma cópia antiga apagada na hora)
        }
      }
      const infoCard = { app, versao: version, em: new Date().toISOString(), arquivos: profiles };
      fs.writeFileSync(path.join(part, "mudanca.json"), JSON.stringify(infoCard), { mode: 0o600, flush: true });
      remove(ready);
      fs.renameSync(part, ready);
    } catch (e) {
      remove(part);
      throw new ChangeError(`Não consegui guardar a cópia (${e.message}). Nada mudou neste módulo.`);
    }
    return { arquivos: Object.keys(profiles).length, tamanho: total(profiles) };
  }

  /** Apaga a cópia guardada na pasta share, também a que ficou pela metade: ela tem as chaves e as senhas. */
  function giveUp(share) {
    remove(path.join(share, FOLDER));
    remove(path.join(share, `${FOLDER}.parte`));
  }

  /** A cópia que espera o app novo: {versao, em, arquivos, tamanho}, ou null. */
  function stored(share) {
    try {
      const d = JSON.parse(fs.readFileSync(path.join(share, FOLDER, "mudanca.json"), "utf8"));
      return { versao: d.versao, em: d.em, arquivos: Object.keys(d.arquivos).length, tamanho: total(d.arquivos) };
    } catch {
      return null;
    }
  }

  return { prepare, giveUp, stored };
}
