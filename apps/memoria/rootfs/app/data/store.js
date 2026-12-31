// MemorIA data in the banco (/data/memoria.db; shared/database.js, 1.146.0): notebooks ("blocos"), pages, the day's
// periods and app settings. A block can have an owner (De quem é: the name of a person of the house; none:
// everyone's) and be archived (archived: when, in ms; none: not archived). Everything is validated here.
// Like the other apps, a copy goes to /data/versoes every 10 minutes of use (the 3 most recent, the PADROES.md)
// and before importing, restoring or erasing.
import crypto from "node:crypto";
import { appDatabase } from "./tables.js";
import { Stored } from "./kept.js";
import { readTexts } from "../services/text-files.js";
import { withOthers } from "../services/private.js";
import { DEFAULT_PERIODS, PAPERS, PERIODS, durOk, normTime, ownerName } from "../services/schedule.js";
import { doMerge } from "./merge.js";
import { dayOk, menuIn, changeMenu, repeatWeek } from "../services/week-menu.js";
import { WENT, rowWent } from "../ai/conversation-page.js";
import { MAX_TEXT, folded, freeColor, setCheck } from "../helpers/writing.js";
import { wifiError, cleanWifi, wifiOf } from "../services/wifi.js";
import { cleanSpoken, spokenOf, photosOf } from "../helpers/links.js";
import { StoreBase } from "../shared/store-base.js";
import { fold } from "../shared/text.js";
import { NAME } from "../shared/text-sizes.js";
import { dueOk, hoursOk, idleOk, RECORD_HOURS } from "../services/block-days.js";
import { valid } from "../shared/house-numbers.js";
import { WITH_PHOTOS as COPY_NUMBERS } from "../shared/kept-copies.js";
export { stamp } from "../shared/store-base.js";

// The palette of the family: the same 12 colors, in this order, in every app (the CronologIA's)
export const COLORS = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite"];
// a color of before goes to the nearest one of the palette (Framboesa of the MemorIA, the old names of the family)
const OLD_COLORS = { framboesa: "rosa", amarelo: "ouro", roxo: "lilas", magenta: "rosa", cinza: "grafite" };
/** A color of the palette: the one given, the nearest one to a color of before, or the fallback. */
export const paletteColor = (c, fallback) => (COLORS.includes(c) ? c : OLD_COLORS[c] || fallback);
const PERIOD_IDS = PERIODS.map((p) => p.id);
export { MAX_TEXT };
const ID_RE = /^[a-z0-9]{6,32}$/i;
const SO_RE = /^[\w-]{1,64}$/; // o id de um login do Home Assistant
// the AI of each use: an AI task of Home Assistant or the Claude, the Gemini or the ChatGPT of the CorrerIA
const AI_RE = /^(ai_task\.[a-z0-9_]+|correria\.(claude|gemini|chatgpt))$/;

const newId = () => crypto.randomBytes(6).toString("hex");
const fail = (message, code = "invalid_format", page = null) => {
  const err = new Error(message);
  err.code = code;
  if (page) err.page = page;
  throw err;
};
const str = (v, max, field) => {
  if (typeof v !== "string") fail(`${field} precisa ser texto`);
  return v.slice(0, max);
};
const times = (list) => {
  if (list == null) return [];
  if (!Array.isArray(list)) fail("horários inválidos");
  const out = [];
  for (const t of list) {
    const n = normTime(t);
    if (!n) fail(`horário inválido: ${t}`);
    if (!out.includes(n)) out.push(n);
  }
  return out.sort();
};

// Os ids dos cômodos e dos equipamentos do InventarIA de um bloco (os ids de lá, sem repetir)
const INV_ID = /^[A-Za-z0-9_-]{1,64}$/;
export const invIds = (list) => (Array.isArray(list) ? [...new Set(list.filter((x) => typeof x === "string" && INV_ID.test(x)))] : []);
const idsIn = (k, v) => {
  const ids = invIds(v);
  return ids.length ? { [k]: ids } : {};
};

const looseTimes = (list) => (Array.isArray(list) ? [...new Set(list.map(normTime).filter(Boolean))].sort() : []);
const when = (v, fallback) => (Number.isFinite(v) && v > 0 ? v : fallback);
/** Os prazos do bloco (Ajustes do bloco): parado, com quantos dias sem escrever ele conta como parado; vence, até quantos dias daqui a validade conta no cardápio. */
const DAYS = { parado: idleOk, vence: dueOk };
const daysIn = (b) => Object.fromEntries(Object.entries(DAYS).filter(([k, ok]) => ok(b[k])).map(([k]) => [k, b[k]]));
// Fica no Agora: how long a block or a sheet with a time holds, in minutes; 0 (until the next start) isn't kept
const durIn = (v) => (durOk(v) ? { dur: v } : {});
// The marks of the Agora: ticked only for that time of the sheet ({at: "AAAA-MM-DDTHH:MM", lines}), apart from the text; another time of the sheet
// starts clean. Old ones (over 3 days) and those of sheets gone are dropped.
const OCC_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/;
const occTime = (at) => new Date(`${at}:00`).getTime();
function cleanMarks(raw, pageIds, now = Date.now()) {
  const out = {};
  if (!raw || typeof raw !== "object") return out;
  for (const [id, m] of Object.entries(raw)) {
    if (!pageIds.has(id) || !m || !OCC_RE.test(m.at) || !Array.isArray(m.lines)) continue;
    if (!(now - occTime(m.at) < 3 * 864e5)) continue;
    const lines = [...new Set(m.lines.filter((l) => typeof l === "string").map((l) => l.replace(/\s+/g, " ").trim()).filter(Boolean))];
    if (lines.length) out[id] = { at: m.at, lines };
  }
  return out;
}

