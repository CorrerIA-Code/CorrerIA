// As conversas gravadas. O celular manda o som aos poucos (PCM de 16 kHz, 16 bits, mono), e ele fica em /data/gravacoes/<id>.pcm só até virar texto:
// nada se perde se o celular cair no meio. Depois do Pronto, o som vai em partes, cortadas num silêncio, para o Gemini do CorrerIA, que separa as
// vozes; a IA daqui diz quem é quem, resume e tira o que fazer (ai/ai.js), e a folha nasce no bloco escolhido (ai/conversation-page.js).
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { readCentral } from "../shared/correria.js";
import { buildSheet } from "../ai/conversation-page.js";
import { resultOf } from "../shared/usage.js";
import { splitText } from "../helpers/writing.js";
import { RECORD_HOURS } from "../services/block-days.js";

const coded = (code, message) => Object.assign(new Error(message), { code });
export const BYTES_S = 16000 * 2;
/** Um pedaço do som que chega da tela (uns 60 s; ela manda a cada 5). */
export const MAX_CHUNK = BYTES_S * 60;
const MIN_SECONDS = 2;
const STOP_MS = 60000; // sem som novo há 1 minuto: o celular dormiu, ficou sem rede ou fechou (voltando, continua a mesma)
const READY_MS = 2 * 86400000; // a pronta que ninguém abriu sai do Agora
const SLACK = 170 * 1024 * 1024; // o que tem de sobrar no disco depois da gravação mais comprida
const SEARCH = BYTES_S * 45; // o silêncio do corte, nos últimos 45 s da parte
const DIALOG = BYTES_S * 0.4;
const WAITS = [15000, 60000]; // o Google ou o CorrerIA fora do ar: mais duas tentativas
const NO_CENTRAL = "Precisa do CorrerIA 1.180.0 ou mais novo, com a chave do Gemini e o Usar com o CorrerIA ligado aqui.";
export const NOTHING_HEARD = "Não ouvi nenhuma fala nesta gravação.";

/** Até onde vai a primeira parte de `som` (bytes): inteira quando cabe em `max`; senão, no meio do trecho mais quieto do fim. */
export function whereToCut(sound, max) {
  if (sound.length <= max) return sound.length;
  let best = max;
  let less = Infinity;
  for (let src = Math.max(0, max - SEARCH); src + DIALOG <= max; src += DIALOG / 2) {
    let total = 0;
    for (let i = src; i < src + DIALOG; i += 8) total += Math.abs(sound.readInt16LE(i));
    if (total < less) [less, best] = [total, src + DIALOG / 2];
  }
  return best - (best % 2);
}

/** O Gemini do CorrerIA que separa as vozes: segundos() que cabem numa parte (0: não dá) e escrever(pcm) -> [{voz, texto}]. */
export function viaCorreria(correria, usage) {
  const central = () => (correria.enabled() ? readCentral(correria.centralFile) : null);
  // o Gemini leva mais tempo numa parte de 6 minutos que numa frase
  const withTime = Object.create(correria, { centralTimeout: { value: 260000 } });
  const seconds = () => {
    if (!(central() || {}).fala) return 0;
    try {
      const n = JSON.parse(fs.readFileSync(correria.centralFile, "utf8")).transcrever.vozes;
      return Number.isInteger(n) && n >= 30 ? Math.min(n, 900) : 0;
    } catch {
      return 0;
    }
  };
  return {
    segundos: seconds,
    aviso: () => ((central() || {}).fala || {}).aviso || "", // para onde o áudio vai
    async escrever(pcm) {
      if (!seconds()) throw coded("sem_central", NO_CENTRAL);
      const beginning = Date.now();
      const c = central();
      let out = null;
      let failure = null;
      try {
        out = await withTime._askFor(c, c.fala.rota, { audio: pcm.toString("base64"), vozes: true }, "O Gemini pelo CorrerIA");
        if (!out || !Array.isArray(out.vozes)) throw coded("formato", "Não deu para ler a resposta da IA. Tente de novo.");
        return out.vozes.filter((v) => v && Number.isInteger(v.voz) && typeof v.texto === "string" && v.texto.trim()).map((v) => ({ voz: v.voz, texto: v.texto.trim() }));
      } catch (err) {
        failure = err;
        throw err;
      } finally {
        const u = out && out.uso;
        const usageInfo = u && typeof u === "object" ? { entrada: Number(u.entrada) || 0, saida: Number(u.saida) || 0, custo_usd: Number(u.custo_usd) || 0, ...(typeof u.precos_de === "string" ? { precos_de: u.precos_de } : {}) } : null;
        usage.record({ kind: "gravada", entity: "correria.gemini", seconds: (Date.now() - beginning) / 1000, result: resultOf(failure), uso: usageInfo });
      }
    },
  };
}

