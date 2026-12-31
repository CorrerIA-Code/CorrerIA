// A Memória da IA: o que a casa pediu para a IA lembrar em toda conversa. Uma lista só, da casa, compartilhada por todos os apps da família: fica na
// pasta share do Home Assistant (share/familia/memoria_ia.json), e não dentro de um app. Cada app tem o cartão Memória da IA (Configurações ›
// Integrações), que lê e escreve aqui, e põe as frases na frente das instruções da IA dele. Funciona com um app só instalado. Arquivo igual nos apps
// em Node; nos apps em Python, ai_memory.py faz o mesmo. Só módulos do Node. O arquivo: {versao: 1, gravado_em, lista: [{id,
// texto, em, app, quem?}]}.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

export const ARCHIVE_FILE = process.env.MEMORIA_IA_ARQ || "/share/familia/memoria_ia.json";
export const MAX_LETTERS = 4000; // de uma frase
// Travas contra um defeito, bem acima do uso de uma casa: as frases vão em toda pergunta, e o pedido à IA tem um tamanho
export const MAX_SENTENCES = 1000;
export const MAX_TOTAL = 60000;
export const TITLE = "O que a casa pediu para lembrar (preferências da casa; use quando tiver a ver com o que você está fazendo):";
const VALID_MS = 30 * 1000; // a lista lida fica guardada este tempo (outro app pode ter escrito)
const kept = new Map(); // arquivo -> {em, lista}

/** O que dizer à pessoa. */
export class MemoryFailure extends Error {
  constructor(message) {
    super(message);
    this.code = "invalid_format";
  }
}

