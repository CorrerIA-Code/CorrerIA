// A mudança de um app para o repositório novo. No Home Assistant, o app de outro repositório é outro app, com a pasta de dados vazia. O
// antigo guardou uma cópia completa da pasta dele (os dados, as fotos, as chaves, as senhas e as contas ligadas) na pasta share; o novo a
// recebe ao ligar, confere cada arquivo e só então apaga a cópia. O que já estava no app novo vai para uma pasta ao lado.
//
// share/<app>/mudanca/dados/…       os arquivos, como estavam na pasta de dados
// share/<app>/mudanca/mudanca.json  o app, a versão, quando e, de cada arquivo, o tamanho e o sha256
//
// O mesmo formato e as mesmas frases do shared/python/moved_app.py. O lado do app antigo, que já não existe, fica só nos testes (_old-app.mjs).
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

export const FOLDER = "mudanca";
export const STORES = "antes-da-mudanca";
const SLACK = 200 * 1024 * 1024;

export class ChangeError extends Error {}

const remove = (p) => fs.rmSync(p, { recursive: true, force: true, maxRetries: 5 });
const doMerge = (root, name) => path.join(root, ...name.split("/"));

/** Copia e devolve {tamanho, sha256}. Só este app lê a cópia. */
export function copy(src, to) {
  fs.mkdirSync(path.dirname(to), { recursive: true, mode: 0o700 });
  const h = crypto.createHash("sha256");
  const buf = Buffer.allocUnsafe(1024 * 1024);
  let dimension = 0;
  const a = fs.openSync(src, "r");
  try {
    const b = fs.openSync(to, "w", 0o600);
    try {
      for (let n; (n = fs.readSync(a, buf, 0, buf.length, null)); dimension += n) {
        h.update(buf.subarray(0, n));
        for (let wasDone = 0; wasDone < n; ) wasDone += fs.writeSync(b, buf, wasDone, n - wasDone);
      }
      fs.fsyncSync(b);
    } finally {
      fs.closeSync(b);
    }
  } finally {
    fs.closeSync(a);
  }
  return { tamanho: dimension, sha256: h.digest("hex") };
}

export function fits(folder, dimension) {
  const s = fs.statfsSync(folder);
  const free = Number(s.bavail) * Number(s.bsize);
  const mb = (n) => Math.round(n / 1048576);
  if (free < dimension + SLACK) throw new ChangeError(`Falta espaço no Home Assistant: a cópia precisa de ${mb(dimension + SLACK)} MB, e há ${mb(free)} MB livres.`);
}

export const total = (profiles) => Object.values(profiles).reduce((t, x) => t + x.tamanho, 0);

/** O aviso no sino do Home Assistant: quem reinstalou não olha o Registro. Sem o Home Assistant, nada. */
function onBell(app, service, message) {
  const key = process.env.SUPERVISOR_TOKEN;
  if (!key) return;
  fetch(`http://supervisor/core/api/services/persistent_notification/${service}`, {
    method: "POST",
    headers: { authorization: `Bearer ${key}`, "content-type": "application/json" },
    body: JSON.stringify({ notification_id: `mudanca-${app}`, ...(message ? { title: "Os dados do módulo antigo não chegaram", message } : {}) }),
    signal: AbortSignal.timeout(15000),
  }).then((r) => r.body?.cancel(), () => {});
}

const rightName = (n) => !!n && !/[\\:\0]/.test(n) && !n.split("/").some((p) => p === "" || p === "." || p === "..");

/**
 * No app novo, antes de abrir os dados: recebe a cópia que o antigo deixou. Devolve a ficha dela, ou null. Nunca derruba o app: se algo não
 * confere, a cópia fica onde está e o app abre com o que tem.
 */
export function receive(data, share, app, log = console.log) {
  const origin = path.join(share, FOLDER);
  const arriving = path.join(data, ".chegando");
  const checked = path.join(data, ".conferida");
  try {
    if (!fs.existsSync(checked)) {
      // senão, faltou luz no meio da troca: segue dela
      if (!fs.existsSync(path.join(origin, "mudanca.json"))) return null;
      const infoCard = JSON.parse(fs.readFileSync(path.join(origin, "mudanca.json"), "utf8"));
      if (infoCard?.app !== app) throw new ChangeError(`a cópia é do ${infoCard?.app}`);
      remove(arriving);
      fits(data, total(infoCard.arquivos));
      for (const [n, x] of Object.entries(infoCard.arquivos)) {
        if (!rightName(n)) throw new ChangeError(`nome de arquivo estranho: ${n.slice(0, 80)}`);
        const src = doMerge(path.join(origin, "dados"), n);
        const c = fs.lstatSync(src).isSymbolicLink() ? {} : copy(src, doMerge(arriving, n));
        if (c.tamanho !== x.tamanho || c.sha256 !== x.sha256) throw new ChangeError(`o arquivo ${n} não confere`);
      }
      fs.writeFileSync(path.join(arriving, "mudanca-recebida.json"), JSON.stringify({ versao: infoCard.versao, em: infoCard.em, arquivos: Object.keys(infoCard.arquivos).length }));
      fs.renameSync(arriving, checked);
    }
    const staleList = fs.readdirSync(data).filter((n) => n !== "options.json" && n !== ".conferida" && !n.startsWith(STORES));
    const newOnes = fs.readdirSync(checked);
    if (staleList.length && !newOnes.includes(".trocando")) {
      // o que o app novo já tinha fica ao lado
      const base = path.join(data, `${STORES}-${new Date().toISOString().replace(/\D/g, "").slice(0, 14)}`);
      let side = base;
      for (let k = 2; fs.existsSync(side); k++) side = `${base}-${k}`; // a troca que recomeçou no mesmo segundo
      fs.mkdirSync(side, { mode: 0o700 });
      for (const n of staleList) fs.renameSync(path.join(data, n), path.join(side, n));
    }
    fs.writeFileSync(path.join(checked, ".trocando"), "");
    for (const n of newOnes) if (n !== ".trocando") fs.renameSync(path.join(checked, n), path.join(data, n));
    remove(checked);
    const received = JSON.parse(fs.readFileSync(path.join(data, "mudanca-recebida.json"), "utf8"));
    remove(origin);
    onBell(app, "dismiss");
    log(`Mudança: ${received.arquivos} arquivos do módulo antigo (${received.versao}) recebidos e conferidos. A cópia da pasta share foi apagada.`);
    return received;
  } catch (e) {
    remove(arriving);
    log(`Mudança: não recebi os dados do módulo antigo (${e.message}). A cópia continua em ${origin}.`);
    onBell(app, "create", `Não recebi os dados do módulo antigo (${app}): ${e.message}. **Nada se perdeu**: a cópia continua guardada. Resolva isso e reinicie o módulo, que ele tenta de novo. Até lá, não desinstale o módulo antigo.`);
    return null;
  }
}