/** As falas das partes, com o nome de cada voz (nomes: {"1|0": "Ana"}); as seguidas da mesma pessoa, juntas. */
export function withNames(parts, names = {}) {
  const out = [];
  const otherOnes = new Map();
  // a voz que a IA deixou sem nome não toma o «Pessoa 1» que ela já deu a outra
  const used = new Set(Object.values(names));
  const nextPerson = () => {
    let n = 1;
    while (used.has(`Pessoa ${n}`)) n++;
    used.add(`Pessoa ${n}`);
    return `Pessoa ${n}`;
  };
  parts.forEach((speeches, i) => {
    for (const f of speeches) {
      const k = `${i + 1}|${f.voz}`;
      if (!names[k] && !otherOnes.has(k)) otherOnes.set(k, nextPerson());
      const name = names[k] || otherOnes.get(k);
      const last = out[out.length - 1];
      if (last && last.nome === name) last.texto += ` ${f.texto}`;
      else out.push({ nome: name, texto: f.texto });
    }
  });
  return out;
}

/** O que a IA lê: cada parte com as vozes dela pelo número. */
export const toAi = (parts) => parts.map((speeches, i) => `[Parte ${i + 1}]\n${speeches.map((f) => `Voz ${f.voz}: ${f.texto}`).join("\n")}`).join("\n\n");

export class Recordings {
  /**
   * dir: /data/gravacoes. vozes: viaCorreria(). resumir(texto, em) -> {titulo, resumo, nomes, fazer} (ai/ai.js). criar(bloco,
   * textos, quem) -> a folha (a primeira). mudou(): as telas ouvem de novo a lista. livre, esperas, agora: os testes trocam.
   */
  constructor({ dir, log, vozes: voices, resumir: summarize, criar: create, mudou: changed = () => {}, horas: hours = () => RECORD_HOURS, livre: free, esperas: waitList = WAITS, agora: now = Date.now }) {
    Object.assign(this, { dir, log, vozes: voices, resumir: summarize, criar: create, mudou: changed, horas: hours, esperas: waitList, agora: now });
    this.livre = free || (() => {
      const s = fs.statfsSync(dir);
      return s.bavail * s.bsize;
    });
    this.itens = [];
    this.fila = Promise.resolve();
    fs.mkdirSync(dir, { recursive: true });
    for (const f of fs.readdirSync(dir).filter((x) => /^[a-z0-9]{12}\.json$/.test(x))) {
      try {
        const g = JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"));
        this.itens.push(g);
        if (g.estado === "gravando") this._change(g, { estado: "parada" });
      } catch (err) {
        this.log.warn(`Gravação ${f}: ${err.message}`);
      }
    }
    // o som sem a ficha dele (o disco encheu no meio) não fica para trás
    for (const f of fs.readdirSync(dir)) if (!this.itens.some((g) => f === `${g.id}.json` || f === `${g.id}.pcm`)) fs.rmSync(path.join(dir, f), { force: true });
    this.itens.sort((a, b) => a.em - b.em);
  }

  /** As que o app fechou no meio do trabalho continuam (uma vez, com o Home Assistant no ar). */
  resume() {
    if (this.retomou) return;
    this.retomou = true;
    for (const g of this.itens) if (g.estado === "escrevendo") this._inQueue(g);
  }

  _sound(g) {
    return path.join(this.dir, `${g.id}.pcm`);
  }

