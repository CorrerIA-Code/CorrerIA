// As conversas gravadas. O celular manda o som aos poucos (PCM de 16 kHz, 16 bits, mono), e ele fica em /data/gravacoes/<id>.pcm só até virar texto:
// nada se perde se o celular cair no meio. Depois do Pronto, o som vai em partes, cortadas num silêncio, para o Gemini do CorrerIA, que separa as
// vozes; a IA daqui diz quem é quem, resume e tira o que fazer (ai/ai.js), e a folha nasce no bloco escolhido (ai/conversation-page.js).
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { lerCentral } from "../shared/correria.js";
import { montarFolha } from "../ai/conversation-page.js";
import { resultOf } from "../shared/usage.js";
import { dividirTexto } from "../helpers/writing.js";

const coded = (code, message) => Object.assign(new Error(message), { code });
export const BYTES_S = 16000 * 2;
export const MAX_SEGUNDOS = 2 * 3600;
/** Um pedaço do som que chega da tela (uns 60 s; ela manda a cada 5). */
export const MAX_PEDACO = BYTES_S * 60;
const MIN_SEGUNDOS = 2;
const PARADA_MS = 60000; // sem som novo há 1 minuto: o celular dormiu, ficou sem rede ou fechou (voltando, continua a mesma)
const PRONTA_MS = 2 * 86400000; // a pronta que ninguém abriu sai do Agora
const LIVRE = 400 * 1024 * 1024; // 2 horas dão 230 MB
const PROCURA = BYTES_S * 45; // o silêncio do corte, nos últimos 45 s da parte
const JANELA = BYTES_S * 0.4;
const ESPERAS = [15000, 60000]; // o Google ou o CorrerIA fora do ar: mais duas tentativas
const SEM_CENTRAL = "Precisa do CorrerIA 1.180.0 ou mais novo, com a chave do Gemini e o Usar com o CorrerIA ligado aqui.";
export const NADA_OUVIDO = "Não ouvi nenhuma fala nesta gravação.";

/** Até onde vai a primeira parte de `som` (bytes): inteira quando cabe em `max`; senão, no meio do trecho mais quieto do fim. */
export function ondeCortar(som, max) {
  if (som.length <= max) return som.length;
  let melhor = max;
  let menos = Infinity;
  for (let de = Math.max(0, max - PROCURA); de + JANELA <= max; de += JANELA / 2) {
    let soma = 0;
    for (let i = de; i < de + JANELA; i += 8) soma += Math.abs(som.readInt16LE(i));
    if (soma < menos) [menos, melhor] = [soma, de + JANELA / 2];
  }
  return melhor - (melhor % 2);
}

/** O Gemini do CorrerIA que separa as vozes: segundos() que cabem numa parte (0: não dá) e escrever(pcm) -> [{voz, texto}]. */
export function peloCorreria(correria, usage) {
  const central = () => (correria.enabled() ? lerCentral(correria.centralFile) : null);
  // o Gemini leva mais tempo numa parte de 6 minutos que numa frase
  const comTempo = Object.create(correria, { centralTimeout: { value: 260000 } });
  const segundos = () => {
    if (!(central() || {}).fala) return 0;
    try {
      const n = JSON.parse(fs.readFileSync(correria.centralFile, "utf8")).transcrever.vozes;
      return Number.isInteger(n) && n >= 30 ? Math.min(n, 900) : 0;
    } catch {
      return 0;
    }
  };
  return {
    segundos,
    aviso: () => ((central() || {}).fala || {}).aviso || "", // para onde o áudio vai
    async escrever(pcm) {
      if (!segundos()) throw coded("sem_central", SEM_CENTRAL);
      const comeco = Date.now();
      const c = central();
      let out = null;
      let falha = null;
      try {
        out = await comTempo._pedir(c, c.fala.rota, { audio: pcm.toString("base64"), vozes: true }, "O Gemini pelo CorrerIA");
        if (!out || !Array.isArray(out.vozes)) throw coded("formato", "O Gemini pelo CorrerIA não respondeu no formato esperado. Tente de novo.");
        return out.vozes.filter((v) => v && Number.isInteger(v.voz) && typeof v.texto === "string" && v.texto.trim()).map((v) => ({ voz: v.voz, texto: v.texto.trim() }));
      } catch (err) {
        falha = err;
        throw err;
      } finally {
        const u = out && out.uso;
        const uso = u && typeof u === "object" ? { entrada: Number(u.entrada) || 0, saida: Number(u.saida) || 0, custo_usd: Number(u.custo_usd) || 0, ...(typeof u.precos_de === "string" ? { precos_de: u.precos_de } : {}) } : null;
        usage.record({ kind: "gravada", entity: "correria.gemini", seconds: (Date.now() - comeco) / 1000, result: resultOf(falha), uso });
      }
    },
  };
}