const pad = (n) => String(n).padStart(2, "0");
/** 2026-11-02T09:30:00-0300, como o ai_memory.py. */
export function nowIso(d = new Date()) {
  const o = -d.getTimezoneOffset();
  const s = o < 0 ? "-" : "+";
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}${s}${pad(Math.floor(Math.abs(o) / 60))}${pad(Math.abs(o) % 60)}`;
}

const one = (v) => String(v == null ? "" : v).replace(/\s+/g, " ").trim();
const newIdFor = () => crypto.randomBytes(4).toString("hex");

function clean(itemList) {
  const out = [];
  const seenItems = new Set();
  for (const x of Array.isArray(itemList) ? itemList : []) {
    if (!x || typeof x !== "object" || Array.isArray(x)) continue;
    const text = one(x.texto).slice(0, MAX_LETTERS);
    if (text.length < 3 || seenItems.has(text.toLowerCase())) continue;
    seenItems.add(text.toLowerCase());
    const f = { id: String(x.id || newIdFor()).slice(0, 16), texto: text, em: String(x.em || "").slice(0, 40), app: String(x.app || "").slice(0, 30) };
    if (x.quem) f.quem = String(x.quem).slice(0, 60);
    out.push(f);
  }
  return out.slice(0, MAX_SENTENCES);
}

/** O arquivo: {lista} ou, quando ele existe e não abre (cortado, sem permissão, outro formato), {lista: [], erro}. */
function readFile(file) {
  let v;
  try {
    v = JSON.parse(fs.readFileSync(file, "utf8"));
  } catch (e) {
    // sem o arquivo (ENOENT; ENOTDIR: uma pasta do caminho é um arquivo): lista vazia, e gravar pode
    return e.code === "ENOENT" || e.code === "ENOTDIR" ? { lista: [] } : { lista: [], erro: e.code || "arquivo estragado" };
  }
  if (!v || typeof v !== "object" || !Array.isArray(v.lista)) return { lista: [], erro: "arquivo estragado" };
  return { lista: clean(v.lista) };
}

/** A lista de agora: [{id, texto, em, app, quem?}]. Sem o arquivo, ou com ele estragado, []. */
export function read(file = ARCHIVE_FILE, now = Date.now(), recent = false) {
  const g = kept.get(file);
  if (g && !recent && now - g.em >= 0 && now - g.em < VALID_MS) return g.lista.map((x) => ({ ...x }));
  const { lista: itemList } = readFile(file);
  kept.set(file, { em: now, lista: itemList });
  return itemList.map((x) => ({ ...x }));
}

/** A lista para mudar e gravar: lida de novo (outro app pode ter escrito). O arquivo existe e não abre: recusa, e as
 *  frases que estão nele ficam (gravar a lista vazia mais a frase nova apagaria todas). */
function readToWrite(file) {
  const { lista: itemList, erro: error } = readFile(file);
  if (error) {
    console.error(`[memória da IA] não abri ${file}: ${error}`); // o motivo é do Registro, e não da tela
    throw new MemoryFailure("Não consegui ler a memória na pasta share. Nada mudou. Veja o motivo no Registro do módulo.");
  }
  kept.set(file, { em: Date.now(), lista: itemList });
  return itemList.map((x) => ({ ...x }));
}

const WAIT_MS = 3000; // quanto esperar pela mesma trava (o outro app parado no meio da gravação)
const STALE_ITEM_MS = 10000; // uma trava mais velha que isto ficou de um app que caiu
const LIMIT_MS = 30000; // e a espera toda, com vários apps gravando em fila
// A trava ocupada: existe (EEXIST) ou, no Windows, a que outro app acabou de tirar ainda está saindo (EPERM, EACCES, EBUSY)
const BUSY = new Set(["EEXIST", "EPERM", "EACCES", "EBUSY"]);
const sleeps = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);

/** A vez de gravar entre os apps: uma pasta ao lado do arquivo (criar a pasta é um passo só, também entre os apps que
 *  dividem a pasta share). Sem ela, dois apps gravando no mesmo instante liam a mesma lista e um apagava a frase do outro.
 *  Se a vez não vem (a pasta share não deixa criar, ou outro app demora), grava assim mesmo: melhor que não guardar.
 *  A espera de WAIT_MS conta para a mesma trava: com vários apps gravando em fila, cada um põe e tira a sua, e quem espera
 *  recomeça a conta a cada trava nova (antes, passava dos 3 s na fila, gravava sem a vez e uma frase se perdia). */
function inTurn(file, fn) {
  const lock = `${file}.trava`;
  const limit = Date.now() + LIMIT_MS;
  let end = Date.now() + WAIT_MS;
  let sight = "";
  let iHave = false;
  for (;;) {
    try {
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.mkdirSync(lock);
      iHave = true;
      break;
    } catch (e) {
      if (!e || !BUSY.has(e.code)) break;
      try {
        const st = fs.statSync(lock);
        if (Date.now() - st.mtimeMs > STALE_ITEM_MS) {
          fs.rmdirSync(lock);
          continue;
        }
        const thisOne = `${st.ino}:${st.mtimeMs}`; // outra trava: o app de antes gravou e soltou, e outro pegou a vez
        if (thisOne !== sight) {
          sight = thisOne;
          end = Math.min(Date.now() + WAIT_MS, limit);
        }
      } catch {
        /* sumiu agora, ou o caminho não é uma pasta: tenta de novo, até o prazo */
      }
    }
    if (Date.now() >= end) break;
    sleeps(10 + Math.floor(Math.random() * 20));
  }
  try {
    return fn();
  } finally {
    if (iHave) {
      try {
        fs.rmdirSync(lock);
      } catch {
        /* já saiu */
      }
    }
  }
}

function write(file, itemList) {
  const tmp = `${file}.${process.pid}.${newIdFor()}.tmp`;
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(tmp, JSON.stringify({ versao: 1, gravado_em: nowIso(), lista: itemList }), { mode: 0o600 });
    fs.chmodSync(tmp, 0o600);
    fs.renameSync(tmp, file);
  } catch (e) {
    console.error(`[memória da IA] não gravei ${file}: ${e.code || e.message}`);
    throw new MemoryFailure("Não consegui gravar a memória na pasta share. Veja o motivo no Registro do módulo.");
  }
  kept.set(file, { em: Date.now(), lista: itemList });
}

/** Guarda uma frase (a mesma não entra duas vezes). Devolve a lista. MemoryFailure diz o que vale. */
export function remember(text, app, who = "", file = ARCHIVE_FILE) {
  const t = one(text).slice(0, MAX_LETTERS);
  if (t.length < 3) throw new MemoryFailure("Escreva o que é para lembrar.");
  return inTurn(file, () => {
    const itemList = readToWrite(file);
    if (itemList.some((x) => x.texto.toLowerCase() === t.toLowerCase())) return itemList;
    if (itemList.length >= MAX_SENTENCES || itemList.reduce((n, x) => n + x.texto.length, t.length) > MAX_TOTAL) throw new MemoryFailure("A memória está cheia. Apague alguma frase.");
    const f = { id: newIdFor(), texto: t, em: nowIso(), app: String(app || "") };
    if (who) f.quem = String(who).slice(0, 60);
    itemList.push(f);
    write(file, itemList);
    return itemList;
  });
}

/** Tira uma frase pelo id. Devolve a lista. */
export function forget(id, file = ARCHIVE_FILE) {
  return inTurn(file, () => {
    const itemList = readToWrite(file);
    const stays = itemList.filter((x) => x.id !== String(id || ""));
    if (stays.length !== itemList.length) write(file, stays);
    return stays;
  });
}

/** O bloco que vai na frente das instruções da IA ("" sem nada na memória). */
export function memoriaText(file = ARCHIVE_FILE, now = Date.now()) {
  const itemList = read(file, now);
  return itemList.length ? `${TITLE}\n${itemList.map((x) => `- ${x.texto}`).join("\n")}` : "";
}

/** O que a tela mostra: {lista, max}. */
export const state = (file = ARCHIVE_FILE) => ({ lista: read(file, Date.now(), true), max: MAX_SENTENCES });

/** Os comandos da tela (get, add {texto}, del {frase: o id dela}) -> {lista, max}. O id da mensagem é do WebSocket. */
export function command(action, msg, app, who = "", file = ARCHIVE_FILE) {
  if (action === "add") remember(msg && msg.texto, app, who, file);
  else if (action === "del") forget(msg && msg.frase, file);
  return state(file);
}
