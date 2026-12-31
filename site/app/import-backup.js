// Traz os dados dos apps de um backup do Home Assistant (o .tar que ele baixa, sem senha): a pasta /data de cada um dos 8 e, da pasta share, só
// as dos apps. Tudo é conferido numa pasta à parte antes de entrar no lugar, e nada é apagado: com --de-novo, os dados de agora vão para
// dados/antes-<dia e hora>.
//   node app/import-backup.js [arquivo.tar] [--de-novo]     (SITE_PASTA, por padrão /dados; SITE_BACKUP, a pasta do .tar, por padrão /backup)
import fs from "node:fs";
import path from "node:path";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { pathToFileURL } from "node:url";
import { createGunzip } from "node:zlib";
import { APPS } from "./lib/addresses.js";
import { readTar } from "./lib/tar.js";
import { tidy } from "./folders.js";

const COMMON_ONES = [...APPS.map((a) => a.id), "familia", "notebook"];

/** O que a pessoa precisa saber para tentar de novo: a mensagem vai para a tela sem o resto do erro. */
export class Interrupted extends Error {}

/** O .tar escolhido, ou o mais novo da pasta. */
export function find(folder, name) {
  if (name) {
    const file = path.resolve(folder, name);
    if (!fs.existsSync(file)) throw new Interrupted(`Não achei o arquivo ${name} na pasta backup.`);
    return file;
  }
  const l = fs.existsSync(folder) ? fs.readdirSync(folder).filter((x) => x.toLowerCase().endsWith(".tar")).map((x) => path.join(folder, x)) : [];
  if (!l.length) throw new Interrupted("Não achei nenhum arquivo .tar na pasta backup. Baixe o backup no Home Assistant e ponha o arquivo nela.");
  return l.sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)[0];
}

/** O tar de dentro (um app ou a pasta share), já sem a compressão. */
async function* fromInside(e) {
  const it = e.corpo()[Symbol.asyncIterator](), { value: one } = await it.next();
  if (!one) return;
  const everything = (async function* () {
    yield one;
    yield* it;
  })();
  if (one[0] === 0x1f && one[1] === 0x8b) {
    const z = createGunzip();
    const error = pipeline(Readable.from(everything), z).catch(() => {}); // o erro chega por quem lê o z
    yield* z;
    await error;
  } else if (one.toString("latin1", 257, 262) === "ustar") yield* everything;
  else throw new Interrupted("Este backup está protegido por senha. No Home Assistant, abra o backup e toque em Baixar: o arquivo que ele entrega vem sem a senha.");
}

/** Põe na pasta para o que `onde` disser de cada nome (null: fica de fora). Devolve {arquivos, bytes, atalhos}. */
async function drop(e, where) {
  const r = { arquivos: 0, bytes: 0, atalhos: 0 };
  for await (const x of readTar(fromInside(e))) {
    const parts = x.nome.split("/").filter((p) => p && p !== "."), to = parts.length ? where(parts) : null;
    if (!to) continue;
    if (parts.includes("..") || x.nome.startsWith("/")) throw new Interrupted(`O backup tem um nome de arquivo estranho: ${x.nome}`);
    if (x.tipo === "pasta") fs.mkdirSync(to, { recursive: true });
    else if (x.tipo === "arquivo") {
      fs.mkdirSync(path.dirname(to), { recursive: true });
      await pipeline(Readable.from(x.corpo()), fs.createWriteStream(to, { mode: (x.modo || 0o600) | 0o600 }));
      if (x.quando > 0) fs.utimesSync(to, x.quando, x.quando);
      r.arquivos++;
      r.bytes += x.tamanho;
    } else r.atalhos++; // os atalhos (o Chrome virtual deixa alguns) não fazem falta e poderiam apontar para fora
  }
  return r;
}

const hasData = (p) => fs.existsSync(p) && fs.readdirSync(p).some((x) => x !== "options.json");

/** Devolve {arquivo, veio: [{id, nome, versao, arquivos, bytes}], faltou: [nome], kept: [nome], antes: a pasta com os dados de antes ou ""}. faltou começa vazio; kept também
 *  não estava no backup, mas já tinha dados aqui, que continuam. */