  _change(g, change) {
    Object.assign(g, change);
    const file = path.join(this.dir, `${g.id}.json`);
    fs.writeFileSync(`${file}.tmp`, JSON.stringify(g), { mode: 0o600 });
    fs.renameSync(`${file}.tmp`, file);
    this.mudou();
  }

  _finds(id) {
    const g = this.itens.find((x) => x.id === id);
    if (!g) throw coded("gone", "Esta gravação não existe mais.");
    return g;
  }

  /** O que as telas mostram. */
  lista() {
    return this.itens.map(({ id, bloco: block, uid, quem: who, em: at, estado: state, segundos: seconds, erro: error, vazia: blank, feitas: doneList, partes: parts, page, nome: name }) => ({
      id, bloco: block, uid, quem: who, em: at, estado: state, segundos: seconds, ...(error ? { erro: error } : {}), ...(blank ? { vazia: blank } : {}), ...(state === "escrevendo" ? { parte: (doneList || []).length, partes: parts || 0 } : {}), ...(page ? { page, nome: name } : {}),
    }));
  }

  comecar({ bloco: block, uid = "", quem: who = "" }) {
    if (!this.vozes.segundos()) throw coded("sem_central", NO_CENTRAL);
    if (this.livre() < this.segundos() * BYTES_S + SLACK) throw coded("sem_espaco", `Falta espaço livre para uma gravação de até ${this.horas()} h. Libere espaço ou escolha menos horas em Mais › Configurações › Integrações › Falar.`);
    const g = { id: crypto.randomBytes(6).toString("hex"), bloco: block, uid, quem: who, em: this.agora(), visto: this.agora(), estado: "gravando", segundos: 0 };
    fs.writeFileSync(this._sound(g), "", { mode: 0o600 });
    this.itens.push(g);
    this._change(g, {});
    return { id: g.id, max: this.segundos() };
  }

  /** Até quantos segundos uma gravação vai: o Parar sozinha depois de. */
  segundos() {
    return this.horas() * 3600;
  }

  /** Um pedaço do som, a partir do byte `pos` do que a tela já mandou: repetido (a resposta se perdeu), fica por cima. */
  som(id, pos, chunk) {
    const g = this._finds(id);
    if (g.estado !== "gravando" && g.estado !== "parada") throw coded("gone", "Esta gravação já terminou.");
    const has = fs.statSync(this._sound(g)).size;
    if (!Number.isInteger(pos) || pos < 0 || pos % 2 || chunk.length % 2) throw coded("invalid_format", "Pedaço inválido.");
    if (pos > has) throw Object.assign(coded("falta", "Falta um pedaço do som."), { tem: has });
    if (pos + chunk.length > this.segundos() * BYTES_S + MAX_CHUNK) throw coded("too_big", `A gravação passou de ${this.horas()} h.`);
    const fd = fs.openSync(this._sound(g), "r+");
    try {
      fs.writeSync(fd, chunk, 0, chunk.length, pos);
    } finally {
      fs.closeSync(fd);
    }
    const seconds = Math.floor(Math.max(has, pos + chunk.length) / BYTES_S);
    g.visto = this.agora();
    // a ficha no disco a cada minuto; a tela que grava sabe o tempo dela
    if (g.estado === "parada") this._change(g, { estado: "gravando", segundos: seconds });
    else if (Math.floor(seconds / 60) > Math.floor(g.segundos / 60)) this._change(g, { segundos: seconds });
    else g.segundos = seconds;
    return { tem: Math.max(has, pos + chunk.length) };
  }

  /** O Pronto, o Escrever a folha (de uma que parou) e o Tentar de novo. */
  escrever(id) {
    const g = this._finds(id);
    if (g.estado === "escrevendo" || g.estado === "pronta") return;
    if (!g.falas && fs.existsSync(this._sound(g))) {
      const seconds = Math.floor(fs.statSync(this._sound(g)).size / BYTES_S);
      if (seconds < MIN_SECONDS) throw coded("invalid_format", "Não ouvi nada. Grave de novo, mais perto de quem fala.");
      g.segundos = seconds;
    }
    this._change(g, { estado: "escrevendo", erro: "" });
    this._inQueue(g);
  }

