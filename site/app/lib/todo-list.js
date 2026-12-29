// Uma lista de tarefas guardada no site, com as regras das listas do Home Assistant (Local To-do): cada item é achado pelo uid ou pelo nome.
import crypto from "node:crypto";
import { INVALIDO, NAO_ACHEI, comFuso, escrever, parede, recusa } from "./calendar.js";

const ABERTA = "needs_action", FEITA = "completed";

/** O prazo como os apps mandam (due_date, due_datetime) → como fica guardado: a data, a data com a hora da casa ou "" (sem prazo). */
function prazoDe(d) {
  const v = d.due_datetime ?? d.due_date;
  if (v === undefined) return d.due_date === null || d.due_datetime === null ? "" : undefined;
  if (v === null || v === "") return "";
  const p = parede(v);
  if (!p) throw recusa(INVALIDO, "O prazo não vale.");
  return escrever(p, d.due_datetime == null);
}

export class Lista {
  /** itens: [{uid, summary, status, due, description}], na ordem da lista */
  constructor(itens = []) {
    this.itens = itens;
  }

  _qual(item) {
    const i = this.itens.findIndex((x) => x.uid === item), j = i < 0 ? this.itens.findIndex((x) => x.summary === item) : i;
    if (j < 0) throw recusa(NAO_ACHEI, "Este item não está mais na lista.");
    return j;
  }

  _mudar(x, d, nome) {
    const due = prazoDe(d), n = nome === undefined ? x.summary : String(nome ?? "").trim().slice(0, 500);
    if (!n) throw recusa(INVALIDO, "Falta o nome do item.");
    if (d.status !== undefined && ![ABERTA, FEITA].includes(d.status)) throw recusa(INVALIDO, "A situação do item não vale.");
    x.summary = n;
    if (due !== undefined) x.due = due;
    if (d.description !== undefined) x.description = String(d.description ?? "").slice(0, 20000);
    if (d.status !== undefined) x.status = d.status;
    return x;
  }

  por(d, uid = crypto.randomUUID()) {
    this.itens.push(this._mudar({ uid, summary: "", status: ABERTA }, d, d.item ?? ""));
    return uid;
  }

  mudar(d) {
    const i = this._qual(d.item);
    this.itens[i] = this._mudar({ ...this.itens[i] }, d, d.rename);
  }

  tirar(itens) {
    const quais = new Set([].concat(itens).map((x) => this._qual(x))); // um que não existe: não tira nenhum
    this.itens = this.itens.filter((x, i) => !quais.has(i));
  }

  tirarFeitos() {
    this.itens = this.itens.filter((x) => x.status !== FEITA);
  }

  /** Põe o item logo depois de `antes`; sem ele, em primeiro. */
  mover(uid, antes) {
    const x = this.itens[this._qual(uid)];
    if (antes) this._qual(antes);
    if (antes === uid) return;
    const l = this.itens.filter((y) => y !== x);
    l.splice(antes ? l.findIndex((y) => y.uid === antes || y.summary === antes) + 1 : 0, 0, x);
    this.itens = l;
  }

  ler(status = [ABERTA, FEITA]) {
    return this.itens
      .filter((x) => status.includes(x.status))
      .map((x) => ({ summary: x.summary, uid: x.uid, status: x.status, ...(x.due ? { due: comFuso(x.due) } : {}), ...(x.description ? { description: x.description } : {}) }));
  }

  get abertos() {
    return this.itens.filter((x) => x.status === ABERTA).length;
  }
}