export async function bring({ raiz: root, arquivo: file, deNovo: again = false, agora: now = new Date() }) {
  const busy = [...APPS.map((a) => a.id), "share"].filter((id) => hasData(path.join(root, id)));
  if (busy.length && !again) throw new Interrupted("Este site já tem dados. Para trazer tudo de novo do backup, repita com --de-novo no fim: os dados de agora ficam guardados numa pasta à parte.");
  const newOne = path.join(root, ".trazendo"), came = new Map();
  fs.rmSync(newOne, { recursive: true, force: true });
  fs.mkdirSync(newOne, { recursive: true });
  let info = null;
  try {
    for await (const e of readTar(fs.createReadStream(file))) {
      const name = e.nome.replace(/^\.\//, ""), m = /^([a-z0-9]+)_([a-z0-9_]+)\.tar(?:\.gz)?$/.exec(name), app = m && APPS.find((a) => a.slug === m[2]);
      if (name === "backup.json") info = JSON.parse(Buffer.concat(await Array.fromAsync(e.corpo())).toString("utf8"));
      else if (app) {
        if (came.has(app.id)) throw new Interrupted(`O backup tem dois ${app.nome}. Faça outro só com o que a casa usa.`);
        const base = path.join(newOne, app.id);
        came.set(app.id, { id: app.id, nome: app.nome, slug: `${m[1]}_${m[2]}`, ...(await drop(e, (p) => (p[0] === "data" ? path.join(base, ...p.slice(1)) : null))) });
      } else if (/^share\.tar(\.gz)?$/.test(name)) await drop(e, (p) => (COMMON_ONES.includes(p[0]) ? path.join(newOne, "share", ...p) : null));
    }
    if (!came.size) throw new Interrupted("Este backup não tem nenhum dos 8 módulos. No Home Assistant, faça um backup com os módulos marcados.");
  } catch (e) {
    fs.rmSync(newOne, { recursive: true, force: true });
    throw e instanceof Interrupted ? e : new Interrupted(`Não consegui ler o backup: ${e.message}. Baixe o arquivo de novo.`);
  }
  let before = "";
  if (busy.length) {
    before = path.join(root, `antes-${now.toLocaleString("sv-SE").replace(" ", "-").replaceAll(":", "")}`);
    fs.mkdirSync(before);
  }
  for (const id of fs.readdirSync(newOne)) {
    const home = path.join(root, id);
    if (busy.includes(id)) fs.renameSync(home, path.join(before, id));
    else fs.rmSync(home, { recursive: true, force: true }); // só o options.json vazio
    fs.renameSync(path.join(newOne, id), home);
  }
  fs.rmSync(newOne, { recursive: true, force: true });
  tidy(root);
  const missing = (withData) => APPS.filter((a) => !came.has(a.id) && busy.includes(a.id) === withData).map((a) => a.nome);
  const versions = new Map(((info && (info.addons || info.apps)) || []).map((a) => [a.slug, a.version]));
  return { arquivo: path.basename(file), veio: APPS.filter((a) => came.has(a.id)).map((a) => ({ ...came.get(a.id), versao: versions.get(came.get(a.id).slug) || "" })), faltou: missing(false), kept: missing(true), antes: before && path.basename(before) };
}

const dimension = (n) => (n < 1048576 ? `${Math.ceil(n / 1024)} KB` : `${(n / 1048576).toFixed(1).replace(".", ",")} MB`);

/** O programa: o que veio, o que não veio e o próximo passo. Devolve o código de saída. */
export async function program(args, env = process.env, says = console.log) {
  try {
    const file = find(env.SITE_BACKUP || "/backup", args.find((a) => !a.startsWith("--")));
    says(`Lendo ${path.basename(file)}…`);
    const r = await bring({ raiz: env.SITE_PASTA || "/dados", arquivo: file, deNovo: args.includes("--de-novo") });
    for (const a of r.veio) says(`  ${a.nome}${a.versao ? ` ${a.versao}` : ""}: ${a.arquivos} ${a.arquivos === 1 ? "arquivo" : "arquivos"}, ${dimension(a.bytes)}`);
    if (r.kept.length) says(`Não estavam no backup e continuam como estavam: ${r.kept.join(", ")}.`);
    if (r.faltou.length) says(`Não estavam no backup e começam vazios: ${r.faltou.join(", ")}.`);
    if (r.antes) says(`Os dados de antes estão em dados/${r.antes}.`);
    says("Pronto. Antes de abrir o site, pare os 8 módulos no Home Assistant: dois iguais ligados repetem os avisos e as tarefas.");
    return 0;
  } catch (e) {
    says(e instanceof Interrupted ? e.message : `Não deu: ${e.stack}`);
    return 1;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) process.exitCode = await program(process.argv.slice(2));