/** The categories of the blocks (Mais › Categorias): [{id, name, color, order, created, updated}], names unique. */
function normCategories(list, now) {
  const out = [];
  const ids = new Set();
  const names = new Set();
  for (const c of Array.isArray(list) ? list : []) {
    if (!c || typeof c !== "object") continue;
    const name = typeof c.name === "string" ? c.name.replace(/\s+/g, " ").trim().slice(0, NAME) : "";
    if (!name || names.has(fold(name))) continue;
    const id = typeof c.id === "string" && ID_RE.test(c.id) && !ids.has(c.id) ? c.id : newId();
    ids.add(id);
    names.add(fold(name));
    out.push({
      id,
      name,
      color: paletteColor(c.color, "grafite"),
      order: Number.isInteger(c.order) ? c.order : out.length,
      created: when(c.created, now),
      updated: when(c.updated, now),
      // A categoria apagada que ainda estava em blocos fica inativa (fora da escolha dos blocos novos)
      ...(c.inactive === true ? { inactive: true } : {}),
    });
  }
  return out;
}

/** Uma lista de ids curtos (a ordem dos Gráficos e os escondidos), sem repetir; vazia ou inválida, nada. */
export function listIdList(v) {
  if (!Array.isArray(v)) return undefined;
  const ids = [...new Set(v.filter((x) => typeof x === "string" && /^[a-z][a-z0-9-]{0,29}$/.test(x)))].slice(0, 30);
  return ids.length ? ids : undefined;
}

/** Validates a whole data file (an import, a backup or an old version). */
export function normalize(raw, current = {}) {
  if (!raw || typeof raw !== "object" || !Array.isArray(raw.blocks) || !Array.isArray(raw.pages)) {
    const err = new Error("Esse arquivo não parece um backup do MemorIA.");
    err.code = "invalid_format";
    throw err;
  }
  const now = Date.now();
  const categories = normCategories(raw.categories, now);
  const catIds = new Set(categories.map((c) => c.id));
  const blockIds = new Set();
  const blocks = [];
  for (const b of raw.blocks) {
    if (!b || typeof b !== "object") continue;
    const id = typeof b.id === "string" && ID_RE.test(b.id) && !blockIds.has(b.id) ? b.id : newId();
    blockIds.add(id);
    blocks.push({
      id,
      name: (typeof b.name === "string" ? b.name.slice(0, NAME).trim() : "") || "Sem nome",
      color: paletteColor(b.color, "lilas"),
      paper: PAPERS.includes(b.paper) ? b.paper : "pautado",
      periods: [...new Set((Array.isArray(b.periods) ? b.periods : []).filter((p) => PERIOD_IDS.includes(p)))],
      times: looseTimes(b.times),
      ...durIn(b.dur),
      ...(catIds.has(b.category) ? { category: b.category } : {}),
      ...(ownerName(b.owner) ? { owner: ownerName(b.owner) } : {}),
      ...idsIn("rooms", b.rooms),
      ...idsIn("equips", b.equips),
      ...daysIn(b),
      // Arquivar bloco: when (old files: not archived)
      ...(Number.isFinite(b.archived) && b.archived > 0 ? { archived: b.archived } : b.archived === true ? { archived: now } : {}),
      ...(typeof b.so === "string" && SO_RE.test(b.so) ? { so: b.so } : {}), // Só eu vejo (services/private.js)
      ...(b.nb === true ? { nb: true } : {}), // A opção Gemini Notebook ligada
      ...(b.nb_auto === true ? { nb_auto: true } : {}), // Mandar de novo ao Gemini Notebook quando mudar
      // O Cardápio da semana (a opção e o que vai em cada dia)
      ...(b.cardapio === true ? { cardapio: true } : {}),
      ...(menuIn(b.menu) ? { menu: menuIn(b.menu) } : {}),
      order: Number.isInteger(b.order) ? b.order : blocks.length,
      created: when(b.created, now),
      updated: when(b.updated, now),
    });
  }
  const pageIds = new Set();
  const pages = [];
  for (const p of raw.pages) {
    if (!p || typeof p !== "object" || !blockIds.has(p.block)) continue;
    const id = typeof p.id === "string" && ID_RE.test(p.id) && !pageIds.has(p.id) ? p.id : newId();
    pageIds.add(id);
    const created = when(p.created, now);
    pages.push({
      id,
      block: p.block,
      text: typeof p.text === "string" ? p.text.slice(0, MAX_TEXT) : "",
      times: looseTimes(p.times),
      ...durIn(p.dur),
      ...(p.fotos ? { fotos: spokenOf(p) } : {}),
      created,
      updated: when(p.updated, created),
    });
  }
  const periods = { ...DEFAULT_PERIODS };
  for (const id of PERIOD_IDS) {
    const t = raw.periods && normTime(raw.periods[id]);
    if (t) periods[id] = t;
  }
  const a = raw.app && typeof raw.app === "object" ? raw.app : {};
  const app = {};
  if (paletteColor(a.accent, "")) app.accent = paletteColor(a.accent, "");
  if (a.accent_daily === false) app.accent_daily = false;
  if (typeof a.hand === "boolean") app.hand = a.hand;
  if (a.view === "rolar") app.view = "rolar"; // Modo de ver (Caderno unless Rolar)
  if (typeof a.sensor === "boolean") app.sensor = a.sensor;
  // O sensor_ia (uma chave que não mudava nada: Criar sensores vale para os dois) sai ao abrir o arquivo
  if (a.ai_off === true) app.ai_off = true;
  if (a.cats_off === true) app.cats_off = true;
  if (a.owners_off === true) app.owners_off = true;
  if (a.full_off === true) app.full_off = true;
  if (a.rooms_on === true) app.rooms_on = true;
  if (a.equips_on === true) app.equips_on = true;
  if (a.bens_on === true) app.bens_on = true;
  if (a.gravar_on === true) app.gravar_on = true;
  if (hoursOk(a.gravar_horas)) app.gravar_horas = a.gravar_horas;
  if (a.receita_on === true) app.receita_on = true;
  for (const k of ["fotos_ia", "fotos_ate"]) if (Number.isFinite(a[k]) && a[k] > 0) app[k] = a[k];
  if (listIdList(a.charts_order)) app.charts_order = listIdList(a.charts_order);
  if (listIdList(a.charts_hidden)) app.charts_hidden = listIdList(a.charts_hidden);
  if (listIdList(a.relatorio_ordem)) app.relatorio_ordem = listIdList(a.relatorio_ordem); // A do Relatório
  if (listIdList(a.relatorio_ocultos)) app.relatorio_ocultos = listIdList(a.relatorio_ocultos);
  // The AI and the speech-to-text belong to this Home Assistant, not to the file.
  if (current.ai_entity) app.ai_entity = current.ai_entity;
  if (current.ai_photos) app.ai_photos = current.ai_photos;
  if (current.voice_engine) app.voice_engine = current.voice_engine;
  // So does the connection with the CorrerIA (its key is in /data, not in the file).
  if (current.correria === true) app.correria = true;
  // Um backup de antes não muda o Criar backup sozinho (guarda só o desligado)
  if (current.backup_auto === false) app.backup_auto = false;
  for (const key of Object.keys(COPY_NUMBERS)) if (current[key] !== undefined) app[key] = current[key];
  return { version: 1, periods, app, categories, blocks, pages, marks: cleanMarks(raw.marks, pageIds, now), wifi: cleanWifi(raw.wifi, pageIds) };
}

