// 2.183.0 (Mais › Configurações › Dados › Apagados): os itens que o app apagou (pela tela ou pelo CorrerIA), com o prazo, as observações, a
// repetição, os pontos, o cômodo, o equipamento, quem faz e os anexos. Ficam 30 dias, o mesmo tempo dos arquivos dos anexos (sweepPhotos, no
// server.js), no banco (o apagados do data/tabelas.js). Não vão no Exportar nem no backup. Um erro ao ler ou gravar só vai para o log: nunca segura
// nem derruba o pedido de apagar. O que não deu para ler nunca é gravado por cima.
import crypto from "node:crypto";
import { taskKey } from "./store.js";

export const GUARDA = 30 * 86400000;
export const MAX_ITENS = 300;

const itemOk = (x) => !!x && typeof x.id === "string" && Number.isFinite(x.em) && typeof x.lista === "string" && !!x.item && typeof x.item.summary === "string" && !!x.tinha;

export class Guardados {
  /** banco: o shared/banco.js; agora: o relógio (os testes trocam). */
  constructor(banco, log, { agora = () => Date.now() } = {}) {
    this.banco = banco;
    this.log = log;
    this.agora = agora;
    this.itens = [];
    this.faltaLer = true;
    banco.aoRefazer.push(() => this.gravar());
    try {
      this._ler();
    } catch (err) {
      log.warn(`Não consegui ler os apagados: ${err.message}. Tento de novo antes de gravar.`);
    }
  }

  /** O que está no banco entra na memória, uma vez, atrás do que já estiver nela. */
  _ler() {
    if (!this.faltaLer) return;
    const { itens } = this.banco.lerSe("apagados");
    this.itens.push(...(Array.isArray(itens) ? itens : []).filter((x) => itemOk(x) && !this.itens.some((y) => y.id === x.id)));
    this.faltaLer = false;
  }

  /** Os que saíram de uma lista ({id, nome}), cada um {item, tinha}: o mais novo primeiro. */
  apagou(lista, nome, quais) {
    if (!quais.length) return;
    const novos = quais.map((x) => ({ id: crypto.randomBytes(6).toString("hex"), em: this.agora(), lista, nome, ...x }));
    this.itens = [...novos, ...this.itens].slice(0, MAX_ITENS);
    this.gravar();
  }

  /** Um item com esse nome entrou de novo na lista (Trazer de volta, Desfazer ou escrito outra vez): sai daqui. */
  voltou(lista, nome) {
    const ficam = this.itens.filter((x) => x.lista !== lista || taskKey(x.item.summary) !== taskKey(nome));
    if (ficam.length === this.itens.length) return;
    this.itens = ficam;
    this.gravar();
  }

  /** Os dos últimos 30 dias que não voltaram: o de um nome que está de novo na lista sai. nomes(lista): as chaves de lá. */
  fora(nomes) {
    const limite = this.agora() - GUARDA;
    return this.itens.filter((x) => x.em > limite && !nomes(x.lista).has(taskKey(x.item.summary)));
  }

  /** Os que fizeram 30 dias saem do arquivo. */
  limpa() {
    const ficam = this.fora(() => new Set());
    if (ficam.length === this.itens.length) return;
    this.itens = ficam;
    this.gravar();
  }

  /** A lista que trocou de id no Home Assistant ({velho: novo}): o Trazer de volta segue para a nova. */
  trocarIds(troca) {
    if (!this.itens.some((x) => Object.hasOwn(troca, x.lista))) return;
    this.itens = this.itens.map((x) => (Object.hasOwn(troca, x.lista) ? { ...x, lista: troca[x.lista] } : x));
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
      this._ler();
      this.banco.gravar("apagados", { versao: 1, itens: this.itens });
    } catch (err) {
      this.log.warn(`Não consegui gravar os apagados: ${err.message}`);
    }
  }
}