/** As falas das partes, com o nome de cada voz (nomes: {"1|0": "Ana"}); as seguidas da mesma pessoa, juntas. */
export function comNomes(partes, nomes = {}) {
  const out = [];
  const outras = new Map();
  partes.forEach((falas, i) => {
    for (const f of falas) {
      const k = `${i + 1}|${f.voz}`;
      if (!nomes[k] && !outras.has(k)) outras.set(k, `Pessoa ${outras.size + 1}`);
      const nome = nomes[k] || outras.get(k);
      const ultima = out[out.length - 1];
      if (ultima && ultima.nome === nome) ultima.texto += ` ${f.texto}`;
      else out.push({ nome, texto: f.texto });
    }
  });
  return out;
}

/** O que a IA lê: cada parte com as vozes dela pelo número. */
export const paraIa = (partes) => partes.map((falas, i) => `[Parte ${i + 1}]\n${falas.map((f) => `Voz ${f.voz}: ${f.texto}`).join("\n")}`).join("\n\n");

export class Gravacoes {
  /**
   * dir: /data/gravacoes. vozes: peloCorreria(). resumir(texto, em) -> {titulo, resumo, nomes, fazer} (ai/ai.js). criar(bloco,
   * textos, quem) -> a folha (a primeira). mudou(): as telas ouvem de novo a lista. livre, esperas, agora: os testes trocam.
   */
  constructor({ dir, log, vozes, resumir, criar, mudou = () => {}, livre, esperas = ESPERAS, agora = Date.now }) {
    Object.assign(this, { dir, log, vozes, resumir, criar, mudou, esperas, agora });
    this.livre = livre || (() => {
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
        if (g.estado === "gravando") this._muda(g, { estado: "parada" });
      } catch (err) {
        this.log.warn(`Gravação ${f}: ${err.message}`);
      }
    }
    // o som sem a ficha dele (o disco encheu no meio) não fica para trás
    for (const f of fs.readdirSync(dir)) if (!this.itens.some((g) => f === `${g.id}.json` || f === `${g.id}.pcm`)) fs.rmSync(path.join(dir, f), { force: true });
    this.itens.sort((a, b) => a.em - b.em);
  }

  /** As que o app fechou no meio do trabalho continuam (uma vez, com o Home Assistant no ar). */
  retomar() {
    if (this.retomou) return;
    this.retomou = true;
    for (const g of this.itens) if (g.estado === "escrevendo") this._naFila(g);
  }

  _som(g) {
    return path.join(this.dir, `${g.id}.pcm`);
  }

  _muda(g, muda) {
    Object.assign(g, muda);
    const arq = path.join(this.dir, `${g.id}.json`);
    fs.writeFileSync(`${arq}.tmp`, JSON.stringify(g), { mode: 0o600 });
    fs.renameSync(`${arq}.tmp`, arq);
    this.mudou();
  }

  _acha(id) {
    const g = this.itens.find((x) => x.id === id);
    if (!g) throw coded("gone", "Esta gravação não existe mais.");
    return g;
  }

  /** O que as telas mostram. */
  lista() {
    return this.itens.map(({ id, bloco, uid, quem, em, estado, segundos, erro, vazia, feitas, partes, page, nome }) => ({
      id, bloco, uid, quem, em, estado, segundos, ...(erro ? { erro } : {}), ...(vazia ? { vazia } : {}), ...(estado === "escrevendo" ? { parte: (feitas || []).length, partes: partes || 0 } : {}), ...(page ? { page, nome } : {}),
    }));
  }

  comecar({ bloco, uid = "", quem = "" }) {
    if (!this.vozes.segundos()) throw coded("sem_central", SEM_CENTRAL);
    if (this.livre() < LIVRE) throw coded("sem_espaco", "O Home Assistant está com pouco espaço livre para uma gravação.");
    const g = { id: crypto.randomBytes(6).toString("hex"), bloco, uid, quem, em: this.agora(), visto: this.agora(), estado: "gravando", segundos: 0 };
    fs.writeFileSync(this._som(g), "", { mode: 0o600 });
    this.itens.push(g);
    this._muda(g, {});
    return { id: g.id, max: MAX_SEGUNDOS };
  }

  /** Um pedaço do som, a partir do byte `pos` do que a tela já mandou: repetido (a resposta se perdeu), fica por cima. */
  som(id, pos, pedaco) {
    const g = this._acha(id);
    if (g.estado !== "gravando" && g.estado !== "parada") throw coded("gone", "Esta gravação já terminou.");
    const tem = fs.statSync(this._som(g)).size;
    if (!Number.isInteger(pos) || pos < 0 || pos % 2 || pedaco.length % 2) throw coded("invalid_format", "Pedaço inválido.");
    if (pos > tem) throw Object.assign(coded("falta", "Falta um pedaço do som."), { tem });
    if (pos + pedaco.length > MAX_SEGUNDOS * BYTES_S + MAX_PEDACO) throw coded("too_big", "A gravação passou de 2 horas.");
    const fd = fs.openSync(this._som(g), "r+");
    try {
      fs.writeSync(fd, pedaco, 0, pedaco.length, pos);
    } finally {
      fs.closeSync(fd);
    }
    const segundos = Math.floor(Math.max(tem, pos + pedaco.length) / BYTES_S);
    g.visto = this.agora();
    // a ficha no disco a cada minuto; a tela que grava sabe o tempo dela
    if (g.estado === "parada") this._muda(g, { estado: "gravando", segundos });
    else if (Math.floor(segundos / 60) > Math.floor(g.segundos / 60)) this._muda(g, { segundos });
    else g.segundos = segundos;
    return { tem: Math.max(tem, pos + pedaco.length) };
  }

