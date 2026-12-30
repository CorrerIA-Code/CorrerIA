// O que volta sozinho, sem trocar a casa inteira por uma versão de antes.
// - apagados: as folhas e os blocos apagados (Mais › Configurações › Dados › Apagados), com os horários e o que estava
//   marcado no Agora. Ficam 30 dias.
// - folhas_antes: os últimos 5 textos de cada folha (o ⋯ dela › Opções › Versões desta folha).
// Os dois no banco (data/tables.js), gravados junto com os dados (store.js flush). Não vão no Exportar nem no Backup na pasta
// share. Um erro ao ler ou gravar só vai para o log: nunca segura nem derruba um pedido. O que não deu para ler nunca é gravado por cima.
import { linksToText } from "../helpers/links.js";
import { firstLine } from "../helpers/writing.js";

export const DELETED_ONES = "apagados";
export const SHEETS = "folhas_antes";
export const STORES = 30 * 86400000; // os apagados
export const STOP_POINT = 3600000; // uma folha parada há uma hora: o texto dela vira uma versão quando ela muda
export const MAX_ITEMS = 300;
export const MAX_VERSIONS = 5;
export const MAX_LETTERS = 5e6; // em cada arquivo: o que passa disso sai, do mais velho para o mais novo

const number = (n) => Number.isFinite(n) && n > 0;
const sheetOk = (p) => !!p && typeof p.id === "string" && typeof p.text === "string";
const itemOk = (x) =>
  !!x && number(x.em) && !!x.bloco && typeof x.bloco.id === "string" && Array.isArray(x.folhas) && x.folhas.every(sheetOk) && (x.tipo === "bloco" || (x.tipo === "folha" && x.folhas.length === 1));
const idOf = (x) => (x.tipo === "bloco" ? x.bloco.id : x.folhas[0].id);
const letters = (sheets) => sheets.reduce((n, p) => n + p.text.length, 0);

export class Stored {
  /** banco: o shared/database.js; agora: o relógio (os testes trocam). */
  constructor(bank, log, { agora: now = () => Date.now() } = {}) {
    this.banco = bank;
    this.log = log;
    this.agora = now;
    this.sujos = new Set();
    this.itens = [];
    this.folhas = new Map(); // o id da folha -> [{em, text}], da mais nova para a mais velha
    this.faltaLer = new Set([DELETED_ONES, SHEETS]);
    bank.aoRefazer.push(() => {
      this.sujos = new Set([DELETED_ONES, SHEETS]);
      this.gravar();
    });
    for (const doc of [DELETED_ONES, SHEETS]) {
      try {
        this._read(doc);
      } catch (err) {
        log.warn(`Não consegui ler ${doc}: ${err.message}. Tento de novo antes de gravar.`);
      }
    }
  }

  /** O que está no banco entra na memória, uma vez, atrás do que já estiver nela. */
  _read(doc) {
    if (!this.faltaLer.has(doc)) return;
    const { itens: items, folhas: sheets } = this.banco.lerSe(doc);
    if (doc === DELETED_ONES) this.itens.push(...(Array.isArray(items) ? items : []).filter((x) => itemOk(x) && !this.itens.some((y) => idOf(y) === idOf(x))));
    else
      for (const [id, l] of Object.entries(sheets && typeof sheets === "object" ? sheets : {})) {
        const good = (Array.isArray(l) ? l : []).filter((v) => v && number(v.em) && typeof v.text === "string");
        if (good.length && !this.folhas.has(id)) this.folhas.set(id, good.slice(0, MAX_VERSIONS));
      }
    this.faltaLer.delete(doc);
  }

  // ------------------------------------------------------------ Apagados

  /** Uma folha ou um bloco (com as folhas dele) que saiu da casa. Uma folha em branco e sem horário não entra. */
  didDelete(kind, block, sheets, brands = {}) {
    if (!block || (kind === "folha" && !sheets[0].text.trim() && !(sheets[0].times || []).length)) return;
    const item = { tipo: kind, em: this.agora(), bloco: { ...block }, folhas: sheets, marcas: brands };
    let total = 0;
    this.itens = [item, ...this.itens.filter((x) => idOf(x) !== idOf(item))]
      .slice(0, MAX_ITEMS)
      .filter((x) => x === item || (total += letters(x.folhas)) + letters(sheets) <= MAX_LETTERS);
    this.sujos.add(DELETED_ONES);
  }