function sample(now) {
  const b1 = { id: newId(), name: "Diário", color: "lilas", paper: "pautado", periods: ["noite"], times: [], order: 0, created: now, updated: now };
  const b2 = { id: newId(), name: "Rascunhos", color: "azul", paper: "quadriculado", periods: ["manha", "tarde"], times: [], order: 1, created: now, updated: now };
  const p1 = {
    id: newId(),
    block: b1.id,
    text: "Bem-vindo ao MemorIA!\n\nEste bloco abre sozinho à noite. Toque na borda direita da folha para virar a página e começar outra.",
    times: [],
    created: now,
    updated: now,
  };
  return { blocks: [b1, b2], pages: [p1] };
}

export class Store extends StoreBase {
  constructor(dir, log) {
    super();
    // O histórico dos Gráficos (data/history.js) fica sabendo de cada folha escrita (onText(folha, antes, quem)) e de cada bloco usado no Agora
    // (onMark(bloco)); autor é quem está escrevendo agora (withAuthor)
    this.onText = null;
    this.onMark = null;
    this.onLeft = null; // o bloco que saiu da casa: apagado, ou de fora do arquivo que a trocou
    this.autor = "";
    const isOpen = this._opens(dir, log, "memoria", appDatabase);
    const { nova: first, porque: why, ocupado: busy } = isOpen;
    let raw = isOpen.raw;
    // Só a casa sem os dados é casa nova (o exemplo e o De início, o básico). Os que não abrem (cortados, sem permissão) ficam
    // guardados ao lado, e a casa abre com a versão anterior mais nova que abre; sem nenhuma, vazia e sem gravar nada por cima.
    let cameBack = false;
    if (why) {
      const v = busy ? null : this._lastGoodVersion();
      raw = v ? v.data : null;
      cameBack = this.arquivo.broke(why, v);
      if (v) this.arquivo.gravar(raw); // já, antes de abrir o resto, que também estava no que não abre
    } else if (!first) {
      this._checkDatabase(() => this.arquivo.gravar(raw)); // os dados abriram, mas um pedaço do banco pode não prestar
    }
    this.guardados = new Stored(this.banco, log, { options: () => this._options() }); // Os apagados e as versões de cada folha
    const now = Date.now();
    const seed = first ? sample(now) : null;
    this.data = {
      version: 1,
      periods: { ...DEFAULT_PERIODS, ...((raw && raw.periods) || {}) },
      app: (raw && raw.app && typeof raw.app === "object" && raw.app) || {},
      categories: (raw && Array.isArray(raw.categories) && raw.categories) || [],
      blocks: (raw && Array.isArray(raw.blocks) && raw.blocks) || (seed ? seed.blocks : []),
      pages: (raw && Array.isArray(raw.pages) && raw.pages) || (seed ? seed.pages : []),
    };
    this.data.marks = cleanMarks(raw && raw.marks, new Set(this.data.pages.map((p) => p.id)), now);
    for (const p of this.data.pages) if (p.fotos) p.fotos = spokenOf(p); // A foto que saiu da folha leva a descrição
    this.data.wifi = cleanWifi(raw && raw.wifi, new Set(this.data.pages.map((p) => p.id))); // O Wi-Fi da visita
    // the palette of the family: a color of before (Framboesa) goes to the nearest one, once
    let moved = false;
    const fix = (o, key, fallback) => {
      if (!o || typeof o !== "object" || o[key] === undefined || COLORS.includes(o[key])) return;
      const c = paletteColor(o[key], fallback);
      if (c) o[key] = c;
      else delete o[key];
      moved = true;
    };
    for (const b of this.data.blocks) fix(b, "color", "lilas");
    for (const c of this.data.categories) fix(c, "color", "grafite");
    fix(this.data.app, "accent", undefined);
    // O sensor_ia (uma chave que não mudava nada: o Criar sensores vale para os dois sensores) sai do arquivo, uma vez
    if ("sensor_ia" in this.data.app) {
      delete this.data.app.sensor_ia;
      moved = true;
    }
    // Numa instalação nova, o sensor do trecho de agora e o Controle por pessoa (como o De quem é do ResolvIA) começam desligados; uma casa que já
    // usava (sem a chave gravada) fica como estava, com os dois ligados 1.67.0: e a Tela cheia
    if (first) Object.assign(this.data.app, { sensor: false, owners_off: true, full_off: true });
    if (!this.arquivo.naoAbriu) this.guardados.limpa(this.data);
    // a versão que abriu no lugar do que não abre já é a de agora (o ruim está guardado ao lado)
    if (cameBack || this.arquivo.ruim) this.flush({ version: false });
    else if (!why && (first || moved)) this.save();
  }