  /** O Pronto, o Escrever a folha (de uma que parou) e o Tentar de novo. */
  escrever(id) {
    const g = this._acha(id);
    if (g.estado === "escrevendo" || g.estado === "pronta") return;
    if (!g.falas && fs.existsSync(this._som(g))) {
      const segundos = Math.floor(fs.statSync(this._som(g)).size / BYTES_S);
      if (segundos < MIN_SEGUNDOS) throw coded("invalid_format", "Não ouvi nada. Grave de novo, mais perto de quem fala.");
      g.segundos = segundos;
    }
    this._muda(g, { estado: "escrevendo", erro: "" });
    this._naFila(g);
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
      if (g.estado === "gravando" && t - g.visto > PARADA_MS) this._muda(g, { estado: "parada" });
      else if (g.estado === "pronta" && t - g.visto > PRONTA_MS) this.apagar(g.id);
    }
  }

  /** Uma de cada vez. */
  _naFila(g) {
    this.fila = this.fila.then(() => this._trabalha(g)).catch((err) => this.log.warn(`Gravação: ${err.stack || err}`));
    return this.fila;
  }

  async _insiste(fn) {
    for (let i = 0; ; i++) {
      try {
        return await fn();
      } catch (err) {
        if (err.code !== "central_fora" || i >= this.esperas.length) throw err;
        await new Promise((ok) => setTimeout(ok, this.esperas[i]));
      }
    }
  }

  async _trabalha(g) {
    const vive = () => this.itens.includes(g);
    if (!vive() || g.estado !== "escrevendo") return;
    try {
      if (!g.falas) await this._transcreve(g, vive);
      if (!vive()) return;
      if (!g.falas.some((p) => p.length)) throw coded("vazia", NADA_OUVIDO);
      const r = await this._insiste(() => this.resumir(paraIa(g.falas), new Date(g.em)));
      if (!vive()) return;
      const texto = montarFolha({ titulo: r.titulo, resumo: r.resumo, fazer: r.fazer, falas: comNomes(g.falas, r.nomes) });
      const page = this.criar(g.bloco, dividirTexto(texto).map((p) => p.texto), g.quem);
      this._muda(g, { estado: "pronta", page, nome: r.titulo, visto: this.agora(), falas: undefined, feitas: undefined, partes: undefined });
      this.log.info(`Conversa gravada: ${Math.round(g.segundos / 60)} min viraram a folha ${page}`);
    } catch (err) {
      if (!vive()) return;
      this.log.warn(`Conversa gravada: ${err.message}`);
      this._muda(g, { estado: "falhou", erro: err.code ? err.message : "Não consegui escrever a folha. Tente de novo.", ...(err.code === "vazia" ? { vazia: true } : {}) });
    }
  }

  /** O som em partes: cada uma já escrita fica na ficha (o Tentar de novo continua da seguinte); no fim, o som sai do disco. */
  async _transcreve(g, vive) {
    const max = this.vozes.segundos() * BYTES_S;
    if (!max) throw coded("sem_central", SEM_CENTRAL);
    const arq = this._som(g);
    const total = fs.statSync(arq).size;
    const feitas = g.feitas || [];
    let pos = feitas.length ? feitas[feitas.length - 1].ate : 0;
    this._muda(g, { feitas, partes: feitas.length + Math.ceil((total - pos) / max) });
    const fd = fs.openSync(arq, "r");
    try {
      while (pos < total && vive()) {
        const som = Buffer.alloc(Math.min(max + 2, total - pos));
        fs.readSync(fd, som, 0, som.length, pos);
        const n = ondeCortar(som, max);
        const falas = n < BYTES_S * 0.4 ? [] : await this._insiste(() => this.vozes.escrever(som.subarray(0, n)));
        if (!vive()) return;
        pos += n;
        feitas.push({ ate: pos, falas });
        this._muda(g, { feitas, partes: feitas.length + Math.ceil((total - pos) / max) });
      }
    } finally {
      fs.closeSync(fd);
    }
    if (!vive()) return;
    this._muda(g, { falas: feitas.map((f) => f.falas), feitas: undefined });
    fs.rmSync(arq, { force: true });
  }
}
