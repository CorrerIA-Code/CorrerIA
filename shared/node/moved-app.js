// A mudança de um app para o repositório novo. No Home Assistant, o app de outro repositório é outro app, com a pasta de dados vazia. O
// antigo guarda uma cópia completa da pasta dele (os dados, as fotos, as chaves, as senhas e as contas ligadas) na pasta share; o novo a
// recebe ao ligar, confere cada arquivo e só então apaga a cópia. O que já estava no app novo vai para uma pasta ao lado.
//
// share/<app>/mudanca/dados/…       os arquivos, como estavam na pasta de dados
// share/<app>/mudanca/mudanca.json  o app, a versão, quando e, de cada arquivo, o tamanho e o sha256
//
// O mesmo formato e as mesmas frases do shared/python/moved_app.py.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const PASTA = "mudanca";
const FORA = new Set(["options.json", "mudanca-recebida.json"]); // o options.json é do Home Assistant: cada instalação tem o seu
const PONTAS = ["-wal", "-shm", "-journal", ".tmp", ".parte"];
export const GUARDA = "antes-da-mudanca";
const FOLGA = 200 * 1024 * 1024;

export class ErroMudanca extends Error {}

const tirar = (p) => fs.rmSync(p, { recursive: true, force: true, maxRetries: 5 });
const juntar = (raiz, nome) => path.join(raiz, ...nome.split("/"));

/** Os arquivos da pasta de dados que vão, pelo caminho com barras. Nada de atalho: poderia levar para fora dela. */
function* arquivos(raiz, rel = "") {
  for (const e of fs.readdirSync(path.join(raiz, rel), { withFileTypes: true }).sort((a, b) => (a.name < b.name ? -1 : 1))) {
    const nome = rel ? `${rel}/${e.name}` : e.name;
    if (e.isDirectory()) {
      if (rel || !(e.name.startsWith(GUARDA) || e.name.startsWith("."))) yield* arquivos(raiz, nome);
    } else if (e.isFile() && !PONTAS.some((p) => e.name.endsWith(p)) && (rel || !FORA.has(e.name))) yield nome;
  }
}

/** Copia e devolve {tamanho, sha256}. Só este app lê a cópia. */
function copiar(de, para) {
  fs.mkdirSync(path.dirname(para), { recursive: true, mode: 0o700 });
  const h = crypto.createHash("sha256");
  const buf = Buffer.allocUnsafe(1024 * 1024);
  let tamanho = 0;
  const a = fs.openSync(de, "r");
  try {
    const b = fs.openSync(para, "w", 0o600);
    try {
      for (let n; (n = fs.readSync(a, buf, 0, buf.length, null)); tamanho += n) {
        h.update(buf.subarray(0, n));
        for (let foi = 0; foi < n; ) foi += fs.writeSync(b, buf, foi, n - foi);
      }
      fs.fsyncSync(b);
    } finally {
      fs.closeSync(b);
    }
  } finally {
    fs.closeSync(a);
  }
  return { tamanho, sha256: h.digest("hex") };
}

function ehBanco(arq) {
  const f = fs.openSync(arq, "r");
  try {
    const b = Buffer.alloc(16);
    fs.readSync(f, b, 0, 16, 0);
    return b.toString("latin1") === "SQLite format 3\0";
  } finally {
    fs.closeSync(f);
  }
}

/** O banco em uso: a cópia do próprio SQLite, inteira mesmo com alguém gravando. */
function copiarBanco(de, para) {
  const { DatabaseSync } = process.getBuiltinModule("node:sqlite");
  const meio = `${para}.parte`;
  fs.mkdirSync(path.dirname(para), { recursive: true, mode: 0o700 });
  tirar(meio);
  const onde = pathToFileURL(de);
  onde.searchParams.set("mode", "rw");
  const c = new DatabaseSync(onde);
  try {
    c.exec("PRAGMA busy_timeout=30000");
    c.prepare("VACUUM INTO ?").run(meio);
  } finally {
    c.close();
  }
  try {
    return copiar(meio, para);
  } finally {
    tirar(meio);
  }
}

function cabe(pasta, tamanho) {
  const s = fs.statfsSync(pasta);
  const livre = Number(s.bavail) * Number(s.bsize);
  const mb = (n) => Math.round(n / 1048576);
  if (livre < tamanho + FOLGA) throw new ErroMudanca(`Falta espaço no Home Assistant: a cópia precisa de ${mb(tamanho + FOLGA)} MB, e há ${mb(livre)} MB livres.`);
}

const soma = (fichas) => Object.values(fichas).reduce((t, x) => t + x.tamanho, 0);

/** No app antigo: guarda a cópia completa na pasta share. Devolve {arquivos, tamanho}. ErroMudanca: a frase para a tela. */
export function preparar(dados, share, app, versao) {
  try {
    fs.mkdirSync(share, { recursive: true });
  } catch (e) {
    throw new ErroMudanca(`Não consegui abrir a pasta share do Home Assistant (${e.message}).`);
  }
  const nomes = [...arquivos(dados)];
  if (!nomes.length) throw new ErroMudanca("Este módulo ainda não tem dados para levar.");
  cabe(share, nomes.reduce((t, n) => t + fs.statSync(juntar(dados, n)).size, 0));
  const pronta = path.join(share, PASTA);
  const parte = `${pronta}.parte`;
  tirar(parte);
  const fichas = {};
  try {
    fs.mkdirSync(parte, { mode: 0o700 });
    for (const n of nomes) {
      const [de, para] = [juntar(dados, n), juntar(path.join(parte, "dados"), n)];
      try {
        fichas[n] = ehBanco(de) ? copiarBanco(de, para) : copiar(de, para);
      } catch (e) {
        if (e.code !== "ENOENT") throw e; // saiu no meio (uma cópia antiga apagada na hora)
      }
    }
    const ficha = { app, versao, em: new Date().toISOString(), arquivos: fichas };
    fs.writeFileSync(path.join(parte, "mudanca.json"), JSON.stringify(ficha), { mode: 0o600, flush: true });
    tirar(pronta);
    fs.renameSync(parte, pronta);
  } catch (e) {
    tirar(parte);
    throw new ErroMudanca(`Não consegui guardar a cópia (${e.message}). Nada mudou neste módulo.`);
  }
  return { arquivos: Object.keys(fichas).length, tamanho: soma(fichas) };
}

