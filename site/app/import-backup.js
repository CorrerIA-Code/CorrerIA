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
import { lerTar } from "./lib/tar.js";
import { arrumar } from "./folders.js";

const COMUNS = [...APPS.map((a) => a.id), "familia", "notebook"];

/** O que a pessoa precisa saber para tentar de novo: a mensagem vai para a tela sem o resto do erro. */
export class Parou extends Error {}

/** O .tar escolhido, ou o mais novo da pasta. */
export function achar(pasta, nome) {
  if (nome) {
    const arq = path.resolve(pasta, nome);
    if (!fs.existsSync(arq)) throw new Parou(`Não achei o arquivo ${nome} na pasta backup.`);
    return arq;
  }
  const l = fs.existsSync(pasta) ? fs.readdirSync(pasta).filter((x) => x.toLowerCase().endsWith(".tar")).map((x) => path.join(pasta, x)) : [];
  if (!l.length) throw new Parou("Não achei nenhum arquivo .tar na pasta backup. Baixe o backup no Home Assistant e ponha o arquivo nela.");
  return l.sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)[0];
}

/** O tar de dentro (um app ou a pasta share), já sem a compressão. */
async function* deDentro(e) {
  const it = e.corpo()[Symbol.asyncIterator](), { value: um } = await it.next();
  if (!um) return;
  const tudo = (async function* () {
    yield um;
    yield* it;
  })();
  if (um[0] === 0x1f && um[1] === 0x8b) {
    const z = createGunzip();
    const erro = pipeline(Readable.from(tudo), z).catch(() => {}); // o erro chega por quem lê o z
    yield* z;
    await erro;
  } else if (um.toString("latin1", 257, 262) === "ustar") yield* tudo;
  else throw new Parou("Este backup está protegido por senha. No Home Assistant, abra o backup e toque em Baixar: o arquivo que ele entrega vem sem a senha.");
}

/** Põe na pasta para o que `onde` disser de cada nome (null: fica de fora). Devolve {arquivos, bytes, atalhos}. */
async function soltar(e, onde) {
  const r = { arquivos: 0, bytes: 0, atalhos: 0 };
  for await (const x of lerTar(deDentro(e))) {
    const partes = x.nome.split("/").filter((p) => p && p !== "."), para = partes.length ? onde(partes) : null;
    if (!para) continue;
    if (partes.includes("..") || x.nome.startsWith("/")) throw new Parou(`O backup tem um nome de arquivo estranho: ${x.nome}`);
    if (x.tipo === "pasta") fs.mkdirSync(para, { recursive: true });
    else if (x.tipo === "arquivo") {
      fs.mkdirSync(path.dirname(para), { recursive: true });
      await pipeline(Readable.from(x.corpo()), fs.createWriteStream(para, { mode: (x.modo || 0o600) | 0o600 }));
      if (x.quando > 0) fs.utimesSync(para, x.quando, x.quando);
      r.arquivos++;
      r.bytes += x.tamanho;
    } else r.atalhos++; // os atalhos (o Chrome virtual deixa alguns) não fazem falta e poderiam apontar para fora
  }
  return r;
}

const temDados = (p) => fs.existsSync(p) && fs.readdirSync(p).some((x) => x !== "options.json");

