// Os itens que o app apagou (pela tela ou pelo CorrerIA), com o prazo, as observações, a
// repetição, os pontos, o cômodo, o equipamento, quem faz e os anexos. Ficam o prazo que a casa escolheu, com os arquivos dos anexos (sweepPhotos, no
// services/copies.js), no banco (o apagados do data/tables.js). Não vão no Exportar nem no backup. Um erro ao ler ou gravar só vai para o log: nunca segura
// nem derruba o pedido de apagar. O que não deu para ler nunca é gravado por cima.
import crypto from "node:crypto";
import { taskKey } from "../helpers/task-key.js";
import { daysOf } from "../shared/kept-copies.js";
import { toIsoDay } from "../shared/dates.js";

const DAY = 86400000;

const itemOk = (x) => !!x && typeof x.id === "string" && Number.isFinite(x.em) && typeof x.lista === "string" && !!x.item && typeof x.item.summary === "string" && !!x.tinha;

const groupByKey = (list) => Map.groupBy(list, (x) => taskKey(x.item.summary));
/** O dia de um prazo do Home Assistant («2027-01-10» ou com a hora), "" sem prazo. */
const dayOf = (due) => (!due ? "" : /^[\d-]{10}$/.test(due) ? due : toIsoDay(new Date(String(due).replace(" ", "T"))));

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

  /**
   * Os que saíram de uma lista ({id, nome}), cada um {item, tinha, outras}: o mais novo primeiro. outras: quantas com o mesmo nome estão na lista e não
   * são ela.
   */
  didDelete(itemList, name, whichOnes) {
    if (!whichOnes.length) return;
    const same = groupByKey(whichOnes);
    for (const x of this.itens) if (x.lista === itemList && x.outras) x.outras = Math.max(0, x.outras - (same.get(taskKey(x.item.summary)) || []).length);
    const newOnes = whichOnes.map((x) => ({ id: crypto.randomBytes(6).toString("hex"), em: this.agora(), lista: itemList, nome: name, ...x }));
    this.itens = [...newOnes, ...this.itens];
    this.gravar();
  }

  /**
   * Uma tarefa com esse nome entrou de novo na lista (Trazer de volta, Desfazer ou escrita outra vez): uma sai daqui, e as outras com o mesmo nome
   * ficam. id: qual (o Trazer de volta diz); sem ele, a do mesmo prazo ou, sem nenhuma, a mais nova. Devolve a que saiu, ou null.
   */
  voltou(itemList, name, { id = "", due = "" } = {}) {
    const same = this.itens.filter((x) => x.lista === itemList && taskKey(x.item.summary) === taskKey(name));
    const back = same.find((x) => x.id === id) || same.find((x) => dayOf(x.item.due) === dayOf(due)) || same[0];
    if (!back) return null;
    for (const x of same) x.outras = (x.outras || 0) + 1;
    this.itens = this.itens.filter((x) => x !== back);
    this.gravar();
    return back;
  }

  /** Os que estão no prazo e não voltaram: com mais uma do mesmo nome na lista, posta fora do app, a apagada sai. daLista(lista): as tarefas de lá. */
  fora(ofList) {
    const limit = this.agora() - daysOf(this.options(), "apagados_dias") * DAY;
    const here = new Map();
    const count = (x) => {
      if (!here.has(x.lista)) here.set(x.lista, groupByKey(ofList(x.lista).map((item) => ({ item }))));
      return (here.get(x.lista).get(taskKey(x.item.summary)) || []).length;
    };
    return this.itens.filter((x) => x.em > limit && count(x) <= (x.outras || 0));
  }

  /** Os arquivos dos anexos de quem está aqui: esperam com ele. */
  files() {
    return new Set(JSON.stringify(this.itens).match(/\b[a-f0-9]{16}\.(?:jpg|png|pdf)\b/g) || []);
  }

  /** Os que passaram do prazo saem do arquivo. */
  limpa() {
    const theyStay = this.fora(() => []);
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