  _serve(d) {
    return !!d && Array.isArray(d.blocks) && Array.isArray(d.pages);
  }
  save() {
    super.save(500);
  }
  _beforeWrite() {
    this.guardados.gravar();
  }
  _wrote() {
    return this.guardados.limpa(this.data);
  }

  /** Swaps everything for `raw` (import, restore), keeping a copy of what was there. */
  /** `uid`: o login de quem trocou; os Só eu vejo das outras pessoas que o arquivo não tem ficam. */
  replaceAll(raw, reason, uid = null) {
    const newItem = normalize(raw, this.data.app);
    const next = uid === null ? newItem : withOthers(newItem, this.data, uid, this.guardados.itens);
    const stay = new Set(next.blocks.map((b) => b.id));
    for (const b of this.data.blocks) if (!stay.has(b.id)) this._notify(this.onLeft, b);
    if (this.timer) this.flush({ version: false });
    this._versionBefore(reason);
    this.arquivo.swappedItems();
    this.data = next;
    this.flush({ version: false });
    return this.data;
  }

  erase() {
    const data = this.replaceAll({ ...this.data, blocks: [], pages: [] }, "antes-de-apagar");
    this.guardados.zerar();
    this.guardados.gravar();
    return data;
  }

  block(id) {
    return this.data.blocks.find((b) => b.id === id);
  }

  page(id) {
    return this.data.pages.find((p) => p.id === id);
  }

  saveBlock(input) {
    if (!input || typeof input !== "object") fail("bloco inválido");
    const now = Date.now();
    const existing = input.id ? this.block(input.id) : null;
    // Apagado em outro aparelho com os ajustes dele abertos aqui (antes, nascia um «Novo bloco» no lugar)
    if (input.id && !existing) fail("Este bloco foi apagado em outro aparelho", "gone");
    const b = existing ? { ...existing } : { id: newId(), created: now, order: this.data.blocks.length };
    if ("name" in input || !existing) b.name = str(input.name || "Novo bloco", NAME, "nome").trim() || "Sem nome";
    if ("color" in input || !existing) b.color = paletteColor(input.color, "lilas");
    if ("paper" in input || !existing) b.paper = PAPERS.includes(input.paper) ? input.paper : "pautado";
    if ("periods" in input || !existing) {
      const ps = Array.isArray(input.periods) ? input.periods.filter((p) => PERIOD_IDS.includes(p)) : [];
      b.periods = [...new Set(ps)];
    }
    if ("times" in input || !existing) b.times = times(input.times);
    if ("dur" in input) {
      if (input.dur && !durOk(input.dur)) fail("tempo inválido");
      if (input.dur) b.dur = input.dur;
      else delete b.dur;
    }
    if ("category" in input) {
      // "" or null = sem categoria
      if (input.category && !this.category(input.category)) fail("categoria não existe");
      if (input.category) b.category = input.category;
      else delete b.category;
    }
    // De quem é: "" (or "Todos") = everyone's
    if ("owner" in input) {
      const owner = ownerName(input.owner);
      if (owner) b.owner = owner;
      else delete b.owner;
    }
    // Só eu vejo: o id do login de quem ligou (o server.js põe, nunca a tela); "" desliga
    if ("so" in input) {
      if (input.so && !SO_RE.test(input.so)) fail("login inválido");
      if (input.so) b.so = input.so;
      else delete b.so;
    }
    // Os cômodos e os equipamentos do InventarIA ([] tira)
    for (const k of ["rooms", "equips"]) {
      if (!(k in input)) continue;
      if (input[k] != null && !Array.isArray(input[k])) fail(k === "rooms" ? "cômodos inválidos" : "equipamentos inválidos");
      const ids = invIds(input[k]);
      if (ids.length) b[k] = ids;
      else delete b[k];
    }
    // Arquivar bloco: true archives (keeping when it was), false brings it back
    if ("archived" in input) {
      if (input.archived) b.archived = (existing && existing.archived) || now;
      else delete b.archived;
    }
    // «Mandar de novo quando mudar» (o Gemini Notebook, pelo CorrerIA): desligado de início
    if ("nb_auto" in input) {
      if (input.nb_auto === true) b.nb_auto = true;
      else delete b.nb_auto;
    }
    // A opção Gemini Notebook; desligada, nada mais vai (sai também o Mandar de novo quando mudar)
    if ("nb" in input) {
      if (input.nb === true) b.nb = true;
      else {
        delete b.nb;
        delete b.nb_auto;
      }
    }
    // A opção Cardápio da semana; desligada, o que foi escolhido fica para quando ligar de novo
    if ("cardapio" in input) {
      if (input.cardapio === true) b.cardapio = true;
      else delete b.cardapio;
    }
    // Os prazos do bloco; vazio volta ao de início
    for (const [k, ok] of Object.entries(DAYS)) {
      if (!(k in input)) continue;
      if (input[k] && !ok(input[k])) fail("prazo inválido");
      if (input[k]) b[k] = input[k];
      else delete b[k];
    }
    if (b.so) (delete b.nb, delete b.nb_auto); // o Gemini Notebook é da casa: um bloco Só eu vejo não vai para ele
    if ("order" in input && Number.isInteger(input.order)) b.order = input.order;
    b.updated = now;
    if (existing) {
      for (const k of ["category", "owner", "archived", "dur", "rooms", "equips", "nb_auto", "nb", "cardapio", "so", "parado", "vence"]) if (!(k in b)) delete existing[k];
      Object.assign(existing, b);
    } else this.data.blocks.push(b);
    this.save();
    return existing || b;
  }