/** Devolve {arquivo, veio: [{id, nome, versao, arquivos, bytes}], faltou: [nome], antes: a pasta com os dados de antes ou ""}. */
export async function trazer({ raiz, arquivo, deNovo = false, agora = new Date() }) {
  const ocupados = [...APPS.map((a) => a.id), "share"].filter((id) => temDados(path.join(raiz, id)));
  if (ocupados.length && !deNovo) throw new Parou("Este site já tem dados. Para trazer tudo de novo do backup, repita com --de-novo no fim: os dados de agora ficam guardados numa pasta à parte.");
  const nova = path.join(raiz, ".trazendo"), veio = new Map();
  fs.rmSync(nova, { recursive: true, force: true });
  fs.mkdirSync(nova, { recursive: true });
  let info = null;
  try {
    for await (const e of lerTar(fs.createReadStream(arquivo))) {
      const nome = e.nome.replace(/^\.\//, ""), m = /^([a-z0-9]+)_([a-z0-9_]+)\.tar(?:\.gz)?$/.exec(nome), app = m && APPS.find((a) => a.slug === m[2]);
      if (nome === "backup.json") info = JSON.parse(Buffer.concat(await Array.fromAsync(e.corpo())).toString("utf8"));
      else if (app) {
        if (veio.has(app.id)) throw new Parou(`O backup tem dois ${app.nome}. Faça outro só com o que a casa usa.`);
        const base = path.join(nova, app.id);
        veio.set(app.id, { id: app.id, nome: app.nome, slug: `${m[1]}_${m[2]}`, ...(await soltar(e, (p) => (p[0] === "data" ? path.join(base, ...p.slice(1)) : null))) });
      } else if (/^share\.tar(\.gz)?$/.test(nome)) await soltar(e, (p) => (COMUNS.includes(p[0]) ? path.join(nova, "share", ...p) : null));
    }
    if (!veio.size) throw new Parou("Este backup não tem nenhum dos 8 módulos. No Home Assistant, faça um backup com os módulos marcados.");
  } catch (e) {
    fs.rmSync(nova, { recursive: true, force: true });
    throw e instanceof Parou ? e : new Parou(`Não consegui ler o backup: ${e.message}. Baixe o arquivo de novo.`);
  }
  let antes = "";
  if (ocupados.length) {
    antes = path.join(raiz, `antes-${agora.toLocaleString("sv-SE").replace(" ", "-").replaceAll(":", "")}`);
    fs.mkdirSync(antes);
  }
  for (const id of fs.readdirSync(nova)) {
    const casa = path.join(raiz, id);
    if (ocupados.includes(id)) fs.renameSync(casa, path.join(antes, id));
    else fs.rmSync(casa, { recursive: true, force: true }); // só o options.json vazio
    fs.renameSync(path.join(nova, id), casa);
  }
  fs.rmSync(nova, { recursive: true, force: true });
  arrumar(raiz);
  const versoes = new Map(((info && (info.addons || info.apps)) || []).map((a) => [a.slug, a.version]));
  return { arquivo: path.basename(arquivo), veio: APPS.filter((a) => veio.has(a.id)).map((a) => ({ ...veio.get(a.id), versao: versoes.get(veio.get(a.id).slug) || "" })), faltou: APPS.filter((a) => !veio.has(a.id)).map((a) => a.nome), antes: antes && path.basename(antes) };
}

const tamanho = (n) => (n < 1048576 ? `${Math.ceil(n / 1024)} KB` : `${(n / 1048576).toFixed(1).replace(".", ",")} MB`);

/** O programa: o que veio, o que não veio e o próximo passo. Devolve o código de saída. */
export async function programa(args, env = process.env, diz = console.log) {
  try {
    const arquivo = achar(env.SITE_BACKUP || "/backup", args.find((a) => !a.startsWith("--")));
    diz(`Lendo ${path.basename(arquivo)}…`);
    const r = await trazer({ raiz: env.SITE_PASTA || "/dados", arquivo, deNovo: args.includes("--de-novo") });
    for (const a of r.veio) diz(`  ${a.nome}${a.versao ? ` ${a.versao}` : ""}: ${a.arquivos} ${a.arquivos === 1 ? "arquivo" : "arquivos"}, ${tamanho(a.bytes)}`);
    if (r.faltou.length) diz(`Não estavam no backup e começam vazios: ${r.faltou.join(", ")}.`);
    if (r.antes) diz(`Os dados de antes estão em dados/${r.antes}.`);
    diz("Pronto. Antes de abrir o site, pare os 8 módulos no Home Assistant: dois iguais ligados repetem os avisos e as tarefas.");
    return 0;
  } catch (e) {
    diz(e instanceof Parou ? e.message : `Não deu: ${e.stack}`);
    return 1;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) process.exitCode = await programa(process.argv.slice(2));
