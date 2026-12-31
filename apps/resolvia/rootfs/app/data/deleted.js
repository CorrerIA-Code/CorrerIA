// Os itens que o app apagou (pela tela ou pelo CorrerIA), com o prazo, as observações, a
// repetição, os pontos, o cômodo, o equipamento, quem faz e os anexos. Ficam o prazo que a casa escolheu, com os arquivos dos anexos (sweepPhotos, no
// services/copies.js), no banco (o apagados do data/tables.js). Não vão no Exportar nem no backup. Um erro ao ler ou gravar só vai para o log: nunca segura
// nem derruba o pedido de apagar. O que não deu para ler nunca é gravado por cima.
import crypto from "node:crypto";
import { taskKey } from "../helpers/task-key.js";
import { daysOf } from "../shared/kept-copies.js";

const DAY = 86400000;

const itemOk = (x) => !!x && typeof x.id === "string" && Number.isFinite(x.em) && typeof x.lista === "string" && !!x.item && typeof x.item.summary === "string" && !!x.tinha;

export class Stored {
  /** banco: o shared/database.js; agora: o relógio (os testes trocam). */
  constructor(bank, log, { agora: now = () => Date.now(), options = () => ({}) } = {}) {
    this.options = options; // o que a casa escolheu (shared/kept-copies.js)
    this.banco = bank;
    this.log = log;
    this.agora = now;
    this.itens = [];
    this.faltaLer = true;
    bank.aoRefazer.push(() => this.gravar());
    try {
      this._read();
    } catch (err) {
      log.warn(`Não consegui ler os apagados: ${err.message}. Tento de novo antes de gravar.`);
    }
  }

  /** O que está no banco entra na memória, uma vez, atrás do que já estiver nela. */
  _read() {
    if (!this.faltaLer) return;
    const { itens: items } = this.banco.lerSe("apagados");
    this.itens.push(...(Array.isArray(items) ? items : []).filter((x) => itemOk(x) && !this.itens.some((y) => y.id === x.id)));
    this.faltaLer = false;
  }

  /** Os que saíram de uma lista ({id, nome}), cada um {item, tinha}: o mais novo primeiro. */
  didDelete(itemList, name, whichOnes) {
    if (!whichOnes.length) return;
    const newOnes = whichOnes.map((x) => ({ id: crypto.randomBytes(6).toString("hex"), em: this.agora(), lista: itemList, nome: name, ...x }));
    this.itens = [...newOnes, ...this.itens];
    this.gravar();
  }

  /** Um item com esse nome entrou de novo na lista (Trazer de volta, Desfazer ou escrito outra vez): sai daqui. Devolve os que saíram. */
  voltou(itemList, name) {
    const { voltaram: cameBack = [], ficam: theyStay = [] } = Object.groupBy(this.itens, (x) => (x.lista === itemList && taskKey(x.item.summary) === taskKey(name) ? "voltaram" : "ficam"));
    if (!cameBack.length) return [];
    this.itens = theyStay;
    this.gravar();
    return cameBack;
  }

  /** Os que estão no prazo e não voltaram: o de um nome que está de novo na lista sai. nomes(lista): as chaves de lá. */
  fora(names) {
    const limit = this.agora() - daysOf(this.options(), "apagados_dias") * DAY;
    return this.itens.filter((x) => x.em > limit && !names(x.lista).has(taskKey(x.item.summary)));
  }

  /** Os arquivos dos anexos de quem está aqui: esperam com ele. */
  files() {
    return new Set(JSON.stringify(this.itens).match(/\b[a-f0-9]{16}\.(?:jpg|png|pdf)\b/g) || []);
  }

  /** Os que passaram do prazo saem do arquivo. */
  limpa() {
    const theyStay = this.fora(() => new Set());
    if (theyStay.length === this.itens.length) return;
    this.itens = theyStay;
    this.gravar();
  }

  /** A lista que trocou de id no Home Assistant ({velho: novo}): o Trazer de volta segue para a nova. */
  replaceIds(swap) {
    if (!this.itens.some((x) => Object.hasOwn(swap, x.lista))) return;
    this.itens = this.itens.map((x) => (Object.hasOwn(swap, x.lista) ? { ...x, lista: swap[x.lista] } : x));
    this.gravar();
  }

  /** Começar do zero. */
  zerar() {
    if (!this.itens.length && !this.faltaLer) return;
    this.itens = [];
    this.faltaLer = false;
    this.gravar();
  }

  gravar() {
    try {
      this._read();
      this.banco.gravar("apagados", { versao: 1, itens: this.itens });
    } catch (err) {
      this.log.warn(`Não consegui gravar os apagados: ${err.message}`);
    }
  }
}