  /** O Descartar, o Apagar e a pronta que já foi aberta: sai tudo dela. */
  apagar(id) {
    const g = this.itens.find((x) => x.id === id);
    if (!g) return;
    this.itens = this.itens.filter((x) => x !== g);
    for (const ext of ["pcm", "json"]) fs.rmSync(path.join(this.dir, `${g.id}.${ext}`), { force: true });
    this.mudou();
  }

  /** A cada minuto: a que parou de mandar som e a pronta que ninguém abriu. */
  olhar() {
    const t = this.agora();
    for (const g of [...this.itens]) {
      if (g.estado === "gravando" && t - g.visto > STOP_MS) this._change(g, { estado: "parada" });
      else if (g.estado === "pronta" && t - g.visto > READY_MS) this.apagar(g.id);
    }
  }

  /** Uma de cada vez. */
  _inQueue(g) {
    this.fila = this.fila.then(() => this._works(g)).catch((err) => this.log.warn(`Gravação: ${err.stack || err}`));
    return this.fila;
  }

  async _insists(fn) {
    for (let i = 0; ; i++) {
      try {
        return await fn();
      } catch (err) {
        if (err.code !== "central_fora" || i >= this.esperas.length) throw err;
        await new Promise((ok) => setTimeout(ok, this.esperas[i]));
      }
    }
  }

  async _works(g) {
    const lives = () => this.itens.includes(g);
    if (!lives() || g.estado !== "escrevendo") return;
    try {
      if (!g.falas) await this._transcribes(g, lives);
      if (!lives()) return;
      if (!g.falas.some((p) => p.length)) throw coded("vazia", NOTHING_HEARD);
      const r = await this._insists(() => this.resumir(toAi(g.falas), new Date(g.em)));
      if (!lives()) return;
      const text = buildSheet({ titulo: r.titulo, resumo: r.resumo, fazer: r.fazer, falas: withNames(g.falas, r.nomes) });
      const page = this.criar(g.bloco, splitText(text).map((p) => p.texto), g.quem);
      this._change(g, { estado: "pronta", page, nome: r.titulo, visto: this.agora(), falas: undefined, feitas: undefined, partes: undefined });
      this.log.info(`Conversa gravada: ${Math.round(g.segundos / 60)} min viraram a folha ${page}`);
    } catch (err) {
      if (!lives()) return;
      this.log.warn(`Conversa gravada: ${err.message}`);
      this._change(g, { estado: "falhou", erro: err.code ? err.message : "Não consegui escrever a folha. Tente de novo.", ...(err.code === "vazia" ? { vazia: true } : {}) });
    }
  }

  /** O som em partes: cada uma já escrita fica na ficha (o Tentar de novo continua da seguinte); no fim, o som sai do disco. */
  async _transcribes(g, lives) {
    const max = this.vozes.segundos() * BYTES_S;
    if (!max) throw coded("sem_central", NO_CENTRAL);
    const file = this._sound(g);
    const total = fs.statSync(file).size;
    const doneList = g.feitas || [];
    let pos = doneList.length ? doneList[doneList.length - 1].ate : 0;
    this._change(g, { feitas: doneList, partes: doneList.length + Math.ceil((total - pos) / max) });
    const fd = fs.openSync(file, "r");
    try {
      while (pos < total && lives()) {
        const sound = Buffer.alloc(Math.min(max + 2, total - pos));
        fs.readSync(fd, sound, 0, sound.length, pos);
        const n = whereToCut(sound, max);
        const speeches = n < BYTES_S * 0.4 ? [] : await this._insists(() => this.vozes.escrever(sound.subarray(0, n)));
        if (!lives()) return;
        pos += n;
        doneList.push({ ate: pos, falas: speeches });
        this._change(g, { feitas: doneList, partes: doneList.length + Math.ceil((total - pos) / max) });
      }
    } finally {
      fs.closeSync(fd);
    }
    if (!lives()) return;
    this._change(g, { falas: doneList.map((f) => f.falas), feitas: undefined });
    fs.rmSync(file, { force: true });
  }
}