  category(id) {
    return this.data.categories.find((c) => c.id === id);
  }

  /** Mais › Categorias: a new one ({name, color}) or a change ({id, name?, color?}). */
  saveCategory(input) {
    if (!input || typeof input !== "object") fail("categoria inválida");
    const now = Date.now();
    const existing = input.id ? this.category(input.id) : null;
    if (input.id && !existing) fail("categoria não existe");
    // (a que um bloco usa só fica inativa ao apagar, e continua contando)
    const c = existing ? { ...existing } : { id: newId(), created: now, order: this.data.categories.length, color: "grafite" };
    if ("name" in input || !existing) {
      const name = str(input.name == null ? "" : input.name, NAME, "nome").replace(/\s+/g, " ").trim();
      if (!name) fail("Dê um nome à categoria.");
      if (this.data.categories.some((x) => x.id !== c.id && fold(x.name) === fold(name))) fail(`Já existe a categoria ${name}.`);
      c.name = name;
    }
    if ("color" in input) c.color = paletteColor(input.color, c.color);
    if ("order" in input && Number.isInteger(input.order)) c.order = input.order;
    // Inativa (Categorias › Inativas) ou ativa de novo
    if ("inactive" in input) {
      if (input.inactive === true) c.inactive = true;
      else delete c.inactive;
    }
    c.updated = now;
    if (existing) {
      Object.assign(existing, c);
      if (!c.inactive) delete existing.inactive;
    } else this.data.categories.push(c);
    this.save();
    return existing || c;
  }

  /**
   * O Apagar da categoria. Em algum bloco (também arquivado), ela fica inativa: {inativa: true, category, blocks: N}; em nenhum, sai de vez:
   * {inativa: false, blocks: []}.
   */
  removeCategory(id) {
    const c = this.category(id);
    if (!c) fail("categoria não existe");
    const at = this.data.blocks.filter((b) => b.category === id).length;
    if (!at) return { inativa: false, blocks: this.deleteCategory(id) };
    return { inativa: true, category: this.saveCategory({ id, inactive: true }), blocks: at };
  }

  /** Deletes a category; its blocks stay, without a category. Returns those blocks. */
  deleteCategory(id) {
    const before = this.data.categories.length;
    this.data.categories = this.data.categories.filter((c) => c.id !== id);
    if (this.data.categories.length === before) fail("categoria não existe");
    const now = Date.now();
    const changed = [];
    for (const b of this.data.blocks) {
      if (b.category !== id) continue;
      delete b.category;
      b.updated = now;
      changed.push(b);
    }
    this.save();
    return changed;
  }

  deleteBlock(id) {
    const block = this.block(id);
    if (!block) fail("bloco não existe");
    const pages = this.data.pages.filter((p) => p.block === id);
    const removed = pages.map((p) => p.id);
    const marks = Object.fromEntries(Object.entries(this.data.marks || {}).filter(([pid]) => removed.includes(pid)));
    this.data.blocks = this.data.blocks.filter((b) => b.id !== id);
    this.data.pages = this.data.pages.filter((p) => p.block !== id);
    if (this.data.marks) for (const pid of removed) delete this.data.marks[pid];
    for (const pid of removed) delete this.data.wifi[pid]; // a senha do Wi-Fi sai com a folha, e não vai para os Apagados
    this.guardados.didDelete("bloco", block, pages, marks); // Em Dados › Apagados
    this._notify(this.onLeft, block);
    this.save();
    return removed;
  }

  /**
   * Uma folha ou um bloco de Dados › Apagados (também o Desfazer do Apagar bloco): volta como estava, com os horários e o que
   * estava marcado no Agora: {block, pages, marks}. A folha de um bloco que não existe mais traz o bloco junto, só com ela.
   */
  restaurar(id) {
    const x = this.guardados.acha(id, this.data);
    if (!x) fail("Não dá mais para trazer de volta. As cópias ficam em Mais › Configurações › Dados › Versões anteriores.");
    let block = this.block(x.bloco.id);
    if (!block) {
      if (x.tipo === "folha" && this.guardados.acha(x.bloco.id, this.data)) fail(`O bloco “${x.bloco.name}” também foi apagado. Traga o bloco de volta antes.`);
    }
    const has = new Set(this.data.pages.map((p) => p.id));
    const pages = x.folhas.filter((p) => !has.has(p.id)).map((p) => ({ ...p, block: x.bloco.id }));
    if (!block) {
      block = { ...x.bloco };
      if (block.category && !this.category(block.category)) delete block.category;
      this.data.blocks.push(block);
    }
    this.data.pages.push(...pages);
    const marks = Object.fromEntries(Object.entries(x.marcas || {}).filter(([pid]) => pages.some((p) => p.id === pid)));
    if (Object.keys(marks).length) this.data.marks = { ...(this.data.marks || {}), ...marks };
    this.save();
    return { block, pages, marks };
  }