  /** Os que a casa (data) não tem e que ainda não fizeram 30 dias, do mais novo para o mais velho. */
  fora(data) {
    const blocks = new Set(data.blocks.map((b) => b.id));
    const sheets = new Set(data.pages.map((p) => p.id));
    const limit = this.agora() - STORES;
    return this.itens.filter((x) => x.em > limit && !(x.tipo === "bloco" ? blocks : sheets).has(idOf(x)));
  }

  /** O apagado com esse id (o da folha ou o do bloco). */
  acha(id, data) {
    return this.fora(data).find((x) => idOf(x) === id);
  }

  /** Para a janela Apagados, sem os textos: [{id, tipo, nome, bloco, folhas, em}]. */
  lista(data) {
    return this.fora(data).map((x) => ({
      id: idOf(x),
      tipo: x.tipo,
      nome: x.tipo === "bloco" ? x.bloco.name : firstLine(linksToText(x.folhas[0].text)).slice(0, 120) || "Folha em branco",
      bloco: x.bloco.name,
      folhas: x.folhas.length,
      em: x.em,
    }));
  }

  // ------------------------------------------------------------ Versões desta folha

  /** O texto da folha vai mudar: o de agora vira uma versão, se ela ficou parada uma hora (`sempre`: também sem isso). */
  willChange(page, always = false) {
    if (!page.text.trim() || (!always && this.agora() - page.updated < STOP_POINT)) return;
    const before = this.folhas.get(page.id) || [];
    this.folhas.set(page.id, [{ em: page.updated, text: page.text }, ...before.filter((v) => v.em !== page.updated && v.text !== page.text)].slice(0, MAX_VERSIONS));
    this._fits();
    this.sujos.add(SHEETS);
  }

  /** As versões da folha, da mais nova para a mais velha, sem a igual ao texto de agora: [{em, text}]. */
  versoes(page) {
    return (this.folhas.get(page.id) || []).filter((v) => v.text !== page.text);
  }

  _fits() {
    const everyOne = [...this.folhas].flatMap(([id, l]) => l.map((v) => ({ id, v })));
    let total = letters(everyOne.map((x) => x.v));
    if (total <= MAX_LETTERS) return;
    for (const { id, v } of everyOne.sort((a, b) => a.v.em - b.v.em)) {
      if (total <= MAX_LETTERS) return;
      total -= v.text.length;
      const theyStay = this.folhas.get(id).filter((x) => x !== v);
      if (theyStay.length) this.folhas.set(id, theyStay);
      else this.folhas.delete(id);
    }
  }

  // ------------------------------------------------------------ o banco

  /** Sai o que voltou para a casa, o que fez 30 dias e as versões, também de 30 dias, das folhas que não existem mais. */
  limpa(data) {
    const theyStay = this.fora(data);
    if (theyStay.length !== this.itens.length) {
      this.itens = theyStay;
      this.sujos.add(DELETED_ONES);
    }
    const ids = new Set([...data.pages, ...this.itens.flatMap((x) => x.folhas)].map((p) => p.id));
    const limit = this.agora() - STORES;
    for (const [id, l] of this.folhas) {
      if (ids.has(id) || l[0].em > limit) continue;
      this.folhas.delete(id);
      this.sujos.add(SHEETS);
    }
  }

  /** Começar do zero. */
  zerar() {
    if (this.itens.length) this.sujos.add(DELETED_ONES);
    if (this.folhas.size) this.sujos.add(SHEETS);
    for (const doc of this.faltaLer) this.sujos.add(doc);
    this.faltaLer.clear();
    this.itens = [];
    this.folhas.clear();
  }

  gravar() {
    for (const doc of [...this.sujos]) {
      try {
        this._read(doc);
        // com o id no registro, cada apagado é sempre a mesma linha do banco
        this.banco.gravar(doc, doc === DELETED_ONES ? { versao: 1, itens: this.itens.map((x) => ({ id: idOf(x), ...x })) } : { versao: 1, folhas: Object.fromEntries(this.folhas) });
        this.sujos.delete(doc);
      } catch (err) {
        this.log.warn(`Não consegui gravar ${doc}: ${err.message}`);
      }
    }
  }
}