/** Apaga a cópia guardada na pasta share, também a que ficou pela metade: ela tem as chaves e as senhas. */
export function desistir(share) {
  tirar(path.join(share, PASTA));
  tirar(path.join(share, `${PASTA}.parte`));
}

/** A cópia que espera o app novo: {versao, em, arquivos, tamanho}, ou null. */
export function guardada(share) {
  try {
    const d = JSON.parse(fs.readFileSync(path.join(share, PASTA, "mudanca.json"), "utf8"));
    return { versao: d.versao, em: d.em, arquivos: Object.keys(d.arquivos).length, tamanho: soma(d.arquivos) };
  } catch {
    return null;
  }
}

/** O aviso no sino do Home Assistant: quem reinstalou não olha o Registro. Sem o Home Assistant, nada. */
function noSino(app, servico, message) {
  const chave = process.env.SUPERVISOR_TOKEN;
  if (!chave) return;
  fetch(`http://supervisor/core/api/services/persistent_notification/${servico}`, {
    method: "POST",
    headers: { authorization: `Bearer ${chave}`, "content-type": "application/json" },
    body: JSON.stringify({ notification_id: `mudanca-${app}`, ...(message ? { title: "Os dados do módulo antigo não chegaram", message } : {}) }),
    signal: AbortSignal.timeout(15000),
  }).then((r) => r.body?.cancel(), () => {});
}

const nomeCerto = (n) => !!n && !/[\\:\0]/.test(n) && !n.split("/").some((p) => p === "" || p === "." || p === "..");

/**
 * No app novo, antes de abrir os dados: recebe a cópia que o antigo deixou. Devolve a ficha dela, ou null. Nunca derruba o app: se algo não
 * confere, a cópia fica onde está e o app abre com o que tem.
 */
export function receber(dados, share, app, log = console.log) {
  const origem = path.join(share, PASTA);
  const chegando = path.join(dados, ".chegando");
  const conferida = path.join(dados, ".conferida");
  try {
    if (!fs.existsSync(conferida)) {
      // senão, faltou luz no meio da troca: segue dela
      if (!fs.existsSync(path.join(origem, "mudanca.json"))) return null;
      const ficha = JSON.parse(fs.readFileSync(path.join(origem, "mudanca.json"), "utf8"));
      if (ficha?.app !== app) throw new ErroMudanca(`a cópia é do ${ficha?.app}`);
      tirar(chegando);
      cabe(dados, soma(ficha.arquivos));
      for (const [n, x] of Object.entries(ficha.arquivos)) {
        if (!nomeCerto(n)) throw new ErroMudanca(`nome de arquivo estranho: ${n.slice(0, 80)}`);
        const de = juntar(path.join(origem, "dados"), n);
        const c = fs.lstatSync(de).isSymbolicLink() ? {} : copiar(de, juntar(chegando, n));
        if (c.tamanho !== x.tamanho || c.sha256 !== x.sha256) throw new ErroMudanca(`o arquivo ${n} não confere`);
      }
      fs.writeFileSync(path.join(chegando, "mudanca-recebida.json"), JSON.stringify({ versao: ficha.versao, em: ficha.em, arquivos: Object.keys(ficha.arquivos).length }));
      fs.renameSync(chegando, conferida);
    }
    const velhos = fs.readdirSync(dados).filter((n) => n !== "options.json" && n !== ".conferida" && !n.startsWith(GUARDA));
    const novos = fs.readdirSync(conferida);
    if (velhos.length && !novos.includes(".trocando")) {
      // o que o app novo já tinha fica ao lado
      const base = path.join(dados, `${GUARDA}-${new Date().toISOString().replace(/\D/g, "").slice(0, 14)}`);
      let lado = base;
      for (let k = 2; fs.existsSync(lado); k++) lado = `${base}-${k}`; // a troca que recomeçou no mesmo segundo
      fs.mkdirSync(lado, { mode: 0o700 });
      for (const n of velhos) fs.renameSync(path.join(dados, n), path.join(lado, n));
    }
    fs.writeFileSync(path.join(conferida, ".trocando"), "");
    for (const n of novos) if (n !== ".trocando") fs.renameSync(path.join(conferida, n), path.join(dados, n));
    tirar(conferida);
    const recebida = JSON.parse(fs.readFileSync(path.join(dados, "mudanca-recebida.json"), "utf8"));
    tirar(origem);
    noSino(app, "dismiss");
    log(`Mudança: ${recebida.arquivos} arquivos do módulo antigo (${recebida.versao}) recebidos e conferidos. A cópia da pasta share foi apagada.`);
    return recebida;
  } catch (e) {
    tirar(chegando);
    log(`Mudança: não recebi os dados do módulo antigo (${e.message}). A cópia continua em ${origem}.`);
    noSino(app, "create", `Não recebi os dados do módulo antigo (${app}): ${e.message}. **Nada se perdeu**: a cópia continua guardada. Resolva isso e reinicie o módulo, que ele tenta de novo. Até lá, não desinstale o módulo antigo.`);
    return null;
  }
}