  /**
   * Importar arquivos de texto ([{nome, texto}]; text-files.js): um bloco para cada um, com as folhas dele, ao lado do que já
   * existe: [{block, pages, marks}]. A categoria escrita no arquivo vale quando a casa tem uma com o mesmo nome.
   */
  bringTexts(texts) {
    const readSet = readTexts(Array.isArray(texts) ? texts : [], this.data);
    if (!readSet.length) fail("Nenhum texto nesses arquivos.");
    if (this.timer) this.flush({ version: false });
    this.version("antes-de-importar", true);
    const now = Date.now();
    const out = readSet.map((b) => {
      const cat = b.categoria && this.data.categories.find((c) => folded(c.name) === folded(b.categoria));
      const block = {
        id: newId(),
        name: b.nome,
        color: freeColor(this.data.blocks, COLORS, "lilas"),
        paper: "pautado",
        periods: [...new Set(b.periodos)],
        times: times(b.horarios),
        ...(cat ? { category: cat.id } : {}),
        ...(ownerName(b.dono) ? { owner: ownerName(b.dono) } : {}),
        ...(b.arquivado ? { archived: b.arquivado } : {}),
        order: this.data.blocks.length,
        created: now,
        updated: now,
      };
      let last = 0; // na ordem do arquivo, também as escritas no mesmo minuto
      const pages = b.folhas.map((f, i) => {
        last = Math.max(f.criada && f.criada <= now ? f.criada : now - b.folhas.length + i, last + 1);
        return { id: newId(), block: block.id, text: f.texto, times: times(f.horarios), created: last, updated: last };
      });
      this.data.blocks.push(block);
      this.data.pages.push(...pages);
      return { block, pages, marks: {} };
    });
    this.save();
    return out;
  }

  /** Roda fn com autor = pessoa (quem escreve, para o histórico) e volta ao de antes. */
  withAuthor(person, fn) {
    const before = this.autor;
    this.autor = person || "";
    try {
      return fn();
    } finally {
      this.autor = before;
    }
  }

  /** Avisa o histórico sem nunca derrubar quem salvou. */
  _notify(fn, ...args) {
    if (!fn) return;
    try {
      fn(...args);
    } catch (err) {
      this.log.warn(`Histórico: ${err.message}`);
    }
  }

  savePage(input) {
    if (!input || typeof input !== "object") fail("folha inválida");
    const now = Date.now();
    const existing = input.id ? this.page(input.id) : null;
    // `antes` é o texto que a tela tinha do servidor: a folha existia e foi apagada em outro aparelho (ela não volta sozinha)
    if (!existing && typeof input.antes === "string") fail("A folha foi apagada em outro aparelho", "gone");
    const blockId = "block" in input ? input.block : existing && existing.block;
    if (!this.block(blockId)) fail("bloco não existe");
    // Keep the client's id for new pages, so the device that created it can follow it.
    const id = existing ? existing.id : typeof input.id === "string" && /^[a-z0-9]{6,32}$/i.test(input.id) ? input.id : newId();
    // A new page may bring its creation time (written offline, or restored with Undo).
    let created = Number.isFinite(input.created) && input.created > 0 && input.created <= now ? input.created : now;
    // duas folhas novas no mesmo instante (um texto repartido, com o relógio do aparelho adiantado): na ordem em que chegaram
    if (!existing && created === now) while (this.data.pages.some((x) => x.block === blockId && x.created === created)) created++;
    const p = existing ? { ...existing } : { id, created, text: "", times: [] };
    if (!existing && input.fotos) p.fotos = spokenOf(input); // A folha que volta
    p.block = blockId;
    if ("text" in input) {
      // grande demais: recusada, como nas ferramentas (antes, cortada calada em 50000)
      if (typeof input.text === "string" && input.text.length > MAX_TEXT) fail(`A folha ficaria grande demais (${input.text.length} letras; o máximo é ${MAX_TEXT}). Crie outra folha.`);
      p.text = str(input.text, MAX_TEXT, "texto");
    }
    if ("times" in input) p.times = times(input.times);
    if ("dur" in input) {
      if (input.dur && !durOk(input.dur)) fail("tempo inválido");
      if (input.dur) p.dur = input.dur;
      else delete p.dur;
    }
    // Last write wins, but never let an older edit overwrite a newer one. Outra pessoa mudou a folha no meio: linhas diferentes se juntam
    // (merge.js); a mesma linha é um conflito, e a tela guarda as duas versões
    if (existing && Number.isFinite(input.base) && input.base < existing.updated && "text" in input && input.text !== existing.text) {
      const together = typeof input.antes === "string" ? doMerge(input.antes, p.text, existing.text) : null;
      if (together == null || together.length > MAX_TEXT) fail("Esta folha mudou em outro aparelho", "conflict", existing);
      p.text = together;
    }
    // updated é a hora do texto (a «Editada em» e a base dos conflitos): só os horários, o tempo ou o bloco não mudam,
    // e quem está escrevendo a folha em outro aparelho não leva um conflito falso (o texto dele virava folha nova)
    const wroteOut = !existing || p.text !== existing.text;
    if (wroteOut) p.updated = existing ? Math.max(now, existing.updated + 1) : now; // sempre maior que a de antes: é por ela que se sabe quem mudou primeiro
    const before = existing ? { text: existing.text, updated: existing.updated } : null;
    if (existing && wroteOut) this.guardados.willChange(existing); // O ⋯ da folha › Versões desta folha
    if (existing) {
      if (!("dur" in p)) delete existing.dur;
      Object.assign(existing, p);
    } else this.data.pages.push(p);
    this.save();
    if (wroteOut) this._notify(this.onText, existing || p, before, this.autor);
    return existing || p;
  }

  /**
   * Marcar uma caixa da folha (a tela, fora da escrita): só a linha, sobre o texto que está aqui, como o markLine do Agora; duas
   * pessoas marcando a mesma lista não se atropelam. `n` é a linha na tela de quem tocou e `texto`, o que ela dizia lá.
   */
  checkLine(pageId, n, message, done = true, wasDone = "") {
    const p = this.page(pageId);
    if (!p) fail("A folha foi apagada em outro aparelho", "gone");
    if (!Number.isInteger(n) || typeof message !== "string") fail("linha inválida");
    // A linha do O que fazer que foi para a agenda, os remédios ou as tarefas (ai/conversation-page.js)
    const text = done && Object.hasOwn(WENT, wasDone) ? rowWent(p.text, n, message, wasDone) : setCheck(p.text, n, message, done);
    if (text == null) fail("Esta linha mudou em outro aparelho. Marque de novo.", "changed", p);
    return this.savePage({ id: pageId, text });
  }

  /**
   * Marcar no Agora: the ticked lines (their text, without the box) of a sheet for one time of it ("AAAA-MM-DDTHH:MM").
   * Another time replaces it; no lines: none. The text of the sheet doesn't change.
   */
  saveMarks(pageId, at, lines) {
    if (!this.page(pageId)) fail("a folha não existe mais");
    if (!OCC_RE.test(String(at || ""))) fail("horário inválido");
    if (!Array.isArray(lines)) fail("linhas inválidas");
    const clean = [...new Set(lines.filter((l) => typeof l === "string").map((l) => l.replace(/\s+/g, " ").trim()).filter(Boolean))];
    const all = cleanMarks(this.data.marks, new Set(this.data.pages.map((p) => p.id)));
    delete all[pageId];
    if (clean.length) all[pageId] = { at, lines: clean };
    this.data.marks = all;
    this.save();
    if (clean.length) this._notify(this.onMark, this.page(pageId).block);
    return all[pageId] || null;
  }

  /**
   * Marcar no Agora, uma linha só (a tela): marca ou desmarca `line` sobre as marcas que estão aqui, e não sobre as que a
   * tela tinha. Mandar o conjunto inteiro perdia a marca que a ferramenta marcar_no_agora (ou outra tela) pôs no meio.
   */
  markLine(pageId, at, line, on = true) {
    if (typeof line !== "string") fail("linha inválida");
    const m = (this.data.marks || {})[pageId];
    const set = new Set(m && m.at === at ? m.lines : []);
    const key = line.replace(/\s+/g, " ").trim();
    if (on) set.add(key);
    else set.delete(key);
    return this.saveMarks(pageId, at, [...set]);
  }

  /** O que há numa foto da folha, escrito pela IA (ai/look-at-photos.js) ou corrigido pela pessoa; o texto da folha não muda. */
  saveFoto(pageId, photo, text) {
    const p = this.page(pageId);
    if (!p) fail("Esta folha foi apagada em outro aparelho", "gone");
    if (!photosOf(p.text).includes(photo)) fail("Esta foto não está mais na folha", "gone");
    p.fotos = { ...p.fotos, [photo]: cleanSpoken(text) };
    this.save();
    return p;
  }

  /** O Wi-Fi da visita de uma folha (x: {rede, senha, oculta}; null tira). Devolve o que ficou, ou null. */
  saveWifi(pageId, x) {
    if (!this.page(pageId)) fail("Esta folha foi apagada em outro aparelho", "gone");
    if (x) {
      const error = wifiError({ ...x, aberta: !x.senha });
      if (error) fail(error.texto);
      this.data.wifi[pageId] = wifiOf(x);
    } else delete this.data.wifi[pageId];
    this.save();
    return this.data.wifi[pageId] || null;
  }

  /** O que vai num dia do cardápio do bloco (x: {page}, {txt} ou null, que tira). */
  saveCardapio(blockId, day, x) {
    const b = this.block(blockId);
    if (!b) fail("Este bloco foi apagado em outro aparelho", "gone");
    if (!dayOk(day)) fail("dia inválido");
    if (x && x.page && !this.page(x.page)) fail("Esta folha foi apagada em outro aparelho", "gone");
    const menu = changeMenu(b.menu, day, x);
    if (menu) b.menu = menu;
    else delete b.menu;
    b.updated = Date.now();
    this.save();
    return b;
  }

  /** Repetir uma semana do cardápio: a que começou em start, nos dias livres dos próximos 7. Devolve {block, dias: [{dia, nome, oque}]}. */
  repeatCardapio(blockId, start, today = new Date()) {
    const b = this.block(blockId);
    if (!b) fail("Este bloco foi apagado em outro aparelho", "gone");
    if (!dayOk(start)) fail("dia inválido");
    const days = repeatWeek(this.data, b, start, today);
    if (days.length) {
      b.menu = days.reduce((menu, d) => changeMenu(menu, d.dia, d.escolha), b.menu);
      b.updated = Date.now();
      this.save();
    }
    return { block: b, dias: days.map(({ dia: day, nome: name, oque: what }) => ({ dia: day, nome: name, oque: what })) };
  }

  deletePage(id) {
    const page = this.page(id);
    if (!page) return false;
    const brand = (this.data.marks || {})[id];
    this.guardados.didDelete("folha", this.block(page.block), [page], brand ? { [id]: brand } : {}); // Em Dados › Apagados
    this.data.pages = this.data.pages.filter((p) => p !== page);
    if (this.data.marks) delete this.data.marks[id];
    delete this.data.wifi[id]; // a senha do Wi-Fi sai com a folha, e não vai para os Apagados
    this.save();
    return true;
  }

  /** As versões de uma folha: os textos de antes, do mais novo para o mais velho: [{em, text}]. */
  versoesDaFolha(id) {
    const page = this.page(id);
    if (!page) fail("A folha foi apagada em outro aparelho", "gone");
    return this.guardados.versoes(page);
  }

  /** O texto de agora vira uma versão, mesmo escrito há pouco: a IA vai trocar o que está lá. */
  keepVersion(id) {
    const page = this.page(id);
    if (page) this.guardados.willChange(page, true);
  }

  /** A folha volta ao texto de uma versão (`em`), e só o texto. O de agora fica guardado antes, para dar para voltar a ele. */
  voltarFolha(id, at) {
    const version = this.versoesDaFolha(id).find((v) => v.em === at);
    if (!version) fail("Essa versão não existe mais.", "not_found");
    this.guardados.willChange(this.page(id), true);
    return this.savePage({ id, text: version.text });
  }

  saveSettings({ periods, app }) {
    if (periods && typeof periods === "object") {
      const next = { ...this.data.periods };
      for (const id of PERIOD_IDS) {
        if (id in periods) {
          const t = normTime(periods[id]);
          if (!t) fail(`horário inválido para ${id}`);
          next[id] = t;
        }
      }
      this.data.periods = next;
    }
    if (app && typeof app === "object") {
      const next = { ...this.data.app };
      if ("accent" in app) next.accent = paletteColor(app.accent, undefined);
      // Cor do dia: on unless turned off
      if ("accent_daily" in app) next.accent_daily = app.accent_daily === false ? false : undefined;
      if ("hand" in app) next.hand = Boolean(app.hand);
      if ("view" in app) next.view = app.view === "rolar" ? "rolar" : undefined;
      // Criar sensores: a folha de agora e, com o Usar IA, as chamadas de IA hoje (sensor.memoria_ia_hoje)
      if ("sensor" in app) next.sensor = Boolean(app.sensor);
      // "" = the AI Home Assistant prefers. An AI task of Home Assistant or the Claude, the Gemini or the ChatGPT of the CorrerIA
      if ("ai_entity" in app) next.ai_entity = AI_RE.test(app.ai_entity || "") ? app.ai_entity : undefined;
      // The AI for photos and PDFs; "" = the same as ai_entity
      if ("ai_photos" in app) next.ai_photos = AI_RE.test(app.ai_photos || "") ? app.ai_photos : undefined;
      // Usar IA (on unless turned off): off, no reading by AI, no Falar, no Conversa
      if ("ai_off" in app) next.ai_off = app.ai_off === true ? true : undefined;
      // Opções › Usar categorias and Controle por pessoa (on unless turned off)
      if ("cats_off" in app) next.cats_off = app.cats_off === true ? true : undefined;
      if ("owners_off" in app) next.owners_off = app.owners_off === true ? true : undefined;
      // Opções › Tela cheia
      if ("full_off" in app) next.full_off = app.full_off === true ? true : undefined;
      // Integrações › InventarIA: Usar cômodos e Usar equipamentos (desligados de início)
      if ("rooms_on" in app) next.rooms_on = app.rooms_on === true ? true : undefined;
      if ("equips_on" in app) next.equips_on = app.equips_on === true ? true : undefined;
      // Usar bens (a área Bens do InventarIA, e o Onde no Ajustes do bloco)
      if ("bens_on" in app) next.bens_on = app.bens_on === true ? true : undefined;
      // Falar: the speech-to-text ("" = the one of the voice assistant)
      if ("voice_engine" in app) next.voice_engine = /^(stt\.[a-z0-9_]+|correria\.(gemini|chatgpt))$/.test(app.voice_engine || "") ? app.voice_engine : undefined;
      // Integrações › Falar › Gravar conversa (desligado de início)
      if ("gravar_on" in app) next.gravar_on = app.gravar_on === true ? true : undefined;
      if ("gravar_horas" in app) next.gravar_horas = hoursOk(app.gravar_horas) && app.gravar_horas !== RECORD_HOURS ? app.gravar_horas : undefined;
      // Opções › Nova folha › Receita da internet (desligado de início)
      if ("receita_on" in app) next.receita_on = app.receita_on === true ? true : undefined;
      // Opções › Procurar › Procurar nas fotos (desligado de início): desde quando; "antes": e as que já estavam nas folhas
      if ("fotos_ia" in app) {
        next.fotos_ia = app.fotos_ia ? next.fotos_ia || Date.now() : undefined;
        next.fotos_ate = app.fotos_ia === "antes" ? Date.now() : app.fotos_ia ? next.fotos_ate : undefined;
      }
      // Integrações › CorrerIA (off unless turned on): the WhatsApp, the Claude and the Gemini read and change the blocks
      if ("correria" in app) next.correria = app.correria === true ? true : undefined;
      // Dados › Criar backup sozinho (ligado de início)
      if ("backup_auto" in app) next.backup_auto = app.backup_auto === false ? false : undefined;
      for (const key of Object.keys(COPY_NUMBERS)) if (key in app) next[key] = valid(COPY_NUMBERS[key], app[key]) ?? undefined;
      // A ordem dos cartões dos Gráficos e os escondidos (Gráficos › Ordem dos cartões) (os ids de frontend/src/screens/charts.js)
      if ("charts_order" in app) next.charts_order = listIdList(app.charts_order);
      if ("charts_hidden" in app) next.charts_hidden = listIdList(app.charts_hidden);
      // A do Relatório, à parte
      if ("relatorio_ordem" in app) next.relatorio_ordem = listIdList(app.relatorio_ordem);
      if ("relatorio_ocultos" in app) next.relatorio_ocultos = listIdList(app.relatorio_ocultos);
      this.data.app = Object.fromEntries(Object.entries(next).filter(([, v]) => v !== undefined));
    }
    this.save();
    return { periods: this.data.periods, app: this.data.app };
  }
}
